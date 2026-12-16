# Passing Configuration and Dependent Services Through Explicit Inputs

A function may appear to take only a single value yet still depend on **environment configuration**, the **system clock**, **global variables**, a **database**, or **network services**. Dependencies that do not appear in the function signature make reasoning, testing, and reuse difficult: the same call can return different results depending on external state.

In the **State and Side Effects** chapter of the **FUNCTIONAL_PROGRAMMING** module, we look at **passing configuration and services through explicit inputs** as a key technique for separating *computation logic* from *where data is fetched and I/O is performed*. This is a functional-style form of **dependency injection (DI)**: instead of letting a function look up hidden dependencies on its own, the caller provides the exact values or capabilities the function needs.

**Note on purity:** passing a database-access service via a parameter makes the dependency **explicit**, but does **not** automatically turn a function calling that service into a pure function. The goal is to know where dependencies live, isolate side effects, ensure pure logic receives all required inputs, and design clear execution boundaries.

## Learning Objectives

After this lesson, you will be able to:

1. Identify **hidden dependencies** on configuration, time, randomness, I/O, and shared state.
2. Distinguish **passing configuration data** from **passing a service capable of side effects**.
3. Design function signatures using immutable types and small **port/service interfaces** to express requirements clearly.
4. Build a **functional core – imperative shell** flow: pure business decisions, while adapters perform I/O.
5. Apply **parameter injection**, **factory/closure injection**, and a **composition root** for their intended purposes.
6. Write deterministic tests using a fake clock, fake repository, and per-scenario configuration.
7. Recognize trade-offs regarding dependency lifecycles, concurrency, secret configuration, error handling, and over-abstraction.

## 1. Where Do Hidden Dependencies Appear?

Consider a function that calculates a shipping fee based on a free-shipping threshold:

~~~ts
// Example intentionally containing a hidden dependency.
const GLOBAL_CONFIG = { freeShippingFrom: 500_000 };

function shippingFee(subtotal: number): number {
  return subtotal >= GLOBAL_CONFIG.freeShippingFrom ? 0 : 30_000;
}
~~~

The signature **shippingFee(subtotal)** suggests the result depends only on `subtotal`. In reality, the formula also reads **GLOBAL_CONFIG.freeShippingFrom**. If configuration changes at runtime, the same subtotal can lead to different results:

~~~ts
console.log(shippingFee(450_000)); // 30000
GLOBAL_CONFIG.freeShippingFrom = 400_000;
console.log(shippingFee(450_000)); // 0
~~~

This is not merely a problem of "having a global variable." What matters is that **the actual inputs are not fully expressed**.

Another function might read the clock:

~~~ts
function greeting(): string {
  return new Date().getHours() < 12
    ? "Good morning"
    : "Good afternoon";
}
~~~

Another function might call the network directly:

~~~ts
async function loadProfile(id: string): Promise<unknown> {
  const response = await fetch("/api/profiles/" + encodeURIComponent(id));
  if (!response.ok) throw new Error("Failed to load profile");
  return response.json();
}
~~~

These three functions differ in dependency type, yet raise the same question for readers: **what does it need beyond the visible parameters?**

| Dependency | Examples of hidden sources | Common consequences |
| --- | --- | --- |
| Configuration | `process.env`, module variables, singleton config | Hard to reproduce results across environments |
| Time | `Date.now()`, `new Date()` | Tests depend on the time they run |
| Randomness/IDs | `Math.random()`, UUID generator | Hard to reproduce output data |
| External data | Database, `fetch`, filesystem | Requires network or real resources during testing |
| Observation/logging | `console`, telemetry system | Causes side effects even if return value is correct |
| Shared state | Mutable cache, singleton, global variable | Calls interfere with one another |

This lesson's solution is to **specify a function's requirements explicitly and move the provider of those requirements outside**.

## 2. Two Kinds of Dependency Passing to Distinguish

### 2.1. Passing Configuration Values: A Data Input

~~~ts
type ShippingPolicy = Readonly<{
  freeShippingFrom: number;
  standardFee: number;
}>;

function calculateShipping(
  subtotal: number,
  policy: ShippingPolicy,
): number {
  return subtotal >= policy.freeShippingFrom
    ? 0
    : policy.standardFee;
}

const defaultPolicy: ShippingPolicy = {
  freeShippingFrom: 500_000,
  standardFee: 30_000,
};

console.log(calculateShipping(450_000, defaultPolicy)); // 30000
~~~

Here, the function receives **all necessary facts**. When `policy` and `subtotal` are unchanged, the function neither reads nor mutates external state; it can be a **pure function**. The return value can be reasoned from inputs, and testing requires no environment mocking.

~~~ts
const campaignPolicy: ShippingPolicy = {
  freeShippingFrom: 400_000,
  standardFee: 20_000,
};

console.log(calculateShipping(450_000, campaignPolicy)); // 0
~~~

Configuration becomes **part of the business model**. Two policies are represented as two independent values; there is no need to mutate a shared variable and restore the old value afterward.

### 2.2. Passing a Service: An Input Representing a Capability

~~~ts
type Profile = Readonly<{
  id: string;
  name: string;
}>;

type ProfileReader = Readonly<{
  findById: (id: string) => Promise<Profile | null>;
}>;

async function displayProfile(
  id: string,
  profiles: ProfileReader,
): Promise<string> {
  const profile = await profiles.findById(id);
  return profile === null
    ? "Not found"
    : "Hello " + profile.name;
}
~~~

`displayProfile` no longer knows whether data is read from **HTTP, SQL, or fake data**. It only requires a capability: **findById**. This is an **explicitly passed dependency**.

However, `displayProfile` is still an **asynchronous function that can perform I/O** via `profiles.findById`. It is **not pure** just because the dependency is passed as a parameter. To keep the logic pure, we can extract the formatting step:

~~~ts
function formatProfile(profile: Profile | null): string {
  return profile === null
    ? "Not found"
    : "Hello " + profile.name;
}

async function displayProfileSeparated(
  id: string,
  profiles: ProfileReader,
): Promise<string> {
  const profile = await profiles.findById(id);
  return formatProfile(profile);
}
~~~

**formatProfile** only processes data and can be tested independently. **displayProfileSeparated** is the orchestration layer that produces side effects through the service. This split illustrates the **functional core – imperative shell** principle.

### 2.3. Summary of Dependency Types

| Dependency type | Explicit input | Can it be pure? | Example |
| --- | --- | --- | --- |
| Immutable value | `policy`, rules, thresholds, state at a point in time | Yes, if the function only computes | `calculateShipping(subtotal, policy)` |
| Capability/service | `clock.now`, `repository.find`, `logger.write` | Calling the service itself can cause effects | `displayProfile(id, profiles)` |
| Data already read from a service | `profile`, `timestamp`, decoded config data | Yes, when computing only on these values | `formatProfile(profile)` |

Important point: **passing data** and **passing a way to access data** are two different design choices. If a computation only needs a timestamp number, consider passing the **timestamp** instead of passing an entire `Clock` object.

## 3. Pure Functions and Functional Boundaries

In functional-style design, start by asking: **what part of the problem can be expressed as a function from data to data?**

Example of a promotion valid only before an expiration date:

~~~ts
type Promotion = Readonly<{
  discountRate: number;
  expiresAtMs: number;
}>;

function discountAmount(
  subtotal: number,
  promotion: Promotion,
  nowMs: number,
): number {
  const active = nowMs < promotion.expiresAtMs;
  return active ? subtotal * promotion.discountRate : 0;
}

const promotion: Promotion = {
  discountRate: 0.1,
  expiresAtMs: Date.UTC(2030, 0, 1),
};

const result = discountAmount(
  200_000,
  promotion,
  Date.UTC(2029, 11, 31),
);
console.log(result); // 20000
~~~

**nowMs** is **data** passed in, not a command to read the time. Therefore `discountAmount` can be tested with any hypothetical timestamp without depending on the running machine's clock.

The orchestration layer is allowed to fetch the timestamp:

~~~ts
type Clock = Readonly<{
  nowMs: () => number;
}>;

function calculateDiscountNow(
  subtotal: number,
  promotion: Promotion,
  clock: Clock,
): number {
  return discountAmount(subtotal, promotion, clock.nowMs());
}

const systemClock: Clock = {
  nowMs: () => Date.now(),
};
~~~

**calculateDiscountNow** calls `clock.nowMs()`, so its result depends on the provided time source. `Clock` can be a side-effecting or stateful service; this is the **adapter/orchestration** layer, no longer a pure function in the strict sense.

### Why Not Always Pass the Entire Clock?

If a set of rules only needs to check **once** at a single point in time, the clearest approach is usually to **read the clock once at the boundary** and pass the same `nowMs` into every calculation:

~~~ts
function evaluateCampaign(
  subtotal: number,
  promotion: Promotion,
  nowMs: number,
): Readonly<{ discount: number; active: boolean }> {
  return {
    discount: discountAmount(subtotal, promotion, nowMs),
    active: nowMs < promotion.expiresAtMs,
  };
}

function evaluateCampaignAtRequestTime(
  subtotal: number,
  promotion: Promotion,
  clock: Clock,
) {
  const nowMs = clock.nowMs(); // Capture a single timestamp for the entire decision.
  return evaluateCampaign(subtotal, promotion, nowMs);
}
~~~

If helper functions call the clock individually, a single business request could observe **slightly different timestamps**, especially near an expiration boundary. An **explicit input snapshot** makes the outcome more consistent.

## 4. Functional-Style Dependency Injection

**Dependency injection** does not require a container, decorators, or a framework. Its core idea is that **the consumer of a dependency does not decide how to construct that dependency**.

There are three common forms.

### 4.1. Parameter Injection: Passing at Every Call

~~~ts
function formatAmount(
  amount: number,
  config: Readonly<{ currencySymbol: string }>,
): string {
  return amount + " " + config.currencySymbol;
}

formatAmount(300, { currencySymbol: "VND" });
formatAmount(300, { currencySymbol: "USD" });
~~~

Pros: dependencies are visible at every call site, easy to read and swap. Cons: if a group of functions all need many dependencies, signatures can become long and repetitive.

### 4.2. Factory Injection: Supplying Dependencies Once and Returning a Function

~~~ts
type AmountConfig = Readonly<{
  currencySymbol: string;
}>;

function createFormatter(config: AmountConfig) {
  return (amount: number): string =>
    amount + " " + config.currencySymbol;
}

const formatVnd = createFormatter({ currencySymbol: "VND" });
console.log(formatVnd(300)); // "300 VND"
~~~

The returned function's **closure** retains access to `config`. This is still **an explicitly provided dependency at creation time**: it does not look up global variables on its own.

However, there is a caveat to note:

~~~ts
const mutableConfig = { currencySymbol: "VND" };
const formatter = createFormatter(mutableConfig);

mutableConfig.currencySymbol = "USD";
console.log(formatter(300)); // "300 USD"
~~~

`Readonly` in TypeScript only restricts **mutations through the reference typed as `Readonly`**; it **does not freeze the object at runtime**. If configuration can be mutated externally, the closure may still observe the new value. When a snapshot is needed, use a truly immutable configuration object or copy the required primitive values into the closure:

~~~ts
function createStableFormatter(config: AmountConfig) {
  const symbol = config.currencySymbol;
  return (amount: number): string => amount + " " + symbol;
}
~~~

### 4.3. Dependency Record: Grouping the Required Capabilities

~~~ts
type AuditLogger = Readonly<{
  info: (message: string) => void;
}>;

type Dependencies = Readonly<{
  clock: Clock;
  logger: AuditLogger;
}>;

function createAuditedOperation(deps: Dependencies) {
  return (operationName: string): number => {
    const startedAt = deps.clock.nowMs();
    deps.logger.info("Starting: " + operationName);
    return startedAt;
  };
}
~~~

The `deps` object makes the group of dependencies **named**. However, this is only syntactic grouping; the returned function **is no longer pure** because it calls `clock`/`logger`.

A good design keeps **minimal necessary dependencies**, such as `Clock` and `AuditLogger`, instead of passing a giant **AppContext** object containing the database, HTTP client, cache, all configuration, and every service in the system.

## 5. Functional Core – Imperative Shell: Order Placement Example

This pattern is useful when a program needs both clear business logic and unavoidable I/O:

~~~mermaid
flowchart TB
    A["Input request / event"] --> B["Imperative shell: read data, config, time"]
    B --> C["Functional core: pure decision"]
    C --> D["Result: data and decision"]
    D --> E["Imperative shell: save / log / send response"]
~~~

We will implement a minimal example: determine whether an order request is valid, compute the total amount, and persist via a repository only when valid.

### 5.1. Defining Data and Pure Rules

~~~ts
type OrderItem = Readonly<{
  productId: string;
  unitPriceCents: bigint;
  quantity: bigint;
}>;

type OrderPolicy = Readonly<{
  maxItems: number;
  freeShippingFromCents: bigint;
  shippingFeeCents: bigint;
}>;

type OrderSummary = Readonly<{
  subtotalCents: bigint;
  shippingCents: bigint;
  totalCents: bigint;
}>;

type Decision<T> =
  | Readonly<{ tag: "accepted"; value: T }>
  | Readonly<{ tag: "rejected"; reason: string }>;

function calculateOrder(
  items: readonly OrderItem[],
  policy: OrderPolicy,
): Decision<OrderSummary> {
  if (items.length === 0) {
    return { tag: "rejected", reason: "Order is empty" };
  }
  if (items.length > policy.maxItems) {
    return { tag: "rejected", reason: "Exceeded allowed line items" };
  }
  if (
    items.some(item =>
      item.quantity <= 0n ||
      item.unitPriceCents < 0n ||
      item.productId.trim() === "",
    )
  ) {
    return { tag: "rejected", reason: "Invalid line item" };
  }

  const subtotalCents = items.reduce(
    (sum, item) => sum + item.unitPriceCents * item.quantity,
    0n,
  );
  const shippingCents =
    subtotalCents >= policy.freeShippingFromCents
      ? 0n
      : policy.shippingFeeCents;

  return {
    tag: "accepted",
    value: {
      subtotalCents,
      shippingCents,
      totalCents: subtotalCents + shippingCents,
    },
  };
}
~~~

`calculateOrder` depends only on `items` and `policy`; it does not read time, the database, or global variables. Using `bigint` illustrates integer arithmetic on the **smallest currency unit**; real application code also needs currency rules, rounding, quantity limits, and policy validation.

### 5.2. Declaring Persistence Ports

~~~ts
type StoredOrder = Readonly<{
  id: string;
  totalCents: bigint;
}>;

type OrderRepository = Readonly<{
  save: (order: StoredOrder) => Promise<void>;
}>;

type IdGenerator = Readonly<{
  nextId: () => string;
}>;

type OrderLogger = Readonly<{
  info: (message: string) => void;
  error: (message: string) => void;
}>;

type OrderDependencies = Readonly<{
  repository: OrderRepository;
  ids: IdGenerator;
  logger: OrderLogger;
}>;
~~~

These types describe the required **capabilities**. Nothing says "must use SQL" or "must use a specific logging framework." TypeScript uses **structural typing**, so any object with matching functions can serve as an implementation.

### 5.3. Shell Orchestrating via Passed Dependencies

~~~ts
type PlaceOrderResult =
  | Readonly<{ tag: "placed"; id: string; totalCents: bigint }>
  | Readonly<{ tag: "rejected"; reason: string }>;

function createPlaceOrder(
  policy: OrderPolicy,
  deps: OrderDependencies,
) {
  return async (
    items: readonly OrderItem[],
  ): Promise<PlaceOrderResult> => {
    const decision = calculateOrder(items, policy);

    if (decision.tag === "rejected") {
      return decision;
    }

    const id = deps.ids.nextId();
    const totalCents = decision.value.totalCents;

    await deps.repository.save({ id, totalCents });
    deps.logger.info("Saved order " + id);

    return { tag: "placed", id, totalCents };
  };
}
~~~

**createPlaceOrder** takes the policy and dependencies when creating the function, then returns an orchestration function. `calculateOrder` remains pure; the returned function can cause side effects via the ID generator, repository, and logger.

**Do not assume saving always succeeds:** the example lets exceptions from `repository.save` propagate outward. A production API may convert database errors into a **Result** or specific typed errors, but must distinguish business errors (`rejected`) from operational errors (save failure). Success logging is placed **after `await save`**; if `save` throws, no "Saved" log is emitted.

### 5.4. Where Real Dependencies Are Created: Composition Root

~~~ts
// The adapters below illustrate the application initialization layer.
const inMemory: StoredOrder[] = [];

const repository: OrderRepository = {
  save: async order => {
    inMemory.push(order);
  },
};

let nextNumber = 1;
const ids: IdGenerator = {
  nextId: () => "O-" + nextNumber++,
};

const logger: OrderLogger = {
  info: message => console.log(message),
  error: message => console.error(message),
};

const orderPolicy: OrderPolicy = {
  maxItems: 10,
  freeShippingFromCents: 500_000n,
  shippingFeeCents: 30_000n,
};

const placeOrder = createPlaceOrder(orderPolicy, {
  repository,
  ids,
  logger,
});

// Only when placeOrder is called does the shell run.
// await placeOrder([{ productId: "A", unitPriceCents: 250_000n, quantity: 2n }]);
~~~

The **composition root** is where the application decides which implementations to use and wires dependencies together. In this example, the repository is in-memory; in production, it could be an SQL or HTTP adapter **with the same contract**. `calculateOrder` does not need to change.

**Important:** the in-memory repository in the example only illustrates dependency wiring, not a production storage model: it lacks durability, concurrency locking, transactions, data validation, and recovery mechanisms.

## 6. Testing Without a Real Environment

### 6.1. Testing the Core with Data

~~~ts
const policy: OrderPolicy = {
  maxItems: 3,
  freeShippingFromCents: 300n,
  shippingFeeCents: 20n,
};

const accepted = calculateOrder(
  [{ productId: "A", unitPriceCents: 100n, quantity: 2n }],
  policy,
);

console.assert(accepted.tag === "accepted");
if (accepted.tag === "accepted") {
  console.assert(accepted.value.totalCents === 220n);
}

const rejected = calculateOrder([], policy);
console.assert(rejected.tag === "rejected");
~~~

No database, clock, or logger is needed because the core function only takes data. Two calls with the same immutable data produce the same decision.

### 6.2. Testing the Shell with Fake Dependencies

~~~ts
async function testPlaceOrder(): Promise<void> {
  const saved: StoredOrder[] = [];
  const messages: string[] = [];

  const deps: OrderDependencies = {
    repository: {
      save: async order => {
        saved.push(order);
      },
    },
    ids: {
      nextId: () => "TEST-001",
    },
    logger: {
      info: message => { messages.push(message); },
      error: message => { messages.push("ERR: " + message); },
    },
  };

  const place = createPlaceOrder(policy, deps);
  const result = await place([
    { productId: "A", unitPriceCents: 200n, quantity: 2n },
  ]);

  console.assert(result.tag === "placed");
  console.assert(saved.length === 1);
  console.assert(saved[0]?.id === "TEST-001");
  console.assert(saved[0]?.totalCents === 400n);
  console.assert(messages.length === 1);
}
~~~

The fake repository records entries into an array inside the test; the fake ID generator returns a fixed ID. The test can verify both **the return value** and **side effects performed through ports**. There is no need to mutate global config variables or intercept a singleton.

### 6.3. Testing "Do Not Call Services" on Invalid Branches

~~~ts
async function testRejectedOrderDoesNotSave(): Promise<void> {
  let saveCalls = 0;
  let idCalls = 0;

  const deps: OrderDependencies = {
    repository: {
      save: async () => { saveCalls += 1; },
    },
    ids: {
      nextId: () => {
        idCalls += 1;
        return "TEST";
      },
    },
    logger: {
      info: () => {},
      error: () => {},
    },
  };

  const place = createPlaceOrder(policy, deps);
  const result = await place([]);

  console.assert(result.tag === "rejected");
  console.assert(saveCalls === 0);
  console.assert(idCalls === 0);
}
~~~

This test asks not only "what is the output?" but also **which actions must not happen**. That is a major benefit of explicit dependency boundaries for side-effecting business workflows.

## 7. Passing Dependencies for Clocks, Randomness, and IDs

One common source of flaky tests is **real time**:

~~~ts
function isExpired(expiresAtMs: number, nowMs: number): boolean {
  return nowMs >= expiresAtMs;
}

const expiresAtMs = 1_800_000;
console.assert(isExpired(expiresAtMs, 1_799_999) === false);
console.assert(isExpired(expiresAtMs, 1_800_000) === true);
~~~

`isExpired` is pure because time is supplied as a value. When reading the clock is needed:

~~~ts
type TimeSource = Readonly<{
  nowMs: () => number;
}>;

function hasExpired(
  expiresAtMs: number,
  clock: TimeSource,
): boolean {
  return isExpired(expiresAtMs, clock.nowMs());
}

const fakeClock: TimeSource = { nowMs: () => 1_800_000 };
console.log(hasExpired(expiresAtMs, fakeClock)); // true
~~~

Similarly, if a function needs **randomness**, pass an already-generated value or an interface providing random values. However, **never use a predictable fake generator in place of a secure generator for security purposes**, and do not assume every identifier can be replaced by a counter in production.

### Input Type Selection Table

| Logic requirement | Preferred dependency for pure core | Dependency provided to shell |
| --- | --- | --- |
| Expiration check | `nowMs: number` | `clock.nowMs()` |
| Promotional price calculation | `discountRate`, `policy` | configuration provider |
| Random choice from a drawn value | `randomValue: number` in defined domain | appropriate random source |
| Assigning an identifier | already-generated `id: string` | `IdGenerator` |
| Formatting a profile | `profile: Profile \| null` | `ProfileReader` |
| Deciding to persist data | Pure `Command`/`Decision` | `Repository.execute`/`save` |

Separating **fetched data** from **the service that fetches data** usually keeps the rule logic simpler.

## 8. Dependency Lifecycles and Configuration Must Be Clear

Explicit dependency passing solves "what does the function use?" However, an application must also decide "when is a dependency created?" and "how widely is it shared?"

### 8.1. App-Scoped, Request-Scoped, and Operation-Scoped Configuration

Examples:

- **App-scoped:** service endpoints, validated defaults, rarely changing policies.
- **Request-scoped:** `requestId`, request receipt timestamp, authenticated user/tenant info, configuration version applied to the request.
- **Operation-scoped:** a single transaction, temporary counter, cache used only for one computation.

Do not place **requestId** or **tenantId** in a mutable global variable. If two requests interleave, one request's data can leak into the other.

~~~ts
type RequestContext = Readonly<{
  requestId: string;
  tenantId: string;
  nowMs: number;
}>;

function auditLabel(
  context: RequestContext,
  action: string,
): string {
  return "[" + context.tenantId + "/" + context.requestId + "] " + action;
}

const a: RequestContext = {
  requestId: "r-a",
  tenantId: "team-a",
  nowMs: 1000,
};
const b: RequestContext = {
  requestId: "r-b",
  tenantId: "team-b",
  nowMs: 2000,
};

console.log(auditLabel(a, "Create")); // [team-a/r-a] Create
console.log(auditLabel(b, "Create")); // [team-b/r-b] Create
~~~

With explicit inputs, independent computations do not contend over a shared "currentTenant" variable. However, that **does not automatically guarantee authorization**: the data-access layer must still enforce permissions and tenant boundaries when interacting with the real system.

### 8.2. Loaded Once or Dynamically Updated Configuration?

If configuration must remain **stable throughout a request**, capture a snapshot and pass it down to functions. If the application needs **dynamic configuration updates**, express clearly where the new version is read and when requests are allowed to observe changes.

~~~ts
type FeatureFlags = Readonly<{
  enableGiftWrap: boolean;
}>;

function createRequestOptions(flags: FeatureFlags) {
  const enableGiftWrap = flags.enableGiftWrap;

  return () => ({
    allowGiftWrap: enableGiftWrap,
  });
}
~~~

Here, the boolean value is captured when the function is created, so the same request will not unexpectedly switch rules if a source config object is mutated. Choose **snapshot vs. live read** intentionally, rather than relying on accidental closure behavior.

### 8.3. Do Not Pass the Entire Application Object to Every Function

A type like the following is too broad:

~~~ts
type GiantContext = Readonly<{
  // Suppose this contains every service in the system.
  database: unknown;
  cache: unknown;
  payments: unknown;
  logger: unknown;
  clock: unknown;
  config: unknown;
}>;
~~~

If a function only needs a clock, pass **Clock** or directly **nowMs**. The more capabilities granted, the harder it is to know what a function can do and the easier it is to have hidden dependencies **inside an explicit yet oversized object**. Small dependency contracts make code reviews and testing more accurate.

## 9. Controlling Errors and Side-Effect Ordering

**Passing services via inputs** makes side-effect capabilities explicit, but does not automatically solve failure handling.

### 9.1. Distinguishing Business Errors from Operational Errors

In the order placement example:

- **rejected** is a computed result based on input data and policy: empty order, too many lines, invalid line item.
- **repository.save failure** is an operational error: dropped connection, timeout, write conflict, unavailable resource.

We can choose a rule such as:

~~~ts
type SaveOutcome =
  | Readonly<{ tag: "saved"; id: string }>
  | Readonly<{ tag: "failed"; reason: string }>;

async function saveWithOutcome(
  order: StoredOrder,
  repository: OrderRepository,
): Promise<SaveOutcome> {
  try {
    await repository.save(order);
    return { tag: "saved", id: order.id };
  } catch {
    return { tag: "failed", reason: "Could not save order" };
  }
}
~~~

This snippet hides infrastructure error details from the business result; in a real system, the underlying error still needs to be recorded on an appropriate observability channel without leaking sensitive information. Do not catch and turn **all** errors into "retryable failure": a programming bug can also be swallowed if a `catch` block is too broad.

### 9.2. Side-Effect Ordering Must Be Intentional

In an operation that saves an order and sends a notification:

~~~text
1. Check business conditions.
2. Generate identifier.
3. Save order.
4. Send notification if saving succeeded.
~~~

Swapping steps 3 and 4 can cause users to receive an "order placed" notification even though data was never saved. If saving succeeds and sending the notification fails, a plan for **retries**, **idempotency**, or an appropriate event-delivery guarantee like the **outbox pattern** is needed in systems with strong consistency requirements.

This is the responsibility of the **imperative shell/orchestration**, not pure functions. Injecting services does not guarantee atomicity, does not turn an I/O sequence into a transaction, and does not automatically prevent duplicate side effects.

### 9.3. Dependency Injection Does Not Mean Lazy Evaluation

~~~ts
function createService(reader: ProfileReader) {
  return (id: string) => reader.findById(id);
}

const service = createService({
  findById: async id => ({ id, name: "Demo" }),
});
~~~

Here, creating **service** does not call `reader.findById`; the call happens only when **service(id)** is executed. However, that is due to the **specific factory/closure design**. If `createService` had called `reader.findById` immediately inside itself, I/O could begin at initialization time.

**There is no rule that DI automatically makes I/O lazy or run-once.** Laziness, memoization, and dependency lifecycles must be decided separately.

## 10. Raising Separation: Returning Decisions/Commands Instead of Calling I/O

When orchestration rules need tighter testing, the pure part can return **an action plan as data**. The shell interprets that plan and executes I/O.

A simple example:

~~~ts
type OrderCommand =
  | Readonly<{ tag: "do-nothing"; reason: string }>
  | Readonly<{
      tag: "save-order";
      id: string;
      totalCents: bigint;
    }>;

function planOrder(
  items: readonly OrderItem[],
  policy: OrderPolicy,
  generatedId: string,
): OrderCommand {
  const decision = calculateOrder(items, policy);

  if (decision.tag === "rejected") {
    return { tag: "do-nothing", reason: decision.reason };
  }

  return {
    tag: "save-order",
    id: generatedId,
    totalCents: decision.value.totalCents,
  };
}

async function executeOrderCommand(
  command: OrderCommand,
  repository: OrderRepository,
): Promise<void> {
  if (command.tag === "save-order") {
    await repository.save({
      id: command.id,
      totalCents: command.totalCents,
    });
  }
}
~~~

**planOrder** is a pure function when inputs are stable; it does not need the repository. It only returns a decision **described as data**. **executeOrderCommand** is where the side effect happens.

The advantage of this approach is that the plan can be inspected before execution:

~~~ts
const command = planOrder([], policy, "TEST-ID");
console.assert(command.tag === "do-nothing");
~~~

The downside is adding command types, an interpreter layer, and synchronization logic between layers. There is no need to force every small I/O function into a command model; apply it when **auditing, dry-run, decision inspection, replay, or clear separation of actions is needed**.

**Detail to note:** the example takes a pre-generated `generatedId`. If you want to avoid generating an ID when the order is invalid, the planner can produce a decision stating "ID needed" and the shell generates the ID only after the decision is valid, or keep the implementation from section 5. Every boundary choice trades off simplicity against avoiding unnecessary side effects.

## 11. Common Pitfalls

### 11.1. Turning Global Variables into a Global Service Locator

~~~ts
// Pattern to avoid:
// function checkout(items: Item[]) {
//   const repository = ServiceRegistry.resolve("orders");
//   return repository.save(items);
// }
~~~

The dependency has merely moved from a global variable to a **hidden runtime lookup**, rather than appearing in the function signature. A service locator may fit certain plugin systems, but it should not be confused with **explicit parameter injection**.

### 11.2. Passing Too Many Dependencies

A function taking 15 services can be a sign of taking on too many responsibilities. Check whether business logic can be extracted, steps coordinated differently, or a narrower port defined. Bundling 15 services into a `deps` object does not automatically make a design good.

### 11.3. Assuming `Readonly` Guarantees Runtime Immutability

`Readonly` is only a constraint in TypeScript's type system. Nested objects, external references, and data returned from services can still be mutated. Choose snapshots, immutable structures, or ownership rules appropriate for the domain.

### 11.4. Injecting a Service and Claiming the Function Is Pure

A function calling `repository.save` or `clock.now` can have behavior depending on the external environment. **Having explicit inputs facilitates controlling dependencies, but is not the definition of purity**.

### 11.5. Using Fake Tests Instead of Integration Tests

A fake repository tests **orchestration logic**, but does not prove that the real SQL adapter handles transactions, schemas, durability, or timeouts correctly. Integration tests at appropriate boundaries are needed to verify real port contracts.

### 11.6. Mixing Multi-Tenant Config into a Mutable Singleton

If a shared policy is overwritten before each request, two interleaved requests can use the wrong policy. Request/tenant config must be passed at the specific scope, alongside authorization checks at the data-access layer.

### 11.7. Passing Secrets Through Every Layer

API keys, tokens, and passwords are **sensitive dependencies**. Restrict them to adapters or components authorized to use them; do not pass entire secret configs through pure functions that only need rates, thresholds, or business data.

### 11.8. Creating Complex DI Abstractions Prematurely

For small projects, explicit parameters and a simple factory are usually enough. A DI container can help when the dependency graph and lifecycles grow large, but it also adds overhead for navigating code, registering dependencies, and diagnosing configuration errors.

## 12. Design Process for a New Feature

When building a feature involving configuration and I/O, follow this sequence:

1. **List all real inputs**: business data, policies, timestamps, user/tenant, required services.
2. **Identify pure computations**: express data-to-data decisions with clear functions.
3. **Choose how to snapshot data**: read config once, capture a timestamp, pin policy version if consistency is needed.
4. **Declare small ports**: operations such as `findById`, `save`, `nowMs`, or `emitLog`; avoid an oversized application object.
5. **Create adapters at the composition root**: pick real sources and supply them to the shell/factory.
6. **Orchestrate side effects**: define ordering, run conditions, errors, retries, cancellation, and transactions as required.
7. **Test in two layers**: test the pure core with data and the shell with fakes; add integration tests for real adapters.
8. **Measure complexity and performance**: add abstraction layers only when they yield real clarity, control, or reuse.

### Quick Decision Tree

~~~mermaid
flowchart TD
    A["What does the function need beyond current data?"] --> B{"Only a known value?"}
    B -->|Yes| C["Pass explicit value/snapshot"]
    B -->|No| D{"Needs to call an external capability?"}
    D -->|Yes| E["Declare a small port for the service"]
    E --> F["Inject service into shell/factory"]
    F --> G["Separate pure logic from I/O"]
    D -->|No| H["Keep function pure and simple"]
    C --> H
~~~

## 13. Practice Exercises

### Exercise 1 — Finding Hidden Dependencies

Given the snippet:

~~~ts
let discountRate = 0.2;

function finalPrice(price: number): number {
  if (Date.now() % 2 === 0) {
    return price * (1 - discountRate);
  }
  return price;
}
~~~

List all real inputs. Rewrite it to take **discountRate** and **nowMs** explicitly, and explain when the new function can be a pure function.

### Exercise 2 — Choosing Value Passing vs. Service Passing

For four scenarios, decide on the appropriate parameters:

1. Compute remaining days when the current timestamp is already known.
2. Read a customer profile from a database by ID.
3. Format an amount with a currency symbol.
4. Send a notification when an order is saved successfully.

Which belong in the pure core, and which belong in the shell?

### Exercise 3 — Testing with a Fake Clock

Write `isExpired(expiresAtMs, nowMs)` and a wrapper taking `Clock`. Create a `fakeClock` returning a fixed value. Check whether at the timestamp **equal to** `expiresAtMs`, the order is considered expired? Why is this test more stable than using `Date.now()` directly?

### Exercise 4 — Designing a Repository Port

A service needs to find an order and mark it as processed. Define the minimal repository interface, separate the decision function "can it be marked?" from the save function, and describe how to handle `save` failure.

### Exercise 5 — Request-Scoped Configuration

Two tenants A and B have different free-shipping thresholds. Point out the issue if the program uses a global **currentPolicy** variable, then propose an API receiving `policy` per request. What must be watched if configuration can change while a request is being processed?

### Exercise 6 — Designing a Shell Test

From `createPlaceOrder` in section 5, write a fake repository counting `save` calls and a fake ID generator counting `nextId` calls. Call the function with an empty order. Determine how many times both services must be called and the significance of this test.

### Exercise 7 — Distinguishing Explicit DI from Purity

Comment on two statements:

1. "A function taking `Clock` as a parameter is guaranteed to be pure."
2. "A function taking a captured timestamp and computing only on it can be pure."

Provide a counterexample and explain the difference.

### Exercise 8 — Planning Side Effects

After saving an order, the system needs to emit an event and send an email. Build a diagram of the steps, where pure calculation logic sits, and possible failure points. Propose a way to reduce duplicate emails if the client retries the request.

### Answer Hints

- **Exercise 1:** Real inputs include `price`, `discountRate`, and the timestamp read from the system. Change to `finalPrice(price, discountRate, nowMs)`, without reading or mutating external state; the calculation rule can become deterministic.
- **Exercise 2:** (1) Pass `nowMs` and `expiresAtMs` into a pure function; (2) Inject `ProfileReader`/`Repository` into the shell; (3) Pass `currencySymbol`/config to the formatting function; (4) Use `NotificationService` injected into the shell and run after `save` succeeds.
- **Exercise 3:** With the rule `nowMs >= expiresAtMs`, at the exact expiration timestamp it is **expired**. A fake clock makes the test independent of wall-clock time.
- **Exercise 4:** The port can include `findById` and `save`; the state-transition decision based on returned data is a pure function. Save failures must be handled/propagated per the contract rather than falsely reporting success.
- **Exercise 5:** A mutable singleton can be overwritten when two requests interleave. Load the right tenant's policy, create a per-request snapshot/version, and always enforce data authorization.
- **Exercise 6:** An empty order is rejected; both `save` and `nextId` must be called **0 times**, as there is no reason to generate an ID or write data.
- **Exercise 7:** (1) False, `clock.nowMs` can read real time. (2) True if the function only uses immutable inputs and causes no side effects.
- **Exercise 8:** The pure core produces the decision; the shell saves, emits events, and sends email per policy. Retries require an **idempotency key**, sent-status tracking, or an outbox/idempotent-consumer model depending on the required guarantee level.

## Takeaways

- **Passing dependencies explicitly** makes clear **what data** and **what I/O capabilities** a function needs, rather than silently reading global variables or singletons.
- **Passing immutable configuration** into a computation can allow it to be a pure function; **injecting side-effecting services** only makes effects more visible and controllable, **without creating purity by itself**.
- The **functional core – imperative shell** design separates pure decision functions from adapters for reading data, persistence, clocks, and loggers.
- **Parameter injection** is explicit at each call; **factory/closure injection** supplies dependencies once. Place real adapter construction at the **composition root**.
- **`Readonly`** does not make data immutable at runtime. Design scopes and snapshots for configuration, time, and tenants to prevent unexpected dependency changes.
- Fake dependencies enable testing both outputs and which I/O **was or was not called**; integration tests remain necessary to verify real adapters.
- DI does not automatically handle transactions, retries, cancellation, caching, or security. Keep ports small, avoid granting unnecessary capabilities, and preserve clear side-effect ordering.

When configuration values and services are supplied as **named inputs with clear contracts**, programs become easier to understand, test, and decouple from the environment. This is not merely a code-organization technique, but a concrete way to reason about **state, data-reading timing, and side-effect boundaries** in functional programming.
