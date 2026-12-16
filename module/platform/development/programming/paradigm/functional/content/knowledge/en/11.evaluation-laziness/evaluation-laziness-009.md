# Retaining references in lazy chains and memory growth risks

**Lazy evaluation** only executes a computation when a value is demanded. This often helps reduce redundant computation and avoid creating many intermediate result collections. However, a lazy chain can still **hold references to large data sources, intermediate values, caches, or I/O resources** longer than expected. While objects remain reachable through strong reference paths from live parts of the program, the garbage collector cannot reclaim them just because we “no longer use them.”

This lesson belongs to the **Evaluation and laziness** chapter, **FUNCTIONAL_PROGRAMMING** module. We examine the relationship between lazy evaluation, immutability, closures, generators, memoization, and placing side-effect boundaries. The goal is to reason about why a functionally correct pipeline can grow memory usage, and to design data chains with explicit lifecycles.

> **Principle:** “Computing only when needed” differs from “keeping in RAM only what is currently needed.” To evaluate memory usage, trace **the reference graph** and **consumer lifecycles**, rather than merely checking whether `yield` is used.

## 1. Distinguishing lazy computation, allocation, and liveness

Consider a large set of log records. We want to filter error records and extract their IDs. There are three separate questions:

1. **When does computation run?** Do filtering and transformation run immediately, or only when requesting the next element?
2. **When does allocation happen?** Does the program allocate an array holding all results, or produce results one turn at a time?
3. **What stays alive?** Which references still hold onto the original array, closures, buffers, and result objects?

~~~text
A variable / object still in use (GC root)
                         |
                         v
                   lazyIterator
                         |
                         v
               Generator state
                         |
                         v
                Source data array
                         |
                         v
                  Large records

Calling next() once does not drop references still needed
for the next next() call.
~~~

In garbage-collected memory management systems, an object becomes eligible for reclamation when it is no longer reachable through strong reference paths needed from roots. **Actual reclamation timing depends on the runtime**, so a finishing statement or assigning `null` does not guarantee the heap shrinks immediately.

## 2. TypeScript example: a suspended generator retaining a large source

Examples use TypeScript and JavaScript generators. Data is simulated in memory to make reference flows easy to observe.

~~~ts
type EventRow = Readonly<{
  id: string;
  level: "info" | "error";
  payload: string;
}>;

function makeRows(size: number): EventRow[] {
  return Array.from({ length: size }, (_, index): EventRow => ({
    id: String(index),
    level: index % 10 === 0 ? "error" : "info",
    payload: "payload-" + index
  }));
}

function* errorIds(
  rows: readonly EventRow[]
): Generator<string, void, unknown> {
  for (const row of rows) {
    if (row.level === "error") {
      yield row.id;
    }
  }
}

let rows: EventRow[] | null = makeRows(100_000);
const ids = errorIds(rows);

console.log(ids.next()); // { value: "0", done: false }
rows = null;             // Only clears the caller variable's reference.
~~~

Even though `rows` is assigned `null`, generator `ids` still needs the passed list to continue iterating from its paused position. If the application stores `ids` in UI state, a cache, or a task list, the large source can stay alive.

~~~ts
ids.return(undefined); // Requests the generator to terminate early.
console.log(ids.next()); // { value: undefined, done: true }
~~~

Calling `return()` on an already-started generator ends iteration. Still, **closing a generator does not mean immediate memory reclamation**, and the source persists if another place retains a reference. Do not rely on a single instantaneous heap measurement to conclude whether data has been GC'd.

## 3. Lazy chains do not automatically release source data

A pipeline composed of multiple lazy transformations may avoid creating intermediate result arrays, yet each stage must retain the upstream iterator to continue.

~~~ts
function* lazyFilter<T>(
  source: Iterable<T>,
  predicate: (value: T) => boolean
): Generator<T, void, unknown> {
  for (const value of source) {
    if (predicate(value)) yield value;
  }
}

function* lazyMap<T, U>(
  source: Iterable<T>,
  transform: (value: T) => U
): Generator<U, void, unknown> {
  for (const value of source) {
    yield transform(value);
  }
}

const sourceRows = makeRows(100_000);

const pipeline = lazyMap(
  lazyFilter(sourceRows, row => row.level === "error"),
  row => row.id
);

console.log(pipeline.next().value); // "0"
~~~

We have a dependency chain:

~~~text
pipeline -> lazyMap -> lazyFilter -> sourceRows -> EventRow[]
~~~

The pipeline only generates IDs when `next()` is called, yet the final iterator still needs a reference to the source to fetch the next ID. In this case, the source is already a fully loaded array. **Switching to generators avoids creating an intermediate filtered array, rather than making the source array disappear.**

Also remember: `Array.prototype.filter` and `Array.prototype.map` in JavaScript are **eager**; they build arrays immediately when called. `lazyFilter`/`lazyMap` in the example are custom generator functions, not the default behavior of array methods.

### A pipeline also retains closures and predicate variables

Suppose filtering needs a set of banned IDs:

~~~ts
function* excludeBanned(
  source: Iterable<EventRow>,
  bannedIds: ReadonlySet<string>
): Generator<EventRow, void, unknown> {
  for (const row of source) {
    if (!bannedIds.has(row.id)) yield row;
  }
}
~~~

While the iterator is paused, it may need both `source` and `bannedIds`. If `bannedIds` is a very large `Set`, reference retention is not limited solely to the log array.

## 4. Distinguishing source retention, element retention, and result retention

The three memory retention patterns below differ in cause and resolution.

### 4.1. Generator needing to retain the source

~~~ts
const remainingIds = errorIds(makeRows(100_000));
remainingIds.next();

// remainingIds is alive so the source may still be retained.
~~~

Here, records are already inside an array before processing. The generator only defers selecting IDs.

### 4.2. Result array retaining selected objects

~~~ts
const all = makeRows(100_000);
const selected = all.filter(row => row.level === "error");
~~~

`filter` creates a **new array**, yet selected elements are references to original `EventRow` objects. If only `selected` remains referenced, the selected objects stay alive; `selected` alone does not inherently retain the `all` array or every discarded object.

If only IDs are needed, project data to a lighter representation:

~~~ts
const selectedIds = all
  .filter(row => row.level === "error")
  .map(row => row.id);
~~~

`selectedIds` contains ID strings rather than directly holding `EventRow` objects. However, `filter` and `map` remain eager, creating intermediate buffers while variable `all` continues retaining the source.

### 4.3. Consumer storing every result

~~~ts
const cachedIds: string[] = [];

for (const id of errorIds(makeRows(100_000))) {
  cachedIds.push(id);
}

// cachedIds stores every matching ID.
~~~

The source may be lazy, yet the consumer builds a result whose size grows with element count. `Array.from(iterator)` and spread syntax `[...iterator]` will also **materialize** the entire output if the iterator is finite.

| Cause | Objects that may remain alive | How to reason |
| --- | --- | --- |
| Generator awaiting `next()` | Source and traversal state | What is still needed to fetch the next element? |
| `filter` on object array | Selected objects | Does the result retain element references? |
| `Array.from` on generator | All output values | Is the receiver collecting everything? |
| Memoization | Previously computed values | Does the cache have a bounding policy? |
| Paginated reads while counting only | Current page, small accumulator | Is any layer saving old pages? |

## 5. Early stopping or abandoning iterators can extend source lifetime

A generator pauses at `yield` and must retain enough information to resume: traversal position, live local variables, input iterators, and related references.

~~~ts
function* matchingIds(
  input: readonly EventRow[]
): Generator<string, void, unknown> {
  for (const row of input) {
    if (row.level === "error") yield row.id;
  }
}

const pending = matchingIds(makeRows(100_000));
const oneId = pending.next().value;

// If pending is stored in a long-lived cache, source data may
// remain retained even if nobody calls next() again.
~~~

The risk grows when accumulating many unfinished iterators:

~~~ts
const pendingIterators: Array<Generator<string, void, unknown>> = [];

for (let batch = 0; batch < 20; batch++) {
  const iterator = matchingIds(makeRows(50_000));
  iterator.next();
  pendingIterators.push(iterator);
}

// Up to 20 sources, each holding 50,000 records, can stay alive.
~~~

Once sure remaining elements are unneeded, close the iterators and drop application-held references:

~~~ts
for (const iterator of pendingIterators) {
  iterator.return(undefined);
}
pendingIterators.length = 0;
~~~

`for...of` normally requests `return()` when exiting early via `break`; for an already-started generator, this lets any `finally` block in the active scope run. Calling `next()` once manually and stashing the iterator does not close it automatically.

### Closing one traversal does not necessarily release an iterable factory

~~~ts
function makeReusableErrorIds(
  input: readonly EventRow[]
): Iterable<string> {
  return {
    *[Symbol.iterator]() {
      for (const row of input) {
        if (row.level === "error") yield row.id;
      }
    }
  };
}

const reusable = makeReusableErrorIds(makeRows(100_000));

for (const id of reusable) {
  console.log(id);
  break;
}
~~~

Even though the loop stopped, `reusable` can still create a fresh traversal, so its closure must retain `input`. If `reusable` lives in a singleton or long-lived state variable, the source retains a strong reference path.

Distinguish two concepts: an **`Iterable`** can create new iterators; a **generator object** is an iterator typically used for a single pass, holding traversal position without rewinding automatically.

## 6. Memoization and “space leak” risks

Lazy evaluation does not automatically mean caching all results. Standard generators in JavaScript produce values one turn at a time without caching the entire prefix. However, a memoization layer can add random/repeat access and **retain already-computed values**.

~~~ts
function memoizeByIndex<T>(source: Iterable<T>) {
  const iterator = source[Symbol.iterator]();
  const cache: T[] = [];
  let exhausted = false;

  return {
    get(index: number): T | undefined {
      if (!Number.isInteger(index) || index < 0) {
        throw new RangeError("index must be a non-negative integer");
      }

      while (!exhausted && cache.length <= index) {
        const next = iterator.next();

        if (next.done) {
          exhausted = true;
        } else {
          cache.push(next.value);
        }
      }

      return cache[index];
    },
    cachedCount(): number {
      return cache.length;
    }
  };
}

const remembered = memoizeByIndex(errorIds(makeRows(100_000)));

console.log(remembered.get(0));          // "0"
console.log(remembered.get(999));        // 1,000th error ID.
console.log(remembered.cachedCount());   // 1000
~~~

After calling `get(999)`, the cache must hold one thousand values. In return, repeat queries do not rerun the entire prefix. If values are large objects, memory cost can rise substantially.

In languages with **memoized and shared lazy lists**, such as standard lazy lists in Haskell, holding a reference to the **head** of the list can prevent reclaiming the evaluated prefix. This phenomenon is commonly called a *space leak*: the program computes the right answer yet retains data no longer needed for current work. Do not equate that mechanism with single-pass JavaScript generators, as sharing and caching rules differ.

To keep it under control, ask: do results need re-accessing? Can cache size, retention duration, or partitioning be bounded? Can references to consumed prefixes be dropped? No single caching policy fits all scenarios.

## 7. To reduce source memory, read data incrementally

A lazy pipeline over an already-materialized array does not shrink the **source array**. If a dataset is large, load it in pages. Assume each page contains at most `B` records.

~~~ts
type Page = Readonly<{
  items: readonly EventRow[];
  nextCursor: string | null;
}>;

type FetchPage = (cursor: string | null) => Promise<Page>;

async function* streamRows(
  fetchPage: FetchPage
): AsyncGenerator<EventRow, void, unknown> {
  let cursor: string | null = null;

  do {
    const page = await fetchPage(cursor);

    for (const row of page.items) {
      yield row;
    }

    cursor = page.nextCursor;
  } while (cursor !== null);
}

async function countErrors(
  source: AsyncIterable<EventRow>
): Promise<number> {
  let count = 0;

  for await (const row of source) {
    if (row.level === "error") count += 1;
  }

  return count;
}

// Assumes fetchPageFromApi is implemented in the I/O layer.
// const total = await countErrors(streamRows(fetchPageFromApi));
~~~

Between `yield`s, the generator retains the current page being traversed and state needed to proceed. If the API does not cache old pages, page size is bounded, and the consumer does not collect all results, pipeline data may stay near **O(B)** records rather than **O(N)** for the total dataset `N`.

Still, verify the entire chain: does `fetchPage` cache old pages, how many concurrent queries exist, are there unbounded queues, and does the consumer `push` all records into an array? Laziness is only **an enabling condition**, not a memory-bound guarantee.

### Keep business calculations pure

~~~ts
const isError = (row: EventRow): boolean =>
  row.level === "error";

async function countMatching(
  source: AsyncIterable<EventRow>,
  predicate: (row: EventRow) => boolean
): Promise<number> {
  let count = 0;

  for await (const row of source) {
    if (predicate(row)) count += 1;
  }

  return count;
}
~~~

`isError` is a pure function: same input gives same output, no mutation. Reading through `AsyncIterable` is stateful and may involve I/O; separating the predicate lets business logic be tested independently from data sources.

## 8. Early stopping must pair with closing resources

A lazy chain can hold file handles, connections, or network streams, not merely heap objects. When further reading is unneeded, those resources must be released.

~~~ts
type RowReader = {
  read(): Promise<EventRow | null>;
  close(): Promise<void>;
};

async function* rowsFromReader(
  open: () => Promise<RowReader>
): AsyncGenerator<EventRow, void, unknown> {
  const reader = await open();

  try {
    while (true) {
      const row = await reader.read();
      if (row === null) return;

      yield row;
    }
  } finally {
    await reader.close();
  }
}

async function firstErrorId(
  open: () => Promise<RowReader>
): Promise<string | null> {
  for await (const row of rowsFromReader(open)) {
    if (isError(row)) {
      return row.id;
    }
  }

  return null;
}
~~~

If `for await...of` exits early, it requests closing the active iterator; for a generator that already opened `reader`, the `finally` block executes. A few notes:

- If the generator never started, no reader was opened; do not assume `finally` ran.
- If the caller only calls `next()` once and caches the iterator, resource-closing code may not have run yet.
- Calling `return()` does not automatically guarantee a pending I/O call aborts immediately; an `AbortSignal` or API-specific cancellation mechanism may be needed.
- Closing external resources and reclaiming heap objects are two separate concerns.

## 9. Memory risk comparison table

Assume `N` is total records, `M` is matching records, and `B` is page size.

| Design | Large data that may stay alive | Trade-off |
| --- | --- | --- |
| Load all `N` records then use a generator | O(N) source while still needed | Simple, few transformation buffers |
| `all.filter(predicate)` | O(N) source and O(M) result references when both live | Eager result |
| Generator over a large array | O(N) source while iterator depends on source | Not streaming the data source |
| Page-by-page stream and count only | Typically O(B) data + O(1) counter | Depends on caches, concurrency, and API |
| Stream yet collect every element | O(M) results | Memory benefit limited by output |
| Lazy sequence with memoization | Grows with cached element count | Fast re-access, yet retains prefix |

Big-O notation describes scaling trends, not exact byte counts; per-record payload size and runtime representation matter greatly.

### Common misconceptions

- **“Using `yield` means O(1) memory.”** False if the generator still holds an O(N) source array, large closures, or caches.
- **“`rows = null` makes the source vanish immediately.”** False if an iterator or another variable still holds a reference.
- **“Exiting the loop frees everything.”** False if an iterable factory remains alive or results were retained elsewhere.
- **“JavaScript generators always save visited values.”** False; memoization must be added separately.
- **“Pure functions cannot have space leaks.”** False; pure closures or immutable lazy structures can still retain data.
- **“Heap not shrinking means there is still a leak.”** Insufficient evidence; runtimes may retain allocated regions for reuse—inspect actually live objects and retaining paths.

To investigate, prioritize checking **heap snapshots, retaining paths, dangling iterator counts, cache sizes, and output arrays**. Compare at equivalent processing stages rather than concluding from a single snapshot or assuming GC runs immediately.

## 10. Process for designing memory-safe lazy chains

1. **Identify the source:** is it a fully loaded array or an incrementally supplied stream? If the source is already in RAM, laziness does not erase its baseline cost.
2. **Identify ownership:** who creates and holds the iterator/iterable, who must advance or close it, and when are references dropped?
3. **Audit closures:** do predicates, transforms, or factories capture any large structures?
4. **Bound caches, prefetching, and queues:** avoid unbounded buildup merely because downstream steps are slower.
5. **Project data where fitting:** if only IDs or counts are needed, do not retain full large objects in results.
6. **Release resources intentionally:** use `try/finally`, close iterators on early exit, and use cancellation mechanisms when required by the API.
7. **Measure under realistic load:** monitor object reachability and peak memory, testing concurrent streams and error conditions.

## 11. Self-check exercises

**Exercise 1 — find the retaining path.** Can the code below continue holding the large array after `break`? Which object is the owner?

~~~ts
const names = makeReusableErrorIds(makeRows(100_000));

for (const name of names) {
  console.log(name);
  break;
}
~~~

**Exercise 2 — lazy source, eager receiver.** An `async generator` supplies individual records from an API, yet the caller `push`es every record into `results`. How does memory change with record count? If only a count is needed, how should it be revised?

**Exercise 3 — memoization.** A sequence stores every computed element and allows indexed re-access. After reading 50,000 elements, why can keeping the sequence object in a global cache prevent reclaiming the prefix?

**Exercise 4 — paginated data.** Write `sumAmounts` iterating an `AsyncIterable` of transactions with `for await...of` using only a single total variable. If each page holds at most 500 transactions, what conditions keep memory near O(500) records rather than O(N)?

**Exercise 5 — closing readers.** Compare `for await...of` followed by `break` with calling `iterator.next()` once and storing the iterator in an array. Which case can prolong how long the reader stays open?

**Guided answers:** Exercise 1: `names` holds a closure needing the source to create future iterations; drop references to `names` when done and check for other holders. Exercise 2: `results` grows with record count; use a counter variable instead. Exercise 3: the cache retains computed prefix values. Exercise 4: do not cache all pages, do not collect all elements, and keep concurrency controlled. Exercise 5: the stored unfinished iterator can hold the reader open, whereas the early-exiting loop requests closing the iterator.

---

**Key takeaway:** laziness helps decide **when transformations run**, whereas memory consumption depends on **which objects remain referenced**. Trace from iterator holders through closures, sources, caches, and results; bound intermediate data, manage resource lifecycles, and measure on realistic workloads.
