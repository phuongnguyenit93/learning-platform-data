# Relationship with Virtual Threads and Structured Context Inheritance

ScopedValue is a way to pass contextual data to methods invoked deep within the same execution thread without adding parameters through every call layer. Starting in **JDK 25**, Scoped Values have been a stable API under JEP 506; code using ScopedValue does not need preview enabled. When combined with virtual threads and structured concurrency, this API helps propagate request, user, or tenant context to child tasks with well-defined lifecycles.

Two version statuses must be distinguished: **ScopedValue has been stable since JDK 25**, whereas **StructuredTaskScope remains preview in JDK 26** (JEP 525, sixth preview). Accordingly, single-thread ScopedValue examples use the stable API, while examples inheriting bindings across a task scope use StructuredTaskScope and require enabling preview on JDK 26.

## 1. ScopedValue stores context by execution scope

A ScopedValue<T> is a key for accessing a value bound for the current thread. A binding is active within a bounded execution window, called *dynamic scope*.

~~~java
import java.lang.ScopedValue;

final class RequestContextHolder {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId)
                .run(() -> processRequest());
    }

    private static void processRequest() {
        validate();
        loadData();
    }

    private static void validate() {
        System.out.println("Validate request " + REQUEST_ID.get());
    }

    private static void loadData() {
        System.out.println("Load data for " + REQUEST_ID.get());
    }
}
~~~

When calling handle("req-42"), processRequest(), validate(), and loadData() can read the same value req-42 via REQUEST_ID.get(). Intermediate methods do not need to declare or forward the requestId parameter.

The binding exists only while the run callback executes. When the callback completes normally or throws an exception, the binding automatically reverts to its prior state. There is no need to call remove() as with ThreadLocal.

### Key methods

| API | Purpose |
|---|---|
| ScopedValue.newInstance() | Creates a new ScopedValue key, initially unbound |
| ScopedValue.where(key, value) | Creates a Carrier containing the binding |
| Carrier.run(Runnable) | Runs a callback without a return value inside the binding scope |
| Carrier.call(CallableOp) | Runs a callback with a return value inside the binding scope |
| get() | Reads the value bound for the current thread |
| isBound() | Checks whether the key is currently bound |
| orElse(defaultValue) | Reads the value or returns the default value |
| orElseThrow(supplier) | Reads the value or throws an exception if unbound |

If get() is called when the key is unbound in the current thread, the API throws NoSuchElementException. Use isBound(), orElse(...), or orElseThrow(...) when a binding might not exist.

### Using call when a result is needed

~~~java
private static final ScopedValue<String> TENANT =
        ScopedValue.newInstance();

static String loadTenantName(String tenantId) {
    return ScopedValue.where(TENANT, tenantId)
            .call(() -> tenantService.findName(TENANT.get()));
}
~~~

call(...) returns the result from the callback. Exceptions from the callback propagate outward; after the callback completes, the binding is restored just as with run(...).

## 2. Bindings follow the thread, not the carrier thread

A virtual thread is a Thread object scheduled by the Java runtime. It can be mounted onto a platform thread acting as a carrier to execute, then temporarily unmounted from the carrier when waiting on I/O or a blocking operation. Later, the runtime may resume the virtual thread on a different carrier.

ScopedValue is attached to the **executing Java thread**. When code runs inside a virtual thread, the binding belongs to that virtual thread and follows its execution state. The binding does not belong to the platform thread acting as the carrier. Therefore, switching carriers for a virtual thread does not alter the ScopedValue it reads.

~~~mermaid
flowchart TD
    A["Request context is bound"] --> B["Virtual thread V1"]
    B --> C["Executes on carrier P1"]
    C --> D["Waits for I/O, virtual thread unmounts"]
    D --> E["Resumes execution on carrier P2"]
    E --> F["ScopedValue still retains V1's binding"]
~~~

This makes context work naturally with the thread-per-task model: each request can run on its own virtual thread, and methods within the same virtual thread read that request's binding.

Virtual threads are designed to handle large numbers of tasks that frequently wait on I/O; they do not make a single CPU calculation run faster. ScopedValue helps propagate context in this model, while scalability still depends on the I/O, CPU, connections, and resources the application uses.

## 3. Directly creating a virtual thread does not inherit ScopedValue

ScopedValue bindings are per-thread. Having one thread bind a value and then spawn another thread via Thread.ofVirtual().start(...) does not automatically give the new thread that binding.

If a child task is created directly, pass the needed data explicitly or rebind inside the child virtual thread itself:

~~~java
import java.lang.ScopedValue;

final class VirtualThreadRequest {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void start(String requestId) throws InterruptedException {
        Thread worker = Thread.ofVirtual().start(() ->
                ScopedValue.where(REQUEST_ID, requestId)
                        .run(() -> process())
        );

        worker.join();
    }

    private static void process() {
        System.out.println("Processing " + REQUEST_ID.get());
    }
}
~~~

In this example, the new virtual thread sets up its own binding via where(...).run(...). It does not receive a binding from the thread that called start.

Explicit binding fits when spawning an independent child task. When work splits into multiple child tasks with a parent-child relationship that must be awaited within the same scope, StructuredTaskScope provides structured context inheritance.

## 4. Binding inheritance via StructuredTaskScope

When a thread opens a StructuredTaskScope while a ScopedValue is bound, the task scope **captures the bindings active at the time the scope is opened**. Threads created by scope.fork(...) inherit the captured bindings.

In JDK 26, StructuredTaskScope creates virtual threads by default for subtasks. As a result, child virtual threads can read the same request context without passing it manually through every call.

~~~java
import java.lang.ScopedValue;
import java.util.concurrent.StructuredTaskScope;

record RequestContext(String userId, String tenantId) {}
record Dashboard(String profileSummary, String orderSummary) {}

final class DashboardService {

    private static final ScopedValue<RequestContext> REQUEST =
            ScopedValue.newInstance();

    static Dashboard load(RequestContext context)
            throws InterruptedException {

        return ScopedValue.where(REQUEST, context).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var profile = scope.fork(() ->
                        loadProfileSummary(REQUEST.get().userId()));

                var orders = scope.fork(() ->
                        loadOrderSummary(REQUEST.get().tenantId()));

                scope.join();

                return new Dashboard(profile.get(), orders.get());
            }
        });
    }

    private static String loadProfileSummary(String userId) {
        // Query user profile summary
        return profileRepository.findSummary(userId);
    }

    private static String loadOrderSummary(String tenantId) {
        // Query order aggregation
        return orderRepository.summary(tenantId);
    }
}
~~~

In this example:

1. REQUEST is bound to a RequestContext inside the call(...) callback.
2. StructuredTaskScope.open() is invoked while the binding is active.
3. The task scope captures the current binding.
4. scope.fork(...) creates subtasks on virtual threads; these threads inherit the captured binding.
5. loadProfileSummary(...) and loadOrderSummary(...) can call REQUEST.get() at any method layer within the subtask.
6. scope.join() waits for subtasks to finish per the scope's policy; try-with-resources closes the scope before the callback finishes.
7. When call(...) ends, the REQUEST binding is restored.

The calls loadProfileSummary and loadOrderSummary in the example represent application query operations. Both subtasks return the same String type to match the common result type of StructuredTaskScope. The repositories are illustrative components that should be wired to the application's actual data-access layer.

### The order of opening the scope and binding matters

The task scope captures bindings when it is opened. Therefore, bind the context **before** calling StructuredTaskScope.open().

~~~java
ScopedValue.where(REQUEST, context).call(() -> {
    try (var scope = StructuredTaskScope.open()) {
        scope.fork(() -> useContext(REQUEST.get()));
        scope.join();
    }
    return null;
});
~~~

If you open the scope first and only bind a ScopedValue inside a nested callback, the new binding is not part of the already-opened scope's snapshot. Subtasks of that scope do not receive the new binding.

When fork is called, StructuredTaskScope also checks that the currently active bindings match those captured when the scope was opened. This check prevents a subtask from inheriting a binding that might be restored before the subtask finishes.

### Parent-child lifecycle keeps bindings valid

Structured concurrency requires subtasks to be managed within the parent task's scope. When closing the scope, the owning thread waits for the subtask threads to finish. Consequently, the ScopedValue.call(...) callback does not terminate and restore the binding while subtasks are still using the inherited binding.

A subtask can open another StructuredTaskScope. The bindings active on the subtask's thread at the moment the child scope opens continue to be captured and passed down to nested subtasks. This mechanism forms a structured execution tree.

## 5. Version status: ScopedValue is stable, StructuredTaskScope remains preview

The two APIs are frequently used together yet have different release statuses:

| Component | Status in JDK 26 | How to use |
|---|---|---|
| ScopedValue | Stable since JDK 25 (JEP 506) | Use directly, no --enable-preview needed |
| ScopedValue.Carrier | Stable since JDK 25 | Use directly with where, run, call |
| Virtual threads | Stable since JDK 21 (JEP 444) | Use directly with Thread.ofVirtual() or a virtual-thread executor |
| StructuredTaskScope | Sixth preview in JDK 26 (JEP 525) | Must enable preview at compile and run time |

StructuredTaskScope has gone through multiple preview rounds and its API may still change. When experimenting on JDK 26, enable preview for both source and runtime:

~~~shell
javac --release 26 --enable-preview -d out src/DashboardService.java
java --enable-preview -cp out app.Main
~~~

The preview flag applies to the code using StructuredTaskScope. Code using only ScopedValue and virtual threads does not need this flag.

If a project requires only stable APIs, you can continue using ScopedValue within the same thread or rebind values on directly created virtual threads. When automatic inheritance across a task tree is needed, wait for StructuredTaskScope to become a stable API or explicitly accept preview usage within experimental boundaries.

## 6. ScopedValue and ThreadLocal in applications using virtual threads

Both APIs let distant methods access context without adding parameters. However, they have different update models and lifecycles.

| Criterion | ScopedValue | ThreadLocal |
|---|---|---|
| Propagation | Binds a value within a dynamic scope | Assigns a value to a thread |
| Mutability | Binding is read-only within the established scope; supports rebinding in nested scopes | Any code with access can call set to mutate |
| Lifecycle | Automatically restored when the callback ends | Can persist until the thread ends or remove is called |
| Structured inheritance | StructuredTaskScope captures bindings and propagates to subtasks | ThreadLocal does not inherit by default; InheritableThreadLocal inherits on thread creation |
| Suitable purpose | Passing immutable context along a call flow | Mutable data tied to a thread or integrations requiring ThreadLocal |

With virtual threads, each task typically gets its own thread and thread counts can be very high. Thus, keeping context data alive longer than the task lifecycle via ThreadLocal increases the risk of unintended reference retention. ScopedValue bounds the lifetime of the binding to the callback and supports inheritance within structured task scopes.

This does not mean ThreadLocal is obsolete or needs wholesale replacement. ThreadLocal still has its own use cases, especially when libraries or frameworks require mutable thread-bound data. When the goal is strictly one-way context propagation such as request ID, tenant, or an established authenticated identity, ScopedValue is usually easier to control.

## 7. Bound data should be immutable or synchronized

ScopedValue gives the **binding** a clear scope, yet does not automatically make the bound object immutable. For instance, if you bind an ArrayList, code with access to the list can still modify its contents.

When the same binding is shared across multiple subtasks, use immutable objects or ensure all mutable accesses are properly synchronized.

~~~java
final class RequestContextHolder {
    record RequestContext(
            String requestId,
            String userId,
            String tenantId
    ) {}

    private static final ScopedValue<RequestContext> REQUEST =
            ScopedValue.newInstance();
}
~~~

A record is a good choice for a context consisting of multiple read-only fields. Components inside the record should also be immutable types; a record containing a mutable collection can still be mutated through that collection.

If multiple contextual values must be passed, group them into a record and bind a single ScopedValue. The API documentation also notes that ScopedValue is designed for a relatively small number of bindings; using a separate key for every field unnecessarily can reduce lookup cache efficiency.

### ScopedValue as a capability

A ScopedValue object also acts as a key to access data. Code must have access to the key object itself to call get() and read the value. Therefore, keys are usually declared private static final in the class or nest that needs them.

Do not expose keys more broadly than needed if unrelated components do not need to read the context. Key visibility is part of the security design.

## 8. Rebinding in nested scopes

An already-bound ScopedValue can be rebound for a nested dynamic scope. When the nested scope finishes, the old value is automatically restored.

~~~java
final class RebindingExample {
    private static final ScopedValue<String> USER =
            ScopedValue.newInstance();

    static void handleRequest() {
        ScopedValue.where(USER, "alice").run(() -> {
            System.out.println(USER.get()); // alice

            ScopedValue.where(USER, "service-account").run(() -> {
                System.out.println(USER.get()); // service-account
            });

            System.out.println(USER.get()); // alice
        });
    }
}
~~~

Rebinding is useful when a segment of work needs to run under a different context within a bounded scope, such as an internal service call requiring a technical identity. When the nested callback ends, the outer request's context is restored.

Do not use rebinding to hide long-lived business state changes. If a new value needs to outlive the callback or be recorded in a domain object, update business data via explicit APIs.

## 9. Common design pitfalls

- **Assuming every virtual thread automatically inherits bindings:** bindings do not automatically spread across all thread-creation patterns. Inheritance is supported in structured cases with StructuredTaskScope; directly created threads must rebind or receive data explicitly.
- **Opening StructuredTaskScope before binding:** the scope captures bindings at open time. Open the scope after binding context so subtasks receive the right snapshot.
- **Exiting the scope before subtasks finish:** use join and close the scope properly in structure. Never let the callback finish while subtasks are still reading the context.
- **Binding a mutable object and sharing it across multiple subtasks:** the binding does not protect object contents. Use immutable data or synchronize.
- **Creating too many individual ScopedValues:** group related data into a record and bind one key when appropriate.
- **Replacing every ThreadLocal with ScopedValue:** choose ScopedValue only when passing context by execution scope; mutable thread-bound cases may still need ThreadLocal.
- **Treating StructuredTaskScope as a stable API on JDK 26:** it is still preview. Enable preview deliberately and plan for API changes.

## 10. Implementation checklist

- [ ] Use JDK 25 or later for stable ScopedValue.
- [ ] Declare ScopedValue keys with minimal visibility, usually private static final.
- [ ] Bind using ScopedValue.where(...).run(...) or call(...).
- [ ] Use get, isBound, orElse, or orElseThrow according to the context contract.
- [ ] Choose an immutable or synchronized context object if shared across threads.
- [ ] Do not assume Thread.ofVirtual().start(...) automatically inherits bindings.
- [ ] If using StructuredTaskScope, open the scope after binding and call join within that scope.
- [ ] On JDK 26, enable preview solely for StructuredTaskScope and track JEP 525 changes.
- [ ] Test normal callback completion, thrown exceptions, and nested rebinding.
- [ ] Test multiple concurrent requests to verify contexts across threads do not leak or mix.

## References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506)
- [ScopedValue — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html)
- [ScopedValue.Carrier — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.Carrier.html)
- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525)
- [StructuredTaskScope — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Thread — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html)
- [Virtual Threads — Java SE 26 Core Libraries Guide](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html)
- [Thread-Local Variables — Java SE 26 Core Libraries Guide](https://docs.oracle.com/en/java/javase/26/core/thread-local-variables.html)
