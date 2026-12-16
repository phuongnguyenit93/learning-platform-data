# Evaluating Maintainability When Team Members Have Varying Familiarity with Functional Programming

## Learning Objectives

A system can use **pure functions**, **immutable data**, `map`/`filter`/`reduce`, composition, `Option`/`Result`, and abstractions such as Functor or Monad to reduce side effects and make data flow easier to reason about. However, **maintainability is not a property of code alone**: it also depends on **the people who will read, modify, debug, test, and operate that code**.

In a team with developers new to functional programming, developers seasoned in OOP Java/TypeScript, and developers who have used FP for years, an expression like `pipe(map(...), chain(...))` feels natural to one person while making on-call incident debugging difficult for another. Conversely, a hundred-line procedure mixing mutable state and I/O into business rules can be hard to maintain for all three.

The challenge is not picking sides between “functional” and “imperative”, but **evaluating the costs of comprehension, change, testing, and operations for a specific team at a specific point in time**.

After this lesson, you will be able to:

1. Distinguish **readability**, **understandability**, **modifiability**, **debuggability**, **testability**, and **operability**.
2. Explain why familiarity with `map`/`flatMap`, higher-order functions, lazy evaluation, Functor/Monad, and generic types affects maintenance costs.
3. Recognize the benefits of pure functions, immutable data, and explicit data flow **without treating them as automatic guarantees**.
4. Compare imperative code, functional transformation chains, and hybrid styles on **the same business requirement**.
5. Choose **function names, data types, effect boundaries, and observation points** that help the team debug faster.
6. Build a weighted evaluation rubric tailored to project needs and treat scores as **hypotheses to verify**, not absolute truth.
7. Design small experiments measuring **comprehension/change time**, introduced bugs, help requests, and incident stability.
8. Plan onboarding, code review, documentation, and incremental adoption without relying on a single “FP expert”.
9. Know when to keep a simple loop, when to use `map`/`filter`, and when stronger abstractions genuinely pay off.
10. Tie code-style decisions to **long-term maintainability**, not mere line count or author preference.

> Examples mainly use **TypeScript in strict mode** to illustrate language patterns; similar principles apply to Java, Kotlin, C#, and other ecosystems. `Option`/`Result`/`flatMap` snippets illustrate design choices only; TypeScript has no standard `Either` or Monad in its core library. No real survey figures are assumed for your team.

## 1. Defining Maintainability in Terms of Real Work

A practical definition:

> Code is maintainable when the team can **accurately understand current behavior, adapt to new requirements, find and fix defects, verify against regressions, and operate safely** at acceptable cost.

Do not reduce everything to “the code looks clean”.

| Aspect | Maintenance question | Observable signal |
| --- | --- | --- |
| Comprehension | Can someone who didn't write it grasp business rules? | Can explain input → output |
| Navigation | Can you locate where a rule is applied? | Few unnecessary file jumps |
| Changeability | How many places change for a new rule? | Diff scope and tests affected |
| Debuggability | Is reproducing and isolating bugs easy? | Clear inputs, intermediate values, errors |
| Testability | Can rules be verified without heavy infrastructure? | Unit tests with independent oracles |
| Operability | Are failures visible in production? | Logs/traces at I/O boundaries, runbooks |
| Onboarding | How do new members reach safe editing speed? | Feedback-driven practice, no guesswork |
| Bus factor | How many people can review and modify the core? | No single-person bottleneck |

These signals can be roughly measured in an experiment, yet **must not become absolute metrics**. For example, the number of files opened also depends on IDE support and module layout; bug-fix time depends on bug difficulty.

### 1.1. Do not equate maintainability with line count

```ts
const result = pipe(data, M(F), C(G), R(H));
```

A single line can hide multiple unexplained layers of abstraction. By contrast:

```ts
const validated = validateOrder(order);
if (!validated.ok) return validated;

const priced = calculatePrice(validated.value);
return applyShipping(priced);
```

Three named steps can make business flow much clearer, even though they take more lines.

### 1.2. Optimize for the next reader

Someone editing the code six months later may not remember why `chain` is there, why `traverse` is needed, or when a callback runs. Maintainable code should carry **enough information to reconstruct design decisions**, rather than demanding readers memorize a specialized vocabulary.

## 2. FP Familiarity Is Not a Binary Label

You cannot simply split a team into “knows FP” and “does not know FP”. Familiarity spans multiple dimensions:

| Capability | Beginner | Practitioner | Advanced |
| --- | --- | --- | --- |
| Pure functions | Knows the concept | Separates core from I/O | Analyzes indirect effects |
| Immutability | Avoids mutating inputs | Handles aliasing and nested updates | Designs structural sharing |
| Higher-order functions | Uses `map`/`filter` | Composes clear callbacks | Designs general combinators |
| Error modeling | Uses exceptions/nullables | Uses `Result`, `Option` | Composes typed errors |
| Functor/Monad | Not needed yet | Understands `map`/`flatMap` | Reasons with laws and designs APIs |
| Debugging FP | Reads small pipelines | Places useful observation points | Debugs deep lazy/async/combinator flows |

This is a **skill description matrix**, not a ranking of human worth. Someone strong in systems design, transactions, or security may rarely use Monad terminology; someone fluent in Monads may not yet understand the business domain.

### 2.1. Familiarity gaps raise concept-translation costs

The author thinks:

```text
chain = compose a contextual computation
```

A newcomer may have to look up:

```text
What is chain?
How does it differ from map?
Is the context Promise, Optional, or Result here?
When does the error branch short-circuit?
When does the callback execute?
```

This cost can be worthwhile if the abstraction solves a problem recurring many times. Yet if it merely replaces a simple `if` with hard-to-find helpers, learning costs outweigh benefits.

### 2.2. Consider two costs simultaneously

- **Immediate cost:** reading, learning, reviewing, and fixing bugs today.
- **Long-term cost:** extending rules, preventing mutable-state bugs, regression testing, and maintaining over years.

Do not pick a solution merely because it feels familiar for one week; likewise, do not pick one because “someday we will probably need a Monad” without concrete demand.

## 3. Through Which Mechanisms Does FP Aid Maintainability?

There are sound engineering benefits:

1. **Pure functions** confine output causes to inputs, simplifying bug reproduction and tests free of databases/clocks.
2. **Immutable values** reduce the chance one branch mutates data another branch relies on; state history interferes less.
3. **Explicit data flow** makes inputs, transformations, and outputs clearer.
4. **Typed errors** like `Result<T,E>` make failure paths explicit instead of swallowing exceptions or returning ambiguous `null`.
5. **Composition** connects independent steps with small contracts and dedicated tests.
6. **Algebraic laws** support reasoning about `map`, `reduce`, `flatMap`, or Collectors when preconditions hold.
7. **Functional core – imperative shell** separates business decisions from I/O execution.

Yet benefits **depend on actual implementation**. If a callback inside `map` mutates global state, if “readonly” values point to mutable objects, or if `Result` is constantly wrapped and unwrapped, those benefits do not materialize.

### 3.1. Functional-looking code is not necessarily pure

```ts
const audit: string[] = [];

const totals = orders.map(order => {
  audit.push(order.id);
  return calculateTotal(order);
});
```

Here `map` produces a side effect on `audit`. Readers may expect a pure pipeline while in reality they must reason about callback ordering and invocation counts.

### 3.2. The biggest win is not always syntax

If a loop uses strictly local variables, leaves inputs untouched, and returns deterministic values, it can still be an **easily testable pure core**. You do not have to rewrite every loop into a `reduce` chain to gain FP's benefits.

## 4. When Can FP Style Make Maintenance Harder?

At least six sources of cost exist:

- **Premature abstraction:** a single-step rule wrapped in generic helpers.
- **Excessive point-free style:** parameter names vanish, making it hard to tell what flows where.
- **Complex generic types:** long type errors hard for newer teammates to decode.
- **Many context layers:** `Option<Result<Promise<T>>>` or nested `flatMap` chains hard to trace without clear contracts.
- **Lazy/async execution:** callbacks run far away in space and time from pipeline declaration.
- **Missing observation points:** long pipelines hide which step produced bad data.

None of this means those techniques are inherently bad. They pay off **when enough problems share the same shape** and the team has proper documentation, tooling, and shared understanding.

### 4.1. Brevity does not equal debuggability

```ts
const total = entries
  .filter(e => e.active)
  .map(e => e.priceCents * e.quantity)
  .reduce((a, b) => a + b, 0);
```

This is short, familiar to most teams, and works well for small clean datasets.

Yet when failures arise from negative prices, `NaN`, invalid quantities, or overflow, you may need **semantic validation** and named steps rather than cramming everything into one pipeline.

### 4.2. Unfamiliarity does not equal poor quality

A teammate seeing `flatMap` for the first time may find it unfamiliar initially. That **does not prove** `flatMap` is bad design; teaching one small concept and applying it consistently may clarify the whole codebase. Evaluation must weigh **learning cost** against **post-learning payoff**.

## 5. Comparing Three Ways to Express the Same Rule

Suppose we need the subtotal of valid order lines without mutating input. For simplicity, lines are already validated:

```ts
type Line = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

const items: readonly Line[] = [
  { sku: "BOOK", unitPriceCents: 12_000, quantity: 2 },
  { sku: "PEN", unitPriceCents: 6_000, quantity: 1 }
];
```

Expected result: `30_000` cents.

### 5.1. Approach A: pure loop, clear names

```ts
function subtotalWithLoop(lines: readonly Line[]): number {
  let total = 0;

  for (const line of lines) {
    total += line.unitPriceCents * line.quantity;
  }

  return total;
}
```

Pros: easy to place breakpoints on individual lines, minimal abstraction, familiar across backgrounds. Cons: with many repeated transformations, bodies can grow long; developers must take care not to mutate inputs.

### 5.2. Approach B: explicit pipeline

```ts
function subtotalWithPipeline(lines: readonly Line[]): number {
  return lines
    .map(line => line.unitPriceCents * line.quantity)
    .reduce((total, amount) => total + amount, 0);
}
```

Pros: clarifies “turn each line into an amount → sum into total”, very idiomatic in TypeScript/JavaScript. Cons: may allocate intermediate collections, and heavily branched business rules need splitting.

### 5.3. Approach C: named domain functions composed together

```ts
function lineTotal(line: Line): number {
  return line.unitPriceCents * line.quantity;
}

function sumMoney(values: readonly number[]): number {
  return values.reduce((total, value) => total + value, 0);
}

function subtotalNamed(lines: readonly Line[]): number {
  const lineAmounts = lines.map(lineTotal);
  return sumMoney(lineAmounts);
}
```

Pros: `lineTotal` can be tested and reused independently; breakpoints and stack traces identify business steps. Cons: for a single-use calculation, extra helpers may not pay off; over-splitting scatters logic across files.

### 5.4. All three can be pure

What needs verifying is **same inputs, same outputs, no external mutation**, not the count of `map` vs. `for`.

Maintainability comparisons should ask participants to **explain, modify, and debug** all three against the same specification, rather than asking which syntax they prefer at a glance.

## 6. Balancing “Enough Detail” and “Enough Abstraction”

An expression like:

```ts
const payable = pipe(order, validate, price, discount, shipping);
```

can be clear if the team already agrees on:

- What type `validate` returns and how errors propagate?
- Do `price` and `discount` operate pre-tax or post-tax?
- Does `shipping` accept `Quote` or `Order`?
- Is `pipe` synchronous function composition, async, or `Result`-aware?

Without shared agreement, short names alone do not convey the contract.

### 6.1. Name after **business decisions**

Prefer:

```text
calculateSubtotal
applyDiscount
calculateShippingFromNet
validateLineItem
buildPaymentDecision
```

over context-free abstract names:

```text
doIt
transform3
f
h
runStep
```

`map` is fine vocabulary when genuinely mapping over containers; you do not need to rename every `map` to “convertData”, yet domain helpers around it should state clear intent.

### 6.2. A helper earns its keep when it achieves at least one goal

- Expresses **a named rule** from the specification.
- Is reused with identical semantics in multiple places.
- Makes error/test conditions easier to verify.
- Provides a clean boundary for breakpoints or observation.
- Reduces how many concepts must be held in working memory at once.

There is no rule like “every function at most 5 lines”. Judge by **comprehension and change benefit**, not mechanical line limits.

### 6.3. Mathematical notation can be accurate yet lack context

`f ∘ g` expresses composition concisely; a `compose` utility can work well for teams fluent in it. Yet business code should make clear **which step `g` is and which step `f` is**, especially when right-to-left execution order trips up newcomers.

## 7. Clear Data Types Bridge Familiarity Gaps

FP becomes much more readable when each step has **easy-to-inspect input/output types**.

Example:

```ts
type Currency = "USD" | "VND";

type Money = Readonly<{
  minorUnits: number;
  currency: Currency;
}>;

type Invoice = Readonly<{
  id: string;
  lines: readonly Line[];
}>;

type Quote = Readonly<{
  invoiceId: string;
  subtotalCents: number;
  payableCents: number;
}>;
```

TypeScript uses structural typing; adding a `Money` type alias does not automatically prevent adding amounts of different currencies. If the domain requires stronger guarantees, add runtime validation functions or appropriate branded types.

### 7.1. Avoid `any` parameters/returns that hide complexity

```ts
function compute(x: any): any {
  return x;
}
```

It looks simple yet pushes contract discovery onto runtime failures. A clearly typed function:

```ts
function calculateSubtotal(
  lines: readonly Line[]
): number {
  return lines.reduce(
    (total, line) =>
      total + line.unitPriceCents * line.quantity,
    0
  );
}
```

shows reviewers the input and output domains right away. Production code must still add validation and overflow checks per currency rules.

### 7.2. Keep generics at the necessary level

A generic helper:

```ts
function mapValues<T, U>(
  values: readonly T[],
  transform: (value: T) => U
): U[] {
  return values.map(transform);
}
```

is easy to understand, yet **there is no need to re-wrap `Array.map`** unless it adds invariants, a logging boundary, API conventions, or meaningful reuse. A pass-through generic wrapper merely forces readers to jump to another file for zero new information.

### 7.3. Do not force everyone to learn higher-kinded types just to adjust shipping fees

A specialized FP library may need HKT encodings to type generic Functors/Monads. If daily work is adding a shipping rule, expose a **simple domain API** over library abstractions.

That lets newcomers work comfortably at the `calculateShippingFromNet` layer while library maintainers maintain generic combinators underneath.

## 8. Typed Errors: Maintainable When Branches Are Clear, Hard When Over-Layered

A simple `Result` type:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type PricingError =
  | Readonly<{ code: "INVALID_QUANTITY"; sku: string }>
  | Readonly<{ code: "INVALID_PRICE"; sku: string }>
  | Readonly<{ code: "OVERFLOW" }>;
```

When outcomes use discriminated unions, readers immediately see **which failure branches exist** and get compiler narrowing support.

### 8.1. Prefer visible error branches for teammates unfamiliar with combinators

```ts
function quoteOrError(order: Order): Result<Quote, PricingError> {
  const checked = validateOrder(order);

  if (!checked.ok) {
    return { ok: false, error: checked.error };
  }

  return calculateQuote(checked.value);
}
```

Though a few lines longer than a `chain` expression, it clearly reads “validate first, price second”. That can serve as a **great maintenance interface** for a mixed-experience team.

### 8.2. When does `flatMap` help?

When multiple steps share the shape:

```text
A → Result<B, E>
B → Result<C, E>
C → Result<D, E>
```

`flatMap` removes repetitive `if (!result.ok)` boilerplate. If the team knows the error-propagation rule and shares one library convention, code becomes **less bug-prone and easier to modify**.

Still, never invent a custom generic combinator suite for a single two-step business function. **Reuse frequency and team familiarity** must inform the choice.

### 8.3. Watch out for unmodeled errors

`Result<Quote, PricingError>` does not automatically cover:

- Database connection loss in the application shell.
- Service call timeouts.
- Coding bugs such as unexpected null dereferences.
- Adapter serialization failures.

Wrapping everything into `PricingError` destroys debuggability. Separate **domain errors** from **infrastructure failures**, both in types and in observability.

## 9. Meaningful Observation Points: Debugging Pipelines Without Breaking Purity

A long pipeline:

```ts
const result = input
  .filter(isEligible)
  .map(calculateNet)
  .filter(isPositive)
  .reduce(sum, 0);
```

When the sum is wrong, newcomers may have to open multiple callbacks to find the bug. You can split into named steps:

```ts
const eligibleOrders = input.filter(isEligible);
const netAmounts = eligibleOrders.map(calculateNet);
const positiveAmounts = netAmounts.filter(isPositive);
const totalNet = positiveAmounts.reduce(sum, 0);
```

Both versions yield identical results if callbacks are pure and semantics match. The second version lets you:

- Place a breakpoint right after validation/filtering.
- Inspect each intermediate collection's length.
- Pinpoint which step introduces wrong data.
- Read **variable names reflecting business states**.

In exchange, it creates/retains intermediate arrays. When performance matters, benchmark rather than assuming the easier-to-debug version is always fast enough.

### 9.1. Temporary debugging is not observability architecture

During development, use a debugger to inspect `eligibleOrders` or print sample data. Yet logging inside every pure mapper:

```ts
const totals = orders.map(order => {
  console.log(order.id); // I/O side effect inside mapper.
  return calculateNet(order);
});
```

risks leaking data, adding noise, and coupling logic to callback invocation details. In production, **place logs/traces at shell boundaries** with enough fields to correlate requests and processing states.

### 9.2. Do not log sensitive data for “easy debugging”

Logging event IDs, error codes, input lengths, or policy versions **where permitted** beats dumping full customer records, tokens, or payment details. Follow your project's security, retention, and access policies.

### 9.3. Lazy evaluation changes where breakpoints go

With iterators, generators, streams, or lazy tasks, declaring a pipeline **does not run callbacks**. Callbacks execute when the result is consumed. Debugging docs should name the **terminal/consumer** and evaluation timing to avoid “I set a breakpoint and it never hit”.

## 10. Functional Core – Imperative Shell Is an Easy Boundary to Communicate

This architecture often helps both **FP newcomers and FP veterans** divide responsibilities cleanly:

```mermaid
flowchart TD
    A["API / CLI / Job / Event"] --> B["Imperative shell: parse, load, clock"]
    B --> C["Snapshots and domain data types"]
    C --> D["Functional core: pure validation & decision"]
    D --> E["Result / Quote / Commands"]
    E --> F["Imperative shell: persist, log, send"]
    F --> G["DB / Network / UI"]
```

The core returns **data/intentions**; the outer layer **executes effects**.

### 10.1. Why does this boundary aid maintenance?

- When pricing math is wrong, reproduce it with input data and unit tests.
- When an email fails to send, inspect the adapter, retries, network, and logs/traces.
- Domain reviewers focus on rules rather than database APIs.
- Infrastructure reviewers focus on transactions and idempotency.
- Newcomers get a map to locate bugs before reading multiple abstraction layers.

### 10.2. No boundary is free

Separating core and shell adds DTOs, mappings, and files. For a 20-line one-off script, heavy layering is not worth it. Keep **structural complexity proportional to code lifetime and risk**.

### 10.3. Pure functions do not replace transactions

Two concurrent requests can read the same inventory snapshot and both pass a pure decision saying “in stock”. If the shell commits concurrently without isolation, inventory can oversell. Purity verifies **decisions given a snapshot**, while transactions, versioning, locks, and idempotency must be handled and tested at the boundary.

## 11. Debugging Needs Both Error Information and Traceability

A system using `Result` might return:

```ts
{ ok: false, error: { code: "INVALID_QUANTITY", sku: "BOOK" } }
```

This beats an unexplained `false`. Still, an error code alone may fall short in production without input versions, request correlation, or knowing which step executed.

### 11.1. Domain error structure

Typed errors should carry enough information **for users or operators to act**, without exposing secrets:

```ts
type DomainError = Readonly<{
  code: "INVALID_PRICE" | "INVALID_QUANTITY" | "OVERFLOW";
  sku?: string;
}>;
```

### 11.2. Infrastructure log structure

In the shell, a log entry might include:

```text
event=quote_rejected
request_id=<correlation-id>
order_id=<allowed-id>
error_code=INVALID_QUANTITY
policy_version=v4
```

Here `request_id` and `policy_version` come from the outer layer per system conventions. The pure core does not need to read clocks or loggers to achieve observability.

### 11.3. Debugging goes beyond reading stack traces

In pipelines heavy with higher-order functions, stack traces can contain generic frames like `map`, `flatMap`, or anonymous lambdas. A solid strategy:

1. Reproduce with minimal inputs.
2. Check each pure function's contract.
3. Place breakpoints at **named** boundaries.
4. Compare expected outputs step by step.
5. Only then investigate schedulers, I/O, or caches if core math checks out.

### 11.4. Do not accidentally turn debug code into permanent side effects

A `tap` logging every intermediate value can help during a debug session, yet is not automatically pure. If keeping `tap` in production, define **its purpose, redaction rules, and toggle controls**, avoiding uncontrolled data-logging side paths.

## 12. Tests Are Executable Documentation That Bridges Knowledge Gaps

Example fee policy:

```text
Shipping fee:
  net = 0             → 0
  0 < net < 50,000   → 4,000
  net >= 50,000      → 0
```

A test suite covering `0`, `1`, `49_999`, `50_000`, `50_001` helps newcomers **grasp the contract even before mastering implementation style**.

### 12.1. Pure function tests are readable specifications

```ts
function shippingFee(netCents: number): number {
  if (!Number.isSafeInteger(netCents) || netCents < 0) {
    throw new RangeError("Invalid net");
  }

  if (netCents === 0 || netCents >= 50_000) {
    return 0;
  }

  return 4_000;
}
```

Expected:

```text
shippingFee(0)     = 0
shippingFee(1)     = 4000
shippingFee(49999) = 4000
shippingFee(50000) = 0
shippingFee(50001) = 0
```

Readers do not need to know Functor libraries or database wiring to verify the rule.

### 12.2. When refactoring functionally, keep an independent oracle

If rewriting a loop into `map`/`reduce`, never update test expectations just to match the new output. Keep the **business contract** fixed, cross-check implementations via tests, and verify inputs remain unmutated.

### 12.3. Property tests express laws independent of implementation

For instance, when prices and quantities are non-negative within safe bounds:

```text
subtotal >= 0
discount >= 0
discount <= subtotal
net = subtotal - discount
```

These properties exercise broad inputs. Yet they **do not replace hand-computed concrete cases**: if both subtotal and discount are computed wrong together, some invariants might still pass.

### 12.4. Do not use tests to lock down private implementation details

Tests should protect **observable behavior**, rather than demanding specific internal callbacks or exact `map` counts. That frees teams to adjust style without breaking tests as long as semantics stay intact.

## 13. Code Reviews for Teams with Mixed Familiarity

A good review does not merely ask “is this functional?”, it asks **what can someone who didn't write it prove from the contract?**

General checklist:

1. **Input conditions:** what types enter, and can values be null/empty/invalid?
2. **Outputs and errors:** are return types, error codes, and overflow behavior clear?
3. **Side effects:** do callbacks log, mutate, do I/O, or read hidden state?
4. **Aliasing:** is `readonly` actually stable at runtime; are nested objects mutable?
5. **Data flow:** can steps be narrated in domain language?
6. **Abstraction:** do helpers add value or merely forward calls?
7. **Debugging:** where do breakpoints go, and are shell traces sufficient?
8. **Testing:** are boundary cases, invariants, independent expectations, and non-interference covered?
9. **Performance:** do pipeline length, allocations, laziness, and callback counts matter here?
10. **Knowledge transfer:** where can the next maintainer find examples or docs?

### 13.1. Useful review questions beat style judgments

Instead of:

> “Why didn't you write this functionally so it looks cleaner?”

ask:

> “Can we separate fee calculation from the repository so it can be unit-tested standalone?”

Instead of:

> “This Monad stuff is confusing, rip it all out.”

ask:

> “Could we name the business steps, output types, and error-branch examples so everyone can debug this?”

These questions steer reviews toward **behavior and maintainability**.

### 13.2. Documenting new abstractions

If introducing `chainResult` or `traverseResult` to a codebase, include:

- A one-line summary of meaning and signature.
- Before/after examples with realistic data.
- Error-propagation rules.
- Contrast between `map` and `flatMap`.
- Debugging tips and one or two simple law tests.

You do not need a category-theory textbook in every PR.

## 14. Onboarding and Knowledge Sharing Must Not Depend on One Person

A major risk of highly abstract code is **only one or two people understanding it**, regardless of elegance. Avoiding every abstraction, however, can also build long-term technical debt. Distribute understanding through planned practice.

### 14.1. Work-integrated learning path

| Stage | Goal | Small exercise |
| --- | --- | --- |
| 1. Data flow | Understand input/output and pure functions | Write tests for `shippingFee` |
| 2. Immutability | Spot aliasing and mutation | Fix an in-place `sort()` bug |
| 3. Higher-order functions | Understand `map`, `filter`, `reduce` | Convert a pure loop to a pipeline |
| 4. Typed errors | Understand `Result`, `Optional` | Add a new validation branch |
| 5. Composition | Reuse contracted steps | Compose two calculations |
| 6. Advanced abstraction | Learn `flatMap`/Functor/Monad on real usage | Read a real API and test its laws |
| 7. Operations | Trace failures in the shell | Reproduce a bug using traces and tests |

The goal is **making safe changes**, not reciting abstract definitions.

### 14.2. Pair reviews and documentation examples

An FP-fluent reviewer explains *why* `flatMap` cuts error boilerplate; a domain expert verifies pricing rules. Both perspectives complement each other.

Good docs usually need **one concrete example with clear expected values** more than ten pages of abstract definitions detached from the system.

### 14.3. Avoid single-expert dependency

Before adopting a custom FP library, ask:

- How many people can fix it when the author is away?
- Are there tests covering its laws and behavior?
- Are guides/docs sufficient to onboard a newcomer?
- Can failures be debugged without calling the author directly?
- Can domain APIs remain simple for most routine work?

Never dismiss “people unfamiliar with FP” as lacking skill; **good designs withstand team turnover and empower learning**.

## 15. Library Dependencies, Tooling, and Cognitive Load

Two technical choices can both be correct yet differ in operational cost:

- Standard TypeScript/Java features: `map`, `filter`, `reduce`, union types.
- An FP library providing `pipe`, `Option`, `Either`, `Task`, `traverse`, and advanced generics.

### 15.1. When a library brings real value

A library can pay off when:

- Many workflows handle async + errors under a single shared pattern.
- Type safety prevents recurring error classes.
- APIs have strong docs, examples, and active maintenance/community.
- The team has a training plan and consistent usage conventions.
- Migration, dependency, and debugging costs remain acceptable.

### 15.2. When a library increases burden

Reconsider when:

- The whole codebase adopts an obscure combinator for a tiny rule.
- Deep generic stacks make type errors take ages to diagnose.
- Error handling mixes exceptions, Promise rejections, and `Result` without conventions.
- A dependency has an unclear lifecycle or upgrade path.
- Debuggers or source maps lose needed context.

Never judge a library “good” or “bad” by function name length alone. Evaluate the **actual API in your project with your actual team**.

### 15.3. Minimal useful conventions

A mixed codebase benefits from clear conventions:

```text
- Business core never calls DB, HTTP, or Date.now() directly.
- Functions taking collections do not mutate inputs unless API states so.
- Domain errors use consistent Result/Error codes.
- No side effects inside pure mappers/combiners.
- Name every significant transformation step.
- Advanced abstractions need examples, tests, and active maintainers.
- Shell logs/traces follow data-privacy policies.
```

**Short, verifiable** conventions work far better than long style bans nobody enforces.

## 16. A Small Experiment to Evaluate Maintainability Fairly

Gut-feel debates in meetings are easily swayed by the loudest voice or the original author. You can run a small internal experiment aimed at **improving team practices**, never at ranking engineers.

### 16.1. Pick two or three equivalent implementations

For example, on a quoting rule:

- A: pure loop and explicit conditionals.
- B: `map`/`filter` pipeline with named helpers.
- C: composition with `Result`/`flatMap` if the problem genuinely has multiple failure steps.

Require all three to:

- Return identical results and identical error policies.
- Not mutate inputs, or declare any mutation explicitly in the contract.
- Share identical input tests and independent expectations.
- Share identical business specification docs.
- Give no version an unfair documentation advantage.

### 16.2. Assign tasks mimicking real work

1. **Explain:** walk through data flow and failure branches verbally.
2. **Change:** add a free-shipping rule at a new threshold.
3. **Debug:** find an intentionally planted bug, such as `>` instead of `>=`.
4. **Test:** add a missing boundary case.
5. **Review:** spot unwanted side effects or aliasing.

Each task needs objective completion criteria—never “looks clean” as the sole standard.

### 16.3. Reduce design bias

- Participation is voluntary, with purpose explained upfront.
- Group participants by **self-reported familiarity**, without labeling individuals' ability.
- Counterbalance order: group 1 tries A then B; group 2 tries B then A.
- Use equivalent tasks without letting the second task simply rely on memorizing answers from the first.
- Provide equal reading time and identical IDE setups.
- Gather qualitative feedback on what caused friction and what helped.
- Never use individual scores as performance KPIs.

### 16.4. Data to record

| Signal | Interpretation | Limitation |
| --- | --- | --- |
| Comprehension time | How long to explain code accurately | Influenced by domain familiarity |
| Modification time | From receiving task to passing tests | Influenced by tooling and task specifics |
| Residual bugs/regressions | Specific defects remaining | Small samples fluctuate easily |
| Hint requests | Which parts required lookup or help | Does not equal low skill |
| Confidence + rationale | Did the author understand why it works? | Subjective self-assessment |
| Reviewability | Can peers review the change cleanly? | Depends on how prompts are framed |

The most valuable outcome is **pinpointing code bottlenecks and learning gaps**, not proving one paradigm universally beats another.

### 16.5. Never publish fabricated numbers

If you have not run an experiment, write “not measured” instead of claiming “functional style cut debugging time by 40%”. Concrete percentages only mean something with transparent **data, conditions, and measurement methodology**.

## 17. Weighted Rubric: A Discussion Tool, Not Absolute Truth

A team can score criteria from 1 to 5, where 5 means **better suited to defined maintenance needs**. Weights must reflect the real project.

A **purely hypothetical** example for a service with a mixed-experience team that frequently updates pricing rules and handles on-call incidents:

| Criterion | Weight | Option A: clearly named steps | Option B: advanced composition |
| --- | ---: | ---: | ---: |
| Business-flow readability | 25% | 4 | 2 |
| Rule changeability | 20% | 4 | 3 |
| Incident debuggability | 20% | 4 | 2 |
| Testability | 15% | 4 | 5 |
| Current onboarding ease | 10% | 5 | 2 |
| Tooling/docs availability | 10% | 5 | 2 |

Weighted sum calculation:

\[
Score = \sum_i weight_i \times rating_i
\]

With percentage weights normalized to 1:

\[
Score_A = 4.20,\qquad Score_B = 2.65
\]

This is **not an empirical finding**. Another team that has used a `Result`/`Task` library for years could score the exact same criteria in reverse. Even more, a service handling intricate async errors could gain tremendously from advanced composition.

### 17.1. Why use weights?

A one-off script with no on-call rotation and a payment service with audit/rollback requirements have very different needs. The same code style is judged differently by **failure risk and codebase lifespan**.

### 17.2. Never use a rubric to disguise missing evidence

Assigning “debugging = 5” simply because you like the syntax convinces nobody. Tie every score to:

- A concrete task.
- An observation or code example.
- An identified risk.
- An assumption needing verification.

### 17.3. The right decision can still be a hybrid

If Option A fits the current team well and Option B excels for complex error orchestration, expose a **readable domain API at the surface** and use standard combinators inside well-documented internals. Not every module needs the exact same abstraction level.

## 18. Incremental Evolution Strategy Instead of Full Rewrites

An OOP/imperative project may want FP's benefits. Do not make the goal “rewrite everything to Monads”.

### 18.1. Incremental roadmap

1. Write **characterization tests** for legacy behavior, including boundary cases.
2. Identify I/O and mutations on shared objects.
3. Extract one calculation function taking typed inputs and returning typed outputs.
4. Ensure the function does not mutate inputs; use local builders where fitting.
5. Name and unit-test business rules.
6. Use `map`/`filter`/`reduce` where genuinely clearer than loops.
7. Add `Result`/`flatMap` only when typed errors and composition repeat often enough.
8. Update code review guides, examples, and runbooks.
9. Measure impact on maintenance, performance, and incidents before expanding further.

### 18.2. Keep clear rollback paths

An architecture-shifting refactor meant to preserve behavior should have:

- Independent input/output tests.
- Small incremental diffs without mixed semantic changes.
- Failure observability and rollback safeguards during rollout.
- Reviewers from both domain and runtime perspectives.
- Bounded scope in case an abstraction makes debugging harder than expected.

### 18.3. Avoid “technical debt shuffling”

Converting a confusing imperative block into an unmaintained combinator chain does not eliminate debt; it may merely **shift cost** from tracking mutation to decoding abstractions. The goal must be **lowering total lifecycle cost**.

## 19. Complete TypeScript Program: Clear Core and Separate Shell

The example below models a domain small enough for newcomers to read, yet realistic enough to show functional design's benefits:

- Each item line has an SKU, unit price in cents, and quantity.
- Input must have an order ID, at least one line, and an integer discount percentage from 0 to 100.
- The core validates data and returns `Result<Quote, DomainError>`.
- Never mutates `order.lines` and performs no I/O in the core.
- Sums money using JavaScript safe integers; intermediate multiplications are checked too.
- The shell persists quotes and records audits, represented via interfaces for testability.

**Save everything into `maintainability-demo.ts`**, using TypeScript with `strict` and a JS runtime supporting `Number.isSafeInteger`. No external FP library is required.

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type Order = Readonly<{
  id: string;
  lines: readonly LineItem[];
  discountPercent: number;
}>;

type Quote = Readonly<{
  orderId: string;
  subtotalCents: number;
  discountCents: number;
  payableCents: number;
}>;

type ErrorCode =
  | "EMPTY_ID"
  | "EMPTY_ORDER"
  | "INVALID_DISCOUNT"
  | "INVALID_LINE"
  | "OVERFLOW";

type DomainError = Readonly<{
  code: ErrorCode;
  sku?: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: DomainError }>;

function success<T>(value: T): Result<T> {
  return { ok: true, value };
}

function failure(
  code: ErrorCode,
  sku?: string
): Readonly<{ ok: false; error: DomainError }> {
  return {
    ok: false,
    error: sku === undefined ? { code } : { code, sku }
  };
}

function safeAdd(a: number, b: number): Result<number> {
  const result = a + b;

  return Number.isSafeInteger(result)
    ? success(result)
    : failure("OVERFLOW");
}

function calculateLineTotal(
  item: LineItem
): Result<number> {
  if (
    item.sku.trim().length === 0 ||
    !Number.isSafeInteger(item.unitPriceCents) ||
    item.unitPriceCents < 0 ||
    !Number.isSafeInteger(item.quantity) ||
    item.quantity <= 0
  ) {
    return failure("INVALID_LINE", item.sku);
  }

  const value = item.unitPriceCents * item.quantity;

  return Number.isSafeInteger(value)
    ? success(value)
    : failure("OVERFLOW", item.sku);
}

// Functional core: takes given values only,
// produces new result, performs no I/O or input mutation.
function calculateQuote(order: Order): Result<Quote> {
  if (order.id.trim().length === 0) {
    return failure("EMPTY_ID");
  }

  if (order.lines.length === 0) {
    return failure("EMPTY_ORDER");
  }

  const percent = order.discountPercent;

  if (
    !Number.isInteger(percent) ||
    percent < 0 ||
    percent > 100
  ) {
    return failure("INVALID_DISCOUNT");
  }

  // Mutation is confined strictly to a private local variable.
  let subtotal = 0;

  for (const item of order.lines) {
    const lineTotal = calculateLineTotal(item);

    if (!lineTotal.ok) {
      return lineTotal;
    }

    const next = safeAdd(subtotal, lineTotal.value);

    if (!next.ok) {
      return next;
    }

    subtotal = next.value;
  }

  // Sample rule: round down to nearest cent.
  const scaledDiscount = subtotal * percent;

  if (!Number.isSafeInteger(scaledDiscount)) {
    return failure("OVERFLOW");
  }

  const discount = Math.floor(scaledDiscount / 100);
  const payable = subtotal - discount;

  return success({
    orderId: order.id,
    subtotalCents: subtotal,
    discountCents: discount,
    payableCents: payable
  });
}

// Imperative shell: explicit side effects.
type Ports = Readonly<{
  save: (quote: Quote) => void;
  audit: (event: string, id: string) => void;
}>;

function processOrder(
  order: Order,
  ports: Ports
): Result<Quote> {
  const outcome = calculateQuote(order);

  if (!outcome.ok) {
    ports.audit("quote_rejected", order.id);
    return outcome;
  }

  // In real apps, save can fail or transactions
  // need dedicated Result/Promise types in the shell.
  ports.save(outcome.value);
  ports.audit("quote_saved", order.id);

  return outcome;
}

function check(
  condition: unknown,
  message: string
): asserts condition {
  if (!condition) {
    throw new Error(message);
  }
}

function runDemo(): void {
  const inputLines: LineItem[] = [
    { sku: "BOOK", unitPriceCents: 12_000, quantity: 2 },
    { sku: "PEN", unitPriceCents: 6_000, quantity: 1 }
  ];

  const order: Order = {
    id: "ORDER-1",
    lines: inputLines,
    discountPercent: 10
  };

  const originalLength = inputLines.length;
  const originalQuantity = inputLines[0].quantity;

  const first = calculateQuote(order);

  check(first.ok, "Valid quote must not fail");
  check(first.value.subtotalCents === 30_000, "Wrong subtotal");
  check(first.value.discountCents === 3_000, "Wrong discount");
  check(first.value.payableCents === 27_000, "Wrong payable");

  check(inputLines.length === originalLength,
    "Core mutated input list");
  check(inputLines[0].quantity === originalQuantity,
    "Core mutated caller line item");

  const second = calculateQuote(order);
  check(second.ok, "Same input must succeed");
  check(second.value.payableCents === first.value.payableCents,
    "Same input must yield same result");

  const invalid: Order = {
    ...order,
    lines: [
      { sku: "BOOK", unitPriceCents: 12_000, quantity: 0 }
    ]
  };

  const invalidResult = calculateQuote(invalid);

  check(!invalidResult.ok, "Must reject quantity 0");
  check(invalidResult.error.code === "INVALID_LINE",
    "Wrong item error code");

  const overflow: Order = {
    ...order,
    lines: [
      {
        sku: "BIG",
        unitPriceCents: Number.MAX_SAFE_INTEGER,
        quantity: 2
      }
    ]
  };

  const overflowResult = calculateQuote(overflow);
  check(!overflowResult.ok, "Must report overflow");
  check(overflowResult.error.code === "OVERFLOW",
    "Wrong overflow code");

  const stored: Quote[] = [];
  const auditEvents: string[] = [];

  const ports: Ports = {
    save: quote => { stored.push(quote); },
    audit: (event, id) => {
      auditEvents.push(event + ":" + id);
    }
  };

  const processed = processOrder(order, ports);
  check(processed.ok, "Shell must not drop Quote");
  check(stored.length === 1, "Shell must save one Quote");
  check(auditEvents[0] === "quote_saved:ORDER-1",
    "Shell must write proper audit");

  console.log("PASS: core and shell checks");
  console.log(first.value);
}

runDemo();
```

Equivalent output:

```text
PASS: core and shell checks
{
  orderId: 'ORDER-1',
  subtotalCents: 30000,
  discountCents: 3000,
  payableCents: 27000
}
```

Object formatting depends on the runtime, while values are verified via `check` before printing.

### 19.1. Why is this a good **maintenance interface** for a mixed team?

- `calculateQuote` has a business name and clear input/output types.
- Each `if (!result.ok)` exposes failure paths for newcomers to follow.
- `calculateLineTotal` isolates one rule for standalone testing.
- `Result` uses a simple union rather than numerous generic combinators.
- Updating `subtotal` stays in a local variable; caller data is untouched.
- `processOrder` makes `save` and `audit` effects explicit.
- Compositional helpers can be added later if error-handling chains genuinely repeat.

### 19.2. Intentionally unmodeled scope

- No currency conversion, tax, or real payment regulations.
- No real persistence; demo `save` pushes to a local test array.
- No handling when `save` throws; real systems need transaction/retry semantics and separate outcomes.
- No runtime schema validation for malformed untyped JS payloads (TypeScript types do not replace runtime validation at HTTP boundaries).
- If inputs are mutated via an alias mid-calculation, `readonly` does not enforce a runtime snapshot.
- `Quote` holds scalars so later input mutations cannot affect it; `Readonly` does not freeze objects at runtime.
- No benchmarks run; the goal is **locating logic and side effects for easier team maintenance**, not CPU micro-optimization.

### 19.3. How to modify for a new rule

Suppose orders with `subtotal >= 100_000` receive an extra 1,000-cent loyalty discount after percentage discount (floored at 0). The team should:

1. Write expected values from spec, especially `99_999` and `100_000`.
2. Add a pure helper named `applyLoyaltyDiscount` if the rule is sufficiently independent.
3. Update only `calculateQuote` or related result structures without touching `ports.save`.
4. Run unit tests, verify overflow and non-interference.
5. Review naming and rule placement with both FP-light and domain-expert teammates.

Separating core and shell lets rules change without mocking databases or knowing Monad libraries.

## 20. Decision Checklist Before Introducing a New FP Abstraction

When someone proposes adding `pipe`, `compose`, `traverse`, `TaskEither`, or a generic helper, the team can check:

| Question | If the answer is unclear |
| --- | --- |
| Which existing bug or duplication does it solve? | Keep the simpler version |
| How many real call sites exist? | Avoid premature generalization |
| Can input, output, and error types be explained? | Add type aliases and examples |
| Can someone unfamiliar with the jargon grasp it after a 10-minute walkthrough? | Add docs and clearer step names |
| Do debuggers/stack traces isolate failures cleanly? | Add observation boundaries |
| Are there tests for laws and error branches? | Finish tests first |
| Can someone besides the author review/maintain it? | Share knowledge and ownership |
| Does it alter performance or ordering semantics? | Benchmark/test as needed |
| Is there a migration/rollback path? | Keep changes incremental |
| Do benefits outweigh learning and dependency costs? | Measure on representative tasks |

### 20.1. Abstraction levels can vary by area

- Simple condition computation: **name and write directly**.
- Short multi-step list transformation: `map`/`filter`/`reduce` works well when clear.
- Workflows with many composed errors: `Result`/`flatMap` can cut duplication.
- Libraries building generic APIs: Functor/Monad laws can be very valuable.
- I/O integration layer: prioritize **effect protocols, timeouts, retries, and observability**, rather than pretending network calls are pure.

### 20.2. Principle for choosing abstraction level

**Choose the lowest level that expresses rules accurately, removes meaningful duplication, and stays maintainable by the people who actually work on the code.** Do not treat every abstraction as bad; simply require each one to earn its keep.

## 21. Common Misconceptions

1. **“Functional code is always easier to read than imperative.”** False: it depends on abstraction level, domain, and team experience.
2. **“Someone who doesn't know Monads cannot work effectively with FP.”** False: they can work productively with pure functions, immutable values, and `map`/`filter`.
3. **“Using more combinators means better maintainability.”** False: ill-fitting abstractions increase cognitive load.
4. **“`for` loops are always impure.”** False: private local variables without input mutation still produce pure functions.
5. **“`map` is always pure.”** False: callbacks can write logs or mutate external variables.
6. **“TypeScript `readonly` makes data immutable at runtime.”** False: mutable aliases can still mutate objects.
7. **“Fewer lines means faster debugging.”** False: terse code can obscure data and error flow.
8. **“More small functions are always better.”** False if business flow fragments across too many files.
9. **“Naming `f`, `g`, `h` suffices since it's mathematically accurate.”** Insufficient for readers needing domain decisions.
10. **“`Result` solves every infrastructure error.”** False: domain errors must be separated from timeouts/DB/network failures.
11. **“No exceptions means no errors.”** False: errors can be encoded as values and still require handling.
12. **“Functions with pure input/output never need logs/traces.”** False: shells and operations still require observability.
13. **“Putting `console.log` inside every mapper is good observability.”** False: causes side effects, noise, and data-exposure risks.
14. **“Passing tests mean maintainable code.”** Not necessarily: correctness is one aspect alongside navigation and onboarding.
15. **“100% coverage proves future changes will be easy.”** False: coverage guarantees neither strong oracles nor clear APIs.
16. **“Engineering strength is measured by FP familiarity.”** False: systems, domain, and debugging skills complement each other.
17. **“It's fine as long as the author understands the code.”** False: systems need reviews, on-call support, and handovers.
18. **“One skim-read suffices to judge maintainability.”** Weak: test with real explain/edit/debug tasks.
19. **“Experiment results from one team always hold for another.”** False: skills and workloads differ.
20. **“A numeric rubric is automatic scientific proof.”** False: hypothetical scores need observed evidence and context.
21. **“Deleting all FP libraries removes all technical debt.”** False: can increase boilerplate and error-handling bugs.
22. **“Adding an FP library reduces all bugs.”** False if APIs confuse readers or contracts are misused.
23. **“Training one person to maintain the library is enough.”** Creates single-person risk; share understanding broadly.
24. **“Separating a pure core from DB is wasted abstraction.”** Depends on scale, yet brings clear testability and bug-isolation benefits.
25. **“Pure functions automatically make transactions safe.”** False: concurrent commits require concurrency control.
26. **“Source maps and debuggers suffice; no need to name steps.”** Tooling helps, yet named steps cut comprehension cost.
27. **“Functional refactoring only changes syntax.”** False: it must preserve error, ordering, and side-effect semantics.
28. **“Changing expected values to match new output makes tests pass legitimately.”** Wrong when the business contract did not change.
29. **“Faster fix time means a better engineer.”** Never use a single exercise to grade people; aim to improve code and workflows.
30. **“Maintainability evaluation only looks at performance.”** False: operability, team knowledge, regressions, and change cost all matter.

## 22. Practice Exercises

**Exercise 1 — Definition.** Write a definition of maintainability in terms of observable tasks; explain why “fewer lines” does not prove maintainability.

**Exercise 2 — Team assessment.** A team has two people comfortable with `map`/`filter`, one using `Result`, and one backend OOP specialist. Distinguish “FP familiarity” from “overall design skill”; propose a fair review workflow.

**Exercise 3 — Comparing loops and pipelines.** Write two versions calculating the subtotal of `Line[]`: one `for` loop and one `map`/`reduce`. State conditions for both to be pure.

**Exercise 4 — Spotting effects.** Why is `orders.map(o => {audit.push(o.id); return price(o)})` impure? Move auditing to the outer layer appropriately.

**Exercise 5 — Naming.** Rename three helpers `f`, `g`, `h` to express validation, discount, and shipping on the post-discount amount.

**Exercise 6 — `Result`.** Model two failure branches `INVALID_PRICE` and `INVALID_QUANTITY` with a union. List benefits and costs of using `Result` over exceptions.

**Exercise 7 — `map` and `flatMap`.** `validate` has type `Order → Result<ValidOrder,E>` and `price` has type `ValidOrder → Result<Quote,E>`. Explain why composing with plain `map` nests `Result`, while `flatMap`/`chain` keeps it flat.

**Exercise 8 — Debugging pipelines.** Given `filter(...).map(...).filter(...).reduce(...)` returning the wrong number, split it into four named steps and identify breakpoint sites to find the discrepancy.

**Exercise 9 — Observability.** A quote rejection incident occurs in the shell. Propose three helpful log fields that do not dump sensitive customer data.

**Exercise 10 — Testing.** For shipping rules `0→0`, `1..49999→4000`, `>=50000→0`, write five boundary cases with expected values and explain why they help newcomers.

**Exercise 11 — Ownership.** A `readonly Line[]` enters a pure function, yet an item object inside is mutated by another alias. What can happen? Show how to enforce boundaries.

**Exercise 12 — Code review.** Write three review questions for a PR adding `traverseResult`, focusing on API, tests, and debuggability rather than “clean/ugly” opinions.

**Exercise 13 — Onboarding.** Plan three small tasks taking a newcomer from understanding `map` to adding a validation rule using `Result`.

**Exercise 14 — Fair experiment.** Design an A/B trial comparing two implementations of the same business rule. How do you avoid memorization bias and tooling differences?

**Exercise 15 — Metrics.** Pick three maintainability signals and name one confounding factor for each. Why must they never become individual KPIs?

**Exercise 16 — Rubric.** Using the hypothetical weights and scores in section 17, compute scores for A and B. Why must they not be cited as real research data?

**Exercise 17 — Libraries.** Name two conditions where an FP library adds value and two signs it is becoming a burden in the codebase.

**Exercise 18 — Small refactor.** A service reads DB, computes fees, writes logs, and sends emails in one method. Plan separating core/shell across small PRs with regression tests.

**Exercise 19 — Program trace.** For `ORDER-1` in section 19, calculate subtotal/discount/payable by hand, and explain why `calculateQuote` is easy to test without mocks.

**Exercise 20 — Operations.** Two concurrent requests both get a pure decision saying “1 item left in stock”. Why does the system still need transactions on commit?

**Exercise 21 — Judgment call.** You can choose whether to introduce an advanced combinator for a feature having only two steps: validation and pricing. Argue for or against based on learning cost, debuggability, reuse, and code lifespan.

**Exercise 22 — Synthesis scenario.** An application has 50 modules, a few FP experts, and many newcomers. Propose minimal FP conventions, a knowledge-transfer plan, effectiveness measures, and criteria to stop a refactoring wave.

### Suggested Answers

- **Exercise 1:** Maintainability is the ability to understand, modify, debug, test, and operate safely at acceptable cost; fewer lines can increase abstraction and lookup time.
- **Exercise 2:** Do not equate combinator count known with total engineering ability; pair domain, runtime, and FP reviewers with two-way explanations.
- **Exercise 3:** Loop uses a private `let total`; pipeline uses `lines.map(...).reduce(...,0)`; neither mutates inputs and callbacks have no side effects.
- **Exercise 4:** `audit.push` mutates external state; core returns values, shell records audits at the contracted step.
- **Exercise 5:** E.g., `validateOrder`, `applyDiscount`, `calculateShippingFromNet`.
- **Exercise 6:** `type Error = {code:"INVALID_PRICE"} | {code:"INVALID_QUANTITY"}`; `Result` makes failures explicit yet adds API and type complexity if overused.
- **Exercise 7:** `map` adds another `Result` layer when the callback returns `Result`; `flatMap` extracts success values and returns one flat `Result`, propagating errors per contract.
- **Exercise 8:** Create `eligible`, `amounts`, `positives`, `total`; inspect the first step diverging from expected values.
- **Exercise 9:** E.g., `request_id`, `error_code`, and `policy_version`, restricting logged fields per policy.
- **Exercise 10:** `0→0`, `1→4000`, `49999→4000`, `50000→0`, `50001→0`; catches empty and off-by-one bugs.
- **Exercise 11:** Results can depend on external mutations; use immutable snapshots, proper-depth copies, and clear ownership boundaries.
- **Exercise 12:** “Does it have a clear type signature and example?”, “Are laws and error paths tested?”, “When it fails, where do you debug?”.
- **Exercise 13:** Write tests for `shippingFee`; use `map` converting `Line` to amounts; add `INVALID_QUANTITY` to `Result` and review with peers.
- **Exercise 14:** Identical specs, tools, and docs; counterbalance A/B order, use equivalent tasks with different data; never rank individuals.
- **Exercise 15:** Comprehension time (domain familiarity confounder), edit time (IDE confounder), regressions (test-difficulty confounder); use to improve code/processes only.
- **Exercise 16:** `A=4.20` and `B=2.65` from hypothetical scores; real measurements are needed before claiming empirical findings.
- **Exercise 17:** Reused widely and unifies error handling; burden signs: hard to debug and understood by only one person/undocumented.
- **Exercise 18:** Characterization tests → extract input snapshot → pure pricing → typed result → shell I/O → rollback/retry integration tests.
- **Exercise 19:** `subtotal=30_000`, `discount=3_000`, `payable=27_000`; core calls no DB, logger, or clock, so input/output testing suffices.
- **Exercise 20:** Both decisions read the stale snapshot validly yet race on commit; use versioning, atomic updates, or transactions.
- **Exercise 21:** With only two steps, low reuse, and an unfamiliar team, explicit branching is likely better. With many `Result` chains and an established shared library, combinators help.
- **Exercise 22:** Conventions: pure core, no input mutation, consistent `Result`, shell logging, boundary tests; task-based training, measure comprehension/change/regression on representative modules; pause if costs or risks rise without clear gains.

## Conclusion

**Maintainability of Functional Programming code must be evaluated within the team's context and product lifecycle**, not merely by “purity”, combinator count, or expression brevity. Pure functions, immutable data, typed errors, and explicit data flow narrow reasoning scope and enable standalone tests. Yet deep composition, complex generics, and stacked context layers can increase comprehension and debugging time without clear boundaries, descriptive names, and shared understanding.

For teams with mixed FP familiarity, the most effective path is usually **bringing FP's strengths into the business core via readable, well-typed domain APIs**, keeping I/O in an imperative shell, writing clear expected-value tests, and raising abstraction only when it solves concrete duplication or risk. **Onboarding, code reviews, observability, and documentation** are integral parts of design, not afterthoughts bolted on once coding finishes.

Ultimately, decisions should rest on **real maintenance tasks, fair experiments, and criteria tailored to the team**—not dogma claiming FP is always hard or always superior. Maintainable code is code that empowers the next responsible engineer to **understand accurately, modify safely, and verify results**.
