# Composing Filter Predicates and Sort Criteria

In a real application, search is rarely just **"score at least 80"** or **"sort by name."** Users may simultaneously require candidates who are **currently available**, have **sufficient experience**, possess **mandatory skills**, and fall into a **strong score tier**; after filtering, the list must prioritize **higher score**, break ties by **experience**, then by **name**, and finally by **identifier** so the result is unambiguous.

Putting all conditions inside one giant loop easily leads to hard-to-test code, wrong sort orders, hidden side effects, and new criteria breaking existing ones. Functional programming offers a different approach: model **filter conditions** as `T → boolean` functions, model **comparators** as ordering relations on `T`, and **compose** small, deterministic transformations without mutating input data.

This exercise belongs to the **Hands-on Practice** chapter of the **FUNCTIONAL_PROGRAMMING** module. You will apply pure functions, immutable data, higher-order functions, composition, and lazy evaluation in Java, while distinguishing practical use of `Predicate`, `Comparator`, and `Stream` from abstract concepts such as Functor/Monad. The exercise focuses on **a runnable, verifiable, and extensible filter-and-rank pipeline**, rather than memorizing a list of API methods.

> **End Goal:** Given an immutable dataset and a typed set of criteria, produce a new result list with a deterministic order, independent of external state, where every component can be tested independently.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Model filtering rules using `Predicate<T>` and distinguish boolean values from callback side effects.
2. Combine conditions using `and`, `or`, and `negate`, explicitly parenthesizing precedence groups.
3. Build **predicate factories** that accept validated parameters without relying on globals or surprising mutable getters.
4. Design queries with optional criteria without creating a deeply nested, hard-to-read chain of `if` statements.
5. Compose comparators using `Comparator.comparing`, `comparingInt`, `thenComparing`, and `reversed`.
6. Explain the difference between **ascending order**, **descending order**, **secondary criteria**, and **tie-breakers**.
7. Spot broken comparators caused by integer subtraction, reading mutable state, or violating transitivity.
8. Use `Stream.filter` and `sorted` to produce a new result while keeping the source immutable and keeping I/O out of the pipeline.
9. Write a complete Java 17+ program modeling `Candidate`, `SearchCriteria`, `Predicate`, and `Comparator`.
10. Write JUnit 5 tests for AND/OR/NOT filtering, tie cases, and comparator consistency laws.
11. Evaluate trade-offs around nulls, string normalization, locale, sorting cost, short-circuiting, and pagination.
12. Distinguish **business-meaningful result ordering** from **arbitrary ordering returned by a collection or database**.

## 2. Exercise Context

We are building a **candidate filtering and ranking** feature for an internal search screen. Each candidate has the following properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `long` | Unique positive identifier |
| `name` | `String` | Display name |
| `score` | `int` | Evaluation score from 0 to 100 |
| `yearsExperience` | `int` | Non-negative years of experience |
| `available` | `boolean` | Whether currently available for work |
| `skills` | `Set<String>` | Normalized set of skills |

Searchers may specify:

- Minimum score: `minScore`.
- Minimum experience: `minYears`.
- Availability requirement: `availableOnly`.
- Skills that **must all be present**: `requiredSkills`.
- Either of two optional name/skill condition groups; the lesson expands separately to practice `or`.

After filtering, results are ordered by:

1. Score **descending**.
2. Years of experience **descending** on score ties.
3. Name **ascending** according to a defined comparison policy.
4. ID **ascending** if all prior criteria tie.

This is an illustrative example for practicing logical composition, **not a recommendation to use a single numeric score to make hiring decisions**. In real systems, criteria must be evaluated for domain validity, privacy, and fairness.

## 3. Functional Model: Predicate and Comparator

Conceptually, a filter condition is a function:

\[
p:T\rightarrow Boolean.
\]

A comparator between two objects is a function:

\[
compare:T\times T\rightarrow \{- ,0,+\},
\]

where negative, 0, and positive represent **comes before**, **equal under comparison criteria**, and **comes after**, respectively. Java only guarantees negative/0/positive signs; it **does not guarantee** exact values of `-1`, `0`, or `1`.

From small functions, we construct:

\[
selected(x)=p_1(x)\land p_2(x)\land\dots\land p_n(x)
\]

and a multi-level lexicographic order:

\[
order=(score\downarrow,\ experience\downarrow,\ name\uparrow,\ id\uparrow).
\]

The arrows indicate sort direction, **not Java method names**.

```mermaid
flowchart LR
  A["Source List<Candidate>"] --> B["filter: Composed Predicate"]
  B --> C["sorted: Multi-level Comparator"]
  C --> D["New result List<Candidate>"]
  E["Immutable SearchCriteria"] --> F["Predicate factory"]
  F --> B
  G["Ordering policy"] --> H["Comparator factory"]
  H --> C
```

When each component is a pure function over stable data, the pipeline is easy to reason about and test. Yet `Stream` and functional interfaces **do not automatically make side-effecting callbacks pure**.

## 4. `Predicate<T>`: Creating Independent Conditions

`Predicate<T>` defines `boolean test(T value)`.

```java
import java.util.function.Predicate;

Predicate<Integer> isPositive = n -> n > 0;
Predicate<Integer> isEven = n -> n % 2 == 0;

System.out.println(isPositive.test(3)); // true
System.out.println(isEven.test(3));     // false
```

For `Candidate`, we can write individual conditions:

```java
Predicate<Candidate> highScore =
    c -> c.score() >= 80;

Predicate<Candidate> experienced =
    c -> c.yearsExperience() >= 3;

Predicate<Candidate> available =
    Candidate::available;
```

This snippet assumes `Candidate` is the record defined in the complete program later. Each predicate takes `Candidate` and returns a boolean; it **does not query a database, write logs, or mutate the candidate**.

### Why Split Into Small Functions?

Instead of writing everything in one expression:

```java
c -> c.score() >= 80
    && c.yearsExperience() >= 3
    && c.available()
```

you can name each rule:

```java
Predicate<Candidate> eligible =
    highScore.and(experienced).and(available);
```

This decomposition is especially useful when rules carry clear domain meaning, are reused in multiple places, or need unit testing individually.

## 5. `and`: Must Satisfy All Conditions

Given two predicates `p` and `q`:

\[
(p\land q)(x)=p(x)\land q(x).
\]

In Java:

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> positiveEven =
    positive.and(even);

System.out.println(positiveEven.test(4));  // true
System.out.println(positiveEven.test(3));  // false
System.out.println(positiveEven.test(-2)); // false
```

### Identity Law for AND

If `alwaysTrue` always returns `true`:

\[
p\land true \equiv p.
\]

```java
Predicate<Integer> alwaysTrue = n -> true;

Predicate<Integer> sameMeaning =
    positive.and(alwaysTrue);
```

This is the basis for building dynamic filters: when no optional criteria are active yet, you can start from `candidate -> true` and fold in each active condition.

### Associativity by Value

For pure predicates that do not throw exceptions:

\[
(p\land q)\land r\equiv p\land(q\land r).
\]

Associativity here refers to **boolean values**, and does not permit arbitrarily moving side effects. When a predicate logs or can throw, evaluation strategy and call order must be analyzed separately.

## 6. `or`: Only One Branch Needs to Match

For `or`:

\[
(p\lor q)(x)=p(x)\lor q(x).
\]

```java
Predicate<Integer> lessThanTen = n -> n < 10;
Predicate<Integer> divisibleByFive = n -> n % 5 == 0;

Predicate<Integer> matchEither =
    lessThanTen.or(divisibleByFive);

System.out.println(matchEither.test(7));  // true
System.out.println(matchEither.test(15)); // true
System.out.println(matchEither.test(13)); // false
```

Business example: accept candidates if they achieve a very high score **or** have extensive years of experience:

```java
Predicate<Candidate> excellent = c -> c.score() >= 95;
Predicate<Candidate> veryExperienced =
    c -> c.yearsExperience() >= 8;

Predicate<Candidate> specialTrack =
    excellent.or(veryExperienced);
```

This is only **one hypothetical rule branch**. If the screen requires "available **and** (high score **or** extensive experience)," compose explicitly:

```java
Predicate<Candidate> eligible =
    Candidate::available;

Predicate<Candidate> finalRule =
    eligible.and(excellent.or(veryExperienced));
```

Do not accidentally write `eligible.and(excellent).or(veryExperienced)`, because that lets very experienced candidates pass even when `available=false`.

## 7. `negate`: Inverting a Condition

`Predicate.negate()` returns a predicate with the opposite logical truth value:

```java
Predicate<String> blank = String::isBlank;
Predicate<String> notBlank = blank.negate();

System.out.println(notBlank.test("Java")); // true
System.out.println(notBlank.test("   "));  // false
```

Example checking a skill not in a restricted list:

```java
Predicate<Candidate> inactive =
    c -> !c.available();

Predicate<Candidate> active =
    inactive.negate();
```

### De Morgan's Laws

For pure boolean predicates:

\[
\neg(p\land q)\equiv(\neg p)\lor(\neg q)
\]

and:

\[
\neg(p\lor q)\equiv(\neg p)\land(\neg q).
\]

```java
Predicate<Integer> p = n -> n > 0;
Predicate<Integer> q = n -> n % 2 == 0;

Predicate<Integer> left =
    p.and(q).negate();

Predicate<Integer> right =
    p.negate().or(q.negate());
```

Both predicates yield the exact same boolean value on every integer. This makes a great property-based test.

### Do Not Confuse Negation with Missing-Data Handling

If `Candidate` or `skills` is null, `negate` does not turn invalid data into a valid value. Establish domain invariants and null policies **before** composing predicates.

## 8. Parentheses Rules: Expressing Business Intent Accurately

Consider three conditions:

- `a`: currently available.
- `b`: score at least 90.
- `c`: at least 8 years of experience.

The following two rules **are different**:

\[
a\land(b\lor c)
\]

and:

\[
(a\land b)\lor c.
\]

| available | score≥90 | years≥8 | `a AND (b OR c)` | `(a AND b) OR c` |
| --- | --- | --- | --- | --- |
| false | false | true | false | true |
| true | false | true | true | true |
| true | true | false | true | true |
| false | true | false | false | false |

The first row exposes the difference: the second rule admits an unavailable candidate as long as they have high experience.

In code, treat parentheses as a **tool to document business decisions**, not merely syntax for the compiler:

```java
Predicate<Candidate> available =
    Candidate::available;

Predicate<Candidate> highScore =
    c -> c.score() >= 90;

Predicate<Candidate> senior =
    c -> c.yearsExperience() >= 8;

Predicate<Candidate> correct =
    available.and(highScore.or(senior));
```

**Practical tip:** write the business rule in plain prose first, then translate it into a logical formula before chaining `and/or`.

## 9. Short-Circuiting: Trailing Conditions May Not Execute

Java specifies `Predicate.and` and `Predicate.or` with **short-circuit evaluation**:

- For `p.and(q)`: if `p` returns `false`, `q` is not evaluated.
- For `p.or(q)`: if `p` returns `true`, `q` is not evaluated.

```java
import java.util.function.Predicate;

Predicate<Integer> nonZero = n -> n != 0;
Predicate<Integer> reciprocalPositive =
    n -> 10 / n > 0;

Predicate<Integer> safe =
    nonZero.and(reciprocalPositive);

System.out.println(safe.test(0)); // false; no division by zero.
```

However, calling predicates with exceptions or side effects means **reordering conditions can change observable behavior**, even when boolean formulas are equivalent over valid inputs.

### Do Not Use Side Effects to "Monitor" Filtering

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

Predicate<Integer> counted = n -> {
    calls.incrementAndGet();
    return n > 0;
};
```

If `counted` sits after an `and` or `or`, its invocation count depends on prior branches. It is no longer a pure predicate and is unreliable for mandatory auditing or counting.

**Rule:** place cheap, selective predicates first **when permitted by business semantics**; separate I/O and logging from predicates, and never rely on every condition being invoked.

## 10. Predicate Factories: Parameterizing Conditions via Inputs

Instead of hard-coding fixed predicates, write functions accepting **policy parameters**:

```java
import java.util.function.Predicate;

static Predicate<Candidate> minScore(int min) {
    if (min < 0 || min > 100) {
        throw new IllegalArgumentException("Invalid minScore");
    }
    return candidate -> candidate.score() >= min;
}

static Predicate<Candidate> minExperience(int years) {
    if (years < 0) {
        throw new IllegalArgumentException("Negative years");
    }
    return candidate ->
        candidate.yearsExperience() >= years;
}
```

Each call produces behavior bound to **validated criteria values**. Capturing a primitive like `int min` does not make the callback impure; the captured data is part of the transformation's configuration.

### Skill Matching: All or Any?

Assume `Candidate.skills` is an immutable, lowercase-normalized `Set<String>`:

```java
import java.util.Set;
import java.util.function.Predicate;

static Predicate<Candidate> hasAllSkills(
        Set<String> required) {
    Set<String> stable = Set.copyOf(required);

    return candidate ->
        candidate.skills().containsAll(stable);
}
```

The `containsAll` rule means **having every required skill**.

If the requirement is "having **at least one** skill in the list," use:

```java
static Predicate<Candidate> hasAnySkill(
        Set<String> requested) {
    Set<String> stable = Set.copyOf(requested);

    return candidate -> stable.stream()
        .anyMatch(candidate.skills()::contains);
}
```

With an empty `requested` set:

- `containsAll(empty)` returns `true`: zero skills are required.
- `anyMatch` on an empty Stream returns `false`: zero skills match the request.

These are two distinct contracts. Never swap them merely because an output "looks like skill filtering."

## 11. Protecting Factory Functions from Mutable References

A factory written like this has a flaw:

```java
import java.util.List;
import java.util.function.Predicate;

static Predicate<String> matchesAnyPrefix(
        List<String> prefixes) {
    return text -> prefixes.stream().anyMatch(text::startsWith);
}
```

`prefixes` can be mutated by the caller after creating the predicate. Given the same `text`, results can change even though the caller expects a fixed rule.

Snapshot approach:

```java
static Predicate<String> matchesAnyPrefix(
        List<String> prefixes) {
    List<String> stable = List.copyOf(prefixes);

    return text -> stable.stream().anyMatch(text::startsWith);
}
```

`List.copyOf` snapshots the structure; because `String` is immutable, the prefix list is stable by value. If elements were mutable beans, you would have to deep-copy or extract the needed fields before capturing.

### The Cost of Immutability

Copying a large list has a cost and adds allocations. For small criteria reused across many records, this cost is typically manageable; for huge datasets, evaluate ownership and measure the workload. Never retain a mutable alias just to save one copy and make results depend on external state.

## 12. Optional Criteria: Building from an Always-True Predicate

A search screen often has optional fields left blank by the user. You can start from `candidate -> true` and compose active criteria:

```java
import java.util.function.Predicate;

static Predicate<Candidate> buildFilter(
        Integer minimumScore,
        Integer minimumExperience,
        Boolean availableOnly) {

    Predicate<Candidate> combined = c -> true;

    if (minimumScore != null) {
        combined = combined.and(minScore(minimumScore));
    }
    if (minimumExperience != null) {
        combined = combined.and(
            minExperience(minimumExperience)
        );
    }
    if (Boolean.TRUE.equals(availableOnly)) {
        combined = combined.and(Candidate::available);
    }

    return combined;
}
```

This illustrates **optional criteria at the boundary**. In a larger domain design, wrap loose parameters into a validated `SearchCriteria` record to avoid mixing nulls, blanks, and defaults.

Note that the `combined = ...` assignments reassign a **local variable holding the predicate**; they do not mutate any candidate. Once `buildFilter` returns, the predicate reads only immutable captured data and acts as a pure transformation over stable candidates.

## 13. `Comparator<T>`: Defining Meaningful Ordering

`Comparator<T>` returns:

- A negative number if the left object **comes before** the right object.
- `0` if both objects are **equal in sort order**.
- A positive number if the left object **comes after** the right object.

Ascending integer comparison example:

```java
import java.util.Comparator;

Comparator<Integer> ascending =
    Integer::compare;

System.out.println(ascending.compare(2, 5) < 0); // true
System.out.println(ascending.compare(5, 2) > 0); // true
System.out.println(ascending.compare(2, 2));     // 0
```

For candidates, comparing scores ascending:

```java
Comparator<Candidate> byScoreAsc =
    Comparator.comparingInt(Candidate::score);
```

Use `comparingInt` when the key is primitive `int` to avoid boxing overhead compared to generic `Comparator.comparing(Candidate::score)`.

### `Comparator` Is Not a Filter

`Predicate` decides **whether to keep or drop** an element. `Comparator` decides **relative order** between two retained elements. Do not use a comparator to reject invalid data; validate and filter first.

## 14. `reversed()`: Inverting a Comparator

To put highest scores first:

```java
import java.util.Comparator;

Comparator<Candidate> byScoreDesc =
    Comparator.comparingInt(Candidate::score)
        .reversed();
```

Note: `reversed()` flips **the entire current comparator** it is called on.

### A Very Common Trap

```java
Comparator<Candidate> wrong =
    Comparator.comparingInt(Candidate::score)
        .reversed()
        .thenComparingInt(Candidate::yearsExperience)
        .reversed();
```

The trailing `.reversed()` inverts **the entire composed chain**, not just the `yearsExperience` criterion.

What the author likely wanted is descending score **and** descending experience. Invert each sub-comparator individually:

```java
Comparator<Candidate> byScoreThenYears =
    Comparator.comparingInt(Candidate::score)
        .reversed()
        .thenComparing(
            Comparator.comparingInt(Candidate::yearsExperience)
                .reversed()
        );
```

**Tip:** read `.reversed()` as "invert the whole comparator built so far," not "invert the field I just wrote."

## 15. `thenComparing`: Multi-Level Priority Ordering

If two candidates tie on score, use experience to rank them. If still tied, use name.

```java
import java.util.Comparator;

Comparator<Candidate> order =
    Comparator.comparingInt(Candidate::score)
        .reversed()
        .thenComparing(
            Comparator.comparingInt(Candidate::yearsExperience)
                .reversed()
        )
        .thenComparing(
            Candidate::name,
            String.CASE_INSENSITIVE_ORDER
        );
```

`thenComparing` evaluates the next criterion **only when the preceding criterion returns 0**.

This is a *lexicographic ordering* over keys, not a weighted sum. Do not combine score and experience into one numeric formula unless the business **explicitly** defines a composite scoring formula.

### Why Not Sum Keys Into a "Priority Score"?

```java
// Do not replace a criterion chain with an ad-hoc formula:
// int priority = candidate.score() * 100
//              + candidate.yearsExperience();
```

If experience has a wide range or weights are undefined, that formula can let someone with high experience and a lower score leapfrog a higher-scoring candidate. It can also overflow. `thenComparing` expresses **primary priority followed by secondary priority** accurately.

## 16. Final Tie-Breaker for Predictable Results

If two candidates match in score, experience, and case-insensitive name, the comparator above returns `0`.

That **does not mean the two candidates are the same entity**. For display lists or pagination, include a final tie-breaker on a unique key:

```java
Comparator<Candidate> stableOrder =
    Comparator.comparingInt(Candidate::score)
        .reversed()
        .thenComparing(
            Comparator.comparingInt(Candidate::yearsExperience)
                .reversed()
        )
        .thenComparing(
            Candidate::name,
            String.CASE_INSENSITIVE_ORDER
        )
        .thenComparingLong(Candidate::id);
```

`id` is assumed positive and domain-unique. Thus two candidates with different IDs receive a deterministic order even when every other field ties.

### `Comparator.compare(a,b)==0` vs. `a.equals(b)`

The two checks do not necessarily have the same meaning:

- `compare==0`: equal **with respect to the keys used by the comparator**.
- `equals`: equal **under the type's equality definition**.

A comparator inconsistent with `equals` can still be valid in many contexts, yet inside a `TreeSet`/`TreeMap`, two objects comparing as `0` may be collapsed as a single key. If all candidates must be preserved, an ID tie-breaker is crucial.

## 17. Comparator Laws to Verify

A valid comparator must form a consistent **ordering relation**, especially when used with `sorted` or ordered data structures.

### Sign Symmetry

For all valid `a,b`:

\[
sgn(compare(a,b))=-sgn(compare(b,a)).
\]

Exact return values of `-1` or `1` are not required; only opposite **signs** are required.

### Transitivity

If `a` precedes `b`, and `b` precedes `c`, then `a` must precede `c`. Same for succeeding relations.

### Consistency with Equivalence

If `compare(a,b)==0`, then the sign of comparing `a` with any `z` must match the sign of comparing `b` with `z`, per the Comparator contract.

### Reflexivity

`compare(a,a)==0` for any valid element.

### Independence from External State

If a comparator reads a clock, mutable cache, or counter that alters outcomes, ordering can become inconsistent **mid-way through a single `sorted` call**.

A solid comparator is built from **immutable keys, standard comparisons, and pure key extractors**. Never write a comparator that mutates candidates or counters used in later comparisons.

## 18. Do Not Use Subtraction to Write Numeric Comparators

This looks concise:

```java
Comparator<Integer> unsafe = (a, b) -> a - b;
```

However, `int` subtraction can **overflow**, flipping the result's sign:

```java
int a = Integer.MAX_VALUE;
int b = -1;

int difference = a - b;

System.out.println(difference); // -2147483648
// a is greater than b, yet difference is negative.
```

Instead use:

```java
Comparator<Integer> correct = Integer::compare;

// Or when comparing objects by an int field:
Comparator<Candidate> byScore =
    Comparator.comparingInt(Candidate::score);
```

For `long`, use `Long.compare` or `comparingLong`. For `double`, use `Double.compare` and understand its rules for `NaN`, infinities, and `-0.0` if allowed by the domain.

### Never Conclude "Current Values Are Small, So Subtraction Is Safe"

Scores `0..100` in this example will not overflow when subtracted, yet a comparator may later be reused for timestamps, monetary amounts, or large IDs. Dedicated comparison APIs express **ordering intent** and avoid hidden domain-range assumptions.

## 19. Nulls and Missing Data Must Have Explicit Policies

If name or score can be absent, decide whether **missing data is rejected, filtered out, or sorted first/last**.

```java
import java.util.Comparator;

Comparator<String> namesWithNullLast =
    Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER);

System.out.println(
    namesWithNullLast.compare(null, "An") > 0
); // true
```

`Comparator.nullsFirst` and `nullsLast` are sorting tools, not **data validation**. If a name is mandatory, the `Candidate` constructor should reject null immediately.

### Nulls and Predicates

```java
import java.util.Objects;
import java.util.function.Predicate;

Predicate<String> hasText =
    Objects::nonNull;

Predicate<String> notBlank =
    hasText.and(s -> !s.isBlank());
```

Thanks to short-circuiting, `notBlank.test(null)` returns `false` without invoking `isBlank`. Still, if null indicates bad input, silently filtering it out can mask bugs; define the policy at the **data boundary**.

### Unknown Data Differs from a Low Score

Do not convert missing values to `0` if `0` is a meaningful real value. For missing data, consider `Optional`/`Result` or a dedicated classification rather than mixing absence with valid scores.

## 20. String Normalization and Locale: Never Rely on Defaults

Skill filters often need to treat `"JAVA"`, `" Java "`, and `"java"` as the same tag.

```java
import java.util.Locale;

static String normalizeSkill(String raw) {
    if (raw == null || raw.isBlank()) {
        throw new IllegalArgumentException("Blank skill");
    }
    return raw.strip().toLowerCase(Locale.ROOT);
}
```

`Locale.ROOT` makes skill normalization deterministic by explicitly picking a locale. Still, lowercasing **does not strip Vietnamese diacritics** and does not solve all language-specific Unicode case-folding nuances.

### Human Names Should Not Necessarily Be Normalized Like Skill Tags

`String.CASE_INSENSITIVE_ORDER` is handy to illustrate case-insensitive ordering, yet **it is not natural collation for every language**. When sorting names by Vietnamese rules or another specific locale, use a configured `Collator` and manage instances carefully.

```java
import java.text.Collator;
import java.util.Locale;

Collator vietnamese = Collator.getInstance(
    Locale.forLanguageTag("vi-VN")
);

int comparison = vietnamese.compare("An", "Ánh");
```

`Collator` carries configuration and internal state; do not blindly share one mutable instance across multiple threads without checking its thread-safety contract. Comparison results can depend on environment locale rules and Unicode data versions. For stable pagination, define a consistent policy and a final tie-breaker such as ID.

### Lab Policy

To keep the example self-contained and reproducible, this lab uses `String.CASE_INSENSITIVE_ORDER` followed by ascending `id`. In a real product, swap the name comparator for a tested locale policy when required.

## 21. Sorting Without Mutating the Source

In-place sorting:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

List<Integer> numbers =
    new ArrayList<>(List.of(3, 1, 2));

numbers.sort(Comparator.naturalOrder());

System.out.println(numbers); // [1, 2, 3]
```

`List.sort` mutates the List itself. If that List is shared, other callers see its order change.

Producing a new result:

```java
List<Integer> original = List.of(3, 1, 2);

List<Integer> sorted = original.stream()
    .sorted()
    .toList(); // Java 16+.

System.out.println(original); // [3, 1, 2]
System.out.println(sorted);   // [1, 2, 3]
```

`Stream.sorted` yields elements in sorted order, and `toList` produces an unmodifiable result List. However, if the elements are **mutable objects**, keeping the same references does not make those objects immutable.

### Stable Sort

For a Stream with encounter order, `Stream.sorted` is specified to be stable: elements comparing as `0` preserve their relative input order. Yet if the source **lacks encounter order** or a database query does not guarantee order, never rely on stability for reproducible pagination.

**An ID tie-breaker** establishes a deterministic order for records that tie on all other keys, provided IDs are unique and data is stable. That differs from sort algorithm stability itself.

## 22. Combining Filter and Sort in a Stream

A standard pipeline:

```java
List<Candidate> selected = source.stream()
    .filter(filter)
    .sorted(order)
    .toList();
```

Where:

- `source` is a stably held input collection.
- `filter` is the composed predicate.
- `order` is the multi-level comparator.
- `toList()` is the terminal operation triggering the pipeline and building the result.

### Why Typically Filter First, Sort Second?

Suppose there are \(n\) elements and \(k\) pass the filter, with \(k \le n\). Sorting only \(k\) elements is generally cheaper than sorting all \(n\) elements and filtering afterward.

In typical cost terms, comparison sorting takes around \(O(k\log k)\) comparisons, though actual runtime depends on data distribution and comparator cost. Do not treat Big-O bounds as a concrete performance guarantee across every JVM.

### When Cannot Pipeline Order Be Arbitrarily Changed?

```java
source.stream()
    .filter(filter)
    .sorted(order)
    .limit(10)
    .toList();
```

Taking the **top 10 ranked matches** differs from:

```java
source.stream()
    .limit(10)
    .filter(filter)
    .sorted(order)
    .toList();
```

The second version inspects only the **first 10 source records**, potentially missing better candidates further down. This is a **business semantics** difference, not just performance.

## 23. Complete Java 17+ Program

Now assemble every concept into a standalone program. Create a file named `CandidateSearchLab.java` using Java 17+.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.function.Predicate;

public class CandidateSearchLab {

    // Normalize skill data at the boundary.
    static Set<String> normalizeSkills(Set<String> raw) {
        Objects.requireNonNull(raw, "skills");

        Set<String> normalized = new HashSet<>();
        for (String skill : raw) {
            if (skill == null || skill.isBlank()) {
                throw new IllegalArgumentException("Blank skill");
            }
            normalized.add(
                skill.strip().toLowerCase(Locale.ROOT)
            );
        }
        return Set.copyOf(normalized);
    }

    record Candidate(
            long id,
            String name,
            int score,
            int yearsExperience,
            boolean available,
            Set<String> skills) {

        Candidate {
            if (id <= 0 || score < 0 || score > 100
                    || yearsExperience < 0) {
                throw new IllegalArgumentException(
                    "Invalid numeric field"
                );
            }

            name = Objects.requireNonNull(name, "name").strip();
            if (name.isEmpty()) {
                throw new IllegalArgumentException("Blank name");
            }

            skills = normalizeSkills(skills);
        }
    }

    record SearchCriteria(
            int minScore,
            int minYears,
            boolean availableOnly,
            Set<String> requiredSkills,
            String nameContains) {

        SearchCriteria {
            if (minScore < 0 || minScore > 100 || minYears < 0) {
                throw new IllegalArgumentException(
                    "Invalid search threshold"
                );
            }

            requiredSkills = normalizeSkills(requiredSkills);

            nameContains = Objects
                .requireNonNull(nameContains, "nameContains")
                .strip()
                .toLowerCase(Locale.ROOT);
        }
    }

    static Predicate<Candidate> buildFilter(
            SearchCriteria criteria) {
        Objects.requireNonNull(criteria, "criteria");

        Predicate<Candidate> result =
            c -> c.score() >= criteria.minScore();

        result = result.and(
            c -> c.yearsExperience() >= criteria.minYears()
        );

        if (criteria.availableOnly()) {
            result = result.and(Candidate::available);
        }

        if (!criteria.requiredSkills().isEmpty()) {
            Set<String> required = criteria.requiredSkills();
            result = result.and(
                c -> c.skills().containsAll(required)
            );
        }

        if (!criteria.nameContains().isEmpty()) {
            String keyword = criteria.nameContains();
            result = result.and(
                c -> c.name()
                    .toLowerCase(Locale.ROOT)
                    .contains(keyword)
            );
        }

        return result;
    }

    static Comparator<Candidate> rankingOrder() {
        return Comparator.comparingInt(Candidate::score)
            .reversed()
            .thenComparing(
                Comparator.comparingInt(
                    Candidate::yearsExperience
                ).reversed()
            )
            .thenComparing(
                Candidate::name,
                String.CASE_INSENSITIVE_ORDER
            )
            .thenComparingLong(Candidate::id);
    }

    static List<Candidate> search(
            List<Candidate> source,
            SearchCriteria criteria) {
        Objects.requireNonNull(source, "source");

        Predicate<Candidate> predicate =
            buildFilter(criteria);

        Comparator<Candidate> comparator =
            rankingOrder();

        return source.stream()
            .filter(predicate)
            .sorted(comparator)
            .toList();
    }

    static List<Candidate> sampleData() {
        return List.of(
            new Candidate(
                1, "An", 92, 4, true,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                2, "Binh", 92, 7, true,
                Set.of("JAVA", "SQL", "AWS")
            ),
            new Candidate(
                3, "Chi", 85, 5, true,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                4, "Dung", 96, 8, false,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                5, "Ha", 95, 3, true,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                6, "Hoa", 92, 7, true,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                7, "Khanh", 98, 6, true,
                Set.of("JAVA", "SQL")
            ),
            new Candidate(
                8, "binh", 92, 7, true,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                9, "Lam", 99, 9, true,
                Set.of("Python", "SQL")
            )
        );
    }

    public static void main(String[] args) {
        List<Candidate> source = sampleData();

        SearchCriteria query = new SearchCriteria(
            90, 4, true,
            Set.of("JaVa", "Sql"),
            ""
        );

        List<Candidate> found = search(source, query);

        for (Candidate c : found) {
            System.out.printf(
                "%d | %s | %d | %d%n",
                c.id(),
                c.name(),
                c.score(),
                c.yearsExperience()
            );
        }

        System.out.println("Source size = " + source.size());
        System.out.println("Found size = " + found.size());
    }
}
```

### Key Characteristics

1. `Candidate` is value-immutable: primitive/`String` fields and a normalized/snapshotted `Set<String>`.
2. `SearchCriteria` is a **query value**, not a bean with setters that could mutate during search.
3. `buildFilter` composes conditions with `and`; unrequested criteria do not enter the filter.
4. `rankingOrder` applies four priority levels and breaks ties by ID.
5. `search` mutates neither the source List nor any Candidate; it returns a new List via `Stream.toList`.
6. Lambdas read only validated values; no DB, clock, random, or logger calls inside `filter`/`sorted`.
7. The program avoids `parallelStream` to prevent unnecessary overhead and to avoid implying parallel is always better by default.

The record compact constructors reassign the `name`/`skills`/`requiredSkills` parameters to store normalized values in the record components. This is standard Java record syntax, not mutating an already-constructed record.

## 24. Hand-Tracing the Expected Result

Given the query:

```text
minScore       = 90
minYears       = 4
availableOnly  = true
requiredSkills = {java, sql}
nameContains   = ""   (no name filter applied)
```

After filtering:

| ID | Name | Score | Years | Passes Filter? | Reason |
| --- | --- | ---: | ---: | --- | --- |
| 1 | An | 92 | 4 | Yes | Meets all criteria |
| 2 | Binh | 92 | 7 | Yes | Meets all criteria |
| 3 | Chi | 85 | 5 | No | Score below 90 |
| 4 | Dung | 96 | 8 | No | Not available |
| 5 | Ha | 95 | 3 | No | Experience under 4 |
| 6 | Hoa | 92 | 7 | Yes | Meets all criteria |
| 7 | Khanh | 98 | 6 | Yes | Meets all criteria |
| 8 | binh | 92 | 7 | Yes | Meets all criteria |
| 9 | Lam | 99 | 9 | No | Missing java skill |

After sorting by descending score, descending experience, ascending case-insensitive name, and ascending ID:

```text
7 | Khanh | 98 | 6
2 | Binh | 92 | 7
8 | binh | 92 | 7
6 | Hoa | 92 | 7
1 | An | 92 | 4

Source size = 9
Found size = 5
```

Explanation:

- `Khanh` has score 98 so ranks first despite 6 years of experience.
- The 92-score group is ordered by experience; `An` has only 4 years so follows the three 7-year candidates.
- Within the 92-score, 7-year group, `Binh` and `binh` tie under the case-insensitive comparator; ID 2 precedes ID 8.
- `Hoa` follows the Binh group alphabetically by name.
- `Lam` has score 99 and 9 years experience, yet lacks `java`, so is **excluded**. Filtering happens before ranking.

### Experiments to Try

- Change `minYears` to `3`: `Ha` passes and ranks right after `Khanh` by score.
- Change `availableOnly` to `false`: `Dung` passes and ranks between `Khanh` (98) and the 92 group.
- Change `nameContains` to `"BI"`: only names containing `"bi"` under ROOT lowercasing remain, keeping other criteria intact.
- Change `requiredSkills` to `Set.of("Python")`: predict whether the list is empty or not based on all criteria.

## 25. JUnit 5 Test Suite for the Pipeline

JUnit 5 is a testing library **external to Java SE**. The example below assumes `CandidateSearchLab` and the test file share the same package; when integrating into a project, organize source/test directories and adjust visibility accordingly.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Comparator;
import java.util.List;
import java.util.Set;

import org.junit.jupiter.api.Test;

class CandidateSearchLabTest {

    @Test
    void filtersAndSortsByAllCriteria() {
        var query = new CandidateSearchLab.SearchCriteria(
            90, 4, true,
            Set.of("JAVA", "sql"),
            ""
        );

        List<Long> actualIds = CandidateSearchLab.search(
                CandidateSearchLab.sampleData(),
                query
            ).stream()
            .map(CandidateSearchLab.Candidate::id)
            .toList();

        assertEquals(
            List.of(7L, 2L, 8L, 6L, 1L),
            actualIds
        );
    }

    @Test
    void queryDoesNotMutateSource() {
        List<CandidateSearchLab.Candidate> original =
            CandidateSearchLab.sampleData();

        List<CandidateSearchLab.Candidate> before =
            List.copyOf(original);

        var query = new CandidateSearchLab.SearchCriteria(
            0, 0, false, Set.of(), ""
        );

        List<CandidateSearchLab.Candidate> selected =
            CandidateSearchLab.search(original, query);

        assertEquals(before, original);
        assertEquals(9, selected.size());
        assertThrows(
            UnsupportedOperationException.class,
            () -> selected.clear()
        );
    }

    @Test
    void allSkillsAreRequired() {
        var query = new CandidateSearchLab.SearchCriteria(
            0, 0, false,
            Set.of("java", "python"),
            ""
        );

        assertTrue(
            CandidateSearchLab.search(
                CandidateSearchLab.sampleData(),
                query
            ).isEmpty()
        );
    }

    @Test
    void orGroupStillRequiresAvailability() {
        var dung = new CandidateSearchLab.Candidate(
            4L, "Dung", 96, 8, false, Set.of("java")
        );
        var lam = new CandidateSearchLab.Candidate(
            9L, "Lam", 99, 9, true, Set.of("python")
        );

        java.util.function.Predicate<CandidateSearchLab.Candidate>
            available = CandidateSearchLab.Candidate::available;
        java.util.function.Predicate<CandidateSearchLab.Candidate>
            highScore = c -> c.score() >= 95;
        java.util.function.Predicate<CandidateSearchLab.Candidate>
            senior = c -> c.yearsExperience() >= 8;

        var rule = available.and(highScore.or(senior));

        assertFalse(rule.test(dung));
        assertTrue(rule.test(lam));
        assertTrue(rule.negate().test(dung));
    }

    @Test
    void namesIgnoringCaseUseIdAsTieBreaker() {
        var left = new CandidateSearchLab.Candidate(
            2L, "Binh", 92, 7, true, Set.of("java")
        );
        var right = new CandidateSearchLab.Candidate(
            8L, "binh", 92, 7, true, Set.of("java")
        );

        Comparator<CandidateSearchLab.Candidate> order =
            CandidateSearchLab.rankingOrder();

        assertTrue(order.compare(left, right) < 0);
        assertTrue(order.compare(right, left) > 0);
        assertEquals(0, order.compare(left, left));
    }

    @Test
    void criteriaRejectInvalidThresholds() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new CandidateSearchLab.SearchCriteria(
                101, 0, true, Set.of(), ""
            )
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new CandidateSearchLab.SearchCriteria(
                50, -1, true, Set.of(), ""
            )
        );
    }
}
```

These tests verify **business outcomes**, **tie-breaking order**, **source immutability**, and **validation**. They are not proof of all possible behaviors in a concurrent or inconsistent-data system.

## 26. Property-Based Testing for Predicate and Comparator

Alongside example tests, we can verify **relations that must hold for all valid inputs**.

### Laws for Predicate

For pure predicates `p`, `q`:

\[
p.and(x\mapsto true)\equiv p
\]

\[
p.or(x\mapsto false)\equiv p
\]

\[
p.negate().negate()\equiv p.
\]

A simple JUnit test:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.function.Predicate;
import org.junit.jupiter.api.Test;

class PredicateLawTest {
    @Test
    void identityAndDoubleNegation() {
        Predicate<Integer> positive = n -> n > 0;

        for (int n = -100; n <= 100; n++) {
            assertEquals(
                positive.test(n),
                positive.and(x -> true).test(n)
            );
            assertEquals(
                positive.test(n),
                positive.or(x -> false).test(n)
            );
            assertEquals(
                positive.test(n),
                positive.negate().negate().test(n)
            );
        }
    }
}
```

This is a **law test over a finite domain**, not a mathematical proof for every value. With jqwik or another property-based testing library, you can also generate boundary values and shrink counterexamples.

### Laws for Comparator

To avoid overflow when flipping the sign of `compare`, use `Integer.signum` rather than `-compare(a,b)`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Comparator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ComparatorLawTest {
    @Test
    void signSymmetryAndReflexivity() {
        List<CandidateSearchLab.Candidate> cases =
            CandidateSearchLab.sampleData();

        Comparator<CandidateSearchLab.Candidate> order =
            CandidateSearchLab.rankingOrder();

        for (var a : cases) {
            assertEquals(0, order.compare(a, a));

            for (var b : cases) {
                assertEquals(
                    Integer.signum(order.compare(a, b)),
                    -Integer.signum(order.compare(b, a))
                );
            }
        }
    }

    @Test
    void orderIsTransitiveForSample() {
        var cases = CandidateSearchLab.sampleData();
        var order = CandidateSearchLab.rankingOrder();

        for (var a : cases) {
            for (var b : cases) {
                for (var c : cases) {
                    if (order.compare(a, b) <= 0
                            && order.compare(b, c) <= 0) {
                        assertTrue(
                            order.compare(a, c) <= 0
                        );
                    }
                }
            }
        }
    }
}
```

The transitivity test iterates all triples on a small dataset; on larger sets, use generators and bound sizes so tests do not accidentally scale as \(O(n^3)\).

## 27. Designing Dynamic Sorting Without Accepting Arbitrary Client Comparators

A search UI often lets users choose:

- Highest score first.
- Most experience first.
- Name A–Z.

Never accept **expression strings** or arbitrary client field names for execution. Instead, define an enum of permitted modes:

```java
enum SortMode {
    SCORE_DESC,
    EXPERIENCE_DESC,
    NAME_ASC
}
```

Factory function:

```java
static Comparator<Candidate> sortFor(SortMode mode) {
    return switch (mode) {
        case SCORE_DESC ->
            Comparator.comparingInt(Candidate::score)
                .reversed()
                .thenComparingLong(Candidate::id);

        case EXPERIENCE_DESC ->
            Comparator.comparingInt(
                    Candidate::yearsExperience
                )
                .reversed()
                .thenComparingLong(Candidate::id);

        case NAME_ASC ->
            Comparator.comparing(
                    Candidate::name,
                    String.CASE_INSENSITIVE_ORDER
                )
                .thenComparingLong(Candidate::id);
    };
}
```

These snippets assume `Candidate` is defined in the enclosing class/context of the factory. Inside `CandidateSearchLab`, you can place the enum and `sortFor` as static/nested members of that class.

**Strength:** ranking criteria become a typed set of choices; each mode can have dedicated tests. Avoid building comparators via reflection or arbitrary field access from unvalidated HTTP parameters.

### Changing Sort Policy Changes the Contract

If the API is paginated, switching from `SCORE_DESC` to `NAME_ASC` alters record positions. Pagination tokens, cursors, or cached results must be bound to the **sort/filter policy** to avoid returning duplicates or skipping records.

## 28. Never Confuse Default Order with Contracted Order

Several data sources **have no guaranteed ordering**:

- `HashSet` or `HashMap.values()` provide no business encounter order.
- SQL without `ORDER BY` guarantees no row ordering.
- A paginated API can shift order if records update between page fetches.
- `parallelStream().findAny()` may return any matching element.

If a screen requires stable ordering, declare a **complete Comparator** and define when the data snapshot is taken. In a database, put `ORDER BY` with a unique tie-breaker directly in the query; sorting in Java **only after the database fetched an unordered page** means that page may already have missed higher-ranking records.

### Stable Sorting Does Not Solve Mutating Data

Even when `score desc, id asc` is deterministic over a fixed input set, results shift when candidate scores or availability change. Accurate pagination in mutable systems may require snapshots/versions or cursor contracts.

## 29. Optimizing Filter and Sort on Real Data

Suppose the source has \(n\) elements and filtering retains \(k\). For cheap pure predicates, `filter → sorted` is usually sensible because it shrinks the dataset to sort.

Still, there are trade-offs:

1. **Predicate cost:** checking `skills.containsAll` has a different cost than comparing an `int`.
2. **Comparator cost:** a comparator computing expensive keys is invoked repeatedly during sorting.
3. **Materialization:** `Stream.toList` stores the resulting elements.
4. **Memory:** `sorted` buffers elements to arrange them, potentially allocating a large buffer.
5. **Concurrency:** callbacks with shared state or external getters can break consistency.
6. **SQL pushdown:** on very large sources, filtering/sorting in the DB may outperform loading all candidates into Java.
7. **Top-K:** when only the top few matches are needed, a heap or `LIMIT` query can avoid a full sort.

Never optimize by dropping the tie-breaker or making the comparator inconsistent; preserve the contract first, then measure.

### How Many Times Should an Expensive Sort Key Be Computed?

```java
// Can be expensive if normalizeName runs inside every compare:
Comparator<Candidate> expensive =
    Comparator.comparing(
        c -> normalizeName(c.name())
    );
```

If `normalizeName` is pure yet costly, create a **decorated value** holding the normalized key computed once before sorting, then unwrap back to domain values (the *decorate-sort-undecorate* pattern). This trades lower CPU for extra allocation/memory; measure on real workloads.

Never cache keys from a mutable getter without a version/invalidation policy—sort keys can go stale.

## 30. Avoiding Side Effects in Predicate and Comparator

A callback can accidentally break purity:

```java
// Avoid when this is intended as a pure filter:
Predicate<Candidate> eligible = c -> {
    metrics.incrementChecked();
    return c.score() >= 80;
};
```

How many times a predicate runs depends on short-circuiting, terminal operations, processing order, and early pipeline termination.

Similarly:

```java
// Never use a comparator that accesses a stateful service:
Comparator<Candidate> byLiveScore = (a, b) ->
    Integer.compare(
        scoreService.currentScore(a.id()),
        scoreService.currentScore(b.id())
    );
```

The comparator can make repeated network calls, run slowly, throw errors, or observe changing scores between comparisons. Ordering laws break easily.

### Separating Boundaries

```text
Application shell / adapter:
  - load data
  - snapshot scores, skills, and availability
  - normalize and validate

Pure core:
  - buildFilter(criteria)
  - rankingOrder()
  - source.stream().filter(...).sorted(...).toList()

Application shell:
  - record logs/audits per contract
  - paginate/return results
  - persist updates via transactions/versions when needed
```

If calculation needs the freshest data at decision time, redesign the **boundary and transaction**; do not hide DB queries inside a comparator to "stay fresh."

## 31. Refactoring from an Imperative Loop to Small Functions

Initial code:

```java
List<Candidate> results = new ArrayList<>();

for (Candidate c : source) {
    if (c.score() >= 90
            && c.yearsExperience() >= 4
            && c.available()
            && c.skills().contains("java")
            && c.skills().contains("sql")) {
        results.add(c);
    }
}

results.sort(
    // A long comparator with many if branches...
);
```

Nothing is wrong merely because a `for` loop exists. Yet as criteria grow, those two blocks of logic—filtering and sorting—become hard to maintain.

Split into:

```java
SearchCriteria criteria = new SearchCriteria(
    90, 4, true,
    Set.of("java", "sql"),
    ""
);

Predicate<Candidate> predicate =
    buildFilter(criteria);

Comparator<Candidate> order =
    rankingOrder();

List<Candidate> result = source.stream()
    .filter(predicate)
    .sorted(order)
    .toList();
```

Benefits:

- Predicates can be tested independently per criterion.
- Comparators can be tested separately on triples and tie-breakers.
- Changing filter logic does not touch sort order.
- Input data is not mutated in place.
- Simplifies the use case: **fetch data, select, rank, return result**.

Do not turn tiny methods into pointless layers of classes. When there is only one short condition, a direct lambda can suffice; factories make sense when logic is reused or branched.

## 32. Lab Completion Checklist

Before considering the feature done, verify:

- [ ] Do records and criteria **validate inputs**?
- [ ] Are skill sets and collections kept stable after construction?
- [ ] Is it explicit whether `requiredSkills` requires **all** or **at least one**?
- [ ] Does the empty-criteria branch behave sensibly?
- [ ] Do `AND/OR/NOT` groups match business parentheses?
- [ ] Do predicates avoid reading a DB, clock, globals, or mutating candidates?
- [ ] Does the comparator use `comparingInt`/`Long.compare` instead of overflow-prone subtraction?
- [ ] Does every `reversed` invert the exact comparator scope intended?
- [ ] Does `thenComparing` preserve priority levels 1, 2, 3...?
- [ ] Is there a final tie-breaker for records that must be distinguished?
- [ ] Does the comparator satisfy reflexivity, sign symmetry, and transitivity on valid data?
- [ ] Is the source left unmutated when using `Stream.sorted`?
- [ ] Are **empty**, single-item, and multi-tie cases tested?
- [ ] Are case-insensitivity, empty skills, and name queries tested?
- [ ] Are there any false assumptions about `HashMap`/SQL/parallel Stream ordering?
- [ ] Are `limit`/pagination applied **after** accurate filtering and sorting?
- [ ] Has performance been measured on realistic data when candidate counts are large?
- [ ] Are I/O and auditing kept outside the pure pipeline?

## 33. Extension Exercises by Level

### Exercise 1 — Two AND Conditions

Write a predicate keeping integers that are **positive and even**. Predict results for `-2, 0, 3, 4, 6`.

### Exercise 2 — OR with Parentheses

Requirement: candidate is **available** and (**score at least 95** or **experience at least 8 years**). Write the right `and/or` chain.

### Exercise 3 — Negation

Write a predicate rejecting empty or whitespace-only strings, assuming non-null input.

### Exercise 4 — All Skills vs. Any Skill

Given `required={"java","sql"}`, does a candidate with only `{"java"}` pass `containsAll`? Does it pass `anyMatch`?

### Exercise 5 — Reordering Criteria

Change from "score desc → experience desc → name asc" to "experience desc → score desc → name asc." Write the comparator and explain why the result list can change.

### Exercise 6 — The `reversed` Trap

Explain why:

```java
Comparator.comparingInt(Candidate::score)
    .reversed()
    .thenComparingInt(Candidate::yearsExperience)
    .reversed()
```

does not mean "score descending, experience descending."

### Exercise 7 — Subtraction Overflow

Prove `(a,b) -> a-b` is not a safe comparator across all `int` values using a concrete pair of numbers.

### Exercise 8 — Tie-Breaker

Two candidates have case-insensitively equal names, equal scores, and equal experience, but different IDs. Why include `thenComparingLong(Candidate::id)`?

### Exercise 9 — Nulls

If `Candidate.name` can be null, choose one policy—**reject** in constructor or **sort nulls last**—and explain why errors should not happen accidentally inside the comparator.

### Exercise 10 — Comparing Vietnamese Names

When Vietnamese alphabetical order is needed, why might `String.CASE_INSENSITIVE_ORDER` fall short? Describe a design with an explicit locale and tie-breaker.

### Exercise 11 — Filter Then Limit

Explain why `source.stream().limit(10).filter(p).sorted(c)` is not equivalent to `source.stream().filter(p).sorted(c).limit(10)`.

### Exercise 12 — Pure Predicate

A predicate inside `filter` queries a database to check stock. Is it pure? How do you refactor it?

### Exercise 13 — Comparison Laws

Write a test verifying `sign(compare(a,b)) = -sign(compare(b,a))` across pairs of objects.

### Exercise 14 — Effect of Changing `minYears`

On the dataset in `CandidateSearchLab`, lower `minYears` from 4 to 3 while keeping other criteria unchanged. Which ID newly appears and where does it rank?

### Exercise 15 — Dynamic Sort

Add `SortMode.NAME_DESC` to the enum and ensure ID remains an **ascending** tie-breaker, not flipped with name.

### Exercise 16 — Property-Based Testing

Define a property: filtering with `c -> true` preserves the **multiset of elements**, even if order changes when sorted. Why might direct `List` equality fail when sorting is present?

### Exercise 17 — Mutable Data

A predicate factory captures an `ArrayList<String>` from the caller. The caller appends an item after creating the predicate. What is the risk?

### Exercise 18 — Large Query Design

If a database holds a million records but the UI only needs the top 20, should you load every record into Java and sort? What conditions allow pushing filter and sort down to the database?

## 34. Suggested Solutions and Verification Notes

**Exercise 1.** `Predicate<Integer> p = n -> n > 0; p = p.and(n -> n % 2 == 0);`. Passing values are `4` and `6`.

**Exercise 2.** `Predicate<Candidate> p = Candidate::available; Predicate<Candidate> q = c -> c.score()>=95; Predicate<Candidate> r = c -> c.yearsExperience()>=8; Predicate<Candidate> rule = p.and(q.or(r));`. Parentheses keep "available" mandatory.

**Exercise 3.** `Predicate<String> blank = String::isBlank; Predicate<String> useful = blank.negate();`. If input can be null, prepend `Objects::nonNull` or validate upfront.

**Exercise 4.** `containsAll({"java","sql"})` is `false` for a candidate with only `java`. Checking "at least one" via `anyMatch` is `true`. The two criteria are not interchangeable.

**Exercise 5.** Start with `Comparator.comparingInt(Candidate::yearsExperience).reversed()`, then `thenComparing(Comparator.comparingInt(Candidate::score).reversed())`, then `thenComparing(Candidate::name, String.CASE_INSENSITIVE_ORDER)`, then ID. Experience becomes the primary key, changing rankings.

**Exercise 6.** The final `reversed()` applies to the entire composed comparator. To make both criteria descending, invert the experience comparator **inside the argument** to `thenComparing(...)`.

**Exercise 7.** `Integer.MAX_VALUE - (-1)` overflows to negative, even though `MAX_VALUE` is greater than `-1`. Use `Integer.compare`.

**Exercise 8.** A unique ID determines position when all other fields tie. It guarantees reproducible ordering and prevents `TreeSet` from treating two distinct candidates as equal keys when compare returns 0.

**Exercise 9.** If name is required, reject null at the boundary. If null is valid, use `Comparator.nullsLast` on the **name key** and test it. Never let an accidental NPE define policy.

**Exercise 10.** Use a `Collator` configured for `vi-VN` (tuning strength if needed), test against real data, and append ID as tie-breaker. Manage `Collator` instances safely across threads and keep configuration consistent.

**Exercise 11.** Limiting first can exclude top candidates appearing after the first 10 source records; filtering and sorting first selects the true top 10 under the defined criteria and ranking.

**Exercise 12.** A predicate reading a DB depends on external state and performs I/O. Load a snapshot in the adapter/repository within a consistent scope and pass immutable data to the predicate; re-validate required conditions on write.

**Exercise 13.** Loop over pairs `a,b`, comparing `Integer.signum(order.compare(a,b))` with `-Integer.signum(order.compare(b,a))`; add reflexivity and transitivity checks.

**Exercise 14.** `Ha` (ID 5) appears because score is 95, experience is 3, skills include `java,sql`, and available is true. It ranks **after Khanh (98)** and **before the 92-score group**.

**Exercise 15.** Build `Comparator.comparing(Candidate::name, String.CASE_INSENSITIVE_ORDER).reversed().thenComparingLong(Candidate::id)`. Invert only the name comparator before chaining ID.

**Exercise 16.** After filtering with `true`, the set/multiset of elements is unchanged; with `sorted`, the List order can change. To prove all elements are retained, check size and multiset/frequency counts (not just a Set if duplicates exist), or compare against the source sorted by the same comparator.

**Exercise 17.** The factory holds a mutable alias, so the same candidate can give different results after the caller mutates the list. Snapshot the list and any mutable elements before capturing, or enforce immutable ownership.

**Exercise 18.** Usually avoid loading everything just for top 20. Push filter, `ORDER BY`, tie-breaker, and `LIMIT` to the DB when rules are equivalent, data is validated, indexes/query plans exist, and consistency/transaction requirements are met. If a condition can only run in Java, account for cost and pagination semantics carefully.

## 35. End-of-Lesson Self-Assessment Challenge

Solve the following scenario **before reading the hint**.

**Problem:** A product list has `id`, `title`, `priceCents`, `rating`, and `inStock`. Requirements:

- Keep only in-stock products.
- Price between `100_000` and `500_000` cents (inclusive).
- Rating at least 4.
- Keep if `title` contains `"java"` **or** rating is at least 5 (this condition sits inside the overall AND).
- Sort by descending rating, ascending price, ascending case-insensitive title, ascending ID.

**Implementation requirements:** define an immutable model with validation, create four small predicates, compose `and/or` accurately, build the comparator with `thenComparing`, avoid mutating the source, and write at least three tests covering price boundaries, OR grouping, and tie-breaking.

### Hint

```java
Predicate<Product> stocked = Product::inStock;
Predicate<Product> priceRange =
    p -> p.priceCents() >= 100_000L
        && p.priceCents() <= 500_000L;
Predicate<Product> rated = p -> p.rating() >= 4;
Predicate<Product> special =
    p -> p.title().toLowerCase(Locale.ROOT).contains("java")
        || p.rating() >= 5;

Predicate<Product> filter = stocked
    .and(priceRange)
    .and(rated)
    .and(special);

Comparator<Product> order =
    Comparator.comparingInt(Product::rating)
        .reversed()
        .thenComparingLong(Product::priceCents)
        .thenComparing(
            Product::title,
            String.CASE_INSENSITIVE_ORDER
        )
        .thenComparingLong(Product::id);
```

`Product` in this block is **a type you define yourself**; this illustrative logic belongs inside a class with matching imports and records. If the domain allows fractional ratings, pick an appropriate type and comparison policy; never casually truncate `double` to `int`.

Tests should verify that an item with rating 5 that is **out of stock** is still excluded, because `inStock` is mandatory. That is a classic parentheses mistake when writing `A AND B AND C OR D` without explicit grouping.

## 36. Summary

**Composing filter predicates and sort criteria** is a core functional programming practice in Java. With `Predicate<T>`, we build independent rules and compose them with `and`, `or`, and `negate`. With `Comparator<T>`, we build multi-level orderings using `comparingInt`, `reversed`, and `thenComparing`. With `Stream`, we apply `filter` and `sorted` to produce a new list without mutating input data.

Three principles worth remembering:

1. **Correct logic:** group AND/OR per requirements; short-circuiting is evaluation behavior, not a place for mandatory side effects.
2. **Correct ordering:** invert only the intended component comparator, include a tie-breaker to disambiguate results, obey comparator laws, and avoid subtraction overflow.
3. **Correct boundaries:** keep models and criteria stably valued; keep I/O and state mutation out of callbacks; handle snapshots/transactions at the boundary; test both values and ranking laws.

As systems grow, a filter can expand into optional criteria, a comparator can evolve into an enum-backed sort policy, and pipelines can be pushed down to a database for performance. Whether implemented with loops or Streams, **the goal of functional style remains transformations with clear contracts, clean composition, and straightforward verification**.
