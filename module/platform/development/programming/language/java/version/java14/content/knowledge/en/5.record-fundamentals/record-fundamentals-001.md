# Records in Java: A Type Describing a Named Set of Data

> **Java 14 Module Context — Record Fundamentals:** `record` was introduced as a *preview* feature in Java 14, but **only became a permanent feature in Java 16 (JEP 395)**. Because this lesson retains only knowledge that applies today, all examples below use the **finalized record syntax** on a supported JDK (such as JDK 21 or 25). Do not install an obsolete JDK 14 and do not enable `--enable-preview`.

## 1. Objectives

After this lesson, you will be able to:

1. Explain why a `record` expresses **a named data type with a set of named, explicitly typed components**, rather than just a list of values.
2. Declare a `record`, instantiate it via its constructor, and access data through its **component accessors**.
3. Understand the members Java automatically generates: `private final` fields, canonical constructor, `equals`, `hashCode`, and `toString`.
4. Distinguish between **unreassignable component fields** and **deep immutability**; know how to use defensive copies when working with collections or arrays.
5. Enforce data validity using a **compact canonical constructor**.
6. Know when to use a `record` and when to keep a regular `class`; avoid treating `record` as the default replacement for every class.

## 2. Core Idea: What Does “A Named Set of Data” Mean?

Suppose you want to represent information about a course. The course data consists of:

- `title`: course title, of type `String`;
- `lessons`: number of lessons, of type `int`;
- `published`: publication status, of type `boolean`.

If you only use `List<Object>` or `Object[]`, the reader has to remember what element 0, 1, and 2 mean; the data types at each position are not explicitly checked either. If you only use a `Map<String, Object>`, the key names carry meaning, but typos in key names and type-casting errors typically surface only at runtime.

`record` provides a **nominal type** with its own name:

~~~java
record Course(String title, int lessons, boolean published) {}
~~~

Read this declaration line as a data contract:

- **`Course`** is the **type name**; it can be used as a variable type, parameter type, method return type, and collection element type.
- **`title`, `lessons`, `published`** are three *record components*. Each component has a **name, type, and order** in the **record header** (`(...)`).
- The set of components is a **fixed data shape** exposed through the API. Java generates the corresponding constructor and accessor methods.
- Each value `new Course(...)` is an **object** of class `Course`; a `record` is still a kind of class, not an unnamed tuple and not a database record.
- Header order matters when calling the constructor: `new Course("Java", 12, true)` matches the order `String, int, boolean`.

By looking at the `Course` type, a programmer knows **what components** a `Course` value consists of without having to read a boilerplate block of manual getters/setters.

**Two types with the same “shape” are still distinct:** `record CourseId(long value) {}` and `record StudentId(long value) {}` are **two separate types**. They cannot be used interchangeably simply because both have a single component of type `long`. This is an important difference from untyped or generically shaped data.

## 3. Finalized `record` Syntax

Common structure:

~~~java
[accessModifier] record RecordName(Type1 component1, Type2 component2) {
    // Constructors, methods, static members (optional)
}
~~~

The `[]` brackets in the line above indicate an optional part for syntax explanation, **not Java code that compiles verbatim**.

Valid cases:

~~~java
record Point(int x, int y) {}

record Tag(String value) {}

record EmptyMarker() {}

record Pair<L, R>(L left, R right) {}
~~~

- `Point` stores two coordinates named `x` and `y`.
- `Tag` creates a distinct type carrying a single `String` value; useful when you want to avoid mixing up strings that have different meanings.
- `EmptyMarker` shows that a header can be empty, though this is usually unnecessary for data-modeling applications.
- `Pair<L, R>` is a **generic record**; Java allows type parameters on records.

A `record` declaration can be at file top level, nested inside a class, or declared locally within an allowed scope. A nested record is **implicitly static**, so it does not implicitly hold a reference to an instance of the enclosing class.

### Automatically Generated Members

For `record Point(int x, int y) {}`, Java provides:

| Member | Meaning |
| --- | --- |
| `private final int x` and `private final int y` fields | Store the state corresponding to the components; cannot be reassigned after initialization. |
| Canonical constructor `Point(int x, int y)` | Accepts all components in order and initializes them. |
| `public int x()` and `public int y()` | Accessor methods with the **exact component names**, not using the `getX()` convention by default. |
| `equals(Object)` | Compares records of the **same type** by component values, according to Java's rules. |
| `hashCode()` | Computes a hash consistent with `equals` from the components. |
| `toString()` | Provides a string representation of the record, including the record name and component names/values. |

This is **language behavior**—no plugins, annotations, or getter-generation libraries are needed. You can declare additional methods if they support the meaning of the data, but the primary API is determined by the header.

Note: `toString()` is convenient for inspecting data, **its format should not be used as a data-interchange protocol**, and an entire record should not be logged by default if its components contain sensitive information.

## 4. Standalone Example: A Record Holding a Named Dataset

Create the file **`RecordBasicsDemo.java`**:

~~~java
record Learner(String name, int age) {}

public class RecordBasicsDemo {
    public static void main(String[] args) {
        Learner first = new Learner("Lan", 22);
        Learner same = new Learner("Lan", 22);
        Learner other = new Learner("Minh", 22);

        System.out.println(first.name() + " / " + first.age());
        System.out.println(first.equals(same));
        System.out.println(first.equals(other));
        System.out.println(first.hashCode() == same.hashCode());
    }
}
~~~

Compile and run on a current JDK, such as JDK 21 or JDK 25:

~~~bash
javac --release 17 RecordBasicsDemo.java
java RecordBasicsDemo
~~~

**Exact output:**

~~~text
Lan / 22
true
false
true
~~~

Line-by-line analysis:

1. `Learner first = new Learner("Lan", 22);` invokes the canonical constructor with parameters `String name` and `int age`. No constructor needs to be written when there is no special validation logic.
2. `first.name()` and `first.age()` are the **component accessors**. `first.getName()` **is not automatically generated**. An IDE may show method suggestions, but the actual names are `name()` and `age()`.
3. `first.equals(same)` returns `true` because both are `Learner` instances and their corresponding components are equal. The two references still point to **two distinct objects**.
4. `first.equals(other)` returns `false` because `name` differs.
5. Two objects equal according to `equals` must have the same `hashCode`. The specific hash value is not something you need to memorize.

At declaration time, `Learner` is just one line, yet carries the full semantics of a **data carrier class**. No setters are generated because a record represents component values that are fixed at construction time.

## 5. Why Do Component Names Matter?

Compare three ways of describing the same data:

~~~java
// Approach 1: data without a dedicated type
String title = "Java";
int lessonCount = 12;

// Approach 2: record type with domain meaning
record Course(String title, int lessons) {}
Course course = new Course("Java", 12);

// Approach 3: dedicated type for an identifier
record CourseId(long value) {}
CourseId id = new CourseId(101L);
~~~

The snippets above are **illustrative syntax fragments**; record and variable declarations must be placed in valid positions within a Java program.

In **Approach 1**, a method accepting two parameters can be called with arguments in the wrong order, especially when multiple parameters share the same type. **Approach 2** bundles the attributes into a single unified `Course` value, making it easy to pass around and compare in the program. **Approach 3** gives a type name to an identifier: instead of passing around an ambiguous `long` everywhere, we can explicitly specify `CourseId`.

Giving clear names to records and components makes the API **self-describing**. For example, `course.lessons()` is much clearer than accessing `values[1]` or casting from `map.get("lessons")`. When the record header changes, callers and constructor invocations may need to be updated; that is precisely the benefit of a **compile-time checked data contract**.

**A record is not a “raw data-only struct”:** a record can still have methods, custom constructors, interfaces, and validation logic. This design fits when **all essential state** of an object is described by components exposed through the API.

## 6. What Constraints Do Records Have?

According to the current Java specification:

- A record is an **implicitly `final` class**: you cannot use `extends` to subclass a record. A record cannot be declared `abstract` either.
- A record directly extends `java.lang.Record` as mandated by the language; you **do not write** `extends Record` or `extends SomeClass` in a record declaration.
- A record **can `implements` interfaces**.
- You cannot declare additional **instance fields** beyond the components; you can declare **static fields/constants**, methods, and other valid members.
- A record cannot have an **instance initializer block** to set up additional state like a regular class.
- Components are stored in `private final` fields, and accessors are `public`. There are no default setters.
- A record cannot use component names that match parameterless `Object` methods such as `toString`, `hashCode`, or `getClass`.
- A no-argument constructor **is not automatically generated** if the header has components. To support additional ways of creating values, you can use a static factory or an auxiliary constructor that properly delegates to the canonical constructor.

An example of a record implementing an interface:

~~~java
interface Named {
    String name();
}

record Project(String name, int tasks) implements Named {
    boolean hasTasks() {
        return tasks > 0;
    }

    static Project empty(String name) {
        return new Project(name, 0);
    }
}
~~~

This is a **type definition fragment**, without `main`. Java automatically provides `Project.name()`, which satisfies `Named.name()`; `hasTasks()` is a method computed from the components; `empty()` is a static factory. There is no hidden instance state outside `name` and `tasks`.

Create a record when you need to model **explicitly named data values**. Do not force a record to model objects with many mutable internal fields, complex state lifecycles, or class hierarchies requiring inheritance.

## 7. Protecting Data Validity with a Compact Canonical Constructor

A record generates a default constructor, but you can validate and normalize data upon object creation. A **compact constructor** is written in the form `RecordName { ... }`, without repeating the parameter list. Each parameter matching a component name is implicitly provided; after the block completes normally, Java automatically assigns the parameter values to the component fields.

Create the file **`RecordValidationDemo.java`**:

~~~java
import java.util.Objects;

record Course(String title, int lessons) {
    Course {
        Objects.requireNonNull(title, "title");
        title = title.strip();

        if (title.isEmpty()) {
            throw new IllegalArgumentException("title must not be blank");
        }
        if (lessons <= 0) {
            throw new IllegalArgumentException("lessons must be positive");
        }
    }
}

public class RecordValidationDemo {
    public static void main(String[] args) {
        Course course = new Course("  Java records  ", 8);
        System.out.println(course.title() + " / " + course.lessons());

        try {
            new Course("  ", 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid");
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 RecordValidationDemo.java
java RecordValidationDemo
~~~

Exact output:

~~~text
Java records / 8
invalid
~~~

**Why is the code above correct?**

- `Objects.requireNonNull(title, "title")` rejects `null` immediately upon instantiation. If `title == null`, it throws `NullPointerException` without entering the `IllegalArgumentException` branch below.
- `title = title.strip()` **normalizes the implicit parameter**, and Java automatically uses the parameter's value after the compact constructor block finishes to initialize the `title` field. You do not need to write `this.title = title;`.
- `lessons <= 0` is an explicitly stated domain constraint; when invalid, the constructor throws an exception and no `Course` object is created.
- For `new Course("  ", 0)`, the blank title is caught first; `catch (IllegalArgumentException)` prints `invalid`.

**Do not assign directly to component fields** inside a compact constructor: `this.title = ...` is illegal in this constructor body. Nor can you write `return` to exit early from a compact constructor. If there are multiple constructors, ensure they all lead to full state initialization under the canonical constructor contract.

The constructor is the right place to enforce **invariants** (conditions that must always hold after creation) on record values. However, shallow immutability still requires defensive handling for components referencing mutable objects; see the next section.

## 8. Shallow Immutability: `final` Does Not Mean Internal Data Cannot Change

A record has `private final` component fields, so you cannot reassign a field's reference after object creation. However, if a component points to a `List`, array, or mutable object, **the internal contents can still be modified**.

A common pitfall example:

~~~java
record ScoreArray(int[] values) {}
~~~

After creating `ScoreArray scores = new ScoreArray(array);`, Java prevents you from writing `scores.values = otherArray`. However, `scores.values()[0] = 99` can still mutate an array element if the array is non-empty.

In addition, the generated `equals` **does not perform deep comparison on arrays**: arrays themselves use reference equality. Two records holding two different array instances with identical elements will **not be equal**.

### Standalone Example with Arrays

Create the file **`RecordArrayDemo.java`**:

~~~java
import java.util.Arrays;

record ScoreArray(int[] values) {}

public class RecordArrayDemo {
    public static void main(String[] args) {
        ScoreArray first = new ScoreArray(new int[] {1, 2});
        ScoreArray second = new ScoreArray(new int[] {1, 2});

        System.out.println(first.equals(second));
        System.out.println(Arrays.equals(first.values(), second.values()));

        first.values()[0] = 99;
        System.out.println(first.values()[0]);
    }
}
~~~

Run:

~~~bash
javac --release 17 RecordArrayDemo.java
java RecordArrayDemo
~~~

Exact output:

~~~text
false
true
99
~~~

The three lines show: **arrays with equal contents** do not automatically make two records equal; and the default accessor returns **the array reference itself**, allowing its contents to be modified.

**Design choice:** if the data represents an unchanging set of values, prefer components with appropriate immutable types or make defensive copies. For arrays specifically, cloning in both the constructor and the accessor prevents modification via the reference, but **does not automatically switch `equals` to content comparison**; consider using an immutable `List` or implementing custom `equals/hashCode` consistent with the contract.

### Standalone Example: Copying a List on Record Creation

Create the file **`RecordSnapshotDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record CourseTags(String owner, List<String> tags) {
    CourseTags {
        Objects.requireNonNull(owner, "owner");
        tags = List.copyOf(tags);
    }
}

public class RecordSnapshotDemo {
    public static void main(String[] args) {
        List<String> original = new ArrayList<>(List.of("core", "api"));
        CourseTags snapshot = new CourseTags("Lan", original);

        original.add("extra");
        System.out.println(snapshot.tags());

        try {
            snapshot.tags().add("other");
        } catch (UnsupportedOperationException ex) {
            System.out.println("unmodifiable");
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 RecordSnapshotDemo.java
java RecordSnapshotDemo
~~~

Exact output:

~~~text
[core, api]
unmodifiable
~~~

Because `List.copyOf(tags)` creates/returns an **unmodifiable** list, `snapshot` is unaffected by `original.add("extra")`. The `String` elements are also immutable, making this a good example of a value-carrying record.

**Limitation to understand accurately:** `List.copyOf` does not deep-copy individual elements. If the list contains mutable objects, those objects can still be mutated through other references. `List.copyOf` also disallows the list component or any element inside it from being `null`. Choose component types and copying strategies according to your actual immutability requirements.

## 9. Value Comparison, Identity, and the Record Contract

A record is an **object** in Java, so it still has reference identity (`==`) like any normal object. The difference when modeling data is that Java automatically generates a meaningful `equals` based on **its components**.

Example:

~~~java
record Location(int x, int y) {}
record Offset(int x, int y) {}
~~~

These two lines are **type definition fragments**. Given:

~~~java
Location a = new Location(2, 3);
Location b = new Location(2, 3);
Offset c = new Offset(2, 3);
~~~

- `a == b` is `false` because they were created by two separate `new` expressions;
- `a.equals(b)` is `true` because they have the **same record type** and their corresponding component values are equal;
- `a.equals(c)` is `false` because `Location` and `Offset` are **two different types**, even though the data has the same shape.

This is the advantage of a **nominal type**: the type system protects the meaning of the data, while `equals` supports value semantics within a type.

For reference-typed components, the default `equals` follows the equality rules of the component's own type: `String.equals` compares text; `List.equals` compares elements in order; arrays use reference comparison. **Do not assume “every record performs deep comparison”**.

Customizing accessors or `equals/hashCode` requires care: records are designed to expose state transparently as declared in the header. If custom logic hides or unexpectedly transforms components, API consumers will struggle to reconstruct a record from the values returned by its accessors. Strive to preserve **transparency of data components**.

## 10. Generic Records and Small Structured Values

Create the file **`RecordGenericDemo.java`**:

~~~java
record Pair<L, R>(L left, R right) {}

public class RecordGenericDemo {
    public static void main(String[] args) {
        Pair<String, Integer> pair = new Pair<>("alpha", 42);
        System.out.println(pair.left() + " / " + pair.right());
    }
}
~~~

Run:

~~~bash
javac --release 17 RecordGenericDemo.java
java RecordGenericDemo
~~~

Exact output:

~~~text
alpha / 42
~~~

For important domain models, use meaningful names like `PriceRange`, `DateInterval`, or `CourseSummary` instead of using `Pair` everywhere. `Pair` demonstrates generic capability, but component names `left`/`right` usually convey less intent than component names in a specialized record.

Example:

~~~java
record DateInterval(java.time.LocalDate start,
                    java.time.LocalDate end) {}
~~~

You can add a compact constructor to verify that `start` is not after `end`. The type then carries a **domain invariant**: every successfully constructed `DateInterval` represents a valid time range. This is an example of a record both describing named values and enforcing data constraints.

## 11. Differences from a Regular `class`

| Criterion | `record` | Regular `class` |
| --- | --- | --- |
| Typical purpose | Represents a named, typed set of components acting as a data value | General-purpose: entities with identity, mutable objects, services, models with behavior/hierarchies |
| Instance fields | Auto-generated from header, `private final`; no extra instance fields allowed | Self-designed; can be mutable or `final` |
| Constructors | Has canonical constructor matching header; customizable for normalization/validation | Self-defined or receives a default constructor if eligible |
| Accessors | `componentName()` auto-generated | Getter names chosen by author/library |
| `equals/hashCode/toString` | Generated implementations based on components | Inherited from `Object` unless explicitly implemented |
| Class inheritance | Implicitly `final`, cannot extend other classes | Can support inheritance if designed to |
| Interfaces | Can implement interfaces | Can implement interfaces |
| State mutation | Cannot reassign component fields; can still hold references to mutable objects | Dependent on design |
| Fit for ORM models needing proxies/setters/custom constructors | Must check framework requirements; more commonly used as DTOs/projections than mutable entities | Generally more flexible for entities with mutable state lifecycles |

### When to Choose a Record

- Values passed across method boundaries: `CourseSummary`, `ApiResult`, `ValidationError`.
- Outputs of a computation: `PriceQuote`, `Statistics`, `Coordinates`.
- Query results, projections/DTOs (when supported by the library version).
- Immutable configuration values or snapshots without hidden state.
- Typed identifier values: `CustomerId`, `OrderId`.

### When to Consider a Class

- Objects with a **mutable lifecycle** and many state-changing operations.
- Models that need to extend an existing superclass or require proxies/subclasses per a library's contract.
- Instance state that does not belong in the public data contract; records do not allow adding extra instance fields.
- Frameworks requiring a no-arg constructor, setters, or mutability; verify framework version support before deciding.

**Do not equate “record” with “database record”.** A JPA entity has specific constructor, identity, and state-management requirements; records can be very useful for DTOs/projections returned from the data layer, but are not an automatic replacement for every entity.

## 12. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Studying the Java 14 module means I must install JDK 14 to learn records.” | No. Records in Java 14 were only a preview; the syntax became **finalized** in Java 16, so use a current JDK. |
| “Records became permanent in Java 14.” | No. **JEP 395 finalized them in Java 16**; Java 14/15 were historical preview stages. |
| “A record is just shorthand for a class with getters and setters.” | Records have a **fixed component API** and no default setters; they provide value semantics via `equals/hashCode`. |
| “Records are deeply immutable.” | Only guarantees `private final` component fields; mutable objects inside can still be modified. |
| “The accessor is named `getName()`.” | By default it is `name()`, matching the component name. |
| “`equals` deeply compares all data.” | Comparison depends on each component's equality rules; arrays are a common pitfall. |
| “Records and classes are two unrelated type systems.” | A record **is a special class**, implicitly extending `java.lang.Record`. |
| “Records cannot have methods.” | You can add methods, static factories, static fields, and implement interfaces. |
| “All records with the same components are the same type.” | Records are **nominal types**: `CourseId` does not automatically become `StudentId`. |
| “Use `toString()` to produce stable JSON.” | `toString` is for display/debugging, not a stable data-interchange format. |

## 13. How to Choose and Verify in Modern Projects

**Step 1 — Write down the data contract in plain words.** Answer: what components does this object hold, what are their names and types, and does its state need to change after creation? If all exposed state resides in stable components, a record is a good candidate.

**Step 2 — Choose an appropriate Java version.** Records have been permanent since **Java 16**. With currently supported LTS JDKs, you can use `--release 17` or your project's standardized version. Run `javac --help` to confirm which target versions the installed JDK still supports. **Do not use `--release 14` to compile records**, because records were not a permanent feature at that milestone.

**Step 3 — Choose component types that reflect true immutability.** For primitives and `String`, mutability risks are straightforward. For `List`, `Map`, arrays, or mutable objects, decide whether to copy, wrap as unmodifiable, or model with another value type.

**Step 4 — Validate in the constructor.** Check for `null`, value ranges, and relationships between components. Data normalization must be applied consistently at creation time.

**Step 5 — Test external behavior.** For a two-component record, verify: valid construction succeeds, invalid construction is rejected, accessors return expected values, `equals/hashCode` match domain semantics, and mutable inputs cannot break your declared immutability.

**Step 6 — Check library compatibility.** JSON/ORM/serialization tools may require specific versions or configurations to support records; consult the documentation for the libraries you use. Record accessors follow `componentName()`, so do not assume every tool relying on the `getX()` convention treats records identically to traditional JavaBeans.

**Step 7 — Evaluate header changes.** Adding, renaming, changing the type of, or reordering components can impact constructors, accessors, `equals`, and API clients. Treat these changes as changes to the **data type contract**.

## 14. Guided Exercises

### Exercise 1 — A Record Describing a Dataset

Create `record Product(String sku, String name, long price)`. In `main`, instantiate it with `"SKU-01"`, `"Keyboard"`, and `500_000L`; print `name()` and `price()`. Explain why all three components have **names and types**, and why `Product` is more meaningful than an `Object[]` array.

**Criteria:** code uses finalized record syntax, compiles cleanly on a Java 16+ target, and uses no setters.

### Exercise 2 — Equality

Create two `Product` objects with identical values and one object with a different `price`. Check `equals` for each pair, then explain the relationship between `equals` and `hashCode`. Do not compare the hash against a hardcoded number, as the specific hashing algorithm is not a contract to rely on.

### Exercise 3 — Data Validation

Add a compact constructor to reject blank `sku`, blank `name`, and `price < 0`. Normalize whitespace on `sku` and `name` with `strip()` before checking. For invalid inputs, ensure the constructor throws an exception and does not construct an invalid object.

### Exercise 4 — Shallow Immutability

Replace `Product` with `record Cart(String id, List<String> skuList)`. Construct the record from an `ArrayList`, modify the original list afterward, and observe what happens without copying. Add `skuList = List.copyOf(skuList);` to the compact constructor and verify that the record preserves its snapshot.

### Exercise 5 — Choosing Record vs. Class

An `OrderDraft` has quantities updated and items added/removed continuously, with a mutable state lifecycle. An `OrderSummary` holds only the order ID, total amount, and report generation timestamp. Justify choosing `class` or `record` for each case based on **state and behavior contracts**, not merely line count.

You have met the goal when you can **read a record header and accurately describe its type, component list, instantiation, access mechanism, equality, and immutability boundaries**.

## 15. Official Documentation Still Applicable

1. [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): record design and the Java 16 finalization milestone.
2. [Java Language Specification 25, `8.10 — Record Classes`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10): rules for record headers, components, constructors, members, and restrictions.
3. [Oracle Java 16 Language Guide — Record Classes](https://docs.oracle.com/en/java/javase/16/language/records.html): visual explanation of Java-generated members. Although targeting Java 16, the rules for **finalized records** remain the foundation of modern Java.
4. [JDK API — `java.lang.Record`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html): the record type contract and shallow immutability.
5. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): check JDK LTS lines and update policies when setting up environments.

**Key Takeaway:** `record` describes **a named data type** with **explicitly named, typed, and ordered components**. It reduces boilerplate, but more importantly makes the **data contract** transparent. Use the syntax finalized in Java 16, validate data in the constructor, and design carefully when components hold mutable objects.