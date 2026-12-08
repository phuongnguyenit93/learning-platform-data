# Compatibility Test Kit (TCK) and Limits of Custom Implementations

Reactive Streams defines a small contract for asynchronous data transfer between `Publisher`, `Subscriber`, and `Subscription`. An implementation may work correctly in a few examples yet still violate the contract when a subscriber requests data in batches, calls `cancel()` concurrently while the source emits, or sends an invalid request. The Reactive Streams Technology Compatibility Kit (TCK) provides a compatibility test suite to catch many such specification compliance bugs.

The TCK is especially useful when building libraries, adapters, or a new `Publisher`/`Subscriber`/`Processor` implementation. For typical Java applications, Reactor already provides a Reactive Streams implementation; learners usually need to understand the TCK to know how to evaluate an integrated component or why not to write the protocol from scratch. The TCK does not prove that the whole application is business-correct, fast, leak-free, or performs well under every workload. It tests conformance to protocol rules within the scope of the executed tests.

## 1. What Is the TCK Used to Test?

A TCK is a specification compatibility test suite (Technology Compatibility Kit). In Reactive Streams, the test suite provides test classes and a supporting environment to evaluate the behavior of components implementing the protocol. Instead of writing just one happy-path test, the TCK tests many edge cases and interactions between signals.

Key behavior groups include:

- **Signal ordering:** subscriber receives `onSubscribe` before other signals; `onNext` signals are serialized; after `onComplete` or `onError`, no further data signals may be emitted.
- **Demand:** publisher does not emit more `onNext` signals than the elements the subscriber has requested. Demand accumulates and large values must be handled properly.
- **Invalid requests:** `request(0)` or `request(n)` with negative `n` violates the contract; the publisher must terminate the subscription according to the corresponding error rule.
- **Terminal signals:** normal completion and error are mutually exclusive terminal outcomes; errors must be delivered via `onError` per contract.
- **Cancellation:** publisher must respect cancellation requests and stop emitting data for the canceled subscription, even when cancellation occurs close to signal emission.
- **Safety under concurrent interaction:** request, cancel, and signal emission operations can come from different threads; the implementation must maintain the serialization guarantees required by the specification.
- **Subscriber behavior:** subscriber must receive and handle signals according to the contract, without assuming data will arrive immediately or consist of only a single element.

The TCK tests observable behavior at the protocol boundary. It does not require an implementation to use a specific queue algorithm, executor, or internal data structure. Two implementations can have different architectures yet comply with the same contract.

## 2. Which Components Can Be Tested

Reactive Streams defines three core abstractions and one combined abstraction:

| Component | Responsibility | Testing Focus |
| --- | --- | --- |
| `Publisher<T>` | Issues subscriptions and emits elements along with terminal signals | Test demand, ordering, terminal signals, cancellation, and behavior on errors |
| `Subscriber<T>` | Receives subscription, requests data, and processes signals | Test reactions to `onSubscribe`, `onNext`, `onError`, `onComplete`, and demand management |
| `Subscription` | Provides `request(n)` and `cancel()` for a single registration | Test requested element counts, invalid requests, and cancellation |
| `Processor<T, R>` | Both subscriber upstream and publisher downstream | Test both sides and how data, demand, errors, completion, and cancellation propagate |

In practice, the TCK provides corresponding verification classes for publisher, subscriber, and processor. The publisher test suite is usually the starting point when building a custom data source. For a processor, you must test both receiving data from upstream and emitting data to downstream; testing only one side is insufficient.

An adapter that turns callbacks into a publisher is also a component that must be tested. The adapter must handle registering and unregistering callbacks, propagating errors, bounding or handling buffers, and reflecting cancellation if the source API supports it. Just because an adapter emits a few values in a simple test does not mean it complies with Reactive Streams when a consumer requests element by element or cancels mid-stream.

## 3. Adding the Reactive Streams TCK to a Project

The TCK is typically declared as a test-only dependency. Choose a version compatible with the Reactive Streams API version your project uses and manage it centrally through the project's dependency management.

Maven configuration example:

```xml
<properties>
    <reactive-streams.version>1.0.4</reactive-streams.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.reactivestreams</groupId>
        <artifactId>reactive-streams-tck</artifactId>
        <version>${reactive-streams.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The version in the example is an illustrative baseline; check the version currently used by your project and underlying libraries before adding the dependency. The TCK belongs in test scope because its purpose is verifying implementations during development and CI, not adding a test suite to the application runtime.

Depending on the TCK version and project setup, verification classes may integrate with a specific test runner. Use the exact test framework required by the artifact and make sure CI actually discovers tests extending verification classes. A test class that compiles yet is never executed by the test runner provides no compatibility evidence.

## 4. Testing a Publisher with PublisherVerification

When implementing `Publisher<T>` yourself, the TCK verification class runs a common test suite. With the standard TCK API, `PublisherVerification<T>` requires the implementation to supply a publisher emitting a finite number of elements and a publisher terminating with an error.

Test skeleton example:

```java
public final class CustomPublisherVerification
        extends PublisherVerification<Long> {

    public CustomPublisherVerification() {
        super(new TestEnvironment());
    }

    @Override
    public Publisher<Long> createPublisher(long elements) {
        return customPublisherOf(elements);
    }

    @Override
    public Publisher<Long> createFailedPublisher() {
        return customPublisherThatFails();
    }
}
```

`customPublisherOf` and `customPublisherThatFails` represent project implementations, not built-in TCK APIs. The first publisher must be capable of emitting a finite number of elements matching the test request; the second publisher must represent failure according to the protocol, including subscription ordering and the error signal. Exact abstract methods and constructors must be verified against the specific TCK version in use.

Do not write `createFailedPublisher()` by throwing an exception immediately upon constructing the publisher object. Constructing a publisher and a subscription receiving an error signal are two distinct moments. The test needs to observe the error emitted per protocol when a subscriber subscribes.

The TCK also offers extension points to cap element counts, configure the test environment, or skip certain tests where the API permits. Only alter these settings when there is a clear technical reason. Skipping tests just to turn the build green is not evidence that an implementation complies with the specification.

## 5. Testing Subscribers and Processors

PublisherVerification focuses on the publisher. If your library also provides custom subscribers or processors, use the appropriate verifications for each role.

For a subscriber, tests need to verify that the subscriber:

- Handles `onSubscribe` and retains the subscription properly.
- Does not request more data than the policy it intends to consume.
- Does not assume `onNext` is only called once.
- Distinguishes normal completion from error.
- Does not keep requesting or processing data as though the subscription were still active after canceling.
- Does not break the protocol when internal processing logic fails.

The TCK provides black-box and white-box subscriber verification modes. Black-box mode evaluates behavior through the public interface. White-box mode can use a probe to observe internal interactions under the test protocol. Choose the verification mode matching your level of implementation control and TCK version API.

A processor both receives upstream signals and provides a downstream publisher. When testing a processor, verify that demand propagates in the right direction, downstream cancellation propagates upstream, and errors/completion are forwarded properly. If the processor transforms data, in addition to the TCK you need unit tests for the business transformation; the TCK does not know whether that transformation matches product requirements.

## 6. Bugs the TCK Commonly Helps Catch

Writing a publisher yourself often looks simple: store the subscriber, call `onSubscribe`, and emit `onNext` in a loop. Yet just a few wrong assumptions can break the protocol.

### Emitting Beyond Demand

Suppose the subscriber only calls `request(1)`, yet the publisher immediately emits five elements. The consumer can be overwhelmed and the implementation violates the contract. The publisher must track demand and emit only the permitted number of elements. When accumulating demand, handle overflow safely; do not let negative numbers from overflow cause the publisher to emit or stop wrongly.

### Concurrent Signal Emission

If multiple threads call `onNext` on a subscriber without serialization, the subscriber can receive overlapping callbacks. That violates the signal serialization guarantee. Use a queue and a sequential drain mechanism, or an equivalent design, to ensure signals are emitted in order without concurrent calls to the same subscriber.

### Emitting After a Terminal Signal

After `onComplete` or `onError`, the publisher must not emit any further `onNext` or a second terminal signal. A simple status flag may be insufficient if multiple threads modify state concurrently; guard terminal state transitions atomically.

### Mishandling Invalid Requests

`request(0)` and negative requests must be handled according to the contract, typically with `onError` passing `IllegalArgumentException`. Do not treat them as zero-data requests and carry on normally. At the same time, the publisher must ensure no further elements are emitted after terminating due to error.

### Ignoring Cancellation

If a subscriber cancels yet the publisher keeps emitting indefinitely, the implementation wastes CPU, I/O, or memory for a consumer that no longer exists. Cancellation must be checked at appropriate boundaries, callback sources must be unregistered when possible, and inner publishers/internal tasks must be stopped as feasible.

### Sending null or Wrong Subscription Order

Reactive Streams forbids `null` as an `onNext` element. A publisher must also send `onSubscribe` before other signals. Bugs like this might not appear in happy-path tests if data is always non-null and the source always emits in a favorable order.

## 7. Limits of the TCK

The TCK is an important tool, yet its scope must be understood accurately.

| What the TCK Can Provide Evidence Of | What the TCK Does Not Automatically Prove |
| --- | --- |
| Compliance with the tested Reactive Streams rules | Business correctness of the application |
| Demand and emitted element counts per contract | Good performance across all loads and configurations |
| Signal ordering and terminal signals | Absence of memory leaks across the entire application |
| Cancellation behavior at the tested publisher/subscriber boundary | That every external HTTP request or database operation is retracted |
| Certain concurrent interactions and races simulated by the TCK | Absence of deadlocks or starvation on every execution path |
| Component behavior under the test harness | Correctness of transformation logic, data, and business transactions |

The TCK only tests behaviors exercised by the test suite. It cannot cover every thread schedule, every type of data source, every adapter, or every operational scenario. Passing tests is not a certification that an implementation is completely bug-free. Nor does it replace unit tests, integration tests, load tests, soak tests, leak checks, or production observability.

A publisher can pass the TCK yet still have poor memory design, unbounded buffers, slow algorithms, missing metrics, or mishandled business data. Conversely, a failing TCK test may reflect a non-compliant implementation, or a test harness misconfigured for the source and limits of the implementation. Read the failure reason and stack trace to distinguish product bugs from test configuration errors.

## 8. Why Custom Reactive Streams Implementations Are Often Expensive

A tiny publisher implementation might look like just one subscription and one emission loop. Yet to operate properly in real-world environments, it must coordinate many states simultaneously:

- Demand accumulates, even when `request(n)` is called concurrently with data emission.
- Cancellation can arrive before, during, or after an emission.
- Terminal state transitions only once and no signals are emitted afterward.
- Multiple subscribers may have different demand, consumption rates, and cancellation times.
- Sources can be synchronous, asynchronous, callback-based, I/O-driven, or another publisher.
- Buffers need bounds and explicit overload policies.
- Signals must be serialized per contract, even when the source uses multiple threads.
- External resources and tasks need cleanup upon error or cancellation.

These details interact with one another. For instance, when a subscriber calls `request(1)` right inside `onNext`, the publisher may need to handle new demand while the drain loop is running. If a publisher invokes the subscriber directly from multiple threads, synchronization can cause lock contention or deadlocks. If solved via buffering, the buffer may grow unboundedly when the consumer is slow. If cancellation only sets a flag without unregistering the callback source, external work continues generating data.

Therefore, implementing the protocol yourself should only be considered when you are developing a library or adapter with special requirements that existing implementations do not meet, or when the goal is learning how the protocol works. For business applications, using Reactor or a proven Reactive Streams library substantially reduces risk and maintenance cost.

## 9. If You Must Implement It Yourself, Follow a Process

A disciplined process helps narrow risk:

1. **Read the specification before writing code.** List the rules on subscription, demand, signals, terminal states, cancellation, and serialization.
2. **Define the roles to implement.** Write only the `Publisher`, `Subscriber`, `Processor`, or adapter genuinely needed; avoid reimplementing out-of-scope parts.
3. **Design a state machine.** Define unsubscribed, active, canceled, completed, and failed states; describe valid state transitions.
4. **Design safe demand.** Use overflow-checked addition and ensure emission stays within demand limits.
5. **Serialize signals.** Guarantee `onNext`, `onError`, and `onComplete` are never invoked concurrently on the same subscriber.
6. **Define buffer and overload policies.** Bound memory, specifying whether full means erroring, dropping, keeping latest, or slowing the source.
7. **Tie cancellation to the source.** Unregister listeners, cancel timers, close resources, or stop inner publishers when APIs support it.
8. **Run the TCK in CI.** Every protocol-related change must rerun all relevant verifications.
9. **Add tests beyond the TCK.** Verify business semantics, integration errors, resources, performance, and sustained load.

A simple state machine can be illustrated as follows:

```mermaid
stateDiagram-v2
    [*] --> Active: subscribe / onSubscribe
    Active --> Active: request / onNext
    Active --> Cancelled: cancel
    Active --> Completed: onComplete
    Active --> Failed: onError
    Cancelled --> [*]
    Completed --> [*]
    Failed --> [*]
```

This is a conceptual model for thinking about lifecycle. A real implementation must also handle concurrent operations, zero demand, invalid requests, and races at terminal/cancel moments.

## 10. Separating the TCK from Other Test Layers

A library or application using Reactive Streams should have multiple test layers with distinct goals:

| Test Type | Core Question | Example |
| --- | --- | --- |
| TCK | Does the component comply with the Reactive Streams protocol? | Publisher does not emit beyond demand, honors cancel and terminal signals |
| Unit test | Is the transformation logic correct? | `map`/processor computes totals accurately or filters events properly |
| Integration test | Do adapters and dependencies coordinate properly? | HTTP client cancels request, broker acknowledgements match semantics |
| Load test | How does the system respond under rising load? | Throughput, latency, queue depth, and heap across concurrency levels |
| Soak test | Is the system stable over long periods? | Do buffers, threads, connections, and memory grow continuously? |
| Observability check | Can issues be detected in operations? | Metrics, logs, and tracing for timeouts, cancellations, retries, and errors |

The TCK should run early during implementation development. Unit and integration tests verify concrete application semantics. Load and soak tests require representative environments and data; they cannot be replaced by running the TCK repeatedly.

## 11. When Should You Use an Existing Implementation?

For most Java applications, the goal is processing reactive data streams and I/O, not building a new protocol library. Reactor provides `Mono`, `Flux`, operators, schedulers, error handling, and Reactive Streams integration. Spring WebFlux, WebClient, and compatible adapters can use these types within the application.

Prefer an existing implementation when:

- The problem only needs composing requests, data, or events within the application.
- Primary needs are `Mono`, `Flux`, backpressure, and cancellation at the application level.
- There is no special requirement forcing low-level protocol control.
- The team wants to focus on business logic, testing, and operations rather than maintaining a publisher state machine.

Custom implementation can make sense when writing an adapter for a specialized callback source, integrating hardware or a protocol lacking a suitable library, or developing a foundational library. Even then, confine custom code to the adapter boundary and convert data to Reactor as early as possible. Adapters must be thoroughly tested for demand, cancellation, cleanup, and buffer policies.

## 12. Checklist for Evaluating an Implementation

Before releasing a custom publisher or adapter, verify:

- [ ] `onSubscribe` is sent before other signals.
- [ ] `null` is never emitted via `onNext`.
- [ ] Emission never exceeds requested demand.
- [ ] `request(n)` properly handles both large demand and invalid requests.
- [ ] Signals are serialized and do not overlap on the same subscriber.
- [ ] `onComplete` and `onError` are mutually exclusive and occur only once.
- [ ] No further signals are emitted after terminal state or once cancellation has been processed.
- [ ] Cancellation propagates to callbacks, timers, inner publishers, or I/O when the source supports it.
- [ ] Buffers and queues are bounded, with an explicit overload policy.
- [ ] Resources are released on completion, error, and cancellation.
- [ ] Appropriate TCK suites run in CI and are not arbitrarily skipped.
- [ ] Unit, integration, load, and soak tests cover risks outside the TCK's scope.

The TCK provides systematic evidence that a component complies with the Reactive Streams rules executed by the test suite. It is particularly valuable when writing custom publishers, subscribers, processors, or adapters. However, a passing TCK result is only one part of quality evaluation: applications still need business, integration, performance, resource, and operational testing. For most Java applications, using Reactor and proven adapters helps keep focus on `Mono`/`Flux` pipelines and avoids the burden of maintaining a custom protocol implementation.
