# Reducing Dependency on Inheritance Hierarchies and Hidden State

## 1. Goal: Making Data, Rules, and Side Effects Visible

In **Data-Oriented Programming (DOP)**, data is represented with explicit contracts, processing is expressed through inputs and outputs, and state mutations are placed at controllable boundaries. A major reason to do this is to reduce reliance on **complex inheritance hierarchies** and **hidden state**.

After this lesson, you will be able to:

1. Recognize when an inheritance hierarchy makes behavior hard to predict or change.
2. Distinguish explicit state from state hidden inside objects, global variables, singletons, or external dependencies.
3. Refactor an example with base classes and subclasses into an explicitly typed data model paired with processing functions.
4. Know when to use **composition**, **tagged unions**, **pure functions**, or keep **interfaces and polymorphism**.
5. Migrate designs incrementally, test behavior, and evaluate performance costs.

The goal is **not to eliminate every class, inheritance, or state**. A class managing a resource, connection, or device can still be an appropriate design. What matters is preventing business rules from accidentally depending on method call order, superclass internals, or data mutations absent from the contract.

## 2. Two Sources of Coupling to Identify

### 2.1. Large Inheritance Hierarchies

Inheritance expresses an "is-a" relationship and reuses behavior. It works well when subclasses genuinely honor the superclass contract. Problems arise when an inheritance tree becomes the primary mechanism for combining multiple independent rules:

~~~text
ShippingQuote
├── DomesticQuote
│   ├── StandardDomesticQuote
│   └── ExpressDomesticQuote
│       └── InsuredExpressDomesticQuote
└── InternationalQuote
    ├── StandardInternationalQuote
    └── ExpressInternationalQuote
~~~

If we add membership discounts, insurance, customer tiers, or regional policies, we may have to create many more classes or push numerous conditionals down into the base class. Either way risks increasing coupling:

- To understand a method's output, you must trace code from a subclass up through multiple superclasses.
- Overriding a method can alter preconditions, postconditions, or side effects invisible to callers.
- Using inheritance to model **independent** choices causes a combinatorial explosion of variants.
- Subclasses may need to know `protected` superclass fields and depend on initialization order.
- A small change in the base class can affect dozens of subclasses with unclear blast radius.

Inheritance is not automatically wrong. When a hierarchy has stable meaning, obeys superclass substitutability, and genuinely extends behavior, inheritance remains valuable. What to avoid is using it to encode every combination of traits that have no "is-a" relationship.

### 2.2. Hidden State

Hidden state is data that can influence a result without being visible from the operation's inputs:

| Source of state | Example | Why hard to predict |
|---|---|---|
| Mutable internal object fields | `this.discountVnd` updated by an earlier method | Calling the same method can yield different outputs based on call history |
| Module variables, singletons | `currentPricingPolicy` modified by another task | Computation depends on shared state outside parameters |
| Time, randomness, environment | `Date.now()`, random number generator, env vars | Tests must control or mock multiple implicit sources |
| I/O buried deep in the model | Method directly queries a database or calls an API | Hard to tell if calculation is synchronous or subject to external latency/errors |
| Mutable shared memory | Two components hold references to the same object array | One component can alter the result of the other |
| Process or cache state | Value depends on a cache populated in a previous turn | Output varies by execution order or runtime environment |

Hidden state does not exist solely in object-oriented programming. A function labeled "utility" that reads a global variable suffers the same issue. The evaluation criterion is **whether inputs, dependencies, and write permissions are expressed explicitly**.

## 3. Starting Example: Shipping Fee Depending on Call History

Suppose a system calculates shipping fees by weight. The following design merges data and processing into objects:

~~~typescript
class ShippingQuote {
  protected discountVnd = 0;

  constructor(public readonly weightGrams: number) {}

  setDiscount(discountVnd: number): void {
    this.discountVnd = discountVnd;
  }

  calculateFeeVnd(): number {
    const base = Math.ceil(this.weightGrams / 1000) * 15_000;
    return base - this.discountVnd;
  }
}

class ExpressShippingQuote extends ShippingQuote {
  override calculateFeeVnd(): number {
    return super.calculateFeeVnd() + 30_000;
  }
}

const quote = new ExpressShippingQuote(1500);
const first = quote.calculateFeeVnd(); // 60_000
quote.setDiscount(10_000);
const second = quote.calculateFeeVnd(); // 50_000
~~~

This example illustrates a problematic design, not complete production code: `setDiscount` lacks input validation, and callers could set a discount exceeding the fee.

To understand the output of `calculateFeeVnd()`, a reader must know:

1. `weightGrams` was set at construction time.
2. `discountVnd` is `protected` state on the base class.
3. Another method can change the discount before fee calculation.
4. The subclass calls `super.calculateFeeVnd()` and adds a surcharge.

Two calls to the same method on the same object return different outputs because of state-mutation history. As more overriding subclasses and rules are added, behavior becomes even harder to trace.

The core issue is not the `class` keyword, but the combination of **concealed mutable data**, **behavior coupled to class hierarchies**, and **incomplete inputs in the function signature**.

## 4. Refactoring Step: Expressing Data and Contracts Explicitly

First, describe the information required to calculate the fee as data. Delivery zone and service type are two independent traits; we do not need a separate class for each combination.

~~~typescript
type Zone = "inner" | "outer";
type ShippingMethod = "standard" | "express";

type ShippingRequest = Readonly<{
  weightGrams: number;
  zone: Zone;
  method: ShippingMethod;
  discountVnd: number;
}>;

type RateCard = Readonly<{
  basePerKgVnd: number;
  zoneSurchargeVnd: Readonly<Record<Zone, number>>;
  expressSurchargeVnd: number;
}>;

type QuoteResult =
  | Readonly<{
      ok: true;
      subtotalVnd: number;
      discountVnd: number;
      totalVnd: number;
    }>
  | Readonly<{
      ok: false;
      reason:
        | "INVALID_WEIGHT"
        | "INVALID_DISCOUNT"
        | "DISCOUNT_EXCEEDS_FEE"
        | "INVALID_RATE_OR_OVERFLOW";
    }>;

function calculateShippingQuote(
  request: ShippingRequest,
  rateCard: RateCard
): QuoteResult {
  if (
    !Number.isSafeInteger(request.weightGrams) ||
    request.weightGrams <= 0
  ) {
    return { ok: false, reason: "INVALID_WEIGHT" };
  }

  if (
    !Number.isSafeInteger(request.discountVnd) ||
    request.discountVnd < 0
  ) {
    return { ok: false, reason: "INVALID_DISCOUNT" };
  }

  const weightUnits = Math.ceil(request.weightGrams / 1000);
  const zoneFee = rateCard.zoneSurchargeVnd[request.zone];
  const expressFee =
    request.method === "express"
      ? rateCard.expressSurchargeVnd
      : 0;

  const subtotalVnd =
    weightUnits * rateCard.basePerKgVnd +
    zoneFee +
    expressFee;

  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    return { ok: false, reason: "INVALID_RATE_OR_OVERFLOW" };
  }

  if (request.discountVnd > subtotalVnd) {
    return { ok: false, reason: "DISCOUNT_EXCEEDS_FEE" };
  }

  return {
    ok: true,
    subtotalVnd,
    discountVnd: request.discountVnd,
    totalVnd: subtotalVnd - request.discountVnd,
  };
}
~~~

**Assumptions of the example:** unit prices, surcharges, and discounts use Vietnamese Dong represented as integers; weight rounds up per 1,000 grams; fees in `RateCard` are validated as non-negative safe integers at the config-loading boundary; `zone` and `method` must be validated when data arrives from JSON or external systems. TypeScript type tags do not replace runtime data validation. In systems with other rounding rules or currencies, document the corresponding units and pricing policies explicitly.

Benefits of this representation:

- The function signature shows both **request data** and **pricing policy** are inputs.
- Fee calculation does not depend on whether someone called `setDiscount` beforehand.
- Delivery zone and shipping method are **composed as data** rather than subclasses.
- Error outcomes are part of the contract; callers can handle them via `ok` and `reason`.
- The same data can be passed into the function in tests, batch jobs, or simulation tools.

Given valid inputs and policies, the function has no side effects and returns the same output for the same inputs. This property is commonly called a **pure function**. Renaming a function to `calculate` does not make it pure if it still reads a singleton or mutates an object internally.

### Testing with an Example Table

Suppose the policy is:

~~~typescript
const rates: RateCard = {
  basePerKgVnd: 15_000,
  zoneSurchargeVnd: { inner: 0, outer: 8_000 },
  expressSurchargeVnd: 30_000,
};
~~~

| Input | Expected output |
|---|---|
| 1,500 g, inner zone, standard, 0 discount | `subtotalVnd = 30_000`, `totalVnd = 30_000` |
| 1,500 g, inner zone, express, 10,000 discount | `subtotalVnd = 60_000`, `totalVnd = 50_000` |
| 1,500 g, outer zone, express, 0 discount | `totalVnd = 68_000` |
| Weight equal to 0 | Error `INVALID_WEIGHT` |
| Negative discount | Error `INVALID_DISCOUNT` |
| Discount greater than fee before discount | Error `DISCOUNT_EXCEEDS_FEE` |

Cases sit side by side for easy comparison, without instantiating objects, calling setters, or starting a database. Another important check is calling the function twice with identical inputs and verifying the output does not change.

## 5. Separating Computation from I/O and State Mutation Authority

In real applications, data must be fetched from APIs, files, or databases, and results must sometimes be saved. We cannot eliminate external world state, yet we can maintain clear boundaries:

~~~text
  API / database / file
           |
           v
  Read + validate inputs
           |
           v
  ShippingRequest + RateCard
           |
           v
  calculateShippingQuote(...)
           |
           v
  QuoteResult / error rules
           |
           v
   Persist result / respond
~~~

A thin orchestration layer or application function can handle I/O:

~~~typescript
interface ShippingRepository {
  readRequest(id: string): Promise<ShippingRequest>;
  saveQuote(id: string, result: Extract<QuoteResult, { ok: true }>): Promise<void>;
}

interface RateProvider {
  loadRates(): Promise<RateCard>;
}

async function calculateAndSaveQuote(
  requestId: string,
  shippingRepo: ShippingRepository,
  rateProvider: RateProvider
): Promise<QuoteResult> {
  const [request, rates] = await Promise.all([
    shippingRepo.readRequest(requestId),
    rateProvider.loadRates(),
  ]);

  const result = calculateShippingQuote(request, rates);
  if (result.ok) {
    await shippingRepo.saveQuote(requestId, result);
  }
  return result;
}
~~~

In this example, `readRequest` and `loadRates` must validate data at the boundary before returning the declared types. `saveQuote` is an explicit side effect. In production, you also need to consider **rate card versioning**, recording which version produced the quote, concurrency, and handling save failures; purity of the quote function **does not create atomicity** for the save operation.

I/O dependencies are passed as parameters so substitutes can be used in tests. Declaring an `interface` here does not conflict with data-oriented thinking: interfaces describe interaction contracts at boundaries, while business calculations remain grounded in explicit data.

### What About State That Needs to Change?

Application state can be managed with a transition function:

~~~typescript
type QuoteState = Readonly<{
  lastRequestId: string | null;
  successfulCount: number;
}>;

type QuoteEvent =
  | Readonly<{ kind: "quote-saved"; requestId: string }>
  | Readonly<{ kind: "quote-failed" }>;

function evolveQuoteState(
  current: QuoteState,
  event: QuoteEvent
): QuoteState {
  if (event.kind === "quote-saved") {
    return {
      lastRequestId: event.requestId,
      successfulCount: current.successfulCount + 1,
    };
  }
  return current;
}
~~~

This function returns the **next state** rather than mutating input data. To keep counts accurate in multi-process environments, the storage layer must still handle concurrent updates, duplicate writes, and duplicate events. This separates **state transition rules** from **state persistence mechanisms**.

## 6. Choosing Composition, Tagged Unions, or Polymorphism?

Do not convert an entire inheritance tree into one giant struct packed with dozens of boolean flags. Examine the nature of each axis of variation.

### 6.1. Composition: Combining Independent Traits

If delivery zone, priority level, and insurance are business-independent, represent them as data or small functions and combine them by clear rules:

~~~typescript
type ShippingOptions = Readonly<{
  express: boolean;
  insured: boolean;
  weekendDelivery: boolean;
}>;

function addServiceFees(
  baseVnd: number,
  options: ShippingOptions,
  expressFeeVnd: number,
  insuranceFeeVnd: number,
  weekendFeeVnd: number
): number {
  return (
    baseVnd +
    (options.express ? expressFeeVnd : 0) +
    (options.insured ? insuranceFeeVnd : 0) +
    (options.weekendDelivery ? weekendFeeVnd : 0)
  );
}
~~~

This is an illustrative fee addition, excluding value validation or business constraints. If "weekend delivery" is unavailable in a region, document that constraint in the validation contract. **Composition** separates independent axes without creating one class per combination.

### 6.2. Tagged Unions: Variants with Different Data Shapes

When each variant requires different fields, a discriminant field lets the compiler verify every branch:

~~~typescript
type DeliveryDestination =
  | Readonly<{ kind: "domestic"; provinceCode: string }>
  | Readonly<{
      kind: "international";
      countryCode: string;
      customsDeclarationId: string;
    }>;

function destinationLabel(d: DeliveryDestination): string {
  switch (d.kind) {
    case "domestic":
      return "Province: " + d.provinceCode;
    case "international":
      return "Country: " + d.countryCode;
    default: {
      const unreachable: never = d;
      return unreachable;
    }
  }
}
~~~

Here, a domestic order is not forced to carry `customsDeclarationId`; an international order must provide it in the type. The `never` branch helps catch unhandled new variants at compile time. When reading external JSON, still validate runtime types and properties before treating data as `DeliveryDestination`.

**Limitation:** tagged unions shine when the set of variants is relatively controlled by the module. If third parties must plug in new behaviors without editing central code, polymorphism or a strategy registry can be more flexible.

### 6.3. Polymorphism and Interfaces: Behavior That Truly Needs Extension

A `PaymentGateway` interface with implementations for Stripe, an internal payment gateway, or a test stub is often completely appropriate. Classes can manage authentication, connection lifecycles, retries, and external protocols. The key questions are:

- Are data and variants a **known finite set**? Consider unions and processing functions.
- Are independent factors **combined** together? Consider composition.
- Are there multiple **behavioral implementations with lifecycles, I/O, or plugins**? Interfaces/polymorphism can be helpful.
- Can every subclass genuinely substitute for its superclass without breaking preconditions or promised outputs? If not, reconsider inheritance.

Data-oriented thinking evaluates **contract explicitness**, not design scores based on how many `class` keywords remain.

## 7. Uncovering Hidden State in a Running System

When encountering a function with unpredictable results, do not look only at its signature. Trace what the function reads and writes:

| Sign | Question to check | How to clarify |
|---|---|---|
| `this.*` mutated in multiple methods | What call history affects the result? | Pass current state and return new state; or narrow write permissions |
| `static mutable`, module variables | Who is allowed to change the value? | Pass config/snapshot via parameters or manage ownership explicitly |
| Calling clock, random deep in function | Which moment in time does the result depend on? | Pass `now`, seed, or clock service at the boundary |
| Reading DB inside calculation | Can reading and computing be separated? | Read in adapter, call processing function with validated data |
| Multiple listeners mutating the same record | Who owns the right to change data? | Design an owner, message protocol, or controlled update region |
| Subclass overriding base method | Does it alter rules or side effects? | Move decisions into data and separate functions, or standardize polymorphic contracts |

For example, an expiration rule written like this is hard to test:

~~~typescript
// Hard to reproduce because it depends on system time.
function isExpiredImplicit(expiresAtMs: number): boolean {
  return Date.now() >= expiresAtMs;
}

// Complete inputs, easy to test boundary cases.
function isExpired(
  expiresAtMs: number,
  nowMs: number
): boolean {
  return nowMs >= expiresAtMs;
}
~~~

The application still needs to read the clock, yet reading it once at the boundary and passing the timestamp to multiple calculations makes outcomes across a single processing turn more consistent. If distributed systems use different clocks, you must also determine the authoritative time source and acceptable skew.

## 8. Migration Roadmap from an Existing Design

Migration should start on one flow with clear requirements and testability. There is no need to delete an entire class hierarchy at once.

**Step 1 — Pick an easily observable behavior.** For example, `calculateFeeVnd()`. Record several input/output cases currently accepted in production, including error cases.

**Step 2 — Map dependencies.** List superclass/subclass fields read, mutable state, external services, time, caches, and conditions affecting the output.

**Step 3 — Build the logical data model.** Define units (grams, VND), value domains, statuses, and policies. Separate source facts from recomputable values.

**Step 4 — Extract the computation.** Write a function taking complete inputs and returning a result or error. Once implemented, compare outputs against the old behavior using the recorded examples.

**Step 5 — Isolate I/O and mutation authority.** Keep adapters reading data and writing results on the outside. If mutable state is needed, determine where ownership lives and when updates occur.

**Step 6 — Switch call sites incrementally.** You can keep the old class as a temporary adapter: it forwards data to the new function and returns the result; once all call sites migrate, remove the legacy implementation path.

**Step 7 — Measure impact and clean up.** Check object allocation counts, latency, and race conditions if applicable. Remove unused methods/fields to avoid maintaining two parallel rule sources.

### Appropriate Verification Methods

| Check type | What to prove |
|---|---|
| Example-based tests | Prices, discount rules, and edge cases match the contract |
| Property-based tests | Fees are non-negative, valid discounts never increase total; same inputs yield same outputs |
| Behavioral parity tests | For defined inputs, the new function and legacy system match, excluding intentional business changes |
| Integration tests | Loading config, validating data, persisting quotes, and handling I/O errors work properly |
| Concurrency tests | Two concurrent write requests do not lose updates or use stale pricing policies |
| Performance measurements | End-to-end latency, allocations, and memory fit the workload |

Do not write tests merely to mirror function structure. Test **business contracts** and the side effects that must genuinely hold.

## 9. Performance and Memory Design Considerations

Separating data from processing also prepares for memory-level data-oriented optimizations:

- When data is represented as plain records, it is easy to inspect **which fields are read, which are written**, and access frequency.
- For large datasets, scattered heap-allocated objects can be replaced with arrays or columnar structures (SoA) if measurements show locality gains.
- Independent transformations lend themselves more easily to **batch processing**, potentially aiding vectorization/SIMD or work partitioning.
- ECS can fit when many entities are processed by component sets, though it is unnecessary for ordinary pricing logic or CRUD.

However, functions returning new data can introduce extra allocations and copies. Latency-sensitive loops sometimes need in-place updates within a clearly owned region. Meanwhile, stuffing all processing into one giant `switch` or dynamic map lookups can also hurt readability and add runtime cost.

**Practical rule:** separate business contracts first; choose data layout and update strategies based on measured workloads. Never conclude that explicit data models or pure functions are always faster than polymorphism. Latency also depends on runtime, GC, CPU caches, implementation details, and I/O.

## 10. Common Mistakes When Dropping Inheritance

| Mistake | Consequence | How to adjust |
|---|---|---|
| Replacing an entire class tree with one struct full of flags | Easy to create invalid state combinations | Use unions for mutually exclusive variants; validate cross-flag constraints |
| Moving all logic into one thousand-line `switch` | Violates locality of knowledge and hurts maintainability | Split small transformations by rule; keep orchestrator simple |
| Moving class fields into global variables | State remains hidden and shared | Pass data and policies as parameters; manage ownership |
| Calling a function "pure" while it mutates an input array | Callers suffer unexpected side effects | Copy intentionally or document an in-place update contract |
| Achieving immutability by copying everything | CPU, memory, and GC overhead can be high | Use structural sharing, batching, or controlled mutation regions |
| Removing I/O interfaces just to "avoid OOP" | Adapters and tests become hard to swap | Keep purposeful interfaces at communication boundaries |
| Keeping two pricing implementations too long during migration | Rules drift between old and new versions | Cross-check outputs, migrate callers gradually, remove one safely |
| Trusting TypeScript types to block bad JSON | Corrupt data can leak into calculations | Validate at runtime at inputs and configuration loads |

## 11. Guided Practice

### Exercise 1 — Spotting Hidden State

Given a `ShoppingCart` class with mutable `items` and `discountCode`, plus `addItem()`, `applyCoupon()`, and `total()` methods. List every piece of data affecting `total()`, identify which calls change its output, and rewrite the signature of a total-calculation function with explicit inputs.

**Success criteria:** totals can be recomputed solely from a cart record, pricing policy, and validated discount info, independent of setter call order.

### Exercise 2 — Choosing a Model Over an Inheritance Tree

A system has `StandardTicket`, `VIPTicket`, `OnlineTicket`, `VIPOnlineTicket`, and `RefundableVIPOnlineTicket`. Distinguish "ticket tier," "issuance channel," and "refundability." Identify which axes are independent, which have constraints, and propose a data model avoiding one class per combination.

**Success criteria:** invalid ticket combinations cannot be constructed; justify why composition or a union is used for each axis.

### Exercise 3 — Cutting I/O Out of Business Logic

Take a method that reads the current time, queries the database, and decides if a registration is still active. Rewrite it as `isRegistrationActive(registration, nowMs)` plus an application function performing I/O. Test before, exactly at, and after expiration.

**Success criteria:** rules can be tested without the system clock or database, while the orchestration layer reports errors when reading data fails.

### Exercise 4 — Comparing Before and After

For the fee calculation in this lesson, add a weekend surcharge rule. Implement the same rule using inheritance and using an explicit data model. Compare the number of places modified, new test cases, observability, and allocations on representative data.

**Success criteria:** conclusions are backed by evidence on readability and measurements; do not assume either approach is faster by default.

## 12. Self-Assessment Checklist

- [ ] Names, units, and value domains of data are clearly documented in the contract.
- [ ] Readers can determine which data affects an output without tracing multiple setters.
- [ ] Dependencies such as config prices, time, and database records are passed/read at clear boundaries.
- [ ] Processing rules can be tested independently of I/O where appropriate.
- [ ] Independent axes of variation are not forced into a combinatorial inheritance tree.
- [ ] Unions or data structures do not permit creating meaningless business states unchecked.
- [ ] Ownership and locations allowed to mutate state are defined.
- [ ] Remaining uses of interfaces/polymorphism have clear technical or business reasons.
- [ ] If optimizing performance, workloads were measured and outputs verified before and after changes.

## Conclusion

**Reducing dependency on inheritance hierarchies and hidden state** means making data, rules, and side effects visible and verifiable. Start with one concrete behavior, identify every piece of information affecting the result, express them as a data contract, extract the calculation, and isolate I/O. Use composition for independent traits, tagged unions for differently shaped variants, and keep polymorphism when behavior extension or resource management genuinely calls for it. Good design is measured not by eliminating all objects, but by how easily the system can be understood, tested, changed, and measured at reasonable cost.
