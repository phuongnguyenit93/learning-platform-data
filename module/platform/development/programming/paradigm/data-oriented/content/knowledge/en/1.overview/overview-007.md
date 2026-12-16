# Distinguishing Data-Oriented Programming from Data-Driven Programming and Domain-Driven Design

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Data-Oriented Programming** (DOP), **data-driven programming**, and **Domain-Driven Design** (DDD) by the goals and design questions each approach addresses.
2. Recognize whether a program that *uses data*, *is configured by data*, or *models a business domain* actually applies DOP.
3. Build a combined example: explicit data contracts, transparent processing functions, validated configurable rule sets, and bounded domain modeling.
4. Know how to select and combine these methods without confusing DOP with Data-Oriented Design, data-driven decision making, or event-driven architecture.
5. Explain why organizing data for **understandability and testability** is related to—yet not synonymous with—optimizing **memory layout, locality, ECS, batch processing, and SIMD**.

## 1. All Talking About "Data," Yet Answering Different Questions

In architecture discussions, three statements often cause confusion:

- "We do **data-oriented**: data is organized explicitly and processing functions are separated."
- "The system is **data-driven**: changing a fee tier in the config table changes the calculated fee."
- "We apply **DDD**: we clearly define the Shipping domain, business rules, and responsibility boundaries."

All three can be true in the **same system**, because they examine different dimensions.

| Approach | Core Question | Primary Focus | Desired Outcome |
|---|---|---|---|
| **Data-Oriented Programming (DOP)** | How is data represented, validated, passed, and transformed to stay understandable and controllable? | Data structures and contracts; processing functions; state mutation ownership; I/O boundaries | Explicit processing flows, reduced implicit mutable state, easier testing and composition of transformations |
| **Data-driven programming** | Can a dataset, configuration, or rule table determine *which parameters/behavior branches* are applied? | Rule tables, configurations, mappings, declarative models, and an interpreter/execution engine | Updating policies appropriately with minimal code edits to the processing engine |
| **Domain-Driven Design (DDD)** | How does software accurately reflect the concepts, invariants, and boundaries of a complex business domain? | Ubiquitous language, bounded contexts, domain models, entities, value objects, aggregates, business rules | Accurate domain model, strong collaboration with domain experts, meaningful separation of responsibilities |
| **Data-Oriented Design (DOD), performance-oriented** | Where does data reside in memory, which parts does computation access, and in what order? | AoS/SoA layout, locality, cache, batching, ECS, SIMD | Improved performance for measured computations and data volumes |

**Quick distinction:**

- DOP cares about **how data is represented and processed**.
- Data-driven programming cares about **data deciding which behavior is selected**.
- DDD cares about **which behavior is true to the domain and which context a model belongs to**.
- Performance-oriented DOD cares about **how data and computation are arranged for hardware execution**.

Do not assume that having a config table automatically means DOP, having an `Order` class automatically means DDD, or using `Float32Array` guarantees optimal performance. Every claim requires evidence from the actual design.

## 2. Where Does Data-Oriented Programming Place Its Focus?

From the data-oriented programming perspective of this module, we usually begin with four questions:

1. **What is the data?** Which records, lists, values, states, and contracts exist?
2. **When is the data valid?** How are required fields, units, invariants, and versions defined?
3. **How is the data processed?** What inputs does a transformation accept and what output or error does it return?
4. **Who may change data, and where?** Can transformations stay pure, can mutation be isolated, and can I/O be grouped at clear boundaries?

For example, instead of one object reading rates, mutating the order, computing fees, and writing to the database inside the same method, we can describe the flow:

```text
Valid Order + Validated Shipping Fee Policy
                 |
                 v
      calculateShipping(...)   // business computation
                 |
                 v
          Quote or Error
                 |
                 v
       Save / Display / Send   // external side effects
```

The computation can be tested with fixed datasets. Reading configuration and persisting results are I/O, placed where error handling, concurrency control, or monitoring can operate.

A target representation:

\[
f(\text{input},\,\text{defined rules})
\longrightarrow
\text{result or error}
\]

Given the same inputs and rule set, a **pure function** produces the same result and causes no observable side effects.

### 2.1. Data-Centric Does Not Mean "No Behavior"

Sometimes learners mistake DOP for "everything is just JSON with no logic left." In truth, processing logic remains essential. The difference is that operations are **expressed explicitly**, rather than relying on too much hidden state or hard-to-trace paths.

Record structures and handler functions can live in modules with clean APIs; data does not need to be publicly mutable everywhere. Designs still need to encapsulate update rules, input validation, and authorization.

Nor does DOP always forbid in-place changes (*mutation*). For small business data, immutable values aid reasoning; for millions of elements updated every frame, mutation inside a memory region with clear ownership can make more sense.

### 2.2. How Does DOP Differ from Simply "Having Data"?

Nearly every program processes data. Yet a `calculateFee()` method that implicitly reads global variables, checks system time, mutates shared state, and sends an email can hardly be called an **explicit data transformation** merely because it takes a record parameter.

Positive indicators of DOP include:

- Data contracts distinguish raw inputs from validated data.
- State update rules have easy-to-locate homes and clear outputs.
- Computations are independent of databases, environment, or network wherever possible.
- Side effects, mutation, and state ownership are deliberate.
- Tests can pass input data and compare output data directly.

## 3. What Is "Data-Driven Programming"?

In **data-driven programming**, part of the decision logic that might previously have been hard-coded with `if/else` or `switch` is expressed as **data read and applied by a processing engine**.

Suppose shipping fees depend on customer tier and delivery region.

Hard-coded in source:

```typescript
function feeHardcoded(tier: "standard" | "vip", region: "urban" | "remote"): number {
  if (tier === "vip" && region === "urban") return 0;
  if (tier === "vip" && region === "remote") return 20_000;
  if (tier === "standard" && region === "urban") return 30_000;
  return 50_000;
}
```

If the business wants to change the remote fee for standard customers from 50,000đ to 45,000đ, a developer must edit code, test, and deploy a new release—unless the system already has a configuration mechanism.

With data-driven programming, those values and rule-selection conditions can move into a table:

| Customer Tier | Delivery Region | Base Fee | Free When Subtotal Reaches |
|---|---|---:|---:|
| `standard` | `urban` | 30,000đ | 300,000đ |
| `standard` | `remote` | 50,000đ | 600,000đ |
| `vip` | `urban` | 0đ | 0đ |
| `vip` | `remote` | 20,000đ | 250,000đ |

A **generic evaluation engine** receives order details, locates the matching rule row, and computes the amount. Replacing a validated fee table changes outputs without changing the rule-matching logic.

```mermaid
flowchart TD
    A["Policy Table<br/>version v1 / v2"] --> B["Validate Schema<br/>and Invariants"]
    B --> C["Valid ShippingPolicy"]
    D["Quote Request"] --> E["Fee Calculation Engine"]
    C --> E
    E --> F["Shipping Fee or Error"]
```

**Processing code is still required.** Data only changes what was designed to be configurable. If a new rule arrives such as "shipping fee depends on both volumetric weight and hazardous delivery zone," the current engine may lack expressive power. You then must extend the model and algorithm rather than stuffing arbitrary strings into config.

### 3.1. To What Degree Is Something "Data-Driven"?

There are multiple levels:

| Level | What Does Data Control? | Examples | Flexibility |
|---|---|---|---|
| Parameters | Algorithm input values | Tax rates, free-shipping thresholds, multipliers | Low, easy to control |
| Lookup tables | Selecting a known branch | Fees by region and customer tier | Medium |
| Declarative rules | Selecting conditions and operators from an allowed set | DSL filtering orders by defined fields and operators | Higher, needs an engine and strict validation |
| Configurable workflows | Selecting steps and execution order | Approval pipeline per request type | High, must manage state and side effects |

Greater flexibility brings greater demands for config validation, version management, regression testing, editor authorization, and observability.

### 3.2. Distinguish from Other Uses of "Data-Driven"

The phrase *data-driven* also appears in other contexts:

- **Data-driven decision making:** business decisions based on metrics, reports, experiments, or analytics. This is a **decision-making practice**, not inherently a software architecture.
- **Data-driven development:** using product metrics, benchmarks, or user behavior to prioritize engineering work. It does not state whether code reads rule tables to drive behavior.
- **Event-driven architecture:** behavior triggered by **events** such as `OrderPaid` or `ItemReserved`. Events carry data, yet the focus is event delivery and handling; it is not synonymous with data-driven configuration.
- **Data pipelines / data processing:** ETL, statistics, or large data streams; a pipeline can be data-configured or have hard-coded processing flows.

When hearing "data-driven," ask: **which concrete data determines what?** Without specifying that, the term quickly becomes vague.

## 4. Domain-Driven Design (DDD) Focuses on Business Meaning

DDD is an approach for building software that faithfully reflects a **business domain**, especially when domain rules are complex, change frequently, and involve teams with differing interpretations.

Questions DDD typically raises:

- Does the business call this concept a **shipping quote**, a **delivery order**, or the **final freight charge**? Do terms mean the same thing across all departments?
- When does a **Shipment** come into existence? When is issuing a shipping label allowed?
- Which rules must stay consistent within a single transactional operation?
- Is an "Order" in Sales the same as an "Order" handled by Accounting?
- Which **bounded contexts** should the system be split into, and what contracts integrate them?

### 4.1. Key DDD Concepts to Know

| Concept | Practical Meaning | Example |
|---|---|---|
| **Ubiquitous Language** | Terms with unambiguous meaning shared between domain experts and developers within a context | Distinguishing "shipping quote" from "collected fee" |
| **Bounded Context** | Boundary within which a model and vocabulary are consistently defined | Ordering, Shipping, Billing |
| **Entity** | Domain object with identity and lifecycle even as attributes change | `Shipment` with tracking ID |
| **Value Object** | Represents a concept by value and invariants, usually immutable | `Money`, `Address`, `Weight` |
| **Aggregate** | Consistency boundary enforcing invariants that must hold together on change | A shipment and its package lines inside one aggregate |
| **Domain Service** | Domain rule that does not naturally belong solely to one entity/value object | Service selecting an eligible carrier option |
| **Repository** | Abstraction to retrieve and persist aggregates when needed | Shipment store |
| **Domain Event** | Meaningful domain occurrence that has happened | `ShippingLabelCreated` |

Not every application needs all of these patterns; forcing every DDD concept onto a simple CRUD app creates unnecessary overhead.

### 4.2. Why Have Bounded Contexts?

The same word "Order" can carry different meanings:

| Bounded Context | Perspective on "Order" | Specific Invariants or Data |
|---|---|---|
| **Ordering** | What the customer ordered, displayed prices, whether the order is accepted | Quantities, promotions, confirmation status |
| **Shipping** | Which packages exist, where to deliver, by which method | Dimensions, address, shipping labels, deliverability |
| **Billing** | Receivables, taxes, adjustments, payments | Invoices, currency, accounting recognition rules |

Forcing all three contexts onto one giant `Order` class causes rules to tangle. DDD encourages clarifying **model ownership** and inter-context exchange. For instance, Shipping can receive a minimal package payload from Ordering instead of directly mutating the entire Ordering Aggregate.

```mermaid
flowchart LR
    O["Ordering<br/>Order, OrderLine"] -->|ShippingRequest DTO| S["Shipping<br/>Shipment, ShippingQuote"]
    S -->|ShipmentCreated event| B["Billing<br/>Invoice, Charge"]
    O -->|OrderAccepted event| B
```

This diagram is an illustrative integration model. In a concrete application, exchange order and event-publishing responsibilities must be designed around business flows, transactional consistency, and data authorization; there is no single integration diagram mandated for every enterprise.

### 4.3. Does DDD Require Behavior to Live Inside Classes?

**No.** In many texts and codebases, a *rich domain model* can use entities containing methods that guard invariants:

```typescript
class Shipment {
  private labelId: string | null = null;

  constructor(public readonly id: string) {}

  createLabel(labelId: string): void {
    if (this.labelId !== null) {
      throw new Error("Nhãn giao hàng đã được tạo");
    }
    if (labelId.trim() === "") {
      throw new Error("Mã nhãn không hợp lệ");
    }
    this.labelId = labelId;
  }
}
```

The exact same rule can also be expressed with data and a state transition function:

```typescript
type ShipmentState = Readonly<{
  id: string;
  labelId: string | null;
}>;

type ShipmentResult =
  | Readonly<{ ok: true; state: ShipmentState }>
  | Readonly<{ ok: false; reason: "ALREADY_LABELED" | "INVALID_LABEL" }>;

function createLabel(
  shipment: ShipmentState,
  labelId: string
): ShipmentResult {
  if (shipment.labelId !== null) {
    return { ok: false, reason: "ALREADY_LABELED" };
  }
  if (labelId.trim() === "") {
    return { ok: false, reason: "INVALID_LABEL" };
  }
  return {
    ok: true,
    state: { ...shipment, labelId }
  };
}
```

Both examples differ in **code organization**, yet enforce the same **domain invariant**: a shipment cannot have a second label created through normal operations.

DDD is judged by **accuracy of the business model and boundaries**, not merely by using `class`. DOP is judged by **explicitness of data and operations**, not merely by using object literals or `JSON`.

> A DOP design lacking invariant protection can corrupt the business domain. A DDD design ignoring data flows and side effects can remain hard to read and hard to test. The two perspectives complement each other.

## 5. End-to-End Example: Calculating Shipping Fees Using All Three Approaches

Let us build a small shipping-fee calculator keeping three goals separate:

1. **DDD:** clearly define "shipping quote," customer tier, delivery region, threshold semantics, and the responsibilities of the Shipping domain.
2. **Data-driven programming:** fees and free-shipping thresholds are stored as a versioned rule set; the engine reads and applies them.
3. **DOP:** inputs, policies, and results have clear contracts; the fee function accepts data and returns results; file, database, and network access stay outside the calculation function.

### 5.1. Define Terms and Business Assumptions

We assume:

- Two customer tiers: `standard` and `vip`.
- Two delivery regions: `urban` and `remote`.
- Order subtotal is a **non-negative integer in VND**, already validly computed upstream by Ordering.
- Shipping fee is determined by **exactly one rule** matching the customer tier and delivery region combination.
- If subtotal is **greater than or equal to** `freeFromVnd`, the fee is 0; if lower, the fee is `baseFeeVnd`.
- Rules in this example do not consider weight, holidays, taxes, additional promotions, or delivery eligibility; those may need to be added in a real application.

The field name `freeFromVnd` is a **domain contract**: is the threshold inclusive or exclusive? Here it is **inclusive**. If a developer writes `>` instead of `>=`, the exact threshold case will be wrong even though the program runs normally.

### 5.2. Representing Data Structures in TypeScript

```typescript
type CustomerTier = "standard" | "vip";
type Region = "urban" | "remote";

type ShippingRequest = Readonly<{
  tier: CustomerTier;
  region: Region;
  subtotalVnd: number;
}>;

type ShippingRule = Readonly<{
  tier: CustomerTier;
  region: Region;
  baseFeeVnd: number;
  freeFromVnd: number;
}>;

type ShippingPolicy = Readonly<{
  version: string;
  rules: ReadonlyArray<ShippingRule>;
}>;

type ShippingQuote = Readonly<{
  policyVersion: string;
  shippingFeeVnd: number;
}>;

type ErrorCode =
  | "INVALID_INPUT"
  | "INVALID_POLICY"
  | "RULE_MISSING"
  | "RULE_CONFLICT";

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; code: ErrorCode; message: string }>;

function fail(code: ErrorCode, message: string): Result<never> {
  return { ok: false, code, message };
}
```

These types serve three roles:

- **Input contract:** a quote request has customer tier, region, and subtotal.
- **Policy contract:** a rule set identified by a version.
- **Output contract:** the fee result always records the applied policy version for explanation and reconciliation.

`Readonly` restricts reassignment at **compile time**. It does not validate JSON from the network or prevent objects from being mutated in JavaScript at runtime. External inputs must be validated at runtime before constructing `ShippingRequest` or `ShippingPolicy`.

### 5.3. Validating Control Configuration Before Use

Configuration data must be validated like any untrusted input. A table containing duplicate rules for the same key or negative fees can yield wrong results.

```typescript
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function isTier(value: unknown): value is CustomerTier {
  return value === "standard" || value === "vip";
}

function isRegion(value: unknown): value is Region {
  return value === "urban" || value === "remote";
}

function isNonNegativeSafeInteger(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value >= 0;
}

function parseShippingPolicy(raw: unknown): Result<ShippingPolicy> {
  if (!isRecord(raw) ||
      typeof raw.version !== "string" ||
      raw.version.trim() === "" ||
      !Array.isArray(raw.rules)) {
    return fail("INVALID_POLICY", "Thiếu phiên bản hoặc danh sách quy tắc");
  }

  const seen = new Set<string>();
  const rules: ShippingRule[] = [];

  for (const entry of raw.rules) {
    if (!isRecord(entry) ||
        !isTier(entry.tier) ||
        !isRegion(entry.region) ||
        !isNonNegativeSafeInteger(entry.baseFeeVnd) ||
        !isNonNegativeSafeInteger(entry.freeFromVnd)) {
      return fail("INVALID_POLICY", "Quy tắc có trường không hợp lệ");
    }

    const key = entry.tier + ":" + entry.region;
    if (seen.has(key)) {
      return fail("RULE_CONFLICT", "Trùng tổ hợp hạng khách và vùng giao");
    }
    seen.add(key);

    rules.push({
      tier: entry.tier,
      region: entry.region,
      baseFeeVnd: entry.baseFeeVnd,
      freeFromVnd: entry.freeFromVnd
    });
  }

  return {
    ok: true,
    value: { version: raw.version, rules }
  };
}

function parseShippingRequest(raw: unknown): Result<ShippingRequest> {
  if (!isRecord(raw) ||
      !isTier(raw.tier) ||
      !isRegion(raw.region) ||
      !isNonNegativeSafeInteger(raw.subtotalVnd)) {
    return fail("INVALID_INPUT", "Yêu cầu báo giá không hợp lệ");
  }

  return {
    ok: true,
    value: {
      tier: raw.tier,
      region: raw.region,
      subtotalVnd: raw.subtotalVnd
    }
  };
}
```

Validation establishes key guarantees:

- **No duplicate rules:** when a combination appears twice, the system rejects the config instead of silently letting "first row wins."
- **Only valid values allowed:** fees and thresholds must be non-negative safe integers in JavaScript `number`.
- **Only contracted fields kept:** unexpected fields in raw JSON are not copied arbitrarily into the internal model.
- **Version preserved:** when changing the policy table, results remain traceable to the exact configuration used.

This function **does not yet require all four combinations** when loading the policy. Missing-rule cases are reported during calculation. In systems requiring policies to cover all combinations, completeness checks can be added when publishing a configuration version.

### 5.4. Writing the Engine as a Pure Transformation

```typescript
function quoteShipping(
  request: ShippingRequest,
  policy: ShippingPolicy
): Result<ShippingQuote> {
  // Assumes request and policy have passed their respective parse functions.
  const rule = policy.rules.find(
    item => item.tier === request.tier &&
            item.region === request.region
  );

  if (rule === undefined) {
    return fail(
      "RULE_MISSING",
      "Không có quy tắc cho hạng khách và vùng giao"
    );
  }

  const shippingFeeVnd = request.subtotalVnd >= rule.freeFromVnd
    ? 0
    : rule.baseFeeVnd;

  return {
    ok: true,
    value: {
      policyVersion: policy.version,
      shippingFeeVnd
    }
  };
}

const rawPolicy: unknown = {
  version: "shipping-2026-v1",
  rules: [
    { tier: "standard", region: "urban",
      baseFeeVnd: 30_000, freeFromVnd: 300_000 },
    { tier: "standard", region: "remote",
      baseFeeVnd: 50_000, freeFromVnd: 600_000 },
    { tier: "vip", region: "urban",
      baseFeeVnd: 0, freeFromVnd: 0 },
    { tier: "vip", region: "remote",
      baseFeeVnd: 20_000, freeFromVnd: 250_000 }
  ]
};

const rawRequest: unknown = {
  tier: "standard",
  region: "urban",
  subtotalVnd: 250_000
};

const parsedPolicy = parseShippingPolicy(rawPolicy);
const parsedRequest = parseShippingRequest(rawRequest);

if (parsedPolicy.ok && parsedRequest.ok) {
  const quote = quoteShipping(
    parsedRequest.value,
    parsedPolicy.value
  );

  // quote:
  // { ok: true, value: {
  //     policyVersion: "shipping-2026-v1",
  //     shippingFeeVnd: 30000
  //   } }
}
```

Now look at the **three design levels**:

| Level | What Happens in the Example |
|---|---|
| **DDD** | Domain terms "shipping quote," VND unit, *inclusive* free-shipping threshold, policy versioning, and missing/conflicting rule semantics |
| **Data-driven** | Changing `baseFeeVnd` in a valid table changes the fee without modifying the `quoteShipping` algorithm |
| **DOP** | Inputs, policies, results, and errors are all explicit data; `quoteShipping` mutates no data and performs no I/O |

For example: changing `baseFeeVnd` for `standard + urban` to 25,000đ in a **new policy version** gives the same 250,000đ subtotal request a fee of 25,000đ. The change resides in policy data, yet should only take effect after the new version passes validation, testing, and appropriate approval.

A naming note: `quoteShipping` produces a **quote** based on the provided data and policy. It does not confirm purchasing delivery service, booking with a carrier, collecting funds, or locking the price. Those decisions belong to other business steps.

### 5.5. When Integrating into a System, DDD and DOP Meet at Boundaries

Suppose there are three bounded contexts:

- **Ordering:** owns order lines and valid subtotals.
- **Shipping:** owns interpretation of delivery regions, quoting policies, and quote validity.
- **Billing:** responsible for receivable amounts, invoices, and payment status.

A quoting flow might proceed as:

```mermaid
sequenceDiagram
    participant O as Ordering
    participant A as Shipping API
    participant P as Policy Store
    participant F as quoteShipping()
    O->>A: Send quote request data
    A->>A: Validate contract and authorization
    A->>P: Fetch active policy version
    P-->>A: Raw policy
    A->>A: Validate and normalize policy
    A->>F: ShippingRequest + ShippingPolicy
    F-->>A: Result<ShippingQuote>
    A-->>O: Quote or Error
```

Naming and drawing boundaries between Ordering and Shipping is a **DDD decision**. Selecting a policy from the config store is **data-driven programming**. Passing validated data into a fee function with an explicit output is **DOP**.

Note that the diagram does not yet handle concerns like currencies other than VND, time-bounded pricing, multiple warehouses, carrier rates, or locking a quote at checkout. When adding those requirements, bounded contexts must agree on contracts and responsibilities before expanding the fee engine.

## 6. A Matrix Showing How Approaches Can Be Independent

DOP and data-driven programming are **two separate axes**. A system can do well on one axis without using the other.

| | Rules Hard-Coded in Source | Rules Driven by Data/Configuration |
|---|---|---|
| **Explicit DOP data processing** | Pure function takes an order, uses fixed conditionals, and returns a quote | Pure function takes an order **and a validated policy**, selects a rule, and returns a quote |
| **Processing with hidden state/dependencies** | Method mutates global variables and computes fees via fixed `if` branches | Method reads dynamic config, mutates hidden state, and computes fees; *data-driven, yet not explicit about data flow* |

DDD is the **business-modeling axis**: any cell in the table can be built atop a well-analyzed domain or a weak business model. A simple system without deep strategic DDD can still use clean DOP; a rich DDD system can choose data-driven rules for selected policies.

Do not view these terms as three "schools" where you must pick only one.

### A DDD Example That Need Not Be Data-Driven

The Inventory domain has an invariant: "cannot issue more than available stock." This rule can be enforced by a function or aggregate method:

```typescript
function issueStock(
  available: number,
  requested: number
): number | null {
  if (!Number.isSafeInteger(available) || available < 0 ||
      !Number.isSafeInteger(requested) || requested <= 0 ||
      requested > available) {
    return null;
  }

  return available - requested;
}
```

This is an **intrinsic domain rule**; there is no need to turn it into configuration letting admins arbitrarily alter "cannot over-issue stock." DDD thinking helps identify the invariant; DOP helps make its execution explicit. Turning every constraint into a config table rarely makes a system better.

## 7. Choosing Techniques by the Nature of the Rule

A helpful distinction is asking which category a rule belongs to:

| Rule Category | Example | Usually Appropriate Implementation |
|---|---|---|
| **Domain invariant that must always hold** | Cannot create two active labels for the same parcel if forbidden by domain | Enforced in aggregate/state-transition function and write boundary |
| **Policy that changes with business needs** | Regional fee tiers, promotion caps, free-shipping thresholds | Versioned rule table + evaluation engine + config validation |
| **Stable transformation** | Summing price lines, filtering records, normalizing data | Function or pipeline taking data and returning results |
| **Decision requiring external information** | Choosing a carrier based on live transit conditions | Orchestration layer fetches external data, then decides from an explicit snapshot |
| **Large-scale compute section** | Updating positions of millions of objects | Consider SoA, batching, locality, ECS, SIMD guided by profiling |

Rules can intersect. For instance, a discount rate configured via data must still be **protected by the domain invariant** "payable total cannot be negative" and **input validation** "discount rate must be within allowed bounds." Using a rule table never justifies skipping those safeguards.

## 8. Common Confusions and How to Fix Them

### Confusion 1: "Having JSON config means we are doing DOP"

JSON config only proves the system has **configuration data**. If the processing engine reads globals, queries external sources arbitrarily, and mutates shared state, operational transparency remains low.

**Fix:** trace from inputs and config version to outputs; encapsulate validation, make function parameters explicit, and keep I/O out of pure logic whenever possible.

### Confusion 2: "DDD means database design or naming entities"

DDD does not stop at `Order` and `Shipment` tables or drawing ERDs. Bounded contexts, ubiquitous language, domain invariants, and how teams use concepts are what matter. Two systems sharing the exact same database schema can have very different domain models.

**Fix:** consult domain experts on data semantics, valid states, state transition rules, and differences across contexts.

### Confusion 3: "DDD requires OOP, while DOP eliminates OOP"

DDD is often illustrated with rich object models, yet is not tied to a single language construct. An entity can be guarded by pure state-transition functions and strict module boundaries. Conversely, an immutable class with side-effect-free methods can achieve explicit data handling too.

**Fix:** evaluate contracts, invariant enforcement, and concrete dependency flows rather than judging solely by language keywords.

### Confusion 4: "Rule tables completely replace business code"

A configuration can only express operators and fields that the engine understands. If config allows executing arbitrary code like `eval` or loading unchecked scripts, the system risks security, consistency, and verifiability issues.

**Fix:** start with a **restricted rule vocabulary**, schema validation, semantic checks, edit permissions, pre-release testing, and rollback to prior versions. For highly complex policies, adopt a dedicated rule engine or workflow only with clear justification.

### Confusion 5: "DOP is always fast because it says 'data-oriented'"

"Data-oriented" is used in two perspectives:

- **DOP:** explicit data representation and transformation, reducing hard-to-manage mutable state.
- **Performance-oriented DOD:** optimizing data layout for access patterns, CPU caches, and multi-element operations.

A pure transformation can allocate many copies and become slow on huge datasets. An in-place SoA update loop can be fast, yet not pure. Both can be right within their intended scopes.

### Confusion 6: "Data-driven" equals "using AI or analytics"

Running machine learning models or reading business dashboards is not necessarily data-driven *programming*. In software architecture, the question is **which values or expressions in data determine software behavior**, and which engine interprets them.

## 9. Connecting DOP with Data-Oriented Design at the Performance Layer

The Data-Oriented Programming module also examines data layout, locality, ECS, batch processing, and SIMD. You must separate **architectural benefits** from **performance benefits**.

Suppose a game has one million entities, each with position and velocity. A movement system only needs `x, y, vx, vy`:

```text
Business-data view:
    Entity has Position and Velocity;
    MovementSystem updates Position.

Memory-access view:
    x[]  y[]  vx[]  vy[]
    read sequentially and update many elements per pass.
```

Related ideas:

- **Data locality:** data used together is laid out conveniently for CPU access, reducing unnecessary loading of unrelated data in certain workloads.
- **Structure of Arrays (SoA):** values of the same field reside in dedicated arrays. With appropriate contiguous array types, this can help scan a few fields across very many items.
- **Batch processing:** one system processes an entire group of elements rather than scattering work across isolated per-entity calls.
- **Entity–Component–System (ECS):** entities carry identity; components hold data; systems execute behavior over entities having matching components. Multiple ECS variants and storage layouts exist.
- **SIMD:** ability to process multiple numeric elements with one instruction class, depending on platform, compiler or runtime, and data organization.

Example illustrating SoA updates:

```typescript
type MotionColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function advance(data: MotionColumns, dt: number): void {
  const n = data.x.length;
  if (data.y.length !== n ||
      data.vx.length !== n ||
      data.vy.length !== n ||
      !Number.isFinite(dt)) {
    throw new Error("Dữ liệu chuyển động không hợp lệ");
  }

  for (let i = 0; i < n; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

`advance` **intentionally mutates arrays in place**. You can still achieve clean data-oriented design when memory buffers are owned and updated at well-defined sites. `Float32Array` exhibits 32-bit floating-point rounding; it is unsuitable as a replacement for exact monetary representation.

Crucially: **SoA is not automatically faster than every AoS layout**, ECS does not automatically guarantee cache efficiency, and SIMD does not appear simply from using typed arrays. Always run benchmarks on representative data, use profilers, and verify correctness before/after optimization.

In the shipping system, quoting can prioritize **DDD for domain clarity + data-driven for fee tables + DOP for testability**. If later you must compute fees across tens of millions of rows and profiling reveals compute time as the bottleneck, only then consider columnar layout or vectorization for that path.

## 10. Combined Architecture in a Real Application

A reference module structure can be organized by responsibility:

```text
shipping/
  domain/
    shipping-types.ts          # Domain concepts and contracts
    quote-shipping.ts          # Pure quoting function
    policy-validation.ts       # Policy data validation
  application/
    request-shipping-quote.ts  # Orchestration: auth, I/O, versioning
  infrastructure/
    policy-repository.ts       # Read/write policy versions
    shipping-api.ts            # External communication adapter
```

This is purely an illustrative layout, not a requirement to create these files during the lesson. Actual module boundaries depend on system scale and style. A simple app may group parts into a few files while still preserving clear responsibilities.

Overall flow:

```mermaid
flowchart TD
    U["Quote Request"] --> V["Validate and Authorize"]
    V --> A["Application Orchestration"]
    R["Policy Repository"] --> A
    A --> P["Validated and Version-Pinned Policy"]
    P --> Q["quoteShipping(request, policy)"]
    V --> Q
    Q --> X{"Result"}
    X -->|Success| S["Save or Return Quote"]
    X -->|Failure| E["Return Contracted Error"]
```

**Who is responsible for what?**

- Domain experts and developers align on the meaning of "quote," delivery regions, effective periods, and invariants. That is DDD's key contribution.
- Policy operators edit only permitted config fields within controlled bounds. That is data-driven programming's strength when policies change frequently.
- Developers ensure data structures, pure calculations, and isolated I/O remain testable. That is DOP's benefit.
- Performance engineers choose how to measure and optimize large-volume paths when verified bottlenecks exist. That is performance-oriented DOD.

### 10.1. Operational Config Governance Is Part of Design

If fee policies live outside source code, you must decide:

1. **Edit permissions:** who can edit the table, and who can approve?
2. **Versioning and effective dates:** which version does a quote use; are historical quotes ever recalculated?
3. **Table completeness:** if a tier/region pair is missing, reject or fall back to a default rule?
4. **Conflicts and precedence:** if multiple rules match, is precedence unambiguously defined?
5. **Release checks:** do schema checks, sample tests, and boundary cases run before activation?
6. **Traceability:** can every quote point back to the exact policy ID/version used?
7. **Rollback:** if a new version is wrong, can you revert to a verified version while preserving history?

Without addressing these, data-driven programming can merely shift bugs from code into configuration, where they are harder to detect.

### 10.2. Enforcing DDD Invariants When Configuration Changes

A configured policy might violate invariants required by the domain. For example:

- Negative fees could make quotes invalid.
- Free-shipping thresholds could use wrong units or exceed contract bounds.
- A policy missing remote-region rules could render orders unquotable.
- Two rules with equal priority could make outcomes depend on file load order.
- Modifying the list of regions could break the meaning of stored historical data.

DDD helps state **what conditions must always hold**; DOP helps design clear validation sites; data-driven programming demands applying those same checks to **configuration data** before activation.

## 11. Three-Layer Testing for the Same Scenario

A testing strategy can be organized by responsibility:

| Layer | Test Examples | Goal |
|---|---|---|
| **Domain model (DDD)** | Cannot charge negative fee; free threshold is inclusive; quoting does not mean funds collected | Protect semantics and invariants |
| **Configuration data (data-driven)** | Reject duplicate rules; reject negative numbers; missing rule returns error; correct version selected | Ensure rule tables are trustworthy |
| **Transformations (DOP)** | Same request and policy yield same result; inputs untouched; structured errors returned | Reproducibility and flow verification |
| **Integration** | Repository returns right policy version, authorization enforced, I/O failures handled | Verify real boundaries |

Examples of boundary cases for `quoteShipping`:

```typescript
const requestAtThreshold: ShippingRequest = {
  tier: "standard",
  region: "urban",
  subtotalVnd: 300_000
};

const policy: ShippingPolicy = {
  version: "test-v1",
  rules: [
    { tier: "standard", region: "urban",
      baseFeeVnd: 30_000, freeFromVnd: 300_000 }
  ]
};

const atThreshold = quoteShipping(requestAtThreshold, policy);
if (!atThreshold.ok || atThreshold.value.shippingFeeVnd !== 0) {
  throw new Error("Tính phí sai tại ngưỡng miễn phí");
}

const belowThreshold = quoteShipping(
  { ...requestAtThreshold, subtotalVnd: 299_999 },
  policy
);
if (!belowThreshold.ok || belowThreshold.value.shippingFeeVnd !== 30_000) {
  throw new Error("Tính phí sai dưới ngưỡng");
}

const missingRule = quoteShipping(
  { tier: "vip", region: "remote", subtotalVnd: 200_000 },
  policy
);
if (missingRule.ok || missingRule.code !== "RULE_MISSING") {
  throw new Error("Phải báo lỗi thiếu quy tắc");
}
```

Tests only verify things meaningful to the business and contract. There is no need to write tests tightly coupled to internal `find` loops or mocking exact implementation steps.

## 12. Scenario Classification Exercises

### Scenario A — Configurable UI Screen

A system reads JSON describing which fields to display and show/hide conditions. Inside the handler, a UI object holds many mutable variables, calls APIs itself, and updates config on its own.

**Question:** Is the system data-driven? Is it definitely DOP? Is DDD mandatory?

**Hint:** Using JSON to pick displayed fields is a sign of *data-driven programming*. However, there is no evidence yet that state and processing flows are expressed explicitly. DDD is only needed to an appropriate degree if complex domain concepts/contexts demand deep modeling.

### Scenario B — Loan Approval Workflow

A bank has underwriting, approval, and disbursement stages. Each stage has its own terminology, permissions, states, and consistency rules. Certain limits/constraints can be configured per product.

**Question:** Where should the three approaches be applied?

**Hint:** DDD defines bounded contexts and loan/state invariants; data-driven programming can configure limits and routing within allowed bounds; DOP clarifies underwriting requests, outcomes, and state transitions. Mandatory authorization and audit rules must never be delegated entirely to arbitrary config.

### Scenario C — Game Simulation

A game stores positions and velocities in `Float32Array` and runs `MovementSystem` over many entities. All gravity constants are hard-coded in source, with no config table.

**Question:** Is this data-oriented or data-driven?

**Hint:** There are clear signs of Data-Oriented Design in memory layout/access and system processing. There is not enough evidence to call it data-driven programming since parameters are hard-coded. Nor can we assume processing is pure or state is free of implicit sharing without inspecting the actual design.

### Scenario D — Same Quoting Function, Swapping Policies

A team has a pure `quoteShipping(request, policy)` function, and policies come from a repository as validated JSON. Domain invariants are verified with tests.

**Question:** Which parts belong to DOP, which to data-driven, and which to DDD?

**Hint:** The function signature and I/O separation reflect DOP; JSON policies determining fee amounts reflect data-driven programming; defining quotes, terminology, and domain invariants belongs to DDD.

## 13. Real-Project Selection Checklist

Before choosing an architecture, answer these questions:

1. **Is the domain complex?** Are terms misunderstood across teams, with many states and invariant rules? If yes, prioritize DDD domain discovery and bounded contexts.
2. **Is operational transparency sufficient?** Can fixed data be passed into computations to reproduce outcomes? If not, improve data contracts, transformation functions, and I/O boundaries per DOP.
3. **What changes frequently?** Do fee tiers/thresholds/lookup tables change often while algorithms remain stable? If yes, consider versioned, schema-validated data-driven rules.
4. **Who may edit policies?** Are validation, approval, observability, and rollback mechanisms in place?
5. **Which invariants must never be overridden by config?** Safety and core business guarantees must be enforced in a trusted layer.
6. **Is there a measured performance bottleneck?** When handling large datasets, measure allocations, CPU, I/O time, cache behavior, and access patterns before changing data layout or adopting ECS/SIMD.
7. **Is the added complexity worth it?** Do not impose rule engines, deep abstraction layers, or heavy aggregates merely to name-drop a methodology.

## 14. Summary

Keep three questions in mind during any design decision:

- **DOP:** "Which processing steps does data pass through, under what contracts, and where is state controlled?"
- **Data-driven programming:** "Which behavioral choices are described as configuration data for the engine to apply?"
- **DDD:** "Which concepts and invariants faithfully match the business, and which model belongs to which context?"

They are **not mutually exclusive**. One system can use DDD to define what "shipping quote" means, data-driven programming to swap versioned fee policies, and DOP to build transformations with explicit, testable inputs and outputs. As compute volume scales, Data-Oriented Design evaluates locality, memory layout, batching, ECS, or SIMD using **real measurements**.

The single most important rule is **identifying the problem you are solving before choosing terminology and techniques**: domain correctness, understandability and testability, flexible policy changes, or high-volume performance. A strong design combines methods according to each part's actual responsibility.
