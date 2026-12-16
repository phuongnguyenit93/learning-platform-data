# Avoiding Hidden Dependencies or Extended Data Lifetimes in Closures

A *higher-order function* can accept or return functions. When a function is created inside a scope containing surrounding variables and continues to use those values, it is commonly called a **closure**: the function's behavior bound together with **the environment it needs to run**.

In Java 8, lambdas and method references make writing closures convenient:

```java
static Predicate<Integer> greaterThan(int threshold) {
    return number -> number > threshold;
}

Predicate<Integer> aboveTen = greaterThan(10);
boolean accepted = aboveTen.test(12); // true
```

`threshold` is a parameter of `greaterThan`, yet the returned lambda can still use the value `10` after the factory method has finished. That capability supports configurable filters, currying, callbacks, and higher-order functions. However, **closures can also retain overly large objects or hidden dependencies for too long**, especially when stored in an event bus, cache, scheduler, `CompletableFuture`, singleton, or UI listener.

An easily overlooked example:

```java
static Consumer<Event> handlerFor(RequestContext request) {
    return event -> {
        if (event.requestId.equals(request.requestId)) {
            System.out.println(request.rawPayload.length);
        }
    };
}
```

`RequestContext` and `Event` are illustrative types. If the callback is registered on an application-lifetime event bus, it can retain **the entire `request`**, including a large payload, long after the HTTP request has finished. At the same time, reading request data inside the callback keeps those dependencies and data sensitivity **invisible in the `Consumer<Event>` signature**.

A better design when only the ID is needed:

```java
static Predicate<Event> forRequestId(String requestId) {
    return event -> requestId.equals(event.requestId);
}
```

The caller extracts an immutable `String` `requestId` within a short scope and creates the predicate. Large or sensitive details are not dependencies of this predicate.

This lesson belongs to the **Higher-Order Functions** chapter in the **FUNCTIONAL_PROGRAMMING** module. It connects **pure functions, immutable data, closures, composition, lazy evaluation, side effects, and Java design trade-offs**. The focus is not banning closures, but **deliberately clarifying what is captured, how long it lives, who manages releasing the callback, and whether results depend on mutable state**.

**Scope:** examples use Java 8+ unless noted otherwise. Java lambdas are not automatically pure functions; `final` or *effectively final* does not make the referenced object immutable. Examples mentioning garbage collection (GC) refer only to **reference reachability**, not predicting exactly when GC will reclaim memory. A complete Java 8 program at the end of the lesson demonstrates registering/cancelling listeners and testing lifetimes deterministically **without relying on `System.gc()`**.

## Learning Objectives

After this lesson, learners will be able to:

1. Define a closure and describe its captured environment from a Java lambda perspective.
2. Distinguish between an **effectively-final local variable value** and the **mutable state of a referenced object**.
3. Identify implicit capture of `this`, receivers of bound method references, collections, and request-scoped objects.
4. Point out **hidden dependencies** on clocks, global state, locales, repositories, environments, or side-effecting callbacks.
5. Explain when a closure is retained by a **long-lived object**, extending the reachability of captured data.
6. Distinguish **memory retention**, **memory leaks in terms of system behavior**, allocation, and reclaimable garbage.
7. Design functions with explicit dependencies, a pure core, and an imperative shell when appropriate.
8. Use immutable snapshot data to avoid observing unintended mutable state.
9. Design callback-registration APIs returning a **closeable subscription/token** to manage lifecycle.
10. Recognize issues with lazy `Stream`s, `Files.lines`, `CompletableFuture`, executors, and retaining objects across async boundaries.
11. Understand races, stale state, safe publication, and the possibility of callbacks executing multiple times.
12. Test closures using unit tests, lifecycle tracing, and heap-inspection tools without guessing GC timing.
13. Evaluate trade-offs between capturing dependencies in a closure and passing dependencies per call.
14. Apply a checklist to choose safe capture strategies in a real Java system.

## 1. A Closure Consists of Behavior and Its Required Environment

At the functional level:

\[
closure = function\ body + captured\ environment
\]

This is a **reasoning model**; it does not force every JVM to allocate exactly one heap object or one field per captured value. Compilers and runtimes are free to optimize the representation.

Example:

```java
static IntUnaryOperator add(int offset) {
    return x -> x + offset;
}

IntUnaryOperator plusFive = add(5);
int answer = plusFive.applyAsInt(7); // 12
```

The returned function uses the `offset` supplied when calling `add(5)`. Calling `plusFive.applyAsInt(7)` does not need to re-read an out-of-scope source local variable; the necessary captured value remains available to the function.

### What Problems Do Closures Solve?

- **Partial application:** fix part of the arguments and return a function accepting the rest.
- **Function factories:** construct filters/formatters from configuration.
- **Callbacks:** attach behavior to later-arriving events.
- **Composition:** combine transformations with an explicit context.
- **Deferred execution:** describe work now and execute it when needed.

Yet deferred execution raises a question: **how long is the environment retained, and can it change between two executions?**

## 2. Captured Local Variables: `final` and *Effectively Final*

Java 8 only allows lambdas to reference **captured local variables or parameters** when they are `final` or *effectively final*.

Valid:

```java
int minimum = 10; // Not reassigned after initialization.

Predicate<Integer> isBig =
    n -> n >= minimum;
```

Invalid:

```java
int minimum = 10;

Predicate<Integer> isBig = n -> n >= minimum;

minimum = 20; // Fails to compile: minimum is not effectively final.
```

`effectively final` means a variable **may omit the `final` keyword** yet is never reassigned under the language rules.

### Why Is This Restriction Useful?

It prevents scenarios where a lambda holds onto a stack local variable and outer code **reassigns that variable** after the lambda outlives its creating scope. However, this constraint checks only **local variable reassignment**, not **deep immutability of referenced objects**.

**Do not infer "all data inside a lambda is immutable" simply because the compiler accepts the lambda.**

## 3. Capturing a Reference Does Not Copy Object Contents

This snippet **compiles**:

```java
List<String> names = new ArrayList<>();
names.add("An");

Supplier<Integer> size = () -> names.size();

names.add("Bình");

System.out.println(size.get()); // 2
```

`names` is never **reassigned to a different reference**, so it is effectively final. Yet `ArrayList` is mutable. The lambda retains access to that same object, and `size.get()` observes the updated state.

Distinguish clearly:

| Concept | What Cannot Change | What Can Still Change |
| --- | --- | --- |
| `final List<String> names` | The `names` variable cannot be reassigned another reference | The contents of the List |
| `() -> names.size()` | The reference captured from the local may stay fixed | The return value of `size()` |
| `List.copyOf(...)` | Java 10+ API creating an unmodifiable list by contract | Mutable elements inside may still change |
| Defensive copy + Java 8 wrapper | List structure separated from source | Mutable elements if shared |
| Immutable value object | Observable state of the value object | Depends on deep design / ownership |

**A lambda of type `Supplier<Integer>` does not promise that `get()` always returns the same number.** The signature describes only the return type, not purity, freshness, or data ownership.

## 4. Capturing a Value Snapshot vs. Capturing a Live Reference

To capture **the size at closure creation time**:

```java
List<String> names = new ArrayList<>();
names.add("An");

final int sizeAtCreation = names.size();

Supplier<Integer> stableSize = () -> sizeAtCreation;

names.add("Bình");

System.out.println(stableSize.get()); // 1
```

To get a size that **updates with the source**:

```java
Supplier<Integer> liveSize = names::size;

// After adding Bình, liveSize.get() = 2.
```

Two distinct designs:

```text
Snapshot:
  value = read(source) at creation time
  closure -> value

Live:
  closure -> source -> read(source) at invocation time
```

**Neither is universally better.** Use a snapshot when a rule needs the same data across runs; use live access when policy requires reading current values and synchronization/lifecycle are managed accordingly.

### Watch Out for Shallow Snapshots

```java
List<Order> snapshot = Collections.unmodifiableList(
    new ArrayList<>(orders)
);
```

The List structure cannot be modified through the wrapper, yet if `Order` is mutable, elements can still change. To guarantee a pure function over a snapshot, **nested components must also be stable by contract**.

## 5. How Can Closures Hide Dependencies?

Consider:

```java
static Predicate<Order> readyToShip() {
    return order ->
        order.deadline().isAfter(Instant.now())
        && GlobalSettings.shippingEnabled();
}
```

`Order` and `GlobalSettings` are illustrative types. The signature shows only `Predicate<Order>`, yet the result depends on:

- When `Instant.now()` is read.
- Mutable global state `GlobalSettings`.
- `Order` state if mutable.
- Potentially even side effects or errors from invoked methods.

Two calls with the same `order` can return different results; a predicate is **not pure** merely because it is written as a lambda.

A design with clearer dependencies:

```java
static boolean readyToShip(
    Order order,
    Instant now,
    ShippingPolicy policy
) {
    return policy.enabled()
        && order.deadline().isAfter(now);
}
```

Here `ShippingPolicy` is assumed to be an **immutable value object**. The shell obtains clock and config at an explicit point:

```java
Instant now = clock.instant();
ShippingPolicy policy = policySnapshot;

boolean ready = readyToShip(order, now, policy);
```

**When dependencies are named in the signature**, tests and code reviews can far more easily determine what reproduces a result.

## 6. Capture Does Not Mean Hidden Dependency in Every Case

A function factory:

```java
static Predicate<Integer> atLeast(int minimum) {
    return value -> value >= minimum;
}
```

has an explicit `minimum` dependency at **function creation time**. When the caller writes:

```java
Predicate<Integer> adultAge = atLeast(18);
```

the predicate's meaning can be completely clear and pure. There is no need to pass `minimum` on every call just to obey a dogma of "never capture."

Compare the designs:

| Approach | Where Dependency Is Supplied | When Appropriate |
| --- | --- | --- |
| `atLeast(18).test(age)` | At closure creation | Configuration fixed for the closure's lifetime |
| `atLeast(age, minimum)` | On every call | Rule varies by input or invocation |
| `this.settings.minimumAge()` | Through receiver state | Needs live policy; must be documented clearly |
| `GlobalSettings.minimumAge()` | Hidden in globals | Hard to test/control; generally avoid |

**What to avoid is an important dependency that readers cannot see or that lacks a lifecycle owner**, not lambda syntax itself.

## 7. Capturing `this`: One Reference Can Pull an Entire Object Graph

Inside an instance method:

```java
final class Controller {
    private final LargeCache cache;
    private final EventBus bus;

    Controller(LargeCache cache, EventBus bus) {
        this.cache = Objects.requireNonNull(cache);
        this.bus = Objects.requireNonNull(bus);
    }

    void register() {
        bus.subscribe(event -> handle(event));
    }

    void handle(Event event) {
        // handle...
    }
}
```

This is an illustrative example with hypothetical types. The lambda calls `handle(event)` on the current instance, meaning it has a **dependency on `this`**, even though `this` is not written explicitly.

If `bus` is long-lived and retains listeners, the reference chain may look like:

```text
EventBus -> listener -> Controller (this) -> LargeCache
```

A `Controller` whose request ended or whose view closed remains **potentially reachable** through the listener. Cache data can remain retained along with it.

### `this` in Lambdas vs. Anonymous Classes

In a Java lambda:

```java
Runnable task = () -> System.out.println(this);
```

`this` refers to the enclosing class instance. In an anonymous inner class, `this` refers to the **anonymous class instance** (`OuterClass.this` is used to reach the outer instance). That difference matters when checking what code is captured.

### Refactoring to Avoid Retaining Unnecessary Receivers

If the callback only needs an ID:

```java
String controllerId = this.controllerId;

bus.subscribe(event -> controllerId.equals(event.controllerId()));
```

The callback no longer accesses fields or methods on `this`, so this design **does not require capturing the receiver** like the earlier example. Yet you still must **unsubscribe the listener** if the event bus holds callbacks; capturing less data does not replace lifecycle management.

## 8. Bound Method References Can Also Retain Receivers

A method reference:

```java
Consumer<Event> callback = controller::handle;
```

is a **bound receiver reference**: the callback is bound to `controller`. If a registry retains the callback, it can retain the receiver and everything the receiver references.

Distinguish:

```java
controller::handle
```

from an unbound instance method reference such as:

```java
BiConsumer<Controller, Event> callback = Controller::handle;
```

In this example, `handle(Event)` is an instance method; with the unbound reference, **the `Controller` receiver is supplied at call time**:

```java
callback.accept(controller, event);
```

No specific receiver is bound into the callback at creation time, though the caller still must manage `controller`'s lifetime.

| Expression | Bound at Creation | Supplied at Invocation |
| --- | --- | --- |
| `controller::handle` | `controller` | `Event` |
| `Controller::handle` | No fixed controller instance | `Controller`, `Event` |
| `event -> controller.handle(event)` | Reference to `controller` | `Event` |
| `event -> staticHandle(id, event)` | `id` and required data | `Event` |

Do not assume switching from a lambda to a method reference solves retention automatically. **The resulting dependency shape is what must be inspected.**

## 9. Object Retention Paths: Viewing from GC Roots

A simplified model:

```mermaid
flowchart LR
    R["GC root / singleton"] --> B["EventBus or Scheduler"]
    B --> L["Closure / Callback"]
    L --> C["RequestContext"]
    C --> P["Large payload"]
    C --> T["Other dependent objects"]
```

When an object **remains reachable from a GC root**, the GC cannot reclaim it as unreachable garbage. If a callback is stored long-term, it can keep reference paths to requests or payloads **alive past their business scope**.

Places that commonly retain callbacks:

- Listener registries or event buses.
- `ScheduledExecutorService` and uncancelled tasks.
- `CompletableFuture` or continuation chains still reachable.
- Caches storing functions, suppliers, or computed results.
- UI components / event handlers.
- Retry queues, timers, async dispatchers.
- A singleton holding a `Predicate`, `Function`, or `Consumer` with captured state.

**Not every capture is a memory leak.** A long-lived closure serving long-lived configuration can be entirely valid. The problem arises when **data is kept past its intended lifetime**, without bounds or release points, or grows unchecked.

## 10. Distinguishing Retention, Allocation, and Memory Leaks

**Allocation** is creating objects. **Retention** is objects remaining reachable and kept in memory. A **memory leak from the standpoint of a memory-managed application** is typically unintended retention causing memory no longer needed for useful work to remain unreclaimable through reference paths.

Three scenarios:

```text
A. Creating 1,000 short-lived lambdas without storing them:
   Causes allocation, yet objects quickly become unreachable.

B. A legitimate listener living as long as the application:
   Long-term retention, not necessarily a leak.

C. Every HTTP request adds a listener to a singleton,
   never unsubscribes, and the listener captures the request payload:
   Retention grows per request — a clear leak risk.
```

Do not diagnose a leak solely because the heap contains lambda objects. You must know **who holds the callback, why, whether it grows with load, and when the callback is released**.

### Questions to Ask in Code Review

1. Who creates the callback?
2. Who stores the callback?
3. Who has authority to stop receiving events?
4. Is there an unsubscribe subscription/token?
5. What is the callback capturing, directly or through a receiver?
6. Do captured objects contain large or sensitive object graphs?
7. If a task is cancelled, do all places holding the callback release it properly?

## 11. Closure Lifetimes Need Not Match Local Variable Scopes

A method:

```java
static Supplier<Integer> makeSupplier(List<String> values) {
    return () -> values.size();
}
```

returns, yet the `Supplier` can still be held by the caller:

```java
Supplier<Integer> supplier = makeSupplier(largeList);
```

Do not assume that because `values` went "out of scope," the List object is automatically reclaimed. **Lexical scope in source code and runtime object reachability are different concepts.**

Conversely, do not assume the JVM always allocates a heap closure object or keeps one field per variable. Compilers and JITs may optimize representations; reason in terms of **the callback's ability to access that data**.

### A Minimal Expression Clarifies Responsibility

```java
int count = largeList.size();
Supplier<Integer> supplier = () -> count;
```

If only **the size at creation time** is needed, the callback does not need access to the large List. That is an intentional semantic change from *live count* to *snapshot count*; apply it only when it matches the contract.

## 12. Retained Object Graphs Can Exceed a Single Captured Variable

Suppose a request holds:

```text
RequestContext
    -> UserProfile
    -> avatar bytes
    -> attachments
    -> previousOrders
    -> logger
    -> session
```

Even if the lambda only writes:

```java
event -> request.userProfile().id().equals(event.userId())
```

it may need to hold `request` to traverse that chain. The fix is not "copy everything," but **selecting the minimal data needed when the callback runs**:

```java
String userId = request.userProfile().id();

Predicate<Event> isForUser =
    event -> userId.equals(event.userId());
```

If that `String` ID has privacy rules of its own, you still must review where IDs may be stored and logged. Using an ID smaller than a payload does not automatically ensure privacy compliance, yet it makes dependencies and retention easier to control.

**Measure actual retained size when in doubt:** reference paths from roots, objects retained through listeners, and growth over time matter far more than the shallow size of a lambda itself.

## 13. Listener Registries: What Does Outliving a Request Mean?

An event bus can be a singleton or application-scoped service. Registering a callback:

```java
eventBus.subscribe(event -> {
    if (event.id().equals(request.id())) {
        process(event, request);
    }
});
```

inside each HTTP request can allocate **a new listener** with no visible unsubscription path. If the event bus stores every callback, the listener list grows with request count, and each callback can retain `request`.

Visualize it:

```text
Request 1 -> creates listener A -> EventBus holds A
Request 2 -> creates listener B -> EventBus holds B
Request 3 -> creates listener C -> EventBus holds C

After request finishes:
  HTTP stack no longer holds the request.
  EventBus may still hold the listener,
  and the listener keeps holding the corresponding request context.
```

This signals **cumulative retention**. Check real requirements: does the listener need to outlive the request? Is listener count bounded? Does the event bus automatically remove one-shot listeners? If not, this design carries a memory leak risk.

### Ownership Rule

Code that **registers** a callback needs a way to **determine who cancels** that callback.

An API with clear responsibility:

```java
Subscription subscription =
    eventBus.subscribe(listener);

try {
    doWork();
} finally {
    subscription.close();
}
```

`Subscription` is an illustrative abstraction. Implementation must also handle exceptions and still-running async work. In the complete program in Section 26, `Subscription` implements `AutoCloseable` to support `try-with-resources`.

## 14. Subscriptions/Tokens: Making Lifecycle Part of the API

Instead of an API returning `void`:

```java
void subscribe(Consumer<Event> callback);
```

prefer:

```java
Subscription subscribe(Consumer<Event> callback);
```

`Subscription` can make `close()` **idempotent**:

```text
subscribe:
  Registers the callback in the registry.

First close:
  Removes the callback from the registry.

Subsequent close calls:
  Do nothing further.
```

Example:

```java
try (Subscription s = bus.subscribe(listener)) {
    bus.publish(event);
}
// Subsequent events are no longer delivered to this listener.
```

The final comment holds when the bus guarantees unregistration **once `close` completes** and no already-started dispatch retains a snapshot of the callback. In multithreaded systems, **unsubscribing does not necessarily abort an in-flight callback execution**; thread safety and cancellation must be specified separately.

### Where Is the Subscription Stored?

Do not create a subscription and **discard the reference**:

```java
bus.subscribe(listener); // If held only by the bus, who closes it?
```

When an API returns a token, the module/component owning the listener must hold the token until the end of its own lifecycle. Under DI, the token's lifecycle should match the request, view, session, or service scope as intended.

An application-lifetime listener can be a valid design; just make explicit that **it does not capture short-lived request data**.

## 15. Closure Factories: Encapsulating Dependencies Deliberately

Suppose a pricing rule requires a discount rate fixed per policy version:

```java
static LongUnaryOperator discountWithRate(
    int rateBasisPoints
) {
    if (rateBasisPoints < 0 || rateBasisPoints > 10_000) {
        throw new IllegalArgumentException("Invalid rate");
    }

    return subtotalCents ->
        subtotalCents -
            (subtotalCents * rateBasisPoints) / 10_000;
}
```

This snippet illustrates capturing an `int`. However, **`subtotalCents * rateBasisPoints` can overflow `long`**, so this is not complete production monetary logic; proper arithmetic policies and range checks are needed.

The design point is: `rateBasisPoints` is supplied **at function creation time**, rather than secretly reading a mutable global rate on every invocation.

```java
LongUnaryOperator promo10 =
    discountWithRate(1_000);
```

The `promo10` function is a **10% policy snapshot**. If the business wants rates to vary daily, the caller must decide when to build a new function or pass the rate into each calculation.

### The Returned Function's Signature Does Not Reveal All Dependencies

`LongUnaryOperator` takes only a `long` at invocation time. To make the fixed rate obvious to readers, factory naming, documentation, and an explicit `DiscountPolicy` type often communicate better than storing an anonymous function.

A clear API expresses:

```text
createDiscountPolicy(rate, version) -> DiscountPolicy
quote(order, discountPolicy) -> Quote
```

There is no reason to turn every parameter into global state or hidden capture simply because closures allow it.

## 16. Passing Dependencies Explicitly: Pure Core, Imperative Shell

A typical flow:

```mermaid
flowchart TD
    A["HTTP / Job / UI"] --> B["Shell: read clock, DB, config"]
    B --> C["Snapshot input, policy, now"]
    C --> D["Pure core: compute decision"]
    D --> E["Decision / Result / Events"]
    E --> F["Shell: write DB, log, send response"]
```

Example decision function:

```java
static boolean shouldExpire(
    Instant deadline,
    Instant now,
    boolean expirationEnabled
) {
    return expirationEnabled
        && !now.isBefore(deadline);
}
```

Caller:

```java
Instant now = clock.instant();
boolean enabled = configSnapshot.expirationEnabled();

boolean expire =
    shouldExpire(deadline, now, enabled);
```

`clock` and `configSnapshot` are shell dependencies; the core receives plain values.

This separation helps with:

- **Reproducibility:** identical deadline/now/enabled yield identical decisions.
- **Testability:** no need to swap clocks or global singletons.
- **Reviewability:** readers can see where read-time policies reside.
- **Lifecycle management:** the core never holds `Clock`, repositories, or request-scoped objects longer than needed.

### Not Every Dependency Can Become a Simple Snapshot

If a decision requires **the latest state** from a database, locked transactions, or commit-time permission checks, taking an early snapshot can alter semantics. Separating the core remains useful, yet the shell must handle freshness, isolation, and concurrency.

**The goal is making dependencies and observation timing explicit**, not replacing all live data with stale data.

## 17. When Is Dependency Injection Better Than Direct Capture?

A service class:

```java
final class QuoteService {
    private final PriceRepository repository;
    private final Clock clock;

    QuoteService(
        PriceRepository repository,
        Clock clock
    ) {
        this.repository =
            Objects.requireNonNull(repository);
        this.clock = Objects.requireNonNull(clock);
    }

    Quote quote(OrderRequest request) {
        // Shell coordinates reading data and time.
        // Core receives snapshots to compute Quote.
        throw new UnsupportedOperationException(
            "Illustrative boundary"
        );
    }
}
```

This illustrates **constructor injection** with hypothetical domain types. DI does not make methods pure by itself: the class still holds a repository and clock, and I/O can occur. However, DI makes **the service's dependencies visible in its constructor**, with lifetimes tied to the service's scope.

Compare:

```java
Function<OrderRequest, Quote> f =
    request -> globalRepository.calculate(request);
```

The signature hides which repository and dependencies exist; tests must manipulate globals or environment setup. Configuring via constructors or passing dependencies into factories is generally easier to verify.

### Do Not Turn Request-Scoped Objects into Singleton Dependencies

If a singleton service holds a `RequestContext` directly, it can retain user data beyond the intended duration. Use scoped interfaces/providers managed by the DI container, or pass required values per call; **never assume capturing a request inside a singleton is safe**.

Rule of thumb: **a dependency's lifetime must be compatible with the lifetime of whatever retains it**.

## 18. Capturing `this` in UI/Event Handlers

Example view:

```java
final class Screen {
    private final byte[] imageBuffer;
    private final EventSource source;

    Screen(byte[] imageBuffer, EventSource source) {
        this.imageBuffer = Objects.requireNonNull(imageBuffer);
        this.source = Objects.requireNonNull(source);
    }

    void onOpen() {
        source.addListener(event -> repaint(event));
    }
}
```

If `source` is global and never removes listeners, the callback can retain `Screen`, along with `imageBuffer`, after the screen has closed. This is a classic **lifecycle leak** pattern.

Options:

1. `onOpen` creates a subscription; `onClose` cancels it.
2. Capture only minimal data if the callback does not actually need the view.
3. Coordinate event/operation handling in a service with an appropriate lifecycle.
4. Use weak listeners **only when the framework defines a clear contract** and behavior is unaffected.
5. If updates are only valid while open, ensure callbacks stop firing or no longer mutate the view after closing, per API rules.

### `WeakReference` Is No Silver Bullet

A callback holding only `WeakReference<Screen>` avoids strongly retaining `Screen`. Yet if the system **requires callbacks to process events reliably**, the weakly referenced object can disappear unexpectedly; meanwhile, the callback wrapper itself may stay in the registry unless explicitly removed.

An explicit lifetime mechanism (`Subscription.close`) is usually easier to audit than **relying purely on GC timing**.

## 19. Large Request Contexts Are Easily Retained Through Futures

In an async application:

```java
CompletableFuture<Report> future =
    CompletableFuture.supplyAsync(() ->
        buildReport(requestContext)
    );
```

This is pseudocode with `Report`, `buildReport`, and `requestContext` left undefined. The lambda needs `requestContext`, and the task or continuation may sit in a queue or future until executed, completed, and released by the library.

If the request holds large `byte[]` buffers or session links, the callback can **extend the reachability** of the entire object graph. Similarly, chaining:

```java
future.thenApply(report ->
    enrich(report, requestContext)
);
```

can bind a continuation to the request context past the HTTP call's completion.

A cleaner approach when only an ID and snapshot are needed:

```java
String requestId = requestContext.id();
ImmutableReportInput input =
    copyAllowedInput(requestContext);

CompletableFuture<Report> future =
    CompletableFuture.supplyAsync(() ->
        buildReport(input, requestId)
    );
```

`ImmutableReportInput` and `copyAllowedInput` are illustrative types/helpers; designers must **select only the data permitted across the async boundary**, rather than blindly copying sensitive fields.

### Cancellation Does Not Mean Immediate Release

`future.cancel(true)` must not be interpreted as **guaranteeing the running task stops immediately and drops all references**. In `CompletableFuture`, cancellation is a special form of completion; an already-started background task has no guarantee of being interrupted simply because `mayInterruptIfRunning=true`. Manage executors, timeouts, cancellation tokens, or cooperative stopping according to the specific API.

## 20. Closures and Resource Ownership

A dangerous mistake is not merely retaining data too long, but **retaining access to an already-closed resource**.

Example:

```java
Supplier<String> reader;

try (BufferedReader br =
         Files.newBufferedReader(path)) {
    reader = () -> br.readLine(); // Does not compile:
                                  // readLine() throws IOException.
}

String line = reader.get();
```

This fails to compile because `Supplier.get()` does not declare `throws IOException`; even if checked exceptions were caught and wrapped, returning a supplier out of `try-with-resources` is still wrong in lifetime: **the reader closes** before invocation.

An exception-wrapping version with the same lifetime bug:

```java
Supplier<String> reader;

try (BufferedReader br =
         Files.newBufferedReader(path)) {
    reader = () -> {
        try {
            return br.readLine();
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    };
}

// Using reader afterward can fail because br is closed.
```

Solution: **consume the resource within the owning scope**, or materialize a permitted snapshot:

```java
List<String> lines;
try (BufferedReader br =
         Files.newBufferedReader(path)) {
    lines = br.lines().collect(Collectors.toList());
}

List<String> snapshot = Collections.unmodifiableList(
    new ArrayList<>(lines)
);
```

`BufferedReader.lines()` is a lazy Stream; the terminal `collect` runs **inside** the scope, and `snapshot` holds materialized data. When outputs are large, materializing everything may be unsuitable; design a streaming API with explicit ownership and closing instead.

## 21. `Files.lines` and Lazy Streams: Evaluation Time Boundaries

In Java:

```java
Stream<String> stream =
    Files.lines(path, StandardCharsets.UTF_8);
```

This Stream is backed by a resource that must be closed. A pipeline:

```java
Stream<Integer> numbers = stream
    .map(String::trim)
    .map(Integer::parseInt);
```

does not read or parse the full input until a terminal operation runs. If you return the Stream to a caller, the caller must know **who is responsible for closing it**.

Safe pattern when computing immediately:

```java
List<Integer> numbers;
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    numbers = lines
        .map(String::trim)
        .map(Integer::parseInt)
        .collect(Collectors.toList());
}
```

With invalid input, `Integer.parseInt` throws **when the terminal runs**, not when constructing the lambda. `try-with-resources` ensures the file still closes even on failure.

### Pipeline Closures Can Retain More Than Just Files

Example:

```java
BigLookupTable table = ...;

Stream<Result> results = source.stream()
    .map(item -> transform(item, table));
```

A long-retained pipeline keeps `table` alive via the captured mapper even before running. `Result`, `BigLookupTable`, and `transform` are illustrative types.

This highlights how **lazy evaluation shifts both when dependencies run and how long they live**: always check where pipelines are stored, when terminal operations execute, and who owns resources/memory.

## 22. Schedulers and Repeating Callbacks: Lifetimes Can Be Unbounded

A scheduled task:

```java
ScheduledFuture<?> task =
    scheduler.scheduleAtFixedRate(
        () -> refreshDashboard(dashboard),
        0,
        5,
        TimeUnit.SECONDS
    );
```

`refreshDashboard` and `dashboard` are illustrative components. The lambda references `dashboard`, and the scheduler retains the recurring task. If the screen closes without stopping the task, `dashboard` and its internal objects stay reachable.

How to manage it:

```java
task.cancel(false);
```

when the screen becomes inactive. `cancel(false)` attempts to cancel future unstarted runs without **immediately interrupting an in-progress execution**. If a component created its own scheduler, establish shutdown ownership; if the scheduler is shared infrastructure, components usually cancel only their own tasks **without shutting down the shared executor**.

### `ScheduledThreadPoolExecutor` and Retention of Cancelled Tasks

Some executors keep cancelled tasks in the queue until dequeued or purged depending on policy. In the JDK, `ScheduledThreadPoolExecutor.setRemoveOnCancelPolicy(true)` requests **removing cancelled tasks from the queue upon cancellation**, reducing retention of long-delayed cancelled tasks.

Do not generalize that calling `cancel` always releases a callback immediately: application references, executor queues, running tasks, and internal mechanics all play a role.

### Retries and Self-Rescheduling Tasks

If a callback catches an error and reschedules itself, you must establish:

- Maximum retry count.
- Backoff and timeouts.
- Cancellation paths.
- Queue bounds.
- Idempotency when I/O is involved.
- Avoiding capturing entire requests inside retries that live for hours.

**A closure with correct logic but an unbounded lifetime can still cause production incidents.**

## 23. Concurrency: Captured References Can Point to Mutating Objects

Example:

```java
List<Integer> shared = new ArrayList<>();

Runnable task = () -> {
    for (Integer n : shared) {
        process(n);
    }
};
```

`process` is a hypothetical helper. If another thread mutates `shared` while the task iterates, behavior can break, drop elements, or throw `ConcurrentModificationException` depending on structure and interleaving. That exception **is not guaranteed** on every race; it is not a thread-safety mechanism.

An effectively-final captured local reference **creates no happens-before guarantee for subsequent mutations**.

### Isolating State with Snapshots

```java
List<Integer> snapshot =
    Collections.unmodifiableList(
        new ArrayList<>(shared)
    );

Runnable task = () -> {
    for (Integer n : snapshot) {
        process(n);
    }
};
```

This creates a structural snapshot; with immutable `Integer` elements, the data is far safer to pass to tasks. Yet **the moment of copying** must itself be synchronized if the source is mutated concurrently; copying an actively mutating `ArrayList` is not automatically safe.

### `AtomicInteger` Differs from a Pure Function

```java
AtomicInteger counter = new AtomicInteger();

Runnable task = () -> counter.incrementAndGet();
```

This makes **individual operations atomic** on the counter, yet the closure still **has side effects**, and results depend on execution counts and scheduling order.

An atomic accumulator also fails to ensure complex multi-field invariants: updating `balance` and `version` separately still requires a consistency contract across the pair.

## 24. Captured Snapshots vs. Live Receiver Fields

On an instance:

```java
final class SettingsHolder {
    private volatile int threshold = 10;

    IntPredicate snapshotPredicate() {
        final int snapshot = threshold;
        return value -> value >= snapshot;
    }

    IntPredicate livePredicate() {
        return value -> value >= this.threshold;
    }

    void setThreshold(int value) {
        threshold = value;
    }
}
```

The two predicates have different semantics:

```text
snapshotPredicate():
  Reads threshold once when creating the lambda.
  Future calls use the same captured number.

livePredicate():
  Retains this and reads threshold on every call.
  If threshold changes, results can change.
```

`volatile` in the example enforces Java Memory Model visibility guarantees for `threshold`, yet **does not make `livePredicate` pure** and does not solve multi-field invariants.

### Risk of Stale Policies

Retaining a snapshot too long can apply an **outdated policy** after configuration updates. That is right if a batch must stick to one policy version throughout, or wrong if immediate updates are promised.

Design practice: name them clearly as **`snapshotPolicy`** vs. **`livePolicy`** or pass explicit policy versions, and bound cache/callback lifetimes to freshness rules.

## 25. Logging, Security, and Sensitive Data in Closures

A listener holding an entire `RequestContext` can keep customer data alive longer than processing requires. Even without heap pressure, callbacks can **accidentally log sensitive details**:

```java
bus.subscribe(event ->
    logger.debug("request={}", requestContext)
);
```

This is an anti-pattern using illustrative types. Context `toString()` output can contain tokens, emails, addresses, payloads, or private fields.

A cleaner alternative:

```java
final String correlationId =
    requestContext.correlationId();

bus.subscribe(event ->
    logger.debug(
        "eventType={}, correlationId={}",
        event.type(),
        correlationId
    )
);
```

Even **correlation IDs need storage and access policies** — they are not automatically harmless. Still check whether the callback needs to live until that event fires and unsubscribe afterward.

### Audit Callbacks Should Not Rely Implicitly on Lazy Streams

```java
long count = events.stream()
    .map(e -> {
        audit.record(e); // Side effect
        return e;
    })
    .count();
```

For certain pipelines and sources, Streams can optimize `count()` **without running the mapper** when the size is already known. Consequently, mappers or `peek` must never serve as mandatory audit triggers.

If auditing must happen reliably, use an **explicit orchestration shell** with defined ordering and error handling. Lambdas do not grant exactly-once guarantees.

## 26. Self-Contained Java 8 Program: Managing Closures and Listener Lifetimes Properly

The program below integrates three lessons:

1. **Minimal capture**: the handler uses a `String` request ID rather than retaining the full request payload.
2. **Owned registration**: `subscribe` returns a closeable `Subscription`; `try-with-resources` unsubscribes even when the block throws.
3. **Distinguishing snapshot vs. live closures**: one predicate captures the threshold at creation, while the other reads it via `this` on each invocation.

It avoids `System.gc()`, `WeakReference`, or heap-reclamation timing to claim leaks. Tests **count registered listeners and processed events**, which are deterministically verifiable behaviors.

Save the complete program as `ClosureLifetimeDemo.java` and run on JDK 8+:

```text
javac ClosureLifetimeDemo.java
java ClosureLifetimeDemo
```

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import java.util.function.IntPredicate;
import java.util.function.Predicate;
import java.util.function.Supplier;

public final class ClosureLifetimeDemo {

    // Input is a value object with no setters.
    static final class Event {
        final String requestId;
        final int amountCents;

        Event(String requestId, int amountCents) {
            this.requestId = Objects.requireNonNull(
                requestId, "requestId"
            );
            this.amountCents = amountCents;
        }
    }

    // Simulates a request holding a large payload.
    // Byte array is mutable; do not pass the entire request
    // into a long-lived callback.
    static final class RequestContext {
        final String requestId;
        final byte[] rawPayload;

        RequestContext(String requestId, byte[] payload) {
            this.requestId = Objects.requireNonNull(
                requestId, "requestId"
            );
            this.rawPayload = Objects.requireNonNull(
                payload, "payload"
            );
        }
    }

    // Single-threaded demo; not a multithreaded event bus.
    static final class EventBus {
        private final List<Consumer<Event>> listeners =
            new ArrayList<>();

        Subscription subscribe(Consumer<Event> listener) {
            Objects.requireNonNull(listener, "listener");
            listeners.add(listener);
            return new Subscription(this, listener);
        }

        void unsubscribe(Consumer<Event> listener) {
            // Compare reference identity to remove the exact
            // registered callback, avoiding confusing two distinct ones.
            for (int i = 0; i < listeners.size(); i++) {
                if (listeners.get(i) == listener) {
                    listeners.remove(i);
                    return;
                }
            }
        }

        void publish(Event event) {
            Objects.requireNonNull(event, "event");
            // Copy subscription list so callbacks can close
            // safely during sequential dispatch.
            List<Consumer<Event>> current =
                new ArrayList<>(listeners);

            for (Consumer<Event> listener : current) {
                listener.accept(event);
            }
        }

        int subscriberCount() {
            return listeners.size();
        }
    }

    // Unsubscription token; repeated close() is safe.
    static final class Subscription implements AutoCloseable {
        private EventBus owner;
        private Consumer<Event> listener;
        private boolean closed;

        Subscription(
            EventBus owner,
            Consumer<Event> listener
        ) {
            this.owner = Objects.requireNonNull(owner);
            this.listener = Objects.requireNonNull(listener);
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            closed = true;

            EventBus oldOwner = owner;
            Consumer<Event> oldListener = listener;

            // Drop references so closed token does not keep
            // bus and callback alive longer than needed.
            owner = null;
            listener = null;

            oldOwner.unsubscribe(oldListener);
        }
    }

    static Predicate<Event> forRequest(
        String expectedRequestId
    ) {
        String id = Objects.requireNonNull(
            expectedRequestId,
            "expectedRequestId"
        );
        return event -> id.equals(event.requestId);
    }

    static Predicate<Event> amountAtLeast(int minimum) {
        return event -> event.amountCents >= minimum;
    }

    // Pure function receiving all decision inputs.
    static boolean shouldProcess(
        Event event,
        String requestId,
        int minimumAmountCents
    ) {
        return requestId.equals(event.requestId)
            && event.amountCents >= minimumAmountCents;
    }

    static final class ThresholdSettings {
        // Volatile to illustrate single-field visibility.
        private volatile int minimum;

        ThresholdSettings(int minimum) {
            this.minimum = minimum;
        }

        // Captures value read when predicate is created.
        IntPredicate snapshotPredicate() {
            final int atCreation = minimum;
            return value -> value >= atCreation;
        }

        // Captures this; reads field when predicate is called.
        IntPredicate livePredicate() {
            return value -> value >= this.minimum;
        }

        void changeMinimum(int newMinimum) {
            minimum = newMinimum;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        EventBus bus = new EventBus();

        // Simulate request payload: we do not want a long-lived
        // listener retaining the entire request.
        RequestContext request = new RequestContext(
            "REQ-42",
            new byte[64 * 1024]
        );

        // Extract minimal data.
        final String requestId = request.requestId;
        final int minimumAmount = 100;

        // Two pure factories creating predicates with
        // explicit dependencies at configuration time.
        Predicate<Event> forThisRequest =
            forRequest(requestId)
                .and(amountAtLeast(minimumAmount));

        AtomicInteger processed = new AtomicInteger();

        // Short-lived listener with cancellation token.
        try (Subscription subscription =
                 bus.subscribe(event -> {
                     if (forThisRequest.test(event)) {
                         // Side effect strictly for demo/test.
                         processed.incrementAndGet();
                     }
                 })) {

            check(bus.subscriberCount() == 1,
                "Expected one registered listener");

            bus.publish(new Event("REQ-42", 150));
            bus.publish(new Event("OTHER", 150));
            bus.publish(new Event("REQ-42", 50));

            check(processed.get() == 1,
                "Only one event should match");

            check(shouldProcess(
                new Event("REQ-42", 150),
                requestId,
                minimumAmount
            ), "Explicit pure decision disagreed");
        }

        // After try-with-resources exits,
        // the bus no longer retains the callback.
        check(bus.subscriberCount() == 0,
            "Subscription was not released");

        bus.publish(new Event("REQ-42", 200));
        check(processed.get() == 1,
            "Closed listener must not receive new events");

        // Live reference capture vs. snapshot capture.
        List<String> names =
            new ArrayList<>(Arrays.asList("An"));

        Supplier<Integer> liveSize = names::size;
        final int snapshotSize = names.size();
        Supplier<Integer> stableSize = () -> snapshotSize;

        names.add("Bình");

        check(liveSize.get() == 2,
            "Live supplier must see mutation");
        check(stableSize.get() == 1,
            "Snapshot supplier must remain stable");

        ThresholdSettings settings =
            new ThresholdSettings(10);

        IntPredicate snapshotThreshold =
            settings.snapshotPredicate();
        IntPredicate liveThreshold =
            settings.livePredicate();

        settings.changeMinimum(20);

        check(snapshotThreshold.test(15),
            "Snapshot should use old minimum 10");
        check(!liveThreshold.test(15),
            "Live should use new minimum 20");

        // request stays a local variable in main,
        // yet the listener does not capture the request object.
        check(request.rawPayload.length == 64 * 1024,
            "Unexpected request payload size");

        System.out.println("Listener count: "
            + bus.subscriberCount());
        System.out.println("Processed: "
            + processed.get());
        System.out.println("Live size: "
            + liveSize.get());
        System.out.println("Snapshot size: "
            + stableSize.get());
        System.out.println(
            "Closure lifetime checks passed"
        );
    }
}
```

Expected output:

```text
Listener count: 0
Processed: 1
Live size: 2
Snapshot size: 1
Closure lifetime checks passed
```

### What the Program Actually Proves

- Once `Subscription.close()` completes, the registry **no longer contains** the listener in this single-threaded bus.
- Events published after closing do not increment `processed`.
- `snapshotThreshold` and `liveThreshold` intentionally observe different policies after an update.
- A supplier holding a mutable `List` observes new data; a supplier holding a captured integer does not change.
- The event-filtering predicate receives its ID and minimum threshold dependencies **through explicit factories**.

### What the Program Does Not Prove

- It does not prove when GC reclaims the entire object graph.
- It does not test latency, heap size, or any specific garbage collector.
- It does not prove the bus is thread-safe; it is explicitly marked **single-threaded**.
- It does not automatically guarantee in-flight callbacks on a multithreaded bus stop immediately on close.
- It does not prove security compliance for every `requestId` or captured field.
- It does not promise the compiler allocates exactly one closure object per lambda.

**Right mindset:** test lifetime mechanisms by **ownership and observable behavior**, then use a heap profiler whenever real application retention must be verified.

## 27. Analyzing the Lab Code: Which Closure Holds Which Object?

Examine the key expressions:

| Expression | Data Needed | Lifetime Determined By |
| --- | --- | --- |
| `forRequest(requestId)` | `String requestId` | Whatever holds the returned predicate |
| `amountAtLeast(minimumAmount)` | `int minimumAmount` | Whatever holds the predicate |
| `forRequest(...).and(...)` | Both component predicates | Whatever holds the combined predicate |
| `event -> processed.incrementAndGet()` | `AtomicInteger processed` | Whatever holds the event listener |
| `names::size` | Receiver `names` | Whatever holds the supplier |
| `() -> snapshotSize` | `int` value | Whatever holds the supplier |
| `settings.snapshotPredicate()` | Minimum value at creation | Whatever holds the predicate |
| `settings.livePredicate()` | Receiver `settings` (`this`) | Whatever holds the predicate |

In the program, the listener is held by the bus **only within the `try` block**, while demo suppliers/predicates are constructed for immediate testing in `main`. In real systems, placing a supplier or predicate into a singleton requires re-evaluating its lifecycle and retention.

### Why Is `AtomicInteger` Present in the Example?

Because it is a **test observation counter**, not part of the pure predicate. The `Consumer<Event>` callback intentionally has a side effect to verify whether the listener ran. The match/no-match decision (`forRequest`, `amountAtLeast`, `shouldProcess`) remains a value computation over stable inputs.

Never describe **the entire handler** as pure simply because it uses pure predicates internally.

### Does Closing `Subscription` Release Every Reference?

In the demo, `close()` removes the callback from the bus and nulls out the token's fields. Local variables (`forThisRequest`, `processed`, etc.) may still remain alive in `main`; JVM/GC determines actual reachability. What the code guarantees is that **reference edges owned by the bus and token are removed by contract**, not an immediate GC promise.

## 28. Common Design Flaw: Storing Callbacks Without an Unregister API

Consider an event bus API:

```java
void onChange(Consumer<State> listener);
```

with no `removeListener`, `unsubscribe`, token, or scope ownership. If `onChange` simply appends to a long-lived registry, callers cannot manage callback lifetimes.

API improvements:

```text
Subscription onChange(Consumer<State> listener)
```

or:

```text
void addListener(ListenerId id, Consumer<State> listener)
void removeListener(ListenerId id)
```

In a cancellable API, verify:

- Is `close` idempotent?
- What happens if `close` runs during dispatch?
- Can the same callback be registered multiple times?
- Must `close` block until in-flight callbacks finish?
- On error, is the callback removed or kept subscribed?
- Could tokens or scheduled tasks leak inside the owning layer?

These decisions belong to **the concurrency and lifecycle contract** and cannot be solved merely by switching anonymous classes to lambdas.

## 29. Diagnosing Retention: Measure Reference Paths Instead of Guessing

When suspecting a closure is retaining data, gather **object-graph evidence**.

Investigation workflow:

1. **Identify symptoms:** heap grows with request count, listener counts rise, GC activity spikes, or retained memory fails to drop after tasks finish.
2. **Build a controlled reproduction:** create and close many requests/views without keeping unintended references in the test harness.
3. **Measure registry sizes:** do pending subscribers/tasks/futures match truly active work?
4. **Capture heap data** using approved tools while respecting access and privacy rules.
5. **Inspect GC-root paths:** root → event bus/executor/cache → callback → large objects.
6. **Inspect retained size / dominator trees:** which objects dominate retention of the graph?
7. **Locate lifetime mismatches:** which callback outlives which request, and which component forgot to close?
8. **Fix ownership and minimize capture**, then re-measure under identical load conditions.
9. **Monitor regressions** in an appropriate environment rather than relying on one snapshot.

Common JVM tools include Java Flight Recorder (JFR), heap dumps, Eclipse Memory Analyzer (MAT), or profilers capable of inspecting **reference paths** and **retained sizes**. Available features vary across tools and JDK versions; this lesson does not require running a specific tool.

### Do Not Confuse Shallow Size with Retained Size

A lambda object may have a tiny *shallow size*, yet retain a `RequestContext` leading to a large `byte[]` or cache. **Retained size** measures memory kept from reclamation while that path exists, not merely the size of the lambda itself.

Conversely, if `RequestContext` is also legitimately referenced elsewhere in the application, dropping the callback reference will not free it: **another retention path exists**. Inspect the full reference graph.

### Heap Dumps Can Contain Sensitive Data

Dumps can contain tokens, payloads, personal data, and in-memory secrets. Collect, store, share, and delete them strictly under security policy. Never upload production dumps to public services just to ask about a leak.

## 30. Testing Closures: Verify Dependencies and Lifecycles Separately

Separate test categories cleanly:

| Test Group | What to Assert | Approach |
| --- | --- | --- |
| Snapshot capture | Same snapshot produces same output | Mutate source after closure creation |
| Live state | Output tracks current values | Intentional updates during test |
| Hidden dependencies | Clock/config/repository not read past boundary | Dependency injection, test spies |
| Short-circuiting | Unneeded branch callback never runs | Test-only counter |
| Subscription | `close` removes listener and is idempotent | Event bus recorder |
| Failed tasks | Cleanup still runs on exceptions | `try-with-resources` / `finally` |
| Async boundaries | Required context passes cleanly | Controlled executor, fake sources |
| Concurrency | No data races under contract | Multithreaded tests and JMM analysis |
| Resource lifecycle | No resource access after close | Close / ownership tests |
| Retention | No strong references from owner after close | Registry / reference-graph checks |
| Performance | Allocation and retained heap within limits | Profiling under representative load |

### Why `WeakReference` and `System.gc()` Make Poor Baseline Tests

A test like:

```java
WeakReference<Object> weak = new WeakReference<>(value);
value = null;
System.gc();

assert weak.get() == null;
```

is not reliable lifecycle verification:

- `System.gc()` is only a hint to the JVM, offering no guarantee of immediate collection.
- JIT behavior, stack-slot liveness, debuggers, and GC timing affect outcomes.
- Another valid reference may still hold the object.
- Observing `weak.get() != null` does not automatically prove a closure bug.

**Primary tests should verify contracts such as registry counts, task cancellation, close idempotency, and zero events delivered after closing.** Heap profilers analyze retained graphs when real issues arise.

### When Counters Appear in Tests

An `AtomicInteger` captured into a callback to count executions is a **test observation instrument**. In business logic, callbacks reading clocks/DBs or mutating global state break purity and reproducibility. Never conclude from test side effects that production domain callbacks should contain side effects too.

## 31. Workflow for Refactoring Callbacks to Reduce Hidden Dependencies

A code review should map **the current dependency path**:

```text
Registry (application scope)
  -> callback (registered in HTTP handler)
  -> RequestContext (request scope)
  -> UserProfile, payload, session, connection
```

Then proceed step by step:

1. **Document the event contract:** which fields does the handler need, for how long, and can it fire after the request ends?
2. **Audit captures:** direct use of `request`, `this`, bound method references, or static/global state?
3. **Extract pure decisions:** move `shouldProcess(event, requestId, policy)` into a standalone function where suitable.
4. **Choose minimal snapshots:** IDs, rule versions, timestamps, or immutable DTOs applying data minimization.
5. **Make dependencies explicit:** via factory arguments, constructors, or per-call parameters.
6. **Manage lifetimes:** `Subscription`/`AutoCloseable` or registration IDs closed by the corresponding owner.
7. **Isolate side effects:** logging, persistence, and sending belong in the shell with clear error policies — never buried in predicates.
8. **Check async boundaries:** can the callback run after the request or resource closes?
9. **Check concurrency:** are snapshots copied safely, published safely, and cancellations specified?
10. **Verify behavioral equivalence:** same success/error cases, event ordering, callback counts, and output values.
11. **Re-measure retained memory** under representative load scenarios.
12. **Codify policies in the API contract** so new callers do not reintroduce leaks.

```mermaid
flowchart TD
    A["Long-lived or hard-to-test callback"] --> B["List all accessed objects and fields"]
    B --> C{"Retains this/request/large collection?"}
    C -->|Yes| D["Extract minimal data or immutable snapshot"]
    C -->|No| E["Identify remaining hidden dependencies"]
    D --> E
    E --> F["Extract pure predicate / transformer"]
    F --> G{"Callback retained by a registry?"}
    G -->|Yes| H["Add Subscription / lifecycle owner"]
    G -->|No| I["Audit async/resource scope"]
    H --> I
    I --> J["Test behavior + retention + concurrency"]
```

### Preserving Behavior Is a Prerequisite

Switching a callback from reading **live settings** to a **snapshot** value may fix retention while silently changing configuration policy. If the domain requires real-time threshold updates, keep live reads with proper ownership or pass current policy per event.

**Do not label every capture change a behavior-preserving refactor.** Document what stays invariant, what intentionally changes, and test both.

## 32. Decision Matrix: What to Capture vs. What to Pass

| Situation | Preferred Approach | Risks to Verify |
| --- | --- | --- |
| Fixed `int` threshold | Capture scalar in factory | Can policy change over time? |
| Single request ID | Capture minimal ID if allowed | Privacy, callback lifetime |
| Entire HTTP request | Usually avoid capturing in long-lived listeners | Retention and sensitive data |
| Clock for expiry checks | Pass `Instant now` into core | Snapshot vs. live time |
| Mutable configuration object | Immutable snapshot or explicit provider | Stale config, races |
| Repository / service | Constructor injection / shell | I/O, lifecycle, transactions |
| View receiver `this` | Subscription scoped to view lifecycle | Retaining views and UI trees |
| `client::send` | Bound receiver with clear ownership | Retaining client / connections |
| Large collection in supplier | Capture needed aggregate or bounded snapshot | Memory, freshness |
| File reader / stream | Consume and close inside scope | Lazy evaluation after close |
| Async callback | Pass minimal immutable inputs | Queue retention, cancellation |
| Scheduled task | Retain `ScheduledFuture`, cancel on scope end | Unbounded repeats, queue policy |
| `AtomicInteger` in callback | Only when side effect is explicitly required | Thread safety ≠ pure |
| Function cache | Bound entries/lifetime and invalidate | Retaining captured object graphs |
| One-time listener | One-shot subscription / explicit close | Duplicate runs, concurrency |

### Three Priority Questions

**(1) Are dependencies in the signature or factory configuration?** If not, are readers forced to guess thresholds, clocks, repositories, or global state?

**(2) Is the callback retained longer than the data it uses?** If so, shrink captured data or align the lifecycle owner.

**(3) When the callback is no longer needed, what actually removes it from registries or tasks?** A no-op `dispose()` that leaves listeners registered solves nothing.

An explicit `Subscription` API plus a pure `Predicate<Event>` is far easier to reason about than a closure quietly holding a large `RequestContext` inside a singleton.

## 33. Common Misconceptions and Anti-Patterns

| Misconception or Anti-Pattern | Why It Is Wrong / Risky | How to Handle It |
| --- | --- | --- |
| "Every lambda is pure." | Lambdas can hit DBs, read clocks, or mutate state. | Audit dependencies and side effects. |
| "Effectively final makes a List immutable." | It only forbids reassigning the local reference. | Use immutable snapshots / deep ownership. |
| "If `this` isn't written, it isn't captured." | Calling instance methods/fields can capture the receiver. | Check `this` dependencies; extract needed fields. |
| "Method references don't retain objects." | `client::send` retains its receiver. | Distinguish bound vs. unbound references. |
| "Once the factory returns, objects are GC'd." | The callback may escape and keep references alive. | Inspect where callbacks are stored. |
| "Lambdas are tiny so they retain little memory." | The object graph behind captured references can be huge. | Inspect retained size and paths to roots. |
| "Every retention is a leak." | Legitimate caches/listeners may live long intentionally. | Compare actual lifetime against expected lifetime. |
| "Switching to `WeakReference` is enough." | Wrappers may stay in registries and targets may vanish unexpectedly. | Design explicit subscription/ownership first. |
| "`System.gc()` proves a listener was released." | GC offers no immediate collection guarantee. | Verify registry counts and heap reference graphs. |
| "`close()` cancels all running callbacks." | In-flight dispatches may still execute. | Specify concurrency and cancellation contracts clearly. |
| "`CompletableFuture.cancel(true)` interrupts running work." | `CompletableFuture` gives no such guarantee for background tasks. | Use cooperative cancellation and executor policies. |
| "`final` guarantees thread safety." | Shared mutable objects still suffer data races. | Use snapshots, synchronization, and JMM analysis. |
| "`AtomicInteger` makes a callback pure." | Incrementing still mutates shared state. | Keep effects explicit in the shell or tests. |
| "CAS callbacks run exactly once." | Retries occur under contention. | Use pure, idempotent update functions. |
| "`Supplier.get()` caches automatically." | Suppliers typically run on every call. | Build explicit snapshots or memoization with contracts. |
| "`Stream` processes immediately when constructed." | Intermediate stages are generally lazy. | Identify terminals and resource scopes. |
| "`peek` always runs for auditing." | Short-circuiting and optimizations can skip it. | Perform auditing explicitly at boundaries. |
| "Capturing a `BufferedReader` in a closure is safe." | The reader may close before the callback runs. | Consume inside scope or snapshot safely. |
| "Snapshotting everything always preserves semantics." | It can turn a live policy into a stale policy. | Specify freshness and policy versioning. |
| "DI automatically makes functions pure." | Injected repositories still perform I/O. | Separate pure decisions from I/O operations. |
| "Logging whole payloads helps debugging." | It can leak sensitive customer data. | Log permitted IDs / correlation IDs only. |
| "Shrinking captures removes the need to unsubscribe." | Registries can still accumulate callbacks unboundedly. | Assign explicit lifecycle owners. |
| "Callbacks behave identically on any thread." | ThreadLocals, security, and transaction contexts can differ. | Propagate contexts properly; audit async hops. |
| "Running a test once proves no leaks exist." | Cumulative retention shows up across repeated cycles. | Test repeated lifecycles and profile under load. |
| "Closure factories should capture singleton services." | Can obscure dependencies or form large graphs. | Choose clear configuration scopes. |

**General rule:** closures are a tool for packaging context, not an automatic system for managing lifetimes, purity, thread safety, or security.

## 34. Practice Exercises with Solutions

### Exercise 1. Will It Compile?

```java
int threshold = 10;
Predicate<Integer> p = n -> n > threshold;
threshold = 20;
```

**Solution:** No. `threshold` is not *effectively final* because it is reassigned after capture. If a live threshold is desired, use explicitly owned and synchronized state; if a snapshot is desired, remove the reassignment and create a new factory for updated configuration.

### Exercise 2. Can a `final List` Change Contents?

```java
final List<String> data = new ArrayList<>();
Supplier<Integer> size = data::size;
data.add("A");
```

What does `size.get()` return?

**Solution:** `1`. `final` prevents reassigning `data` to another reference, not mutating the `ArrayList`.

### Exercise 3. Snapshot vs. Live Differences

```java
List<String> data = new ArrayList<>();
int snapshotSize = data.size();

Supplier<Integer> first = () -> snapshotSize;
Supplier<Integer> second = data::size;

data.add("A");
```

**Solution:** `first.get()` returns `0`; `second.get()` returns `1`. Choose according to whether snapshot or live semantics are required.

### Exercise 4. Does a Returned Lambda Retain Local Variables?

```java
static IntUnaryOperator times(int factor) {
    return n -> n * factor;
}
```

The caller retains the lambda after `times` finishes.

**Solution:** Yes. The lambda needs `factor` from its creation environment. This is a valid closure because the parameter is never reassigned, and no large objects are captured here.

### Exercise 5. When Is a Closure Pure?

```java
static Predicate<Integer> above(int x) {
    return n -> n > x;
}
```

**Solution:** Given stable integers, the predicate has no side effects and depends solely on `n` and `x`. It can be treated as pure in this model. That does not automatically generalize to all lambdas.

### Exercise 6. Why Is `() -> Instant.now()` Impure?

**Solution:** Repeated zero-argument calls at different moments can return different results due to a hidden clock dependency. Pass `Instant now` into pure decision logic and read the clock at boundaries when appropriate.

### Exercise 7. Capturing `this` Through an Instance Method

```java
Runnable r = () -> refresh();
```

written inside an instance method. What can the callback retain?

**Solution:** It can retain the `this` receiver in order to invoke `refresh()`, even without writing `this.refresh()`. If the receiver holds caches or UI trees, their lifetimes can be extended.

### Exercise 8. Comparing Bound and Unbound References

```java
Consumer<Event> bound = client::send;
BiConsumer<Client, Event> unbound = Client::send;
```

**Solution:** `bound` locks in the `client` receiver at creation time; `unbound` expects a `Client` receiver at invocation time. `Client`, `Event`, and `send` are illustrative suitably typed symbols. Unbound references do not automatically manage the lifetime of the client passed by the caller.

### Exercise 9. How Does a Registry Retain Callbacks?

A singleton bus appends every callback to an `ArrayList` and never removes them. Each request registers a callback capturing the request.

**Solution:** The registry establishes long-lived strong reference chains to requests/payloads, while listener counts scale with requests. Add an unsubscribe API, scope ownership, and eliminate unneeded capture.

### Exercise 10. When `close` Takes Real Effect

A subscription is closed, listener count drops from `1` to `0`, and subsequent publishes no longer trigger the callback.

**Solution:** Those two checks verify the **unregistration contract** in a sequential bus. They do not prove GC reclaimed objects immediately, nor do they cover in-flight callbacks on a multithreaded bus.

### Exercise 11. Why Can a Closure Retain a Payload When Only Using an ID?

```java
event -> event.id().equals(request.id())
```

**Solution:** The callback needs `request` to evaluate `request.id()`. If `request` holds a payload, the whole graph can stay alive. Extract `String id = request.id()` and capture `id` when policy permits.

### Exercise 12. Can `WeakReference` Replace Unsubscribing?

**Solution:** Not by default. Registries still retain callbacks, targets can be collected while still needed, and wrappers/tokens keep taking space. Prefer explicit lifecycle contracts.

### Exercise 13. Why Cannot `System.gc()` Serve as a Test Oracle?

**Solution:** There is no guarantee GC runs or reclaims memory when a test expects. Assert listener counts, task states, and ownership; inspect reference paths with a heap profiler when verifying retention.

### Exercise 14. Does `Supplier` Memoize by Default?

```java
Supplier<Integer> s = () -> expensivePure();
s.get();
s.get();
```

**Solution:** No. The lambda may execute `expensivePure` twice. If caching is wanted, design explicit snapshots or memoization with lifetime, exception, and concurrency policies. `expensivePure` is an illustrative function.

### Exercise 15. Callback Reading a `volatile` Field

```java
volatile int threshold;
IntPredicate p = x -> x >= threshold;
```

**Solution:** `p` reads the live field on each run, so outputs can change when the field updates. `volatile` provides memory visibility, not purity.

### Exercise 16. Why Is Copying an `ArrayList` Insufficient When Elements Are Mutable?

**Solution:** Copying the List isolates only the list structure. If elements are `MutableOrder`s, both lists share references to the same objects and observe mutations. Deep immutability or proper ownership is required.

### Exercise 17. Can Repeating Scheduled Tasks Retain Views?

```java
scheduler.scheduleAtFixedRate(
    () -> view.repaint(), 0, 1, TimeUnit.SECONDS
);
```

**Solution:** The task retains `view` via the callback while the scheduler retains the task. Hold the `ScheduledFuture` and cancel it with the view's lifecycle; shut down the scheduler only if the view exclusively owns it.

### Exercise 18. Why Might `cancel(false)` Fail to Stop a Running Callback?

**Solution:** It does not ask to interrupt an already-started execution. Specify in-flight cancellation contracts along with protections against repeating side effects.

### Exercise 19. Does Cancelling a `CompletableFuture` Guarantee Interruption?

**Solution:** No. `CompletableFuture.cancel(true)` does not guarantee interrupting the running worker. Manage executors, cooperative cancellation, and input/continuation lifecycles explicitly.

### Exercise 20. `Files.lines` Held in a Closure Past `try`

**Solution:** If the terminal operation runs after the underlying resource closes, reads can fail. Consume the pipeline inside `try-with-resources` or build a streaming API transferring ownership explicitly. Never return a file-backed stream from a closed scope.

### Exercise 21. Why Avoid `peek` for Mandatory Auditing?

**Solution:** Streams are lazy, support short-circuiting, and optimizations like sized `count` can skip executing mappers or `peek`. Required side effects belong in explicit orchestration layers.

### Exercise 22. Is a Callback Using `AtomicInteger` Pure?

**Solution:** No. `incrementAndGet()` mutates external state, even atomically. `AtomicInteger` fits controlled side effects or test counters.

### Exercise 23. Two Values Computed at Different Times

```java
final Instant atCreation = clock.instant();
Supplier<Instant> saved = () -> atCreation;
Supplier<Instant> live = clock::instant;
```

**Solution:** `saved.get()` always returns the same captured `Instant`; `live.get()` queries the clock each time and also retains the `clock` receiver in the method reference. They differ in freshness and dependencies.

### Exercise 24. Callback Running After an HTTP Request Finishes

It needs an auth token, locale, and request body.

**Solution:** Review what data is genuinely needed, permitted across async boundaries, and how long it may live. Avoid retaining the entire request or session; pass an allowed immutable DTO with minimal context and design business-specific authorization and expiry checks.

### Exercise 25. Why Does DI Not Guarantee Pure Functions?

A service injects `PriceRepository` and a lambda calls `repository.currentPrice`.

**Solution:** I/O still runs and prices can change. DI merely surfaces dependencies at constructor time; the pure core should receive already-fetched price snapshots when the contract allows.

### Exercise 26. Distinguishing Allocation from Retained Memory

One program creates many short-lived lambdas without storing them; another stores one callback in a singleton retaining a large dataset.

**Solution:** The first may have high allocation without high retained memory. The second can cause massive retention from a single reference. Measure each phenomenon separately.

### Exercise 27. Does `close` Guarantee Stopping In-Flight Dispatches?

**Solution:** In a multithreaded event bus, a callback already copied into a dispatch snapshot can continue running. Explicit synchronization/cancellation contracts are needed, not just checking registry size.

### Exercise 28. Why Can an Unbounded Cache of Closures Leak?

A singleton Map stores `requestId -> Predicate` for every request without expiry or eviction.

**Solution:** The Map retains every predicate; keys, values, and captured graphs stay reachable. Bound caches by lifecycle, TTL/eviction, and avoid capturing unnecessary payloads.

### Exercise 29. Analyzing a Path to a GC Root

```text
GC root -> singleton -> listener -> Controller -> cache
```

What needs fixing?

**Solution:** Investigate why the singleton still holds the listener; unsubscribe when the `Controller` leaves scope and minimize captures if possible. Do not merely clear the cache or invoke GC.

### Exercise 30. Does Switching from Live Policy to Snapshot Preserve Behavior?

Old code reads `settings.minimum()` on every event. New code captures `int minimum` at registration time.

**Solution:** Not by default. If settings can change and the contract requires immediate effect, the refactor changed behavior. If a session requires a pinned policy version, snapshotting may be right. State the policy explicitly and test it.

### Exercise 31. Logging Request Context Inside Event Handlers

A callback runs `logger.info("{}", requestContext)` when the request holds personal data.

**Solution:** It risks persisting sensitive info in logs and retaining the context too long. Log only permitted, necessary fields, and still cancel the callback on scope exit.

### Exercise 32. Designing a Lifecycle-Safe Listener

Requirement: receive events for a request during a processing block, stop afterward, and avoid retaining the payload.

**Sample solution:**

```java
final String id = request.requestId();

try (Subscription subscription =
         bus.subscribe(event -> {
             if (id.equals(event.requestId)) {
                 handleMatchingEvent(event);
             }
         })) {
    performWork();
}
```

Here `Subscription`, `Event`, `bus`, `request`, and the two helper methods are illustrative symbols; use the corresponding lab APIs to execute. `handleMatchingEvent` is an effectful shell handler managed explicitly. `try-with-resources` removes the callback upon exiting the block; if callbacks must fire **after the block finishes**, assign a clearly defined longer-lived scope owner.

## 35. Acceptance Test Matrix

Use `ClosureLifetimeDemo` in Section 26 as a baseline. The tests below separate **verifiable behavior** from **GC speculation**.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Create bus | `subscriberCount() == 0` |
| T02 | Register listener | `subscriberCount() == 1` |
| T03 | Event matching ID, amount ≥ 100 | Counter increments by one |
| T04 | Event with different ID | Counter does not increment |
| T05 | Event matching ID, low amount | Counter does not increment |
| T06 | Exit `try-with-resources` | Bus has zero listeners |
| T07 | Publish event after close | Counter does not increment |
| T08 | Call `close()` a second time | No duplicate-removal effect or error |
| T09 | Supplier holding mutable List | Sees new size |
| T10 | Supplier capturing `snapshotSize` | Keeps creation-time count |
| T11 | Change minimum from 10 to 20 | Snapshot predicate still uses 10 |
| T12 | Change minimum from 10 to 20 | Live predicate reads 20 |
| T13 | Handler uses ID instead of request object | No payload capture needed |
| T14 | Exception inside `try` body | Token still closes |
| T15 | Repeated register/close cycles | Listener count does not grow unboundedly |
| T16 | Async callback after request | Does not read closed resources |
| T17 | Copying mutable source under concurrency | Synchronized during snapshot creation |
| T18 | File-backed stream | Terminal runs inside valid resource scope |
| T19 | Scheduled task no longer needed | Cancelled per lifecycle |
| T20 | Heap retention grows with callback count | Evidenced by reference graphs |

T01–T12 are demonstrated directly in the program or via small added assertions. T14–T20 are **extended tests** for real systems; never claim the demo program has verified multithreading, file I/O, or GC behavior.

### Testing Cleanup on Exception

Within the demo class:

```java
EventBus extraBus = new EventBus();

try {
    try (Subscription token =
             extraBus.subscribe(event -> { })) {
        check(extraBus.subscriberCount() == 1,
            "Expected active listener");
        throw new IllegalStateException("Simulated failure");
    }
} catch (IllegalStateException expected) {
    // Exception intentionally thrown by test.
}

check(extraBus.subscriberCount() == 0,
    "Listener remains after failure");
```

This test relies on the `AutoCloseable`/`try-with-resources` contract. It verifies cleanup runs when the block throws, without proving anything about GC timing.

### Testing Idempotent Close

```java
EventBus extraBus = new EventBus();
Subscription subscription =
    extraBus.subscribe(event -> { });

subscription.close();
subscription.close();

check(extraBus.subscriberCount() == 0,
    "Repeated close retained callback");
```

On a multithreaded bus, idempotency and close/dispatch races also require synchronized or lock-free implementations honoring the contract; the demo is strictly single-threaded.

## 36. Pre-Deployment Closure Evaluation Checklist

1. **Which scope creates the closure**: request, job, session, view, or application?
2. **Who retains the callback**, and until when?
3. **Who is responsible for cancelling** the callback/subscription?
4. Is there an explicit **unsubscribe/cancel** token or API?
5. Is `close` idempotent and exception-safe?
6. If a callback is currently running, what does **`close`** guarantee regarding in-flight dispatches?
7. Which scalars does the closure capture, and should they be snapshot or live?
8. Is there an implicit capture of **`this`** through fields or instance methods?
9. Does a **bound method reference** retain a receiver?
10. Does it retain a large request, UI view, session, or controller?
11. Does it retain a `byte[]`, collection, cache, or large object graph?
12. Can a **minimal ID or immutable DTO** be extracted instead of holding a context?
13. Is `final`/effectively-final being mistaken for deep immutability?
14. Are there hidden dependencies on clocks, mutable global config, locales, or environment?
15. Can dependencies be surfaced via factory parameters, method arguments, or constructors?
16. Can a **pure core** be separated from I/O and logging?
17. Might a snapshot policy become stale relative to business rules?
18. Could the callback touch a resource **after close**?
19. Are lazy streams consumed by terminals within a valid resource scope?
20. Might futures or continuations retain requests past their expiry?
21. Do scheduled tasks define cancellation, timeouts, backoff, and queue limits?
22. When cancelling a future, is anyone falsely assuming the worker was interrupted?
23. Could capturing mutable collections introduce data races?
24. Might thread-local or security contexts get lost across async boundaries?
25. Do CAS update callbacks contain I/O that could re-run on contention?
26. Is `AtomicInteger` being confused with a pure function?
27. Is anyone relying on `peek`/`map` callbacks for exactly-once auditing?
28. Are unnecessary payloads or private fields stored or logged?
29. Are tests asserting **registry counts and event delivery** rather than GC timing?
30. When suspecting retention, are GC-root paths and retained sizes inspected?
31. Are **allocation**, **valid retention**, and **leaks** clearly distinguished?
32. Is memory measured across repeated create-close cycles when checking cumulative leaks?
33. Are outputs, errors, invocation counts, and I/O ordering preserved when changing capture?
34. Is ownership explicit for executors, connections, listeners, and caches?
35. Have the costs of large defensive copies/snapshots been weighed?
36. Is there a rollback/observability plan in production when changing callback lifecycles?

### Three Mandatory Review Questions

```text
Dependency:
    What data does the function need to run properly?

Lifetime:
    Who retains the callback, and when is it no longer needed?

Observability:
    Does changing snapshot/capture/unsubscription alter
    outputs, side effects, errors, or freshness?
```

If these cannot be answered, writing a shorter lambda **is not evidence of a better design**.

## 37. Summary: Good Closures Require Explicit Dependencies and Lifetimes

Closures are a powerful mechanism for higher-order functions. You can construct threshold-configured `Predicate`s, build a `Function` with partially fixed arguments, or register callbacks to react when events occur. **You do not need to avoid closures categorically**; problems arise when dependencies become hard to see, mutable data is accessed without a contract, or callbacks outlive the objects they touch.

Four key principles:

**One — state dependencies explicitly.** If a calculation needs time, configuration, database data, or request fields, pass them via **arguments, factories, constructors, or snapshots** with well-defined observation points. Small, immutable, stable values can be captured safely when allowed by contract.

**Two — manage ownership.** Event buses, schedulers, futures, and caches can retain closures long-term. Know **who registers, who cancels, when closing occurs, and how in-flight callbacks are handled**. `Subscription`/`AutoCloseable` expresses lifecycles cleanly, though it does not replace concurrency rules.

**Three — control the object graph.** Capturing `this`, a request, or a client can keep entire caches, buffers, sessions, or UI trees reachable. Capture only the minimal required data or an immutable snapshot; never confuse *effectively final* with deep immutability or thread safety.

**Four — evaluate behavior and memory along two axes.** Shrinking retention via snapshots can alter freshness; keeping live data can introduce races. Check outputs/effects against contracts and inspect **heap reference paths, retained sizes, and listener counts** when investigating suspected leaks. Never use GC timing as a correctness test.

**Conclusion:** before creating a closure, clarify **what it uses, where it is stored, how long it lives, and what side effects it causes when invoked**. When those questions have explicit answers, higher-order functions become an easily verifiable design tool: pure decisions inside, clear ownership of callbacks and I/O at the boundaries, and immutable data shared responsibly.
