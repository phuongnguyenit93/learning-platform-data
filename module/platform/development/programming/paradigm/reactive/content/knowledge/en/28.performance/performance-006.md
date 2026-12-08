# Optimizing Operator Chains and Operator Fusion Concepts

## Why does the operator chain affect performance?

In Project Reactor, a pipeline is built by chaining operators such as `map`, `filter`, `flatMap`, `publishOn`, `buffer`, and `reduce`. Each operator expresses a processing step in the data stream. Splitting into steps keeps code readable and composable, yet a pipeline can incur orchestration overhead if there are too many execution boundaries, queues, thread switches, or unnecessary object allocations.

Reactor includes a family of internal optimizations called **operator fusion**. When publishers and operators are compatible, they can cooperate to reduce signal-passing overhead between steps, cut down creating and reading intermediate queues, or allow downstream to pull data directly from upstream under the fusion protocol. As a result, the pipeline preserves its operator-by-operator structure while the runtime executes the chain more efficiently.

Fusion is an internal Reactor optimization. Users generally do not need to call a special operator to enable it, nor should they depend on a specific pair of operators fusing in every version. What matters is understanding which boundaries alter execution, avoiding unnecessary boundaries, and measuring performance on your application's actual Reactor version.

## What is operator fusion?

Normally, an element moves through a pipeline via Reactive Streams signals: upstream invokes `onNext`, the operator performs a transformation, and then forwards the signal to the next operator. For a chain with many operators, naive execution can trigger many callback invocations per element.

With fusion, compatible operators negotiate an internal protocol when a subscription is established. Instead of every element passing through the full callback chain, some operators can share a queue or use an internal pull mechanism so downstream pulls elements as needed. The goal is to lower coordination overhead while preserving observable results under the publisher's contract.

```mermaid
flowchart LR
    A["Source"] --> B["map"]
    B --> C["filter"]
    C --> D["map"]
    D --> E["reduce"]
    E --> F["Subscriber"]
    G["Fusion across compatible operators"] -. "reduces intermediate overhead" .-> B
```

This diagram only illustrates the concept. Fusion does not necessarily collapse an entire pipeline into a single function or eliminate every method call. It is a cooperation protocol among fusion-capable operators; incompatible operators or asynchronous boundaries can change how the optimization applies.

### Fusion does not change data semantics

A fused pipeline and an unfused pipeline must have equivalent business behavior: the same values, contract-compliant ordering, completion/error signals, and cancellation rules. Fusion aims to cut internal execution cost, not alter element counts or skip a processing step.

Do not rely on how many times a lambda is invoked in a specific thread order to determine correctness. Reactor guarantees signals per the Reactive Streams contract, while internal operator coordination can vary across versions or sources. Side effects should be placed in appropriate hooks and never depend on fusion internals.

## Two main fusion forms: SYNC and ASYNC

Reactor can negotiate different fusion modes. Two forms commonly mentioned are synchronous fusion and asynchronous fusion.

| Mode | General meaning | Example scenario |
|---|---|---|
| SYNC fusion | Source holds synchronous data that downstream pulls on demand during drain | Finite sources like `Flux.range` combined with fusion-supporting operators |
| ASYNC fusion | Source or operator places data into a queue; downstream is notified when data is available to pull | Certain asynchronous boundaries and operators with fusion-capable queues |

In SYNC fusion, data can be pulled directly from a synchronous source without creating a separate `onNext` callback chain at every boundary. In ASYNC fusion, upstream can enqueue elements and notify downstream that data is ready; downstream drains the queue according to demand and the negotiated internal protocol.

This is a conceptual description. Protocol details, interfaces, and fusion modes are Reactor implementation internals; normal applications should not implement or force fusion modes via internal APIs. Modes can vary across versions, operators, and source types.

## Synchronous chains are where fusion often helps

A simple `map` and `filter` chain over a synchronous source is an easy example to picture:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<Integer> total = Flux.range(1, 1_000)
    .map(number -> number * 2)
    .filter(number -> number % 3 == 0)
    .map(number -> number + 1)
    .reduce(0, Integer::sum);
```

The `range` source emits a finite sequence. Operators transform and filter elements, and `reduce` computes the sum. Fusion-capable operators can cooperate to reduce overhead when passing elements across each boundary. The code still describes each business step without needing an imperative loop just to avoid callback overhead.

A similar example where order must be preserved:

```java
Flux<String> labels = Flux.range(1, 5)
    .map(number -> "item-" + number)
    .filter(label -> !label.endsWith("3"))
    .map(String::toUpperCase);
```

Fusion does not let `filter` skip conditions or `map` reorder data. It only lets compatible operators coordinate element transfer more efficiently.

## Asynchronous boundaries and publishOn

`publishOn(scheduler)` shifts downstream signal handling onto a scheduler worker. To perform this handoff, Reactor coordinates signals across an asynchronous boundary and typically uses a queue/prefetch. That boundary has a cost: elements may need to be enqueued, threads woken or scheduled, and downstream drains data on another worker.

```java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux<Result> results = Flux.range(1, 1_000)
    .map(this::decode)
    .publishOn(Schedulers.parallel(), 64)
    .map(this::calculate)
    .filter(Result::isValid);
```

`decode` sits before `publishOn`; operators after it execute on a worker from the selected scheduler. The parameter `64` is the prefetch for this boundary, not a limit on total source items or per-second rate. A queue may be used to transfer data to the downstream worker.

There is no need to add `publishOn` after every operator. Without a need to switch schedulers, extra boundaries can add queues and scheduling cost without improving throughput. Place boundaries where workload types actually change or a processing segment needs isolation.

Fusion can still apply on either side of an asynchronous boundary if operators within each segment are compatible. However, do not imagine fusion eliminates the thread switch requested by `publishOn`. The scheduler boundary still coordinates queueing and draining to ensure execution on the right worker.

## subscribeOn is not the same as publishOn

`subscribeOn(scheduler)` orchestrates subscription and upstream source startup on the specified scheduler. It is typically useful when a source starts with a synchronous or blocking call that needs isolation. `publishOn(scheduler)` shifts downstream signal processing from where it appears in the chain onward.

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Record> record = Mono.fromCallable(() -> legacyRepository.load(recordId))
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::toRecordView);
```

`fromCallable` defers the call until subscription; `subscribeOn` moves the blocking operation onto an appropriate scheduler. It does not turn a blocking repository into a non-blocking one and is not a tool for splitting a computation across parallel pieces.

Do not repeat `subscribeOn` at every layer just to "speed things up." A subscription may traverse many operators, yet source scheduling usually only needs to be decided at the boundary where the source starts. To move a downstream segment, place `publishOn` at the right spot. Scheduler switching is not fusion; the two mechanisms solve different problems.

## Which operators can fuse?

Not every operator participates in fusion in the same way. Many core Reactor operators have fusion-capable implementations, especially single-element transforms such as `map` and `filter`. Other operators introduce asynchronous boundaries, buffers, or multiple inner publishers, changing how data is coordinated.

| Operator group | Typical effect | How to think when optimizing |
|---|---|---|
| `map`, `filter` | Can cooperate in fusion with compatible sources and operators | Chain directly when logic is clear; avoid extra boundaries just to "optimize" |
| `doOnNext` and observation hooks | Adds observation behavior; supports fusion depending on operator and position | Keep side effects light; avoid heavy I/O or logging per element |
| `publishOn` | Creates a scheduler switch boundary and queue/prefetch | Use when switching workers is needed; do not add arbitrarily |
| `subscribeOn` | Schedules subscription and source initialization | Use to isolate blocking sources or select source scheduler |
| `flatMap` | Manages multiple inner publishers and concurrency | Set concurrency bounds; do not treat it as simple fusion |
| `buffer`, `window`, `groupBy` | Changes how data is grouped or partitioned; may retain data internally | Evaluate buffer sizes, group counts, and lifecycles |
| `hide` | Hides upstream identity/fuseable capability from downstream | Use for diagnostics or to prevent a specific optimization; never by default |

This table describes general tendencies, not an API guarantee that a specific operator always fuses or always creates a boundary in every version. Internal optimizations can change; check your Reactor version and benchmark on real pipelines.

## hide: creating a boundary to compare or hide the source

`hide()` returns a publisher that conceals certain traits and the identity of the upstream source. One practical effect is preventing downstream from leveraging optimizations based on the source's fuseability. It is useful in tests or diagnostics when comparing fused vs. unfused execution paths.

```java
import reactor.core.publisher.Flux;

Flux<Integer> normal = Flux.range(1, 100)
    .map(number -> number + 1)
    .filter(number -> number % 2 == 0);

Flux<Integer> withoutExposedFusion = Flux.range(1, 100)
    .hide()
    .map(number -> number + 1)
    .filter(number -> number % 2 == 0);
```

Both publishers produce the same observable output. In the second branch, `hide()` keeps downstream from seeing certain source optimization capabilities. Using `hide()` can help test whether results or performance depend on internal optimizations, though it can also forfeit fusion benefits. Do not insert `hide()` in production merely to make a pipeline "clearer" without a concrete reason.

`hide()` is not a synchronization operator, does not copy data, and does not create a cache. Nor does it guarantee that subsequent operators won't fuse with each other; it hides the upstream publisher's traits at that boundary.

## Distinguishing fusion from batching, parallelism, and caching

These concepts may appear together in a pipeline, yet they solve different problems:

| Concept | Goal | Example |
|---|---|---|
| Operator fusion | Reduce coordination overhead across compatible operators | Chain `range().map().filter().map()` |
| Batching | Group multiple elements for batch processing or sending | `buffer(100)` then bulk write |
| Parallelism | Split work so multiple workers process simultaneously | `parallel().runOn(Schedulers.parallel())` |
| Concurrency | Allow multiple inner publishers or I/O operations concurrently | `flatMap(client::fetch, 16)` |
| Caching | Retain results/signals to reuse for later subscribers | `Mono.cache(Duration.ofSeconds(10))` |
| Backpressure | Throttle elements requested by subscriber | `request(n)`, `limitRate(n)` |

Fusion does not group data into business batches, does not add CPU cores, and does not retain results for replay. Batching can cut database round trips at the cost of temporary memory; parallelism can raise CPU throughput while adding coordination cost; caching reduces source accesses while requiring TTL and consistency management. Choose the mechanism matching the bottleneck.

## Avoiding unnecessary execution boundaries

A common pipeline optimization is reviewing how many scheduler switches and queues are actually needed. The following example switches workers multiple times without clear justification:

```java
Flux<View> inefficient = source
    .publishOn(Schedulers.parallel())
    .map(this::decode)
    .publishOn(Schedulers.parallel())
    .map(this::enrich)
    .publishOn(Schedulers.parallel())
    .map(this::toView);
```

If all three steps are short CPU transformations needing no separate isolation, keep them in one execution segment:

```java
Flux<View> simpler = source
    .publishOn(Schedulers.parallel())
    .map(this::decode)
    .map(this::enrich)
    .map(this::toView);
```

This example only illustrates reducing boundaries; it does not prove the second pipeline is always faster. If one step requires blocking isolation, needs a different scheduler, or has fairness requirements, a separate boundary may be necessary. Never merge operators solely to shrink line count; retain boundaries when they express a genuine execution requirement.

### Do not push long CPU-bound work onto the event loop

Fusion does not make a heavy CPU lambda cheap. If an expensive calculation runs on an event loop, it still blocks that event loop. For CPU-bound work, pick an appropriate CPU scheduler and bound active tasks; for blocking APIs, isolate with `boundedElastic` or replace with non-blocking clients. Never use fusion as an excuse to skip scheduler selection.

## Reducing cost inside operator bodies

Fusion only trims part of the overhead between operators. Major costs can sit right inside the functions passed to `map`, `filter`, or `flatMap`. A transformation creating many temporary objects, complex regexes, large payload parsing, or synchronous per-element logging can dominate processing time.

For instance, avoid recomputing the same invariant value for every element when it can be computed once at assembly:

```java
String normalizedPrefix = configuration.prefix().toLowerCase(Locale.ROOT);

Flux<String> names = source
    .map(item -> normalizedPrefix + normalize(item.name()));
```

If a value depends on a request or subscription, do not hoist it into a shared variable just to skip computation. State scope and correctness outweigh minor micro-optimizations. Use `defer` or Reactor Context when data must be created or read per subscription.

Keep callbacks lightweight and non-blocking. When calling a downstream service, model that call as a publisher and compose via `flatMap` with finite concurrency. For database batching, use appropriate grouping operators within memory bounds. For observability, consider sampling or aggregated metrics instead of synchronous logging on every element under high load.

## Measuring performance to confirm gains

You cannot conclude fusion speeds up a pipeline just by counting operators. Outcomes depend on the source, data types, element sizes, scheduler, concurrency level, JVM warm-up, and business logic cost. Measure before and after a change under identical conditions.

A meaningful benchmark should:

1. Use representative data large enough to minimize setup distortion.
2. Separate publisher assembly time from execution time when measuring subscription throughput.
3. Warm up the JVM and run multiple iterations; avoid single-shot measurements.
4. Measure throughput, latency, and allocations/GC, not just single-run total time.
5. Hold scheduler, concurrency, prefetch, and data sizes constant across variants.
6. Compare a normal pipeline against a `hide()` variant only when testing fusion's effect; never use `hide()` as an optimization.
7. Run benchmarks in a low-noise environment and use tools like JMH for JVM microbenchmarks.

Never wrap a single `subscribe()` call in `System.nanoTime()` and treat it as a performance conclusion. A pipeline may run synchronously, asynchronously, or continue after `subscribe()` returns. Benchmarks must await proper terminal signals, control schedulers, and avoid measuring out-of-scope setup costs.

Verification of semantics with `StepVerifier` should stay separate from benchmarking:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> pipeline = Flux.range(1, 10)
    .map(number -> number * 2)
    .filter(number -> number > 10);

StepVerifier.create(pipeline)
    .expectNext(12, 14, 16, 18, 20)
    .verifyComplete();
```

This test verifies values and completion signals. It does not measure performance and does not confirm fusion was enabled. Behavioral testing and performance benchmarking are two separate responsibilities.

## Observing pipelines without skewing measurements

Operators like `log`, `checkpoint`, `doOnNext`, or debug hooks help diagnose signals, yet add overhead. Logging every element on a large stream can cost more time than the core transformation itself. Global debug hooks can also impact assembly and stack trace capture.

During performance measurement, disable heavy instrumentation not belonging to the target production setup, or measure its impact separately. In production, metrics and tracing remain essential, so choose appropriate granularity: count elements, time batches, or sample rather than logging full payloads on every `onNext`.

Do not introspect internal fusion interfaces to drive application behavior. Those interfaces exist for Reactor's internal optimization; depending on them directly can break code across upgrades. Relying on public APIs, metrics, and benchmarks is far more durable.

## Common optimization mistakes

- **Assuming many operators are always slow:** compatible operators can fuse; favor readable pipelines and measure in practice.
- **Assuming fusion removes all cost:** lambda bodies, allocations, boundary queues, schedulers, and I/O still carry costs.
- **Adding `publishOn` after every operator:** each boundary can add queues and scheduling; switch threads only when warranted.
- **Using `subscribeOn` as a parallelization tool:** it schedules subscription/source startup, without splitting items across cores.
- **Confusing fusion with batching:** fusion does not create business batches and does not replace `buffer` or bulk APIs.
- **Using `hide()` in production to "optimize":** it can block fusion optimizations and raise overhead.
- **Assuming an operator always fuses in every version:** fusion capability is an implementation detail varying by operator, source, and version.
- **Using side effects to infer fusion mode:** internal execution can change; side effects should never rely on specific callbacks or threads.
- **Benchmarking without awaiting pipeline termination:** measurements may capture only subscription setup and miss async work.
- **Optimizing operators while ignoring true bottlenecks:** databases, networks, locks, heavy lambdas, or queues usually outweigh callback overhead.

## Operator chain optimization workflow

First, establish measurable goals: throughput, p95 latency, allocations, CPU, or memory. Identify the costly pipeline segment and classify it as CPU-bound, I/O-bound, scheduler wait, or data accumulation. Never restructure code just because an operator chain looks long.

Next, keep compatible synchronous transformations in a clear contiguous segment so Reactor has the opportunity to apply fusion. Remove unnecessary `publishOn` calls, bound concurrency and prefetch on async branches, control buffers, and avoid blocking inside callbacks. Use `hide()` strictly as a diagnostic tool when comparing fused vs. unfused paths.

Finally, verify semantics with `StepVerifier` and measure performance with warmed-up benchmarks using representative data and identical run conditions. Monitor allocations, queues, schedulers, and dependency latency. Operator fusion helps Reactor trim part of operator-chain coordination overhead; overall performance still rests on full pipeline design, workload shape, and the resources the application consumes.
