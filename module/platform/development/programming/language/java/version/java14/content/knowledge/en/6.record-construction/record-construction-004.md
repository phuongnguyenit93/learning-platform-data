# Normalizing Parameters Before Completing Record Construction

> **Context:** Java 14 — **Record construction**. `record` first appeared as a preview feature in Java 14, but became a **standard feature in Java 16 (JEP 395)**. This article uses only the stabilized record mechanism in modern Java; examples run on supported JDKs such as 21/25 and compile with `--release 17`. An end-of-life JDK 14 or `--enable-preview` is not required.

## 1. What will you be able to do?

- Explain accurately when Java assigns parameters to **component fields** in a **compact canonical constructor**.
- Normalize `String` values, pair ordering, and input collections **before** record state is established.
- Combine normalization with *validation* without creating an object holding invalid data.
- Distinguish **implicit parameters** from **`private final` fields** of the same name in a record.
- Compare compact constructors, full canonical constructors, and secondary constructors.
- Understand how normalization impacts accessors, `equals`, `hashCode`, and value stability.
- Avoid over-transforming data, unexpected side effects, and shallow-immutability bugs.

## 2. The essence of "normalizing before completing construction"

A record publishes a set of *components* with names, types, and order. For example:

~~~java
record Topic(String title, String code) {}
~~~

Java generates a constructor taking `title` and `code`, corresponding `private final` fields, `title()`/`code()` accessors, and `equals`/`hashCode`/`toString`. Without any further rules, `" Java "` and `"Java"` are two distinct values. To store a consistent value, we can **normalize parameters right when the record is constructed**.

*Normalization* means transforming a valid input value into the **canonical representation** specified by the data contract. For example:

- Removing excess **leading/trailing** whitespace from a course title: `"  Java  "` → `"Java"`.
- Converting a classification code **defined by business rules as case-insensitive** to uppercase: `" core "` → `"CORE"`.
- If a two-endpoint range is defined as **undirected**, sorting endpoints from smaller to larger.
- Taking a snapshot copy of an input list so outsiders cannot modify component contents after the record is created.

**Normalization differs from validation.** Validation answers "is the value valid?"; normalization answers "what is the canonical representation of a valid value?". Both are often used together: check `null` before transforming, normalize, then validate conditions on the **normalized value**.

Do not assume every piece of data should be transformed. Case-sensitive identifiers, passwords, tokens, legal text, or signature data can **change meaning** if `strip()` or `toUpperCase()` is applied. Normalization rules must come from the **domain data contract**, not from coding habit.

## 3. Compact canonical constructor: the key mechanism

Standard style for a record with a normalization step:

~~~java
record Topic(String title, String code) {
    Topic {
        title = title.strip();
        code = code.strip();
    }
}
~~~

This is a **type declaration snippet** illustrating syntax; check for `null` in production code.

`Topic { ... }` is called a **compact canonical constructor**. It omits the parameter list `(String title, String code)` because Java infers it directly from the **record header**.

Inside a compact constructor body:

1. `title` is the **implicit constructor parameter** named `title`; likewise for `code`.
2. The statement `title = title.strip();` reassigns the **parameter**, not yet the component field.
3. When the body completes **normally**, the compiler implicitly assigns the **final** parameter values to the `private final` component fields, in the order declared in the header.
4. If the constructor body throws an exception, construction does not complete; no object is returned from the `new` call.

You can visualize the sequence:

~~~text
new Topic(rawTitle, rawCode)
       |
       v
Implicit parameters title, code
       |
       v
Check null / preconditions
       |
       v
Normalize title, code
       |
       v
Validate post-normalization values
       |
       v
Compact constructor body completes normally
       |
       v
Java auto-assigns:
this.title = title
this.code  = code
       |
       v
Record initialized; accessors read canonical values
~~~

**The two assignments `this.title = title` in the diagram only describe what the compiler adds; you DO NOT write them inside a compact constructor.** Assigning directly to a component field there is a compile-time error.

This mechanism is defined in Java Language Specification `8.10.4.2, and remains in effect on modern JDKs. It is why compact constructors are especially well suited for **validate + normalize**.

## 4. Runnable example: normalizing strings before storing

Create the file **`TopicNormalizeDemo.java`**:

~~~java
import java.util.Locale;
import java.util.Objects;

record Topic(String title, String code) {
    Topic {
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(code, "code");

        title = title.strip();
        code = code.strip().toUpperCase(Locale.ROOT);

        if (title.isEmpty()) {
            throw new IllegalArgumentException("title must not be empty");
        }
        if (code.isEmpty()) {
            throw new IllegalArgumentException("code must not be empty");
        }
    }
}

public class TopicNormalizeDemo {
    public static void main(String[] args) {
        Topic first = new Topic("  Java Record  ", " core ");
        Topic second = new Topic("Java Record", "CORE");

        System.out.println(first.title() + " | " + first.code());
        System.out.println(first.equals(second));
        System.out.println(first.hashCode() == second.hashCode());

        try {
            new Topic("   ", "core");
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid title");
        }

        try {
            new Topic(null, "core");
        } catch (NullPointerException ex) {
            System.out.println("null title");
        }
    }
}
~~~

Compile and run on **JDK 21 or 25** (or a supported JDK with `--release 17`):

~~~bash
javac --release 17 TopicNormalizeDemo.java
java TopicNormalizeDemo
~~~

**Exact output:**

~~~text
Java Record | CORE
true
true
invalid title
null title
~~~

### Step-by-step explanation

- `Objects.requireNonNull(title, "title")` catches `null` before calling `strip()`. Without an explicit check, `title.strip()` still throws `NullPointerException`, but the message can be less clear and fails to pinpoint the data contract.
- `String.strip()` removes leading/trailing whitespace per Java's whitespace definition; **it does not collapse internal whitespace inside the string**.
- `code.strip().toUpperCase(Locale.ROOT)` is only appropriate because in **this example** the classification `code` is defined as **case-insensitive**. Using `Locale.ROOT` avoids case conversion dependent on the machine's locale. Do not arbitrarily apply case conversion to emails, tokens, passwords, or arbitrary identifiers.
- The `isEmpty()` validation is placed **after** normalization, since `"   "` only becomes an empty string after `strip()`.
- After the `Topic { ... }` body, the compiler stores **`"Java Record"`** and **`"CORE"`** into the component fields. Accessors `first.title()`/`first.code()` read those canonical values.
- Two records constructed from different input representations normalize to the same component pair, so `equals` returns `true`. Since `equals` is true, `hashCode` must also be equal; checking the specific hash integer is unnecessary.
- `new Topic("   ", "core")` throws `IllegalArgumentException`; `new Topic(null, "core")` throws `NullPointerException`. No `Topic` object is successfully created from either call.

### Which conditions must be defined by business rules?

If a real system needs to preserve whitespace in `title`, or `code` is actually case-sensitive, **do not use** the rules above. The example aims to illustrate how to apply a **defined** normalization policy, not to prescribe a default policy for every data field.

## 5. Implicit parameters are not record fields

In a compact constructor of `record Topic(String title, String code)`:

| Expression | Meaning |
| --- | --- |
| `title` inside `Topic { ... }` | Implicit constructor parameter `String title`, which can be reassigned in the constructor body. |
| `title = title.strip();` | Brings the **parameter** to its canonical representation. |
| `this.title` | `private final` component field generated by Java; must not be manually assigned in a compact constructor body. |
| `title()` after construction | Accessor reading the field assigned by the compiler from the final parameter value. |
| `this.title = title;` in a compact constructor | **Incorrect**: this field assignment is forbidden by Java in a compact constructor. |

Code that **does not compile**, used to recognize the error:

~~~java
record WrongTitle(String title) {
    WrongTitle {
        title = title.strip();
        this.title = title; // ERROR: compact constructor automatically assigns fields
    }
}
~~~

Correct way:

~~~java
record CorrectTitle(String title) {
    CorrectTitle {
        title = java.util.Objects.requireNonNull(title).strip();
        if (title.isEmpty()) {
            throw new IllegalArgumentException("blank title");
        }
    }
}
~~~

Additional notes:

- Do not redeclare the parameter inside the body with `String title = ...`: the name `title` is already given by Java to the implicit parameter. Only **reassign** it: `title = ...`.
- A compact constructor **must not contain a `return` statement**, not even `return;`. To reject data, throw an appropriate exception.
- Do not call `this(...)` or `super(...)` inside a compact constructor. Initialization of the components is already governed by the compact canonical constructor mechanism itself.
- You cannot have **both** a compact canonical constructor and a full canonical constructor in **the same record**. Pick **one** way to define the canonical constructor.
- Do not read data via accessors while fields have not finished initializing; use the **implicit parameters** to validate and normalize inside the constructor body.

## 6. Comparing compact constructors with full canonical constructors

Both styles below express the same policy: normalize input and then store the result. Put both records in the file **`ConstructorStyleDemo.java`**:

~~~java
import java.util.Locale;
import java.util.Objects;

record CompactTag(String value) {
    CompactTag {
        Objects.requireNonNull(value, "value");
        value = value.strip().toUpperCase(Locale.ROOT);

        if (value.isEmpty()) {
            throw new IllegalArgumentException("blank tag");
        }
    }
}

record ExplicitTag(String value) {
    ExplicitTag(String value) {
        Objects.requireNonNull(value, "value");
        value = value.strip().toUpperCase(Locale.ROOT);

        if (value.isEmpty()) {
            throw new IllegalArgumentException("blank tag");
        }

        this.value = value;
    }
}

public class ConstructorStyleDemo {
    public static void main(String[] args) {
        CompactTag compact = new CompactTag("  alpha ");
        ExplicitTag explicit = new ExplicitTag("  alpha ");

        System.out.println(compact.value());
        System.out.println(explicit.value());
    }
}
~~~

Run:

~~~bash
javac --release 17 ConstructorStyleDemo.java
java ConstructorStyleDemo
~~~

Exact output:

~~~text
ALPHA
ALPHA
~~~

**Important differences:**

- `CompactTag { ... }` **does not declare a parameter list and does not assign the field**; Java implicitly provides both. Updating `value` in the constructor body affects the stored value.
- `ExplicitTag(String value) { ... }` **declares the full parameters** matching the record header; you **must manually assign** the `this.value = value` field on every normal exit path. The compiler does not append an automatic assignment step after the body as with the compact form.
- Both are **canonical constructors** of their respective records, because they are responsible for setting all components.
- In this example, the compact form is concise, avoids repeating the header, and expresses the intent "only validate and normalize parameters before Java stores them." The full form is useful when you need fine-grained control over component field assignments and constructor validity rules.

**Selection rule:** For records whose main task is validating, trimming whitespace, canonicalizing, or taking input snapshots, prefer a **compact constructor**. Only use the full form when there is a specific reason.

## 7. Normalizing numeric pairs: when order carries no meaning

Normalization is not limited to strings. If an object represents an **undirected numeric interval**, the two endpoints `(3, 9)` and `(9, 3)` may be defined as the same value. In that case, we can sort the **parameters** before completing the constructor.

Create the file **`RangeNormalizeDemo.java`**:

~~~java
record UnorderedRange(int low, int high) {
    UnorderedRange {
        if (low > high) {
            int temporary = low;
            low = high;
            high = temporary;
        }
    }
}

public class RangeNormalizeDemo {
    public static void main(String[] args) {
        UnorderedRange first = new UnorderedRange(9, 3);
        UnorderedRange second = new UnorderedRange(3, 9);

        System.out.println(first.low() + ".." + first.high());
        System.out.println(first.equals(second));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 RangeNormalizeDemo.java
java RangeNormalizeDemo
~~~

Exact output:

~~~text
3..9
true
~~~

`temporary` is just a temporary local variable; `low` and `high` in the two assignments are **parameters**. When the compact constructor completes, Java automatically sets the corresponding component fields. Because both inputs produce the same `(3, 9)` pair, `equals` returns `true`.

**Important condition:** swapping is valid only if the data domain defines the two endpoints as **undirected**. For `startTime`/`endTime`, journey coordinates from A to B, or price levels with distinct start/end meanings, automatically swapping order can **hide bugs**. In those cases, **throw `IllegalArgumentException`** if the order is wrong, rather than "fixing" the input.

## 8. Normalizing collections: taking a snapshot inside the constructor

A record component field is `private final`, yet `final` **does not make the contents of the referenced object deeply immutable**. If you pass a mutable `ArrayList` into a record without handling it, the caller can modify the original list after the record is created.

Normalize the input data into an **unmodifiable list**, detached from the original mutable list. Create the file **`LessonBatchDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record LessonBatch(String title, List<String> lessons) {
    LessonBatch {
        title = Objects.requireNonNull(title, "title").strip();
        if (title.isEmpty()) {
            throw new IllegalArgumentException("blank title");
        }

        lessons = List.copyOf(Objects.requireNonNull(lessons, "lessons"));
    }
}

public class LessonBatchDemo {
    public static void main(String[] args) {
        List<String> original = new ArrayList<>(List.of("A", "B"));
        LessonBatch batch = new LessonBatch("  Java  ", original);

        original.add("C");

        System.out.println(batch.title());
        System.out.println(batch.lessons());

        try {
            batch.lessons().add("D");
        } catch (UnsupportedOperationException ex) {
            System.out.println("unmodifiable");
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 LessonBatchDemo.java
java LessonBatchDemo
~~~

Exact output:

~~~text
Java
[A, B]
unmodifiable
~~~

Analysis:

1. `lessons = List.copyOf(...)` reassigns the **implicit parameter** to an unmodifiable list.
2. After the constructor finishes, the `lessons` field receives the **reference to the normalized list**.
3. Adding `"C"` to `original` does not change `batch.lessons()`, because `List.copyOf` creates an unmodifiable snapshot for the mutable source in the example.
4. Calling `batch.lessons().add("D")` throws `UnsupportedOperationException`, which is caught to print `unmodifiable`.
5. `List.copyOf` does not accept `null` elements; if that is a valid business input, **another policy** is required.

**Limitation:** `List.copyOf` is a **shallow copy**. If the list contains mutable objects, those objects themselves can still change from outside. When deep immutability is required, use **immutable element types**, take snapshots of individual elements, or choose a different data model. Do not describe records as an automatic deep-immutability guarantee.

Arrays (`int[]`, `String[]`) are even more error-prone: the default accessor returns the array reference, array contents can be mutated, and the default `equals` for arrays does not compare contents deeply. For record values representing a dataset, an appropriate collection type with an explicit snapshot policy is usually preferred.

## 9. Secondary constructors must also go through the canonical constructor

A record may have **secondary constructors** (non-canonical constructors), but secondary constructors must delegate to another constructor of the same record via `this(...)`, ultimately leading to the canonical constructor. That ensures data from multiple entry points goes through **a single normalization point**.

Create the file **`HandleDemo.java`**:

~~~java
import java.util.Locale;
import java.util.Objects;

record Handle(String value) {
    Handle {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toLowerCase(Locale.ROOT);

        if (value.isEmpty()) {
            throw new IllegalArgumentException("blank handle");
        }
    }

    Handle() {
        this("guest");
    }
}

public class HandleDemo {
    public static void main(String[] args) {
        Handle defaultHandle = new Handle();
        Handle namedHandle = new Handle("  ALICE ");

        System.out.println(defaultHandle.value());
        System.out.println(namedHandle.value());
    }
}
~~~

Run:

~~~bash
javac --release 17 HandleDemo.java
java HandleDemo
~~~

Exact output:

~~~text
guest
alice
~~~

How to read it:

- `Handle(String value)` is the **canonical constructor** signature, implemented using the compact constructor `Handle { ... }`.
- `Handle() { this("guest"); }` is a secondary constructor supplying a valid default value and delegating to the canonical constructor.
- `new Handle("  ALICE ")` goes directly through the canonical constructor and is normalized to `"alice"`.
- **Do not duplicate normalization rules in every secondary constructor**: centralizing them in the canonical constructor makes every construction path follow the same contract.

Having secondary constructors **does not make a record mutable**. Component fields are still assigned once during object construction.

## 10. Rules for designing a normalize + validate chain

A typically clear sequence is:

~~~text
Input
  -> check null and basic errors
  -> transform according to domain policy
  -> validate invariants on the normalized value
  -> (if needed) defensively copy mutable objects
  -> compact constructor finishes normally
  -> Java auto-assigns component fields
~~~

The order can be adjusted per domain. For example, to preserve error reporting on raw input, check some preconditions before normalizing; to catch a name consisting only of spaces, check emptiness **after** `strip()`. For lists, you can validate and normalize **each element** before `List.copyOf` if required by the contract.

### Criteria of a good normalizer

- **Intentional:** derived from the published specification of the component.
- **Deterministic:** same input and same policy produce the same output; avoid implicit dependence on the system locale or time zone.
- **Idempotent:** normalizing an already canonical value typically leaves it unchanged: `normalize(normalize(x)).equals(normalize(x))`.
- **Side-effect free:** avoid mutating the caller's mutable collections directly; avoid logging sensitive data or calling external services in constructors.
- **No unintended data loss:** do not strip diacritics, alter punctuation, force uppercase, or collapse spaces inside sentences unless allowed by the contract.
- **Fail fast:** data that cannot be brought to a valid form must be rejected with a clear exception.

The more a record serves as a **value** type, the more valuable it is to ensure consistent components right in the constructor. Avoid letting the same business data exist under multiple representations unexpected by API consumers.

## 11. How normalization affects equality and stored data

Records automatically generate `equals`/`hashCode` based on components unless you declare them yourself. This leads to a positive consequence: **comparing two records relies on the stored values**, i.e., the **post-normalization** values.

Example from section 4:

~~~text
new Topic("  Java Record  ", " core ")
            |
            v
Topic[title="Java Record", code="CORE"]

new Topic("Java Record", "CORE")
            |
            v
Topic[title="Java Record", code="CORE"]
~~~

This is an **illustrative value diagram**, not the exact output required from `toString()`. Since both records have the same type and the same component pair, `equals` returns `true`.

However:

- Two records with an **array-typed component** may not be equal even if the array contents match, because array `equals` does not compare elements deeply.
- If a component points to a mutable object without taking a snapshot, the value observed via the accessor can change after construction; when used as a `HashMap` key, this can break hash stability assumptions. Special care is therefore needed with mutable components.
- Changing normalization rules after an API is released can alter `equals`, cache keys, database values, and data matching. Treat it as a **data contract change**, with tests and a compatibility plan.

Records are not automatically structures where "everything inside never changes." Stability of comparison behavior depends on **component design and normalization/snapshot policy**.

## 12. Common Java mistakes and business-logic errors

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Writing `this.name = name.strip();` in a compact constructor | Compile-time error for directly assigning a component field | Reassign the **parameter**: `name = name.strip();`. |
| Writing `return;` in a compact constructor | Compile-time error | Let the body finish normally or throw an exception if data is invalid. |
| Calling `name.strip()` when `name` can be `null` | `NullPointerException` lacking context | Check null first and include the component name. |
| Checking `isEmpty()` before `strip()`, without rechecking afterward | `"   "` slips through and becomes an empty value | Check emptiness after normalization. |
| Using `toUpperCase()` without specifying a locale for technical codes | May depend on the default locale | For locale-independent codes, apply `Locale.ROOT` if policy allows case folding. |
| Lowercasing emails or tokens in every case | Can alter data semantics | Perform only when the data domain confirms case-insensitivity. |
| Calling `list.clear()` or `sort()` directly on the caller's collection to normalize | Side effect on external data | Create a private copy and transform it; use `List.copyOf` for an appropriate snapshot. |
| Thinking `List.copyOf` makes a deep copy | Mutable elements can still be modified | Use immutable element types or copy each element individually. |
| Using `record` with mutable components and assuming constant hashes | Data used as a `HashMap` key may become unstable | Design truly immutable components or choose a different object model. |
| Declaring both compact and explicit canonical constructors in the same record | Compile-time error: duplicate canonical signature | Choose one way to define the canonical constructor. |
| Duplicating normalization across secondary constructors | Easy for rules to diverge or miss a construction path | Have secondary constructors delegate to the canonical constructor. |
| Compiling records with `--release 14` | Records were not yet standard syntax in Java 14 | Use `--release 17` (or a target from Java 16 supported by the compiler). |

### Two cases where "helpful auto-fixing" of input must be avoided

**Case-sensitive account names:** `"Admin"` and `"admin"` may be two distinct identifiers per system policy. Automatically changing case merges two distinct inputs into one.

**Directed time intervals:** `start=18:00`, `end=09:00` might be an error to report clearly, or might mean spanning into the next day. Automatically swapping the endpoints as in `UnorderedRange` loses the original meaning. Every normalization rule must be tied to specific business semantics.

## 13. Testing: principles and cases to cover

Do not check only "does it compile"; verify **the record's values after construction** and **rejected cases**.

| Test group | Input | Expectation |
| --- | --- | --- |
| Normal strings | `"Java", "CORE"` | Accessors preserve exact values. |
| Strings with extra whitespace | `"  Java  ", " core "` | Per example policy: `"Java", "CORE"`. |
| Equivalent values after normalization | Two `Topic` instances with different input forms | `equals` is `true`, `hashCode` matches. |
| Whitespace-only string | `"   "` for `title` | Throws `IllegalArgumentException`, no valid record created. |
| `null` component | `null` for `title` | Throws `NullPointerException` at the precondition step. |
| Reversed undirected interval endpoints | `(9, 3)` | Record `UnorderedRange(3, 9)`. |
| Mutable collection from caller | `ArrayList` with elements added later | Snapshot inside record does not change. |
| Modifying list returned from accessor | Call `add` on `List.copyOf` | Throws `UnsupportedOperationException`. |
| Secondary constructor | `new Handle()` | Goes through canonical constructor, produces `"guest"`. |

For real-world data, also consider Unicode cases, maximum lengths, special characters, `null` collection elements, and mutable elements; specific criteria must stem from the domain data contract. **Do not** assume `strip()` handles all Unicode whitespace variants automatically, nor collapse all string variants into one value without an explicit rule.

You can re-run all standalone examples from this article:

~~~bash
javac --release 17 TopicNormalizeDemo.java
java TopicNormalizeDemo

javac --release 17 ConstructorStyleDemo.java
java ConstructorStyleDemo

javac --release 17 RangeNormalizeDemo.java
java RangeNormalizeDemo

javac --release 17 LessonBatchDemo.java
java LessonBatchDemo

javac --release 17 HandleDemo.java
java HandleDemo
~~~

All examples use the **official** record feature from Java 16. `--release 17` selects the API, syntax, and class files compatible with Java 17; the compiler itself comes from the currently installed JDK. With `javac --help`, check whether your compiler supports `--release 17`.

## 14. Practice exercises

### Exercise 1 — Normalize a course code

Create `record CourseCode(String value)` with a compact constructor:

- Reject `null`, strip leading/trailing whitespace.
- If **system conventions permit** case-insensitive codes, convert to uppercase using `Locale.ROOT`.
- Reject empty strings after normalization.

Verify that `new CourseCode("  jav-014  ").value()` becomes `"JAV-014"` under the assumed rule, and `new CourseCode("   ")` is rejected.

### Exercise 2 — Compare two constructor styles

Write two differently named records with the same component `String name`. One uses a compact canonical constructor; the other uses an explicit canonical constructor. Both turn `"  Lan  "` into `"Lan"`. Explain **which constructor must write `this.name = name`** and why.

### Exercise 3 — Snapshot of input data

Create `record Exam(String title, List<String> questions)`. In the compact constructor, validate `title` and use `List.copyOf` for the list. Mutate the input list after creating the record; verify the accessor sees no change. Explain why this solution does not guarantee deep immutability if elements are not immutable types.

### Exercise 4 — Normalize or reject?

For `record Schedule(LocalTime start, LocalTime end)`, if `start` is later than `end` in a schedule **allowed only within the same day**, explain why throwing an exception is more reasonable than swapping the two parameters. Write code only after clearly defining the policy for intervals crossing midnight.

### Exercise 5 — Check idempotence

Write a helper `normalizeCode(String input)` and verify:

~~~text
normalizeCode("  core ") -> "CORE"
normalizeCode("CORE")    -> "CORE"
normalizeCode(normalizeCode("  core ")) -> "CORE"
~~~

The arrow here describes the result, **not Java syntax**. Explain why this stability is beneficial when data is constructed in multiple places.

**Completion criteria:** be able to point out (a) where implicit parameters are transformed; (b) when component fields are auto-assigned by the compiler; (c) how invalid data is handled; (d) why defensive copies are sometimes mandatory; and (e) how to choose rules that do not lose input meaning.

## 15. Authoritative sources for reference

- [Java Language Specification 26, `8.10.4.2 — Compact Canonical Constructors](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10.4.2): specifies implicit parameters, prohibitions inside the constructor body, and when the compiler assigns component fields.
- [Oracle Java 25 Language Guide — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): examples of canonical and compact constructors, secondary constructors.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): official record design from Java 16.
- [Java SE 25 API — `String.strip()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#strip()): specification for stripping leading/trailing whitespace.
- [Java SE 25 API — `List.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable list, null element restrictions, and shallow copying.
- [Java SE 25 API — `Locale.ROOT`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html#ROOT): neutral locale for language-independent character transformations when policy permits.

**Takeaway:** inside a **compact constructor**, adjust the **parameters** to bring valid data into its canonical representation; when the constructor body completes normally, **Java automatically stores the final parameter values into the `private final` fields**. That is the official, clear, and durable mechanism for ensuring every newly created record satisfies its data contract.