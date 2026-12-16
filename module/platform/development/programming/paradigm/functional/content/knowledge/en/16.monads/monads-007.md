# Chaining Multi-Result Choices with Lists

In **Functional Programming**, a value sometimes does not represent *one* definite result, but rather **multiple possibilities**. For example: a product comes in three colors and two sizes, a trip has multiple next legs, or a game state has multiple legal moves. When the next computation step depends on each available possibility, we need a way to chain steps without writing multiple nested levels of loops ourselves.

The **List Monad** solves that problem with a familiar idea: represent possibilities as a list; each step turns *one* choice into *a new list of choices*; finally, concatenate the sublists into the result list. In JavaScript/TypeScript, this operation commonly appears under the name `flatMap`; in Haskell, it is `>>=` or `concatMap`.

This lesson belongs to the **Monad** chapter of the `FUNCTIONAL_PROGRAMMING` module. We will learn how to reason about types, pure functions, immutable data, higher-order functions, and composition; prove the three Monad laws on lists; and examine the differences between *lists of possibilities*, *sets*, *missing values*, *side effects*, and *lazy evaluation*.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Interpret a list as a **context with 0, 1, or many results**.
2. Distinguish `map`, `flatMap`/`bind`, `filter`, and `reduce` in multi-choice pipelines.
3. Use `flatMap` to generate Cartesian products, chain dependent choices, and prune invalid branches.
4. Read and apply the signatures `pure: A -> List<A>` and `bind: List<A> -> (A -> List<B>) -> List<B>`.
5. State, explain, and test the **three Monad laws**: left identity, right identity, and associativity.
6. Recognize the impact of **order, duplicate elements, errors, mutation, I/O, laziness, and branch counts** on behavior.
7. Decide when a list is the right model, and when you need `Option`, `Result`, `Set`, or a bounded search mechanism.

## 2. Lists as an Enumerated Set of Possibilities

Imagine a function `nextMoves` returning all legal moves from a position:

~~~ts
function nextMoves(position: string): readonly string[] {
  if (position === "A") return ["B", "C"];
  if (position === "B") return ["D"];
  if (position === "C") return ["E", "F"];
  return [];
}

const candidates = nextMoves("A"); // ["B", "C"]
~~~

A list can represent:

| Value | Interpretation as multiple results |
|---|---|
| `[]` | No choice/result |
| `["B"]` | Exactly one choice |
| `["B", "C"]` | Two possibilities |
| `["B", "B"]` | Two branches producing the same value `"B"`; the list **preserves duplicates** |

For the **List Monad**, the order and multiplicity of elements are part of the list's structure. It is not automatically a `Set`, does not deduplicate, and is not a probability distribution. To interpret a list as a probability distribution, you must add weights and normalization rules; to deduplicate, you must apply another operation with explicit semantics.

A computation from `A` to `List<B>` can be understood as a **multi-result computation** (*nondeterministic computation*):

\[
f:A\rightarrow\operatorname{List}(B).
\]

Here, *nondeterministic* refers to the model of **enumerating multiple possibilities**, not necessarily the system choosing randomly or executing in parallel.

## 3. The Fundamental Difference Between `map` and `flatMap`

For a transformation returning **a single value**, we use `map`:

~~~ts
const numbers = [1, 2, 3];
const doubled = numbers.map(n => n * 2);
// [2, 4, 6]
~~~

But when each element produces **multiple values**, `map` keeps a nested list structure:

~~~ts
const choices = [1, 2, 3];
const expand = (n: number): number[] => [n, -n];

const nested = choices.map(expand);
// [[1, -1], [2, -2], [3, -3]]

const flattened = choices.flatMap(expand);
// [1, -1, 2, -2, 3, -3]
~~~

`flatMap` does two things:

1. **Map:** for each element `a`, compute the list `f(a)`.
2. **Flatten one level:** concatenate the sublists **in the order of the original elements**.

~~~text
 Initial list:        [1,          2,          3]
                        |          |          |
         expand         v          v          v
                   [1, -1]     [2, -2]     [3, -3]
                        \          |         /
           concat        \         |        /
                          v        v       v
                    [1, -1, 2, -2, 3, -3]
~~~

Written as a pure function on dense, finite lists:

~~~ts
function flatMapList<A, B>(
  values: readonly A[],
  f: (item: A) => readonly B[]
): B[] {
  const result: B[] = [];

  for (const value of values) {
    for (const option of f(value)) {
      result.push(option);
    }
  }

  return result;
}

const result = flatMapList([1, 2, 3], n => [n, n * 10]);
// [1, 10, 2, 20, 3, 30]
~~~

The function above uses **local** mutation to construct the result, yet does not mutate `values` or the sublists returned by `f`. When `f` is pure, the result depends solely on the input data. In JavaScript, `Array.prototype.flatMap` also has specific details such as passing `index` and the source array to the callback, skipping holes in sparse arrays, and flattening only one level. The List Monad examples here use **finite, dense lists and callbacks depending only on the value** to focus on algebraic laws.

## 4. Chaining Multiple Choices: Cartesian Product

Suppose an order has two drink types, three sizes, and two service styles. Each drink choice must be paired with every size and every service style:

~~~ts
const drinks = ["tea", "coffee"] as const;
const sizes = ["S", "M", "L"] as const;
const services = ["takeaway", "at-table"] as const;

const orders = drinks.flatMap(drink =>
  sizes.flatMap(size =>
    services.map(service => ({ drink, size, service }))
  )
);

console.log(orders.length); // 2 * 3 * 2 = 12
console.log(orders[0]);
// { drink: "tea", size: "S", service: "takeaway" }
console.log(orders[1]);
// { drink: "tea", size: "S", service: "at-table" }
~~~

Three choice levels form a **Cartesian product**:

\[
D\times S\times V
=\{(d,s,v)\mid d\in D,\;s\in S,\;v\in V\}.
\]

When all choices are independent and finite, the number of results is:

\[
|D\times S\times V|=|D|\cdot|S|\cdot|V|=2\cdot3\cdot2=12.
\]

In the code, the **order of results** follows the nested loop order: drink changes slowest, then size, and finally service style. `flatMap` does not automatically turn the work into parallel computation.

### Why Does the Final Level Use `map`?

At the first two levels, each `drink` or each `drink–size` pair still needs to generate **a list** of next possibilities, so `flatMap` is needed to drop the extra list layer. At the final level, each `service` produces **a single order object**, so `map` suffices.

If all three levels used `map`, we would get deeply nested arrays. If `flatMap` were also used at the last level, the final callback would have to return a list, such as `services.flatMap(service => [{ drink, size, service }])`; that expression is also valid, but more verbose.

## 5. Dependent Choices: The Power of `bind`

A Cartesian product is useful when all choice lists are independent. In applications, a later choice often **depends on an earlier choice**.

Example: coffee is only sold in sizes M/L, while tea has S/M/L:

~~~ts
type Drink = "tea" | "coffee";
type Size = "S" | "M" | "L";

const availableDrinks: readonly Drink[] = ["tea", "coffee"];

function sizesFor(drink: Drink): readonly Size[] {
  return drink === "tea"
    ? ["S", "M", "L"]
    : ["M", "L"];
}

const combinations = availableDrinks.flatMap(drink =>
  sizesFor(drink).map(size => ({ drink, size }))
);

// [
//   { drink: "tea", size: "S" },
//   { drink: "tea", size: "M" },
//   { drink: "tea", size: "L" },
//   { drink: "coffee", size: "M" },
//   { drink: "coffee", size: "L" }
// ]
~~~

Signatures:

\[
\begin{aligned}
\operatorname{sizesFor}&:\operatorname{Drink}
\rightarrow\operatorname{List}(\operatorname{Size}),\\
\operatorname{bind}&:\operatorname{List}(A)\rightarrow
(A\rightarrow\operatorname{List}(B))
\rightarrow\operatorname{List}(B).
\end{aligned}
\]

Each `drink` can produce a different number of `size` options. `flatMap` does not assume every branch has the same length.

**This is what distinguishes dependent choices from combining all independent pairs:** the callback of `flatMap` receives **the value of the current branch** to decide the next list of branches. Thus, we can express complex branching logic without losing context from the previous step.

## 6. The List Monad Consists of `pure` and `bind`

One way to present a Monad uses two main operations:

\[
\begin{aligned}
\operatorname{pure}&:A\rightarrow M(A),\\
\operatorname{bind}&:M(A)\rightarrow(A\rightarrow M(B))\rightarrow M(B).
\end{aligned}
\]

Choosing `M = List`:

- `pure(a) = [a]`: places a value into the **context of a single possibility**.
- `bind(xs, f) = concat(map(f, xs))`: expands each possibility and concatenates the results.

~~~ts
function pureList<A>(value: A): A[] {
  return [value];
}

function bindList<A, B>(
  values: readonly A[],
  f: (value: A) => readonly B[]
): B[] {
  return values.flatMap(f);
}

const one = pureList(5); // [5]
const many = bindList(one, n => [n, -n]); // [5, -5]
~~~

In Haskell:

~~~haskell
pure 5 :: [Int]
-- [5]

[1, 2, 3] >>= \n -> [n, -n]
-- [1, -1, 2, -2, 3, -3]

concatMap (\n -> [n, -n]) [1, 2, 3]
-- [1, -1, 2, -2, 3, -3]
~~~

Here, `>>=` is read as *bind*. It is **not set union**: the list preserves order and duplicates. `pureList` also differs from creating an arbitrary array; if you wrote `pure(a) = [a, a]`, the three Monad laws would no longer hold.

### Conceptually Chaining the Next Step

~~~mermaid
flowchart LR
  A["List of possibilities: [a1, a2]"] --> B["bind with f"]
  B --> C["f(a1): [b1, b2]"]
  B --> D["f(a2): [b3]"]
  C --> E["Concatenate sublists"]
  D --> E
  E --> F["[b1, b2, b3]"]
~~~

A `bind` operation can create **0, 1, or many** branches per element. This is how the List Monad can be viewed as an **ordered enumeration of nondeterministic choices**.

## 7. The Three Monad Laws for Lists

For `pureList` and `bindList` to truly form a Monad, they must obey three laws (comparing **list content including order and duplicates**). Callbacks in the proofs are assumed to be **pure and total**, with inputs being ordinary finite lists.

### Law 1 — Left Identity

\[
\operatorname{bind}(\operatorname{pure}(a),f)=f(a).
\]

Placing a value into a single-element list and binding with `f` must be equivalent to calling `f` directly:

~~~ts
const f = (n: number): number[] => [n, n + 1];

const left = pureList(4).flatMap(f);
const right = f(4);
// Both: [4, 5]
~~~

Explanation: `pure(4) = [4]`, and `flatMap(f)` on a list containing only `4` is simply the result `f(4)`.

### Law 2 — Right Identity

\[
\operatorname{bind}(xs,\operatorname{pure})=xs.
\]

For any list, binding each element into a single-element list and concatenating must preserve its content:

~~~ts
const xs = [2, 2, 5];
const unchanged = xs.flatMap(pureList);
// [2, 2, 5] — preserves both order and duplicate elements.
~~~

If an implementation automatically deduplicates, reverses elements, or drops `null` elements when binding with `pure`, this law is violated under list semantics.

### Law 3 — Associativity

\[
\operatorname{bind}(\operatorname{bind}(xs,f),g)
=\operatorname{bind}\bigl(xs,\lambda x.\operatorname{bind}(f(x),g)\bigr).
\]

Changing the **grouping** of two choice-generating steps must not change the resulting list:

~~~ts
const start = [1, 2];
const expand = (n: number): number[] => [n, n * 10];
const label = (n: number): string[] => ["#" + n, "!" + n];

const groupedLeft = start.flatMap(expand).flatMap(label);
const groupedRight = start.flatMap(n =>
  expand(n).flatMap(label)
);

// Both:
// ["#1", "!1", "#10", "!10", "#2", "!2", "#20", "!20"]
~~~

For List, `bind` performs **sublist concatenation**. List concatenation is associative, so both parenthesizations produce the same sequence of elements in the same order. This is the foundation for refactoring choice chains without changing logical meaning.

**Do not equate associativity with commutativity:** we can change the grouping of `bind` steps, but we cannot arbitrarily **swap branch order**. Two `bind` calls with effectful callbacks also cannot be transformed by the laws by default if we care about logs, I/O, or error order.

## 8. Proving Associativity by Sublist Order

Suppose \(xs=[x_1,x_2]\), \(f(x_1)=[a,b]\), \(f(x_2)=[c]\). Then:

\[
\operatorname{bind}(xs,f)=[a,b,c].
\]

The left-hand side of associativity produces:

\[
g(a)\mathbin{+\!\!+}g(b)\mathbin{+\!\!+}g(c),
\]

where \(\mathbin{+\!\!+}\) denotes list concatenation. The right-hand side computes:

\[
\underbrace{(g(a)\mathbin{+\!\!+}g(b))}_{\operatorname{bind}(f(x_1),g)}
\mathbin{+\!\!+}
\underbrace{g(c)}_{\operatorname{bind}(f(x_2),g)}.
\]

Both expressions are equal due to **the associativity of list concatenation**. If any sublist is empty, `[]` serves as the identity element for concatenation and contributes no extra result elements. If identical elements appear, they are still listed in full.

This is why **algebraic laws** support chaining computations: the List Monad laws stem from the ordered structure of list concatenation rather than a method name.

## 9. Pruning Invalid Branches with `[]` or `guard`

When a branch does not satisfy a condition, we can return an **empty list** to prune that branch:

~~~ts
type Ticket = {
  readonly seat: number;
  readonly section: "A" | "B";
};

const seats: readonly number[] = [1, 2, 3, 4];

function validSection(seat: number): Ticket[] {
  if (seat % 2 === 0) {
    return [{ seat, section: "A" }];
  }
  return []; // Do not create a branch for odd seat numbers.
}

const tickets = seats.flatMap(validSection);
// [{ seat: 2, section: "A" }, { seat: 4, section: "A" }]
~~~

General pattern:

\[
\operatorname{guard}(p)=
\begin{cases}
[()] & \text{if }p\text{ is true},\\
[] & \text{if }p\text{ is false}.
\end{cases}
\]

In Haskell, you can use `guard` from `Control.Monad`:

~~~haskell
import Control.Monad (guard)

pairs :: [(Int, Int)]
pairs = do
  x <- [1, 2, 3]
  y <- [1, 2, 3]
  guard (x < y)
  pure (x, y)

-- [(1,2), (1,3), (2,3)]
~~~

At the `guard (x < y)` step, false branches produce `[]` and thus **generate no further results**. True branches produce a single unit possibility, allowing the pipeline to proceed. In TypeScript, the equivalent can be written using `flatMap`, or using `filter` when you only need to keep/discard already-generated values.

~~~ts
const pairs = [1, 2, 3].flatMap(x =>
  [1, 2, 3]
    .filter(y => x < y)
    .map(y => [x, y] as const)
);
// [[1, 2], [1, 3], [2, 3]]
~~~

**Note:** `[]` only says "this branch has no results"; it **does not say why** the branch was rejected. If the application needs to record validation errors, error codes, or rejection reasons, use `Result`, `Either`, or a type with diagnostic data before deciding how to combine them.

## 10. Chaining Dependent Steps and Preserving Intermediate Context

When chaining choices across multiple steps, we often need to retain values chosen in earlier steps:

~~~ts
type Route = {
  readonly from: string;
  readonly via: string;
  readonly to: string;
};

const edges: Readonly<Record<string, readonly string[]>> = {
  A: ["B", "C"],
  B: ["D", "E"],
  C: ["E"],
  D: [],
  E: []
};

const neighbors = (node: string): readonly string[] =>
  edges[node] ?? [];

const twoHopRoutes: Route[] = neighbors("A").flatMap(via =>
  neighbors(via).map(to => ({
    from: "A",
    via,
    to
  }))
);

// [
//   { from: "A", via: "B", to: "D" },
//   { from: "A", via: "B", to: "E" },
//   { from: "A", via: "C", to: "E" }
// ]
~~~

In the second step, `via` was already chosen in the first step, so it can be used to look up `neighbors(via)`. When constructing the final result, we include `via` in the object so we **do not lose path information**. If we only returned `to`, two different paths both reaching `E` would produce two `"E"` entries; that is accurate as a list of possibilities, yet insufficient to reconstruct the path.

### Why Doesn't `bind` Automatically Know the Path?

`bind` manages **concatenating lists of branches**; it does not automatically store the entire history of each branch. To make the result contain the path, we must carry history inside the value:

~~~ts
type Path = readonly string[];

function extend(paths: readonly Path[]): Path[] {
  return paths.flatMap(path => {
    const current = path[path.length - 1];
    if (current === undefined) return [];

    return neighbors(current).map(next => [...path, next]);
  });
}

const firstStep = extend([["A"]]);
// [["A", "B"], ["A", "C"]]

const secondStep = extend(firstStep);
// [["A", "B", "D"], ["A", "B", "E"], ["A", "C", "E"]]
~~~

If the graph has cycles, repeating the extension step indefinitely can generate ever more paths. In real systems, you need a depth limit, a branch limit, or a visited-state set when the problem requires avoiding repeated paths. Those rules are **additional search policies**, not automatically built into the List Monad.

## 11. `do` Notation and List Comprehension

In Haskell, sequences of choice steps can be written in `do` style:

~~~haskell
options :: [(String, String)]
options = do
  drink <- ["tea", "coffee"]
  size <- if drink == "tea"
          then ["S", "M", "L"]
          else ["M", "L"]
  pure (drink, size)

-- [("tea","S"), ("tea","M"), ("tea","L"),
--  ("coffee","M"), ("coffee","L")]
~~~

Written equivalently with explicit `bind`:

~~~haskell
optionsBind :: [(String, String)]
optionsBind =
  ["tea", "coffee"] >>= \drink ->
    (if drink == "tea"
     then ["S", "M", "L"]
     else ["M", "L"]) >>= \size ->
      pure (drink, size)
~~~

And with **list comprehension**:

~~~haskell
optionsComprehension :: [(String, String)]
optionsComprehension =
  [ (drink, size)
  | drink <- ["tea", "coffee"]
  , size <- if drink == "tea"
            then ["S", "M", "L"]
            else ["M", "L"]
  ]
~~~

All three ways build the list of possibilities in branch traversal order. `do` in this case **does not mean I/O**: the type of `options` is a pure list, and each `<-` simply draws a value from the List context.

### Concise Semantics of `do` on Lists

~~~haskell
do
  x <- xs
  y <- f x
  pure (x, y)
~~~

is understood semantically as:

~~~haskell
xs >>= \x ->
  f x >>= \y ->
    pure (x, y)
~~~

Each `x` opens up the `y` values depending on `x`. All pairs are **enumerated**, rather than the system automatically picking a single branch.

## 12. Differences Between `List`, `Option`, and `Result`

These types all describe a **computation context**, yet their meanings differ:

| Type | Meaning | When appropriate |
|---|---|---|
| `Option<A>` | Zero or exactly one value `A` | Lookup that may be absent, parsing one value |
| `List<A>` | Zero, one, or many possibilities `A` | Generating combinations, pathfinding, trying multiple possibilities |
| `Result<A,E>` | Success `A` or informative error `E` | Need to explain errors or keep error codes |
| `Set<A>` | Set of distinct values under a chosen equality relation | Need deduplication, not emphasizing multiplicity |

For example, `parseDate` returning `Option<Date>` is usually reasonable if a string is interpreted by **one** fixed rule and can fail. However, if an ambiguous input string can be interpreted as **multiple valid dates**, a function returning `Date[]` is a better possibility model.

**Do not use `List` instead of `Result` merely because `[]` makes failure handling look easy:** an empty list loses information about "which step failed and why." Additionally, if the work involves external effects, distinguish **enumerating plans** from **executing every plan**.

## 13. Functor, Applicative, and Monad on Lists

Lists participate in several related structures:

| Structure | Operations | Meaning |
|---|---|---|
| Functor | `map: (A -> B) -> List<A> -> List<B>` | Transform each possibility into one value |
| Applicative | `pure` and `ap: List<(A -> B)> -> List<A> -> List<B>` | Combine multiple independent choices under List Applicative semantics |
| Monad | `pure` and `bind: List<A> -> (A -> List<B>) -> List<B>` | Next step can depend on the value in the previous branch |

Example implementation of `ap` via **Cartesian product**:

~~~ts
function apList<A, B>(
  functions: readonly ((value: A) => B)[],
  values: readonly A[]
): B[] {
  return functions.flatMap(f => values.map(f));
}

const functions = [
  (n: number) => n + 1,
  (n: number) => n * 10
];

apList(functions, [2, 3]);
// [3, 4, 20, 30]
~~~

Here, every function is applied to every value. For finite lists and pure functions, this rule is compatible with the List Monad formulation used above. Positional zipping between two lists is **a different combining strategy**; do not silently switch between Cartesian product and zipping while stating the laws of the same instance.

We can define `map` through Monad:

\[
\operatorname{map}(f,xs)
=\operatorname{bind}(xs,\lambda x.\operatorname{pure}(f(x))).
\]

~~~ts
const fromBind = bindList([1, 2, 3], n =>
  pureList(n * 2)
);
// [2, 4, 6]
~~~

The difference lies in the **callback type**: `map` takes `A -> B`; `bind` takes `A -> List<B>`, meaning the callback can expand more branches or prune branches away.

## 14. `List` Does Not Mean a Single Randomly Chosen Option

When writing:

~~~ts
const possibilities = [1, 2, 3].flatMap(n => [n, n * 10]);
// [1, 10, 2, 20, 3, 30]
~~~

the program **generates all results** (in the eager array version), rather than "randomly picking one result." Do not mistake the List Monad for a random number generator.

Two branches with the same value remain **two separate branches**:

~~~ts
const candidates = [1, 2].flatMap(n => [n % 2, 0]);
// [1, 0, 0, 0] — three occurrences of 0.
~~~

If you want to deduplicate:

~~~ts
const unique = [...new Set(candidates)];
// [1, 0]
~~~

that is a step changing the output semantics, **not something List `bind` does by itself**. If a problem counts the number of paths, how many times each value is produced can be essential information, so deduplicating too early breaks the result.

## 15. Combinatorial Explosion and Control Strategies

If each step produces \(b\) branches on average and there are \(d\) independent steps, the number of combinations can grow as:

\[
N=b^d.
\]

For instance, with 3 possibilities per step:

| Number of steps \(d\) | \(3^d\) results |
|---:|---:|
| 4 | 81 |
| 8 | 6,561 |
| 10 | 59,049 |
| 15 | 14,348,907 |

Each `flatMap` on a JavaScript array allocates a new array **eagerly**. If millions of combinations must be held, memory and allocation costs can be huge. Minimum time is also proportional to the number of results actually generated.

Control strategies include:

1. **Prune branches early:** return `[]` as soon as a condition fails, before expanding further.
2. **Bound depth or total branch count:** especially in state-space and graph search.
3. **Filter constraints before forming large Cartesian products:** avoid generating huge combinations only to discard them later.
4. **Lazy traversal:** use generators/iterators to produce results on demand without materializing the entire array.
5. **Group or aggregate incrementally:** if the goal is counting/aggregating, sometimes you can compute directly without enumerating every combination.

### A Generator Instead of an Eager Result Array

~~~ts
function* flatMapLazy<A, B>(
  source: Iterable<A>,
  f: (value: A) => Iterable<B>
): Generator<B> {
  for (const item of source) {
    yield* f(item);
  }
}

const lazy = flatMapLazy([1, 2, 3], n => [n, n * 10]);

console.log(lazy.next().value); // 1
console.log(lazy.next().value); // 10
// No need to eagerly build [1,10,2,20,3,30].
~~~

`flatMapLazy` keeps the "expand branches then concatenate" model while deferring generation of the next element until requested. Even so, laziness **does not eliminate the total number of potential branches**. If the caller asks for all results, the total work can still be massive. When the source is a single-use iterator or holds resources, early stopping and closing the iterator must be clearly specified.

### Fairness When Traversing Infinite Sources

The List Monad usually enumerates by **exhausting the first branch before moving to the next branch**. With infinite sources, the first branch can consume all time forever, leaving subsequent branches unvisited:

~~~haskell
-- With an infinite list in each branch:
take 5 $ [1, 2] >>= \n -> [n, n + 1 ..]
-- [1, 2, 3, 4, 5]; never reaches branch n = 2.
~~~

In this example, laziness lets us take the first five values without materializing an entire infinite list, yet `bind`'s traversal order is **not fair** across branches. If coverage across multiple infinite branches is required, you need *interleaving*, iterative deepening, or another search structure; do not assume List Monad provides fairness.

## 16. Side Effects and Changing Execution Order

The three Monad laws are stated over the **pure semantics** of choice lists. In JavaScript, a `flatMap` callback can write logs, mutate external variables, read time, throw errors, or make network calls. Then two expressions yielding the same result list are **not necessarily equivalent in side effects**.

~~~ts
const events: string[] = [];

const f = (n: number): number[] => {
  events.push("f(" + n + ")");
  return [n, n + 10];
};

const g = (n: number): number[] => {
  events.push("g(" + n + ")");
  return [n * 2];
};

const a = [1, 2].flatMap(f).flatMap(g);
// events:
// f(1), f(2), g(1), g(11), g(2), g(12)

events.length = 0;
const b = [1, 2].flatMap(n => f(n).flatMap(g));
// events:
// f(1), g(1), g(11), f(2), g(2), g(12)

// a and b both have content [2, 22, 4, 24].
// Yet the event histories differ.
~~~

In the first expression, all of `f` runs before `g`. In the second expression, each branch is expanded and immediately processed by `g`. **Associativity holds for the result list** but does not preserve log order of effectful callbacks.

Therefore:

- If you want to apply the laws to **refactor a pipeline**, keep callbacks pure, total, and free of mutations to shared data.
- If I/O is needed, **compute a list of commands as data** first, then execute them at a separate boundary with error policies, rate limits, and retries.
- If the computation genuinely needs an effect chain, use an appropriate effect model (`IO`, `Task`, `Result` combined with an orchestration layer, etc.) rather than treating `Array.flatMap` as an I/O management mechanism.

### Mutation and Aliasing

~~~ts
const shared: number[] = [];

function badChoices(n: number): number[] {
  shared.push(n);
  return shared; // Returns the same mutable array for every branch.
}

const firstRun = [1, 2].flatMap(badChoices);
// firstRun can be [1, 1, 2] depending on mutation progression.

const secondRun = [3].flatMap(badChoices);
// Affected by shared already containing [1, 2] from the previous run.
~~~

The callback above depends on **external state** and mutates it. The result no longer depends solely on its arguments; algebraic laws cannot be applied in the pure-function sense. If state must be accumulated, place that state in the returned data or manage it within local ownership. With immutable data, each branch should carry independent values or safely share immutable data.

## 17. An Applied Example: Building Valid Deployment Configurations

Suppose we need to generate test deployment configurations by region, database type, and replica count. Each region supports certain databases; configurations have specific replica constraints:

~~~ts
type Region = "north" | "south";
type Database = "postgres" | "sqlite";
type Replicas = 1 | 2 | 3;

type Deployment = {
  readonly region: Region;
  readonly database: Database;
  readonly replicas: Replicas;
};

const regions: readonly Region[] = ["north", "south"];

function databasesFor(region: Region): readonly Database[] {
  return region === "north"
    ? ["postgres", "sqlite"]
    : ["postgres"];
}

function replicasFor(db: Database): readonly Replicas[] {
  return db === "sqlite" ? [1] : [1, 2, 3];
}

function isAllowed(config: Deployment): boolean {
  return !(
    config.region === "south" &&
    config.replicas === 3
  );
}

const deployments = regions.flatMap(region =>
  databasesFor(region).flatMap(database =>
    replicasFor(database).flatMap(replicas => {
      const config = { region, database, replicas };
      return isAllowed(config) ? [config] : [];
    })
  )
);

// Results in order:
// north/postgres/1, north/postgres/2, north/postgres/3,
// north/sqlite/1, south/postgres/1, south/postgres/2.
console.log(deployments.length); // 6
~~~

Notable points of this example:

- `databasesFor(region)` and `replicasFor(database)` are steps **dependent on the value of the previous branch**.
- `isAllowed` is a pure function: the same configuration always yields the same result, without reading/writing external state.
- Returning `[config]` keeps a branch; returning `[]` prunes an invalid branch.
- New configuration objects are created per branch; primitive properties have no nested mutable references.
- The output is used for **configuration exploration**; if real deployment is needed, separate side-effectful execution from enumeration.

One way to reduce combinatorial explosion is to push constraints into `replicasFor` or the earliest step with enough information to decide. If a system has thousands of regions, config types, and variants, consider a generator to traverse only as many configurations as needed.

## 18. Testing the Laws on Finite Lists

We must compare **content in order**, rather than comparing references of two newly created arrays. Example with simple numbers and strings:

~~~ts
function sameArray<A>(
  left: readonly A[],
  right: readonly A[]
): boolean {
  return left.length === right.length &&
    left.every((value, index) => Object.is(value, right[index]));
}

const inputs = [
  [],
  [1],
  [1, 2],
  [2, 2, 3]
] as const;

const f = (n: number): number[] => [n, -n];
const g = (n: number): string[] => ["v" + n, "w" + n];

// Left identity.
for (const n of [0, 1, 3]) {
  console.assert(
    sameArray(pureList(n).flatMap(f), f(n))
  );
}

// Right identity and associativity.
for (const xs of inputs) {
  console.assert(
    sameArray(xs.flatMap(pureList), xs)
  );

  const left = xs.flatMap(f).flatMap(g);
  const right = xs.flatMap(n => f(n).flatMap(g));
  console.assert(sameArray(left, right));
}
~~~

These tests are **illustrative**; they do not prove the laws for all types and functions. *Property-based testing* can generate diverse lists and pure functions to look for counterexamples. For object data, define structural and value comparison appropriately. For callbacks with side effects, also check logs, external variables, and exceptions if those are part of the behavioral contract.

### Boundary Cases to Include

| Case | Expectation of the List Monad |
|---|---|
| Empty input list `[]` | Bind returns `[]`, without calling the callback |
| Callback always returns `[]` | All branches are pruned |
| Callback returns `[x]` | Each branch keeps exactly one result |
| Callback returns multiple elements | Enumerated in order of each sublist |
| List has duplicate elements | Preserves multiplicity unless the callback filters them |
| Callback is pure but returns a new array each time | Laws compare by content, not requiring reference equality |
| Callback has I/O or uses external state | Do not infer effect equivalence from list laws |
| Infinite/lazy source | Consider early stopping, fairness, and termination |

## 19. Common Misconceptions

| Misleading claim | Accurate understanding |
|---|---|
| "`flatMap` is like `map`, just faster" | It concatenates result lists, changing data shape and callback meaning |
| "List Monad randomly selects one result" | It describes/enumerates possibilities; random selection is a separate operation |
| "List must remove duplicate results" | Lists preserve both order and duplicate elements |
| "Returning `[]` is an error with full reasons" | `[]` only represents zero results, storing no cause |
| "Bind always produces one result per element" | The callback can return 0, 1, or many results |
| "The three Monad laws allow swapping branch order" | Associativity changes grouping, not granting commutativity |
| "Having a callback named `flatMap` guarantees a Monad" | Must have `pure`, matching signatures, and the three laws under the chosen equivalence model |
| "Using `flatMap` with network APIs provides retry management" | Array `flatMap` does not guarantee retries, I/O cancellation, or exactly-once execution |
| "Laziness makes combinatorial processing always cheap" | It saves allocations when only part of the result is consumed; total potential branches can still be huge |

## 20. Practice Exercises

**Exercise 1 — `map` or `flatMap`?** Given `xs = [2, 3]` and `expand(n) = [n, n + 10]`. Predict the results of `xs.map(expand)` and `xs.flatMap(expand)`.

**Exercise 2 — Cartesian product.** Given `colors = ["red", "blue"]`, `sizes = ["S", "M", "L"]`. Write a `flatMap` expression creating a list of `{ color, size }` objects. How many results are there?

**Exercise 3 — Pruning branches.** Given `[1, 2, 3, 4]`. Use `flatMap` to keep even numbers and transform each even number `n` into `[n, n * 10]`.

**Exercise 4 — Three laws.** With `pure(a) = [a]` and `f(n) = [n, -n]`, compute `pure(3).flatMap(f)`. With `xs = [2, 2]`, compute `xs.flatMap(pure)`. Which laws do these two expressions illustrate respectively?

**Exercise 5 — Two groupings.** Given `xs = [1, 2]`, `f(n) = [n, n + 1]`, `g(n) = ["#" + n]`. Write both sides of associativity and check the results in order.

**Exercise 6 — Modeling.** When looking up a key with no data, when needing to return multiple search results, when needing to report "access denied", and when needing to deduplicate records, which type should you prefer among `Option`, `List`, `Result`, and `Set`?

**Exercise 7 — Combinatorial explosion.** If there are 5 steps, each producing 4 independent choices, what is the maximum number of results? If only the first 20 results are needed, how would you adjust traversal?

**Exercise 8 — Side effects.** Why can `xs.flatMap(f).flatMap(g)` and `xs.flatMap(x => f(x).flatMap(g))` write logs in different orders even when their result lists are equal? What conditions make refactoring safe?

**Exercise 9 — Graphs.** From `A` to `B` and `C`; from `B` to `D`, from `C` to `D`. After two steps, is the result `["D", "D"]` wrong? If you want to distinguish the two paths, what value type should you keep?

### Answer Hints

1. `map`: `[[2, 12], [3, 13]]`; `flatMap`: `[2, 12, 3, 13]`.
2. `colors.flatMap(color => sizes.map(size => ({ color, size })))`; there are \(2\times3=6\) results.
3. `[1,2,3,4].flatMap(n => n % 2 === 0 ? [n, n * 10] : [])` gives `[2, 20, 4, 40]`.
4. `pure(3).flatMap(f)` gives `[3, -3]`, illustrating **left identity**. `[2, 2].flatMap(pure)` gives `[2, 2]`, illustrating **right identity**.
5. Both sides return `["#1", "#2", "#2", "#3"]` in order. One side expands all of `f` before `g`, while the other expands each branch and continues with `g`.
6. Missing or one: `Option`; multiple results: `List`; error needing a reason: `Result`; set of distinct values under equality criteria: `Set`.
7. \(4^5=1024\) combinations. If only the first 20 are needed, consider a generator/lazy traversal and stop after 20 elements; do not eagerly construct the whole array with `flatMap`.
8. The left-hand side runs all of `f` then runs `g`; the right-hand side processes `f` and `g` per branch. The laws apply by value when functions are pure, total, and equivalence only inspects the result list.
9. Not wrong: there are **two distinct paths** leading to the same `D`. To distinguish them, carry the path, e.g., `[["A","B","D"], ["A","C","D"]]`.

## 21. Checklist for Designing a Multi-Choice Pipeline

1. **Context:** Is this genuinely 0–n results, or one result that might be missing/failing?
2. **Signature:** Does the next step have type `A -> B` (use `map`) or `A -> List<B>` (use `flatMap`)?
3. **Preserving information:** Do you need to carry earlier choices in an object/tuple/path?
4. **Order and duplicates:** Do they carry business meaning? Is deduplication allowed?
5. **Laws:** Do `pure`, `bind`, and the chosen equality relation satisfy left identity, right identity, and associativity?
6. **Purity:** Does the callback mutate external state, log, perform I/O, or throw errors causing two equal-value expressions to behave differently?
7. **Performance:** What is the maximum branch count? Can branches be pruned early or traversed lazily?
8. **Termination:** Could the source be infinite or have graph cycles? What depth limit and stopping condition are needed?
9. **Testing:** Have you tested an empty list, duplicate elements, callbacks returning empty, multi-result cases, and traversal order?

**The List Monad** turns "one value leading to multiple next results" into a consistent composition model: `pure` places a value into a single-element list, `bind` expands each possibility and concatenates the results, and the three Monad laws ensure regrouping a computation chain does not alter the result list under pure semantics. This model is especially useful for generating combinations, interpreting multiple alternatives, searching, and pruning valid branches. When moving to real software, keep **order, duplicates, data ownership, search bounds, and side effects** explicit so the benefits of functional programming come with predictable behavior.
