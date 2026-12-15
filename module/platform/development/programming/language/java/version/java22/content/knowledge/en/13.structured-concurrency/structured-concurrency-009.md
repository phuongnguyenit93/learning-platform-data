# Combining ScopedValue to Propagate Context Across the Task Tree

## 1. One Request, Multiple Tasks, Same Context

A single request may need to run profile lookup, pricing lookup, and inventory checking concurrently. Each branch in turn calls through multiple service layers. Data such as request ID, tenant ID, and language must remain consistent throughout, yet adding them to every method signature easily makes call chains verbose and hard to follow.

`ScopedValue` lets a layer at the top of the call chain establish context for downstream methods to read. When combined with `StructuredTaskScope`, this mechanism also propagates context across a **structured task tree**, including child branches that open nested scopes.

The two APIs solve two related parts:

| Component | Responsibility |
| --- | --- |
| `ScopedValue` | Binds context data to an execution span and provides a way to read it |
| `StructuredTaskScope` | Manages a subtask group's lifecycle, waits for outcomes, and ensures child threads finish before leaving the scope |
| Combining both | Lets subtasks inherit bindings while keeping task lifetimes inside the context lifetime |

This lesson belongs to the Java 22 module, where both features were provided in preview form. The principles of structured context propagation remain useful in modern Java. To avoid teaching outdated preview APIs, **the programs in this article use JDK 27**, per the reference documentation as of 2026-11-25. `ScopedValue` has been a standard API since Java 25; `StructuredTaskScope` in JDK 27 is still in preview. See [`ScopedValue` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) and [`StructuredTaskScope` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

When using a different JDK, choose the matching API reference and toolchain. Do not mix constructors, policy classes, or exception types from earlier preview rounds into programs targeting JDK 27.

## 2. Designing a Read-Only Context

A compact context can be represented with a record:

```java
private record RequestContext(
        String requestId,
        String tenantId,
        String language) {}

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();
```

Three strings describe data attached to a request. The `CONTEXT` object is the **key** used to access the context; it is not the context instance of any specific request.

Keeping the key in a `private static final` field serves two purposes:

- Methods of the class share the exact same key object.
- Each request can bind a different `RequestContext` without changing the key.

`static` here does not mean every thread reads the same request. The value read depends on the binding active on the executing thread.

For mandatory context, provide a single reader method that makes the contract explicit:

```java
private static RequestContext currentContext() {
    return CONTEXT.orElseThrow(() ->
            new IllegalStateException("request context is required"));
}
```

If a method requiring context executes outside a valid span, the error is detected immediately. Do not silently pick a default tenant or request to mask a missing context.

Context is meant to pass shared input data downward from parent to child. Work results should still be returned through return values, task handles, or `join()` outcomes. Avoid using context as a shared result container written to by every branch.

## 3. Context Is Captured When the Scope Opens

### 3.1. Proper Execution Order

The sequence to preserve is:

```text
Bind CONTEXT on the request-handling thread
└── Open StructuredTaskScope
    ├── Fork branch A: inherits captured binding
    ├── Fork branch B: inherits captured binding
    ├── Join to handle outcomes per policy
    └── Close scope, waiting for child threads to finish
Exit ScopedValue task: restores previous binding
```

The crucial point is **opening the scope**. The scope captures the scoped value bindings active at that moment. Threads created by the scope to run subtasks inherit those bindings.

When `fork` is called, the API verifies that the owner's binding context matches what was active when the scope opened. Therefore, you cannot open a scope first and arbitrarily bind extra context tightly around individual `fork` calls into that same scope.

This rule guarantees that a child thread cannot continue using a binding that has already expired on the parent thread. See [`StructuredTaskScope` scoped value binding inheritance](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#Inheritance).

### 3.2. Propagating Across Multiple Layers

If branch B opens its own scope, it becomes the owner of that scope. Branches B1 and B2 inherit the bindings active when B opens the child scope:

```text
Request: req-42 / tenant-a / vi-VN
└── Outer scope
    ├── A: read profile
    │   └── reads req-42 / tenant-a / vi-VN
    └── B: read catalog
        └── Child scope
            ├── B1: read price
            │   └── reads req-42 / tenant-a / vi-VN
            └── B2: read inventory
                └── reads req-42 / tenant-a / vi-VN
```

There is no need to repeat binding at every layer if the context does not change. Methods called further down by branches can also read the data as long as they can access the same key.

This is inheritance of **bindings**, not a deep copy of the `RequestContext` object. With immutable values like a record of strings in the example, multiple branches can read safely together.

## 4. Complete Example: Propagating Context Across Two Scope Layers

Save the following program as `ContextTreeDemo.java` if you want to run it:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class ContextTreeDemo {
    private record RequestContext(
            String requestId,
            String tenantId,
            String language) {}

    private record Page(String profile, String catalog) {}

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        var request = new RequestContext("req-42", "tenant-a", "vi-VN");

        Page page = ScopedValue.where(CONTEXT, request)
                .call(ContextTreeDemo::loadPage);

        System.out.println(page.profile());
        System.out.println(page.catalog());
        System.out.println("context bound after request = " + CONTEXT.isBound());
    }

    private static Page loadPage()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(ContextTreeDemo::loadProfile);
            var catalog = scope.fork(ContextTreeDemo::loadCatalog);

            scope.join();

            return new Page(profile.get(), catalog.get());
        }
    }

    private static String loadProfile() {
        return describe("profile");
    }

    private static String loadCatalog()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var price = scope.fork(() -> describe("price"));
            var stock = scope.fork(() -> describe("stock"));

            scope.join();

            return price.get() + " | " + stock.get();
        }
    }

    private static String describe(String operation) {
        RequestContext context = currentContext();
        return operation + " -> "
                + context.requestId() + " / "
                + context.tenantId() + " / "
                + context.language();
    }

    private static RequestContext currentContext() {
        return CONTEXT.orElseThrow(() ->
                new IllegalStateException("request context is required"));
    }
}
```

Compile and run with JDK 27:

```shell
javac --enable-preview --release 27 -encoding UTF-8 ContextTreeDemo.java
java --enable-preview ContextTreeDemo
```

Preview flags are required because the program uses `StructuredTaskScope`. `ScopedValue` itself no longer requires preview on this JDK. Enable preview at both compilation and execution; see [`javac` guide](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) and [`java` guide](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

Expected output:

```text
profile -> req-42 / tenant-a / vi-VN
price -> req-42 / tenant-a / vi-VN | stock -> req-42 / tenant-a / vi-VN
context bound after request = false
```

Branches can run and complete in different orders. The program collects data and prints on the main thread, so presentation order does not depend on logging order across child threads.

Points to notice in the example:

1. `ScopedValue.where(...).call(...)` establishes context before `loadPage` opens the outer scope.
2. `loadProfile` and `loadCatalog` receive the same binding despite taking no `RequestContext` parameter.
3. The scope in `loadCatalog` opens on a child thread holding the inherited binding, so `price` and `stock` also read the right context.
4. Each scope closes on the return path. Only after the outermost `call` finishes does the request binding end.
5. The strings inside `Page` are ordinary result data; they do not extend the lifetime of the `CONTEXT` binding.

`main` declares `throws Exception` to keep the example focused on context propagation. In application code, the request entry point must handle failures and interrupts according to that layer's contract.

## 5. Rebinding Context for a Specific Branch

Suppose the request uses `vi-VN`, yet one branch needs to render a document in `en-US`. That branch can open a new binding scope. Sibling branches continue seeing their own context.

The nesting rule stays the same: **bind the variant first, then open the child scope inside that variant**.

```text
Request: language = vi-VN
└── Outer scope
    ├── Normal branch: vi-VN
    └── Document branch: receives vi-VN
        └── Rebind language = en-US
            └── Open child scope
                └── Render branch: en-US
        Exit rebind: document branch reads vi-VN again
Outer owner still reads vi-VN
```

### 5.1. Standalone Example

Program `BranchContextDemo.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class BranchContextDemo {
    private record RequestContext(
            String requestId,
            String tenantId,
            String language) {}

    private record BranchResults(
            String normal,
            String localized,
            String ownerLanguage) {}

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        var request = new RequestContext("req-42", "tenant-a", "vi-VN");

        BranchResults results = ScopedValue.where(CONTEXT, request)
                .call(BranchContextDemo::runBranches);

        System.out.println("normal = " + results.normal());
        System.out.println("localized = " + results.localized());
        System.out.println("owner = " + results.ownerLanguage());
        System.out.println("bound after request = " + CONTEXT.isBound());
    }

    private static BranchResults runBranches()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var normal = scope.fork(() -> currentContext().language());
            var localized = scope.fork(BranchContextDemo::localizedBranch);

            scope.join();

            return new BranchResults(normal.get(), localized.get(),
                    currentContext().language());
        }
    }

    private static String localizedBranch() throws Exception {
        RequestContext inherited = currentContext();
        var english = new RequestContext(inherited.requestId(),
                inherited.tenantId(), "en-US");

        String childLanguage = ScopedValue.where(CONTEXT, english).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var render = scope.fork(() -> currentContext().language());
                scope.join();
                return render.get();
            }
        });

        return "child=" + childLanguage
                + ", restored=" + currentContext().language();
    }

    private static RequestContext currentContext() {
        return CONTEXT.orElseThrow(() ->
                new IllegalStateException("request context is required"));
    }
}
```

Using JDK 27:

```shell
javac --enable-preview --release 27 -encoding UTF-8 BranchContextDemo.java
java --enable-preview BranchContextDemo
```

Expected output:

```text
normal = vi-VN
localized = child=en-US, restored=vi-VN
owner = vi-VN
bound after request = false
```

No shared context mutation occurs here. The document branch creates a new `RequestContext` and rebinds **the same key** within its own span. Request ID and tenant are preserved from the inherited context; language is swapped for the needed work.

The child scope opens after binding `english`, so the render branch inherits `en-US`. After the child scope closes and `call` completes, the document branch reads the inherited `vi-VN` binding again. Rebinding and restoration are described in [`ScopedValue` rebinding](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html#Rebinding).

## 6. Keeping Boundaries Aligned When Opening Scopes and Binding Context

### 6.1. Wrong Pattern: Opening Scope First, Then Binding Around `fork`

The following snippet illustrates a broken structure. Assume it resides in a class with the `CONTEXT` key, `request` variable, and context reader as in the examples above:

```java
// Structurally wrong: scope captured bindings before request was bound.
try (var scope = StructuredTaskScope.open()) {
    ScopedValue.where(CONTEXT, request).run(() -> {
        scope.fork(() -> currentContext().requestId());
    });

    scope.join();
}
```

The bindings at `fork` differ from the bindings when the scope was opened. The API detects this violation with `StructureViolationException`; it does not adopt the new context intended by the code calling `fork`.

This error remains a scope-structure violation even if the data fields look identical to a prior request. Do not use `equals` value comparison to assume two binding spans are arbitrarily interchangeable.

The binding verification contract is stated in [`fork(Callable)` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#fork(java.util.concurrent.Callable)).

### 6.2. Right Pattern: Scope Lives Entirely Inside the Binding

A helper method can be written with this structure:

```java
private static String executeForRequest(RequestContext request)
        throws Exception {
    return ScopedValue.where(CONTEXT, request).call(() -> {
        try (var scope = StructuredTaskScope.open()) {
            var child = scope.fork(() -> currentContext().requestId());
            scope.join();
            return child.get();
        }
    });
}
```

The scope opens, forks, joins, and closes while the request binding remains active. If a branch needs to change context, that branch opens a new scope inside a new binding, like `localizedBranch` earlier.

Do not pass the parent's scope down to a child thread for the child thread to call `fork` on it. Coordination operations belong to the scope's owner. A child thread can act as the owner of its own nested scope.

### 6.3. Do Not Let a Scope Escape Its Binding Lifetime

Avoid creating a scope inside a `ScopedValue` task and returning the scope outward to close later. That usage breaks proper nesting of lifecycle boundaries. The API checks for structural violations, including scopes left unclosed when exiting a binding and out-of-order closing.

Placing `try`-with-resources directly inside the task of `run` or `call` expresses this nesting in source code. See [`ScopedValue.Carrier` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) and [`StructuredTaskScope.close()` specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#close()).

## 7. What Happens When a Branch Fails or Is Cancelled?

Propagating context does not mean every branch always succeeds. With the default scope in the JDK 27 examples, one failing branch causes the scope to cancel incomplete branches and `join()` throws `ExecutionException`. The scope still must close, waiting for child threads to finish.

While a child branch is handling termination, its binding remains active. For instance, a `finally` block inside a subtask can read the request ID to log cleanup. An interrupt signal does not clear context mid-execution.

You can trace the order by code location:

| Execution Location | Context Read |
| --- | --- |
| Subtask body | Inherited binding, or the branch's active rebound variant |
| `finally` inside subtask | Binding remains active until that processing finishes |
| `catch` around scope but still inside `ScopedValue.call` task | Request context of that call span |
| `catch` outside the exited `ScopedValue.call` | Binding prior to the call; may be unbound |

In a branch that rebinds language, a `finally` inside the `en-US` task still reads `en-US`. Only after the rebind's task ends does the branch return to `vi-VN`.

### 7.1. `join()` and `close()` Have Distinct Responsibilities

`join()` provides the point to receive outcomes per policy. `close()` upholds the lifecycle guarantee: never leave the scope while threads running subtasks have not yet finished.

If a task ignores interrupts or blocks in an uninterruptible operation, closing the scope can be prolonged. Structured Concurrency does not forcibly stop arbitrary code immediately. Tasks must use I/O with appropriate timeouts or cancellation, and exit when receiving an interrupt request.

Thanks to scope nesting order, the request context does not expire while structured branches are still terminating. This guarantee depends on maintaining proper structure; it does not automatically cover background work spun off through a different mechanism.

### 7.2. Reading Outcomes According to the Chosen Policy

In the examples, the default scope succeeding in `join` means all branches succeeded, so the owner calls `get()`. `Subtask.get()` is not a waiting call equivalent to `Future.get()`.

If using a policy requiring only one successful result, do not assume all remaining handles have data. Retrieve outcomes according to the contract of the active `Joiner`. Handle-reading contracts are described in [`Subtask` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html).

## 8. Sharing a Binding Does Not Make Objects Immutable

`ScopedValue` does not automatically lock or deep-copy the data it holds. If you bind an `ArrayList` and let multiple tasks append elements, you still have concurrent writes to the same object.

Records also do not automatically freeze objects held in their components. A record holding a collection can still indirectly hold mutable data.

For string-based context tags, a variant can create an unmodifiable copy like this:

```java
import java.util.Map;

record TaggedContext(String requestId, Map<String, String> labels) {
    TaggedContext {
        labels = Map.copyOf(labels);
    }
}
```

In this variant, map keys and values are strings, and the map is copied into an unmodifiable map. If collection values are mutable objects, their immutability must still be ensured; wrapping the collection alone is insufficient.

Data design principles for task trees:

- Use small contexts, mainly containing identifiers and read-only configuration.
- Create a new context object when a branch needs a variant; keep properties meant to be inherited.
- Return branch outputs via task results, then aggregate after waiting on the right condition.
- If sharing mutable data is unavoidable, explicitly design synchronization for that data itself.

Exiting a scope only restores the binding seen when reading the key. It does not roll back file writes, database updates, or object mutations that already occurred.

Also distinguish unbound from immediate memory reclamation. If application code retains a reference to a context object or carrier, that object can remain alive after the binding ends. Keep contexts sized appropriately for the task tree's work.

## 9. Boundaries That Do Not Automatically Propagate Context

### 9.1. A Lambda Created During a Request Does Not Capture Bindings

A lambda calling `currentContext()` reads context when it executes. Creating a lambda within a request span does not capture the request's binding to keep forever.

If you return that lambda outward and run it after the request ends, it may no longer have context. If you run it inside a different request's context, reading the key follows the binding active at execution time.

When data is genuinely needed for deferred work, extract that data explicitly as input to the work and define a new lifecycle. Do not rely on where a lambda was declared to assume context will be propagated.

### 9.2. Manual Threads or Executor Submissions Lack the Same Guarantee

The mechanism in this article is defined for tasks forked by `StructuredTaskScope`. Do not assume `new Thread`, `Thread.startVirtualThread`, an executor, or `CompletableFuture` automatically inherits the same bindings.

If a library spawns work through another mechanism, inspect that library's context-propagation contract. Being a virtual thread by itself does not turn a thread into a structured branch of the request scope.

A job that must continue after the request has returned has a different lifecycle than the task tree here. Define the job's inputs and context explicitly instead of relying on an active request binding.

### 9.3. Crossing HTTP or Message Queues Is a Different Data Transfer

`ScopedValue` is an in-process Java mechanism. It does not automatically turn a request ID into an HTTP header, message metadata, or a span in another process.

If a task calls an external service, the integration layer must read the data to send and map it to the active protocol. On the receiving side, ingress code reconstructs local context from validated incoming data. Likewise, loggers do not automatically gain a request field merely because a `ScopedValue` key is bound; the logging integration must read context or use framework support.

Recognizing this boundary helps you inspect the right place when context exists inside a Java method yet is absent in an external service or log record.

## 10. Troubleshooting Errors and Structuring Application Code

### 10.1. Common Errors

| Symptom | Possible Cause | Restructuring Fix |
| --- | --- | --- |
| `CONTEXT.get()` throws `NoSuchElementException` | No binding on the reading thread | Bind before opening scope and check how tasks are created |
| Example's `currentContext()` throws `IllegalStateException` | Mandatory reader called outside context | Check request boundary and where callbacks execute |
| `fork` throws `StructureViolationException` | Current binding differs from when scope opened | Open scope after binding the right context; use a new scope for branch variants |
| `WrongThreadException` | Child thread called coordination operations on parent's scope | Let owner coordinate; child thread opens its own scope if needed |
| Sibling branch sees mutated data | Multiple branches reference the same mutable object | Use immutable data and bind variants using new objects |
| Logs after request lack request ID via key | Call occurs outside binding lifetime | Log within the right scope or pass needed data explicitly |
| Timeout or cancellation yet request has not finished | Scope is waiting on a branch refusing to exit | Check interrupts, I/O timeouts, and closing nested scopes |
| Compilation mismatch on `open`, `join`, or exception types | Mixing APIs from different preview rounds | Use documentation and toolchain from the same JDK |

### 10.2. Dividing Responsibilities

At request ingress, build the context once after validating inputs, then bind it around all handling that needs it. The orchestration layer opens scopes within that span, selects the result policy, and awaits related branches. Downstream service layers only read the context fields they genuinely need.

A branch needing custom options builds a new context from the inherited one, binds the variant, and opens a child scope inside. Once the branch finishes, the branch's outer handling returns to the inherited context; the owner and sibling branches keep theirs.

Business parameters such as product ID, quantity, or form payload should still be passed in method signatures when they are direct inputs to an operation. Implicit context fits cross-cutting data spanning many layers that does not belong in every signature. Keep the reader encapsulated clearly so maintainers see that the method depends on request context.

When inspecting a task tree, identify both **which scope owns a branch** and **which binding was active when that scope opened**. Those two facts tell you which context a branch reads, how far variants propagate, and when the entire tree can terminate safely within the request boundary.
