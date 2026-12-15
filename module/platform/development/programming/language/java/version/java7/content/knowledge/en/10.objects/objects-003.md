# Null-Safe Comparison with Objects.equals in Java

**Topic:** Java 7 — `Objects`  
**Lesson:** Null-safe comparison with `Objects.equals`  
**Scope:** Java 17+; the API `java.util.Objects.equals(Object, Object)` was introduced in Java 7 and is still used in modern Java. This lesson focuses on **null-safe equality**, the `equals`/`hashCode` contract, and choosing the right method for each data structure.

## 1. The problem: calling equals() on a potentially null reference

Given two objects `left` and `right`, we often want to compare **values** rather than check whether two variables point to the **same object**.

The familiar call:

```java
boolean same = left.equals(right);
```

This is an **illustrative snippet inside a method**. If `left == null`, the call above throws `NullPointerException` before it can decide whether the two values are equal.

It can be written manually:

```java
boolean same = left == right
        || (left != null && left.equals(right));
```

Or by using the built-in API:

```java
boolean same = java.util.Objects.equals(left, right);
```

**`Objects.equals(a, b)` handles both null arguments according to deterministic rules.** This differs from `a.equals(b)` when `a` may be null. However, being null-safe **does not mean** it knows how to interpret equality under every business rule, automatically coerce numbers, deep-compare arrays, or fix an `equals` implementation that violates its contract.

### 1.1. Import and signature

```java
import java.util.Objects;

// API signature:
// public static boolean equals(Object a, Object b)
```

`Objects` is a **utility class** in `java.util`. `equals` is a `static` method; there is no need to instantiate `new Objects()`. You can call `Objects.equals(a, b)` or `java.util.Objects.equals(a, b)` when you do not want an import.

## 2. Exact rules of Objects.equals

Semantically, the comparison is equivalent to:

```java
return a == b || (a != null && a.equals(b));
```

This is an **illustrative expression** for the logic, not a standalone method. Three foundational cases:

1. If `a` and `b` are both `null`, the result is **`true`**.
2. If only one argument is `null`, the result is **`false`** for contract-compliant `equals` implementations.
3. If the two references do not point to the same object and `a` is non-null, the result is determined by **`a.equals(b)`**.

One detail must be stated accurately: if `a` is non-null and `b` is null, the call `a.equals(null)` is still executed. The `Object.equals` contract specifies that `x.equals(null)` must return `false`, but **a custom implementation violating the contract may throw an exception**. `Objects.equals` does not wrap exceptions thrown by the class author's `equals`.

### 2.1. Result table

| `a` | `b` | `Objects.equals(a, b)` | Reason |
| --- | --- | --- | --- |
| `null` | `null` | `true` | Both reference null |
| `null` | `"java"` | `false` | Only one argument is null |
| `"java"` | `null` | `false` | `String.equals(null)` returns false |
| `"java"` | `new String("java")` | `true` | String contents are identical |
| Two variables holding the same object | Same object | `true` | Reference-comparison branch |
| Two separate objects with value-based `equals` | Equal values | `true` if `equals` returns true | Depends on the class's contract |
| Two separate objects not overriding `equals` | Two different instances | Usually `false` | Inherits identity-based `Object.equals` |

**Treating two null values as equal** is a rule of the API, not a conclusion that "two business fields both missing data are valid". If the domain requires at least one real value, a **non-null check must be added**.

### 2.2. Standalone example: null, identity, and equality

Create the file `NullSafeEqualsDemo.java`:

```java
import java.util.Objects;

public class NullSafeEqualsDemo {
    public static void main(String[] args) {
        String left = new String("java");
        String right = new String("java");

        System.out.println(
                "both-null=" + Objects.equals(null, null));
        System.out.println(
                "left-null=" + Objects.equals(null, left));
        System.out.println(
                "right-null=" + Objects.equals(left, null));
        System.out.println(
                "same-reference=" + (left == right));
        System.out.println(
                "same-value=" + Objects.equals(left, right));
        System.out.println(
                "different-number-types="
                + Objects.equals(10, 10L));
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 -Xlint:all NullSafeEqualsDemo.java
java NullSafeEqualsDemo
```

**Exact stdout:**

```text
both-null=true
left-null=false
right-null=false
same-reference=false
same-value=true
different-number-types=false
```

The two calls to `new String("java")` create two distinct objects, so `left == right` is false; `String.equals` compares content, so `Objects.equals(left, right)` is true.

`Objects.equals(10, 10L)` is false because the two primitives are **boxed** into `Integer` and `Long`. Two wrapper types are not automatically converted to a common numeric type inside `Objects.equals`.

## 3. Compared with the == operator and calling equals() directly

Three forms of checks serve different purposes:

| Expression | With potentially null references | What does it compare? | When to use |
| --- | --- | --- | --- |
| `a == b` | Does not throw merely because of null | **Same reference** for references; value for primitives | Identity, null checks, enums with `==` |
| `a.equals(b)` | Can throw `NullPointerException` if `a` is null | According to `equals` declared by the class | When `a` is known non-null and equality is needed |
| `Objects.equals(a, b)` | Handles null intentionally | Identity first, then `a.equals(b)` | When one or both references may be null |
| `"ACTIVE".equals(status)` | Safe if `status` is null | String content equality | When one String constant is guaranteed non-null |
| `Objects.deepEquals(a,b)` | Handles null | Performs deep handling when both objects are arrays | When comparing suitable array structures |

**`String` example:** using `==` to compare string contents is a design bug even though interned string literals may coincidentally return true. For enums, `==` is the common choice, clear in intent, and null-safe for two enum reference variables.

**Nullable primitive wrapper example:** `Integer x` may be null; a numeric comparison like `x == 10` can trigger **unboxing** and throw `NullPointerException` if `x` is null. `Objects.equals(x, 10)` avoids unboxing in that comparison, returning false when `x` is null; it should not be used in place of arithmetic operations.

### 3.1. Why doesn't Objects.equals check "both directions"?

When `a != b` and `a != null`, the method **only calls `a.equals(b)`**. It does not additionally invoke `b.equals(a)` to verify symmetry.

If a class implements `equals` incorrectly, you can encounter:

```java
// Design issue example:
// Objects.equals(a, b) != Objects.equals(b, a)
```

This is an **illustrative snippet of a violated invariant**, not a situation to build in production. The root cause lies in an **asymmetric equals contract**, not in `Objects.equals` failing to fix that class. When a comparison changes based on argument order, fix `equals` on the relevant data type.

## 4. The Object.equals contract determines the outcome

`Objects.equals` is a null-safe wrapper around a comparison **governed by the equals contract of the involved classes**. To use it properly, you must know the basic contract of `Object.equals`:

1. **Reflexive:** for non-null `x`, `x.equals(x)` is true.
2. **Symmetric:** `x.equals(y)` and `y.equals(x)` yield the same result.
3. **Transitive:** if `x` equals `y` and `y` equals `z`, then `x` equals `z`.
4. **Consistent:** when data participating in equality does not change, repeated calls return the same result.
5. **Non-nullity:** `x.equals(null)` must be false when `x` is non-null.

**Relation to hashCode:** if `x.equals(y)` is true, `x.hashCode() == y.hashCode()` is mandatory. The reverse **is not required**: two different objects can share the same hash code (a hash collision).

If you override `equals` without overriding `hashCode` consistently, code using `HashSet`, `HashMap`, or hashing-based structures can misbehave even if `Objects.equals` returns true.

### 4.1. Without overriding equals, identity is compared by default

An ordinary class that does not override `equals` inherits the `Object.equals` implementation, which compares by reference. Two instances with identical fields are **not automatically equal**.

`Objects.equals` does not walk through each field or use reflection to "guess" which values matter. To get field-based equality, the class must implement `equals` (and `hashCode`), or use a type with appropriate value semantics such as a `record` from Java 16+.

## 5. Designing equals/hashCode using Objects.equals for nullable fields

This is a key application of `Objects.equals`: implementing `equals` for an immutable value class with nullable fields without numerous `if` branches.

Create the file `UserKeyEqualityDemo.java`:

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class UserKeyEqualityDemo {
    static final class UserKey {
        private final String tenant;
        private final String externalId;

        UserKey(String tenant, String externalId) {
            this.tenant = tenant;
            this.externalId = externalId;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) {
                return true;
            }
            if (!(other instanceof UserKey key)) {
                return false;
            }
            return Objects.equals(tenant, key.tenant)
                    && Objects.equals(externalId, key.externalId);
        }

        @Override
        public int hashCode() {
            return Objects.hash(tenant, externalId);
        }
    }

    public static void main(String[] args) {
        UserKey a = new UserKey("tenant-a", "user-7");
        UserKey b = new UserKey("tenant-a", "user-7");
        Set<UserKey> unique = new HashSet<>();
        unique.add(a);
        unique.add(b);

        System.out.println(
                "equal=" + Objects.equals(a, b));
        System.out.println(
                "hash-equal=" + (a.hashCode() == b.hashCode()));
        System.out.println(
                "set-size=" + unique.size());
        System.out.println(
                "null-field-equal="
                + Objects.equals(
                    new UserKey("tenant-a", null),
                    new UserKey("tenant-a", null)));
        System.out.println(
                "different="
                + Objects.equals(a,
                    new UserKey("tenant-b", "user-7")));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all UserKeyEqualityDemo.java
java UserKeyEqualityDemo
```

```text
equal=true
hash-equal=true
set-size=1
null-field-equal=true
different=false
```

**Important explanations:**

- `UserKey` is `final`, so no subclass can alter equality rules and introduce unintended asymmetry. Of course, you must still ensure the chosen fields reflect the true business identity.
- `this == other` handles the same-instance case quickly. For other instances, `instanceof UserKey key` verifies the type and binds a pattern variable of type `UserKey` (pattern matching for `instanceof` finalized in Java 16).
- `Objects.equals(tenant, key.tenant)` and `Objects.equals(externalId, key.externalId)` compare each field even when either or both may be null.
- `hashCode()` uses `Objects.hash(tenant, externalId)` with the same set of fields participating in `equals`. This is concise; in ultra-high-performance code, you may consider the varargs array allocation cost of `Objects.hash` and measure with real benchmarks.
- `HashSet` retains only one key for two objects with identical contents. `set-size=1` demonstrates consistent `equals/hashCode`.
- Because `Objects.equals(null, null)` returns true, **two `externalId` fields both being null are treated as equal** in this design. If the domain does not permit a missing ID, validate in the constructor (e.g., `Objects.requireNonNull(externalId)`) instead of implicitly accepting two missing values.

**An important constraint:** do not put mutable fields that can change after the object becomes a `HashMap` key or `HashSet` element into `equals/hashCode` without consideration. If the hash code changes while the object sits inside a hash-based collection, lookups/removals can fail. Immutable value objects are easier to verify.

### 5.1. Distinguishing Objects.hash and Objects.hashCode

- `Objects.hash(a, b)` combines hashes from **multiple values** via varargs, useful when writing `hashCode` for an object.
- `Objects.hashCode(x)` obtains the hash code of **one** object, returning 0 when `x` is null.
- `Objects.hash(x)` with a single argument **is not guaranteed to equal** `Objects.hashCode(x)`: it computes the hash for a one-element varargs sequence via `Arrays.hashCode(Object[])`. Do not casually swap these two forms if the contract requires consistency.

Whichever approach you choose, **the exact set of fields** used to decide equality must align with how the hash code is computed. Equal hash results **do not mean** two objects are equal.

## 6. Records in modern Java: built-in component-based equality

Since Java 16, `record` provides a way to declare a **data carrier** with automatically generated methods, including `equals`, `hashCode`, and `toString`. For simple types used as keys/values, it avoids writing manual boilerplate.

Example:

```java
record OrderLine(String sku, int quantity) {}
```

This is an **illustrative type declaration**. Two distinct `OrderLine` instances with the same record component values compare equal. `Objects.equals(order1, order2)` therefore also returns true when component equality holds.

**However, records do not automatically provide deep equality for arrays.** If a component has type `byte[]`, record equality for that array component still follows reference-based array comparison unless you redesign the contract yourself. Nor does a record deep-copy mutable objects inside components.

### 6.1. Record example combined with BigDecimal

Create `RecordAndMoneyDemo.java`:

```java
import java.math.BigDecimal;
import java.util.Objects;

public class RecordAndMoneyDemo {
    record Line(String sku, int quantity) {}
    record Bytes(byte[] data) {}

    public static void main(String[] args) {
        Line a = new Line("A", 2);
        Line b = new Line("A", 2);
        System.out.println("record=" + Objects.equals(a, b));

        Bytes x = new Bytes(new byte[] {1, 2});
        Bytes y = new Bytes(new byte[] {1, 2});
        System.out.println(
                "record-with-array=" + Objects.equals(x, y));

        BigDecimal p = new BigDecimal("1.0");
        BigDecimal q = new BigDecimal("1.00");
        System.out.println(
                "decimal-equals=" + Objects.equals(p, q));
        System.out.println(
                "decimal-numeric="
                + (p.compareTo(q) == 0));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all RecordAndMoneyDemo.java
java RecordAndMoneyDemo
```

```text
record=true
record-with-array=false
decimal-equals=false
decimal-numeric=true
```

**Two important examples of semantic differences:**

- `Line` has `String` and primitive `int` components. Equality is generated automatically, so two records with matching data return true.
- `Bytes` has an array component. The two `new byte[]{1,2}` arrays are different instances, so these two records are not equal despite identical bytes. If value equality is needed for binary payloads, write comparison logic using `Arrays.equals` and establish proper immutability/defensive copying.
- `BigDecimal.equals` compares **both value and scale**; `1.0` and `1.00` have different scales, so `Objects.equals(p,q)` returns false. `compareTo` determines they are equal **in numeric value**. Choose normalization/comparison matching monetary domain requirements rather than assuming one API is right for every model.

**Contract warning:** `BigDecimal.compareTo` can return 0 for two objects where `equals` returns false. Therefore, using a custom criterion like `compareTo==0` to define key equality in hash collections requires redesigning the hash accordingly; do not blindly replace `equals` with `compareTo` everywhere.

## 7. Arrays: Objects.equals does not compare contents

Java arrays **do not override `Object.equals` to compare element by element**. Thus:

```java
int[] a = {1, 2};
int[] b = {1, 2};
boolean same = java.util.Objects.equals(a, b);
```

This is an **illustrative snippet** inside a method; `same` is false because `a` and `b` are two distinct arrays.

Choose the method according to the data:

| Goal | Suitable API |
| --- | --- |
| Are two array references the same array? | `a == b` or `Objects.equals(a,b)` |
| Are the contents of two 1D primitive arrays equal? | `Arrays.equals(int[], int[])` or matching overload |
| Are the contents of two 1D `Object[]` arrays equal? | `Arrays.equals(Object[], Object[])`, using `Objects.equals` per element |
| Are contents of nested arrays equal, including primitive arrays at deep levels? | `Arrays.deepEquals(Object[], Object[])` / `Objects.deepEquals(a,b)` depending on argument types |
| Two potentially null objects; if arrays, need deep comparison | `Objects.deepEquals(a,b)`, while understanding limits and data semantics |

`Objects.deepEquals` is a different API from `Objects.equals`. It uses deep handling when both arguments are suitable arrays; for non-array objects, it uses regular `equals`. Like other equality APIs, deep comparison **does not automatically understand arbitrary custom containers**.

### 7.1. Standalone example for arrays and collections

Create `ArraysAndCollectionsDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class ArraysAndCollectionsDemo {
    public static void main(String[] args) {
        int[] first = {1, 2};
        int[] second = {1, 2};

        System.out.println(
                "objects-array="
                + Objects.equals(first, second));
        System.out.println(
                "arrays-content="
                + Arrays.equals(first, second));
        System.out.println(
                "deep-primitive="
                + Objects.deepEquals(first, second));

        Object[] nestedA = {
            new int[] {1, 2},
            new String[] {"x", "y"}
        };
        Object[] nestedB = {
            new int[] {1, 2},
            new String[] {"x", "y"}
        };
        System.out.println(
                "nested-deep="
                + Objects.deepEquals(nestedA, nestedB));

        System.out.println(
                "list-content="
                + Objects.equals(
                    List.of("a", "b"),
                    List.of("a", "b")));
        System.out.println(
                "list-of-arrays="
                + Objects.equals(
                    List.of(new int[] {1, 2}),
                    List.of(new int[] {1, 2})));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ArraysAndCollectionsDemo.java
java ArraysAndCollectionsDemo
```

```text
objects-array=false
arrays-content=true
deep-primitive=true
nested-deep=true
list-content=true
list-of-arrays=false
```

**Reading the output:**

1. `Objects.equals(first, second)` is false because the two primitive arrays have different identities.
2. `Arrays.equals` and `Objects.deepEquals` can compare primitive array contents, returning true.
3. `Objects.deepEquals(nestedA, nestedB)` traverses compatible sub-arrays for deep comparison.
4. `List.equals` compares contents positionally; hence two `List.of("a","b")` have equal values.
5. However, `List<int[]>` (inferred here via `List.of(new int[]{...})`) contains array elements; `List.equals` uses each element's `equals`, which is **the identity of the two arrays**. Thus `list-of-arrays=false`. `Objects.equals` does not automatically switch to `Arrays.deepEquals` just because a list contains arrays.

**Null note:** `Arrays.equals` and `Arrays.deepEquals` have explicit null policies for arrays; when both arrays are null, the result is true. But they are **array** APIs and do not replace `Objects.equals` for general objects.

### 7.2. Collections have their own equals contracts

Standard collections define equality according to the contract of the collection type:

- `List`: corresponding elements are equal in the same order.
- `Set`: same elements, independent of iteration order.
- `Map`: same key/value pairs according to the `Map.equals` contract.
- Custom collections may have their own rules or inherit identity-based equality. Check the Javadoc of the specific type.

If collection elements are mutable objects, or have broken `equals` implementations, `Objects.equals(collectionA, collectionB)` **does not fix** those issues.

## 8. Null as a missing value: when must two nulls not be treated as the same?

`Objects.equals(null,null)` is always true, yet business logic may not want to conclude "found an object with the same ID" when both IDs are missing.

For example, suppose a `User` profile has an optional `id`. If a caller searches with a blank/missing ID (`requestedId == null`) and the data also has a null ID, the expression:

```java
Objects.equals(user.id(), requestedId)
```

will return true. Depending on the domain, this can be a dangerous **false positive**. You must require both sides to have non-null IDs if the intent is "matches an existing identifier".

Create the file `BusinessNullDemo.java`:

```java
import java.util.Objects;

public class BusinessNullDemo {
    record User(String id, String email) {}

    static boolean matchesId(User user, String requestedId) {
        return user != null
                && requestedId != null
                && user.id() != null
                && Objects.equals(user.id(), requestedId);
    }

    public static void main(String[] args) {
        User missing = new User(null, "unknown@example.test");
        User known = new User("u-7", "real@example.test");

        System.out.println(
                "raw-two-missing="
                + Objects.equals(missing.id(), null));
        System.out.println(
                "matches-two-missing="
                + matchesId(missing, null));
        System.out.println(
                "matches-known="
                + matchesId(known, "u-7"));
        System.out.println(
                "matches-other="
                + matchesId(known, "u-8"));
        System.out.println(
                "matches-null-user="
                + matchesId(null, "u-7"));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all BusinessNullDemo.java
java BusinessNullDemo
```

```text
raw-two-missing=true
matches-two-missing=false
matches-known=true
matches-other=false
matches-null-user=false
```

**Why is an extra condition needed?** `Objects.equals` answers the question **are two references/values equal according to `equals`**. `matchesId` answers the question **do both have valid identifiers and do the identifier values match**. These are two different specifications.

**Real-world example:** do not use `Objects.equals(authenticatedUserId, requestedUserId)` as a standalone access-control check. Authorization also requires session verification, resource permissions, and tenant policies; equality of two IDs is a necessary or secondary condition depending on the system, **not a complete authorization decision**.

## 9. When is Objects.equals not enough?

### 9.1. Case-insensitive comparison

`String.equals` is case-sensitive. Therefore `Objects.equals("Java", "java")` is false. If an application requires case-insensitive matching, **locale, Unicode normalization, and data rules** must be clearly defined; for a simple example:

```java
boolean sameIgnoringCase = first != null
        ? first.equalsIgnoreCase(second)
        : second == null;
```

This is an **illustrative snippet inside a method**. `String.equalsIgnoreCase` has its own specification and is not a complete solution for all internationalized text matching problems; do not substitute locale-less `toLowerCase()` in code handling sensitive identifiers.

### 9.2. Numeric comparison across different types

`Objects.equals(1, 1L)` is false, and `Objects.equals(new BigDecimal("1.0"), new BigDecimal("1.00"))` is false. If "equal in numeric value" is required, choose a **consistent, exact conversion** and appropriate comparator, such as `BigDecimal.compareTo` after verifying type/unit.

Do not default to converting every `Number` to `double` for comparison, as precision can be lost for large integers, decimals, or monetary amounts.

### 9.3. Comparing arrays/byte payloads by content

Use `Arrays.equals` or `Arrays.deepEquals` depending on the structure. Do not assume `Objects.equals` automatically accesses all bytes of an array. When comparing timing-sensitive data (such as certain secret tokens), standard equality may also fail side-channel requirements; use cryptographic APIs/policies specifically designed for that purpose.

### 9.4. Comparing versioned data or business identity

Two entities having the same field values are not necessarily "the same entity". Conversely, two entities with the same ID but different updated data may still be considered the same identity. Define the **domain's equals semantics** rather than using `Objects.equals` as a tool to automatically infer it.

### 9.5. Safe comparison when objects are concurrently modified

`Objects.equals` does not automatically synchronize the state of two objects. If the compared fields are being modified by another thread, an inconsistent snapshot may be observed. Design immutable objects, synchronization, or snapshots as needed; a null-safe equality call **does not solve concurrency**.

## 10. Objects.equals in common conditions

### 10.1. Searching in a Stream

A short example:

```java
boolean found = users.stream()
        .anyMatch(user ->
            Objects.equals(user.getExternalId(), requestedId));
```

This is an **illustrative snippet**, with `users`, `getExternalId()`, and `requestedId` provided by the application. `Objects.equals` here avoids a null dereference when the ID is nullable, **but `user` itself must be non-null** before calling `getExternalId()`. If the list may contain null elements, add `user != null` to the predicate.

If the domain does not accept a missing ID, add constraints `requestedId != null` and `user.getExternalId() != null` (or validate earlier in the pipeline) to avoid treating two missing IDs as a match.

### 10.2. Checking old and new field values

```java
if (!Objects.equals(oldStatus, newStatus)) {
    // Process only when the two statuses are not equal per equals().
}
```

This is an **illustrative snippet**. With two null values, the condition is false: under these comparison semantics, there is no change. Changing from null to an actual value or vice versa yields true.

When `oldStatus`/`newStatus` are mutable objects whose `equals` depends on state, avoid having both variables point to the same mutated object and expecting `Objects.equals` to detect change history. Take a **snapshot of the value before modifying** if auditing changes.

### 10.3. Comparing nullable enums

With two enum variables, `oldState == newState` is already a null-safe reference comparison (each enum constant is a single canonical instance). `Objects.equals(oldState,newState)` also works, though it may be unnecessary. Pick the style that is clear and consistent with coding conventions.

### 10.4. When one side is guaranteed non-null

`"READY".equals(status)` is safe even when `status` is null and is simple. `Objects.equals("READY", status)` is also correct. Favor whichever helps readers immediately grasp the contract; there is no need to replace every direct `equals` call with `Objects.equals` merely to "modernize".

## 11. Common mistakes and how to fix them

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| `nullable.equals(value)` | Can throw NPE | Use `Objects.equals(nullable, value)` if two nulls should be equal |
| `left == right` to check String content | Identity differs from value equality | Use `Objects.equals(left,right)` or `left.equals(right)` when left is non-null |
| `Objects.equals(a,b)` assuming it always "deep compares" | Delegates to `a.equals(b)` | For arrays use appropriate `Arrays.equals`/`deepEquals` |
| `Objects.equals(1,1L)` expecting true | Integer and Long are different types | Normalize numeric types cleanly before comparing |
| `Objects.equals(null,null)` used as proof two IDs are valid | Two missing values still compare equal | Validate non-null per domain requirements |
| Overriding `equals` but forgetting `hashCode` | Breaks hash collection contracts | Override both using the same field set |
| Using mutable fields as hash keys | Hash changes after insertion | Use immutable keys or an appropriate identity strategy |
| Comparing `byte[]` with `Objects.equals` | Array `equals` uses identity | `Arrays.equals(byte[],byte[])` |
| Expecting `String` and `StringBuilder` coercion via `Objects.equals` | No automatic type conversion | Ensure matching representation types before comparing |
| Believing Objects.equals fixes asymmetric equals | It only calls `a.equals(b)` | Fix the `equals` implementation per contract |
| Using Objects.equals as complete authorization | Equality does not check permissions | Separate authentication, authorization, and data conditions |
| Comparing old/new pointing to the same mutable reference | Does not preserve past state | Capture an immutable snapshot before updating |

## 12. Process for choosing a comparison API

When comparing two potentially null values, ask these questions in order:

1. **Are you comparing references or values?** If identity is needed, `==`. If value equality is needed, use `equals`/`Objects.equals` per the data type's contract.
2. **Can it be null?** If so, `Objects.equals` is a good default for **ordinary object references**, provided treating two nulls as equal fits.
3. **Should two nulls be treated as equal in the domain?** If not, add a guard `a != null && b != null` or input validation.
4. **Does the object override equals properly?** Verify symmetry/transitivity, participating fields, and `hashCode`.
5. **Is it an array?** Use `Arrays.equals`/`Arrays.deepEquals` or `Objects.deepEquals` depending on depth.
6. **Are there differing numeric types or differing representations of the same value?** Choose a domain-appropriate comparator/normalization without lossy casting.
7. **Is it used as a Set/Map key?** Verify synchronized hashCode and choose immutable keys.
8. **Are there case-insensitive, locale, schema, or security requirements?** Write explicit rules; `Objects.equals` does not infer these requirements.
9. **Is there concurrency or mutable aliasing?** Ensure snapshots/ownership to compare consistent state.
10. **Add unit tests.** Test null-null, null-value, value-null, value-value, same reference, two distinct objects with equal values, structured data, and type mismatches.

## 13. Practice exercises

**Exercise 1 — Null table.** Run `NullSafeEqualsDemo`, predict the results of `Objects.equals(null,null)`, `Objects.equals(null,"x")`, `Objects.equals("x",null)`, and two `new String("x")` instances. Explain why `==` is not equivalent to `Objects.equals`.

**Exercise 2 — Custom value object.** Run `UserKeyEqualityDemo`. Remove the `hashCode` override and observe why `HashSet` no longer has a consistent contract. Write tests for reflexivity, symmetry, transitivity, null, and hash consistency.

**Exercise 3 — Nullable fields.** Change `UserKey`'s `externalId` to required and use `Objects.requireNonNull` in the constructor. Compare with the design that accepts null. Which option is right depends on the domain contract?

**Exercise 4 — Array equality.** Run `ArraysAndCollectionsDemo`. Create two `byte[]` with equal contents and compare with `Objects.equals`, `Arrays.equals`, and `Objects.deepEquals`. Explain why a list containing two different array instances does not automatically get deep equality.

**Exercise 5 — Records.** Run `RecordAndMoneyDemo`, replace `Bytes` with a record holding `List<Byte>`, and observe equality. State differences in aliasing, performance, and mutability compared to `byte[]`.

**Exercise 6 — BigDecimal.** Run `RecordAndMoneyDemo` and explain why `Objects.equals` returns false for `1.0` and `1.00`, while `compareTo==0` is true. Write a monetary amount normalization policy before storing or comparing.

**Exercise 7 — Business rules.** Run `BusinessNullDemo`. Modify `matchesId` to reject empty/blank strings if valid IDs are required; test null user, null requested ID, both IDs null, matching ID, and wrong ID.

**Exercise 8 — Code review.** A PR replaces every `a.equals(b)` with `Objects.equals(a,b)`. Inspect where the receiver can actually be nullable, where array content equality is needed, where non-null IDs are required, and where enums/constants allow a simpler form.

## 14. Conclusion

- **`Objects.equals(a,b)` is null-safe equality for object references**, with two nulls equal and one null unequal to a non-null when `equals` obeys its contract.
- When both objects are non-null and have different references, it relies on **`a.equals(b)`**; it cannot fix a broken `equals` implementation.
- **`==` checks reference identity**, whereas `Objects.equals` delegates to value equality if the class overrides `equals` properly.
- **`equals` and `hashCode` must be consistent** if objects are used in hash-based collections; prefer immutable value objects or appropriate records.
- **Arrays are not compared by content with `Objects.equals`**. Use `Arrays.equals` or appropriate deep equality for multi-level structures.
- **Two null values are equal at the API level but not necessarily valid in business logic**. Non-null constraints, permissions, and validation must be expressed separately.
- **`BigDecimal` and cross-type numbers have distinct semantics**; numeric values are not automatically normalized inside `Objects.equals`.
- Java 17+ still uses `Objects.equals` (a Java 7 API) directly, combining it with records (Java 16+) and pattern matching for `instanceof` to write modern value objects.

## Official documentation

- [Objects — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Objects.html): `equals`, `deepEquals`, `hash`, and `hashCode`.
- [Object.equals — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Object.html#equals(java.lang.Object)): equality contract.
- [Arrays — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html): `equals` and `deepEquals` for arrays.
- [BigDecimal — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html): `equals` and `compareTo`.
- [JLS `8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10): auto-generated equality for record components.