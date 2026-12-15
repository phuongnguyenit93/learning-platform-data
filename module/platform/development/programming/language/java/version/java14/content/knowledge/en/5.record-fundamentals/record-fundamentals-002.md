# Records in Java: From Java 14 Preview to a Finalized Feature in Java 16

## 1. Why Understand the Journey from Java 14 to Java 16?

`record` is the syntax for declaring a **data class** (*record class*) in Java. Instead of repeating field, constructor, accessor, and comparison method declarations, you describe the data using **record components** directly in the declaration header:

```java
public record Coordinate(int x, int y) {}
```

`Coordinate` in this example is a **reference type** like any other Java class, but with a specialized template for data. `new Coordinate(2, 3)` creates an object with two components, `x` and `y`. From each component, the compiler provides a `private final` field, public accessors `x()`/`y()`, a canonical constructor, `equals`, `hashCode`, and `toString`.

The statement “records appeared in Java 14” is **historically accurate**, yet when writing modern software it is important to be precise: **Java 14 and Java 15 were only experimental (`preview`); starting with Java 16, records became a permanent feature (`finalized / permanent`).** Accordingly, the hands-on examples in this lesson use the standard syntax of **Java 16+**, which still works on modern JDKs and requires no preview flags.

## 2. Three Key Evolution Milestones

| Version | Specification Document | Record Status | Significance for Modern Learners |
| --- | --- | --- | --- |
| **Java 14 (2020)** | [JEP 359 — Records (Preview)](https://openjdk.org/jeps/359) | **First Preview** | Introduced record declarations and the transparent data-carrier mechanism; this is **historical context**, not a stability commitment |
| **Java 15 (2020)** | [JEP 384 — Records (Second Preview)](https://openjdk.org/jeps/384) | **Second Preview** | Incorporated feedback and added support for **local records** declared inside methods |
| **Java 16 (2021)** | [JEP 395 — Records](https://openjdk.org/jeps/395) | **Finalized, no longer preview** | Record syntax became a stable part of Java; restrictions on `static` members in inner classes were also relaxed, including nested records (nested records are implicitly `static`) |

**Interpreting the version milestones correctly:**

1. **Java 14** was the initial release to introduce and gather feedback on the `record` design. Do not interpret “available since Java 14” as “Java 14 is the stable baseline for using records in new applications.”
2. **Java 15** remained in preview; a notable addition was **local records**, i.e., records declared locally inside a method body to model temporary data for an algorithm.
3. **Java 16** is the milestone to remember when reading code and configuring builds: `record` is finalized, **requiring no `--enable-preview`**. In subsequent supported Java releases, this core syntax continues to apply.
4. Each preview belongs to its specific JDK version and may be subject to adjustments. When modernizing old experimental source code, **recompile and test against the target JDK**; do not treat `.class` files from preview builds as a stable binary format to reuse on newer JDKs.

The preview history explains the design's origins, while **the implementation rules in the following sections are all finalized Java 16+ record rules**.

## 3. What Is a Finalized Record and What Does the Compiler Generate?

Given the declaration:

```java
public record Product(String code, long price) {}
```

the compiler provides the pieces that authors of ordinary data classes usually have to write manually:

- **Two member fields:** `private final String code` and `private final long price`. Fields cannot be reassigned after the constructor completes.
- **Canonical constructor** whose signature matches the component list: `new Product(String code, long price)`.
- **Accessors**: `code()` and `price()`; JavaBeans-style getters like `getCode()` or `getPrice()` are **not automatically generated**.
- **`equals(Object)` and `hashCode()`** based on the components, allowing data comparison of two objects of the same record type; for object-typed components, comparison semantics follow the component's data type.
- **`toString()`** displaying the record name and components for convenient inspection/logging. Do not write business tests that rely on exact punctuation or formatting of the returned string.

Simple example (snippet placed inside a method body):

```java
Product a = new Product("B001", 120_000);
Product b = new Product("B001", 120_000);

System.out.println(a.code());       // B001
System.out.println(a.price());      // 120000
System.out.println(a.equals(b));    // true
```

**A record is still a class**: it can declare methods, implement interfaces (`implements`), use generics, declare `static` members, and contain nested types. Every record directly extends `java.lang.Record` by language rule and is implicitly `final`, so **you cannot subclass a record or use `extends SomeClass` to pick another superclass**.

A record fits best when **state is completely determined by its components**: coordinates, value ranges, computation results, immutable configurations, API result objects, or data passed between layers. If an object needs to mutate fields over its lifecycle, keep hidden instance fields outside the header, or rely on setters, a regular class may be more suitable.

### Compared to a Hand-Written Java Class

When using a class for `Product`, you typically declare `final` fields, a constructor, getters/accessors, `equals`, `hashCode`, and `toString` yourself. Records eliminate the boilerplate, but **do not replace** designing domain immutability, choosing the right data types, or evaluating API constraints.

**Avoid this misconception:** a record is **not a primitive or value type**. It is a reference type and objects still have Java object-level identity; having `equals` compare components does not turn a record into a primitive data type.

## 4. Complete Java 16+ Example: Stable Data, Normalization, and Local Records

The following example can be **compiled and run as-is** with JDK 16 or later. The `List.copyOf` and `String.strip` APIs were already available prior to Java 16.

Create the file **`RecordEvolutionDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class RecordEvolutionDemo {
    // Nested record inside a class: implicitly static.
    public record Member(String id, List<String> roles) {
        // Compact canonical constructor: validate and normalize input.
        public Member {
            id = Objects.requireNonNull(id, "id").strip();
            if (id.isEmpty()) {
                throw new IllegalArgumentException("id must not be blank");
            }
            roles = List.copyOf(Objects.requireNonNull(roles, "roles"));
        }

        // A record can still declare instance methods.
        public String displayLabel() {
            return "Member:" + id;
        }
    }

    static String summarize(int count) {
        // Local record: syntax added in Java 15.
        record Summary(int count, boolean active) { }
        Summary result = new Summary(count, count > 0);
        return result.count() + ":" + result.active();
    }

    public static void main(String[] args) {
        ArrayList<String> original = new ArrayList<>(List.of("reader", "editor"));
        Member first = new Member("  A42  ", original);
        Member second = new Member("A42", List.of("reader", "editor"));
        original.add("admin");

        System.out.println(first.id());
        System.out.println(first.roles());
        System.out.println(first.roles().contains("admin"));
        System.out.println(first.equals(second));
        System.out.println(first.hashCode() == second.hashCode());
        System.out.println(first.displayLabel());
        System.out.println(summarize(3));
    }
}
```

**Compile and run** (JDK 16+):

```bash
javac --release 16 -encoding UTF-8 RecordEvolutionDemo.java
java RecordEvolutionDemo
```

`--release 16` requires `javac` from JDK 16 or newer and targets language features/APIs compatible with Java 16. You can omit `--release 16` if your project intentionally targets the current JDK, though for historical comparison examples this option makes the version baseline explicit. **No preview flags are needed**.

**Exact output:**

```text
A42
[reader, editor]
false
true
true
Member:A42
3:true
```

**Mechanism-by-mechanism explanation:**

1. `Member` is a record nested inside `RecordEvolutionDemo`. Nested records are implicitly `static`, so no enclosing object instance is needed to create a `Member`.
2. The two components are `id` and `roles`. The auto-generated accessors are `id()` and `roles()`, respectively.
3. The **compact constructor** `public Member { ... }` receives implicit parameters from the record header. `id = ...strip()` normalizes the parameter; `roles = List.copyOf(...)` creates a list whose elements cannot be added or removed after storage. At the end of the compact constructor body, the compiler automatically assigns the normalized parameters to their corresponding fields.
4. `original.add("admin")` mutates the input list **after** `first` was created. Because `roles` was captured with `List.copyOf`, `first`'s component remains `[reader, editor]`, so `contains("admin")` returns `false`.
5. `first.equals(second)` is `true` because the normalized `id` values match and `List.equals` compares elements in order. When two objects are equal according to `equals`, `hashCode` must be equal, so the next line is also `true`.
6. `displayLabel()` is a custom instance method added to the record, returning `"Member:A42"`.
7. `Summary` is a **local record** declared right inside the `summarize` method. This case demonstrates that the Java 15 addition remains valid in Java 16+; `result.count()` returns `3` and `result.active()` returns `true`.

### What Is the Purpose of a Compact Canonical Constructor?

When you only need to validate or normalize data before storing it, a compact constructor avoids repeating the entire parameter list and field assignments. In the example:

```java
public Member {
    id = Objects.requireNonNull(id, "id").strip();
    if (id.isEmpty()) {
        throw new IllegalArgumentException("id must not be blank");
    }
    roles = List.copyOf(Objects.requireNonNull(roles, "roles"));
}
```

At the end of the block, the fields `this.id` and `this.roles` are automatically initialized by the compiler from parameters `id` and `roles`. **Do not write `this.id = id;` in a compact constructor**: directly assigning to component fields there is a compile error for finalized records. If you want to assign all component fields manually, use the **full canonical constructor** with its parameter list and definite assignment rules.

## 5. Finalized Rules You Must Know to Use Records Properly

### 5.1. Record Immutability Is *Shallow Immutability*

Record fields are `final`, yet **the object a field references may still be mutable**:

```java
// Example illustrating risk; not a recommended design.
record UnsafeMember(List<String> roles) {}

List<String> source = new ArrayList<>();
source.add("reader");
UnsafeMember member = new UnsafeMember(source);
source.add("admin");

// member.roles() still points to the mutated source list.
System.out.println(member.roles()); // [reader, admin]
```

`final` only prevents **reassigning the `roles` reference**; it does not make an `ArrayList` immutable. That is why the complete example proactively calls `List.copyOf`.

Even with `List.copyOf`, if **the elements in the list are mutable objects**, those elements can still be modified from elsewhere. To achieve deep immutability, you must design immutable element types or make appropriate copies of them. Similarly, an **array** component can be modified through its reference; the auto-generated `equals` for arrays does not perform deep content comparison. Do not choose mutable arrays in a record simply for concise syntax.

### 5.2. Constructors: Canonical, Compact, and Auxiliary Constructors

A record has a **canonical constructor** corresponding to its components. There are two ways to define it explicitly:

**Full form:** list parameters explicitly and assign every component field yourself.

```java
public record Range(int min, int max) {
    public Range(int min, int max) {
        if (min > max) {
            throw new IllegalArgumentException("min must be <= max");
        }
        this.min = min;
        this.max = max;
    }
}
```

**Compact form:** declare the record name, omit the parameter list, and let the compiler perform the assignments:

```java
public record Range(int min, int max) {
    public Range {
        if (min > max) {
            throw new IllegalArgumentException("min must be <= max");
        }
    }
}
```

These two examples are **two alternative ways to define the same record**—do not place both in the same file with the same record name. When writing a `public record`, an explicit canonical constructor must also have appropriate access visibility.

A record can also have **auxiliary constructors**, but they must delegate to another constructor of the same record using `this(...)`, so initialization always passes through the canonical constructor:

```java
public record Size(int width, int height) {
    public Size(int edge) {
        this(edge, edge);
    }
}
```

If you need to validate values, perform validation in the canonical/compact constructor so both `new Size(3)` and `new Size(3, 3)` are enforced consistently.

### 5.3. Structural Restrictions on Records

The following rules **remain in effect in modern Java**:

- Records are **implicitly `final`**; you cannot subclass a record or make a record `extends` another class.
- Records **do not allow declaring additional instance fields** beyond those generated from components, and **do not allow instance initializers**. `static` members and regular instance methods are permitted.
- Records can **`implements` interfaces**, use generics, and declare additional methods.
- No setters are auto-generated. Setters or extra mutable instance fields generally run counter to the data-modeling purpose of records.
- Records **do not automatically implement `java.io.Serializable`**. If you explicitly `implements Serializable`, record serialization is based on components and deserialization invokes the canonical constructor; the custom serialization mechanisms of regular classes do not apply in the same way.
- `record` is a **data class**, not a “data class” that automatically guarantees all security checks, validity invariants, or deep immutability. Responsibility for data validation still belongs to the application design.

### 5.4. Local Records and Nested Records

The **local record** feature was added in the Java 15 preview and continues to be stably supported:

```java
// Snippet inside a method.
record ItemTotal(String sku, long amount) {}

ItemTotal total = new ItemTotal("SKU-1", 150_000);
System.out.println(total.amount()); // 150000
```

A local record is **implicitly `static`**, so it does not capture local variables or `this` from the enclosing context like a regular local class. Pass data in via record components. This works well when creating a small intermediate type for calculations, grouping, sorting, or stream results.

**Records as members inside an inner class** also became legal in Java 16 thanks to relaxed rules on `static` members in inner classes. This is one of the refinements of JEP 395: nested type organization is more consistent with modern Java classes.

## 6. What to Watch Out For When Migrating Java 14/15 Preview Code to Java 16+?

If you are working with an older repository containing `record` declarations from the preview era, the practical approach is to **keep sound data models, re-verify the source code against finalized semantics, and compile and test on a supported JDK**, rather than continuing to rely on legacy preview flags.

| Item | What to Verify When Upgrading |
| --- | --- |
| **Compile and runtime JDK** | The project uses Java 16+ (in practice, use a JDK with appropriate support policy, such as Java 17/21/25 depending on the project); basic records no longer require `--enable-preview` |
| **Legacy record code** | Check constructors, access modifiers, component field assignments, nested records, and local records against finalized rules; recompile rather than assuming all preview source code is 100% compatible |
| **Build configuration** | Set source/target or `--release` to match the minimum supported JDK; do not keep Java 14/15 preview flags as current build requirements |
| **Public API** | Record accessors are `componentName()`, not automatically `getComponentName()`; check all callers, serializers, mappers, or frameworks using reflection |
| **Model compatibility** | Converting a class to a record can alter `equals`/`hashCode`, constructors, subclassing, instantiation, mutability, and binary compatibility |
| **Component changes** | Adding, removing, renaming, retyping, or reordering components affects constructors, accessors, equality, serialization, and callers; treat as an API change requiring review |
| **True immutability** | For `List`, `Map`, arrays, or mutable objects, consider defensive copying/validation rather than assuming `final` is enough |
| **Testing** | Test valid cases, missing values, mutable data, `equals`/`hashCode`, and contracts of APIs consuming the record |

**Example compilation setup targeting Java 16** from a modern JDK:

```bash
javac --release 16 -encoding UTF-8 RecordEvolutionDemo.java
java RecordEvolutionDemo
```

The command above demonstrates **finalized record semantics**. If the project runs on Java 17 or 21, you can set `--release 17`/`--release 21` accordingly and use APIs/features supported by that version. Do not confuse **the first version that introduced a feature** with **the version your project is required to use**.

### Why Converting a Class to a Record Is Not Just a Syntax Change

Imagine a `User` class that previously had a no-arg constructor, setters, an `id` field modifiable after creation, and `equals` checking only `id`. If converted to `record User(String id, String name)`:

- Object construction changes to the canonical constructor taking all components, unless you explicitly write auxiliary constructors.
- `id()` and `name()` are the auto-generated accessors; callers using `getId()` will not work automatically without adding suitable adapters.
- The auto-generated `equals` checks **both `id` and `name`**, no longer just `id` as in the old class.
- Components have no setters, and records do not support extra instance fields outside the header.

Therefore, convert only when the new **data contract** is compatible with all call sites. In particular, do not blindly replace every ORM entity with a mutable lifecycle or every JavaBean requiring setters/no-arg constructors with a record without checking library requirements.

## 7. Common Misconceptions

| Misconception | Accurate and Currently Applicable Fact |
| --- | --- |
| “Records became a permanent feature in Java 14.” | **Java 14 preview; Java 15 second preview; Java 16 finalized.** |
| “Java 16 still requires enabling preview to use records.” | **No.** Basic records are a standard feature as of Java 16. |
| “Records are deeply immutable.” | Component fields are `final`; mutable objects referenced by those fields can still mutate unless defended. |
| “Records are like `struct`s or primitives.” | A record is a specialized reference class, implicitly `final` and extending `java.lang.Record`. |
| “Records automatically generate `getId()`/`setId()`.” | The auto-generated accessor is `id()`; no setters are generated. |
| “A compact constructor must write `this.id = id;`.” | The compiler assigns component fields at the end of a compact constructor; assigning them directly there is illegal. |
| “Local records only worked in older previews.” | Local records continue to be supported in Java 16+. |
| “Renaming or reordering components definitely won't affect the API.” | Components define the constructor, accessors, equality, and data contract; changes require compatibility evaluation. |
| “Records fit every entity in the system.” | Records fit best for stable, component-based data; entities with mutable lifecycles require dedicated design. |
| “Records are automatically serializable via Java Serialization.” | You must implement `Serializable` to use that mechanism; records have dedicated serialization rules. |

## 8. When Should You Use Records in Modern Java?

**Consider using a record** when an object represents an explicit set of values, such as `Coordinate`, `Money`, `PageResult`, `SearchCriteria`, or intermediate results between computation steps; the components sufficiently define data identity, and no hidden instance state or setters are needed.

**Consider a regular class** when an object must continuously mutate state, participate in class inheritance, require complex lifecycle initialization, or when an existing framework requires mechanisms records do not provide by default.

**Three self-check questions:**

1. **Do `record` in Java 14 and Java 16 have the same stability status?** No. Java 14 was the first preview and Java 16 is finalized; basic record syntax can be used without preview flags starting in Java 16.
2. **What does `List.copyOf` in a compact constructor solve?** It produces a list whose elements cannot be added or removed via the record and prevents later mutations to a mutable source list from changing the component's contents; it does not provide deep immutability for mutable elements.
3. **Why is `record Member(String id, List<String> roles)` having `id()` not necessarily a safe drop-in replacement for an older `Member` class?** Because callers, constructors, setters, equality, inheritance, and frameworks may expect a different contract. All call sites must be checked.

## 9. Official References

- [JEP 359 — Records (Preview)](https://openjdk.org/jeps/359): introduction milestone in Java 14 (historical context).
- [JEP 384 — Records (Second Preview)](https://openjdk.org/jeps/384): Java 15 milestone, including local records (historical context).
- [JEP 395 — Records](https://openjdk.org/jeps/395): finalized record design in Java 16.
- [Oracle — Java 16 Language Changes](https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html): confirms records were finalized and no longer require preview as of Java 16.
- [Oracle — Record Classes (Java 25)](https://docs.oracle.com/en/java/javase/25/language/records.html): constructors, components, shallow immutability, local records, nested types, and current rules.