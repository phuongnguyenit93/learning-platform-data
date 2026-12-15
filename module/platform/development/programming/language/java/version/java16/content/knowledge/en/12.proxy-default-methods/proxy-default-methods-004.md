# Invoking default methods via invokeDefault with proper proxy, method, and args

Java 16 added `InvocationHandler.invokeDefault` so that an `InvocationHandler` can invoke the body of a default method on a dynamic proxy. When using this API, the three inputs `proxy`, `method`, and `args` must accurately describe the call being handled: the current proxy instance, a default method belonging to the proxy's interface hierarchy, and the arguments in the exact order and types expected.

This API remains supported in modern JDKs. It is especially useful when a handler needs to perform logging, authorization checks, or apply cross-cutting policies while still executing the default behavior defined in the interface.

## 1. Signature and meaning of the three parameters

API signature:

```java
public static Object invokeDefault(
        Object proxy,
        Method method,
        Object... args) throws Throwable
```

| Parameter | Value to pass | Role |
|---|---|---|
| `proxy` | The `proxy` argument received in `InvocationHandler.invoke` | The dynamic proxy instance on which the default method will run. |
| `method` | The `method` argument received in `InvocationHandler.invoke` | The `Method` representing the default method to invoke. |
| `args` | The `args` argument received in `InvocationHandler.invoke` | The actual arguments of the call, preserving order and structure. |

In a typical handler, a safe forwarding pattern is:

```java
if (method.isDefault()) {
    Object[] actualArgs = args == null ? new Object[0] : args;
    return InvocationHandler.invokeDefault(proxy, method, actualArgs);
}
```

The `method.isDefault()` check ensures the handler only calls this API for default methods. Normalizing `args == null` to an empty array explicitly represents a zero-argument method and avoids passing a `null` array reference to the varargs parameter.

## 2. Passing the right proxy

The `proxy` argument must be the exact proxy instance that the JDK passed into `InvocationHandler.invoke`. This is the receiver object and the object that the default method body observes via `this`.

```java
InvocationHandler handler = (proxy, method, args) -> {
    if (method.isDefault()) {
        Object[] actualArgs = args == null ? new Object[0] : args;
        return InvocationHandler.invokeDefault(proxy, method, actualArgs);
    }

    // Handle the remaining methods.
    return null;
};
```

Do not replace `proxy` with the real implementation object that the handler holds. `invokeDefault` runs the default method body on the proxy; it is not meant for invoking methods on a target. Passing a regular object instead of a dynamic proxy makes the call invalid.

This affects calls made inside the default method. For example, if a default method calls `this.load()`, the `load()` call goes through the proxy and is dispatched to the handler. The handler can handle `load()` directly or delegate to the target according to application policy.

## 3. Passing the right Method

`method` must represent a default method belonging to an interface that the proxy implements directly or through inheritance. Inside `InvocationHandler.invoke`, the JDK already supplies the `Method` corresponding to the call dispatched to the handler, so you should normally use this argument directly.

```java
if (method.isDefault()) {
    return InvocationHandler.invokeDefault(
            proxy,
            method,
            args == null ? new Object[0] : args);
}
```

If you need to select a specific default method according to a custom policy, you can retrieve the `Method` from the corresponding interface:

```java
Method defaultMethod = Greeting.class.getMethod("greeting", String.class);
Object result = InvocationHandler.invokeDefault(
        proxy, defaultMethod, "An");
```

In this example, `Greeting` must belong to the interface hierarchy implemented by the proxy, and `greeting(String)` must be a valid default method. When retrieving a `Method` manually, verify the exact name, parameter types, and declaring interface; do not select solely by name because an interface may have overloads.

The following cases are invalid:

- `method` describes an abstract method, static method, or class method rather than a default method.
- The interface declaring `method` is not among the interfaces implemented or inherited by the proxy.
- Using a `Method` with a different signature than the call the handler is currently handling, resulting in incompatible arguments.

You can inspect metadata before invoking:

```java
System.out.println(method.isDefault());
System.out.println(method.getDeclaringClass().getName());
System.out.println(java.util.Arrays.toString(method.getParameterTypes()));
```

`isDefault()` confirms the method kind, `getDeclaringClass()` tells you the declaring interface, and `getParameterTypes()` helps verify the signature for passing arguments.

## 4. Passing the right args, including zero-argument and varargs methods

The `args` parameter of `InvocationHandler.invoke` is the array of call arguments. The array may be `null` when the method has no parameters. For methods with parameters, each element must be in the right order and compatible with the corresponding parameter type.

For example:

```java
public interface Greeting {
    default String greeting(String name, int count) {
        return "Hello " + name + " x" + count;
    }

    default String status() {
        return "READY";
    }
}
```

When the handler receives the call `greeting("An", 2)`, `args` contains two elements: the string `"An"` and the numeric value boxed as an `Integer`. When receiving `status()`, `args` may be `null`; convert it to `new Object[0]` before calling `invokeDefault`.

Varargs methods require attention to an extra level of array wrapping:

```java
public interface LabelService {
    default String join(String... labels) {
        return String.join("-", labels);
    }
}
```

For the call `proxy.join("A", "B")`, the method has one parameter of type `String[]`. The `args` array received in the handler is an outer array containing one element; that element is `String[] {"A", "B"}`. Forward this `args` array as-is. Do not unpack the elements of `String[]` into multiple top-level elements, as doing so breaks the method signature.

Practical rules:

- Zero parameters: use `new Object[0]`.
- Regular parameters: preserve the received `args` array.
- Varargs parameters: preserve both the outer array and the inner varargs array in its corresponding element.
- Only modify arguments when business logic intentionally requires it; ensure the count, order, and types remain compatible with `Method`.

## 5. Complete example in InvocationHandler

The following example illustrates all three cases: a default method calling an abstract method, a zero-argument default method, and a varargs default method. The handler uses the exact proxy object, the JDK-provided `Method`, and the received argument array.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;

public class InvokeDefaultArgumentsDemo {
    public interface GreetingService {
        String normalize(String name);

        default String greeting(String name) {
            return "Hello " + normalize(name);
        }

        default String status() {
            return "READY";
        }

        default String join(String... values) {
            return String.join("-", values);
        }
    }

    public static void main(String[] args) {
        InvocationHandler handler = (proxy, method, arguments) -> {
            if (method.isDefault()) {
                Object[] actualArgs = arguments == null
                        ? new Object[0]
                        : arguments;
                return InvocationHandler.invokeDefault(
                        proxy, method, actualArgs);
            }

            if (method.getName().equals("normalize")
                    && method.getParameterCount() == 1) {
                return ((String) arguments[0]).toUpperCase();
            }

            throw new UnsupportedOperationException(method.toString());
        };

        GreetingService service = (GreetingService) Proxy.newProxyInstance(
                GreetingService.class.getClassLoader(),
                new Class<?>[]{GreetingService.class},
                handler);

        System.out.println(service.greeting("An"));
        System.out.println(service.status());
        System.out.println(service.join("A", "B"));
    }
}
```

Output:

```text
Hello AN
READY
A-B
```

When calling `greeting("An")`, the handler dispatches the call to the default method. The `greeting` body calls `normalize` on `this`, i.e., the proxy, so the handler receives another call for `normalize` and handles it in the business branch. When calling `status()`, the handler passes an empty array. When calling `join("A", "B")`, the handler passes the varargs argument structure intact.

## 6. Requirements and errors when passing invalid arguments

For `invokeDefault` to succeed, the following main conditions must hold:

1. `proxy` is a dynamic proxy created by Java's `Proxy` mechanism.
2. `method` is a default method declared in an interface that the proxy implements directly or inherits.
3. The number and types of `args` match the parameter list of `method`.
4. The default method is accessible and invocable within the application's module/class loader context.

If you pass a non-proxy object, a non-default method, or a method whose declaring interface is not part of the proxy's interface hierarchy, the call is invalid and may throw `IllegalArgumentException`. Passing an incompatible argument count or type also fails rather than performing arbitrary application-level conversions.

`invokeDefault` declares `throws Throwable`. Exceptions thrown by the default method itself are propagated out of this call; the API does not wrap target method exceptions in `InvocationTargetException` like `Method.invoke` does. The handler can propagate exceptions by letting them escape the lambda or use `try/catch` to apply custom policies. Afterward, the dynamic proxy still enforces Java's rule for checked exceptions not declared in the interface method's `throws` clause; incompatible cases can result in `UndeclaredThrowableException` on the client side.

## 7. Common mistakes when calling

| Call pattern | Issue | Correct approach |
|---|---|---|
| `invokeDefault(target, method, args)` | `target` is a regular implementation, not the proxy handling the call. | Pass the `proxy` received from the handler. |
| `invokeDefault(proxy, abstractMethod, args)` | The method has no default body. | Check `method.isDefault()` before calling. |
| `invokeDefault(proxy, method, null)` for zero-arg method | Passes a `null` varargs array, making the argument intent unclear. | Use `new Object[0]`. |
| Dropping or reordering elements in `args` | Arguments no longer match the method signature. | Forward the array as-is unless transformation is needed. |
| Unpacking a varargs array into multiple outer elements | Wrong structure: a varargs method still has one array parameter at the signature level. | Preserve the argument array received from the handler. |
| `method.invoke(proxy, args)` | Invokes the proxy method again and can loop back into the handler infinitely. | Use `InvocationHandler.invokeDefault`. |

## 8. Implementation checklist

- Take `proxy`, `method`, and `args` directly from `InvocationHandler.invoke` for standard forwarding.
- Check `method.isDefault()` before calling `invokeDefault`.
- Normalize `args == null` to an empty array; preserve the order and structure of all other arguments.
- Pass the right proxy because the default method runs on the proxy and subsequent calls on `this` can route back to the handler.
- Only select `Method` manually when there is a clear reason; verify that its declaring interface belongs to the proxy's interface hierarchy and its signature matches.
- Use `InvocationHandler.invokeDefault` on Java 16 and later; it is the public, stable API for invoking default methods in dynamic proxies.

When the three parameters are passed properly, the handler can invoke the default method body explicitly, preserving interface behavior while combining it with application-level handling policies.
