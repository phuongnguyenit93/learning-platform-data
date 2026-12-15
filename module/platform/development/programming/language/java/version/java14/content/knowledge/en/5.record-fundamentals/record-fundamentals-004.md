# `private final` Fields and Corresponding Accessors in Java `record`

## 1. Objectives and Core Rules

A `record` declares its core data directly in the **record header** (the list of *record components*). For **each component**, Java guarantees two corresponding members:

1. **A `private final` field (component field)** with the same **name** and **type** as the component, storing the object's data.
2. **A `public` accessor method** with the same **name** as the component, **no parameters**, and a **return type identical to the component type**. If not explicitly declared, the compiler generates an accessor returning the value of the corresponding field.

Example:

```java
public record Person(String name, int age) {}
```

The record has two components, `name` and `age`. Conceptually, they correspond to:

| Component in Header | Data Storage Field | Public Accessor |
| --- | --- | --- |
| `String name` | `private final String name;` | `public String name()` |
| `int age` | `private final int age;` | `public int age()` |

**Note:** The table illustrates the members Java automatically provides; **do not copy these field declarations into the record body**. They already exist implicitly, and records forbid declaring additional instance fields of your own.

`record` has been a permanent language feature since **Java 16**. The rules for `private final` fields and accessors here still apply to **Java 17, 21, and modern Java**. The runnable examples in this lesson use `javac --release 17`, requiring no preview mode or experimental syntax.

## 2. What Does the Record Header Generate?

Consider a simple record:

```java
public record OrderLine(String productCode, int quantity) {}
```

The compiler guarantees this record has:

- `private final String productCode` and `private final int quantity` instance fields.
- `public String productCode()` and `public int quantity()` methods; `getProductCode()` and `getQuantity()` are **not automatically generated**.
- A **canonical constructor** taking `(String productCode, int quantity)` and initializing both fields; if you do not declare a constructor yourself, the compiler provides it.
- Implementations of `equals(Object)`, `hashCode()`, and `toString()` based on the components, unless appropriately redeclared.

Below is a **conceptual illustration** of the two fields and two accessors, not code to copy into the record body:

```java
// Conceptual illustration of OrderLine's mechanism, DO NOT copy into the record body:
private final String productCode;
private final int quantity;

public String productCode() {
    return productCode;
}

public int quantity() {
    return quantity;
}
```

Both fields are already provided by the record; a programmer normally only writes the record header. A record is also an **implicitly final** class and cannot have subclasses extending it; direct inheritance from `java.lang.Record` is managed by the language.

Usage example (snippet inside a method):

```java
OrderLine item = new OrderLine("BOOK-01", 3);
System.out.println(item.productCode()); // BOOK-01
System.out.println(item.quantity());    // 3
```

## 3. Exact Meaning of `private` and `final`

### 3.1. `private`: Encapsulated Data Storage Member

The **component field** is `private`; it does not become a `public` field merely because the component name appears in the header. External code does not have direct access to the record's instance field as a public member.

```java
// File OrderLine.java
public record OrderLine(String productCode, int quantity) {}

// Code in an independent class:
OrderLine item = new OrderLine("BOOK-01", 3);

String code = item.productCode(); // CORRECT: public accessor
// String wrong = item.productCode; // WRONG in an independent class: private field
```

Inside the record itself, methods can read the field using `productCode` or `this.productCode`. The `private` field still obeys Java's member access rules, including nest-based access rules among classes in the same *nest*; from external APIs, the intended access mechanism remains the accessor.

### 3.2. `final`: Fields Cannot Be Reassigned After Initialization

Once the canonical constructor completes, a component field cannot be assigned a new value:

```java
public record Score(int points) {
    // Error illustration: do not write such a method in a record
    // public void setPoints(int value) {
    //     this.points = value; // ERROR: cannot reassign final field
    // }
}
```

Java generates no setters for components. If you need to “change” a value, create a **new record instance**:

```java
Score oldScore = new Score(10);
Score newScore = new Score(20);
System.out.println(oldScore.points()); // 10
System.out.println(newScore.points()); // 20
```

### 3.3. `final` Does Not Mean Deep Immutability

When a component is a reference type, `final` locks the **field's reference**, not necessarily the data inside the referenced object.

```java
record Tags(java.util.List<String> values) {}

java.util.ArrayList<String> mutable = new java.util.ArrayList<>();
mutable.add("java");
Tags tags = new Tags(mutable);
mutable.add("record");
System.out.println(tags.values()); // [java, record]
```

The `values` field is still `private final`; the output changed because **the same `ArrayList` can have its contents mutated**. The implicit default accessor returns the component reference directly without making a copy.

For data needing reliable immutability, you **must actively defend it** in the constructor and/or accessor depending on the data type; Section 5 demonstrates this with `List.copyOf` and a `byte[]` array. Records are commonly described as *shallowly immutable*, not deeply immutable by default.

## 4. Rules for Corresponding Accessors

For `record Product(String sku, int quantity)`, the corresponding accessor signatures must be:

```java
public String sku()
public int quantity()
```

Mandatory properties of a record accessor:

| Property | Rule |
| --- | --- |
| Name | **Exact match to component name**, e.g., `sku()` |
| Parameters | **No parameters** |
| Return type | **Exact match to component type**, cannot arbitrarily substitute another type |
| Accessibility | Must be `public` |
| Method kind | Instance method, **not `static`** |
| Generics | Cannot declare generic type parameters on the accessor itself |
| `throws` | **Cannot have a `throws` clause** in the accessor declaration |
| Default | If not explicitly declared, Java generates a method returning the corresponding field |

**Do not confuse accessors with JavaBeans getters:** `product.sku()` is the standard record accessor; `product.getSku()` **is not automatically generated**. You can write an extra `getSku()` method if truly required, but it is just an ordinary method and **does not replace** the mandatory `sku()` accessor.

### 4.1. Declaring an Explicit Accessor

You can write an accessor directly inside the record body, for example:

```java
public record Product(String sku, int quantity) {
    @Override
    public String sku() {
        return sku; // Returns value of the private final field
    }
}
```

This example is valid, though for an immutable `String` it **adds no practical benefit** over the implicit accessor. Let the compiler generate accessors unless there is a clear need, such as returning a defensive copy.

You cannot change the type, visibility, or add `throws`:

```java
// INTENTIONALLY WRONG: illustrative only, not a runnable class
record BadAccessor(String name) {
    // private String name() { return name; }
    // ERROR: accessor must be public

    // public Object name() { return name; }
    // ERROR: must return exact String, cannot substitute Object

    // public String name() throws java.io.IOException { return name; }
    // ERROR: accessor cannot have a throws clause
}
```

The invalid lines are commented out so the snippet itself doesn't cause errors; uncommenting any of them causes the compiler to reject it. An explicit accessor must preserve the component's meaning; avoid arbitrarily transforming `sku()` into a result that no longer reflects the stored member state.

### 4.2. When You Need Additional Methods

A record can still declare custom instance methods (non-accessors), `static` methods, and `static` fields:

```java
public record Rectangle(double width, double height) {
    public static final String UNIT = "cm"; // VALID: static field

    public double area() {
        return width * height; // Reads private final component fields
    }
}
```

However, you cannot add an instance field such as `private int cachedArea;`. If additional state is part of the object's data, consider placing it in the header as a component (if it fits the data model), computing it from components on demand, or using a regular class.

## 5. How Do Constructors Initialize Component Fields?

Every record has a **canonical constructor** with a parameter list matching the component list. If you write no constructor, Java provides an appropriate one and assigns parameters to their corresponding `private final` fields.

When you need to validate or normalize data, you can use a **compact constructor**. Example:

```java
public record Person(String name, int age) {
    public Person {
        java.util.Objects.requireNonNull(name, "name");
        name = name.trim();
        if (name.isBlank()) {
            throw new IllegalArgumentException("blank name");
        }
        if (age < 0) {
            throw new IllegalArgumentException("negative age");
        }
    }
}
```

Inside a compact constructor:

1. The names `name` and `age` in the constructor body refer to **implicit parameters**, so you can reassign `name = name.trim();` to normalize the **parameter**.
2. Once the compact constructor body finishes normally, Java **automatically assigns** the normalized parameter values to the corresponding component fields.
3. Do not write `this.name = name;` or `this.age = age;` in a compact constructor; that is illegal because field initialization is handled by the language at the end of the compact constructor.
4. Once the object is constructed, the `private final` fields hold their values and cannot be reassigned.

Thus, `name = name.trim()` in the constructor **does not conflict** with `private final String name`: the assignment modifies the **parameter before the field is initialized**, not a field of an already constructed object.

## 6. Standalone Java 17+ Program, Verified Compilation and Output

Save the file with the exact name **`RecordMembersDemo.java`**:

```java
import java.lang.reflect.Field;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class RecordMembersDemo {
    public record Person(String name, int age) {
        public Person {
            Objects.requireNonNull(name, "name");
            name = name.trim();
            if (name.isBlank()) throw new IllegalArgumentException("blank name");
            if (age < 0) throw new IllegalArgumentException("negative age");
        }
    }

    public record Course(String code, List<String> topics) {
        public Course {
            Objects.requireNonNull(code, "code");
            topics = List.copyOf(topics);
        }
    }

    public record BinaryData(byte[] bytes) {
        public BinaryData {
            bytes = Objects.requireNonNull(bytes, "bytes").clone();
        }

        @Override
        public byte[] bytes() {
            return bytes.clone();
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof BinaryData data
                    && Arrays.equals(bytes, data.bytes);
        }

        @Override
        public int hashCode() {
            return Arrays.hashCode(bytes);
        }
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        Person person = new Person("  An  ", 23);
        System.out.println(person.name() + " / " + person.age());
        System.out.println(person);

        Field field = Person.class.getDeclaredField("name");
        System.out.println(Modifier.isPrivate(field.getModifiers())
                + " / " + Modifier.isFinal(field.getModifiers()));

        var component = Person.class.getRecordComponents()[0];
        System.out.println(component.getName() + " -> "
                + component.getAccessor().getName() + "()");

        ArrayList<String> input = new ArrayList<>(List.of("records"));
        Course course = new Course("J17", input);
        input.add("changed");
        System.out.println(course.topics());
        try {
            course.topics().add("more");
        } catch (UnsupportedOperationException ex) {
            System.out.println("List is unmodifiable");
        }

        byte[] raw = {1, 2, 3};
        BinaryData data = new BinaryData(raw);
        raw[0] = 9;
        byte[] returned = data.bytes();
        returned[1] = 8;
        System.out.println(Arrays.toString(data.bytes()));
        System.out.println(data.equals(new BinaryData(new byte[] {1, 2, 3})));
    }
}
```

Compile and run from the directory containing the file (JDK 17 or later):

```bash
javac --release 17 RecordMembersDemo.java
java RecordMembersDemo
```

Exact output:

```text
An / 23
Person[name=An, age=23]
true / true
name -> name()
[records]
List is unmodifiable
[1, 2, 3]
true
```

### Explaining the Output

**Lines 1–2:** `Person` normalizes the name in its compact constructor; `person.name()` and `person.age()` are accessors. The default `toString()` lists component names and values.

**Line 3:** Reflection via `Person.class.getDeclaredField("name")` shows that the `name` component field truly has `private` and `final` modifiers. This is a runtime demonstration of the language contract, not a reason for application code to access data directly instead of via accessors.

**Line 4:** `Person.class.getRecordComponents()[0]` retrieves the first component. `getAccessor().getName()` yields `name`, confirming that the accessor shares the component's exact name and is invoked as `name()`.

**Line 5:** `Course` uses `List.copyOf(topics)` in its compact constructor. Appending `"changed"` to the original `input` does not alter the list held by the record. This creates an **unmodifiable list**, which works well since `String` inside is also immutable.

**Line 6:** `Course`'s implicit accessor returns the already unmodifiable list; calling `add` via the accessor throws `UnsupportedOperationException`. `List.copyOf` only performs a **shallow** copy: if list elements are mutable objects, element-level defense still needs attention.

**Line 7:** `BinaryData` has a `byte[]` component. The constructor clones incoming data; the explicit `bytes()` accessor returns a **fresh copy** on every call, so mutating either the input array or the returned array cannot alter internal data.

**Line 8:** Explicit `equals` compares **array contents** via `Arrays.equals`, and `hashCode` uses `Arrays.hashCode` to match. This is necessary because records with array components default to comparing array references in auto-generated `equals`, rather than comparing elements. These methods must preserve the `equals`/`hashCode` contract and record copy immutability.

This section simultaneously illustrates three cases: implicit accessors for immutable components, implicit accessors after component normalization/copying, and explicit accessors for defending mutable types.

## 7. Common Mistakes Regarding Fields and Accessors

### Mistake 1 — Redeclaring a Component Field in the Record Body

```java
// INTENTIONALLY WRONG — this code will not compile:
record BadFields(int value) {
    private final int value = 0;
}
```

The record already has an implicit `private final int value` field. Declaring an instance field in the record body is an error, whether it has the same name or a different name:

```java
// INTENTIONALLY WRONG — this code also will not compile:
record BadFields2(int value) {
    private final int extra = 1;
}
```

Fix: remove the instance field declarations. If derived data is needed, use a method computed from components or choose an appropriate class type.

### Mistake 2 — Assuming Accessors Are Named `getName()`

```java
record User(String name) {}

User user = new User("Lan");
System.out.println(user.name()); // CORRECT
// System.out.println(user.getName()); // ERROR unless getName() is manually declared
```

Auto-generated accessors have the **exact component name**; Java does not prepend `get`/`is` following JavaBeans conventions. If integrating with a framework expecting legacy getter conventions, check the framework's record support or declare an additional method appropriately rather than assuming the method exists.

### Mistake 3 — Writing an Accessor with an Invalid Signature

```java
// INTENTIONALLY WRONG — each case illustrates a type of error:
record BadAccessor(String name) {
    public String name() throws java.io.IOException {
        return name;
    }
}
```

Java rejects a `throws` clause on an accessor; the compiler may report `invalid accessor method in record` and `throws clause not allowed for accessor method`. Variants like `private String name()`, `public Object name()`, or `public static String name()` are also invalid as the accessor for component `String name`.

Fix: keep `public String name()`, parameterless, no `throws`, non-`static`, or omit the explicit accessor so Java generates it automatically.

### Mistake 4 — Reassigning a `final` Field in a Setter

```java
// INTENTIONALLY WRONG — do not write this method in a record:
public void rename(String newName) {
    this.name = newName; // ERROR: final component field
}
```

Instead, create a new record when you want to change a component:

```java
record User(String name) {}

User original = new User("Lan");
User renamed = new User("Minh");
```

### Mistake 5 — Treating `final` as Deep Immutability

For instance, `record Bytes(byte[] bytes) {}` does not automatically block external code from mutating the input array or the array returned by `bytes()`. The implicit accessor returns the **exact same array reference**. `private final` alone is insufficient to protect contents.

Fix: use genuinely immutable component types (where appropriate), or defend on **both sides**: copy incoming data in the constructor and copy data when returned by the accessor. With array components, if value equality is desired, consider implementing content-based `equals`/`hashCode` (as in the `BinaryData` example).

### Mistake 6 — Writing a Self-Calling Accessor

```java
// INTENTIONALLY LOGICALLY WRONG — can cause StackOverflowError when called:
record Person(String name) {
    @Override
    public String name() {
        return name(); // Infinite recursion; does not read field
    }
}
```

Fix: use `return name;` or `return this.name;` to read the **field**; or remove the explicit accessor definition. Parentheses `()` distinguish a method call from a field read.

## 8. Practice and Self-Check Questions

**Question 1:** Given `record Point(int x, int y) {}`, which members are guaranteed?

**Answer:** Two `private final` component fields `private final int x` and `private final int y`; two accessors `public int x()` and `public int y()`; a canonical constructor taking `(int, int)`, and the other standard record methods. `getX()`/`getY()` are not auto-generated.

**Question 2:** From outside the record, can writing `p.x = 4;` modify the object?

**Answer:** No. Component fields are `private final`; the way to get a “new value” is to create a new record object, e.g., `new Point(4, p.y())`.

**Question 3:** Is `public record Config(java.util.List<String> flags) {}` already safe against a caller mutating a passed-in `ArrayList`?

**Answer:** Not yet. `private final` protects the reference, not the list contents. To protect list structure, you can use a compact constructor `public Config { flags = java.util.List.copyOf(flags); }`. For lists containing mutable elements, the elements themselves must also be considered.

**Question 4:** When should you explicitly define `public byte[] bytes()`?

**Answer:** When a record stores a `byte[]` and wants to avoid exposing the internal array; the accessor can return `bytes.clone()`. The constructor must also defensively copy the input, and array equality/hashing must be designed consistently.

**Question 5:** Is `record Employee(String name) { public String getName() { return name; } }` valid, and what is the standard accessor name?

**Answer:** Valid, because `getName()` is simply an additional instance method. The standard accessor is still `name()`, provided implicitly by the compiler if not declared directly.

## 9. Project Application Checklist

- [ ] Every component listed in the record header has a **`private final` field** and a parameterless `public` accessor with the same name.
- [ ] Calling APIs use `component()`; do not assume `getComponent()` exists.
- [ ] No extra instance fields or setters reassigning component fields are added inside the record body.
- [ ] Compact/canonical constructors are used to validate, normalize, or copy input data when needed.
- [ ] For mutable components, understand that default accessors return references; consider defensive copying, deep immutability, and `equals`/`hashCode` contracts.
- [ ] Explicitly declare accessors only when needed and preserve `public`, exact return type, no parameters, and no `throws`.
- [ ] Verify examples with a JDK supporting finalized records, such as `javac --release 17`.

## Official Documentation Still Applicable

1. [Java Language Specification — Java SE 26, `8.10 Record Classes` and `8.10.3 Record Members`](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10.3) — authoritative rules on `private final` component fields and corresponding accessors.
2. [Oracle — Record Classes (Java 17)](https://docs.oracle.com/en/java/javase/17/language/records.html) — guide to constructors, accessors, generated methods, and record restrictions.
3. [Java SE 26 API — `java.lang.Record`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html) — describes records as shallowly immutable data carriers and their copy/`equals` contracts.