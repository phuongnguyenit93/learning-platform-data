# Releasing resources when deferred computations finish or are canceled

In **Functional Programming**, *lazy evaluation* lets us defer producing values until someone actually needs them. This style helps process large data sequences, represent infinite data streams, and compose transformations like `map`, `filter`, and `take` without computing every result upfront. However, if a deferred computation must read a file, hold a network connection, maintain a database cursor, or acquire a lock, it brings an important question: **who closes the resource, and when?**

For example, a program opens a log file and reads line by line as demanded. If the user only needs the first 10 lines, reading stops early. If the callback handling the 7th line throws an error, the loop also stops early. If an HTTP request is canceled while waiting for data, the read call may not have finished. In all three situations, the resource cannot be left open indefinitely simply because the list was not traversed to the end.

This lesson belongs to the **Evaluation and laziness** chapter. We connect *pure functions*, *immutable data*, *higher-order functions*, *composition*, *recursion*, and *side-effect control* to **resource lifecycle management** in on-demand computations.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Explain how **acquisition**, **execution**, and **release** timings differ when a computation is deferred.
2. Distinguish normal completion, early exit, throwing errors, cancellation, and abandoning a computation; determine which cases need dedicated handling.
3. Use `try/finally`, the iterator `return()` protocol, async generators, and *acquire–use–release* structures to close resources intentionally.
4. Understand why `AbortSignal` is a cancellation request signal, whereas **stopping I/O and closing resources** depends on execution code.
5. Handle resource ownership properly when composing lazy transformations, sharing data, handling async errors, and using callbacks.
6. Choose between callback-based APIs with explicit resource scopes and APIs returning a lazy stream to callers.

## 2. Why does laziness complicate resource lifecycles?

In *eager* computation—such as reading all data into memory and returning an array—opening, using, and closing resources typically occur inside one call. With *lazy* computation, callers can receive an **unexecuted work description** and request the next element at another time.

~~~text
Create pipeline ──► Request 1st element ──► Read data ──► Pause
   │                       │                                 │
   │                       └── resource may be opened        │
   └── not necessarily open yet                              ▼
                              Request next element / stop / cancel
                                                 │
                                                 ▼
                                          Close resource
~~~

In JavaScript, a `function*` does not execute its body when merely **called to create a generator**; it starts running when the iterator is asked to advance to the first element, usually via `next()`. After `yield`ing a value, the function body pauses, yet opened resources may **still be held**.

Points to distinguish:

| Concept | Meaning | Impact on resources |
|---|---|---|
| Creating an iterator/generator | Creates an object representing traversal | JS generator body usually hasn't run yet; check if anything opens outside it |
| On-demand evaluation | Runs only up to needed values | Can hold resources across multiple `next()` calls |
| Exhaustion | No more elements; iterator signals completion | Opportunity to release resources along the normal completion path |
| Early stop | Caller does not request all data | Requires explicit closing protocol or release scope |
| Cancellation | Signal requesting work to stop | Must propagate signal to pending operations and finish cleanup |
| Abandonment | Neither continues iterating nor calls close | Risks holding resources until runtime/app cleanup, or longer |

**Laziness and purity are two independent axes.** A generator merely producing Fibonacci numbers can be pure at the value level; a lazy generator reading a socket depends on I/O. Deferring computation does not erase the side effects of reading.

## 3. Five termination paths to consider

When designing a resource-backed data stream, specify how resources close in these scenarios:

1. **Completion:** Reached end of file, connection signaled EOF, or pipeline finished.
2. **Early exit:** Caller `break`s, takes only the first few elements, or `return`s from a loop.
3. **Error:** Decoder, callback, or read operation throws an exception.
4. **Cancellation request:** Task receives `AbortSignal`, timeout, or another cancellation mechanism.
5. **Abandonment:** Caller holds a paused iterator and never resumes or releases it.

Paths 1–4 **can** be handled in code if the API provides a complete closing protocol. Path 5 requires clear ownership contracts and scope management because the system cannot always tell when the caller will stop using the iterator.

~~~mermaid
flowchart TD
  A["Create lazy computation description"] --> B{"Has caller started iterating?"}
  B -- "No" --> A0["Resource not opened yet if opened inside generator"]
  B -- "Yes" --> C["Acquire resource"]
  C --> D["Read and process element"]
  D --> E{"What happens?"}
  E -- "More data" --> D
  E -- "EOF" --> F["Cleanup block"]
  E -- "Break/return/exception" --> F
  E -- "Cancel requested" --> G["Signal cancel to pending operation"]
  G --> F
  F --> H["Close resource; finish"]
  E -- "Iterator abandoned" --> I["No timely cleanup guarantee"]
~~~

The diagram depicts **a design with proper lifecycle management**. In real code, cancellation only leads to cleanup if pending operations can unblock or be interrupted. A hand-written iterator without a close method will not automatically satisfy every branch either.

## 4. Resource ownership and lifecycle invariants

A maintainable design rule is: **whichever component opens or receives ownership of a resource must ensure a corresponding release path**. Ownership can be transferred, provided it is expressed in the API contract rather than relying on an implicit convention.

A finite resource typically has states:

\[
\mathrm{NotAcquired}\ \longrightarrow\ \mathrm{Open}\
\longrightarrow\ \mathrm{Closed}.
\]

Invariants to aim for:

- **No reads after close:** Step functions do not keep calling a resource in the `Closed` state.
- **No forgotten error paths:** Opened resources are released when exceptions, early stops, or cancellations occur.
- **Deterministic cleanup completion:** Closing finishes before confirming work is done, if the contract requires it.
- **Handled repeated closes:** Design specifies that a second close is safe, explicitly rejected, or prevented via single ownership.
- **Child resources close before parent resources:** For dependent resources, typically release in reverse acquisition order.

In type systems with linear or borrowing mechanisms, certain ownership constraints can be checked statically. TypeScript/JavaScript generally require extra structural discipline and runtime handling.

## 5. Synchronous generators: closing on exhaustion, early exit, or error

Define a simple cursor interface. Each `read()` returns a line or `null` if exhausted. `close()` releases the resource:

~~~ts
type Cursor = {
  read(): string | null;
  close(): void;
};

function* scan(openCursor: () => Cursor): Generator<string> {
  const cursor = openCursor();

  try {
    while (true) {
      const value = cursor.read();
      if (value === null) return;
      yield value;
    }
  } finally {
    cursor.close();
  }
}
~~~

**Acquisition time:** Calling `scan(openCursor)` only creates the generator. `openCursor()` runs when the generator enters its body for the first time. **Close time:** The `finally` block runs when control actually leaves the generator's `try` region.

~~~ts
declare const openCursor: () => Cursor;

// Read to end: generator body finishes, finally closes cursor.
for (const line of scan(openCursor)) {
  console.log(line);
}

// Early stop: for...of calls return() on the iterator upon break.
for (const line of scan(openCursor)) {
  if (line.includes("ERROR")) break;
}

// Error in loop body also causes for...of to close the iterator.
for (const line of scan(openCursor)) {
  if (line === "corrupt") {
    throw new Error("Invalid data line");
  }
}
~~~

For a JavaScript generator that has started running and paused at `yield`, exiting `for...of` early via `break`, `return`, or exception uses the **IteratorClose** mechanism to call `return()` if the iterator supports it; the generator thus executes `finally`. When both a processing error and a release error occur, understand error precedence rules of iterator closing or enclosing layers; do not assume both errors are always preserved.

**Limitation:** If we only call `next()` manually without exhausting or calling `return()`, the runtime has no way to know the work was abandoned. `finally` may not run.

~~~ts
const iterator = scan(openCursor);

const first = iterator.next(); // Only now is cursor opened.
// ... then neither next() nor return() is called.
// Cursor may remain open because the generator is paused.

iterator.return(undefined); // Asks generator to finish, triggering finally.
~~~

The `return()` method is an **iterator** mechanism, while `finally` is a **generator** cleanup implementation. For iterators implemented manually by third-party libraries, check `return()`'s contract: do not assume every iterator closes resources properly.

## 6. Opening too early and closing too early bugs

### Opening before the caller actually consumes

~~~ts
function makeLazyReaderBad(openCursor: () => Cursor): Generator<string> {
  const cursor = openCursor(); // Opens immediately upon pipeline creation.

  return (function* () {
    try {
      while (true) {
        const value = cursor.read();
        if (value === null) return;
        yield value;
      }
    } finally {
      cursor.close();
    }
  })();
}
~~~

If the caller only creates `makeLazyReaderBad(openCursor)` and never calls `next()`, the resource is **already open**, yet the generator body never started, so `finally` is never triggered either. Even calling `return()` before `next()` on an unstarted JavaScript generator **does not run its body or internal `finally` block**. That is why both **acquire** and **release** should live inside the generator's execution scope, as in `scan`.

### Closing before lazy data is consumed

The opposite bug occurs when an API manages a resource via callback, yet the callback returns an iterator that still needs the resource **after the callback ends**:

~~~ts
function withCursor<T>(
  openCursor: () => Cursor,
  use: (cursor: Cursor) => T
): T {
  const cursor = openCursor();
  try {
    return use(cursor);
  } finally {
    cursor.close();
  }
}

function createBrokenStream(openCursor: () => Cursor) {
  return withCursor(openCursor, cursor =>
    (function* () {
      while (true) {
        const value = cursor.read();
        if (value === null) return;
        yield value;
      }
    })()
  );
}

declare const openCursor: () => Cursor;
const stream = createBrokenStream(openCursor);
// withCursor already closed cursor before returning stream.
// stream.next() will try to read from the just-closed cursor.
~~~

In the second example, the callback merely **creates** a generator and returns immediately, so `withCursor` closes the cursor before the generator is iterated. With a real factory, `stream.next()` later attempts to read a closed resource.

**Principle:** A resource-scoped callback should **consume all work depending on that resource inside that scope**. If you want to return a lazy stream outward, the stream must own its own open/close mechanism or return alongside an explicit close handle.

## 7. Composing lazy transformations: closing across the pipeline

An advantage of functional programming is composing `map`, `filter`, and `take` transformations. Yet when the source holds a resource, we must also **propagate early-termination signals back to the source**.

Nested generators using `for...of` accomplish this:

~~~ts
function* filterItems<T>(
  source: Iterable<T>,
  keep: (item: T) => boolean
): Generator<T> {
  for (const item of source) {
    if (keep(item)) yield item;
  }
}

function* take<T>(
  source: Iterable<T>,
  limit: number
): Generator<T> {
  if (!Number.isInteger(limit) || limit < 0) {
    throw new RangeError("limit must be a non-negative integer");
  }
  if (limit === 0) return;

  let emitted = 0;
  for (const item of source) {
    yield item;
    emitted++;
    if (emitted >= limit) break;
  }
}

declare const openSource: () => Cursor;

const interesting = take(
  filterItems(scan(openSource), line => line.startsWith("WARN")),
  3
);

for (const line of interesting) {
  console.log(line);
}
~~~

When `take` hits its limit and proceeds to finish, `break` inside its `for...of` calls `filterItems`'s `return()`; the filter exits its loop and closes `scan`'s iterator; `scan` enters `finally` and closes the source. Thus, **closing propagates backward through the pipeline**.

Be precise about timing: because `yield` pauses the generator, if a caller calls `interesting.next()` three times and abandons it, `take` may still be paused **before the limit check after the third `yield`**. At that moment cleanup may not have happened yet. Iterating until `done` or calling `interesting.return(undefined)` terminates explicitly.

With other iterator/reactive/stream libraries, do not assume they automatically propagate close like the snippet above. Inspect how each operator handles `return`, `cancel`, `unsubscribe`, or `dispose`.

## 8. Async generators: cleanup must also be awaited

With network or database I/O, both `read()` and `close()` can be asynchronous:

~~~ts
type AsyncCursor = {
  read(): Promise<string | null>;
  close(): Promise<void>;
};

declare function openAsyncCursor(): Promise<AsyncCursor>;

async function* readMessages(): AsyncGenerator<string> {
  const cursor = await openAsyncCursor();

  try {
    while (true) {
      const message = await cursor.read();
      if (message === null) return;
      yield message;
    }
  } finally {
    await cursor.close();
  }
}

async function firstTwo(): Promise<string[]> {
  const collected: string[] = [];

  for await (const message of readMessages()) {
    collected.push(message);
    if (collected.length >= 2) break;
  }

  return collected;
}
~~~

`for await...of` uses the asynchronous iterator-closing mechanism (*AsyncIteratorClose*) when the loop stops early. With `async function*` above, `return()` lets `finally` run and `await cursor.close()` finish before the loop considers closing complete.

An important distinction: `cursor.close()` returns a promise, so **omitting `await`** can make the program treat processing as complete while the resource is still closing or closing fails.

If `openAsyncCursor()` fails before returning a resource, the `try/finally` block above has not started and there is no `cursor` to close. If the *open* operation itself allocates partial resources before throwing, **the open function** must clean up partial allocations or return a closeable handle; the generator cannot close an object it never received.

### Note when a data-consuming callback throws

~~~ts
async function readUntilInvalid(): Promise<void> {
  for await (const message of readMessages()) {
    if (message === "BAD") {
      throw new Error("Invalid data");
    }
  }
}
~~~

Normally, an exception in the `for await` body causes the loop to request closing the iterator, then propagates the error outward. However, if `close()` itself fails, policies for handling the **original error** and **cleanup error** must be designed explicitly; do not assume both always reach callers in a fixed format.

## 9. Cancellation requests differ from resource release

In JavaScript, `AbortController` and `AbortSignal` are commonly used to **signal intent to cancel** a pending computation. Sending a cancellation signal **does not automatically close resources**: I/O code must accept, observe, and act on that signal.

Define a read contract supporting cancellation:

~~~ts
type CancelableCursor = {
  read(signal: AbortSignal): Promise<string | null>;
  close(): Promise<void>;
};

declare function openCancelableCursor(
  signal: AbortSignal
): Promise<CancelableCursor>;

async function* streamMessages(
  signal: AbortSignal
): AsyncGenerator<string> {
  if (signal.aborted) {
    throw signal.reason ?? new Error("Canceled");
  }

  const cursor = await openCancelableCursor(signal);
  try {
    while (true) {
      if (signal.aborted) {
        throw signal.reason ?? new Error("Canceled");
      }
      const message = await cursor.read(signal);
      if (message === null) return;
      yield message;
    }
  } finally {
    await cursor.close();
  }
}
~~~

In this example, `read(signal)` is **assumed** to support aborting when the signal transitions to `aborted`. If `read`'s implementation ignores the signal, calling `abort()` while a `read()` is hanging will not guarantee immediate exit; `finally` may not run while the generator waits.

~~~ts
async function runCancelable(): Promise<void> {
  const controller = new AbortController();

  try {
    for await (const message of streamMessages(controller.signal)) {
      console.log(message);
      if (message === "STOP") {
        controller.abort(new Error("Sufficient data"));
        break;
      }
    }
  } finally {
    // With break from for-await, the iterator gets a chance to run finally.
    // Pending tasks and resource closing must have their own contracts.
  }
}
~~~

Here `break` actively initiates iterator closing. `abort()` signals the underlying operation. The two actions **complement each other**: one asks the running work to stop, the other follows the stream's closing protocol.

### What happens if `next()` is pending?

Suppose an `await iterator.next()` call is waiting on `cursor.read()` and never returns. Merely calling `iterator.return(undefined)` may **not interrupt the pending read immediately**: an async generator's `return()` request can queue behind the active `next()` call until it settles. Therefore, an API needing timely cancellation should provide an **independent I/O interruption path** (such as an actually supported `AbortSignal` or an appropriate driver close/abort method).

A timeout is only meaningful when it triggers a real interruption mechanism. Using `Promise.race` to return early while the read keeps running in the background **does not stop I/O automatically**, and risks leaking resources without separate cleanup.

## 10. The acquire–use–release (*bracket*) pattern

For well-scoped work, a reliable design is:

\[
\operatorname{bracket}(\operatorname{acquire},\operatorname{use},\operatorname{release}).
\]

The computation acquires a resource, uses it within a scope, and releases it whether `use` returns normally or throws an error.

~~~ts
async function withResource<R, T>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<T>,
  release: (resource: R) => Promise<void>
): Promise<T> {
  const resource = await acquire();
  try {
    return await use(resource);
  } finally {
    await release(resource);
  }
}
~~~

**Why `return await use(resource)`?** Inside an async `try/finally`, you must wait for `use` to settle **before** entering `finally`. Writing `return use(resource)` can let `finally` release the resource before the promise returned by `use` settles.

Appropriate usage:

~~~ts
declare function openAsyncCursor(): Promise<AsyncCursor>;

const count = withResource(
  openAsyncCursor,
  async cursor => {
    let result = 0;
    while (true) {
      const message = await cursor.read();
      if (message === null) return result;
      result += 1;
    }
  },
  cursor => cursor.close()
);
~~~

This way, the callback **consumes data immediately inside the ownership scope**. Once `withResource` resolves or rejects, it has already executed the release branch.

### Never return a lazy iterator from an already-closed scope

~~~ts
async function invalidScope(): Promise<AsyncGenerator<string>> {
  return withResource(
    openAsyncCursor,
    async cursor => {
      async function* values(): AsyncGenerator<string> {
        while (true) {
          const item = await cursor.read();
          if (item === null) return;
          yield item;
        }
      }
      return values(); // Only creates iterator; hasn't read yet.
    },
    cursor => cursor.close()
  );
}
~~~

`withResource` closes `cursor` as soon as the callback returns the generator. When the caller iterates later, `read()` may run on a closed resource. If an API must return a stream, **put `acquire` and `release` inside the generator itself** (as in section 8), or return a **stream + dispose** object with an explicit lifecycle contract.

### Connection to Haskell

In Haskell, `bracket` from `Control.Exception` is a familiar resource-management pattern:

~~~haskell
import Control.Exception (bracket)
import System.IO (openFile, hClose, IOMode(ReadMode), hGetLine)

readFirstLine :: FilePath -> IO String
readFirstLine path =
  bracket (openFile path ReadMode) hClose hGetLine
~~~

`bracket` guarantees the release action is called when the usage action finishes, even on exceptions; its implementation also handles asynchronous exceptions around acquire/release under Haskell semantics. Yet if `use` **returns a lazy value that still needs to read the handle after the scope ends**, users can still hit errors reading a closed resource. `bracket` protects **`use`'s execution scope**, without magically making resource-dependent lazy values independent.

## 11. Handling errors during release

Cleanup itself can fail: flushing a file errors, a database refuses rollback, a socket fails to close. Thus:

~~~ts
try {
  await doWork();
} finally {
  await closeResource();
}
~~~

is a good foundation but does not fully specify an error-reporting policy. If **both `doWork()` and `closeResource()` reject**, the cleanup error can mask the original error. To preserve both, collect them explicitly and report via `AggregateError` or a dedicated result structure. Depending on the system, you can also prioritize the business error and log cleanup errors to telemetry, yet decide deliberately because it affects reliability and resource leaks.

### Releasing multiple resources in reverse order

~~~ts
type Resource = { close(): Promise<void> };
declare function openOuter(): Promise<Resource>;
declare function openInner(outer: Resource): Promise<Resource>;
declare function perform(outer: Resource, inner: Resource): Promise<void>;

async function nestedScope(): Promise<void> {
  const outer = await openOuter();
  try {
    const inner = await openInner(outer);
    try {
      await perform(outer, inner);
    } finally {
      await inner.close();
    }
  } finally {
    await outer.close();
  }
}
~~~

When `perform` finishes or throws, `inner` is requested to close before `outer`. If `openInner` fails, the outer `finally` block still gets a chance to close `outer`. With more resources, a *disposal stack* or scope manager avoids deep nesting.

Modern JavaScript includes scoped resource-management syntax like `using` and `await using` with `Symbol.dispose` / `Symbol.asyncDispose`, though **support still depends on runtime, compiler, target, and libraries**. `try/finally` remains the widely applicable foundation.

## 12. Garbage collection does not replace intentional cleanup

**Garbage collection (GC)** reclaims an object's memory when the collector determines it is unreachable. GC is not a guarantee that file handles, sockets, cursors, or locks will close when the application needs them closed.

Example:

~~~ts
declare const openCursor: () => Cursor;

const abandoned = scan(openCursor);
abandoned.next(); // May open resource and pause after yield.

// Never read to end, never call return(), never release explicitly.
// Cannot rely on GC timing to close the resource on time.
~~~

`FinalizationRegistry` or GC-driven destructors, where available, are not a basis for timely resource closing either: cleanup callbacks have no prompt execution guarantee and may not run before process exit. For **transactions, locks, connections, and file descriptor limits**, prefer scoped cleanup with clear guarantees.

If an API hands resource ownership to callers, documentation must state:

- Must the caller exhaust the stream, call `return()`, `close()`, or `dispose()`?
- Is closing synchronous or does it require `await`?
- When canceling mid-I/O, which method unblocks pending operations?
- Is repeated closing allowed, and does it affect iterators sharing the source?

## 13. Reusing, sharing, and caching lazy streams

An **iterable** can create a fresh iterator for each traversal, whereas an **iterator** carries progress state and typically moves forward only.

~~~ts
function* numbers(): Generator<number> {
  yield 1;
  yield 2;
}

const oneShot = numbers();
console.log([...oneShot]); // [1, 2]
console.log([...oneShot]); // []

const reusable = { [Symbol.iterator]: numbers };
console.log([...reusable]); // [1, 2]
console.log([...reusable]); // [1, 2]
~~~

With resource-backed sources, questions about **multiple consumers** become more critical:

- If two consumers call `next()` on **one iterator**, they usually consume one shared state; one can steal elements another expects.
- If each traversal creates a **new iterator**, each pass may need its own file/connection/cursor. Account for resource limits and per-pass close policies.
- If a wrapper **caches results**, the cache may hold resource references or values fetched from the source. Distinguish caching **data detached from resources** from caching a live iterator.
- If one consumer calls `return()` on a shared source, others can lose the source. This calls for centralized ownership, reference counting, or a *multicast* design with explicit stop policies.

Do not assume lazy transformations can be freely repeated like pure functions on immutable lists. With I/O, a second traversal may read different data; the source may already be closed; or a stream may only support single-pass reading.

## 14. Choosing between callback APIs and lazy-stream APIs

| Criterion | Callback API with resource scope | API returning resource-owning lazy stream |
|---|---|---|
| Familiar shape | `withResource(open, use, close)` | `scan(openCursor)` or `readMessages()` |
| Who decides usage duration? | Callback and scoping wrapper | Caller pulling elements and closing stream |
| Advantage | Easy to know when resources close | Reads only needed data; composes `filter`/`take` |
| Typical risk | Callback returns iterator still needing resource after callback exits | Caller abandons iterator before exhausting it |
| On cancellation | Cancel work in `use`, then `finally` closes | Needs both pending-op cancellation and iterator close protocol |
| Best suited for | Short queries, transactions, updates with clear end points | Reading large streams, streaming, partial consumption |

Callback APIs are a solid choice when resource-backed work has a **short, well-defined scope**. Lazy-stream APIs shine when saving memory and incremental processing matter, yet shift completion and cancellation obligations onto consumers.

**Design trade-off:** The more you let callers defer, chunk, cancel, or pass streams across layers, the clearer ownership and cleanup protocols must be. Laziness reduces unnecessary computation, without making resource-holding costs disappear.

## 15. Testing resource lifecycles with observable mocks

To test resource release, create a fake cursor recording open/close events:

~~~ts
function trackedCursor(
  values: readonly string[],
  events: string[]
): Cursor {
  events.push("open");
  let index = 0;
  let closed = false;

  return {
    read() {
      if (closed) throw new Error("Read after close");
      return index < values.length ? values[index++] : null;
    },
    close() {
      if (!closed) {
        closed = true;
        events.push("close");
      }
    }
  };
}

const events: string[] = [];
const source = scan(() => trackedCursor(["a", "b"], events));

console.assert(events.length === 0); // Lazy: not opened yet.
console.assert(source.next().value === "a");
console.assert(events.join(",") === "open");

source.return(undefined); // Early close.
console.assert(events.join(",") === "open,close");
~~~

You can swap in a fake cursor throwing on the second read to confirm `finally` still calls `close()`. With async generators, replace `close()` with an observable promise and verify `return()` is **awaited** before asserting closing completed.

A test matrix should cover:

| Scenario | What to verify |
|---|---|
| Generator created, no `next()` yet | No resource opened prematurely |
| Iterated to completion | Resource closed |
| `break` or `return()` | Closed even without reading everything |
| Error during read | Closed then error propagated |
| Error in processing callback | Loop requests closing iterator |
| Abort before opening | Resource not opened unnecessarily |
| Abort while `read()` is waiting | I/O operation can unblock and cleanup actually finishes |
| `close()` throws error | Cleanup error reported per policy |
| Two consumers sharing one source | Neither closes wrongly or consumes violating contract |
| Consumer calls `next()` then abandons | Docs/API offer explicit close, without assuming GC handles it |

## 16. Applied exercises

**Exercise 1 — Lifecycle analysis.** A generator opens a cursor inside its body, uses `try/finally` to close it, and `yield`s 100 elements. The caller runs `for...of` and `break`s after the third element. Is the resource requested to close? How does calling `next()` three times manually and abandoning it differ?

**Exercise 2 — Spot the bug.** Consider:

~~~ts
function makeStream(open: () => Cursor) {
  const cursor = open();
  return (function* () {
    try {
      yield cursor.read();
    } finally {
      cursor.close();
    }
  })();
}
~~~

If the caller only obtains the iterator and never runs it, what happens? Move `open()` to avoid opening the resource unnecessarily.

**Exercise 3 — Async cleanup.** Why is the snippet below at risk of a bug despite having `finally`?

~~~ts
async function process(cursor: AsyncCursor): Promise<void> {
  try {
    await cursor.read();
  } finally {
    cursor.close(); // Not awaited.
  }
}
~~~

**Exercise 4 — Cancellation and timeout.** A `cursor.read()` function does not accept `AbortSignal` and can hang forever. The caller calls `controller.abort()` then `iterator.return()`. Can we conclude the resource closes immediately? Propose a better cancellation contract.

**Exercise 5 — Scoping problem.** Why should `withResource` in section 10 not return a lazy iterator still using the resource? What two API design approaches solve this?

**Exercise 6 — Dual errors.** If `use()` throws error A and `release()` throws error B, how should errors be recorded and presented so operators do not lose information?

### Answer hints

1. `for...of` calls `return()` upon `break`, so for an active generator, `finally` runs and closes. Calling `next()` three times and abandoning sends no explicit close signal, so the resource can stay open.
2. `open()` runs immediately when `makeStream` is called, yet the generator might never run so `finally` is never invoked. Move `const cursor = open()` into **the generator body**, before the `try` block, closing inside `finally`.
3. `close()` is asynchronous; not awaiting can let `process()` settle before the resource closes, and close errors may go unhandled. Fix to `await cursor.close()`.
4. No. `abort()` only signals, and `return()` can wait on an active `next()`. The driver needs `read(signal)` support or an independent I/O interruption mechanism, while awaiting cleanup and specifying timeouts.
5. Because `withResource` closes the resource when the callback returns, before the lazy stream is iterated. Either (a) consume all data inside the callback and return only **values detached from the resource**, or (b) let the generator manage acquire/release itself and require consumers to close the stream.
6. Record both **A as the processing error** and **B as the cleanup error** using an aggregate error structure or linked telemetry per predefined policy; never silently swallow the resource error.

## 17. Pre-production design checklist

1. **Acquisition:** Is the resource opened when the pipeline is created or when data is first genuinely needed? Who is responsible if opening fails midway?
2. **Ownership:** Who owns and has authority to close the resource? Can the stream be shared or consumed multiple times?
3. **Completion:** When exhausted, does `finally` or an equivalent mechanism run and get awaited?
4. **Early exit:** Do `take`, `break`, exceptions, and intermediate operators propagate close requests all the way to the source?
5. **Cancellation:** Can cancellation signals interrupt a pending `read()`, or are they only checked after the next read?
6. **Cleanup failure:** Are release errors detected, logged, and handled without losing original error details?
7. **Scope:** Does any lazy value escape the resource scope while still needing to use that resource?
8. **Verification:** Have exhaustion, early stop, error, cancellation, and abandonment paths been tested with a fake source tracking open/close?

When working with laziness, **an unfinished result does not mean a resource was unused**, and **no longer needing data does not automatically release resources**. Solid design ties stream usage rights to a clear termination path, prefers `try/finally` or *bracket* for intentional closing, and uses cancellation mechanisms capable of acting on real I/O. Only then do functional programming's benefits of composition and on-demand processing pair with reliable resource management.
