# Signal Ordering Does Not Replace Multithreaded Access Safety

Reactive Streams requires signals delivered to the same subscriber to be serialized: two callbacks on the same subscription must not overlap, and later signals must observe updates from earlier signals in order. This rule helps a subscriber read an orderly sequence of signals. However, it does not make all data that an application shares across threads safe.

In Reactor, a pipeline can shift execution across multiple schedulers, run multiple inner publishers concurrently via flatMap, or split data into multiple rails via parallel(). Each subscriber must still receive signals according to the contract, yet tasks inside different branches, different subscriptions, or custom callbacks can run concurrently. If they read and write the same mutable object simultaneously, race conditions can still occur.

This lesson explains the boundary between signal ordering and thread safety, how to identify shared state, and how to choose immutable data, sequential operators, atomic variables, or appropriate synchronization mechanisms.

## 1. What does signal serialization mean?

A Reactive Streams subscriber receives signals through the callbacks onSubscribe, onNext, onError, and onComplete. By contract, signal invocations on the same subscriber must be serialized. In other words, one callback must not run concurrently with another callback of the same subscriber; the ordering relationship between signals must be preserved.

In the Reactive Streams specification, signals are serialized when invocations are non-overlapping and have a happens-before relationship. Thus, if a subscriber updates state accessed only within the signal callbacks of that same subscription, the next callback can observe prior updates. This guarantee does not automatically extend to external threads, other subscriptions, or inner tasks running concurrently.

For example, a subscription might observe:

    onSubscribe
       |
       v
    onNext(A)
       |
       v
    onNext(B)
       |
       v
    onComplete

The subscriber does not have to handle onNext(A) and onNext(B) concurrently on the same subscription. A publisher may use multiple threads internally, but it must ensure signals arriving at the subscriber obey the serialization contract.

This rule is vital for logic residing directly inside a subscriber's callbacks. If a callback updates a variable belonging solely to the subscription and no other task accesses it concurrently, sequential delivery allows state to progress in signal order.

Yet the rule speaks only about signals delivered to one subscriber. It does not claim that:

- All operators in a pipeline always run on a single thread.
- Inner publishers of flatMap execute sequentially.
- Multiple subscribers subscribing to the same publisher share a single thread.
- Application-created callbacks or tasks are serialized with the signals.
- A mutable object shared outside the pipeline is automatically safe.

This is the boundary to maintain clearly when designing state in reactive applications.

## 2. Signal ordering and thread safety are two distinct properties

Signal ordering describes the order and non-overlapping nature of callbacks observed by a subscriber. Thread safety describes multiple threads accessing shared data without corrupting invariants or producing inconsistent results.

Code can receive serialized signals and still not be thread-safe if another thread modifies the same data:

    List<String> sharedNames = new ArrayList<>();

    Flux<String> names = nameSource
        .doOnNext(sharedNames::add);

    names.subscribe();

    // Another thread can also modify sharedNames here.
    sharedNames.add("external");

The subscription callbacks may be serialized, but the thread executing sharedNames.add("external") is not part of the subscription's signal contract. Both operations can occur concurrently on the ArrayList, leading to a race condition or unexpected state.

Even without an external thread, multiple subscriptions to the same publisher can run concurrently:

    Flux<String> source = nameSource
        .doOnNext(sharedNames::add);

    source.subscribe();
    source.subscribe();

The two subscriptions have independent lifecycles. Signals within each subscription are serialized separately, but the first subscriber's callback can run concurrently with the second subscriber's callback. Both write to the same ArrayList, so this structure is unsafe.

| Access scope | What the contract guarantees | Remaining risk |
|---|---|---|
| Callbacks of the same subscriber | Signals are serialized | Other threads outside the subscription can still access the same state |
| Two different subscriptions | Each subscription has its own signal ordering | Callbacks across the two subscriptions can run concurrently |
| Two inner publishers in flatMap | Downstream signals are coordinated per contract | Work and side effects inside inner publishers can run concurrently |
| Rails of parallel() | Each rail processes its share of work | Multiple rails can access the same mutable object |
| Tasks created manually via executor or scheduler | Not automatically part of the signal chain | Must manage synchronization and lifecycle separately |

## 3. Backpressure is not a data-locking mechanism

Backpressure bounds how many elements a publisher may emit based on the subscriber's request(n) demand. It regulates data flow rate and limits the amount of work pushed across a subscription boundary.

Backpressure does not lock objects, protect data structures, or make read-modify-write operations atomic.

For example, even if a subscriber requests only one element at a time, two subscriptions can still increment a shared counter concurrently:

    AtomicInteger total = new AtomicInteger();

    Flux<Integer> counted =
        source.doOnNext(value -> total.incrementAndGet());

    counted.subscribe();
    counted.subscribe();

Here AtomicInteger makes increments safe across threads. That comes from atomic variable semantics, not from backpressure. Replacing it with a shared int or ArrayList while limiting demand will not fix the race condition.

Keep the two mechanisms separate:

- Use backpressure to regulate data volume and pace.
- Use immutable data, clear ownership, atomics, or synchronization to protect shared state.

## 4. Schedulers can change the execution thread

Reactor uses Scheduler to control where and when execution occurs. A pipeline can start on the thread calling subscribe, switch to another scheduler with publishOn, or move subscription into the source with subscribeOn.

For example:

    Flux<Result> results =
        source
            .map(this::decode)
            .publishOn(Schedulers.parallel())
            .map(this::calculate);

Operators before publishOn process on the upstream execution thread. Operators after publishOn process downstream signals on the chosen scheduler. For a single subscription, Reactor still guarantees downstream signals are serialized, though the execution thread may differ from the emitting thread.

subscribeOn has a different effect:

    Mono<Document> document =
        Mono.fromCallable(() -> blockingClient.load(id))
            .subscribeOn(Schedulers.boundedElastic());

It controls where subscription and the source begin executing. It does not mean every operator at every point in the pipeline is pinned to one fixed thread.

A scheduler backed by a multi-thread pool does not mean a single subscription runs concurrently at the same callback. However, different subscriptions and independent tasks can use different threads. Therefore, do not infer from a scheduler's name that a shared object is safe.

## 5. flatMap can run multiple inner tasks concurrently

flatMap turns each source element into an inner publisher and allows inner publishers to be active concurrently. This is a useful way to increase throughput when calling multiple services or performing asynchronous I/O.

For example:

    AtomicInteger completed = new AtomicInteger();

    Flux<Result> results =
        requests.flatMap(request ->
            remoteService.execute(request)
                .doOnNext(result ->
                    completed.incrementAndGet()
                ),
            8
        );

The argument 8 bounds how many inner publishers are subscribed concurrently. Calls to remoteService.execute may complete on different threads. Each branch can execute its doOnNext callback on a separate thread.

If AtomicInteger is replaced with a shared int variable:

    int completed = 0;

    // Unsafe if multiple inner publishers update concurrently.
    Flux<Result> results =
        requests.flatMap(request ->
            remoteService.execute(request)
                .doOnNext(result -> completed++)
        );

then completed++ is not atomic. It consists of reading the value, adding one, and writing it back. Two threads can read the same value and write back the same result, losing an increment.

Lowering the concurrency limit only reduces how many branches run simultaneously; it does not make a mutable variable thread-safe. Even a concurrency of one does not protect state if an external thread or another subscription accesses it too.

## 6. flatMap, flatMapSequential, and concatMap

Operators that merge inner publishers have different concurrency and output-ordering policies:

| Operator | Inner publisher execution | Output order | Side effects inside inner |
|---|---|---|---|
| flatMap | Can run concurrently | In order inner signals emit | Can run concurrently |
| flatMapSequential | Can run concurrently | Preserves source element order | Can still run concurrently |
| concatMap | Sequential, waits for previous inner to complete | Follows source order | Non-overlapping across inners coordinated by this operator |

If business logic requires updating state sequentially per element, concatMap is usually the clear choice:

    Mono<Void> updateInOrder =
        events.concatMap(event ->
            stateRepository.apply(event)
        ).then();

flatMapSequential preserves downstream emission order, yet inner publishers can still execute concurrently. Do not use it as a lock protecting mutable state modified by inner publishers.

concatMap also does not protect state from other threads, other subscriptions, or manually spawned callbacks. It only serializes inner publisher processing within the chain that this operator manages.

## 7. parallel() creates multiple execution rails

Reactor can split a Flux into multiple rails for parallel processing:

    Flux<Integer> values =
        Flux.range(1, 100);

    Flux<Integer> processed =
        values
            .parallel(4)
            .runOn(Schedulers.parallel())
            .map(this::cpuIntensiveWork)
            .sequential();

Elements are distributed across multiple rails; each rail can run on a different worker. When the map operator performs a side effect on a shared object, rails can access that object concurrently.

Unsafe example:

    List<Integer> shared = new ArrayList<>();

    Flux.range(1, 100)
        .parallel(4)
        .runOn(Schedulers.parallel())
        .doOnNext(shared::add)
        .sequential()
        .then()
        .subscribe();

ArrayList does not support multiple threads adding elements concurrently. Calling sequential() afterward cannot make earlier parallel add calls safe; that operator merges rails back into one Flux downstream of it.

You can avoid shared side effects by keeping transformations pure and collecting results after the rails are merged:

    Mono<List<Integer>> collected =
        Flux.range(1, 100)
            .parallel(4)
            .runOn(Schedulers.parallel())
            .map(this::cpuIntensiveWork)
            .sequential()
            .collectList();

In this example, per-element computations run in parallel, while collecting into a list happens downstream after the rails have been merged. If input order must be preserved, choose an appropriate operator and merging strategy; parallel() does not preserve original emission order by default.

## 8. Use immutable data and pure transformations

The simplest way to reduce shared-state risk is to avoid mutating shared objects. Instead of updating a mutable object, create a new value from the old one:

    record AccountState(
        String accountId,
        long balanceCents,
        long version
    ) {}

    AccountState apply(
        AccountState current,
        long deltaCents
    ) {
        return new AccountState(
            current.accountId(),
            current.balanceCents() + deltaCents,
            current.version() + 1
        );
    }

The apply function takes a state and a delta and returns a new state. With no side effects and unmodified inputs, the same pair of inputs always produces the same result. We can test the function independently and compose it into a pipeline.

For event streams needing accumulated state, scan expresses the state transition per signal:

    Flux<AccountState> states =
        accountEvents.scan(
            initialState,
            (state, event) -> apply(state, event.deltaCents())
        );

The scan accumulator updates in the order of signals observed by the operator in that subscription. If scan is placed after a flatMap with concurrent inner publishers, state order reflects the order elements leave flatMap, not necessarily the original event order. If business logic requires source order, preserve order before updating state, such as using concatMap or sorting with an explicit sequence rule.

## 9. Per-subscription state

A publisher can be subscribed to multiple times. If each subscriber needs its own counter, accumulator, or buffer, create state within the subscription scope rather than keeping it in a shared assembly-time variable.

For example:

    Flux<Long> perSubscriberSequence =
        Flux.defer(() -> {
            AtomicLong sequence = new AtomicLong();
            return source.map(value ->
                sequence.incrementAndGet()
            );
        });

On each subscribe, defer creates a new AtomicLong. Subscriptions do not share the counter.

If state is updated only along serialized signals within a single subscription, local state inside defer and pure transformations can be used without atomics. Atomics are only necessary when that state is genuinely accessed from multiple threads concurrently.

Another option is Flux.generate when each subscription needs a synchronous stateful generator, or scan when state is derived from an event sequence. Choose operators matching source semantics; never use a global variable just to hold one subscriber's state.

## 10. When are Atomic, synchronized, or concurrent collections needed?

If state is genuinely shared across threads or subscriptions, choose tools matching the invariant to protect.

### 10.1. Atomic variables for an independent value

AtomicInteger, AtomicLong, and other atomic classes provide atomic operations for a single variable:

    AtomicLong processed = new AtomicLong();

    Flux<Result> results =
        source.doOnNext(result ->
            processed.incrementAndGet()
        );

Increments are coordinated safely across threads. Atomics fit counters, simple sequences, or updating a single reference via compare-and-set.

An atomic on one field does not automatically protect a multi-field invariant. If balance and version must update as a consistent unit, two separate atomics do not guarantee the pair changes together.

### 10.2. synchronized or Lock for multi-operation invariants

When multiple operations must execute as a single unit, use a lock:

    class SharedAccount {
        private long balanceCents;
        private long version;

        synchronized void apply(long deltaCents) {
            balanceCents += deltaCents;
            version++;
        }

        synchronized AccountState snapshot(String accountId) {
            return new AccountState(
                accountId,
                balanceCents,
                version
            );
        }
    }

The lock ensures updates and snapshot reads use the same synchronization region. However, do not hold locks while performing blocking I/O or awaiting a publisher; doing so can stall threads and cause deadlocks.

### 10.3. Concurrent collections for shared structures

If multiple threads need to insert or read elements, use an appropriate structure such as ConcurrentHashMap, ConcurrentLinkedQueue, or another concurrent collection:

    Queue<Event> observed = new ConcurrentLinkedQueue<>();

    Flux<Event> events =
        source.doOnNext(observed::offer);

Concurrent collections protect structural operations of the collection. If values stored inside the map or queue are mutable objects, updating those objects still requires its own safety mechanism. For example, ConcurrentHashMap<String, AccountState> does not automatically make a mutable AccountState thread-safe.

### 10.4. volatile guarantees visibility only

volatile ensures a reading thread sees the latest written value under Java Memory Model rules. It does not make count++ atomic and does not protect multi-field invariants.

    private volatile boolean stopped;

    void stop() {
        stopped = true;
    }

A simple stop flag can use volatile. But if multiple threads concurrently increment a counter, use atomics or locks.

## 11. Avoid sharing side effects across subscribers

Side-effect operators such as doOnNext, doOnError, and doFinally are useful for observing pipelines. Yet their callbacks still run in the thread and subscription context where the signal passes through.

For example:

    List<String> audit = new ArrayList<>();

    Flux<String> pipeline =
        source.doOnNext(audit::add);

If the pipeline is subscribed to from multiple places, multiple subscriptions can write to audit concurrently. The collection can be replaced with a concurrent collection if audit is purely in-memory observation:

    Queue<String> audit = new ConcurrentLinkedQueue<>();

However, if audit is business data that must be durably persisted, compose the write into the pipeline:

    Flux<Event> persisted =
        source.concatMap(event ->
            auditRepository.save(event).thenReturn(event)
        );

concatMap serializes save operations within this subscription. If multiple subscriptions write to the data store simultaneously, consistency must still be protected at the database via transactions, constraints, or appropriate locks.

Do not call subscribe() inside doOnNext to launch another side effect. Doing so creates a detached subscription, losing error, cancellation, and backpressure coordination with the main pipeline.

## 12. Sharing a publisher does not mean safe state sharing

Operators such as share() or publish().refCount() allow multiple subscribers to share a single upstream subscription. They avoid opening duplicate source connections, but do not automatically protect every object shared downstream.

For example:

    Flux<Event> sharedEvents =
        eventSource.events().share();

    sharedEvents
        .subscribe(this::updateDashboard);

    sharedEvents
        .subscribe(this::writeMetrics);

Each subscriber has its own callback chain. Different subscribers can be invoked on different threads or at overlapping times. If both update the same mutable object, that object needs its own protection.

Furthermore, a slow or cancelled subscriber does not necessarily have the same impact on other subscribers; exact behavior depends on the sharing operator and backpressure policy. Do not use share() as a state synchronization mechanism.

## 13. Cancellation and race conditions

Cancellation can occur concurrently with an active callback or operation. When a subscriber calls cancel() or Reactor calls dispose(), the cancellation request propagates upstream through the pipeline, yet an already started operation may still finish.

For example, a callback may be updating state while another thread requests stopping the component. If a stop flag is read and written from multiple threads, ensure visibility with volatile, atomics, or locks. If the callback writes to an already closed resource, it can cause errors or inconsistent state.

A simple pattern:

    class EventHandler {
        private final AtomicBoolean stopped =
            new AtomicBoolean();

        void handle(Event event) {
            if (stopped.get()) {
                return;
            }
            process(event);
        }

        void stop() {
            stopped.set(true);
        }
    }

AtomicBoolean ensures safe cross-thread flag reads and writes. If you must guarantee no process starts after stop completes, a plain flag check may not suffice because a race can occur between reading the flag and starting work. In that case, a lock or stricter lifecycle protocol is needed to coordinate start and stop.

Do not rely on cancellation to replace resource management. Use using or usingWhen for subscription-bound resources, and design explicit shutdown for components owning shared state.

## 14. Testing multithreaded behavior

Concurrency testing should focus on meaningful invariants rather than checking a single log order that can vary between runs.

Example checking an atomic counter after multiple branches:

    AtomicInteger count = new AtomicInteger();

    Mono<Integer> counted =
        Flux.range(1, 1_000)
            .parallel(4)
            .runOn(Schedulers.parallel())
            .doOnNext(value -> count.incrementAndGet())
            .sequential()
            .then(Mono.fromSupplier(count::get));

    StepVerifier.create(counted)
        .expectNext(1_000)
        .verifyComplete();

AtomicInteger protects increments while multiple rails execute concurrently. sequential() merges the rails before creating the Mono that reads the result. In real tests, avoid reading state before the pipeline completes.

If AtomicInteger is replaced with an int[] or an unsynchronized mutable variable, the test might occasionally pass due to scheduling; that does not prove the code is safe. Race conditions depend on thread timing and may only surface under load or on another machine.

To test sequential state, use concatMap and assert result order:

    StepVerifier.create(
            Flux.range(1, 3)
                .concatMap(value ->
                    Mono.just(value * 10)
                )
        )
        .expectNext(10, 20, 30)
        .verifyComplete();

For complex multithreaded logic, add repeated tests, stress tests, or dedicated concurrency-testing tools. First and foremost, however, design state and ownership clearly; tests cannot turn an unsafe data structure into a safe one.

## 15. Common misconceptions

**Assuming serialized callbacks mean the entire pipeline has only one thread.** Schedulers, inner publishers, and other subscriptions can run on different threads.

**Assuming backpressure protects mutable variables.** Backpressure throttles element counts; it does not lock or synchronize memory.

**Assuming flatMapSequential serializes side effects.** Inner publishers can still run concurrently; the operator mainly preserves output emission order.

**Assuming sequential() fixes races that already happened in parallel().** It merges rails at the point it is placed; upstream side effects may still have executed concurrently.

**Using Atomics for multi-field invariants.** An atomic variable only protects the operations provided on that variable. Use locks or an immutable state replaced atomically when multiple values must update consistently.

**Using ConcurrentHashMap while storing mutable values.** The map protects map structure, not operations on the stored objects.

**Sharing a single accumulator across multiple subscribers.** Each subscription can run concurrently with other subscriptions. Create state inside defer or use a state store with an explicit synchronization mechanism.

**Assuming cancel makes running callbacks vanish immediately.** Cancellation is a request to stop; in-flight work must cooperate and manage resources safely.

## 16. Safe state design checklist

Before adding state or side effects to a pipeline, determine:

1. Does this object belong to a subscription, a rail, a component, or the entire application?
2. How many threads or subscriptions can read/write it simultaneously?
3. Are serialized signals of the same subscriber sufficient to protect the state, or is there external access?
4. Do flatMap, parallel(), or multiple subscriptions introduce concurrency at the update point?
5. Can mutable state be replaced with immutable data and pure transformations?
6. If state is shared, does the invariant require atomics, locks, or a concurrent collection?
7. Which sequential operator fits: concatMap, scan, or a dedicated state store?
8. Can cancellation and shutdown race with an in-flight callback?
9. Do tests verify final invariants instead of relying on incidental thread ordering?

Signal ordering is a key part of the Reactive Streams contract, yet it only governs how a subscriber observes signals within its subscription. Data access safety still depends on state ownership scope, how many threads can access it, and the synchronization mechanism chosen. Combining sequential publishers with isolated state, immutable data, or appropriate synchronization tools allows Reactor pipelines to leverage concurrency without corrupting business state.
