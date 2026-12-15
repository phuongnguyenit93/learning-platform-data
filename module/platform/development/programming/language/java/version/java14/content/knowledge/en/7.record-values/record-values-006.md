# Customizing Record Accessors While Staying Consistent with Constructors

In modern Java, a `record` represents a set of values via **record components** declared in its header. For each component, Java generates a `private final` field and an accessor method carrying the **exact component name**, such as `name()` rather than the traditional `getName()`. You can **write an explicit accessor** to control the returned data. However, the accessor and canonical constructor must express one coherent record state; if they follow conflicting policies, a record may return one value while storing another, causing unexpected behavior in `equals()`, `hashCode()`, `toString()`, or record copying.

Records became a standard feature in **Java 16** and remain part of modern Java releases. Although this lesson sits under the Java 14 module, all examples use **stable Java 17+**, without relying on old preview syntax.

## 1. Distinguishing Component, Component Field, Constructor, and Accessor

Consider a simple record:

~~~java
record Product(String code, int quantity) {}
~~~

When you do not declare them explicitly, the compiler provides:

- Two **component fields** of types `String` and `int`, named `code` and `quantity`, both `private final`.
- A canonical constructor matching the signature `Product(String code, int quantity)`.
- Two public accessors `code()` and `quantity()` returning the values of the component fields.
- `equals(Object)`, `hashCode()`, and `toString()` methods derived from the **state of the component fields**.

For example, `new Product("A1", 3).code()` returns `"A1"`. A constructor that validates and normalizes `code` determines the **stored** value; the accessor determines the value **provided to callers**.

| Member | Responsibility | Consistency requirement |
|---|---|---|
| Record header | Declares component names, types, and order | Defines the canonical constructor and accessors |
| Canonical constructor | Receives, validates, normalizes, and stores values | Successfully constructed instances must meet promised invariants |
| Component field | Holds the record's actual data | All generated comparisons/descriptions read from here |
| Accessor | Exposes component value to callers | Must not silently transform into a value that cannot reconstruct the same state |
| Generated `equals/hashCode/toString` | Compares, hashes, and describes from component fields | Do not assume they invoke your custom accessor |

**Key point:** Writing a custom accessor **does not change** how the constructor stores components. Conversely, normalizing in the constructor does not automatically make a badly written accessor consistent.

## 2. The "Copy Invariant": Relationship Between Accessor and Constructor

Java specifies an important convention for records: if you read all components of a record and pass those values into its canonical constructor to create a new record, the new instance should **equal** the old one.

For a record `R` with components `c1`, `c2`, ..., `cn`:

~~~java
R original = /* a validly constructed R */;
R reconstructed = new R(
        original.c1(),
        original.c2()
        // ... remaining accessors in header order
);
boolean consistent = original.equals(reconstructed);
~~~

This is **pseudocode illustrating the convention**, not a standalone program: `R` and the accessors must be replaced with a concrete record. The goal is `consistent == true`.

For a single-component record:

~~~java
record Label(String value) {}

Label a = new Label("java");
Label b = new Label(a.value());
System.out.println(a.equals(b)); // true
~~~

This snippet belongs inside a runnable class/method. Instance `b` is reconstructed from `a`'s accessor, so its component field holds the same value.

### Why Does This Principle Matter?

1. An accessor should return information **sufficient to reconstruct an equal record value**, following the constructor's rules.
2. The constructor should clarify validation and normalization so values obtained from accessors do not alter the object's meaning.
3. Generated `equals()` and `hashCode()` read **component fields**, not transformed outputs from hand-written accessors. Thus, an accessor that masks, rounds, or alters data may prevent callers from reconstructing an equivalent record.
4. This invariant is a **design contract**, not a check the compiler can verify for every custom accessor and constructor.

When a record holds mutable types such as `List`, you must also keep data stable across consecutive reads. Having `final` fields alone does not provide automatic deep immutability.

## 3. Rules for Declaring an Explicit Accessor

Example customizing an accessor for a `List<String>` component:

~~~java
import java.util.ArrayList;
import java.util.List;

record LabelSet(List<String> labels) {
    LabelSet {
        labels = List.copyOf(labels);
    }

    @Override
    public List<String> labels() {
        return new ArrayList<>(labels);
    }
}
~~~

When calling `labels()`, callers receive a **new list** with contents equivalent to the list stored in the record. It can be modified independently without touching the record's component field. The constructor uses `List.copyOf` for unmodifiable internal storage; the accessor uses `new ArrayList<>(labels)` when the API intentionally hands callers a **mutable copy**.

An explicit accessor must satisfy Java Language Specification syntax rules:

- Name **matches the component name**, with no parameters; e.g., `labels()`.
- Return type **matches the declared component type exactly**, here `List<String>`; do not widen to `Object` or narrow to a different collection type.
- Must be a **`public` instance method**; cannot be `private`, `protected`, or `static`.
- Must have no type parameters of its own and **must not declare a `throws` clause**.
- `@Override` is permitted on explicit record accessors; it helps catch cases where a component is renamed without updating the method.

When no special read behavior is needed, **keeping Java's generated accessor** is clearest:

~~~java
record Coordinate(int x, int y) {}
~~~

Java already provides `x()` and `y()`. Manually writing `public int x() { return x; }` adds no value if it merely returns the field verbatim.

**Note on annotations:** Annotations on a record component can propagate to the **generated** accessor when applicable to method targets. If you declare an explicit accessor yourself, component annotations are **not automatically copied onto your explicit accessor**. If a framework reflects on method annotations, check whether the annotation must also be placed on the accessor.

## 4. Complete Java 17+ Example: Accessor Returning Copies Consistently

Create **`RecordAccessorDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class RecordAccessorDemo {

    record LabelSet(String owner, List<String> labels) {
        LabelSet {
            owner = Objects.requireNonNull(owner, "owner").strip();
            if (owner.isEmpty()) {
                throw new IllegalArgumentException("owner is blank");
            }

            labels = List.copyOf(
                    Objects.requireNonNull(labels, "labels")
            );
        }

        @Override
        public List<String> labels() {
            return new ArrayList<>(labels);
        }
    }

    // INTENTIONALLY FLAWED DESIGN to show accessor/constructor mismatch.
    record BadKey(String value) {
        BadKey {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public String value() {
            return value.strip().toUpperCase(Locale.ROOT);
        }
    }

    // Proper design: normalize before storing into the component field.
    record GoodKey(String value) {
        GoodKey {
            value = Objects.requireNonNull(value, "value")
                    .strip()
                    .toUpperCase(Locale.ROOT);
        }
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(
                List.of("core", "api")
        );
        LabelSet original = new LabelSet("  An  ", source);

        source.add("outside");
        List<String> returned = original.labels();
        returned.add("local");

        LabelSet reconstructed = new LabelSet(
                original.owner(), original.labels()
        );

        System.out.println("owner=" + original.owner());
        System.out.println("labels=" + original.labels());
        System.out.println("source=" + source);
        System.out.println("returned=" + returned);
        System.out.println(
                "copyEquals=" + original.equals(reconstructed)
        );
        System.out.println(
                "hashEquals=" +
                (original.hashCode() == reconstructed.hashCode())
        );
        System.out.println("record=" + original);

        BadKey bad = new BadKey("ab");
        BadKey badCopy = new BadKey(bad.value());
        System.out.println("badAccessor=" + bad.value());
        System.out.println("badCopyEquals=" + bad.equals(badCopy));
        System.out.println("badStored=" + bad);

        GoodKey good = new GoodKey("  ab  ");
        GoodKey goodCopy = new GoodKey(good.value());
        System.out.println("goodAccessor=" + good.value());
        System.out.println("goodCopyEquals=" + good.equals(goodCopy));
        System.out.println("goodStored=" + good);
    }
}
~~~

Compile and run with JDK 17 or a newer JDK targeting Java 17:

~~~bash
javac --release 17 RecordAccessorDemo.java
java RecordAccessorDemo
~~~

**Exact standard output:**

~~~text
owner=An
labels=[core, api]
source=[core, api, outside]
returned=[core, api, local]
copyEquals=true
hashEquals=true
record=LabelSet[owner=An, labels=[core, api]]
badAccessor=AB
badCopyEquals=false
badStored=BadKey[value=ab]
goodAccessor=AB
goodCopyEquals=true
goodStored=GoodKey[value=AB]
~~~

### Input and Output Analysis

**For `LabelSet`:**

1. The compact canonical constructor runs `strip()` on parameter `owner`, storing `"An"` instead of `"  An  "`.
2. `List.copyOf(labels)` captures a snapshot of the input list; this list is **unmodifiable via the `List` API**. The example uses immutable `String` elements.
3. After `original` is created, the program adds `"outside"` to the input `source` list. `original.labels()` still returns `[core, api]` because the record stored a separate list.
4. The custom `labels()` accessor creates a `new ArrayList<>(labels)` on **every call**. Adding `"local"` to `returned` does not affect data stored in the record.
5. `reconstructed` is built from `original.owner()` and `original.labels()`. The constructor normalizes `owner` the same way, and `List.copyOf` stores a list with identical elements. Generated `equals` treats both component fields as equivalent and returns `true`; both records share the same hash code.
6. Generated `toString()` renders **the stored fields**, unaffected by external changes to `source` or `returned`.

**For `BadKey` and `GoodKey`:**

- `BadKey("ab")` **stores raw `"ab"`** because the constructor does not normalize; the accessor returns `"AB"`. A copy built from the accessor stores `"AB"`, so `bad.equals(badCopy)` is `false`. `toString()` still reveals the stored field is `"ab"`.
- `GoodKey("  ab  ")` normalizes to `"AB"` **inside the constructor**. The default accessor returns the exact stored value. Reconstructing a copy from `good.value()` still stores `"AB"`, so both records are equal.

The first pattern shows **deliberate accessor customization that preserves logical value**. The second contrasts **read-time transformation** against **construction-time normalization** to show why both sides must be designed together.

## 5. Execution Timing in Compact Constructors and Accessors

For `LabelSet`, visualize the flow:

~~~text
new LabelSet("  An  ", source)
  ↓
Implicit parameters owner, labels receive arguments
  ↓
Compact constructor body:
  owner = owner.strip()          → "An"
  validate owner
  labels = List.copyOf(labels)   → unmodifiable stored list
  ↓
Body completes normally
  ↓
Java assigns final component fields from processed parameters
  ↓
new returns initialized LabelSet instance
  ↓
Accessor calls:
  owner()  → field value "An" (generated by Java)
  labels() → new ArrayList<>(field labels) (user-written)
~~~

Practical rules:

- **Constructors** perform validation, normalization, and defensive copying **before state is published**.
- **Accessors** expose reads from already validly constructed state.
- To prevent mutable inputs from altering the record, defend on **ingress** (constructor).
- To prevent callers from directly mutating stored mutable objects, defend on **egress** (accessor) **or** store an already unmodifiable object and return it directly.
- Avoid placing normalization that affects record value identity inside an accessor; internal data and exposed values can diverge.

In a compact constructor, component fields are assigned automatically by Java **after the body completes normally**, in header order. You must not write `this.owner = ...` or `this.labels = ...` inside a compact constructor body. If the body throws an exception, record creation fails and no valid instance is returned to the caller.

## 6. How to Customize an Accessor While Preserving Consistency

### 6.1. Returning a Content-Equivalent Copy

For a `List<String>` component, distinct list instances can still be **equal under `List.equals`** when they contain equal elements in the same order. Thus:

~~~java
@Override
public List<String> labels() {
    return new ArrayList<>(labels);
}
~~~

does not alter logical contents when reconstructing `new LabelSet(owner(), labels())`. This is an illustrative accessor body inside `LabelSet`, not a standalone class.

**Condition:** Check the **component type's equality rules**, not just display appearance. If a copy looks identical yet the type's `equals` treats them as unequal, the invariant still breaks.

### 6.2. Do You Need a Mutable Copy or an Unmodifiable List?

If the goal is solely to **forbid callers from modifying the list**, a simpler option is:

~~~java
import java.util.List;

record ImmutableLabels(List<String> labels) {
    ImmutableLabels {
        labels = List.copyOf(labels);
    }
}
~~~

The generated `labels()` accessor returns the stored unmodifiable list directly. No custom accessor is needed if returning that meets the API contract.

Conversely, in `LabelSet`, the custom accessor explicitly returns a fresh `ArrayList` because **callers are allowed to mutate their returned copy** without affecting the record. In exchange, every call allocates a new list and copies element references; consider performance if the list is large or the accessor is called frequently.

`List.copyOf` shallow-copies element references and does not deep-copy mutable elements. With `String` elements, the example's immutability requirement is met. With mutable element objects, additional protection or a better value model is needed.

### 6.3. Do Not Apply Mechanically to Arrays

Be especially careful with array-typed record components:

~~~java
record Bytes(byte[] data) {
    Bytes {
        data = data.clone();
    }

    @Override
    public byte[] data() {
        return data.clone();
    }
}
~~~

This example guards against direct mutations on the array, yet **does not automatically uphold the copy invariant with Java-generated `equals`**: Java arrays use **reference equality**, so two cloned arrays with identical contents are unequal under `Object.equals`. Cloning in both constructor and accessor means a record reconstructed from the accessor holds a **different array object**; default `equals` returns `false`.

Do not assume "clone" always means "preserves record value." If content-based comparison is required, consider a **value wrapper type** with content-based `equals/hashCode`, an appropriate `List<Byte>`, or explicitly implement comparison/representation methods and test the invariant. If writing `equals/hashCode` manually, both methods must follow the same rules and avoid mutable data whose hash could change when used as a key.

### 6.4. Accessors That Mask or Discard Data

An accessor such as:

~~~java
@Override
public String value() {
    return "***";
}
~~~

is an **illustrative method body**, meaningful only inside a record with a `String value` component. It discards the information needed to reconstruct the original: constructing a new record from `value()` stores `"***"` instead of the actual stored value. Default `equals` still compares the real component fields.

If you merely want a **masked display view**, use a method with a **different name from the accessor**:

~~~java
record AccessCode(String code) {
    String maskedCode() {
        return "***";
    }
}
~~~

With this approach, Java's generated `code()` still reflects the stored data, while `maskedCode()` clearly signals a redacted display helper. **Security note:** Because `code()` and generated `toString()` can still expose data, do not rely on this pattern to hold sensitive secrets without appropriate protection policies. A masked helper method **is not a security boundary**.

## 7. Common Pitfalls When Pairing Accessors with Constructors

| Scenario | Consequence | Fix |
|---|---|---|
| Normalizing only in the accessor like `BadKey` | Field keeps raw value; accessor returns transformed value; copies from accessor can have `equals == false` | Normalize directly inside the canonical constructor |
| Constructor accepts mutable `ArrayList` directly, accessor returns field directly | Callers mutate input list or returned list, changing observable state | Defensive copy in constructor; return unmodifiable data or a copy in accessor |
| Returning `null` or a placeholder for non-null stored state | Read output loses data; copy invariant no longer holds | Keep components true to the data or use a separate display method |
| Changing accessor return type (e.g., `List<String>` component, `ArrayList<String>` accessor) | Violates requirement that return type **match component exactly** | Declare the method returning `List<String>` |
| Using `private` / `static` / `throws` on an accessor | Violates record accessor declaration rules | Make it a `public` instance method, zero parameters, no `throws` |
| Custom accessor generating values that vary by time or per call | Same record returns unstable values, breaking copies/caches/tests | Use a differently named method; separate derived values from components |
| Assuming generated `equals/hashCode/toString` call custom accessors | Reads and comparisons see two diverging "versions" of state | Remember they derive directly from component fields |
| Using an array component and cloning in the accessor | Cloning yields a new reference; default `equals` does not compare array contents | Use a type with value equality or redesign the equality contract |
| Putting an annotation on a component and forgetting an explicit accessor | Frameworks reflecting on methods miss the annotation | Check where frameworks inspect annotations and re-apply if needed |

### Compile Error: Invalid Accessor Signature

~~~java
// INTENTIONALLY INVALID - illustrates a compile error, does not compile.
record Invalid(String value) {
    @Override
    public Object value() {
        return value;
    }
}
~~~

The return type `Object` does not match the component's `String`. Change it to `public String value()` or remove the method so Java generates the right accessor.

~~~java
// INTENTIONALLY INVALID - accessors cannot have a throws clause.
record InvalidThrows(String value) {
    @Override
    public String value() throws Exception {
        return value;
    }
}
~~~

Even if the body throws no exceptions, an explicit record accessor **must not declare `throws`**. Remove `throws`; if failure-prone logic is needed, handle it specifically or design a separate domain method so accessors remain predictable.

## 8. Design and Testing Workflow

**Step 1 — Define the record's core value.** Is the record storing an identifier, label set, coordinates, or composite state? What does each component mean and what `equals` semantics does its type support?

**Step 2 — Choose constructor normalization.** For codes needing `trim`, `strip`, or case normalization, do it inside the canonical constructor. Use a deterministic, domain-appropriate policy (e.g., `Locale.ROOT` for locale-independent codes).

**Step 3 — Override an accessor only for a concrete reason.** Legitimate reasons include returning a defensive copy of a reference component or an equivalent representation under the value contract. If the default suffices, do not add extra code.

**Step 4 — Separate "record value" from "presentation data."** If callers need masked, abbreviated, or formatted strings, name separate methods like `maskedCode()`, `displayName()`, or `summary()`. Keep the component accessor suitable for value reconstruction.

**Step 5 — Verify reference immutability.** For `List`, `Map`, arrays, or mutable objects, test mutating source inputs, returned values, and nested elements. Copy-in/copy-out choices must match the component's `equals/hashCode` behavior.

**Step 6 — Verify the copy invariant and generated behavior.** Construct record `a` from valid input and record `b` from all of `a`'s accessors in component order. Assert `a.equals(b)` and, when equal, `a.hashCode() == b.hashCode()`. Inspect `toString()` to verify actual stored fields and avoid leaking information.

**Step 7 — Test boundary inputs.** Test `null`, empty/whitespace strings, mutable lists, `null` elements, and inputs whose meaning shifts under normalization. For floating-point or array components, double-check comparison rules.

A general check snippet within the scope of `GoodKey`:

~~~java
GoodKey a = new GoodKey("  code  ");
GoodKey b = new GoodKey(a.value());

System.out.println(a.value());            // CODE
System.out.println(a.equals(b));           // true
System.out.println(a.hashCode() == b.hashCode()); // true
~~~

This snippet uses `GoodKey` from the earlier example program and is not standalone.

## 9. Self-Check

**Question 1.** `BadKey("ab")` stores `"ab"` yet its accessor returns `"AB"`. Why is `new BadKey(bad.value()).equals(bad)` `false`?

**Answer:** The constructor did not normalize, so the two instances store different component fields `"ab"` and `"AB"`. Generated `equals` compares stored fields, not accessor results.

**Question 2.** Why can `LabelSet.labels()` return a fresh `ArrayList` while copies of the record still equal the original?

**Answer:** The component type is `List<String>`; the new list holds the same elements in the same order, and `List.equals` compares by content. The constructor likewise stores those same contents.

**Question 3.** Is writing only `labels = List.copyOf(labels);` in the compact constructor without writing a custom accessor safe?

**Answer:** Yes, when the requirement is to expose an unmodifiable list of suitable immutable elements. The generated accessor returns the stored unmodifiable list; no mutable copy is needed.

**Question 4.** Why can a record containing `byte[]` fail the copy invariant even when `clone()` is used in both constructor and accessor?

**Answer:** Cloned arrays are distinct objects with different references. A record's generated `equals` delegates to the component's `equals`; arrays do not compare contents via `Object.equals`.

**Question 5.** Can an accessor be declared `public ArrayList<String> labels()` when the component is `List<String> labels`?

**Answer:** No. An explicit record accessor's return type must **match the component type exactly** (`List<String>`); declare `public List<String> labels()` and return an `ArrayList<String>` instance inside the body if needed.

**Question 6.** To display a masked code, should you change `code()` to return `"***"` or add `maskedCode()`?

**Answer:** Add a separate display method `maskedCode()` so `code()` stays consistent with the constructor. For truly sensitive secrets, also enforce proper security policies and a safe `toString()`.

## References

- [Java Language Specification 17, §8.10.3 — Record Members](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.10.3): explicit accessor constraints, component fields, generated `equals/hashCode/toString`, and the copy invariant.
- [Java Language Specification 17, §8.10.4 — Record Constructors](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.10.4): canonical and compact constructors.
- [Java SE 17 API — `java.lang.Record`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html): record contract, constructors, accessors, and derived methods.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): standardization of records in Java 16.

**Takeaway:** **Constructors establish stored data; accessors expose it.** When customizing an accessor, ensure the returned value can still reconstruct an equal record, remember that default `equals/hashCode/toString` read component fields, and use separate methods for lossy display formats.