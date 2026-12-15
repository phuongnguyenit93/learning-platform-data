# Handling zero-argument default methods, primitives, and return values

When a dynamic proxy receives a call to a default method, the JDK dispatches that call to `InvocationHandler.invoke`. The handler can use `InvocationHandler.invokeDefault(proxy, method, args)` to run the interface's default body. To forward calls accurately, you need to understand how Java represents zero-argument calls, how primitive types are boxed in `Object[]`, and how return values travel from the handler back to the client.

`InvocationHandler.invokeDefault` was introduced in Java 16 and remains a public API usable on modern JDKs. The boxing, unboxing, and return-type rules below are foundational Java rules, not experimental behavior.

## 1. Zero-argument calls

The signature of `InvocationHandler.invoke` takes `Object[] args` as its final parameter. By the API contract, if the invoked method has no parameters, `args` may be `null`.

Example interface with a zero-argument default method:

```java
public interface ServiceStatus {
    default String status() {
        return "READY";
    }
}
```

The handler should normalize the `args == null` case to an empty array before forwarding:

```java
InvocationHandler handler = (proxy, method, args) -> {
    if (method.isDefault()) {
        Object[] actualArgs = args == null
                ? new Object[0]
                : args;
        return InvocationHandler.invokeDefault(
                proxy, method, actualArgs);
    }

    throw new UnsupportedOperationException(method.toString());
};
```

An empty array explicitly represents a call with no arguments. Avoid passing `null` directly to the varargs parameter of `invokeDefault`, because Java then interprets `null` as the varargs array itself rather than an array of elements.

## 2. Primitives in default method parameters

`InvocationHandler.invoke` receives arguments as an `Object[]`. Therefore, when an interface method takes a primitive type, Java automatically boxes the value into its wrapper before placing it in the array.

| Primitive type | Wrapper in `args` |
|---|---|
| `boolean` | `Boolean` |
| `byte` | `Byte` |
| `short` | `Short` |
| `char` | `Character` |
| `int` | `Integer` |
| `long` | `Long` |
| `float` | `Float` |
| `double` | `Double` |

Example:

```java
public interface Calculator {
    default int add(int left, int right) {
        return left + right;
    }
}
```

When a client calls `proxy.add(10, 20)`, the handler receives two `Integer` elements in `args`. If the handler only forwards the default method, it should keep that array intact:

```java
if (method.isDefault()) {
    Object[] actualArgs = args == null ? new Object[0] : args;
    return InvocationHandler.invokeDefault(proxy, method, actualArgs);
}
```

There is no need to manually unbox and re-box the elements. If the application intentionally modifies arguments, it must preserve the exact count, order, and wrapper types matching the method signature. For example, an `int` parameter requires an `Integer` value; a `long` parameter requires a `Long`.

## 3. Primitives in return values

`InvocationHandler.invokeDefault` has return type `Object`, so a default method's primitive result is boxed into a wrapper when returned to the handler. The handler then returns that wrapper to the proxy method. The JDK-generated proxy class unboxes the wrapper back to the primitive type to return to the client.

Example with `int`:

```java
public interface Sequence {
    default int firstValue() {
        return 10;
    }
}
```

When calling `sequence.firstValue()`, the value flow is:

1. The default method body produces the primitive `int` value `10`.
2. `invokeDefault` returns the result via type `Object`, so the value is boxed into an `Integer`.
3. The handler returns the `Integer` to the proxy.
4. The proxy method unboxes the `Integer` into `int` and returns it to the client.

The handler does not need to call `Integer.valueOf` itself when using `invokeDefault`; the API already returns a suitable result via `Object`.

Other primitive types follow the same rule: `boolean` becomes `Boolean`, `long` becomes `Long`, `double` becomes `Double`, and so on. When a handler constructs a result itself instead of calling a default method, it must return the matching wrapper.

## 4. The void return type

A default method with return type `void` can still be identified and invoked through the handler:

```java
public interface AuditService {
    default void record(String message) {
        System.out.println("AUDIT: " + message);
    }
}
```

For a `void` method, `invokeDefault` returns `null` via type `Object`. The proxy method has no value to return to the client; whatever value the handler returns is ignored. Therefore, the standard forwarding pattern is still to return the result of `invokeDefault` directly.

If a handler handles a `void` method itself without invoking a default method, it can return `null` after completing its work. Do not return an object to represent a `void` result, because the caller will not receive that value.

You can detect a `void` method using:

```java
if (method.getReturnType() == void.class) {
    // Method has no return value.
}
```

`void.class` is how reflection represents the `void` return type.

## 5. Complete example: zero-argument, primitive, and void

The following example creates a dynamic proxy that only implements default methods. The handler logs call metadata and forwards to the default method bodies using the Java 16 API.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;

public class ProxyPrimitiveReturnDemo {
    public interface Meter {
        default int initialValue() {
            return 40;
        }

        default int increment(int value) {
            return value + 1;
        }

        default boolean isPositive(int value) {
            return value > 0;
        }

        default void printValue(int value) {
            System.out.println("value=" + value);
        }
    }

    public static void main(String[] args) {
        InvocationHandler handler = (proxy, method, arguments) -> {
            if (!method.isDefault()) {
                throw new UnsupportedOperationException(method.toString());
            }

            Object[] actualArgs = arguments == null
                    ? new Object[0]
                    : arguments;

            System.out.printf(
                    "[handler] %s, parameters=%d, return=%s%n",
                    method.getName(),
                    method.getParameterCount(),
                    method.getReturnType().getSimpleName());

            return InvocationHandler.invokeDefault(
                    proxy, method, actualArgs);
        };

        Meter meter = (Meter) Proxy.newProxyInstance(
                Meter.class.getClassLoader(),
                new Class<?>[]{Meter.class},
                handler);

        int initial = meter.initialValue();
        int next = meter.increment(initial);
        boolean positive = meter.isPositive(next);

        System.out.println("initial=" + initial);
        System.out.println("next=" + next);
        System.out.println("positive=" + positive);
        meter.printValue(next);
    }
}
```

Output:

```text
[handler] initialValue, parameters=0, return=int
[handler] increment, parameters=1, return=int
[handler] isPositive, parameters=1, return=boolean
initial=40
next=41
positive=true
[handler] printValue, parameters=1, return=void
value=41
```

In `initialValue()`, `arguments` may be `null`; the handler converts it to an empty array. In `increment` and `isPositive`, the argument element is the wrapper `Integer`. The results of those two default methods are boxed as `Integer` and `Boolean` respectively, and then unboxed by the proxy into `int` and `boolean`. `printValue` has a `void` return type, so the handler has no value to return to the client; the default method body simply performs the side effect of printing the line.

## 6. When the handler constructs the return value itself

Not every branch in a handler calls `invokeDefault`. A handler may handle abstract methods directly or replace default behavior. In that case, the returned value must match the interface signature.

| Interface return type | Value the handler must return |
|---|---|
| `int` | `Integer` |
| `long` | `Long` |
| `boolean` | `Boolean` |
| `double` | `Double` |
| `char` | `Character` |
| Reference type | An object compatible with the declared type, or `null` if the contract allows |
| `void` | Usually returns `null`; the value is ignored |

Example of a handler handling a primitive method directly:

```java
if (method.getName().equals("count")
        && method.getReturnType() == int.class) {
    return Integer.valueOf(5);
}
```

If the handler returns a wrapper of the wrong type, the proxy may throw `ClassCastException` when converting the result. If the method returns a primitive and the handler returns `null`, unboxing may throw `NullPointerException`. These are runtime errors, not automatic conversions between different wrapper types.

For reference types, `null` can technically be returned, though the application must still respect the method's contract, such as non-null requirements or custom runtime annotations/checks.

## 7. Type inspection for generic handling

If a handler applies a generic policy across multiple interfaces, it can use reflection to inspect parameter types and return types:

```java
Class<?> returnType = method.getReturnType();
Class<?>[] parameterTypes = method.getParameterTypes();

boolean returnsVoid = returnType == void.class;
boolean returnsPrimitive = returnType.isPrimitive()
        && returnType != void.class;
```

`getParameterTypes()` indicates whether the signature uses primitive or reference types. Actual values in `args` are still objects, so inspect the corresponding wrappers if you need to check or transform data. These checks are unnecessary when forwarding as-is to `invokeDefault`; additional inspection is mainly useful when the handler builds results itself or enforces custom policies.

## 8. Exceptions and operational notes

`InvocationHandler.invokeDefault` declares `throws Throwable`. If the default method body throws an exception, the handler can let the exception propagate or catch it to apply application policy. Dynamic proxies continue to enforce checked exception rules according to the interface method's `throws` clause; undeclared checked exceptions may be wrapped in `UndeclaredThrowableException` when the client receives the error.

Practical notes:

- Use the exact `proxy` object received from the handler so the default method body executes on the proxy.
- Check `method.isDefault()` before calling `invokeDefault`.
- For zero-argument methods, convert `args == null` to `new Object[0]`.
- Preserve primitive wrappers when forwarding arguments; when constructing results manually, return the matching wrapper.
- Do not return `null` for methods with a primitive return type.
- For `void` methods, focus on side effects and exception handling; there is no return value for the client.

Understanding boxing, unboxing, and `void` values helps handlers forward default methods accurately. When you only need to run the default body, keep the arguments intact and return the result of `InvocationHandler.invokeDefault` directly; only intervene on data types when application policy truly requires it.
