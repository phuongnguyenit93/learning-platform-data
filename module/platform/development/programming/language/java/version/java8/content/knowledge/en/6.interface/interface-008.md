# Restrictions on Object Methods in Java Interfaces

An interface in Java describes a contract that implementing classes must support. Since Java 8, interfaces can supply default implementations via `default` methods. However, **an interface cannot use `default` to override (with an override-equivalent signature) a non-`private` method of `java.lang.Object`**. This is a Java language restriction that still applies in modern JDKs.

The three methods most frequently involved are:

- `public String toString()` — returns a string representation of the object.
- `public boolean equals(Object other)` — defines the equality rule between two objects.
- `public int hashCode()` — computes the hash code used by structures such as `HashMap` or `HashSet`.

**Common point of confusion:** an interface **cannot provide `default toString()`, `default equals(Object)`, or `default hashCode()`**, yet it can **redeclare the corresponding `public abstract` signatures**. Abstract declarations override-equivalent to public methods of `Object` are also **not counted as separate abstract methods** when determining whether an interface is a functional interface.

This article focuses on interface rules, why the restriction exists, valid usage, interaction with functional interfaces, the `equals`/`hashCode` contract, error-prone overload cases, and API design practices suitable for modern Java.

## 1. Why Is `Object` Special to Interfaces?

Every ordinary Java class inherits from `Object` directly or indirectly. The public methods of `Object` form the shared foundation of all objects:

```java
Object value = new Object();

String representation = value.toString();
boolean sameObject = value.equals(value);
int hash = value.hashCode();
```

In the class system, `Object`'s implementation or an overridden implementation from a superclass/concrete class already defines behavior for these methods. Thus, when a class `implements` an interface, the interface cannot simply act as a source of a `default` replacing `Object`.

According to the JLS rule on interface method declarations:

> A `default` method whose signature is *override-equivalent* to a **non-`private`** method of `Object` is a compile-time error.

This prohibition is **not based purely on name** but on signature under Java's override-equivalent rules. For example, `equals(Object)` and `equals(String)` **differ in parameter list**, so they do not have override-equivalent signatures. Still, declaring an overload `equals(String)`, while potentially valid syntax, easily confuses users with `Object.equals(Object)`; see Section 7.

### 1.1. Common Public Methods

| `Object` method | Primary purpose | Can an interface provide an equivalent `default`? |
| --- | --- | --- |
| `String toString()` | String representation | **No** |
| `boolean equals(Object obj)` | Equality check | **No** |
| `int hashCode()` | Hash value | **No** |

`Object` also has other methods with their own constraints, including `final` methods. You do not need to list or use obsolete object-lifecycle APIs to understand this rule. In particular, forbidding interfaces from declaring defaults equivalent to `Object` is a **language rule**, not a missing annotation or an IDE bug.

## 2. Invalid `default` Declarations

### 2.1. `default toString()`

Example that **intentionally fails to compile**:

```java
interface TextView {
    // INVALID if uncommented:
    // default String toString() {
    //     return "from interface";
    // }
}
```

The error does not disappear if you add `@Override` or declare an implementing class. Uncommenting the lines above causes the compiler to catch `default toString()` having a signature equivalent to `Object.toString()`.

### 2.2. `default equals(Object)`

```java
interface SameValue {
    // INVALID if uncommented:
    // default boolean equals(Object other) {
    //     return this == other;
    // }
}
```

`Object.equals(Object)` is a public instance method. An interface may not inject a default implementation with the same signature into the contract.

### 2.3. `default hashCode()`

```java
interface HasKey {
    // INVALID if uncommented:
    // default int hashCode() {
    //     return 42;
    // }
}
```

A similar error occurs with `hashCode()`. A default hash method returning a constant number not only violates interface declaration rules here, but can also degrade hash-table efficiency; hash implementations must align with the object type's equality semantics.

### 2.4. The Rule Covers More Than Just Those Three Names

Distinguish two ideas:

1. **Rule scope:** a `default` method in an interface cannot be *override-equivalent* to **any non-`private` method** of `Object`.
2. **Practical examples:** `toString`, `equals(Object)`, and `hashCode` are the common cases for learning and API design.

Do not overgeneralize to "any method named `equals` is forbidden." Java evaluates overloading/overriding by **signature**. Conversely, you cannot dodge the rule by changing the return type while keeping the name and parameters: return type alone does not create a valid overload.

## 3. Interfaces Can Still Declare `Object` Methods as Abstract

The second key point: an interface **can publicly declare, without a body**, methods whose signatures match public methods of `Object`:

```java
interface DescribedEntity {
    String name();

    @Override
    String toString();

    @Override
    boolean equals(Object other);

    @Override
    int hashCode();
}
```

This is a **valid interface**. The declarations omit `public abstract`, yet as ordinary abstract interface methods, those modifiers are implied. The `@Override` annotations are also valid here: the JLS permits `@Override` in an interface when the method corresponds to a public method of `Object`.

That **does not mean** `DescribedEntity` provides an implementation for `toString`, `equals`, or `hashCode`. It merely redeclares the signatures on the interface. The actual implementation comes from `Object`, a superclass, or the implementing class.

### 3.1. Is an Implementing Class Forced to Override Them?

No, **abstractly redeclaring `equals(Object)`, `hashCode()`, and `toString()` in an interface does not automatically force a concrete class to write all three methods**. The public methods inherited from `Object` already satisfy those signatures under Java's mechanism.

```java
interface Keyed {
    String key();

    boolean equals(Object other);
    int hashCode();
    String toString();
}

class SimpleKey implements Keyed {
    private final String value;

    SimpleKey(String value) {
        this.value = value;
    }

    @Override
    public String key() {
        return value;
    }
    // Does not override equals, hashCode, or toString.
}
```

`SimpleKey` is a valid concrete class. It continues using the behavior provided by `Object` for those three methods. Under `Object.equals`'s default implementation, two distinct `SimpleKey` instances will normally not be equal even with the same `value`; merely redeclaring `equals` on an interface **does not turn comparison into value equality**.

### 3.2. Calling Through an Interface-Typed Variable

```java
Keyed key = new SimpleKey("A");

boolean reflexive = key.equals(key);  // true
int hash = key.hashCode();
String text = key.toString();
```

All three calls are valid. Having an interface-typed variable does not cause Java to invoke a default implementation from the interface — **no such default exists**. Java uses the instance behavior of the concrete class or superclass chain under dispatch rules.

Do not rely on the numeric value of `hash` or the string format of `Object.toString()` to write exact tests, as they are not stable business formats. Test the relevant contracts rather than trying to predict default object string representations.

## 4. Impact on Functional Interfaces and Lambdas

Java defines a functional interface by the abstract methods that genuinely participate in a **single abstract method (SAM)**. Abstract methods whose signatures correspond to **public instance** methods of `Object` are excluded when checking the SAM.

Important example:

```java
@FunctionalInterface
interface TextProcessor {
    String process(String text);

    boolean equals(Object other);
    int hashCode();
    String toString();
}
```

`TextProcessor` **remains a functional interface** because `process(String)` is the sole abstract method with functional meaning; the remaining declarations correspond to public instance methods of `Object` and do not count as additional SAMs.

Therefore:

```java
TextProcessor trim = String::trim;
String result = trim.process("  Java  "); // "Java"
```

This Java 8 method-reference snippet compiles in contexts where `TextProcessor` is available. Lambdas are also valid:

```java
TextProcessor upper =
        text -> text.toUpperCase(java.util.Locale.ROOT);
```

There is no need to create another interface merely for mentioning `equals`/`hashCode`/`toString`. However, for an API that simply transforms strings, standard `Function<String,String>` may suffice; not every interface needs to declare those three `Object` methods itself.

### 4.1. Declaring Only `Object` Methods Does Not Make a Functional Interface

```java
// INVALID when using @FunctionalInterface:
@FunctionalInterface
interface OnlyObjectMethods {
    boolean equals(Object other);
    int hashCode();
    String toString();
}
```

Here there is **no** independent abstract method to act as the SAM, so the `@FunctionalInterface` annotation triggers a compile error. Without the annotation, `OnlyObjectMethods` can be an ordinary Java interface, yet still **has no SAM target suitable for assigning a lambda**.

Avoid confusing "allowed to abstractly declare `Object` methods" with "those declarations automatically create a functional interface."

### 4.2. Distinguishing `equals(Object)` and `equals(String)` in a SAM

`boolean equals(String other)` **does not override** `Object.equals(Object)` because the parameter differs. If an interface declares it, it can act as **a new abstract method**:

```java
@FunctionalInterface
interface StringMatcher {
    boolean equals(String other);
}
```

This is a syntactically valid example, yet **not recommended in API design**: the name `equals` easily leads users to think of `Object`'s equality contract, whereas this is an overload taking `String`.

A clearer name is:

```java
@FunctionalInterface
interface StringMatcher {
    boolean matches(String other);
}
```

Pick names reflecting business intent while avoiding overloads that create method-resolution traps.

## 5. The Right Design When You Want a Default Description

Real requirement: "every object implementing the interface should have a consistent descriptive string." You **cannot** write `default String toString()` in the interface. Instead, you can provide a default method **with a signature different from `Object`'s**, then let classes decide how to use it.

```java
interface Displayable {
    String code();

    default String description() {
        return "code=" + code();
    }
}

class Product implements Displayable {
    private final String code;

    Product(String code) {
        this.code = code;
    }

    @Override
    public String code() {
        return code;
    }

    @Override
    public String toString() {
        return "Product[" + description() + "]";
    }
}
```

`Displayable.description()` is a valid default method: this name does not collide with a non-`private` method of `Object`. `Product.toString()` is a **class** method and is validly overridden.

```java
Product p = new Product("P01");

System.out.println(p.description()); // code=P01
System.out.println(p);               // Product[code=P01]
```

The idea here is **putting responsibilities in the right place**: the interface provides shared logic where meaningful, and the implementing class handles the final `toString` presentation. If you do not want to force every implementation to override `toString`, callers can use `description()` directly as part of the API.

### 5.1. Should `toString()` Be Declared Abstract on the Interface?

Not necessarily. Redeclaring:

```java
interface Displayable {
    String code();

    String toString();
}
```

is valid, yet does not guarantee implementing classes have a business-meaningful `toString`: `Object`'s default implementation still satisfies the signature. If you want an application-defined descriptive string, create a dedicated method such as `displayText()`, `description()`, or `label()` and test its contract.

### 5.2. If You Want Value-Based Equality

You cannot use an interface default method to enforce `equals(Object)` or `hashCode()`. Instead, you can:

- Write `equals`/`hashCode` in the **concrete class**, using the same fields that define identity/value semantics.
- Put shared logic in a differently named method if helpful, while still having the class override both `Object` methods under a consistent contract.
- For **value data types** in Java 16+, consider a `record` when auto-generated `equals`, `hashCode`, and `toString` based on record components fit the need. `record` does not exist in Java 8; this is a modern option with clear version boundaries.
- Decide whether the system wants **reference identity** or **value equality**: not every object needs to override `equals`.

Changing `equals` without `hashCode` commonly breaks hash-based structures. Do not design an interface thinking an abstract declaration of `Object` methods solves this automatically.

## 6. `equals` and `hashCode` Contracts Remain Governed by `Object`

This is the practical reason overriding both methods in a class must be treated as a serious design decision.

### 6.1. Key Rules of `equals(Object)`

For non-null objects compared in a consistent state:

1. **Reflexive:** `x.equals(x)` must be `true`.
2. **Symmetric:** `x.equals(y)` gives the same result as `y.equals(x)`.
3. **Transitive:** if `x.equals(y)` and `y.equals(z)` are both true, then `x.equals(z)` must also be true.
4. **Consistent:** while comparison data does not change, repeated calls should produce consistent results.
5. **Non-null:** `x.equals(null)` must be `false`.

For value data, compare only fields belonging to the equality definition. Do not arbitrarily include unrelated volatile data in equality comparisons.

### 6.2. Key Rules of `hashCode()`

- If `x.equals(y)` is `true`, then `x.hashCode() == y.hashCode()` **must hold**.
- Two unequal objects **may still** share a hash code; a hash collision does not imply two objects are equal.
- The hash code should remain stable while fields participating in equality do not change, especially when the object serves as a key in `HashMap` or an element of `HashSet`.

Example of a small value class:

```java
import java.util.Objects;

final class CustomerId {
    private final String value;

    CustomerId(String value) {
        this.value = Objects.requireNonNull(value);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof CustomerId)) {
            return false;
        }
        CustomerId that = (CustomerId) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return "CustomerId[" + value + "]";
    }
}
```

This is an **illustrative class definition**, not a program with `main`. It is Java 8+ compatible. `CustomerId` is `final` and `value` is `final`, keeping equality stable around an immutable `String` value. `Objects.hash(value)` could be used, though with a single `String`, `value.hashCode()` expresses the rule cleanly and avoids minor overhead.

### 6.3. Consequences for `HashSet` and `HashMap`

With two distinct `CustomerId("A")` objects:

```java
CustomerId a = new CustomerId("A");
CustomerId b = new CustomerId("A");

boolean equal = a.equals(b); // true
boolean equalHash = a.hashCode() == b.hashCode(); // true
```

`HashSet` will treat `a` and `b` as duplicate elements according to `equals`/`hashCode`. Without properly overriding both methods, value objects that look alike would be treated as distinct elements; whether that is right or wrong depends on the domain model.

Do not mutate fields used in an object's `hashCode` after inserting it into a hash collection. When mutable objects are needed, designing a separate immutable key is usually safer.

## 7. Common Mistake: Overloading `equals` Instead of Overriding

Suppose a programmer writes:

```java
class BadCustomerId {
    private final String value;

    BadCustomerId(String value) {
        this.value = value;
    }

    public boolean equals(BadCustomerId other) {
        return other != null && value.equals(other.value);
    }
}
```

The method `equals(BadCustomerId)` **does not override `equals(Object)`**. It is a new overload. When comparing through an `Object`-typed variable or when a collection invokes `equals(Object)`, Java still uses a different implementation (`Object`'s default in this case).

```java
BadCustomerId a = new BadCustomerId("A");
BadCustomerId b = new BadCustomerId("A");

boolean direct = a.equals(b);          // true (calls overload)
boolean throughObject = ((Object) a)
        .equals(b);                    // false (calls Object.equals)
```

This concretely demonstrates why checking only `a.equals(b)` can hide a value-equality bug. One way to prevent this mistake:

```java
@Override
public boolean equals(Object other) {
    // Compare according to Object's exact contract.
}
```

The `@Override` annotation makes the compiler fail if you accidentally write `equals(BadCustomerId)` thinking you are overriding `Object.equals`. You must also override `hashCode()` consistently.

**Interface-related rule:** a default overload `equals(SomeType)` may not collide with `Object.equals(Object)`'s signature, yet choosing that name increases confusion. Use domain names like `sameAccountAs`, `matchesCode`, or `hasSameValue` when you do not intend to override `equals(Object)` precisely.

## 8. What Does `@Override` Mean on Interfaces vs. Classes?

### 8.1. Interfaces Using `@Override` on Abstract `Object` Methods

```java
interface PublicObjectContracts {
    @Override
    boolean equals(Object value);

    @Override
    int hashCode();

    @Override
    String toString();
}
```

These declarations are valid under the JLS. They are not default implementations. Nor do they mean this interface is a functional interface; there is no abstract method **other than** `Object` methods to act as a SAM.

### 8.2. Classes Using `@Override` When Implementing Behavior

```java
final class ProductCode {
    private final String value;

    ProductCode(String value) {
        this.value = value;
    }

    @Override
    public String toString() {
        return "ProductCode(" + value + ")";
    }
}
```

This is the proper place to customize `toString`, because a class can override the implementation inherited from `Object`. If an interface has a default method named `description()`, the class can also call it inside `toString()`.

You cannot arbitrarily replace an `Object` method with a `private` or `static` method of the same signature in a class: Java's overriding/hiding and access visibility rules must still be obeyed.

## 9. Complete Java Program and Deterministic Stdout

The following program simultaneously illustrates these points:

- An interface can abstractly declare `toString`, `equals`, and `hashCode` without providing defaults.
- A functional interface with a real SAM still accepts lambdas/method references even when containing abstract declarations matching `Object`.
- A class can use a default method with a **distinct name** to build a description, then override `toString` at the class level.
- Another class that does not override `Object` methods remains valid while keeping default reference equality.
- A value class overrides `equals`/`hashCode` consistently, so `HashSet` recognizes two equal values.

Create the file **`ObjectMethodLimitsDemo.java`**:

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class ObjectMethodLimitsDemo {

    @FunctionalInterface
    interface TextProcessor {
        String process(String text);
        boolean equals(Object other);
        int hashCode();
        String toString();
    }

    interface Described {
        String code();

        String toString();

        default String description() {
            return "code=" + code();
        }
    }

    static final class Item implements Described {
        private final String code;

        Item(String code) {
            this.code = Objects.requireNonNull(code);
        }

        @Override
        public String code() {
            return code;
        }

        @Override
        public String toString() {
            return "Item[" + description() + "]";
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) {
                return true;
            }
            if (!(other instanceof Item)) {
                return false;
            }
            Item that = (Item) other;
            return code.equals(that.code);
        }

        @Override
        public int hashCode() {
            return code.hashCode();
        }
    }

    static final class Basic implements Described {
        private final String code;

        Basic(String code) {
            this.code = code;
        }

        @Override
        public String code() {
            return code;
        }

        // Object.toString() and Object.equals(Object) remain inherited.
    }

    public static void main(String[] args) {
        TextProcessor trim = String::trim;
        System.out.println("Process: "
                + trim.process("  Java  "));
        System.out.println("Self equal: " + trim.equals(trim));

        Item first = new Item("A");
        Item sameValue = new Item("A");
        Item different = new Item("B");

        System.out.println("Description: " + first.description());
        System.out.println("toString: " + first.toString());
        System.out.println("Value equal: " + first.equals(sameValue));
        System.out.println("Different: " + first.equals(different));
        System.out.println("Same hash: "
                + (first.hashCode() == sameValue.hashCode()));

        Set<Item> unique = new HashSet<>();
        unique.add(first);
        unique.add(sameValue);
        unique.add(different);
        System.out.println("HashSet size: " + unique.size());

        Described view = first;
        System.out.println("Interface view: " + view.toString());

        Basic left = new Basic("A");
        Basic right = new Basic("A");
        System.out.println("Object identity: " + left.equals(right));
        System.out.println("Object self: " + left.equals(left));
    }
}
```

Run commands (JDK 17+; code uses only Java 8–compatible syntax/APIs):

```bash
javac ObjectMethodLimitsDemo.java
java ObjectMethodLimitsDemo
```

**Exact stdout:**

```text
Process: Java
Self equal: true
Description: code=A
toString: Item[code=A]
Value equal: true
Different: false
Same hash: true
HashSet size: 2
Interface view: Item[code=A]
Object identity: false
Object self: true
```

Explanation:

1. `TextProcessor` is a true functional interface: `process` is the SAM, while the public `Object` signatures are not counted additionally. `String::trim` supplies the implementation for `process`, returning `Java`.
2. `trim.equals(trim)` evaluates to `true` per the reflexive contract of `equals` on non-null objects. `trim.toString()` is omitted because the concrete representation of a lambda object is not a stable business format.
3. `Item` implements `description()` via the interface's default yet **the class overrides `toString()`** to print `Item[code=A]`.
4. Two `Item` instances with code `"A"` are equal by `equals` and yield the same `hashCode`. `Item("B")` differs, so `HashSet` holds only two distinct entries.
5. Variable `view` of type `Described` still calls `Item.toString()`. Casting or using an interface view does not alter where the implementation comes from.
6. Two `Basic` instances are distinct objects despite having the same `code`, so `Object.equals` using reference identity returns `false`; comparing an object to itself returns `true`.

The example deliberately avoids printing specific hash codes or default `Object.toString` strings, because those details should not become assumptions in programs.

## 10. Interaction with `record`, Interfaces, and Modern Java

Since **Java 16**, `record` is a stable choice for certain value-carrier data types. A record automatically supplies `equals`, `hashCode`, and `toString` based on its components, and can implement interfaces.

```java
interface HasCode {
    String code();

    default String description() {
        return "code=" + code();
    }
}

// Java 16+
record ProductCode(String code) implements HasCode {
}
```

This snippet illustrates a **Java 16+** `record` and is not syntactically compatible with Java 8. `ProductCode` has an accessor `code()` fulfilling `HasCode.code()`, along with auto-generated `Object` methods per record rules.

If you want display rules independent of the compiler-generated `toString` format, API consumers can still call `description()`. For projects that must compile at Java 8 source level, use an ordinary immutable class and override methods per contract. Do not use `record` in the Java 8–compatible program in Section 9.

## 11. Design Checklist for Interfaces Involving `Object`

| Question | Appropriate approach |
| --- | --- |
| Want to write `default String toString()` in an interface? | **No**; use another default method name or override in the class |
| Want to write `default boolean equals(Object)`? | **No**; put equality rules in the class/value type |
| Want to write `default int hashCode()`? | **No**; hashing must accompany equality in the class |
| Want an interface merely to declare `String toString()`? | Allowed as a valid abstract declaration; provide no body |
| Must `toString` be written in every implementing class? | Not mandatory because `Object` provides an implementation; may be needed for business meaning |
| Interface has `apply(T)` plus abstract `equals/hashCode/toString`? | Can still be a functional interface since public `Object` signatures are excluded from the SAM count |
| Interface only redeclares `equals/hashCode/toString`? | Creates no SAM eligible for a lambda target |
| A class wants value-based comparison? | Override `equals(Object)` and `hashCode()` consistently; consider immutable data types |
| A class only writes `equals(MyType)`? | That is an overload, not an override of `Object.equals(Object)` |
| Want a shared default description? | Create `default description()` or another name, and let the class decide `toString()` |
| Project uses Java 16+ and needs a simple value carrier? | Consider `record` if appropriate; do not use for Java 8 source level |

### Mistakes to Avoid

1. **Trying to "trick" the compiler with annotations:** `@Override` does not make a default `Object` method in an interface valid.
2. **Using the same name with a changed return type to bypass the rule:** return type does not create a valid overload.
3. **Thinking abstract `equals/hashCode/toString` in an interface force classes to rewrite them:** `Object` already supplies the public methods.
4. **Thinking abstract `Object` methods give a functional interface extra SAMs:** methods matching public `Object` instance methods are excluded from SAM counting.
5. **Writing `equals(MyClass)` thinking you overrode `equals(Object)`:** verify with `@Override`.
6. **Overriding only `equals` while skipping `hashCode`:** risks breaking hash-based collections.
7. **Assuming unequal hashes are required to know objects differ:** two unequal objects can still collide in hash code.
8. **Using `Object.toString()` as a long-term data format:** unsuitable for storage keys, public API formats, or exact expected test outputs.
9. **Using an interface to enforce value equality without testing implementations:** an abstract `equals` declaration does not prescribe which fields to compare.
10. **Confusing versions:** `default` methods and lambdas are from Java 8; `record` is from Java 16. Pick features matching your project's JDK/source level.

## 12. Summary of Rules

- **Forbidden:** an interface having a `default` method with a signature *override-equivalent* to a **non-`private`** method of `Object`.
- **Allowed:** an interface abstractly redeclaring valid public instance methods of `Object`, such as `String toString()`, `boolean equals(Object)`, and `int hashCode()`.
- **Functional interfaces:** abstract declarations matching public instance `Object` methods do not add SAMs; the interface needs **one genuine functional abstract method**.
- **Implementation:** `Object`'s behavior or an override from a superclass/concrete class is used; an interface can supply a default helper **with a different name/signature**, while classes decide `toString`/`equals`/`hashCode`.
- **Design:** when overriding equality, maintain the `equals`/`hashCode` contract and favor immutable key objects.

These are language and API rules **still in effect in modern Java**, requiring no reliance on obsolete techniques.

## Official References

- Java Language Specification, Chapter 9 **Interfaces**, `9.4.1.2 Requirements in Overriding` (prohibition on defaults equivalent to non-private Object methods): https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1.2
- Java Language Specification, `9.8 Functional Interfaces` (public Object-equivalent methods excluded from SAM): https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.8
- Java Language Specification, `9.2 Interface Members`: https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.2
- Java SE API, `java.lang.Object`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html
