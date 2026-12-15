# Call path from dynamic proxy to InvocationHandler

Java dynamic proxies allow creating an object that implements interfaces at runtime. When a program invokes an instance method on a proxy object, the call is dispatched to `InvocationHandler.invoke`. The handler receives information about the proxy, the method, and the arguments, then decides how to handle it and returns a result to the caller.

Understanding this flow helps in building proxies for logging, permission checks, timing, caching, or delegating calls to a real object. The dynamic proxy mechanism remains supported on modern JDKs; starting with Java 16, the handler also has the standard `InvocationHandler.invokeDefault` API to invoke an interface's default method body.

## 1. Participating components

A dynamic proxy typically has three components:

- **Interface:** declares the methods that calling code can use.
- **Proxy instance:** the object created by `Proxy.newProxyInstance`, which can be cast to any registered interface.
- **InvocationHandler:** the handler that receives all instance method calls delegated by the proxy.

The handler is supplied when creating the proxy. The JDK generates or reuses a proxy class matching the class loader and interfaces passed in. Methods invoked on the proxy forward their call information to the handler.

```java
OrderService proxy = (OrderService) Proxy.newProxyInstance(
        OrderService.class.getClassLoader(),
        new Class<?>[]{OrderService.class},
        handler);
```

The `proxy` object is what the application uses. The handler does not automatically hold a target business object; if you want to delegate to a real implementation, the application must hold that object inside the handler or in an object referenced by the handler.

## 2. Processing flow from call to return

The general flow can be visualized as follows:

```mermaid
flowchart TD
    A[Client calls method on interface] --> B[Proxy instance receives call]
    B --> C[Proxy class method forwards call]
    C --> D[InvocationHandler.invoke proxy method args]
    D --> E{Handler chooses how to handle}
    E -->|Object method| F[Apply equals hashCode toString policy]
    E -->|Default method| G[Invoke default method body]
    E -->|Business method| H[Delegate or apply custom handling]
    F --> I[Return result or throw exception]
    G --> I
    H --> I
```

The steps occur in order:

1. The client invokes a method through an interface-typed variable, such as `proxy.findOrder("A-17")`.
2. The actual object is the proxy. The corresponding method on the proxy class dispatches the call to the registered handler.
3. The JDK calls `InvocationHandler.invoke(proxy, method, args)`.
4. The handler inspects `method` and `args`, then chooses a policy: handle directly, invoke a default method, or delegate to a target object.
5. The handler returns a value compatible with the method's return type, or throws an exception.
6. The proxy returns the result to the client. If the return type is primitive, the proxy code unboxes the corresponding wrapper value to the primitive type.

The handler signature is:

```java
Object invoke(Object proxy, Method method, Object[] args) throws Throwable;
```

Each of the three parameters has a specific meaning:

| Parameter | Meaning |
|---|---|
| `proxy` | The proxy instance itself that is receiving the call. |
| `method` | The reflection object describing the method dispatched to the handler. |
| `args` | The arguments passed to the method; may be `null` if the method takes no parameters. |

`method` is metadata about the method, not an object containing an implementation that the handler executes automatically. The handler must explicitly invoke a target object, invoke a default method, or compute a result according to the application's policy.

## 3. Example tracing calls and delegating to a real object

The following example creates a proxy for `OrderService`. The handler logs the method name, invokes default methods using the Java 16 API, and forwards business methods to an `OrderServiceImpl` instance.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class ProxyCallFlowDemo {
    public interface OrderService {
        String findOrder(String id);

        default String describe(String id) {
            return findOrder(id) + " - READY";
        }
    }

    public static final class OrderServiceImpl implements OrderService {
        @Override
        public String findOrder(String id) {
            return "Order " + id;
        }
    }

    public static void main(String[] args) {
        OrderService target = new OrderServiceImpl();

        InvocationHandler handler = (proxy, method, arguments) -> {
            // equals, hashCode, and toString are also dispatched to the handler.
            if (method.getDeclaringClass() == Object.class) {
                return switch (method.getName()) {
                    case "toString" -> "OrderService proxy";
                    case "hashCode" -> System.identityHashCode(proxy);
                    case "equals" -> proxy == arguments[0];
                    default -> throw new UnsupportedOperationException(
                            method.toString());
                };
            }

            System.out.println("[proxy] " + method.getName());

            // Run default method with the proxy as the receiver object.
            if (method.isDefault()) {
                Object[] actualArguments = arguments == null
                        ? new Object[0]
                        : arguments;
                return InvocationHandler.invokeDefault(
                        proxy, method, actualArguments);
            }

            // Delegate business method to the real implementation.
            try {
                return method.invoke(target, arguments);
            } catch (InvocationTargetException exception) {
                // Propagate the underlying cause from the target method.
                throw exception.getCause();
            }
        };

        OrderService proxy = (OrderService) Proxy.newProxyInstance(
                OrderService.class.getClassLoader(),
                new Class<?>[]{OrderService.class},
                handler);

        System.out.println(proxy.describe("A-17"));
    }
}
```

Output:

```text
[proxy] describe
[proxy] findOrder
Order A-17 - READY
```

The `describe` call enters the handler first. Because `describe` is a default method, the handler calls `InvocationHandler.invokeDefault`. The `describe` body runs with the proxy as `this`; therefore, the `findOrder` call inside it goes through the proxy and enters the handler a second time. This time `findOrder` is a business method, so the handler calls `method.invoke(target, arguments)` to execute it on the real object.

This is an important detail of the call flow: one method can trigger nested calls back into the handler. Consequently, logging or permission checks may occur multiple times within a single operation.

## 4. Which methods pass through the handler?

Instance methods implemented by the proxy from its registered interfaces are dispatched to the handler, including default methods. A few cases should be distinguished:

- **Interface abstract methods:** the handler must handle them itself or delegate to a target object.
- **Default methods:** still pass through the handler. On Java 16 and later, the default body can be invoked using `InvocationHandler.invokeDefault(proxy, method, args)`.
- **`equals`, `hashCode`, `toString`:** these methods are dispatched by the proxy to the handler; the corresponding `Method` object is declared by `Object`.
- **Interface `static` methods:** invoked on the interface itself, not as instance calls on the proxy, so they do not pass through the handler.
- **`final` methods of `Object`:** such as `getClass`, `wait`, `notify`, and `notifyAll`, cannot be overridden by the proxy class and therefore are not dispatched to the handler.

The handler should handle `equals`, `hashCode`, and `toString` explicitly if the application uses them. The example above chooses identity semantics: a proxy equals only itself, and its hash code is based on identity. If a proxy fronts a target object and needs equality semantics based on the target, design both `equals` and `hashCode` under the same policy.

## 5. Method and interface order

The `method` parameter identifies the method that the proxy class dispatches to the handler. However, when multiple interfaces declare a method with the same name and parameter type list, the handler cannot always infer which interface type the client variable used to make the call.

For example:

```java
public interface Readable {
    String value();
}

public interface Describable {
    String value();
}
```

If a proxy is created in this order:

```java
new Class<?>[]{Readable.class, Describable.class}
```

and the client calls `value()` through a variable of type `Describable`, the `Method` passed to the handler is the one declared by `Readable`, the interface that appears earlier in the list. This is the dynamic proxy rule for methods with duplicate signatures; do not rely on the client's reference type to branch handling logic.

If two interfaces have the same signature but declare different checked exception types, the handler must also follow proxy exception rules: any checked exception thrown must be compatible with the `throws` declarations applicable to the proxy method. Otherwise, the proxy may wrap that exception in `UndeclaredThrowableException`.

## 6. Path of results and exceptions

The handler must return a value compatible with the interface method's return type. If the method returns a primitive type, the handler must provide the corresponding wrapper, such as `Integer` for `int`. Returning `null` for a primitive return type or returning an object of the wrong type can cause the call to fail when the proxy converts the result for the client.

Exceptions are handled according to the following rules:

- `RuntimeException` and `Error` can be propagated to the client.
- Checked exceptions declared in the `throws` clause of the interface method can be propagated to the client.
- Checked exceptions not suitably declared may be wrapped by the proxy in `UndeclaredThrowableException`.
- When using `Method.invoke` to call a target object, exceptions thrown by the target method itself are wrapped in `InvocationTargetException`. The handler should usually rethrow `getCause()` to preserve the original cause.

Because `InvocationHandler.invoke` declares `throws Throwable`, the handler can propagate the original exception. Even so, the proxy still enforces the interface method's exception rules before returning the error to the client.

## 7. Boundary between proxy and target object

A dynamic proxy only intercepts calls going through the proxy object. When the handler calls `method.invoke(target, args)`, the method executes on `target`. If the target method calls another method using `this`, that internal call happens directly on `target` and does not route back through the proxy.

This differs from a default method invoked via `InvocationHandler.invokeDefault(proxy, method, args)`: the default method body runs on the proxy, so subsequent instance calls on `this` can route back to the handler.

Therefore, when designing a proxy, clarify which calls run on the proxy and which calls run on the target object. A dynamic proxy does not automatically intercept all internal calls of a business object; it only handles calls passing through the proxy reference.

## 8. Proxy creation requirements and inspection utilities

`Proxy.newProxyInstance` takes a class loader, an array of interfaces, and a handler. The interfaces must be visible to the specified class loader and must be valid interfaces. If the array contains non-interface types, duplicate interfaces, or violates accessibility and method-type constraints, proxy creation may fail with `IllegalArgumentException` or a class loading exception.

Two useful APIs for runtime inspection:

```java
boolean isProxy = Proxy.isProxyClass(proxy.getClass());
InvocationHandler currentHandler = Proxy.getInvocationHandler(proxy);
```

`Proxy.isProxyClass` checks whether a class is a JDK-generated proxy class. `Proxy.getInvocationHandler` retrieves the handler attached to a proxy; if the passed object is not a valid proxy, the API throws `IllegalArgumentException`.

Do not rely on JDK-generated proxy class names or assume internal bytecode details. Use the public `Proxy` and `InvocationHandler` APIs to create and inspect proxies.

## 9. Application implementation notes

- A handler is often shared by multiple threads if the proxy is shared. Mutable state inside the handler requires appropriate synchronization.
- Avoid re-invoking the same proxy method without a termination condition, as the handler could enter infinite recursion.
- Do not use `method.getName()` alone to distinguish overloads. When selecting a specific branch, also check `method.getParameterTypes()`, return type, or declaring interface.
- If the handler delegates to a target object, handle `InvocationTargetException` to preserve the original error cause.
- If you need to run a default method on the proxy, use the standard `InvocationHandler.invokeDefault` API available since Java 16; do not call `method.invoke(proxy, args)`, as that calls back into the proxy itself and can cause infinite handler recursion.

Dynamic proxy call processing always centers on `InvocationHandler.invoke`. Understanding the meaning of `proxy`, `method`, and `args`, how results and exceptions return to the client, and the boundary between proxy and target object helps you implement cross-cutting policies cleanly and predictably in modern Java.
