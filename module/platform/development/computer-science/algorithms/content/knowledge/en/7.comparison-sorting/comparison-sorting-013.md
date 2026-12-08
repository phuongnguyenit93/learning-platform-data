# Multi-Key Sorting and Handling Equal Elements

In many real-world problems, each record has **multiple attributes**. For example: sort a student list by **score descending**, if scores are equal then by **team ascending**, and then by **name ascending**. The algorithm must know **which key takes priority first**, whether each key is ascending or descending, and how to handle elements that remain tied after comparing all keys.

This is a **comparison sorting** problem. The core skills are building an ordering from multiple keys, understanding **stability**, distinguishing **equal keys** from **identical records**, and using `Comparator` properly in Java 17+.

## 1. Problem Model and Key Priority Order

A record can be written as **r = (k₁, k₂, ..., kₘ, other data)**. We choose a priority order:

1. **Primary key:** the most important criterion.
2. **First secondary key:** used only if the primary key is tied.
3. **Subsequent secondary keys:** used only if all higher-priority keys are equal.
4. If all chosen keys are equal, the two records are **tied under the sorting criteria**. You must then specify whether to preserve original order or add a tie-breaker criterion.

Example with eight records:

| ID | Team | Score | Name |
| --- | --- | ---: | --- |
| S01 | B | 90 | Lan |
| S02 | A | 90 | Minh |
| S05 | A | 90 | An |
| S04 | B | 75 | Ha |
| S03 | A | 90 | An |
| S06 | A | 75 | Binh |
| S07 | B | 90 | An |
| S08 | A | 75 | An |

Requirements:

- **Score descending:** 90 comes before 75.
- When scores tie, **team ascending:** A comes before B.
- When both score and team tie, **name ascending:** An before Minh, An before Lan within the same team when applicable.
- If all three keys tie, **preserve original order**.

Result by **record ID**:

~~~text
[S05, S03, S02, S07, S01, S08, S06, S04]
~~~

In the group `(score 90, team A, name An)`, **S05** appeared before **S03** in the original data so it stays ahead. This depends on the sorting algorithm being **stable**.

### Multi-Key Order Is Lexicographical Order

Compare two records `x` and `y` in priority order: compare the primary key, and if different decide immediately; only when equal check the secondary key. This is the exact principle of lexicographical comparison on pairs or tuples.

For example, **x = (90, A, Minh)** and **y = (90, B, An)**: scores tie, team A precedes B, so `x` precedes `y` **regardless** of names Minh and An. Never compare name before team when team has higher priority.

## 2. The Comparator Is the Most Important Contract

A comparison function **compare(x, y)** has the convention:

- Returns a **negative** integer if `x` precedes `y`.
- Returns **0** if `x` and `y` are tied under the chosen keys.
- Returns a **positive** integer if `x` follows `y`.

Only the **sign** of the result matters; never assume it always returns exactly −1, 0, or 1.

Pseudocode for a three-key comparator:

~~~text
compare(x, y):
    c = compareDescending(x.score, y.score)
    if c != 0: return c

    c = compareAscending(x.team, y.team)
    if c != 0: return c

    c = compareAscending(x.name, y.name)
    return c
~~~

Properties of a valid comparator:

- **Sign antisymmetry:** `sign(compare(x,y)) = −sign(compare(y,x))`.
- **Transitivity:** if `x < y` and `y < z`, then `x < z`.
- **Consistency with equality:** if `compare(x,y) = 0`, every `z` must compare against `x` and `y` with compatible signs; you cannot treat `x` and `y` as tied yet order them differently against the same `z`.
- **Stability during sorting:** results must not vary unexpectedly due to external state or key mutation.

If these properties are violated, a sorting algorithm can produce invalid output; some Java implementations detect contract violations and throw **`IllegalArgumentException`**.

### Ascending and Descending per Key

- **Ascending:** smaller numbers first, smaller strings first per comparator.
- **Descending:** larger numbers first, larger strings first per comparator.
- Each key has its **own direction**, e.g., `(score DESC, team ASC, name ASC)`.

It is easy to mistakenly reverse the **entire** comparator after chaining all keys. For example:

~~~java
Comparator<Student> wrong = Comparator
        .comparingInt(Student::score)
        .thenComparing(Student::team)
        .thenComparing(Student::name)
        .reversed();
~~~

The snippet above reverses **score, team, and name** together. To reverse only score, reverse the score comparator **before** chaining secondary keys.

## 3. Stability and Equal Elements

A sorting algorithm is **stable** if for every pair of records `x, y` **equal under the comparator**, their relative before/after order **does not change** after sorting.

Example:

~~~text
Before: (90,S05) (75,S04) (90,S03)
Stably sorted by score descending:
        (90,S05) (90,S03) (75,S04)
~~~

The two score-90 records originally stood as S05 then S03, so the output stays S05 then S03. Sorting with an **unstable** algorithm without an added tie-breaker can reverse their order.

Distinguish clearly:

- **Key equality:** `Comparator.compare(x, y) == 0`. Two records may still have different IDs, creation dates, addresses, or other fields.
- **Full-record equality:** depends on `equals` definition and storage structure.
- **Stability:** keeps original order for records tied under the comparator; **does not deduplicate records**.
- **Tie-breaker:** adds a key such as ID, creation time, or original index to decide order when primary keys match.

If you want a **completely deterministic order regardless of initial input**, add an appropriate secondary key such as **unique ascending ID**. If you want to **preserve source data order**, use a stable algorithm and **do not add** a tie-breaker that conflicts with source order.

### Why Does Adding an ID Change the Result?

For records S05 and S03 both having `(score 90, team A, name An)`:

- Comparing only three keys and sorting stably → **S05 before S03** per original data.
- Comparing three keys then **ID ascending** → **S03 before S05**, regardless of input order.

Both can be right; pick based on the problem specification.

## 4. Java 17+: Chaining Comparators for Multiple Keys

In Java, **`Comparator.comparing`**, **`comparingInt`**, **`thenComparing`**, and **`reversed`** let you build readable, less error-prone comparators.

~~~java
Comparator<Student> order = Comparator
        .comparingInt(Student::score).reversed()
        .thenComparing(Student::team)
        .thenComparing(Student::name);
~~~

Exact meaning:

1. **`comparingInt(Student::score)`** compares scores ascending as integers.
2. **`reversed()`** reverses only the score comparator at this point → score descending.
3. **`thenComparing(Student::team)`** adds team ascending when scores tie.
4. **`thenComparing(Student::name)`** adds name ascending when both score and team tie.

If you need **score descending, team ascending, name descending**, you can write:

~~~java
Comparator<Student> order = Comparator
        .comparingInt(Student::score).reversed()
        .thenComparing(Student::team)
        .thenComparing(Student::name, Comparator.reverseOrder());
~~~

In this version, only the **name** comparator is reversed. Do not place **`reversed()`** at the end of the chain when only one key should change direction.

### Avoiding Overflow When Comparing Integers

The following code risks integer overflow:

~~~java
(a, b) -> b.score() - a.score()
~~~

If `score` holds extreme opposite-signed `int` values, subtraction can overflow and flip the comparison result. Use **`Integer.compare(b.score(), a.score())`**, **`Comparator.comparingInt(...).reversed()`**, or a comparison suited to the data type.

If the key is **`long`**, use **`Long.compare`** or **`comparingLong`** instead of casting to `int`. For **`double`**, use **`Double.compare`/`comparingDouble`** and understand Java's rules for NaN, infinities, and +0.0/−0.0; avoid ad-hoc comparisons with inconsistent outcomes.

## 5. Standalone Runnable Java 17+ Program

The program builds records in the exact table order from Section 1 and sorts by three keys **score descending → team ascending → name ascending**. It then illustrates **multi-pass sorting from least-priority key to highest-priority key** and compares with adding **ID** as a tie-breaker.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public class MultiKeySortingDemo {

    record Student(String id, String team, int score, String name) {}

    static List<String> ids(List<Student> students) {
        return students.stream().map(Student::id).toList();
    }

    public static void main(String[] args) {
        List<Student> source = List.of(
                new Student("S01", "B", 90, "Lan"),
                new Student("S02", "A", 90, "Minh"),
                new Student("S05", "A", 90, "An"),
                new Student("S04", "B", 75, "Ha"),
                new Student("S03", "A", 90, "An"),
                new Student("S06", "A", 75, "Binh"),
                new Student("S07", "B", 90, "An"),
                new Student("S08", "A", 75, "An")
        );

        Comparator<Student> order = Comparator
                .comparingInt(Student::score).reversed()
                .thenComparing(Student::team)
                .thenComparing(Student::name);

        List<Student> chained = new ArrayList<>(source);
        chained.sort(order);

        // Multiple stable passes: least-priority key -> highest-priority key.
        List<Student> multiPass = new ArrayList<>(source);
        multiPass.sort(Comparator.comparing(Student::name));
        multiPass.sort(Comparator.comparing(Student::team));
        multiPass.sort(Comparator.comparingInt(Student::score).reversed());

        // ID breaks ties, yielding deterministic order independent of input positions.
        List<Student> withId = new ArrayList<>(source);
        withId.sort(order.thenComparing(Student::id));

        System.out.println("Input: " + ids(source));
        System.out.println("Chained: " + ids(chained));
        System.out.println("Multi-pass: " + ids(multiPass));
        System.out.println("With ID: " + ids(withId));
        System.out.println("Tie S05/S03: "
                + order.compare(source.get(2), source.get(4)));
    }
}
~~~

Save as **MultiKeySortingDemo.java**. Compile and run with JDK 17 or newer:

~~~bash
javac MultiKeySortingDemo.java
java MultiKeySortingDemo
~~~

Exact output:

~~~text
Input: [S01, S02, S05, S04, S03, S06, S07, S08]
Chained: [S05, S03, S02, S07, S01, S08, S06, S04]
Multi-pass: [S05, S03, S02, S07, S01, S08, S06, S04]
With ID: [S03, S05, S02, S07, S01, S08, S06, S04]
Tie S05/S03: 0
~~~

**Explanation:**

- **Chained** uses one comparator comparing all three keys sequentially and calls **`List.sort`** once.
- **Multi-pass** stably sorts from **name** (least-priority key), to **team**, and finally to **score** (highest-priority key), producing the exact same result.
- **With ID** appends ascending ID; S03 precedes S05 due to smaller ID, differing from the source-order preservation rule.
- **Tie S05/S03 = 0** because both records have score 90, team A, and name An. ID is not in **`order`**, so it is not used to break the tie.
- **`source`** comes from `List.of`, which does not allow structural edits; the program creates an **`ArrayList` copy** to sort without modifying source data.

In Java, **`List.sort(Comparator)`** and **`Arrays.sort(Object[])`** are contracted to be **stable** under the comparator. Do not assume every custom algorithm is stable: standard quicksort or heapsort can scramble tied records.

## 6. Multi-Pass Stable Sorting: Least-Priority Key to Highest-Priority Key

There are two common designs for sorting by multiple keys:

**Approach A — Single pass with a composite comparator:** compare keys from highest priority to lowest inside each `compare` call. This is usually the most readable and efficient for a fixed set of criteria.

**Approach B — Multiple stable passes:** sort by the **least-priority key first**, then sort by progressively higher-priority keys up to the primary key. Because each sort is stable, the order established by secondary keys is preserved within groups where the newer key ties.

Example requirement `(score DESC, team ASC, name ASC)`:

1. Stably sort by **name ASC**.
2. Stably sort by **team ASC**.
3. Stably sort by **score DESC**.

Doing it backward—such as sorting score first and name last—makes name the highest-priority criterion, violating the specification.

### Short Proof for Multi-Pass Sorting

After the name pass, all records are sorted by name ascending. The team pass preserves name order **within each equal-team group** via stability, leaving the list ordered by `(team ASC, name ASC)`. The score pass preserves `(team, name)` order **within each equal-score group**, yielding the final `(score DESC, team ASC, name ASC)` order.

If any pass is **unstable**, order established by earlier keys can be broken wherever the current key ties. Multi-pass sorting therefore requires **all passes to be stable**.

### Cost of Both Approaches

For `n` elements and `k` keys:

- Single pass with composite comparator: standard comparison sorts take **O(n log n)** comparisons worst case; each comparison may inspect up to `k` keys → key-comparison cost can reach **O(k n log n)** if each key comparison is constant time.
- `k` stable passes: `k` passes total, each typically O(n log n), i.e., **O(k n log n)** in the general model.
- With **fixed `k`** and O(1) key comparisons, both are **O(n log n)** in `n`. A single pass usually reduces sort-routine calls, though actual speed depends on key distribution, Comparator cost, and internal optimizations.

If keys are long strings, string comparison is not necessarily O(1); account for string comparison cost or cache normalized keys if reused heavily.

## 7. Key Duplicates, Record Duplicates, and Deduplication

Sorting and removing duplicate records are **two different tasks**.

Suppose the data is:

~~~text
(ID=A, score=80)
(ID=B, score=80)
(ID=C, score=90)
~~~

Sorting ascending by `score` yields A, B, C if stable. Records A and B **have equal `score` keys**, yet are **two distinct records**. Do not drop either one just because the comparator returns 0.

Distinguish clearly:

| Concept | Definition | Result for A and B |
| --- | --- | --- |
| Equal by `score` key | `score(A) = score(B)` | Yes |
| Equal by ID | `id(A) = id(B)` | No |
| Equal by score-only comparator | `compare(A,B) = 0` | Yes |
| Equal as full records | Per `equals` or business rules | Usually no |
| Stability | Keeps A before B if A arrived first | Yes with stable sort |

**`TreeSet`/`TreeMap` have a special rule:** they use the Comparator's comparison result to decide whether two keys are the same key in the ordered structure. If a Comparator checks only `score`, two objects with equal `score` are treated as the same key by `TreeSet`/`TreeMap`, even if their IDs differ; data can be dropped or overwritten unexpectedly. To store multiple records per `score`, map `score` → list of records, or include ID in the key if business logic permits.

If a problem requires **deduplication**, specify the duplicate criterion explicitly: same ID, same email, all attributes equal, or a chosen subset of fields. Stable sorting does not drop elements on its own; removing duplicates requires a separate step.

### Comparator Returning 0 vs. `equals`

Comparator returning 0 means "equivalent in sort order"; it does not require `equals` to return true. However, using a comparator inconsistent with `equals` in ordered sets/maps can produce behavior different from the data model's expectations, so check the container's contract carefully.

## 8. NULL, Case Sensitivity, Vietnamese Diacritics, and Key Normalization

In real applications, keys are not always integers or ASCII strings.

### Null Values

If a field can be null, specify whether null comes first or last. For example:

~~~java
Comparator<Student> order = Comparator
        .comparing(Student::name,
                   Comparator.nullsLast(Comparator.naturalOrder()));
~~~

This puts **null `name` last** when sorting names ascending. It is an **illustrative snippet**, not meant to replace Section 5's complete program which has no nulls. If a `Student` object itself can be null in the list, wrap the outer element comparator with `nullsFirst`/`nullsLast` for **the `Student` element**, distinct from a null `name` field.

### Case and Diacritics

**`String.compareTo`** compares by Java UTF-16 code unit order, which is not the Vietnamese dictionary order users expect. For example, accented letters or uppercase/lowercase letters may land in unexpected places under default comparison.

When natural linguistic order is desired, consider **`Collator`** for the appropriate `Locale`, set its **strength** (whether accents or case are distinguished), and pin this configuration during sorting. When two strings are equivalent under `Collator`, a stable sort preserves arrival order; if a completely deterministic order is needed, add an appropriate tie-breaker key.

Do not strip Vietnamese diacritics or lowercase all strings arbitrarily without product approval, because normalization can collapse distinct keys into equal ones and affect both search and deduplication.

### Dates, Times, and Time Zones

When multiple keys include timestamps, distinguish **`Instant`** (an absolute point in time) from **`LocalDateTime`** (local calendar date/time without a time zone). If business logic orders by actual occurrence time, convert to a uniform instant before comparing. Two similarly formatted timestamp strings need not correspond to the same instant if their time zones differ.

## 9. When Is a Tie-Breaker Needed for Reproducible Results?

Stability preserves input order, yet if data comes from queries, multiple threads, multiple files, or an API that **does not guarantee initial order**, stable sort alone cannot guarantee identical outputs across runs.

For instance, in a leaderboard, two people have the same score and team. If results must **always match** regardless of database read order, add a final key such as **unique ascending student ID**.

A fully deterministic ordering should:

1. Compare business keys in exact priority order.
2. Compare a stable, unique ID key if all business keys tie.
3. Apply the same rules on every sort and across related systems.

If the specification instead asks to keep registration order on full ties, **registration timestamp** or **original arrival index** may fit better than an alphabetical ID. No single tie-breaker rule fits every problem.

### Connection to SQL `ORDER BY`

A roughly equivalent SQL query could be:

~~~sql
SELECT id, team, score, name
FROM students
ORDER BY score DESC, team ASC, name ASC, id ASC;
~~~

In this SQL example, **`id ASC`** makes the result deterministic when the first three keys tie. Omitting `id` when records still tie leaves their relative order **unguaranteed** by `ORDER BY` over those three keys alone. When coordinating between Java and a database, align **NULL** ordering, string collation, data types, and sort directions; these can vary across database engines.

## 10. Common Pitfalls and How to Avoid Them

1. **Misordering key priorities.** If team is only a secondary key, never decide order by team before comparing score.
2. **Reversing the whole comparator with `reversed()` at the end.** This flips all chained keys, not just the primary key.
3. **Writing subtraction to compare integers.** Can overflow `int` and violate comparator ordering.
4. **Using an unstable sort while expecting tied records to keep arrival order.** Pick a stable algorithm or include the original index as a final sort key.
5. **Running multi-pass sorts from primary key to secondary key.** Stable multi-pass sorting must go **from least-priority key to highest-priority key**.
6. **Confusing a comparator returning 0 with identical records.** Equal scores do not imply identical IDs, nor do they imply deduplication.
7. **Using a single-attribute Comparator in a `TreeSet` and losing records that differ on other attributes.** `TreeSet` treats `compare = 0` as the same key; design the set's key properly.
8. **Leaving null, case, and Vietnamese diacritic policies unspecified.** Outputs can diverge from business expectations or differ between Java and the database.
9. **Comparator depending on mutable state.** Mutating scores or names mid-sort breaks consistency.
10. **Forgetting a tie-breaker when reproducibility is required.** Stable sort preserves current order, yet does not manufacture a guaranteed source order.
11. **Mutating an unmodifiable list directly.** `List.of` returns a structurally unmodifiable list; copy into an `ArrayList` before sorting, as in the example.
12. **Not testing the case where all keys tie.** That test exposes stability and tie-breaker bugs.

### Suggested Test Suite

| Case | What to Check |
| --- | --- |
| Empty array/list | No errors, empty result |
| Single record | Record preserved |
| All scores equal | Team then name determine order |
| All sort keys equal | Stable sort preserves original order |
| Negative and huge scores | Comparator compares accurately without overflow |
| Same name, different team | Team takes priority over name |
| Equal keys, different IDs | Preserves source order or breaks ties by ID per spec |
| Accented, uppercase, or null names | Follows agreed comparison/normalization rules |
| Pre-sorted and reversed data | Algorithm still yields required order |
| Custom comparator | Verify sign antisymmetry and transitivity |

## 11. Self-Check

**Question 1.** Given three `(score, team, name)` records: `(90,B,An)`, `(90,A,Minh)`, `(95,C,An)`. Sorted by score descending, team ascending, name ascending, what is the order?  
**Answer:** `(95,C,An)`, `(90,A,Minh)`, `(90,B,An)`. Score decides first; team is checked only when scores tie.

**Question 2.** For two records with score 90, team A, and name An, does stable sort automatically put the smaller ID first?  
**Answer:** No. It preserves the **input** order of the two records when the comparator returns 0; add ID to sort by ID.

**Question 3.** Why can reversing a comparator at the very end with `reversed()` be wrong?  
**Answer:** Because it flips **the entire multi-key ordering**, including secondary keys meant to stay ascending.

**Question 4.** In stable multi-pass sorting for `(score DESC, team ASC, name ASC)`, in what order must passes run?  
**Answer:** Name ASC → team ASC → score DESC.

**Question 5.** Can a `TreeSet` comparing only score hold two distinct people with different IDs but the same score?  
**Answer:** `TreeSet` treats two keys with `compare = 0` as the same key, so it will not keep both distinct records. Change the key design or storage structure.

**Question 6.** Why might stable sort produce different orders across two database queries?  
**Answer:** If the database returns tied records in different input orders, stable sort preserves those differing orders. Append a unique final key when reproducible output is required.

## 12. Remember

**Multi-key sorting** compares from the **highest-priority** key to the lowest; subsequent keys are inspected only when preceding keys tie. Each key has its own **ASC/DESC** direction. **Stable sort** preserves original order among records the comparator treats as tied; a **tie-breaker** enforces a deterministic rule when needed. In Java, prefer **`Comparator.comparing... → reversed() in the right place → thenComparing...`**, use **`List.sort`/`Arrays.sort(Object[])`** when stability is required, avoid subtraction for numeric comparisons, and explicitly define handling for duplicate keys, nulls, accented strings, and IDs.