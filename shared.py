def compose(*func):
    def pipeline(x):
        for f in func:
            x = f(x)
        return x

    return pipeline


def add(x, y):
    return x + y
