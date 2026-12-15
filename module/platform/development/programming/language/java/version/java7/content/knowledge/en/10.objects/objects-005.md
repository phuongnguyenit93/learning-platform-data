# `Objects` in Java: Multi-Field Hashing and Distinguishing `hash` from `hashCode`

## 1. Objectives

`java.util.Objects` is a utility class introduced in **Java 7**, still used in Java 17+ and current Java releases. Two methods are easily confused:

- **`Objects.hashCode(Object o)`**: computes the hash code of **a single object**, handling `null`; returns `0` if the argument is `null`, otherwise returns `o.hashCode()`.
- **`Objects.hash(Object... values)`**: computes a hash code for **a sequence of values**; convenient when implementing `hashCode()` for an object with multiple fields. Java computes it as if gathering the arguments into an `Object[]` array and calling `Arrays.hashCode(Object[])`.

Meanwhile, **`Object.hashCode()`** is an instance method present on every Java object. It differs from both static utilities above: the object's own class can **override `hashCode()`** so the hash code reflects the meaning of `equals()`.

**Quick usage rules:**

```java
Objects.hashCode(value);           // one value, null-safe
Objects.hash(first, second, third); // combine multiple values
someObject.hashCode();             // instance method call; NPE if reference is null
```

The snippet above illustrates calls assuming the variables are already declared. This lesson not only presents syntax but also clarifies **multi-field hashing, the `equals`/`hashCode` contract, performance, and array cases**. This knowledge remains applicable in modern Java; no obsolete methods or libraries are needed.

## 2. Distinguishing three very similar names

| Call | Where declared? | Input | When object is `null`? | Intended use |
| --- | --- | --- | --- | --- |
| `obj.hashCode()` | `java.lang.Object`, often overridden | `this`, no parameters | Calling on a `null` reference throws `NullPointerException` | The object's hash code contract |
| `Objects.hashCode(obj)` | `java.util.Objects` | One `Object` reference | Returns `0` | Null-safe retrieval of a single value's hash code |
| `Objects.hash(a, b, c)` | `java.util.Objects` | `Object...`: a **sequence of elements** | Each `null` element contributes `0`; must be distinguished from a `null` varargs array itself | Combining hash codes of multiple fields |

A few easily overlooked points:

1. `Objects.hashCode(x)` does not invent a new hashing algorithm for `x`: when `x != null`, it **calls `x.hashCode()` directly**.
2. `Objects.hash(x)` **is not generally equal to** `Objects.hashCode(x)` even when passing just one value. This is explicitly documented in the JDK API.
3. `Objects.hash(...)` is a static method on the `Objects` utility; **there is no equivalent `Object.hash(...)` method**.
4. `hashCode()` returns an `int`. Hash values **can be negative, zero, or identical** for different objects; it is not an ID, cryptographic key, or unique proof of equality.

### 2.1. Simple numeric example

```java
System.out.println(Objects.hashCode(7)); // 7
System.out.println(Objects.hash(7));     // 38
System.out.println(Objects.hash(1, 2));  // 994
```

These illustrative statements sit inside a method with `import java.util.Objects`. Because `7` is autoboxed to `Integer` when passed to a utility accepting `Object`, `Objects.hashCode(7)` uses `Integer.hashCode()` and produces `7`.

In contrast, `Objects.hash(7)` treats the argument as **a one-element sequence**. The combining formula of `Arrays.hashCode(Object[])` starts at `1`, so:

- One element `7`: `31 × 1 + 7 = 38`.
- Two elements `1, 2`: after the first element `31 × 1 + 1 = 32`, after the second element `31 × 32 + 2 = 994`.

Do not use `Objects.hash(field)` when the goal is simply to obtain the **inherent hash code** of `field` itself. For a single ordinary field, `Objects.hashCode(field)` expresses intent more clearly and avoids varargs array allocation overhead.

## 3. How multi-value hash combination works

According to the API specification, `Objects.hash(values)` produces a result equivalent to `Arrays.hashCode(Object[])` on the argument sequence. For a non-null sequence:

```java
int result = 1;
for (Object value : values) {
    result = 31 * result + Objects.hashCode(value);
}
```

This is **internal illustrative pseudocode**, with `values` being an `Object[]` already in scope. Do not mistake this for an API you must rewrite yourself in order to use `Objects.hash(...)`.

Meaning:

- Initializes the combined value at `1`.
- Iterates in field **order**.
- Each field contributes its own hash code; `null` contributes `0`.
- Multiplying by `31` before adding makes element position/sequence affect the result.
- Arithmetic uses Java `int`, which can overflow 32 bits; this is normal in hash codes and should not be treated as a business bug.

Because order matters:

```java
int forward = Objects.hash("A", "B");
int reversed = Objects.hash("B", "A");
```

The two values **can differ**; do not swap field order when modifying a `hashCode()` implementation without reviewing the equality policy.

### 3.1. `null` fields and empty sequences

`Objects.hashCode(null)` definitely returns `0`. For `Objects.hash(...)`, **two distinct levels** must be understood: an element of the sequence versus the array holding the sequence itself.

```java
Objects.hashCode(null);       // 0: a single null object
Objects.hash((Object) null);  // 31: sequence containing one null element
Objects.hash((Object[]) null);// 0: the varargs array itself is null
Objects.hash();               // 1: empty sequence
```

These are results verified on JDK 17. Specifically:

- `Objects.hash((Object) null)` creates a **one-element** sequence with value `null`, so the result is `31 * 1 + 0 = 31`.
- `Objects.hash((Object[]) null)` passes **a null array reference** into the varargs parameter, equivalent to `Arrays.hashCode((Object[]) null)`, returning `0`.
- `Objects.hash()` receives an empty sequence, so the initial value `1` remains unchanged.

**Avoid writing the ambiguous `Objects.hash(null)`** when intending to test a single null value: due to how Java handles varargs and overloading/typing of the `null` literal, the compiler may treat it as a **null varargs array** and emit a warning. If you truly want a **single null element**, write `Objects.hash((Object) null)` explicitly; if you want to hash a single value, use `Objects.hashCode(null)`.

## 4. Multi-field hashing for a value object

### 4.1. The problem of `equals` and `hashCode`

Suppose a customer key has these properties:

- `country`: country, may be `null`.
- `id`: integer code.
- `tier`: tier level, may be `null`.

If two objects share these three values, the application considers them **equal in content** even if created by two separate `new` calls. We need to override both `equals(Object)` and `hashCode()` using **the same criteria**.

```java
static final class CustomerKey {
    private final String country;
    private final int id;
    private final String tier;

    CustomerKey(String country, int id, String tier) {
        this.country = country;
        this.id = id;
        this.tier = tier;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof CustomerKey that)) return false;

        return id == that.id
                && Objects.equals(country, that.country)
                && Objects.equals(tier, that.tier);
    }

    @Override
    public int hashCode() {
        return Objects.hash(country, id, tier);
    }
}
```

This is an **illustrative nested class**, completely defined in the runnable program in section 8. The `instanceof CustomerKey that` syntax is pattern matching supported on Java 17+, not Java 7 syntax. Meanwhile, `java.util.Objects` and `Objects.hash`/`hashCode` have been available since Java 7.

**Explanation:**

1. `equals` uses `id == that.id` because `id` is a primitive `int`.
2. `Objects.equals(a, b)` compares references null-safely, delegating to `equals` on non-null objects.
3. `hashCode` combines **the exact three fields used in `equals`** via `Objects.hash(country, id, tier)`.
4. `int id` is autoboxed to `Integer` to be passed through `Object...`; the hash code of `Integer` equals its `int` value.
5. `null` fields are handled; there is no need to write `tier == null ? 0 : tier.hashCode()` for each field.

### 4.2. Why must the same set of fields go into both?

Consider:

```java
CustomerKey a = new CustomerKey("VN", 17, null);
CustomerKey b = new CustomerKey("VN", 17, null);

System.out.println(a.equals(b));                 // true
System.out.println(a.hashCode() == b.hashCode()); // true
```

If `equals` relies on `country`, `id`, and `tier`, while `hashCode` hashes a field **outside the equality criteria** (for instance, a distinct generated ID per object), two objects with identical content could return different hash codes and **violate the contract**.

Conversely, if `equals` uses all three fields while `hashCode` only uses `id`, that **does not necessarily violate** the equal ⇒ same hash requirement, yet it causes more distinct objects to collide, potentially hurting performance. The most maintainable approach is usually to compute the hash code from the exact fields that determine `equals`.

**Is there a rule "different hashes mean equals must be false"?** In fact, if two contract-compliant objects have different hash codes, they **cannot be equal**. However, the converse **does not hold**: **equal hashes do not prove equals is true**.

## 5. The `equals`/`hashCode` contract and hash-based collections

### 5.1. Three key conditions of `hashCode`

The `Object.hashCode()` contract requires:

1. **Consistency within a single execution**, as long as information used in `equals` comparisons on the object does not change.
2. **Two objects equal under `equals` must have the same `hashCode`**.
3. Two objects **not equal are still allowed to share the same hash code**; uniqueness is not required.

Containers like `HashMap` and `HashSet` use hash codes to organize lookups, then use `equals` to identify the matching key/element. If you override `equals` without overriding `hashCode` consistently, a set may store **two objects that business logic considers duplicates** or fail to find a key as expected.

```java
Set<CustomerKey> keys = new HashSet<>();
keys.add(new CustomerKey("VN", 17, null));
keys.add(new CustomerKey("VN", 17, null));

System.out.println(keys.size()); // 1
```

The snippet above illustrates usage with `java.util.Set`, `java.util.HashSet`, and the `CustomerKey` class defined above.

### 5.2. Hash collisions are normal

`hashCode()` returns an exact **32-bit `int`**, whereas the number of objects and states can be far larger. Having two distinct values share the same hash is unavoidable.

A memorable example:

```java
System.out.println("Aa".equals("BB")); // false
System.out.println("Aa".hashCode() == "BB".hashCode()); // true
```

The two strings are unequal yet have the same `String.hashCode()`. This **does not violate** the Java contract. Therefore:

- **Do not** write `return a.hashCode() == b.hashCode();` to implement `equals`.
- **Do not** use hash codes as unique identifiers for critical data.
- **Do not** use `Objects.hash(...)` as cryptography, digital signatures, MACs, or password hashing. It is not designed for active collision resistance.
- **Do not** deduce that two records with matching hashes are identical records.

### 5.3. Mutable keys are another pitfall

If a field contributing to `equals`/`hashCode` is mutated **after** the object is added as a key in a `HashMap` or an element in a `HashSet`, the collection may keep the object in a slot chosen by the old hash. After the field changes, lookups using the new hash can fail.

**Prefer immutable value objects**: key fields are typically declared `final`; when holding mutable collections or arrays, make defensive copies or use appropriate immutable structures. Writing `final int[] values` does **not** make array contents immutable, because array elements can still be modified.

## 6. Major pitfall: array fields and `Objects.hash(...)`

Java arrays by default inherit `Object.equals`/`Object.hashCode` (comparing and hashing by **identity**, not by content). This causes subtle bugs when an object defines equality based on **array contents**.

### 6.1. `Objects.hashCode(array)` does not hash array contents

```java
int[] first = {2, 3};
int[] second = {2, 3};

System.out.println(Arrays.equals(first, second)); // true
System.out.println(
        Arrays.hashCode(first) == Arrays.hashCode(second)); // true
```

Here `Arrays.equals(int[], int[])` and `Arrays.hashCode(int[])` are both content-based. However:

```java
Objects.hashCode(first);  // calls first.hashCode(), identity-based by default
Objects.hash(first);      // one-element sequence of int[]; hashes element by identity
```

The last two expressions **do not hash the contents 2 and 3**. Therefore, if a class's `equals` uses `Arrays.equals(...)` for an array field, `hashCode` must also use the corresponding **`Arrays.hashCode(...)`**; do not pass the array directly into `Objects.hash(...)` assuming all inner elements are hashed by content.

**The right way for an `int[]` field:**

```java
@Override
public int hashCode() {
    return 31 * Objects.hashCode(name)
            + Arrays.hashCode(components);
}
```

In the same class, `equals` should use `Objects.equals(name, other.name)` and `Arrays.equals(components, other.components)`. The runnable example below demonstrates this pair of implementations.

### 6.2. `Object[]` arrays have an extra varargs trap

The signature of `Objects.hash` is `Object... values`. If you pass **an `Object[]` directly**, Java can treat it as **the varargs array itself**, meaning each element of the array becomes an individual value to be hashed:

```java
Object[] items = {"x", 7};

Objects.hash(items);             // computed the same way as Arrays.hashCode(items)
Objects.hash((Object) items);    // a single element: reference to the whole array
Objects.hashCode(items);         // calls hashCode() on the array object
Arrays.hashCode(items);          // hashes contents at one level
```

The two calls `Objects.hash(items)` and `Objects.hash((Object) items)` have **different semantics**, even though only an `(Object)` cast was added. With `Objects.hash(items)`, the `Object[]` argument matches the varargs element array. With `Objects.hash((Object) items)`, the entire array is treated as **one element** of the hash sequence, and an array element's default hash code is its identity hash code.

For `int[]`, which is not an `Object[]`, calling `Objects.hash(intArray)` treats the entire primitive array as **a single varargs element**, so it definitely cannot be assumed equivalent to `Arrays.hashCode(intArray)`.

**The clearest guidelines:**

- Need to hash the contents of `int[]` or another primitive array → `Arrays.hashCode(array)`.
- Need to hash the contents of `Object[]` at one level → `Arrays.hashCode(array)`.
- Need to hash nested contents of `Object[]` → `Arrays.deepHashCode(array)`, when appropriate.
- Need to hash **non-array fields** of an object → `Objects.hash(field1, field2, ...)` is usually more convenient.

### 6.3. Nested arrays: use the `deepEquals` / `deepHashCode` pair

Suppose:

```java
Object[] a = {new int[]{2, 3}};
Object[] b = {new int[]{2, 3}};

System.out.println(Arrays.deepEquals(a, b)); // true
System.out.println(
        Arrays.deepHashCode(a) == Arrays.deepHashCode(b)); // true
```

`Arrays.hashCode(Object[])` only hashes one level: when an element is itself an array, it defaults to using the sub-array object's own hash code. `Arrays.deepHashCode(Object[])` recursively hashes sub-array contents (including primitive arrays), pairing with `Arrays.deepEquals(Object[], Object[])`.

**Current warning:** Do not call `Arrays.deepHashCode` on an `Object[]` array **that directly or indirectly contains itself**; the API specification states behavior is undefined for cyclic nested arrays. Design suitable data structures instead of assuming deep hash handles every object graph.

### 6.4. Protecting arrays inside value objects

For keys stored in hash-based collections, it is not enough to use `Arrays.hashCode` properly — you must also **prevent outsiders from modifying array contents** after key creation.

```java
VectorKey(String name, int[] components) {
    this.name = name;
    this.components = components.clone(); // defensive copy of input
}
```

If a getter must return the array, consider returning `components.clone()` instead of exposing the direct reference. If the array could be `null`, define a clear handling contract before calling `clone()`; this example assumes non-null input.

## 7. Performance: convenience of `Objects.hash` and when to write manually

### 7.1. `Objects.hash(...)` is clear, but has overhead

`Objects.hash(Object... values)` takes a **varargs array**. When passing multiple separate fields, the call may allocate a temporary array and autobox primitives such as `int` or `long` to fit into the `Object` sequence. The JIT compiler may optimize away some allocations under suitable conditions, yet **it is not guaranteed to eliminate all allocations**.

For small data types not running on a *hot path* millions of times, prioritize readability:

```java
@Override
public int hashCode() {
    return Objects.hash(country, id, tier);
}
```

Do not optimize prematurely based on a blanket assumption that `Objects.hash` is always significantly slow. When the application is genuinely impacted, **measure with an appropriate benchmark** and optimize the code backed by evidence.

### 7.2. When optimization is needed, compute using the direct formula

An equivalent hash code for three non-array fields can be computed as:

```java
@Override
public int hashCode() {
    int result = 1;
    result = 31 * result + Objects.hashCode(country);
    result = 31 * result + Integer.hashCode(id);
    result = 31 * result + Objects.hashCode(tier);
    return result;
}
```

Here:

- `Objects.hashCode(country)` and `Objects.hashCode(tier)` handle `null`.
- `Integer.hashCode(id)` handles primitive `int` without writing `new Integer(...)`.
- The update sequence of `result` matches how `Arrays.hashCode(Object[])` combines three corresponding elements.
- Because Java uses `int`, overflow can occur and remains valid for the hash formula.

**Note:** If field order or handling of a field changes (especially arrays, floating-point numbers, collections), the result may differ. Do not assume every "similar-looking" hash formula is bit-for-bit identical. The mandatory invariant remains the **equal ⇒ same hash** contract.

### 7.3. Do not cache hash codes if values can still mutate

Caching `hashCode` can be reasonable for a **truly immutable** value object with measured performance requirements, but it should not be cached unconditionally when data affecting `equals` can still be modified. A stale cached hash breaks lookups in hash-based collections.

Similarly, do not persist an object's hash code as a standalone ID across runs/JVMs. Neither the `Object.hashCode` contract nor concrete implementations promise that every recreated object in another run will have the same hash code. If a stable identifier is needed, use a dedicated business ID.

## 8. Complete Java 17+ program and verified output

This program demonstrates:

- The difference between `hash` and `hashCode` with **one argument**.
- Accurate reasoning about results with multiple numbers or `null`.
- A `CustomerKey` using `Objects.hash` in sync with `equals`.
- A `VectorKey` with an array field using `Arrays.equals` and `Arrays.hashCode` to preserve consistency.
- The `Object[]` effect when passed directly to varargs.
- `deepHashCode` and a hash collision case between two distinct strings.

Save verbatim as **`ObjectsHashVsHashCodeDemo.java`**:

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public final class ObjectsHashVsHashCodeDemo {

    static final class CustomerKey {
        private final String country;
        private final int id;
        private final String tier;

        CustomerKey(String country, int id, String tier) {
            this.country = country;
            this.id = id;
            this.tier = tier;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof CustomerKey that)) return false;

            return id == that.id
                    && Objects.equals(country, that.country)
                    && Objects.equals(tier, that.tier);
        }

        @Override
        public int hashCode() {
            return Objects.hash(country, id, tier);
        }
    }

    static final class VectorKey {
        private final String name;
        private final int[] components;

        VectorKey(String name, int[] components) {
            this.name = name;
            this.components = components.clone();
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof VectorKey that)) return false;

            return Objects.equals(name, that.name)
                    && Arrays.equals(components, that.components);
        }

        @Override
        public int hashCode() {
            return 31 * Objects.hashCode(name)
                    + Arrays.hashCode(components);
        }
    }

    public static void main(String[] args) {
        System.out.println("one.hashCode=" + Objects.hashCode(7));
        System.out.println("one.hash=" + Objects.hash(7));
        System.out.println("two.hash=" + Objects.hash(1, 2));
        System.out.println("null.hashCode=" + Objects.hashCode(null));
        System.out.println("null.asElement="
                + Objects.hash((Object) null));
        System.out.println("null.asArray="
                + Objects.hash((Object[]) null));
        System.out.println("zeroArguments=" + Objects.hash());

        CustomerKey a = new CustomerKey("VN", 17, null);
        CustomerKey b = new CustomerKey("VN", 17, null);

        System.out.println("keys.equal=" + a.equals(b));
        System.out.println("keys.hashEqual="
                + (a.hashCode() == b.hashCode()));

        Set<CustomerKey> keys = new HashSet<>();
        keys.add(a);
        keys.add(b);
        System.out.println("set.size=" + keys.size());

        VectorKey first = new VectorKey("point", new int[]{2, 3});
        VectorKey second = new VectorKey("point", new int[]{2, 3});

        System.out.println("vectors.equal=" + first.equals(second));
        System.out.println("vectors.hashEqual="
                + (first.hashCode() == second.hashCode()));

        int[] numbers = {2, 3};
        System.out.println("primitiveArray.hash="
                + Arrays.hashCode(numbers));

        Object[] items = {"x", 7};
        System.out.println("varargs.expand="
                + (Objects.hash(items) == Arrays.hashCode(items)));

        System.out.println("deep.hashEqual="
                + (Arrays.deepHashCode(new Object[]{new int[]{2, 3}})
                == Arrays.deepHashCode(new Object[]{new int[]{2, 3}})));

        System.out.println("collision="
                + ("Aa".hashCode() == "BB".hashCode()));
    }
}
```

Compile and run commands:

```bash
javac ObjectsHashVsHashCodeDemo.java
java ObjectsHashVsHashCodeDemo
```

**Exact stdout when run on JDK 17:**

```text
one.hashCode=7
one.hash=38
two.hash=994
null.hashCode=0
null.asElement=31
null.asArray=0
zeroArguments=1
keys.equal=true
keys.hashEqual=true
set.size=1
vectors.equal=true
vectors.hashEqual=true
primitiveArray.hash=1026
varargs.expand=true
deep.hashEqual=true
collision=true
```

### 8.1. Explaining each output group

**`hash` and `hashCode` group:**

- `one.hashCode=7` and `one.hash=38` prove **the two APIs are not interchangeable** even for a single integer.
- `two.hash=994` is computed using the multiplier `31` and the order of the two elements.
- `null.hashCode=0` is the null-safe behavior of `Objects.hashCode`.
- `null.asElement=31` differs from `null.asArray=0` because one is **a null element** and the other is **a null varargs array**.
- `zeroArguments=1` is the hash code of an empty sequence according to `Arrays.hashCode(Object[])`.

**Value object group:**

- `keys.equal=true` and `keys.hashEqual=true` confirm that two objects with different references but identical data satisfy the contract.
- `set.size=1` proves `HashSet` properly recognizes two keys with the same content.
- `vectors.equal=true` and `vectors.hashEqual=true` show that pairing `Arrays.equals`/`Arrays.hashCode` for an `int[]` field maintains consistency.

**Array and collision group:**

- `primitiveArray.hash=1026` is the result of `Arrays.hashCode(new int[]{2, 3})`: `((1 × 31 + 2) × 31 + 3) = 1026`.
- `varargs.expand=true` confirms that `Objects.hash(items)` with an `Object[]` directly produces the same result as `Arrays.hashCode(items)`.
- `deep.hashEqual=true` compares hash codes by **sub-array contents**.
- `collision=true` shows that two strings with different contents can still share the same hash code; this is permitted.

All statements in the complete program use built-in JDK APIs; no external dependencies are required. The `instanceof PatternVariable` syntax requires Java 16+ (Java 17 is used here), while the `Objects.hash`/`hashCode` utilities remain valid Java 7 knowledge today.

## 9. For Java `record` (Java 17+), do you need to write `hashCode` manually?

Modern Java supports record classes for value-oriented data:

```java
record Customer(String country, int id, String tier) { }

Customer first = new Customer("VN", 17, null);
Customer second = new Customer("VN", 17, null);

System.out.println(first.equals(second)); // true
System.out.println(first.hashCode() == second.hashCode()); // true
```

This snippet is **illustrative in a Java 17+ context**. A record automatically generates `equals` and `hashCode` from its components (`record components`), so manual overrides are unnecessary for simple value objects.

**Two important notes:**

1. The JDK is permitted to change implementation details of auto-generated record hashing; **do not assume `record.hashCode()` equals `Objects.hash(allComponents)`** or has a fixed numeric value.
2. For an array-typed component, a record's default `equals` uses reference-based comparison, meaning **it does not automatically compare array contents**. If domain logic requires deep content-based comparison, redesign the data type or override `equals`/`hashCode` consistently; also handle mutability with defensive copies.

Using records can make code shorter, but it does not replace understanding the hash/equals contract and array characteristics.

## 10. Common pitfalls

| Mistake | Why is it wrong? | How to handle |
| --- | --- | --- |
| Using `Objects.hash(x)` instead of `Objects.hashCode(x)` because "there is only one field" | Results usually differ, since `hash` hashes a sequence | When wanting a direct hash of one value, use `hashCode` |
| Using `Objects.hash(x, y)` as a unique identifier | Can collide, only returns a 32-bit `int` | Use stable business keys |
| Overriding `equals` but forgetting `hashCode` | Can break correctness of hash-based collections | Override both using the same information |
| Using `hashCode` in `equals` instead of field comparisons | Collisions cause distinct objects to be treated as equal | Compare fields with appropriate `equals`/`Arrays.equals` |
| Hashing mutable fields already inserted into a `HashMap` | Hash can change after insertion | Immutable value keys, defensive copies when needed |
| Calling `Objects.hash(array)` expecting `int[]` contents to be hashed | Primitive array is hashed by identity as a varargs element | `Arrays.hashCode(int[])` |
| Calling `Objects.hashCode(Object[])` expecting content hashing | Calls `hashCode()` on the array object itself | `Arrays.hashCode(Object[])` |
| Failing to realize `Objects.hash(objectArray)` can expand varargs | Changes argument interpretation; easily differs from intent | Use `Arrays.hashCode(array)` if content hashing is actually desired |
| Using `Arrays.hashCode` for nested arrays while using `deepEquals` for comparison | One is single-level, the other is deep | Use the `deepEquals`/`deepHashCode` pair for matching structures |
| Assuming `Objects.hashCode(null)` throws NPE | This utility is designed to be null-safe | Use the right API and distinguish from `obj.hashCode()` |
| Assuming objects with equal logical values have stable hashes across JVMs | Only guaranteed per class/session contract | Never persist hashCode as an ID |
| Hand-optimizing every `Objects.hash` with multiply-by-31 | Can make code harder to read without real gain | Benchmark first, then optimize hot paths |

## 11. Checklist when implementing multi-field `hashCode()`

- [ ] Clearly identified which fields determine `equals`.
- [ ] If two objects are `equals`, all information fed into the hash is **compatible**.
- [ ] Can use `Objects.hash(field1, field2, ...)` when all fields have consistent `hashCode`.
- [ ] When hashing a single value, distinguished `Objects.hashCode(value)` from `Objects.hash(value)`.
- [ ] Checked potentially `null` fields; avoided unnecessary dereferencing.
- [ ] For primitive arrays, used matching `Arrays.equals` and `Arrays.hashCode`.
- [ ] For nested object arrays, considered `deepEquals`/`deepHashCode` and cycle risks.
- [ ] If the class holds mutable arrays, protected inputs and outputs from unintended modification.
- [ ] Did not use hash codes as unique IDs, content verification, or security checks.
- [ ] Included tests: equal ⇒ same hash; distinct objects with matching keys are handled properly by `HashSet`/`HashMap`.
- [ ] Do not mutate hash-relevant fields while an object is used as a key in a collection.
- [ ] If concerned about performance, measured varargs/boxing impact before writing a manual formula.

## 12. Self-check questions

**Question 1.** Do `Objects.hashCode(null)` and `Objects.hash((Object) null)` yield the same result?  
**Answer:** No. The first returns `0`, while the second hashes a one-element sequence containing null and returns `31`.

**Question 2.** Why does `Objects.hash(1, 2)` return `994`?  
**Answer:** Starting from `result=1`, processing element `1` produces `32`, then element `2` yields `31×32+2=994`.

**Question 3.** If two objects have equal `hashCode()`, must `equals()` return `true`?  
**Answer:** No. Collisions are permitted; the mandatory requirement is only in the direction `equals ⇒ same hash`.

**Question 4.** If a class has `String name` and `int[] values`, and `equals` compares `Arrays.equals(values, other.values)`, should `Objects.hash(name, values)` be used in `hashCode`?  
**Answer:** No, because the hash code of `int[]` as a varargs element defaults to identity. You must combine `Objects.hashCode(name)` with `Arrays.hashCode(values)`, such as via a multiply-by-31 formula.

**Question 5.** Does `Objects.hash(items)` where `items` has type `Object[]` mean the same thing as `Objects.hash((Object)items)`?  
**Answer:** No. Without casting, the array can serve as the entire varargs array; casting to `Object` makes the entire array **one** element.

**Question 6.** Why do Java 17+ records usually not need a manually written `hashCode()`?  
**Answer:** The compiler automatically generates `equals`/`hashCode` from record components. However, array components still have default reference semantics and need custom handling if content-based comparison is desired.

**Question 7.** Should `Objects.hash(a,b,c)` be stored in a database as a stable, unique ID?  
**Answer:** No. A 32-bit hash code has collisions and does not replace an application's identity contract.

## 13. Conclusion and official documentation

**Core takeaways:**

- **`Objects.hashCode(x)`**: gets the hash of **a single value** null-safely.
- **`Objects.hash(x, y, z)`**: combines hashes of **multiple ordered values** following the `Arrays.hashCode(Object[])` model.
- **`obj.hashCode()`**: method on the object itself; override together with `equals` when building value objects.
- **Arrays need explicit content-based handling**: `Arrays.hashCode`/`Arrays.equals` or `deepHashCode`/`deepEquals`; do not expect `Objects.hash` to automatically descend into arbitrary arrays.
- **Hashing does not replace equality or identifiers**. Equal objects must have equal hashes; distinct objects can still share the same hash.

### Current Oracle documentation

- [Java SE 17 — `java.util.Objects`, `hash(Object...)`, and `hashCode(Object)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html).
- [Java SE 17 — `java.util.Arrays`, `hashCode`, `deepHashCode`, `equals`, and `deepEquals`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Arrays.html).
- [Java SE 17 — `java.lang.Object.hashCode()` and the `equals`/`hashCode` contract](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Object.html#hashCode()).
- [Java SE 17 — `java.lang.Record`, contract for generating `equals`/`hashCode` from components](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html).