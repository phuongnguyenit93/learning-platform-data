# Reusing Logic Within an Interface Using Private Methods

Since Java 9, interfaces can declare `private` and `private static` methods. These methods allow multiple methods within the same interface to share a block of processing without exposing helper functions in the public API.

This mechanism remains supported in modern Java versions. The module's Special Note requires using only knowledge applicable today; private interface methods meet that requirement. They are especially useful when an interface has multiple `default` methods or `static` methods that need the same data normalization, condition checks, or message construction.

## 1. Why Are Private Methods Needed in Interfaces?

An interface can contain methods with bodies, such as:

- **Abstract method:** declares behavior that implementing classes must provide.
- **Default method:** an instance method with a body, inherited by implementing classes if not overridden.
- **Static method:** a method belonging to the interface itself, called via the interface name.

When multiple methods with bodies need to share a piece of logic, repeating that code in each method makes modification and testing harder. If you turn that piece of logic into a public method, it becomes part of the API that implementing classes and callers can see.

Private methods solve this exact scope: keeping shared logic inside the interface so the interface's public methods can call it when needed.

For example, two default methods can share a name-normalization function. Another static method can use private static helpers to normalize and validate currency codes.

## 2. Two Forms of Private Methods

Java 9 added two forms:

### Private instance method

```java
private String normalize(String value) {
    return value.trim();
}
```

This method belongs to the instance context of the interface. It can be called from default methods or other private instance methods within the same interface. It cannot be called directly from a static method because a static method has no instance on which to invoke it.

### Private static method

```java
private static String normalizeCode(String value) {
    return value.trim().toUpperCase(Locale.ROOT);
}
```

This method belongs to the interface and requires no object. It can be called from static methods, default methods, or other private methods within the same interface.

| Form | Declaration | Common call context |
|---|---|---|
| Private instance | `private ReturnType helper(...)` | Default methods and private instance methods |
| Private static | `private static ReturnType helper(...)` | Static methods, default methods, and private methods |

Both forms must have a body. A private method in an interface is not an abstract method.

## 3. Complete Example: Multiple Methods Sharing Logic

Create the file `InterfaceLogicReuseDemo.java`:

```java
import java.util.Locale;

interface OrderText {
    default String displayName(String input) {
        return normalizeRequired(input, "name");
    }

    default String displayCode(String input) {
        return normalizeRequired(input, "code")
                .toUpperCase(Locale.ROOT);
    }

    static boolean supportsCurrency(String input) {
        return isSupportedCurrency(normalizeCurrency(input));
    }

    // Shared by default methods.
    private String normalizeRequired(String value, String field) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    field + " must not be blank");
        }

        return value.trim().replaceAll("\\s+", " ");
    }

    // Shared within the static processing group.
    private static String normalizeCurrency(String value) {
        return value == null
                ? ""
                : value.trim().toUpperCase(Locale.ROOT);
    }

    private static boolean isSupportedCurrency(String value) {
        return value.equals("VND")
                || value.equals("USD")
                || value.equals("EUR");
    }
}

class PurchaseOrder implements OrderText {
}

public class InterfaceLogicReuseDemo {
    public static void main(String[] args) {
        PurchaseOrder order = new PurchaseOrder();

        System.out.println(
                order.displayName("  Nguyen   An  "));
        System.out.println(
                order.displayCode(" po-2026 "));
        System.out.println(
                OrderText.supportsCurrency(" vnd "));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac InterfaceLogicReuseDemo.java
java InterfaceLogicReuseDemo
```

Output:

```text
Nguyen An
PO-2026
true
```

In the example:

1. `displayName()` and `displayCode()` are two public default methods that both call the private instance method `normalizeRequired()`.
2. `supportsCurrency()` is a public static method that calls two private static helpers to normalize and validate the currency code.
3. `PurchaseOrder` only needs to implement the interface. It inherits both default methods, but cannot see and cannot directly call the private helpers.
4. API users call `order.displayName(...)` or `OrderText.supportsCurrency(...)`; the normalization details remain inside the interface.

The example uses `String.trim().isEmpty()` and `String.trim()`, which are APIs available since Java 11. Private interface method syntax was introduced in Java 9 and continues to work in modern JDKs.

## 4. Access Rules and Limitations

Private methods in interfaces follow several important rules:

- Only code inside the interface that declares the private method can call it.
- Implementing classes do not inherit a private method and cannot override it.
- A private method is not a public member of the API; callers using an object or the interface name cannot access it.
- A private instance method must be called in an instance context, such as from a default method.
- A private static method cannot directly access instance state; it is suited for logic that does not depend on an object.
- A private method must have a body. Do not declare a private abstract method.
- Do not combine `private` with `default`; a default method is a public instance method.
- Interfaces do not use `protected` or package-private scope for helper methods. When encapsulating internal logic in an interface, use `private`.

`default` methods remain public instance methods. Implementing classes can override them as needed. Static methods belonging to an interface are called using the interface name, such as `OrderText.supportsCurrency(...)`; an interface static method does not become an inherited static method of the implementing class.

## 5. When Should You Use Private Methods?

Use a private method when the logic:

- Is shared by multiple default methods in the same interface.
- Is shared by multiple static methods in the same interface.
- Is an internal validation or normalization step that should not become part of the public contract.
- Makes public methods shorter and expresses intent more clearly.

For example, a notification-handling interface might have multiple default methods such as sending a success notification, sending a warning, or sending a failure notification. Those methods can share a private helper to normalize content. An identifier-management interface can use a private static helper to normalize codes before multiple static methods validate formats.

Do not move every piece of logic into private methods just to split code up. If logic is used only once and extracting it makes the flow harder to understand, keeping it in the main method can be clearer.

## 6. When Should Logic Be Placed Outside the Interface?

Private methods only reuse logic **within a single interface**. If multiple interfaces or multiple independent classes need to share the same business rule, consider:

- A utility class with a clear responsibility.
- A service injected into the components that need it.
- Composition to combine behaviors instead of relying on one large interface.

Do not use private interface methods as a place to house a complex processing system or logic that needs to be accessed by many components outside the interface. Proper scoping keeps the API stable and easy to understand.

## 7. Relationship to Default Methods and Inheritance Conflicts

Private methods do not resolve conflicts between default methods. If a class implements two interfaces that have default methods with the same signature, that class must still resolve the conflict by overriding the corresponding method.

```java
interface Printable {
    default void print() {
        System.out.println("Printable");
    }
}

interface Loggable {
    default void print() {
        System.out.println("Loggable");
    }
}

class Report implements Printable, Loggable {
    @Override
    public void print() {
        Printable.super.print();
        Loggable.super.print();
    }
}
```

Private helpers only help organize code inside each individual interface. They do not change Java's default method resolution rules.

## 8. Common Mistakes

- **Calling a private method from an implementing class:** invalid because the method is not inherited and is scoped only to the declaring interface.
- **Calling a private instance method from a static method:** invalid because a static method has no instance. If the logic does not need instance state, convert the helper to private static.
- **Marking a helper as default:** default methods are public instance API; use `private` for internal helpers.
- **Declaring a private method without a body:** private methods in an interface must have an implementation.
- **Putting logic shared across multiple interfaces into one private helper:** a private helper cannot be called by another interface. Move shared logic to an appropriate class or service.
- **Confusing a private helper with a required implementation method:** implementing classes only have to provide abstract methods; private helpers are internal details of the interface.

## 9. Design Checklist

Before adding a private method to an interface, check:

1. Is the logic genuinely shared by at least two methods within the same interface?
2. Is the logic an internal detail that does not need to appear in the public API?
3. Should it be private instance or private static based on whether the logic needs an instance context?
4. Does the helper's name express a single small, clear responsibility?
5. Should the logic be moved to a class/service because it needs to be shared outside the interface?
6. Do the public default methods remain easy to understand and maintain a stable contract?

Private interface methods are a code-organization tool added in Java 9 and continue to fit modern interface design. Using private instance methods for logic needing an instance context, private static methods for instance-independent logic, and keeping helpers in the right interface enables internal reuse without expanding the public API.
