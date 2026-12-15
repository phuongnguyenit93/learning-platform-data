# Selecting default methods when a proxy implements multiple interfaces

A dynamic proxy can implement multiple interfaces at the same time. If those interfaces declare methods with matching signatures, `InvocationHandler` must determine which implementation to execute. The case where multiple default methods share the same name and parameter type list especially requires explicit handling: the interface order when creating the proxy affects the `Method` object the handler receives, while `InvocationHandler.invokeDefault` lets you select a specific default method belonging to the proxy's interface hierarchy.

This mechanism is supported on modern JDKs. `InvocationHandler.invokeDefault` has been available since Java 16 and is the public API for invoking default method bodies on dynamic proxies.

## 1. A proxy can implement multiple interfaces

`Proxy.newProxyInstance` accepts an array of interfaces. The JDK-generated proxy class implements every interface in that array and dispatches instance method calls to the same `InvocationHandler`.

```java
Object proxy = Proxy.newProxyInstance(
        classLoader,
        new Class<?>[]{FirstService.class, SecondService.class},
        handler);
```

Clients can cast the proxy to any interface in the list. However, if two interfaces declare a method with the same name and parameter types, the handler does not receive direct information telling it which interface-typed variable the client used for the call.

## 2. Method selection rule when signatures collide

When multiple interfaces of a proxy declare a method with the same name and parameter type list, the order of interfaces in the array passed to `Proxy.newProxyInstance` determines which `Method` is passed to `InvocationHandler.invoke`. The JDK uses the method from the first interface in the list that declares that signature.

For example, two interfaces both declare `status()`:

```java
public interface LegacyStatus {
    String status();
}

public interface DefaultStatus {
    default String status() {
        return "READY";
    }
}
```

Create the proxy in this order:

```java
new Class<?>[]{LegacyStatus.class, DefaultStatus.class}
```

When a client calls `status()` on the proxy, the handler receives the `Method` declared by `LegacyStatus`, because that interface comes first. Thus:

```java
method.getDeclaringClass() == LegacyStatus.class
method.isDefault() == false
```

This still holds even if the client calls through a variable of type `DefaultStatus`. The client-side reference type does not change the `Method` that the proxy dispatches to the handler.

This is a common pitfall if the handler relies solely on `method.isDefault()`: a default method from a later interface may not be detected through the `Method` that the handler initially receives.

## 3. Explicitly selecting a default method via the desired interface's Method

If the proxy implements `DefaultStatus`, the handler can obtain the method directly from that interface and pass it to `InvocationHandler.invokeDefault`:

```java
Method selectedDefault = DefaultStatus.class.getMethod("status");

InvocationHandler handler = (proxy, method, args) -> {
    if (method.getName().equals("status")
            && method.getParameterCount() == 0) {
        Object[] actualArgs = args == null ? new Object[0] : args;
        return InvocationHandler.invokeDefault(
                proxy, selectedDefault, actualArgs);
    }

    throw new UnsupportedOperationException(method.toString());
};
```

`selectedDefault` is the default method declared in `DefaultStatus`, and `DefaultStatus` is in the list of interfaces implemented by the proxy. Therefore, the handler can request that default body to run even when the original `Method` in `invoke` came from `LegacyStatus`.

When selecting manually, ensure that:

- The interface declaring the method is implemented by the proxy directly or through inheritance.
- The selected `Method` is genuinely a default method.
- The signature matches the exact overload, including parameter types and order.
- The passed arguments match the selected method.

Do not select a method by name alone when an interface has overloads. Use `getMethod(name, parameterTypes...)` to retrieve the exact signature.

## 4. Complete example: first interface declares abstract, later interface has default

The following example shows that `method.isDefault()` can be `false` even when another interface implemented by the proxy has a default method with the same signature. The handler selects the default method from `DefaultStatus` explicitly.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class MultipleInterfaceDefaultDemo {
    public interface LegacyStatus {
        String status();
    }

    public interface DefaultStatus {
        default String status() {
            return "READY";
        }
    }

    public static void main(String[] args) throws NoSuchMethodException {
        // Retrieve the exact default method from the desired interface.
        Method selectedDefault = DefaultStatus.class.getMethod("status");

        InvocationHandler handler = (proxy, method, arguments) -> {
            System.out.println("Method from: "
                    + method.getDeclaringClass().getSimpleName());
            System.out.println("Received method is default: "
                    + method.isDefault());

            if (method.getName().equals("status")
                    && method.getParameterCount() == 0) {
                Object[] actualArgs = arguments == null
                        ? new Object[0]
                        : arguments;
                return InvocationHandler.invokeDefault(
                        proxy, selectedDefault, actualArgs);
            }

            throw new UnsupportedOperationException(method.toString());
        };

        Object proxy = Proxy.newProxyInstance(
                LegacyStatus.class.getClassLoader(),
                new Class<?>[]{LegacyStatus.class, DefaultStatus.class},
                handler);

        LegacyStatus service = (LegacyStatus) proxy;
        System.out.println("Result: " + service.status());
    }
}
```

Output:

```text
Method from: LegacyStatus
Received method is default: false
Result: READY
```

Even though the `Method` received by the handler describes the abstract method of `LegacyStatus`, the handler can still invoke the `DefaultStatus.status()` body because the proxy implements that interface. The requirement is that `selectedDefault` must be a valid default method belonging to the proxy's interface hierarchy.

## 5. When multiple interfaces all have default methods with matching signatures

Two independent interfaces can also provide two default implementations:

```java
public interface ShortLabel {
    default String label() {
        return "Short";
    }
}

public interface DetailedLabel {
    default String label() {
        return "Detailed";
    }
}
```

A dynamic proxy can implement both interfaces because the proxy class itself defines forwarding methods to the handler. The handler must establish a selection policy, such as always preferring `DetailedLabel`:

```java
Method preferred = DetailedLabel.class.getMethod("label");

InvocationHandler handler = (proxy, method, args) -> {
    if (method.getName().equals("label")
            && method.getParameterCount() == 0) {
        return InvocationHandler.invokeDefault(
                proxy, preferred,
                args == null ? new Object[0] : args);
    }
    throw new UnsupportedOperationException(method.toString());
};
```

If business policy requires choosing `ShortLabel`, simply obtain `ShortLabel.class.getMethod("label")` as `preferred`. Choosing the interface explicitly ensures the result does not depend on the interface order in the proxy array.

## 6. When a subinterface overrides a superinterface's default method

Inheritance relationships also create multiple selectable bodies:

```java
public interface BaseMessage {
    default String message() {
        return "Base";
    }
}

public interface CustomMessage extends BaseMessage {
    @Override
    default String message() {
        return "Custom";
    }
}
```

If a class implements `CustomMessage` directly, Java chooses the more specific implementation, `CustomMessage.message()`. With a dynamic proxy, calls are still dispatched to the handler; the received `Method` describes the matching declaration in the interface hierarchy, and the handler decides which body runs. When you need to explicitly invoke the superinterface's body, the handler can obtain `Method` from `BaseMessage`:

```java
Method baseMethod = BaseMessage.class.getMethod("message");
Object result = InvocationHandler.invokeDefault(
        proxy, baseMethod);
```

`BaseMessage` is a superinterface of the interface implemented by the proxy, so its default method can be selected explicitly. This is useful when you want to retain the original superinterface behavior even though the subinterface provided a different default method.

## 7. Designing a method selection policy

When a proxy implements multiple interfaces, define the default method selection rules inside the handler. Common policies include:

| Situation | Handling policy |
|---|---|
| Only one matching default method exists | Can use the `method` received from the handler if `method.isDefault()` is `true`. |
| First interface declares abstract, later interface has default with same signature | Retrieve `Method` from the interface with the default method and invoke explicitly. |
| Multiple independent interfaces have default methods with the same signature | Pick the preferred interface by business rules, or reject the call if no clear rule exists. |
| Subinterface overrides a superinterface's default method | Use the subinterface's `Method` for the new behavior, or the superinterface's `Method` if the original body is needed. |
| Overloads exist | Select by name together with exact parameter types, not by name alone. |

For proxies shared across multiple threads, the method selection policy should be immutable or properly protected if any mutable configuration state exists. You can prepare `Method` objects ahead of time before creating the handler rather than repeating reflection lookups on every call.

## 8. Requirements and limitations to remember

- `InvocationHandler.invokeDefault` has been available since Java 16; JDK 16 or later is required to use it.
- `proxy` must be the current dynamic proxy instance.
- `method` must represent a default method declared in an interface that the proxy implements directly or inherits.
- Arguments must be compatible with the selected default method's signature.
- For methods with matching names and parameters, the order of interfaces in the proxy creation array affects the initial `Method` passed to the handler.
- `method.isDefault()` checks only the `Method` in hand; it does not search for default methods with matching signatures in other interfaces.

When you need deterministic behavior in a multi-interface proxy, explicitly select the `Method` from the desired interface and call `InvocationHandler.invokeDefault`. This gives the handler exact control over which default method body executes, even when multiple interfaces provide the same signature.
