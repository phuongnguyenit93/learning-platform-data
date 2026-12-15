# Identifying default methods with Method.isDefault

Java reflection provides `Method.isDefault()` to determine whether a `Method` object represents a default method declared in an interface. This API has been available since Java 8 and remains supported on modern JDKs.

In a dynamic proxy, `InvocationHandler` receives a `Method` object for each call dispatched to the handler. Checking `method.isDefault()` helps the handler recognize that the call corresponds to a default method. Starting with Java 16, the handler can invoke that method body using `InvocationHandler.invokeDefault`.

Two things must be distinguished: `isDefault()` only identifies the kind of method described by `Method`; it does not execute the method body. How execution happens depends on the context, especially when the method is invoked through a dynamic proxy.

## 1. Default methods in interfaces

A default method is an instance method declared in an interface with the `default` keyword and a method body. It allows an interface to add shared behavior while continuing to support existing implementing classes.

```java
public interface UserView {
    String userName();

    default String displayName() {
        return "User: " + userName();
    }

    static String viewType() {
        return "USER";
    }
}
```

In the interface above:

- `userName()` is an abstract method with no body.
- `displayName()` is a default method because it is declared with `default` and has a body.
- `viewType()` is a `static` interface method, not a default method.

A class implementing `UserView` can inherit the `displayName()` body or override that method. `static` methods are called through the interface name, not through an implementing object.

## 2. Using Method.isDefault for identification

`Class.getMethod` returns a `Method` object describing a public method by name and parameter types. You can then call `isDefault()` to check it:

```java
import java.lang.reflect.Method;

public class DefaultMethodReflectionDemo {
    public static void main(String[] args) throws NoSuchMethodException {
        Method displayName = UserView.class.getMethod("displayName");
        Method userName = UserView.class.getMethod("userName");
        Method viewType = UserView.class.getMethod("viewType");

        System.out.println(displayName.isDefault()); // true
        System.out.println(userName.isDefault());    // false
        System.out.println(viewType.isDefault());    // false
    }
}
```

Output:

```text
true
false
false
```

`isDefault()` returns `true` when the `Method` object represents a default method of an interface. Abstract methods and `static` methods are not default methods, so it returns `false`.

This API has been available since Java 8. If you only need to identify default methods, there is no need to infer it by combining `Modifier.isAbstract`, `Modifier.isStatic`, or checking method names. Those approaches cannot accurately replace the semantics provided by `Method.isDefault()`.

## 3. Listing default methods of an interface

You can use `Class.getMethods()` to iterate over the public methods declared or inherited by an interface, and filter them with `isDefault()`:

```java
import java.lang.reflect.Method;

public static void printDefaultMethods(Class<?> type) {
    for (Method method : type.getMethods()) {
        if (method.isDefault()) {
            System.out.println(
                    method.getDeclaringClass().getSimpleName()
                            + "#" + method.getName());
        }
    }
}
```

`getMethods()` includes public methods inherited from superinterfaces. By contrast, `getDeclaredMethods()` returns only methods declared directly on the type being inspected; it does not automatically list methods inherited from superinterfaces.

For example:

```java
public interface BaseView {
    default String category() {
        return "base";
    }
}

public interface DetailedView extends BaseView {
    default String description() {
        return "details";
    }
}
```

When iterating over `DetailedView.class.getMethods()`, you can receive both `description()` and `category()`. For `category()`, `method.getDeclaringClass()` is `BaseView`, because that is the interface that actually declares the method. This property is useful when you need to know which interface in an inheritance hierarchy a default method comes from.

## 4. Using isDefault in InvocationHandler

When a method is called on a dynamic proxy, the JDK dispatches the call to `InvocationHandler.invoke`. The `method` parameter identifies the corresponding method. The handler can check `isDefault()` to branch between default methods and regular business methods.

The following example uses Java 16 or later to run the default method body on the proxy:

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;

public class ProxyDefaultDetectionDemo {
    public interface UserView {
        String userName();

        default String displayName() {
            return "User: " + userName();
        }
    }

    public static void main(String[] args) {
        InvocationHandler handler = (proxy, method, arguments) -> {
            if (method.isDefault()) {
                Object[] actualArguments = arguments == null
                        ? new Object[0]
                        : arguments;
                return InvocationHandler.invokeDefault(
                        proxy, method, actualArguments);
            }

            if (method.getName().equals("userName")
                    && method.getParameterCount() == 0) {
                return "An";
            }

            throw new UnsupportedOperationException(method.toString());
        };

        UserView user = (UserView) Proxy.newProxyInstance(
                UserView.class.getClassLoader(),
                new Class<?>[]{UserView.class},
                handler);

        System.out.println(user.displayName());
    }
}
```

Output:

```text
User: An
```

Processing flow:

1. The client calls `user.displayName()` on the proxy.
2. The handler receives the `Method` describing `displayName`; `method.isDefault()` returns `true`.
3. `InvocationHandler.invokeDefault` executes the default method body with the proxy as the receiver object.
4. Inside `displayName`, the `userName()` call goes through the proxy and returns to the handler.
5. `userName()` is an abstract method, so `isDefault()` returns `false`; the handler processes it and returns `"An"`.

`InvocationHandler.invokeDefault` was added in Java 16. Therefore, `Method.isDefault()` can be used from Java 8 for identification, whereas examples that invoke default methods via this standard API require JDK 16 or later.

## 5. Inherited default methods and overridden methods

A default method can be inherited from a superinterface. When retrieving the method through a subinterface, `Method.getDeclaringClass()` tells you the interface that declares that method.

```java
public interface BaseStatus {
    default String status() {
        return "BASE";
    }
}

public interface CurrentStatus extends BaseStatus {
    // Inherits status() from BaseStatus.
}
```

Check:

```java
import java.lang.reflect.Method;

Method status = CurrentStatus.class.getMethod("status");

System.out.println(status.isDefault());
System.out.println(status.getDeclaringClass().getSimpleName());
```

Output:

```text
true
BaseStatus
```

If the subinterface overrides the default method, the `Method` obtained from the subinterface describes the declaration in the subinterface:

```java
public interface CurrentStatus extends BaseStatus {
    @Override
    default String status() {
        return "CURRENT";
    }
}
```

In that case, `CurrentStatus.class.getMethod("status").getDeclaringClass()` returns `CurrentStatus`, and `isDefault()` is still `true`.

Inside a handler, `isDefault()` tells you whether the dispatched method is a default method; `getDeclaringClass()` tells you which interface declared it. If a proxy implements multiple interfaces with duplicate method signatures, the dynamic proxy's rule for selecting `Method` also depends on the interface order when creating the proxy. Do not rely on the method name alone to infer the originating interface.

## 6. isDefault does not mean executing the default method

`Method.isDefault()` only answers a question about a `Method` object. It does not invoke the method and does not dictate that every call on an arbitrary object will run the default method body.

For example, a class can override a default method:

```java
public class CustomStatus implements BaseStatus {
    @Override
    public String status() {
        return "CUSTOM";
    }
}
```

The following two `Method` objects describe two different declarations:

```java
import java.lang.reflect.Method;

Method interfaceMethod = BaseStatus.class.getMethod("status");
Method classMethod = CustomStatus.class.getMethod("status");

System.out.println(interfaceMethod.isDefault()); // true
System.out.println(classMethod.isDefault());     // false
```

`interfaceMethod` represents the default method declared in the interface. `classMethod` represents the concrete method overridden by the class. When calling `status()` on a `CustomStatus` instance, Java executes the class's override.

With dynamic proxies, if the handler wants to execute a default method body, use `InvocationHandler.invokeDefault(proxy, method, args)` on Java 16 and later. Do not use `method.invoke(proxy, args)` as a substitute: that reflection call invokes the method on the proxy again, which can route back to the handler and cause infinite recursion.

## 7. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| `isDefault()` returning `true` means the method has already run. | This is only a metadata check; to invoke it, you must perform a call appropriate for the context. |
| Any non-abstract method must be a default method. | Interface `static` methods and concrete class methods are also non-abstract, yet they are not default methods. |
| A `static` method in an interface is a default method. | `static` methods are called through the interface and `isDefault()` returns `false`. |
| An inherited default method is always declared in the subinterface. | `getDeclaringClass()` indicates the interface that actually declares the method; it may be a superinterface. |
| `isDefault()` is a new API in Java 16. | `Method.isDefault()` has been available since Java 8; the Java 16 API related to invoking default methods on proxies is `InvocationHandler.invokeDefault`. |

## 8. When to use it

`Method.isDefault()` is useful in the following situations:

- Building an `InvocationHandler` that needs to distinguish default methods from abstract methods.
- Inspecting or listing default behaviors declared in an interface and its superinterfaces.
- Writing frameworks or libraries that use reflection to analyze interface contracts.
- Identifying the declaring interface of a method by combining `isDefault()` with `getDeclaringClass()`.

When working with dynamic proxies on modern JDKs, use `method.isDefault()` to identify default methods and `InvocationHandler.invokeDefault` to invoke their bodies when needed. This approach relies on Java's public reflection and proxy APIs without depending on JDK internal access workarounds.
