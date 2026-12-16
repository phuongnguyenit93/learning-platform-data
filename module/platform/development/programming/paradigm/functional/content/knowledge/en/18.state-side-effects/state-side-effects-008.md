# Managing Resources Through Acquire, Use, and Release Phases

A program does more than transform values in memory. It also has to **open files**, **connect to databases**, **acquire locks**, **create sockets**, **register listeners**, or **start transactions**. Such resources cannot be managed like immutable integers or strings: they have lifecycles and typically hold something outside the program. If used and left unreleased, an application can exhaust connections, hold locks too long, run out of file descriptors, or keep receiving unwanted events.

In **Functional Programming**, the approach is not to deny side effects, but to **model and bound them**. We separate pure computations from environment interactions, express clearly who owns a resource, and place **acquire – use – release** operations inside a scope we can reason about.

This lesson belongs to the **State and Side Effects** chapter of the `FUNCTIONAL_PROGRAMMING` module. Ideas around pure functions, immutable data, higher-order functions, composition, data types, Functor/Monad, and lazy evaluation help us design resource-management APIs without losing the benefits of functional programming.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **lifecycle-managed resources** from ordinary data values, and identify resource states in a program.
2. Explain the **acquire – use – release** workflow and the **ownership** principle.
3. Use `try/finally` or the `bracket` pattern to release resources on success, early return, or failure.
4. Handle asynchronous resources with `await`, pinpoint errors at each phase, and avoid equating timeouts with I/O cancellation.
5. Manage multiple nested resources and decide how to preserve the original error when cleanup also fails.
6. Avoid bugs such as premature closing, use-after-close, sharing handles across improper scopes, and letting lazy streams escape ownership scope.
7. Write tests tracing open/close events and evaluate design trade-offs involving performance, safety, and composability.

## 2. How Does a Resource Differ from a Pure Value?

A pure function can be seen as mapping inputs to outputs:

\[
f:A\rightarrow B.
\]

When `f` merely adds numbers or transforms immutable strings, we can call it again with the same inputs without altering the external environment. By contrast, opening a file or connection does not merely "return a value": the operation **grants access** and can **occupy finite system capacity**.

| Item | Example | Requires intentional release? | Key concerns |
|---|---|---|---|
| Ordinary value | Numbers, immutable strings | Usually no | Correctness of computation |
| Runtime-managed memory | Plain JavaScript arrays/objects | Usually managed by garbage collector | Size and live references |
| File/handle | File descriptor | Yes | Closing on time, flushing, I/O errors |
| Connection or session | Database connection, socket | Yes | Pool limits, timeouts, connection state |
| Lock/transaction | Mutex, transaction | Yes | Unlock/commit/rollback and consistency |
| Subscription/listener | Event subscription | Yes | Unsubscribing, avoiding callbacks firing after no longer needed |

Not every resource has a method named `close()`. A transaction may require `commit()` or `rollback()`, a mutex `release()`, a listener `unsubscribe()`. What matters is **a termination action corresponding to the acquired ownership**.

### Acquisition Is a Meaningful Side Effect

~~~ts
// Pure computation: does not alter environment.
const addTax = (amount: number, rate: number): number =>
  amount * (1 + rate);

// Effectful I/O task: obtains result from the outside world.
declare function openDatabaseConnection(): Promise<Connection>;

type Connection = {
  query(sql: string): Promise<readonly string[]>;
  close(): Promise<void>;
};
~~~

`addTax` can be reused in immutable pipelines. `openDatabaseConnection` depends on permissions, system state, and available resources. The two computations must be **reasoned about under different contracts**.

## 3. Three Phases: Acquire – Use – Release

A basic resource scope consists of:

1. **Acquire:** Open or take ownership of the resource.
2. **Use:** Perform work while the resource remains valid.
3. **Release:** Close, return, or finalize ownership, whether the work succeeded or failed.

~~~mermaid
flowchart TD
  S["Start"] --> A["Acquire resource"]
  A --> Q{"Acquire succeeded?"}
  Q -- "No" --> X["Report acquire error; clean partially opened parts if any"]
  Q -- "Yes" --> U["Use within ownership scope"]
  U --> R["Release in finally/bracket"]
  R --> Z["Return result or propagate error"]
~~~

A simple resource can be modeled by states:

\[
\text{NotAcquired}\ \longrightarrow\ \text{Open}\ \longrightarrow\ \text{Closed}.
\]

Some resources have other states such as `Committed`, `RolledBack`, or `Cancelled`. For a transaction, you cannot replace every state transition with an arbitrary `close()` call; you must specify **what counts as successful completion** and **what counts as aborting**.

### Important Invariants

- **Use only while open:** Work must not read/write through a closed handle.
- **Never skip release:** Once ownership is received, a cleanup path must exist for completion, errors, or handled cancellation.
- **Never release under the wrong owner:** One scope must not close a resource that another scope still has the right to use, unless the contract permits it.
- **Never hide acquisition:** Callers must know which APIs return plain data and which create lifecycle-managed resources.
- **Never promise "exactly once" without enforcing it:** Aim for **one owner and one logical release path**; APIs may also need idempotent release or double-close guards.

## 4. Anti-Pattern: Closing Only on the Success Path

This is a familiar mistake in imperative code:

~~~ts
type SyncConnection = {
  query(sql: string): readonly string[];
  close(): void;
};

declare function openSyncConnection(): SyncConnection;

function loadNamesBad(): readonly string[] {
  const connection = openSyncConnection();
  const names = connection.query("SELECT name FROM users");
  connection.close();
  return names;
}
~~~

If `query` throws an exception, the program **skips `connection.close()`**. Connections can leak, exhausting the pool when errors happen repeatedly.

Some fix this by closing inside `catch`:

~~~ts
function loadNamesStillFragile(): readonly string[] {
  const connection = openSyncConnection();
  try {
    const names = connection.query("SELECT name FROM users");
    connection.close();
    return names;
  } catch (error) {
    connection.close();
    throw error;
  }
}
~~~

This pattern duplicates cleanup code and can cause **double-closing**: if `connection.close()` on the success path throws, `catch` calls `close()` again. It also scales poorly when multiple `return` branches or multiple resources are added.

## 5. Foundational Solution: `try/finally`

`finally` expresses "when exiting the usage scope, run cleanup," whether `use` returns a value or throws an exception:

~~~ts
function loadNames(): readonly string[] {
  const connection = openSyncConnection();
  try {
    return connection.query("SELECT name FROM users");
  } finally {
    connection.close();
  }
}
~~~

With this code:

- `openSyncConnection()` runs **before** `try`, so `finally` runs only when the resource was successfully acquired.
- If `query` returns, `finally` runs before the function finishes.
- If `query` throws, `finally` still runs and the error propagates onward if `close()` raises no other error.
- If `close()` also throws an exception, the cleanup error can **mask** the original error; a separate policy is needed to preserve both.

**Important:** `finally` is not guaranteed to run if the process is killed abruptly, power fails, or the runtime crashes. Those scenarios require OS, service, transactional, or business recovery mechanisms.

## 6. Encapsulating with a Higher-Order Function: `withResource`/`bracket`

Writing `try/finally` everywhere makes omissions likely. We can abstract it into a higher-order function:

~~~ts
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

const names = withResource(
  openSyncConnection,
  conn => conn.query("SELECT name FROM users"),
  conn => conn.close()
);
~~~

The three arguments have distinct roles:

| Parameter | Signature | Responsibility |
|---|---|---|
| `acquire` | `() -> R` | Establish ownership of resource `R` |
| `use` | `R -> A` | Perform work only while `R` is valid |
| `release` | `R -> void` | Release resource after use |

Model-wise:

\[
\operatorname{bracket}(\operatorname{acquire},
\operatorname{use},\operatorname{release}):A.
\]

This pattern is commonly called **bracket** or **acquire–use–release**. It clearly shows how functional programming uses **higher-order functions** to express a side-effect control rule once and apply it consistently.

### Where Does Purity Live?

`withResource` **is not a pure function** if `acquire`, `use`, or `release` performs I/O. It simply makes the resource lifecycle **explicit and structured**. Arithmetic, filtering, or result transformation **inside** `use` can still be extracted into pure functions that are easy to test independently.

Example:

~~~ts
function normalizeNames(names: readonly string[]): string[] {
  return names
    .map(name => name.trim())
    .filter(name => name.length > 0);
}

const normalized = withResource(
  openSyncConnection,
  conn => normalizeNames(conn.query("SELECT name FROM users")),
  conn => conn.close()
);
~~~

`normalizeNames` knows nothing about the connection. The I/O part has its own scope, while the data transformation can be reused elsewhere.

## 7. Asynchronous Resources: Both `use` and `release` Must Be Awaited

When opening, using, and closing a connection are all asynchronous, the bracket pattern needs `async/await`:

~~~ts
async function withResourceAsync<R, A>(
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

declare function openConnection(): Promise<Connection>;

const pendingNames = withResourceAsync(
  openConnection,
  connection => connection.query("SELECT name FROM users"),
  connection => connection.close()
);
~~~

An easy bug is **failing to await the usage task**:

~~~ts
// WRONG: missing await before use call.
async function withResourceBad<R, A>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<A>,
  release: (resource: R) => Promise<void>
): Promise<A> {
  const resource = await acquire();
  try {
    return use(resource);
  } finally {
    await release(resource);
  }
}
~~~

With `return use(resource)`, the return expression produces a Promise, and control can immediately enter `finally` and close the resource **before the asynchronous work completes**. In this pattern, `return await use(resource)` guarantees usage finishes or fails before cleanup begins.

Similarly, `release` returns a Promise and must be `await`ed if the API promises the resource is closed before the task completes. Calling `release(resource)` without awaiting can leave cleanup errors unobserved.

## 8. Acquisition Failure and Partial Acquisition

With:

~~~ts
const resource = await acquire();
try {
  await use(resource);
} finally {
  await release(resource);
}
~~~

if `acquire()` throws **before returning a valid `resource`**, `try/finally` has not started. That is right because the calling scope holds no object to release. However, if `acquire` **partially opened a resource and then failed**, the `acquire` implementation itself must clean up what it opened.

Example of a step depending on a prior acquisition step:

~~~ts
type Session = {
  close(): Promise<void>;
  readonly id: string;
};

type Channel = {
  close(): Promise<void>;
};

declare function openSession(): Promise<Session>;
declare function openChannel(session: Session): Promise<Channel>;

async function acquirePair(): Promise<{
  readonly session: Session;
  readonly channel: Channel;
}> {
  const session = await openSession();

  try {
    const channel = await openChannel(session);
    return { session, channel };
  } catch (error) {
    await session.close();
    throw error;
  }
}
~~~

If `openChannel` fails, `session.close()` gets a chance to run. However, if `session.close()` itself also fails, the cleanup error can mask the acquisition error. A policy preserving both errors is shown in section 10.

### Open/Close Order

If you opened a **session and then a channel depending on that session**, you normally need to close the **channel before the session**:

~~~text
Acquire: session -> channel -> use
Release: channel -> session
~~~

This works like a stack: exit scopes in the **reverse order** they were entered so a parent resource is not closed while a child resource still depends on it.

## 9. Two Nested Resources: Releasing Even When Opening the Second Fails

~~~ts
type Transaction = {
  run(): Promise<void>;
  rollback(): Promise<void>;
};

declare function startTransaction(
  connection: Connection
): Promise<Transaction>;

async function useTwoResources(): Promise<void> {
  const connection = await openConnection();
  try {
    const transaction = await startTransaction(connection);
    try {
      await transaction.run();
    } finally {
      await transaction.rollback();
    }
  } finally {
    await connection.close();
  }
}
~~~

The pattern above demonstrates **closing in reverse order** and guarantees closing `connection` if `startTransaction` fails. Note, however, that the example always calls `rollback` when leaving scope; it illustrates cleanup of a test transaction, **not** how to implement a real transaction needing `commit` on success.

With a real transaction, success and failure endings can be **two different actions**:

~~~ts
type DbTransaction = {
  work(): Promise<void>;
  commit(): Promise<void>;
  rollback(): Promise<void>;
};

declare function beginTransaction(): Promise<DbTransaction>;

async function runTransaction(): Promise<void> {
  const tx = await beginTransaction();
  let committed = false;

  try {
    await tx.work();
    await tx.commit();
    committed = true;
  } finally {
    if (!committed) {
      await tx.rollback();
    }
  }
}
~~~

This is only a **conceptual pattern**; if `commit` fails due to a dropped connection, the transaction state can be **indeterminate** (whether commit happened or not). Not every driver allows rollback after a commit error. Real APIs need contracts for transaction outcomes and handling uncertain results, rather than assuming rollback always reverses every operation.

### Managing Multiple Scopes with Bracket

~~~ts
async function withSessionAndChannel<A>(
  use: (session: Session, channel: Channel) => Promise<A>
): Promise<A> {
  return withResourceAsync(
    openSession,
    async session =>
      withResourceAsync(
        () => openChannel(session),
        channel => use(session, channel),
        channel => channel.close()
      ),
    session => session.close()
  );
}
~~~

The `channel` scope is nested inside the `session` scope. If opening the channel fails, the outer bracket still runs cleanup for the session. If `use` fails, the channel is released before the session. That is how we **compose lifecycles** using higher-order functions rather than juggling multiple state flags.

## 10. Cleanup Can Also Fail: Choosing How to Report Errors

Suppose `use` throws error A and `release` throws error B:

~~~ts
try {
  await doWork();
} finally {
  await closeResource();
}
~~~

In JavaScript, if both throw, the error from `finally` can replace the error propagating out of `try`. As a result, operators see B instead of A, even though A caused the work to fail.

We can explicitly preserve both in an orchestration wrapper:

~~~ts
async function withResourceReport<R, A>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<A>,
  release: (resource: R) => Promise<void>
): Promise<A> {
  const resource = await acquire();

  let value!: A;
  let useFailed = false;
  let useError: unknown;
  try {
    value = await use(resource);
  } catch (error: unknown) {
    useFailed = true;
    useError = error;
  }

  let releaseFailed = false;
  let releaseError: unknown;
  try {
    await release(resource);
  } catch (error: unknown) {
    releaseFailed = true;
    releaseError = error;
  }

  if (useFailed && releaseFailed) {
    throw new AggregateError(
      [useError, releaseError],
      "Both use and release failed"
    );
  }
  if (useFailed) throw useError;
  if (releaseFailed) throw releaseError;
  return value;
}
~~~

This is **one specific policy**, not a mandatory choice for every system. For some APIs, reporting cleanup failure as a task failure makes sense; for others, it is better to preserve the primary error and route cleanup errors to a separate observability channel. If release fails and a resource may remain alive, define a recovery or alerting policy because the system may leak resources.

**Note on `AggregateError`:** it may hold non-`Error` values (JavaScript allows throwing any type). When displaying or logging, protect sensitive payload data and avoid exposing internal details to end users.

## 11. Ownership: Who Opens, Who Closes?

A pragmatic rule: **each resource ownership should have one clear release owner**. A resource may be *borrowed* inside `use`, yet the borrower must not arbitrarily extend its lifetime or close it unless permitted by the contract.

Consider an example:

~~~ts
type FileHandle = {
  readLine(): string | null;
  close(): void;
};

declare function openFileHandle(): FileHandle;

function withFile<A>(use: (file: FileHandle) => A): A {
  const file = openFileHandle();
  try {
    return use(file);
  } finally {
    file.close();
  }
}

const firstLine = withFile(file => file.readLine());
~~~

In this case:

- `withFile` **owns** the handle and is responsible for closing it.
- The `use` callback **borrows** the handle for the duration of the call.
- `firstLine` is data read out, no longer needing the handle once the callback returns.

### Bug: Returning a Closed Handle Out of Scope

~~~ts
const escaped = withFile(file => file);
// withFile already called file.close().
// escaped.readLine() tries to use a closed resource.
~~~

A callback API like `withFile` allows TypeScript to return any type `A`, so **the type system does not stop** the callback from returning the handle itself. We must document the contract forbidding the resource from escaping scope, or use stronger ownership/typestate techniques where the language supports them.

A similar bug is returning a **lazy iterator** whose next-element read still relies on a handle closed at the end of the callback. Returning an object holding a nested reference to the handle can cause the same bug.

## 12. Sharing Resources Can Cause Premature Closing or Use-After-Close

~~~ts
declare const sharedConnection: Connection;

async function requestA() {
  return withResourceAsync(
    async () => sharedConnection,
    conn => conn.query("SELECT 'A'"),
    conn => conn.close()
  );
}

async function requestB() {
  return withResourceAsync(
    async () => sharedConnection,
    conn => conn.query("SELECT 'B'"),
    conn => conn.close()
  );
}
~~~

The snippet above **violates ownership** if both A and B borrow a single connection. Each bracket assumes **exclusive ownership** and the right to close, so A can close the connection while B is still using it.

Solutions depend on the resource type:

- **Grant a separate connection per scope** via a pool with acquire/release (returning to the pool rather than necessarily closing the physical socket).
- **Use a shared owner scope** enclosing all operations using the resource, closing only after all complete.
- **Manage reference counts or concurrency coordination** if the system truly needs to share a resource and the API supports it.

A mutable resource cannot be treated like immutable data that can be shared arbitrarily. You can share an **immutable request description**, while opening and closing handles require a different lifecycle strategy.

## 13. Separating Pure Decisions from I/O Using State Models

Resource management is a **side-effect** problem, yet many computations inside the `use` scope can remain pure:

~~~ts
type Row = {
  readonly name: string;
  readonly active: boolean;
};

function selectActiveNames(rows: readonly Row[]): string[] {
  return rows
    .filter(row => row.active)
    .map(row => row.name.trim())
    .filter(name => name.length > 0);
}

type RowConnection = {
  readRows(): Promise<readonly Row[]>;
  close(): Promise<void>;
};

declare function openRowConnection(): Promise<RowConnection>;

async function loadActiveNames(): Promise<string[]> {
  return withResourceAsync(
    openRowConnection,
    async connection => {
      const rows = await connection.readRows();
      return selectActiveNames(rows);
    },
    connection => connection.close()
  );
}
~~~

`selectActiveNames` operates strictly on immutable data with no dependency on handles. `loadActiveNames` manages the I/O boundary with a bracket. This is a **functional core, imperative shell architecture**: the core handles pure data processing; the outer shell coordinates resources, network, and external state.

### Explicitly Threaded State Does Not Automatically Release Resources

The `State<S,A>` model has the conceptual type:

\[
\operatorname{State}(S,A)=S\rightarrow(A,S).
\]

It makes state transformation **explicit** in the return value instead of mutating a shared variable. Yet a file handle still requires timely cleanup: writing a computation with `State` **does not automatically open/close** files or handle I/O errors. In Haskell, operations that truly interact with the environment live in appropriate effect structures; `bracket` is a dedicated mechanism ensuring resource lifetimes.

## 14. Cancellation and Timeouts: Not Merely Emitting a Signal

When an asynchronous computation runs long, a user may cancel a request. We typically want to:

1. **Notify pending work** that it no longer needs to continue.
2. **Make the underlying I/O operation actually exit** if the driver supports it.
3. **Run release** when control leaves the usage region.
4. **Report a cancellation outcome** rather than pretending a valid result exists.

JavaScript typically uses `AbortController` and `AbortSignal`:

~~~ts
type AbortableConnection = {
  read(signal: AbortSignal): Promise<readonly string[]>;
  close(): Promise<void>;
};

declare function openAbortableConnection(
  signal: AbortSignal
): Promise<AbortableConnection>;

async function readWithAbort(
  signal: AbortSignal
): Promise<readonly string[]> {
  if (signal.aborted) {
    throw signal.reason ?? new Error("Cancelled");
  }

  return withResourceAsync(
    () => openAbortableConnection(signal),
    connection => connection.read(signal),
    connection => connection.close()
  );
}
~~~

`readWithAbort` relies on the **actual contract** of `openAbortableConnection` and `read(signal)`. If `read` ignores `signal` and waits indefinitely, calling `controller.abort()` **does not guarantee** `read` exits, so the bracket's `finally` cannot start yet.

### Returning Early on Timeout Does Not Guarantee Release

~~~ts
// Only illustrates a common misunderstanding:
// Promise.race([longRunningRead(), timeoutPromise()])
// can return due to timeout while longRunningRead() keeps running.
~~~

To avoid leaks, timeouts must connect to an **actual I/O interruption mechanism** or a safe orchestration channel capable of closing the resource, while awaiting/observing cleanup. If a task cannot be cancelled, explicitly bound wait times, maximum held resources, and tracking of unfinished tasks.

**Cancellation does not mean rollback:** A call that already sent a command to a service or wrote data before receiving cancellation can still have produced side effects. For payments, transactions, or sending emails, separate idempotency/transaction or reconciliation rules are required.

## 15. Lazy Evaluation and Resource Lifecycles

Laziness shifts **when resources are used**. In JavaScript, a generator's body normally runs only when the caller begins pulling elements:

~~~ts
function* readLines(
  open: () => FileHandle
): Generator<string> {
  const file = open();
  try {
    while (true) {
      const line = file.readLine();
      if (line === null) return;
      yield line;
    }
  } finally {
    file.close();
  }
}
~~~

When `readLines(openFileHandle)` is called, the generator body has not run yet; on the first `next()`, it opens the handle. If exhausted, `finally` runs. If `for...of` stops early via `break`, the iterator closing protocol calls `return()` when possible, allowing the generator to run `finally`.

~~~ts
for (const line of readLines(openFileHandle)) {
  if (line === "STOP") break;
}
~~~

However, if a consumer calls `next()` once and abandons the iterator without finishing or calling `return()`, the generator can keep the handle open. That is why stream/iterator APIs need a **consumer closing contract**; one must never assume garbage collection will release resources promptly.

Conversely, if a **handle is opened outside the generator** and an unconsumed generator is returned, the resource may already be open while the generator's `finally` block has never executed. Sound designs place **acquire and release inside the same lazy execution scope**, or require callers to finish consuming data inside a callback/bracket before closing the resource.

### Lazy Transformations Must Still Propagate Close Signals

Operators like `map`, `filter`, and `take` build composable pipelines, yet any custom intermediate operator must respect the `return()`/`cancel()` protocol of its source iterator or stream. If `take(10)` finishes without closing a source holding a connection, limiting the number of results does not limit how long the resource stays held.

Especially with **async generators**, `return()` may have to wait for an in-flight `next()` to complete; fast cancellation requires a way to interrupt the pending read. Laziness improves memory usage and avoids unnecessary work, yet adds lifecycle-management responsibility.

## 16. The `bracket` Pattern in Haskell and Its Relationship to Monads

Haskell represents I/O operations with `IO A`. A conceptual signature for `bracket` is:

~~~haskell
bracket :: IO a -> (a -> IO b) -> (a -> IO c) -> IO c
~~~

To avoid confusing argument order, the standard signature of `Control.Exception.bracket` is **acquire, release, use**:

~~~haskell
import Control.Exception (bracket)
import System.IO (IOMode(ReadMode), openFile, hGetLine, hClose)

readFirstLine :: FilePath -> IO String
readFirstLine path =
  bracket
    (openFile path ReadMode)  -- acquire
    hClose                   -- release
    hGetLine                 -- use
~~~

In `bracket acquire release use`, if `acquire` succeeds, `release` executes when `use` finishes or throws an exception. The Haskell library also handles **asynchronous exceptions** around acquire/release per its rules. Do not assume JavaScript's `try/finally` shares all the masking/cancellation semantics of Haskell's `bracket`.

### Monads Do Not Replace Cleanup on Their Own

`IO` provides a way to **compose effectful operations**:

~~~haskell
readAndPrint :: FilePath -> IO ()
readAndPrint path = do
  first <- readFirstLine path
  putStrLn first
~~~

Yet merely chaining operations with bind (`>>=`) without wrapping acquire/release in an appropriate scope can still forget to close a resource if a middle step fails. **Monads model computation composition**, whereas **bracket models lifecycle guarantees** over those computations.

With lazy values, ensure results have been **read/detached from the handle** before the bracket closes. If `use` returns a lazy structure that still reads from the handle after exiting, consumers will hit an error reading a closed resource.

## 17. Scoped Resource Management and Automatic Mechanisms

Several languages/runtimes provide syntax for **lexically scoped** resource management:

- C++ uses RAII: destructors tied to the lifetime of owning objects.
- Java has `try-with-resources` for resources implementing `AutoCloseable`.
- C# has `using` and `await using` for disposable interfaces.
- Modern JavaScript has proposals/syntax for explicit resource management via `using` or `await using` with `Symbol.dispose`/`Symbol.asyncDispose`; availability depends on runtime version, compiler tools, and libraries.

Though syntax varies, the shared idea is **the scope owner is responsible for release**. Do not confuse automatic-closing syntax with a guarantee that cleanup cannot fail; closing can still error, and cancellation, crashes, or dependency ordering still require handling.

### Garbage Collection Is Not Enough

GC manages memory; it does not promise to close connections or locks at a specific business moment. Mechanisms relying on finalizers or unreachable objects **do not replace** intentional closing. Especially for connection pools, transactions, file descriptors, and listeners, cleanup should happen when **the unit of work ends**, not whenever the memory collector happens to run.

## 18. Complete Example: Exporting a Report with Scoped Resources

Suppose we need to read data from a source and write a report. We can clearly separate three layers:

1. **Pure core:** format each record.
2. **Resource adapters:** read/write, open/close.
3. **Orchestrator:** use brackets to own both input and output.

~~~ts
type RecordItem = {
  readonly id: string;
  readonly amountInCents: bigint;
};

function formatReportLine(item: RecordItem): string {
  return item.id + "," + item.amountInCents.toString();
}

type InputResource = {
  next(): Promise<RecordItem | null>;
  close(): Promise<void>;
};

type OutputResource = {
  write(line: string): Promise<void>;
  close(): Promise<void>;
};

declare function openInput(): Promise<InputResource>;
declare function openOutput(): Promise<OutputResource>;

async function exportReport(): Promise<number> {
  return withResourceAsync(
    openInput,
    input => withResourceAsync(
      openOutput,
      async output => {
        let count = 0;
        while (true) {
          const row = await input.next();
          if (row === null) return count;
          await output.write(formatReportLine(row));
          count++;
        }
      },
      output => output.close()
    ),
    input => input.close()
  );
}
~~~

Tracing the execution paths:

- Open `input` first; if it fails, do not attempt to close a handle that was never received.
- Open `output` inside `input`'s scope; if opening `output` fails, `input` is still asked to close.
- When reading/writing fails, `output` is closed before `input`.
- On completion, both are closed before `exportReport` returns the count of written records.
- `formatReportLine` is a pure function, tested with ordinary data.

**Limitation:** Partially written output does not mean the report is complete when an error occurs. If **atomic export** is required, write to a temporary file and rename, or use an appropriate commit/transaction mechanism for the storage medium. `bracket` guarantees attempting release; **it does not automatically make prior side effects atomic**.

## 19. Testing Resource Lifecycles with an Event Log

We can build a fake resource to track acquire, use, and release calls:

~~~ts
type TestResource = {
  use(): string;
  close(): void;
};

function fakeResource(events: string[]): TestResource {
  events.push("acquire");
  let closed = false;

  return {
    use() {
      if (closed) throw new Error("Already closed");
      events.push("use");
      return "ok";
    },
    close() {
      if (closed) throw new Error("Double close");
      closed = true;
      events.push("release");
    }
  };
}

const events: string[] = [];
const value = withResource(
  () => fakeResource(events),
  resource => resource.use(),
  resource => resource.close()
);

console.assert(value === "ok");
console.assert(
  events.join(",") === "acquire,use,release"
);
~~~

Testing the failure branch:

~~~ts
const failures: string[] = [];
try {
  withResource(
    () => fakeResource(failures),
    _resource => {
      failures.push("use-failed");
      throw new Error("Processing error");
    },
    resource => resource.close()
  );
} catch (error) {
  console.assert(error instanceof Error);
}

console.assert(
  failures.join(",") === "acquire,use-failed,release"
);
~~~

This tests the **behavior** of scope-management code, not just return values. When callbacks log, call the network, or mutate external variables, observing events is necessary to confirm resources are not misused across their lifecycle.

### Recommended Test Matrix

| Scenario | What to verify |
|---|---|
| Acquire fails immediately | Use/release are not called with an uncreated resource |
| Acquire opens partially then fails | Opened portion is cleaned up within acquire's own scope |
| Use succeeds | Release runs before returning result |
| Use throws | Release still runs |
| Release throws | Cleanup error is reported per policy |
| Both use and release fail | Critical error info is not lost |
| Two dependent resources | Closed in reverse order |
| Opening second resource fails | First resource is still closed |
| Callback returns handle/lazy iterator | Escaping ownership scope is detected |
| Two tasks share one handle | No wrong-owner close or use-after-close |
| Cancelled during pending I/O | Operation actually exits when supported and release finishes |

## 20. Trade-offs in Software Design

### Safety vs. Convenience

Callback/bracket APIs provide clear lifecycle boundaries, yet make it harder for callers to return a lazy stream outside. Stream APIs allow incremental processing, yet **shift closing responsibility** onto consumers. Choose the model based on business needs and ability to enforce ownership.

### Performance vs. Acquisition Cost

Opening/closing a connection per record can be very expensive. Connection pools can reuse physical connections; scope release then typically means **returning the connection to the pool**, not necessarily closing the socket. A system can optimize by sharing a managed **pool**, while each unit of work borrows a **lease** with its own lifecycle.

### Errors vs. Consistency

Closing a handle successfully does not reverse side effects that already happened. Sending emails, writing files, writing to databases, and emitting events may already have changed external state. When business rules require rollback or "exactly-once" semantics, add transactions, idempotency keys, outbox, or appropriate reconciliation mechanisms.

### Immutable Data Structures

Immutable data lets multiple readers read safely, yet **external resources remain stateful**. Describe read/write requests using immutable data and pass them into a side-effecting orchestration layer, rather than treating connections or locks as arbitrarily copyable values.

## 21. Practice Exercises

**Exercise 1 — Finding a leak bug.** A function opens a connection, calls `query`, then closes. If `query` throws, what happens? Fix it using `try/finally`.

**Exercise 2 — Cleanup order.** A function opens file A and then opens decoder object B depending on A. On completion, should B or A close first? If opening B fails, what must happen?

**Exercise 3 — Asynchronous resources.** Why does `withResourceAsync` need both `return await use(resource)` and `await release(resource)`? What can go wrong if either `await` is omitted?

**Exercise 4 — Premature close.** `withFile` returns the callback's result and closes the handle. The callback returns the handle itself or a generator that reads the handle later. Which principle is violated?

**Exercise 5 — Ownership.** Two tasks use a single `sharedConnection`, each closing it in its own `finally`. State the risk and two safer designs.

**Exercise 6 — Double failure.** `use` fails with A and `release` fails with B. Which error-reporting policy preserves information? State the benefits and limitations of `AggregateError`.

**Exercise 7 — Cancellation.** A `read()` does not support `AbortSignal` and can wait forever. The caller calls `abort()`. Can we conclude `finally` will run immediately? What contract change is needed?

**Exercise 8 — Purity.** In `exportReport`, which part can be tested as a pure function and which part requires testing with fake resources? Why?

**Exercise 9 — Transactions.** A `commit()` API throws due to a dropped connection. Why can we not claim `rollback` is guaranteed to reverse effects that happened?

**Exercise 10 — Lazy resources.** A generator opens a file when the first `next()` is called. A user pulls one item and never reads further or calls `return()`. Why can the resource remain open?

### Answer Hints

1. The `close` call after `query` is skipped when `query` throws. Put `query` inside `try` and `close` inside `finally`.
2. Close B before A because B depends on A. If opening B fails, still close A in the outer scope.
3. Wait for `use` to finish before closing the resource; wait for `release` to finish before reporting completion. Missing either can leave operations running on a closed resource or drop cleanup errors.
4. Violates **resource ownership scope**: the handle was released before the consumer finished operations needing it.
5. One task can close the connection while the other is still reading/writing. Grant separate leases via a pool, or wrap both tasks inside a single shared-owner scope closing after both finish.
6. Preserve both A and B in `AggregateError` for diagnostics, or propagate the primary error and log cleanup errors to an appropriate observability channel. Protect sensitive details and define public error formats.
7. No. `abort()` only emits a signal; if `read()` does not exit, cleanup has not begun. Support I/O interruption, driver cancellation, or a compatible close mechanism and await close completion.
8. `formatReportLine` transforms data purely; `exportReport` opens/closes source and output, requiring stubs/fakes to observe open, write, close counts and error paths.
9. Connection loss can leave commit status indeterminate; subsequent rollback may fail or have no effect. A transaction contract and storage status/reconciliation mechanism are required.
10. The generator is suspended after `yield`, before reaching `finally`. Holding partial results does not tell the runtime to close; consumers must exhaust it or call the appropriate closing method.

## 22. Pre-Production Checklist

1. **Who owns it?** Where is the resource created, who may use it, and who is responsible for closing it?
2. **When is it acquired?** Is it opened earlier than actually needed? If it partially opens and fails, who cleans up?
3. **Success path:** Is release called and awaited to completion before returning the result?
4. **Error path:** Does `use` failure still run cleanup? Does cleanup failure mask the processing error?
5. **Multiple resources:** Does open/close order reflect dependency relationships?
6. **Async:** Are both `use` and `release` Promises properly `await`ed?
7. **Cancellation:** Does the cancellation signal actually interrupt real pending I/O?
8. **Data lifetime:** Does any iterator, closure, or handle escape the closed scope while still needing the resource?
9. **Sharing:** Is the resource borrowed/leased under an explicit contract rather than multiple scopes claiming ownership?
10. **Consistency:** Is release distinct from commit/rollback, and are idempotency or transactions needed?
11. **Testing:** Have acquire failure, use failure, release failure, early exit, and cancellation been simulated?
12. **Core–shell separation:** Have pure computations independent of I/O been extracted?

Resource management is not just "remembering to call `close()`." It means placing **acquisition, usage, and release** under a **scoped ownership contract**, so every exit path from the work has an explicit cleanup mechanism. `try/finally` and the `bracket` pattern express that contract; pure functions keep the remaining data processing easy to test and compose. When async I/O, cancellation, multiple resources, or transactions are involved, the design must state clearly **when the resource truly terminates**, **which errors are reported**, and **which side effects cannot be automatically undone**.
