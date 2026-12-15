# Private Static Methods and Call Contexts in Interfaces

## Objectives

After this lesson, you will be able to:

- Explain why an interface needs **private static** methods.
- Distinguish **private static** methods from regular **private** methods and public **static** methods.
- Identify which methods can call a helper in each context: static, default, and instance.
- Understand access scope, inheritability, and dispatch of private methods in interfaces.
- Write and run a Java 17 example that uses private static helpers properly.

## 1. Why Do Interfaces Have Private Static Methods?

Since Java 9, interfaces are allowed to declare private methods, including the private static form. This capability allows public static and default methods to share internal processing without duplicating code or turning the helper into a public API.

An interface can expose multiple entry points:

- A public static method is an API called via the interface name.
- A default method is instance behavior that implementing classes receive.
- A private static method is a shared helper, not an external API.
- A private instance method is a helper that requires an object context.

For example, an interface may normalize strings in both static methods and default methods. Null checking and whitespace normalization can be placed in a private static method so both processing flows use it together.

## 2. Syntax and Rules

Basic syntax:

~~~java
interface TextPolicy {
    private static String normalizeSpaces(String value) {
        return value.strip().replaceAll("\\s+", " ");
    }
}
~~~

Rules to remember:

1. **Private interface methods exist since Java 9.** When compiling, the source level must be Java 9 or higher. The examples in this lesson use Java 17.
2. **The method must have a body.** A private method in an interface cannot be abstract. The private static form must also have an implementation.
3. **Private restricts access.** Only code inside the interface declaring the method can call that helper. Implementing classes, external callers, and subinterfaces cannot call it directly.
4. **Static binds the method to the interface.** A private static method has no receiver object, cannot use **this** or **super**, and cannot directly access instance members.
5. **Not inherited or overridden.** A private method is not inherited by implementing classes or subinterfaces, so it does not participate in polymorphic dispatch.
6. **Can be overloaded.** Multiple private static methods can be declared with the same name if their parameter lists differ, following standard Java overloading rules.
7. **Can be called from multiple methods in the same interface.** A private static method can be called from a public static method, a default method, a private instance method, or another private static method of that same interface.

**private static** combines two independent meanings:

- **private**: restricts where calls are allowed from.
- **static**: the method needs no instance and has no **this**.

Therefore, a private static helper is suited for shared processing that does not need an object's state.

## 3. Call Context Determines Usage

### 3.1. From a static method in the same interface

A static method can call a private static helper directly:

~~~java
interface TextPolicy {
    static String normalize(String raw) {
        return normalizeSpaces(requireText(raw));
    }

    private static String requireText(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("raw must not be null");
        }
        return raw;
    }

    private static String normalizeSpaces(String value) {
        return value.strip().replaceAll("\\s+", " ");
    }
}
~~~

Here, **normalize** is the public entry point. The two private static methods solely serve internal processing.

External code calls the API using the interface name:

~~~java
String result = TextPolicy.normalize("  Java   17  ");
~~~

The result is **Java 17**.

### 3.2. From a default method or private instance method

A default method has an instance context, so it can call a private instance helper. A private instance helper can still call a private static helper because static helpers do not need a receiver.

~~~java
interface TextPolicy {
    default String toDisplayText(String raw) {
        return "[" + clean(raw) + "]";
    }

    private String clean(String raw) {
        return normalizeSpaces(requireText(raw));
    }

    private static String requireText(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("raw must not be null");
        }
        return raw;
    }

    private static String normalizeSpaces(String value) {
        return value.strip().replaceAll("\\s+", " ");
    }
}
~~~

Call flow:

1. Code calls **toDisplayText** on an instance implementing the interface.
2. The default method calls the private instance method **clean**.
3. **clean** calls the two private static helpers to validate and normalize the data.
4. The result is returned to the default method.

This organization keeps shared processing inside the interface while allowing the instance helper to still use object context if needed.

### 3.3. From outside the interface or an implementing class

Private static helpers are not externally accessible API members. The following calls are invalid:

~~~java
TextPolicy.requireText("Java");       // Error: private method
BasicTextPolicy.requireText("Java");  // Error: method is not inherited
~~~

An implementing class only uses the methods the interface exposes publicly, such as default methods. It cannot call or override private helpers.

For a public static method of an interface, use the interface name:

~~~java
TextPolicy.normalize("  Java   17  ");
~~~

Static methods declared in an interface are not inherited like instance methods. Therefore, call them through the interface that declared the method, not through the name of an implementing class.

## 4. Complete Runnable Example

Create the file **PrivateStaticInterfaceDemo.java**:

~~~java
interface TextPolicy {

    // Public API at the interface level.
    static String normalize(String raw) {
        return normalizeSpaces(requireText(raw));
    }

    // Instance behavior received by implementing classes.
    default String toDisplayText(String raw) {
        return "[" + clean(raw) + "]";
    }

    // Instance helper: only callable inside TextPolicy.
    private String clean(String raw) {
        return normalizeSpaces(requireText(raw));
    }

    // Static helper: does not depend on an instance.
    private static String requireText(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("raw must not be null");
        }
        return raw;
    }

    // Usable from both static and instance methods in the interface.
    private static String normalizeSpaces(String value) {
        return value.strip().replaceAll("\\s+", " ");
    }
}

final class BasicTextPolicy implements TextPolicy {
    // No need to re-implement the default method.
}

public class PrivateStaticInterfaceDemo {

    public static void main(String[] args) {
        String normalized = TextPolicy.normalize("  Java   9  ");

        TextPolicy policy = new BasicTextPolicy();
        String displayText = policy.toDisplayText("  private   static  ");

        System.out.println(normalized);
        System.out.println(displayText);
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 PrivateStaticInterfaceDemo.java
java PrivateStaticInterfaceDemo
~~~

Exact output:

~~~text
Java 9
[private static]
~~~

What to observe:

- **TextPolicy.normalize** is called via the interface name and invokes two private static helpers.
- **toDisplayText** is a default method, so it is called on the instance **policy**.
- **toDisplayText** calls the private instance helper **clean**.
- **clean** in turn calls the private static helpers.
- **BasicTextPolicy** does not see and does not need to implement the private helpers.

## 5. Distinguishing Method Kinds

| Method kind | Has instance receiver? | Where callable | Inherited by implementing class? |
|---|---|---|---|
| **public static** in interface | No | Outside via interface name; inside the interface | No |
| **private static** in interface | No | Only inside the interface declaring it | No |
| **default** in interface | Yes | Via instance; used by code in the interface | Yes |
| **private** instance in interface | Yes | Only inside the interface declaring it | No |

The key point is that static and private solve two different problems. Static specifies that a method does not depend on an instance; private specifies that a method must not be used as an external API.

## 6. Common Pitfalls

### Calling a private helper from an implementing class

You cannot call a private static helper using the interface name or implementing class name from external code. Private access still applies even though the method is static.

### Confusing interface static methods with class static methods

Static methods in an interface are not inherited by implementing classes. If the API is **TextPolicy.normalize**, call **TextPolicy.normalize(...)**. Do not assume **BasicTextPolicy.normalize(...)** exists.

### Calling a private instance method from a static context

Static methods have no **this**, so they cannot call private instance helpers directly. If processing requires instance data, keep it in a default/instance method or pass an appropriate object into a static helper.

### Using private static for processing that needs instance state

A private static method cannot read instance state directly. If the logic needs to call instance methods or needs an object context, use a private instance method.

### Making a helper public just for internal reuse

If a helper only serves methods of a single interface, making it public unnecessarily expands the API. Private static keeps the helper internal and allows changing the implementation without forcing callers to depend on that helper.

## 7. When Should You Use Them?

Use **private static** when:

- Multiple methods in the same interface need a shared block of processing.
- The helper logic does not depend on an instance.
- You do not want to expose the helper as part of the API.
- You need to break down a static method or default method so code is easier to read and maintain.

Use **private instance** when the helper needs an instance context or needs to call other instance behaviors of the interface.

Use **public static** when the method is genuinely an interface-level API that external code needs to call.

There is no need to create a private static method for a simple expression that appears only once if extracting it makes the code harder to read. The goal is to set proper boundaries for responsibility and access.

## 8. Checklist

- [ ] Project uses Java 9 or later.
- [ ] Private static method has a body.
- [ ] Helper is only called from within the interface declaring it.
- [ ] Static helper does not use **this**, **super**, or directly access instance members.
- [ ] External callers use the interface's public API.
- [ ] Do not assume private/static interface methods are inherited by implementing classes.
- [ ] Use a private instance method when logic genuinely needs an instance context.
