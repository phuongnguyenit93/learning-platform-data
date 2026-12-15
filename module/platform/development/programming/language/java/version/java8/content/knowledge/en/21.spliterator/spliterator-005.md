# Spliterator: ORDERED, DISTINCT, SORTED, and NONNULL

**Topic:** Java 8 → Spliterator → ORDERED, DISTINCT, SORTED, and NONNULL.

**Spliterator<T>** (splittable iterator) is an interface for **traversing** and **splitting** elements from a source, typically supporting the Stream API and parallel processing. Alongside **tryAdvance()**, **forEachRemaining()**, and **trySplit()**, it declares a set of **characteristics**: commitments about structure, ordering, and values that the Spliterator will emit.

The four core characteristics in this lesson:

- **ORDERED:** has a defined encounter order for elements.
- **DISTINCT:** no two encountered elements are duplicates under **equals** semantics.
- **SORTED:** elements are encountered in a defined **sort order**; implies **ORDERED**.
- **NONNULL:** every element supplied during traversal is **non-null**.

The constants **Spliterator.ORDERED**, **Spliterator.DISTINCT**, **Spliterator.SORTED**, and **Spliterator.NONNULL** are **int** bit flags, not four Stream methods. They have existed since Java 8 and continue to be supported in modern Java. The standalone examples below compile/run on **Java 17+**.

## 1. How does Spliterator participate in a pipeline?

A **Collection** can supply a Spliterator via **collection.spliterator()**. From there, the Stream framework can traverse sequentially or split into parts for parallel execution.

~~~text
Collection / array / data source
          │
          ▼
     Spliterator<T>
       ├─ characteristics(): learn source commitments
       ├─ tryAdvance(action): fetch one next element
       ├─ forEachRemaining(action): traverse remaining elements
       └─ trySplit(): split off a chunk of work into another Spliterator
          │
          ▼
       Stream pipeline → terminal operation
~~~

**A Spliterator is not a copy of the entire dataset**. It is an access mechanism over part or all of a source's elements. Traversing or splitting a Spliterator changes its remaining element region. Do not reuse the same Spliterator expecting it to start from the beginning; each Spliterator is used for a single traversal/computation.

Characteristic flags are a **contract the Spliterator declares to consumers**, not an automatic per-element data check. If you implement a custom Spliterator and declare an inaccurate flag, Stream may optimize based on that flag and produce wrong results.

## 2. Meaning table for the four characteristics

| Flag | Commitment | Illustrative example | What it does NOT mean |
|---|---|---|---|
| **ORDERED** | Has a defined **encounter order** and traversal/split methods follow that order | List in index order | Elements are sorted ascending, or parallel **forEach** will print in order |
| **DISTINCT** | Encountered elements are unique according to **equals** | Set | Ordered, sorted, or free of nulls |
| **SORTED** | Encounter order follows a defined **Comparator** or natural order | SortedSet/TreeSet | No duplicate values |
| **NONNULL** | Every element passed to action is not **null** | Source guaranteed not to emit null | No duplicates, ordered, or immutable source |

**Guaranteed logical relationships:**

~~~text
SORTED ─────► ORDERED

DISTINCT   : independent of ORDERED/SORTED/NONNULL
NONNULL    : independent of ORDERED/DISTINCT/SORTED
ORDERED    : does not imply SORTED
~~~

Because **SORTED** is an established sort order, a Spliterator declaring **SORTED** **must** also declare **ORDERED**. The converse is false: an ordered list **[3, 1, 2]** is ORDERED even though it is not sorted.

**SORTED does not imply DISTINCT:** the sequence **[1, 1, 2, 3]** is sorted ascending yet contains two equal elements. **DISTINCT does not imply SORTED:** a Set may have no duplicates without committing to ascending order. **DISTINCT does not imply NONNULL:** a Set may contain **one null** and still have no duplicate elements.

## 3. Checking flags via the API

Two common methods:

~~~java
int flags = spliterator.characteristics();

boolean ordered =
        spliterator.hasCharacteristics(Spliterator.ORDERED);

boolean both =
        spliterator.hasCharacteristics(
                Spliterator.ORDERED | Spliterator.DISTINCT);
~~~

This is an **illustrative snippet**: assume variable **spliterator** has type **Spliterator<?>** and **java.util.Spliterator** is imported.

- **characteristics()** returns the characteristics as a combined bit set in an **int**.
- **hasCharacteristics(mask)** returns **true** if **every bit requested in mask** is present, not just one flag.
- Use the **|** operator to combine flags. For instance, **ORDERED | DISTINCT** requires **both** ORDERED and DISTINCT simultaneously.
- You can check directly with **(flags & Spliterator.ORDERED) != 0**, though **hasCharacteristics(...)** is easier to read.
- If a flag is **not declared**, you only know **there is no corresponding commitment**. That **does not prove the actual data violates** that flag.

For example, a list containing only two non-null strings might not declare **NONNULL**. A Spliterator may omit that commitment even when all current elements happen to be valid.

**Do not infer a bitmask by inspecting a few sample elements**. In particular, random data or mutable sources cannot be proved **DISTINCT** or **NONNULL** from just a handful of elements.

## 4. ORDERED — encounter order and the prefix-splitting rule

**ORDERED** asserts that the source has a defined element encounter order.

If a Spliterator reports ORDERED, the API contract requires:

1. **tryAdvance(action)** traverses the next element in order.
2. **forEachRemaining(action)** processes remaining elements in encounter order during that sequential pass.
3. **trySplit()**, if it returns another Spliterator, must split off a **strict prefix** of the remaining elements; elements in the prefix precede the remaining ones in encounter order.

List example:

~~~text
Source:       [10, 20, 30, 40, 50, 60]
ORDERED:       10 → 20 → 30 → 40 → 50 → 60

One valid split:
prefix:       [10, 20, 30]
remainder:                [40, 50, 60]
~~~

**trySplit() does not promise to always split in half**, nor does it promise to always return non-null. It may decline to split due to source, size, traversal timing, or implementation strategy. **ORDERED** only imposes ordering rules when splitting occurs.

### 4.1. ORDERED does not mean sorted

~~~java
List<Integer> values = List.of(3, 1, 2);
Spliterator<Integer> s = values.spliterator();

// s has ORDERED because List has index order.
// There is no basis to infer s has SORTED.
~~~

The sequence **[3, 1, 2]** has a clear positional order, yet is not ascending.

**ORDERED also does not mean every action in a parallel Stream.forEach() is invoked sequentially in order**. A parallel pipeline can process elements across different threads and times. When actions must run in encounter order, use **forEachOrdered(...)**; when you need a list in encounter order, use a terminal operation contracted to preserve order such as **toList()** on an ordered source.

~~~java
// Illustrative snippet with an ordered List source.
List<Integer> result = values.parallelStream()
        .map(x -> x * 10)
        .toList();
// result == [30, 10, 20]
~~~

**map()** does not sort. The result preserves the logical order of the List source, not which thread finished first.

### 4.2. Complete example: trySplit with ORDERED

Save as **OrderedSplitDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Spliterator;

public class OrderedSplitDemo {
    public static void main(String[] args) {
        List<Integer> values = List.of(10, 20, 30, 40, 50, 60);
        Spliterator<Integer> remaining = values.spliterator();

        Spliterator<Integer> prefix = remaining.trySplit();
        List<Integer> merged = new ArrayList<>();

        if (prefix != null) {
            prefix.forEachRemaining(merged::add);
        }
        remaining.forEachRemaining(merged::add);

        System.out.println("ordered="
                + values.spliterator()
                        .hasCharacteristics(Spliterator.ORDERED));
        System.out.println("reconstructed=" + merged.equals(values));
    }
}
~~~

~~~bash
javac -encoding UTF-8 OrderedSplitDemo.java
java OrderedSplitDemo
~~~

**Stdout:**

~~~text
ordered=true
reconstructed=true
~~~

**Explanation:** If **trySplit()** succeeds, the returned Spliterator manages the prefix, and **remaining** manages the rest. Traversing **prefix before remaining** restores the original order. If splitting cannot happen, traversing remaining alone still yields the same list. The example **does not depend on the size of either half**.

In actual parallel execution, the parts may be processed concurrently, after which the Stream framework must honor whatever ordering constraints the terminal operation requires.

## 5. DISTINCT — uniqueness by equals

**DISTINCT** asserts that the elements emitted by the Spliterator **are distinct according to Object.equals(...)**. For a set representing unique values, this characteristic can let Stream skip unnecessary deduplication work.

~~~text
[3, 1, 2]  can be DISTINCT, even though not SORTED.
[1, 1, 2]  is not DISTINCT, even though sorted ascending.
~~~

**Do not confuse DISTINCT with the occurrence counts observed in one run.** This flag is a **commitment across the entire range of elements**. If a Spliterator declares DISTINCT yet emits two equal elements, it violates the contract.

### 5.1. Set and DISTINCT

**Set** is designed to hold non-duplicate elements. Set Spliterators can declare **DISTINCT**, yet a **Set does not necessarily declare ORDERED or SORTED**:

- **HashSet:** makes no specific encounter order promise; do not write code relying on a fixed “first element”.
- **LinkedHashSet:** maintains a defined traversal order (typically insertion order for standard constructors); can have **ORDERED + DISTINCT**.
- **TreeSet:** has a sort order defined by comparator or natural order; a SortedSet Spliterator declares **ORDERED + SORTED + DISTINCT** per the SortedSet contract.

Note on **TreeSet and Comparator**: SortedSet determines uniqueness via comparison; to adhere to Set's **equals**-based contract, the comparator should be **consistent with equals**. If the comparator treats two elements that differ by equals as equal (or vice versa), an application may see surprising behavior. Do not use an inconsistent comparator and assume all business equality assumptions still hold.

### 5.2. DISTINCT does not require NONNULL

A **HashSet<String>** can contain exactly one **null** element alongside distinct strings and remain a duplicate-free set. Therefore, never infer **NONNULL** from **DISTINCT**.

~~~java
// Illustrative snippet with import java.util.*:
Set<String> values = new HashSet<>();
values.add("A");
values.add(null);

boolean containsNull = values.contains(null); // true
boolean distinct =
        values.spliterator().hasCharacteristics(
                Spliterator.DISTINCT); // true
~~~

**A null value does not automatically make a set lose uniqueness.** However, if a downstream pipeline step calls an instance method on each element such as **String::length**, a clear null-handling policy is needed.

### 5.3. DISTINCT and Stream.distinct() are two related concepts

- **Spliterator.DISTINCT**: characteristic flag describing the source/Spliterator.
- **Stream.distinct()**: intermediate operation producing a stream of unique elements according to **equals**.

~~~java
List<Integer> input = List.of(3, 1, 3, 2, 1);

List<Integer> unique = input.stream()
        .distinct()
        .toList();

// unique == [3, 1, 2] with an ordered List source
~~~

The snippet above requires importing **java.util.List** and uses Java 17+. On an ordered stream, **distinct()** retains the first occurrence of each duplicate group, without **automatically sorting**. On an unordered stream, the operation does not guarantee picking the first representative in source order.

If a Spliterator **falsely declares DISTINCT** while still emitting duplicate elements, a pipeline using **distinct()** may leverage the source flag and skip deduplication, leading to wrong results. **Honesty of characteristics affects correctness**, not just performance.

## 6. SORTED — sort order and Comparator

**SORTED** is stronger than ORDERED: in addition to having an encounter order, the Spliterator promises that elements are already arranged according to a defined **sort order**.

Per the Java API:

- **SORTED strictly implies ORDERED.**
- If the sort order is **natural ordering**, **getComparator() returns null**.
- If the sort order comes from a **Comparator**, **getComparator() returns that comparator**.
- If a Spliterator **does not declare SORTED**, calling **getComparator()** must throw **IllegalStateException**.

### 6.1. SORTED is not synonymous with DISTINCT

~~~text
[1, 1, 2, 2, 3]    : SORTED can be true, DISTINCT false.
[2, 1, 3]          : DISTINCT can be true, SORTED false.
[1, 2, 3]          : can be both SORTED and DISTINCT.
~~~

Sorting is about **ordering**, whereas deduplication is about **equality**. If you need both, establish both rules.

### 6.2. getComparator() and null values

A common mistake: seeing **getComparator() == null** and concluding “the source has no comparator, so it is not sorted”. That is wrong for a Spliterator that declares **SORTED**: **null** in this context means **sorted by natural ordering**, not missing information.

~~~java
// Illustrative snippet with import java.util.*:
TreeSet<Integer> natural = new TreeSet<>(List.of(3, 1, 2));
Spliterator<Integer> s = natural.spliterator();

boolean sorted = s.hasCharacteristics(Spliterator.SORTED); // true
boolean naturalOrder = s.getComparator() == null;           // true
~~~

For **Integer**, natural ordering is ascending order.

If you want descending order, an appropriate comparator is needed:

~~~java
TreeSet<Integer> reverse =
        new TreeSet<>(Comparator.reverseOrder());
reverse.addAll(List.of(3, 1, 2));

Spliterator<Integer> s = reverse.spliterator();
Comparator<? super Integer> cmp = s.getComparator();

// cmp is non-null; cmp.compare(3, 2) < 0 is true
~~~

This snippet illustrates reading the comparator. **Never call s.getComparator() if s does not declare SORTED**. Calling getComparator does not mutate the sorted set's state.

### 6.3. Spliterator.SORTED differs from the method Stream.sorted()

**Stream.sorted()** is an intermediate operation that sorts elements in a pipeline. **Spliterator.SORTED** is a characteristic of the Spliterator under inspection. They are related, yet not synonymous with a guarantee that *every* Stream implementation will declare the exact same bit after every **sorted(...)** call.

What you can rely on:

- **stream.sorted()** yields elements sorted in their natural order, if elements are comparable.
- **stream.sorted(comparator)** yields elements ordered by the specified comparator.
- Only call **spliterator.getComparator()** when **spliterator.hasCharacteristics(SORTED)** returns true; never assume the flag solely from a prior transformation's name.
- **sorted() does not remove equal duplicates**, and **distinct() does not automatically sort**.

If building a custom Spliterator, the responsibility for ensuring **SORTED/ORDERED/getComparator** belongs to your implementation, not to some **Stream.sorted()** call elsewhere fixing it automatically.

## 7. NONNULL — guarantee of non-null elements

**NONNULL** confirms **no element delivered to an action during traversal is null**.

~~~java
// Example assuming the Spliterator declares NONNULL:
boolean nonNull = spliterator.hasCharacteristics(
        Spliterator.NONNULL);
~~~

If **nonNull == true**, consumers are entitled to rely on that commitment. If **false**, that **is merely the absence of a commitment**: the actual data may still consist entirely of non-null elements.

For example, **List.of("An", "Binh")** rejects nulls at list creation time. Even so, **never assume every Spliterator returned by every null-free list declares the NONNULL bit**. Check the actual flag if an algorithm depends on it.

### 7.1. NONNULL and DISTINCT are independent

- **NONNULL** does not forbid two identical **"A"** strings.
- **DISTINCT** does not forbid **one null element** in a unique source.
- **ORDERED** does not prove data contains no nulls.
- **SORTED** does not replace the null policy of a comparator or data source.

If you need to exclude nulls from a stream:

~~~java
// Illustrative snippet with import java.util.* and List<String> words:
List<String> cleaned = words.stream()
        .filter(Objects::nonNull)
        .toList();
~~~

In terms of **output**, cleaned will contain no nulls. However, **using filter(Objects::nonNull)** does not mean you can arbitrarily assert that any downstream Spliterator always declares **NONNULL**; distinguish **data semantics** from **characteristic bits reported by an implementation**.

### 7.2. NONNULL is not automatically verified when declared

You can use the factory **Spliterators.spliterator(array, additionalCharacteristics)** to create a Spliterator for an array and declare extra flags that **you truly guarantee**:

~~~java
String[] names = {"An", "Binh", "Chi"};
Spliterator<String> s = Spliterators.spliterator(
        names,
        Spliterator.ORDERED | Spliterator.NONNULL
);
~~~

This is an illustrative snippet; it requires importing **java.util.Spliterator** and **java.util.Spliterators**. Because the fixed data has no nulls and is traversed in index order, the two specified flags are honest. The factory also declares certain sizing characteristics per specification.

If you replace an array element with **null** while still declaring **NONNULL**, you have **misrepresented the contract to the consumer**. The factory does not scan the entire array to verify the promise. Avoid mutating the array after the Spliterator is used; if an immutable snapshot is needed, copy the data or choose an appropriate source before declaring characteristics.

**Do not add SORTED or DISTINCT** to the mask when the array fails those conditions, or when additional requirements like **getComparator()** for SORTED are unmet.

## 8. Complete example: checking flags on common sources

Save as **SpliteratorFlagsDemo.java**:

~~~java
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.TreeSet;

public class SpliteratorFlagsDemo {
    public static void main(String[] args) {
        Spliterator<Integer> list =
                List.of(3, 1, 2, 2).spliterator();

        System.out.println("list ORDERED="
                + list.hasCharacteristics(Spliterator.ORDERED));

        Spliterator<Integer> linked =
                new LinkedHashSet<>(List.of(3, 1, 2)).spliterator();

        System.out.println("linked ORDERED+DISTINCT="
                + linked.hasCharacteristics(
                        Spliterator.ORDERED | Spliterator.DISTINCT));

        Spliterator<Integer> tree =
                new TreeSet<>(List.of(3, 1, 2)).spliterator();

        System.out.println("tree SORTED+ORDERED="
                + tree.hasCharacteristics(
                        Spliterator.SORTED | Spliterator.ORDERED));

        System.out.println("tree natural="
                + (tree.getComparator() == null));

        TreeSet<Integer> reverse =
                new TreeSet<>(Comparator.reverseOrder());
        reverse.addAll(List.of(3, 1, 2));

        Spliterator<Integer> reverseSpliterator =
                reverse.spliterator();

        System.out.println("reverse comparator="
                + (reverseSpliterator.getComparator().compare(3, 2) < 0));

        Spliterator<String> explicit = Spliterators.spliterator(
                new String[] {"An", "Binh"},
                Spliterator.ORDERED | Spliterator.NONNULL
        );

        System.out.println("explicit ORDERED+NONNULL="
                + explicit.hasCharacteristics(
                        Spliterator.ORDERED | Spliterator.NONNULL));

        Spliterator<Integer> notSorted = Spliterators.spliterator(
                new Integer[] {2, 1},
                Spliterator.ORDERED
        );

        try {
            notSorted.getComparator();
        } catch (IllegalStateException exception) {
            System.out.println(
                    "unsorted getComparator=IllegalStateException");
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 SpliteratorFlagsDemo.java
java SpliteratorFlagsDemo
~~~

**Stdout:**

~~~text
list ORDERED=true
linked ORDERED+DISTINCT=true
tree SORTED+ORDERED=true
tree natural=true
reverse comparator=true
explicit ORDERED+NONNULL=true
unsorted getComparator=IllegalStateException
~~~

The first lines check **guarantees appropriate to each source**, without printing the entire bitmask or relying on flags not promised by the contract. **List** traverses in index order; **LinkedHashSet** preserves order and uniqueness; **TreeSet** declares sorting by natural order or a custom comparator.

The call **hasCharacteristics(ORDERED | DISTINCT)** checks that **both bits are simultaneously present**. **TreeSet.getComparator() == null** means **natural ordering**, whereas a Spliterator not declaring SORTED throws **IllegalStateException** when getComparator is called.

The example was tested on a modern JDK; syntax works on Java 17+.

## 9. Interacting with Stream: flags are source info, operations are transformations

A source having certain characteristics can help Stream optimize a pipeline, but **do not equate the source Spliterator's flags with every property of each Stream stage**.

### 9.1. ORDERED and terminal operations

~~~java
List<Integer> values = List.of(4, 2, 3, 1);

List<Integer> result = values.parallelStream()
        .map(x -> x * 2)
        .toList();

// result == [8, 4, 6, 2]
~~~

This is an illustrative snippet. **toList()** preserves the stream's encounter order when the source is ordered, even though the map computation may be split across multiple branches.

By contrast:

~~~java
// println call order is not guaranteed on a parallel stream:
values.parallelStream().forEach(System.out::println);
~~~

**forEach(...)** does not necessarily follow encounter order. If ordered side effects are needed, use **forEachOrdered(...)**. For sources with no encounter order, **forEachOrdered** cannot invent a meaningful business order either.

### 9.2. DISTINCT and distinct()

~~~java
List<Integer> values = List.of(3, 1, 3, 2);
List<Integer> unique = values.stream()
        .distinct()
        .toList();
// unique == [3, 1, 2]
~~~

When the source is a Set declaring DISTINCT, **distinct()** may have less work to do; when the source is a List containing duplicates, Stream must perform actual deduplication. Still, **DISTINCT cannot be used to conclude the result is sorted**.

### 9.3. SORTED and sorted()

~~~java
List<Integer> values = List.of(3, 1, 2, 2);

List<Integer> sorted = values.stream()
        .sorted()
        .toList();
// sorted == [1, 2, 2, 3]

List<Integer> uniqueSorted = values.stream()
        .distinct()
        .sorted()
        .toList();
// uniqueSorted == [1, 2, 3]
~~~

**sorted()** does not drop duplicate 2s; **distinct()** does not automatically sort ascending. The two results reflect two different requirements.

If a custom comparator is used, the result of **sorted(comparator)** follows that comparator, yet **do not rely on an intermediate Spliterator declaring the SORTED bit in every case and implementation**. The important guarantee is the **semantics of the terminal result**, not guessing internal flags.

### 9.4. NONNULL and null pipelines

If the source is **NONNULL**, a **map(...)** operation can still produce nulls from initial elements, e.g.:

~~~java
List<String> names = List.of("An", "Binh");

List<String> results = names.stream()
        .map(name -> name.equals("An") ? null : name)
        .toList();

// results == [null, "Binh"]
~~~

**This snippet illustrates Java 17+**; **Stream.toList()** allows null elements, whereas **List.of(...)** and **List.copyOf(...)** reject null. **A source's NONNULL does not automatically propagate across an arbitrary map**, since the mapper may return null.

If non-null data is required to call **String::length**, design the mapper to return non-null or add a business filtering/validation step.

## 10. Creating an honest Spliterator from an array and StreamSupport

Sometimes you have a custom data source and want to feed it into a Stream via **StreamSupport.stream(spliterator, parallel)**. Example using the factory for an ordered, non-null array:

Save as **SpliteratorSourceDemo.java**:

~~~java
import java.util.List;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.stream.StreamSupport;

public class SpliteratorSourceDemo {
    public static void main(String[] args) {
        String[] names = {"An", "Binh", "Chi"};

        Spliterator<String> s = Spliterators.spliterator(
                names,
                Spliterator.ORDERED | Spliterator.NONNULL
        );

        List<String> upper = StreamSupport.stream(s, false)
                .map(String::toUpperCase)
                .toList();

        System.out.println("upper=" + upper);
    }
}
~~~

~~~bash
javac -encoding UTF-8 SpliteratorSourceDemo.java
java SpliteratorSourceDemo
~~~

**Stdout:**

~~~text
upper=[AN, BINH, CHI]
~~~

**Explanation:** **StreamSupport.stream(s, false)** creates a sequential stream from this Spliterator. The second argument is **boolean parallel**: **false** requests a sequential stream, **true** requests a parallel stream. It **does not add ORDERED or NONNULL**, instead using the commitments already present on the input Spliterator.

The array source is designed not to change during traversal, so the declared characteristics are meaningful. If the array could be mutated concurrently by another thread, **ORDERED/NONNULL** on their own do not ensure thread safety or snapshot consistency.

**A Spliterator consumed via a Stream is finished**. To process again, create a new Spliterator/Stream from the source rather than passing the same object s into a second terminal operation.

## 11. Mistakes to avoid when implementing a custom Spliterator

### Mistake 1 — declaring SORTED without declaring ORDERED

~~~java
// CONTRACT VIOLATION: SORTED must be accompanied by ORDERED.
int wrongFlags = Spliterator.SORTED;
~~~

This is an **illustrative invalid mask snippet** for a custom Spliterator, not a complete program. If implementing **characteristics()** yourself, adhere to SORTED ⇒ ORDERED.

### Mistake 2 — declaring SORTED while getComparator() breaks the contract

When creating a custom Spliterator reporting **SORTED**, you must ensure **getComparator()** returns the appropriate comparator or **null if natural ordering**. Never declare SORTED and leave getComparator behaving like an unsorted Spliterator.

### Mistake 3 — declaring DISTINCT just because a few elements have no duplicates

~~~text
Sampled data: A, B, C
Full dataset: A, B, C, A
~~~

Inspecting a prefix is insufficient to prove DISTINCT for the entire source. An inaccurate characteristic can cause **Stream.distinct()** to optimize wrongly.

### Mistake 4 — declaring NONNULL and actually emitting null

~~~java
// WRONG if input data still contains null:
String[] values = {"A", null};
Spliterator<String> wrong = Spliterators.spliterator(
        values, Spliterator.NONNULL);
~~~

The factory accepts the bitmask based on the caller's declaration; it does not verify every input value. The right approach is to **validate data** upfront, replace/transform per a clear policy, and only then declare the commitment.

### Mistake 5 — confusing ORDERED with sorted

**List.of(3, 1, 2)** is ordered by position, not sorted. If ascending order is needed, call **sorted()**, or choose a sorted data structure with the corresponding contract.

### Mistake 6 — confusing DISTINCT with null-free

A Set can hold one null and remain unique. If code requires all elements to be non-null, check **NONNULL** or actually validate the data.

### Mistake 7 — calling getComparator() without checking SORTED

~~~java
// Illustrative only; s must have type Spliterator<T>.
if (s.hasCharacteristics(Spliterator.SORTED)) {
    var comparator = s.getComparator(); // may be null = natural
}
~~~

Understand that **null signals natural ordering** when SORTED, not a Comparator object on which to call **compare(...)**. If not SORTED, **getComparator()** throws **IllegalStateException**.

### Mistake 8 — splitting the wrong prefix

With ORDERED, **trySplit()** must return a **strict prefix** of the remaining elements, not an arbitrary subset or interleaved elements if doing so breaks prefix order. Post-split Spliterators must also report accurate characteristics for the data slice they actually manage.

### Mistake 9 — using the same Spliterator concurrently across two threads

**The four flags ORDERED/DISTINCT/SORTED/NONNULL do not make a Spliterator thread-safe**. Per specification, Spliterators in general are not designed for multiple threads operating concurrently on **the same instance**. Proper parallel usage is **splitting and handing separate Spliterators to branches**. Other flags like **CONCURRENT/IMMUTABLE** carry specific meanings about source mutability, without replacing proper access ownership.

### Mistake 10 — setting bitmasks before designing semantics

Never add flags to a source merely hoping for optimizations. **Characteristics are a contract about the source**, not directives telling Stream to “make the data DISTINCT/SORTED/NONNULL”. If data needs transformation, use **distinct/sorted/filter**, or pick a source data structure that guarantees the requirement from the start.

## 12. Testing declared commitments

When writing a custom Spliterator, test both API flags and output data. One strategy:

| If declared | Tests to run |
|---|---|
| **ORDERED** | Traversing via tryAdvance/forEachRemaining matches encounter order; after trySplit, returned portion is a prefix |
| **DISTINCT** | No two elements in the traversed set are equal under equals; include edge data |
| **SORTED** | Has ORDERED; traversal never violates comparator/natural ordering; getComparator behaves properly |
| **NONNULL** | No element passed to action is null, both after splitting and traversing |
| **Multiple flags** | All conditions hold simultaneously, not just a subset of flags |
| **Parallel source** | Split branches neither drop nor duplicate elements; no concurrent use of same instance; no unsafe source mutation |

### 12.1. Characteristic checks do not replace content checks

Example:

~~~java
boolean expected = spliterator.hasCharacteristics(
        Spliterator.ORDERED | Spliterator.NONNULL);
~~~

This is an illustrative snippet. **expected == true** only confirms the Spliterator **declared** those two bits. It does not scan the data to prove there are no nulls. If the Spliterator is your own implementation, unit tests and sound source-construction logic are required.

### 12.2. Do not hard-code flags not guaranteed by the API

Across different JVMs, some implementations may declare more or fewer optional characteristics. For instance, a source that happens to hold no nulls need not report **NONNULL**. When writing library tests or teaching the API, focus on **flags promised by the source class's documentation** rather than hard-coding the entire integer from **characteristics()** for a specific JDK version.

### 12.3. Testing with modified sources and post-trySplit parts

When using a mutable Collection, structurally modifying the source between Spliterator binding and traversal completion can violate the implementation's conditions, triggering **ConcurrentModificationException** or contract-undefined behavior. **ORDERED/DISTINCT/SORTED/NONNULL do not allow bypassing source-interference rules**.

For a custom Spliterator, test empty sources, single-element, multi-element, splits at various positions, custom comparators, duplicate values, null values (if supported), and cases where source modification occurs.

## 13. Self-check questions

**Question 1.** The sequence **[3, 1, 2]** is traversed in exact List index order. Is it ORDERED or SORTED?

**Question 2.** A source yields **[1, 1, 2]** in ascending order. Can it declare **SORTED** and **DISTINCT** at the same time?

**Question 3.** Which characteristic does **SORTED** strictly imply?

**Question 4.** When **s.hasCharacteristics(SORTED)** is true, what does **s.getComparator() == null** mean?

**Question 5.** Why must you not call **getComparator()** on a Spliterator that does not declare SORTED?

**Question 6.** A **HashSet** contains one null element along with several other elements. Does that automatically break **DISTINCT**? Can you infer **NONNULL**?

**Question 7.** With **hasCharacteristics(ORDERED | DISTINCT)**, what does a return value of true mean?

**Question 8.** If a Spliterator declares **ORDERED**, can trySplit() return elements at indices 0, 2, 4 while the remainder keeps 1, 3, 5?

**Question 9.** After **Stream.sorted()**, can you assert that duplicate values were removed?

**Question 10.** When using a factory to create a Spliterator with **NONNULL**, who is responsible for ensuring the actual source contains no nulls?

**Answers:**

1. **ORDERED**; **SORTED** cannot be inferred because List order is not ascending order.
2. It can be **SORTED**, but **not DISTINCT** because 1 appears twice.
3. **ORDERED**.
4. Elements are sorted by **natural ordering**.
5. By contract, **getComparator()** on a non-SORTED Spliterator throws **IllegalStateException**.
6. **DISTINCT can still hold**; NONNULL cannot be inferred when the source contains null.
7. **Both flags are present**, not just one.
8. **No**; if a split succeeds, the returned Spliterator must manage a **strict prefix** of the remaining elements.
9. **No**; **sorted()** establishes ordering, whereas **distinct()** removes duplicates.
10. **The author/caller supplying data to the Spliterator**; the factory accepts the declared characteristics without validating every value.

## 14. Summary

The four characteristics address **four distinct questions** about data passing through a Spliterator:

- **ORDERED:** is there an encounter order that traversal and splitting must respect?
- **DISTINCT:** are elements guaranteed unique by equals?
- **SORTED:** does encounter order follow a defined sort order?
- **NONNULL:** is every element guaranteed to be non-null?

The only mandatory relationship to remember in this group is **SORTED ⇒ ORDERED**. Other relationships must be proven from the specific source/implementation; do not infer them arbitrarily from collection names or sample data. When building a custom Spliterator, **declare characteristics honestly and adhere to getComparator/trySplit**, because Stream may rely on them for optimizations.

### Official documentation, still applicable

- [Spliterator — specification of ORDERED, DISTINCT, SORTED, NONNULL, getComparator, trySplit (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.html)
- [SortedSet — Spliterator and comparator (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/SortedSet.html)
- [Spliterators — factory methods for creating Spliterators (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterators.html)
- [Stream — sorted(), distinct(), forEach(), toList() (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [java.util.stream — Ordering and Parallelism (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)