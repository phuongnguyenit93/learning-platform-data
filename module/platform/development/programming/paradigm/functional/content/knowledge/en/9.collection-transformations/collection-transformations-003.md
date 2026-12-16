# Flattening (`flatten`) and `flatMap` on Nested Data

In real-world data, a collection often contains **subcollections**: an order has multiple line items, a classroom has a list of students, an article has multiple tags, an API call returns multiple pages, a tree has multiple branches. When we need to process all inner elements, we encounter the **flatten** operation: turning nested groups into a single stream or list of elements at the inner level.

Suppose:

```text
Groups:
[
  [1, 2],
  [],
  [3],
  [4, 5]
]
```

Flattening **one level**:

```text
[1, 2, 3, 4, 5]
```

In Java 8:

```java
List<List<Integer>> groups = Arrays.asList(
    Arrays.asList(1, 2),
    Collections.emptyList(),
    Collections.singletonList(3),
    Arrays.asList(4, 5)
);

List<Integer> flattened = groups.stream()
    .flatMap(List::stream)
    .collect(Collectors.toList());

System.out.println(flattened); // [1, 2, 3, 4, 5]
```

This example uses `java.util.List`, `Arrays`, `Collections`, and `java.util.stream.Collectors`. `flatMap` maps each source element to a **substream**, then concatenates the substreams in the source's encounter order when encounter order is defined.

Compare:

```java
groups.stream().map(List::stream);
```

Here the result is still `Stream<Stream<Integer>>`: each group becomes a stream, **not yet flattened**. The `flat` in `flatMap` is a meaningful difference in **data type structure**, not just shorter syntax.

This lesson belongs to the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module. It situates `flatten` and `flatMap` in FP thinking: **pure functions**, immutable data, higher-order functions, composition, handling missing elements, reasoning about side effects, and Functor/Monad-like principles. The emphasis is understanding **which collection is flattened, to what depth, what information is kept or lost, and the cost of those choices**.

**Scope:** Primary illustrations use **Java 8+** with no external libraries required. `Stream.flatMap` was introduced in Java 8; `Optional.stream()` only exists since Java 9, so the lesson explicitly shows Java 8-compatible alternatives. A Java `Stream` **is not a storage collection**, most intermediate operations are **lazy**, and a stream is typically consumed only once. The lesson includes a self-contained Java 8 program with checks on data containing empty groups, missing elements, parent–child relationships, and result ordering.

## Learning Objectives

After this lesson, learners can:

1. Describe **one-level flattening** over `List<List<T>>`.
2. Distinguish the result types of `map`, `flatten`, and `flatMap`.
3. Explain the equation `flatMap(f, xs) = flatten(map(f, xs))`.
4. Read and write `Stream.flatMap` in Java 8 with lambdas returning `Stream`.
5. Know when to use `map` instead of `flatMap` to avoid accidentally losing group boundaries.
6. Predict element ordering and empty groups in results.
7. Preserve parent information (*provenance*) using data types carrying keys/IDs.
8. Distinguish **one-level flattening** from **recursive flattening**.
9. Purposefully combine `flatMap` with `filter`, `map`, `collect`, and `groupingBy`.
10. Transform `Optional<Optional<T>>` and understand `Optional.flatMap`.
11. Understand differences between `Stream.flatMap` and `Optional.flatMap`: function types, semantics, element counts.
12. Explain why `Optional.stream()` does not run on Java 8 and provide compatible alternatives.
13. Identify `null` in sources or callback results and design explicit policies.
14. Understand the impact of lazy evaluation, side-effect ordering, and terminal operations.
15. Avoid using `flatMap` to sneakily open files/resources and abandon ownership.
16. Analyze time, allocation, output data volume, and combinatorial explosion risks.
17. Understand the three intuitive laws of `flatMap`/`bind` on `List` with pure functions.
18. Write example-based tests and property tests for order, associativity, emptiness, and source immutability.
19. Choose between collection loops and streams to fit readability and system requirements.
20. Apply `flatMap` to order problems, data selection, and building reviewable pipelines.

## 1. `flatten` Is a Structural Transformation, Not Arithmetic

A list of lists can be represented as:

```text
List<List<A>>
```

**One-level** `flatten` strips **one `List` wrapper layer**:

```text
flatten : List<List<A>> -> List<A>
```

Example:

```text
input  = [[10,20], [30], [], [40,50]]
output = [10,20,30,40,50]
```

**It is not**:

- Summing `10+20+...`.
- Transforming each element into another element.
- Reordering/sorting numbers.
- Removing duplicates.
- Recursively stripping every nesting level regardless of data.

`flatten` changes **container shape**. Element values can stay intact if the operation is solely `flatten`, while group boundaries are removed.

### Two Contract Questions

Before flattening, ask:

1. **Do we need to retain which group an element came from?**
2. **Are group order and intra-group order part of the expected result?**

If the answer to (1) is "yes", do not flatten into a plain `List<Item>` that discards the parent key; **attach metadata** to each item before or during `flatMap`.

If the answer to (2) is "yes", use sources with encounter order and avoid operations that return unguaranteed ordering.

## 2. `map` Preserves the Outer Group Structure

Given:

```text
groups = [[1,2], [3]]
```

`map(f)` on the outer collection runs `f` **once per group**:

```text
map(sum, groups) = [3, 3]
```

The result still has one element per group. A `map` only changes the **value** of each source element; it does not automatically concatenate sublists returned by the mapper.

Example of `map` turning each group into a list of doubled numbers:

```java
List<List<Integer>> doubledGroups = groups.stream()
    .map(group -> group.stream()
        .map(n -> n * 2)
        .collect(Collectors.toList()))
    .collect(Collectors.toList());
```

Result:

```text
[[2,4], [6]]
```

**It is still `List<List<Integer>>`**. This can be completely appropriate when a client wants per-group totals, sectioned display, or preserved partitions.

### `map` and `flatMap` Are Not the Same Operation

```text
map       : List<A> -> List<B>
flatMap   : List<A> -> List<B>, when f : A -> List<B>
```

The abbreviated signatures above describe the outermost result, yet `flatMap` has a crucial property: **the callback returns zero, one, or many elements**. With `map`, each `A` contributes **one `B`**; with `flatMap`, one `A` can contribute **0, 1, or many `B`s**.

In Java Streams, the exact type shapes are:

```text
map     : Stream<A> × (A -> B)         -> Stream<B>
flatMap : Stream<A> × (A -> Stream<B>) -> Stream<B>
```

This is a **one-to-many** transformation.

## 3. Separating `map` and `flatten` to Understand `flatMap`

Suppose:

```text
f : Integer -> List<Integer>
f(n) = [n, -n]
```

With `xs = [1, 2, 3]`:

```text
map(f, xs)
  = [[1,-1], [2,-2], [3,-3]]

flatten(map(f,xs))
  = [1,-1,2,-2,3,-3]
```

Therefore:

\[
flatMap(f,xs)=flatten(map(f,xs))
\]

Visualization:

```mermaid
flowchart LR
    A["[1,2,3]"] -->|map n -> [n,-n]| B["[[1,-1],[2,-2],[3,-3]]"]
    B -->|flatten 1 level| C["[1,-1,2,-2,3,-3]"]
    A -->|flatMap same f| C
```

This is a **structural result equality** in the `List` model with well-behaved callbacks. A lazy `Stream` implementation can **avoid materializing** the intermediate nested list illustrated on the `map`-then-`flatten` side.

### Java

```java
Stream<Integer> result = Stream.of(1, 2, 3)
    .flatMap(n -> Stream.of(n, -n));
```

Result when the terminal traverses everything:

```text
[1, -1, 2, -2, 3, -3]
```

`flatMap` is not "faster `map`", rather **`map` followed by concatenating the nested layer produced by the mapper**.

## 4. Zero, One, Many: Output Cardinality

A mapper for `flatMap` can return:

```text
f(a) = []           -> 0 elements
f(a) = [b]          -> 1 element
f(a) = [b1,b2,b3]   -> 3 elements
```

Example:

```java
List<String> words = Arrays.asList(
    "functional programming",
    "",
    "map flatMap"
);

List<String> tokens = words.stream()
    .flatMap(line -> Arrays.stream(line.split(" ")))
    .filter(token -> !token.isEmpty())
    .collect(Collectors.toList());
```

Result:

```text
["functional", "programming", "map", "flatMap"]
```

Here `filter` removes empty tokens; do not infer that `flatMap` itself is always responsible for dropping empty strings.

**Note on Java's `split`:** regex rules and handling of whitespace/empty splits have specific details. For a production tokenizer, define Unicode whitespace, multiple spaces, punctuation, and empty cases explicitly. This example aims only to illustrate one line yielding multiple tokens.

### Output Element Count

If a source has `n` elements and each mapper returns a finite substream of size \(k_i\), then:

\[
|\text{output}|=\sum_{i=1}^{n}k_i
\]

That is why `flatMap` can **shrink**, **preserve**, or **amplify** element count relative to the input. There is no guarantee that output size equals source size.

## 5. Flattening a List of Lists in Java 8

A complete example of the basic operation:

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

public class FlattenListsExample {
    public static void main(String[] args) {
        List<List<String>> teams = Arrays.asList(
            Arrays.asList("An", "Bình"),
            Collections.emptyList(),
            Arrays.asList("Chi", "Dũng")
        );

        List<String> members = teams.stream()
            .flatMap(List::stream)
            .collect(Collectors.toList());

        System.out.println(members);
        // [An, Bình, Chi, Dũng]
    }
}
```

**Points to read carefully:**

- `teams.stream()` is `Stream<List<String>>`.
- `List::stream` turns **each** `List<String>` into `Stream<String>`.
- `flatMap` produces a `Stream<String>`.
- `collect(toList())` materializes the `List<String>` result.
- Empty groups contribute **0** elements.
- With a `List` source having encounter order, sequential `flatMap` with this collector preserves element order in this example.
- Java 8's `toList()` collector **does not promise** an immutable `List`; if result protection is needed, copy/wrap per contract.

### Does Not Automatically Mutate the Source List

The operations above only read `teams` in the example. However, Java's `List` **can be mutable**. The Stream API does not automatically make source lists or elements deeply immutable. In a context where another thread mutates the source, concurrent modification and visibility must be evaluated separately.

## 6. Caution: One-Level Flattening Does Not Remove All Nesting Levels

Given:

```text
[
  [[1,2], [3]],
  [[4]]
]
```

of type:

```text
List<List<List<Integer>>>
```

Flattening **once**:

```text
[[1,2], [3], [4]]
```

still has type:

```text
List<List<Integer>>
```

Flattening **twice**:

```text
[1,2,3,4]
```

has type:

```text
List<Integer>
```

Java:

```java
List<Integer> result = nested3.stream()
    .flatMap(List::stream)
    .flatMap(List::stream)
    .collect(Collectors.toList());
```

`nested3` is assumed to be an already-declared `List<List<List<Integer>>>`. Each `flatMap(List::stream)` peels off exactly **one `List` layer**.

**Avoid saying "flatten all" if you really mean a specific depth.** For fixed nesting levels, the generic type signature indicates how many layers remain. For arbitrary-depth data (such as JSON), recursive traversal or another composite structure is needed, with a clear definition of what counts as a leaf.

## 7. Nested Data Containing Multiple Object Types Beyond `List<List<T>>`

A business model:

```text
Customer
  -> Orders
       -> OrderLines
```

There is no direct `List<List<OrderLine>>` if each `Order` also carries `orderId`, `status`, and `createdAt`.

We have:

```java
List<Customer> customers;
```

and the relationships:

```text
Customer.orders : List<Order>
Order.lines     : List<OrderLine>
```

To retrieve every order line:

```java
List<OrderLine> allLines = customers.stream()
    .flatMap(customer -> customer.orders().stream())
    .flatMap(order -> order.lines().stream())
    .collect(Collectors.toList());
```

This snippet is **Java pseudocode** with domain types and accessors undeclared here. The key point: one `flatMap` transitions from `Customer` to `Order`; the next transitions from `Order` to `OrderLine`.

**Customer and order attribution can be lost** if only `OrderLine` is kept without carrying parent keys. The practice example will illustrate **attaching `orderId`** while flattening.

## 8. Losing Group Boundaries and How to Preserve Provenance

Suppose:

```text
Order O-1 -> [Line A, Line B]
Order O-2 -> []
Order O-3 -> [Line C]
```

Flattening:

```text
[Line A, Line B, Line C]
```

From that list, you **cannot infer** that `Line C` belonged to `O-3` if `Line` lacks that information. A projection preserving parent keys:

```text
[
  (O-1, Line A),
  (O-1, Line B),
  (O-3, Line C)
]
```

Java concept:

```java
List<LineRef> refs = orders.stream()
    .flatMap(order -> order.lines().stream()
        .map(line -> new LineRef(order.id(), line)))
    .collect(Collectors.toList());
```

`LineRef` is an application value object carrying `orderId` and the order line.

### Parent Keys Are Not Always Necessary

If the goal is merely the **total number of units sold**, parent keys may not be needed on each element. Yet for refund reports, data lineage, auditing, or customer-scoped authorization, provenance **can be a mandatory business requirement**.

The right choice is **keeping the exact information needed downstream**, rather than flattening blindly and trying to recover groups from result order later.

## 9. Does `flatten` Preserve Order and Duplicates?

With a **List of Lists** and a sequential pipeline preserving encounter order:

```text
[[1,2], [2], [], [3,1]]
```

yields:

```text
[1,2,2,3,1]
```

**Duplicates are preserved**: both `2`s remain, and `flatMap` does not call `distinct()`.

**Order is preserved** by source group order and intra-group element order, provided sources/substreams have encounter order and the pipeline does not drop ordering constraints.

### What About `HashSet`?

If the source is a `HashSet`, iteration order **is not guaranteed** like a `List`. `flatMap` does not fabricate a stable encounter order from a source that lacks one. When order is part of the contract, choose an order-preserving structure or sort **intentionally**.

### When Calling `distinct`

```java
List<Integer> unique = groups.stream()
    .flatMap(List::stream)
    .distinct()
    .collect(Collectors.toList());
```

`distinct()` adds a **deduplication rule by `equals`**, altering element count and incurring state-tracking cost. This is an **additional** transformation, not an inherent property of `flatMap`.

## 10. Combining `filter` with `flatMap`: Filter Placement Expresses Intent

Two variants:

```java
List<Line> lines = orders.stream()
    .filter(order -> order.active())
    .flatMap(order -> order.lines().stream())
    .collect(Collectors.toList());
```

and:

```java
List<Line> lines = orders.stream()
    .flatMap(order -> order.lines().stream())
    .filter(line -> line.quantity() > 0)
    .collect(Collectors.toList());
```

They differ in the **level being filtered**:

- Filtering **orders** before flattening: keeps lines only from active orders.
- Filtering **lines** after flattening: keeps lines with `quantity > 0`, regardless of whether the order is active unless filtered elsewhere.

If both are needed:

```java
List<Line> lines = orders.stream()
    .filter(Order::active)
    .flatMap(order -> order.lines().stream())
    .filter(line -> line.quantity() > 0)
    .collect(Collectors.toList());
```

These snippets illustrate with hypothetical `Order` and `Line`; a complete Java 8 program uses concrete fields/accessors.

**You cannot freely swap parent filtering and child filtering** if predicates inspect different data. Placing `filter` at the right **structural level** is a design decision, not just a speed optimization.

## 11. `flatMap` Is Not `filter`: Drop or Expand?

`flatMap` can be used to **select and duplicate elements**, for example:

```java
Stream<String> normalized = Stream.of(
        "ok",
        "",
        "review"
    )
    .flatMap(text -> text.isEmpty()
        ? Stream.empty()
        : Stream.of(text, text.toUpperCase(Locale.ROOT)));
```

Result:

```text
["ok", "OK", "review", "REVIEW"]
```

This is a one-to-many operation: empty strings contribute 0, others contribute 2.

If the intent is solely **removing invalid elements** without expanding, `filter` is usually clearer:

```java
Stream<String> valid = values.stream()
    .filter(s -> !s.isEmpty());
```

If the intent is transforming **one element into one element**, `map` usually expresses intent better:

```java
Stream<String> upper = values.stream()
    .map(s -> s.toUpperCase(Locale.ROOT));
```

**Do not overuse `flatMap`** to simulate every `map` or `filter`; pick the operator matching the true cardinality of the transformation.

## 12. How Does `flatMap` Differ from a Cartesian Product?

By nesting `flatMap` calls, a source element can be paired with **multiple options**. Example:

```java
List<String> colors = Arrays.asList("Red", "Blue");
List<String> sizes = Arrays.asList("S", "M");

List<String> variants = colors.stream()
    .flatMap(color -> sizes.stream()
        .map(size -> color + "-" + size))
    .collect(Collectors.toList());
```

Result:

```text
["Red-S", "Red-M", "Blue-S", "Blue-M"]
```

This is the **Cartesian product** of two lists expressed via `flatMap` and `map`:

\[
|Colors \times Sizes|=|Colors|\cdot|Sizes|
\]

With `k` option lists of sizes \(n_1,\ldots,n_k\), the number of combinations can be:

\[
N=\prod_{i=1}^{k}n_i
\]

Do not confuse this with simple flattening, whose output size equals the **sum of group sizes**.

### Combinatorial Explosion

Three lists of 1,000 options each can produce **one billion combinations**. A lazy pipeline does not materialize everything upfront, yet a terminal `collect(toList())` will attempt to store the result and can exhaust memory.

Bound input sizes, filter early when logic permits, paginate/stream, or choose a different algorithm. `flatMap` is an expressive tool; it does not eliminate the cost of output volume.

## 13. Flattening While Retaining Parent–Child Key Pairs

A crucial pattern for business data:

```java
List<LineRef> flattened = customers.stream()
    .flatMap(customer -> customer.orders().stream()
        .flatMap(order -> order.lines().stream()
            .map(line -> new LineRef(
                customer.id(),
                order.id(),
                line
            ))))
    .collect(Collectors.toList());
```

`LineRef` holds `customerId`, `orderId`, and `line`; the domain types here are pseudocode with accessors. Creating `LineRef` is a **contextual projection**.

Reading by level:

```text
Customer
  -> each Customer opens its Orders
  -> each Order opens its Lines
  -> each Line gets tagged with CustomerId, OrderId
  -> concatenate LineRefs into one list
```

As a result, callers can:

- Aggregate by `customerId`.
- Audit which order a line belongs to.
- Report errors citing the exact `orderId` and failing line.
- Regroup by order if needed.
- Avoid confusing the same SKU appearing across two distinct orders.

### Should Metadata Be Captured Inside Nested Mappers?

The outer mapper has access to `customer`, and the inner mapper has access to `order`, so closures within the same expression retain context:

```java
customer -> customer.orders().stream()
    .flatMap(order -> order.lines().stream()
        .map(line -> new LineRef(
            customer.id(),
            order.id(),
            line
        )))
```

This is an example of **intentional closure capture** to attach parent keys. If `customer` is a massive object or the `Stream` is held long-term, check reference lifetimes. Do not automatically label all captures bad; manage lifecycles and retain only needed data.

## 14. Reversing: `groupingBy` Does Not Undo All Lost Information

Given a `List<LineRef>` carrying `orderId`, we can group:

```java
Map<String, List<LineRef>> byOrder = refs.stream()
    .collect(Collectors.groupingBy(
        ref -> ref.orderId
    ));
```

However, this is **not a perfect inverse** of `flatten`:

- Empty orders **have no `LineRef`**, so they vanish from the grouped result.
- Group iteration order in `HashMap` is not guaranteed.
- Two orders sharing the same ID due to corrupt data may merge together.
- Metadata not saved in `LineRef` cannot be reconstructed.
- There is no guarantee of preserving the *exact original boundary positions* of every group.

If key encounter order is needed during iteration, choose:

```java
Map<String, List<LineRef>> byOrder = refs.stream()
    .collect(Collectors.groupingBy(
        ref -> ref.orderId,
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

`LinkedHashMap` remembers the order of **first appearance of each key** in an ordered sequential pipeline, yet it still cannot recover lost empty groups.

**Takeaway:** `flatten` is a lossy operation regarding **outer partitioning** unless separate metadata is preserved. Reconstructing exact original structure typically requires carrying extra data such as empty group lists, group IDs, and source positions.

## 15. `Optional.map` Returns Nested `Optional` When Mapper Returns `Optional`

In Java 8:

```java
Optional<String> text = Optional.of("42");

Optional<Optional<Integer>> nested = text.map(
    raw -> parsePositiveInt(raw)
);
```

`parsePositiveInt` is assumed to return `Optional<Integer>`.

Type tracing:

```text
text                         : Optional<String>
parsePositiveInt             : String -> Optional<Integer>
text.map(parsePositiveInt)   : Optional<Optional<Integer>>
```

If we simply want "an integer value after parsing, if successful", we usually want:

```text
Optional<Integer>
```

and that is the job of `flatMap`.

### `Optional.flatMap`

```java
Optional<Integer> parsed = text.flatMap(
    raw -> parsePositiveInt(raw)
);
```

Type:

```text
flatMap : Optional<A> × (A -> Optional<B>)
       -> Optional<B>
```

Read as:

- If source is `Optional.empty()`, do not run the mapper and return `empty`.
- If source holds `A`, call the mapper with `A`.
- The mapper returns `Optional<B>`; the result **is not wrapped in another `Optional` layer**.

### Difference Between `Optional.map` and `Optional.flatMap` on Null Callbacks

In Java 8:

```java
Optional.of("x").map(s -> null)
```

returns `Optional.empty()` because `map` wraps the result using `ofNullable` semantics. Meanwhile:

```java
Optional.of("x").flatMap(s -> null)
```

**throws `NullPointerException`**: the `flatMap` mapper is expected to return a non-null `Optional`.

This is a specific API detail and must not be equated with `Stream.flatMap` or a general mathematical concept.

## 16. `List<Optional<T>>` Can Be Flattened to `List<T>`

Suppose a series of lookups yields:

```java
List<Optional<String>> results = Arrays.asList(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("B")
);
```

Goal:

```text
[Some("A"), None, Some("B")]
       ->
["A", "B"]
```

### Java 8-Compatible Approach

```java
List<String> values = results.stream()
    .flatMap(opt ->
        opt.map(Stream::of)
            .orElseGet(Stream::empty))
    .collect(Collectors.toList());
```

Type tracing:

```text
opt                 : Optional<String>
opt.map(Stream::of) : Optional<Stream<String>>
orElseGet(...)      : Stream<String>
flatMap             : Stream<String>
```

`orElseGet(Stream::empty)` produces an empty stream when `Optional` is absent. This preserves the order of present `Optional` values when the source is a `List`.

### Java 9 and Later

Since Java 9, `Optional<T>` has a `stream()` method:

```java
List<String> values = results.stream()
    .flatMap(Optional::stream)
    .collect(Collectors.toList());
```

**Do not run this Java 9 snippet on JDK 8.** Choose APIs based on JDK version, not lesson titles.

### Should `None` Always Be Dropped Like This?

No. If an `Optional.empty()` corresponds to a missing record that requires error reporting, flattening to `List<T>` loses the count and positions of missing records. When complete reporting is required, retain `List<Optional<T>>`, or convert to `Result<T, Error>` with indices/IDs.

## 17. How Does `Result.flatMap` Relate to Collection Transformations?

A `Result<T, E>` modeled as:

```text
Result<T,E> = Ok(T) | Err(E)
```

typically has a `flatMap` operation:

```text
Result<A,E> × (A -> Result<B,E>)
  -> Result<B,E>
```

It behaves as:

```text
Ok(a).flatMap(f) = f(a)
Err(e).flatMap(f) = Err(e)
```

Essentially, `flatMap` **chains computations sharing the same context kind**, avoiding `Result<Result<B, E>, E>`.

However:

- `Stream.flatMap` can produce **many** elements.
- `Optional.flatMap` has **0 or 1** present element.
- `Result.flatMap` produces **one outcome branch**—success or error; usually fail-fast.
- Not every Java class with a method named `flatMap` automatically satisfies Monad laws.

**Same idea of collapsing nested context layers, while details of ordering, errors, nulls, and resources depend on the specific type.**

## 18. Deep `flatten` Requires Clear Data Structures and Policies

Input:

```text
[
  1,
  [2, [3, 4]],
  [],
  5
]
```

is not a uniform `List<List<Integer>>` type, but a structure with **leaf values** and **subgroups** at arbitrary depth.

A recursive sum type can represent this:

```text
Nested<A> =
    Value(A)
  | Group(List<Nested<A>>)
```

Algorithm definition:

```text
deepFlatten(Value(x))      = [x]

deepFlatten(Group(nodes))  =
    concatenate(deepFlatten(node) for each node in nodes)
```

Here **recursion** is needed to process branches across levels. `flatMap` can be used **inside the `Group` case**, yet a single `List::stream` call does not automatically "drill through" arbitrary layers.

### A Formula for Recursion

\[
deepFlatten(Group([n_1,\ldots,n_k]))
=
deepFlatten(n_1)\mathbin{+\!\!+}\cdots
\mathbin{+\!\!+}deepFlatten(n_k)
\]

Here \(+\!\!+\) denotes **list concatenation**, not numeric addition.

**Caution:** untrusted deeply nested data may exceed stack depth, contain cycles, or generate massive output. Enforce depth/size limits and consider explicit stacks, visited sets, or streaming parsers per contract. "Deep flatten" does not mean unbounded recursion is safe in Java.

## 19. Trees and Graphs Are Not Multi-Level Nested Lists

A tree:

```text
Node("A", [
  Node("B", []),
  Node("C", [
    Node("D", [])
  ])
])
```

can be traversed depth-first and `flatMap`-ed over child results. However, if real data has **shared nodes** or cycles, you must distinguish:

- Counting **each occurrence along paths**.
- Counting **unique nodes by identity/ID**.
- Whether revisiting an already-seen node is allowed.
- Whether a visited set is used, and what traversal policy applies.

`flatMap` on a graph with cycles does not terminate by itself. A function working on finite `List<List<T>>` does not imply an arbitrary graph stays finite when flattened.

### Do Not Confuse Depth-First with Breadth-First

Multi-level flattening via recursive DFS typically yields leaves in **depth-first** order. Queue-based BFS produces a different order. If processing order is part of the contract, specify the traversal strategy rather than simply saying "flatten tree."

## 20. `flatMap` Is Not an Automatic Handler for Malformed Data

There are two distinct null scenarios:

```java
List<List<Integer>> groups = Arrays.asList(
    Arrays.asList(1, 2),
    null,
    Arrays.asList(3)
);
```

With:

```java
groups.stream().flatMap(List::stream)
```

a `null` group fails when calling `List::stream` on a null receiver.

If **a null group is defined to mean an empty group**, state the policy explicitly:

```java
List<Integer> values = groups.stream()
    .flatMap(group ->
        group == null
            ? Stream.<Integer>empty()
            : group.stream())
    .collect(Collectors.toList());
```

However, **treating `null` as an empty group** can mask corrupt data. For clean APIs, it is generally better to normalize/validate at boundaries and use non-null collections.

### Mapper Returning a `null` Stream

For `Stream.flatMap`, the JDK specifies that if a **mapped stream is `null`**, it is treated as an **empty stream**. Even so, avoid using `null` as a business signal for "no results" because:

- Readers cannot easily tell whether it is intentional or a bug.
- `Optional.flatMap` behaves differently when a mapper returns `null`.
- Callers may need the reason data was missing.
- Tooling, static analysis, and refactoring become harder.

Return `Stream.empty()` **explicitly** when no elements should be emitted.

### Null Inner Elements vs. Null Groups

A `Stream` can contain `null` if the source contains `null`. `flatMap(List::stream)` does not automatically strip `null` elements. Downstream calls like `line.sku()` will fail. If filtering `null` is valid, place `filter(Objects::nonNull)` intentionally; otherwise, **reject invalid input**.

## 21. Three Intuitive Laws of `flatMap` on Lists

Viewing `List<A>` as a context holding 0 or more elements, we have:

```text
pure(a) = [a]
flatMap : List<A> × (A -> List<B>) -> List<B>
```

`pure` is also called `unit` or `return` in the Monad model; that is an operation name, **not Java's `return` keyword**.

In the finite `List` model with pure functions, the three laws are:

**Left identity:**

\[
flatMap(pure(a),f)\simeq f(a)
\]

Example:

```text
flatMap([2], n -> [n,n+1])
    = [2,3]

f(2) = [2,3]
```

**Right identity:**

\[
flatMap(xs,pure)\simeq xs
\]

Example:

```text
flatMap([2,4], n -> [n])
    = [2,4]
```

**Associativity:**

\[
flatMap(flatMap(xs,f),g)
\simeq
flatMap(xs,x\mapsto flatMap(f(x),g))
\]

Example:

```text
xs = [1,2]
f(n) = [n,n+10]
g(n) = [n*2]

flatMap(flatMap(xs,f),g)
  = [2,22,4,24]

flatMap(xs, x -> flatMap(f(x),g))
  = [2,22,4,24]
```

The laws assume Lists are treated as values, and callbacks are pure and deterministic without out-of-contract mutation or exceptions. Compare by **order and values**, not just count.

**Do not assert that every Java API named `flatMap` automatically satisfies these laws for arbitrary callbacks.** These are reasoning standards for `List` semantics and valid functions.

## 22. `flatten` Is a Special Case of `flatMap`

An operation:

```text
flatten : List<List<A>> -> List<A>
```

can be written at the abstract `List` level as:

```text
flatten(xss) = flatMap(xss, identity)
```

because every element of `xss` is already a `List<A>`.

Be careful when translating to Java Streams. Given:

```java
List<List<Integer>> xss = ...;
```

`Stream.flatMap` requires the mapper to **return a `Stream`**, not a `List`. Therefore:

```java
List<Integer> actual = xss.stream()
    .flatMap(List::stream)
    .collect(Collectors.toList());
```

is the right way. `Function.identity()` on a `List<Integer>` **does not** return `Stream<Integer>`, so it cannot directly replace `List::stream` here.

### Should You Create a `flatten` Helper?

```java
static <T> List<T> flatten(
    List<List<T>> nested
) {
    return nested.stream()
        .flatMap(List::stream)
        .collect(Collectors.toList());
}
```

A helper with a clear contract should state: groups are non-null; `List` order is preserved; duplicates are preserved; no automatic sorting/distinct; returns a new `List` per collector semantics; does not close resources attached to elements.

If an API-unmodifiable snapshot is needed, wrap a copy with `Collections.unmodifiableList` after ensuring deep immutability of elements.

## 23. `Stream.flatMap` Is a Lazy Intermediate Operation

Pipeline:

```java
Stream<Integer> output = Stream.of(1, 2, 3)
    .flatMap(n -> Stream.of(n, -n));
```

does not materialize `[1, -1, 2, -2, 3, -3]` when `output` is assigned. `Stream` intermediate operations in general are **lazily evaluated**; a terminal operation like `collect` pulls elements through:

```java
List<Integer> list = output.collect(Collectors.toList());
```

With `findFirst`:

```java
Optional<Integer> first = Stream.of(1, 2, 3)
    .flatMap(n -> Stream.of(n, -n))
    .findFirst();
```

the result is `Optional.of(1)` for this ordered source. Short-circuiting terminals need not materialize all results to find the first element.

However, the call count/timing of callbacks with side effects **must not be treated as a business contract of the pipeline**: optimizations and short-circuiting may skip intermediate calls when permitted. Never place mandatory auditing inside a mapper.

### A Stream Should Be Consumed Only Once

```java
Stream<String> s = Stream.of("a", "b");
long count = s.count();

// Cannot rely on reusing s itself:
s.collect(Collectors.toList());
```

Reusing a `Stream` after a terminal operation can throw `IllegalStateException`. To run two queries, keep a re-traversable source (`List`) or build a new pipeline.

## 24. Side Effects in Mappers Make Composition Hard to Reason About

Anti-pattern with `audit` as a hypothetical dependency:

```java
List<String> ids = orders.stream()
    .flatMap(order -> {
        audit.record("visit:" + order.id());
        return order.lines().stream();
    })
    .map(line -> {
        audit.record("line:" + line.sku());
        return line.sku();
    })
    .collect(Collectors.toList());
```

Switching `collect` to another terminal, changing source ordering, enabling parallelism, or failing midway alters the audit trace. A short-circuiting terminal only inspects part of the source; an optimizer may skip intermediate evaluations when allowed. `flatMap` **does not guarantee exactly-once side effects**.

A clean design boundary:

```text
Pure core:
  flatten + transform immutable values -> computedResult

Imperative shell:
  validate authorization
  persist/audit according to contract
  publish events with error/idempotency policy
```

If each line must emit events in order exactly once, the shell must manage errors, retries, transactions, and audit semantics explicitly. **A lambda inside `flatMap` does not become pure on its own**, nor does it provide exactly-once delivery.

## 25. `Stream.flatMap` and Substream Lifecycle

`Stream.flatMap` in Java specifies that each mapped stream is closed after its contents have been placed into the output stream. Therefore, when a mapper creates a stream backed by resources, you must understand **lifecycle**, not just element types.

Example with file I/O:

```java
Stream<String> lines = paths.stream()
    .flatMap(path -> {
        try {
            return Files.lines(
                path,
                StandardCharsets.UTF_8
            );
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    });
```

`paths` is a hypothetical `List<Path>`; imports from `java.nio.file`, `java.io`, and `java.util.stream.Stream` are needed.

**Issues that must be addressed:**

- Creating the pipeline **has not read the files yet**: file-opening errors may occur when the terminal runs.
- The mapper creates file-backed substreams; resources must be closed according to pipeline lifecycle and error paths.
- The outer `Stream` may also hold resources or close handlers; owners must close properly.
- Do not return a file-backed stream out of a block that already closed its source if the caller cannot manage ownership.
- If reading multiple files fails on the third file, decide how to handle **data already read from the first two files**.
- `collect(toList())` may hold all lines in memory.

An approach with easy-to-verify ownership for small workloads:

```java
static List<String> readAllLines(
    List<Path> paths
) throws IOException {
    List<String> all = new ArrayList<>();

    for (Path path : paths) {
        try (Stream<String> oneFile =
                 Files.lines(path, StandardCharsets.UTF_8)) {
            oneFile.forEach(all::add);
        }
    }

    return Collections.unmodifiableList(all);
}
```

For very large lists, even this approach needs a streaming sink/consumer with explicit error and cancellation handling rather than materializing everything. Using a **local** mutable accumulator is not necessarily an observable API side effect if inputs and outputs are neither mutated nor shared.

## 26. Performance Depends on Total Element Count and Mapper Cost

With `n` groups and `m` total elements across those groups, one-level flattening typically visits each group and each element:

\[
T_{\mathrm{flatten}}=O(n+m)
\]

assuming emitting one element takes \(O(1)\).

If materializing the result `List`:

\[
M_{\mathrm{result}}=O(m)
\]

counting stored references, excluding new objects allocated by the mapper.

A lazy `Stream` pipeline can avoid storing all `m` elements when a terminal consumes incrementally, yet exact overhead depends on the mapper, source, terminal, and collector.

### Hidden Costs

- Each `flatMap` invocation can allocate a substream or wrapper objects.
- `LineRef` allocates an object per kept line.
- `collect(toList())` allocates and grows the backing list.
- `distinct`, `sorted`, and `groupingBy` incur stateful buffering costs.
- If a mapper deep-copies a large collection, complexity can exceed \(O(n+m)\).
- Regex-based `split` can cost more than concatenating streams itself.

**Do not assume `Stream` is faster than a `for` loop.** When performance matters, benchmark on realistic workloads and JVM configurations while measuring allocations, latency, and peak heap.

## 27. Parallel Streams, Ordering, and Callback Safety

Example:

```java
List<Integer> flattened = groups.parallelStream()
    .flatMap(List::stream)
    .collect(Collectors.toList());
```

When the source `List` and sublists have encounter order, the collector preserves encounter order, so the resulting list is built in **logical source order**, even though mapper calls on worker threads may interleave.

Do not write:

```java
List<Integer> output = new ArrayList<>();

groups.parallelStream()
    .flatMap(List::stream)
    .forEach(output::add);
```

`ArrayList` is not safe for concurrent additions across threads, and `forEach` does not guarantee order. Use an appropriate collector/reduction, or stay sequential when ordering and tracing must remain explicit.

### `forEachOrdered` Does Not Automatically Make Business Logic Correct

`forEachOrdered` respects encounter order for ordered streams, yet callbacks writing to a DB, publishing events, or mutating shared state still require explicit concurrency, retry, and failure-policy management.

### When Not to Parallelize

With small groups, cheap mappers, strict ordering, or heavy contention, task-splitting overhead can exceed benefits. Never add `.parallel()` solely because there are many elements; require benchmark evidence and thread-safety guarantees.

## 28. Common Mistakes When Flattening Relational Data

Suppose each customer has many orders and each order has many lines. Uncontrolled flattening easily causes:

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Losing parent key | Cannot tell which order a line belongs to | `LineRef(customerId,orderId,line)` |
| Forgetting empty groups | Empty orders disappear from reports | Keep separate group list/metadata |
| Skipping status filter | Canceled orders get summed | Filter at order level |
| Dropping incomplete rows | Wrong totals with no explanation | Validate and report typed errors |
| Unintended deduplication | Valid same-SKU lines disappear | Do not call `distinct` without policy |
| Unstable ordering | Results vary between runs | Pick ordered source or sort explicitly |
| Using `map` instead of `flatMap` | Output stays multi-level nested | Check type signatures |
| Using `flatMap` instead of `map` | Groups that should stay separate merge | Define output contract |
| Null group/element | NPE or silent omission | Explicit boundary policy |
| Excessive Cartesian product | CPU/RAM spikes | Estimate combinations and bound sizes |
| I/O-backed streams | Broken resource lifecycle | `try-with-resources`/ownership |
| Side-effecting callbacks | Unexpected call order/count | Pure core, shell orchestration |

Flattening is a **decision about data-structure semantics**, not merely stripping a `List` layer to shorten code.

## 29. Self-Contained Java 8 Program: `FlattenFlatMapDemo.java`

The following practice program models **three nested data levels**:

```text
Customer
  └── List<Order>
        ├── status: ACTIVE | CANCELLED
        ├── Optional<String> coupon
        └── List<LineItem>
              ├── sku
              ├── quantity
              └── unitPriceCents
```

It demonstrates:

- `flatten` on one-level and two-level nested lists.
- `flatMapList` with a `List`-returning mapper to show concatenation clearly.
- `Stream.flatMap` to extract orders across customers.
- `filter` at the order level before extracting lines.
- Attaching provenance with `LineRef(customerId, orderId, line)`.
- Flattening `List<Optional<String>>` using a Java 8-compatible API.
- Using `Optional.flatMap` to avoid `Optional<Optional<Integer>>`.
- `groupingBy` on parent key and why empty-line groups disappear.
- Summing amounts using `Math.multiplyExact` and `Math.addExact` to enforce overflow policy.
- Comparing `Stream` output with an imperative loop at matching logical order.
- The three `flatMap` laws on `List` and empty-group cases.

### Test Dataset

```text
C-1:
  O-101 ACTIVE
    BOOK x2 @1200
    PEN  x3 @250
    coupon VIP10
  O-102 CANCELLED
    BOOK x1 @1200
    coupon OLD

C-2:
  O-201 ACTIVE
    no lines
    no coupon
  O-202 ACTIVE
    PEN  x1 @250
    NOTE x2 @500
    coupon FREESHIP

C-3:
  no orders
```

Totaling rules in the demo **include only ACTIVE orders** and do not apply coupon discounts (coupons are flattened data, not a pricing formula). Total amount:

\[
2\cdot1200+3\cdot250+1\cdot250+2\cdot500=4400
\]

Excluding CANCELLED orders, keeping same-SKU lines across different orders, and emitting no `LineRef` for empty orders are all **explicit decisions of the lab**.

Save as `FlattenFlatMapDemo.java`, run with **JDK 8+**:

```text
javac FlattenFlatMapDemo.java
java FlattenFlatMapDemo
```

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class FlattenFlatMapDemo {

    private FlattenFlatMapDemo() { }

    enum OrderStatus {
        ACTIVE,
        CANCELLED
    }

    // Value object: no mutable fields.
    static final class LineItem {
        final String sku;
        final int quantity;
        final long unitPriceCents;

        LineItem(
            String sku,
            int quantity,
            long unitPriceCents
        ) {
            this.sku = Objects.requireNonNull(
                sku, "sku"
            );

            if (sku.isEmpty()
                    || quantity <= 0
                    || unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "Invalid LineItem"
                );
            }

            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }

        long subtotalCents() {
            return Math.multiplyExact(
                unitPriceCents,
                (long) quantity
            );
        }
    }

    static final class Order {
        final String id;
        final OrderStatus status;
        final List<LineItem> lines;
        final Optional<String> coupon;

        Order(
            String id,
            OrderStatus status,
            List<LineItem> lines,
            Optional<String> coupon
        ) {
            this.id = Objects.requireNonNull(id, "id");
            this.status = Objects.requireNonNull(
                status, "status"
            );
            Objects.requireNonNull(lines, "lines");
            this.coupon = Objects.requireNonNull(
                coupon, "coupon"
            );

            if (id.isEmpty()) {
                throw new IllegalArgumentException(
                    "Order id is empty"
                );
            }

            for (LineItem line : lines) {
                Objects.requireNonNull(
                    line, "line item"
                );
            }

            this.lines =
                Collections.unmodifiableList(
                    new ArrayList<>(lines)
                );
        }
    }

    static final class Customer {
        final String id;
        final List<Order> orders;

        Customer(
            String id,
            List<Order> orders
        ) {
            this.id = Objects.requireNonNull(id, "id");
            Objects.requireNonNull(orders, "orders");

            if (id.isEmpty()) {
                throw new IllegalArgumentException(
                    "Customer id is empty"
                );
            }

            for (Order order : orders) {
                Objects.requireNonNull(
                    order, "order"
                );
            }

            this.orders =
                Collections.unmodifiableList(
                    new ArrayList<>(orders)
                );
        }
    }

    // When flattening, retain source provenance needed for reporting.
    static final class LineRef {
        final String customerId;
        final String orderId;
        final LineItem line;

        LineRef(
            String customerId,
            String orderId,
            LineItem line
        ) {
            this.customerId = Objects.requireNonNull(
                customerId, "customerId"
            );
            this.orderId = Objects.requireNonNull(
                orderId, "orderId"
            );
            this.line = Objects.requireNonNull(
                line, "line"
            );
        }

        String key() {
            return customerId
                + "/" + orderId
                + "/" + line.sku;
        }
    }

    // Flatten 1 level: List<List<A>> -> List<A>.
    static <A> List<A> flatten(
        List<List<A>> nested
    ) {
        Objects.requireNonNull(nested, "nested");

        return nested.stream()
            .flatMap(List::stream)
            .collect(Collectors.toList());
    }

    // List-based version of flatMap:
    // each source item expands to a List<B>.
    static <A, B> List<B> flatMapList(
        List<A> source,
        Function<A, List<B>> mapper
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(mapper, "mapper");

        List<B> result = new ArrayList<>();

        for (A value : source) {
            List<B> generated = Objects.requireNonNull(
                mapper.apply(value),
                "mapper returned null List"
            );

            result.addAll(generated);
        }

        return result;
    }

    static List<Order> allOrders(
        List<Customer> customers
    ) {
        return customers.stream()
            .flatMap(customer ->
                customer.orders.stream())
            .collect(Collectors.toList());
    }

    // 3 levels: Customer -> active Order -> LineItem.
    static List<LineRef> activeRefs(
        List<Customer> customers
    ) {
        return customers.stream()
            .flatMap(customer ->
                customer.orders.stream()
                    .filter(order ->
                        order.status == OrderStatus.ACTIVE)
                    .flatMap(order ->
                        order.lines.stream()
                            .map(line ->
                                new LineRef(
                                    customer.id,
                                    order.id,
                                    line
                                )
                            )
                    )
            )
            .collect(Collectors.toList());
    }

    // Imperative version to cross-check semantics.
    static List<LineRef> activeRefsLoop(
        List<Customer> customers
    ) {
        List<LineRef> result = new ArrayList<>();

        for (Customer customer : customers) {
            for (Order order : customer.orders) {
                if (order.status != OrderStatus.ACTIVE) {
                    continue;
                }

                for (LineItem line : order.lines) {
                    result.add(new LineRef(
                        customer.id,
                        order.id,
                        line
                    ));
                }
            }
        }

        return result;
    }

    static List<String> refKeys(
        List<LineRef> refs
    ) {
        return refs.stream()
            .map(LineRef::key)
            .collect(Collectors.toList());
    }

    // Flatten Optional in Java 8:
    // Optional.of(v) -> Stream.of(v)
    // Optional.empty() -> Stream.empty()
    static Stream<String> optionalStream(
        Optional<String> value
    ) {
        Objects.requireNonNull(value, "value");

        return value
            .map(Stream::of)
            .orElseGet(Stream::empty);
    }

    static List<String> activeCoupons(
        List<Customer> customers
    ) {
        return customers.stream()
            .flatMap(customer ->
                customer.orders.stream())
            .filter(order ->
                order.status == OrderStatus.ACTIVE)
            .flatMap(order ->
                optionalStream(order.coupon))
            .collect(Collectors.toList());
    }

    static Map<String, List<LineRef>> byOrder(
        List<LineRef> refs
    ) {
        return refs.stream()
            .collect(Collectors.groupingBy(
                ref -> ref.orderId,
                LinkedHashMap::new,
                Collectors.toList()
            ));
    }

    static long totalCents(List<LineRef> refs) {
        return refs.stream()
            .mapToLong(ref ->
                ref.line.subtotalCents())
            .reduce(0L, Math::addExact);
    }

    // Side-effect-free parser signaling absence
    // with Optional.empty instead of null.
    static Optional<Integer> parsePositiveInt(
        String raw
    ) {
        if (raw == null) {
            return Optional.empty();
        }

        try {
            int value = Integer.parseInt(raw.trim());

            return value > 0
                ? Optional.of(value)
                : Optional.empty();
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    }

    static int checks;

    static void check(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
        checks++;
    }

    static void checkEqual(
        Object expected,
        Object actual,
        String message
    ) {
        check(Objects.equals(expected, actual),
            message + ": expected=" + expected
                + ", actual=" + actual);
    }

    public static void main(String[] args) {

        // 1. One-level flatMap.
        List<List<Integer>> groups = Arrays.asList(
            Arrays.asList(1, 2),
            Collections.<Integer>emptyList(),
            Collections.singletonList(3),
            Arrays.asList(4, 5)
        );

        checkEqual(
            Arrays.asList(1, 2, 3, 4, 5),
            flatten(groups),
            "flatten one level"
        );

        checkEqual(
            Arrays.asList(1, -1, 2, -2, 3, -3),
            flatMapList(
                Arrays.asList(1, 2, 3),
                n -> Arrays.asList(n, -n)
            ),
            "flatMapList expands"
        );

        checkEqual(
            Arrays.asList(1, 2),
            groups.get(0),
            "source group unchanged"
        );

        checkEqual(
            Collections.emptyList(),
            flatten(Collections.<List<Integer>>emptyList()),
            "empty outer list"
        );

        // 2. Two outer nesting levels.
        List<List<List<Integer>>> triple =
            Arrays.asList(
                Arrays.asList(
                    Arrays.asList(1, 2),
                    Collections.singletonList(3)
                ),
                Collections.singletonList(
                    Collections.singletonList(4)
                )
            );

        List<List<Integer>> oneLevel = triple.stream()
            .flatMap(List::stream)
            .collect(Collectors.toList());

        checkEqual(
            Arrays.asList(
                Arrays.asList(1, 2),
                Collections.singletonList(3),
                Collections.singletonList(4)
            ),
            oneLevel,
            "one level still nested"
        );

        checkEqual(
            Arrays.asList(1, 2, 3, 4),
            flatten(oneLevel),
            "two levels flattened"
        );

        // 3. Data with parent context and empty orders.
        LineItem book2 = new LineItem(
            "BOOK", 2, 1_200L
        );
        LineItem pen3 = new LineItem(
            "PEN", 3, 250L
        );
        LineItem book1 = new LineItem(
            "BOOK", 1, 1_200L
        );
        LineItem pen1 = new LineItem(
            "PEN", 1, 250L
        );
        LineItem note2 = new LineItem(
            "NOTE", 2, 500L
        );

        List<LineItem> callerOwned =
            new ArrayList<>(Arrays.asList(book2, pen3));

        Order first = new Order(
            "O-101",
            OrderStatus.ACTIVE,
            callerOwned,
            Optional.of("VIP10")
        );

        // Mutating caller list after creating Order:
        // Order must still have two lines because it copied defensively.
        callerOwned.clear();

        Order cancelled = new Order(
            "O-102",
            OrderStatus.CANCELLED,
            Collections.singletonList(book1),
            Optional.of("OLD")
        );

        Order empty = new Order(
            "O-201",
            OrderStatus.ACTIVE,
            Collections.<LineItem>emptyList(),
            Optional.<String>empty()
        );

        Order last = new Order(
            "O-202",
            OrderStatus.ACTIVE,
            Arrays.asList(pen1, note2),
            Optional.of("FREESHIP")
        );

        List<Customer> customers = Arrays.asList(
            new Customer(
                "C-1",
                Arrays.asList(first, cancelled)
            ),
            new Customer(
                "C-2",
                Arrays.asList(empty, last)
            ),
            new Customer(
                "C-3",
                Collections.<Order>emptyList()
            )
        );

        check(first.lines.size() == 2,
            "defensive copy of lines");

        check(customers.size() == 3,
            "three customers");

        check(allOrders(customers).size() == 4,
            "four orders including empty order");

        long activeOrderCount = allOrders(customers)
            .stream()
            .filter(o ->
                o.status == OrderStatus.ACTIVE)
            .count();

        check(activeOrderCount == 3L,
            "three active orders");

        long allLineCount = allOrders(customers)
            .stream()
            .flatMap(o -> o.lines.stream())
            .count();

        check(allLineCount == 5L,
            "five lines including cancelled");

        List<LineRef> refs = activeRefs(customers);
        List<LineRef> viaLoop =
            activeRefsLoop(customers);

        check(refs.size() == 4,
            "four active lines");

        checkEqual(
            Arrays.asList(
                "C-1/O-101/BOOK",
                "C-1/O-101/PEN",
                "C-2/O-202/PEN",
                "C-2/O-202/NOTE"
            ),
            refKeys(refs),
            "parent provenance and encounter order"
        );

        checkEqual(
            refKeys(refs),
            refKeys(viaLoop),
            "loop and Stream observational result"
        );

        check(totalCents(refs) == 4_400L,
            "total revenue on active orders");

        int totalQuantity = refs.stream()
            .mapToInt(ref -> ref.line.quantity)
            .sum();

        check(totalQuantity == 8,
            "total quantity on active orders");

        checkEqual(
            Arrays.asList("VIP10", "FREESHIP"),
            activeCoupons(customers),
            "flatten active optional coupons"
        );

        Map<String, List<LineRef>> grouped =
            byOrder(refs);

        checkEqual(
            Arrays.asList("O-101", "O-202"),
            new ArrayList<>(grouped.keySet()),
            "stable first-seen group order"
        );

        check(grouped.get("O-101").size() == 2,
            "first active order has two refs");

        check(grouped.get("O-202").size() == 2,
            "last active order has two refs");

        check(!grouped.containsKey("O-201"),
            "empty order not reconstructible");

        check(!grouped.containsKey("O-102"),
            "cancelled order filtered out");

        // 4. Optional.map vs Optional.flatMap.
        Optional<Optional<Integer>> nested =
            Optional.of(" 7 ")
                .map(FlattenFlatMapDemo::parsePositiveInt);

        Optional<Integer> plain =
            Optional.of(" 7 ")
                .flatMap(FlattenFlatMapDemo::parsePositiveInt);

        checkEqual(
            Optional.of(Optional.of(7)),
            nested,
            "map retains Optional nesting"
        );

        checkEqual(
            Optional.of(7),
            plain,
            "flatMap removes Optional nesting"
        );

        checkEqual(
            Optional.empty(),
            parsePositiveInt("bad"),
            "invalid number yields empty"
        );

        checkEqual(
            Optional.empty(),
            parsePositiveInt("0"),
            "nonpositive yields empty"
        );

        List<Optional<String>> options = Arrays.asList(
            Optional.of("A"),
            Optional.<String>empty(),
            Optional.of("B")
        );

        checkEqual(
            Arrays.asList("A", "B"),
            options.stream()
                .flatMap(FlattenFlatMapDemo::optionalStream)
                .collect(Collectors.toList()),
            "flatten a list of Optionals in Java 8"
        );

        // 5. Cartesian product using flatMap + map.
        List<String> variants =
            Arrays.asList("RED", "BLUE").stream()
                .flatMap(color ->
                    Arrays.asList("S", "M").stream()
                        .map(size -> color + "-" + size))
                .collect(Collectors.toList());

        checkEqual(
            Arrays.asList(
                "RED-S", "RED-M", "BLUE-S", "BLUE-M"
            ),
            variants,
            "Cartesian product"
        );

        // 6. flatMap laws at the List value level.
        Function<Integer, List<Integer>> f =
            n -> Arrays.asList(n, n + 10);

        Function<Integer, List<Integer>> g =
            n -> Collections.singletonList(n * 2);

        List<Integer> seed = Arrays.asList(1, 2);

        checkEqual(
            f.apply(3),
            flatMapList(
                Collections.singletonList(3), f
            ),
            "left identity"
        );

        checkEqual(
            seed,
            flatMapList(
                seed,
                n -> Collections.singletonList(n)
            ),
            "right identity"
        );

        checkEqual(
            flatMapList(
                flatMapList(seed, f), g
            ),
            flatMapList(
                seed,
                n -> flatMapList(f.apply(n), g)
            ),
            "associativity"
        );

        // 7. Null mapper return is not silently ignored
        // in the program's List-based helper.
        boolean rejectedNullList = false;

        try {
            flatMapList(
                Collections.singletonList(1),
                n -> (List<Integer>) null
            );
        } catch (NullPointerException expected) {
            rejectedNullList = true;
        }

        check(rejectedNullList,
            "reject null mapper result");

        // 8. Overflow has an explicit policy.
        boolean overflowDetected = false;

        try {
            new LineItem(
                "OVERFLOW", 2, Long.MAX_VALUE
            ).subtotalCents();
        } catch (ArithmeticException expected) {
            overflowDetected = true;
        }

        check(overflowDetected,
            "overflow detected");

        System.out.println(
            "Flattened: " + flatten(groups)
        );
        System.out.println(
            "Active refs: " + refKeys(refs)
        );
        System.out.println(
            "Active amount (cents): "
                + totalCents(refs)
        );
        System.out.println(
            "Active coupons: "
                + activeCoupons(customers)
        );
        System.out.println(
            "All flatMap checks passed: "
                + checks
        );
    }
}
```

### Expected Output (Content)

```text
Flattened: [1, 2, 3, 4, 5]
Active refs: [C-1/O-101/BOOK, C-1/O-101/PEN, C-2/O-202/PEN, C-2/O-202/NOTE]
Active amount (cents): 4400
Active coupons: [VIP10, FREESHIP]
All flatMap checks passed: 33
```

The final line displays **33 checks** in `main`, with each `check` or `checkEqual` call incrementing the counter by one. This count is verified statically against the assertion calls in the program, not from compiler/JVM execution output.

### Takeaways from the Example

- `allOrders` flattens the **Customer → Order** level.
- `activeRefs` additionally flattens **Order → LineItem**, tagging each line with IDs.
- `OrderStatus.CANCELLED` is filtered **before** extracting lines; thus the `BOOK` line of `O-102` is excluded from revenue.
- `O-201` is an ACTIVE order with **no lines**. It does not appear in `byOrder(refs)`, illustrating that flattening does not preserve empty groups.
- `PEN` lines appear in both `O-101` and `O-202` and are **both kept**.
- `VIP10` and `FREESHIP` are extracted from `Optional` in Java 8 without Java 9's `Optional.stream()`.
- `4400` is the sum of retained lines; **no coupon discount applied**, no DB writes, and no inventory changes.
- `flatMapList` clarifies list concatenation mechanics, differing from `Stream.flatMap` in mapper signature and laziness.

### Immutability and Purity Boundaries

`Order` and `Customer` copy input lists and wrap them in `unmodifiableList`. `LineItem` holds primitive fields and immutable `String`. Therefore, within the model built **by these constructors**, flattening and calculation functions neither mutate the source nor read mutable globals.

`main` has a static mutable `checks` counter for test counting and prints to the console, so **not the entire program is pure**. What matters is that the data-processing functions (`activeRefs`, `activeCoupons`, `totalCents`, `flatMapList`) can be reasoned about as pure value transformations on stable inputs.

## 30. Reading Pipelines by Tracing Data Types

An effective way to verify `flatMap` is to write **the type after each stage**.

Consider:

```java
List<Customer> customers = ...;

List<String> ids = customers.stream()
    .flatMap(c -> c.orders.stream())
    .filter(o -> o.status == OrderStatus.ACTIVE)
    .flatMap(o -> o.lines.stream())
    .map(line -> line.sku)
    .collect(Collectors.toList());
```

Type table:

| Stage | Type |
| --- | --- |
| `customers` | `List<Customer>` |
| `.stream()` | `Stream<Customer>` |
| `.flatMap(c -> c.orders.stream())` | `Stream<Order>` |
| `.filter(active)` | `Stream<Order>` |
| `.flatMap(o -> o.lines.stream())` | `Stream<LineItem>` |
| `.map(line -> line.sku)` | `Stream<String>` |
| `.collect(toList())` | `List<String>` |

Each layer is peeled away in the order **Customer → Order → LineItem → String**.

### Why Is `map` at the End Appropriate?

`line -> line.sku` returns **one** `String` per `LineItem`, so `map` expresses a one-to-one mapping. Using `flatMap(line -> Stream.of(line.sku))` also emits one element, but is verbose and obscures the fact that each line has exactly one SKU by model.

### When Parent Keys Are Needed

After the stage:

```text
Stream<Order> -> Stream<LineItem>
```

if `LineItem` does not carry `orderId`, we no longer know which order owns the line. That is why the demo program **attaches `LineRef` before leaving the lambda scope where `order` and `customer` are visible**.

Tracing types and checking retained data are complementary checks: **correct generic types do not guarantee business context is preserved**.

## 31. When Does `flatMap` Dangerously "Drop Errors"?

Some developers turn validation into:

```java
List<Integer> quantities = rawValues.stream()
    .map(FlattenFlatMapDemo::parsePositiveInt)
    .flatMap(FlattenFlatMapDemo::optionalStreamForInt)
    .collect(Collectors.toList());
```

This is **pseudocode**; the demo defined `optionalStream` for `Optional<String>`, while `optionalStreamForInt` illustrates an analogous helper for `Optional<Integer>`.

If the input:

```text
["2", "abc", "3"]
```

yields:

```text
[2, 3]
```

then `"abc"` **vanished from the output**. That may be fine if the contract says "keep valid positive integers, discard invalid ones." However, if the user needs an error reported for position two, flattening hid the problem.

### Designing Around the Error Contract

Different requirements:

| Requirement | Suitable Data Type |
| --- | --- |
| Discard absent/invalid values and keep valid ones | `List<Optional<T>>` then flatten |
| Preserve positions of failing elements | `List<Result<T, Error>>` with index/ID |
| Whole batch must succeed, or return all errors | `Validation`/traverse per policy |
| Stop at the first error | Fail-fast `Result<List<T>, Error>` |
| Only count errors | Retain per-element parse results then aggregate |

**Never assume `Optional.empty` equates to a business error**, or that `flatMap` is allowed to discard all error information. Ensure the output type preserves exactly what the caller needs to observe.

## 32. Three Steps to Refactor from a Loop to `flatMap`

Clear imperative code:

```java
List<LineRef> output = new ArrayList<>();

for (Customer customer : customers) {
    for (Order order : customer.orders) {
        if (order.status != OrderStatus.ACTIVE) {
            continue;
        }

        for (LineItem line : order.lines) {
            output.add(new LineRef(
                customer.id, order.id, line
            ));
        }
    }
}
```

Converting to `Stream` should proceed step-by-step with evidence.

**Step 1 — Define the contract.**

```text
Input: stable List<Customer>
Output: List<LineRef>
Order: customer -> order -> line
Drop: CANCELLED orders
Keep: customer ID, order ID, duplicate lines
Do not: perform I/O, deduplicate, sort, mutate source state
```

**Step 2 — Convert level by level.**

```java
List<LineRef> refs = customers.stream()
    .flatMap(customer ->
        customer.orders.stream()
            .filter(order ->
                order.status == OrderStatus.ACTIVE)
            .flatMap(order ->
                order.lines.stream()
                    .map(line -> new LineRef(
                        customer.id,
                        order.id,
                        line
                    ))
            )
    )
    .collect(Collectors.toList());
```

**Step 3 — Compare results with tests.**

Do not compare size alone. Compare:

- `customerId`/`orderId` keys.
- Line ordering.
- Occurrence count of the same SKU.
- No lines from CANCELLED orders.
- No valid lines dropped.
- Input Lists unmutated.
- Timing of errors, exceptions, or audits if old code had side effects.

In the demo, `activeRefsLoop` and `activeRefs` return `LineRef` lists; the program compares the **ordered list of key strings**, a subset of the full contract. Real applications must also compare **full payloads** if callers observe them.

### When Not to Replace the Loop

If the old code interleaves auditing, transactions, retries, or resource acquisition per line, a `flatMap` pipeline that collects everything before doing I/O **can change observable behavior**. Prefer keeping the loop in the shell with pure per-line helpers if that expresses the business contract more clearly.

## 33. Designing Property-Based Tests for `flatten`

Use a generator producing finite, non-null groups that do not mutate during testing.

### Element Count Property

\[
length(flatten(xss))
=
\sum_{xs\in xss}length(xs)
\]

Example:

```text
xss = [[1,2], [], [3,4,5]]
length(flatten(xss)) = 5
sum of group lengths  = 2+0+3 = 5
```

### Ordering Property

With `xss = [a, b, c]`:

\[
flatten([a,b,c]) \simeq a \mathbin{+\!\!+} b \mathbin{+\!\!+} c
\]

where list concatenation preserves every element in **each `List`'s order**.

### Emptiness Properties

```text
flatten([])            = []
flatten([[],[],[]])    = []
flatten([[x]])         = [x]
flatten([xs,[]])       = xs
flatten([[],xs])       = xs
```

### Identity and Associativity Properties

For `flatMapList` and pure functions `f`, `g`, verify left/right identity and associativity as in Section 21. The generator must avoid inputs that trigger exceptions if testing laws over the **promised domain**.

### Source Immutability Property

Take a snapshot deep enough for the source type, then run `flatten`. Afterward verify:

```text
source after == source before (by value semantics)
```

If the source contains mutable objects, **simple `List.equals` may not suffice** to detect hidden mutation or aliasing. Add checks on meaningful fields.

### When a Property Fails

Save the seed and shrink the counterexample: reduce group count, drop unnecessary elements, shrink values to small integers, keep only the failing group. A bug often shrinks to:

```text
[[1], [], [1]]
```

if an implementation accidentally called `distinct()` and dropped the second `1`.

## 34. Practice Exercises with Solutions

### Exercise 1. Reading `flatten` Output

Given:

```text
[[1,2], [], [3,4], [5]]
```

**Solution:** `[1, 2, 3, 4, 5]`. Empty groups contribute 0 elements; order and duplicate values are kept if present.

### Exercise 2. Flattening an Empty List

What is `flatten([])`?

**Solution:** `[]`, because no groups contribute elements.

### Exercise 3. Flattening Three Empty Groups

What is `flatten([[], [], []])`?

**Solution:** `[]`. The result does not indicate there were originally three empty groups unless metadata is kept.

### Exercise 4. `map` or `flatMap`?

A mapper `n -> n * 10` returns exactly one number per number.

**Solution:** Use `map`, because the transformation is one-to-one.

### Exercise 5. Mapper Returning Multiple Numbers

Each number `n` becomes `[n, -n]`, then all results are concatenated.

**Solution:** Use `flatMap`; with Streams:

```java
List<Integer> result = Stream.of(1, 2)
    .flatMap(n -> Stream.of(n, -n))
    .collect(Collectors.toList());
```

Result `[1, -1, 2, -2]`.

### Exercise 6. Mapper Returning Zero Numbers

Drop all negative numbers using `flatMap`.

**Solution:**

```java
Stream<Integer> nonnegative = Stream.of(-1, 0, 2)
    .flatMap(n -> n >= 0
        ? Stream.of(n)
        : Stream.<Integer>empty());
```

Result `[0, 2]`. However, `filter(n -> n >= 0)` is simpler when only filtering is needed.

### Exercise 7. Determining Type After `map`

On `Stream<Integer>`, the mapper returns `List<String>`.

**Solution:** The result of `map` has type `Stream<List<String>>`, not `Stream<String>`.

### Exercise 8. Determining Type After `flatMap`

On `Stream<Integer>`, the mapper returns `Stream<String>`.

**Solution:** Result is `Stream<String>`. Each source integer can contribute multiple strings.

### Exercise 9. Why Is `flatMap(Function.identity())` Invalid?

On `Stream<List<Integer>>`, `Function.identity()` returns `List<Integer>`.

**Solution:** `Stream.flatMap` requires the callback to return `Stream<Integer>`. Use `flatMap(List::stream)`.

### Exercise 10. Distinguishing Two Levels vs. Three Levels

Given `List<List<List<Integer>>>`. What does a single `.flatMap(List::stream)` return?

**Solution:** `Stream<List<Integer>>`. Getting `Stream<Integer>` requires another `.flatMap(List::stream)`, assuming valid sublists.

### Exercise 11. Preserving Duplicates

```text
[[1,2], [2], [1]]
```

**Solution:** `[1, 2, 2, 1]`; does not automatically call `distinct`.

### Exercise 12. Source Order Is `HashSet`

Can we assert the result is always in insertion order?

**Solution:** No. `HashSet` has no guaranteed encounter order; use an ordered source or sort per contract.

### Exercise 13. Does `flatMap` Automatically Sort?

**Solution:** No. If ascending order is required, add `sorted` explicitly and accept the new cost/ordering semantics.

### Exercise 14. `List` Containing a Null Group

```java
List<List<Integer>> groups = Arrays.asList(
    Arrays.asList(1,2),
    null
);
```

**Solution:** `flatMap(List::stream)` cannot handle a null receiver. Validate/reject at the boundary; turn `null` into empty only if policy permits.

### Exercise 15. `Stream.flatMap` Mapper Returning `null`

Does it behave like `Optional.flatMap`?

**Solution:** No. `Stream.flatMap` treats a null mapped stream as empty; `Optional.flatMap` throws `NullPointerException`. Return `Stream.empty()` explicitly.

### Exercise 16. What Type Does `Optional.map` Produce?

```text
source: Optional<String>
parse: String -> Optional<Integer>
```

**Solution:** `source.map(parse)` has type `Optional<Optional<Integer>>`.

### Exercise 17. What Type Does `Optional.flatMap` Produce?

With the same source and mapper as Exercise 16.

**Solution:** `Optional<Integer>`, with no redundant `Optional` layer.

### Exercise 18. Does `Optional.empty().flatMap(f)` Call `f`?

**Solution:** No. When absent, the callback is not invoked and the result remains empty.

### Exercise 19. Does Java 8 Have `Optional.stream()`?

**Solution:** No; that method appeared in Java 9. In Java 8 use:

```java
opt.map(Stream::of).orElseGet(Stream::empty)
```

for a valid `opt : Optional<T>`.

### Exercise 20. Flattening `List<Optional<String>>`

```text
[Some("A"), None, Some("B")]
```

**Solution:** `["A", "B"]` if the contract wants to drop absence; if missing positions must be tracked, do not flatten `None` away.

### Exercise 21. Lost Parse Errors

Data `["2", "bad", "3"]` parsed with `Optional` then flattened.

**Solution:** Leaves only `[2, 3]`, losing the position and error code of `"bad"`. Use typed results with row indices if error reporting is needed.

### Exercise 22. Flattening a Two-Level Relationship

`Customer.orders` is `List<Order>`. Want all Orders:

**Solution:**

```java
List<Order> all = customers.stream()
    .flatMap(c -> c.orders.stream())
    .collect(Collectors.toList());
```

Matches the Java 8 model in the lab.

### Exercise 23. Flattening a Three-Level Relationship

`Customer -> Orders -> Lines`.

**Solution:**

```java
Stream<LineItem> lines = customers.stream()
    .flatMap(c -> c.orders.stream())
    .flatMap(o -> o.lines.stream());
```

Each `flatMap` removes one relationship level.

### Exercise 24. Why Was `orderId` Lost?

The pipeline keeps only `LineItem`, which lacks an `orderId` field.

**Solution:** The `Order` grouping structure was removed; `LineItem` does not inherently contain the parent key. Create `LineRef(orderId, line)` while still inside the lambda scope where `order` is available.

### Exercise 25. Flattening While Keeping `customerId`

**Solution:** Use `LineRef(customer.id, order.id, line)` inside the nested mapper; see `activeRefs` in the demo.

### Exercise 26. Does an Empty ACTIVE Order Appear in `LineRef` Output?

**Solution:** No, because there is no `Line` to create a `LineRef`. Keep a separate order list/metadata if reports must display empty orders.

### Exercise 27. Can Orders Be Fully Reconstructed from `LineRef`?

**Solution:** Not in general. Orders without lines vanish; fields not stored in `LineRef` cannot be inferred. `groupingBy(orderId)` only partially restores the relationship.

### Exercise 28. Why Filter at the Parent Level?

Want to drop all lines of CANCELLED orders.

**Solution:** Filter `OrderStatus.ACTIVE` before `flatMap`-ing lines, because `LineItem` does not store order status.

### Exercise 29. Does the Same SKU Mean the Same Line?

Two orders both contain a `PEN` line.

**Solution:** No. Matching SKUs do not mean they are the same business record. Do not call `distinct` by SKU when both must be retained.

### Exercise 30. Revenue Calculation from the Lab

Order `O-101` has `BOOK x2 @1200`, `PEN x3 @250`; `O-202` has `PEN x1 @250`, `NOTE x2 @500`.

**Solution:** `2400 + 750 + 250 + 1000 = 4400` cents. Canceled `O-102` is excluded.

### Exercise 31. How Do Empty Orders Affect `count()`?

The demo has three ACTIVE orders, yet only two have lines.

**Solution:** Counting ACTIVE orders yields 3; `byOrder(activeRefs)` has two keys because `O-201` contributes no `LineRef`. Count at the appropriate data level.

### Exercise 32. Cartesian Product

`colors = ["RED", "BLUE"]`, `sizes = ["S", "M"]`.

**Solution:** `["RED-S", "RED-M", "BLUE-S", "BLUE-M"]`; count equals `2 × 2 = 4`.

### Exercise 33. Too Many Combinations

Three lists with 1,000 choices each.

**Solution:** Can produce \(1000^3=1\,000\,000\,000\) combinations. `collect(toList())` consumes huge resources; enforce limits, filter, or use another algorithm.

### Exercise 34. Does `flatMap` Read Files Immediately When Building the Pipeline?

**Solution:** Not by default. Intermediate operations are lazy, so opening/reading files happens when the terminal runs. Resources must be managed.

### Exercise 35. Can a Stream Be Reused?

Once a `Stream` has executed `count()`, can `collect()` be called on that same object?

**Solution:** No, and it may throw `IllegalStateException`. Use the source `List` to open a new stream.

### Exercise 36. `parallelStream().forEach(output::add)` with `ArrayList`

**Solution:** Causes race conditions, lost data, and scrambled order because `ArrayList` is not thread-safe and `forEach` does not guarantee encounter order. Use a collector or stay sequential.

### Exercise 37. Left Identity Law

With `pure(a) = [a]` and `f(n) = [n, n + 10]`, evaluate `flatMap([2], f)`.

**Solution:** `[2, 12]`, equal to `f(2)`.

### Exercise 38. Right Identity Law

What does `flatMap([1, 2, 3], n -> [n])` return?

**Solution:** `[1, 2, 3]`, preserving order and values.

### Exercise 39. Associativity

With `xs = [1, 2]`, `f(n) = [n, n + 10]`, `g(n) = [2n]`, what common result do both groupings produce?

**Solution:** `[2, 22, 4, 24]` when callbacks are pure and sources are stable.

### Exercise 40. When Should You Keep a `for` Loop?

A transaction must audit every line in order, stop on the first error, and close the corresponding resource.

**Solution:** An imperative orchestration loop using pure helpers can preserve resource lifecycles and effect ordering more clearly than a lazy pipeline. Do not force `flatMap` at all costs; preserving the contract comes first.

## 35. Acceptance Test Matrix

For `FlattenFlatMapDemo` and the dataset described in Section 29, verify the following cases:

| ID | Category | Input or Scenario | Expectation |
| --- | --- | --- | --- |
| T01 | List | `[[1,2],[],[3],[4,5]]` | `[1,2,3,4,5]` |
| T02 | List | `[]` | `[]` |
| T03 | List | `[[],[]]` | `[]` |
| T04 | List | `[[1],[1]]` | `[1,1]` |
| T05 | List | `flatMap(n->[n,-n])` on `[1,2,3]` | `[1,-1,2,-2,3,-3]` |
| T06 | Depth | `List<List<List<Integer>>>` | Once → 2 layers, twice → 1 layer |
| T07 | Input | Null sublist | Reject or explicit handling policy |
| T08 | Input | Null element inside a `List` | Does not vanish automatically |
| T09 | Order | 3 customers | Keeps customer with no orders |
| T10 | Order | 4 orders including 1 CANCELLED | `allOrders` has 4 |
| T11 | Order | Count ACTIVE only | 3 orders |
| T12 | Order | Flatten lines of all orders | 5 lines including CANCELLED |
| T13 | Order | Lines of ACTIVE only | 4 lines |
| T14 | Order | `O-201` ACTIVE but empty | Emits no `LineRef` |
| T15 | Order | `O-102` CANCELLED | Absent from `activeRefs` |
| T16 | Order | 2 `PEN` lines across 2 orders | Keeps both |
| T17 | Provenance | `activeRefs` | Preserves `C-1/O-101`, `C-2/O-202` |
| T18 | Order | Total ACTIVE quantity | 8 |
| T19 | Order | Total ACTIVE revenue | 4400 cents |
| T20 | Order | Mutate `List` passed to `Order` | Does not mutate `Order` lines |
| T21 | Grouping | `byOrder(activeRefs)` | Two keys `O-101`, `O-202` |
| T22 | Grouping | Empty order `O-201` | Not reconstructed from refs |
| T23 | Optional | `Some("A"), None, Some("B")` | `["A", "B"]` when flattened |
| T24 | Optional | `Optional.of(" 7 ").map(parse)` | `Optional<Optional<Integer>>` |
| T25 | Optional | `Optional.of(" 7 ").flatMap(parse)` | `Optional.of(7)` |
| T26 | Optional | `"bad"` or `"0"` | `Optional.empty()` |
| T27 | Optional | ACTIVE coupons | `["VIP10", "FREESHIP"]` |
| T28 | Cartesian | 2 colors × 2 sizes | 4 ordered variants |
| T29 | Monad law | Left identity | `flatMap([a],f) = f(a)` by value |
| T30 | Monad law | Right identity | `flatMap(xs,pure) = xs` by value |
| T31 | Monad law | Associativity | Both groupings produce same `List` |
| T32 | Error | `flatMapList` mapper returns null `List` | `NullPointerException` per helper policy |
| T33 | Error | Line subtotal exceeds `long` | `ArithmeticException` |
| T34 | Stream | Reusing stream after terminal | Cannot rely on reuse |
| T35 | Stream | Pipeline with `findFirst` | Need not materialize all results |
| T36 | Resource | `Files.lines` in mapper | Explicit close and terminal error handling |
| T37 | Concurrent | Shared mutable `ArrayList` in parallel `forEach` | Must not be used as collector |
| T38 | Property | Flattening with empty groups | Length equals sum of group lengths |
| T39 | Property | Two groups sharing a value | Duplicates preserved |
| T40 | Behavior | Migrating loop with audit to `Stream` | Compare audit order and count, not just output |

T01–T06 and parts of T09–T33 are checked directly by the demo program. T07–T08 and T34–T40 are **additional or hands-on checks**, not claimed to have run inside the demo. This separates **required scenarios** from **existing assertions**.

### Property Test for Size

Given a generator producing arbitrary finite, non-null `List<List<Integer>>`:

```java
int expectedLength = nested.stream()
    .mapToInt(List::size)
    .sum();

int actualLength = flatten(nested).size();

if (expectedLength != actualLength) {
    throw new AssertionError("flatten changed element count");
}
```

This snippet assumes `flatten` is defined as in `FlattenFlatMapDemo`. For real datasets with massive element counts, use `long` for the sum to prevent `int` overflow; this is a small test check, not an unbounded production counting formula.

### Property Test for Order Preservation

For `nested = [a, b, c]`, build `expected` via a **loop concatenating each group**:

```java
List<Integer> expected = new ArrayList<>();

for (List<Integer> group : nested) {
    expected.addAll(group);
}

List<Integer> actual = flatten(nested);

if (!expected.equals(actual)) {
    throw new AssertionError("wrong flatten order");
}
```

`List.equals` checks **both content and order**, not just count. To avoid circular tests, build `expected` using a **different algorithmic path** than the one under test rather than reusing `flatMap` to compute `expected`.

### Testing Non-Loss of Source Data

With deeply immutable nested data, you can compare content before and after `flatten`. With mutable data, verify deeply and isolate aliases; never assume `Collections.unmodifiableList` provides deep immutability.

### If a Test Fails

1. Record the input, seed, and Java version.
2. Shrink the counterexample.
3. Locate whether the bug is at the `Customer`, `Order`, or `Line` level.
4. Check whether `filter` sits before or after `flatMap`.
5. Check duplicates, empty groups, and ordering.
6. Check null policy and error positions.
7. Verify whether any callback has side effects or mutates the source.
8. Fix one thing and add a regression test.

## 36. Anti-Patterns and Checklist Before Using `flatMap` in Production

### Notable Anti-Patterns

| Anti-pattern | Problem | Resolution |
| --- | --- | --- |
| `map` returns `List` when caller wants inner items | Result remains nested | Use `flatMap` with appropriate mapper |
| Using `flatMap` to replace every `map` | Obscures one-to-one intent | Pick operator matching cardinality |
| Flattening parent-keyed data and discarding keys | Lost provenance | Map to `LineRef` beforehand |
| Calling `distinct` during `flatten` without policy | Drops valid duplicates | Keep duplicates; handle separately if needed |
| Converting ordered results to `HashSet` | Loses encounter order | Pick an order-preserving structure |
| Dropping `Optional.empty` when errors must be reported | Loses error trace/position | Use `Result` or metadata |
| Arbitrarily treating `null` as an empty group | Hides corrupt data | Validate at boundaries |
| Trying to flatten all levels with one `flatMap` | Type stays nested | Inspect depth and types |
| Unbounded recursion on arbitrarily deep input | Stack overflow | Depth limit / explicit stack |
| Unbounded `collect(toList())` on Cartesian product | Output explosion | Estimate, paginate, bound |
| Using `peek` for mandatory auditing | Lazy/short-circuit alters call count | Orchestrate in shell |
| `parallel().forEach(sharedList::add)` | Races and unguaranteed order | Use compliant collector |
| Reusing a consumed `Stream` | Lifecycle error | Build a fresh pipeline |
| Returning a file-backed `Stream` after closing file | Use-after-close bug | Explicit ownership |
| Not closing resource-backed `Stream`s | Resource leak | `try-with-resources` |
| Replacing an I/O `for` loop with one long pipeline | Changes timing/errors/audits | Differential tests |
| `collect(toList())` on infinite data | Non-termination / OOM | Appropriate terminal/algorithm |
| Deeply nested unreadable `flatMap` lambdas | Hard to review | Extract named functions or keep loops |
| Calling `groupingBy` and assuming full data recovery | Lost empty groups/metadata | Retain group keys separately |
| Benchmarking only on 5 elements | Unrepresentative of real load | Measure CPU, GC, heap, latency |

### Detailed Checklist

1. **What are the input and output types** before and after each stage?
2. Does the mapper return the **exact context type** required by `flatMap`?
3. Is the transformation **0/1/n** or really **1/1**?
4. Are you flattening exactly **one level** as intended?
5. For arbitrary-depth data, is there a recursive model with a depth limit?
6. Do you need to know **which parent group** each element came from?
7. Did you attach IDs/metadata before leaving parent scope?
8. Do **empty groups** need to be preserved?
9. Should duplicates be kept when multiple sources share a value?
10. Are group order and element order part of the contract?
11. What ordering does the `List`, `Set`, `Map`, or DB cursor guarantee?
12. Do extra `sorted`/`distinct` steps change semantics?
13. Is `filter` placed at the parent or child level?
14. Could `filter` accidentally drop every line of a parent?
15. Are null **groups** and null **elements** checked separately?
16. Are `null` callback returns handled consistently per the specific API?
17. Are `Optional.flatMap` and `Stream.flatMap` null policies being confused?
18. Is `Optional.stream()` mistakenly used on JDK 8?
19. Is `Optional.empty` genuinely allowed to be skipped?
20. When parsing fails, must **failure reason and position** be kept?
21. Are `List<Option<T>>` and `Option<List<T>>` distinguished?
22. How many elements can the `flatten` output contain?
23. If a mapper generates combinations, has the **product size** been estimated?
24. Is streaming needed instead of `collect(toList())`?
25. Are RAM/peak heap limits respected by the terminal?
26. How many substreams, allocations, and unnecessary boxings occur?
27. Is anything relying on consuming the same `Stream` multiple times?
28. Do you know when callbacks execute under **laziness**?
29. Are there side effects inside `map`/`flatMap`/`peek`?
30. If I/O is involved, who owns **connections, files, transactions, and close**?
31. Is `try-with-resources` used for file-backed `Stream`s?
32. Could cancellation/short-circuiting drop mandatory audits?
33. Does `parallel()` cause callbacks to contend on mutable state?
34. Does the collector preserve encounter order and duplicates?
35. Are `reduce`/`sum` and overflow policies verified when summing?
36. Are empty, single-element, multi-element, and duplicate groups tested?
37. Do tests verify each element has the **right parent key**?
38. Are results compared against a trusted reference loop during migration?
39. Are there property tests for count, order, and the three `flatMap` laws?
40. Would a `for` loop or named helper be clearer than the current pipeline?

## 37. Summary: Flatten the Right Level, Keep the Right Information

Core picture:

```text
flatten : List<List<A>> -> List<A>

map     : List<A> × (A -> B) -> List<B>

flatMap : List<A> × (A -> List<B>) -> List<B>
```

In Java 8 with Streams:

```java
List<Integer> result = groups.stream()
    .flatMap(List::stream)
    .collect(Collectors.toList());
```

and:

```java
List<String> lineIds = customers.stream()
    .flatMap(customer -> customer.orders.stream()
        .flatMap(order -> order.lines.stream()
            .map(line -> customer.id
                + "/" + order.id
                + "/" + line.sku)))
    .collect(Collectors.toList());
```

`map` is one-to-one. `flatMap` lets each source element produce **0, 1, or many elements**, then merges the generated contexts. That makes it a natural fit for nested data and a key piece of the Functor/Monad model alongside `Optional.flatMap`, `Result.flatMap`, and other compositional operations.

**Yet `flatten` is not a harmless "flatten everything" trick.** It strips one grouping layer. Empty groups can disappear from output, parent keys can be lost, order and duplicates must be governed explicitly, and optional absence or errors can vanish without a trace. Before using it, write down the **result type, flattening scope, context-retention policy, ordering, and error handling**.

**In Java, execution semantics matter too.** Streams are lazy, generally single-use, and do not make callbacks pure automatically. When resources, I/O, parallelism, or massive datasets are involved, ownership, memory bounds, and retry policies must be explicit. If a loop makes effect boundaries clearer, it may well be the better design choice.

**Conclusion:** `flatMap` is a powerful compositional tool for **one source expanding to many values**. Pair it with immutable data, explicit return types, properly layered filters, retained provenance when needed, and observation-based tests. The goal is **collection transformations that are meaningful, easy to reason about, and preserve every piece of information the business still needs**.
