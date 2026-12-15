# Header, Components, and Body of a `record` Declaration (Modern Java)

## 1. Objectives and Scope

A `record` is a kind of class in Java used to represent **a set of data values with a fixed structure**. Rather than manually writing repetitive fields, constructors, accessors, `equals`, `hashCode`, and `toString`, you declare the **data components** (record components) directly in the **header**, and write only the necessary logic in the **body**.

The structure this lesson focuses on is:

~~~java
record RecordName(Type1 component1, Type2 component2) {
    // Declarations inside the body if needed.
}
~~~

In Java 14, records were introduced as a **preview** feature; the feature was officially finalized in **Java 16 (JEP 395)** and continues to be used on modern JDKs. The examples below use **stable Java 17+ syntax**, without needing or instructing `--enable-preview`. This lesson presents only rules that remain valid in current Java.

After completing this lesson, you will be able to:

- Read and write **record names, optional type parameters, headers, component lists, `implements` clauses, and bodies** correctly.
- Explain how each component in the header is linked by Java to a `private final` field, a `public` accessor, and a canonical constructor parameter.
- Distinguish Java-generated members from declarations allowed in the body: constructors, instance methods, static members, and nested types.
- Choose between a normal canonical constructor and a **compact canonical constructor** for validating/normalizing data.
- Recognize the limits of records: no extra instance fields, no instance initializers, no arbitrary class inheritance, and **only reference-level immutability (shallow immutability)**.

## 2. Full Structure: Record Declaration

General form:

~~~java
[modifiers] record RecordName<T...>(ComponentList) implements Interface1, Interface2 {
    // Record body
}
~~~

This is an **illustrative grammar template**, not standalone compilable Java code. The parts to understand:

| Part | Role | Required? |
| --- | --- | --- |
| `record` | Declares a record class type | Yes |
| `RecordName` | Type name, usually written in PascalCase | Yes |
| `<T...>` | Generic type parameters, e.g., `<T>` or `<K, V>` | No |
| `(...)` | **Record header** containing components; can be empty | Yes |
| `Type name` | **Record component**: name and type of a value in the record state | Components themselves are optional |
| `implements ...` | Declares interfaces implemented by the record | No |
| `{ ... }` | **Record body**, can be empty | Yes |

Minimal examples:

~~~java
record Point(int x, int y) {}
record Marker() {}
record Pair<L, R>(L left, R right) {}
~~~

The three declarations above are **separate types**; they do not all need to be placed in one file as `public` types. `Point` has two components, `Marker` has none, and `Pair` is a generic record with two components whose types are specified at use site.

For records with components, **the order in the header matters**:

~~~java
Point p = new Point(3, 7);  // x = 3, y = 7
int first = p.x();          // 3
int second = p.y();         // 7
~~~

`new Point(3, 7)` passes values in the order `x` then `y`. Java does not match arguments by parameter name at constructor call sites. Reordering components changes the constructor contract, so evaluate carefully before altering an API.

## 3. Record Header and Components

Given the declaration:

~~~java
public record Student(String id, String name, int age) {}
~~~

The **header** is `(String id, String name, int age)`. Each type–name pair is a **component**:

- `String id`: component `id` of type `String`.
- `String name`: component `name` of type `String`.
- `int age`: component `age` of type `int`.

This is the **state specification of the record**, not merely the parameter list of a hand-written constructor. From the header, Java provides corresponding members:

| Component Declaration | Corresponding Member or Behavior |
| --- | --- |
| `String id` | `private final String id` field and `public String id()` accessor |
| `String name` | `private final String name` field and `public String name()` accessor |
| `int age` | `private final int age` field and `public int age()` accessor |
| Entire header | Canonical constructor accepting `(String id, String name, int age)` in exact order |
| Full set of components | Implementations of `equals(Object)`, `hashCode()`, `toString()` when not explicitly declared |

These members serve as an **equivalent conceptual model**, not code to copy into the body; the compiler generates the appropriate pieces. Specifically:

1. Accessor names **match component names**, e.g., `student.id()`, **not** `getId()` by default.
2. Component fields are `private final`; code outside the record **cannot** read `student.id` or assign `student.age = 19`.
3. For a `public` record, component accessors are `public`. The canonical constructor must have access at least as permissive as the record itself.
4. Default `equals`, `hashCode`, and `toString` are derived from the components; records fit cases modeling value semantics rather than object identity.
5. **Names, types, and order** of components are a critical part of a record's public contract.

### 3.1. Component Types and Advanced Declarations

Components must declare explicit types; you can use primitives (`int`, `long`), reference types (`String`), generics (`List<String>`), type parameters (`T`), or arrays. Appropriate annotations can be placed on components, such as validation annotations from a library your project actually uses; `record` itself does not automatically execute validation.

Java also allows a **varargs component in the last position**, e.g., `record Batch(String name, int... ids) {}`. However, varargs uses an **array**, introducing mutable reference risks; you must actively guard data if immutability is required. For learning examples and new data models, stick to clear component types first; avoid adding varargs unless actually needed.

### 3.2. How Does the Header Differ from the Body?

~~~java
record Rectangle(int width, int height) {   // HEADER: width, height
    int area() {                            // BODY: instance method
        return width * height;
    }
}
~~~

`width` and `height` belong to the **header** and describe the record's data. The `area()` method belongs to the **body**, using the existing values to compute a result. `area` **is not a record component** and does not become a new stored field or an extra element in the canonical constructor.

## 4. What Can Be Declared in the Record Body?

The record body sits between `{` and `}`, and may be empty. When behavior is needed, you can add:

- A **compact canonical constructor** to validate, normalize, and safeguard component data.
- A **normal canonical constructor** with a parameter list matching the header; or **auxiliary constructors** with different parameters, provided they follow constructor delegation rules.
- **Instance methods**, such as `area()`, `displayName()`, or `withTitle(...)`.
- **Static fields/methods**, constants, static initializers, and nested types.
- Explicit accessors or `equals`/`hashCode`/`toString` when there is a real reason and while preserving the value contract.

The body **cannot** declare additional instance fields of its own (e.g., `private int counter;`), cannot contain instance initializers `{ ... }`, and cannot replace component storage with mutable instance state. `abstract` or `native` methods cannot be declared in the body either.

Example of valid methods and static fields:

~~~java
record Product(String sku, long cents) {
    private static final String CURRENCY = "VND";

    String priceLabel() {
        return cents + " " + CURRENCY;
    }

    Product withPrice(long newCents) {
        return new Product(sku, newCents);
    }
}
~~~

`priceLabel()` is logic over `sku`/`cents`; `withPrice(...)` returns a **new record** without mutating the current record. `CURRENCY` is a `static` member, not per-instance state, and is not included as a component in `equals`.

### 4.1. A Record Is Still a Java Class

A record implicitly extends `java.lang.Record` and is **implicitly `final`**. Thus you cannot declare `record A(...) extends SomeClass` and cannot create a subclass of a record. However, a record **is allowed to implement interfaces**, such as `record Entry(...) implements Comparable<Entry>` when the required method is implemented.

A record can be a top-level type, member type, or local type. **Nested records are implicitly `static`**; this is handy when placing a data-describing record inside the class that uses it.

## 5. Runnable Example: Header, Components, Body, and Constructors

Save the following complete program to **`RecordStructureDemo.java`**. The code uses stable features available in Java 17, including generic records, body methods, compact constructors, auxiliary constructors, and checking `Class.isRecord()`.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class RecordStructureDemo {
    interface Named {
        String displayName();
    }

    public record Course(String code, String title, List<String> tags)
            implements Named {
        private static final String PREFIX = "COURSE";

        public Course {
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(title, "title");
            Objects.requireNonNull(tags, "tags");

            code = code.strip().toUpperCase(Locale.ROOT);
            title = title.strip();
            if (code.isBlank() || title.isBlank()) {
                throw new IllegalArgumentException("code/title cannot be blank");
            }
            tags = List.copyOf(tags);
        }

        public Course(String code, String title) {
            this(code, title, List.of());
        }

        @Override
        public String displayName() {
            return PREFIX + ": " + code + " - " + title;
        }

        public Course withTitle(String newTitle) {
            return new Course(code, newTitle, tags);
        }
    }

    public record Pair<L, R>(L left, R right) {
    }

    public static void main(String[] args) {
        List<String> originalTags = new ArrayList<>(List.of("core", "java"));
        Course course = new Course(" java14 ", "  Record syntax  ", originalTags);
        originalTags.add("added-later");

        Course same = new Course("JAVA14", "Record syntax", List.of("core", "java"));

        System.out.println("Components: " + course.code() + " | " + course.title());
        System.out.println("Tags: " + course.tags());
        System.out.println("Display: " + course.displayName());
        System.out.println("Same value: " + course.equals(same));
        System.out.println("Default tags: " + new Course("JAVA17", "Examples").tags());
        System.out.println("Copied title: " + course.withTitle("More examples").title());
        System.out.println("Pair: " + new Pair<>(3, "ok"));
        System.out.println("Is record: " + Course.class.isRecord());
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 --release 17 RecordStructureDemo.java
java RecordStructureDemo
~~~

**Verified stdout:**

~~~text
Components: JAVA14 | Record syntax
Tags: [core, java]
Display: COURSE: JAVA14 - Record syntax
Same value: true
Default tags: []
Copied title: More examples
Pair: Pair[left=3, right=ok]
Is record: true
~~~

### 5.1. Dissecting the `Course` Header

~~~java
public record Course(String code, String title, List<String> tags)
        implements Named
~~~

- `Course` is the **record name**.
- `String code`, `String title`, `List<String> tags` are the **three components**, in exact order.
- Because the record is `public`, accessors `code()`, `title()`, and `tags()` are `public`.
- `implements Named` requires `Course` to have a `displayName()` method; the body implements it.
- `new Course(...)` accepts three arguments in the canonical constructor. The two-argument constructor in the body is an **overload** we defined ourselves.

### 5.2. Dissecting the `Course` Body

The body defines:

- `PREFIX`: a `static final` constant, excluded from the header and not a component.
- `public Course { ... }`: a **compact canonical constructor**, validating and normalizing component values.
- `public Course(String code, String title)`: an auxiliary constructor delegating to the canonical constructor via `this(code, title, List.of())`.
- `displayName()`: an instance method implementing the `Named` interface.
- `withTitle(...)`: an instance method returning a new `Course` instance.

When `"added-later"` is added to `originalTags` after creating the record, `course.tags()` still contains only `[core, java]` because the compact constructor called `List.copyOf(tags)`. `course.equals(same)` is `true` because corresponding component data values are equal, without the two references needing to point to the same object.

### 5.3. Generic Records Follow the Same Header Principle

~~~java
public record Pair<L, R>(L left, R right) {}
~~~

`<L, R>` are the **type parameters**, and `(L left, R right)` is the **header**. In the program, `new Pair<>(3, "ok")` creates a `Pair<Integer, String>`, and default `toString` prints `Pair[left=3, right=ok]`.

## 6. Canonical Constructors: Implicit, Explicit Normal, and Compact

Every record has a **canonical constructor** matching the types, names, and order of components in the header. There are three common forms:

### 6.1. Undeclared: Compiler Generates the Constructor

~~~java
record Coordinate(int x, int y) {}
~~~

When you write `new Coordinate(1, 2)`, the implicit constructor receives `x = 1`, `y = 2` and initializes both component fields. No assignment statements need to be written in the body.

### 6.2. Normal Canonical Constructor: Full Parameter List Declared

Standalone file **`ValidRange.java`**:

~~~java
public record ValidRange(int min, int max) {
    public ValidRange(int min, int max) {
        if (min > max) {
            throw new IllegalArgumentException("min > max");
        }
        this.min = min;
        this.max = max;
    }
}
~~~

Here `public ValidRange(int min, int max)` is an **explicit** canonical constructor whose signature matches the header. In this form, your code must explicitly assign all `final` component fields inside the constructor. This snippet has also been verified to compile with `javac --release 17`.

### 6.3. Compact Canonical Constructor: Without Repeating the Parameter List

~~~java
record Positive(int value) {
    Positive {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
    }
}
~~~

The syntax `Positive { ... }` **has no `(...)`**. Java generates the implicit parameters from the header and **automatically initializes the component fields after the compact constructor body completes normally**. You only need to write validation or normalization logic.

You can **reassign implicit parameters** to normalize them, as in the `Course` example:

~~~java
public Course {
    code = code.strip().toUpperCase(Locale.ROOT);
    // Compiler will assign this.code = code after the body finishes normally.
}
~~~

The snippet above is an **illustrative excerpt** from the `Course` constructor; when placed into a complete program, it requires the proper record declaration and imports. **Do not write `this.code = code;` inside a compact constructor**: Java forbids directly assigning to component fields within a compact constructor body. Nor can you use `return;` to exit a compact constructor; if the data is invalid, throw an exception.

A record has only **one canonical constructor**. You cannot declare both a normal canonical constructor and a compact canonical constructor for the same record. **Auxiliary** constructors with different parameter lists must delegate to a constructor of the same record using `this(...)` (directly or through a constructor chain), ensuring the canonical constructor ultimately initializes every component.

## 7. Structural Restrictions You Must Follow

| Syntax or Action | Valid? | Explanation |
| --- | --- | --- |
| `record Id(String value) {}` | Yes | Header defines the component |
| `record Empty() {}` | Yes | Header can be empty |
| `record Duo<A, B>(A a, B b) {}` | Yes | Generic record |
| `record Item(String name) implements Named { ... }` | Yes if interface is fully implemented | Records can implement interfaces |
| `private static final int LIMIT = 10;` in body | Yes | Static fields are not instance state |
| `int length() { return name.length(); }` in body | Yes if `name` exists | Computed instance method |
| `private int extra;` in body | **No** | Records forbid declaring extra instance fields |
| Instance initializer block `{ ... }` in body | **No** | Records forbid instance initializers |
| `record Child(...) extends Parent { }` | **No** | Records cannot have an `extends` clause |
| `abstract record Sample(...) {}` | **No** | Records are implicitly `final`, cannot be `abstract` |
| `record R(int n) { R { this.n = n; } }` | **No** | Compact constructors cannot assign component fields directly |

**A common confusion:** The fact that records have compiler-generated `private final` member fields **does not mean** programmers can declare additional instance fields inside the body. A record's instance state is strictly determined by the components in its header.

### 7.1. Records Hold Data, But Are Not Deeply Immutable

`final` prevents reassigning the **field reference**, not mutating the **mutable object** that reference points to. For example:

~~~java
record Basket(List<String> items) {}

List<String> items = new ArrayList<>();
items.add("A");
Basket basket = new Basket(items);
items.add("B");                // basket.items() sees "B" as well.
basket.items().add("C");       // Can mutate if the underlying List allows it.
~~~

This is an **illustrative snippet** placed in a scope with `List` and `ArrayList` imported. `Basket` does not copy the list automatically. Therefore, using a record **does not automatically** confer deep immutability.

If you want to prevent modification of the stored list, do as `Course` did: validate input and use `List.copyOf(items)` in a compact constructor. `List.copyOf` produces a list that cannot be modified with `add/remove` and does not retain the mutable input list; however, **object elements** inside the list can still be mutable. Arrays and nested objects also require corresponding copying/protection mechanisms, including when read via accessors.

### 7.2. Keep Records True to Their Published Data

Records are designed as **transparent data carriers**. If you declare a custom accessor, follow the convention: reconstructing a record from all accessors of an instance should preserve value equality under the record contract. If you override `equals`, `hashCode`, or `toString`, understand and preserve consistent value semantics; do not alter them arbitrarily merely for formatting differences. Operations like `withX(...)` returning a new record are generally much clearer than wanting setters.

## 8. When Should Data Go in the Header vs. the Body?

Ask: **“Is this piece of information part of the public value state that participates in the record's value identity?”**

| Need | Where to Put It? | Example |
| --- | --- | --- |
| Course code and title | Header | `record Course(String code, String title)` |
| Tag list belonging to course data | Header | `List<String> tags` |
| Normalizing course code during object construction | Body, canonical constructor | `code = code.strip().toUpperCase(...)` |
| Computing display string from components | Body, instance method | `displayName()` |
| Creating a new instance with an updated title | Body, instance method | `withTitle(String title)` |
| Constant shared across all instances | Body, static field | `static final String PREFIX` |
| Hidden instance state that increments/decrements independently | Not suitable for a record | Choose a regular class when modeling mutable state |

**Rule of thumb:** The header declares the **constituent data**; the body describes **initialization and behavior**. Do not place derived values like `area()` in the header if they can always be computed from other components; avoid adding redundant components that could fall out of sync with their source.

## 9. Common Mistakes and Fixes

### Mistake 1 — Confusing Accessors with JavaBean Getters

~~~java
record User(String username) {}
// new User("mai").getUsername(); // Wrong unless you manually declare getUsername().
String value = new User("mai").username();  // Correct.
~~~

A record provides `username()`; it does not automatically generate `getUsername()`.

### Mistake 2 — Trying to Mutate a Component After Construction

~~~java
record Point(int x, int y) {}
// Point p = new Point(1, 2);
// p.x = 9; // Wrong: field is private and final.
~~~

If you need a new value, create `new Point(9, p.y())` or define a method that returns a new record.

### Mistake 3 — Adding an Instance Field in the Body

~~~java
// Invalid:
record User(String name) {
    // private int loginCount; // Compile error if uncommented.
}
~~~

If `loginCount` is part of the record's data state, add `int loginCount` to the header and accept it as a component. If the counter changes continuously over an object's lifecycle, consider using a **regular class**.

### Mistake 4 — Confusing a Compact Constructor with a Normal Constructor

~~~java
record Age(int years) {
    Age {
        if (years < 0) throw new IllegalArgumentException("negative age");
    }
}
~~~

In a compact constructor, do not write `Age(int years)` and do not assign `this.years`. If you want to write out parameters and field assignments explicitly, use a **normal canonical constructor** and initialize the fields yourself.

### Mistake 5 — Forgetting Shallow Immutability

`record Data(byte[] payload) {}` only stores a reference to the array. Callers can mutate elements of the array. To protect state, **copy the array on input and on output** (if the accessor exposes the array); for lists, use an appropriate snapshot collection such as `List.copyOf` and consider element mutability.

### Mistake 6 — Using the Wrong Compilation Version

Modern record declarations became permanent in Java 16. If you compile with `--release 14`, records only existed in their historical preview phase and cannot be used as standard syntax. For the stable examples in this lesson, use JDK 17+ with `--release 17` or a newer Java version supported by your project.

## 10. Hands-On Exercise

Write a record `Score(String subject, int points)` satisfying these requirements:

1. The header has exactly two components: subject name `String subject` and score `int points`.
2. A compact constructor rejects `subject == null`, an empty name after `strip()`, or points outside the range `0..100`.
3. Normalize `subject` using `strip()`.
4. Add a method `boolean passed()` to the body returning `true` when points are `50` or higher.
5. Add no extra instance fields.

**Reference solution** (place in file `Score.java`):

~~~java
import java.util.Objects;

public record Score(String subject, int points) {
    public Score {
        Objects.requireNonNull(subject, "subject");
        subject = subject.strip();
        if (subject.isEmpty()) {
            throw new IllegalArgumentException("subject is blank");
        }
        if (points < 0 || points > 100) {
            throw new IllegalArgumentException("points out of range");
        }
    }

    public boolean passed() {
        return points >= 50;
    }
}
~~~

Verify by creating `new Score(" Java ", 90)` and calling `subject()` and `passed()`: the results are `"Java"` and `true`, respectively. `new Score("", 80)` and `new Score("Java", 120)` both throw `IllegalArgumentException`. This exercise shows how the **header** defines data, the **constructor** constrains data, and **body methods** express behavior.

## 11. Key Takeaways

- Fundamental syntax: `record Name(ComponentType name, ...) { body }`; generics and `implements` can be added as needed.
- The header defines the **component list**, canonical constructor parameter order, component fields, and accessors; the body only adds validation, normalization, methods, and permitted Java members.
- Java generates accessors matching component names (`name()`), `private final` component fields, and standard value methods (`equals`/`hashCode`/`toString`).
- A compact canonical constructor is a concise choice for validation/normalization; overloaded constructors must delegate so that all components end up properly initialized.
- Records are implicitly `final`, extend `java.lang.Record`, allow no instance fields outside the header, and allow no instance initializers; `final` references **do not guarantee deep immutability**.
- The rules in this lesson have been a **permanent feature since Java 16**, stable for use in Java 17 and newer releases.

**Official documentation for deeper reading:**
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): design and finalization of records in Java 16.
- [Oracle Java SE 17 — Record Classes](https://docs.oracle.com/en/java/javase/17/language/records.html): guide to writing records, components, and constructors.
- [Java Language Specification SE 25, `8.10 — Record Classes`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10): authoritative rules for headers, components, bodies, members, and constructors.