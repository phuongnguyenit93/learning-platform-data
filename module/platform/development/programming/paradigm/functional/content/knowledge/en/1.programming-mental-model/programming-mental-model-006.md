# Relationships Between Functional, Declarative, and Object-Oriented Programming

## Learning Objectives

After this lesson, the learner can:

- Distinguish **declarative**, **imperative**, **functional programming (FP)**, and **object-oriented programming (OOP)** according to the exact question each concept addresses.
- Recognize code snippets that are simultaneously declarative, use FP techniques, or combine FP with OOP.
- Identify side effects, mutable state, immutability boundaries, and ways to structure code for easy reasoning and testing.
- Choose how to combine styles in a real-world software design scenario and explain the trade-offs.

## 1. Three Concepts That Do Not Sit on the Same Axis

Functional programming is a **programming paradigm** that places emphasis on transforming values with functions, especially **pure functions**, **immutable data**, higher-order functions, and function composition. It is a way of reasoning about programs: given the same inputs, a pure function always yields the same observable result and produces no side effects.

Declarative programming is a **way of describing a solution**: stating the desired result or relationship and letting the library, compiler, or runtime decide many of the execution steps. Its common counterpart is the imperative style, where the author specifies the steps and state mutations explicitly.

Object-oriented programming is a **way of organizing software** around objects that have identity, data/state, and operations or interfaces. Encapsulation, polymorphism, and method-based communication are key mechanisms; inheritance is a design choice, not a requirement for every program to be considered OOP.

| Perspective | Core Question | Typical Tools | What Cannot Be Inferred from the Label Alone |
| --- | --- | --- | --- |
| Imperative | *Which steps are executed, in what order?* | Loops, variable assignments, conditional branches | Having local variables does not mean having external side effects |
| Declarative | *What result or relationship is desired?* | SQL, expressions, queries, transformation pipelines, declarative UIs | Declarative syntax does not guarantee purity or immutability |
| FP | *Can we reason in terms of value transformations and function composition?* | Pure functions, immutable data, `map`, `filter`, `reduce`, composition | Does not require every operation to be a short expression or use recursion |
| OOP | *How are data, responsibilities, and behavior encapsulated into objects?* | Classes, objects, interfaces, methods, polymorphism | A class does not have to hold mutable state or cause side effects |

Because they answer different questions, **declarative style and FP often go together yet are not identical; FP and OOP are not mutually exclusive either**. A single program can easily use classes to organize system boundaries, pure functions for calculations, and declarative queries to fetch data.

```mermaid
flowchart TD
    A["Designing a program"] --> B["Expressing the solution"]
    A --> C["Organizing data and behavior"]
    B --> D["Imperative: specify steps"]
    B --> E["Declarative: specify desired result"]
    C --> F["FP: functions and values"]
    C --> G["OOP: objects and interfaces"]
    E -. "often paired with" .-> F
    F -. "can be combined with" .-> G
```

## 2. The Same Problem Viewed Through Multiple Styles

Consider a shopping cart quote feature: each line has a unit price and quantity; loyalty members receive a 10% discount on the merchandise subtotal, rounded down to the nearest VND. The example uses **integer Vietnamese Dong** to avoid floating-point representation issues; real financial systems also require explicit specifications for currency, value limits, and rounding rules.

```ts
type Line = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type CartData = Readonly<{
  lines: readonly Line[];
  loyaltyMember: boolean;
}>;

type Quote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

const cart: CartData = {
  lines: [
    { sku: "BOOK", unitPriceVnd: 120_000, quantity: 2 },
    { sku: "PEN", unitPriceVnd: 10_000, quantity: 3 },
  ],
  loyaltyMember: true,
};
// Pre-discount total: 270_000; discount: 27_000; total due: 243_000.
```

### 2.1. Imperative-Leaning Style

```ts
function quoteImperative(input: CartData): Quote {
  let subtotalVnd = 0;

  for (const line of input.lines) {
    subtotalVnd += line.unitPriceVnd * line.quantity;
  }

  const discountVnd = input.loyaltyMember
    ? Math.floor(subtotalVnd / 10)
    : 0;

  return {
    subtotalVnd,
    discountVnd,
    totalVnd: subtotalVnd - discountVnd,
  };
}
```

This code clearly describes the accumulation operation and uses the local variable `subtotalVnd`. **It is still a pure function** under the assumption that inputs are valid values: it does not overwrite `input`, accesses no external state, and returns the same result for the same input. Therefore, *imperative* should not be equated with *impure*.

### 2.2. Declarative FP-Oriented Style

```ts
const lineTotal = (line: Line): number =>
  line.unitPriceVnd * line.quantity;

const sum = (values: readonly number[]): number =>
  values.reduce((total, value) => total + value, 0);

function quoteFunctional(input: CartData): Quote {
  const subtotalVnd = sum(input.lines.map(lineTotal));
  const discountVnd = input.loyaltyMember
    ? Math.floor(subtotalVnd / 10)
    : 0;

  return {
    subtotalVnd,
    discountVnd,
    totalVnd: subtotalVnd - discountVnd,
  };
}

quoteFunctional(cart);
// { subtotalVnd: 270000, discountVnd: 27000, totalVnd: 243000 }
```

The reader sees the transformations: **turn each line into a line amount** with `map`, then **sum the line amounts** with `reduce`. `lineTotal`, `sum`, and `quoteFunctional` can be tested independently without a database or system clock. `map` and `reduce` are **higher-order functions** because they take other functions as arguments. We can combine these small steps into a larger computation, i.e., **composition**.

Using `map` does not automatically make code pure: a callback that logs, updates a global variable, or mutates input elements still has side effects. Conversely, the pure loop in the previous example is completely valid in an FP-oriented design when it makes code easier to understand.

### 2.3. Object-Oriented Organization

```ts
class Cart {
  constructor(private readonly data: CartData) {}

  quote(): Quote {
    return quoteFunctional(this.data);
  }

  withLine(newLine: Line): Cart {
    return new Cart({
      ...this.data,
      lines: [...this.data.lines, newLine],
    });
  }
}

const original = new Cart(cart);
const expanded = original.withLine({
  sku: "ERASER",
  unitPriceVnd: 5_000,
  quantity: 1,
});

original.quote().totalVnd; // 243000
expanded.quote().totalVnd; // 247500
```

Here, the `Cart` class encapsulates data and provides clearly named behavior. The `quote()` method **delegates to a pure function**; `withLine()` **returns a new object** instead of mutating the old cart. This is an example of OOP applying FP principles.

TypeScript's `readonly` provides compile-time checking; it does not freeze objects at runtime and does not fully guard against mutable references held externally. If runtime immutability guarantees are needed, you must control references, copy at boundaries, or use appropriate immutable data structures.

### 2.4. What Is Actually Different?

All three ways of writing can produce the same result and the same business rules. The difference lies in **what the reader focuses on**: the accumulation sequence, the data transformations, or an object's interface. That is a choice of expression and organization, not three algorithms yielding three different answers.

## 3. Why Does FP Often Feel Declarative?

In the `map`-then-`reduce` example, we describe *what each element transforms into* and *how values are aggregated*. Traversal details are handled by the library. Removing explicit control-flow steps brings the code closer to a declarative style.

```ts
type User = Readonly<{ name: string; active: boolean }>;

const activeNames = (users: readonly User[]): string[] =>
  users.filter((user) => user.active)
       .map((user) => user.name);
```

Yet declarative programming is **broader than** FP:

```sql
SELECT customer_id, SUM(amount_vnd) AS total_vnd
FROM payments
WHERE state = 'completed'
GROUP BY customer_id;
```

An SQL query describes the output relationship; the query optimizer chooses the execution plan. This is declarative programming, yet querying an external database still depends on database state. The declarativeness of the query does not make the entire data-reading operation a pure function.

Similarly, a UI library may let you write interfaces as a function of state, yet sending network requests, reading the clock, or mutating the DOM still need to be handled as interactions with the outside world. **Declarative style describes the structure of the solution; purity describes predictability of behavior and absence of side effects.**

## 4. FP and OOP Cooperate at the Side-Effect Boundary

Real systems cannot avoid all side effects: they must read data, persist orders, send notifications, and call APIs. FP is useful for separating **business decisions** from **performing interactions**. OOP can provide the interfaces and objects responsible for those interactions.

```ts
interface OrderStore {
  load(orderId: string): Promise<CartData>;
}

interface QuoteStore {
  save(orderId: string, quote: Quote): Promise<void>;
}

class CheckoutUseCase {
  constructor(
    private readonly orders: OrderStore,
    private readonly quotes: QuoteStore,
  ) {}

  async execute(orderId: string): Promise<Quote> {
    const input = await this.orders.load(orderId);   // I/O
    const result = quoteFunctional(input);            // Pure computation
    await this.quotes.save(orderId, result);          // I/O
    return result;
  }
}
```

`CheckoutUseCase` is an object coordinating dependencies via interfaces (an OOP choice). `quoteFunctional` accepts pure data and returns a pure value (an FP choice). The order of I/O tasks is still explicitly stated using `await` (imperative in nature). All three coexist within one feature.

This pattern is often called **functional core, imperative shell**: the core computes rules and the shell fetches data and orchestrates side effects. It is a useful design pattern, not a decree that the entire application must be written in a single style.

Some signs for spotting side effects or contextual dependencies:

- Reading/writing global variables, mutating input objects, or using mutable state shared across multiple calls.
- Making network calls, reading/writing files or databases, logging, emitting notifications.
- Reading `Date.now()` or `Math.random()` directly inside a computation that needs reproducible results.

When a rule depends on time, we can **pass time in as data**:

```ts
// Time is obtained at the system boundary.
const isExpired = (expiresAtMs: number, nowMs: number): boolean =>
  nowMs >= expiresAtMs;

isExpired(1_800_000_000_000, 1_800_000_000_001); // true
```

Thus the `isExpired` decision does not read the clock itself and is easy to test at specific timestamps. Persisting or sending the result still belongs to the orchestration layer.

## 5. FP Concepts That Broaden Design Perspective

The following concepts relate to thinking in terms of values and transformations, though they are not prerequisites for a program to combine FP, declarative style, and OOP.

**Higher-order functions and composition.** Functions can be passed as data and chained into pipelines. We can use `map` to transform, `filter` to select, and `reduce` to aggregate. Do not turn a long chain into a goal in itself: extracting named intermediate variables often expresses rules more clearly.

**Recursion.** For recursive structures like trees, defining a function via a base case and subproblems is often more natural than many nested loops. However, in JavaScript/TypeScript, deep recursion can overflow the stack; a loop or explicit stack is sometimes safer. FP does not mean banning loops.

**Lazy evaluation.** Expressions are evaluated only when needed. For example, a JavaScript generator can produce values on demand:

```ts
function* sequence(): Generator<number> {
  let n = 1;
  while (true) yield n++;
}

const values = sequence();
values.next().value; // 1
values.next().value; // 2
```

A generator maintains internal iteration state yet produces values only when requested. Standard JavaScript `Array.map()`, by contrast, is **eager**, creating a result array immediately. Using an API that looks FP does not guarantee the entire system is lazily evaluated.

**Functor and Monad.** These are abstractions for transforming or chaining computations inside a *context* such as `Option` (having or not having a value). For `Option<A>`, `map` takes `A -> B` and returns `Option<B>`; `flatMap` takes `A -> Option<B>` and returns `Option<B>`, avoiding nested results like `Option<Option<B>>` when chaining steps that may fail.

```ts
type Option<T> =
  | { readonly kind: "some"; readonly value: T }
  | { readonly kind: "none" };

function mapOption<A, B>(o: Option<A>, f: (x: A) => B): Option<B> {
  return o.kind === "some"
    ? { kind: "some", value: f(o.value) }
    : { kind: "none" };
}

function flatMapOption<A, B>(
  o: Option<A>,
  f: (x: A) => Option<B>,
): Option<B> {
  return o.kind === "some" ? f(o.value) : { kind: "none" };
}
```

In practice, these abstractions must also satisfy the corresponding **composition laws**; merely having methods named `map` or `flatMap` is not enough to prove a data type is a valid Functor or Monad. The point here is to see that combining transformations can be described systematically, rather than slapping the "FP" label on any code that uses callbacks.

## 6. Trade-offs When Choosing How to Combine Styles

| Situation | Typically Suitable Choice | Points to Consider |
| --- | --- | --- |
| Pricing, authorization, validation rules | Pure functions taking explicit data | Specify inputs, failure cases, and rounding rules clearly |
| Load, save, notify workflows | Services/use cases with interfaces or orchestration functions | Side effects, execution order, transactions, retries, and I/O errors |
| Models with lifecycle, identity, and dedicated behavior | Objects encapsulating state and responsibilities | Avoid hidden state that is hard to test, especially shared state |
| Transforming a dataset | `map`/`filter`/`reduce` or declarative queries | Multi-pass pipelines can cost memory; benchmark before optimizing |
| Large datasets or unbounded streams | Iterators, generators, or appropriate stream APIs | Resource management, evaluation order, and error handling |
| Tree structures, nested expressions | Recursion or tree-traversal algorithms | Stack depth, readability, and allocation cost |

Two camps are often contrasted as **data + functions** and **objects + methods**. In practice, you can use immutable data at module boundaries, pure functions for decisions, and objects/interfaces for dependencies with lifecycles. The right combination depends on the problem type, team maintainability, and performance constraints.

Do not optimize for line count or degree of "FP purity". A pipeline creating multiple intermediate arrays can be clear yet allocation-heavy; a plain loop may be faster and easier to understand. Conversely, hidden state across multiple objects mutating the same data makes reasoning over time harder. **Measure** when performance is genuinely an issue and **isolate side effects** when correctness is the priority.

## 7. Common Misconceptions

1. **"Declarative means FP."** False: SQL is an example of declarative programming yet interacts with external data; FP focuses additionally on transformations and reasoning about side effects.
2. **"Having classes means you cannot use FP."** False: methods can call pure functions, return immutable objects, and use function composition.
3. **"Anything using `map`/`reduce` has no side effects."** False: callbacks can still log, mutate state, or call APIs.
4. **"Using a loop violates FP."** False: local variables inside a pure function do not necessarily alter externally observable behavior.
5. **"`readonly` guarantees absolute immutability."** False: in TypeScript, `readonly` mainly applies at compile time; shared references can allow mutations at runtime.
6. **"FP means performing no I/O."** False: applications need I/O; the design problem is representing, controlling, and isolating it so decision logic can be tested independently.

## 8. Self-Check Questions

1. Can a TypeScript function using a `for` loop and a local accumulator variable—without touching external data—be a pure function? Why or why not?
2. Why is an SQL query considered declarative while reading query results is not necessarily pure?
3. In the `CheckoutUseCase` example, which parts belong to OOP organization, which to FP computation, and which have side effects?
4. If `Cart.withLine()` directly mutates the `lines` array passed in from outside, what risks arise? How should data boundaries be controlled?
5. When is a loop more suitable than a `map`/`filter` pipeline? When is a generator more useful than an eagerly evaluated array?

**Key takeaway:** Declarative style is about how results are described; FP is about functions, values, and reasoning about effects; OOP is about encapsulating and coordinating responsibilities. Good design can use all three so code is expressive, has clear side-effect boundaries, and is easy to test.
