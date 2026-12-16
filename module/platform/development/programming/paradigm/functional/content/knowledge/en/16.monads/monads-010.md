# The `Writer` Context for Accumulating Data Alongside a Result

In functional programming, a computation often needs to return a **primary result** together with **auxiliary information** generated during computation: explanatory logs, warnings, execution traces, or statistics. If every function had to print directly to the console, mutate an external log variable, or take an extra mutable logger object, it would be difficult to reason about purity and composition order. **`Writer`** solves this problem by treating auxiliary information as part of the **return value** as well.

This is an application of **Monad** in the `FUNCTIONAL_PROGRAMMING` module: combining pure functions, higher-order functions, and immutable data to model data-dependent processing steps while accumulating accompanying information without causing side effects at computation time.

After this lesson, you will be able to:

- Describe the `Writer<W, A>` structure and the role of `Monoid<W>`.
- Explain how `map`, `pure`, `flatMap`, and `tell` handle both the primary value and accumulated data.
- Implement a minimal `Writer` in TypeScript and compose a practical workflow.
- Distinguish `Writer` from side-effectful logging, `State`, `Reader`, and `Validation`.
- Recognize constraints regarding ordering, memory, error handling, and observability in real applications.

## 1. From Functions Returning One Value to Functions Returning a Value Pair

Consider an order pricing workflow: apply a discount, calculate tax, produce the final total. We want to know **the final amount** and **how each step was calculated**.

One functional style is to have each step return a pair:

```text
applyDiscount(250000)
  → (225000, ["Discounted 25000"])

calculateTax(225000)
  → (243000, ["Added tax 18000"])
```

When composing the two steps, we want the result:

```text
(243000, ["Discounted 25000", "Added tax 18000"])
```

The second computation uses the **value** from the first computation. Meanwhile, the log portion is **concatenated in execution order**. Repeating this manual pair-unpacking, function calling, and log concatenation at every step clutters the code. `Writer` encapsulates that exact operation.

```mermaid
flowchart LR
    I["250000"] --> A["Step 1: discount"]
    A -->|"225000"| B["Step 2: tax"]
    B -->|"243000"| C["Step 3: finalize"]
    A -. "discount log" .-> L["Combine accompanying data"]
    B -. "tax log" .-> L
    C -. "final log" .-> L
    C --> O["Final value"]
    L --> R["Ordered log list"]
```

Key point: the messages in the diagram are **data** inside the `Writer` result. They have not been printed to the screen, sent to a server, or saved to a database.

## 2. Structure of `Writer<W, A>`

Abstract model:

```text
Writer<W, A> = (value: A, output: W)
```

- `A` is the type of the primary result, such as an amount or an order object.
- `W` is the type of accompanying data, such as `string[]`, an event list, a set of warnings, or an operation count.
- `output` is often called the *log* or *written value*, though it does not have to be text strings.

To combine `Writer` results consistently, `W` must have a combining operation satisfying the **Monoid** laws:

| Property | Meaning for `W` | For an event list |
| --- | --- | --- |
| Identity element `empty` | Produces no auxiliary data | `[]` |
| Combining operation `concat(x, y)` | Combines data from two steps | Concatenate two lists |
| Associativity | `concat(concat(a,b),c) = concat(a,concat(b,c))` | Any grouping of list concatenation gives the same sequence |
| Identity | `concat(empty,w) = concat(w,empty) = w` | Concatenating with `[]` leaves the list unchanged |

Examples of suitable Monoids: lists with concatenation and `[]`; strings with concatenation and `""`; counts with addition and `0`; sets with union and the empty set. You must pick a **combining operation matching business semantics**: for numbers, addition and multiplication form two different Monoids when paired with their respective identity elements.

`concat(a, b) = concat(b, a)` is not required. When using a log list, **order matters**:

```text
["discount"] ++ ["tax"]
  = ["discount", "tax"]

["tax"] ++ ["discount"]
  = ["tax", "discount"]
```

Thus, `Writer` composes steps in an explicit order and preserves the order of accompanying entries.

## 3. Four Foundational Operations

### `pure` / `of`: Lifting a Value into `Writer`

```text
pure(a) = Writer(a, empty)
```

`pure` creates a primary value without generating auxiliary data. `empty` is the Monoid's identity element.

### `map`: Transforming the Primary Value

```text
map(Writer(a, w), f) = Writer(f(a), w)
```

`map` changes `value` while keeping `output` untouched. It reflects the **Functor** nature of `Writer`: we can apply a pure function to the value inside the context without manually unwrapping and re-wrapping.

### `flatMap` / `bind`: Chaining Dependent Steps

Suppose `f(a)` produces `Writer(b, w2)`. Then:

```text
flatMap(Writer(a, w1), f) = Writer(b, w1 <> w2)
```

`flatMap` passes `a` into `f` to compute further, then combines `w1` with `w2`. The symbol `<>` represents the Monoid's `concat`. This operation gives `Writer` its Monad behavior: **the next step can depend on the previous step's result**, while auxiliary information continues to be preserved.

### `tell`: Appending Accompanying Data

```text
tell(w) = Writer(undefined, w)
```

`tell` emits a value `W` into the `Writer` context without producing a significant business value (`void` in TypeScript). You can use `map` on the result of `tell` to attach a primary value, or use `flatMap` to insert `tell` into the middle of a processing chain. `tell` **does not directly call** `console.log` or write to files.

## 4. Implementing `Writer` Yourself in TypeScript

First, build the core independently of the specific auxiliary data type. Below is self-contained TypeScript code needing no functional programming library:

```ts
type Monoid<W> = Readonly<{
  empty: W;
  concat: (left: W, right: W) => W;
}>;

type Writer<W, A> = Readonly<{
  value: A;
  output: W;
}>;

const pure = <W, A>(M: Monoid<W>, value: A): Writer<W, A> => ({
  value,
  output: M.empty,
});

const mapWriter = <W, A, B>(
  current: Writer<W, A>,
  f: (value: A) => B,
): Writer<W, B> => ({
  value: f(current.value),
  output: current.output,
});

const flatMapWriter = <W, A, B>(
  current: Writer<W, A>,
  f: (value: A) => Writer<W, B>,
  M: Monoid<W>,
): Writer<W, B> => {
  const next = f(current.value);
  return {
    value: next.value,
    output: M.concat(current.output, next.output),
  };
};

const tell = <W>(output: W): Writer<W, void> => ({
  value: undefined,
  output,
});
```

All the functions above are pure: given the same arguments and pure input functions, they produce the same output. There is no shared log variable and no mutation of `current`. To preserve immutability in practice, `concat` must also return new data or use immutable data structures.

In real libraries, `Writer` may be represented as a pair, object, or other abstraction; what matters is that the **semantics** of `pure`, `map`, and `flatMap` are preserved.

## 5. Complete Example: Calculating Price and Tracing Each Step

The following example **reuses** the types and functions from Section 4. Suppose these are the rules of an illustrative system: orders from `200,000` VND receive a `10%` discount; simulated tax is `8%` on the discounted amount; each step rounds down to a whole VND. The input `subtotal` is pre-validated to be a non-negative integer. These rates are purely for the programming example, not real tax regulations.

```ts
type Stage = "discount" | "tax" | "total";

type LogEvent = Readonly<{
  stage: Stage;
  detail: string;
}>;

type Log = readonly LogEvent[];

const logMonoid: Monoid<Log> = {
  empty: [],
  concat: (left, right) => [...left, ...right],
};

// tell creates an event; mapWriter attaches the primary result to that event.
const record = <A>(
  value: A,
  stage: Stage,
  detail: string,
): Writer<Log, A> =>
  mapWriter(tell<Log>([{ stage, detail }]), () => value);

type Discounted = Readonly<{
  subtotal: number;
  discount: number;
}>;

type Bill = Readonly<{
  subtotal: number;
  discount: number;
  tax: number;
  total: number;
}>;

const discountStep = (subtotal: number): Writer<Log, Discounted> => {
  const discount = subtotal >= 200_000
    ? Math.floor(subtotal * 0.10)
    : 0;

  return record(
    { subtotal, discount },
    "discount",
    `Giảm giá: ${discount} đồng`,
  );
};

const taxStep = ({ subtotal, discount }: Discounted): Writer<Log, Bill> => {
  const taxable = subtotal - discount;
  const tax = Math.floor(taxable * 0.08);

  return record(
    { subtotal, discount, tax, total: taxable + tax },
    "tax",
    `Thuế trên ${taxable} đồng: ${tax} đồng`,
  );
};

const totalStep = (bill: Bill): Writer<Log, Bill> =>
  record(bill, "total", `Thanh toán: ${bill.total} đồng`);

const calculateBill = (subtotal: number): Writer<Log, Bill> => {
  const start = pure(logMonoid, subtotal);
  const discounted = flatMapWriter(start, discountStep, logMonoid);
  const taxed = flatMapWriter(discounted, taxStep, logMonoid);
  return flatMapWriter(taxed, totalStep, logMonoid);
};

const result = calculateBill(250_000);
console.log(result);
```

`result.value` holds the business data:

```json
{
  "subtotal": 250000,
  "discount": 25000,
  "tax": 18000,
  "total": 243000
}
```

`result.output` holds three events in order:

```json
[
  { "stage": "discount", "detail": "Giảm giá: 25000 đồng" },
  { "stage": "tax", "detail": "Thuế trên 225000 đồng: 18000 đồng" },
  { "stage": "total", "detail": "Thanh toán: 243000 đồng" }
]
```

We have built a flow where `taxStep` genuinely needs the **discounted result** from `discountStep`. Each step only constructs its own `Writer`; `flatMapWriter` handles accumulation. The `console.log` statement at the end is a **side effect at the program boundary** to observe the result, not part of the calculation functions.

Notice that the spread concatenation `[...]` allocates a new array. `readonly` in TypeScript helps prevent data mutation during type checking, yet does not freeze objects at runtime; callers must still avoid unsafe mutation from JavaScript.

## 6. Why Is `Writer` a Monad?

A Monad must satisfy three laws for `pure` and `flatMap`. For `Writer`, these laws rest directly on the Monoid laws of `W`:

| Law | Expression | Why it holds for `Writer` |
| --- | --- | --- |
| Left identity | `flatMap(pure(a), f) = f(a)` | `empty <> w = w` |
| Right identity | `flatMap(m, pure) = m` | `w <> empty = w` |
| Associativity | `flatMap(flatMap(m,f),g) = flatMap(m, x => flatMap(f(x),g))` | `(w1 <> w2) <> w3 = w1 <> (w2 <> w3)` |

The expressions are equal in both `value` and `output`, given that `pure` uses the proper Monoid of the same type `W` and the composed functions obey pure semantics. Consequently, we can **regroup processing steps** without altering the observable result.

Example with a log list:

```text
(["a"] ++ ["b"]) ++ ["c"]
  = ["a", "b", "c"]
  = ["a"] ++ (["b"] ++ ["c"])
```

Associativity **does not** permit swapping the positions of steps `f` and `g`. Swapping order can change both the auxiliary data and the primary value.

## 7. Accessing or Transforming Auxiliary Data

Beyond the basic operations, `Writer` commonly provides two more useful operations:

**`listen`** brings accumulated data into the *primary value* so a later step can read it, while keeping the original `output`:

```ts
const listen = <W, A>(current: Writer<W, A>): Writer<W, readonly [A, W]> => ({
  value: [current.value, current.output] as const,
  output: current.output,
});
```

For example, `listen(calculateBill(250_000)).value[1]` is the list of three events. `listen` does not duplicate logs in `output`: that list is simply also exposed in `value` for inspection.

**`censor`** transforms already-generated auxiliary data while preserving the primary value:

```ts
const censor = <W, A>(
  current: Writer<W, A>,
  rewrite: (output: W) => W,
): Writer<W, A> => ({
  value: current.value,
  output: rewrite(current.output),
});

const withoutTotalEvent = censor(
  calculateBill(250_000),
  (events) => events.filter((event) => event.stage !== "total"),
);
```

Now `withoutTotalEvent.value.total` is still `243000`, yet `withoutTotalEvent.output` contains only the discount and tax events. `censor` can serve to filter, normalize, or redact an event type before exporting data externally. If sensitive data would be generated, avoid putting it into logs in the first place; filtering at the end does not replace security controls.

## 8. Distinguishing `Writer` from Related Contexts

| Model | Characteristic | When to use |
| --- | --- | --- |
| `Writer<W, A>` | Returns `A` and accumulates `W` using a Monoid | Calculation traces, non-fatal warnings, accumulated metrics |
| `State<S, A>` | Flow **receives prior state**, produces next state and value | Stateful counters, parsers tracking position, state simulation |
| `Reader<R, A>` | Flow **reads shared environment** `R` | Configuration, read-only dependencies passed as values |
| `Either<E, A>` / `Result<E, A>` | Success or error; ordinary chaining typically stops on error | Steps that can fail and need branching |
| `Validation<E, A>` with accumulating Applicative | Combines errors from multiple independent checks | Form validation, multi-field config checking |

`Writer` and `Validation` share the keyword "accumulation" yet have **different purposes**. `Writer` keeps auxiliary data *even when the primary computation succeeds*; `Validation` represents *failing to produce a primary value* due to errors. `Writer` alone does not handle failures. If a step can fail, errors must be represented with an appropriate type or combined intentionally with another context, while also deciding whether outputs from steps before the failure are kept or discarded.

Another distinction: `Writer` is not equivalent to an operational logging service. `Writer` events are data testable with pure functions, whereas writing logs to files, servers, or monitoring systems is **I/O** performed separately at the program boundary. For critical audit data, durability, write failures, access control, and integrity must also be addressed.

## 9. Trade-offs in Practice

**Accumulation cost.** With `concat` defined as `[...left, ...right]`, every concatenation allocates a new array and copies existing logs. Many consecutive steps can lead to near-quadratic copying cost relative to event count. For a small workflow, this is readable and suitable. For large log volumes, use more efficient concatenation structures (such as difference lists, concat trees, or chunked lists) or choose a streaming writer at an outer layer.

**Memory retention.** `Writer` typically holds `output` in memory until returning the result. Do not use it to store every log line of an infinitely running process. When streaming output in real time is needed, an event stream or controlled I/O mechanism fits better.

**Responsibility boundary.** A pure `Writer` is very easy to test, yet on its own it does not guarantee events have been persisted or delivered. Printing or persisting `output` requires a separate step with proper error handling and access policies.

**Auxiliary data must be meaningful.** There is no need to record every intermediate state. Determine who will consume `output`, which ordering matters, which data fields are useful, and what level of detail is appropriate.

**Composition order.** A Monoid only requires associativity, not commutativity. Therefore, changing computation order can alter log order. Pay special attention to this when moving a sequential pipeline to concurrent execution.

## 10. Practice Exercises

**Exercise 1 — Tracing a temperature conversion workflow.** Create two functions `celsiusToFahrenheit` and `roundTemperature`, each returning `Writer<readonly string[], number>`. Use `flatMapWriter` to convert `25°C` to Fahrenheit and then round to an integer. Expected result is `77` with two messages in processing order. Prepend a `pure` step at the start and explain why `output` does not change.

**Exercise 2 — Changing the accumulation type.** Replace `Log` with a step counter `number`, using the addition Monoid with `empty = 0`. Each step returns `output = 1`. After three steps, `output` must be `3`. The primary problem result stays unchanged. This shows `W` need not be a list of messages.

**Exercise 3 — Checking associativity.** Create three pure functions that respectively add `2`, multiply by `3`, and subtract `1`, each returning a log entry. Compare both parenthesizations of three `flatMapWriter` calls. Both the primary result and log order must match, whereas **swapping the order** of addition and multiplication changes the value.

**Self-check question:** If `Writer(10, ["a"])` is chained with a function returning `Writer(20, ["b", "c"])`, what is the result? **Answer:** `Writer(20, ["a", "b", "c"])`; `flatMap` takes the new primary value from the later step and concatenates `W` from both steps.

`Writer` illustrates an important principle of functional thinking: many needs that appear to require side effects can actually **be described with pure data**. Through the `Writer<W, A>` structure and Monoid combination, we preserve both the result and accompanying information when composing dependent steps, then deliberately handle I/O only where truly needed.
