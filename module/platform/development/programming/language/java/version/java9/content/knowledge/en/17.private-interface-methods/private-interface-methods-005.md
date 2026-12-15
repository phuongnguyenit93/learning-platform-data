# Non-Inheritance and Non-Overriding Rules for Private Interface Methods

In Java, **a private method of an interface is an internal method belonging to the interface that declares it**. Since Java 9, an interface can declare private instance methods and private static methods with bodies. These methods help consolidate shared processing inside default methods or static methods without expanding the public API.

The core rule is: **private methods are not inherited and cannot be overridden**. Implementing classes or subinterfaces do not receive that private method as a callable member; if they declare a method with the same name and signature, it is an independent declaration.

## 1. Access Scope of Private Methods

A private method can only be called from code belonging to the interface that declares it. Code outside the interface cannot call this helper through an interface-typed reference variable, even when the actual object is an implementing class.

For example, if an interface declares a private method named `normalizeInternal`, default methods and other private methods in that same interface can use it. An implementing class cannot call `normalizeInternal` as an inherited method, and a subinterface cannot call it as a member of the parent interface.

A private method is not part of the contract that implementing classes must provide. Nor is it a public API for external code to depend on.

## 2. Why Are Private Methods Not Inherited?

In Java, private members belong solely to the declaration scope of their enclosing type. The inheritance mechanism does not pass a parent interface's private methods down to subinterfaces or implementing classes.

This has three consequences:

- Implementing classes do not receive the private method as an inherited method.
- Subinterfaces do not receive the parent interface's private method and cannot call that helper directly.
- Private methods do not participate in the set of methods Java uses to determine overriding or to resolve conflicts between default methods.

A class can still declare its own public or package-private method with the same name and parameters as the interface's private helper. The class's method is its own member; it does not override the private helper. Similarly, a subinterface can declare its own method with the same signature as a parent interface's private helper. The two declarations have no overriding relationship with each other.

A call to the helper inside a default method of the parent interface remains bound to the private method declared in the parent interface. A method with the same name in an implementing class does not replace that call.

## 3. Two Forms of Private Methods

| Form | Where callable | Usage |
|---|---|---|
| Private instance method | From default methods or private instance methods in the same interface | Extract processing that needs an instance context |
| Private static method | From static methods, default methods, or other private methods in the same interface | Extract processing that does not need an instance |

Both forms have bodies, are used only internally within the interface declaring them, are not inherited, and are not overridden.

A private instance method cannot be called directly from a static method because a static context has no instance of the interface. A private static method does not depend on an instance, so it can be called from both static methods and instance methods in the same interface.

## 4. Runnable Example: Same-Signature Method Does Not Override a Private Helper

Create the file **InterfacePrivateMethodsDemo.java**:

~~~java
import java.util.Locale;

interface TextRules {
    default String displayName(String raw) {
        String value = trimToNull(raw);
        return value == null ? "(unknown)" : collapseWhitespace(value);
    }

    static String normalizeKey(String raw) {
        return requireNonBlank(raw).toUpperCase(Locale.ROOT);
    }

    private String trimToNull(String value) {
        if (value == null) {
            return null;
        }

        String trimmed = value.strip();
        return trimmed.isEmpty() ? null : trimmed;
    }

    private String collapseWhitespace(String value) {
        return value.replaceAll("\\s+", " ");
    }

    private static String requireNonBlank(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value must not be blank");
        }

        return value.strip();
    }
}

final class CustomTextRules implements TextRules {
    // This method is independent; it does not override TextRules's private helper.
    public String trimToNull(String value) {
        return "class:" + value;
    }
}

public class InterfacePrivateMethodsDemo {
    public static void main(String[] args) {
        TextRules contract = new CustomTextRules();

        System.out.println(contract.displayName("  Java   9  "));
        System.out.println(TextRules.normalizeKey(" java-9 "));

        CustomTextRules implementation = (CustomTextRules) contract;
        System.out.println(implementation.trimToNull("Java"));
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac InterfacePrivateMethodsDemo.java
java InterfacePrivateMethodsDemo
~~~

Stdout output:

~~~text
Java 9
JAVA-9
class:Java
~~~

Explanation:

1. `displayName` is a default method of `TextRules`. The calls to `trimToNull` and `collapseWhitespace` inside it use the two private instance methods declared by `TextRules` itself.
2. `normalizeKey` is a static method. It uses the private static helper `requireNonBlank` to validate and normalize the input.
3. `CustomTextRules` declares its own public method named `trimToNull`. This method does not override the interface's private helper. Therefore, the call from `displayName` still uses the logic in `TextRules`, while the call through the `CustomTextRules`-typed variable uses the class's public method.

If you change the reference type to `TextRules`, external code still cannot call the private helper. Having a same-named public method in the class does not make the private helper a member of the interface type.

## 5. Declaration Restrictions

A private method in an interface must have a body. Rules to remember:

- You can declare a private instance method or a private static method.
- You cannot combine `private` with `abstract`, because an abstract method has no body.
- You cannot combine `private` with `default`; a default method is a method provided to implementing types, whereas a private method is only an internal helper.
- Do not declare conflicting access levels together, such as `public private` or `protected private`.
- Implementing classes have no obligation to implement private methods and cannot call those helpers through the interface.

A method with the same signature in a class can only override a method that can be inherited and overridden. An interface's private helper does not meet this condition. Therefore, adding `@Override` to a method that only matches the signature of a private helper is invalid, unless that method simultaneously overrides another accessible and inheritable member.

## 6. When Should You Use Them?

Use a private instance method when multiple default methods in the same interface need to share a block of processing that has an instance context. Use a private static method when multiple static or instance methods need a common utility function that does not depend on instance state.

Examples of processing suited to extract into helpers:

- Validating input and normalizing strings.
- Concatenating or formatting a piece of data shared across multiple default methods.
- Breaking down an internal algorithm so default methods are easier to read.
- Sharing validation rules across static methods of an interface.

Do not use a private method if implementing classes need to call or replace that behavior. When multiple external types need to share a capability, design it as an API with an appropriate access scope or move the logic to a separate utility component.

## 7. Common Misconceptions

**Assuming an implementing class can call an interface's private helper**

You cannot call that helper through an interface-typed reference variable. Private methods are not inherited, so they do not appear in the interface's public contract.

**Assuming a same-named method in a class overrides the private helper**

There is no overriding relationship. Default methods of the interface still call the private helper belonging to that interface. The same-named method in the class is only called when code directly accesses the class's method.

**Using a private method as an extension point for subinterfaces**

Subinterfaces do not inherit private helpers and cannot override them to change how the parent interface's default methods work. If customizable behavior is needed, use a public/default method that fits the contract.

**Declaring a private method without a body**

A private method cannot be abstract. Provide a body for the method.

**Calling a private instance method from a static method**

A static method has no instance on which to call a private instance helper. If the logic does not need an instance, turn the helper into a private static method.

## 8. Compatibility and Checklist

Private methods in interfaces have been supported since Java 9 and remain a valid part of modern Java. The example above uses string APIs available in Java 11 or later and can be run with Java 17+.

Before using them, check:

- The interface needs to share logic among internal methods.
- The helper does not need to be called by implementing classes or subinterfaces.
- The helper has a body and uses the right instance or static form.
- Implementing classes are not expected to override the helper to alter the behavior of default methods.
- The project's Java source/release level supports private methods in interfaces.

Remember: **a private method belongs exclusively to the interface that declares it; it is not inherited, not overridden, and only helps organize implementation logic inside the interface.**
