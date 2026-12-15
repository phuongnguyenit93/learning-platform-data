# State Encapsulation and Access Control

In object-oriented programming with **Java 27**, an object typically has **state** and **behaviors** that act upon that state. For example, an e-wallet has a balance, yet not every piece of code should be allowed to arbitrarily modify that balance. Deposit or withdrawal operations must verify validity conditions before mutating data.

**Encapsulation** is a design in which an object manages its own state and the rules ensuring that state always remains valid. **Access control** is the language mechanism that determines which code is allowed to see or invoke a class, constructor, field, or method. These two concepts are closely related, though not identical: merely marking a field `private` is insufficient if a public method exposes a mutable internal object.

Within the **JAVA_VERSION_JAVA27 – Java 27 and Related Knowledge** module, this article uses syntax, APIs, and rules applicable in Java SE 27; examples focus on classes, records, immutable collections, and modern Java modules.

## 1. State, invariants, and object boundaries

**State** is the data an object holds at a point in time, usually stored in instance fields. A **business invariant** (invariant) is a condition that must always hold true across every valid state of an object.

For instance, for a wallet storing amounts in the smallest currency unit (cents):

- The balance is non-negative.
- Deposit or withdrawal amounts must be greater than 0.
- Withdrawing funds must not cause the balance to become negative.
- Addition must be checked to prevent `long` overflow.

If multiple external components could directly mutate the `balanceCents` field, the `Wallet` class could not guarantee these conditions. To preserve invariants, every state transition must pass through a clear point of control.

Conceptual diagram:

```text
External caller code
      |
      v
  Public API: credit(), debit(), balanceCents()
      |
      v
  Input validation + business invariants
      |
      v
  Private state: balanceCents
```

Encapsulation provides practical benefits: reducing coupling to internal storage structures, enabling implementation changes with minimal impact on class consumers, centralizing error handling, and allowing behavior to be tested through an intentional API.

## 2. Four access levels in Java

Java provides three access modifier keywords and one default level written with no keyword:

| Access level | Declaration | Typical access scope |
| --- | --- | --- |
| **Private** | `private` | Inside the declaring class and enclosing/nested class cases under Java rules |
| **Package access** (package-private) | No access modifier written | Code in types within the same package per Java access rules |
| **Protected** | `protected` | Same package; outside the package, subclass code may access under stricter rules |
| **Public** | `public` | External code if the type itself is accessible; across named modules, `requires` and `exports` also apply |

### 2.1. `private`: protecting implementation details

Fields used to maintain invariants should normally be `private`. Input validation methods, internal computations, and helpers that do not need to appear in the external contract should also carry the narrowest sufficient access level.

```java
public final class Counter {
    private int count;

    public void increment() {
        count = Math.addExact(count, 1);
    }

    public int value() {
        return count;
    }
}
```

External code cannot write `counter.count = -100;` because the field is not directly accessible. It can only call methods that `Counter` exposes publicly.

`private` does not mean only each individual instance can access its own fields. Code within the same class can access `private` fields of **another instance of the same class**. In Java, nested classes and enclosing types also share language-defined private access privileges; do not assume a nested class is always restricted like a standalone class in another package.

### 2.2. Package-private: internal package API

Omitting an access modifier on a field, method, or constructor gives that member **package access**. This is a fitting choice for helpers or components intended for use only by classes in the same package.

```java
package example.billing;

final class PriceRules {
    static void requireNonNegative(long cents) {
        if (cents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
    }
}
```

`PriceRules` is a package-private top-level class. A class in another package cannot import and use it directly, even if its internal methods are declared `public`. **The accessibility of a member also depends on the accessibility of its containing type.**

At the top level, a class/interface/record can only be declared `public` or with no access modifier (package-private). A top-level class cannot be declared `private` or `protected`; those levels apply to members, constructors, and appropriate nested types.

### 2.3. `protected`: designing for controlled inheritance

A `protected` member is accessible from within the same package. In a subclass in another package, access also depends on context and the type of the target object being accessed—not every superclass object can be accessed.

Example of two classes in different packages:

```java
// File: api/Base.java
package api;

public class Base {
    protected int count;
}
```

```java
// File: client/Derived.java
package client;

public class Derived extends api.Base {
    void update(Derived other, api.Base base) {
        count++;       // Valid: inherited member of this
        other.count++; // Valid: object has type Derived
        // base.count++; // Compile error in a different package
    }
}
```

`protected` widens the surface area that subclasses can rely on. Therefore, avoid letting subclasses directly mutate mutable fields if doing so could break invariants. When an extension point is truly needed, consider a `protected` method with a clear contract while keeping state `private`.

### 2.4. `public`: the contract with callers

`public` declarations should be used only for types, constructors, and methods that genuinely belong to the API being provided:

```java
public long balanceCents() {
    return balanceCents;
}
```

`public` does not require fields to be public as well. A class can be completely public while all of its fields remain private. Stable APIs typically expose **behavior** or **read-only values** rather than exposing directly mutable data details.

## 3. Complete example: a self-protecting Wallet

The following class keeps `balanceCents` `private` and allows changes only through two business operations. Each operation validates inputs before updating.

```java
public final class Wallet {
    private long balanceCents;

    public Wallet(long openingBalanceCents) {
        if (openingBalanceCents < 0) {
            throw new IllegalArgumentException("Negative opening balance");
        }
        this.balanceCents = openingBalanceCents;
    }

    public long balanceCents() {
        return balanceCents;
    }

    public void credit(long amountCents) {
        requirePositive(amountCents);
        balanceCents = Math.addExact(balanceCents, amountCents);
    }

    public void debit(long amountCents) {
        requirePositive(amountCents);
        if (amountCents > balanceCents) {
            throw new IllegalStateException("Insufficient balance");
        }
        balanceCents -= amountCents;
    }

    private static void requirePositive(long amountCents) {
        if (amountCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}
```

Usage example:

```java
Wallet wallet = new Wallet(10_000);
wallet.credit(2_500);
wallet.debit(1_200);
System.out.println(wallet.balanceCents()); // 11300

// wallet.balanceCents = -1; // Compile error: private field
// wallet.debit(-50);        // IllegalArgumentException at runtime
```

Notable points:

1. **Constructor validates initial state:** a wallet cannot be created with a negative balance through the public constructor.
2. **No arbitrary setter:** callers cannot directly write `balanceCents`.
3. **Domain-expressive methods:** `credit` and `debit` clearly communicate what is occurring, rather than an ambiguous method like `setBalance`.
4. **Arithmetic error control:** `Math.addExact` throws `ArithmeticException` if `long` addition overflows. Because assignment happens only if addition succeeds, the old balance is preserved on overflow.
5. **Design limitation notice:** the class above is **not thread-safe** if multiple threads update it concurrently. `private` scope does not automatically solve concurrent access; a later section explains this.

Using `long` to store cents is solely for illustrating how to avoid floating-point inaccuracy. Real financial systems must also define currency types, permitted magnitudes, rounding rules, reconciliation, transactions, and cross-account consistency.

## 4. Invariant-driven encapsulation, not auto-generating getters/setters

A loose design pattern is declaring all fields `private` and then generating public getters and setters for every field:

```java
public class Order {
    private String status;

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

Here, any caller can set `status` to an arbitrary value. Changing a field from public to private reduces direct field access, yet **still fails to protect invariants** if the setter does not constrain values and state transitions.

If an order may only transition from `NEW` to `PAID` and then `SHIPPED`, methods like `markPaid()` and `markShipped()` may be much more appropriate. Each method is responsible for verifying the permitted transition and accompanying preconditions.

Selection guidelines:

- Do not provide a setter unless there is a genuine business need.
- If a setter is needed, validate the input and all related invariants before writing.
- Validate right at the object's boundary, even if a UI or controller layer already validated earlier.
- Prefer APIs that express the **meaning of operations** rather than merely exposing storage field names.
- Avoid returning mutable structures used to maintain internal invariants.

## 5. `final` and immutability: two concepts to distinguish

`final` on a field means that the variable can only be assigned according to Java's initialization rules and cannot be reassigned after initialization. It **does not make the object the field points to immutable**.

```java
private final java.util.List<String> names = new java.util.ArrayList<>();

public void addName(String name) {
    names.add(name); // Valid: mutates the List contents without reassigning the field
}
```

Similarly, a `final` class prevents inheritance but does not prevent modifying the class's own mutable fields. An object with truly immutable state must be designed so there is no path capable of changing committed values.

**Immutable** objects typically share these characteristics:

- Component values are initialized and validated upon creation.
- No operations are provided that mutate state after creation.
- Callers are neither allowed to retain nor receive references that can mutate internal parts.
- If holding mutable objects, appropriate defensive copies are performed.

An immutable object is generally easier to share across multiple threads because there are no state mutations requiring coordination. Even so, an object's immutability does not automatically make every workflow using it thread-safe.

## 6. Risks of exposing mutable state and defensive copying

### 6.1. Getters returning mutable collections

State leakage example:

```java
public final class TaskBoard {
    private final java.util.List<String> tasks = new java.util.ArrayList<>();

    public java.util.List<String> tasks() {
        return tasks; // Returns the internal List itself: caller can mutate it
    }
}
```

External code can run `board.tasks().clear()` and modify data without going through `TaskBoard`'s validation methods. The field's `private` access modifier has been bypassed by design because a reference to the mutable object was exposed.

You can return an **unmodifiable snapshot**:

```java
public java.util.List<String> tasks() {
    return java.util.List.copyOf(tasks);
}
```

With `tasks` being a mutable internal `ArrayList`, `List.copyOf` produces a resulting list that forbids adding, removing, or replacing elements. Subsequent changes to `tasks` do not automatically alter the returned snapshot. The method rejects `null` elements; a null policy is needed before using it.

Distinguishing two common approaches:

| Return approach | Key behavior |
| --- | --- |
| `Collections.unmodifiableList(tasks)` | Returns a **view** preventing callers from mutating through the view, yet if the underlying list changes, data observed through the view also changes |
| `List.copyOf(tasks)` | For a mutable backing list, returns an unmodifiable **snapshot**; subsequent structural changes to the original list do not alter the snapshot |

Both approaches only protect at the **collection structure level**. If elements inside are mutable objects, callers may still mutate the state of those elements. For full protection, use immutable elements or intentional deep copies.

### 6.2. Copying input data

Encapsulation is also broken if a constructor retains the reference to a collection supplied by the caller:

```java
import java.util.List;
import java.util.Objects;

public final class CourseCatalog {
    private final List<String> topics;

    public CourseCatalog(List<String> topics) {
        this.topics = List.copyOf(Objects.requireNonNull(topics));
    }

    public List<String> topics() {
        return topics;
    }
}
```

Because the elements are immutable `String`s and the stored list is unmodifiable, callers cannot modify the internal list by altering the passed-in list or invoking mutating methods on the returned list.

### 6.3. Arrays require copying on both input and output

Array elements can always be mutated, so marking an array field `final` is not enough:

```java
import java.util.Objects;

public final class DocumentDigest {
    private final byte[] bytes;

    public DocumentDigest(byte[] source) {
        this.bytes = Objects.requireNonNull(source).clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }
}
```

`clone()` here creates a copy of a one-dimensional primitive `byte` array, which suffices to prevent callers from altering the internal array's contents. For arrays holding mutable objects or nested arrays, consider deeper copying.

## 7. Records in Java 27: value-based data encapsulation

**Record** is a stable Java feature suited for types whose primary goal is carrying a fixed set of values. Java generates `private final` fields corresponding to record components, public accessors, a canonical constructor, `equals`, `hashCode`, and `toString` according to record rules.

Example of a record performing validation and defensive copying:

```java
import java.util.List;
import java.util.Objects;

public record CoursePlan(String code, List<String> topics) {
    public CoursePlan {
        Objects.requireNonNull(code, "code");
        if (code.isBlank()) {
            throw new IllegalArgumentException("Code must not be blank");
        }
        topics = List.copyOf(Objects.requireNonNull(topics, "topics"));
    }
}
```

In the compact canonical constructor, the `topics` parameter is replaced with an unmodifiable copy before Java automatically assigns it to the corresponding field. Since `String` is immutable, the default `topics()` accessor does not expose mutable elements.

**Records guarantee only shallow immutability.** A record that directly accepts an array or a mutable object can still be modified indirectly through the shared reference. If a component is an array, copying in the constructor without controlling the accessor is also insufficient because the default accessor returns the array reference; consider overriding the accessor to return a copy.

You do not have to replace every class with a record. For objects requiring controlled state changes over time, such as `Wallet`, a class with private fields and business methods is usually clearer. Records fit value-based data, messages, configurations, and validated snapshots.

## 8. Restricting constructors and object creation rights

Access modifiers also apply to constructors. A `private` constructor can prevent external code from instantiating directly, thereby forcing callers to use a static factory:

```java
public final class CustomerCode {
    private final String value;

    private CustomerCode(String value) {
        this.value = value;
    }

    public static CustomerCode of(String raw) {
        if (raw == null || !raw.matches("[A-Z0-9]{4,12}")) {
            throw new IllegalArgumentException("Invalid customer code");
        }
        return new CustomerCode(raw);
    }

    public String value() {
        return value;
    }
}
```

Callers use `CustomerCode.of("AB12")` and cannot invoke `new CustomerCode("AB12")` from outside the class. Factories centralize initialization rules and can support domain-meaningful naming.

However, a private constructor does not automatically block every runtime or framework object creation/reconstruction mechanism. Do not treat it as a data security measure; its main purpose is constraining object creation APIs in normal Java code.

## 9. Encapsulation at the package and module levels

Java provides design boundaries from small to large:

1. **Class:** private fields and methods keep implementation details inside the type.
2. **Package:** package-private allows classes in the same package to collaborate without exposing all helpers to other packages.
3. **Module (JPMS):** a named module can expose only designated packages via `exports`. Unexported packages remain implementation details at the module boundary.

Example of a library with two packages:

```text
example.wallet.api       // Public API
example.wallet.internal  // Internal implementation
```

The library's `module-info.java` file:

```java
module example.wallet {
    exports example.wallet.api;
}
```

Consumer module:

```java
module example.client {
    requires example.wallet;
}
```

Code in `example.client` can access appropriate **public types and public members** belonging to `example.wallet.api`. It cannot directly use `example.wallet.internal` when that package is not exported, even if internal classes are declared `public`.

Two distinct declarations to distinguish:

- `exports example.wallet.api;`: grants modules that read this module access to the package's public API at compile time and for regular usage.
- `opens example.wallet.model;`: permits deep reflection into the package at runtime under module rules. `opens` does not replace `exports` for normal source code access.

Qualified forms `exports ... to ...` or `opens ... to ...` can be used when granting access only to specified named modules. Do not blindly open every package just to make a framework work; expose precisely what the framework requires according to its documentation.

JPMS adds strong encapsulation at module boundaries, yet access modifiers and module declarations are still not a **user authentication and authorization** system. That a method can be validly called in Java does not mean the caller has business permission to view or modify domain data.

## 10. Inheritance, subclasses, and extension surfaces

A class not declared `final` can be subclassed if other rules permit. An overridable method can have its behavior altered by a subclass. This affects maintaining invariants:

- Subclass code can leverage `protected` members; if those permit mutating mutable state directly, superclass invariants can be broken.
- When designing a class for inheritance, clearly document which methods may be overridden and the contracts that must be upheld.
- If there is no need for extension via subclassing, a `final class` generally reduces the risk of subclasses altering behavior.
- Mechanisms like `sealed` or `final` govern who may inherit, not acting as access modifiers equivalent to `private` or `protected`.

In Java, an overriding method cannot reduce the visibility of the method it overrides. For example, a `public` method in a superclass must remain `public` in a valid override; it cannot be changed to `private`.

One important caution is **not calling overridable methods from a constructor** if a subclass could change that method's behavior before the object finishes initializing. Validation and invariant setup in a constructor should rely on code controlled by the class itself.

## 11. Encapsulation does not automatically guarantee thread safety

`private` fields prevent direct external access under language rules, but do not ensure multiple threads use public methods safely.

In the `Wallet` example in section 3, two threads could read the same old balance and then write new balances; one thread's update could be overwritten. Even updating a `long` by adding an amount does not automatically become atomic.

If `Wallet` needs concurrent access, an appropriate synchronization strategy can be chosen:

- Use the same `synchronized` lock for both read methods and balance-updating methods.
- Ensure that **invariant checking and state mutation** steps sit inside the same synchronized region.
- Or design using `Lock`, `AtomicLong`, or actor/message-passing suited to the application's architecture and consistency requirements.

For example, if using the object's intrinsic monitor, related read/write methods can all carry `synchronized`:

```java
public synchronized long balanceCents() {
    return balanceCents;
}

public synchronized void credit(long amountCents) {
    requirePositive(amountCents);
    balanceCents = Math.addExact(balanceCents, amountCents);
}

public synchronized void debit(long amountCents) {
    requirePositive(amountCents);
    if (amountCents > balanceCents) {
        throw new IllegalStateException("Insufficient balance");
    }
    balanceCents -= amountCents;
}
```

This replaces the three corresponding methods inside the `Wallet` class, rather than being three standalone methods compilable outside a class. When all related accesses share the same monitor, the check-then-write operations are protected against other threads using the same mechanism.

`volatile` helps with **visibility** and memory ordering for the corresponding field, but does not make read–modify–write sequences like `count++` atomic. Similarly, `final` does not make a mutable collection thread-safe.

## 12. Common design mistakes

| Practice | Problem | Resolution |
| --- | --- | --- |
| `public long balance;` | Any caller can write a balance violating rules | `private` field, public methods controlling changes |
| Creating setters for every field | Enables operations decoupled from invariants | Prefer methods expressing business behavior |
| Getter returning internal `ArrayList` | External code can clear/modify state | Snapshot via `List.copyOf` when appropriate |
| Constructor retaining passed-in `List` | Caller can still mutate state after creation | Defensive copy immediately upon receiving data |
| `private final List` assumed immutable | `final` does not lock List contents | Design immutability at object and element levels |
| Public mutable static field | Creates hard-to-control shared state | Private state, clear API, coordinate synchronization if needed |
| Using `protected` on mutable fields | Subclasses can bypass superclass checks | `private` state; extension via contracted methods |
| Public type in an unexported package | Other modules cannot use it directly | Export the exact API packages meant to be public |
| Using `opens` instead of `exports` | Opens reflection permission but grants no regular source-level access | Use the proper declaration for the intended purpose |
| Assuming `private` guarantees thread safety | Race conditions still happen through public methods | Synchronize the entire check and update steps |
| Using access control as user authorization | Does not address authentication/authorization | Check business permissions at appropriate service boundaries |

## 13. Reviewing encapsulation in code reviews and testing

When reviewing a class with mutable state, ask the following questions:

1. **What are the object's invariants?** Does each field have specific validity conditions?
2. **Are there any write paths bypassing validation?** Including public/protected fields, setters, constructors, callbacks, and exposed mutable references.
3. **Are inputs copied when necessary?** Especially for arrays, collections, and mutable objects.
4. **Do outputs leak state?** Do getters return live references, collection views, or snapshots? Are the inner elements mutable?
5. **Are access levels as narrow as practical?** Avoid exposing helpers and members outside the stable API.
6. **Are package and module exports reasonable?** Libraries should expose only officially supported packages.
7. **Is the class designed for subclassing?** If so, do protected APIs and override points preserve invariants?
8. **Is state shared across multiple threads?** Are check and update steps atomic according to business needs?
9. **Are failure cases tested?** Negative values, nulls, invalid data, overflow, invalid state transitions, and concurrent contention scenarios.

To test `Wallet`, include cases for: cannot create with negative opening balance; cannot deposit/withdraw non-positive amounts; cannot withdraw beyond balance; balance is accurate after a sequence of operations; and a deposit causing `long` overflow must throw an error without altering the balance. Attempts to access private fields from another class are caught by the compiler, while runtime invariants require behavioral tests.

## 14. Conclusion

Effective encapsulation starts with **object invariants**. Access modifiers govern which Java code can see types/members, while business methods, input validation, and defensive copies prevent state from being illegally mutated through valid APIs.

In Java 27, prefer `private` for mutable fields, package-private for internal helpers, `protected` when there is a clear inheritance design need, and `public` for supported contracts. Combine `final`, immutable classes, or records when fitting, while remembering that shallow immutability and thread safety are separate concerns. For JPMS-based applications, `exports` and `opens` add boundaries between modules.

The goal of encapsulation is to ensure **every observable state is produced only through valid transitions**, while retaining enough freedom to change internal implementations without breaking caller contracts.

## References

- [Java Language Specification, Java SE 27 — Chapter 6: Names, Section 6.6 Access Control](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-6.html#jls-6.6) — access levels, package-private, and `protected` limits.
- [Java Language Specification, Java SE 27 — Chapter 8: Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html) — class modifiers, fields, constructors, inheritance, nested classes, and records.
- [Java Language Specification, Java SE 27 — Chapter 7: Packages and Modules](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html) — package/module declarations and accessibility.
- [List (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html) — `List.copyOf`, unmodifiable collections, and shallow immutability limits.
- [Record (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html) — record components, constructors, accessors, and shallow immutability.
- [Objects (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html) — `Objects.requireNonNull`.
- [Math (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html) — overflow-checked arithmetic via `Math.addExact`.
