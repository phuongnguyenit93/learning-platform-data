# Migrating Preview Examples or Appropriate ThreadLocal Contexts to the Final ScopedValue API

## 1. Objectives and Applicable Versions

In the Scoped Value chapter of the Java 22 module, the goal of this lesson is to modernize code currently passing context with preview APIs or with `ThreadLocal`. The target result is a data-passing flow from request ingress down through processing layers, with an explicit execution scope and using the final API.

`ScopedValue` was still in preview in Java 22; the final API arrived in Java 25. This lesson uses **Java 25 as the baseline** for target code. Old API names appear only to identify points needing updates, not as templates for new implementations. Version status can be checked in the [Java 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/ScopedValue.html) and [Java 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html).

After this lesson, learners can:

- Classify a `ThreadLocal` context before deciding to migrate.
- Replace preview calls with `ScopedValue.where(...).run(...)` or `call(...)`.
- Adapt `Supplier`, `Callable`, and preserve exception contracts properly.
- Identify where scopes begin, end, nest, and switch execution threads.
- Separate context propagation from resource management, state updates, and framework integration.

Prerequisites: lambdas, method references, `try/finally`, checked exceptions, and thread/executor concepts.

## 2. Choosing the Right Context to Migrate

Describe the data in terms of: **who creates the data, who reads the data, who may modify the data, and which task determines its lifetime**. For example: a tenant ID is resolved at the beginning of a request, and then services and repositories only read it while handling the request.

The table below guides the migration design:

| Current Usage | Recommended Direction | Reason |
|---|---|---|
| Tenant ID, request ID, or locale used consistently within a request | Consider `ScopedValue` | Data has a clear owner and end point |
| Access permission snapshot authenticated at task start | Can use immutable context | Lower layers read the same snapshot |
| Lower layers write results into `ThreadLocal` for upper layers to read back | Return results via a data type or business object | Needs redesigning data flow direction |
| Cache or buffer reused across a thread's lifetime | Evaluate separately | Cache lifetime may not match task lifetime |
| `Connection`, transaction, or stateful object | Analyze resource ownership first | Changing only reference storage does not solve commit, rollback, or close |
| Business argument needed by only a few calls | Prefer method parameters | Dependency is directly visible in signatures |
| Context read by an external library via `ThreadLocal` | Check integration points supported by the library | Changing application context does not automatically make the library read the new source |

This is not a plan to eliminate every `ThreadLocal`. That API still provides thread-specific variables, with `get`, `set`, `remove`, and value initialization operations. [Java 25 ThreadLocal Specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html).

A good migration candidate usually has three traits:

1. The start of a task creates or receives a complete context.
2. Called layers only need to read that context.
3. All usage of the context can be wrapped in a single `run` or `call` invocation.

If the third point cannot be identified yet, redraw the task's lifecycle before changing the API.

## 3. Distinguishing Keys, Data, and Execution Scope

In this article, **binding** means associating a value with a `ScopedValue` key within an execution scope.

~~~java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
~~~

`REQUEST_ID` is a class-shared key, not a global request ID slot. When reading `REQUEST_ID.get()`, the result depends on the binding active on the current thread. [`ScopedValue` binding rules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html#class-description).

Skeleton example:

~~~java
ScopedValue.where(REQUEST_ID, "req-101").run(() -> {
    // Synchronous calls below execute within this scope.
    System.out.println(REQUEST_ID.get());
});
~~~

Use the following model when reviewing a migration point:

~~~text
Request ingress point
  create RequestContext
  enter run/call
    controller -> service -> repository
                  read active context
  exit run/call
Continue work outside request
~~~

Avoid two misreadings of the example:

- Braces in a lambda are not a mechanism that propagates context to arbitrary work spawned inside the lambda.
- `static final` on the key does not make all threads share a single context.

The scope must enclose **the execution of processing**, not merely the creation of a callback to run later.

## 4. Identifying and Replacing Preview Calls

### 4.1. API Conversion Table

When encountering Java 22 code, map according to the table below. `K` is the key, `v` is the value; operations have signatures matching the target column.

| Pattern in Preview Code | Final API Form |
|---|---|
| `ScopedValue.runWhere(K, v, runnable)` | `ScopedValue.where(K, v).run(runnable)` |
| `ScopedValue.callWhere(K, v, () -> compute())` | `ScopedValue.where(K, v).call(() -> compute())` |
| `ScopedValue.getWhere(K, v, supplier)` | `ScopedValue.where(K, v).call(supplier::get)` |
| `ScopedValue.where(K, v).get(supplier)` | `ScopedValue.where(K, v).call(supplier::get)` |
| `ScopedValue.where(K, v).call(callable)` with a `Callable`-typed variable | `ScopedValue.where(K, v).call(callable::call)` |
| `ScopedValue.where(K, v).run(runnable)` | Keep the call form; still verify task lifecycle |

Compare historical signatures at [Java 22 ScopedValue](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/ScopedValue.html) and [Java 22 Carrier](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/ScopedValue.Carrier.html); target signatures are in [Java 25 Carrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html).

The name `get` must be distinguished by receiver object and argument type:

| Call | Role |
|---|---|
| `REQUEST_ID.get()` | Reads the active binding |
| `carrier.get(REQUEST_ID)` | Reads the mapping stored in the carrier |
| `carrier.get(supplier)` in preview examples | Runs the supplier within the binding scope; migrate to `call(supplier::get)` |

`Carrier.get(ScopedValue)` still exists in the final API. Do not replace every call named `get` based solely on the method name. [Java 25 Carrier Methods](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html#method-summary).

### 4.2. Supplier, Callable, and CallableOp

The following snippet assumes key `REQUEST_ID` already exists:

~~~java
java.util.function.Supplier<String> supplier =
        () -> "request=" + REQUEST_ID.get();

String first = ScopedValue.where(REQUEST_ID, "req-101")
        .call(supplier::get);

java.util.concurrent.Callable<String> callable =
        () -> "request=" + REQUEST_ID.get();

String second = ScopedValue.where(REQUEST_ID, "req-102")
        .call(callable::call);
~~~

`call` accepts an operation of type `ScopedValue.CallableOp<T, X>`. Lambdas and method references can be target-typed to that interface; an existing variable of type `Supplier` or `Callable` needs to be adapted with a method reference as shown above. The contract of `CallableOp.call()` returns `T` and may throw `X`. [`CallableOp` Specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.CallableOp.html).

In the example, calling `callable::call` requires declaring or handling `Exception` per `Callable.call()`'s signature, even though the specific lambda body throws no checked exception. [`Callable.call()` Contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html#call()).

For new code that needs to read a file, the specific exception type can be preserved:

~~~java
// This method lives in a class that already declares REQUEST_ID.
static String loadTemplate(String requestId, java.nio.file.Path path)
        throws java.io.IOException {
    return ScopedValue.where(REQUEST_ID, requestId)
            .call(() -> java.nio.file.Files.readString(path));
}
~~~

Here, the compiler infers the operation's contract from the lambda calling `Files.readString`. The method signature can keep `IOException`; there is no need to change it to `throws Exception` just because of moving to `ScopedValue`. This applies the exception type parameter `X` of [`CallableOp`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.CallableOp.html).

## 5. Migrating a Request Context from ThreadLocal

### 5.1. Identify the Existing Contract

Suppose an application has a `RequestContext` record, a `service()` method, and code at the outermost boundary of a request:

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

static String handle(RequestContext context) {
    CURRENT.set(context);
    try {
        return service();
    } finally {
        CURRENT.remove();
    }
}
~~~

In this case, `handle` sets the context and `service` only reads it. Choose to migrate based on that contract.

The snippet above assumes no prior context needed to be preserved before entering `handle`. If the application permits nested calls, verify whether the old code restored the prior value. A hidden bug in the old mechanism should not become a requirement to replicate in the new mechanism.

### 5.2. Complete Target Code

The example below uses an immutable context, keeps the key inside the class, and provides a read point with a clear error message. The permissions are illustrative data only; in a real application, the context must be built from trustworthy authentication and authorization results at the entry point.

Save the example as `RequestContextDemo.java` when practicing:

~~~java
import java.util.Objects;
import java.util.Set;

public class RequestContextDemo {
    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    record RequestContext(
            String tenantId,
            String requestId,
            Set<String> permissions) {
        RequestContext {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(requestId, "requestId");
            permissions = Set.copyOf(permissions);
        }
    }

    static RequestContext current() {
        return CURRENT.orElseThrow(() ->
                new IllegalStateException("Missing request context"));
    }

    static String handle(RequestContext context) {
        Objects.requireNonNull(context, "context");
        return ScopedValue.where(CURRENT, context)
                .call(RequestContextDemo::service);
    }

    static String service() {
        return repository();
    }

    static String repository() {
        RequestContext context = current();
        return context.tenantId() + ":" + context.requestId();
    }

    public static void main(String[] args) {
        var outer = new RequestContext(
                "tenant-a", "req-101", Set.of("invoice:read"));

        System.out.println(handle(outer));
        System.out.println("bound-after-handle=" + CURRENT.isBound());

        ScopedValue.where(CURRENT, outer).run(() -> {
            System.out.println("outer=" + current().requestId());

            var inner = new RequestContext(
                    outer.tenantId(),
                    "req-101/internal",
                    outer.permissions());

            try {
                ScopedValue.where(CURRENT, inner).run(() -> {
                    System.out.println("inner=" + current().requestId());
                    throw new IllegalStateException("Illustrative error");
                });
            } catch (IllegalStateException expected) {
                System.out.println(
                        "restored=" + current().requestId());
            }
        });

        System.out.println("bound-after-all=" + CURRENT.isBound());
    }
}
~~~

Expected output:

~~~text
tenant-a:req-101
bound-after-handle=false
outer=req-101
inner=req-101/internal
restored=req-101
bound-after-all=false
~~~

The example lets you observe two boundaries: `handle` for a normal request and a nested scope with an error. When an operation finishes, the binding is restored to the previous binding or returns to the unbound state; exceptions from the operation propagate outward. [`run` and `call` contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html#call(java.lang.ScopedValue.CallableOp)).

From an application-design perspective:

- `handle` owns the decision of choosing the context for the processing flow.
- `service` does not need to take a parameter just to forward it down to `repository`.
- `repository` still expresses its need to read context via `current()`.
- The inner scope has its own context for internal work; subsequent code continues using the outer context.
- The illustrative exception is caught to print output, not as a business error-handling pattern.

When migrating real code, keep the context-reading facade stable if the application already has one. That way, each call group can be migrated along a specific task boundary instead of editing every class at once.

### 5.3. Choose Immutable Data from the Start

The record in the example has `String`s and a set copied with `Set.copyOf`. Copying ensures subsequent mutations to the input set do not alter the request's permission snapshot.

Do not assume an arbitrary record is always deeply immutable. For example, a record containing an `ArrayList` can still allow mutating elements through the list reference.

When designing context, review each component:

| Suggested Component | Handling |
|---|---|
| ID, name, locale, or value data | Choose an appropriate immutable type |
| Input list, set, or map | Create a snapshot; also consider element mutability |
| Large service object | Prefer passing an ID or needed data |
| Resource needing closing | Keep ownership and closing at the resource manager |
| Data that must be updated during processing | Design a dedicated business API or result type |

These choices keep context representing task inputs rather than becoming a convenient dumping ground for arbitrary state.

## 6. Preserving Correct Behavior When Context Is Missing or Errors Occur

### 6.1. Mandatory Context vs. Optional Context

For a repository that strictly requires tenant context, missing context should be a clear error like `current()` in the example above. A default tenant value could turn an integration bug into an operation on the wrong tenant's data.

For optional metadata, such as a request ID used in diagnostics, a meaningful fallback can be chosen:

~~~java
// Standalone snippet, using a separate key for optional metadata.
private static final ScopedValue<String> OPTIONAL_REQUEST_ID =
        ScopedValue.newInstance();

static String requestIdForLog() {
    return OPTIONAL_REQUEST_ID.orElse("untracked");
}
~~~

`get()` throws `NoSuchElementException` if the key is unbound. `orElse` picks a fallback when unbound; `orElseThrow` allows creating an exception matching the application's contract. [Ways to read `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html#method-summary).

In the Java 25 API, do not use `orElse(null)`: the class's `null` argument rules apply to this method. The fact that `where(key, null)` is permitted is a separate case; binding `null` is still bound. To simplify the request context contract, examples in this article proactively reject `null` contexts. [`null` and `where` rules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html#where(java.lang.ScopedValue,T)).

### 6.2. Remove Binding Cleanup, Keep Resource Cleanup

Once execution is placed inside a scope, do not add a `finally` block just to try to “remove the ScopedValue”. However, cleaning up bindings and closing resources are two separate responsibilities.

If a service opens a stream, connection, or `AutoCloseable` resource, the resource owner still needs `try-with-resources` or the corresponding closing mechanism. Do not delete that just because the `finally` block for `ThreadLocal.remove()` was removed.

Similarly, if old code restored an outer context after an internal call, the example in section 5 shows how to express that requirement with a nested scope. Check the point right after the inner scope, as that is where restoration bugs typically affect the remainder of the request.

## 7. Reviewing Callbacks, Executors, and Deferred Work

### 7.1. Creating a Callback Inside a Scope Is Not Enough

The snippet below illustrates a misplaced boundary; assume `REQUEST_ID` already exists:

~~~java
static Runnable makeTask() {
    return ScopedValue.where(REQUEST_ID, "req-101")
            .call(() -> (Runnable) () ->
                    System.out.println(REQUEST_ID.get()));
}
~~~

The outer operation only creates and returns a `Runnable`. When calling `makeTask().run()` outside any binding of `REQUEST_ID`, the callback is no longer inside the scope just created.

If the API allows, turn the required data into an input of the callback:

~~~java
static Runnable makeTask(String requestId) {
    return () -> System.out.println(requestId);
}
~~~

If the callback needs to call multiple layers that read via `ScopedValue`, the place executing the callback must establish an appropriate scope. This is a contract and lifecycle decision, not just a lambda syntax fix.

### 7.2. Regular Executors: Pass Data Then Bind Where It Runs

Treat `ExecutorService`, `CompletableFuture`, and framework callbacks as boundaries where context propagation must be checked. Do not rely on the assumption “creating a task inside a scope gives the task the binding automatically.”

Java 25 has a binding inheritance mechanism tied to `StructuredTaskScope`. That structured concurrency API **is still in preview in Java 25**, separate from the final status of `ScopedValue`. This lesson does not rely on it as a prerequisite to run examples. [`ScopedValue` inheritance](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html#inheritance), [Java 25 `StructuredTaskScope` status](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

The following example uses only final APIs and passes a tenant ID explicitly to the task. A single-thread executor makes it easy to observe the state of the same worker after the task completes.

Save as `ExecutorContextDemo.java` when practicing:

~~~java
import java.util.concurrent.Executors;

public class ExecutorContextDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newSingleThreadExecutor()) {
            String result = ScopedValue.where(TENANT, "tenant-a")
                    .call(() -> {
                        boolean inherited = executor.submit(() -> {
                            return TENANT.isBound();
                        }).get();
                        System.out.println("inherited=" + inherited);

                        String tenantSnapshot = TENANT.get();

                        return executor.submit(() -> {
                            return ScopedValue
                                    .where(TENANT, tenantSnapshot)
                                    .call(TENANT::get);
                        }).get();
                    });

            System.out.println("task=" + result);

            boolean workerStillBound = executor.submit(() -> {
                return TENANT.isBound();
            }).get();

            System.out.println("worker-after=" + workerStillBound);
        }
    }
}
~~~

Expected output:

~~~text
inherited=false
task=tenant-a
worker-after=false
~~~

Points to observe in the example:

1. The first task only inspects the worker; it establishes no scope.
2. The submitting thread reads `tenantSnapshot` while still inside a valid context.
3. The second task receives the value via the lambda and enters `where(...).call(...)` itself on the worker.
4. After the second task, the worker goes on to handle other tasks without retaining that binding.
5. `get()` in the example makes the submitting thread wait for the result; this example does not describe a background job detached from the request's lifecycle.

This is **explicit binding at the execution site**, not executor context inheritance.

For emails, exports, or background jobs outliving the request, design a payload containing the IDs and data required for that specific job. Avoid holding onto the entire request context just so it can be read later: permission data, deadlines, and resource lifetimes must be evaluated according to the background job's contract.

### 7.3. Libraries Reading ThreadLocal Need Dedicated Integration Points

After migrating the application's `CURRENT`, a logger, transaction framework, or security library may still read its own context.

Choose one of these approaches depending on what the library supports:

- Let the library's official integration supply the context.
- Use an extension point to map data at a defined boundary.
- Keep the unmigrated part and clearly document its owner and lifecycle.

If an adapter needs to write temporarily into a library's `ThreadLocal`, the adapter must restore the previous state upon completion. Do not maintain two sources of context that can mutate independently across multiple application layers.

## 8. Design Changes to Review Alongside the API

### 8.1. Do Not Use Rebinding to Send Results Back Up

If lower layers previously updated a value hoping upper layers would see it, switch to an explicit result type:

~~~java
record PricingResult(long total, String appliedPolicy) {}

static PricingResult calculatePrice() {
    return new PricingResult(250_000L, "STANDARD");
}
~~~

The upper layer receives both the total and the policy from the return value. Returning a result expresses the problem's needs far more accurately than an implicit update into context.

### 8.2. Put the Key Behind a Small API

Keeping the key within a narrow visibility scope helps the application control where scopes start. Business layers should fetch data through a facade such as `current()` or a dedicated method like `currentTenantId()`, rather than being handed the key to create arbitrary new contexts.

If only a few functions need the tenant ID and they are called directly, passing the tenant ID as a parameter may be easier to follow. Use implicit context when it spares an intermediate call chain from accepting data solely to forward it.

### 8.3. Carrier Is Not a Scope-Closing Handle

`where` creates a carrier; it has not executed the operation yet. A carrier stores mappings and can be used to call `run` or `call`; it is not an `AutoCloseable` object that needs closing to end the binding. [`Carrier` Specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html).

When reading code, look for where the operation is executed. Simply seeing a `carrier` variable created at the beginning of a request does not prove that business calls ran under that context.

Additionally, storing a carrier in a queue or long-lived field also retains the values the carrier references. Limit carrier lifetimes to task needs instead of treating it as a global context usable at any time.

## 9. Running Examples with a Java 25 Baseline

In a practice environment, save each complete class in a file of the same name and use JDK 25:

~~~shell
javac --release 25 -encoding UTF-8 RequestContextDemo.java
java RequestContextDemo
~~~

~~~shell
javac --release 25 -encoding UTF-8 ExecutorContextDemo.java
java ExecutorContextDemo
~~~

Neither example uses preview APIs, so `--enable-preview` is not needed. `--release 25` keeps source code and baseline APIs at Java 25; the runtime executing the classes must also match the corresponding version level. [`javac` Documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html), [`java` Launcher Documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).

When migrating a project:

1. Update the build toolchain, target API level, and deployment runtime consistently.
2. Recompile code that previously used preview, along with related libraries managed by the application.
3. Remove preview flags only after confirming the project has no remaining dependencies on other preview features.
4. Migrate one task boundary at a time; compare business results before and after migration.

Upgrading the runtime alone is not proof that every preview example or adapter has been migrated properly.

## 10. Acceptance Criteria for a Migration

Use the table below to build verification cases for a real application:

| Scenario | Behavior to Observe |
|---|---|
| Request with valid context | Processing layers read the correct input data |
| Operation finishes normally | Scope no longer retains the binding of the handled request |
| Operation throws an exception | Exception contract is preserved; outer context is restored |
| Nested scope | Inner code reads inner context; afterward outer code reads outer context again |
| Missing mandatory context | Fails clearly, without falling back to a default tenant |
| Two requests on different threads | Each request reads its own context |
| Reused worker | Subsequent task cannot read an ended binding from the previous task |
| Callback run after creation | Context is passed as data or bound at the execution site |
| Input has a mutable collection | Snapshot does not change when the input collection is modified |
| Library component still using `ThreadLocal` | Integration point verified against that component's contract |

A completed migration should answer: where the context is created, which operation wraps the processing, where threads switch, and who owns the referenced data/resources. Once those boundaries are clear, replacing preview APIs or an appropriate request context with `ScopedValue` becomes meaningful for application behavior.
