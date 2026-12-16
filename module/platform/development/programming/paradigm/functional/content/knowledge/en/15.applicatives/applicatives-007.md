# Traverse and Sequence for Transforming Between Structures and Contexts

In the **Applicative** chapter of **Functional Programming**, we already have a tool for combining values inside a context, such as `Option<A>` (a value that may be absent), `Validation<A>` (a valid result or list of errors), and `Promise<A>` (an asynchronous result). A recurring problem is: **we have multiple elements, each needing to pass through a computation that produces a context; how do we obtain a single overall result that still carries that context?**

For example, reading three numeric strings and converting each into `Option<number>` produces a list of `Option`s. Yet the rest of the program might need an **Option containing the entire list of numbers**: receiving the full list only if every conversion succeeds.

This is the role of **`traverse`** and **`sequence`**. They swap the positions of *structure* and *computational context* according to clear rules. Beyond shorter code, these two operations embody core functional programming thinking: composing pure transformations, controlling side effects, understanding independence between computations, and choosing appropriate error-handling strategies.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `map`, `traverse`, and `sequence` via type signatures and examples.
2. Explain the transformation `Array<Option<A>> → Option<Array<A>>` and the condition required for a result.
3. Understand why `Applicative` suffices for combining independent results, without necessarily requiring `Monad`.
4. Implement `traverse` for `Option` and `Validation` in TypeScript; recognize when errors stop early and when they accumulate.
5. Use `Promise.all` as a practical example of collecting multiple asynchronous results, while avoiding confusion between starting tasks and awaiting tasks.
6. Evaluate cost, processing order, and limits when transforming structures in real systems.

## 1. Two wrappers: data structure and context

Let:

- `T<A>` be a **traversable structure** holding values of type `A`; in this lesson, `Array<A>`.
- `F<A>` be an **Applicative context**; for example `Option<A>`, `Validation<A>`, or `Promise<A>`.
- `f: A → F<B>` be a function transforming each element, where the result lives inside context `F`.

If we use `map` of structure `T` with `f`, the result has the shape:

\[
\operatorname{map}(f):T<A>\rightarrow T<F<B>>.
\]

In other words, we have **the structure on the outside, and the context on the inside**.

```text
T<A>                    T<F<B>>
 [a1, a2, a3]  --map(f)--> [F(b1), F(b2), F(b3)]
```

However, many applications need **the context on the outside, and the structure on the inside**, to treat the result as a single unit:

```text
T<F<B>>                 F<T<B>>
 [F(b1), F(b2), F(b3)]  -->  F([b1, b2, b3])
```

Swapping these two wrapper layers is precisely what `sequence` expresses. `traverse` combines mapping `f` with that operation.

### 1.1. The most important type signatures

\[
\boxed{
\operatorname{traverse}:
(A\rightarrow F<B>)\rightarrow T<A>\rightarrow F<T<B>>
}
\]

\[
\boxed{
\operatorname{sequence}:
T<F<A>>\rightarrow F<T<A>>
}
\]

These two signatures address two different situations:

| Situation | Tool | Input | Output |
|---|---|---|---|
| Values are already inside the context | `sequence` | `T<F<A>>` | `F<T<A>>` |
| Starting with raw data, must apply context-producing function | `traverse` | `T<A>` and `A → F<B>` | `F<T<B>>` |
| Only changing values with a pure function `A → B` | `map` | `T<A>` | `T<B>` |

Do not describe these two operations as "removing layer `F`." `Option` can still fail, `Validation` can still hold errors, and `Promise` can still reject. `F` **remains present**, merely moved to become the outer layer of the result.

## 2. Visual example with `Option`

Suppose the user enters three numeric codes. Each string is converted into `Option<number>`: `some(value)` if valid, `none` if invalid.

```ts
type Option<A> =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "some"; value: A }>;

const none = <A>(): Option<A> => ({ kind: "none" });

const some = <A>(value: A): Option<A> => ({
  kind: "some",
  value
});

function parsePositiveInt(text: string): Option<number> {
  if (text.trim() === "") return none<number>();

  const n = Number(text);
  return Number.isSafeInteger(n) && n > 0
    ? some(n)
    : none<number>();
}

const raw = ["12", "23", "45"];
const individually = raw.map(parsePositiveInt);

// individually:
// [some(12), some(23), some(45)]
// Type: Option<number>[]
```

The `individually` result has three elements, each carrying its own success/failure status. If the next step requires **all three numbers or none at all**, the desired representation is:

```text
Option<number>[]
        |
        | sequence
        v
Option<number[]>
```

When all elements are `some`:

```text
[some(12), some(23), some(45)]
                 |
              sequence
                 v
          some([12, 23, 45])
```

If one element is `none`:

```text
[some(12), none, some(45)]
                 |
              sequence
                 v
                none
```

This rule expresses a clear business contract: **the entire list is valid only when every element is valid**. This is the interpretation of `sequence` **under `Option`'s Applicative**; with other Applicatives, combination semantics will differ.

## 3. From Applicative to `traverse`

Why is `traverse` connected to Applicative? We need a way to combine two contextual values `F<A>` and `F<B>` into one value `F<C>`, using a pure function `(A, B) → C`. In many libraries, this operation is called `map2`, `liftA2`, or expressed using `pure` and `ap`.

Conceptually:

\[
\operatorname{map2}:
F<A>\times F<B>\times(A\times B\rightarrow C)\rightarrow F<C>.
\]

If `F` is `Option`, `map2` returns `some` only when both sides are `some`:

```ts
function map2Option<A, B, C>(
  left: Option<A>,
  right: Option<B>,
  combine: (a: A, b: B) => C
): Option<C> {
  if (left.kind === "none" || right.kind === "none") {
    return none<C>();
  }
  return some(combine(left.value, right.value));
}

const together = map2Option(
  some(2),
  some(3),
  (a, b) => a + b
);
// together = some(5)

const missing = map2Option(
  some(2),
  none<number>(),
  (a, b) => a + b
);
// missing = none
```

From `map2Option`, we can build `traverse` for arrays by:

1. Starting from an empty result list **lifted into context**: `some([])`. This is the role of `pure` in `Option`'s Applicative.
2. For each element `x`, computing `f(x): Option<B>`.
3. Combining the current state `Option<B[]>` with the new result `Option<B>` using `map2Option`.
4. If both are valid, appending `B` to the list; otherwise keeping the failure state.

```ts
function traverseOption<A, B>(
  items: readonly A[],
  f: (value: A) => Option<B>
): Option<readonly B[]> {
  return items.reduce<Option<readonly B[]>>(
    (acc, item) =>
      map2Option(
        acc,
        f(item),
        (values, value) => [...values, value]
      ),
    some<readonly B[]>([])
  );
}

const allValid = traverseOption(
  ["12", "23", "45"],
  parsePositiveInt
);
// some([12, 23, 45])

const hasInvalid = traverseOption(
  ["12", "oops", "45"],
  parsePositiveInt
);
// none

const noItems = traverseOption(
  [] as string[],
  parsePositiveInt
);
// some([])
```

**The empty array case is crucial:** no element failed, so the resulting context is `some([])`, not `none`. Expressed in Applicative laws, `traverse` on an empty structure must return `pure(emptyStructure)`.

> In the `reduce` snippet above, JavaScript still calls `f(item)` for **every element** because the `reduce` callback executes on all elements. After hitting `none`, the final result is `none`, yet subsequent callbacks are still invoked. Do not equate **`Option`'s failure result** with JavaScript definitely **stopping execution immediately**. If `f` is pure, this difference generally does not affect the value's meaning; if `f` has side effects, the implementation and execution order must be reconsidered.

### 3.1. Cost of the illustrative implementation

The expression `[...values, value]` copies the intermediate list on every step. With `n` valid elements, total copying can scale as `O(n²)`. This style is great for explaining Applicative laws, though not necessarily suited for large datasets.

We can use a local buffer inside the function to implement `Option` traversal in `O(n)` time while stopping at the first invalid element:

```ts
function traverseOptionFast<A, B>(
  items: readonly A[],
  f: (value: A) => Option<B>
): Option<readonly B[]> {
  const output: B[] = [];

  for (const item of items) {
    const next = f(item);
    if (next.kind === "none") return none<readonly B[]>();
    output.push(next.value);
  }

  return some(output);
}
```

The `output` buffer is created and used strictly **inside** the function, without mutating `items` or external state. If `f` is pure and the input array is not modified during execution, both implementations yield equivalent data. For callbacks with side effects, `traverseOptionFast` differs from the `reduce` version in the number of calls after a failing element. The function name and `readonly` type express a TypeScript-level contract and do not freeze the returned array at runtime.

## 4. `sequence` is a special case of `traverse`

Suppose data is already in the form `Option<A>[]`. We do not need to create an `Option` from each element; we just pass the **identity function** to `traverse`:

\[
\boxed{\operatorname{sequence}(xs)=
\operatorname{traverse}(\mathrm{id},xs)}
\]

Because `xs` already has type `T<F<A>>`, the identity function simply returns each corresponding `F<A>`.

```ts
function sequenceOption<A>(
  items: readonly Option<A>[]
): Option<readonly A[]> {
  return traverseOption(items, item => item);
}

const a = sequenceOption([
  some(1),
  some(2),
  some(3)
]);
// a = some([1, 2, 3])

const b = sequenceOption([
  some(1),
  none<number>(),
  some(3)
]);
// b = none
```

Conversely, `traverse` can be understood as **`map` followed by `sequence`**:

\[
\boxed{\operatorname{traverse}(f,xs)
=\operatorname{sequence}(\operatorname{map}(f,xs))}
\]

In the numeric-string conversion problem:

```ts
const input = ["10", "20", "30"];

const byTraverse = traverseOption(input, parsePositiveInt);

const byMapThenSequence = sequenceOption(
  input.map(parsePositiveInt)
);

// Both evaluate to some([10, 20, 30]).
```

With **pure functions** and the same context-combining rules, both forms have the same result semantics. Differences in how tasks are created and side-effect ordering can become important for asynchronous contexts or callbacks with side effects.

### 4.1. Type signatures as a code-reading tool

We can trace types without inspecting the entire implementation:

```text
f: A -> Option<B>
xs: Array<A>

xs.map(f)       : Array<Option<B>>
sequence(xs...) : Option<Array<B>>

traverse(f, xs) : Option<Array<B>>
```

This is an advantage of language-model-driven design: knowing the input types, result types, and relevant Applicative laws allows us to deduce the computation structure.

## 5. Why is `Applicative` enough for this problem?

Functor's `map` transforms a single value inside a context. Applicative adds the ability to **combine multiple contextual results with a pure function**. With `traverse`, each element produces an `F<B>`, and these results are combined into `F<T<B>>`.

The key condition is that **the shape and choice of computation for the next element do not need to depend on the value obtained from earlier elements**. For example, validating name, age, and email formats can be described independently and then aggregated.

If the next computation **must be chosen based on the return value of the previous computation**, we need the ability to express dynamic dependencies, typically provided by **Monad** through `flatMap`/`bind`.

| Problem | Typical choice | Reason |
|---|---|---|
| Transform each `A` with `A → B` | `map` | Creates no additional context |
| Transform a whole sequence with `A → F<B>` | `traverse` | Combines contexts into one |
| Already have `T<F<A>>`, need `F<T<A>>` | `sequence` | Rearranges the two wrapper layers |
| Next step depends on value produced by previous step | `flatMap`/`bind` | Expresses sequential dependency |

**Note:** Some libraries implement `traverse` using `flatMap` because the context type they provide is a Monad. That does not mean `traverse` *conceptually* requires Monad; **Applicative is sufficient** to combine independent computations across a traversable structure.

## 6. `Validation`: preserving all errors while traversing

`Option` only distinguishes "present" and "absent"; when a conversion fails, we do not know why. For forms or batch input validation, applications often want to **collect multiple errors** in a single pass. This is a clear example of how **choosing a different Applicative changes the meaning of `traverse`**.

We define a `Validation<A>` type:

```ts
type Validation<A> =
  | Readonly<{ kind: "valid"; value: A }>
  | Readonly<{ kind: "invalid"; errors: readonly string[] }>;

const valid = <A>(value: A): Validation<A> => ({
  kind: "valid",
  value
});

const invalid = <A>(
  errors: readonly string[]
): Validation<A> => ({
  kind: "invalid",
  errors
});

function map2Validation<A, B, C>(
  left: Validation<A>,
  right: Validation<B>,
  combine: (a: A, b: B) => C
): Validation<C> {
  if (left.kind === "valid" && right.kind === "valid") {
    return valid(combine(left.value, right.value));
  }

  const errors: string[] = [];
  if (left.kind === "invalid") errors.push(...left.errors);
  if (right.kind === "invalid") errors.push(...right.errors);
  return invalid<C>(errors);
}
```

In the error branch, `map2Validation` **accumulates the error lists** from both inputs. For this accumulation to behave cleanly, the error list should be treated as data, and list concatenation used to combine errors in a consistent order. In practice, structured errors like `{ field, code, message }` can be used instead of strings.

### 6.1. Traversing a list and collecting errors

```ts
function traverseValidation<A, B>(
  items: readonly A[],
  f: (item: A) => Validation<B>
): Validation<readonly B[]> {
  return items.reduce<Validation<readonly B[]>>(
    (acc, item) =>
      map2Validation(
        acc,
        f(item),
        (values, value) => [...values, value]
      ),
    valid<readonly B[]>([])
  );
}

function validatePositiveInt(
  text: string
): Validation<number> {
  const n = Number(text);

  if (
    text.trim() === "" ||
    !Number.isSafeInteger(n) ||
    n <= 0
  ) {
    return invalid<number>(["Invalid: " + text]);
  }

  return valid(n);
}

const checked = traverseValidation(
  ["15", "-2", "abc", "7"],
  validatePositiveInt
);

// checked = {
//   kind: "invalid",
//   errors: ["Invalid: -2", "Invalid: abc"]
// }
```

In this example, `validatePositiveInt` is called on **all** elements. Even after hitting the first error, later elements are still checked to gather any additional errors. The difference from a fail-fast `Option` implementation is a choice of **error-handling semantics**, not just syntax.

### 6.2. Collecting independent fields in a form

Beyond lists, `map2Validation` also helps combine independent valid values:

```ts
type UserInput = Readonly<{
  name: string;
  ageText: string;
}>;

type User = Readonly<{
  name: string;
  age: number;
}>;

function validateName(text: string): Validation<string> {
  const name = text.trim();
  return name.length > 0
    ? valid(name)
    : invalid<string>(["Name cannot be empty"]);
}

function validateUser(input: UserInput): Validation<User> {
  return map2Validation(
    validateName(input.name),
    validatePositiveInt(input.ageText),
    (name, age): User => ({ name, age })
  );
}

const user = validateUser({
  name: "   ",
  ageText: "-1"
});

// user.kind === "invalid"
// user.errors contains both the name error and the age error.
```

The two checks are **independent**, so they can run and merge errors via Applicative. If validating field B only makes sense after retrieving field A's result, the problem may require a dependent organization using `flatMap`/Monad.

> **Performance limit:** the snippets using `reduce` and `[...values, value]` prioritize explaining types and laws. For large lists, copying the result array on every step can push complexity to `O(n²)`; error lists also incur copying overhead. In production, a local builder or optimized data structure can be used, provided ordering, observable immutability, and error-merging contracts are preserved.

## 7. `Promise`: collecting asynchronous tasks

Another common problem is having a list of inputs and needing to call an asynchronous task for each element. In JavaScript/TypeScript, `Promise.all` can collect multiple Promises into a single Promise of a result list:

```ts
function traversePromise<A, B>(
  items: readonly A[],
  f: (item: A) => Promise<B>
): Promise<B[]> {
  return Promise.all(items.map(f));
}

async function fetchStatus(id: number): Promise<string> {
  // Illustrative example: an asynchronous task.
  return "Status-" + id;
}

async function loadStatuses(): Promise<string[]> {
  return traversePromise([101, 102, 103], fetchStatus);
}

// await loadStatuses() yields:
// ["Status-101", "Status-102", "Status-103"]
```

Looking at the types:

```text
number[] --map(fetchStatus)--> Promise<string>[]
                  |
                  | Promise.all / sequence
                  v
             Promise<string[]>
```

The `traversePromise` function above has the structure **`sequence(map(f, items))`**. This is a practical Promise-based realization of Applicative, though using Promises in JavaScript comes with runtime details that must be understood accurately.

### 7.1. When do tasks start?

A very common misconception is that `Promise.all` **is the command that starts all tasks**. With `items.map(f)`, `f` is **called synchronously** for each element as `map` iterates the array; if `f` issues a network request or launches a task, those activities usually start immediately when `f` is called.

```ts
function startJob(id: number): Promise<string> {
  console.log("Start " + id);
  return Promise.resolve("Done " + id);
}

const jobs = [1, 2, 3].map(startJob);
// Prints "Start 1", "Start 2", "Start 3".

const all = Promise.all(jobs);
// all is a Promise for the combined result; the jobs have already been created.
```

`Promise.all` **awaits and coordinates results**. It returns a Promise that fulfills when all elements fulfill; the result array is ordered by **input position**, even though the tasks may finish at different times.

### 7.2. Errors and task cancellation

If an input Promise rejects, `Promise.all` returns a Promise rejected with the first observed failure reason. Other tasks **are not automatically canceled** and may continue producing side effects. Therefore, "whole-group failure" in `Promise.all` does not mean the system automatically rolled back or aborted every request.

If you need to collect **all** success/failure outcomes, consider `Promise.allSettled`. However, it has a **different return type and context semantics**: each element carries its own fulfilled/rejected status, rather than one Promise rejecting the whole group on error. For rate-limited tasks, a concurrency limiter is needed; `Promise.all(items.map(f))` can launch too many operations at once.

### 7.3. Result order vs. side-effect order

`Promise.all` preserves the order of **result slots in the array**. It does not guarantee that requests, logs, data writes, or asynchronous callbacks occur in that order. If business requirements demand an execution order, explicit serialization must be designed. If tasks are independent, coordinating via `Promise.all` is typically simple and effective.

## 8. Array's Applicative: it is not always "pairing by position"

In earlier examples, `T` was usually an array and `F` was `Option`, `Validation`, or `Promise`. Yet **arrays themselves can also serve as an Applicative context**, viewing each array as a **set of possible choices**.

In that case:

```text
Array<Array<A>> → Array<Array<A>>
```

nothing can be concluded from the signature alone; one must specify **the Applicative rules of `F`**. With a **Cartesian product** array Applicative, `sequence` produces every combination picking one element from each sublist.

```ts
function sequenceChoices<A>(
  groups: readonly (readonly A[])[]
): A[][] {
  return groups.reduce<A[][]>(
    (combinations, options) =>
      combinations.flatMap(prefix =>
        options.map(value => [...prefix, value])
      ),
    [[]]
  );
}

const combinations = sequenceChoices([
  [1, 2],
  [10, 20]
]);

// [
//   [1, 10],
//   [1, 20],
//   [2, 10],
//   [2, 20]
// ]
```

Characteristics of this interpretation:

- If any inner choice list is empty, there are no complete combinations, so the result is `[]`.
- If the list of groups is empty, there is **one empty choice**: the result is `[[]]`.
- The number of combinations can grow very fast, equal to the product of the choice counts across groups.

Do not confuse this with pairing by matching index (*zip*). A structure like `ZipList` has a different Applicative definition, so what `sequence` means depends on **context `F` and its laws**, not merely the method name.

## 9. Laws and relationships that aid reasoning

In a lawful Applicative model, `traverse` and `sequence` are not two arbitrary algorithms. They must respect the interplay between structure, mapping, and context.

The two most practical relationships:

\[
\operatorname{sequence}=\operatorname{traverse}(\operatorname{id})
\]

\[
\operatorname{traverse}(f,xs)
=\operatorname{sequence}(\operatorname{map}(f,xs)).
\]

When `f` is just a pure function, we can construct an **Identity** Applicative to understand that traversing without adding effects preserves the structure:

\[
\operatorname{traverse}(\operatorname{pure},xs)
=\operatorname{pure}(xs).
\]

Here `pure` places a value into context `F`; the equation applies within appropriate Traversable/Applicative laws and under semantic equivalence. This is the intuition of **preserving structure when traversing with pure lifting**.

At a deeper formal level, a lawful `Traversable` must also respect **naturality** and **composition of Applicative contexts**. This ensures corresponding context transformations do not contradict one another when composing pipelines. This lesson focuses on usage and reading types; general proofs of those laws belong to advanced theory.

### 9.1. Traversal order is part of the design

For arrays, we typically expect left-to-right traversal. For tree-like structures, there can be multiple traversal orders (depth-first, breadth-first, etc.). If `F` carries observable effects or ordered accumulation rules, **traversal order** determines effect-combination order and can determine the order of errors in `Validation`.

Do not assume every type `T` has the same ordering as an array. A valid Traversable implementation must make clear how it visits the structure and preserves the corresponding laws.

### 9.2. `sequence` is not always reversible in every case

Converting `Array<Option<A>>` into `Option<Array<A>>` changes how the outcome is structured: if there is a `none`, information about `some` elements at other positions is no longer present in the `none` result. We **cannot** recover the exact original `Option` array from `none`.

Thus, "swapping layers" describes **type shape**, not a bidirectional inversion preserving all information. Each Applicative decides what information is kept, combined, or discarded.

## 10. Choosing `traverse` or `sequence` in real-world design

| Need | Input | Choice | Desired result |
|---|---|---|---|
| Validate a batch of numeric strings, fail if any string is invalid | `string[]` | `traverseOption(parse)` | `Option<number[]>` |
| Combine already-parsed results | `Option<number>[]` | `sequenceOption` | `Option<number[]>` |
| Validate a form, need to display all independent errors | Multiple raw fields | `map2Validation` / `traverseValidation` | `Validation<User>` or `Validation<User[]>` |
| Combine multiple asynchronous tasks | `Promise<A>[]` | `Promise.all` | `Promise<A[]>` |
| Create and combine async tasks from inputs | `A[]` and `A → Promise<B>` | `traversePromise` | `Promise<B[]>` |
| Enumerate all choice combinations | `A[][]` | `sequenceChoices` | Combinations `A[]` |

Before choosing, answer three questions: what structure is **T**, what context does **F** represent, and **by what policy does F combine multiple results**? For `Option`, the policy is all succeed; for `Validation`, it can accumulate errors; for `Promise.all`, results combine when all Promises fulfill; for choice arrays, it can be Cartesian product.

When implementing, also consider **data scale**, **purity**, **error representation**, **number of concurrent tasks**, **order to preserve**, and **resource lifecycle**. Code that matches the formula yet fires thousands of requests simultaneously or copies arrays in `O(n²)` can still be unsuitable for a production application.

## 11. Self-check exercises

**Question 1.** Distinguish the output types of `xs.map(f)` and `traverse(f, xs)` when `f: A → Option<B>` and `xs: Array<A>`.

**Question 2.** Evaluate `sequenceOption([some(1), some(2), some(3)])` and `sequenceOption([some(1), none<number>(), some(3)])`.

**Question 3.** Why does `traverseOption([] as string[], parsePositiveInt)` return `some([])` instead of `none`?

**Question 4.** Someone wants to display name, age, and email errors simultaneously on a form. Is fail-fast `Option` or error-accumulating `Validation` more suitable? What is the key condition regarding independence between validation steps?

**Question 5.** Does `Promise.all(inputs.map(startRequest))` start requests only when `Promise.all` is called? If one Promise rejects, are the other requests automatically canceled?

**Question 6.** Given `sequenceChoices([[1, 2], [3, 4]])`, write out all results. What is `sequenceChoices([])`?

**Question 7.** Use the formula `sequence = traverse(id)` to explain why `sequence` does not need a new parsing function when the input is already `Option<A>[]`.

<details>
<summary>Suggested answers</summary>

1. `map` produces `Array<Option<B>>`, while `traverse` produces `Option<Array<B>>`. The latter aggregates presence/absence across elements into a single overall result.
2. `some([1,2,3])` and `none`, respectively.
3. No element failed. The "success with an empty list" context is `pure([]) = some([])`.
4. `Validation` fits because it can combine all errors. The checks must be expressible independently so Applicative can combine them without choosing the next step based on a previous step's result.
5. No. `map(startRequest)` already calls the function on each element and can launch requests immediately. `Promise.all` does not automatically cancel other tasks when one Promise rejects.
6. `[[1,3],[1,4],[2,3],[2,4]]`. With zero choice groups, there is one empty combination: `[[]]`.
7. The input elements are already values in the `Option` context; `id` keeps each element unchanged so `traverse` only combines the contexts into one.

</details>

## Key takeaways

- **`map`:** `T<A> → T<B>` when applying a pure function `A → B`.
- **`traverse`:** turns `T<A>` into `F<T<B>>` by applying `A → F<B>` to each element and combining the contexts.
- **`sequence`:** turns `T<F<A>>` into `F<T<A>>`; can be viewed as `traverse(id)`.
- **Applicative** enables aggregating independent computations; `F` determines combination semantics: missing values, error accumulation, async waiting, or choice combinations.
- In real programs, consider **activation timing**, ordering, error cases, immutability, and processing cost to use `traverse`/`sequence` appropriately for the domain.
