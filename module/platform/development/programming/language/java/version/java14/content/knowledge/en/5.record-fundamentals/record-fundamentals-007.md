# Relationship with `java.lang.Record` and Class `final`ity

> **Learning Scope:** This lesson belongs to the **Java 14 → Record Fundamentals** topic, but presents only the syntax and contract of **record classes stabilized in current Java**. `record` first appeared as a preview in Java 14 and became a finalized feature in **Java 16** (JEP 395). For new programs, use a JDK actively maintained by its vendor; the examples run on **Java 17+** without `--enable-preview`. The focus of this lesson is the **inheritance hierarchy `Object → Record → record class`** and **why records are always `final` classes**.

## 1. Objectives

After this lesson, you should be able to explain and apply:

1. `java.lang.Record` is the **abstract base class** of Java records; it is **not** the `record` keyword and **not** an interface.
2. Every record class has `java.lang.Record` as its **direct superclass**, even though no `extends` clause is written in the declaration; `Record` in turn extends `Object`.
3. A record class is **implicitly `final`**: you can instantiate it, but you cannot subclass it; you cannot declare a record itself as `abstract`, `sealed`, or `non-sealed`.
4. A record **cannot `extends` any class**, not even explicitly writing `extends java.lang.Record`; however, it **can `implements` interfaces**, including permitted sealed interfaces.
5. `final` on a record class **does not mean** that all data referenced by the record is deeply immutable.
6. Use `Class.isRecord()`, `getSuperclass()`, `getRecordComponents()`, and `Modifier.isFinal()` to inspect records via reflection.

## 2. Class Hierarchy: `Object → Record → MyRecord`

A simple record declaration:

```java
record Point(int x, int y) {}
```

Its actual class hierarchy is:

```text
java.lang.Object
        |
        v
java.lang.Record  (abstract)
        |
        v
Point             (final, record class)
```

**Explanation of each level:**

- `java.lang.Object` is the root class of Java's class hierarchy.
- `java.lang.Record` belongs to module `java.base`, package `java.lang`. It is declared as `public abstract class Record extends Object`; it is the **common superclass of all record classes declared in the Java language**.
- `Point` is a real Java class, with type `Point`, constructors, methods, and reflective metadata; the compiler sets `Record` as its **direct superclass** per JLS `8.10`. `Point` is simultaneously a subtype of `Record` and `Object`.
- `Point` is implicitly `final`, so **no class `ColoredPoint extends Point` can exist**.

Writing `record Point(int x, int y) {}` is not shorthand syntax for `class Point extends Object`. It is a **record declaration** with dedicated rules for its superclass, components, constructors, and class methods.

**Two kinds of relationships to distinguish:**

- **Class inheritance:** `Point → Record → Object`, at most one direct superclass.
- **Interface implementation:** `Point implements Named` is a different kind of relationship; records can still participate in polymorphism through interfaces.

### 2.1. What Does `java.lang.Record` Provide?

Current Javadoc defines `Record` as an `abstract` class with a `protected Record()` constructor and three abstract methods:

| Member of `Record` | Role |
| --- | --- |
| `public abstract boolean equals(Object other)` | Equality comparison contract for records. |
| `public abstract int hashCode()` | Hash code contract consistent with `equals`. |
| `public abstract String toString()` | Textual representation of the record object. |
| `protected Record()` | Constructor used during creation of record classes; not an API for applications to instantiate `Record` directly. |

Every record class must have implementations of these three methods. If you do not declare them yourself, the compiler generates implementations based on the **record components**. Components like `x`, `y` in `Point(int x, int y)` are represented by **`private final` fields on `Point` itself**, along with accessors `x()`, `y()`, and the canonical constructor. They are **not** fields declared in `java.lang.Record`.

`Record` still inherits appropriate members from `Object`, such as `getClass()`. Thus, a `Point` object supports normal Java object operations; those do not turn `Record` into a regular instantiable type via `new Record()`.

**Do not call `new Record()`:** `Record` is abstract and has no direct instances. **Do not write a normal class `extends Record`:** JLS `8.1.4` restricts `Record` so it can only be extended by **record classes**. You must use the `record` syntax to declare this kind of class.

### 2.2. `java.lang.Record` and the `record` Keyword Are Not the Same Thing

| Written in Code | Meaning |
| --- | --- |
| `record Point(int x, int y) {}` | Creates a **record class** named `Point` using language syntax. |
| `java.lang.Record` | The **abstract superclass** type that record classes implicitly extend. |
| `Record value = new Point(2, 3);` | A variable of type `Record` holding a reference to a concrete record instance. |
| `Point.class.isRecord()` | Returns `true` because `Point` was declared with `record`. |
| `Record.class.isRecord()` | Returns `false`: `Record` is the **base class**, not itself declared with `record` syntax. |

`Record.class.isAssignableFrom(Point.class)` returns `true` due to the subtype relationship. Conversely, having a normal class named `Record` or having `equals`/`hashCode`/`toString` methods does not make a class a record class.

## 3. Why Is a Record Class Always `final`?

Per JLS `8.10`: **every record class is implicitly `final`**. You may write the `final` keyword explicitly, though it merely repeats what the compiler already enforces.

```java
record Point(int x, int y) {}

// Valid, though the final keyword is redundant:
final record Size(int width, int height) {}
```

This has two consequences:

**First consequence — Cannot extend a record class:**

```java
record Point(int x, int y) {}

// INTENTIONALLY WRONG, DOES NOT COMPILE:
class ColoredPoint extends Point {
    // ...
}
```

The compiler rejects it because `Point` is final. There are no exceptions for another record, a nested class, or classes in the same package: records close off class inheritance at declaration level.

**Second consequence — Cannot declare a record `abstract` or `sealed`:**

```java
// All declarations below are INVALID:
abstract record A(int x) {}
sealed record B(int x) permits C {}
non-sealed record D(int x) {}
```

Under current JLS rules, a record class cannot carry the `abstract`, `sealed`, or `non-sealed` modifiers. A record is always a concrete type with a complete set of components; the `final` modifier is allowed but unnecessary.

### 3.1. Can You Write `extends Record` for “Clarity”?

**No.** Record declaration syntax **has no `extends` clause**:

```java
// INTENTIONALLY WRONG:
record Point(int x, int y) extends Record {}
```

The error is not a missing import: even `extends java.lang.Record` is disallowed. The `Record` superclass is fixed automatically by the language; declaring it explicitly is illegal. Likewise, `record Point(...) extends MyBase` has no valid syntax.

If you need to **inherit a base class with state or behavior**, consider a regular class (when it fits the domain model). If you only need to share a **behavioral contract**, use interfaces for your records. Do not try to force a class inheritance tree onto records.

### 3.2. Class `final` vs. Field `final`

Distinguish three concepts:

- **`final` on the class:** forbids subclassing, as with every record class.
- **`final` on a component field:** after record creation, the corresponding field reference or value cannot be reassigned directly.
- **Deep immutability:** the object referenced by a field also cannot mutate—this **does not come automatically from `record`**.

For instance, `record Box(int[] values) {}` has a final `values` component field, yet elements of the array referenced by `values` **can still be changed**. A later section shows how to handle mutable data.

## 4. Records Can Still `implements` Interfaces

You cannot write `extends MyBase`, yet a record **can implement one or more interfaces**. This is the natural way to share usage contracts and support polymorphism.

```java
interface Named {
    String name();
}

record User(String name, int age) implements Named {}
```

The `name` record component produces a public `name()` accessor matching the signature in `Named`. Thus the compiler lets `User` satisfy the interface without rewriting the method.

```java
Named value = new User("An", 22);
System.out.println(value.name());  // An
```

The variable `value` has compile-time type `Named`; the API code can call is whatever `Named` exposes. That is **polymorphism via interface**. `User` remains a `final` class.

A record can also declare regular instance methods, static methods, static fields, and valid constructors. Being `final` does not prevent adding behavior; it only prevents subclassing. Example:

```java
record Distance(int meters) {
    public Distance {
        if (meters < 0) {
            throw new IllegalArgumentException("meters must be >= 0");
        }
    }

    double kilometers() {
        return meters / 1000.0;
    }
}
```

`Distance` still has its canonical constructor, `meters()` accessor, and `equals/hashCode/toString` methods. `kilometers()` is additional behavior, **not** a new record component. The compiler forbids declaring extra **instance fields** beyond the component fields; to add a value that belongs to the record's state, express it in the header when appropriate for the model.

## 5. Complete Java Program: Inspecting Superclass, `final`, and Reflection

Save as **`RecordHierarchyDemo.java`**. The program uses a record, an interface, and standard reflection APIs:

```java
import java.lang.reflect.Modifier;
import java.lang.reflect.RecordComponent;

public class RecordHierarchyDemo {
    interface Named {
        String name();
    }

    record User(String name, int age) implements Named {
        User {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("name is blank");
            }
            if (age < 0) {
                throw new IllegalArgumentException("negative age");
            }
        }

        String description() {
            return name + ":" + age;
        }
    }

    static void acceptRecord(Record value) {
        System.out.println("record-ref=" + value.getClass().getSimpleName());
    }

    public static void main(String[] args) {
        User user = new User("An", 22);
        Named asNamed = user;
        Record asRecord = user;
        Object asObject = user;

        System.out.println("parent=" + User.class.getSuperclass().getName());
        System.out.println("final=" + Modifier.isFinal(User.class.getModifiers()));
        System.out.println("isRecord=" + User.class.isRecord());
        System.out.println("Record-isRecord=" + Record.class.isRecord());
        System.out.println(
            "Record-assignable=" + Record.class.isAssignableFrom(User.class)
        );

        System.out.println("name=" + asNamed.name());
        System.out.println("description=" + user.description());
        System.out.println("equals=" + user.equals(new User("An", 22)));
        System.out.println("object-type=" + asObject.getClass().getSimpleName());

        for (RecordComponent component : User.class.getRecordComponents()) {
            System.out.println(
                "component=" + component.getName()
                + ":" + component.getType().getSimpleName()
            );
        }

        acceptRecord(asRecord);
    }
}
```

Compile with a JDK **17 or later** supporting target 17:

```bash
javac --release 17 RecordHierarchyDemo.java
java RecordHierarchyDemo
```

**Exact expected stdout:**

```text
parent=java.lang.Record
final=true
isRecord=true
Record-isRecord=false
Record-assignable=true
name=An
description=An:22
equals=true
object-type=User
component=name:String
component=age:int
record-ref=User
```

**Explanation of key lines:**

1. `getSuperclass()` returns **`java.lang.Record`** rather than `java.lang.Object`; `Object` is the indirect superclass.
2. `Modifier.isFinal(...)` returns `true` even though the source only writes `record User(...)`.
3. `User.class.isRecord()` returns `true`; `Record.class.isRecord()` returns `false`. Reflection cleanly distinguishes a **record class** from the **base class named `Record`**.
4. `isAssignableFrom` confirms `User` is a subtype of `Record`.
5. `Named` demonstrates interface polymorphism; `Record` demonstrates superclass polymorphism. Both references point to the **same `User` object**.
6. `getRecordComponents()` returns metadata for the two components in declaration order: `name` of type `String` and `age` of type `int`. Components do not become public fields of `Record`.
7. Two `User("An", 22)` instances compare equal thanks to the compiler-generated component-based `equals` implementation.

**Note:** When a variable has type `Record`, Java does not allow calling `asRecord.name()` or `asRecord.age()`, because those accessors **are not part of the `java.lang.Record` API**. Use the `User` type or an interface declaring the needed behavior. Reflection is useful for dynamic metadata processing, not as a substitute for a clearly typed API in business logic.

## 6. `final` Records Still Combine Cleanly with `sealed interface`

A `sealed interface` restricts the set of types permitted to implement it. Since records are already `final`, they fit naturally as **leaf branches** in closed domain models. This capability has been stable since **Java 17**, without needing a `sealed record`.

Save as **`SealedRecordDemo.java`**:

```java
public class SealedRecordDemo {
    sealed interface Result permits Success, Failure {}

    record Success(int value) implements Result {}
    record Failure(String reason) implements Result {}

    static String describe(Result result) {
        if (result instanceof Success success) {
            return "ok=" + success.value();
        }
        if (result instanceof Failure failure) {
            return "error=" + failure.reason();
        }
        throw new IllegalStateException("Unexpected Result");
    }

    public static void main(String[] args) {
        Result one = new Success(42);
        Result two = new Failure("denied");

        System.out.println(describe(one));
        System.out.println(describe(two));
        System.out.println(Success.class.isRecord());
    }
}
```

```bash
javac --release 17 SealedRecordDemo.java
java SealedRecordDemo
```

**Stdout:**

```text
ok=42
error=denied
true
```

Here `Result` is a **sealed interface**; `Success` and `Failure` are **`final` record classes** permitted to implement it. `Success` cannot extend `Failure` or vice versa. `instanceof` with type patterns has been stable since Java 16 and works cleanly under the example's Java 17 target.

If you need to add a new result kind, update the `Result` contract and declare the permitted subtypes. This controls the type hierarchy via **interfaces**, not record inheritance.

## 7. `final` Does Not Guarantee Deep Immutability: Array and Collection Traps

A record is often used as an immutable value-carrying type, yet **`final` only locks the component fields**, not the entire object graph.

### 7.1. Arrays Can Still Be Mutated

```java
record Numbers(int[] items) {}

int[] source = {1, 2};
Numbers numbers = new Numbers(source);

source[0] = 99;
System.out.println(numbers.items()[0]); // 99
```

This is an illustrative snippet **inside a method** (not a complete standalone program). Even though `Numbers` is final and field `items` is final, the array can still be mutated through an existing reference. The `items()` accessor also returns that same array reference.

Moreover, a record's default `equals` compares reference components using that type's `equals`. For arrays, default `equals` is **reference identity comparison**, not content comparison:

```java
Numbers first = new Numbers(new int[]{1});
Numbers second = new Numbers(new int[]{1});
System.out.println(first.equals(second)); // false
```

Do not equate “a record is a value carrier” with “every component type has deep equality.” For array/collection data, explicitly determine equality semantics and mutability before choosing the component type.

### 7.2. Defensive Copying for Collections

When data is a `List`, you can copy it to protect the record's list structure. Complete example saved as **`ImmutableTagsDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class ImmutableTagsDemo {
    record Tags(List<String> values) {
        Tags {
            values = List.copyOf(values);
        }
    }

    public static void main(String[] args) {
        List<String> input = new ArrayList<>(List.of("java"));
        Tags tags = new Tags(input);

        input.add("record");

        System.out.println("input=" + input);
        System.out.println("record=" + tags.values());
        System.out.println("final=" + java.lang.reflect.Modifier.isFinal(
            Tags.class.getModifiers()
        ));
    }
}
```

```bash
javac --release 17 ImmutableTagsDemo.java
java ImmutableTagsDemo
```

**Stdout:**

```text
input=[java, record]
record=[java]
final=true
```

Inside the **compact canonical constructor**, the parameter `values` is replaced with a copy created by `List.copyOf` before the compiler assigns it to the component field. `List.copyOf` returns a structurally unmodifiable list (and rejects `null` elements). This protects the list from structural changes via `input`, though if **the list elements themselves are mutable objects**, deep immutability still requires separate measures.

Programs requiring true immutability must consider defensive copying, appropriate component types, and `equals/hashCode` contracts. **Never infer deep immutability from a record's `final` modifier alone.**

## 8. Rules for Methods and State Related to `java.lang.Record`

To understand why the common superclass `Record` matters, remember the members generated on each concrete record class:

| Member | Location and Rules |
| --- | --- |
| Canonical constructor | Constructor of the **concrete record class**, matching the header component list; can be declared/validated with a compact constructor. |
| Component fields | `private final` fields on the concrete record class, not fields on `Record`. |
| Accessors | `public` methods with exact component names, such as `name()`, `age()`; no default `getName()`/`getAge()`. |
| `equals(Object)` | Declared abstract on `Record`; compiler generates an implementation on the record class if not written explicitly. |
| `hashCode()` | Declared abstract on `Record`; compiler generates an implementation matching components if not written. |
| `toString()` | Declared abstract on `Record`; compiler generates a representation based on record name and components if not written. |
| User-written methods | Valid if compliant with record and Java rules; cannot introduce extra instance component fields outside the header. |
| Static members / nested types | Permitted under Java rules; nested records are also implicitly `static`. |

### 8.1. Can You Write `equals/hashCode/toString` Yourself?

**Yes**, a record class can declare these methods explicitly. However, you must uphold the contracts of `Object` and `java.lang.Record`, especially:

- `equals` must be consistent with `hashCode`.
- Two records of the same type with equal corresponding components must produce `equals` results consistent with the contract.
- A record reconstructed from its own accessor values must be considered equal to the original (**copy invariant** in `java.lang.Record` Javadoc).
- Do not assume specific numeric `hashCode()` values or exact `toString()` string formatting remain invariant across all JDKs and implementation versions; use accessors when structured data is needed.

For most simple DTOs/value carriers, keep the compiler-generated implementations unless there is a clear domain requirement and consistency has been tested.

### 8.2. How Does `final` Affect Frameworks and Design?

- **Advantage:** A record cannot be subclassed to alter its component shape or override behavior via class inheritance. The public data type is predictable and well-suited for DTOs, processing results, events, and fixed-structure messages.
- **Limitation:** Framework mechanisms relying on **inheritance-based subclass/proxy generation** cannot apply directly to a `final` record. Check the documentation and version of your framework/serializer/ORM before using records as entities or proxy-required objects.
- **Alternatives:** Design around interfaces, composition, factories, or adapters; records can implement interfaces and declare appropriate domain methods.

Do not use the “records are final” rule to assume all JSON, persistence, or dependency-injection libraries natively support records; actual support depends on library version and integration approach.

## 9. Common Compilation Errors

The snippets below are **intentionally invalid** to illustrate restrictions; do not combine them into one file to run:

| Invalid Code | Why It Is Invalid | Correct Approach |
| --- | --- | --- |
| `record A(int n) extends Base {}` | Records have no `extends` clause. | Use a regular class if extending `Base` is required; or an interface for contracts only. |
| `record A(int n) extends Record {}` | Even the mandatory superclass cannot be declared explicitly. | Write `record A(int n) {}`. |
| `class B extends A {}` where `A` is a record | Records are implicitly `final`. | Use composition or interfaces. |
| `class B extends java.lang.Record {}` | Only record classes can extend `java.lang.Record`. | Declare using `record`. |
| `abstract record A(int n) {}` | Records cannot be `abstract`. | For an abstract contract type, use an interface or regular class. |
| `sealed record A(int n) {}` | Records cannot be `sealed`. | Use a `sealed interface` implemented by records. |
| `record A(int n) { int extra; }` | Cannot declare instance fields outside components. | Put data in the record header or compute via a method. |
| `new Record()` | `Record` is abstract and its constructor is not public to applications. | Instantiate a concrete record class. |
| `Record r = new A(1); r.n();` | Type `Record` does not declare `A`'s specific `n()` accessor. | Use type `A` or an interface declaring the method. |
| `record` containing an `abstract`/`native` instance method | Records forbid these method modifiers per JLS. | Use normal Java implementations. |

**Commonly confused valid case:** `final record A(int n) {}` is **valid**; `final` is redundant, not an error. Do not teach that “records forbid all `final`-related modifiers.”

## 10. Verification Workflow in Real Projects

When evaluating a design that uses records, proceed step by step:

1. **Identify the data role:** Is this a fixed set of components to pass around, or an entity with a complex lifecycle/subclasses/identity?
2. **Check inheritance needs:** If it must `extends` another class, a record does not fit. If multiple implementations only share a contract, use `implements` with an interface.
3. **Verify `Record`'s actual API:** Do not assume `Record` exposes every record's accessors. Use concrete types/interfaces or controlled reflection.
4. **Verify immutability:** Are components primitives, `String`/value types, or mutable arrays/lists/objects? Are defensive copies/validation needed?
5. **Check compatibility:** Records have been finalized since Java 16; pick a supported JDK/toolchain. Use `javac --release 17` (or your target release) to verify.
6. **Check frameworks:** Does a proxy, serializer, or mapper require a no-arg constructor, setters, or subclassing? Check docs for your actual library version.
7. **Test the contract:** Test canonical construction, `equals/hashCode`, accessor behavior, immutability, and execution on the target runtime.

You do not need to check `final` via reflection in everyday usage; the examples above use reflection solely to **verify and learn the language mechanism**. In production code, the guarantees are enforced directly by the compiler.

## 11. Self-Check

**Question 1.** Given `record Key(String value) {}`, what does `Key.class.getSuperclass()` return? Can you create `class ExtendedKey extends Key`?

**Answer:** It returns `java.lang.Record`. You cannot extend `Key` because record classes are implicitly final.

**Question 2.** Can you write `record Event(String id) extends java.lang.Record {}` to make the superclass explicit?

**Answer:** No. Record declarations have no `extends` clause; the direct superclass `java.lang.Record` is assigned automatically by the language.

**Question 3.** Does `java.lang.Record.class.isRecord()` return true? Why?

**Answer:** It returns `false`. It is an abstract base class, not a class declared with `record`. Only a concrete record like `record Event(String id) {}` returns `true` when calling `Event.class.isRecord()`.

**Question 4.** Is `record User(String name) implements Named {}` valid when `Named` declares `String name();`?

**Answer:** Yes. The record's `name()` accessor provides a matching implementation for the interface. A record is final, yet can still implement interfaces.

**Question 5.** Can a record serve as a permitted branch of a `sealed interface`?

**Answer:** Yes. A final record is a valid permitted implementation in a sealed interface model; you neither need nor are allowed to write `sealed record`.

**Question 6.** Does `record Data(byte[] bytes) {}` guarantee the array is immutable?

**Answer:** No. The component field is final, but the array itself remains mutable; evaluate defensive copying on construction/access and `equals` semantics if immutable value semantics are desired.

**Question 7.** Why should you avoid parsing strings from `record.toString()` to extract components?

**Answer:** Javadoc makes no commitment to keep a specific string format stable across implementations/JDKs. Retrieve values via accessors or a serialization API with an explicit format contract.

## 12. Official Reference Documentation

1. [Java Language Specification (Java SE 25) — `8.10 Record Classes`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10): implicit `final`, invalid modifiers, `Record` superclass, components, members, and constructors.
2. [JLS `8.1.4 Superclasses`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.4): `java.lang.Record` can only be extended by record classes; records have no `extends` clause.
3. [Javadoc Java SE 25 — `java.lang.Record`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html): abstract class, three `equals/hashCode/toString` methods, copy invariant, and shallow immutability.
4. [Javadoc Java SE 25 — `java.lang.Class`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): `isRecord()`, `getRecordComponents()`, and `getSuperclass()`.
5. [Oracle Java SE 25 — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): examples of records, interfaces, allowed members, reflection, and inheritance restrictions.
6. [JEP 395 — Records](https://openjdk.org/jeps/395): finalization history in Java 16 and design rationale; use only the finalized feature for current applications.

**Technical Conclusion:** A record is **a concrete, final class with direct superclass `java.lang.Record`**, holding components and accessors on the record class itself. It **cannot extend arbitrary classes and cannot be subclassed**, yet **can implement interfaces**. `final` protects the class structure and component fields; deep immutability of referenced data remains up to program design.