# Choosing eager or lazy evaluation based on cost and explicit requirements

When writing programs, we routinely ask **what needs to be computed**. In functional programming, an equally important question is **when it should be computed**. A result can be produced immediately when an expression appears (*eager evaluation*), or produced only when someone genuinely requests it (*lazy evaluation*). Picking the wrong timing can cause wasted computation, unexpected latency, high memory usage, stale data, or altered side-effect ordering.

This lesson belongs to the **Evaluation and laziness** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is on **making decisions based on actual costs and behavioral contracts**, grounded in pure functions, immutable data, higher-order functions, composition, recursion, and lazy evaluation. Examples use TypeScript to demonstrate choices in a call-by-value language; these ideas also apply to data structures and languages with built-in laziness.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **eager evaluation**, **unmemoized deferral**, and **memoized deferral**.
2. Compare CPU cost, memory allocation, latency, and usage frequency to decide whether to compute upfront or only on demand.
3. Choose among precomputed values, thunks, memoized thunks, generators/iterators, and early-stopping APIs.
4. Explain how evaluation timing affects exceptions, resources, mutable state, and side effects.
5. Design APIs that clearly express cost, execution timing, and recomputation rules; verify choices via measurement.

## 1. Understanding both strategies accurately

**Eager/strict evaluation**: computation runs before the result is handed to the next step. In JavaScript, argument expressions of ordinary function calls are evaluated before the function is invoked.

**Lazy/deferred evaluation**: computation is represented for later execution when demand arises. One manual implementation is a **thunk**, a zero-parameter function containing the computation. Lazy structures such as generators can defer producing **individual elements** of a sequence.

~~~ts
type Thunk<T> = () => T;

function calculateDetail(): string {
  console.log("Computed detail");
  return "Detailed report";
}

function showEager(show: boolean, detail: string): string {
  return show ? detail : "Summary";
}

function showLazy(show: boolean, detail: Thunk<string>): string {
  return show ? detail() : "Summary";
}

showEager(false, calculateDetail());
// calculateDetail still runs before showEager.

showLazy(false, () => calculateDetail());
// Does not call calculateDetail because the result is not needed.
~~~

Creating the function **() => calculateDetail()** does not run the body. **Calling detail()** forces the computation to execute, often termed *force*. However, an ordinary thunk **does not automatically memoize** results; calling it twice computes twice.

### Distinguishing timing, count, and asynchrony

| Mechanism | When does it start? | Subsequent uses | Meaning |
| --- | --- | --- | --- |
| Eager value | When expression is evaluated | Uses existing value | Upfront cost |
| Uncached thunk | Each time the thunk is called | Recomputes | Deferred, unshared result |
| Cached thunk | On first call | Reuses stored result | Deferred and shared |
| Generator | As each element is demanded | Resumes from current state | Incremental data production |
| Ordinary Promise | Work may start right at creation/calling | Outcome depends on the specific Promise | Asynchronous mechanism; not synonymous with lazy |

Eager vs. lazy is a decision about **when to compute**. Memoization is a decision about **whether to recompute**. Asynchrony is a decision about **how to await results**. These three axes are conceptually independent and can be combined.

## 2. A cost model for making decisions

Do not assume lazy is always faster or eager is always simpler. Examine **which costs matter**, **when they occur**, and **how often the result is actually needed**.

Let:

- **C**: cost to compute one result (CPU time, I/O, or equivalent work).
- **p**: probability the result is demanded at least once during the lifecycle under consideration, with 0 ≤ p ≤ 1.
- **D**: cost of creating the thunk and dispatching calls.
- **R**: average number of times the result is used in cases where it is needed.
- **M**: amount of memory retained if the result is cached.

For illustration, assume C is relatively stable, an eager computation always runs once, and its result is reusable. Ignoring other costs:

~~~text
Eager:                    E[cost] ≈ C
Uncached lazy:            E[cost] ≈ D + p × R × C
Cached lazy (on success): E[cost] ≈ D + p × C + cache management cost
~~~

This is an **estimation model**, not an exact performance formula for every program. For instance, I/O latency, system caches, actual elements traversed, GC, and result sizes also matter significantly. When there is no demand for the result, lazy saves computing C while still paying setup cost D.

### Example with usage probability

A screen generating analytical details takes 40 ms of CPU. Suppose only 10% of page opens request details:

~~~text
Average CPU cost for computing details when eager ≈ 40 ms/view
Average CPU cost for computing details when lazy  ≈ 0.1 × 40 = 4 ms/view
~~~

Ignoring overhead, lazy saves roughly **36 ms average CPU per view**. However, users in the 10% who open details must wait roughly 40 ms **right when opening details**, instead of getting a precomputed result. Optimizing total CPU and optimizing interaction latency for an action are not always identical.

If 100% of users open details immediately after page load, the work is merely shifted in time; lazy does not eliminate C. For an ultra-cheap addition, closure or cache overhead can even exceed the savings.

### Costs to examine

| Evaluation axis | Eager may be better when | Lazy may be better when |
| --- | --- | --- |
| Total CPU | Result is always needed, cheap to compute | Result is rarely used, expensive to compute |
| Latency on use | Immediate response needed upon opening feature | Waiting at use time is acceptable to cut initial load |
| Memory | Value is small and reused often | Prefer not retaining unneeded results |
| Multiple uses | Computed value is reused | Memoization exists or demand is rare |
| Early stopping | All elements must be visited anyway | Only a few elements or first match is needed |
| Readability/debugging | Linear execution flow, predictable timing | Clear force boundaries and isolated calculation logic |
| Side effects | Must run at a deterministic time | Should run action only if user actually requests it |

Do not compare solely by total execution time. A design might cut total computations by 80% yet cause UI stutter on first tab open. Identify whether the **product goal** is startup speed, interaction latency, throughput, server cost, or memory footprint.

## 3. When should you evaluate eagerly?

### 3.1. The result is almost certainly used

If every page render requires item counts, total amounts, or valid status, eager computation is usually beneficial: no thunks to carry around and no surprise forcing points.

~~~ts
type CartItem = Readonly<{
  price: number;
  quantity: number;
}>;

function cartTotal(items: readonly CartItem[]): number {
  return items.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0,
  );
}

function renderSummary(items: readonly CartItem[]): string {
  const total = cartTotal(items); // Always needed for summary.
  return "Total: " + total;
}
~~~

For cheap, mandatory tasks, eager's simplicity is a major advantage. If computation remains very expensive, optimizing the algorithm or data structure may be required rather than just shifting evaluation timing.

### 3.2. Need validation and errors at a clear boundary

An API receiving invalid inputs may need to return an error **immediately upon receipt**, before persisting data or returning a success response.

~~~ts
type Config = Readonly<{ maxItems: number }>;

function parseConfig(raw: string): Config {
  const parsed: unknown = JSON.parse(raw);
  if (
    typeof parsed !== "object" ||
    parsed === null ||
    !("maxItems" in parsed) ||
    typeof parsed.maxItems !== "number" ||
    !Number.isInteger(parsed.maxItems) ||
    parsed.maxItems < 0
  ) {
    throw new Error("Invalid maxItems configuration");
  }
  return { maxItems: parsed.maxItems };
}

function prepareJob(raw: string) {
  const config = parseConfig(raw); // Errors reported during preparation.
  return () => runJob(config);     // Only running the job is deferred.
}
~~~

Here **runJob** represents a task implemented at the application layer, not a built-in function. The principle is **validate mandatory inputs eagerly**, while potentially deferring expensive work that does not need to run immediately. For real-world inputs needing type safety, validate all contract fields thoroughly rather than stopping at this minimal example.

If all validation sits inside a thunk and nobody calls the thunk, invalid data might go undetected when the API claims to have accepted the request.

### 3.3. Need a data snapshot at a specific moment

If input data can mutate, eager evaluation can capture state *right when the request is created*:

~~~ts
let currentRate = 0.1;

const lazyRate = () => currentRate;
const snapshotRate = currentRate;

currentRate = 0.2;

console.log(lazyRate());    // 0.2
console.log(snapshotRate);  // 0.1
~~~

If the contract specifies “use the rate at order creation time,” capture the needed values (and policy version if any). If the contract specifies “use the latest rate at checkout time,” late reading may be more accurate. **When data is captured is part of business rules**, not just a speedup trick.

With mutable objects, saving a reference in a variable does not create an immutable snapshot; choose copying, immutable structures, or appropriate versioning rules.

### 3.4. Precomputing to meet a latency target

In systems requiring snappy interaction, a computation may need to run before the user clicks a button (given sufficient resources and high usage probability). Intentional early computation can be **precomputation**, sometimes executed in the background to avoid blocking UI.

Still, distinguish **precomputing** from **running immediately on the main thread**: running heavy CPU work eagerly on the UI thread can slow initial rendering. Choosing execution scheduling and threads is a separate decision from eager/lazy.

## 4. When should you evaluate lazily?

### 4.1. Only one conditional branch needs an expensive result

In UIs or business rules, detailed data is often needed only if a condition holds. If the computation can be placed directly in the branch, JavaScript already provides short-circuiting:

~~~ts
function buildDetails(records: readonly number[]): number[] {
  return records.map(x => x * x);
}

function buildView(
  records: readonly number[],
  showDetails: boolean,
): number[] | undefined {
  return showDetails ? buildDetails(records) : undefined;
}
~~~

No manual thunk is needed here: the conditional operator evaluates only the selected branch. Thunks fit when **the computation must be passed into another API** that decides whether evaluation is needed.

~~~ts
type Thunk<T> = () => T;

function renderPanel(
  expanded: boolean,
  makeContent: Thunk<string>,
): string {
  return expanded ? makeContent() : "Panel closed";
}

function describeRecords(records: readonly number[]): string {
  return records.map(String).join(", ");
}

const summary = renderPanel(
  false,
  () => describeRecords([2, 4, 6]),
);
// describeRecords has not been called.
~~~

### 4.2. Finding the first result without computing every element

Consider a list of values; we need **the first score greater than 60**. Every score is computed by squaring, yet we do not necessarily have to compute the entire list.

~~~ts
const inputs = [2, 9, 4, 12];
const score = (value: number): number => value * value;

// Eager: map computes all 4 scores before find runs.
const allScores = inputs.map(score); // [4, 81, 16, 144]
const eagerFirst = allScores.find(s => s > 60); // 81

// Iterate on demand and return immediately when condition holds.
function firstScoreAbove(
  values: readonly number[],
  threshold: number,
): number | undefined {
  for (const value of values) {
    const computed = score(value);
    if (computed > threshold) return computed;
  }
  return undefined;
}

const lazyFirst = firstScoreAbove(inputs, 60); // 81
// Computes only score(2) and score(9).
~~~

Here, a simple loop with early return suffices. In JavaScript, **Array.prototype.find** or **some** can also stop when the condition is met, provided the condition is written without precomputing the whole dataset:

~~~ts
const firstOriginal = inputs.find(value => score(value) > 60);
// 9, corresponding to score 81; stops after the second element.
~~~

The key is choosing the right API shape. Transforming **all** data with `map` before `find` discards early-stopping benefits.

### 4.3. Large, incrementally generated, or potentially infinite data

Generators can express element production without materializing the entire output:

~~~ts
function* numbersFrom(start: number): Generator<number> {
  for (let value = start; ; value++) {
    yield value;
  }
}

function* squareIfEven(source: Iterable<number>): Generator<number> {
  for (const value of source) {
    if (value % 2 === 0) yield value * value;
  }
}

function take<T>(count: number, source: Iterable<T>): T[] {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new RangeError("count must be a non-negative integer");
  }
  const result: T[] = [];
  if (count === 0) return result;

  for (const value of source) {
    result.push(value);
    if (result.length === count) break;
  }
  return result;
}

const firstThree = take(
  3,
  squareIfEven(numbersFrom(1)),
);

console.log(firstThree); // [4, 16, 36]
~~~

The consumer stops after three even numbers, so only source numbers 1 through 6 are pulled. Calling `numbersFrom(1)` only creates a generator object; the generator body starts running when elements are pulled.

`take` validates that `count` is a non-negative safe integer so fractional values never fail to match array length; that is especially dangerous if the source can be infinite.

If the source is infinite and the consumer demands everything, the program will not terminate. **Lazy does not mean self-terminating.** Appropriate stopping conditions, count limits, timeouts, or cancellation mechanisms are required.

### 4.4. Processing only the portion of data the consumer genuinely demands

In a pipeline, lazy evaluation lets you **fuse steps incrementally without building intermediate arrays**:

~~~text
Data source
   |
   v
Filter per element -> Transform per element -> Take at most K elements
   |                        |                           |
Read only when needed  Compute only when needed   Stop once K reached
~~~

If a source has N elements and the first needed result appears after inspecting K elements, a lazy pipeline can skip processing the trailing N − K elements. Still, when using `filter`, returning **K results** may require inspecting **more than K source elements**; do not conflate those two counts.

## 5. When should you add memoization?

**Lazy without cache:** avoids computing for callers who don't need it, yet calling twice computes twice.

**Lazy with cache:** avoids computing for callers who don't need it, and repeat callers reuse one result. In exchange, caches consume memory, complicate error rules, and can retain stale data.

### 5.1. Example of a thunk memoizing successful values

~~~ts
type Thunk<T> = () => T;

function memoThunk<T>(compute: Thunk<T>): Thunk<T> {
  let ready = false;
  let cached!: T;

  return () => {
    if (!ready) {
      const value = compute();
      cached = value;
      ready = true;
    }
    return cached;
  };
}

let workCount = 0;
const once = memoThunk(() => {
  workCount += 1;
  return 0;
});

once(); // 0
once(); // 0
console.log(workCount); // 1
~~~

Use a **ready** flag rather than a truthiness check: `0`, `false`, empty string, and `undefined` can all be valid cached results. The example only stores **successful computation values**; if `compute` throws, the next call retries. That is a semantic choice, not a universal rule.

### 5.2. Result memoization can lead to stale data

~~~ts
let exchangeRate = 25_000;

const readOnce = memoThunk(() => exchangeRate);
console.log(readOnce()); // 25000

exchangeRate = 26_000;
console.log(readOnce()); // Still 25000
~~~

Caching is right if the contract says “snapshot the rate on first use”; it is wrong if the contract says “always use the latest rate.” Before memoizing, clarify:

- Is the value **stable** enough to reuse?
- What is the cache scope: one call, one request, one session, or the entire process?
- When does the cache expire, refresh, or invalidate?
- Is sharing the returned object safe, or could callers mutate it?
- On error, is the error cached, and are retries allowed?

### 5.3. Cost of retaining results also matters

Holding a small number in memory is cheap; holding a large object graph inside a closure or a memoized lazy sequence can stop the garbage collector from reclaiming data while references to the cache persist. Thus **saving CPU does not always lower total system cost**.

For pure expressions with immutable inputs, caching is easier to reason about: identical inputs produce identical outputs, unaffected by external mutations. Still, watch cache size, ownership boundaries, and memory lifecycles.

## 6. Do not confuse lazy with async, streaming, and prefetching

### Lazy and async are independent

~~~ts
// Promise is created and starts work when fetch is called.
const started = fetch("/api/report");

// Only calling the function below starts fetch.
const requestLater = () => fetch("/api/report");
~~~

`requestLater` is a thunk returning a Promise, thus deferring when I/O starts. An already-created Promise does not become lazy merely because its result is received later via `await`.

Calling `requestLater()` multiple times can send multiple requests. To share an in-flight request, implement Promise caching or request management. Retry policies, error caching, cancellation, and data staleness must be defined separately.

### Streaming does not guarantee zero memory buildup

Reading as a stream allows incremental consumption, yet if consuming code pushes every element into an array, memory still grows with retained elements. Likewise, wrapping an already-loaded array in a generator **does not give back the source array's memory**. Memory savings come from **avoiding creating or holding all data**.

With async I/O pipelines, **backpressure** is also needed: producers should not emit data faster than consumers can process if that causes queues to grow unbounded. Async iterators or streams support pull-based consumption, though proper implementation depends on the specific source and API.

### Prefetching and intentional eager evaluation

**Prefetching** proactively fetches or computes data likely to be used, such as when a user is about to open a tab. This can cut interaction latency while spending network, CPU, and memory on data that might never be viewed.

A system can combine them: use eager for mandatory data, prefetch for high-probability data, lazy for optional data, and bounded-lifetime memoization for expensive stable results.

## 7. Correctness: changing evaluation timing can change behavior

In pure examples, we often treat computing early and late as two ways to reach the same value. Yet this holds reliably only if computations have **stable inputs** and no observable side effects. In practice, timing can also be part of the program contract.

### 7.1. Side-effect ordering

~~~ts
const events: string[] = [];

const writeEvent = () => {
  events.push("Written");
  return events.length;
};

const eagerValue = writeEvent(); // events mutates immediately.
const lazyValue = () => writeEvent(); // Has not mutated events yet.

lazyValue(); // Now events mutates again.
~~~

Deferring an expression with side effects **defers the side effects**. If nobody calls the thunk, side effects never occur; if called repeatedly, they can occur repeatedly. Hence, do not blindly convert a mandatory step like recording a transaction to lazy just to save CPU.

**Deferral does not turn an effectful function into a pure function.** Operations like saving data, sending emails, network reads, and logging must be orchestrated under explicit contracts.

### 7.2. Exception timing and non-termination

~~~ts
function parseAmount(raw: string): number {
  const amount = Number(raw);
  if (!Number.isFinite(amount)) {
    throw new Error("Invalid amount");
  }
  return amount;
}

// Eager: throws immediately when parseAmount is called.
// const amount = parseAmount("invalid");

// Lazy: throws only if and when the thunk is invoked.
const later = () => parseAmount("invalid");
~~~

If a computation can throw or fail to terminate, deferral can **avoid the error completely** when the result goes unused, or make the error surface far from where the expression was created. Therefore, switching safely between eager and lazy requires reviewing error behavior and validation rules.

### 7.3. Hidden dependencies and mutable values

~~~ts
const settings = { multiplier: 2 };

const deferred = () => 10 * settings.multiplier;
const fixedValue = 10 * settings.multiplier;

settings.multiplier = 3;

console.log(deferred());   // 30
console.log(fixedValue);   // 20
~~~

The closure inside `deferred` holds a reference to `settings`. Functional programming encourages **immutable data** and **explicit inputs** so deferred computations are easier to reason about. When a snapshot is needed, create stable data at the appropriate moment; merely using `const` on a mutable object is not enough.

### 7.4. Eagerness does not replace transaction management

For inventory, quotas, or financial transactions, snapshotting data early does not ensure data remains valid at write time. Concurrent updates may still require database transactions, atomic operations, or version checks. Choosing eager/lazy determines **when to read and compute**, while update consistency is a separate concern.

## 8. Synthesis problem: report with optional details

Suppose a dashboard always displays total revenue and transaction count, yet only occasionally displays a list of high-value entries. The summary is mandatory data; the detail list can be computed lazily.

~~~ts
type Transaction = Readonly<{
  id: string;
  amount: number;
}>;

type Summary = Readonly<{
  count: number;
  total: number;
}>;

function summarize(rows: readonly Transaction[]): Summary {
  return rows.reduce<Summary>(
    (acc, row) => ({
      count: acc.count + 1,
      total: acc.total + row.amount,
    }),
    { count: 0, total: 0 },
  );
}

function highValueDetails(
  rows: readonly Transaction[],
  minAmount: number,
): string[] {
  return rows
    .filter(row => row.amount >= minAmount)
    .map(row => row.id + ": " + row.amount);
}

type DashboardData = Readonly<{
  summary: Summary;
  details: () => readonly string[];
}>;

function buildDashboard(
  rows: readonly Transaction[],
): DashboardData {
  return {
    summary: summarize(rows), // Eager: always displayed.
    details: memoThunk(() => highValueDetails(rows, 1000)),
    // Lazy + cache: generated once when details section opens.
  };
}

const rows: readonly Transaction[] = [
  { id: "A", amount: 700 },
  { id: "B", amount: 1800 },
  { id: "C", amount: 1300 },
];

const dashboard = buildDashboard(rows);
console.log(dashboard.summary); // { count: 3, total: 3800 }
console.log(dashboard.details()); // ["B: 1800", "C: 1300"]
~~~

This design has the advantage that **the summary is immediately ready**, while details are generated only when needed. However, it works as intended **only if** `rows` remains unchanged over the dashboard's lifetime. If `rows` is mutated after `buildDashboard`, `summary` could reflect old data while `details` on first open reflects new data. The function contract should require immutable inputs or use a snapshot; sometimes it is better to compute both from a shared versioned data snapshot.

If the details section is huge, memoizing the entire array may be unsuitable. Replace it with a paginated query function, iterator, or lazy data source. If the details are tiny or always open, eager evaluation may be simpler and more efficient.

## 9. Practical decision tree

~~~mermaid
flowchart TD
    A["Is result needed on every turn?"] -->|Yes| B["Compute eagerly and measure latency"]
    A -->|No| C["Can work be skipped if unneeded?"]
    C -->|Yes| D["Defer computation"]
    C -->|No| B
    D --> E["Multiple elements or single result?"]
    E -->|Single result| F["Thunk or conditional branch"]
    E -->|Multiple elements| G["Iterator/generator/stream"]
    F --> H["Reused multiple times and data stable?"]
    H -->|Yes| I["Consider memoization"]
    H -->|No| J["Compute per use"]
    G --> K["Set bounds, early stop, manage resources"]
~~~

Quick-choice table:

| Scenario | Usually fitting choice | What to check |
| --- | --- | --- |
| Small value, used every time | Eager | Easy to read, no unnecessary closures |
| Expensive computation, rarely needed | Thunk or conditional branch | Latency on first use |
| Expensive result, reused and stable | Memoized thunk | Cache lifetime, stale data |
| Need only the first few elements | Iterator/generator + early stop | Avoid computing all upfront, don't forget bounds |
| Always-needed data, want lower wait time | Controlled precompute/prefetch | Resource budget and task priority |
| Mandatory side effects | Execute at defined boundaries | Do not defer in a way that drops required actions |
| Expensive I/O only on optional branch | Promise-returning thunk or lazy I/O mechanism | Retries, cancellation, caching, closing resources |
| Result must follow a versioned snapshot | Compute from immutable snapshot, eager or lazy | Data version and capture moment |

**You do not need to pick only one strategy for the entire system.** Within a single feature, you can compute mandatory metrics eagerly, defer rarely opened details, stream large datasets, and cache results with short lifecycles.

## 10. Verifying choices through measurement

Cost calculations in section 2 help form hypotheses. To finalize implementations, measure on **representative data samples and usage patterns**:

1. **Actual rate needing the result:** 5%, 50%, or 100% of usages?
2. **Total cost:** expensive function call counts, CPU time, I/O, and memory allocations.
3. **Perceived latency:** initialization time and user wait time upon forcing.
4. **Retained resources:** cache size, closures holding references, cursors, or connections.
5. **Worst-case path traits:** user requests all data, dataset has zero matches, or API fails.
6. **Correctness:** do results reflect the same data version, do errors occur at expected boundaries, and do side effects run the right number of times?

A simple measurement snippet in environments supporting `performance.now()`:

~~~ts
function measure<T>(
  label: string,
  operation: () => T,
): T {
  const startedAt = performance.now();
  const value = operation();
  const elapsedMs = performance.now() - startedAt;
  console.log(label, elapsedMs);
  return value;
}

const answer = measure("Compute report", () =>
  summarize(rows),
);
~~~

For **synchronous** computations, the measurement reflects call duration. It **does not measure asynchronous completion time** if `operation` merely returns a Promise; in that case await Promise settlement before measuring total duration. Very small measurements are noisy due to JIT, GC, cache warm-up, and OS activity; run multiple iterations with realistic load and proper metrics rather than concluding from a single call.

In production environments, combining performance profiling with usage metrics gives better answers than dogma like “lazy by default” or “eager by default.”

## 11. Common design mistakes

**Making everything lazy.** Wrapping cheap, always-needed computations in thunks lengthens code and adds forcing points and dispatch overhead. Have a clear reason to defer.

**Precomputing everything for convenience.** If data has millions of elements yet users inspect only a few, building the whole array wastes CPU and RAM and slows startup.

**Using lazy yet forcing immediately.** Creating a thunk and calling it right in the same spot avoids no work; drop the extra wrapper unless it serves API structuring goals.

**Calling an expensive thunk repeatedly.** Deferring does not mean caching. When a stable result is used multiple times, consider memoization or computing eagerly once.

**Caching volatile data without rules.** This can display stale information. Specify lifetime and invalidation conditions.

**Reordering errors or effects without checking contracts.** Laziness can skip writes, delay errors, or read newer state. Design forcing points explicitly.

**Holding infinite lazy chains in memory.** Memoized lazy streams can retain earlier elements via root references. Computing on demand alone does not guarantee constant memory.

**Forgetting to close resources.** When generators or streams read external sources and consumers stop early, provide closing, cancellation, or release mechanisms per the API contract. For generators you implement yourself, `try/finally` is a useful tool; verify closing behavior of underlying sources.

## 12. Practice exercises

### Exercise 1: Choosing a strategy by usage probability

A chart-rendering function costs 120 ms of CPU and only 20% of views need the chart. Ignoring overhead, calculate average CPU cost for eager vs. uncached lazy, assuming at most one call when needed. If users viewing the chart must see it instantly, is total CPU savings enough to decide?

### Exercise 2: Predicting execution timing

~~~ts
let count = 0;
const compute = () => {
  count += 1;
  return count * 10;
};

const eager = compute();
const lazy = () => compute();
const cached = memoThunk(() => compute());

const first = lazy();
const second = cached();
const third = cached();
~~~

What are the final values of `count`, `eager`, `first`, `second`, and `third`? If `cached` is never called, how does `count` change?

### Exercise 3: Eager computation vs. early stopping

With array `[2, 9, 4, 12]` and squaring, compare how many times `score` is called when:

- Computing all scores with `map`, then calling `find` for the first score greater than 60.
- Using a loop and returning immediately upon finding a score greater than 60.

Do both give the same result? Why do their costs differ?

### Exercise 4: Snapshot requirement

A dashboard always computes the total amount immediately yet defers details until the user opens a panel. The input data is a mutable array that another task might update. Describe a case where `summary` and `details` contradict each other, then propose using a data snapshot or versioning.

### Exercise 5: Large data and memory

A feature finds the first matching record in a very large file. Users do not need to view all records. Would you load the entire file into an array, use an iterator reading incrementally, or cache the entire content? Explain in terms of latency, CPU, memory, stopping conditions, and closing resources on early match.

### Reference hints

- **Exercise 1:** Eager averages 120 ms CPU/view, lazy averages `0.2 × 120 = 24 ms` CPU/view; saving ~96 ms CPU/view on average. However, the 20% needing the chart pay compute time at use; if that latency is unacceptable, consider conditional precomputation or prefetching.
- **Exercise 2:** `eager = 10`, `first = 20`, `second = 30`, `third = 30`, `count = 3`. If `cached` is not called, after `eager` and `lazy`, `count = 2`; creating `cached` does not execute `compute`.
- **Exercise 3:** `map` computes 4 scores before `find`; the loop computes only 2 scores and stops. Both return score `81`.
- **Exercise 4:** `summary` computes on the old array, while `details` is forced after the array was mutated. Sharing one immutable data snapshot between both guarantees consistent computations.
- **Exercise 5:** Iterator/stream allows scanning until found then stopping, without holding all records. Verify error handling, bounds, and closing the read source per the real API.

## Key takeaways

- Choose eager or lazy based on **usage probability**, **computation cost**, **target latency**, **memory**, and **behavioral requirements**, rather than dogma.
- **Eager** suits cheap, mandatory values, or validations/snapshots at fixed moments. **Lazy** shines for expensive, optional, early-stoppable, or incrementally generated work.
- **Memoization** is an added decision: saves recomputation at the price of memory and managing staleness, errors, or retries.
- Deferred evaluation can **alter timing of side effects, exceptions, and read facts**. Pure functions and immutable data simplify reasoning.
- Choose proper early-stopping APIs and measure **both total cost and latency at use time**. With I/O and data streams, also manage sources and resource closing.

A good design does not try to make every computation “lazy.” It clearly expresses **which results are needed now, which can wait, which may be reused, and who is responsible for triggering computation**.
