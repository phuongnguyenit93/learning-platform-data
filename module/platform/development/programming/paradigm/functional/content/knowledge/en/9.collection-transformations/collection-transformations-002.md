# Filtering (`filter`) by Predicate Without Mutating the Source

An order management application needs to retrieve **paid** orders whose total amount meets a certain threshold. A familiar approach is iterating through the list, finding qualifying elements, and removing the rest. However, **removing elements from a shared list** can alter data in other parts of the program: a display screen loses orders, a report lacks records, or subsequent checks depend on the mutated order.

In functional programming, we express this requirement with **`filter`**: given a collection and a **predicate** (a function returning true/false), **produce a result containing the elements that satisfy the condition without mutating the input collection**. Filtering becomes a *data transformation*, not a destructive removal from the source.

This lesson belongs to the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module. We connect `filter` to **pure functions, immutability, higher-order functions, predicate composition, lazy evaluation, and side-effect management**. The main examples use **Java 8+** and **TypeScript/JavaScript** to clearly distinguish: *the source is not modified*, *the result is a new collection*, and *the elements themselves may still be the same referenced objects*.

> **Key idea:** `filter` selects elements; it **does not transform elements**, **does not remove elements from the source**, and **does not automatically make objects deeply immutable**. Stronger guarantees require explicit data type design, ownership, snapshots, and callback contracts.

## Learning Objectives

After this lesson, you can:

1. Define `filter` via a predicate **T → boolean** and describe the result in terms of element order.
2. Distinguish **filtering into a new collection** from **in-place removal/mutation** of the source via `remove`, `removeIf`, `splice`, or similar operations.
3. Write `filter` in Java using **Stream.filter(...).collect(Collectors.toList())** and in TypeScript using **Array.filter(...)**.
4. Explain the role of **higher-order functions** and why predicates should be pure and deterministic for the same input.
5. Distinguish **not mutating the source collection structure** from **element immutability** and **deep copies**.
6. Understand ordering, duplicate elements, empty results, all-match cases, and filtering traversal costs.
7. Explain **the laziness of Java `Stream.filter`** and the eager evaluation of JavaScript `Array.filter`.
8. Build combined filters using **AND/OR/NOT**, explain short-circuiting, and avoid unintended side effects.
9. Compare `filter` with **`find`, `some`, `every`, `anyMatch`, `allMatch`, `count`**, and recognize where early termination applies.
10. Test that the **source is unchanged**, results are accurate, predicates adhere to contracts, and external data is validated.

## 1. What Problem Does `filter` Solve?

### 1.1. The Collection Filtering Problem

Given a list of numbers:

~~~text
Source:    [ -3, 4, 0, 7, -2, 8 ]
Condition: x > 0
Result:    [ 4, 7, 8 ]
Source after filtering: [ -3, 4, 0, 7, -2, 8 ]  (unchanged)
~~~

We only **select** elements `4`, `7`, `8`; we do not compute a new element from each number, do not insert other elements, and do not modify the old list.

### 1.2. Expressing as a Function

We have:

\[
\operatorname{filter}(p,[x_1,x_2,\ldots,x_n])
= [\,x_i\mid p(x_i)=\mathrm{true}\,]
\]

Where **p: T → boolean** is the predicate; selected elements appear in their source occurrence order for ordered collections and stable filters such as `Array.filter` or sequential Java `Stream` with encounter order.

The condition can be stated in words:

> For each element of the source, check `p`. Keep the element if `p` is true; omit it from the **result** if `p` is false. There is no step that deletes elements from the **source**.

### 1.3. First TypeScript Example

~~~typescript
const source: ReadonlyArray<number> = [-3, 4, 0, 7, -2, 8];
const positive = (n: number): boolean => n > 0;

const selected = source.filter(positive);

console.log(selected); // [4, 7, 8]
console.log(source);   // [-3, 4, 0, 7, -2, 8]
~~~

**Array.filter** is a *higher-order function (HOF)* because it **takes a function** `positive` as a parameter. It returns a new array containing elements for which the predicate returns a truthy value. In this material, we use predicates that **return a true boolean** to reason about conditions cleanly.

### 1.4. First Java 8 Example

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> source =
    Arrays.asList(-3, 4, 0, 7, -2, 8);

List<Integer> selected = source.stream()
    .filter(n -> n > 0)
    .collect(Collectors.toList());

System.out.println(selected); // [4, 7, 8]
System.out.println(source);   // [-3, 4, 0, 7, -2, 8]
~~~

Here **Stream.filter** defines a filtering step; **collect** triggers traversal of the `Stream` and builds the result `List`. Java does not treat `selected` as a live view of `source`; it is a collection produced by the terminal operation.

### 1.5. Data Flow Diagram

~~~mermaid
flowchart LR
    A["Source: -3, 4, 0, 7, -2, 8"] --> B["Filter: n > 0"]
    B --> C["Result: 4, 7, 8"]
    A --> D["Source remains unchanged"]
~~~

The result path and source path play **two different roles**. When designing APIs, avoid naming something "filtered list" if that wording leads readers to think the original list was mutated.

## 2. From Mutating Loops to Non-Mutating Transformations

### 2.1. Anti-Pattern: Mutating the Source During Processing

Java example:

~~~java
List<Integer> numbers =
    new java.util.ArrayList<Integer>(
        java.util.Arrays.asList(-3, 4, 0, 7, -2, 8)
    );

numbers.removeIf(n -> n <= 0);
System.out.println(numbers); // [4, 7, 8]
~~~

The printed output matches the filter criterion, but **numbers has been directly modified**. If another variable holds a reference to `numbers`, it also sees the mutated source. `removeIf` is useful when **the data owner intentionally wants to mutate a mutable collection**; it does not satisfy the requirement "preserve the source."

In TypeScript/JavaScript, a source-mutating operation:

~~~typescript
const numbers = [-3, 4, 0, 7, -2, 8];
numbers.splice(0, 1); // Removes element at index 0 from source.
console.log(numbers); // [4, 0, 7, -2, 8]
~~~

Here `splice` is a **mutation** operation. Filtering by calling `splice` inside a loop is also prone to index-shifting bugs.

### 2.2. A Loop Can Also Leave the Source Unmodified

**Using `for` is not automatically wrong or side-effecting on input**. We can iterate over the source and build a new collection:

~~~typescript
function filterPositive(
  source: ReadonlyArray<number>
): number[] {
  const result: number[] = [];
  for (const value of source) {
    if (value > 0) {
      result.push(value);
    }
  }
  return result;
}

const source = [-3, 4, 0, 7, -2, 8];
const result = filterPositive(source);
console.log(result); // [4, 7, 8]
console.log(source); // Unchanged.
~~~

Here **push** modifies only a **newly created result array owned locally by the function**, without mutating `source`. Local mutation does not automatically give a function **observable side effects** if it does not expose intermediate state, does not mutate inputs, and its result depends solely on inputs.

### 2.3. Distinguishing Three Operations

| Operation | Goal | Mutates Source Structure? | Result Kind |
| --- | --- | --- | --- |
| **filter** | Select elements meeting a condition | No, under `Array.filter` and non-interfering `Stream` contracts | Collection of selected elements |
| **map** | Transform each element into another value | No, when callback does not mutate | Collection of transformed values |
| **removeIf/splice** | Remove elements from an existing collection | Yes | Mutated collection / auxiliary return value |

A predicate should only **return a "keep or drop" answer**, while building the new collection belongs to the `filter` algorithm.

### 2.4. Why Not Mutating the Source Is Useful

When inputs stay stable, other steps can reuse the same data:

~~~typescript
const orders = [
  { id: "A", paid: true },
  { id: "B", paid: false },
  { id: "C", paid: true }
];

const paid = orders.filter(order => order.paid);
const unpaid = orders.filter(order => !order.paid);

console.log(paid.map(o => o.id));   // ["A", "C"]
console.log(unpaid.map(o => o.id)); // ["B"]
console.log(orders.length);        // 3
~~~

If filtering returned results by deleting items from `orders`, computing the `unpaid` group afterward would fail because the source would have lost data.

### 2.5. Not Mutating the Source Does Not Make Every `filter` Call Pure

~~~typescript
let checks = 0;

const selected = [2, 3, 4].filter(n => {
  checks++;     // Observable side effect outside the callback.
  return n > 2;
});
~~~

The source array remains unchanged, yet the check increments `checks`. **A callback with effects** makes the overall operation impure in the sense of having observable side effects. When computable reasoning is needed, use pure predicates.

## 3. Predicate: A Condition Taking One Element and Returning Boolean

### 3.1. Notation and Signature

~~~typescript
type Predicate<T> = (value: T) => boolean;

const isEven: Predicate<number> =
  n => n % 2 === 0;
~~~

In Java:

~~~java
java.util.function.Predicate<Integer> isEven =
    n -> n % 2 == 0;
~~~

Both express the same idea: **a condition is a typed function**. Pass that function to `filter` instead of duplicating the same checking expression across multiple `for` loops.

### 3.2. Predicates Should Be Pure and Deterministic

~~~typescript
type Order = Readonly<{
  id: string;
  amountMinor: number;
  paid: boolean;
}>;

const paid: Predicate<Order> = order => order.paid;
const expensive: Predicate<Order> =
  order => order.amountMinor >= 500;
~~~

If an `Order` snapshot does not change and the predicate only reads it, the same input produces the same output. **That guarantee comes from behavior and data**, not from TypeScript naming a type `Predicate`.

### 3.3. Combining Conditions with AND, OR, and NOT

~~~typescript
const paidAndExpensive: Predicate<Order> = order =>
  paid(order) && expensive(order);

const paidOrExpensive: Predicate<Order> = order =>
  paid(order) || expensive(order);

const unpaid: Predicate<Order> = order =>
  !paid(order);
~~~

Every predicate has the same type **Order → boolean**, so they can be passed interchangeably to `Array.filter`. AND/OR use **short-circuiting**; if predicates have side effects, call counts and invocation order affect behavior.

### 3.4. Java 8: `Predicate.and`, `or`, `negate`

~~~java
java.util.function.Predicate<Integer> positive =
    n -> n > 0;
java.util.function.Predicate<Integer> even =
    n -> n % 2 == 0;

java.util.function.Predicate<Integer> positiveEven =
    positive.and(even);

java.util.function.Predicate<Integer> positiveOrEven =
    positive.or(even);

java.util.function.Predicate<Integer> notPositive =
    positive.negate();
~~~

**Predicate.negate()** exists in Java 8; **Predicate.not(predicate)** was added in Java 11. When targeting Java 8 examples, use `negate()` to preserve compilability.

### 3.5. Predicate Names Must Match Their Specification

**isPaid** should only express paid status, not initiate a payment charge. **isMember** should check membership information loaded from a trusted source, not silently write membership permissions into a database. A callback named like a predicate that performs I/O makes filtering unpredictable, especially when retried or run in parallel.

### 3.6. Watch Out for Conditions on Unvalidated Data

~~~typescript
function isEligibleAmount(amountMinor: number): boolean {
  return Number.isSafeInteger(amountMinor) &&
    amountMinor >= 500;
}
~~~

This is a numeric bounds check for illustration, not a complete monetary system. For untrusted JSON data, **decode/validate types and domain ranges first** before constructing trusted `Order` values; `filter` does not convert the string `"false"` to boolean `false` or guard against overflowing amounts.

## 4. JavaScript/TypeScript `Array.filter`: Result and Contract

### 4.1. Common Syntax

~~~typescript
const source: ReadonlyArray<number> = [1, 2, 3, 4, 5];
const result = source.filter(n => n % 2 === 1);

console.log(result); // [1, 3, 5]
console.log(source); // [1, 2, 3, 4, 5]
~~~

`Array.filter` is called on `source`, runs synchronously across present array positions, and builds a new result array. It **does not delete elements** from `source`.

### 4.2. `Array.filter` Callback Accepts Additional Parameters

Conceptual signature:

~~~typescript
array.filter((value, index, array) => boolean)
~~~

Where **value** is the current element, **index** is the index in the source, and **array** is the array on which `filter` was called. Most domain predicates only need **value**:

~~~typescript
const names = ["Lan", "Mai", "Bình"];

const longerThanThree = names.filter(
  (name, index) => name.length > 3 && index >= 0
);

console.log(longerThanThree); // ["Bình"]
~~~

The `index >= 0` check here is redundant and only illustrates the callback signature. To reuse the same predicate across multiple APIs, write functions that accept only the **data actually needed** rather than coupling to array indices.

### 4.3. `filter` Creates a New Array, Even When All Elements Match

~~~typescript
const source = [2, 4, 6];
const result = source.filter(n => n > 0);

console.log(result);          // [2, 4, 6]
console.log(result === source); // false
~~~

The result array can contain the **same element values**, yet it is a **different array**. Collection identity must be distinguished from content equality.

### 4.4. When No Elements Match

~~~typescript
const selected = [1, 3, 5].filter(n => n % 2 === 0);
console.log(selected);        // []
console.log(selected.length); // 0
~~~

Finding no matches is a normal case, not necessarily an error. The API should specify whether to use an **empty array**, an `Option`/`Result` type, or a business message depending on intent; `filter` itself returns a potentially empty result collection.

### 4.5. `Array.filter` Does Not Support `async` Predicates via `await`

~~~typescript
const source = [1, 2, 3];

const wrong = source.filter(async n => n > 1);
// DOES NOT filter properly: every callback returns a Promise (truthy object).

console.log(wrong); // [1, 2, 3] in this case.
~~~

**Array.filter does not await Promises**. If filtering must rely on asynchronous work, define evaluation, errors, and concurrency explicitly:

~~~typescript
async function filterAsync<T>(
  values: ReadonlyArray<T>,
  accepted: (value: T) => Promise<boolean>
): Promise<T[]> {
  const flags = await Promise.all(
    values.map(value => accepted(value))
  );
  return values.filter((_, index) => flags[index]);
}
~~~

**filterAsync** above launches all calls and awaits all results, then filters by index to preserve order. It **does not short-circuit**, does not bound concurrency, and does not cancel pending tasks if one Promise rejects. Large-scale I/O requires a solution with explicit **rate limits, timeouts, cancellation, and retries**.

### 4.6. Avoid Predicates That Mutate the Source Array

~~~typescript
const data = [1, 2, 3, 4];

// Do not write:
// const result = data.filter(value => {
//   data.pop();
//   return value % 2 === 0;
// });
~~~

Even though `filter` creates a new result array, the callback still has access to `data` and can mutate it. Mutating the source during iteration makes results hard to reason about. **Do not mutate the source array inside the callback.**

### 4.7. Sparse Arrays with Holes and Filtering Behavior

In JavaScript, `Array.filter` **does not invoke the callback for indices with no actual element** (holes), and the result places selected elements at contiguous indices:

~~~javascript
const sparse = [];
sparse[2] = "C";

const selected = sparse.filter(() => true);
console.log(selected); // ["C"]
~~~

When processing business data, prefer dense arrays without holes; this example is a reminder that **"an array with `length === 3`" does not necessarily contain three values**.

## 5. Java 8 `Stream.filter`: Describe Processing Before Executing

### 5.1. Core Syntax

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> names =
    Arrays.asList("Lan", "Mai", "Binh", "Hoa");

List<String> longNames = names.stream()
    .filter(name -> name.length() >= 4)
    .collect(Collectors.toList());

System.out.println(longNames); // [Binh]
System.out.println(names);     // [Lan, Mai, Binh, Hoa]
~~~

Java `Stream` expresses a **pipeline**: `stream()` creates the source, `filter` describes an intermediate step, and `collect` is the **terminal operation** that triggers evaluation. This is a form of **lazy evaluation** at the `Stream` pipeline level.

### 5.2. Filtering a Stream vs. Removing from a List

~~~java
List<Integer> original = new java.util.ArrayList<Integer>(
    Arrays.asList(1, 2, 3, 4, 5)
);

List<Integer> even = original.stream()
    .filter(value -> value % 2 == 0)
    .collect(Collectors.toList());

System.out.println(even);     // [2, 4]
System.out.println(original); // [1, 2, 3, 4, 5]
~~~

The change is in the **result value**, not in `original`. By contrast:

~~~java
original.removeIf(value -> value % 2 != 0);
System.out.println(original); // [2, 4] — source has been modified.
~~~

**removeIf** has a valid place when the application **exclusively owns and intends to mutate the `List`**. It is not an equivalent substitute when the requirement is to keep the source intact.

### 5.3. Java `Stream.filter` Is a Lazy Intermediate Operation

~~~java
java.util.stream.Stream<Integer> positive =
    Arrays.asList(-2, 1, 3).stream()
        .filter(value -> {
            System.out.println("checking " + value);
            return value > 0;
        });

System.out.println("pipeline created");

List<Integer> result = positive
    .collect(Collectors.toList());
// "checking" lines are printed only when the terminal operation runs.
~~~

This snippet uses console printing to **observe laziness**, not as a callback style recommended for pure business logic. Defining `filter` alone does not trigger evaluation; the terminal operation pulls data through the pipeline.

### 5.4. Pipelines with `findFirst` or `anyMatch` Can Short-Circuit

~~~java
java.util.Optional<Integer> firstEven =
    Arrays.asList(1, 3, 4, 6, 8).stream()
        .filter(n -> n % 2 == 0)
        .findFirst();

System.out.println(firstEven.get()); // 4
~~~

Because **findFirst** needs only the first matching element in an ordered sequential stream, it does not need to scan the rest of the source after finding `4`. Contrast that with **collecting all elements**: a filter producing the full list must typically inspect every source element to decide keep/drop.

### 5.5. A Stream Is Not a List That Can Be Reused Arbitrarily

~~~java
java.util.stream.Stream<Integer> stream =
    Arrays.asList(1, 2, 3).stream().filter(n -> n > 1);

System.out.println(stream.count()); // 2

// Invalid lifecycle:
// System.out.println(stream.count());
// The Stream is already consumed/closed after the terminal operation.
~~~

Do not build APIs returning a `Stream` while implicitly promising callers can reuse it multiple times like a `List`. To run multiple independent filters on the same `List`, create **a new Stream each time from a stable source `List`**.

### 5.6. `Collectors.toList` and Mutability

In Java 8:

~~~java
List<Integer> result = Arrays.asList(1, 2, 3).stream()
    .filter(n -> n > 1)
    .collect(Collectors.toList());
~~~

**Collectors.toList() provides no specific guarantees about the List's type, mutability, serializability, or thread safety**. On common implementations it returns an `ArrayList`, but **do not write logic relying on that**.

If a mutable result list of an explicit collection type is needed:

~~~java
List<Integer> mutableResult = Arrays.asList(1, 2, 3).stream()
    .filter(n -> n > 1)
    .collect(Collectors.toCollection(
        java.util.ArrayList::new
    ));
~~~

If a structurally unmodifiable `List` is needed:

~~~java
List<Integer> immutableView = java.util.Collections.unmodifiableList(
    new java.util.ArrayList<Integer>(mutableResult)
);
~~~

This is a **copied List** wrapped in an unmodifiable view: callers cannot add or remove through the wrapper, yet **element objects inside may still be mutable**. **Stream.toList()** was added in Java 16 and **does not exist in Java 8**, so do not use it for Java 8 demo targets.

### 5.7. Stream Non-Interference

By the Java Streams usage contract, behavioral parameters like predicates must be **non-interfering**: they must not modify the stream source while traversal is in progress. On non-concurrent mutable sources, interference can cause **`ConcurrentModificationException`**, inconsistent results, or undefined behavior.

~~~java
List<Integer> source = new java.util.ArrayList<Integer>(
    Arrays.asList(1, 2, 3, 4)
);

// Do not do this:
// List<Integer> result = source.stream()
//     .filter(n -> {
//         source.remove(n);  // Mutates source during traversal.
//         return n > 2;
//     })
//     .collect(Collectors.toList());
~~~

**Non-interference** and **stateless predicates** allow both the runtime and human readers to reason that filtering does not depend on interleaved mutations.

### 5.8. Stream Element Ordering

An **ordered sequential Stream** from a `List` typically preserves encounter order during `filter`, so `[5, 2, 5, 3]` filtered for odd numbers yields `[5, 5, 3]`. With **unordered** sources or operations that remove ordering constraints, you cannot assert the result always matches a particular `List` order. In particular, parallel streams have their own ordering and performance constraints.

## 6. Leaving the Collection Unchanged Is Not Enough: Elements Can Be the Same Objects

### 6.1. `filter` Is Usually Shallow at the Element Level

~~~typescript
type Item = { id: string; quantity: number };

const original: Item[] = [
  { id: "A", quantity: 2 },
  { id: "B", quantity: 0 }
];

const selected = original.filter(item => item.quantity > 0);

console.log(selected !== original);       // true
console.log(selected[0] === original[0]); // true
~~~

**The result array differs from the source array**, yet the selected element **is still the same object**. This is not a deep copy. If code mutates the selected object in one place, both collections observe the modified object state.

### 6.2. A Misleading Aliasing Example

~~~typescript
const source = [{ id: "A", quantity: 2 }];
const filtered = source.filter(item => item.quantity > 0);

filtered[0].quantity = 99;

console.log(source[0].quantity); // 99
~~~

This **does not prove `Array.filter` mutated `source`**; the mutation occurred at **`filtered[0].quantity = 99`**. However, it proves that **not mutating the source's structure** is weaker than "source data is immutable at every level."

### 6.3. Java Also Shares Element References

~~~java
final class MutableItem {
    String id;
    int quantity;
    MutableItem(String id, int quantity) {
        this.id = id;
        this.quantity = quantity;
    }
}

List<MutableItem> source = Arrays.asList(
    new MutableItem("A", 2),
    new MutableItem("B", 0)
);

List<MutableItem> selected = source.stream()
    .filter(item -> item.quantity > 0)
    .collect(Collectors.toList());

selected.get(0).quantity = 99;
System.out.println(source.get(0).quantity); // 99
~~~

**`MutableItem` objects are not copied** by `Stream.filter`. When building a system that requires snapshots, decide on **immutable elements, deep copies, or conversion to immutable DTOs** in a step with its own contract.

### 6.4. `Readonly` Types Do Not Freeze Objects at Runtime

~~~typescript
type Product = Readonly<{
  id: string;
  amountMinor: number;
}>;

function paidProducts(
  products: ReadonlyArray<Product>
): Product[] {
  return products.filter(p => p.amountMinor > 0);
}
~~~

**ReadonlyArray<Product>** blocks `push`/`splice` on the `products` parameter during type checking; **Readonly<Product>** blocks direct field assignment at compile time. However, if an object has another **mutable alias**, that alias can still modify runtime data. For nested DTOs, distinguish shallow `readonly` from deep immutability.

### 6.5. `Object.freeze` and Its Scope of Protection

~~~typescript
const raw = { id: "A", amountMinor: 500 };
const snapshot = Object.freeze({ ...raw });
const chosen = [snapshot].filter(p => p.amountMinor >= 500);

console.log(Object.isFrozen(chosen[0])); // true
~~~

**Object.freeze** only shallowly freezes the target object, not nested objects. For primitive-only fields like in the example, it suffices to prevent direct field mutation; in real systems, discipline around immutable snapshots is still necessary.

### 6.6. The Filtered Result Can Still Be Structurally Mutated Independently

~~~typescript
const source = [1, 2, 3];
const selected = source.filter(n => n > 1);
selected.push(10);

console.log(source);   // [1, 2, 3]
console.log(selected); // [2, 3, 10]
~~~

`filter` creates a new collection, so structural mutations on `result` do not directly affect `source`'s structure. If an API wants to prevent callers from editing `result`, return a **readonly view/type** or build an unmodifiable collection; that **does not eliminate object sharing** if elements are mutable.

## 7. Important Properties When the Predicate Is Pure

For convenient reasoning, assume:

- The source is ordered and not modified during traversal.
- The predicate is **total** on the data domain: for valid inputs it always returns a Boolean and does not throw.
- The predicate is **pure** and does not depend on changing external state.
- There are no races or special traversal mechanisms altering encounter order.

Under these assumptions, we get useful properties.

### 7.1. `filter` Always Yields a Subsequence

The result contains only elements already present in the source, in the same relative order. No new elements are created by `filter`:

~~~text
source  = [A, B, A, C]
filter: isA
result  = [A, A]
~~~

Duplicate elements **are not automatically removed**. If distinct/unique values are desired, that is a different transformation requiring an explicit definition of equality.

### 7.2. Non-Increasing Cardinality

For finite sources:

\[
0\leq |\operatorname{filter}(p,xs)|\leq|xs|
\]

`filter` cannot return more elements than the source when each element is inspected and kept or dropped once.

### 7.3. Keeping All Elements

If the predicate is always true:

\[
\operatorname{filter}(\mathrm{true},xs)=xs
\]

This equality concerns **content/element order**; it does not mean the resulting collection has the same identity as `source`. JavaScript `Array.filter` still creates a new array, and Java `Stream.collect` creates a result collection according to the collector's contract.

### 7.4. Keeping No Elements

\[
\operatorname{filter}(\mathrm{false},xs)=[]
\]

The result is an empty collection; the source is unchanged.

### 7.5. Filtering Twice with the Same Predicate (Content Idempotence)

\[
\operatorname{filter}(p,\operatorname{filter}(p,xs))
=\operatorname{filter}(p,xs)
\]

Every element passing `p` the first time also passes `p` the second time if `p` is pure and stable. **New collection identity may still differ**. If `p` reads a clock or mutates state, the law's result guarantee no longer holds.

### 7.6. Two Filter Passes Equivalent to AND

\[
\operatorname{filter}(q,\operatorname{filter}(p,xs))
=\operatorname{filter}(x\mapsto p(x)\land q(x),xs)
\]

With pure predicates, both keep elements satisfying **both `p` and `q`**. Call order of `p`/`q` and short-circuiting must be considered if effects or exceptions can occur:

~~~typescript
const source = [1, 2, 3, 4, 5, 6];
const positive = (n: number) => n > 0;
const even = (n: number) => n % 2 === 0;

const separate = source.filter(positive).filter(even);
const combined = source.filter(n => positive(n) && even(n));

console.log(separate); // [2, 4, 6]
console.log(combined); // [2, 4, 6]
~~~

### 7.7. Distribution Over List Concatenation

\[
\operatorname{filter}(p,xs \mathbin{+\!\!+} ys)
=\operatorname{filter}(p,xs)
\mathbin{+\!\!+}\operatorname{filter}(p,ys)
\]

With order-preserving list concatenation and pure predicates, filtering after concatenating equals filtering each chunk then concatenating the results. This is useful when processing data in chunks; however, if results need **global ordering, rate-limit policies, or consistent snapshots**, the full processing contract must be verified.

### 7.8. Reordering/Sorting Is Not Permitted Automatically

`filter` **does not sort**; sorting requires a separate operation. An input-order-preserving `filter` must not arbitrarily change the order of business steps when results or effects might differ.

### 7.9. Testing the Non-Mutation Property

A stronger test than just comparing outputs:

~~~typescript
const source = [1, 2, 3, 4];
const before = [...source];
const output = source.filter(n => n % 2 === 0);

if (source.length !== before.length ||
    source.some((v, i) => v !== before[i])) {
  throw new Error("Source was mutated");
}
if (output.join(",") !== "2,4") {
  throw new Error("Incorrect filter result");
}
~~~

This is a structural test for primitive arrays. For mutable objects, deep snapshots or checks on committed immutable fields are required; comparing identical references alone cannot detect all internal content mutations.

## 8. `filter` and Other Selection/Aggregation Operations

### 8.1. `filter` and `map`

**Filter** either selects an element or drops it. **Map** always produces one corresponding output value per input element in a normal finite collection:

~~~typescript
const products = [
  { id: "P1", price: 100 },
  { id: "P2", price: 0 },
  { id: "P3", price: 200 }
];

const positivePrices = products.filter(p => p.price > 0);
const ids = positivePrices.map(p => p.id);

console.log(ids); // ["P1", "P3"]
~~~

Here `filter` reduces element count; `map` turns **Product → string**. Creating a new object with normalized properties is the job of `map`, not of a `filter` predicate.

### 8.2. `filter` and `find`/`findFirst`

~~~typescript
const values = [1, 3, 4, 6];

const allEven = values.filter(n => n % 2 === 0);
const firstEven = values.find(n => n % 2 === 0);

console.log(allEven);  // [4, 6]
console.log(firstEven); // 4
~~~

**filter** collects all matches; **find** needs only the first match and can stop early. When no element matches, **find returns `undefined`**, while `filter` returns an empty array.

In Java:

~~~java
java.util.Optional<Integer> firstEven =
    java.util.Arrays.asList(1, 3, 4, 6).stream()
        .filter(n -> n % 2 == 0)
        .findFirst();
~~~

### 8.3. `filter` and `some`/`anyMatch`

If the question is only "**does at least one element match?**", creating a result array may be unnecessary:

~~~typescript
const values = [1, 3, 4, 6];
const anyEven = values.some(n => n % 2 === 0);
console.log(anyEven); // true
~~~

Java equivalent:

~~~java
boolean anyEven = java.util.Arrays.asList(1, 3, 4, 6)
    .stream()
    .anyMatch(n -> n % 2 == 0);
~~~

**some/anyMatch** can stop as soon as one valid element is seen, unlike building the entire list with `filter`.

### 8.4. `filter` and `every`/`allMatch`

~~~typescript
const values = [2, 4, 6];
console.log(values.every(n => n > 0)); // true
~~~

**every/allMatch** checks every element and returns a Boolean. On an empty collection, they return `true` by universal quantification ("no element violates the condition"); if the domain requires a non-empty list, check size explicitly.

### 8.5. `filter` and `count`

If only the matching count is needed:

~~~java
long count = java.util.Arrays.asList(-1, 2, 4, 5)
    .stream()
    .filter(n -> n > 0)
    .count();

System.out.println(count); // 3
~~~

In TypeScript, **source.filter(p).length** is often right in meaning yet allocates an intermediate array; a counting `for` loop or `reduce` can avoid allocation if it becomes a real bottleneck. Always choose APIs based on the **required output value**, rather than defaulting to `filter` for every question.

### 8.6. `filter` Does Not Deduplicate

~~~typescript
const source = [2, 2, 3, 2];
const filtered = source.filter(n => n % 2 === 0);
console.log(filtered); // [2, 2, 2]
~~~

If distinctness is needed, apply a separate step:

~~~typescript
const unique = [...new Set(filtered)];
console.log(unique); // [2]
~~~

For objects, `Set` reference-identity equality may differ from domain equality; define an appropriate key or comparator.

### 8.7. `filter` and `groupBy`/`partition`

**Filter** returns only the matching group; if both matching and non-matching groups are needed, you can filter twice or use a single-pass `partition` loop:

~~~typescript
function partition<T>(
  source: ReadonlyArray<T>,
  predicate: (value: T) => boolean
): { matching: T[]; other: T[] } {
  const matching: T[] = [];
  const other: T[] = [];
  for (const value of source) {
    (predicate(value) ? matching : other).push(value);
  }
  return { matching, other };
}
~~~

This is a non-mutating HOF that calls `predicate` **once per element** in normal execution. If the predicate is pure, the split is consistent. If the predicate has side effects or reads changing state, filtering twice may fail to produce exact complementary groups.

### 8.8. `filter` and Lazy Iterators

`Array.filter` builds an array eagerly; Java `Stream.filter` is lazy intermediate. For huge or infinite data, **do not force building an in-memory `List` of infinite elements**. An iterator/generator can yield elements on demand:

~~~javascript
function* filterIterable(source, predicate) {
  for (const value of source) {
    if (predicate(value)) {
      yield value;
    }
  }
}

const values = filterIterable([1, 2, 3, 4], n => n > 2);
console.log([...values]); // [3, 4]
~~~

A **generator** illustrates one way to implement lazy filtering; spreading it into an array still consumes the entire finite iterator. With large or infinite sources, the caller must manage output limits and source lifecycles.

## 9. Real-World Data: Selecting Orders by Condition

### 9.1. Defining Snapshot Input

~~~typescript
type Order = Readonly<{
  id: string;
  paid: boolean;
  amountMinor: number;
  currency: string;
}>;

const orders: ReadonlyArray<Order> = [
  { id: "A", paid: true, amountMinor: 800, currency: "VND" },
  { id: "B", paid: false, amountMinor: 900, currency: "VND" },
  { id: "C", paid: true, amountMinor: 300, currency: "VND" },
  { id: "D", paid: true, amountMinor: 1200, currency: "VND" }
];
~~~

Here **amountMinor** is an integer illustrating the smallest unit of a currency in the model; a real system needs accurate currency and rounding models. Example data is assumed validated before entering the core.

### 9.2. Named Predicates

~~~typescript
const isPaid = (order: Order): boolean => order.paid;
const atLeast500 = (order: Order): boolean =>
  order.amountMinor >= 500;

const isEligible = (order: Order): boolean =>
  isPaid(order) && atLeast500(order);
~~~

Naming helps readers separate **business rules** from **data traversal mechanics**.

### 9.3. Results Without Modifying the Source

~~~typescript
const accepted = orders.filter(isEligible);
const acceptedIds = accepted.map(order => order.id);

console.log(acceptedIds); // ["A", "D"]
console.log(orders.length); // 4, unchanged.
~~~

The source still retains orders `B` and `C` for reporting or other rules.

### 9.4. Combining `filter` Before `map`

~~~typescript
const names = orders
  .filter(isEligible)
  .map(order => order.id);
~~~

Conversely, if you map to string IDs first and then try to filter by `paid`/`amountMinor`, those business fields are no longer present on the mapped results. **Pipeline order must preserve the information needed by later stages.**

### 9.5. Security Boundary: The "Paid" Source Must Be Trusted

A **`paid: true`** field sent in a client request does not prove a transaction was paid. The shell layer must fetch and validate facts from a trusted source before the pure core filters the snapshot on `paid`.

**HOFs accepting predicates** enable reuse of selection logic, but do not replace authentication, authorization, or freshness checks on transaction state.

### 9.6. Filtering with Dynamic Configuration

~~~typescript
type Policy = Readonly<{
  minimumMinor: number;
  requiredCurrency: string;
}>;

function makeEligible(
  policy: Policy
): (order: Order) => boolean {
  const minimum = policy.minimumMinor;
  const currency = policy.requiredCurrency;
  return order =>
    order.paid &&
    order.amountMinor >= minimum &&
    order.currency === currency;
}

const policySnapshot: Policy = {
  minimumMinor: 500,
  requiredCurrency: "VND"
};
const currentEligible = orders.filter(
  makeEligible(policySnapshot)
);
~~~

**makeEligible** returns a closure capturing locked-in primitive configuration values. If the policy is fetched and validated at the boundary, the filter stays pure without querying remote config per order.

### 9.7. Do Not Swap Configuration Mid-Traversal

Re-reading policy per element can evaluate the same batch under **different thresholds** if configuration changes midway. When consistency matters, establish a **policy version/snapshot** and effective scope rather than relying solely on `filter` "not mutating the list."

## 10. Time, Memory Cost, and When to Optimize

### 10.1. Cost on Finite Collections

With `n` elements, a `filter` must **check up to `n` elements** to construct the full result list in a linear scan model. If each predicate call costs `C` on average, time complexity is roughly:

\[
O(n\cdot C)
\]

If `k` elements are kept, creating the result array/`List` typically requires **O(k)** space for slots/references, excluding auxiliary runtime/collector overhead. For object references, `filter` **does not automatically deep-clone every object**.

### 10.2. Callback Cost Is Not Always the Bottleneck

In real applications, major costs often lie in **database queries, network, decoding, allocation, sorting, or `BigDecimal` calculations**. Do not assume a `for` loop is always faster than `Stream.filter`, or `Array.filter` is always faster than a loop. In Java, the JIT can inline lambdas; in JavaScript, engines have their own optimizations.

Measure on representative workloads with proper warm-up and identify the bottleneck before trading readability for micro-optimizations.

### 10.3. Intermediate Array Allocations

~~~typescript
const labels = orders
  .filter(isEligible)          // Creates selected Order array.
  .map(order => order.id);     // Creates string array.
~~~

In JavaScript, those two steps allocate intermediate arrays per `Array` method semantics. For very large datasets under real memory pressure, a loop constructing `labels` directly can reduce allocations:

~~~typescript
const labels: string[] = [];
for (const order of orders) {
  if (isEligible(order)) {
    labels.push(order.id);
  }
}
~~~

Both can leave the source untouched. An optimization is worthwhile only when it **preserves business semantics and is backed by benchmarks**.

### 10.4. Java Streams Can Fuse Intermediate Operations

~~~java
List<String> ids = orders.stream()
    .filter(order -> order.isPaid())
    .map(order -> order.getId())
    .collect(java.util.stream.Collectors.toList());
~~~

This is a **Java sketch** assuming an `Order` type with `isPaid()`/`getId()`. Stateless intermediate operations in Java `Stream` are typically **lazy** and execute as a fused pipeline when the terminal operation pulls elements, without necessarily allocating an intermediate `List` after `filter`.

### 10.5. Parallel Filtering Is Not Always Faster

Parallel `Stream`/worker pipelines can boost throughput when per-element computation is substantial and independent, yet they introduce splitting, scheduling, and result-combining costs. Predicates must be **non-interfering/stateless** by contract; source data must not be mutated concurrently. On small lists, parallel overhead can exceed gains.

### 10.6. If Only One Result Is Needed, Use Early Termination

If the task only needs to verify that one order meets the policy, **`some`/`anyMatch`** communicates intent better than `filter` followed by `length`/`size`. It reduces storage and can avoid scanning the remainder.

### 10.7. Filter in the Database or in Memory?

For large datasets residing in a database, transferring all rows to RAM just to filter wastes I/O. If the condition translates faithfully into a query, **filtering at the data source** reduces data transfer. However, consider:

- Do SQL `NULL` and three-valued logic differ from the code predicate?
- Do collation, timezone, or currency rules affect comparisons?
- Does the query have snapshot/transaction consistency?
- Does the query have proper indexes, authorization checks, and result limits?

Do not push a pure predicate down to SQL if semantic differences alter the business policy without verification.

## 11. Complete TypeScript Program: Filtering a Snapshot Without Source Mutation

The program below can be placed in **FilterWithoutMutationDemo.ts** of a TypeScript project targeting ES2015+ with `strict` enabled. It uses a **runtime decoder**, locked-in snapshot data, named predicates, `Array.filter`, and self-verifying assertions. All code stays within this Markdown lesson; do not create practice files outside the assigned scope.

~~~typescript
type Order = Readonly<{
  id: string;
  paid: boolean;
  amountMinor: number;
  currency: string;
}>;

type Policy = Readonly<{
  minimumMinor: number;
  currency: string;
}>;

type Predicate<T> = (value: T) => boolean;

function decodeOrder(raw: unknown): Order {
  if (raw === null || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new Error("Order must be an object");
  }
  const value = raw as Record<string, unknown>;
  if (typeof value.id !== "string" ||
      value.id.trim().length === 0 ||
      typeof value.paid !== "boolean" ||
      typeof value.amountMinor !== "number" ||
      !Number.isSafeInteger(value.amountMinor) ||
      value.amountMinor < 0 ||
      typeof value.currency !== "string" ||
      value.currency.trim().length === 0) {
    throw new Error("Order is missing fields or has invalid types");
  }
  return Object.freeze({
    id: value.id,
    paid: value.paid,
    amountMinor: value.amountMinor,
    currency: value.currency
  });
}

function makeEligible(policy: Policy): Predicate<Order> {
  if (!Number.isSafeInteger(policy.minimumMinor) ||
      policy.minimumMinor < 0 ||
      policy.currency.trim().length === 0) {
    throw new Error("Invalid policy");
  }
  // Lock in primitive values for a policy snapshot.
  const minimum = policy.minimumMinor;
  const currency = policy.currency;
  return order =>
    order.paid &&
    order.amountMinor >= minimum &&
    order.currency === currency;
}

function select<T>(
  source: ReadonlyArray<T>,
  accepted: Predicate<T>
): T[] {
  // New result array; source is not mutated by this function.
  return source.filter(accepted);
}

function assertEqual<T>(
  label: string,
  actual: T,
  expected: T
): void {
  if (actual !== expected) {
    throw new Error(
      label + ": expected " +
      String(expected) + ", got " + String(actual)
    );
  }
}

function ids(orders: ReadonlyArray<Order>): string {
  return orders.map(order => order.id).join(",");
}

function main(): void {
  const source: ReadonlyArray<Order> = Object.freeze([
    decodeOrder({
      id: "A", paid: true,
      amountMinor: 700, currency: "VND"
    }),
    decodeOrder({
      id: "B", paid: false,
      amountMinor: 900, currency: "VND"
    }),
    decodeOrder({
      id: "C", paid: true,
      amountMinor: 300, currency: "VND"
    }),
    decodeOrder({
      id: "D", paid: true,
      amountMinor: 1200, currency: "VND"
    })
  ]);
  const policy: Policy = Object.freeze({
    minimumMinor: 500,
    currency: "VND"
  });

  const before = [...source];
  const eligible = makeEligible(policy);

  // 1. Create a new result array.
  const accepted = select(source, eligible);
  assertEqual("Accepted IDs", ids(accepted), "A,D");
  assertEqual("Original IDs", ids(source), "A,B,C,D");
  assertEqual("Original length", source.length, 4);
  assertEqual("New result array",
    accepted === source, false);

  // 2. Selected elements are still the same objects.
  assertEqual("Selected element identity",
    accepted[0] === source[0], true);

  // 3. Mutating the result array's structure does not mutate source.
  accepted.push(
    decodeOrder({
      id: "X", paid: true,
      amountMinor: 500, currency: "VND"
    })
  );
  assertEqual("Result can grow", accepted.length, 3);
  assertEqual("Original stays length 4", source.length, 4);

  // 4. Source still holds the same elements at the same positions.
  before.forEach((item, index) => {
    assertEqual(
      "Source item " + index,
      source[index] === item,
      true
    );
  });

  // 5. Empty, all, and duplicate filters.
  assertEqual("Empty", select(source, () => false).length, 0);
  assertEqual("All", select(source, () => true).length, 4);
  const repeated = [source[0], source[0], source[1]];
  assertEqual(
    "Duplicates preserved",
    select(repeated, eligible).length,
    2
  );

  // 6. Composing two pure filters.
  const paid = (order: Order) => order.paid;
  const meetsMinimum = (order: Order) =>
    order.amountMinor >= 500;
  const separate = source.filter(paid).filter(meetsMinimum);
  const combined = source.filter(order =>
    paid(order) && meetsMinimum(order)
  );
  assertEqual("Separate vs combined",
    ids(separate), ids(combined));

  // 7. Not found via find: undefined.
  const missing = source.find(order => order.id === "Z");
  assertEqual("Find missing", missing, undefined);

  console.log("PASS: TypeScript filter without source mutation");
  console.log(ids(source)); // A,B,C,D
  console.log(ids(source.filter(eligible))); // A,D
}

main();
~~~

### 11.1. Verified Contracts

**source.filter** preserves source structure, produces a new array, and retains the relative order of selected items. The program also checks that **each result element is the same selected object**, avoiding the misconception of a deep copy.

### 11.2. Why Use `Object.freeze` in the Demo?

Orders contain only primitive properties, so **object-level freeze** helps ensure tests catch unintended field mutations. In production, if `Order` holds nested arrays/objects, deep immutability or explicit ownership is required. **Freezing does not turn unvalidated JSON into trusted data**; `decodeOrder` performs the basic shape validation.

### 11.3. Generic `select` HOF Reusable Across Types

~~~typescript
const values = [1, -1, 2, 0];
const positive = select(values, value => value > 0);
console.log(positive); // [1, 2]
~~~

**select<T>** needs no knowledge of `T`'s fields: the caller supplies the predicate. That is reasonable generality — a general traversal algorithm with caller-defined selection criteria.

### 11.4. What the Program Does Not Prove

The program checks structure and outputs on concrete cases; it does not prove authorization safety or transaction consistency. Real **`paid`** data must come from a trusted payment system, and policies from validated, version-controlled configuration.

## 12. Complete Java 8 Program: `Stream.filter` and Immutable Sources

Place the code below into a practice file **FilterWithoutMutationJavaDemo.java** in a Java 8+ project. It uses standard JDK classes, requires no database, asserts invariants via `AssertionError`, and demonstrates how the source is preserved.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public final class FilterWithoutMutationJavaDemo {
    private FilterWithoutMutationJavaDemo() { }

    static final class Order {
        final String id;
        final boolean paid;
        final long amountMinor;
        final String currency;

        Order(
                String id,
                boolean paid,
                long amountMinor,
                String currency) {
            if (id == null || id.trim().isEmpty() ||
                amountMinor < 0L ||
                currency == null ||
                currency.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Invalid Order snapshot"
                );
            }
            this.id = id;
            this.paid = paid;
            this.amountMinor = amountMinor;
            this.currency = currency;
        }
    }

    static final class Policy {
        final long minimumMinor;
        final String currency;

        Policy(long minimumMinor, String currency) {
            if (minimumMinor < 0L ||
                currency == null ||
                currency.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Invalid Policy"
                );
            }
            this.minimumMinor = minimumMinor;
            this.currency = currency;
        }
    }

    static Predicate<Order> eligible(Policy policy) {
        Objects.requireNonNull(policy, "policy");
        return order ->
            order.paid &&
            order.amountMinor >= policy.minimumMinor &&
            policy.currency.equals(order.currency);
    }

    static <T> List<T> select(
            List<T> source,
            Predicate<? super T> predicate) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(predicate, "predicate");
        return source.stream()
            .filter(predicate)
            .collect(Collectors.toCollection(ArrayList::new));
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static String ids(List<Order> orders) {
        return orders.stream()
            .map(order -> order.id)
            .collect(Collectors.joining(","));
    }

    public static void main(String[] args) {
        List<Order> source = Collections.unmodifiableList(
            Arrays.asList(
                new Order("A", true, 700L, "VND"),
                new Order("B", false, 900L, "VND"),
                new Order("C", true, 300L, "VND"),
                new Order("D", true, 1200L, "VND")
            )
        );
        List<Order> before = new ArrayList<Order>(source);
        Policy policy = new Policy(500L, "VND");

        Predicate<Order> accepted = eligible(policy);
        List<Order> result = select(source, accepted);

        // 1. Correct selection, source List unmodified.
        require("A,D".equals(ids(result)), "Wrong filter");
        require("A,B,C,D".equals(ids(source)), "Source mutated");
        require(source.size() == 4, "Wrong source size");
        require(result != source, "Did not create result List");

        // 2. Does not clone element objects.
        require(result.get(0) == source.get(0),
                "Changed element identity");

        // 3. Mutating result List does not change source List.
        result.add(new Order("X", true, 500L, "VND"));
        require(result.size() == 3, "Result cannot grow");
        require(source.size() == 4, "Source changed size");
        for (int i = 0; i < source.size(); i++) {
            require(before.get(i) == source.get(i),
                    "Source element position changed");
        }

        // 4. Empty/all and duplicates.
        require(select(source, order -> false).isEmpty(),
                "Filter false not empty");
        require(select(source, order -> true).size() == 4,
                "Filter true missing items");
        List<Order> repeated = Arrays.asList(
            source.get(0), source.get(0), source.get(1)
        );
        require(select(repeated, accepted).size() == 2,
                "Filter removed duplicates");

        // 5. Combining predicates preserves result.
        Predicate<Order> paid = order -> order.paid;
        Predicate<Order> enough =
            order -> order.amountMinor >= 500L;

        List<Order> separate = source.stream()
            .filter(paid)
            .filter(enough)
            .collect(Collectors.toList());
        List<Order> combined = source.stream()
            .filter(paid.and(enough))
            .collect(Collectors.toList());

        require(ids(separate).equals(ids(combined)),
                "Composed predicates not equivalent");

        // 6. Not found: Optional.empty().
        Optional<Order> missing = source.stream()
            .filter(order -> "Z".equals(order.id))
            .findFirst();
        require(!missing.isPresent(), "Wrong findFirst");

        // 7. Lazy + short-circuit via findFirst.
        final int[] visits = {0};
        Optional<Order> firstPaid = source.stream()
            .filter(order -> {
                visits[0]++;
                return order.paid;
            })
            .findFirst();
        require(firstPaid.isPresent() &&
                "A".equals(firstPaid.get().id),
                "Wrong first element");
        require(visits[0] == 1, "Did not short-circuit");

        System.out.println(
            "PASS: Java 8 filter without source mutation"
        );
        System.out.println(ids(source)); // A,B,C,D
        System.out.println(ids(select(source, accepted))); // A,D
    }
}
~~~

### 12.1. Java Uses `Predicate<? super T>` for Flexible Conditions

**Predicate<? super T>** is the right signature because `select` will **feed a `T` value into the predicate**. If `T` is `Dog`, a predicate accepting `Animal` (supertype of `Dog`) can still test it; this applies the **Consumer Super (PECS)** rule to HOFs.

### 12.2. Why Specify the Result List as `ArrayList`?

The `select` method uses **`Collectors.toCollection(ArrayList::new)`**: readers know the concrete collection is an `ArrayList` supporting additions/removals. If an API wants a structurally unmodifiable result, wrap a **copy** with `Collections.unmodifiableList`. Do not use **`Stream.toList()`** in Java 8 demos because it was introduced in Java 16.

### 12.3. Safe Element Sharing in the Demo

Both `Order` and `Policy` are classes with `final` fields holding primitives/strings and validating inputs in their constructors. `filter` keeps the **same `Order` references**, yet the demo provides no path to mutate `Order` fields. That suits read-only data selection.

### 12.4. Short-Circuiting Should Only Be Tested Where Appropriate

The `visits` snippet is placed in a **dedicated test** to demonstrate that `findFirst` can stop as soon as `A` is found. In real business code, predicates passed to `Stream` must be **stateless/non-interfering**; never use mutable counters to drive logic.

### 12.5. Do Not Force Streams at All Costs

A `for` loop building a new `ArrayList` can perform the exact same filter while keeping the source intact. The goal is **not mutating input and having a clear decision contract**, not forcing chained `Stream` syntax on every problem.

## 13. Testing `filter`: From Results to Invariants

### 13.1. Do Not Only Test "Is the Element Count Right?"

If a filtered result has two elements, yet their order, values, or selected items are wrong, a length-only test will miss the bug. A solid test suite checks:

- **Values and order of kept elements**.
- **Source before/after** unchanged within the contract scope.
- **Result collection identity** independent of source when the API promises a new collection.
- **Duplicate elements** preserved if they satisfy the condition.
- **Empty source**, no elements matching, all elements matching.
- **Boundary conditions** around thresholds, e.g., `amount = 499, 500, 501`.
- **Null/missing/invalid inputs** per defined policy.
- **Throwing/failing predicates** handled according to contract.

### 13.2. Testing Three Regions Around a Threshold

~~~typescript
const amounts = [499, 500, 501];
const selected = amounts.filter(n => n >= 500);

if (selected.join(",") !== "500,501") {
  throw new Error("Incorrect threshold filter");
}
~~~

This is an essential boundary case: changing **`>=`** to **`>`** can mistakenly drop an element sitting right on the threshold.

### 13.3. Testing Source Content Immutability

~~~typescript
const input = [3, 1, 4, 1, 5];
const snapshot = input.slice();
const filtered = input.filter(n => n > 2);

if (JSON.stringify(input) !== JSON.stringify(snapshot)) {
  throw new Error("Source was mutated");
}
if (filtered.join(",") !== "3,4,5") {
  throw new Error("Incorrect result");
}
~~~

For simple integer arrays, a snapshot test suffices to detect structural/value changes. **`JSON.stringify` is not a general deep-equality mechanism**, as it has limitations with `undefined`, `NaN`, circular references, function properties, and special types.

### 13.4. Testing Source Unchanged Even When Result Is Mutated

~~~typescript
const original = [1, 2, 3];
const result = original.filter(n => n > 1);
result.push(100);

if (original.join(",") !== "1,2,3") {
  throw new Error("Source depends on result array");
}
~~~

This test verifies **two distinct array containers**, saying nothing about object element references. Aliasing is tested next.

### 13.5. Testing Shallow-Copy Semantics

~~~typescript
const item = { id: "A" };
const source = [item];
const result = source.filter(() => true);

if (result === source || result[0] !== source[0]) {
  throw new Error("Misunderstood identity");
}
~~~

An API that does not promise object cloning retains the same reference for selected elements. If deep copying is truly required, tests must reflect an **explicit copy contract** rather than expecting `filter` to do it automatically.

### 13.6. Testing Mathematical Properties for Pure Predicates

~~~typescript
const values = [1, 2, 3, 4, 5, 6];
const positive = (n: number) => n > 0;
const even = (n: number) => n % 2 === 0;

const twice = values
  .filter(positive)
  .filter(positive);
const once = values.filter(positive);

if (twice.join(",") !== once.join(",")) {
  throw new Error("Idempotence failed");
}

const andCombined = values.filter(
  n => positive(n) && even(n)
);
const twoFilters = values.filter(positive).filter(even);

if (andCombined.join(",") !== twoFilters.join(",")) {
  throw new Error("Condition composition failed");
}
~~~

Both properties hold under the assumptions that predicates are **pure, stable, total**, and the source is unmutated. If `p` uses randomness or reads the clock, tests can fail even when the `filter` implementation is bug-free.

### 13.7. Testing Callback Errors Do Not Become `false`

~~~typescript
const source = [1, 2, 3];

let caughtExpectedError = false;
try {
  source.filter(n => {
    if (n === 2) throw new Error("Bad data");
    return true;
  });
} catch (error) {
  caughtExpectedError = error instanceof Error &&
    error.message === "Bad data";
}
if (!caughtExpectedError) {
  throw new Error("Filter did not propagate error as expected");
}
~~~

**Array.filter does not silently convert exceptions into `false`**; callback errors propagate to the caller. Tests distinguish the expected error message from self-thrown assertion errors to avoid catching the wrong error and falsely reporting success.

### 13.8. Testing Errors with Java Streams

~~~java
List<Integer> source = java.util.Arrays.asList(1, 2, 3);

try {
    source.stream()
        .filter(n -> {
            if (n == 2) {
                throw new IllegalArgumentException("Bad data");
            }
            return true;
        })
        .collect(java.util.stream.Collectors.toList());
    throw new AssertionError("Expected an error");
} catch (IllegalArgumentException expected) {
    // Expected error. Source is not modified in this example.
}
~~~

Similarly, Java `Stream.filter` does not treat an exception as an "unselected" element. If data errors are expected cases, design a **decoder/`Result`/validation** stage beforehand or an explicit error-handling step.

### 13.9. Property-Based Testing

Generate many small arrays and pure predicates to check:

1. **Result length is never greater than source length**.
2. **Every result element exists in the source in the same order**, including duplicates.
3. **Every result element satisfies the predicate**.
4. **Source elements failing the predicate are absent from the result**.
5. **`source` retains its structural content**.
6. **Filtering by `true`/`false`** produces the base results.
7. **Content idempotence**.
8. **Two chained filters equal an AND predicate**.
9. **Filtering concatenated arrays** equals concatenating two separate filters when order is preserved.
10. **Callback invocation counts** per a concrete implementation's contract if observable, without relying on them for side-effecting business logic.

Property tests complement, rather than replace, defining **data semantics, trusted sources, and authorization**.

### 13.10. Mutation Testing with Appropriate Tooling

A good verification technique is intentionally changing `>=` to `>`, `&&` to `||`, or swapping `removeIf` for `filter` in a test harness. If the test suite fails to catch it, add boundary tests and before/after source checks. Do not practice "mutation testing" by directly editing live production code.

## 14. Design Mistakes to Avoid

### 14.1. Using `removeIf` and Claiming "Filter Does Not Mutate Source"

~~~java
source.removeIf(item -> !condition.test(item));
~~~

This is intentional mutation. If input must remain untouched, create a **new `List`** or separate result collection.

### 14.2. Using `splice` in a Loop and Skipping Elements

Removing element at index `i` shifts later elements down to `i`. Incrementing `i` immediately in the `for` loop skips an element. Using `Array.filter` or a loop constructing a new result is clearer and leaves the source alone.

### 14.3. Mutating Objects Inside a Predicate

~~~typescript
const result = orders.filter(order => {
  // Do not mutate order.amountMinor or order.paid here.
  return order.paid;
});
~~~

The source array may keep its length while internal objects have changed. Enforce purity at the callback level, not just via the API name.

### 14.4. Assuming `filter` Deep-Copies Objects

The new result container typically keeps **references to old objects**. If downstream code must mutate objects while the source stays immutable, use **`map` to create new DTOs**, schema-based copying, or immutable objects.

### 14.5. Putting I/O Inside Predicates

~~~java
// Do not do this:
// source.stream().filter(order -> gateway.isPaid(order.id))
~~~

This can cause **N+1 network/database calls**, timeouts, and inconsistent results. When needed, batch-load facts in the shell, validate them, and filter snapshots in the core.

### 14.6. Using Predicates Referencing External Mutable Variables

~~~typescript
let limit = 500;
const eligible = (o: Order) => o.amountMinor >= limit;
limit = 1000;
~~~

If `limit` changes between two filter passes, the same input yields different results. Lock policy values in closures or pass explicit policy snapshots so computation stays consistent within a request.

### 14.7. Logging/Auditing in Callbacks and Relying on Call Counts

Java Streams use lazy evaluation and some terminal operations short-circuit. In both JavaScript and Java, refactoring pipelines/short-circuiting changes callback counts. Mandatory auditing belongs in a **separate orchestration layer**, not inside `filter` predicates.

### 14.8. Thinking Java `Stream.filter` Runs Immediately

~~~java
Stream<Integer> selected =
    source.stream().filter(n -> n > 0);
~~~

Building the pipeline alone does not create a result `List` or guarantee every element was checked. A terminal operation like `collect`, `count`, or `findFirst` is required to trigger the pipeline; each terminal may consume differently.

### 14.9. Trying to Reuse a Stream Twice

After a terminal operation, a `Stream` cannot be arbitrarily reused. To compute two results from the same `List`, create **two `Stream`s** or use `partition` when both groups are needed.

### 14.10. Assuming `Collectors.toList` Is Always Mutable

Java 8 **`Collectors.toList`** guarantees neither the `List` class nor mutability. When a mutable `ArrayList` is needed, use **`Collectors.toCollection(ArrayList::new)`**; when structural immutability is needed, construct a collection with an environment-appropriate unmodifiable/immutable contract.

### 14.11. Using `Stream.toList` in a Java 8 Project

**Stream.toList()** appeared in Java 16. Code targeting Java 8 must use collectors available in the target version; do not blindly apply newer API docs to older JDKs.

### 14.12. Equating an Empty Filter Result with an Error

An empty `[]` result can be valid: no orders qualified. However, if the source failed to load due to a service error, **do not mask the failure as an empty collection** and report "no orders found."

### 14.13. Failing to Handle `null`

~~~java
List<String> names = java.util.Arrays.asList(
    "Lan", null, "Binh"
);

List<String> safe = names.stream()
    .filter(java.util.Objects::nonNull)
    .filter(s -> s.length() >= 4)
    .collect(java.util.stream.Collectors.toList());
~~~

Place **`Objects::nonNull`** before dereferencing operations. If `null` is invalid domain data, validate or wrap into `Result` at boundaries rather than silently discarding it.

### 14.14. Filtering by Client-Supplied Booleans

A client sending `paid=true` does not prove a transaction succeeded. Pure filters are only trustworthy over **verified facts**. Never let collection filtering replace authorization checks and data integrity verification.

### 14.15. Filtering by Dynamic Clock Time

~~~typescript
// Not ideal if each Date.now() call returns a different value:
// const active = entries.filter(e => e.expiresAt > Date.now());
~~~

To evaluate an entire batch against one consistent instant, capture **`const now = clock()`** in the shell and pass `now` into a predicate:

~~~typescript
const now = 1_700_000_000_000; // Example captured timestamp.
const active = entries.filter(e => e.expiresAt > now);
~~~

Here `entries` is a hypothetical list with an `expiresAt` field illustrating the design rather than a standalone snippet. **A predicate depending only on captured `now`** is easier to reason about than reading the clock per element.

### 14.16. Combining `filter` and `map` in the Wrong Order

If you map to string IDs first, you can no longer filter by `paid`/`amountMinor` when only IDs remain. Place the `filter` step while predicate data is still available, or design an explicit intermediate type.

### 14.17. Using `filter` to Find Exactly One Element

If only the first match is needed, `find`/`findFirst` expresses intent directly and can short-circuit. Filtering everything and taking `result[0]` often allocates an unnecessary collection.

### 14.18. Using `filter` to Count or Check Existence

If only a Boolean "exists?" is needed, use `some`/`anyMatch`. If only a count is needed, count directly or use `Stream.count`. Avoid building large result arrays when they are not required.

### 14.19. Assuming Parallel Streams Are Always Optimal

Parallel execution requires independence and non-interference. Small workloads, cheap callbacks, or high split/merge costs can run slower; benchmark and verify ordering, determinism, and thread safety before choosing it.

### 14.20. Not Defining Duplicate Item Semantics

`filter` keeps duplicate records if they satisfy the condition. If the business requires **uniqueness by ID**, define deduplication explicitly; using `Set` by object reference may not suffice.

### 14.21. Filtering Data at the Wrong Layer

Sending all sensitive rows from the DB to the client and filtering by permissions there is insecure. Queries and enforcement must restrict data by policy at an authorized layer, while client-side filtering serves only **display of already-authorized data**.

### 14.22. Secretly Mutating the Source in a Helper Named `filter`

A helper named `filterInPlace` that mutates and returns the same `List` has a different API contract from pure `filter`. Name and document **side effects explicitly** so code reviewers are not misled by the word "filter."

### 14.23. Assuming Every Collection Has Encounter Order

Lists and arrays are ordered, whereas `Set`, map entries, parallel streams, and unordered streams have different ordering guarantees. Do not assert a specific result order on unordered sources unless the source specification guarantees it.

### 14.24. Treating a Filtered Result as an Atomic Snapshot

`filter` creates a new collection, yet **does not lock the source**, does not ensure multi-service reads belong to one transaction, and does not make element objects immutable. When consistent snapshots are required, design proper transactions, versioning, and ownership.

## 15. Practice Exercises

Each exercise should answer at least three questions: **What is the filter condition? Which elements are in the result? Is the source modified?** For exercises with objects, add a question about **element identity/references**. Use TypeScript or Java 8 as directed; no external libraries needed.

### Exercise 1 — Defining `filter`

Explain the `filter` concept using predicate notation **T → boolean**. Compare it with `map`. Why is `filter` considered a higher-order function when accepting a callback?

### Exercise 2 — Computing Result and Source

Given source **[-3, 4, 0, 7, -2, 8]**, filter with condition **n > 0**. What is the result? Using standard non-mutating `filter`, what is the source after the call?

### Exercise 3 — Empty Array

With `source = []` and a predicate that always returns `true`, what does `Array.filter` return? Does it throw? Is the result the same array object as the original?

### Exercise 4 — No Matching Elements

Given **[1, 3, 5]**, filter even numbers. Describe the result, return type, and difference from `Array.find` with the same predicate.

### Exercise 5 — Keeping All Elements

Given **[2, 4, 6]**, filter with a predicate that is always true. Why is the result content equal to the source while **result === source** in JavaScript is `false`?

### Exercise 6 — Filtering Duplicates

Given **[2, 2, 3, 2]**, filter even numbers. Does the result keep all three `2`s? If unique numbers are required, what extra step is needed?

### Exercise 7 — Building Result with a `for` Loop

Write a TypeScript function taking `ReadonlyArray<number>` that returns a new array of positive numbers using a `for` loop and `push` into `result`. Does it mutate the source? Is local mutation necessarily an observable side effect?

### Exercise 8 — Distinguishing `removeIf`

In Java, **`source.removeIf(n -> n <= 0)`** and **`source.stream().filter(n -> n > 0).collect(...)`** can produce the same visible element sequence, yet how do they differ with respect to `source` and shared references?

### Exercise 9 — Filter Ordering

With source **[5, 2, 5, 3]**, filter odd numbers. What is the result order in `Array.filter` and Java ordered sequential `Stream.filter`?

### Exercise 10 — Shallow Copy

~~~typescript
const x = { id: "A", quantity: 2 };
const source = [x];
const result = source.filter(item => item.quantity > 0);
~~~

What are the values of **result === source** and **result[0] === source[0]**? If you execute `result[0].quantity = 99`, what does `source[0].quantity` become?

### Exercise 11 — Is `Readonly` Enough?

Why does **ReadonlyArray<Readonly<Product>>** not guarantee deep immutability at runtime? State two approaches when source data must genuinely stay immutable during processing.

### Exercise 12 — Generic HOF

Write a TypeScript signature for a function **select<T>** taking **ReadonlyArray<T>** and predicate **(value: T) => boolean**, returning **T[]**. Can it be reused for both `number` and `Order`?

### Exercise 13 — Java `Predicate<? super T>`

In Java 8, why can a generic filter method accept **Predicate<? super T>** instead of `Predicate<T>`? If `T` is `Dog`, is `Predicate<Animal>` valid?

### Exercise 14 — Lazy Java Stream Evaluation

Given:

~~~java
Stream<Integer> stream = numbers.stream()
    .filter(n -> {
        System.out.println(n);
        return n > 0;
    });
~~~

Has creating the stream printed the values yet? When does the filter code actually run?

### Exercise 15 — Do Not Reuse a Stream

Why can't **`stream.count()`** be called twice on the same Java `Stream` after consumption? To obtain two different results from the same `List`, what should you do?

### Exercise 16 — Java Collectors and API Version

In Java 8, what should be used to produce a **mutable `ArrayList` result** with a guaranteed collection type? Is **Stream.toList()** available in Java 8? Does `Collectors.toList` promise mutability?

### Exercise 17 — Composing Two Predicates

Given **p(n) = n > 0** and **q(n) = n % 2 == 0**. Filter `[1, -2, 3, 4, 6]` by `p` then `q`, versus filtering by `p AND q`. Are the results equivalent? Under what conditions does this law hold?

### Exercise 18 — Idempotence

State the law for filtering twice with the same `p`. Why might this law fail when `p` depends on time or mutates a counter?

### Exercise 19 — `filter` and `find`

With `[1, 3, 4, 6]`, compare **`filter(even)`** and **`find(even)`**. If only the first match is needed, which should you choose and why?

### Exercise 20 — `filter` and `anyMatch`

The application only needs to know whether any order meets the threshold. Propose TypeScript and Java APIs returning a boolean without building the entire matching list.

### Exercise 21 — Async Predicates

Why does **`[1, 2, 3].filter(async n => n > 1)`** not return `[2, 3]`? Outline a way to filter with an asynchronous predicate with error and concurrency control, noting the limits of `Promise.all`.

### Exercise 22 — Boundary Conditions

Select orders with **amountMinor >= 500**. List at least five test cases covering the threshold, negative numbers, `null` or mistyped JSON data, and source preservation.

### Exercise 23 — Partitioning Data

Given a list of integers, both even and odd groups are needed. What are the trade-offs of filtering twice? Write a single-pass `partition` function that does not mutate the source.

### Exercise 24 — Time-Based Filtering

Why can putting `Date.now()` directly inside a predicate yield inconsistent results within the same batch? How do you capture the timestamp and keep a pure core?

### Exercise 25 — Property-Based Tests

List at least six testable properties for `filter` when the predicate is pure and the source is stable. Point out the distinction between **content equality** and **collection identity**.

### Exercise 26 — Mini Business Pipeline Design

A service receives a list of orders from JSON and must select **paid** orders with **valid amount >= 500** and **currency matching a policy snapshot**, then return a list of IDs:

- Do not mutate the source collection or source elements.
- Fetch policy once per request, never querying inside the predicate.
- Mistyped inputs or missing fields must not be silently filtered as valid data.
- When no orders match, return an empty list; when data loading fails, return an explicit error.
- Implementable in both TypeScript `Array.filter` and Java 8 `Stream.filter`.

Propose the shell/core architecture, function signatures, pipeline steps, and at least eight tests including **aliasing/immutability** cases.

## 16. Suggested Answers and Reasoning

### Exercise 1 — `filter` and `map`

A predicate has type **T → boolean**. `filter` uses a predicate to **select `T` elements from a source**; `map` uses **T → R** to produce an `R` value from each `T`. `filter` is an HOF because it **accepts a predicate function as an argument**. In both cases, callbacks can be pure or side-effecting; API names do not prove purity.

### Exercise 2 — Result and Source

With `n > 0` on **[-3, 4, 0, 7, -2, 8]**, the result is **[4, 7, 8]**. The source after `Array.filter` or Java `Stream.filter` with a terminal `collect` (and non-mutating callbacks) remains **[-3, 4, 0, 7, -2, 8]**.

### Exercise 3 — Empty Array

~~~typescript
const source: number[] = [];
const result = source.filter(() => true);
console.log(result);           // []
console.log(result === source); // false
~~~

No error; the callback is never invoked because there are no elements. The result is a **new empty array**, not the source array.

### Exercise 4 — No Matching Elements

~~~typescript
const source = [1, 3, 5];
console.log(source.filter(n => n % 2 === 0)); // []
console.log(source.find(n => n % 2 === 0));   // undefined
~~~

`Array.filter` returns a **potentially empty number array**, while `find` returns **`number | undefined`** in idiomatic TypeScript typing.

### Exercise 5 — Keeping All Elements

Every element is selected, so `result` matches `source` in order and length. However, **`Array.filter` returns a new array object**, making **`result === source` false**. This distinguishes **content equality** from **object identity**.

### Exercise 6 — Preserving Duplicates

Filtering even numbers on **[2, 2, 3, 2]** yields **[2, 2, 2]**. It does not deduplicate automatically. You can use **`new Set(...)`** for primitive numbers or a distinct-by-key step with an appropriate equality contract for domain objects.

### Exercise 7 — Non-Mutating Loop

~~~typescript
function filterPositive(
  source: ReadonlyArray<number>
): number[] {
  const result: number[] = [];
  for (const n of source) {
    if (n > 0) {
      result.push(n);
    }
  }
  return result;
}
~~~

The function only pushes into a **newly created `result`**, leaving `source` untouched. Local mutation of an unshared `result` is not necessarily an **externally observable side effect**; its behavior can be reasoned about as a pure transformation given stable inputs and no I/O.

### Exercise 8 — `removeIf` vs. `Stream.filter`

**`removeIf`** mutates the **source `List` itself**; any alias holding that `List` observes the post-removal structure. **`Stream.filter(...).collect(...)`** builds a new result collection and does not delete elements from `source`. Choose `removeIf` when ownership permits mutation, not when the requirement is "do not mutate the source."

### Exercise 9 — Ordering

On **[5, 2, 5, 3]**, filtering odd numbers yields **[5, 5, 3]**. `Array.filter` preserves the order of traversed elements; sequential Java `Stream` with encounter order from a `List` preserves corresponding order. The two `5`s are not merged into one.

### Exercise 10 — Shallow Copy

- **`result === source`** is `false`.
- **`result[0] === source[0]`** is `true`.
- After **`result[0].quantity = 99`**, **`source[0].quantity` also becomes `99`** because both collections point to object `x`.

`Array.filter` creates a new array but **does not clone element objects**. To stop mutation from propagating through aliases, use immutable objects or copy intentionally in another step.

### Exercise 11 — `Readonly` and Deep Immutability

**`ReadonlyArray`** and **`Readonly<Product>`** are static TypeScript type checks. They do not eliminate mutable aliases or protect nested fields at runtime. Two approaches:

1. Build **immutable domain objects** with clear ownership; use `Object.freeze` for primitive-only fields, or deep-freeze/deep-copy according to schema.
2. Create **isolated snapshots** via appropriate transformation/copying, avoiding sharing mutable objects between source and downstream.

In concurrent/distributed environments, **versioning/transactions** are also required beyond `readonly`.

### Exercise 12 — Generic `select`

~~~typescript
type Predicate<T> = (value: T) => boolean;

function select<T>(
  source: ReadonlyArray<T>,
  predicate: Predicate<T>
): T[] {
  return source.filter(predicate);
}
~~~

It works for `number`, `Order`, or any other type `T` because the algorithm needs no field-specific knowledge of `T`: **the caller supplies a suitable predicate**. `source` is not mutated by this implementation when the callback does not mutate it.

### Exercise 13 — Java `Predicate<? super T>`

**`Predicate<? super T>`** accepts a predicate taking **`T` or a supertype of `T`**. If `T = Dog`, **`Predicate<Animal>`** works because a function testing any `Animal` can test any `Dog`. This is the **Consumer Super** rule applied to callbacks consuming elements passed by `filter`.

### Exercise 14 — Lazy `Stream.filter`

Calling **`numbers.stream().filter(...)`** alone prints nothing from the lambda because `filter` is a **lazy intermediate operation**. When a terminal operation such as **`collect`, `count`, or `findFirst`** consumes the pipeline, callbacks evaluate per the terminal's strategy. Do not assume every terminal invokes the predicate on **every element**, due to short-circuiting and valid optimizations.

### Exercise 15 — Stream Consumption Lifecycle

A Java `Stream` can typically be **traversed/consumed only once**. After calling `stream.count()`, you cannot call `stream.count()` again on the same instance. To obtain two different results from a stable `List`, create two separate Streams:

~~~java
long count = source.stream()
    .filter(n -> n > 0)
    .count();

List<Integer> selected = source.stream()
    .filter(n -> n > 0)
    .collect(java.util.stream.Collectors.toList());
~~~

These are two fresh `Stream`s, each used once. When scanning a huge source twice is expensive, collect once and check `size()`, or use an appropriate combined aggregation.

### Exercise 16 — Java Collectors and API Level

To guarantee a mutable `ArrayList` result in Java 8:

~~~java
List<Integer> result = source.stream()
    .filter(n -> n > 0)
    .collect(java.util.stream.Collectors.toCollection(
        java.util.ArrayList::new
    ));
~~~

**`Collectors.toList()`** promises neither mutability nor a specific class. **`Stream.toList()`** was added in Java 16 and is unavailable in Java 8. Read API contracts instead of relying on common implementation details.

### Exercise 17 — Two Filters vs. AND

With **[1, -2, 3, 4, 6]**:

~~~typescript
const values = [1, -2, 3, 4, 6];
const p = (n: number) => n > 0;
const q = (n: number) => n % 2 === 0;

console.log(values.filter(p).filter(q)); // [4, 6]
console.log(values.filter(n => p(n) && q(n))); // [4, 6]
~~~

Both produce equal contents if `p` and `q` are **pure, stable, and total on the inputs**, and the source does not change. With side-effecting callbacks, call-count/order traces can differ between the two approaches (especially if data or state mutates).

### Exercise 18 — Idempotence

\[
\operatorname{filter}(p,\operatorname{filter}(p,xs))
=\operatorname{filter}(p,xs)
\]

This content equality holds when `p` is **pure and deterministic**. If `p` depends on `Date.now`, randomness, or a counter, an element kept on the first pass might be rejected on the second. Thus the type **`(T) => boolean`** alone does not guarantee idempotence.

### Exercise 19 — `filter` and `find`

~~~typescript
const values = [1, 3, 4, 6];
const even = (n: number) => n % 2 === 0;

console.log(values.filter(even)); // [4, 6]
console.log(values.find(even));   // 4
~~~

If only the first matching element is needed, use **`find`/`findFirst`** to express the right output type and allow early termination without building an unnecessary full collection.

### Exercise 20 — Checking Existence

TypeScript:

~~~typescript
const hasEligible = orders.some(
  order => order.amountMinor >= 500
);
~~~

Java 8, assuming `Order` has `getAmountMinor()`:

~~~java
boolean hasEligible = orders.stream().anyMatch(
    order -> order.getAmountMinor() >= 500L
);
~~~

Both return a Boolean. This is an **outline using an application-provided `Order` type**, not a standalone snippet; for untrusted inputs, validate data and authorization first.

### Exercise 21 — Async Predicates

**`Array.filter`** checks the callback return value immediately without awaiting it. A **`Promise<boolean>`** is a truthy object, so even a Promise resolving to `false` is treated as "keep":

~~~typescript
async function asyncFilter<T>(
  source: ReadonlyArray<T>,
  predicate: (value: T) => Promise<boolean>
): Promise<T[]> {
  const decisions = await Promise.all(
    source.map(value => predicate(value))
  );
  return source.filter((_, index) => decisions[index]);
}
~~~

This preserves order and does not mutate `source`'s structure, yet **starts work for all items**, does not short-circuit, and does not cap concurrency. For I/O across tens of thousands of items, use a scheduler with **concurrency caps, timeouts/cancellation, and retries**; if one Promise rejects, `Promise.all` rejects without automatically canceling already-started work.

### Exercise 22 — Boundary Cases and Validation

At minimum, test:

1. `amountMinor = 499` → not selected.
2. `amountMinor = 500` → selected when condition is `>=`.
3. `amountMinor = 501` → selected.
4. Negative `amountMinor` → **rejected by decoder/constructor** if disallowed by domain.
5. `amountMinor` as string `"500"` → **not treated as a valid number** if schema requires a number.
6. `amountMinor = null`/`undefined` → data error or dedicated branch, not silently accepted.
7. Source array before/after `filter` has identical length and contents.
8. When no items match → `result = []` while `source` is unchanged.
9. Element object references are shared if the API does not promise deep cloning.

### Exercise 23 — Partition

Filtering twice can allocate **two arrays** and call predicates **twice for many elements**; on small data with pure predicates, it is simple and readable. A single-pass partition:

~~~typescript
function partition<T>(
  source: ReadonlyArray<T>,
  predicate: (item: T) => boolean
): { yes: T[]; no: T[] } {
  const yes: T[] = [];
  const no: T[] = [];

  for (const value of source) {
    if (predicate(value)) {
      yes.push(value);
    } else {
      no.push(value);
    }
  }
  return { yes, no };
}

const result = partition(
  [1, 2, 3, 4],
  n => n % 2 === 0
);
console.log(result.yes); // [2, 4]
console.log(result.no);  // [1, 3]
~~~

Both result arrays keep the **same object references** if `T` is an object. `source` is unmodified. The predicate must be stable so "yes/no" stays consistent with policy.

### Exercise 24 — Capturing a Timestamp

Calling `Date.now()` per element can return different timestamps, especially across a time boundary during processing. Capture it once:

~~~typescript
type Entry = Readonly<{ id: string; expiresAt: number }>;

function activeAt(now: number) {
  return (entry: Entry): boolean => entry.expiresAt > now;
}

const now = Date.now(); // Shell captures exactly once.
const entries: ReadonlyArray<Entry> = [
  { id: "A", expiresAt: now + 1000 },
  { id: "B", expiresAt: now - 1000 }
];

const active = entries.filter(activeAt(now));
console.log(active.map(e => e.id)); // ["A"]
~~~

**`Date.now()` in the shell** is an effect, while **`activeAt(now)`** is a predicate that stays pure for stable inputs. Systems with strict deadline requirements still need explicit timezone, clock source, and snapshot scope rules.

### Exercise 25 — Property-Based Tests

With pure/total predicates, stable sources, and ordered collections:

1. **`0 <= result.length <= source.length`**.
2. Every element in `result` satisfies the predicate.
3. `result` is a subsequence of `source`, preserving encounter order.
4. Matching duplicates are not automatically removed.
5. `source` retains its committed structure/content.
6. `filter(alwaysTrue, source)` equals `source` in **content**.
7. `filter(alwaysFalse, source)` is `[]`.
8. Filtering twice with `p` equals filtering once with `p` **in content**.
9. `filter(p).filter(q)` equals `filter(p AND q)` under valid assumptions.
10. Filtering concatenated arrays equals concatenating individually filtered arrays.

Even when every element is kept, **`result !== source`** may still hold for collection identity. Do not assert identical collection identity as a `filter` law.

### Exercise 26 — Mini Business Pipeline Design

A design separating **Application Shell** and **Pure Core**:

~~~text
Shell
  authenticate / authorize request
  load raw orders and policy version from trusted source
  decode + validate data against schema/domain
  build immutable snapshots
      |
      v
Core
  select by paid AND amount >= minimum AND currency matches
  map Order -> Order ID
  return new list of IDs
      |
      v
Shell
  send result or distinct error, audit per policy
~~~

TypeScript example for the core:

~~~typescript
type Order = Readonly<{
  id: string;
  paid: boolean;
  amountMinor: number;
  currency: string;
}>;

type Policy = Readonly<{
  minimumMinor: number;
  currency: string;
}>;

function selectOrderIds(
  source: ReadonlyArray<Order>,
  policy: Policy
): string[] {
  const minimum = policy.minimumMinor;
  const currency = policy.currency;

  return source
    .filter(order =>
      order.paid &&
      order.amountMinor >= minimum &&
      order.currency === currency
    )
    .map(order => order.id);
}
~~~

Java 8 example assuming immutable `Order` and `Policy` with corresponding getters:

~~~java
static List<String> selectOrderIds(
        List<Order> source, Policy policy) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(policy, "policy");

    return source.stream()
        .filter(order -> order.isPaid())
        .filter(order ->
            order.getAmountMinor() >= policy.getMinimumMinor()
        )
        .filter(order ->
            policy.getCurrency().equals(order.getCurrency())
        )
        .map(order -> order.getId())
        .collect(Collectors.toList());
}
~~~

This is a **signature/implementation sketch**, not a standalone program; imports and domain types are needed. The shell is responsible for returning errors when loading JSON/policy/authorization fails. The core must not turn those errors into "an empty list of matching orders."

At least eight key tests:

1. Paid + sufficient amount + matching currency → ID selected.
2. Unpaid → not selected even with high amount.
3. Paid but `amount = 499` → not selected.
4. Paid, `amount = 500`, matching currency → selected.
5. Paid, sufficient amount, wrong currency → not selected.
6. Empty source → empty ID list, no error.
7. Source unmodified, selected ID order matches source order.
8. JSON missing fields/wrong types → decoder rejects; **not silently filtered**.
9. Source item identity/immutability verified against contract.
10. Policy load failure → distinct error, not treated as an empty policy.
11. Policy version and threshold locked for the entire batch.
12. Duplicates, if present, kept or removed via an explicitly defined step.

**Core takeaway:** `filter` leaves the source untouched when callbacks do not interfere, yet it **does not replace immutable data, source validation, authorization, or transaction consistency**.

## 17. Summary: Filtering Is Selecting, Not Deleting from the Source

### 17.1. Mind Map

~~~mermaid
flowchart TD
    A["Source T[] / List T"] --> B["Filter with Predicate T → boolean"]
    B --> C["Result: elements passing condition"]
    A --> D["Source structure unchanged"]
    C --> E["Relative order & duplicates preserved"]
    C --> F["Element references may be shared"]
    B --> G["Predicate should be pure & stable"]
    G --> H["Easy to test, reason about, and compose"]
    F --> I["Requires immutability/ownership for objects"]
    H --> J["Pipeline filter → map → reduce"]
~~~

### 17.2. Quick Reference Table

| Question | Java 8+ | TypeScript/JavaScript |
| --- | --- | --- |
| Filter without mutating source `List`/array? | `stream().filter(p).collect(...)` | `source.filter(p)` |
| Filter then transform elements? | `filter(...).map(...)` | `filter(...).map(...)` |
| Does any element match? | `anyMatch(p)` | `some(p)` |
| First matching element? | `filter(p).findFirst()` | `find(p)` |
| Do all elements match? | `allMatch(p)` | `every(p)` |
| Count matching elements? | `filter(p).count()` | `filter(p).length` or count directly |
| Mutate source directly? | `removeIf(...)` — not `filter` | `splice(...)`, mutate — not `filter` |
| When does filtering run? | `Stream.filter` is lazy; terminal pulls data | `Array.filter` is eager, synchronous |
| When no items match? | `collect` returns empty `List` | `filter` returns `[]` |
| Are object elements deep-cloned? | Not automatically | Not automatically |
| Is the result list guaranteed immutable? | Depends on collector/wrapper | Result array mutable unless protected further |

### 17.3. Code Review Checklist

1. **Requirement:** Are all matching elements needed, or only a single match or Boolean answer?
2. **Source:** Does anything else hold a reference to `source`? Is mutation permitted by the API?
3. **Predicate:** Does it strictly return true/false for a domain rule? Does it read the clock, hit the network, or mutate state?
4. **Input:** Are there `null`/`undefined`/mistyped fields or unvalidated JSON?
5. **Output:** Do order, duplicates, and empty behavior match expectations?
6. **Identity:** Are selected items still the same objects? Does downstream code mutate them?
7. **Immutability:** Are `readonly` types, unmodifiable `List`s, and deeply immutable data clearly distinguished?
8. **Java Stream:** Which terminal triggers the pipeline? Is the `Stream` reused after the terminal?
9. **Short-circuiting:** Should `findFirst`/`anyMatch` be used instead of collecting everything?
10. **Performance:** Are there unnecessary intermediate arrays, DB calls inside callbacks, or excessive data loads?
11. **Concurrency:** Could the source be mutated during traversal or parallel execution?
12. **Security:** Does client-side filtering accidentally expose unauthorized data?
13. **Measurement:** Are there representative benchmarks/monitoring before optimizing?
14. **Testing:** Are boundary inputs, source immutability, shallow references, errors, and empty cases tested?

### 17.4. Six Core Principles

**One:** `filter` returns a collection of selected elements; it **does not modify the source collection** under standard contracts when callbacks do not interfere.

**Two:** `filter` is a **higher-order function** because it accepts a predicate, and predicates should be pure so filtering remains easy to reason about and compose.

**Three:** A `filter` operation may **leave source structure intact** while still sharing references to mutable elements. Deep immutability requires dedicated design.

**Four:** In **Java 8**, `Stream.filter` is a lazy intermediate step and terminals like `collect` trigger evaluation; in **JavaScript**, `Array.filter` runs synchronously and creates the result array immediately.

**Five:** Pick the API matching the **exact question**: need all matches → `filter`; need one → `find`; need existence → `some`/`anyMatch`; need count → `count`. Avoid building unneeded collections.

**Six:** Type checking, filtering, and immutability do not replace **runtime validation, policy snapshots, transaction consistency, or authorization enforcement**.

### 17.5. Conclusion

**Filtering (`filter`) by predicate without mutating the source** is a foundational transformation in **FUNCTIONAL_PROGRAMMING**: retaining elements that satisfy a predicate in an independent result collection, preserving source data for reuse and testing. Because the predicate is passed as a function value, the same traversal logic applies across policies without duplicating loops.

The value of `filter` lies not in shorter syntax than `for`, but in a **clear contract**: which elements are kept, in what order, who owns the source and result, and whether callbacks have side effects. Understanding **shallow aliasing, lazy/eager evaluation, algebraic laws valid only for pure predicates, and runtime data boundaries** allows applying `filter` effectively in real-world software pipelines.
