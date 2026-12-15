# Java 7 — AutoCloseable: Managing Created, Borrowed, or Shared Resources

## Objectives and context

An object implementing `AutoCloseable` provides a `close()` method to end resource usage. Since Java 7, the **try-with-resources** statement (`try (...) { ... }`) ensures resources managed within the `try` scope are closed upon leaving that scope, even when work throws an exception. This remains an important mechanism in Java 17+ and modern JDKs.

However, there is a question **more important than syntax**: **Who owns the right and responsibility to close this object?** The same `AutoCloseable` object can be:

1. **Created and owned here (owned):** the function/block opens it and is responsible for closing it upon completion.
2. **Borrowed from the caller (borrowed):** the function only uses it temporarily; the external owner decides when to close.
3. **Shared among multiple consumers (shared):** multiple components use the same resource; an owner at an appropriate lifecycle level manages opening/closing so consumers are not cut off.
4. **Ownership transferred:** a factory creates the resource but hands off closing responsibility to the caller when returning.

**Core property:** `AutoCloseable` indicates an object *can be closed*, but **does not itself determine who must close it**. Java has no type-level linear ownership checker to block all cases of premature closing; API designers must establish clear conventions, test, and manage lifecycles.

This lesson helps you identify ownership boundaries, choose where to place `try-with-resources`, handle errors when `close()` fails, avoid double-close or premature-close, recognize the impact of wrapper streams, and design method/factory-level contracts. The standalone examples below use **JDK 17+** (`javac --release 17`), covering only mechanisms currently supported.

## 1. AutoCloseable and the scope of try-with-resources

The `java.lang.AutoCloseable` interface declares a `close()` method; the implementing class decides how to release resources. Common syntax:

```java
try (SomeResource resource = openResource()) {
    use(resource);
}
```

This snippet is **illustrative**; `SomeResource` and the `openResource`/`use` methods must be defined. Semantically:

- The resource is initialized before running the `try` body.
- If initialization succeeds, Java calls `close()` when exiting scope, whether the `try` body finishes normally, executes `return`, or throws an exception.
- If multiple resources are declared, Java closes them in **reverse order** of successful declaration/initialization.
- `close()` can throw an exception. If both the `try` body and `close()` fail, the body error is usually **primary**, and the close error is stored in `getSuppressed()` on the primary.
- If processing succeeds but `close()` fails, the close error may become the primary exception received by the caller instead of normal completion.

In modern Java, you can also pass a previously declared resource variable into the header if it is `final` or **effectively final**:

```java
SomeResource resource = openResource();
try (resource) {
    use(resource);
}
```

This is **illustrative code**. The variable-reuse syntax in the header `try (resource)` has been supported since **Java 9**, not in the original Java 7 syntax. It still **closes the object** when exiting the `try` block. Whether the variable is declared beforehand or directly inside the parentheses does not change ownership rules: **putting a resource in the header means taking responsibility for closing it at that boundary**, even if the object was opened elsewhere.

### 1.1. AutoCloseable, Closeable, and close exceptions

- `AutoCloseable.close()` on the root interface can declare `throws Exception`.
- `java.io.Closeable` extends `AutoCloseable`, with `close()` declaring `throws IOException`; `Closeable`'s contract also specifies rules for repeated closing.
- Concrete classes often narrow exceptions in the overridden method or throw no checked exceptions.
- **The static type of the resource variable matters for checked-exception analysis.** If declared as `AutoCloseable`, the compiler may require handling `Exception` per the interface signature, whereas declaring a concrete class type whose `close()` has no `throws` may not require it.
- Do not infer that every `close()` is harmless if called twice: the general `AutoCloseable` contract **does not require idempotence**. That differs from specific classes/interfaces with stronger contracts.

```java
// Two guiding examples; require corresponding classes and methods.
try (MyConnection connection = openConnection()) {
    connection.send();
}

// If only static type AutoCloseable is known, close() may declare Exception.
try (AutoCloseable resource = acquireGeneric()) {
    doWork();
}
```

The snippet above is not a standalone runnable class. In real code, consider the type of `close()`, exceptions that may arise from creating/using/closing the resource, and caller handling conventions.

## 2. Ownership decision table

| Case | Who creates the object? | Who may close? | When to close? | How to express |
| --- | --- | --- | --- | --- |
| **Owned within a method** | Current method | Current method | After work completes or fails | `try (R r = create()) { ... }` |
| **Borrowed** | Caller or higher scope | External owner | According to owner's lifecycle | Callee uses resource, **does not** add it to try-with-resources |
| **Shared** | Application manager/pool/container | A designated lifecycle-management component | After all consumers stop using it | Consumers only borrow; owner closes at shutdown/scope end |
| **Transferred** | Factory | Caller after factory returns successfully | When caller no longer needs it | Factory returns `R`, caller `try (R r = factory())` |
| **Wrapper owning underlying** | May differ from where underlying was created | Per wrapper and source contract | When wrapper closes | Verify whether `wrapper.close()` closes underlying |
| **Framework-managed resource** | Framework/container | Framework/container, per contract | Per defined request/session/app scope | Do not close arbitrarily when framework has not granted authority |
| **Pooled resource** | Pool | Often borrower calls close to return lease **if contract specifies** | End of lease | Read contract because "close" may mean returning to pool, not destroying physical connection |

The last point is crucial: do not infer from the name `close` that it always destroys the physical resource. For example, a connection pool's proxy/lease can make `close()` an action that **returns the connection to the pool**. This depends on the library; read the specific documentation.

**A useful principle:** Only **one authority is responsible for deciding when the lifecycle ends**, even if there may be multiple users. When transferring authority, clearly identify the transfer point and who closes if an exception occurs mid-way.

## 3. Part A — Resource created and owned by a method

If a method opens a session used only within that method itself, try-with-resources placed near the open site is the clearest way to guarantee closing on both success and failure paths.

### Complete program: `OwnedResourceDemo.java`

```java
import java.io.IOException;

public final class OwnedResourceDemo {
    private static final class Session implements AutoCloseable {
        private final String name;
        private boolean closed;

        Session(String name) {
            this.name = name;
            System.out.println(name + ":open");
        }

        void use() {
            if (closed) {
                throw new IllegalStateException("session closed");
            }
            System.out.println(name + ":use");
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println(name + ":close");
            }
        }
    }

    private static void run(String name, boolean fail) throws IOException {
        try (Session session = new Session(name)) {
            session.use();
            if (fail) {
                throw new IOException("work failed");
            }
            System.out.println(name + ":done");
        }
    }

    public static void main(String[] args) {
        for (boolean fail : new boolean[]{false, true}) {
            String name = fail ? "failure" : "success";
            try {
                run(name, fail);
            } catch (IOException e) {
                System.out.println("caller:" + e.getMessage());
            }
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 OwnedResourceDemo.java
java OwnedResourceDemo
```

Verified output:

```text
success:open
success:use
success:done
success:close
failure:open
failure:use
failure:close
caller:work failed
```

### Analysis of ownership and failure paths

- `run` is the **owner**: it directly creates `new Session(name)` and keeps the session within the `try` block scope.
- Success path: session opens, is used, prints `done`, then `close` runs before the caller continues.
- Failure path: after `use`, the `try` body throws `IOException`; Java still calls `close`, then the exception propagates to the caller.
- The caller is not handed the session to use after `run` finishes, so the lifecycle is neatly contained within the method.
- `Session.close()` in the example has a `closed` guard to avoid printing a second time; this is **behavior we designed ourselves**, not a property `AutoCloseable` forces every implementation to have.
- The resource here holds no real connection. `IOException` is intentionally thrown to test the error branch, not because `Session` is necessarily an I/O resource.

### Practical rule

When you create a resource here and do not return/hand it off to anyone else, **prefer a small, clear scope**:

```java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    String firstLine = reader.readLine();
    // Process data while reader is still open.
}
```

This is an **illustrative snippet** requiring imports for `BufferedReader`, `Files`, a `Path path` variable, and handling `IOException`. After exiting `try`, `reader` is closed. Do not keep a reference to `reader` in a callback or return the reader for the caller to use if it was closed right inside the method.

## 4. Part B — Borrowed resource: the callee does not own closing rights

Suppose the caller owns a handle and passes it to two processing functions. Each function only borrows it to do work. If one function puts the handle into try-with-resources, it has **closed the caller's resource**; the next usage may fail.

This is an ownership bug that is **syntactically valid Java**: the compiler does not know whether `wrongBorrow` is permitted to close. That is why lifecycle tests are essential.

### Complete program: `BorrowedResourceDemo.java`

```java
public final class BorrowedResourceDemo {
    private static final class Handle implements AutoCloseable {
        private boolean closed;
        private int closeCount;

        void use(String who) {
            if (closed) {
                throw new IllegalStateException("handle already closed");
            }
            System.out.println(who + ":use");
        }

        int closeCount() {
            return closeCount;
        }

        @Override
        public void close() {
            closeCount++;
            closed = true;
            System.out.println("handle:close");
        }
    }

    private static void borrow(Handle handle, String who) {
        handle.use(who);
    }

    private static void wrongBorrow(Handle handle) {
        try (Handle mistakenlyOwned = handle) {
            mistakenlyOwned.use("wrong");
        }
    }

    public static void main(String[] args) {
        Handle good = new Handle();
        try (Handle owner = good) {
            borrow(good, "first");
            borrow(good, "second");
            System.out.println("insideCloseCount=" + good.closeCount());
        }
        System.out.println("afterCloseCount=" + good.closeCount());

        Handle bad = new Handle();
        wrongBorrow(bad);
        try {
            borrow(bad, "afterWrongBorrow");
        } catch (IllegalStateException e) {
            System.out.println("caught=" + e.getMessage());
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BorrowedResourceDemo.java
java BorrowedResourceDemo
```

Output:

```text
first:use
second:use
insideCloseCount=0
handle:close
afterCloseCount=1
wrong:use
handle:close
caught=handle already closed
```

### Reading the output correctly

**Correct branch:**

1. `main` is the owner, creating `Handle good`.
2. `borrow` only calls `use`, **never** closing the handle.
3. Both borrows succeed; before ending the owner's scope, `insideCloseCount=0`.
4. The owner exits `try`, and Java closes the handle at the intended boundary; `afterCloseCount=1`.

**Intentionally wrong branch:**

1. `wrongBorrow` was only passed `bad` created by the caller, yet declares `try (Handle mistakenlyOwned = handle)`.
2. This syntax creates a **new local variable pointing to the same object**; it does not clone the handle. Upon exiting scope, `close()` is called on **the caller's own handle**.
3. The caller attempts to borrow again and gets `IllegalStateException("handle already closed")`.
4. This is an **ownership contract error**, not a compile-time error, and `wrongBorrow` must not be copied into production code.

### 4.1. Borrowed API contracts should be explicit

```java
/**
 * Reads data using a caller-owned handle.
 * This method never closes the handle.
 */
static Result readFrom(BorrowedHandle handle) {
    // Use handle during the call; do not retain long-term or close.
}
```

This is an **illustrative signature**; `Result`/`BorrowedHandle` are undefined. For a method borrowing a resource, documentation should clarify:

- The caller retains closing rights.
- May a reference be retained after the method returns? By default **no**, if borrowed only for synchronous use within a single call.
- May the callee call state-mutating/seek/flush methods? Usage rights differ from closing rights.
- Is the resource shared with other threads? `AutoCloseable` does not provide thread-safety guarantees on its own.
- If the callee throws an exception, the owner still closes at the appropriate scope; the callee does not seize closing rights just because "an error occurred".

A function called multiple times with the same resource should be tested to ensure it **does not close after the first call** and that the owner closes exactly once at the appropriate boundary.

## 5. Part C — Resource shared among consumers

Shared resources typically outlive a single call. For example, multiple service components need to use one engine/cache/connection manager within the same application scope. If every consumer had `try (engine)`, the first consumer to finish could close the resource while other consumers still need it.

**The clear solution:** the application has one **lifecycle owner**; clients only receive temporary usage references. The owner closes when the application or scope ends, after ensuring no consumers are still using it.

### Complete program: `SharedLifecycleDemo.java`

```java
public final class SharedLifecycleDemo {
    private static final class SharedEngine implements AutoCloseable {
        private boolean closed;
        private int operations;

        int run(String client) {
            if (closed) {
                throw new IllegalStateException("engine closed");
            }
            operations++;
            System.out.println(client + ":operation=" + operations);
            return operations;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("engine:close");
            }
        }

        boolean isClosed() {
            return closed;
        }
    }

    private static void customerOne(SharedEngine engine) {
        engine.run("clientOne");
    }

    private static void customerTwo(SharedEngine engine) {
        engine.run("clientTwo");
    }

    public static void main(String[] args) {
        SharedEngine engine = new SharedEngine();
        try (SharedEngine owner = engine) {
            customerOne(engine);
            customerTwo(engine);
            System.out.println("duringScopeClosed=" + engine.isClosed());
        }
        System.out.println("afterScopeClosed=" + engine.isClosed());
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SharedLifecycleDemo.java
java SharedLifecycleDemo
```

Output:

```text
clientOne:operation=1
clientTwo:operation=2
duringScopeClosed=false
engine:close
afterScopeClosed=true
```

### Analysis

- `main` acts as the scope owner; it decides the lifetime of `SharedEngine`.
- `customerOne` and `customerTwo` are consumers: they borrow the same engine and do not call `close`.
- After two tasks, the engine remains open (`duringScopeClosed=false`). When the owner's scope ends, `close` is called.
- The object in the demo is **not thread-safe**: `closed` and `operations` are unsynchronized fields. The demo runs sequentially to illustrate ownership, not safe concurrent access.
- In applications with async tasks/threads, the lifecycle owner must **coordinate stopping new task intake, waiting for in-flight operations to finish, and then closing the resource**. A plain `try` alone does not implement that entire coordination policy.

### 5.1. Shared ownership does not mean "anyone can close"

There are three common patterns (which must rely on the actual API contract):

| Model | What does the consumer do? | Who closes the underlying resource? |
| --- | --- | --- |
| One owner, multiple borrowers | Use, do not close | Lifecycle owner |
| Pool + lease | Acquire lease; return lease via `close()` if contract specifies | Pool closes physical resource when pool lifecycle ends |
| Reference-counted/shared handle | Issue handles with independent release rights, count active users | Manager closes underlying when ownership condition is met, usually requiring synchronization |

Do not implement reference counting with a plain `int` variable in multithreaded code and consider it safe. You must guard races between acquire/release/close, cases where users forget to release, and post-shutdown behavior; lifecycle-managing libraries/frameworks usually have clearer contracts.

### 5.2. Conventions for framework-managed resources

If a framework creates a `DataSource`, client, connection manager, server, or service container, the resource may be framework-owned. Business methods should not close application-level objects if the framework still uses them. Conversely, a **connection lease** acquired from a pool must usually be returned per the pool's rules; it is not identical to the lifetime of the `DataSource`.

**Do not infer ownership from the interface type alone.** The same `AutoCloseable` returned by different factories can carry different contracts. Read the API docs, dependency injection scope, or provider contract.

## 6. Part D — Factory creates and transfers closing rights to the caller

Sometimes the **factory** creates the resource, but the resource needs to stay alive **after the factory returns** for the caller to use. If the factory wraps the resource in try-with-resources and then executes `return`, `close()` runs before the caller receives the resource — risking returning an **already closed** object.

To transfer ownership, the factory should return an open resource and clearly document that **the caller must close it**.

### Complete program: `TransferOwnershipDemo.java`

```java
public final class TransferOwnershipDemo {
    private static final class ExportSession implements AutoCloseable {
        private boolean closed;

        void export() {
            if (closed) {
                throw new IllegalStateException("closed");
            }
            System.out.println("export:write");
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("export:close");
            }
        }
    }

    private static ExportSession createForCaller() {
        System.out.println("factory:create");
        return new ExportSession();
    }

    public static void main(String[] args) {
        try (ExportSession session = createForCaller()) {
            session.export();
            System.out.println("caller:complete");
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TransferOwnershipDemo.java
java TransferOwnershipDemo
```

Output:

```text
factory:create
export:write
caller:complete
export:close
```

### Ownership boundaries in the example

1. The factory calls the constructor and returns `ExportSession` **still open**.
2. Upon receiving the object, the caller takes responsibility for closing it when no longer needed.
3. The caller places it in `try-with-resources`, executes `export`, and exits scope.
4. `close` only occurs on the caller side. The factory does not wrap the resource in try-with-resources and return from within that scope.

**Contract to document:** "Caller owns the returned session and must close it." If the factory initializes multiple components and fails before returning the complete resource, **the factory remains responsible for cleaning up already allocated parts**; there is no caller to receive ownership when a method throws before returning.

### Anti-pattern: returning a resource from a scope that will close it

```java
static Session badFactory() {
    try (Session session = new Session()) {
        return session; // session will be closed before caller receives it!
    }
}
```

This is an **erroneous illustrative snippet**, requiring a corresponding `Session` class. It can **compile and run**, so the bug does not necessarily show up at compile time. With resources that check state, the caller's first use will fail; with other implementations, the damage may be harder to notice immediately.

## 7. Wrappers may also close the underlying resource

An easily overlooked ownership boundary: **closing a wrapper may close the resource that the wrapper wraps**. For example, `BufferedReader` owns an underlying `Reader`, and `InputStreamReader` wraps an `InputStream`. When `BufferedReader` is closed, closing propagates down through the wrapper layers.

For a stream **borrowed from the caller**, a callee creating a wrapper and putting that wrapper into try-with-resources can still **close the caller's underlying stream**. You closed "the object you just created", yet inadvertently closed the borrowed source too. You must consider the **ownership chain** through wrappers.

### Complete program: `WrapperOwnershipDemo.java`

```java
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public final class WrapperOwnershipDemo {
    private static final class TrackingInput extends ByteArrayInputStream {
        private boolean closed;

        TrackingInput(String data) {
            super(data.getBytes(StandardCharsets.UTF_8));
        }

        @Override
        public void close() throws IOException {
            closed = true;
            super.close();
            System.out.println("input:close");
        }

        boolean wasClosed() {
            return closed;
        }
    }

    public static void main(String[] args) throws IOException {
        TrackingInput input = new TrackingInput("data");
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(input, StandardCharsets.UTF_8))) {
            System.out.println("line=" + reader.readLine());
        }
        System.out.println("underlyingClosed=" + input.wasClosed());
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 WrapperOwnershipDemo.java
java WrapperOwnershipDemo
```

Output:

```text
line=data
input:close
underlyingClosed=true
```

**Takeaway:** `BufferedReader` is closed at the end of scope, triggering the closing of `InputStreamReader` and calling `TrackingInput`'s `close()`. `TrackingInput` in the demo records `closed=true`; this `ByteArrayInputStream` subclass is only for **observing the close call**. In Java, `ByteArrayInputStream.close()` by default does not cause subsequent reads to fail; therefore the demo uses a dedicated flag instead of assuming every stream type fails identically after close.

If `input` truly belongs to the caller and must remain alive after the call, pick another design: the caller creates and owns the whole wrapper chain while the callee only receives a `Reader` and does not close; or use a **well-documented/verified** non-closing adapter when required. Do not assume that creating a wrapper with `new` makes the underlying resource yours.

### Wrapper ownership chain checklist

| Scenario | Mandatory question |
| --- | --- |
| `new BufferedReader(new InputStreamReader(input))` | Does closing the reader close `input`? |
| Reader used only inside the method | Does the method own the entire reader/input chain or merely borrow `input`? |
| Returning `Stream`/`Reader` to caller | Which scope keeps the underlying resource open until the caller finishes using it? |
| HTTP library client/response body | Does closing response/stream affect the connection pool or request? |
| Custom wrapper implementing `AutoCloseable` | Does `close()` forward the call to the delegate? Is it idempotent? |

Do not apply a "closing a wrapper always closes the delegate" rule to **every** library without reading the API contract. For `BufferedReader`/`InputStreamReader` in the example above, this behavior has been demonstrated and verified.

## 8. In practice: API ownership should be explicit in signatures, docs, and tests

The `AutoCloseable` type shows closability, but does not distinguish owned from borrowed. You can increase API clarity through **naming, documentation, scope, and factories**.

### 8.1. Three clear contracts

```java
// Owned: function creates, uses, and closes it itself.
static Result loadFromFile(Path file) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(file)) {
        return parse(reader);
    }
}

// Borrowed: caller owns Reader; function does not close.
static Result parse(Reader reader) throws IOException {
    return parseWithoutClosing(reader);
}

// Transferred: caller receives and must close the returned Reader.
static BufferedReader openForCaller(Path file) throws IOException {
    return Files.newBufferedReader(file);
}
```

These snippets are **illustrative methods**, requiring imports for `Path`, `Files`, `BufferedReader`, `Reader`, `IOException` and definitions of `Result`, `parseWithoutClosing`; not a standalone class. The contract should explicitly state:

- `loadFromFile` closes the reader it opened itself, even if `parse` fails.
- `parse` receives a caller-owned reader: it can read, but does not keep a long-lived reference and does not close.
- `openForCaller` transfers ownership, requiring the caller to use `try-with-resources` or close per the agreed lifecycle.
- If returning a lazy file-reading `Stream`, keep the source open throughout consumption and specify that the caller must close the stream; **do not** close the source right before returning the stream.

### 8.2. Where to read ownership contracts?

Check API docs and JavaDoc (especially phrases like "caller must close", "do not close", "takes ownership"), object creation sites, DI/framework sources, stop/shutdown responsibilities, return paths, and whether callbacks/asynchronous jobs continue using the object after the method returns.

With framework-created sources: do not look only at whether the object implements `AutoCloseable`; check which component the framework grants close rights to. System-shared resources can outlive a single request/method.

### 8.3. Do not keep resources alive in the wrong scope

Returning an `Iterator`, `Stream`, or callback that accesses an already closed `Reader` is a lifetime bug, even if the method opened/closed the resource "syntactically right". Resources and lazy computations must have compatible lifetimes. You can choose to return fully materialized data or transfer stream/resource ownership to the caller, depending on requirements.

## 9. Failure paths during creation, use, transfer, and close

When designing ownership, do not test only the happy path. There are at least four moments where errors can occur:

1. **Initialization:** constructor/factory fails to create the resource. No complete object exists to transfer to the caller; the factory itself must clean up parts already opened successfully.
2. **Usage:** owner or borrower calls `read`/`write`/`run` and hits an exception. If a borrower throws an error, ownership normally **does not transfer to the borrower**; the owner still closes at the proper scope.
3. **Closing:** `close()` fails, which may become the primary or suppressed exception depending on whether the body already threw.
4. **Transfer:** a method returns a resource to the caller but the caller omits try-with-resources, creating a **resource leak**; or the factory closes before returning, creating a **premature close**.

### 9.1. Primary and suppressed when both body and close fail

```java
try (Resource resource = open()) {
    doWork(resource); // Suppose this throws an exception A.
} // Suppose close() also throws exception B.
```

Illustrative snippet needing `Resource` and helper definitions. With standard try-with-resources mechanics, if the body throws `A` and close throws `B`, `A` is kept as **primary**, and `B` is attached via `A.getSuppressed()`. If the body succeeds but close throws `B`, `B` itself can become primary.

This means callers must examine both the **main exception and the suppressed/cause chain** when diagnosing resource failures. Do not treat a close failure as a "negligible" error by default; some resources perform a flush upon closing.

### 9.2. Do not lose exceptions with a manual finally

```java
try {
    doWork(resource);
} finally {
    resource.close();
}
```

This is an **illustrative** example; if the body throws an exception and `close()` also throws, an error-throwing `finally` can replace the earlier failure reason. Try-with-resources is designed to express lifecycle clearly and preserve secondary close errors via suppressed exceptions. Use try-with-resources instead of manual cleanup when you **own** the resource and want to close it in that scope.

If the resource is **borrowed**, moving it into try-with-resources is not the fix for cleanup errors; it **changes ownership** outside the contract. Resolve closing responsibility at the rightful owner.

### 9.3. Transfer failing mid-way

For example, a factory opens resource A and then needs to configure B before returning handle A. If creating B throws an exception, the factory has not transferred ownership to the caller yet, so the factory must close A on the error path. You can carefully arrange cleanup using try-with-resources for resources still belonging to the factory during initialization, but you must not close the handle **after** transfer succeeds.

When there are multiple independent resources, place them in scopes matching their respective owners. Do not wrap a resource already transferred to another component in a long `try-with-resources` just to "make sure it doesn't leak".

## 10. Common mistakes in code review

### 10.1. "If it's AutoCloseable, always put it in try-with-resources"

False: a borrowed resource can still implement `AutoCloseable`, yet the callee **must not** close it. Check ownership before adding `try(...)`.

### 10.2. "I created the wrapper so the underlying resource belongs to me too"

Not necessarily. `BufferedReader` can close `InputStreamReader` and the underlying `InputStream` when closed. If the underlying stream is caller-owned, closing the wrapper can violate the contract. Test `close()` propagation through wrapper chains.

### 10.3. "`close()` is always idempotent"

General `AutoCloseable` does not require repeated calls to `close()` to be harmless. Some concrete classes/interfaces have stronger contracts, but do not generalize. Closing exactly once by the right owner remains the simplest, easiest-to-verify goal.

### 10.4. "Close the shared resource in every request"

An application-level resource borrowed by multiple requests cannot be closed right after the first request if other requests still use it. An owner at the appropriate lifecycle level must coordinate shutdown; consumers only release a **lease** if the contract requires it, rather than closing the shared manager themselves.

### 10.5. "If the factory creates it, the factory must close it"

A factory can **transfer ownership**. When returning an open resource by contract, the caller must close it. A factory should not return a resource inside a scope about to auto-close, unless the API intentionally returns a completed object that no longer needs the resource.

### 10.6. "After the method returns, callbacks/lazy streams no longer need the resource"

The opposite can be true: a lazy stream or callback continues to need the resource. Ensure the lifetime lasts long enough, or materialize the data within the resource scope before returning.

### 10.7. "All close failures are the same"

A resource's `close()` may be a no-op, release, flush, commit-like step, or return-lease-to-pool depending on its contract. Do not lump every close failure into an ignorable/auto-retryable error. Inspect the body exception, close exception, and suppressed exceptions.

### 10.8. "`AutoCloseable` guarantees thread-safety on its own"

No. The interface only specifies closability, not synchronization between use and close. For multithreaded shared resources, ensure close does not occur mid-operation, or use APIs documented to support concurrency.

### 10.9. "A borrowed resource can be stored in any field"

Storing a borrowed resource to use after the caller has closed it leads to lifetime bugs. If long-term retention is needed, upgrade the contract to ownership transfer, a shared managed lifecycle, or an explicit lease mechanism.

### 10.10. "Just catch Exception to avoid close errors"

An empty `catch (Exception e) { }` can swallow use/close errors. Choose a handling boundary, log in the right place, and clarify when a close failure fails the whole operation. For checked exceptions, do not drop `throws` by turning errors into fake success.

## 11. Testing ownership with a lifecycle matrix

| Test case | Who owns? | Actions | Expectation |
| --- | --- | --- | --- |
| `OwnedResourceDemo` success | `run` | Create → use → done → scope end | `close()` called after `done` |
| `OwnedResourceDemo` failure | `run` | Create → use → throw IOException | `close()` still called before caller catches |
| `BorrowedResourceDemo` valid | `main` | Call `borrow` twice in scope | Not closed after first borrow; owner closes at end |
| `BorrowedResourceDemo` intentionally wrong | Caller, yet callee closes mistakenly | `wrongBorrow` closes handle | Caller borrowing again encounters "already closed" |
| `SharedLifecycleDemo` | `main` | Two clients share | Still open inside scope; closed when owner finishes |
| `TransferOwnershipDemo` | Caller receives from factory | Factory creates → caller uses → caller scope ends | Factory does not close early; caller closes |
| `WrapperOwnershipDemo` | Per wrapper/underlying contract | Close BufferedReader | Close call propagates to TrackingInput |
| Not `AutoCloseable` | N/A | `try (String s=...)` | Compiler rejects |
| Unhandled checked `close()` | Owner method | `close() throws IOException`, no catch/throws | Compiler rejects |

Runnable cases appear in the five Java programs provided; the two negative compile cases must be tested in separate files.

### 11.1. Negative compile test A: non-AutoCloseable object

```java
public final class BadResource {
    static void run() {
        try (String value = "text") { // INTENTIONALLY WRONG
            System.out.println(value);
        }
    }
}
```

Save as `BadResource.java`, run:

```bash
javac --release 17 -encoding UTF-8 BadResource.java
```

**Expectation:** FAIL — `String` does not implement `AutoCloseable` and is not a valid resource in a `try-with-resources` header.

### 11.2. Negative compile test B: missing checked close contract

```java
import java.io.IOException;

public final class BadCheckedClose {
    static final class R implements AutoCloseable {
        @Override
        public void close() throws IOException {
            throw new IOException("close");
        }
    }

    static void run() {
        try (R resource = new R()) {
            System.out.println("work");
        }
    }
}
```

Save as `BadCheckedClose.java`, run:

```bash
javac --release 17 -encoding UTF-8 BadCheckedClose.java
```

**Expectation:** FAIL — method `run()` neither catches nor declares `IOException` that may be thrown by `R.close()`. The solution depends on the contract: `run() throws IOException` if callers need to handle it, or catch/translate the error at an appropriate boundary.

**Note:** The two examples above **intentionally fail to compile**; do not include them in the same compile command as the five complete programs and judge the valid programs as failing.

## 12. Ownership design and review workflow

Before adding a resource to `try-with-resources`, follow these steps:

1. **Identify creation site:** `new`/factory/framework/pool, or passed in by caller?
2. **Identify owner:** who commits to taking responsibility for closing and when? If unclear, read the API contract/JavaDoc.
3. **Identify lifetime:** only inside the method, within a request, in an async task, or across the whole application?
4. **Identify consumers:** how many components? Concurrent access or strictly sequential?
5. **Choose close boundary:** owned local → try-with-resources near creation; borrowed → owner closes; shared → lifecycle manager; transferred → caller closes.
6. **Inspect wrapper chain:** does closing the object in scope close underlying resources? Who owns the underlying resource?
7. **Inspect failure paths:** creation error, use error, close error, returning before close, async retaining references after scope ends.
8. **Inspect checked exceptions:** what do constructor, use, and `close()` declare? Are `throws` or catches sufficient?
9. **Check against duplicate close:** no two owners both calling `close`. If using lease/pool, follow the release contract.
10. **Write event-trace tests:** open/use/close order, close count, state after each borrow, post-shutdown behavior, exceptions/cause/suppressed.

### Pre-merge checklist

- [ ] Every resource has an owner and closing scope clearly documented in code or JavaDoc.
- [ ] Resources created and held by a method have a proper closing scope, even on error.
- [ ] Callees do not close borrowed resources unless ownership is explicitly transferred.
- [ ] Shared resources are not closed while consumers/async tasks still use them.
- [ ] If a factory returns a resource, the caller knows they must close it; the factory handles cleanup when unable to return.
- [ ] Closed readers/streams are not returned to callers needing to continue reading.
- [ ] Wrapper close has been checked for whether it affects the underlying resource.
- [ ] Does not assume every `AutoCloseable.close()` is idempotent, thread-safe, or non-throwing.
- [ ] Tests cover success paths, use failures, close failures, and premature-close cases.
- [ ] For managed pools/frameworks, code adheres to lifecycle and lease contracts.
- [ ] Checked exception signatures are accepted by the compiler; no broad catches swallowing errors.
- [ ] No duplicate cleanup added or accidental ownership changes during refactoring.

## 13. Practical exercises

**Exercise 1 — Owned:** Write an `AutoCloseable` class logging `open`/`use`/`close` events. Use try-with-resources and intentionally throw an error from `use`; verify `close` is still called exactly once.

**Exercise 2 — Borrowed:** Write `process(Reader reader)` that reads only one line without closing `reader`. Have the caller invoke it twice in the same scope. Why would putting `reader` into `try(reader)` inside `process` violate the borrow contract, even though it is valid syntax on Java 17?

**Exercise 3 — Shared:** Two services use one application resource. Draw the lifecycle diagram: start → acquire/use → stop accepting work → wait for in-flight operations → close. Analyze what happens if the first service closes the resource itself.

**Exercise 4 — Transferred:** Create a factory returning an open `AutoCloseable`. Have the caller use it in try-with-resources. Invert it with a `badFactory` that closes the resource before returning and predict the caller's first error.

**Exercise 5 — Wrapper:** Using `WrapperOwnershipDemo`, explain why closing `BufferedReader` makes `TrackingInput.wasClosed() == true`. If `input` is caller-owned, how must the callee change its contract/architecture?

**Exercise 6 — Close failure:** Create an `AutoCloseable` with `close() throws IOException`. Have the body succeed and close fail; then have the body throw an exception and close fail. In each case, which exception is primary, and which is in `getSuppressed()`?

**Exercise 7 — Code review:** For a method receiving a `DataSource` via dependency injection, opening a `Connection` to query, and returning materialized results, point out three different lifecycles: `DataSource` (shared), connection lease (owned by method per pool contract), and result (caller's data). Why not close the entire `DataSource` when the method finishes?

### Guided answers

- Exercise 1: For a resource created inside try-with-resources, `close` is called when exiting scope, including on exception paths.
- Exercise 2: The callee must not close a borrowed reader; the owner needs to read multiple times or decide when to finish.
- Exercise 3: The lifetime of a shared resource must outlast all active uses; mechanisms preventing races/premature closes depend on the manager.
- Exercise 4: Closing rights transfer to the caller when the factory returns an open resource. A resource closed inside the factory is no longer guaranteed usable.
- Exercise 5: Wrapper close propagates down to the underlying resource per the demo class contract. Do not close a wrapper if doing so closes a caller-owned resource unintentionally.
- Exercise 6: Body succeeds + close fails → close exception is primary. Body fails + close fails → body exception is primary, close exception is suppressed.
- Exercise 7: Application-level `DataSource` and `Connection` lease have different ownerships; do not merge their lifecycles.

## Official documentation (still applicable)

- [Java SE 17 — AutoCloseable API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract and notes on repeated close.
- [Java SE 17 — Closeable API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Closeable.html): subtype of `AutoCloseable`, `IOException`, and close contract.
- [Java Language Specification 17 — §14.20.3: try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): resource initialization, close order, suppressed exceptions.
- [Java Language Specification 17 — §14.20.3.1 Basic try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3.1): scope and closing behavior.
- [Java SE 17 — BufferedReader API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/BufferedReader.html) and [InputStreamReader API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStreamReader.html): reader lifecycle and underlying resources.
- [Java SE 17 — Throwable API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getSuppressed()` and `getCause()` when diagnosing errors.

**Remember:** The right closing rule depends on **ownership, not merely on the object implementing `AutoCloseable`**. Created and owned here → close in scope; only borrowed → do not close; shared → lifecycle owner closes after all consumers finish; transferred → caller closes. Also check wrappers, checked exceptions, close failures, and abnormal paths to prevent both resource leaks and premature closes.
