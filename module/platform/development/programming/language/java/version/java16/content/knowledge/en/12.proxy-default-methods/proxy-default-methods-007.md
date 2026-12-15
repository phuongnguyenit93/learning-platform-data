# Inherited and overridden default methods, and impact of interface evolution

Default methods allow an interface to provide a shared implementation. When a class implements an interface or a subinterface extends a superinterface, Java applies resolution rules to determine which body is used. Understanding the precedence order among class methods, more-specific default methods, and independent interfaces helps avoid conflicts when designing APIs.

These default method inheritance and overriding rules continue to apply on modern JDKs. Starting with Java 16, dynamic proxies also provide `InvocationHandler.invokeDefault` so a handler can select and invoke a specific default method within the proxy's interface hierarchy.

## 1. Default methods inherited from a superinterface

A subinterface inherits a default method from a superinterface if it does not declare an overriding method with the same signature.

```java
public interface BaseMessage {
    default String message() {
        return "Message from Base";
    }
}

public interface UserMessage extends BaseMessage {
    // Inherits message() from BaseMessage.
}

public class UserMessageImpl implements UserMessage {
    // No need to implement message().
}
```

When invoked:

```java
UserMessage user = new UserMessageImpl();
System.out.println(user.message());
```

Output:

```text
Message from Base
```

The inherited method remains a default method declared by `BaseMessage`. Reflection can be used to determine the declaring interface:

```java
import java.lang.reflect.Method;

Method method = UserMessage.class.getMethod("message");
System.out.println(method.isDefault());
System.out.println(method.getDeclaringClass().getSimpleName());
```

The output is `true` and `BaseMessage`. `getDeclaringClass()` identifies where the method is declared, which is not necessarily the interface type the client uses as a reference.

## 2. Subinterface default method overriding a superinterface method

A subinterface can define a default method with the same signature to replace the inherited behavior. Because the subinterface's method is more specific, it is selected when a class implements the subinterface.

```java
public interface BaseFormatter {
    default String format(String value) {
        return "[" + value + "]";
    }
}

public interface HtmlFormatter extends BaseFormatter {
    @Override
    default String format(String value) {
        return "<strong>" + value + "</strong>";
    }
}

public class HtmlFormatterImpl implements HtmlFormatter {
}
```

Invocation:

```java
HtmlFormatter formatter = new HtmlFormatterImpl();
System.out.println(formatter.format("Java"));
```

Output:

```text
<strong>Java</strong>
```

`HtmlFormatter.format` overrides `BaseFormatter.format`. The `HtmlFormatterImpl` class inherits the new behavior from the subinterface without implementing the method itself.

Use `@Override` when overriding a default method. This annotation lets the compiler verify that the signature actually overrides an inherited method; if the name or parameters are mistyped, the error is caught at compile time.

## 3. A subinterface can remove a default implementation

A subinterface can redeclare a default method as an abstract method. This preserves the method contract while requiring concrete implementing classes to supply the body themselves.

```java
public interface BaseConnection {
    default String state() {
        return "UNKNOWN";
    }
}

public interface ManagedConnection extends BaseConnection {
    @Override
    String state();
}
```

`ManagedConnection` no longer provides a default body for `state()`. A concrete class implementing this interface must define the method:

```java
public class DatabaseConnection implements ManagedConnection {
    @Override
    public String state() {
        return "CONNECTED";
    }
}
```

If a concrete class does not implement `state()`, the compiler reports an error because the class has not fulfilled the abstract contract. This rule is useful when a subinterface wants to force implementations to provide behavior suited to a more specialized context.

## 4. Class methods take precedence over default methods

When a class inherits a matching instance method from a superclass and also implements an interface with a default method of the same signature, the method from the class or superclass takes precedence.

```java
public interface Greeting {
    default String greet() {
        return "Hello from interface";
    }
}

public class BaseService {
    public String greet() {
        return "Hello from superclass";
    }
}

public class GreetingService extends BaseService implements Greeting {
}
```

When invoked:

```java
GreetingService service = new GreetingService();
System.out.println(service.greet());
```

Output:

```text
Hello from superclass
```

This rule is often described as "class wins": a method inherited from a class takes priority over an interface default method. This also applies when the superclass declares an abstract method with the same signature: an interface default method does not automatically fill in an abstract implementation required by the class hierarchy. A concrete subclass must still implement that abstract method.

## 5. Two independent interfaces declaring the same default method

If a class implements two independent interfaces and both provide default methods with matching signatures, the compiler cannot choose a body automatically. The class must override the method to resolve the conflict.

```java
public interface JsonLabel {
    default String label() {
        return "JSON";
    }
}

public interface XmlLabel {
    default String label() {
        return "XML";
    }
}
```

The implementing class must make a choice:

```java
public class DocumentLabel implements JsonLabel, XmlLabel {
    @Override
    public String label() {
        return JsonLabel.super.label();
    }
}
```

`JsonLabel.super.label()` directly invokes the default method body of the specified interface. The class can also call `XmlLabel.super.label()` or combine the results of both according to business logic.

The `InterfaceName.super.method()` syntax is used to invoke the default method of a valid direct superinterface of the current class or interface. It makes the choice explicit when multiple default bodies could apply.

## 6. Precedence order when resolving implementations

The following table summarizes the common cases:

| Situation | Outcome |
|---|---|
| Subinterface does not override superinterface's default method | Inherits the default method from the superinterface. |
| Subinterface overrides with a new default method | Uses the more specific subinterface's default method. |
| Subinterface redeclares the method as abstract | Concrete implementations must implement the method themselves. |
| Superclass has an instance method with the same signature | The method from the class hierarchy takes precedence. |
| Two independent interfaces have default methods with the same signature | The implementing class must override to resolve the conflict. |

With multiple interfaces in an inheritance hierarchy, a method declared on a more specific subinterface takes precedence over the corresponding method on a superinterface. When interfaces have no inheritance relationship and provide competing default methods, an explicit implementation in the class is required.

## 7. Impact when interfaces evolve over time

Default methods were introduced into Java so interfaces could add behavior without forcing every existing implementing class to be rewritten immediately. Still, interface changes must be evaluated for source compatibility, binary compatibility, and runtime behavior.

### Adding a new default method

Suppose the first version of an API has:

```java
public interface Report {
    String title();
}
```

An application already has an implementing class:

```java
public class MonthlyReport implements Report {
    @Override
    public String title() {
        return "Monthly";
    }
}
```

A later version adds a default method:

```java
public interface Report {
    String title();

    default String format() {
        return "Plain text";
    }
}
```

`MonthlyReport` can inherit `format()` without modifying its source code. This is a major compatibility benefit of default methods when extending interfaces already implemented by many classes.

### Adding a default method can introduce conflicts

Suppose a class already implements two independent interfaces. Initially only one interface has a default `label()` method. Later, a new version of the other interface also adds a default method with the same signature. When recompiled, the class can encounter a conflict and must override to choose the behavior. With older compiled binaries running against the new interface version, method resolution when competing concrete default methods exist can fail at runtime with `IncompatibleClassChangeError`.

Therefore, adding a default method generally makes extending an interface more compatible than adding an abstract method, but it does not mean every change is safe across all inheritance hierarchies.

### Adding an abstract method

If a new version adds an abstract method to an interface, implementing classes must provide that method for source code to recompile successfully. Older binaries lacking the implementation can still load, but when a call reaches the unimplemented method, the runtime can throw `AbstractMethodError`.

### Changing the body of an existing default method

Modifying a default method's body typically does not change the interface's binary signature, but it can alter the behavior of classes inheriting it. Implementations that do not override the method will pick up the new behavior when running with the new interface version. This is a behavioral change that should be tested as an API change.

### Converting a default method to abstract

Removing the `default` body and making the method abstract changes the requirements on implementations. Source code must be updated; older binaries without a corresponding implementation can encounter `AbstractMethodError` when the method is called. This should not be treated as a routine compatible change.

## 8. Interaction with dynamic proxies

Dynamic proxies dispatch calls to `InvocationHandler`, so default method selection must be considered separately from ordinary class inheritance rules.

When a proxy implements multiple interfaces with duplicate method signatures, the order of interfaces passed to `Proxy.newProxyInstance` affects the `Method` object passed to the handler. Consequently, `method.isDefault()` reflects only the `Method` the handler currently holds; it does not search for matching default methods in the remaining interfaces.

To select a specific default method, the handler can retrieve `Method` from the desired interface and call `InvocationHandler.invokeDefault`:

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

Method selected = Report.class.getMethod("format");

InvocationHandler handler = (proxy, method, args) -> {
    if (method.getName().equals("format")
            && method.getParameterCount() == 0) {
        return InvocationHandler.invokeDefault(
                proxy,
                selected,
                args == null ? new Object[0] : args);
    }
    throw new UnsupportedOperationException(method.toString());
};
```

`Report` must belong to the interface hierarchy implemented by the proxy, and `selected` must be a valid default method. The `invokeDefault` API has been available since Java 16. If a proxy uses multiple interfaces, the handler should define an explicit selection policy rather than implicitly depending on interface order.

## 9. Guidelines for designing interfaces with default methods

- Only add a default method when there is a reasonable default behavior for most existing implementations.
- Choose method names that avoid colliding with common methods implementations might already declare.
- Inspect superinterfaces and interfaces commonly implemented together to detect default methods with matching signatures.
- Use `@Override` when replacing a default method; use `InterfaceName.super.method()` when you need to explicitly select a body from a direct superinterface.
- When releasing a new API version, test direct implementing classes, classes extending a superclass, and classes implementing multiple interfaces.
- Evaluate source compatibility, binary compatibility, and behavioral changes separately; adding `default` reduces the effort to update implementations, though it does not eliminate all conflicts.

Understanding inheritance, overriding, and conflict rules makes default methods a stable tool for interface evolution. When an API changes, inspect the entire related interface and class hierarchy to ensure implementations continue selecting the right behavior on modern JDKs.
