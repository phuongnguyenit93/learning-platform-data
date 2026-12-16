# Choosing Function Boundaries by Business Concepts Instead of Line Count

A long function is not automatically poorly designed, and a two-line function is not automatically well designed. In **functional design**, sensible boundaries emerge when we recognize a **business concept, decision, or invariant** with its own name and contract. Line count is a signal to examine complexity, not the criterion deciding where a function begins and ends.

This lesson belongs to the **`FUNCTIONAL_PROGRAMMING`** module. We use pure-function thinking, immutable data, composition, and higher-order functions to choose boundaries that are easy to understand, test, and evolve. These principles also help position side effects at the proper layer rather than letting persistence or network calls obscure business rules.

After studying this lesson, you will be able to:

- Define function boundaries around **business responsibilities** and independent reasons to change.
- Name functions, inputs, and outputs to reveal intent rather than hiding it behind technical manipulation steps.
- Separate validation, calculation, and I/O into explicit contracts while preserving a readable composition flow.
- Recognize both extremes: one function holding unrelated decisions, and too many tiny functions lacking distinct concepts.
- Design and modify an illustrative cart-quoting workflow in TypeScript without sprawling edits.

## 1. Code Length Does Not Define Responsibility

Consider a function:

```ts
const applyPercentage = (amount: number, rate: number): number =>
  Math.floor(amount * rate);
```

This function is short, yet the name `applyPercentage` does not tell whether it is a promotion, tax, service fee, or refund rate. A general function is not always bad: if the entire system truly shares one operation with a uniform rounding rule, it may fit. However, using it as the **only business interface** forces callers to remember scattered rules:

```ts
const discount = applyPercentage(subtotal, 0.1);
const shipping = subtotal - discount >= 500_000 ? 0 : 30_000;
```

Readers must infer on their own why the discount is `10%`, why shipping is free from `500,000` VND, and whether the free-shipping threshold applies **before or after discount**. If those decisions genuinely belong to sales policy, they deserve names in the model:

```ts
const discount = calculatePromotionDiscountVnd(subtotal, coupon);
const afterDiscount = subtotal - discount;
const shipping = calculateShippingFeeVnd(afterDiscount);
```

Conversely, splitting every addition, comparison, assignment, or one-line expression into functions like `subtractTwoNumbers`, `checkIfGreaterOrEqual`, or `returnObject` usually just forces readers to jump across many places to understand a simple decision.

> **Principle:** Ask "which system decision does this function represent?" before asking "how many lines long is this function?".

A short function combining two independent decisions may still need splitting. A longer function expressing **one unified algorithm or policy**, with a clear reading flow, can stay intact or extract technical helpers only when doing so clarifies meaning.

## 2. How to Find Boundaries from Business Language

When discussing requirements with a product owner, note the **meaningful verb phrases** and their accompanying conditions:

- **Validate cart:** each line item must have a valid SKU, price, and quantity.
- **Calculate merchandise subtotal:** sum `unit price × quantity` across line items.
- **Apply promotion:** code `SAVE10` applies only when subtotal meets the threshold.
- **Calculate shipping fee:** based on subtotal after subtracting discount.
- **Build quote:** combine amounts into the final total and itemized breakdown.
- **Save quote:** persist the quote to the storage system.

These phrases are candidates for separate functions or components because they have distinct **meanings**, **validity conditions**, or **reasons to change**. Even so, a phrase in requirements does not strictly map 1-to-1 to a function: sometimes it is merely a data field or a branch inside a larger decision.

| Design Question | Sign a Boundary Is Needed | Example |
| --- | --- | --- |
| Does it have a stable business name? | Domain experts can explain it without reading code | "Shipping fee", "Voucher eligibility" |
| Is there an invariant to protect? | Output is produced only when specific conditions hold | Never quote an empty cart |
| Is there an independent reason to change? | New policy can be edited in isolation | Free-shipping threshold changes |
| Are inputs and outputs clear? | Function accepts exactly the needed data and returns meaningful output | `calculateShippingFeeVnd(payableVnd)` |
| Does it compose naturally? | Prior step's output provides enough data for the next step | Discount → payable → shipping fee |
| Does it require I/O or external state? | Needs an adapter boundary to control effects | Save quote to database |

**Cohesion** is the overarching criterion: lines of code within one function should together serve a single nameable responsibility. When changing one policy forces edits to unrelated responsibilities, current boundaries may be misplaced.

## 3. Example: Cart Quoting and Explicit Rules

Let's design a quoting feature for an illustrative store. Rules are stated concretely to avoid ambiguity:

1. Every cart must have at least one line item. Product SKU must not be blank; unit price in VND is a non-negative integer; quantity is a positive integer.
2. **Subtotal** equals the sum of `unit price × quantity` across all lines.
3. Code `SAVE10` deducts `10%` of subtotal if subtotal is at least **200,000 VND**; code `NONE` gives no discount. Discount is rounded down to whole VND.
4. **Payable after discount** equals subtotal minus discount.
5. Shipping fee is **0 VND** if payable after discount is at least **500,000 VND**, otherwise **30,000 VND**.
6. **Grand total** equals payable after discount plus shipping fee.

These are purely illustrative rules for studying function boundaries; they do not represent real tax or commercial policies.

Composition diagram:

```mermaid
flowchart TD
    I["Line items + promo code"] --> V["Validate cart"]
    V -->|Valid cart| S["Calculate subtotal"]
    V -->|Invalid| E["Return typed error"]
    S --> D["Calculate policy discount"]
    D --> P["Calculate payable after discount"]
    P --> F["Calculate shipping fee"]
    F --> Q["Assemble quote"]
    S --> Q
    D --> Q
    P --> Q
    Q --> R["Immutable quote"]
```

We could write all of this in one very long function and call I/O inside it. Yet naming these **individual policies** helps readers immediately locate where to make changes when the store updates voucher or shipping rules.

## 4. A Hard-to-Extend Version

Here is an implementation that likely works for valid data, yet packs too many responsibilities into one function:

```ts
// Code illustrating a design needing improvement.
const createAndSaveQuote = async (cart: CartLine[], coupon: string) => {
  if (cart.length === 0) {
    throw new Error("Empty cart");
  }

  let sum = 0;
  for (const line of cart) {
    if (line.quantity <= 0 || line.unitPriceVnd < 0) {
      throw new Error("Invalid line");
    }
    sum += line.quantity * line.unitPriceVnd;
  }

  const discount = coupon === "SAVE10" && sum >= 200_000
    ? Math.floor(sum * 0.1)
    : 0;
  const payable = sum - discount;
  const shipping = payable >= 500_000 ? 0 : 30_000;

  const quote = { subtotalVnd: sum, discountVnd: discount,
    payableVnd: payable, shippingVnd: shipping,
    totalVnd: payable + shipping };

  console.log("Calculated quote", quote);
  await repository.save(quote);
  return quote;
};
```

`CartLine` and `repository` here are assumed components for illustration; a standalone runnable version appears in the next section.

The problem is not whether this snippet is long or short, but the **mixing of responsibilities**:

- Data validation fails and needs input feedback per contract.
- Discount and shipping decisions are business policies.
- Constructing the quote is data composition.
- Logging and saving to storage are environment-dependent side effects.

When changing the discount policy, modifying the storage layer, or testing input errors, the exact same function is affected. If `repository.save` fails, callers must distinguish I/O exceptions from invalid-cart exceptions. To test pricing alone, tests might have to mock the entire persistence system.

Conversely, avoid turning code into dozens of one-line functions like `add`, `multiply`, or `greaterThanOrEqual` just to keep "every function short". Such helpers do not express business contracts and increase reading overhead.

## 5. Redesigning Around Business-Meaningful Functions

We use TypeScript to model explicit concepts. All code blocks in this section are written sequentially so they can be assembled into **one complete example**.

### 5.1. Data Types and Validation Results

```ts
type CartLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type Coupon = "NONE" | "SAVE10";

type QuoteError =
  | Readonly<{ kind: "EmptyCart" }>
  | Readonly<{ kind: "InvalidLine"; sku: string }>
  | Readonly<{ kind: "AmountOverflow" }>;

type Quote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  payableVnd: number;
  shippingVnd: number;
  totalVnd: number;
}>;

type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const ok = <A>(value: A): Result<A, never> => ({
  ok: true,
  value,
});

const err = <E>(error: E): Result<never, E> => ({
  ok: false,
  error,
});
```

Names like `unitPriceVnd` and `subtotalVnd` state the currency unit explicitly, avoiding mixing integer money with percentages or other currencies. `QuoteError` represents expected quote rejection cases.

### 5.2. Cart Validation Boundary

```ts
const validateCart = (
  lines: readonly CartLine[],
): Result<readonly CartLine[], QuoteError> => {
  if (lines.length === 0) {
    return err({ kind: "EmptyCart" });
  }

  for (const line of lines) {
    const invalid =
      typeof line.sku !== "string" ||
      line.sku.trim().length === 0 ||
      !Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0 ||
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0;

    if (invalid) {
      return err({ kind: "InvalidLine", sku: String(line.sku) });
    }
  }

  const total = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0,
  );

  if (!Number.isSafeInteger(total)) {
    return err({ kind: "AmountOverflow" });
  }

  // Return a shallow copy of the list to avoid depending
  // on external push/pop mutations outside the function.
  return ok(lines.map((line) => ({ ...line })));
};
```

`validateCart` is responsible for **deciding whether a cart is eligible for quoting**. It returns errors as data, without logging or touching a database. The safe-integer rule is a pragmatic boundary for this `number`-based example; financial products must consider limits, big integers, or dedicated currency libraries.

Since the example accepts already-typed `CartLine[]`, it does not replace *parsing* `unknown` data from JSON or APIs. In real systems, inspect input structure before passing it here. TypeScript `readonly` supports immutability discipline at type-check time; it does not call `Object.freeze` on objects at runtime.

### 5.3. Named Policy Functions

```ts
const calculateSubtotalVnd = (
  lines: readonly CartLine[],
): number =>
  lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0,
  );

const calculatePromotionDiscountVnd = (
  subtotalVnd: number,
  coupon: Coupon,
): number =>
  coupon === "SAVE10" && subtotalVnd >= 200_000
    ? Math.floor(subtotalVnd / 10)
    : 0;

const calculateShippingFeeVnd = (
  payableVnd: number,
): number =>
  payableVnd >= 500_000 ? 0 : 30_000;
```

Each function owns an **explainable policy**:

- `calculateSubtotalVnd` implements the subtotal definition without deciding discounts.
- `calculatePromotionDiscountVnd` owns promo code eligibility and discount rate.
- `calculateShippingFeeVnd` owns shipping rules and takes **the post-discount amount**, making "free shipping calculated after promotion" visible right in the contract.

The latter two are only a few lines, yet **justify their existence even when short**: they represent two business decisions that can change independently. If shipping rules change tomorrow, the place to edit is obvious.

### 5.4. Quote Composition Function

```ts
const quoteCart = (
  lines: readonly CartLine[],
  coupon: Coupon,
): Result<Quote, QuoteError> => {
  const checked = validateCart(lines);
  if (!checked.ok) return err(checked.error);

  const subtotalVnd = calculateSubtotalVnd(checked.value);
  const discountVnd =
    calculatePromotionDiscountVnd(subtotalVnd, coupon);
  const payableVnd = subtotalVnd - discountVnd;
  const shippingVnd = calculateShippingFeeVnd(payableVnd);

  return ok({
    subtotalVnd,
    discountVnd,
    payableVnd,
    shippingVnd,
    totalVnd: payableVnd + shippingVnd,
  });
};
```

`quoteCart` is a **business-level coordinator**: it describes **what a quote is composed of**. Though its body contains several calls, its purpose remains one unified concept: producing a valid quote. There is no need to extract `const payableVnd = subtotalVnd - discountVnd` into a new helper when subtraction is already clear in context.

Testing a cart:

```ts
const outcome = quoteCart(
  [{ sku: "BOOK", unitPriceVnd: 250_000, quantity: 2 }],
  "SAVE10",
);

console.log(outcome);
```

Expected output:

```json
{
  "ok": true,
  "value": {
    "subtotalVnd": 500000,
    "discountVnd": 50000,
    "payableVnd": 450000,
    "shippingVnd": 30000,
    "totalVnd": 480000
  }
}
```

The order has a subtotal of `500,000` VND, yet **after discount** payable drops to `450,000` VND, so it still pays `30,000` VND shipping. This illustrates why the **input semantics of the shipping function** matter far more than line count.

Note: this example uses simple amounts and rules to focus on function boundaries. Systems handling massive quantities, complex taxes, foreign currencies, multi-step rounding, or time-varying prices need a more comprehensive currency and policy model.

## 6. Must a "Coordinator" Function Be Short?

Looking at `quoteCart`, it mainly calls other functions. That does not make it an "unnecessary wrapper". A coordinator function's value is exposing the **business workflow**:

```text
validateCart
    ↓
calculateSubtotalVnd
    ↓
calculatePromotionDiscountVnd
    ↓
payableVnd
    ↓
calculateShippingFeeVnd
    ↓
Quote
```

A coordinator can be longer when a business policy genuinely involves many steps or branches. Split only when a new responsibility emerges, a distinct invariant needs protection, or current structure clearly hurts readability and changeability.

Comparing three splitting styles:

| Design Style | Example | Assessment |
| --- | --- | --- |
| Split by line-count limit | "Hit 10 lines, cut into `helper1`" | Unstable; boundaries can slice right across a decision |
| Split by single operator | `multiplyPrice`, `addMoney`, `compareThreshold` | Causes fragmentation; useful only if operations enforce real invariants |
| Split by business concept | `validateCart`, `calculatePromotionDiscountVnd`, `calculateShippingFeeVnd` | Exposes policies and independent reasons to change |

Sometimes `calculateSubtotalVnd` could just be a `reduce` expression inline inside `quoteCart`. Deciding to keep it separate should rest on whether **subtotal is a shared concept needing independent testing or explanation**, not "one line must be split" or "one line must be inlined".

## 7. Keep Side Effects at the Appropriate Boundary

**Calculating a quote** differs from **saving a quote**. Separating the two concepts keeps calculations pure and testable via inputs and outputs alone.

Example application layer with a persistence adapter:

```ts
interface QuoteRepository {
  save(quote: Quote): Promise<void>;
}

const createAndSaveQuote = async (
  lines: readonly CartLine[],
  coupon: Coupon,
  repository: QuoteRepository,
): Promise<Result<Quote, QuoteError>> => {
  const computed = quoteCart(lines, coupon);
  if (!computed.ok) return computed;

  await repository.save(computed.value);
  return computed;
};
```

Boundary semantics:

- `quoteCart` owns **quoting rules**; identical inputs yield identical outputs when constituent functions are pure.
- `createAndSaveQuote` owns **side-effect orchestration**. It calls the repository only after obtaining a valid quote.
- `QuoteRepository` is a dependency port; actual I/O lives in the application's adapter. The interface type alone does not make persistence pure.

In this illustrative snippet, I/O failures reject the Promise and are **not** mislabeled as `QuoteError`. Real applications must define separate infrastructure error policies or map known exceptions to appropriate error types in the adapter. If a feature must emit events, send emails, or persist to multiple stores, effect ordering and recovery must be designed explicitly.

This applies **functional core, imperative shell**: business decisions can be built from pure functions; the shell controls when and how to interact with the outside world.

## 8. Choosing Inputs and Outputs to Protect Meaning

A good function boundary has not only a **name**, but also a **well-sized contract**.

### Pass Only the Data Needed

`calculateShippingFeeVnd(payableVnd)` needs one monetary amount, so it does not need the entire `Order` object, DB connection, global config, and HTTP request. Taking too much data increases coupling and invites touching unrelated details.

However, if shipping policy genuinely depends on delivery zone, weight, and membership tier, a business object like `ShippingContext` can beat an 8-parameter list. Avoid "primitive obsession" when parameters belong closely together and share invariants.

### Return One Concept Instead of Loose Variables

`Quote` groups related components of a quote: subtotal, discount, shipping fee, and grand total. An explicit return type shows callers what has been computed, avoiding passing parallel arrays or recalculating totals with inconsistent formulas.

### Enforce Invariants Where Values Are Constructed

Conditions like "positive quantity", "non-negative total", or "discount never exceeds subtotal" should be checked or enforced at the **boundary constructing** the corresponding data. In larger models, types like `NonEmptyCart`, `MoneyVnd`, or `ValidatedCoupon` can be built via safe constructors. Such types pay off when they spare downstream operations from repeatedly re-checking the same invariant.

TypeScript types do not guarantee runtime validity of JSON data, and `Readonly` does not create deep immutability. Therefore, parse and validate boundaries remain necessary, especially for data from I/O or uncontrolled libraries.

### Keep Errors Aligned with Concepts

`EmptyCart`, `InvalidLine`, and `AmountOverflow` are expected quote-rejection cases. Placing them in `Result<Quote, QuoteError>` gives callers transparent branching. A database access failure does not belong to "invalid cart" and should not be turned into `InvalidLine` merely to force every function to share one error type.

## 9. When Requirements Change, Which Boundaries Are Impacted?

One way to evaluate a design is simulating new requirements and tracing how far edits spread.

| Business Change | First Place to Inspect | Reason |
| --- | --- | --- |
| `SAVE10` now applies only from 300,000 VND | `calculatePromotionDiscountVnd` | Owns promo eligibility policy |
| Free shipping from 400,000 VND after discount | `calculateShippingFeeVnd` | Owns shipping rule |
| Reject quantities above a per-item cap | `validateCart` | Owns quote input invariants |
| Return an additional total-item-count field | `Quote` and `quoteCart` | Owns data assembled into Quote |
| Switch from DB A to DB B | Adapter implementing `QuoteRepository` | Leaves pricing formulas untouched |
| Promo codes gain expiration dates and user tiers | Promotion contract and policy | Policy needs extra data and possibly separate validation |

Changes are not always confined to strictly **one function**. For example, fetching market-specific free-shipping thresholds from config requires updating the **policy-passing contract** and orchestrator call site. The goal is **edit locations with clear reasons**, not a promise that every requirement touches only one file.

If two functions frequently change together for the same policy with no independent reuse reason, consider merging or grouping them in one business module. Conversely, if one function holds two rules owned by different stakeholders, consider splitting them.

## 10. Higher-Order Functions and Policy Configuration: Abstract Only When Needed

When multiple markets share **the same fee formula** yet differ in thresholds and fee amounts, pass policy as data:

```ts
type ShippingPolicy = Readonly<{
  freeFromVnd: number;
  standardFeeVnd: number;
}>;

const makeShippingFeeCalculator = (
  policy: ShippingPolicy,
): ((payableVnd: number) => number) =>
  (payableVnd) =>
    payableVnd >= policy.freeFromVnd
      ? 0
      : policy.standardFeeVnd;

const vnShippingFee = makeShippingFeeCalculator({
  freeFromVnd: 500_000,
  standardFeeVnd: 30_000,
});

console.log(vnShippingFee(450_000)); // 30000
```

`makeShippingFeeCalculator` is a **higher-order function**: it returns a new function closing over a specific `ShippingPolicy`. This fits when configurable variation is a real requirement and markets share a policy shape.

Still, do not rush into building a generic `RuleEngine<TContext, TDecision, TEffect>` just to support a single shipping policy. Premature abstraction obscures domain vocabulary and shifts complexity from readable lines of code into hard-to-trace configuration layers.

Before introducing a higher-order function or strategy, ask: **Which real variants need to vary? Which parts stay fixed? Where will maintainers look for the policy?** Without evidence, a direct business function is usually easier to understand.

## 11. When to Keep Together vs. Split Apart?

Evaluate using this table instead of setting rules like "no more than 20 lines".

| Keep Together When… | Consider Splitting When… |
| --- | --- |
| Steps are just details implementing **one decision** | There are two business decisions with **independent reasons to change** |
| Splitting creates pass-through functions adding no meaning | A piece has a **stable business name** and distinct contract |
| Readers grasp the whole logic best in one place | An important invariant needs centralized checks and protection |
| Over-splitting forces hopping across many functions to see one rule | Multiple flows reuse the exact same **policy**, avoiding divergence |
| A general helper adds parameters and makes the name vague | Side effects can be isolated in an adapter, keeping the core pure |

No rule decides every case automatically. Two occurrences of similar logic should not necessarily be extracted if they represent **two different concepts** likely to diverge soon. Conversely, a policy called in only one place may still deserve its own named function because the name protects meaning and clarifies composition.

## 12. How to Read and Improve an Existing Function

When refactoring a hard-to-follow function, follow this sequence:

1. **Find inputs, outputs, and side effects:** what does it read, return, mutate, or call externally?
2. **Write down the business story:** what decisions are made? Which conditions make them true or false?
3. **Mark invariants:** which data must be valid before use; which errors are expected cases?
4. **Name each decision:** e.g., "validate cart", "calculate discount", "calculate shipping fee" instead of `phase1`, `phase2`.
5. **Choose minimal contracts:** what data does each function need, what value or error does it return, and should it be pure?
6. **Keep composition readable:** build a coordinator expressing business sequence while keeping side effects at proper boundaries.
7. **Review against realistic changes:** simulate policy edits, checking which places change and which invariants could break.

In practice, make incremental changes while preserving existing behavior with meaningful test cases. The goal is not increasing function count, but making **each function's reason to exist** clear.

## 13. Common Design Mistakes

**Deciding splits solely by counting lines.** A multi-step formula serving one goal need not be split. Conversely, two independent policies sitting next to each other across five lines may still deserve separate names.

**Using technical names that hide the business.** Names like `processData`, `step2`, `helper`, or `execute` say nothing about what the function protects. Prefer domain verbs and nouns: `validateCart`, `calculateShippingFeeVnd`, `createQuote`.

**Mixing rules with I/O.** If pricing queries a DB and logs at the same time, testing policies depends on infrastructure. Let the calculation core consume already-provided data; let the shell handle calls and I/O failures.

**Extracting meaningless wrappers.** Functions that just rename a common operator with no new contract or invariant add indirection rather than comprehension. Extract helpers only when the name reveals new meaning or noticeably reduces complexity.

**Wrongly reusing because arithmetic looks alike.** Discounts and taxes both multiply by a rate, yet rounding policies and eligibility rules can differ. An internal math helper is fine, but business interfaces should express two separate decisions.

**Passing giant objects to every function.** A shipping fee function rarely needs customer profile records, DB connections, or HTTP requests. Extra parameters increase coupling and invite unintended behavior.

**Confusing `readonly` types with absolute immutability.** TypeScript checks types at compile time and does not prevent other JavaScript code from mutating objects. For external inputs, enforce runtime validation and explicit data ownership.

**Introducing abstractions before observing real variation.** A single policy does not need a DSL, plugin system, or rule engine. Keep business rules concrete and readable first; generalize when observed needs warrant it.

## 14. Practice Exercises

**Exercise 1 — Split by meaning.** A `placeOrder` function validates delivery address, calculates subtotal, checks voucher eligibility, submits a payment request, and saves the order. Propose function boundaries, specifying which functions should be pure, which are I/O adapters, and which values pass from one step to the next. Justify every boundary by **concepts and invariants**, not line counts.

**Exercise 2 — Policy change.** In the `quoteCart` example, change the free-shipping rule to "subtotal **before discount** of at least 500,000 VND". Where must you edit so contracts reflect the new rule accurately? Propose a parameter name so `subtotalVnd` and `payableVnd` are not confused. Check a `500,000` VND cart with `SAVE10`: the new total must be `450,000` VND thanks to free shipping.

**Exercise 3 — Split vs. merge trade-off.** A program has `multiply(x, y)`, `calculateTax(amount, rate)`, and `calculateDiscount(amount, rate)`. Should you keep only `multiply` and delete the two business functions? Argue in terms of rounding rules, applicability conditions, meaning, and reasons to change. Then give one scenario where reusing a math helper makes genuine sense.

**Exercise 4 — Designing error contracts.** Suppose a cart contains a negative price, zero quantity, and an empty list. Distinguish data-shape errors, expected business errors, and persistence errors. Discuss whether `validateCart` should stop at the first error or accumulate errors like `Validation` when a user is editing a form. Explain why that choice does not force `calculateShippingFeeVnd` to know about HTTP.

**Self-check question:** A 40-line function implements a single unified pricing algorithm, whereas a 6-line function both decides free shipping and writes to the DB. Which function definitely needs its responsibility boundary reviewed first? **The 6-line function**, because it mixes a business decision with a side effect; a 40-line length is only a signal to check readability and invariants, not sufficient reason to split.

Functional design proves its worth when source code mirrors **how the business is explained**, helping readers locate rules accurately and follow how data flows through stages. Drawing boundaries around concepts, contracts, and reasons to change yields functions with clear responsibilities that compose naturally and test easily. Line counts remain useful for spotting hard-to-read sections, yet never replace understanding the essence of each decision.
