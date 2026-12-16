# Semigroup: Associative Combining Operations

In functional programming, we frequently combine many small results into a larger result: joining text segments, merging error lists, summing order totals, combining reports, or aggregating data by segment. What these have in common is an operation that takes **two values of the same type** and produces **one value of that same type**. If the operation allows **changing parenthesization without changing the result**, we have an algebraic structure called a **Semigroup**.

This lesson belongs to the **Algebra and Laws** chapter of the **FUNCTIONAL_PROGRAMMING** module. Semigroup is a **language-model-level** tool: it helps express and reason about function laws, immutable data, folds, and composition. It also lays the groundwork for understanding Monoid, certain data-aggregation patterns, and more abstract structures. The topic does not require prior knowledge of Functor or Monad; in particular, **Monoid and Monad are two different concepts**.

## Learning Objectives

After this lesson, you will be able to:

1. State the exact definition of a Semigroup consisting of a **value set**, a **closed binary operation on the set**, and the **associativity law**.
2. Distinguish **associativity** from **commutativity** and an **identity element**.
3. Write a Semigroup interface and typical combining operations in TypeScript; analyze valid cases, invalid cases, and constraint conditions.
4. Fold a **non-empty list** using a Semigroup and combine results from multiple segments while preserving order.
5. Recognize limitations when implementing mathematical laws with floating-point numbers, mutable objects, or functions with side effects.
6. Design a clear combining operation, test counterexample cases, and choose an appropriate structure for a problem.

## 1. Definition of Semigroup

A **Semigroup** consists of:

- A set of values **S**.
- A binary operation **⊕** that takes two elements of S and returns an element also in S.
- The **associativity** law: for all a, b, c in S,

  **(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)**.

**Binary** means the operation takes two arguments; **closed** means the result never escapes the set S. For example, for two strings, string concatenation still yields a string. For two mathematical integers, addition yields an integer.

Type notation:

~~~text
combine: (S, S) -> S

Law:
combine(combine(a, b), c)
    ==
combine(a, combine(b, c))
~~~

This law speaks about the **value/meaning of the result**; it does not require the two branches to produce the exact same object in memory. In real programs, to use the law for safe code transformations, we must also check whether the function has side effects, exceptions, or any other observable differences.

### 1.1. Reading Associativity Through Parentheses

~~~text
List in exact order: A, B, C

          combine                      combine
          /     \                      /     \
      combine    C                    A     combine
      /     \                                /     \
     A       B                              B       C

    (A ⊕ B) ⊕ C                         A ⊕ (B ⊕ C)
~~~

A Semigroup guarantees that both groupings above yield the same result. **The left-to-right order of A, B, C is still preserved.** Changing grouping does not mean swapping A and B.

### 1.2. Simple Example: String Concatenation

~~~ts
const a = "Functional";
const b = " ";
const c = "programming";

const left = (a + b) + c;
const right = a + (b + c);

console.log(left);               // "Functional programming"
console.log(right);              // "Functional programming"
console.log(left === right);     // true
~~~

String concatenation is associative, yet **not commutative**:

~~~ts
console.log("AB" + "CD"); // "ABCD"
console.log("CD" + "AB"); // "CDAB"
~~~

Therefore, a system can split text into multiple segments, join each group, and then join them back **in the original order**; it must not mix segment order arbitrarily.

## 2. Three Easily Confused Properties

| Property | Law | What does it allow? |
| --- | --- | --- |
| **Closure** | a ⊕ b remains in S | Use the result as input for the next combine |
| **Associativity** | (a ⊕ b) ⊕ c = a ⊕ (b ⊕ c) | Regroup parentheses while preserving order |
| **Commutativity** | a ⊕ b = b ⊕ a | Swap the order of two values |
| **Identity** | e ⊕ a = a = a ⊕ e | Represent the result when there are no elements |

A Semigroup **must have closure and associativity**, but **need not be commutative or have an identity element**.

For string concatenation:

~~~text
("A" + "B") + "C" = "A" + ("B" + "C") = "ABC"  [associative]
"A" + "B" != "B" + "A"                        [not commutative]
"" + "A" = "A" = "A" + ""                     [has identity]
~~~

The fact that string concatenation happens to have the **empty string** as an identity means it also satisfies a stronger structure called a **Monoid**. An identity is not required simply to call it a Semigroup.

### Semigroup and Monoid

- **Semigroup:** a set S + a closed, associative combining operation.
- **Monoid:** a Semigroup **with an additional two-sided identity element** e.

Every Monoid is a Semigroup, but not every Semigroup has an identity. For instance, the set of **positive integers** under addition is a Semigroup: the sum remains positive and addition is associative. It has no identity element within that set itself, because 0 does not belong to the positive integers.

Comparison across several mathematical domains:

| Domain S | Combining operation | Semigroup? | Notes |
| --- | --- | --- | --- |
| Strings | String concatenation | Yes | Not commutative; empty string is identity |
| Lists | List concatenation | Yes | Preserves order; empty list is identity |
| Mathematical integers | Addition | Yes | Commutative; 0 is identity |
| Positive integers | Addition | Yes | No 0 in the domain |
| Finite numbers | Maximum value | Yes | Does not require assuming commutativity to define Semigroup |
| Mathematical integers | Subtraction | **No** | Subtraction is not associative |
| Non-zero integers | Addition | **No** | Not closed: 1 + (-1) = 0 |

For the **finite numbers** row, interpret the domain as finite real values in the mathematical sense. When coding with JavaScript's number type, the limitations analyzed in section 8 must also be taken into account.

## 3. Representing Semigroup in TypeScript

At the API level, a Semigroup can be represented by **a contract containing a combining function**:

~~~ts
interface Semigroup<A> {
  combine: (left: A, right: A) => A;
}

const stringSemigroup: Semigroup<string> = {
  combine: (left, right) => left + right,
};

console.log(stringSemigroup.combine("Hello ", "world")); // "Hello world"
~~~

The interface above expresses only **input/output types**. The TypeScript compiler **cannot prove** that combine satisfies the associativity law. The author of the Semigroup is responsible for verifying the law.

### 3.1. Typical Implementations

~~~ts
const bigintSum: Semigroup<bigint> = {
  combine: (a, b) => a + b,
};

const stringConcat: Semigroup<string> = {
  combine: (a, b) => a + b,
};

function arrayConcat<A>(): Semigroup<readonly A[]> {
  return {
    combine: (a, b) => [...a, ...b],
  };
}

const numbers = arrayConcat<number>();
console.log(numbers.combine([1, 2], [3])); // [1, 2, 3]
~~~

**bigint** addition is well suited to illustrating integer addition laws without number precision errors. With arrayConcat, the result is a new array; it does not mutate the two input arrays. Nested object elements may still share references, so maintaining full immutability requires managing them as well.

The combining operations in the example use values strictly within their domain. One should not infer that any `(A, A) → A` function is automatically a Semigroup: subtraction, division, or a function depending on global state can violate the law.

### 3.2. Business-Meaningful Combining Functions

Suppose a system has two log segments produced in order. Concatenating them is a sound combining operation:

~~~ts
type LogEntry = Readonly<{
  eventId: string;
  description: string;
}>;

const logSemigroup: Semigroup<readonly LogEntry[]> = {
  combine: (earlier, later) => [...earlier, ...later],
};

const first: readonly LogEntry[] = [
  { eventId: "e1", description: "Started" },
];
const second: readonly LogEntry[] = [
  { eventId: "e2", description: "Completed" },
];

const logs = logSemigroup.combine(first, second);
// [e1, e2], preserving event sequence in the passed-in order.
~~~

The associativity law allows merging multiple **adjacent log segments** under any parenthesization. It does not permit reordering logs, because array concatenation is not commutative.

## 4. Folding a Non-Empty List with a Semigroup

Folding is the operation of accumulating values step by step into a result. With a Monoid, we use the identity element as the initial value so we can fold an **empty list**. A Semigroup only guarantees combining **two values**, so general aggregation requires **at least one element**.

### 4.1. Non-Empty List Type

~~~ts
type NonEmptyArray<A> = readonly [A, ...A[]];

function fold1<A>(
  items: NonEmptyArray<A>,
  semigroup: Semigroup<A>,
): A {
  const [head, ...tail] = items;
  return tail.reduce(
    (acc, item) => semigroup.combine(acc, item),
    head,
  );
}

const words: NonEmptyArray<string> = [
  "Functional",
  " ",
  "programming",
];

const sentence = fold1(words, stringSemigroup);
console.log(sentence); // "Functional programming"
~~~

The **head** value serves as the initial accumulator, without inventing an identity element. Remaining elements are combined sequentially from left to right. The NonEmptyArray type expresses at the TypeScript level that the array has at least one element:

~~~ts
// fold1([], stringSemigroup); // TypeScript reports a type error.
fold1(["Single item"], stringSemigroup); // "Single item"
~~~

However, TypeScript types do not validate data parsed from JSON or unchecked JavaScript code. For dynamic inputs, check non-emptiness at runtime:

~~~ts
function isNonEmpty<A>(
  items: readonly A[],
): items is NonEmptyArray<A> {
  return items.length > 0;
}

const fromApi: readonly string[] = ["A", "B"];

if (isNonEmpty(fromApi)) {
  const combined = fold1(fromApi, stringSemigroup);
  console.log(combined); // "AB"
} else {
  // No Semigroup result to fold.
}
~~~

For empty inputs, there are three common design choices: return an **optional result type**, signal an error by contract, or promote the structure to a Monoid by providing a valid identity element. **Do not invent** an initial value if it has no meaning in the data domain.

### 4.2. Why Does Associativity Make Fold Useful?

For a list [a, b, c, d], a left fold is:

~~~text
(((a ⊕ b) ⊕ c) ⊕ d)
~~~

By associativity, we can compute in groups:

~~~text
(a ⊕ b) ⊕ (c ⊕ d)
~~~

This is the basis for computing aggregations by segment or across tree branches. Still, distinguish:

1. **Regrouping** elements in their original order is valid.
2. **Reordering** groups is valid only if the operation is also commutative (or the problem specifies order does not matter).
3. **Changing execution timing** might not preserve side effects; to use algebraic laws as program transformations, the combining function should be pure and inputs stable.

## 5. Aggregating Structured Data: Partial Statistics

Semigroups are not just for numbers or strings. Two reports with the same structure can be merged into a new report.

Suppose each batch of orders produces statistics:

~~~ts
type Stats = Readonly<{
  orderCount: bigint;
  totalCents: bigint;
}>;

const statsSemigroup: Semigroup<Stats> = {
  combine: (left, right) => ({
    orderCount: left.orderCount + right.orderCount,
    totalCents: left.totalCents + right.totalCents,
  }),
};

const morning: Stats = {
  orderCount: 2n,
  totalCents: 18_500n,
};
const afternoon: Stats = {
  orderCount: 3n,
  totalCents: 27_000n,
};
const evening: Stats = {
  orderCount: 1n,
  totalCents: 6_500n,
};

const report = statsSemigroup.combine(
  statsSemigroup.combine(morning, afternoon),
  evening,
);

console.log(report);
// { orderCount: 6n, totalCents: 52000n }
~~~

Because **both fields use integer addition**, the Stats merging rule is associative: whether morning and afternoon are merged first or afternoon and evening are merged first, the final metrics match in value.

Here totalCents uses the **smallest currency unit** and bigint to illustrate exact addition within the model's scope; real applications must clearly define currency, units, taxes, rounding rules, and which data may be merged.

### 5.1. From a Single Order to a Report

Suppose each order is converted into a Stats record:

~~~ts
type Order = Readonly<{
  id: string;
  amountCents: bigint;
}>;

const toStats = (order: Order): Stats => ({
  orderCount: 1n,
  totalCents: order.amountCents,
});

const orders: NonEmptyArray<Order> = [
  { id: "A", amountCents: 1_500n },
  { id: "B", amountCents: 2_200n },
  { id: "C", amountCents: 800n },
];

const orderStats: NonEmptyArray<Stats> = [
  toStats(orders[0]),
  ...orders.slice(1).map(toStats),
];

const totals = fold1(orderStats, statsSemigroup);
console.log(totals);
// { orderCount: 3n, totalCents: 4500n }
~~~

This is the **map then fold** pattern: each element is transformed into a value in the Semigroup domain, and those values are then combined. If the input list can be empty, the conversion should return an optional type or use a Monoid with an empty stats object rather than assuming a first element exists.

### 5.2. Why Not Average the Averages?

Consider two groups:

- Group A: scores [10, 10] have average 10.
- Group B: scores [0] have average 0.

Taking the average of the two averages: **(10 + 0) / 2 = 5**. Yet the average of all three scores is **20 / 3 ≈ 6.67**. The "average of two averages" formula loses information about the number of elements in each group.

The right design for partitioned data is to keep **(sum, count)** in the accumulator and divide only at the final step:

~~~ts
type AverageParts = Readonly<{
  sum: number;
  count: number;
}>;

const combineParts = (
  a: AverageParts,
  b: AverageParts,
): AverageParts => ({
  sum: a.sum + b.sum,
  count: a.count + b.count,
});

const merged = combineParts(
  { sum: 20, count: 2 },
  { sum: 0, count: 1 },
);
const average = merged.sum / merged.count; // 6.666...
~~~

The component-merging rule is associative **in exact arithmetic**; with JavaScript number, floating-point error can cause slight differences when regrouping. The main point is to retain **enough facts so merging does not lose information**.

## 6. Other Semigroups in Software Design

### 6.1. Set Union

For sets in the mathematical sense, **union** is associative and commutative:

~~~text
(A ∪ B) ∪ C = A ∪ (B ∪ C)
A ∪ B = B ∪ A
~~~

In TypeScript, we can create a new Set:

~~~ts
function setUnion<A>(): Semigroup<ReadonlySet<A>> {
  return {
    combine: (left, right) => new Set([...left, ...right]),
  };
}

const union = setUnion<string>();
const combined = union.combine(
  new Set(["read", "write"]),
  new Set(["write", "share"]),
);

console.log([...combined]); // ["read", "write", "share"]
~~~

The Semigroup here considers the **set of elements**, not Set iteration order. JavaScript Set preserves insertion order when iterating, so if the meaning of the result depends on **iteration order**, different groupings or swapped operands may produce different observed sequences. In that case, one must decide on the proper equivalence relation and which observations the API guarantees.

### 6.2. Composing Same-Type Transformation Functions

Functions of type **A → A** can be combined via composition:

~~~ts
type Endo<A> = (value: A) => A;

function compose<A>(f: Endo<A>, g: Endo<A>): Endo<A> {
  return value => f(g(value));
}

const surroundLeft: Endo<string> = x => "[" + x;
const surroundRight: Endo<string> = x => x + "]";
const upper: Endo<string> = x => x.toUpperCase();

const leftGrouped = compose(
  compose(surroundLeft, surroundRight),
  upper,
);
const rightGrouped = compose(
  surroundLeft,
  compose(surroundRight, upper),
);

console.log(leftGrouped("fp"));  // "[FP]"
console.log(rightGrouped("fp")); // "[FP]"
~~~

For pure functions with matching domain and codomain, composition is associative **by result when the function is applied**. Two functions created by different groupings may not share the same reference, so **do not** compare them with ===; compare behavior on inputs or prove from the definition of composition.

Composition is **not commutative** in general: surroundLeft(surroundRight(x)) and surroundRight(surroundLeft(x)) happen to match here as a special case, whereas for other functions such as appending text and slicing strings, swapping order typically yields different results. If functions have side effects, the order and timing of those effects must also be analyzed.

### 6.3. Merging Validation Errors

When collecting **all errors** instead of stopping at the first error, lists of error messages can be combined via concatenation:

~~~ts
type ValidationIssues = readonly string[];

const issueSemigroup: Semigroup<ValidationIssues> = {
  combine: (left, right) => [...left, ...right],
};

const nameIssues = ["Name cannot be empty"];
const quantityIssues = ["Quantity must be greater than 0"];

const allIssues = issueSemigroup.combine(
  nameIssues,
  quantityIssues,
);
// ["Name cannot be empty", "Quantity must be greater than 0"]
~~~

Concatenating error arrays is associative and **preserves error reporting order**, so validation results can be merged in groups. However, this combining operation **does not itself run the checks**: the orchestration layer must decide which checks to execute, and whether collecting all errors is acceptable or early termination is needed in certain cases.

## 7. Associativity Enables Segmented Processing

Imagine a system receiving paginated data. Instead of holding all data in memory and aggregating at once, the system can compute per-page results and keep combining them:

~~~mermaid
flowchart LR
    A["Segment 1"] --> D["Aggregate 1"]
    B["Segment 2"] --> E["Aggregate 2"]
    C["Segment 3"] --> F["Aggregate 3"]
    D --> G["Combine"]
    E --> G
    G --> H["Final Combine"]
    F --> H
    H --> I["Report"]
~~~

If each contiguous segment is folded by the same rule, Semigroup guarantees:

~~~text
combine(fold1(segment_1), fold1(segment_2))
    =
fold1(segment_1 followed by segment_2)
~~~

This requires two **non-empty** segments, a pure combining operation, and preserved element order. For an operation like string concatenation, always merge segment 1 **before** segment 2. Swapping segments is no longer guaranteed by Semigroup.

### 7.1. String Illustration

~~~ts
const chunk1: NonEmptyArray<string> = ["Functional", " "];
const chunk2: NonEmptyArray<string> = ["programming", " rocks"];

const result1 = fold1(chunk1, stringSemigroup);
const result2 = fold1(chunk2, stringSemigroup);

const joined = stringSemigroup.combine(result1, result2);
const direct = fold1(
  [...chunk1, ...chunk2] as NonEmptyArray<string>,
  stringSemigroup,
);

console.log(joined === direct); // true
// "Functional programming rocks"
~~~

This equivalence can be used when a system splits data into groups, aggregates each group, and then merges the results. Associativity is an **essential prerequisite**, yet when running in parallel one must still manage I/O, result ordering, resources, and errors; if the operation is not commutative, results cannot be merged in **arbitrary completion order**.

### 7.2. Reduction Tree Instead of Sequential Loop

For four results a, b, c, d:

~~~text
Sequential fold:  (((a ⊕ b) ⊕ c) ⊕ d)

Tree reduction:   (a ⊕ b) ⊕ (c ⊕ d)
~~~

For a **pure** associative operation, both groupings yield the same value. Tree reduction can pave the way for segmented or parallel computation, though actual performance depends on combine cost and coordination overhead. Associativity **does not** automatically make combining parallel or faster.

## 8. Important Pitfalls When Implementing Laws in JavaScript

### 8.1. `number` Addition Is Not Always Exactly Associative

Mathematically, real-number addition is associative. However, JavaScript's number type uses binary floating-point numbers, so the following can occur:

~~~ts
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0
~~~

The difference comes from rounding. Therefore, number addition cannot be treated as a Semigroup **exactly associative under === for all value triples**. When aggregating numbers with precision requirements, consider bounded domains, bigint for integers, exact decimal representations, compensated summation algorithms, or a fixed aggregation order.

Note that **bigint** only supports integers, and is not a general replacement for all financial or decimal arithmetic. Do not mix bigint and number in the same addition without intentional conversion.

### 8.2. Mutating a Shared Accumulator Directly

~~~ts
const shared = ["A"];

function appendMutating(
  left: string[],
  right: string[],
): string[] {
  left.push(...right);
  return left;
}

const first = appendMutating(shared, ["B"]);
const second = appendMutating(shared, ["C"]);

console.log(shared); // ["A", "B", "C"]
console.log(first === second); // true
~~~

This function mutates the left parameter; an expression sharing data can produce results that depend on call history and execution order. Even though array concatenation **at the value level** is associative, laws cannot be applied arbitrarily to reorder calls where this side effect is observable.

Instead, create a new result array and leave both operands unmodified:

~~~ts
const concatPure = (
  left: readonly string[],
  right: readonly string[],
): readonly string[] => [...left, ...right];
~~~

Internal mutation need not be banned in every case where performance requires it. What matters is **not letting mutation break the observable contract** of the combining operation, and stating data ownership clearly.

### 8.3. Associativity Does Not Imply Good Performance

Immutable array concatenation with [...left, ...right] usually copies both arrays. Repeatedly left-folding a long sequence causes earlier elements to be copied many times, pushing cost toward **O(n²)** as the accumulator grows.

Joining strings, building balanced trees, using persistent data structures with structural sharing, or collecting into an isolated buffer and emitting the result at the end may fit better depending on the problem. **Algebraic laws describe correctness when combining; they do not guarantee optimal performance for a specific algorithm.**

### 8.4. Using the Wrong Notion of Equivalence

For two arrays concatenated under different groupings:

~~~ts
const left = [...[1, 2], ...[3]];
const right = [...[1], ...[2, 3]];

console.log(left === right); // false: different references.
console.log(JSON.stringify(left) === JSON.stringify(right)); // true
~~~

Here the law requires comparing **contents and order** of the two arrays, not reference identity. For Sets, compare set membership; for functions, compare behavior across inputs; for structured objects, use an appropriate equality relation. Using JSON.stringify works only as an illustration for two simple number arrays, **not as a general-purpose comparator** for arbitrary objects.

## 9. Testing Semigroup Laws

Types help verify closure to some extent, whereas **associativity is a law that must be tested or proved**. A simple approach is iterating over sample triples:

~~~ts
function assertAssociative<A>(
  items: readonly A[],
  combine: (left: A, right: A) => A,
  equals: (left: A, right: A) => boolean,
): void {
  for (const a of items) {
    for (const b of items) {
      for (const c of items) {
        const left = combine(combine(a, b), c);
        const right = combine(a, combine(b, c));

        if (!equals(left, right)) {
          throw new Error("Associativity violation detected");
        }
      }
    }
  }
}

assertAssociative(
  ["", "A", "BC", "Đ"],
  (a, b) => a + b,
  (a, b) => a === b,
);
// Does not throw on the tested triples.
~~~

For subtraction, a counterexample appears immediately:

~~~ts
const a = 5;
const b = 3;
const c = 1;

console.log((a - b) - c); // 1
console.log(a - (b - c)); // 3
~~~

A few sample sets **do not suffice to prove** a law holds for all values. *Property-based testing* can generate many diverse triples, including edge cases, empty arrays, large values, negative values, or Unicode strings. Even so, for general laws, mathematical reasoning on the combining operation remains the solid foundation; testing additionally helps catch flaws in a concrete implementation.

### 9.1. Checklist Questions

1. **Is the value set well-defined?** If invalid inputs, NaN, or null slip in, does the operation still satisfy its contract?
2. **Do results stay in the same type and domain?** For instance, can calculations overflow the safe integer range?
3. **Are there counterexamples to associativity?** Check triples where grouping changes the result.
4. **Does the combining operation have side effects or mutate arguments?** If so, are value-level laws sufficient for changing execution grouping?
5. **What counts as equal?** Arrays, Sets, functions, object graphs, and ordered data each require different equality relations.
6. **Must empty collections be handled?** If yes, a Semigroup alone may not suffice; consider a Monoid or an optional type.

## 10. Practice Exercises

### Exercise 1 — Identify Which Are Semigroups

For each (domain, operation) pair, explain closure and associativity, and state whether it is commutative:

1. Mathematical integers with addition.
2. Mathematical integers with subtraction.
3. Strings with concatenation.
4. Positive integers with addition.
5. Arrays of strings with ordered concatenation.

### Exercise 2 — Non-Empty Fold

Use fold1 and stringSemigroup to combine ["Hello", " ", "friend"]. If the input comes from an API as a possibly empty string[], write code handling the empty case separately. Explain why an identity element cannot be implicitly assumed from the Semigroup definition alone.

### Exercise 3 — Report Aggregation

A system splits transactions into two groups:

~~~ts
const groupA = { orderCount: 3n, totalCents: 8_000n };
const groupB = { orderCount: 2n, totalCents: 5_500n };
~~~

Write a Semigroup for Stats and compute the final result. Then extend it with a bigint field refundedCents. Why must **all cumulative fields** be included in combine so the aggregated law reflects business meaning?

### Exercise 4 — Distinguish Associativity from Commutativity

Given three string segments "A", "B", "C", compare (A + B) + C with A + (B + C), and compare (A + C) + B with A + (B + C). In an ordered event stream, which transformation is guaranteed safe by associativity?

### Exercise 5 — Find a Machine Counterexample

Use a = 1e16, b = -1e16, c = 1 to show that two groupings of number addition can produce different results. State two approaches if the system needs reproducible results or exact integer arithmetic.

### Exercise 6 — Analyze Performance and Mutation

A team uses fold1 with an immutable array-concatenation Semigroup where every combine copies the entire accumulator. Input consists of 100,000 sub-arrays, each with one element. What happens to the number of copies? Propose an implementation with better memory/time cost while preserving list-combining semantics.

### Suggested Answers

- **Exercise 1:** Integer addition, string concatenation, positive-integer addition, and array concatenation are all Semigroups on their stated domains. Integer subtraction is not associative. Integer addition is commutative; string and array concatenation are not commutative in general.
- **Exercise 2:** The result is "Hello friend". Use isNonEmpty before calling fold1; if empty, return undefined/an optional type or signal an error per contract.
- **Exercise 3:** Result has orderCount = 5n, totalCents = 13500n. When adding refundedCents, it must be included in combine so the merged report still reflects refunded amounts.
- **Exercise 4:** Both groupings keeping order A, B, C give "ABC". Changing order to A, C, B gives "ACB", which is not guaranteed equal by associativity.
- **Exercise 5:** (a + b) + c = 1 while a + (b + c) = 0 in JavaScript. Use bigint when exact integers fit the business domain, or fix the order / choose a suitable numerical algorithm if floating-point is required.
- **Exercise 6:** Copying the entire accumulated result on each step causes total copied elements to grow as O(n²). One can collect once into a private buffer, use a more efficient concatenation structure, or combine in balanced chunks; avoid mutating inputs still used elsewhere.

## Takeaways

- A **Semigroup** is a value domain with a **closed** and **associative** binary combining operation: (a ⊕ b) ⊕ c = a ⊕ (b ⊕ c).
- **Associativity is not commutativity.** Grouping can change while order is preserved, without permission to reorder arbitrarily.
- **Semigroup does not require an identity element.** Therefore, a fold using only a Semigroup generally requires **non-empty** input; a Monoid adds an identity element to handle empty collections.
- Typical applications include string concatenation, list concatenation, set union, function composition, merging validation errors, and segmented report aggregation.
- Mathematical laws support safe program transformations only when also accounting for **purity, immutable data, equality relations, and machine representation limits**.
- Testing associativity across many triples helps uncover bugs, but must be paired with understanding domain definitions and reasoning about laws; implementation performance still needs separate measurement.

Once you recognize a Semigroup, you have a clear contract for **merging partial results**. That lets you reuse aggregations and reason about folds, recursive structures, and segmented processing without tying yourself to a specific loop.