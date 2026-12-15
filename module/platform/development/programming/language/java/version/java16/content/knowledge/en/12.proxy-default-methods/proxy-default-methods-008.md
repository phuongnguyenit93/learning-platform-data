# Avoiding Method.invoke on a proxy that causes recursion into the handler

When a method is called on a Java dynamic proxy, the JDK dispatches the call to `InvocationHandler.invoke`. If the handler then uses `method.invoke(proxy, args)` to execute that same method, the reflection call goes back to the proxy's method and invokes the handler again. This loop can repeat infinitely until the program hits `StackOverflowError`.

For default methods, Java 16 provides `InvocationHandler.invokeDefault(proxy, method, args)` to execute the default body directly on the proxy. When you need to delegate a business method to a real object, call `method.invoke(target, args)` with `target` being the actual implementation, not the proxy currently being handled.

## 1. Why does Method.invoke(proxy, args) cause recursion?

A dynamic proxy is a JDK-generated object implementing the specified interfaces. Instance methods on the proxy class dispatch calls to the registered `InvocationHandler`.

Suppose the handler receives a `service.load()` call with:

- `proxy`: the dynamic proxy instance receiving the call.
- `method`: the `Method` describing `load()`.
- `args`: the call arguments.

If the handler executes:

```java
return method.invoke(proxy, args);
```

`Method.invoke` calls `load()` on the proxy itself. The `load()` method of the proxy class dispatches the call back into the same handler. The handler calls `method.invoke(proxy, args)` again, creating a loop:

```mermaid
flowchart TD
    A[Client calls proxy.load] --> B[Proxy dispatches to handler]
    B --> C[handler calls method.invoke on proxy]
    C --> D[Proxy receives load again]
    D --> B
    B --> E[Recursion continues]
    E --> F[StackOverflowError]
```

This problem does not depend on whether the method is a default method. Any call where the handler reflectively invokes the same method back on the proxy itself risks looping back into the handler.

## 2. Wrong example: calling back into the proxy itself

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;

public class RecursiveProxyDemo {
    public interface Greeting {
        default String message() {
            return "Hello";
        }
    }

    public static void main(String[] args) {
        InvocationHandler handler = (proxy, method, arguments) ->
                method.invoke(proxy, arguments); // Wrong: calls back into proxy.

        Greeting greeting = (Greeting) Proxy.newProxyInstance(
                Greeting.class.getClassLoader(),
                new Class<?>[]{Greeting.class},
                handler);

        System.out.println(greeting.message());
    }
}
```

When calling `greeting.message()`, the handler receives the `Method` describing `message`. The `method.invoke(proxy, arguments)` statement invokes `message()` on the proxy object again. The handler is invoked again and runs that exact same statement. The program never reaches the default method body; the call chain continues until the stack overflows.

Do not try to work around this with a boolean flag or state variable to block the repeated call if the real cause is mistakenly invoking on the proxy. The right fix is to choose the receiver object suited to the purpose: `proxy` for `invokeDefault`, and the real `target` for `Method.invoke`.

## 3. Correct approach for default methods: InvocationHandler.invokeDefault

`InvocationHandler.invokeDefault` has been available since Java 16. This API requires the proxy and a `Method` representing a default method belonging to an interface that the proxy implements directly or through inheritance.

```java
InvocationHandler handler = (proxy, method, args) -> {
    if (method.isDefault()) {
        return InvocationHandler.invokeDefault(proxy, method, args);
    }

    throw new UnsupportedOperationException(method.toString());
};
```

The API invokes the default method body on the proxy without going back through the generated proxy method call. Therefore, it does not create a recursive loop like `method.invoke(proxy, args)`.

If the default method calls another method through `this`, that subsequent call still goes through the proxy and handler. This is normal behavior and can be used to coordinate default methods with abstract methods provided by the handler.

For zero-argument methods, `args` received by the handler can be `null`; `invokeDefault` accepts `null` when the method has no parameters. You can normalize it to an empty array so the code explicitly reflects that case:

```java
Object[] actualArgs = args == null ? new Object[0] : args;
return InvocationHandler.invokeDefault(proxy, method, actualArgs);
```

For methods with parameters, pass the exact count, order, and types of arguments. For varargs, keep the argument array structure received from the handler intact.

## 4. Correct approach when delegating to a real implementation: Method.invoke(target, args)

If the proxy wraps a real business object, the handler can store that object in a `target` variable and invoke methods on `target`:

```java
Object result = method.invoke(target, args);
```

`target` must be the real implementation object, not the proxy. When `Method.invoke` calls a method on `target`, the call executes on that object. If the target method calls another method via `this`, that internal call occurs on `target` and does not automatically route back to the proxy.

For example, a handler can branch as follows:

```java
InvocationHandler handler = (proxy, method, args) -> {
    if (method.isDefault()) {
        return InvocationHandler.invokeDefault(proxy, method, args);
    }

    try {
        return method.invoke(target, args);
    } catch (InvocationTargetException exception) {
        throw exception.getCause();
    }
};
```

In this snippet:

- Default methods run on the proxy using `invokeDefault`.
- Business methods run on the real implementation using `Method.invoke`.
- `InvocationTargetException` is unwrapped to propagate the cause thrown by the target method.

If `target` happens to be the current proxy itself or another proxy whose handler routes back into the same flow, the risk of recursion remains. Make sure `target` is genuinely the object holding the implementation to which the handler intends to delegate.

## 5. Complete example: default methods and business methods

The following example shows how a default method can call an abstract method on the proxy. The handler runs default methods using `invokeDefault`, while the abstract method is handled using data provided by the handler.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;

public class SafeDefaultInvocationDemo {
    public interface OrderService {
        int netPrice();

        default int tax() {
            return 10;
        }

        default int totalPrice() {
            return netPrice() + tax();
        }
    }

    public static void main(String[] args) {
        InvocationHandler handler = (proxy, method, arguments) -> {
            if (method.isDefault()) {
                return InvocationHandler.invokeDefault(
                        proxy,
                        method,
                        arguments == null ? new Object[0] : arguments);
            }

            if (method.getName().equals("netPrice")
                    && method.getParameterCount() == 0) {
                return 100;
            }

            throw new UnsupportedOperationException(method.toString());
        };

        OrderService service = (OrderService) Proxy.newProxyInstance(
                OrderService.class.getClassLoader(),
                new Class<?>[]{OrderService.class},
                handler);

        System.out.println(service.totalPrice());
    }
}
```

Output:

```text
110
```

Call flow:

1. The client calls `totalPrice()` on the proxy.
2. The handler receives the default method and calls `InvocationHandler.invokeDefault`.
3. The `totalPrice()` body runs on the proxy, calling `netPrice()` and `tax()` via `this`.
4. Each subsequent call is dispatched back to the handler. `netPrice()` is handled directly by the handler; `tax()` is executed via `invokeDefault`.
5. `totalPrice()` receives `100 + 10` and returns `110`.

There is no `Method.invoke(proxy, args)` call, so the handler does not infinitely call the same method on itself.

## 6. Handling InvocationTargetException when invoking target

`Method.invoke(target, args)` can throw `InvocationTargetException` if the target method throws an exception. The original exception is in `getCause()`.

```java
try {
    return method.invoke(target, args);
} catch (InvocationTargetException exception) {
    throw exception.getCause();
}
```

The handler can propagate the original cause because `InvocationHandler.invoke` allows throwing `Throwable`. The dynamic proxy still enforces the checked exception rules of the interface method afterward; any checked exception not suitably declared may be wrapped in `UndeclaredThrowableException` when returned to the client.

`InvocationHandler.invokeDefault` does not use `Method.invoke`, so exceptions thrown by a default method are propagated directly from the `invokeDefault` call, without being wrapped in `InvocationTargetException` as `Method.invoke` does.

## 7. Choosing the invocation mechanism by purpose

| Purpose | Call mechanism | Receiver object |
|---|---|---|
| Run a default method body on a dynamic proxy | `InvocationHandler.invokeDefault(proxy, method, args)` | Current proxy |
| Delegate a method to a real implementation | `method.invoke(target, args)` | Real target |
| Re-invoke the same method via `method.invoke(proxy, args)` | Avoid using in the handler | Proxy, causing the handler to be invoked again |

Before using reflection inside a handler, clearly identify the receiver object. If the goal is to run a default method, use the dedicated `InvocationHandler` API. If the goal is delegation, use the stored and controlled `target` object. Do not use the proxy as a way to look up the underlying implementation.

## 8. Principles to remember

- Do not call `method.invoke(proxy, args)` to execute the method the handler is currently handling; the call will go back to the proxy and handler.
- Use `InvocationHandler.invokeDefault` from Java 16 onward to invoke default methods on a proxy.
- Use `method.invoke(target, args)` when `target` is the real implementation to delegate to.
- Catch `InvocationTargetException` when using `Method.invoke` and consider propagating `getCause()`.
- Remember that internal calls on `this` in a default method run on the proxy and can route back to the handler.
- Avoid storing the current proxy itself as `target` or a proxy that creates a delegation cycle back to the handler.

When distinguishing `proxy` and `target` properly, the handler can run default methods, delegate business calls, and handle exceptions without unintended recursion loops. This is the stable way to use reflection and dynamic proxy APIs on modern JDKs.
