# Reactive Streams

## Cumulative Demand, Invalid Requests, and Unbounded Demand

In Reactive Streams, a Subscriber controls the amount of data it wants to receive by calling **Subscription.request(n)**. A single call does not only allow the Publisher to send data at that moment; it adds demand to the subscription's total demand. The Publisher must track the number of elements requested but not yet sent, emit **onNext** only within that limit, and handle invalid requests according to the contract.

Three points to master are: **request** calls accumulate; **request** with a non-positive amount violates the protocol; and **Long.MAX_VALUE** represents unbounded demand. These are core rules for understanding backpressure, reading Reactor behavior, and avoiding inadvertently allowing a pipeline to consume data without bound.

### 1. Demand Is the Number of Elements the Subscriber Is Permitted to Receive

After the Publisher calls **onSubscribe(subscription)**, the Subscriber can request data via **request(n)**. Parameter **n** is the number of additional elements the Subscriber is ready to accept. The Publisher may only send **onNext** when requested demand remains.

For example, if the Subscriber calls **request(3)**, the Publisher may send at most three elements for that subscription. If the source has only two elements, the Publisher can send two **onNext** signals and then terminate with **onComplete**. Remaining demand does not force the Publisher to generate extra data.

Demand is not a byte count, a timeout, or a concurrency count. It counts **onNext** data signals. One element may be tiny or hold a large object; therefore, bounding demand helps control the number of elements requested, though it does not automatically set an exact memory bound.

### 2. Request Calls Accumulate

Each valid **request(n)** call adds **n** to the subscription's demand. The Publisher decrements remaining demand by one unit each time it sends an **onNext**. You can think of it as:

\[
\text{Remaining demand}
=
\text{Total valid requests}
-
\text{Number of onNext sent}
\]

Example:

1. Subscriber calls **request(2)**: Publisher is permitted to send at most two elements.
2. Publisher sends **onNext(A)** and **onNext(B)**: remaining demand is zero.
3. Subscriber calls **request(3)**: Publisher is permitted to send at most three additional elements.
4. In total, the subscription has requested five elements across two calls.

If the Subscriber calls **request(2)** and then immediately calls **request(3)** before the Publisher emits any element, total pending demand is five. If the Publisher already sent two elements before the second call, remaining demand after **request(3)** is three. Thus, distinguish total requested over the lifetime from remaining demand at a given moment.

The diagram below illustrates the case where the first two elements are sent before the next request:

~~~text
request(2) ──> demand = 2
                  |
                  +── onNext(A) ──> demand = 1
                  |
                  +── onNext(B) ──> demand = 0
                                      |
request(3) ───────────────────────────+
                                      v
                                  demand = 3
                                      |
                         onNext(C), onNext(D), onNext(E)
                                      |
                                  demand = 0
~~~

Terminal signals **onComplete** and **onError** do not consume demand. A Publisher can terminate an empty stream without the Subscriber needing to request any elements. Conversely, a Publisher must not send **onNext** exceeding received demand.

### 3. Example of Batch Requesting in Reactor

**BaseSubscriber** lets you actively control demand. By overriding **hookOnSubscribe**, the Subscriber can request an initial amount; after processing an element or group of elements, it requests more:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux<Integer> numbers = Flux.range(1, 5);

numbers.subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(2);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Processed: " + value);

        if (value == 2) {
            request(3);
        }
    }
});
~~~

The Subscriber requests the first two elements. After receiving the second element, it adds three elements of demand. With **Flux.range(1, 5)**, the Publisher can send values 1 through 5 and complete. Calling **request(3)** inside the second element's callback illustrates that the Subscriber can replenish demand once a portion of data has been processed.

In Reactor, convenience **subscribe** forms accepting lambdas usually request unbounded demand. When manual demand control is needed, use **BaseSubscriber** or a custom Subscriber and call **request** according to a specific policy. If you override **hookOnSubscribe** on **BaseSubscriber**, you must call **request(n)** yourself; without requesting data, the stream will not emit **onNext**.

### 4. Testing Cumulative Demand with StepVerifier

**StepVerifier** can set initial demand and request more during the test. This helps verify that the Publisher does not emit beyond demand:

~~~java
StepVerifier.create(Flux.range(1, 5), 2)
    .expectNext(1, 2)
    .thenRequest(3)
    .expectNext(3, 4, 5)
    .verifyComplete();
~~~

The **2** argument sets initial demand to two elements. After verifying the first two values, **thenRequest(3)** requests three more elements. The test confirms all five values are emitted according to the request batches and the stream terminates normally.

You can use the same approach to test a pipeline with **limitRate**, **publishOn**, or combining operators. Distinguish the final Subscriber's demand from how an intermediate operator splits or buffers demand before forwarding upstream. An operator may prefetch a number of elements to work efficiently, yet must still adhere to the contract and configured limits.

### 5. Invalid Request: Amount Must Be Greater Than Zero

Under the Reactive Streams contract, a request is only valid when **n** is greater than zero. If a Subscriber calls **request(0)** or **request(-1)**, the Publisher must signal an error via **onError** with an **IllegalArgumentException**, provided the subscription has not been canceled or terminated.

Example of a violating operation:

~~~java
subscription.request(0); // Invalid: Publisher must signal onError(IllegalArgumentException)
~~~

An invalid request does not mean the Publisher is allowed to ignore it and continue emitting data as normal. The Subscriber should treat this as a protocol error and check its own demand calculation logic. A common mistake is directly passing the result of a calculation that can become zero or negative, such as the remaining element count in an already exhausted page.

Before calling **request**, ensure the requested amount is a positive integer. If the amount to request is computed from a counter or configuration, validate the value before passing it to the subscription. Once a subscription has been canceled or terminated, subsequent requests cannot restart that stream.

### 6. Cumulative Demand and Overflow

Demand is represented using type **long**. When multiple **request(n)** calls are summed, the total can exceed **long**'s representable range. The contract requires demand calculation to saturate at **Long.MAX_VALUE**, preventing addition from wrapping around to a negative number.

For example, if remaining demand is already huge and the Subscriber keeps requesting more, total demand is treated as unbounded once it exceeds representable capacity:

~~~java
long currentDemand = Long.MAX_VALUE - 2;
long nextRequest = 10;

// Saturating demand addition, preventing overflow into a negative number.
long updatedDemand =
    currentDemand > Long.MAX_VALUE - nextRequest
        ? Long.MAX_VALUE
        : currentDemand + nextRequest;
~~~

The snippet only illustrates saturating addition. A real Publisher must also handle concurrency, terminal signals, and cancellation; do not use a plain **long** field if multiple threads can update demand simultaneously without proper synchronization.

### 7. Long.MAX_VALUE Represents Unbounded Demand

A Subscriber can call:

~~~java
subscription.request(Long.MAX_VALUE);
~~~

The value **Long.MAX_VALUE** is interpreted as unbounded demand. The Publisher does not need to wait for the Subscriber to request more after each element and can emit all elements the source provides until completion, error, or cancellation.

Unbounded demand should not be confused with the source having infinite data. A finite **Flux.just(...)** still emits exactly the elements in the source and completes. Likewise, an infinite source can keep emitting until the Subscriber cancels or an error occurs. **Long.MAX_VALUE** only removes the subscription's demand cap; it does not alter how much data the source actually has.

Unbounded demand is convenient for small, finite streams or when the consumer can handle the full emission rate. However, for continuous or high-rate event sources, unbounded requests eliminate backpressure throttling benefits. If downstream is slow or intermediate queues exist, memory and latency can still grow.

### 8. Distinguishing Unbounded Demand from Buffer and Concurrency

These three concepts often appear together yet control different things:

| Mechanism | What Does It Control? | Example |
| --- | --- | --- |
| Demand (**request(n)**) | Number of elements the Publisher is allowed to send | Subscriber requests 20 more elements |
| Buffer / prefetch | Number of elements held temporarily or prefetched at a boundary | **publishOn** uses a queue to decouple upstream and downstream |
| Concurrency | Number of subtasks processed concurrently | **flatMap(mapper, concurrency)** limits active inner publishers |

Requesting unbounded demand does not automatically set buffer or concurrency limits. Conversely, a concurrency limit does not necessarily mean the final subscriber only requests exact element counts equal to concurrency; operators can have their own prefetch and replenishment policies.

When you need to control resources, look at the entire pipeline: emission source, queuing operators, prefetching, concurrent task count, and consumer speed. Inspecting a single **request** call on the final subscriber is not enough to determine total data held in memory.

### 9. Practical Rules

When working with demand in Reactive Streams and Project Reactor, remember:

- Each valid **request(n)** call adds **n** to the subscription's demand.
- Each **onNext** consumes one unit of demand; terminal signals do not consume demand.
- A Publisher must not emit **onNext** when no demand remains.
- **request(0)** and **request(n)** with negative **n** are protocol errors; the Publisher must signal **IllegalArgumentException** via **onError** while the subscription is active.
- Cumulative demand must saturate at **Long.MAX_VALUE** when exceeding the **long** type limit.
- **Long.MAX_VALUE** denotes unbounded demand, not that the source is necessarily infinite.
- Only use unbounded demand when you understand source rate, consumer capacity, and buffers within the pipeline.

Understanding how demand accumulates and is validated helps you read the Publisher–Subscriber contract accurately. It is also the basis for understanding backpressure in later sections: the Subscriber expresses acceptance capacity, the Publisher honors demand, and Reactor operators coordinate prefetching, buffering, and data processing within the resource limits of a Java application.
