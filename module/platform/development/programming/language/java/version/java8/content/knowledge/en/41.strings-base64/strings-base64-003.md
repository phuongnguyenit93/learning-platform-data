# StringJoiner.merge and Combining Results in Java 8

## 1. Why Use merge Instead of Manual Concatenation?

When building a string with a **delimiter**, **prefix**, and **suffix**, `java.util.StringJoiner` eliminates the need to manually check "is this the first element?". For example, `new StringJoiner(", ", "[", "]")` produces a list like `[A, B, C]`.

However, real-world programs do not always collect data in one place. One method might process group A, another method processes group B, or a `Stream` splits data into parts and then combines the results. In that situation, we have **multiple populated StringJoiners** that need to be combined while still having **only one outer prefix/suffix pair**.

The `StringJoiner.merge(StringJoiner other)` method solves that need. Per the Java 8 contract:

> When the source `other` is non-empty, `merge` adds **the source's content, without the source's prefix/suffix**, as **the next element** of the destination StringJoiner. If the source is empty, the call leaves the destination unchanged.

This creates an important difference compared to `String.concat`, `String.join`, or calling `add(other.toString())`:

```text
Destination: StringJoiner(", ", "[", "]")   -> [Java, 8]
Source:      StringJoiner(" | ", "{", "}")  -> {Stream | Lambda}

Destination.merge(Source)                   -> [Java, 8, Stream | Lambda]
Destination.add(Source.toString())          -> [Java, 8, {Stream | Lambda}]
```

The first approach **strips the source wrapper** and brings its content into the destination. The second approach **keeps the source's formatted string intact as a single element**. Both can be useful, but they are **not equivalent**.

This Knowledge article focuses specifically on **"StringJoiner.merge and combining results"** in the **Strings and Base64** group, **Java 8** module. It covers the API contract, empty state, different delimiters, object mutability, source and destination independence, merging grouped results, combiners in Stream Collectors, common parallel-processing mistakes, escaping/CSV/JSON limitations, testing, and exercises. All code uses Java 8 APIs that remain supported today. Six standalone Java programs were compiled with `javac --release 8` and run to verify stdout.

**End goal:** know precisely when `merge` combines results as desired, when group structure must be preserved via `add(other.toString())`, why the source delimiter is not replaced, and how to use `StringJoiner::merge` properly in a collector that may run in parallel.

## 2. Review of StringJoiner: Delimiter, Prefix, and Suffix

`StringJoiner` has two Java 8 constructors:

```java
StringJoiner plain = new StringJoiner(", ");
StringJoiner wrapped = new StringJoiner(", ", "[", "]");
```

The first constructor adds no prefix/suffix; the second uses three components:

| Component | Role | Example |
| --- | --- | --- |
| `delimiter` | String placed **between** added elements | `", "` |
| `prefix` | String at the **start** of the joiner's representation | `"["` |
| `suffix` | String at the **end** of the joiner's representation | `"]"` |
| `add(CharSequence)` | Adds an element (may be an empty string) | `add("A")` |
| `toString()` | Produces the current representation | `"[A, B]"` |
| `length()` | Length of the current representation | Equals `toString().length()` |
| `setEmptyValue(CharSequence)` | Representation when no elements have been added | `"EMPTY"` |
| `merge(StringJoiner)` | Appends source content (without wrapper) to destination | Focus method |

Short example:

```java
// Snippet assuming java.util.StringJoiner is already imported.
StringJoiner parts = new StringJoiner(" / ", "<", ">");
parts.add("A").add("B");
System.out.println(parts); // <A / B>
```

Two rules to keep in mind:

1. `delimiter` sits **between non-empty add/merge operations**, never before the first element or after the last element.
2. `prefix` and `suffix` belong to the **joiner's representation**, not to element content, so merging joiners does not automatically nest multiple wrapper layers.

Added elements are not parsed or escaped for any special format: if an element contains the delimiter itself, `StringJoiner` **keeps that character intact**. It is a formatting/joining tool, not a parser or data encoder.

## 3. Signature and Contract of merge

Java 8 signature:

```java
public StringJoiner merge(StringJoiner other)
```

Three key points:

- The method **mutates the destination `this`**, rather than creating a new destination StringJoiner.
- It **returns `this`**, enabling chaining: `a.merge(b).merge(c)`.
- Parameter `other` must be non-null; passing null throws `NullPointerException`.

Regarding content:

- If `other` already has elements, the part inside its prefix/suffix is added to the destination as **one unit of content**.
- If `other` is empty by StringJoiner's definition, the destination is unchanged.
- The source's prefix and suffix are **not nested** inside the destination's prefix/suffix.
- The **destination's** delimiter separates existing content from the merged block.
- The delimiter **inside the source** continues to appear between the source elements; it is not automatically replaced with the destination's delimiter.
- The source StringJoiner remains usable; `merge` does not drain or consume the source.
- Modifying the source after merging does not automatically update the destination's previously merged representation.

### Resulting String Model

Suppose `target` contains `T1,T2` and `other` contains `U1|U2`:

```text
target:
  delimiter=","    prefix="[" suffix="]"
  content=T1,T2

other:
  delimiter="|"    prefix="{" suffix="}"
  content=U1|U2

target.merge(other)

target:
  prefix + T1 + "," + T2 + "," + "U1|U2" + suffix
  = [T1,T2,U1|U2]
```

Notice `"U1|U2"` is added to `target` as **one block**, not two calls `target.add("U1"); target.add("U2");`. From the representation `[T1,T2,U1|U2]`, a reader cannot automatically conclude there are four peer-level elements when delimiters differ.

## 4. Program 1 — merge Strips Source Wrapper, Keeps Content, and Returns Destination

File **`MergeBasicsDemo.java`** uses different prefix/suffix values for two StringJoiners. The code verifies the destination string, source state, object identity of the return value, and length consistency.

```java
import java.util.StringJoiner;

public class MergeBasicsDemo {
    static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    public static void main(String[] args) {
        StringJoiner destination =
            new StringJoiner(", ", "[", "]");
        destination.add("Java").add("8");

        StringJoiner source =
            new StringJoiner(" | ", "{", "}");
        source.add("Stream").add("Lambda");

        StringJoiner returned = destination.merge(source);

        check(destination == returned,
              "merge returns destination");
        check("[Java, 8, Stream | Lambda]"
              .equals(destination.toString()), "merged output");
        check("{Stream | Lambda}"
              .equals(source.toString()), "source unchanged");

        System.out.println("merged=" + destination);
        System.out.println("source=" + source);
        System.out.println("sameDestination="
            + (returned == destination));
        System.out.println("lengthMatches="
            + (destination.length()
               == destination.toString().length()));
        System.out.println("PASS");
    }
}
```

Compile and run with JDK 8:

```bash
javac -encoding UTF-8 MergeBasicsDemo.java
java MergeBasicsDemo
```

If using a newer JDK and wanting to ensure only Java 8 dependencies:

```bash
javac --release 8 -encoding UTF-8 MergeBasicsDemo.java
java MergeBasicsDemo
```

**Verified stdout:**

```text
merged=[Java, 8, Stream | Lambda]
source={Stream | Lambda}
sameDestination=true
lengthMatches=true
PASS
```

**Explanation of results:**

1. The destination retains its own square brackets `[ ]`.
2. The source's curly braces `{ }` are stripped from the merged portion.
3. The `" | "` inside the source stays intact, becoming `"Stream | Lambda"`.
4. The destination uses `", "` to separate the source block from prior destination elements.
5. The source still has the representation `{Stream | Lambda}` and is not cleared.
6. `returned == destination` confirms `merge` returns the destination itself, enabling chaining.
7. `length()` matches the length of the `toString()` representation.

**Note:** A source having two elements does not imply the target receives two independent `add` calls. When delimiters differ, the two source elements are attached as a single text block containing the source delimiter.

## 5. Empty Means No Elements Added, Not "Representation Length Zero"

This is a very common point of confusion when combining results.

A StringJoiner is considered **empty** if **`add()` has never been called** and **`merge()` has never been called with a non-empty source StringJoiner**.

Representation of an empty joiner:

- Default: `prefix + suffix` (which may be an empty string if there are no wrappers).
- If `setEmptyValue("...")` was called: uses this custom string before any element is added.

Example:

```java
StringJoiner a = new StringJoiner(",", "(", ")");
System.out.println(a); // ()

a.setEmptyValue("EMPTY");
System.out.println(a); // EMPTY
```

If the source has `setEmptyValue("NO_SOURCE")` but **no elements added yet**, merging that source does not insert the text `NO_SOURCE` into the destination. Empty value is the **representation when empty**, not element data.

### Why Does Merging an Empty Source Have No Effect?

The goal is to support merging data groups where one group may have zero records. If every empty group automatically appended `"[]"` or `"EMPTY"` into the result, the combined string would contain unwanted empty-group markers.

```text
target = "A"
other  = empty StringJoiner with toString() = "NO_SOURCE"

target.merge(other) -> "A"
                        (does not add "NO_SOURCE")
```

### However, `add("")` Makes StringJoiner Non-Empty

This is completely different from "never called add."

```java
StringJoiner sj = new StringJoiner(",", "(", ")");
sj.setEmptyValue("EMPTY");
sj.add("");
System.out.println(sj); // ()
```

After `add("")`, the joiner **has received an element** even though the element's content length is 0. Its representation switches from `EMPTY` to `()`. If `"X"` is added next, the result is `(,X)`, because the delimiter appears between the empty element and X.

**Business rule:** "having no elements" is distinct from "having one element whose content is an empty string." When data contains real empty-string values, decide explicitly whether to skip or keep them before calling `add` or `merge`.

## 6. Program 2 — Empty Source, emptyValue, and Empty-String Elements

File **`MergeEmptyDemo.java`** explicitly distinguishes the two states "empty joiner" and "joiner that added an empty string."

```java
import java.util.StringJoiner;

public class MergeEmptyDemo {
    static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    public static void main(String[] args) {
        StringJoiner destination =
            new StringJoiner(",", "(", ")");
        destination.setEmptyValue("EMPTY");

        StringJoiner source =
            new StringJoiner(";", "{", "}");
        source.setEmptyValue("NO_SOURCE");

        String before = destination.toString();
        destination.merge(source);
        String afterEmptyMerge = destination.toString();

        source.add("");
        destination.merge(source);
        String afterEmptyText = destination.toString();
        destination.add("X");

        check("EMPTY".equals(before),
              "custom empty destination");
        check("EMPTY".equals(afterEmptyMerge),
              "empty source has no effect");
        check("()".equals(afterEmptyText),
              "empty string element changes state");
        check("(,X)".equals(destination.toString()),
              "delimiter after empty element");

        System.out.println("before=" + before);
        System.out.println("sourceEmptyValue=" + "NO_SOURCE");
        System.out.println("afterEmptySource=" + afterEmptyMerge);
        System.out.println("afterEmptyStringElement=" + afterEmptyText);
        System.out.println("afterAddX=" + destination);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 MergeEmptyDemo.java
java MergeEmptyDemo
```

**Verified stdout:**

```text
before=EMPTY
sourceEmptyValue=NO_SOURCE
afterEmptySource=EMPTY
afterEmptyStringElement=()
afterAddX=(,X)
PASS
```

**Reading step by step:**

- Initially, the destination has nothing added, so `toString()` returns its custom emptyValue `EMPTY`.
- The source also has no elements, so even though its representation is `NO_SOURCE`, `merge` **leaves the destination unchanged**.
- Calling `source.add("")` makes the source non-empty per the API. Merging now adds an **empty-content element** to the destination, switching the destination to its default `()` representation.
- After `destination.add("X")`, a `","` delimiter sits between the empty element and X: `(,X)`.

A test that only inspects the source's `toString()` after `add("")` may not tell whether the source **has an element that happens to be empty text**. Verify semantics through how the source was constructed, rather than inferring element counts backwards from string representations.

## 7. Source Delimiter Differing from Destination Delimiter

When two joiners share the same delimiter, the merged result **looks like** a single flat list of peer elements:

```text
target(","; [ ]) = [A,B]
other (","; { }) = {C,D}
target.merge(other) = [A,B,C,D]
```

With different delimiters, however, `merge` does not "re-split" the source content:

```text
target("/") = north
other (";") = east;west

target.merge(other) = north/east;west
```

The source's `";"` remains inside the merged content. This is because the JavaDoc defines that "the source content is added as **the next element** of the destination" when delimiters differ.

This is critical when combining:

- Groups with different separator formats.
- Results from multiple components or services.
- Hierarchical formats such as paths or nested lists.
- Data that already contains delimiters within its text.

### Merge Is Not a Parser

`StringJoiner.merge` **does not read the source element-by-element semantically and call add for each one on the destination**. It exposes no API to retrieve the source's list of elements or distinguish whether a separator character is data or a real separator.

If you need "all elements from all sources to use the same new delimiter," keep the **raw data** in a `List<String>`, collection, or stream and join them using one unified delimiter. Do not blindly split a formatted StringJoiner string, because elements themselves may contain the delimiter.

## 8. Program 3 — Different Delimiters and Source Independence After Merge

File **`MergeDelimitersDemo.java`** uses `"/"` for the destination and `";"` for the source, then mutates the source after merging. The program verifies that the destination's merged result does not automatically update with the source.

```java
import java.util.StringJoiner;

public class MergeDelimitersDemo {
    static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    public static void main(String[] args) {
        StringJoiner destination =
            new StringJoiner("/", "(", ")");
        destination.add("north");

        StringJoiner source =
            new StringJoiner(";", "<", ">");
        source.add("east").add("west");

        destination.merge(source).add("south");
        String mergedBeforeSourceChanges =
            destination.toString();

        source.add("later");
        String sourceAfter = source.toString();

        StringJoiner elementWise =
            new StringJoiner("/", "(", ")");
        elementWise.add("north").add("east")
                   .add("west").add("south");

        check("(north/east;west/south)"
              .equals(mergedBeforeSourceChanges),
              "source delimiter preserved");
        check("(north/east;west/south)"
              .equals(destination.toString()),
              "source mutation cannot change old merge");
        check("<east;west;later>".equals(sourceAfter),
              "source is still reusable");
        check(!destination.toString()
              .equals(elementWise.toString()),
              "merge does not tokenize source");

        System.out.println("merged=" + destination);
        System.out.println("sourceAfter=" + source);
        System.out.println("elementWise=" + elementWise);
        System.out.println("mergeReparsedElements=false");
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 MergeDelimitersDemo.java
java MergeDelimitersDemo
```

**Verified stdout:**

```text
merged=(north/east;west/south)
sourceAfter=<east;west;later>
elementWise=(north/east/west/south)
mergeReparsedElements=false
PASS
```

The output clearly shows:

1. The destination still has `"("` and `")"`.
2. The source's `"<"` and `">"` pair is not brought into the destination.
3. The `";"` delimiter between `east` and `west` **is not replaced with `"/"`**.
4. Destination elements added after merging continue using `"/"`, producing `"/south"`.
5. `source.add("later")` does not alter content already merged into the destination.
6. If you truly want four peer elements separated by `"/"`, the result must be `elementWise`, built from individual element data.

**Common mistake:** assuming `merge` reapplies the destination's delimiter to each source element. No such re-tokenization step exists.

## 9. Group Merging: Keep Nested Structure or Flatten?

An important output-design distinction is **the difference between flat merging and nested grouping**.

Suppose you want to display a list consisting of element A and group B,C.

**Approach A — merge content, dropping the group wrapper:**

```java
StringJoiner inner = new StringJoiner(",", "[", "]");
inner.add("B").add("C");

StringJoiner outer = new StringJoiner(",", "(", ")");
outer.add("A").merge(inner);

// outer.toString() is "(A,B,C)"
```

**Approach B — add the group's full representation as one element:**

```java
StringJoiner inner = new StringJoiner(",", "[", "]");
inner.add("B").add("C");

StringJoiner outer = new StringJoiner(",", "(", ")");
outer.add("A").add(inner.toString());

// outer.toString() is "(A,[B,C])"
```

When you need to **strip the wrapper** to form one continuous list, choose `merge`. When you need to **display the group's wrapper**, choose `add(inner.toString())` or preserve the data structure and use an appropriate serializer.

### No Automatic "Nested Merge"

`StringJoiner` only builds a text representation. It does not maintain an element tree where you can ask "how many subgroups exist?", "which group holds these elements?", or "which brackets are group metadata?". If group structure matters to business logic, keep a model (`List`/`List`, `Map`, DTO) until the final output step.

### Does Base64 Replace Escaping Delimiters?

Not directly. Base64 is a **byte-to-character encoding**, not a rule for parsing a `StringJoiner`. A standard Base64 payload can contain `+`, `/`, and `=`; if you pick `"/"` as a delimiter and join Base64 payloads, `"/"` can belong to both the payload and the delimiter. When a reliable data protocol is needed, use explicit framing, length prefixes, defined escaping/encoding, or a proper serialization format rather than relying on `merge` to separate arbitrary data.

## 10. Program 4 — merge Flattens, add Keeps Nesting, and Grouping Order Affects Output

File **`MergeGroupsDemo.java`** compares the two ways of building output and illustrates combining sources with **different delimiters** under different grouping structures.

```java
import java.util.StringJoiner;

public class MergeGroupsDemo {
    static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    public static void main(String[] args) {
        StringJoiner source =
            new StringJoiner(",", "[", "]");
        source.add("B").add("C");

        StringJoiner flattened =
            new StringJoiner(",", "(", ")");
        flattened.add("A").merge(source);

        StringJoiner nested =
            new StringJoiner(",", "(", ")");
        nested.add("A").add(source.toString());

        StringJoiner leftAssoc =
            new StringJoiner(",", "(", ")");
        leftAssoc.add("A")
            .merge(new StringJoiner("|").add("B").add("C"))
            .merge(new StringJoiner("~").add("D").add("E"));

        StringJoiner rightAssocSource =
            new StringJoiner("|");
        rightAssocSource.add("B").add("C")
            .merge(new StringJoiner("~").add("D").add("E"));

        StringJoiner rightAssoc =
            new StringJoiner(",", "(", ")");
        rightAssoc.add("A").merge(rightAssocSource);

        check("(A,B,C)".equals(flattened.toString()),
              "merge drops source wrapper");
        check("(A,[B,C])".equals(nested.toString()),
              "add retains nested wrapper");
        check("(A,B|C,D~E)".equals(leftAssoc.toString()),
              "left grouping");
        check("(A,B|C|D~E)".equals(rightAssoc.toString()),
              "right grouping");
        check(!leftAssoc.toString()
              .equals(rightAssoc.toString()),
              "different delimiters: grouping matters");

        System.out.println("flattened=" + flattened);
        System.out.println("nested=" + nested);
        System.out.println("leftGrouped=" + leftAssoc);
        System.out.println("rightGrouped=" + rightAssoc);
        System.out.println("groupingsEqual="
            + leftAssoc.toString()
                       .equals(rightAssoc.toString()));
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 MergeGroupsDemo.java
java MergeGroupsDemo
```

**Verified stdout:**

```text
flattened=(A,B,C)
nested=(A,[B,C])
leftGrouped=(A,B|C,D~E)
rightGrouped=(A,B|C|D~E)
groupingsEqual=false
PASS
```

**Semantic lessons:**

- `merge` drops the source group's wrapper, producing `(A,B,C)`.
- `add(source.toString())` preserves the group's wrapper, producing `(A,[B,C])`.
- With different delimiters `","`, `"|"`, and `"~"`, **the merge grouping structure** affects the output string because source contents are appended as blocks.
- Therefore, do not treat `merge` across `StringJoiner` instances with arbitrary delimiter configurations as a commutative or associative operation on **individual primitive elements**.
- When using `merge` as a collector's combiner, accumulators must share **the same formatting configuration**, and combining order must follow the stream/collector contract to produce deterministic output.

## 11. Using merge as a Combiner in a Stream Collector

A very important application of `StringJoiner.merge` is **combining accumulated results from multiple segments of a stream**.

Java 8's `Stream.collect` can use a collector consisting of:

1. **supplier**: creates a new accumulator.
2. **accumulator**: accepts each element and updates that chunk's accumulator.
3. **combiner**: merges two accumulators when the stream is processed in parts.
4. **finisher**: transforms the accumulator into the final result.

With StringJoiner:

```java
Collector<String, StringJoiner, String> collector =
    Collector.of(
        () -> new StringJoiner(", ", "[", "]"),
        StringJoiner::add,
        StringJoiner::merge,
        StringJoiner::toString
    );
```

Corresponding method references:

| Role | Expression | Meaning |
| --- | --- | --- |
| Supplier | `() -> new StringJoiner(", ", "[", "]")` | Each new accumulator shares the same configuration |
| Accumulator | `StringJoiner::add` | Adds an element to an accumulator |
| Combiner | `StringJoiner::merge` | Merges the right accumulator's content into the left |
| Finisher | `StringJoiner::toString` | Produces the resulting String |

### Why Does merge Fit as a Combiner?

- Accumulators are created with the **same delimiter, prefix, and suffix**, so when merging a right-side segment, only content is appended; wrappers are never duplicated.
- An empty source accumulator is common when a branch has no elements; `merge` ignores it, preserving proper empty behavior.
- Mutating/returning `this` aligns with the API requirement that the combiner returns the combined accumulator.
- For streams with **encounter order** and a collector not marked `UNORDERED`, combined output conforms to element order under the Stream contract. Do not assume the scheduler runs tasks sequentially 1→N; the framework collects results according to collector semantics.

### What Not to Do

Do not write:

```java
// Anti-pattern: multiple threads may call add on the same joiner.
StringJoiner shared = new StringJoiner(",");
items.parallelStream().forEach(shared::add);
```

`StringJoiner` **has no thread-safety guarantee** for concurrent `add`/`merge` calls on the same instance. The code above can cause data races, lost elements, wrong order, or undefined state.

Use `collect` with supplier/accumulator/combiner as shown above: each partition can accumulate independently, and the combiner merges them per contract. **Do not mark a collector as `CONCURRENT`** when its accumulator is not safe for concurrent writes by multiple threads.

## 12. Program 5 — Sequential Stream, Parallel Stream, and Collectors.joining

File **`MergeCollectorDemo.java`** creates a custom collector with `StringJoiner::merge`, runs it on sequential and parallel streams with encounter order, and compares against built-in `Collectors.joining`.

```java
import java.util.*;
import java.util.stream.*;

public class MergeCollectorDemo {
    static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    static String collectWithMerge(boolean parallel) {
        Collector<String, StringJoiner, String> collector =
            Collector.of(
                () -> new StringJoiner(", ", "[", "]"),
                StringJoiner::add,
                StringJoiner::merge,
                StringJoiner::toString
            );

        Stream<String> stream =
            IntStream.rangeClosed(1, 8)
                     .mapToObj(Integer::toString);
        if (parallel) stream = stream.parallel();

        return stream.collect(collector);
    }

    public static void main(String[] args) {
        String sequential = collectWithMerge(false);
        String parallel = collectWithMerge(true);

        String builtIn =
            IntStream.rangeClosed(1, 8)
                .mapToObj(Integer::toString)
                .parallel()
                .collect(Collectors.joining(", ", "[", "]"));

        for (int i = 0; i < 20; i++) {
            check(collectWithMerge(true).equals(sequential),
                  "ordered parallel stream");
        }

        String empty =
            Stream.<String>empty().collect(Collector.of(
                () -> new StringJoiner(", ", "[", "]"),
                StringJoiner::add,
                StringJoiner::merge,
                StringJoiner::toString
            ));

        check("[1, 2, 3, 4, 5, 6, 7, 8]"
              .equals(sequential), "expected");
        check(sequential.equals(parallel)
              && parallel.equals(builtIn), "parallel matches");
        check("[]".equals(empty), "empty result");

        System.out.println("sequential=" + sequential);
        System.out.println("parallel=" + parallel);
        System.out.println("builtIn=" + builtIn);
        System.out.println("empty=" + empty);
        System.out.println("twentyParallelRunsMatched=true");
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 MergeCollectorDemo.java
java MergeCollectorDemo
```

**Verified stdout:**

```text
sequential=[1, 2, 3, 4, 5, 6, 7, 8]
parallel=[1, 2, 3, 4, 5, 6, 7, 8]
builtIn=[1, 2, 3, 4, 5, 6, 7, 8]
empty=[]
twentyParallelRunsMatched=true
PASS
```

**Why does parallel preserve the order 1..8 here?**

- `IntStream.rangeClosed(1,8)` has an encounter order.
- A collector created with standard `Collector.of` is not marked `UNORDERED` or `CONCURRENT`.
- Accumulators share the same configuration, and results from each segment are merged per the ordered pipeline contract.
- Running 20 times checks consistency for this example, **not a proof that arbitrary custom collectors are correct**.

If the source is a stream without encounter order or if you call `unordered()`, do not expect the output to preserve order like this example. When ordering by a business field is needed, sort the data beforehand or collect by an appropriate index.

### When Do You Not Need a Custom Collector?

If you just want to build a String with delimiter/prefix/suffix from a stream, use:

```java
// Illustrative snippet.
String text = stream.collect(
    Collectors.joining(", ", "[", "]"));
```

`Collectors.joining` has existed since Java 8, expresses intent more simply, and avoids mistakes in writing accumulator/combiner/finisher manually.

Writing a custom collector makes sense when extra logic is needed during accumulation, intermediate results must be controlled, or a custom merge algorithm has its own contract. Even when writing a custom one, use `StringJoiner::merge` only when joiner configuration and split/merge rules align.

## 13. Associativity, Identity, and Collector Correctness

A collector used in a parallel stream must remain correct regardless of how data is split and recombined. Two foundational rules:

**Identity:** merging an **empty** accumulator created by the supplier into a populated accumulator must not change the displayed result.

**Associativity:** given data and a uniform joiner configuration, any valid way of splitting the input into partitions and merging them must yield a result equivalent to sequential accumulation in encounter order.

`StringJoiner.merge` satisfies these rules in usage like `Collectors.joining`, with a consistent supplier and element data accumulated via `add`.

### Why Do Different Delimiters Complicate Things?

The `MergeGroupsDemo` program demonstrated:

```text
Left-grouped:  (A,B|C,D~E)
Right-grouped: (A,B|C|D~E)
```

When `b` and `c` use different delimiters, merge grouping changes where delimiters appear, so the two results are unequal.

**Therefore, do not create accumulators with data-dependent delimiters and blindly pass `StringJoiner::merge` as a parallel combiner.** If the output requires one standard delimiter, standardize at the point where **accumulators are created and elements are added**, rather than waiting until `merge` to "fix" the source delimiter.

### Combining Order and Business Rules

Even with the same delimiter, joining A then B differs from B then A:

```text
[A] + [B] -> [A,B]
[B] + [A] -> [B,A]
```

This property is not a flaw in `StringJoiner`; strings are **ordered** structures. If you want output order independent of scheduling, preserve encounter order or sort. If only an unordered set is needed, do not treat textual output order as a strict invariant when the input itself is unordered.

## 14. Merge Mutates the Destination Without "Consuming" the Source

Two variables:

```java
StringJoiner left = new StringJoiner(",");
StringJoiner right = new StringJoiner("|");

left.add("A");
right.add("B").add("C");

left.merge(right);
```

Afterward:

- `left.toString()` is `A,B|C`.
- `right.toString()` is still `B|C`.
- If `right.add("D")` is called later, `left` **does not automatically become** `A,B|C|D`.
- If `left.add("E")` is called later, `left` becomes `A,B|C,E`, using `left`'s own `","` delimiter.

This works well when an intermediate group needs to be reused across multiple outputs. However, `StringJoiner` is a **mutable object**: if multiple threads hold references and modify it, you still need proper synchronization. The fact that `merge` leaves the source unchanged in tested single-threaded cases **does not** mean concurrent mutations on arbitrary sources/destinations are safe.

### Do You Need to Clone a StringJoiner?

`StringJoiner` does not provide a public copy constructor or `clone` API to deep-copy logical elements. If you need multiple output variants from the same list of elements, keep the **original data list** and build each `StringJoiner` from the list. If you only need the current text result, call `toString()` to obtain an immutable `String`.

### Do Not Use toString to "Recover" Original Elements

Once output contains delimiters matching element content, it cannot be split to recover every original element accurately without an escaping rule. For example, adding `"a,b"` into a joiner with delimiter `","` produces a string with commas, yet that comma **belongs to the data**, not a separator. `merge` does not lose delimiters inside data, nor does it help distinguish them.

## 15. add(null), merge(null), Empty Strings, and Mutable CharSequences

The two methods behave **differently** with null.

### add(null)

Per the Java 8 JavaDoc, `add(null)` **adds the literal string `"null"`**. It neither skips the element nor throws `NullPointerException`.

```java
StringJoiner j = new StringJoiner(",");
j.add(null);
System.out.println(j); // null
```

If a value is genuinely `null` and business policy wants to **skip it**, check before calling `add`:

```java
// Illustrative snippet.
if (value != null) {
    joiner.add(value);
}
```

If you want a different representation, map the value per domain rules beforehand. Do not let the text `null` appear accidentally in user reports if it is meaningless.

### merge(null)

`merge(null)` throws `NullPointerException`; it is not defined as "ignore a null joiner."

```java
// Illustrative snippet.
if (source != null) {
    destination.merge(source);
}
```

Depending on the contract, a null source might be an error to report rather than ignore. Do not unconditionally swallow `NullPointerException`.

### add("") Is Not an Empty Joiner

`add("")` adds an element with zero characters. Delimiters still appear before/after it when adjacent elements exist. That is why `MergeNullAndCharSequenceDemo` produces two consecutive `"|"` characters.

### CharSequence Is Copied Upon add

`StringJoiner.add(CharSequence)` adds a **copy of the character content**. If a mutable `StringBuilder` is passed and later modified, the already-added value does not change.

This differs from storing a mutable reference directly in a `List`. Yet `StringJoiner` itself remains mutable for subsequent `add`/`merge` calls on it.

## 16. Program 6 — null, Empty Strings, and CharSequence Snapshots

File **`MergeNullAndCharSequenceDemo.java`** tests `add(null)`, `add("")`, an element containing a delimiter, copied `StringBuilder` content, and rejection of `merge(null)`.

```java
import java.util.StringJoiner;

public class MergeNullAndCharSequenceDemo {
    static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    public static void main(String[] args) {
        StringJoiner joiner =
            new StringJoiner("|", "[", "]");
        joiner.add(null).add("").add("a,b");

        StringBuilder mutable =
            new StringBuilder("first");
        StringJoiner copied = new StringJoiner(",");
        copied.add(mutable);
        mutable.append("-changed");

        boolean nullMergeRejected = false;
        try {
            joiner.merge(null);
        } catch (NullPointerException ex) {
            nullMergeRejected = true;
        }

        check("[null||a,b]".equals(joiner.toString()),
              "null and empty element rendered");
        check("first".equals(copied.toString()),
              "CharSequence copied at add");
        check(nullMergeRejected,
              "merge null fails");

        System.out.println("joined=" + joiner);
        System.out.println("copied=" + copied);
        System.out.println("builderAfter=" + mutable);
        System.out.println("nullMergeRejected="
            + nullMergeRejected);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 MergeNullAndCharSequenceDemo.java
java MergeNullAndCharSequenceDemo
```

**Verified stdout:**

```text
joined=[null||a,b]
copied=first
builderAfter=first-changed
nullMergeRejected=true
PASS
```

**Explanation:**

1. `add(null)` adds the text `null`.
2. `add("")` adds an empty-string element, producing two consecutive `"|"` separators.
3. Element `"a,b"` contains a comma, while the joiner's delimiter is `"|"`, so its content stays intact.
4. `"first"` was copied when the `StringBuilder` was added; changing the builder to `first-changed` does not modify the already-added value.
5. `merge(null)` throws `NullPointerException`, captured by the test.

This is the behavior of the Java 8 API, not a domain rule accepting arbitrary null values. In real systems, skipping or formatting nulls must be decided by business logic.

## 17. Using merge to Combine Results from Multiple Methods

An easy-to-apply pattern has each helper method return a `StringJoiner` for the slice of data it handles:

```java
// Illustrative snippet, not a standalone program.
static StringJoiner joinNames(List<String> names) {
    StringJoiner result = new StringJoiner(", ", "[", "]");
    for (String name : names) {
        result.add(name);
    }
    return result;
}
```

Combining:

```java
StringJoiner output = new StringJoiner(", ", "[", "]");
output.merge(joinNames(groupA));
output.merge(joinNames(groupB));
String text = output.toString();
```

Advantages:

- Each method processes a group and can be unit-tested independently.
- `merge` avoids repeating `[ ]` wrappers for each group.
- Empty groups are skipped naturally.
- Stringification happens once at the end instead of concatenating wrapped strings and manually trimming them.

**Precondition:** groups should share the **same delimiter and element semantics** if the output needs a uniform flat list. If a group has a different separator or contains data that introduces ambiguity, combine **raw data** before formatting.

### What If Groups Are Processed in a Different Order?

Running the helper for groups A, B, C and calling `merge` in order C, A, B produces output in order C, A, B—it does not automatically sort them back. When groups represent data ranges that require strict order, track group indices and merge in index order, or use a stream with encounter order and a proper collector. `ForkJoin` or `CompletableFuture` will not restore original data order on a `StringJoiner` if you merge as soon as each task finishes.

## 18. When Should You Use Collectors.joining Instead of StringJoiner Directly?

There are three common levels of string operations:

| Task | Typically Appropriate API |
| --- | --- |
| Join a few String literals into one string | `String.join(delimiter, parts...)` |
| Build a string incrementally with prefix/suffix and conditional if/loop adds | `StringJoiner` |
| Convert a Stream into a string with delimiter/prefix/suffix | `Collectors.joining(delimiter,prefix,suffix)` |
| Combine multiple independent StringJoiner accumulators | `StringJoiner.merge` |
| Format text with complex rules, escaping, indentation | `StringBuilder` or an appropriate formatter/serializer |
| Produce standard-compliant CSV/JSON/XML | A format-appropriate serializer/encoder library |

Convenient examples:

```java
List<String> names = Arrays.asList("Ada", "Lin", "Ken");

String a = String.join(" / ", names);
// Ada / Lin / Ken

String b = names.stream()
    .collect(Collectors.joining(" / ", "<", ">"));
// <Ada / Lin / Ken>
```

These snippets assume `import java.util.*` and `import java.util.stream.Collectors`, and are not standalone classes. Both APIs exist in Java 8.

**When you simply want to output a Stream**, `Collectors.joining` is cleaner and clearer than a custom collector with `merge`. When you genuinely have multiple `StringJoiner` objects holding intermediate results, `merge` is direct and avoids duplicating prefix/suffix.

## 19. Do Not Confuse merge with Concatenation, Flattening, Tokenization, and Escaping

Four distinct behaviors:

1. **Raw concatenation:** `a.toString() + b.toString()` joins two complete representations, usually duplicating prefix/suffix.
2. **Content merge:** `a.merge(b)` adds only `b`'s unwrapped content into `a`.
3. **Tokenize then rejoin:** extracts each original element and adds it into a target joiner with a new delimiter. `StringJoiner` provides no API to iterate original elements.
4. **Escape/serialize:** ensures data containing separators or special characters can be parsed back accurately per format; requires an appropriate encoder.

### CSV

Example:

```java
new StringJoiner(",")
    .add("Alice")
    .add("New York, USA")
    .toString();
```

produces a string with an unquoted comma inside the data, without applying CSV quoting rules. A CSV parser could read **three columns** instead of two if you use this output directly as CSV. Use a CSV library with proper quoting/escaping rules.

### JSON

`new StringJoiner(",", "[", "]").add("hello")` produces `[hello]`, which is not a valid JSON array string because string quotes are missing. `merge` does not generate JSON syntax. Use a JSON serializer; do not build JSON with `StringJoiner` on arbitrary data.

### URLs and Base64

`StringJoiner` does not URL-encode, Base64-encode, or escape. When joining Base64 payloads, URL segments, or query parameters, choose a separable framing format and apply the proper encoding. The `"/"` character in standard Base64 is an example that makes `"/"` ambiguous as a delimiter.

### Hierarchical Text

If you want `[root,[leaf1,leaf2]]`, use `add(inner.toString())` to keep `inner`'s brackets, though with data containing brackets or commas the output is still plain text. For real structured data, use an object tree and serializer rather than relying on display formatting.

## 20. Mutability and Thread Safety

`StringJoiner` is a **mutable builder**. Both `add` and `merge` mutate the receiving joiner. It is **not defined as a thread-safe concurrent accumulator**.

Recommended patterns:

- Keep each `StringJoiner` owned by a single method, thread, or processing phase.
- If combining results from multiple threads, let each thread build its **own** joiner, then merge in a coordinated phase with clear ownership.
- In parallel Streams, let a **Collector** manage separate accumulators and call the combiner appropriately.
- Once the result is finalized and ready to share, publish the `String` from `toString()` rather than continuing to share the mutable builder.

**Do not do:**

```java
// Anti-pattern, not a safe runnable example.
StringJoiner shared = new StringJoiner(",");
parallelStream.forEach(shared::add);
```

This allows multiple workers to call `add` concurrently on the same object. There is no guarantee of correctness or output order.

### Should You Put synchronized Around StringJoiner?

If a mutable joiner truly must be shared, you can synchronize every read and write under a single consistent lock, though preserving output order remains a separate problem. In most cases, **not sharing the joiner** and using `collect`/reduction is simpler. Do not assume synchronizing only around `merge` is sufficient if other code calls `add` or `toString` without the same lock protocol.

### Thread Safety Is Different from Deterministic Ordering

Even when a shared accumulator is guarded by a lock, the result may reflect **thread arrival order** rather than original data order. For stable results, preserve indices/encounter order or sort before string generation. Thread-safe mutation does not automatically yield business determinism.

## 21. Source State After Merge and Result Reuse

Common questions:

**If B merges A (`B.merge(A)`), is A cleared?**  
No, per observed API behavior in valid usage; A can still be used with `toString()`/`add()` after merging, and B retains the content merged at that moment.

**Should one StringJoiner be reused across different results?**  
Possible if mutation and usage lifecycle are tightly controlled. However, if results must remain independent or are processed concurrently, allocate separate accumulators to avoid shared mutable state.

**Can you keep a StringJoiner and merge the same source multiple times?**  
You can call `merge` multiple times, though **its content will be added repeatedly** if the source is non-empty. The API does not track "this source was already merged." In aggregation pipelines requiring deduplication, deduplicate by ID/key in the business layer.

**If the source is empty and has a non-empty `setEmptyValue`, does `merge` add `emptyValue`?**  
No. That is an empty representation, not an element.

**What if the source only called `add("")`?**  
The source is no longer empty; merging creates an empty-content element in the destination, which can change the destination's empty-state representation.

**What if the source has the same prefix/suffix as the destination?**  
`merge` still strips the source's wrappers, so no nested wrappers appear. This is what you want for a flat list.

**What if the source has a different delimiter from the destination?**  
The source's delimiter stays intact inside the merged block rather than being normalized to the destination's delimiter.

## 22. What Does length() Count?

`StringJoiner.length()` returns the length of the **current string representation**, equivalent to `toString().length()`.

This means:

- Includes prefix/suffix once the joiner has elements.
- Includes delimiters and added/merged content.
- When the joiner is empty, may be the length of `prefix+suffix` or `emptyValue` depending on configuration.
- Uses Java's `String.length()` counting: **number of UTF-16 code units**, not necessarily grapheme clusters or visible characters.

Hence `length()` is neither "number of added elements" nor "number of merged results." `StringJoiner` has no public `size()` method returning element count. If element counts are needed for reporting or checks, count from the input data or maintain a semantically accurate counter.

**Unicode example:** an emoji outside the BMP can occupy two UTF-16 code units in Java. Do not use `length()` to assert visible character count or UI width. If a network payload byte limit is needed, measure byte count after encoding with the appropriate `Charset`, not `StringJoiner.length()`.

## 23. Testing merge as a Business Unit

A thorough test suite should cover:

| Test Case | Input | Key Expected Result |
| --- | --- | --- |
| Normal merge | Both destination and source have content | Destination's wrappers, source content without wrappers |
| Different source prefix/suffix | `[A]` + `{B}` | No nested `{ }` |
| Different source delimiter | Destination `"/"`, source `";"` | Source delimiter preserved |
| Vacant source | `add` never called on source | Destination unchanged |
| Source with `setEmptyValue` | Source `emptyValue="N/A"` | `"N/A"` is not merged |
| Source called `add("")` | One empty-string element | Destination exits empty state |
| Empty target, non-empty source | `merge` into joiner with no elements | Gets source content using target's wrappers |
| Null source | `merge(null)` | `NullPointerException` |
| Null element | `add(null)` | Appends text `"null"` |
| Mutable `CharSequence` | Add `StringBuilder`, then mutate builder | Added content keeps snapshot copy |
| Reused source | `source.add(...)` after merge | Destination does not automatically change |
| Repeated merge of same source | `merge(source)` twice | Source content appears twice |
| Destination object identity | `returned == target` | `true` |
| Chaining | `a.merge(b).add("X")` | Returns destination, chainable |
| `add(inner.toString())` vs `merge` | Source has wrappers | Two distinct outputs |
| Grouping difference with differing delimiters | Merge b/c in two tree structures | Results can differ |
| Sequential collector | Ordered stream | Output matches expected |
| Parallel collector | Ordered stream, non-CONCURRENT collector | Output matches sequential model |
| Empty stream | Zero elements | Produces `prefix+suffix` or empty value per contract |
| Partitioned stream | Merging similarly configured accumulators | No duplicated wrappers |
| Concurrent shared joiner | Multiple threads calling `add` on one object | Never assumed thread-safe |
| Data containing delimiter | `"a,b"` with separator `","` | Not auto-escaped |
| CSV/JSON formatting | Data containing quotes/separators | Not a serializer |
| Length | `length` and `toString().length` | Equal; not element count |

One note on running parallel tests: getting the right output across 20 runs does not prove an arbitrary custom algorithm is thread-safe in all situations, though it verifies consistency for the example. In real applications, verify collector invariants—especially associativity/identity, encounter order, and absence of side effects.

## 24. Common Design Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Merging via `target.add(source.toString())` expecting wrappers gone | `add` inserts the whole representation as one element | Use `merge` to strip wrappers |
| Using `merge` while wanting nested group preserved | `merge` drops source prefix/suffix | Use `add(source.toString())` or a serializer |
| Assuming source delimiter becomes target delimiter | `merge` keeps source text intact | Combine from the raw element list |
| Thinking `merge` splits and adds elements individually | Source exposes no element-list API | Keep data model before formatting |
| Merging an empty source expecting `emptyValue` to appear | Empty source is ignored | Add `emptyValue` explicitly if business wants it |
| Assuming `add("")` stays empty | One `add` marks joiner non-empty | Distinguish empty element from zero elements |
| Passing `merge(null)` | Contract forbids null | Validate source |
| Passing `add(null)` expecting it to be skipped | API appends `"null"` | Filter/map null per domain |
| Calling `parallelStream().forEach(shared::add)` | `StringJoiner` is not thread-safe | Use Collector or per-task joiner |
| Marking a `StringJoiner` collector `CONCURRENT` | Multiple threads may mutate one accumulator unsafely | Do not set `CONCURRENT` |
| Mixing different delimiters in a collector | Grouping alters output | Consistent supplier, normalized input |
| Expecting parallel callbacks to run in data order | Scheduler does not guarantee execution order | Rely on encounter order or sort |
| Using `merge` to generate CSV/JSON | Does not auto-escape/quote | Use a standard serializer |
| Using `StringJoiner.length()` to count elements | `length` is text length | Count from input |
| Using `length()` as byte size | Java `String.length` counts UTF-16 | Encode and count bytes |
| Calling `toString()` repeatedly in a large loop | Creates unnecessary intermediate strings | Accumulate first, stringify once |
| Thinking `merge` clears the source | Source remains usable | Manage lifecycle clearly |
| Thinking mutating source after merge updates destination | `merge` keeps no live link to source | Re-merge when fresh output is needed |
| Merging the same source twice expecting no duplicates | `merge` does not deduplicate | Deduplicate in the data layer |
| Splitting formatted output to parse it back | Delimiters can exist inside data | Keep structured data or use an escape scheme |
| Using `StringJoiner` like a Base64 library | Joiner only joins text | Use `Base64.Encoder`/`Decoder` for encoding |

## 25. Practice Exercises with Answers

### Exercise 1 — Whose Wrappers?

**Prompt:** A = `new StringJoiner(",", "[", "]").add("x")`, B = `new StringJoiner("|", "{", "}").add("y").add("z")`. After `A.merge(B)`, what is `A.toString()`?

**Answer:** `[x,y|z]`. Destination keeps `[ ]`, drops `{ }`, and keeps delimiter `|` inside source content.

### Exercise 2 — Destination or Source Mutated?

**Prompt:** `StringJoiner x = a.merge(b)`. Is `x == a` true or false?

**Answer:** true. `merge` returns `this`, i.e., `a`; `a` is updated, while `b` is not drained.

### Exercise 3 — Custom Empty Source

**Prompt:** B was just created, `B.setEmptyValue("EMPTY")` was called, and nothing was added. Does `A.merge(B)` add `EMPTY` to A?

**Answer:** no. B is still empty by API definition, so `merge` has no effect.

### Exercise 4 — Empty-String Element

**Prompt:** B called `add("")`; is B still considered empty?

**Answer:** no. Even though the element's content is empty, B received an element, so merging can mutate A.

### Exercise 5 — Two Delimiters

**Prompt:** A uses `"/"` and holds `"east"`. B uses `";"` and holds `"north"` and `"south"`. Does `A.merge(B)` replace `;` with `/`?

**Answer:** no. The resulting representation is `east/north;south`.

### Exercise 6 — Nested Group Formatting

**Prompt:** To get `(root,[child1,child2])`, should you use `outer.merge(inner)` or `outer.add(inner.toString())`?

**Answer:** `outer.add(inner.toString())` if you want to keep `inner`'s `[ ]`. `merge` drops source wrappers.

### Exercise 7 — Collector Combiner

**Prompt:** A Collector supplies a new `StringJoiner` and adds each element with `add`. What should the combiner be?

**Answer:** typically `StringJoiner::merge` if all accumulators share the same configuration and satisfy the collector's identity/associativity rules.

### Exercise 8 — Thread Safety

**Prompt:** Share one `StringJoiner` and call `parallelStream().forEach(joiner::add)`. Is this safe by default?

**Answer:** no. `StringJoiner` is not a concurrent accumulator. Use `collect(Collectors.joining(...))` or a custom collector with independent accumulators and a proper combiner.

### Exercise 9 — Parallel Ordering

**Prompt:** Fork multiple tasks and merge each directly into a destination joiner as soon as it finishes. Is output guaranteed to follow task index order?

**Answer:** no, if merging by completion order. Keep index/encounter order, sort, or use a collector with an appropriate ordering contract.

### Exercise 10 — null

**Prompt:** Do `add(null)` and `merge(null)` have the same outcome?

**Answer:** no. `add(null)` appends `"null"`; `merge(null)` throws `NullPointerException`.

### Exercise 11 — Source After Merge

**Prompt:** `A.merge(B)`, then `B.add("new")`. Does A automatically gain `"new"`?

**Answer:** no. A received B's content at merge time and keeps no live link to builder B.

### Exercise 12 — CSV

**Prompt:** Data has two fields `"Alice"` and `"New York, USA"`. Is `StringJoiner(",")` enough to export valid two-column CSV?

**Answer:** no. The second field contains a comma and requires CSV quoting/escaping. `StringJoiner` is not a CSV serializer.

### Exercise 13 — Base64

**Prompt:** Two standard Base64 payloads may contain `/`. Is joining them with delimiter `/` easy to split back cleanly?

**Answer:** not reliably, because the delimiter can appear inside payloads. Use framing or an encoding/serialization format with unambiguous separation rules.

### Exercise 14 — Length

**Prompt:** A joiner has two elements and long prefix/suffix. Does `length()` return 2?

**Answer:** no. It returns the number of UTF-16 code units in `toString()`, including wrappers, delimiters, and content.

### Exercise 15 — Same Delimiter, Multiple Source Elements

**Prompt:** A uses comma, B also uses comma. `A.merge(B)` looks like multiple elements added individually. Does that mean `merge` makes B's element list iterable later?

**Answer:** no. That is purely a text representation; the API exposes no original element iterable after merging. To process individual elements logically, keep the original collection.

### Exercise 16 — Changing Grouping

**Prompt:** Are `a.merge(b).merge(c)` and `a.merge(b.merge(c))` guaranteed equal for arbitrary delimiters?

**Answer:** no. When sources use different delimiters, how merged blocks are nested can change the output, as verified in `MergeGroupsDemo`.

## 26. Self-Check Questions

**1.** What does `StringJoiner.merge` add from the source? — Content without prefix/suffix, as one next element if the source is non-empty.

**2.** Does `merge` modify the source? — No in demonstrated API usage; the source remains usable.

**3.** What does `merge` return? — The destination `StringJoiner` itself, for chaining.

**4.** If the source is empty and has `setEmptyValue("N/A")`, does `merge` put `N/A` into the target? — No.

**5.** Is a source that called `add("")` still empty? — No.

**6.** Is a source delimiter differing from the target's rewritten? — No; it stays inside the source block's content.

**7.** When you want to keep the source group's brackets, what do you use? — `add(source.toString())` instead of `merge`.

**8.** When you want to drop the source's brackets, what do you use? — `merge(source)`.

**9.** Should `merge` be used to parse JSON/CSV? — No.

**10.** Is `StringJoiner` thread-safe for concurrent `add` calls from multiple threads? — No such guarantee exists.

**11.** In a Collector, what can be used as the combiner? — `StringJoiner::merge` with a consistent supplier and valid contract.

**12.** What is the most concise way to join a Stream with prefix/suffix? — `Collectors.joining(delimiter,prefix,suffix)`.

**13.** What does `add(null)` do? — Appends the literal string `null`.

**14.** What does `merge(null)` do? — Throws `NullPointerException`.

**15.** What does `length()` measure? — The number of UTF-16 code units in the `toString()` representation.

**16.** Does merging the same source twice deduplicate it automatically? — No.

**17.** Does merging formatted joiners convert delimiters inside element data into the target delimiter? — No.

**18.** Is `StringJoiner` used to produce Base64? — No; Base64 encoding is a separate API.

**19.** Must a parallel stream output follow worker completion order? — No; encounter order and the collector contract govern the order.

**20.** If business logic needs individual elements after merging, what should be kept? — The original collection/structured model, not just the joined string.

## Official Documentation

- [Java SE 8 — StringJoiner](https://docs.oracle.com/javase/8/docs/api/java/util/StringJoiner.html): constructors, `add`, `merge`, `setEmptyValue`, `length`, `toString`, and empty-state definition.
- [Java SE 26 — StringJoiner](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/StringJoiner.html): confirms `StringJoiner` and `merge` remain current APIs.
- [Java SE 8 — Collectors](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collectors.html): `joining` with delimiter/prefix/suffix.
- [Java SE 8 — Collector](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collector.html): supplier, accumulator, combiner, finisher, identity, and associativity.
- [Java SE 8 — Stream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Stream.html): collect, parallel, encounter order.
- [Java SE 8 — String](https://docs.oracle.com/javase/8/docs/api/java/lang/String.html): `String.join` and `String.length`.
- [Java SE 8 — CharSequence](https://docs.oracle.com/javase/8/docs/api/java/lang/CharSequence.html): character sequence interface contract.
- [Java SE 8 — Base64](https://docs.oracle.com/javase/8/docs/api/java/util/Base64.html): Base64 byte encoding/decoding API, independent of `StringJoiner`.

**Remember:** `StringJoiner.merge(other)` **mutates the destination joiner**, keeps the destination's prefix/suffix and delimiter, strips the source's prefix/suffix, and adds the source's content as one block if the source is non-empty. It **does not re-parse individual elements**, does not rewrite internal source delimiters, does not use an empty source's `emptyValue`, and does not automatically make structured output valid CSV/JSON. In Streams, `StringJoiner::merge` is a useful combiner when accumulators share a consistent configuration and the collector obeys ordering/identity/associativity rules; for simple Stream joining, prefer `Collectors.joining`. Keep each `StringJoiner` private to its accumulation phase and never share a mutable joiner across parallel threads without synchronization.
