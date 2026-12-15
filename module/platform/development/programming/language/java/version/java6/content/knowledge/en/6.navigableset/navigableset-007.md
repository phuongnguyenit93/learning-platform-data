# Comparator, equals, and Ordering Consistency in NavigableSet

## 1. An Ordered Set Must Answer Two Questions

When using `NavigableSet<E>`, we typically care which element comes first, which comes later, and what the neighbors of a target are. Yet the structure must also decide **whether two elements are considered the same element**.

With `TreeSet`, both locating positions and detecting duplicate elements rely on comparison:

- No comparator passed: uses natural ordering defined by `Comparable.compareTo`.
- `Comparator` passed: uses that comparator.
- Two elements comparing to 0 are treated by `TreeSet` as the same slot, even if `equals` might return `false`.

Therefore, a comparator in an ordered set is not just for "display sorting". It participates directly in `add`, `contains`, `remove`, navigation queries, and range-view boundaries.

This lesson uses current APIs and Java 17+ examples. `TreeSet` serves as the concrete implementation for observing `NavigableSet` behavior.

## 2. Distinguishing Three Concepts

| Concept | Question answered | Mechanism |
| --- | --- | --- |
| Order | Does a come before or after b? | Sign of `compare(a, b)` |
| Equivalence by order | Do a and b share the same comparison position? | `compare(a, b) == 0` |
| Equality by object | Are a and b equal under the object model? | `a.equals(b)` |

### 2.1. Only the sign of compare carries meaning

A comparator returns:

```text
negative -> a comes before b
0        -> a and b are order-equivalent
positive -> a comes after b
```

It is not required to return only -1, 0, or 1. Do not write code like `compare(a, b) == 1` to test "greater than"; you must use `> 0`.

Nor is the return value a distance. For instance, a string comparator returning a negative number does not supply a metric for "how close string a is to string b".

### 2.2. Ordering consistent with equals

For all valid a, b in the data domain, consistency requires:

```text
(compare(a, b) == 0) has the same boolean result as a.equals(b)
```

Both directions must hold:

1. If `a.equals(b)` is `true`, the comparator must return 0.
2. If the comparator returns 0, `a.equals(b)` must be `true`.

If only one direction holds, it is still inconsistent. This is the definition in the [Comparator API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html).

A comparator can obey comparison rules while being inconsistent with `equals`. That case differs entirely from a comparator that violates transitivity or changes results across calls. Distinguish:

- **Valid order that is inconsistent with equals:** set behavior under the comparator remains deterministic, but it does not fully adhere to the general `Set` contract.
- **Comparison failing to establish a valid order:** search/sort assumptions are no longer reliable.

## 3. Why Can TreeSet Ignore an Object That Differs by equals?

Consider the record:

```java
// Illustrative definition.
record Student(int id, String name) { }
```

This `record` uses both id and name in `equals` by default. Thus:

```text
Student(7, "An").equals(Student(7, "Binh")) -> false
```

If the comparator inspects only id:

```java
// Illustrative snippet, requires importing java.util.Comparator.
Comparator<Student> byId = Comparator.comparingInt(Student::id);
```

The two objects above compare equal because both have id 7.

Suppose the set already contains An and we perform operations with Binh:

| Operation | Result | Reason |
| --- | --- | --- |
| `add(binh)` | `false` | An element comparing equal is already present |
| `contains(binh)` | `true` | Found a slot with comparator equal to 0 |
| `floor(binh)` | Returns the stored An object | An is the candidate comparing equal to target |
| `ceiling(binh)` | Returns the stored An object | Also accepts equality by comparator |
| `remove(binh)` | Removes An from the set | Lookup for removal uses the same comparison relation |

`add` returning `false` does not mean the old object was updated to the new object. If you want to keep "one latest record per id", design an update operation or use an id-keyed map structure; do not rely on `TreeSet.add` to overwrite data.

Comparator-based equality also affects `lower` and `higher`: those two methods skip elements comparing equal to the target and search on the respective strict side.

TreeSet explicitly documents this behavior in the [TreeSet API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html). It does not use `hashCode` to determine position or duplicate elements.

## 4. Fixing the Design Based on Data Semantics

### 4.1. If both fields define a Student's value

If two records with different names are considered two distinct values, the comparator must distinguish them:

```java
// Illustrative snippet with Student having non-null name.
Comparator<Student> byAllFields =
        Comparator.comparingInt(Student::id)
                .thenComparing(Student::name);
```

The comparator compares id first; only when ids match does it compare names. For a record with exactly those two fields and non-null names, the comparator returns 0 precisely when both fields match, aligning with `equals`.

`thenComparing` is a secondary tie-breaker, not a default trick to tack onto every comparator. If the model defines object identity solely by id, also comparing name could give two `equals`-equal objects two separate positions.

Finalize what "the same element" means before writing both `equals` and the comparator.

### 4.2. If id is the unique identity

If name is merely mutable metadata of the same student, options include:

- An object model whose `equals`/`hashCode` are based on id and whose comparator is also based on id.
- Or storing id keys in an ordered set while keeping profile records in a mapping structure.
- Or using a `NavigableMap<Integer, Student>` if each id maps to a profile and navigation by id is needed.

Do not alter `equals` just to make an existing comparator "consistent" if doing so breaks object semantics across the application.

When implementing `equals` yourself, preserve the `hashCode` contract: equal objects have equal hash codes. `TreeSet` does not use hash codes to locate elements, yet the same object may still enter a `HashSet`, `HashMap`, or act as a key elsewhere.

### 4.3. If you only want to present sorted by one criterion

Suppose you want to display a student list sorted by name while identity remains id. Two students with the same name must still coexist.

A `List` sorted by name may fit better than a `TreeSet` comparing only names. Sorting a list does not collapse elements sharing a sort key into a single element; an ordered set does.

If you genuinely need `NavigableSet`, define a complete ordering and equality relationship consistent with the stored value type, rather than accidentally treating a display criterion as identity.

## 5. BigDecimal: The Standard Example of Two Views of "Equal"

Two values:

```java
// Illustrative snippet, requires importing java.math.BigDecimal.
BigDecimal first = new BigDecimal("4.0");
BigDecimal second = new BigDecimal("4.00");
```

Yield:

```text
first.compareTo(second) -> 0
first.equals(second)    -> false
```

`BigDecimal`'s ordering looks at numeric value, whereas `equals` also distinguishes representation via scale. Hence `BigDecimal`'s natural order is inconsistent with `equals`; this is current behavior documented in the [BigDecimal API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html).

Consequence: a hash set can contain both 4.0 and 4.00, while a `TreeSet` using natural order treats them as the same slot.

A less intuitive consequence appears when comparing two single-element sets:

```text
tree contains 4.0
hash contains 4.00

tree.equals(hash) -> true
hash.equals(tree) -> false
```

In this example, each side checks membership in its own way. Equality between sets loses symmetry — a telltale sign that the two structures do not follow the same notion of equal elements.

This does not mean `BigDecimal` or `HashSet` is broken. It shows that using an ordering inconsistent with `equals` inside a `Set` has consequences beyond print order.

Handling depends on the domain: should scale be distinguished, should a canonical representation be applied consistently at input/output boundaries, or should a business value type with clear equality be used? You cannot fix all scenarios by arbitrarily calling a normalization method in one place.

## 6. Rules for a Valid Comparator

Even after agreeing on equality, the comparison itself must satisfy stable properties.

### 6.1. Sign flips when swapping arguments

If a precedes b, then b must follow a. In terms of result sign:

```text
sign(compare(a, b)) = -sign(compare(b, a))
```

Against itself, `compare(a, a)` must equal 0.

Do not write a comparator that always returns -1 whenever two objects are not the same reference: it would conclude both that a precedes b and that b precedes a.

### 6.2. Transitivity

If a follows b and b follows c, then a must follow c. A circular rule like "A before B, B before C, C before A" cannot establish an order for a search tree.

A comparator must not depend on random outcomes, changing wall-clock time, or invocation counters.

### 6.3. Two elements comparing equal must have the same relation to any third element

If `compare(a, b) == 0`, then when compared against c, a and b must yield the same result sign. You cannot claim a and b occupy the same position while also saying a precedes c and b follows c.

This rule differs from consistency with `equals`: it speaks only to internal self-consistency of the comparison.

### 6.4. Avoiding overflow and ambiguous comparisons

Do not use:

```java
// Buggy pattern when data can lie near int boundaries.
Comparator<Integer> broken = (a, b) -> a - b;
```

`Integer.MAX_VALUE - (-1)` overflows to `Integer.MIN_VALUE`, causing the large number to be placed before -1.

Use:

```java
// Correct pattern for comparing int values.
Comparator<Integer> safe = Integer::compare;
```

With multiple keys, use `comparingInt`, `comparingLong`, `comparing`, and `thenComparing` to express ordering clearly. Do not cast a `long` difference to `int` as a comparison result.

For floating-point numbers, define handling for special values and avoid arbitrary "equal if difference is under epsilon" comparators. Nearness is not necessarily transitive: a is near b, b is near c, yet a is not near c. An approximate tolerance rule for checking error does not automatically make a valid `TreeSet` ordering.

### 6.5. Data and comparator must not change meaning while elements are in the set

If the sort key is a mutable field and is modified after insertion, the tree does not automatically relocate the element to its new spot. `contains`, `remove`, `floor`, or `higher` may no longer find it as expected.

Prefer immutable keys. If updates are unavoidable, remove under the old key before mutating, then re-insert under the new key in a controlled operation.

Likewise, do not let a comparator read external configuration and then change that configuration while the set holds data. Ordering must stay stable for as long as the structure depends on it.

## 7. Complete Program

Save as **ComparatorConsistencyDemo.java**. The first part deliberately creates an inconsistent comparator to observe its consequences; the next part uses a comparator matching the record. Do not treat the misconfiguration in the first part as an application design pattern.

```java
import java.math.BigDecimal;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.NavigableSet;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public class ComparatorConsistencyDemo {
    record Student(int id, String name) {
        Student {
            Objects.requireNonNull(name);
        }
    }

    public static void main(String[] args) {
        Student an = new Student(7, "An");
        Student binh = new Student(7, "Binh");
        Comparator<Student> byId =
                Comparator.comparingInt(Student::id);
        System.out.println("Student equals: " + an.equals(binh));
        System.out.println("By id compare: " + byId.compare(an, binh));

        NavigableSet<Student> collapsed = new TreeSet<>(byId);
        System.out.println("Add An: " + collapsed.add(an));
        System.out.println("Add Binh: " + collapsed.add(binh));
        System.out.println("Contains Binh: " + collapsed.contains(binh));
        System.out.println("Floor Binh: " + collapsed.floor(binh));
        System.out.println("Ceiling Binh: " + collapsed.ceiling(binh));
        System.out.println("Remove Binh: " + collapsed.remove(binh));
        System.out.println("Size after remove: " + collapsed.size());

        Comparator<Student> byAllFields =
                Comparator.comparingInt(Student::id)
                        .thenComparing(Student::name);
        NavigableSet<Student> consistent = new TreeSet<>(byAllFields);
        consistent.addAll(List.of(an, binh));
        System.out.println("Consistent set: " + consistent);
        System.out.println("Distinct students: " + consistent.size());
        System.out.println("Floor Binh after fix: " + consistent.floor(binh));

        BigDecimal first = new BigDecimal("4.0");
        BigDecimal second = new BigDecimal("4.00");
        System.out.println("Decimal equals: " + first.equals(second));
        System.out.println("Decimal compareTo: " + first.compareTo(second));
        Set<BigDecimal> hash = new HashSet<>(List.of(second));
        NavigableSet<BigDecimal> tree = new TreeSet<>(List.of(first));
        System.out.println("Tree equals hash: " + tree.equals(hash));
        System.out.println("Hash equals tree: " + hash.equals(tree));

        int large = Integer.MAX_VALUE;
        int negative = -1;
        System.out.println("Subtract comparator: " + (large - negative));
        System.out.println("Safe comparator: " +
                Integer.compare(large, negative));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 ComparatorConsistencyDemo.java
java ComparatorConsistencyDemo
```

Standard output:

```text
Student equals: false
By id compare: 0
Add An: true
Add Binh: false
Contains Binh: true
Floor Binh: Student[id=7, name=An]
Ceiling Binh: Student[id=7, name=An]
Remove Binh: true
Size after remove: 0
Consistent set: [Student[id=7, name=An], Student[id=7, name=Binh]]
Distinct students: 2
Floor Binh after fix: Student[id=7, name=Binh]
Decimal equals: false
Decimal compareTo: 0
Tree equals hash: true
Hash equals tree: false
Subtract comparator: -2147483648
Safe comparator: 1
```

The `Contains Binh` and `Remove Binh` lines are crucial evidence: the comparator's impact does not stop at rejecting a single `add`. The `Floor Binh after fix` line proves that changing the equivalence relation also changes navigation results.

## 8. Verifying a Comparator Before Placing It in a Set

With a small sample set representing the data domain, check these groups:

1. **Truly equal:** two objects with different references that are `equals` must compare to 0.
2. **Primary key match only:** same id or score but different remaining keys; result must match the equality definition.
3. **Argument swap:** sign must flip.
4. **Triples:** verify transitivity and relation to a third element when two elements compare equal.
5. **Data boundaries:** min/max numbers, empty strings, duplicate data, long keys.
6. **Stability:** identical data yields identical results across calls when no valid updates occur.
7. **Set integration:** verify `add`, `contains`, `remove`, `floor`, and `ceiling` using query objects with distinct references.

Do not check only a single printed list in order. A few nicely printed lines do not prove equality or triple properties are all correct.

The null policy must also be explicit. A comparator can be designed for null, but that does not mean every operation or implementation shares the same policy. In the example, `Student.name` is required to be non-null, so the comparator never has to guess how to order null names. If null is genuinely allowed, consistently define both how it compares and how that affects navigation results that may use null to signal absence.

## 9. Common Mistakes

| Mistake | Consequence |
| --- | --- |
| Using a display-only comparator to build a set | Distinct objects sharing a key get collapsed |
| Assuming TreeSet checks equals after compare returns 0 | Misunderstanding `add`, `contains`, `remove` |
| Adding `thenComparing` without considering identity | May retain two elements that are equals |
| Testing only the direction "equals implies compare == 0" | Misses cases that differ by equals yet get collapsed |
| Using subtraction as a comparator | Integer overflow and corrupted order |
| Mutating a sort field after insertion | Tree structure is not reorganized |
| Using a non-transitive comparator | Breaks the basis for tree search |
| Assuming all Comparable types are consistent with equals | Overlooks cases like BigDecimal |
| Comparing two sets with different equality relations | Can violate `equals` symmetry |

## 10. Practice

1. With `record Student(id, name)`, add two objects with the same id and different names to a set using an id-based comparator. Predict `add`, `contains`, `floor`, and `remove` before running.
2. Switch the comparator to id then name. The set must keep both elements, and querying with an object sharing both fields must locate the right value.
3. Suppose a new requirement defines student identity solely by id. Explain why the id-then-name comparator is no longer the right solution, and pick a new data model.
4. Test two BigDecimals `"2.0"` and `"2.00"`. Explain why a hash set can have size 2 while a natural-order tree set has size 1.
5. Test an integer comparator with `Integer.MIN_VALUE`, 0, and `Integer.MAX_VALUE`. The `Integer.compare` version must preserve the proper sign when swapping the two arguments.
6. Write tests on Student triples to confirm transitivity and consistency with equals. Do not test only objects with different ids; include cases with matching id and different names.

When designing a `NavigableSet`, clearly define the "same element" relation first, then make sure comparison order expresses that exact relation. Neighbor lookups and uniqueness are reliable only when both rest on a single consistent model.
