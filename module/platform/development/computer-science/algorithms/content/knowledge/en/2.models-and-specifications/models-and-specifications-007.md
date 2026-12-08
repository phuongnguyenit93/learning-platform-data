# Specifying Order, Uniqueness, and Tie-Breaking

## Learning Objectives

After this lesson, you can: (1) write specifications for sorting or selecting results with clear ordering; (2) distinguish **order**, **equality under a comparison key**, and **record equality**; (3) determine whether a result is unique or multiple valid answers exist; (4) specify tie-breaking policies such as selecting the first, last, all, stable sorting, or using a secondary key; and (5) implement and test this contract in Java 17+.

## 1. Why Must a Specification State Both Order and Ties Clearly?

The prompt "sort candidates by descending score" lacks information when two candidates share the same score. Consider a sequence of records in input order:

| Input Position (0-based) | Candidate ID | Score |
| ---: | :--- | ---: |
| 0 | C | 90 |
| 1 | B | 95 |
| 2 | A | 95 |
| 3 | D | 85 |

Both `[B, A, C, D]` and `[A, B, C, D]` satisfy **descending score**. Yet they differ in the order of the two tied records. If the user expects "preserve application submission order," only the first sequence is right; if the requirement is "on ties, ascending ID," only the second sequence is right.

Similarly, "pick the candidate with the highest score" defines the **maximum score as 95**, but does not define the **selected record**: B or A. One algorithm arbitrarily picking B and another picking A could both satisfy a loose specification. The tighter the specification, the clearer the proof, testing, and reproducibility.

**Distinguish clearly:**

- **Problem:** defines the valid input set and output postcondition.
- **Order relation:** decides which of two elements comes before/after, based on which key and direction.
- **Comparison equality:** when two elements are considered tied under the criterion being evaluated.
- **Uniqueness:** whether the postcondition determines a single output (under the chosen notion of "same") or accepts multiple outputs.
- **Tie-break rule:** when multiple choices are equally good, which one to pick and based on what information.

A tie-breaking policy cannot be inferred solely from keywords like "largest," "smallest," "ranking," or "sort."

## 2. Specifying Order: Domain, Keys, Direction, and Scope

To describe an order, answer the following questions:

1. **What objects are compared?** Integers, strings, records, timestamps, path segments, or states?
2. **What are the comparison keys?** Score, priority, timestamp, length, or a tuple of multiple fields?
3. **What is the sort direction?** Ascending or descending, and the direction of each key in a multi-key order?
4. **What happens when primary keys are equal?** Allow ties, preserve input order, use a secondary key, or return all?
5. **How are boundary data handled?** `null`, empty arrays, negative numbers, duplicate keys, duplicate IDs, `NaN`, or case-differing strings?
6. **What output format is needed?** A value, a single record, an input index, an ordered list, an unordered set, or ranks with ties?

Example multi-key ordering contract:

> Each candidate has a distinct `id` and an integer `score`. Sort by **`score` descending**; on equal scores, sort by **`id` ascending using the specified string comparison**. Do not mutate records, and do not drop or add records.

Written as a "x precedes y" relation:

- If `score(x) > score(y)`, then x precedes y.
- If `score(x) = score(y)` and `id(x) < id(y)`, then x precedes y.
- Because `id`s are assumed distinct, two different records cannot tie on the entire pair `(score, id)`.

In the example with single-character ASCII IDs `A`, `B`, `C`, `D`, the result is determined as `[A, B, C, D]`.

**Note on strings:** "alphabetical order" is insufficient for multilingual data. Specify string collation rules (lexicographic, case-insensitive, locale, Unicode normalization...), as these methods can yield different orders. For the ASCII IDs in the example, Java's `String.compareTo` suffices; for multilingual user names, choose an appropriate collation rule and test it separately.

### Total Order, Ties, and Partial Order

- **Total order:** any two elements are comparable; for two distinct elements, one precedes the other. Example: key pair `(score descending, id ascending)` when `id` is unique.
- **Ties under a key:** if comparing only `score`, candidates B and A tie even though they are distinct records. This comparison orders **score groups**, without specifying order within a group.
- **Partial order:** two elements may be incomparable, such as two independent tasks in a dependency graph. Multiple valid topological orders exist; to make output order reproducible, specify how to choose when multiple tasks are ready simultaneously.

Distinguish "two elements **have equal comparison keys**" from "two elements **are the exact same object/value**." A `Comparator` returning `0` may only state that the examined key matches, not that two records share the same `id` or contents.

## 3. What Does "Uniqueness" Refer To?

At least four meanings must be separated:

| Kind of Uniqueness | Question | On the Example Data |
| --- | --- | --- |
| **Unique result value** | Is the extremum value uniquely determined? | Maximum value is `95`, even though it appears twice. |
| **Unique result record** | Does exactly one record achieve the extremum? | No: both B and A have score `95`. |
| **Unique output order** | Does exactly one permutation satisfy the required order? | With key `score` only: no; adding unique `id` as secondary key: yes. |
| **Deterministic execution** | Given the same input and assumed environment, does the program always pick the same result? | Possibly yes, e.g., scanning left-to-right picks the first; yet that does not automatically make the mathematical answer unique. |

A **deterministic algorithm** and a **problem with a unique solution** are two different properties. A program may always choose B because it encounters B first, even though A is also optimal under a score-only specification. Conversely, a problem with a uniquely defined output can still be solved by an algorithm using randomized steps that always returns that exact output.

Requiring **each candidate ID to appear at most once** is an **input uniqueness** constraint. Wanting to **return only one candidate** is an **output cardinality** constraint. The two constraints are not synonymous; even with unique input IDs, multiple candidates can tie for the highest score.

When required to prove an output is unique, state the criterion of distinction: by **value**, by **identifier**, by **initial position**, or by the **entire sequence order**.

## 4. Policies for Handling Ties

Suppose we need the highest-scoring candidate from `[C(90), B(95), A(95), D(85)]`. Different specifications produce different outputs:

| Policy | Explicitly Stated in Specification | Example Output |
| --- | --- | --- |
| **Any optimal solution** | Return a record with maximum score; any tied one may be chosen. | B **or** A are both valid. |
| **First** | On ties, choose the record appearing earliest in **input order**. | B |
| **Last** | On ties, choose the record appearing latest in **input order**. | A |
| **All** | Return every record achieving maximum score, in original appearance order. | `[B, A]` |
| **Secondary key** | On score ties, choose the record with smallest ID under the specified ID order. | A |
| **Return tied group** | Return the highest-scoring group and represent the tie without forcing a single winner. | Rank-1 group consisting of B and A. |

**First define "equal":** exact score equality, equality after rounding by a specific rule, same priority level, or same total weight? These relations differ and can change the set of tied elements.

When a problem states "choose the first element," specify **first where**: in input order, in sorted order, in a filtered list, or in a traversal structure? If data comes from a structure without a guaranteed traversal order, "first" is undefined unless another rule is added.

### Stable Sorting

A sorting algorithm is called **stable** if elements with equal comparison keys preserve their relative order from the input. If B precedes A in the input and `compare(B, A) == 0`, after stable sorting B still precedes A.

- **Descending score only + stable sort:** `[B, A, C, D]`.
- **Descending score, then ascending ID:** `[A, B, C, D]`. This is a **secondary key** actively reordering B/A by ID, so you cannot simultaneously require B to precede A just because B appeared earlier in the input.

Stability does not mean "every algorithm gives the same order," nor "every equal-scored element sits at one fixed position regardless of input order." Stability always holds **relative to the input order and the specific comparison relation**.

A specification may require "descending score, keeping input order on ties" without deciding by name/ID. Or it may choose "descending score, then ascending ID" to obtain a canonical output independent of input order (assuming unique IDs).

## 5. Writing Tight Postconditions

For a **sorting** problem, the output must satisfy **both preservation and ordering**. Let input be `S = [s₀, …, sₙ₋₁]` and output be `T = [t₀, …, tₙ₋₁]`:

1. **Preserve counts and elements:** `T` must be a permutation of `S`, retaining the exact multiplicity of each record (no additions, deletions, or duplications).
2. **Correct order relation:** for every valid adjacent index `i`, `compare(T[i], T[i+1]) ≤ 0` under the specified comparator.
3. **Correct tie policy:** if stable, two distinct records considered equal by the comparator must keep their relative input order; if using a secondary key, order within a group follows the secondary key.
4. **Correct data contract:** specify empty size, `null` records, missing keys, duplicate IDs, and error reporting.

For a **pick one maximum** problem, specify:

- **Precondition:** does the sequence have at least one valid record or accept an empty sequence?
- **Optimality condition:** the returned record belongs to the input sequence and has `score` greater than or equal to every record's score.
- **Tie rule:** if multiple records share the maximum `score`, pick the first, last, smallest ID, or any?
- **No-answer case:** throw an exception, return `Optional.empty()`, return an empty list, or use another convention? Never silently return `null` when the contract forbids it.

Complete, testable specification examples:

> **SORT-CANDIDATES** — Input: a list of length `n ≥ 0` containing non-`null` records, each having a non-`null` ASCII string `id` **distinct across the entire list**, and a Java integer `score`. Output: a new list containing each record once, sorted by `score` descending and on equal scores by `id` ascending via `String.compareTo`. An empty list returns an empty list. Do not modify the input. Under these assumptions, output order is unique by `id`.

> **FIRST-MAX-CANDIDATE** — Input: a nonempty list over the same domain above. Output: the record with the largest score, selecting the record with the **smallest input position** on ties. If the list is `null` or empty, throw `IllegalArgumentException`; each input element and `id` must satisfy the precondition.

These are two **different problems**; do not assume the output of FIRST-MAX is the first record of SORT-CANDIDATES when SORT uses `id` as a secondary key. In the example, FIRST-MAX returns B, whereas the first record after SORT-CANDIDATES is A.

## 6. Pseudocode: Changing the Comparison Operator Changes the Contract

Algorithm to select the first maximum (sequence with at least one element):

```text
FIRST_MAX(items):
    best ← items[0]
    for i from 1 to length(items) - 1:
        if score(items[i]) > score(best):
            best ← items[i]
    return best
```

**Invariant:** after scanning the prefix of the sequence, `best` is the record with the highest score in that prefix; if multiple records tie for highest score, `best` has the earliest position in the prefix. Using **`>`** preserves the earlier entry on score ties.

If the requirement asks for the last record with the highest score, the update condition changes to **`>=`**, causing a later entry to replace an earlier one on ties. Changing a single character in code can alter the **output semantics of the algorithm**, even though the returned score value remains identical.

To get **all** records achieving the maximum score, you can scan once to find the maximum value, then scan again to collect all records with that score into a list in input order. If the input contains records with identical contents at different positions and the specification requires keeping both occurrences, the result list must preserve the exact count of occurrences.

## 7. Compilable and Runnable Java 17+ Program

The complete file `TiePolicyDemo.java` below demonstrates four contracts on the **same input**: stable sort by score, sort by score and ID, first maximum, last maximum, and all maxima. The example assumes every element and every `id` is non-`null`, `id`s are unique, and only ASCII IDs are used.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

public class TiePolicyDemo {
    record Candidate(String id, int score) {}

    private static void requireNonEmpty(List<Candidate> items) {
        if (items == null || items.isEmpty()) {
            throw new IllegalArgumentException(
                    "items must contain at least one candidate");
        }
    }

    static Candidate firstMax(List<Candidate> items) {
        requireNonEmpty(items);
        Candidate best = items.get(0);
        for (int i = 1; i < items.size(); i++) {
            Candidate current = items.get(i);
            if (current.score() > best.score()) {
                best = current;
            }
        }
        return best;
    }

    static Candidate lastMax(List<Candidate> items) {
        requireNonEmpty(items);
        Candidate best = items.get(0);
        for (int i = 1; i < items.size(); i++) {
            Candidate current = items.get(i);
            if (current.score() >= best.score()) {
                best = current;
            }
        }
        return best;
    }

    static List<Candidate> allMax(List<Candidate> items) {
        int highest = firstMax(items).score();
        List<Candidate> result = new ArrayList<>();
        for (Candidate current : items) {
            if (current.score() == highest) {
                result.add(current);
            }
        }
        return result;
    }

    static String ids(List<Candidate> items) {
        return items.stream()
                .map(Candidate::id)
                .collect(Collectors.joining(", "));
    }

    public static void main(String[] args) {
        List<Candidate> input = List.of(
                new Candidate("C", 90),
                new Candidate("B", 95),
                new Candidate("A", 95),
                new Candidate("D", 85));

        // Comparator ties on equal score; List.sort is stable.
        List<Candidate> stable = new ArrayList<>(input);
        stable.sort(Comparator.comparingInt(Candidate::score).reversed());

        // Secondary key ID establishes a unique deterministic order.
        List<Candidate> canonical = new ArrayList<>(input);
        canonical.sort(
                Comparator.comparingInt(Candidate::score)
                        .reversed()
                        .thenComparing(Candidate::id));

        System.out.println("Input: " + ids(input));
        System.out.println("Stable sort: " + ids(stable));
        System.out.println("Total order: " + ids(canonical));
        System.out.println("First max: " + firstMax(input).id());
        System.out.println("Last max: " + lastMax(input).id());
        System.out.println("All max: " + ids(allMax(input)));
    }
}
```

Run in the directory containing the file, with JDK 17 or newer:

```bash
javac TiePolicyDemo.java
java TiePolicyDemo
```

Exact standard output:

```text
Input: C, B, A, D
Stable sort: B, A, C, D
Total order: A, B, C, D
First max: B
Last max: A
All max: B, A
```

Explanation of key choices:

- `List.sort` with a `Comparator` over object types is **stable** per Java's contract: when comparing only `score`, B remains ahead of A.
- `thenComparing(Candidate::id)` sets a **secondary key**. B and A are no longer treated as equal by the combined comparator: A precedes B by ascending ID. With unique `id`s, we get a total order of records over the two keys.
- `firstMax` uses `>` to retain the earlier tied element; `lastMax` uses `>=` to retain the later one.
- `allMax` keeps **all records achieving the maximum score**, collected in input order.
- Copying via `new ArrayList<>(input)` protects the input list's order. The example does not mutate the immutable `Candidate` records.
- `Comparator.comparingInt(...).reversed()` avoids overflow bugs that can occur when hand-writing `return b.score() - a.score();` with very large or opposite-signed integers.

Do not confuse output order determined by a secondary key with stability. Even a stable sort will place A before B when the comparator specifies ascending ID.

## 8. How to Prove the Contract Is Fulfilled?

### Selecting a Maximum with a Tie Rule

For `firstMax`, after each iteration, the invariant is: **`best` has the maximum score in the prefix examined so far, and is the earliest-appearing element among those achieving that maximum**.

- **Initialization:** the examined prefix has only the first element; the invariant holds.
- **Iteration:** if the new score is strictly greater, the new element becomes the unique maximum of the examined prefix; if equal or smaller, keep `best` to preserve the earliest position.
- **Termination:** the entire sequence is examined; `best` satisfies the postcondition. The loop traverses exactly the remaining `n - 1` positions and thus halts on every finite valid input.

For `lastMax`, replace "earliest-appearing" with "latest-appearing," because encountering a new tied element updates `best`. This is reasoning about **both optimality and tie-breaking**, not merely the score value.

### Sorting with a Tie Rule

Verify simultaneously:

- **No lost data:** each input record appears exactly once in the output.
- **Correct order:** every adjacent pair satisfies the chosen comparator.
- **Correct tie policy:** if comparing only score and stability is required, the relative positions of tied records must be preserved; if a secondary key is present, tied pairs are ordered by the secondary key.
- **Required assumptions:** if proving the result is a unique order based on `id`, ensure `id` has no duplicates; if two records share both `score` and `id`, the comparator does not distinguish them.

Testing a few examples helps detect violations. To guarantee the sorting algorithm truly works on all valid inputs, one must also rely on the correctness of the sorting algorithm used and the comparator's contract; isolated tests do not replace correctness reasoning.

## 9. Comparator Contracts and Tie Pitfalls

In Java, `Comparator<T>` returns a negative number, `0`, or a positive number when the first object respectively precedes, equals, or follows the second under the **comparison rule**. Do not rely on the absolute magnitude of the return value.

A comparator used for sorting must be consistent, in particular:

- **Antisymmetry:** the sign of `compare(a,b)` is opposite to the sign of `compare(b,a)`.
- **Transitivity:** if a precedes b and b precedes c, then a must precede c.
- **Consistency with equivalence:** if `compare(a,b) == 0`, then a and b must have identical comparison relationships with every object c under that rule.

With a score-only comparator, `compare(B,A) == 0` even though `B.id` differs from `A.id`. That **does not mean** `B.equals(A)` is true. When using `TreeSet` or `TreeMap`, two elements/keys for which the comparator returns `0` are treated as the same key under the structure's ordering relation, which can drop desired records if using `score` alone as the key. If the structure must hold multiple records with equal scores, do not choose a score-only comparator for a `TreeSet<Candidate>` while expecting to keep all distinct-ID candidates.

Specific mistakes:

1. **Omitting the tie rule:** "sort descending by score" while tests demand a unique tie order never specified in the problem.
2. **Confusing key with identity:** treating two records as identical just because they have the same `score`.
3. **Writing a comparator with subtraction:** `b.score() - a.score()` can overflow `int`; use `Integer.compare(b.score(), a.score())` or a builder as in the example.
4. **Sorting then saying "first position" without specifying which sequence:** post-sort position differs from input position.
5. **Relying on unguaranteed structure order:** `HashMap` does not guarantee iteration order; `PriorityQueue` does not promise to dequeue equal-priority elements in insertion order. If FIFO on ties is needed, add an increasing sequence number as a secondary key.
6. **Ignoring domain edge values:** `null` or `NaN` require explicit rules, not automatic treatment as normal values under every comparison.
7. **Approximate equality with an arbitrary threshold:** a rule like "`|a-b| < ε` counts as equal" can be **non-transitive** (e.g., `a=0`, `b=0.6`, `c=1.2`, `ε=1`: a is close to b and b is close to c, yet a is not close to c); using it directly as a sorting comparator can violate the contract. If business logic requires grouping nearby scores, specify a transitive bucketing/rounding step or key tuple before sorting.

For algorithms with dependency constraints (e.g., DAG scheduling), "incomparable" elements should not be arbitrarily assigned the meaning "equal." State clearly whether any valid topological order is accepted or a canonical topological order using a secondary key at each step is required.

## 10. Cost and Impact of Tie-Breaking Rules

Different policies can all be valid, yet their time and memory costs differ:

| Requirement | One Implementation Approach | Typical Cost |
| --- | --- | --- |
| Pick first/last maximum | Single scan, updating with `>`/`>=` | `O(n)` time, `O(1)` auxiliary space |
| Get all records sharing maximum | One pass to find max, one pass to collect | `O(n)` time, `O(k)` output for k tied records |
| Stable sort by one key | Stable sorting algorithm, key comparator | `O(n log n)` comparisons in common implementations |
| Sort by primary and secondary keys | Sort with combined comparator | Typically `O(n log n)` comparisons; include secondary-key comparison cost when relevant |
| Pick one maximum record by secondary key | Single pass with two-key comparison | `O(n)` time, `O(1)` auxiliary space if keeping only one record |

`n` is the number of records and `k` is the number of records achieving the maximum. If IDs are long strings, comparing IDs does not necessarily take constant time; practical analysis must account for length and string collation rules. The Java program in Section 7 also copies the list to preserve the input, so copying uses an extra `O(n)` memory. Storing the `allMax` output list scales with `k`.

**There is no need to sort the entire sequence just to find a single maximum with a tie-breaking rule.** A linear scan with two-key comparison suffices. Choose the approach matching the output actually needed: **one** element, **all** tied elements, **tied rank groups**, or a **sorted list**.

## 11. Testing Commonly Missed Cases

| Case | What to Confirm |
| --- | --- |
| Empty sequence | Sort returns empty sequence; FIRST-MAX handles as specified, e.g., throws `IllegalArgumentException`. |
| Single element | That element is preserved; no tie conflict exists. |
| Two highest scores tied | First/last/all/secondary key yields results per policy; do not pick randomly when disallowed by specification. |
| All scores equal | Stable sort preserves full input order; secondary key may reorder; allMax returns all n records. |
| Negative scores and int extremes | Compares accurately with negative numbers, `Integer.MIN_VALUE`, and `Integer.MAX_VALUE`; no overflowing subtraction. |
| Duplicate or `null` IDs | Inputs outside the assumed domain are rejected per contract; if supported, rules must be added. |
| Permuted input with same records | Unique `id` secondary key gives identical canonical order; stable sort by `score` only can change order within tied groups. |
| Records with equal key but different IDs | Structure preserves both if specification requires a multiset of records; do not accidentally drop a record because comparator returns `0`. |

You can write **property-based tests** for sorting: output length equals input length; each `id` appears once; scores are nonincreasing left-to-right; if adjacent scores are equal then `id` is nondecreasing when using a secondary key; if using stable sort then relative order of equal-scored records is preserved. For FIRST-MAX, verify the result's score is maximal and no record with the same score precedes the result in the input.

## 12. Self-Check Exercises

**Exercise 1.** Given `[(X, 7), (Z, 9), (Y, 9), (W, 7)]` in input order, write the output when (a) stably sorted by descending score, (b) descending score then ascending ID, (c) picking only the first maximum, (d) returning all maxima in input order.

**Exercise 2.** An API returns "the position of the record with the highest score" without specifying how ties are handled. State two ways to fix the specification so test results can be verified accurately.

**Exercise 3.** Two records have different IDs and the same score. If the comparator compares only score, does `compare(a,b) == 0` allow concluding the two records are the same? What can happen when inserting them into a `TreeSet` using that comparator?

**Exercise 4.** Why can a tie-breaking rule based on input position yield different results when two systems receive the same set of records in different arrival orders? How can outputs be canonicalized across systems?

**Suggested Answers:**

1. (a) `[Z, Y, X, W]`; (b) `[Y, Z, W, X]` (within the score-7 group, W precedes X by ID); (c) Z; (d) `[Z, Y]`.
2. For instance, "take the first position in the original sequence on equal scores" or "take the position with the smallest ID under the specified ID order on equal scores"; also specify empty sequences and indexing convention.
3. No; the comparator only states that the two scores are equal. `TreeSet` may treat them as the same comparison key and retain only one record.
4. Because input indices change with arrival order. To be independent of input order, use a stable, unique secondary key with an agreed comparison rule, such as a unique identifier.

## Key Takeaway

An **order specification** must state the objects, keys, direction, and comparison relation. **Uniqueness** must specify whether it applies to value, record, or output order. **On ties**, state explicitly whether any is accepted, first/last is chosen, all are returned, relative order is kept via stable sorting, or a secondary key is used. Only once these are clear can you prove an algorithm correct, write a valid comparator, and build unambiguous tests.
