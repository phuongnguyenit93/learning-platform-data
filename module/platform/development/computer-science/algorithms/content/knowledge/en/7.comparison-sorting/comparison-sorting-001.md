# Sort Keys, Comparators, and Consistent Ordering Requirements

## 1. Sorting Depends on a Specified Ordering Relation

In comparison sorting algorithms, we do not merely say "ascending" or "descending"; we must specify the **sort key** and the rule for comparing every pair of elements. For records with multiple attributes, the same list can be sorted by score, name, creation timestamp, or a combination of criteria.

For example, consider a problem that ranks students by three criteria:
1. Score **descending**.
2. If scores are equal, name **ascending**, ignoring case differences; null names appear last within the same score group.
3. If both score and name are tied, student ID **ascending**.

This is **lexicographical order over a composite key**: compare score first, compare name only when scores are equal, and compare ID only when names are also tied. You must not reverse the direction of all fields just because one field needs to be descending.

Two components must be distinguished: the **sorting algorithm** (quicksort, mergesort, etc.) determines how comparisons and data movements are organized; the **comparator** determines whether a comes before b, after b, or is tied with b according to the problem requirements. The comparator must be consistent for the result to be reliable.

## 2. Sort Keys and Composite Keys

A **sort key** is a value extracted from an element used to determine its order. For example, the key of an integer is its numeric value; the key of an order might be its total amount; the key of an event might be its timestamp.

A composite key contains multiple fields in priority order. For a student x, the idea can be described as a tuple:

\[
K(x)=(-score(x),\ normalizedName(x),\ id(x)).
\]

The negative sign in the expression only describes **mathematically** how to turn descending scores into ascending order. When programming with finite integers, negating or subtracting two numbers can overflow; use Java's safe comparison methods and reverse the comparator instead of negating values manually.

Lexicographical comparison means: at the first field where two elements differ, use the comparison result of that field; if all fields are equal, the two elements have the same rank under the chosen key. This rule turns business requirements into testable conditions.

A key does not necessarily include every attribute. Two students with different IDs may be considered tied if the comparator only examines score. This is useful in stable sorting, but has consequences when used with TreeSet or TreeMap.

## 3. Return Meaning of Comparator in Java

The `java.util.Comparator<T>` interface defines the method:

~~~java
int compare(T a, T b);
~~~

| Result | Meaning |
|---|---|
| compare(a,b) less than 0 | a comes **before** b |
| compare(a,b) equal to 0 | a and b are **tied** under the defined relation |
| compare(a,b) greater than 0 | a comes **after** b |

The result only needs the **correct sign**; it is not required to be −1, 0, or 1.

### 3.1. Antisymmetry (Sign Symmetry)

Let sgn(x) be the sign of x: −1, 0, or 1. A comparator must satisfy:

\[
sgn(compare(a,b))=-sgn(compare(b,a)).
\]

If a comes before b, then reversing the arguments must place b after a. This also implies compare(a,a)=0.

### 3.2. Transitivity

If a comes after b, and b comes after c, then a must come after c:

\[
compare(a,b)>0\ \land\ compare(b,c)>0
\Rightarrow compare(a,c)>0.
\]

The same holds for the less-than-0 relation. A comparator must never produce a cycle such as A before B, B before C, and C before A. A cyclic game rule like rock–paper–scissors is not a valid ordering relation for sorting.

### 3.3. Consistency of Tie Groups

If a comparator considers a and b tied, they must have the exact same ordering relation with **every c**:

\[
compare(a,b)=0
\Rightarrow
sgn(compare(a,c))=sgn(compare(b,c)).
\]

For instance, it cannot declare a tied with b while declaring a before c and b after c. Together with sign symmetry and transitivity, this condition turns tie groups into consistently ordered equivalence classes.

A valid comparator defines a total order on the **equivalence classes** of elements that compare equal to 0. If all records need to be distinguished, a unique secondary key can be added; if grouping by score is intentional, distinct objects may compare as 0 while remaining different objects.

### 3.4. "Consistent with equals" Is an Additional Requirement

The Comparator contract does not require compare(a,b)==0 to be equivalent to a.equals(b). For example, two students with different IDs both having score 90: a comparator checking only score returns 0, whereas the record's equals method may return false.

When sorting a List, this may be intended because the two elements share the same rank. However, TreeSet/TreeMap use **comparison equal to 0** to detect duplicate elements or keys; they may merge two objects that equals considers distinct. Therefore, before using a comparator in an ordered set/map, you must clearly decide how elements/keys are identified.

**Distinction:** a comparator can be **order-consistent** yet **inconsistent with equals**. These are two different concepts.

## 4. Comparable vs. Comparator: Choosing the Right Tool

**Comparable<T>**: a class provides a natural order via compareTo. Integer, Long, and String have natural orders. Suitable when the type itself has a single clear default ordering.

**Comparator<T>**: an object describing an independent comparison strategy. The same Student class can have comparators by score, by name, by ID, or by a composite key. Used when calling List.sort, Collections.sort, Arrays.sort for objects, or when creating a TreeSet/TreeMap.

Java 17 provides helper methods:

| API | Effect |
|---|---|
| Comparator.comparing(Student::name) | Compare by a reference key with a natural order |
| Comparator.comparingInt(Student::score) | Compare an int key without boxing |
| thenComparing(...) | Use a secondary criterion when the preceding one is tied |
| reversed() | Reverse the direction of the current entire comparator |
| Comparator.nullsFirst(...) / nullsLast(...) | Specify the placement of null values |
| Comparator.naturalOrder() / reverseOrder() | Use natural order or reverse natural order |
| String.CASE_INSENSITIVE_ORDER | Compare strings case-insensitively using built-in rules |

To sort score **descending** but name **ascending**, reverse only the score comparator before chaining the name comparator:

~~~java
Comparator<Student> ranking =
        Comparator.comparingInt(Student::score).reversed()
                .thenComparing(Student::name,
                        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER))
                .thenComparingInt(Student::id);
~~~

If `reversed()` is called at the **end of the whole chain**, score, name, and id are all reversed. In particular, `nullsLast` on the name criterion can also be inverted to `nullsFirst`. Placing `reversed()` in the right spot is part of implementing the contract.

`Comparator.nullsLast` in the example above handles a **null name field**; it does not mean the list is allowed to contain null `Student` elements. If the `Student` element itself can be null, you must wrap the **whole-element** comparator with `Comparator.nullsLast` or `nullsFirst` as appropriate.

## 5. Standalone Runnable Java 17+ Example

Save as **SortingComparatorDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

public final class SortingComparatorDemo {
    private SortingComparatorDemo() {
    }

    record Student(int id, String name, int score) {
    }

    private static List<Integer> ids(List<Student> students) {
        return students.stream().map(Student::id).toList();
    }

    public static void main(String[] args) {
        List<Student> source = List.of(
                new Student(31, "Lan", 90),
                new Student(12, "An", 95),
                new Student(23, null, 90),
                new Student(17, "Binh", 95),
                new Student(18, "an", 95),
                new Student(44, "Minh", 90)
        );

        // Score descending, name ascending case-insensitively,
        // null names last; finally ID ascending.
        Comparator<Student> byRanking =
                Comparator.comparingInt(Student::score).reversed()
                        .thenComparing(Student::name,
                                Comparator.nullsLast(
                                        String.CASE_INSENSITIVE_ORDER))
                        .thenComparingInt(Student::id);

        List<Student> ranking = new ArrayList<>(source);
        ranking.sort(byRanking);
        System.out.println("Ranking ids: " + ids(ranking));

        // Java List.sort is stable: equal scores preserve input order.
        List<Student> stable = new ArrayList<>(source);
        stable.sort(Comparator.comparingInt(Student::score).reversed());
        System.out.println("Stable score-only ids: " + ids(stable));

        // TreeSet uses compare==0 to detect elements with the same key.
        Set<Student> byScore =
                new TreeSet<>(Comparator.comparingInt(Student::score));
        byScore.add(new Student(1, "A", 90));
        byScore.add(new Student(2, "B", 90));
        System.out.println("TreeSet by score size: " + byScore.size());

        // Subtracting two ints can overflow and flip the sign.
        System.out.println("Safe integer compare: "
                + Integer.compare(Integer.MAX_VALUE, -1));
        System.out.println("Unsafe subtraction: "
                + (Integer.MAX_VALUE - (-1)));
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac SortingComparatorDemo.java
java SortingComparatorDemo
~~~

Exact stdout:

~~~text
Ranking ids: [12, 18, 17, 31, 44, 23]
Stable score-only ids: [12, 17, 18, 31, 23, 44]
TreeSet by score size: 1
Safe integer compare: 1
Unsafe subtraction: -2147483648
~~~

**Output explanation:**
- The 95 group precedes the 90 group. Within the 95 group, An and an tie under CASE_INSENSITIVE_ORDER, so id 12 precedes id 18; Binh follows. Within the 90 group, Lan comes first, then Minh, then the null name.
- When comparing only by score, stable sort preserves the original order of equal-score elements: the 95 group remains 12,17,18 and the 90 group remains 31,23,44.
- TreeSet comparing only by score treats two students both with score 90 as having the same key, so size is 1; the two objects still have different id and name values.
- Integer.MAX_VALUE − (−1) overflows the 32-bit int range, producing a negative value. Integer.compare returns the correct sign. For long values, use Long.compare instead of subtraction.

The code uses `List.of` containing **non-null Student objects**; the `name` field inside an object is allowed to be null. `List.of` produces a structurally unmodifiable list, so a new `ArrayList` must be created before calling `sort`.

## 6. Stable Sort: Handling Order Among Equal-Key Elements

A sort is called **stable** if elements that the comparator compares as 0 **preserve their relative order** from the input.

For example, given input A(80), B(90), C(80), a stable ascending sort by score produces [A,C,B]: A and C have the same score, and A still precedes C. An unstable sort may place C before A.

When is stable sort needed?
- If the specification requires elements with the same key to preserve data arrival order, a stable sort is needed and the comparator must examine only the requested keys.
- If the output order must be **independent of input order**, a unique secondary key such as id can produce a deterministic order. However, adding id can **violate** a requirement to keep original arrival order if id is not in that same order.
- If sorting in two passes with a stable sort, sort by the **secondary criterion first, primary criterion second**. When sorting by the primary criterion, the secondary order within equal groups is preserved.

In Java, `List.sort` and `Arrays.sort` for **object arrays** are specified as stable. Do not assume an arbitrary sorting algorithm is also stable; check the contract and implementation. For primitive arrays, equal values carry no distinct record identity to observe stability in the usual way.

**Stable does not mean deterministic across all input permutations.** It preserves the tie order of **the specific input being sorted**. If the input permutation changes, the order of equal-key elements in the output can change as well.

## 7. Common Comparison Pitfalls

### 7.1. Using int Subtraction or Negation

~~~java
// Wrong for some int pairs due to overflow:
Comparator<Integer> broken = (a, b) -> a - b;

// Correct:
Comparator<Integer> safe = Integer::compare;
~~~

The case a=MAX_VALUE, b=−1 demonstrated subtraction overflowing and flipping the sign. Long comparisons should likewise use `Long.compare`.

### 7.2. Non-Transitive Comparator

If A precedes B, B precedes C, and C precedes A, the relation has a cycle and cannot be arranged into a consistent order. Some Java sort implementations may detect the contract violation and throw `IllegalArgumentException`; in other cases it may yield unpredictable results. A single sort completing without error **does not prove** the comparator is valid for all inputs.

### 7.3. Keys Mutating During Sorting

If a comparator reads a price, timestamp, or state that another thread continuously mutates, the same pair may receive different comparison results within a single run. For volatile data, freeze a data version or precompute keys on a stable snapshot before sorting.

### 7.4. Applying reversed to the Wrong Scope

~~~java
// Reverses both score and name: wrong if only score should be descending.
Comparator<Student> wrong =
        Comparator.comparingInt(Student::score)
                .thenComparing(Student::name,
                        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER))
                .reversed();

// Reverses only the score criterion:
Comparator<Student> correct =
        Comparator.comparingInt(Student::score).reversed()
                .thenComparing(Student::name,
                        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER));
~~~

### 7.5. Confusing compare==0 with equals

By default, a `Student` record checks all fields in `equals`, whereas a comparator checking only `score` can return 0 even when two `Student` instances have different `id` values. This may be right for **grouping**, yet produce unexpected behavior in `TreeSet`/`TreeMap` if you intend to store two distinct keys.

### 7.6. Overlooking null and Special Values

`Comparator.comparing(Student::name)` does not automatically handle null. Explicitly specify whether null comes first, comes last, or is invalid input. When using float/double, decide how to handle NaN, +0.0, −0.0, and infinities; `Double.compare`/`Float.compare` have a well-defined contract in Java, whereas ad-hoc comparisons like "if a>b return 1 else return −1" fail immediately on a=b or NaN.

## 8. Vietnamese Strings, Locale, and Key Extraction Cost

`String.compareTo` compares strings by UTF-16 code unit order, not Vietnamese dictionary order with locale-aware diacritics. `String.CASE_INSENSITIVE_ORDER` only addresses built-in case-insensitive comparison; it is **not equivalent** to sorting Vietnamese names according to linguistic standards.

When linguistic collation is needed, you can use `java.text.Collator` with a configured `Locale` and comparison strength, then test accented strings, casing, and special cases against the product contract. Both the `Locale` and the `Collator` strength are part of the sort policy and should be pinned so output remains consistent across environments.

`Comparator.comparing` may invoke the key extractor function many times across n log n comparisons. If each extraction has to parse a large document, read from disk, or make a network call, total time can surge and keys may vary. For expensive keys on static data, **precompute keys**, store each key alongside its object in an intermediate structure, sort by the precomputed key, and map back to the records.

A comparator should be a **pure** comparison: it must not mutate data, depend on call order, or have significant side effects. These properties make it easier to reason about and test.

## 9. Complexity When Using a Comparator

For n elements with distinct keys, comparison-based sorting algorithms have a lower bound of Ω(n log n) comparisons in the worst case under the decision-tree model. A comparison sort with an O(n log n) guarantee, such as mergesort, achieves a tight Θ(n log n) bound on comparison count in the general model; other implementations can have O(n²) worst-case time.

If each `compare` call takes O(1), sort time is proportional to the number of comparisons plus data movement cost. For string keys up to length L characters, each lexicographical comparison can take O(L) in the worst case. With m composite criteria, a single pair may need up to m criteria evaluated; comparator cost should not be ignored.

**Comparison count and correctness are separate concerns.** Even a fast algorithm can produce invalid output if the comparator violates transitivity or equality rules.

## 10. Testing the Comparator Contract and Results

A test suite should cover normal values, boundary values, equal-key elements, and multiple input orderings:

| Data | What to Check |
|---|---|
| Different scores | Higher score comes first |
| Equal scores, different names | Name ordering is applied accurately |
| Same letters, different casing | Falls back to secondary criterion id when names tie |
| Null and non-null names | Follows nullsLast rule within the same score group |
| Same score and name, different id | Ascending ID if it is the final tie-breaker |
| Integer.MIN_VALUE and MAX_VALUE | No misordering from subtraction overflow |
| Two distinct objects with same score | Stable sort preserves order if comparator only checks score |
| Two objects with same score in TreeSet | Awareness that one element may be treated as a duplicate key |

Check properties on small sample sets across many pairs or triples of elements:
1. For all a,b, the sign of compare(a,b) is the opposite of compare(b,a); compare(a,a)==0.
2. If compare(a,b)>0 and compare(b,c)>0, then compare(a,c)>0 must hold.
3. If compare(a,b)==0, the sign of compare(a,c) must equal the sign of compare(b,c) for all c.
4. After sorting, consecutive pairs in the result must satisfy compare(result[i],result[i+1])<=0. This is necessary but **not sufficient** to prove the comparator is valid for all inputs.

For real systems, also test varying input orders, null values, Unicode strings, many records sharing keys, and large datasets. If output must be reproducible regardless of source order, verify that the secondary keys distinguish every element required by the business logic.

## 11. Self-Check

**Question 1.** Two students have different IDs but the same score. Is a comparator that checks only score and returns 0 wrong?  
**Answer:** Not automatically wrong; that is a valid score tie group. However, a TreeSet with this comparator may keep only one of the two. To distinguish students, add the secondary key required by the specification.

**Question 2.** The requirement asks for score descending, name ascending. Why is calling reversed() after thenComparing(name) prone to error?  
**Answer:** It reverses **both** score and name. Reverse the score comparator first, then chain the ascending name comparator.

**Question 3.** Why shouldn't you use a−b to compare two ints?  
**Answer:** It can overflow the integer range and return a sign opposite to the true ordering relation. Use Integer.compare.

**Question 4.** Does stable sort guarantee an absolute order for elements with the same key?  
**Answer:** No. Stable only preserves the **relative order from the input**. To make the order independent of input, add an appropriate secondary key if the contract allows it.

**Question 5.** If compare(a,b)=0, compare(a,c)<0, yet compare(b,c)>0, what is wrong?  
**Answer:** Consistency of tie groups is violated. You must fix the comparator before sorting.

**Remember:** Clearly define **primary/secondary keys, ascending/descending direction, null policy, equal-key grouping, stability, and relationship to equals**. A correct comparator is the foundation for a sorting algorithm to produce accurate, reproducible, and verifiable results.