# Restrictions on Combining `private` with Other Modifiers in Interfaces

In Java, `private` can be used to declare internal methods directly inside an `interface` since Java 9. This rule remains supported in modern Java versions. The scope of this lesson is **interface method modifiers**; rules for fields and classes must not be applied in place of interface methods.

A `private` method in an interface must have a body. It serves only to share logic inside the exact interface that declared it, without becoming an API that implementing classes or subinterfaces can call.

## 1. Two Valid Declaration Forms

### `private` for instance methods

```java
private void validate(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("value must be >= 0");
    }
}
```

This is a private instance method of the interface. Other instance methods in the same interface, such as a `default` method or another `private` instance method, can call it. Because it is not a `static` method, a `static` method cannot call it directly without an appropriate object.

### `private static` for static methods

```java
private static int normalize(int value) {
    return Math.max(value, 0);
}
```

`private static` is a valid combination. This method can be called from other methods in the same interface, including `default` methods, `private` instance methods, and `static` methods. It cannot be called through an implementing object from outside the interface.

Both forms must have a body. You cannot declare a `private` method with only a signature and wait for an implementing class to provide the body.

## 2. Table of Combining `private` with Other Modifiers

| Combined modifier | Valid? | Explanation |
| --- | --- | --- |
| `static` | Yes | Creates a `private static` helper method; the method must have a body. |
| `abstract` | No | An `abstract` method has no body, whereas a `private` method must have a body and is not implemented by implementing classes. |
| `default` | No | `default` declares an instance method with an inherited implementation; a `private` method is an internal member and is not inherited. |
| `public` | No | `public` and `private` are mutually exclusive access levels and cannot be declared together on one method. |
| `protected` | No | Methods declared in an interface cannot use the `protected` access level. |
| `final` | No | `final` is not an allowed modifier for interface method declarations. |
| `synchronized` | No | `synchronized` is not an allowed modifier for interface method declarations. |
| `native` | No | `native` is not allowed for interface methods; a `private` method also requires a Java body. |
| `strictfp` | Syntactically valid, but has no additional effect from Java 17 | Java 17 onward always uses strict floating-point semantics; there is no need to add `strictfp` in modern code. |

Therefore, in modern Java code, the forms to use are `private` and `private static`. `strictfp` may still appear in method syntax, but it does not change computation results from Java 17 onward and should be omitted from new code.

### Why are `private abstract` and `private default` invalid?

- `abstract` describes a method without an implementation yet. Conversely, a `private` method must have a body and cannot be overridden by an implementing class to complete it.
- `default` is an instance method with an implementation inherited by implementing classes. A `private` method is not inherited and cannot be called like a public `default` method.
- `static` does not create that conflict: a `private static` method has a body and is only used within the interface declaring it.

## 3. Access Scope and Inheritance

A `private` method can only be called from code belonging to the interface that declares it. Implementing classes, subinterfaces, and other interfaces cannot call this method, even if they are in the same package.

A `private` method is not inherited and cannot be overridden. If an implementing class declares its own method with the same name and parameters, the method in that class is a separate declaration, not an override of the interface's `private` method. Do not put `@Override` on an interface's `private` method.

For interface methods without `private`, if no access level is written, the method is understood as `public`. Interfaces do not have instance methods with explicitly declared package-private access.

The rules in this section apply to methods. Fields declared in an interface are always `public static final` by Java rules; `private` cannot be used to make an interface field private.

## 4. Runnable Example with Java 17+

The following example uses a `private` instance method to validate input and a `private static` method to compute the discounted price. Two `default` methods share these helpers.

```java
interface DiscountPolicy {
    default int discountedPrice(int price, int percent) {
        validate(price, percent);
        return calculateDiscount(price, percent);
    }

    default int memberPrice(int price) {
        validate(price, 10);
        return calculateDiscount(price, 10);
    }

    private void validate(int price, int percent) {
        if (price < 0) {
            throw new IllegalArgumentException("price must be >= 0");
        }
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException("percent must be between 0 and 100");
        }
    }

    private static int calculateDiscount(int price, int percent) {
        return (int) ((long) price * (100 - percent) / 100);
    }
}

public class Main {
    public static void main(String[] args) {
        DiscountPolicy policy = new DiscountPolicy() {};
        System.out.println(policy.discountedPrice(1000, 20));
        System.out.println(policy.memberPrice(500));
    }
}
```

Save as `Main.java`, then compile and run with JDK 17 or later:

```bash
javac --release 17 Main.java
java Main
```

Output:

```text
800
450
```

`validate` is a `private` instance method called by both `default` methods in the same interface. `calculateDiscount` is a `private static` method, suitable for a calculation that does not need instance state. The class creating the `DiscountPolicy` object can only call the two public `default` methods.

## 5. Common Invalid Declarations

The snippet below merely illustrates invalid declarations; if all of them are placed into an interface, the compiler will report errors:

```java
interface InvalidExamples {
    private abstract void missingBody();
    private default void defaultHelper() {}
    public private void conflictingAccess() {}
    protected void protectedMethod();
    private final void finalMethod() {}
    private synchronized void synchronizedMethod() {}
    private native void nativeMethod();
}
```

The corresponding errors:

1. `private abstract`: a `private` method must have a body; `abstract` cannot be combined with `private`.
2. `private default`: `default` methods and `private` methods have different access purposes and cannot be combined.
3. `public private`: two conflicting access levels.
4. `protected`: interfaces do not allow methods declared with this access level.
5. `private final`: `final` is not allowed in interface method declarations.
6. `private synchronized`: `synchronized` is not allowed in interface method declarations.
7. `private native`: `native` is not allowed in interface method declarations and does not provide a Java body.

## 6. Design Mistakes to Avoid

- Declaring `private` and then calling the method from an implementing class. Implementing classes do not have access to that method.
- Using `private` for a method that implementing classes need to override. `private` methods do not participate in the overriding mechanism.
- Omitting the body thinking an implementing class will supply the implementation. A `private` method in an interface must have its own body.
- Using `private default` to both hide a method and let implementing classes inherit it. These two purposes cannot be combined on the same method.
- Adding `strictfp` to new methods without a specific compatibility reason. Since Java 17, this modifier does not change floating-point computation semantics.

## 7. Java Versions and Choosing Modifiers

`private` methods in interfaces have been supported since Java 9. When compiling code with these declarations, the source/release configuration must be Java 9 or later; Java 8 compatibility settings will reject the syntax.

When writing an interface:

- Choose `private` for an instance helper function used only inside the interface.
- Choose `private static` for a helper function that does not require an instance object.
- Keep `default` or `static` methods at the appropriate access level if they are APIs that implementing classes or external code need to call.
- Always provide a body for `private` methods.
- Do not combine `private` with `abstract`, `default`, `public`, or `protected`; do not add `final`, `synchronized`, or `native` to interface method declarations.
