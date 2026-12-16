# Handling Exceptions and Cancellation in Resource Lifecycles

In **Functional Programming**, *pure functions* can be evaluated by looking at their inputs and outputs. Yet real-world applications also work with **files, connections, locks, data streams, transaction sessions, network requests, and asynchronous tasks**. These entities have *lifecycles* and generally must be released whether the computation succeeds, throws an exception, or is cancelled.

A common mistake is writing cleanup code only at the end of the success path. When an earlier step throws an exception, returns early, or receives a cancellation signal, the release code never runs. Another mistake is catching an exception and silently returning a default value, accidentally swallowing cancellation signals or hiding root causes. In this lesson belonging to the **State and Side Effects** chapter, we design resource boundaries using the **acquire → use → release** rule, combining **`try/finally`**, the **`bracket`** pattern, and **cooperative cancellation**.

The goal is not to turn I/O into side-effect-free computation. The goal is to **make resource ownership, cleanup ordering, failure paths, and cancellation policies explicit contracts**, keeping the pure computational core easy to test while keeping environment interactions under control.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the **unacquired – in use – releasing – released** states of a resource.
2. Use `try/finally` to clean up properly on success, early `return`, or exceptions, including in `async` functions.
3. Implement the **`bracket`** pattern to encapsulate resource ownership into a clear scope.
4. Distinguish **business errors**, **technical exceptions**, and **task cancellation requests**; decide which errors to propagate.
5. Use `AbortController`/`AbortSignal` to express cooperative cancellation and remove listeners and timers on completion.
6. Recognize risks of `Promise.all`, concurrent tasks, asynchronous loops, and cleanup failures.
7. Design tests covering **success / failure / cancellation / cleanup failure** branches.

## 1. Why Are Resource Lifecycles Unlike Ordinary Values?

An immutable value such as `{ id: 1, name: "Lan" }` can be passed between functions without needing a "close" step after use. By contrast, a resource is usually tied to **state outside the program**:

- A file handle holds an operating system file descriptor.
- A network connection uses a socket, buffers, or a protocol state with a remote peer.
- A lock blocks other operations until released.
- A stream may continue receiving data even when no reader remains.
- A database transaction needs **commit** or **rollback** according to business rules.
- A running task may need to be told to stop and then **awaited until termination**.

Failing to return an expected value and failing to release a resource are **two different problems**. A computation may fail cleanly by business rules yet still need to close a connection. Conversely, a computation may return the right result yet fail to release a lock, causing system-wide failure.

### 1.1. Lifecycle Diagram

```text
      Unowned
         |
         | acquire succeeds
         v
      Owned
         |
         | use: success / error / cancel
         v
      Cleaning up
         |
         | release succeeds
         v
      Released
```

When `acquire` fails before handing ownership to the caller, it must be handled separately. If acquisition acquired **part** of a resource and then failed, **the acquisition step itself must clean up what it acquired**, because the caller does not yet hold a complete object to release.

A foundational principle:

> **Whoever owns acquisition must specify who is responsible for release and when ownership transfers.**

Do not rely on *garbage collection* to promptly release connections, locks, or tasks requiring protocol termination. The garbage collector manages memory; releasing external resources typically has timing and protocol requirements of its own.

## 2. Why Is Cleaning Up on the "Last Line" Insufficient?

The following example easily leaks:

```ts
type Connection = {
  read(): string;
  close(): void;
};

declare function openConnection(): Connection;

function readUnsafe(): string {
  const connection = openConnection();
  const result = connection.read();
  connection.close();
  return result;
}
```

If `connection.read()` throws an exception, `connection.close()` is never called. If we later add an early `return` branch in the middle, closing can also be skipped. Usage must be placed inside a **mandatory cleanup scope**:

```ts
function readSafely(): string {
  const connection = openConnection();

  try {
    return connection.read();
  } finally {
    connection.close();
  }
}
```

`finally` runs when the `try` block finishes normally, on `return`, or when an exception is thrown. If `read()` throws while `close()` completes normally, `read()`'s exception continues propagating after cleanup.

### 2.1. `finally` Is Not an Absolute Guarantee

`finally` is a vital tool, yet should not be treated as magic:

- If the process is forcibly terminated, power fails, or the runtime crashes, the program may never reach `finally`.
- If code inside `finally` hangs indefinitely or throws, cleanup may fail to complete.
- If a resource is acquired before `try` and acquisition partially succeeds before failing, an outer `finally` may not know what parts to clean up.
- If the `try` block starts a background task and **does not wait** for it, `finally` can close the resource while the background task still uses it.

Therefore, combine `finally` with **clear ownership**, **never letting work escape the resource scope**, and operational policies for failures unrecoverable within the process.

## 3. Wrapping Lifecycles with the `bracket` Pattern

In functional programming, **`bracket`** is a three-step organizational pattern:

\[
\operatorname{bracket}(\operatorname{acquire},
\operatorname{use},
\operatorname{release}).
\]

Instead of requiring every call site to remember `try/finally`, we can define a reusable function:

```ts
function withResource<R, A>(
  acquire: () => R,
  use: (resource: R) => A,
  release: (resource: R) => void
): A {
  const resource = acquire();

  try {
    return use(resource);
  } finally {
    release(resource);
  }
}
```

`R` is the resource type, `A` is the result type. `withResource` itself governs how long the resource is owned. `use` receives the resource only within that window, and the result is returned to the caller.

```ts
function readWithBracket(): string {
  return withResource(
    openConnection,
    connection => connection.read(),
    connection => connection.close()
  );
}
```

This pattern offers three benefits:

1. **Cleanup rules live in one place**: when `use` throws or returns early, `release` still runs.
2. **Visible ownership scope**: the resource enters `use` and is released before `withResource` returns.
3. **Separation of policy and business logic**: code using the resource focuses on computation, while `bracket` handles lifecycle.

### 3.1. Ownership Scope Cannot Be Bypassed via Return Values

A subtle bug is returning **the resource itself** or returning a callback that still uses the resource:

```ts
const readLater = withResource(
  openConnection,
  connection => () => connection.read(),
  connection => connection.close()
);

// readLater() now uses an already-closed connection.
```

This is **resource escape**: a value carrying access to the resource escaped its ownership scope. Having `bracket` alone is not safe enough; APIs must also forbid returning live objects tied to closed resources or clearly specify usage lifetimes.

In languages with type systems tracking ownership or lifetimes, some of these bugs are caught at compile time. TypeScript does not enforce that automatically, so API conventions, documentation, and testing are required.

## 4. `async` and `finally`: Must Await Work **and** Cleanup

In modern systems, opening, using, and closing resources can all be asynchronous. The synchronous `withResource` above is insufficient if `use` returns a Promise and code does not wait for it.

An asynchronous version:

```ts
async function withAsyncResource<R, A>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<A>,
  release: (resource: R) => Promise<void>
): Promise<A> {
  const resource = await acquire();

  try {
    return await use(resource);
  } finally {
    await release(resource);
  }
}
```

The two `await` keywords here serve different purposes:

- `await use(resource)` ensures **waiting for the resource-using task's result** before moving to cleanup.
- `await release(resource)` ensures **waiting for release to finish** before the Promise returned by `withAsyncResource` resolves or rejects.

### 4.1. Common Bug: Returning a Promise from `try` Without `await`

```ts
async function withResourceWrong<R, A>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<A>,
  release: (resource: R) => Promise<void>
): Promise<A> {
  const resource = await acquire();

  try {
    return use(resource); // WRONG for keeping the resource alive until use finishes.
  } finally {
    await release(resource);
  }
}
```

Here `return use(resource)` starts usage and returns the Promise **without waiting for it to finish** before running `finally`. The connection can close while `use` is still waiting for data. `return await use(resource)` is intentional to preserve the lifecycle.

A practical rule: when a resource must remain alive until a Promise settles, **that Promise must be awaited inside the `try` block managing the resource**.

### 4.2. Example with a Simulated Resource

```ts
type Lease = Readonly<{
  fetchValue(): Promise<string>;
  close(): Promise<void>;
}>;

async function openLease(): Promise<Lease> {
  let closed = false;

  return {
    async fetchValue() {
      if (closed) throw new Error("Lease already closed");
      return "payload";
    },

    async close() {
      if (closed) return;
      closed = true;
      console.log("Lease released");
    }
  };
}

async function readPayload(): Promise<string> {
  return withAsyncResource(
    openLease,
    lease => lease.fetchValue(),
    lease => lease.close()
  );
}
```

In this example, `close` is designed to **cause no harmful effect if called again**. This is a useful property at release boundaries, though one must not assume every `close` API is idempotent; some libraries throw errors if closed a second time.

## 5. What If Both the Main Operation and Cleanup Fail?

An easily overlooked issue: `finally` can **throw a new exception**, masking the original exception.

```ts
function dangerousFinally(): never {
  try {
    throw new Error("Could not read data");
  } finally {
    throw new Error("Could not close connection");
  }
}

// Caller sees "Could not close connection".
// The original read error is no longer the propagated exception.
```

There is no single handling strategy suited to every application. You may prioritize the original business error, prioritize critical cleanup errors, or report **both**. For systems needing investigation, preserving both causes is often helpful.

### 5.1. A `bracket` That Preserves Both Errors

Illustrative example using `AggregateError` so neither cause is lost:

```ts
async function withAsyncResourceReportingBoth<R, A>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<A>,
  release: (resource: R) => Promise<void>
): Promise<A> {
  const resource = await acquire();

  let value!: A;
  let operationFailed = false;
  let operationError: unknown;

  try {
    value = await use(resource);
  } catch (cause: unknown) {
    operationFailed = true;
    operationError = cause;
  }

  let cleanupFailed = false;
  let cleanupError: unknown;

  try {
    await release(resource);
  } catch (cause: unknown) {
    cleanupFailed = true;
    cleanupError = cause;
  }

  if (operationFailed && cleanupFailed) {
    throw new AggregateError(
      [operationError, cleanupError],
      "Both operation and cleanup failed"
    );
  }
  if (operationFailed) throw operationError;
  if (cleanupFailed) throw cleanupError;

  return value;
}
```

Here `operationFailed` and `cleanupFailed` are tracked separately from the error values because JavaScript allows `throw undefined`. Simply checking `if (operationError)` would accidentally miss *falsy* thrown values.

When **`acquire` throws before returning a resource**, the function does not call `release` because it does not own an `R` yet. Cleaning up partial allocation belongs to `acquire`. Furthermore, if an error occurs while creating or handling the aggregate error itself, an incident-observation policy is still needed at a higher layer.

### 5.2. Recording Cleanup Errors Without Swallowing Business Errors

Another approach is **logging the cleanup error** in internal logging while propagating the primary operational error. This fits when the UI only needs to know the operation failed, while operations staff need to know a connection failed to release.

However, never do this:

```ts
try {
  await performOperation();
} catch {
  // Report nothing.
}

// Intentionally ignoring exceptions and reporting "success" hides incidents.
```

If catching errors to convert them into a `Result`, preserve the meaning of the failure. If catching errors during cleanup, establish explicit rules for **which error propagates** and **which error is logged**.

## 6. Task Cancellation Is Not a "Normal Failure" Exception

**Cancellation** expresses a request: *this piece of work no longer needs to continue*. Cancellation may come from a user navigating away, an expired deadline, a shutting-down process, or a sibling task failing.

In asynchronous systems, "cancellation" is usually **a cooperative protocol**:

1. A component emits a **cancellation signal**.
2. The task receives or observes the signal.
3. The task **stops starting new work** and attempts to abort pending work if the API supports it.
4. The task runs cleanup in `finally`.
5. The task's owner **waits for the task to finish** before releasing shared resources or reporting completion.

Not every cancellation call immediately halts every operation. A CPU calculation that never checks the signal can keep running; a remote service may have already persisted data before the connection dropped.

### 6.1. `AbortController` and `AbortSignal`

In modern JavaScript, `AbortController` creates an `AbortSignal` to pass into APIs that support cancellation:

```ts
const controller = new AbortController();
const signal = controller.signal;

console.log(signal.aborted); // false

controller.abort();

console.log(signal.aborted); // true
```

`AbortSignal` only reflects the signal. It **does not automatically stop** an arbitrary task unless the task uses that signal. When an API accepts `signal`, that API decides how to react: reject the Promise, stop reading data, abort the request, or cancel only part of the work.

`AbortController.abort(reason)` can carry a **cancellation reason**. That reason can be any JavaScript value; do not assume it is always a `DOMException`.

### 6.2. Checking Cancellation Before and During Work

```ts
function requireNotAborted(signal: AbortSignal): void {
  if (signal.aborted) {
    throw signal.reason ??
      new DOMException("Task was cancelled", "AbortError");
  }
}

function sumWithCancellation(
  values: readonly number[],
  signal: AbortSignal
): number {
  let total = 0;

  for (const value of values) {
    requireNotAborted(signal);
    total += value;
  }

  return total;
}
```

This snippet checks before each iteration, yet in a very long synchronous loop, **a cancellation event triggered elsewhere on the same JavaScript thread** cannot be processed until the loop yields control. For long CPU work, chunk work to yield to the event loop or use an appropriate worker; checking `signal.aborted` inside a synchronous loop alone is not enough to keep the UI responsive.

## 7. Writing a Cancellable Wait Operation Yourself

A task must **both observe the cancellation signal and release event listeners and timers** upon completion. Example of a delay function:

```ts
function cancellationReason(signal: AbortSignal): unknown {
  return signal.reason ??
    new DOMException("Task was cancelled", "AbortError");
}

function delayWithSignal(
  milliseconds: number,
  signal: AbortSignal
): Promise<void> {
  return new Promise<void>((resolve, reject) => {
    if (signal.aborted) {
      reject(cancellationReason(signal));
      return;
    }

    const onAbort = () => {
      clearTimeout(timer);
      signal.removeEventListener("abort", onAbort);
      reject(cancellationReason(signal));
    };

    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, milliseconds);

    signal.addEventListener("abort", onAbort, { once: true });
  });
}
```

With this illustrative API:

- If the signal is already aborted **before calling**, the Promise rejects immediately.
- If aborted while waiting, the abort callback **clears the timer** and rejects the Promise.
- If the full wait elapses, the timer callback **removes the abort listener** and resolves the Promise.

This code assumes `milliseconds` is finite and non-negative per caller contract; when building a public library, add input range validation and handling for overly large durations. Functions with long lifetimes or creating many listeners should be checked for listener and memory leaks.

### 7.1. Cancellation Within a Resource Scope

We can combine `withAsyncResource` with `delayWithSignal`:

```ts
async function workInsideLease(
  signal: AbortSignal
): Promise<string> {
  return withAsyncResource(
    openLease,
    async lease => {
      requireNotAborted(signal);
      await delayWithSignal(100, signal);
      requireNotAborted(signal);
      return lease.fetchValue();
    },
    lease => lease.close()
  );
}
```

If cancelled during `delayWithSignal`, `use`'s Promise rejects, and then `withAsyncResource` still **awaits `lease.close()` to complete**. This is the desired behavior: the task stops unnecessary work, yet **does not skip its release obligation**.

**Do not pass the already-aborted signal into the release step by default.** If `close()` receives an aborted signal and rejects immediately, we may lose the chance to release a connection or lock. In many designs, cleanup must be shielded from ordinary cancellation signals or given a **separate cleanup time budget**. Even so, cleanup can hang; systems need timeout or monitoring policies suited to the resource.

## 8. Distinguishing Cancellation, Timeouts, and Operational Errors

Three situations can all end in a rejected Promise yet carry **different meanings**:

| Situation | Example | Policy typically worth considering |
|---|---|---|
| **Intentional cancellation** | User navigated away, stale result no longer needed | Stop work, clean up, usually do not display an error alert as an incident |
| **Expiration** (*timeout/deadline*) | Request exceeded allowed time | Cancel if possible, report expiration, consider retry depending on operation nature |
| **Operational error** | Network loss, permission denied, disk failure | Propagate informative error, log, recover in a controlled manner |

Do not write:

```ts
try {
  await doSomethingWithNetwork();
} catch {
  return "Default data";
}
```

if `doSomethingWithNetwork` can be cancelled. The `catch` branch conflates **the user no longer wants the result** with **the system failed to fetch data**. This can cause the application to display stale data or keep running steps that are no longer needed.

### 8.1. Do Not Classify Cancellation Solely by Error Name

Some APIs reject with a `DOMException` named `AbortError` on cancellation; other APIs may use a custom `Error` or the passed `signal.reason`. Therefore classification logic should rely on **the API contract and task context**, not solely on:

```ts
const isAbortError = (cause: unknown): boolean =>
  cause instanceof DOMException &&
  cause.name === "AbortError";
```

This helper can be useful for specific APIs, yet **does not identify every cancellation case**. If the program intentionally passes a cancellation signal with a custom reason, preserve that information in the contract or a tagged error type. Also, do not assume every exception thrown after `signal.aborted === true` originated from cancellation: an independent error may have occurred earlier or concurrently.

### 8.2. Timeouts Must Match the Scope Being Bounded

A timeout placed around `fetch(url)` may only bound **the time to receive response headers**. If `response.body` is read afterward, determine whether body reading belongs to the same deadline. Conversely, `Promise.race` between a call and a timer only lets **the waiter stop waiting**; it does not automatically halt the losing task.

Sound design must answer: *do we want to bound wait time, task execution time, or the entire lifecycle including cleanup?* Those are three potentially different contracts.

## 9. `Promise.all` Does Not Automatically Cancel Remaining Tasks

Suppose three tasks using different resources run concurrently:

```ts
async function runThree(
  tasks: readonly (() => Promise<string>)[]
): Promise<string[]> {
  return Promise.all(tasks.map(task => task()));
}
```

When one Promise rejects, the Promise returned by `Promise.all` also rejects, yet **the other Promises are not automatically cancelled**. They can continue sending requests or writing data even after the caller has left the `await`.

If the remaining tasks are using group-owned resources, closing the shared resource immediately when `Promise.all` rejects can cause **use-after-close** bugs.

### 9.1. Requesting Cancellation of Sibling Tasks and Waiting for Them to Finish

An intentional approach for tasks that **support `AbortSignal`**:

```ts
async function runGroup<A>(
  tasks: readonly ((signal: AbortSignal) => Promise<A>)[]
): Promise<A[]> {
  const controller = new AbortController();

  const pending = tasks.map(task =>
    Promise.resolve().then(() => task(controller.signal))
  );

  try {
    return await Promise.all(pending);
  } catch (cause: unknown) {
    controller.abort(cause);
    await Promise.allSettled(pending);
    throw cause;
  }
}
```

When one task fails, the function **requests cancellation** of the remaining tasks and **waits for all Promises to settle** before rethrowing the error. This helps when shared resources are cleaned up afterward.

However, there are key limitations:

- `controller.abort(cause)` is only a **request**, not a guarantee that tasks will stop on their own.
- If a task **ignores the signal and never settles**, `Promise.allSettled` can also hang forever.
- For any task that already performed side effects, cancellation **does not undo** them.
- When cancellation can come from **outside the group**, pass and link the parent group's signal rather than creating only an internal controller as shown.
- Tasks may fail nearly simultaneously; the function above propagates whichever error caused `Promise.all` to reject, without aggregating all causes.

This idea is close to **structured concurrency**: child tasks live within a parent scope's lifetime, and the parent scope does not exit before deciding how to cancel/await child tasks. Basic JavaScript does not enforce this fully through `Promise.all` alone; application architecture or libraries must supply the missing guarantees.

## 10. Asynchronous Streams and Early Termination

A data source consumed incrementally also has a lifecycle. In JavaScript, an **async generator** can use `try/finally` to close the resource when the consuming loop finishes normally or **exits early via `break`**.

Example simulating a source with a row-by-row read method:

```ts
type RowSource = Readonly<{
  nextRow(): Promise<string | null>;
  close(): Promise<void>;
}>;

declare function openRowSource(): Promise<RowSource>;

async function* rows(): AsyncGenerator<string> {
  const source = await openRowSource();

  try {
    while (true) {
      const row = await source.nextRow();
      if (row === null) return;
      yield row;
    }
  } finally {
    await source.close();
  }
}

async function readFirstRow(): Promise<string | undefined> {
  for await (const row of rows()) {
    return row; // The for-await loop terminates early.
  }
  return undefined;
}
```

When `for await...of` exits early, it calls `return()` on the iterator if present. For an async generator paused at `yield`, this lets the generator's `finally` run and await `source.close()`.

### 10.1. Cancelling a Loop Waiting for Data

`return()` does not guarantee that an indefinitely waiting `nextRow()` call will finish immediately. If the source exposes a cancellation API, pass a signal or invoke the cancel method per the source's contract so **the pending read is unblocked**. Different sources distinguish:

- **Closing** the data source handle.
- **Cancelling** an in-progress read request.
- **Releasing a lock** on a stream without cancelling the entire source.

For example, in some stream APIs, `cancel()` and `releaseLock()` are not equivalent. Pick the right operation according to **ownership**: a consumer may only be permitted to return its reader lock, not cancel a shared source.

## 11. Typed Error Data and Cleanup Responsibility

In functional style, we can use `Result<A,E>` to represent expected failures:

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const ok = <A>(value: A): Result<A, never> =>
  ({ ok: true, value });

const err = <E>(error: E): Result<never, E> =>
  ({ ok: false, error });
```

A data-reading function can return `Result` **without throwing exceptions for expected business errors**. Yet using `Result` **does not replace** resource management:

```ts
type ReadError = Readonly<{
  kind: "missing_data";
}>;

async function loadRecord(): Promise<Result<string, ReadError>> {
  return withAsyncResource(
    openLease,
    async lease => {
      const data = await lease.fetchValue();

      return data.length === 0
        ? err<ReadError>({ kind: "missing_data" })
        : ok(data);
    },
    lease => lease.close()
  );
}
```

If `data` is empty, the function returns `Err` **as a resolved Promise value**, yet `withAsyncResource` still releases `lease` before returning the result. If `lease.fetchValue()` throws, `withAsyncResource` also runs cleanup before the Promise rejects.

Distinguish three kinds of paths:

| Path | Example representation | Cleanup needed? |
|---|---|---|
| Success | `Ok(value)` | Yes |
| Expected business error | `Err(missing_data)` | Yes |
| Exception, environment error, or cancellation | Rejected Promise / aborted signal | Yes |

In some effect models, cancellation is represented on a control channel distinct from the business-error channel. This is a meaningful choice: **callers should not accidentally recover from cancellation as though it were a normal data error**.

### 11.1. "Immutable Data" Does Not Automatically Solve Resource Management

We can build completely immutable processors for post-read computation:

```ts
function normalizeRows(rows: readonly string[]): readonly string[] {
  return rows
    .map(row => row.trim())
    .filter(row => row.length > 0);
}
```

This function is easy to test because it owns no file or connection. However, **reading `rows` from the source** still must manage resources, cancellation, and errors across the lifecycle. A helpful organization is:

```text
Imperative shell:
  acquire -> read / cancel / handle exceptions -> release
                      |
                      v
Functional core:
  transform immutable data with pure functions
                      |
                      v
Imperative shell:
  write result / commit / report errors
```

This **isolates side effects at the boundary**, without denying that the application needs side effects.

## 12. Testing All Four Lifecycle Paths

Testing only the success case is not enough. A resource-management layer should be tested for at least these cases:

1. **Success:** `acquire`, `use`, `release` run in order.
2. **`use` throws:** `release` still runs and the main error propagates per policy.
3. **Task cancellation:** user code observes the signal; `release` runs without leaving child tasks using a closed resource.
4. **`release` throws:** cleanup errors are neither dropped nor allowed to mask prior errors contrary to policy.

### 12.1. Verifying Order via an Internal Log

```ts
async function testLifecycle(): Promise<void> {
  const events: string[] = [];

  const value = await withAsyncResource(
    async () => {
      events.push("acquire");
      return { id: 1 };
    },
    async resource => {
      events.push("use:" + resource.id);
      return "done";
    },
    async resource => {
      events.push("release:" + resource.id);
    }
  );

  if (value !== "done") {
    throw new Error("Wrong result");
  }

  if (events.join("|") !== "acquire|use:1|release:1") {
    throw new Error("Wrong lifecycle order");
  }
}
```

Here a mutable array is used **inside the test case** to observe event order, not to suggest production code should log into global variables.

### 12.2. Testing the Exception Branch

```ts
async function testCleanupOnFailure(): Promise<void> {
  let closed = false;
  let failed = false;

  try {
    await withAsyncResource(
      async () => ({ id: 1 }),
      async () => {
        throw new Error("use failed");
      },
      async () => {
        closed = true;
      }
    );
  } catch (cause: unknown) {
    failed = cause instanceof Error &&
      cause.message === "use failed";
  }

  if (!failed || !closed) {
    throw new Error("Did not preserve error or skipped cleanup");
  }
}
```

Additional test cases should confirm that:

- `release` is called **once** after the resource was successfully acquired.
- `release` is **not called with a nonexistent resource** when `acquire` fails.
- The wrapper **awaits the cleanup Promise** before completing.
- When both `use` and `release` throw, the configured preservation or aggregation policy is enforced.
- Cancellation before starting and mid-task are handled; listeners/timers retain no references afterward.
- With child tasks, the owner does not leave scope while children still use a shared resource.

Good cancellation tests use **controllably timed tasks** rather than relying solely on arbitrary timers; this reduces flaky tests caused by scheduling differences.

## 13. Trade-offs and Selection Guidelines

| Scenario | Design approach | What must be checked |
|---|---|---|
| Reading a synchronous file | `try/finally` or `withResource` | Close even on parse errors or early returns |
| Using an async resource | `withAsyncResource`, `await use` and `await release` | No premature close; do not drop cleanup Promise |
| Cancellable operations | Pass `AbortSignal` to supporting APIs | Cancellation is cooperative; clean listeners/timers |
| Group of tasks sharing a resource | Child-task scope, cancellation signal, await completion | `Promise.all` does not cancel siblings automatically |
| Multiple simultaneous errors | Policy preserving original error and cleanup error | Do not accidentally overwrite the root cause |
| Expected data errors | `Result` combined with `bracket` | Error values still require cleanup |
| Writes needing atomicity | Real transaction/commit/rollback | Cancelling or closing a connection does not undo |

### 13.1. Common Mistakes

**Mistake 1 — Swallowing exceptions to keep the app "stable."** Catching every error and returning `[]` or `null` can disguise cancellation, network loss, or programming bugs as fake valid results.

**Mistake 2 — Closing a resource right after starting a Promise.** Without `await`ing usage, the resource may close before the task completes.

**Mistake 3 — Thinking `abort()` means work has completely stopped.** Cancellation signals require task support, and the owner still must await termination or enforce a separate limit policy.

**Mistake 4 — Using the same aborted signal to stop cleanup too.** If cleanup also aborts immediately, locks or connections may remain unreleased.

**Mistake 5 — Treating `finally` as rollback.** `finally` releases resources, but does not automatically undo changes in external systems.

**Mistake 6 — Letting a resource escape scope.** Returning a callback or iterator still referencing a closed resource leads to delayed, hard-to-trace failures.

**Mistake 7 — Failing to separate cleanup errors from primary errors.** Errors in `finally` can mask the initial exception; the policy must be chosen explicitly.

## 14. Self-Check Exercises

**Question 1.** Why can `connection.close()` placed after `connection.read()` without `finally` be skipped? What structural change is needed?

**Question 2.** Explain why in an `async function`, `return await use(resource)` is often needed when `finally` is responsible for closing a resource that `use` is using.

**Question 3.** When `use` throws error A and `release` throws error B, which error does the caller see with an ordinary `try/finally`? Describe a policy that preserves information from both.

**Question 4.** Does `AbortController.abort()` automatically stop every CPU loop or cancel arbitrary Promises? What must be added for tasks to cooperate?

**Question 5.** `Promise.all` rejects when one task fails. Are other tasks automatically cancelled? If they hold a shared connection, what should the group owner do before closing the connection?

**Question 6.** Why does `Promise.race([fetchData(), timeout()])` not guarantee the network request was cancelled when timeout wins?

**Question 7.** An `async generator` is yielding values to `for await...of`. When the consumer executes `break`, what cleanup can occur? When is a cancellation signal still needed for a pending operation?

**Question 8.** A function returns `Err("missing_data")` instead of throwing. If it owns a resource, must `release` still be called? Why?

**Question 9.** Explain why returning `() => resource.read()` out of `withResource` is dangerous.

<details>
<summary>Suggested Answers</summary>

1. `read()` may throw or the function may return early, skipping `close()` afterward. Place usage in `try` and release in `finally`, or use `bracket`.
2. `await` forces the function to wait for usage to complete before running `finally`. `return use(resource)` can cause premature cleanup while `use`'s Promise has not settled yet.
3. Error B from `finally` usually masks error A. Use an `AggregateError` containing both, or preserve error A as the primary cause and log B per an explicit operational policy.
4. No. Pass `signal` to supporting APIs, check `signal.aborted` or listen for `abort`, and yield control appropriately in long CPU tasks.
5. No. The group owner should request cancellation of remaining tasks if supported, **wait** for them to finish or enforce a separate bounding strategy, and only then release the shared resource.
6. `Promise.race` only picks whichever Promise settles first; it does not interrupt the losing Promise or underlying network task.
7. `for await...of` can call `return()` to trigger the async generator's `finally` and await `close()`. If a `nextRow()` call is waiting indefinitely, an appropriate source cancel/close API is needed to unblock that read.
8. Yes. `Err` is merely a **return value**, and resources must be released on every path exiting the ownership scope.
9. The callback retains a reference to the resource, yet `withResource` already closed the resource before returning the callback. Calling the callback later accesses a closed connection.

</details>

## Takeaways

- Resource lifecycles should be expressed as **acquire → use → release**, with explicit **ownership and scope**.
- **`try/finally`** and **`bracket`** ensure cleanup runs on success or failure; for asynchronous operations, **`await` both usage and release**.
- **Task cancellation is cooperative** and does not automatically halt arbitrary work. `AbortSignal` works only when APIs or tasks actively honor it.
- **Primary errors and cleanup errors** can happen together; define policies to preserve or aggregate details rather than masking the root cause.
- **`Promise.all` does not cancel remaining tasks**, and cancelling a request does not roll back side effects that already occurred.
- Keep business transformations **pure**, while organizing resources, exceptions, and cancellation at **side-effect boundaries** using testable contracts.
