# Managing Dependencies with Functions, Objects, or Read-Only Environments

In a real-world system, very few features simply take two numbers and return their sum. An order workflow may require a **clock**, **pricing table**, **inventory status**, **configuration source**, **ID generator**, and **persistence port**. How those dependencies enter a program directly affects testability, reusability, side-effect control, and architectural evolution.

In **Functional Programming**, the solution does not require stuffing everything into one object class or abandoning objects altogether. You can pass a **function** when only one behavior is needed, group capabilities into a **dependency object** when clear contracts are required, or pass a **read-only environment** when multiple computations share context. More important than form is clarity: *what does this function need to work, who supplies it, and where do side effects occur?*

This lesson belongs to the **Functional Design** chapter of the `FUNCTIONAL_PROGRAMMING` module. It connects pure functions, immutable data, higher-order functions, composition, Reader, Monad, and the trade-offs of applying functional style to software design.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify **explicit dependencies** and **hidden dependencies** in application code.
2. Pass dependencies via **function parameters**, **factories/closures**, **capability objects**, or **read-only environments**.
3. Compare options by clarity, testability, composability, system scale, and impact of mutable state.
4. Use the `Reader<R, A>` model to express environment-dependent computations, understanding `map` and `flatMap` in this context.
5. Separate **functional core** and **imperative shell**, identifying which functions need mocks/fakes and which can be tested mathematically.
6. Design asynchronous, time, randomness, and I/O dependencies without hiding errors or mismanaging resource lifecycles.
7. Know when **not** to build complex injection frameworks and when a small object contract beats many separate parameters.

## 2. What Is a Dependency?

A function depends on something if its outcome or behavior requires information or capabilities from it. There are two important categories:

- **Data dependencies:** input values, configuration tables, locale, business limits, pre-determined timestamps.
- **Capability/effect dependencies:** reading a database, sending HTTP requests, getting current time, generating IDs, writing logs, creating transactions.

Example:

~~~ts
type Order = {
  readonly id: string;
  readonly subtotalInCents: number;
};

function calculateTotal(
  order: Order,
  taxRate: number
): number {
  return Math.round(order.subtotalInCents * (1 + taxRate));
}
~~~

`calculateTotal` receives required data via parameters. Given identical immutable `order` and `taxRate`, it returns the same result without I/O. The input data is an **explicit dependency**.

Conversely:

~~~ts
let currentTaxRate = 0.1;

function calculateTotalHidden(order: Order): number {
  return Math.round(
    order.subtotalInCents * (1 + currentTaxRate)
  );
}
~~~

The second function reads mutable external state. `calculateTotalHidden(order)` can return different results across calls even when `order` is unchanged. Its signature hides a key input; testing requires controlling global state.

**Purity is not decided solely by having parameters.** A function receiving a `deps` object that calls `deps.save()` still has side effects; a function closing over immutable config can be pure. Look at what it actually **reads/writes** and whether **mutable state is involved**.

## 3. Why Move Dependencies Out of Global State?

Hidden dependencies often look like:

~~~ts
async function createOrderBad(order: Order): Promise<string> {
  const id = Math.random().toString(36);
  const when = Date.now();

  await fetch("/orders", {
    method: "POST",
    body: JSON.stringify({ ...order, id, when })
  });

  return id;
}
~~~

Here `Math.random`, `Date.now`, and `fetch` are capabilities pulled from the external environment. That does not automatically make the function broken, yet it causes several issues:

1. **Hard to reproduce tests:** IDs and timestamps differ on every run.
2. **Hard to swap infrastructure:** cannot use a fake store without monkey-patching globals.
3. **Unclear errors and policies:** the result does not show what happens if the server returns HTTP 500 (since `fetch` does not reject on non-2xx HTTP statuses).
4. **Hard to reuse:** business logic is tied to a specific endpoint and serialization format.
5. **Concurrency risks:** if tests or requests mutate global variables concurrently, they can interfere with one another.

Moving dependencies outward makes the **application boundary** responsible for supplying time, generating IDs, and talking to networks or databases; business logic only describes how to use supplied capabilities.

~~~text
          Application Boundary
    ┌──────────────────────────────┐
    │ Clock / API / DB / Logger    │
    └──────────────┬───────────────┘
                   │ pass dependencies explicitly
                   ▼
    ┌──────────────────────────────┐
    │ Business Feature             │
    │ (decision + orchestration)   │
    └──────────────┬───────────────┘
                   │ input data
                   ▼
    ┌──────────────────────────────┐
    │ Pure Transformation Function │
    └──────────────────────────────┘
~~~

This is the spirit of **dependency injection**: consumers do not create and own all their dependencies directly. You do not need a framework, container, or decorators to apply this principle.

## 4. Approach 1 — Passing Dependencies as Function Parameters

When a computation needs **one small behavior**, pass a function directly:

~~~ts
type Clock = () => number;

function isExpired(
  expiresAtMs: number,
  clock: Clock
): boolean {
  return clock() >= expiresAtMs;
}

const realClock: Clock = () => Date.now();
const fixedClock: Clock = () => 1_700_000_000_000;

isExpired(1_699_999_999_999, fixedClock); // true
~~~

Benefits:

- The signature states the function needs a capability to **get time**.
- Tests can use a fixed clock without sleeping or altering the system clock.
- No need for classes or a DI container for one dependency.

However, `isExpired` is **impure if `clock` reads real time**. It behaves purely if given a fixed, immutable-output clock with no observable effects, yet in many cases it is even better to **pass the already-fetched timestamp as a data value**:

~~~ts
function isExpiredPure(
  expiresAtMs: number,
  nowMs: number
): boolean {
  return nowMs >= expiresAtMs;
}

const nowMs = realClock(); // Side effect / environment read at the edge.
const expired = isExpiredPure(1_699_999_999_999, nowMs);
~~~

Both versions have their place: **passing a clock** fits when an algorithm must actively sample time; **passing a timestamp** fits when you want the business core completely pure.

### Another Example: Pricing Policy as a Function

~~~ts
type DiscountPolicy = (subtotal: number) => number;

const noDiscount: DiscountPolicy = _subtotal => 0;

const tenPercent: DiscountPolicy =
  subtotal => Math.round(subtotal * 0.1);

function totalAfterDiscount(
  subtotal: number,
  discount: DiscountPolicy
): number {
  return subtotal - discount(subtotal);
}

totalAfterDiscount(10_000, tenPercent); // 9_000
~~~

`DiscountPolicy` is a **strategy** passed as a higher-order function. When each policy is pure, `totalAfterDiscount` stays easy to reason about and policies can be swapped without changing the main algorithm.

## 5. Approach 2 — Factories and Closures to Fix Dependencies

If repeated calls use **the same dependency**, passing it every time becomes verbose. We can write a **factory** function taking the dependency once and returning the business function:

~~~ts
type ExchangeRate = (currency: string) => number;

function makeConverter(getRate: ExchangeRate) {
  return (amount: number, currency: string): number =>
    amount * getRate(currency);
}

const stableRates: ExchangeRate = currency => {
  if (currency === "USD") return 25_000;
  if (currency === "EUR") return 27_000;
  throw new Error("Exchange rate not found");
};

const convertToVnd = makeConverter(stableRates);
convertToVnd(2, "USD"); // 50_000
~~~

The **factory** creates a closure capturing `getRate`. Callers pass only `amount` and `currency` afterward. This acts like **partial application** or **API-level currying**: separating configuration arguments from per-call business arguments.

However, closures do not automatically imply immutability:

~~~ts
let currentRate = 25_000;

const unstableConverter = makeConverter(_currency => currentRate);
unstableConverter(2, "USD"); // 50_000

currentRate = 26_000;
unstableConverter(2, "USD"); // 52_000
~~~

Closures capture **references to variables or objects**, rather than magically snapshotting values. For stable dependencies, pass **immutable values** or ensure dependency functions do not read mutable state.

### When to Choose a Factory?

Factories fit when initializing a **specialized service** from capabilities, such as `makeValidator(policy)`, `makeClockAwareRules(clock)`, or `makeReportGenerator(repository)`. Avoid nesting multiple factory layers just to hide simple addition.

## 6. Approach 3 — Dependency Objects

When a feature needs several related capabilities, an object can be more readable than a long parameter list:

~~~ts
type OrderInput = {
  readonly customerId: string;
  readonly subtotalInCents: number;
};

type StoredOrder = OrderInput & {
  readonly id: string;
  readonly createdAtMs: number;
};

type OrderDeps = {
  readonly now: () => number;
  readonly createId: () => string;
  readonly save: (order: StoredOrder) => Promise<void>;
};

function makeOrderService(deps: OrderDeps) {
  return async (input: OrderInput): Promise<StoredOrder> => {
    const order: StoredOrder = {
      ...input,
      id: deps.createId(),
      createdAtMs: deps.now()
    };

    await deps.save(order);
    return order;
  };
}
~~~

In this example:

- `now` provides the clock.
- `createId` provides an ID generation capability.
- `save` is a **persistence port** known to the business layer only by signature.

We can supply real implementations or fakes in tests without modifying `makeOrderService`.

~~~ts
const saved: StoredOrder[] = [];

const createOrder = makeOrderService({
  now: () => 1_700_000_000_000,
  createId: () => "ORD-001",
  save: async order => {
    saved.push(order);
  }
});

// In an async unit test:
// const result = await createOrder({
//   customerId: "C-01", subtotalInCents: 12_000
// });
// result.id === "ORD-001"
// saved.length === 1
~~~

The object groups **multiple functions** into one contract. This is still **functional dependency injection**, differing only in how dependencies are packaged.

### Distinguish Data Contracts from Effect Contracts

~~~ts
type PriceRules = {
  readonly taxRate: number;
  readonly maxDiscountInCents: number;
};

type PricePorts = {
  readonly loadPrice: (productId: string) => Promise<number>;
  readonly saveQuote: (quote: Quote) => Promise<void>;
};

type Quote = {
  readonly productId: string;
  readonly totalInCents: number;
};
~~~

`PriceRules` holds **configuration values**. `PricePorts` holds **capabilities that may cause I/O**. Separating these prevents a "config" object from covertly carrying database-mutating functions.

Some systems prefer narrow **capability interfaces** like `Clock`, `InventoryReader`, and `OrderWriter`. Good design does not need one giant object holding every service in the app.

## 7. Approach 4 — Read-Only Environment

Instead of bundling dependencies into an object that might be mutated arbitrarily, define an **environment** `Env` with a read contract:

~~~ts
type PricingEnv = Readonly<{
  taxRate: number;
  limitInCents: number;
}>;

type Cart = Readonly<{
  subtotalInCents: number;
  requestedDiscountInCents: number;
}>;

function priceCart(
  cart: Cart,
  env: PricingEnv
): number {
  const discount = Math.min(
    Math.max(cart.requestedDiscountInCents, 0),
    env.limitInCents
  );
  return Math.round(
    (cart.subtotalInCents - discount) * (1 + env.taxRate)
  );
}

const env: PricingEnv = {
  taxRate: 0.08,
  limitInCents: 20_000
};

priceCart(
  { subtotalInCents: 100_000, requestedDiscountInCents: 15_000 },
  env
); // 91_800
~~~

A read-only environment is a **named group of parameters** shareable across computations. Here, when `cart` and `env` are stable, `priceCart` is pure.

### `Readonly` Does Not Mean Runtime Freezing

TypeScript `Readonly<T>` blocks property reassignment where the type system sees it, yet **does not freeze objects at runtime**, and applies only shallowly to direct properties. Nested objects or underlying resources can still mutate:

~~~ts
type AppEnv = Readonly<{
  settings: { theme: string };
}>;

const appEnv: AppEnv = {
  settings: { theme: "light" }
};

appEnv.settings.theme = "dark"; // Assignable: nested object stays mutable.
~~~

To restrict deeper mutation, use `DeepReadonly` or immutable data structures along with runtime safeguards. Even when object references stay fixed, an `env.now()` method can still return different results over time.

Thus, "read-only environment" refers to **permission to alter the environment structure**, not a guarantee that the whole computation is pure or all services are immutable.

## 8. Reader: Modeling Environment-Dependent Functions

A more functional view treats a computation needing environment `R` as **a function from environment to result**:

\[
\operatorname{Reader}(R,A) = R\rightarrow A.
\]

Example:

~~~ts
type Reader<R, A> = (environment: R) => A;

type Env = Readonly<{
  readonly prefix: string;
  readonly locale: string;
}>;

const getPrefix: Reader<Env, string> =
  environment => environment.prefix;

const describeLocale: Reader<Env, string> =
  environment => environment.locale.toUpperCase();

const sampleEnv: Env = {
  prefix: "MSG",
  locale: "vi"
};

getPrefix(sampleEnv);      // "MSG"
describeLocale(sampleEnv); // "VI"
~~~

Reader adds no new runtime capability to plain functions: it **names a computational shape**, enabling consistent composition operators. With an immutable environment and pure functions, we can reason using functional laws.

### `map` for Reader

`mapReader` transforms the **result** while preserving the environment requirement:

~~~ts
function mapReader<R, A, B>(
  source: Reader<R, A>,
  f: (value: A) => B
): Reader<R, B> {
  return env => f(source(env));
}

const localized = mapReader(
  describeLocale,
  locale => "Language: " + locale
);

localized(sampleEnv); // "Language: VI"
~~~

This is Functor for Reader. The **identity** and **composition** laws hold with respect to function outputs over all environments:

\[
\operatorname{mapReader}(\mathrm{id},r) \equiv r
\]

and

\[
\operatorname{mapReader}(g,\operatorname{mapReader}(f,r))
\equiv \operatorname{mapReader}(g\circ f,r).
\]

Two Readers may have different **function references** in JavaScript yet remain **behaviorally equal** on every environment.

## 9. `ask`, `pure`, and `flatMap`: Composing Environment Dependencies

Reader can also carry a Monad structure:

~~~ts
const askReader = <R>(): Reader<R, R> => env => env;

function pureReader<R, A>(value: A): Reader<R, A> {
  return _environment => value;
}

function flatMapReader<R, A, B>(
  source: Reader<R, A>,
  next: (value: A) => Reader<R, B>
): Reader<R, B> {
  return env => next(source(env))(env);
}
~~~

Meaning of `flatMapReader`:

1. Run `source(env)` to obtain `a`.
2. Use `a` to select the next computation `next(a)`, which **also needs environment `R`**.
3. Supply the **same `env`** to the next computation.

~~~ts
const greeting: Reader<Env, string> = flatMapReader(
  getPrefix,
  prefix => mapReader(
    describeLocale,
    locale => prefix + " (" + locale + ")"
  )
);

greeting(sampleEnv); // "MSG (VI)"
~~~

Both computations share one context without reading globals. In the pure model, the three Monad laws hold under **extensional equivalence** of functions:

- **Left identity:** `flatMapReader(pureReader(a), f)` is equivalent to `f(a)`.
- **Right identity:** `flatMapReader(reader, pureReader)` is equivalent to `reader`.
- **Associativity:** regrouping nested `flatMapReader` calls does not change the result for the same environment.

Reader works very well for **immutable configuration** and dependencies shared across many computations. However, for `Reader<R, Promise<A>>`, the `flatMapReader` above **does not await Promises**; chaining dependent async steps requires another combinator, commonly called `ReaderTask`/`ReaderAsync` in libraries. Never label every function taking `env` as "pure" merely because it uses the Reader type.

## 10. Three Forms of Passing the Same Dependency

Suppose we need a discount cap to compute a total:

~~~ts
type DiscountRule = Readonly<{ maxDiscount: number }>;

function applyCap(amount: number, maximum: number): number {
  return Math.min(Math.max(amount, 0), maximum);
}

// A. Function passed as dependency.
function byFunction(
  amount: number,
  getMaximum: () => number
): number {
  return applyCap(amount, getMaximum());
}

// B. Capability object.
type DiscountServiceDeps = Readonly<{
  getMaximum: () => number;
}>;

function byObject(
  amount: number,
  deps: DiscountServiceDeps
): number {
  return applyCap(amount, deps.getMaximum());
}

// C. Read-only data environment.
function byEnvironment(
  amount: number,
  env: DiscountRule
): number {
  return applyCap(amount, env.maxDiscount);
}

const maximum = 500;
byFunction(900, () => maximum);              // 500
byObject(900, { getMaximum: () => maximum }); // 500
byEnvironment(900, { maxDiscount: maximum }); // 500
~~~

**The three approaches are not mutually exclusive.** One application can pass `getMaximum` as a function where behavior varies, use objects in services with multiple I/O ports, and use immutable value environments in the business core.

| Criterion | Direct Function Param | Dependency Object | Read-Only Environment |
|---|---|---|---|
| Best scope | One or a few behaviors | Multiple named capabilities | Shared values/capabilities across steps |
| Advantages | Minimal code, clear intent | Explicit interface and extension points | Easy context threading through pipelines |
| Risks | Long signatures if many functions | "God object", hidden state in methods | Becomes a "global env" passed everywhere |
| Testability | Replace function with stub | Replace ports with fakes | Supply test env |
| Purity | Depends on passed function behavior | Depends on invoked methods | Depends on data and capabilities in env |
| Cost | Low on small problems | Clear in multi-port systems | Useful for config spanning many steps |

## 11. Design Rule: Keep Dependencies as Narrow as Possible

An anti-pattern is passing the **entire `AppContext`** into every function:

~~~ts
type HugeContext = {
  readonly database: unknown;
  readonly httpClient: unknown;
  readonly logger: unknown;
  readonly clock: () => number;
  readonly taxRate: number;
  readonly featureFlags: Readonly<Record<string, boolean>>;
};

function calculateTaxBad(
  amount: number,
  context: HugeContext
): number {
  return amount * context.taxRate;
}
~~~

`calculateTaxBad` needs only one number yet receives database and HTTP access. This causes:

- **Unnecessary coupling:** changing context shape affects unrelated functions.
- **Overly broad capabilities:** callbacks could accidentally read/write things they do not need.
- **Verbose tests:** tests must build a huge object just to supply `taxRate`.
- **Hidden true dependencies:** the signature obscures what the function actually uses.

Narrow it down:

~~~ts
function calculateTax(
  amount: number,
  taxRate: number
): number {
  return amount * taxRate;
}

type TaxEnv = Readonly<{ taxRate: number }>;

function calculateTaxWithEnv(
  amount: number,
  env: TaxEnv
): number {
  return calculateTax(amount, env.taxRate);
}
~~~

If several functions genuinely share one group of config values, `TaxEnv` makes sense. If only one function needs one number, a `taxRate` parameter is simpler.

### Capability-Based Design

Beyond easier testing, narrow dependency objects help **grant only needed permissions**. A function accepting only `Clock` cannot call `repository.deleteAll()` through that dependency object. Of course JavaScript still has global APIs, so restricting capabilities via signatures is a **design discipline**, not a watertight security sandbox.

## 12. Separating Data from Effects: Functional Core, Imperative Shell

A complete feature typically splits into:

1. **Read input data** from outside (side effect).
2. **Compute decisions** on available data (prefer pure functions).
3. **Execute actions** based on the decision (side effect).

~~~ts
type Customer = Readonly<{
  id: string;
  active: boolean;
  purchaseCount: number;
}>;

type Decision =
  | Readonly<{ kind: "approve" }>
  | Readonly<{ kind: "reject"; reason: string }>;

function decideDiscount(customer: Customer): Decision {
  if (!customer.active) {
    return { kind: "reject", reason: "Account is inactive" };
  }
  if (customer.purchaseCount < 3) {
    return { kind: "reject", reason: "Insufficient purchase count" };
  }
  return { kind: "approve" };
}

type DiscountPorts = {
  readonly findCustomer: (id: string) => Promise<Customer | null>;
  readonly recordDecision: (id: string, decision: Decision) => Promise<void>;
};

function makeDiscountWorkflow(ports: DiscountPorts) {
  return async (id: string): Promise<Decision | null> => {
    const customer = await ports.findCustomer(id);
    if (customer === null) return null;

    const decision = decideDiscount(customer);
    await ports.recordDecision(id, decision);
    return decision;
  };
}
~~~

`decideDiscount` is the **functional core**: unaware of databases. `makeDiscountWorkflow` is the **imperative shell** with an explicit contract over two I/O ports. This split makes clear **which points interact with the outside world**.

Note: if `recordDecision` fails, the workflow Promise rejects even though `decideDiscount` returned a valid decision. Business decision and persistence outcome are **two separate concerns** requiring proper error policies.

## 13. Practical Example: Adding `Result` to Avoid Hiding Errors

Returning `null` when a customer is absent is acceptable if "not found" is an expected outcome. Yet if the repository can fail, do not collapse every I/O error into `null` and lose information:

~~~ts
type Result<A, E> =
  | { readonly tag: "ok"; readonly value: A }
  | { readonly tag: "error"; readonly error: E };

type LookupError =
  | { readonly kind: "Unavailable" }
  | { readonly kind: "Forbidden" };

type CustomerLookup =
  Result<Customer | null, LookupError>;

type CustomerReader = Readonly<{
  findCustomer(id: string): Promise<CustomerLookup>;
}>;

function makeSafeLookup(reader: CustomerReader) {
  return async (id: string):
    Promise<Result<Decision | null, LookupError>> => {
    const result = await reader.findCustomer(id);
    if (result.tag === "error") return result;

    return {
      tag: "ok",
      value: result.value === null
        ? null
        : decideDiscount(result.value)
    };
  };
}
~~~

Three outcomes stay distinct:

- `ok(approve/reject)`: customer read and business decision made.
- `ok(null)`: query succeeded but no customer matched.
- `error(e)`: data source could not provide a trustworthy result.

The `reader` dependency object declares only **the required capability**. In tests, fakes can return each branch without a real database. This shows how `Result`/`Option` types combine with dependency injection to make error paths **explicit in contracts**.

## 14. Asynchrony: Standard Reader Does Not Handle Promises Automatically

A pattern typed as `Reader<R, Promise<A>>`:

~~~ts
type ReaderAsync<R, A> =
  (env: R) => Promise<A>;

function mapReaderAsync<R, A, B>(
  source: ReaderAsync<R, A>,
  f: (value: A) => B
): ReaderAsync<R, B> {
  return async env => f(await source(env));
}

function flatMapReaderAsync<R, A, B>(
  source: ReaderAsync<R, A>,
  next: (value: A) => ReaderAsync<R, B>
): ReaderAsync<R, B> {
  return async env => next(await source(env))(env);
}
~~~

`flatMapReaderAsync` **awaits the previous step's result** before selecting the next step; it differs from synchronous `flatMapReader` by using `await`.

~~~ts
type RemoteEnv = Readonly<{
  lookup: (id: string) => Promise<Customer | null>;
}>;

const findCustomerById = (id: string): ReaderAsync<RemoteEnv, Customer | null> =>
  env => env.lookup(id);

const describeCustomer = (id: string): ReaderAsync<RemoteEnv, string> =>
  mapReaderAsync(findCustomerById(id), customer =>
    customer === null ? "Not found" : customer.id
  );
~~~

This models tasks **parameterized by an environment**. It does not turn I/O into pure computation; running the function still invokes `lookup`. When cancellation, retries, timeouts, resource management, or typed errors are needed, add appropriate contracts and mechanisms instead of assuming `Promise` handles everything.

### Cancellation Signals Are Also a Dependency

~~~ts
type RequestEnv = Readonly<{
  signal: AbortSignal;
  fetchProfile: (id: string, signal: AbortSignal) => Promise<Customer | null>;
}>;

function getCustomer(id: string): ReaderAsync<RequestEnv, Customer | null> {
  return env => env.fetchProfile(id, env.signal);
}
~~~

`AbortSignal` is passed explicitly to the I/O port. Calling `abort()` takes effect only if `fetchProfile`'s implementation supports cancellation; it does not automatically close every resource or roll back prior side effects.

## 15. Distinguishing Application-Level vs. Request-Level Dependencies

A design bug is placing per-request data in the application-wide environment, causing concurrent operations to mix contexts:

| Level | Examples | Typical Lifecycle |
|---|---|---|
| Application config | Endpoints, global limits, feature configuration | Created at startup, updated via explicit policy |
| Shared services | Connection pools, loggers, HTTP clients | Outlives individual requests; app-level ownership |
| Request context | Request ID, actor, deadline, AbortSignal | Scoped strictly to a single request |
| Computation data | Order value, subtotal, fetched records | Passed to functions that actually need them |

Example:

~~~ts
type AppServices = Readonly<{
  loadCustomer: (id: string) => Promise<Customer | null>;
}>;

type RequestContext = Readonly<{
  requestId: string;
  actorId: string;
  signal: AbortSignal;
}>;

function makeHandler(services: AppServices) {
  return async (
    id: string,
    request: RequestContext
  ): Promise<Customer | null> => {
    if (request.signal.aborted) {
      throw request.signal.reason ?? new Error("Request aborted");
    }
    return services.loadCustomer(id);
  };
}
~~~

This code separates long-lived services from short-lived request context. It does **not yet** forward cancellation into `loadCustomer`, so it only checks the signal **before starting**; to cancel mid-read, change the port signature to `loadCustomer(id, signal)` and use a driver supporting cancellation.

**A read-only environment does not mean config can never change.** You can build fresh config per request or use versioned snapshots. What matters is that each computation has a **clear contract for freshness and consistency of environment data**.

## 16. Resource Ownership When Dependencies Have Lifecycles

Sometimes a dependency holds a connection or handle. Distinguish:

- **Borrowed dependency:** the consuming function does not own it and **must not close it**.
- **Locally allocated dependency:** the orchestrator owns it and must close it when finished.
- **Pool-managed dependency:** releasing typically means **returning a lease to the pool**, not necessarily closing the physical connection.

~~~ts
type DbSession = {
  find(id: string): Promise<Customer | null>;
  close(): Promise<void>;
};

type SessionFactory = () => Promise<DbSession>;

async function withSession<A>(
  createSession: SessionFactory,
  use: (session: DbSession) => Promise<A>
): Promise<A> {
  const session = await createSession();
  try {
    return await use(session);
  } finally {
    await session.close();
  }
}

function makeCustomerLookup(
  createSession: SessionFactory
) {
  return (id: string) =>
    withSession(createSession, session => session.find(id));
}
~~~

`makeCustomerLookup` accepts a **factory** instead of an open session. Each call establishes a fresh ownership scope, preventing concurrent requests from thinking they may close a shared session.

This pattern does not handle every edge case: if `close()` throws, cleanup errors can mask read errors; if `createSession` partially allocates before failing, the factory itself must clean up; if `use` returns a stream/lazy iterator needing the session after `withSession` finishes, the resource will **close too early**. Streaming APIs need dedicated cancellation/closing contracts.

## 17. Testing: Swapping Dependencies Instead of Mutating Globals

A practical advantage of function/object/env injection is constructing test data scoped to each individual test.

### Testing Pure Functions

~~~ts
const customer: Customer = {
  id: "C-1",
  active: true,
  purchaseCount: 4
};

const decision = decideDiscount(customer);
console.assert(decision.kind === "approve");
~~~

No database, clock, network, or mocks needed.

### Testing Workflows with Fake Objects

~~~ts
const savedDecisions: {
  readonly id: string;
  readonly decision: Decision;
}[] = [];

const handleDiscount = makeDiscountWorkflow({
  findCustomer: async id => id === "C-1" ? customer : null,
  recordDecision: async (id, item) => {
    savedDecisions.push({ id, decision: item });
  }
});

async function testWorkflow(): Promise<void> {
  const result = await handleDiscount("C-1");
  console.assert(result?.kind === "approve");
  console.assert(savedDecisions.length === 1);
  console.assert(savedDecisions[0].id === "C-1");

  const missing = await handleDiscount("UNKNOWN");
  console.assert(missing === null);
  console.assert(savedDecisions.length === 1);
}
~~~

This test verifies both **return values** and **side effects observed through fakes**. Everything stays inside a local test array without touching global environment state.

### Testing Time Dependencies

~~~ts
const expiredAt = 1_700_000_000_000;

console.assert(
  isExpired(expiredAt, () => expiredAt - 1) === false
);
console.assert(
  isExpired(expiredAt, () => expiredAt) === true
);
~~~

No sleeping or monkey-patching process-wide `Date.now`; outcomes stay deterministic.

### Testing Errors and Cancellation

When fakes return errors or throw exceptions, verify that the workflow propagates errors per contract, avoids unintended saves, and releases resources on completion. For async dependencies, tests should await Promises to avoid asserting before side effects settle.

## 18. Wiring at the Composition Root

In an application, the place where **real dependencies are wired together** is called the *composition root*: the initialization point assembling adapters, configuration, and workflows before serving requests.

~~~ts
type OrderStorage = Readonly<{
  save: (order: StoredOrder) => Promise<void>;
}>;

function buildOrderApp(
  storage: OrderStorage,
  config: Readonly<{ idPrefix: string }>
) {
  let sequence = 0;

  return makeOrderService({
    now: () => Date.now(),
    createId: () => config.idPrefix + "-" + (++sequence),
    save: order => storage.save(order)
  });
}
~~~

Here time and counter sources are **assembled at the edge**, not created covertly in business code. However:

- `sequence` is mutable state in a closure suitable only for a simple single-process example; it is **not** a safe unique-ID generator across multiple instances, restarts, or concurrent contention.
- `Date.now` is a fluctuating dependency; `makeOrderService` is easy to test by swapping clock via deps, yet the overall system still has edge side effects.
- In production systems, use an ID generation mechanism satisfying domain uniqueness guarantees.

The *composition root* connects **real adapters** to **the application's purified contracts**. Unit tests swap in fakes, while integration tests verify adapters genuinely honor those contracts.

## 19. Common Design Mistakes

| Mistake | Why It Is Problematic | How to Improve |
|---|---|---|
| Reading global variables everywhere | Creates hidden dependencies, flaky tests | Pass values or capabilities explicitly |
| Making every function take a giant `AppContext` | High coupling and excessive permissions | Narrow interfaces to actual needs |
| Assuming `Readonly<T>` means absolute immutability | Nested objects, functions, and runtime still have state | Distinguish type-level readonly from true immutability |
| Using a closure and assuming it is pure | Closures can read/write mutable variables | Control captured values |
| Mocking everything including addition/formatting | Noisy tests obscuring logic | Test pure functions via input/output |
| Returning `null` for every I/O error | Disguises real failures as "missing data" | Use `Result`/discriminated error types |
| Passing a service without defining who closes it | Use-after-close or resource leaks | Define ownership and brackets |
| Using synchronous Reader for Promises and forgetting `await` | Dependent logic runs out of order | Use appropriate async combinators |
| Building unnecessary DI/factory layers | Adds complexity exceeding value | Prefer simple parameters when sufficient |
| Creating a global service locator | Dependencies hidden behind lookup calls | Inject explicitly where used |

## 20. Practice Exercises

**Exercise 1 — Hidden dependencies.** Given `function greeting(name) { return name + Date.now(); }`. Why is the signature incomplete? Turn time into an input value so the function becomes pure.

**Exercise 2 — Passing functions.** Write `isWorkingHour(clock: () => number)` where clock returns hour of day from 0 to 23; test hours 9 and 23 using fakes.

**Exercise 3 — Factory.** Write `makeGreeter(prefix)` returning a function taking a name and returning a string. If `prefix` is an immutable string, does the result depend on external state?

**Exercise 4 — Dependency objects.** A workflow must read products and write orders. Design `ProductReader` and `OrderWriter` with minimal signatures, then write a workflow factory accepting both capabilities.

**Exercise 5 — Readonly.** Why does `Readonly<{ settings: { mode: string } }>` still permit changing `settings.mode`? Propose a type representation reducing mutation risk.

**Exercise 6 — Reader.** Prove `mapReader(source, id)(env) = source(env)` and `flatMapReader(pureReader(a), f)(env) = f(a)(env)`.

**Exercise 7 — Async Reader.** Write `flatMapReaderAsync` from a Promise-returning `lookup` and persist a record only if found. What happens if `await` is omitted before deciding?

**Exercise 8 — Business errors.** Distinguish customer not found from unreachable database. Should you use `Customer | null`, `Result<Customer | null, E>`, or another type when both cases matter?

**Exercise 9 — Ownership.** A singleton service shares one mutable database session across concurrent requests and each request calls `close()`. State the risk and propose a clearer ownership scope.

**Exercise 10 — Design choices.** For three scenarios—(a) a function needing only a tax rate, (b) a service needing three I/O ports, (c) a chain of computations needing shared config—choose among value parameter, dependency object, and Reader; explain why.

### Suggested Answers

1. `Date.now()` is a fluctuating hidden input; use `greeting(name: string, nowMs: number)` so outputs depend strictly on arguments.
2. `const isWorkingHour = (clock: () => number) => { const hour = clock(); return hour >= 9 && hour < 18; };`. Fake `() => 9` yields `true`, `() => 23` yields `false`.
3. `const makeGreeter = (prefix: string) => (name: string) => prefix + name;`. When values and operations are immutable, the returned function is pure.
4. `type ProductReader = { find(id: string): Promise<Product | null> };` and `type OrderWriter = { save(order: Order): Promise<void> };`; the workflow uses `find`, decides order creation, then `save`. `Product/Order` types are defined by the problem domain.
5. `Readonly` is shallow; define `settings: Readonly<{ mode: string }>`, or a deep-readonly type, while also managing runtime mutation.
6. `mapReader(source, id)(env) = id(source(env)) = source(env)`. `flatMapReader(pureReader(a), f)(env) = f(pureReader(a)(env))(env) = f(a)(env)`.
7. `flatMapReaderAsync(source, a => env => a === null ? Promise.resolve(undefined) : env.save(a))`. Must wait for `lookup` to resolve before deciding; omitting `await` passes a Promise instead of a record.
8. Use `Result<Customer | null, E>` or `Result<Option<Customer>, E>` to distinguish `ok(null)` from `error(e)`.
9. One request can close the session while another still uses it. Use a factory issuing scoped sessions per bracket, or a pool lending leases with clear ownership.
10. (a) Simple `taxRate` parameter; (b) dependency object with named ports; (c) env/Reader fits if many computations truly share context. All three need not use the same mechanism.

## 21. Functional Dependency Design Checklist

1. **Explicit or hidden?** Which values and capabilities truly affect the outcome?
2. **Pure or effectful?** Can time/config be passed as data values to keep the core pure?
3. **Narrow enough?** Does any function receive excess permissions just for the convenience of passing one big object?
4. **Right form?** Is one parameter/function enough, or does it need a multi-port object, or Reader across many computations?
5. **Truly immutable?** Is there mutable state inside closures, nested objects, or dependency functions?
6. **Categorized errors?** Are missing data and I/O failures represented separately?
7. **Asynchronous safety?** Are dependent steps properly `await`ed; do timeouts/cancellation have real contracts?
8. **Ownership?** Who creates and who closes connections, listeners, transactions, or streams?
9. **Testability?** Can capabilities be swapped with local fakes and pure logic tested via input/output?
10. **Composition root?** Are real adapters and config wired in one clear place rather than scattered through business logic?
11. **Design cost?** Does the new abstraction reduce coupling and improve verifiability enough to justify added layers/factories?

Managing dependencies in a functional style does not mean **everything must be a pure function** or **objects are forbidden**. We should **pass what a computation needs**, using **functions** for small behaviors, **objects** for capability groups, and **read-only environments/Reader** for shared composable context. Combined with immutable data, explicit error types, and clear resource ownership, this reduces hidden state, improves testability, and isolates side effects without sacrificing simplicity in small cases.
