# InvocationHandler.invokeDefault and default method support from Java 16

Java 16 added `InvocationHandler.invokeDefault`, an official API to invoke the body of a `default method` on a Java dynamic proxy object. This API remains available in modern JDKs, so it can be used directly when an application runs on JDK 16 or later.

The key point to remember is that method calls on a dynamic proxy are always dispatched to the `InvocationHandler`. Even when the method has a default implementation in the interface, the proxy does not run that body automatically. The handler must decide whether to invoke the default method or handle it with custom logic.

## 1. Why invoke default methods from InvocationHandler?

An interface can declare abstract methods and default methods. A default method has a shared body, and an implementing class can inherit or override that body.

```java
public interface GreetingService {
    default String greet(String name) {
        return "Xin chào " + name;
    }

    String findMessage(String key);
}
```

When calling `greet` on an object that directly implements `GreetingService`, the default body executes like a normal method. However, if the object is a dynamic proxy created with `Proxy.newProxyInstance`, the call is dispatched to `InvocationHandler.invoke`.

In the handler, the `method` parameter describes the method that was just invoked. You can use `method.isDefault()` to detect that this is a default method. If the handler only returns results for abstract methods without handling this case, the default method will not run automatically; the handler might return the wrong type, return `null`, or throw an exception depending on its implementation.

Java 16 solves this case with the call:

```java
InvocationHandler.invokeDefault(proxy, method, args);
```

This static method instructs the proxy to execute the default method body specified by the `Method` object.

## 2. Invoking a default method in a proxy

The following example creates a proxy for `GreetingService`. The handler delegates default methods to their interface implementations and handles the abstract method `findMessage` itself.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class ProxyDefaultMethodDemo {
    public interface GreetingService {
        default String greet(String name) {
            return "Xin chào " + findMessage(name);
        }

        String findMessage(String key);
    }

    public static void main(String[] args) {
        InvocationHandler handler = (proxy, method, arguments) -> {
            // Handle methods declared by Object.
            if (method.getDeclaringClass() == Object.class) {
                return switch (method.getName()) {
                    case "toString" -> "GreetingService proxy";
                    case "hashCode" -> System.identityHashCode(proxy);
                    case "equals" -> proxy == arguments[0];
                    default -> throw new UnsupportedOperationException(
                            method.toString());
                };
            }

            // Run the default method body on the proxy itself.
            if (method.isDefault()) {
                Object[] actualArguments = arguments == null
                        ? new Object[0]
                        : arguments;
                return InvocationHandler.invokeDefault(
                        proxy, method, actualArguments);
            }

            // Handle the abstract method according to application rules.
            if (method.getName().equals("findMessage")) {
                return "người dùng " + arguments[0];
            }

            throw new UnsupportedOperationException(method.toString());
        };

        GreetingService service = (GreetingService) Proxy.newProxyInstance(
                GreetingService.class.getClassLoader(),
                new Class<?>[]{GreetingService.class},
                handler);

        System.out.println(service.greet("An"));
        System.out.println(service.findMessage("Bình"));
    }
}
```

Output:

```text
Xin chào người dùng An
người dùng Bình
```

When `service.greet("An")` is called, the processing flow proceeds as follows:

1. The proxy dispatches the call to `handler.invoke` with `method` corresponding to `greet`.
2. `method.isDefault()` returns `true`, so the handler calls `InvocationHandler.invokeDefault`.
3. The body of `GreetingService.greet` runs with the proxy as the receiver object.
4. Inside `greet`, the call `findMessage(name)` goes through the proxy again and returns to `handler.invoke`.
5. The handler processes `findMessage` and returns the result to `greet`.

This example shows that a default method can cooperate with abstract methods provided by the handler. `this` inside a default method is the proxy itself; subsequent method calls on `this` are still dispatched by the proxy to the handler.

## 3. Selecting a default method when interfaces have an inheritance relationship

The `method` parameter determines the exact default method body that will be invoked. This is useful when a subinterface overrides a superinterface's default method.

```java
public interface BaseLabel {
    default String label() {
        return "Base";
    }
}

public interface PremiumLabel extends BaseLabel {
    @Override
    default String label() {
        return "Premium";
    }
}
```

If a proxy implements `PremiumLabel`, a normal `label()` call enters the default method of `PremiumLabel`. In the handler, the application can still explicitly select the body of `BaseLabel` by obtaining the corresponding `Method` object:

```java
Method baseLabel = BaseLabel.class.getMethod("label");
Object result = InvocationHandler.invokeDefault(proxy, baseLabel);
```

`BaseLabel` is a superinterface of the interface implemented by the proxy, so this default method can be invoked on the proxy. This explicit selection is also useful when a proxy implements multiple interfaces that have default methods with the same signature and the application needs to decide which implementation to run.

Do not rely solely on the method name to select a default method when overloads exist. Retrieve the `Method` from the exact interface and pass the arguments matching that signature.

## 4. Requirements and error handling

`InvocationHandler.invokeDefault` has been available since Java 16. An application must run on JDK 16 or later to use this API; source code using this API cannot run as-is on JDK 8 or JDK 11.

Main requirements when calling:

- `proxy` must be a dynamic proxy instance.
- `method` must be a default method of an interface that the proxy implements, directly or through inheritance.
- The arguments must match the parameters of the selected method.
- The handler's return value must be compatible with the return type declared by the proxy method.

If `method` is not a default method or its declaring interface is not part of the proxy's interface hierarchy, the call is invalid and may throw `IllegalArgumentException`. Because `InvocationHandler.invoke` allows throwing `Throwable`, the handler can propagate exceptions thrown by the default method. However, if a checked exception is not in the `throws` clause of the interface method, the dynamic proxy mechanism may wrap it in `UndeclaredThrowableException`.

For methods with no parameters, `InvocationHandler.invoke` may receive `arguments == null`. The example above converts this case into an empty array before calling `invokeDefault`, making it explicit that the method has no arguments and avoiding accidentally passing a `null` array reference to the varargs parameter.

## 5. When to use it

`InvocationHandler.invokeDefault` is suitable when a handler needs to preserve the interface's default behavior while adding proxy processing, such as:

- Logging or measuring execution time before continuing to run the default method.
- Using a default method as fallback behavior for certain calls.
- Allowing default methods to share logic provided by abstract methods handled by the handler.
- Explicitly selecting a superinterface's default method when a subinterface overrides it or multiple interfaces have methods with matching signatures.

A handler can apply a common policy to default methods:

```java
if (method.isDefault()) {
    long startedAt = System.nanoTime();
    try {
        return InvocationHandler.invokeDefault(
                proxy,
                method,
                arguments == null ? new Object[0] : arguments);
    } finally {
        long elapsed = System.nanoTime() - startedAt;
        System.out.println(method.getName() + " took " + elapsed + " ns");
    }
}
```

Keep in mind that a default method can call back into other methods on the proxy. Those calls go through the handler again, so logging, authorization, or timing policies may be applied multiple times in a single call chain. The handler must be designed with appropriate handling conditions to avoid infinite loops or unintended repeated execution of the same task.

If the proxy fronts a target object, the handler also needs to clearly decide which methods are forwarded to the target object and which default methods are executed on the proxy. `invokeDefault` runs the interface body with the proxy as the receiver; it does not look up or invoke another target object on its own.

## 6. Key takeaways

- A dynamic proxy dispatches method calls to `InvocationHandler`, even when the method has a default body.
- `Method.isDefault()` helps identify default methods.
- From Java 16 onward, `InvocationHandler.invokeDefault(proxy, method, args)` is the standard API to run a default method on a proxy.
- The `Method` object identifies the specific interface and body to invoke; a superinterface's default method can be selected if that interface belongs to the proxy's inheritance hierarchy.
- Method calls inside a default method can still route back to the handler because `this` is the proxy.

When building dynamic proxies on modern JDKs, handle default methods explicitly in `InvocationHandler`. This preserves the interface's default behavior while still letting the handler control calls going through the proxy.
