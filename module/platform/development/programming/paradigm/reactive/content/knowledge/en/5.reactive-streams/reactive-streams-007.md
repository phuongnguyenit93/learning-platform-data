# Relationship Between Requested Elements and Emitted Elements

In Reactive Streams, a subscriber controls the rate of receiving data by calling request(n) on a Subscription. The number n represents the number of additional elements the subscriber is ready to receive. The publisher must respect that demand: the total number of elements emitted via onNext must not exceed the total number of elements requested for that subscription.

This rule is the foundation of backpressure. It enables a slow-processing consumer to limit the amount of data forwarded to it, rather than letting the publisher emit unboundedly and grow queues or memory. In the Java ecosystem, Reactor implements this contract for Mono and Flux; operators can coordinate demand between downstream and upstream to throttle a pipeline.

## 1. What Is Data Demand?

When a subscriber receives onSubscribe(subscription), it can call subscription.request(n). This is a request to emit at most n additional elements. Demand is tracked per subscription, because each subscribe call creates an independent control relationship.

For example, if the subscriber calls request(3), the publisher is allowed to emit at most three elements via onNext under current demand. After emitting three elements, the publisher must wait for more demand before emitting the next element. If the subscriber calls request(2), the publisher can emit at most two more elements.

The crucial point is that request(n) indicates **a level of demand**, not a command forcing the publisher to immediately emit n elements. The publisher may emit fewer if the source has little data left, completes early, or encounters an error. If the source has no data, the publisher can send onComplete without emitting any onNext.

Terminal signals do not consume demand. A publisher can send onComplete or onError even when the subscriber has not requested any elements. Demand only bounds the number of onNext emissions.

## 2. Counting Rule Between request and onNext

Think of remaining demand as a counter. Each request(n) with positive n adds n to unfulfilled demand. Each time the publisher emits a valid onNext, remaining demand decreases by one if it is finite.

Example:

| Time | Action | Remaining Demand |
|---|---|---:|
| Start | No elements requested yet | 0 |
| 1 | request(3) | 3 |
| 2 | onNext(A) | 2 |
| 3 | onNext(B) | 1 |
| 4 | request(2) | 3 |
| 5 | onNext(C) | 2 |
| 6 | onNext(D) | 1 |
| 7 | onNext(E) | 0 |

After step 7, the publisher must not emit the next element until it receives another request. The table describes demand for a single subscription; elements A, B, C, D, and E are purely illustrative data.

The rule can be expressed by a general formula:

    remaining_demand = total_requested_demand - emitted_onNext_count

In actual implementations, adding demand must avoid numeric overflow. Reactive Streams specifies that accumulated demand saturates at Long.MAX_VALUE instead of wrapping around into a negative number. Once demand reaches Long.MAX_VALUE, the publisher can treat it as unbounded demand.

Every request(n) must have n greater than 0. A request of 0 or a negative number is an invalid request; the publisher must terminate the subscription with onError passing IllegalArgumentException per contract. On the application side, ensure requested values are always positive and validate calculations before passing the count to request.

## 3. Requested Amount Does Not Mean Guaranteed Emitted Amount

A publisher is bounded by demand, but is not forced to exhaust all demand. Distinguish three quantities:

- **Requested amount:** total elements the subscriber has requested.
- **Emitted amount:** number of times the publisher has called onNext.
- **Remaining demand:** portion of requested demand not yet fulfilled.

For example, a subscriber requests five elements while the source only has two elements. The publisher emits two onNext signals and then onComplete. Remaining demand is not turned into two dummy elements nor does it make the publisher wait for the source to produce more.

Similarly, if the source encounters an error after emitting two elements, the publisher sends onError and terminates. It does not have to emit the missing elements to satisfy the requested count.

Several typical cases:

| Source and Demand | Observable Signals | Explanation |
|---|---|---|
| Request 3, source has at least 3 elements | 3 onNext calls if source keeps emitting, then more data may remain | Demand allows up to 3 elements |
| Request 5, source has only 2 elements | 2 onNext calls then onComplete | Source ends early |
| Request 0, empty source | onComplete after onSubscribe | Terminal signal requires no demand |
| Request 2, source fails before emitting | onError after onSubscribe | Error terminates stream, consumes no demand |
| Request 2, source has plenty of data | At most 2 onNext calls until a new request arrives | Next element must wait for demand |

With Mono, the source emits at most one element. request(1) is enough to allow that element to be emitted; if the Mono is empty, the subscriber only receives onComplete. With Flux, element counts can exceed one, so managing demand and replenishing requests noticeably impacts throughput.

## 4. Accumulating Requests and Unbounded Demand

Multiple request calls accumulate. If a subscriber calls request(2) and then request(3) before the publisher emits data, total demand is five elements. The publisher does not need to wait for each request to be satisfied before accepting the next request.

The following diagram shows how demand accumulates and is consumed:

    request(2) ----+
                  +----> Remaining demand: 5
    request(3) ----+             |
                                 | onNext(item-1)
                                 v
                          Remaining demand: 4
                                 |
                                 | onNext(item-2)
                                 v
                          Remaining demand: 3
                                 |
                              ...

request(Long.MAX_VALUE) is how unbounded demand is requested. This value is useful when the subscriber can process data at the publisher's pace or when manual throttling is unnecessary. However, it removes the demand cap on that subscription; if downstream is slow, intermediate components may still have to hold data or consume resources.

Unbounded demand also does not mean the source necessarily emits infinitely. The publisher can still complete, signal an error, or be canceled. This value only states that the subscriber imposes no limit on the number of elements permitted to be emitted.

## 5. Subscriber Requesting in Batches

A simple throttling approach is to request an initial number of elements, process them, and then request more. For instance, a consumer requests two elements per batch. Once a batch is processed, it replenishes demand for the next batch.

In Reactor, BaseSubscriber allows customizing when request is called:

    import org.reactivestreams.Subscription;
    import reactor.core.publisher.BaseSubscriber;
    import reactor.core.publisher.Flux;

    public class BatchDemandExample {
        public static void main(String[] args) {
            Flux.range(1, 5).subscribe(new BaseSubscriber<Integer>() {
                @Override
                protected void hookOnSubscribe(Subscription subscription) {
                    System.out.println("Subscribed; requesting 2 elements");
                    request(2);
                }

                @Override
                protected void hookOnNext(Integer value) {
                    System.out.println("Received: " + value);

                    if (value % 2 == 0) {
                        System.out.println("Replenishing demand: 2 elements");
                        request(2);
                    }
                }

                @Override
                protected void hookOnComplete() {
                    System.out.println("Source completed");
                }

                @Override
                protected void hookOnError(Throwable error) {
                    System.err.println("Error: " + error.getMessage());
                }
            });
        }
    }

With Flux.range(1, 5), the subscriber initially requests two elements. After receiving the second element, it requests two more; after the fourth element, it requests two more again. The source only has one element left in the final batch, so the publisher emits the fifth element and completes.

Sample output:

    Subscribed; requesting 2 elements
    Received: 1
    Received: 2
    Replenishing demand: 2 elements
    Received: 3
    Received: 4
    Replenishing demand: 2 elements
    Received: 5
    Source completed

If a subscriber only requests two elements and never replenishes demand, the publisher can emit two elements and pause. The subscription remains active; it has not completed because the source cannot emit the next element yet and has not sent a terminal signal. The application must decide when to request more, cancel the subscription, or apply an appropriate timeout policy.

## 6. Relationship Between Downstream and Upstream Demand in Reactor

In a multi-operator pipeline, the final subscriber does not necessarily call request directly on the root source. Each intermediate operator receives demand from downstream and decides how to request data upstream to do its work.

Example:

    Flux.range(1, 100)
        .filter(value -> value % 2 == 0)
        .map(value -> value * 10)
        .subscribe(value -> process(value));

The final subscriber receives filtered and transformed values. A request for one element downstream does not necessarily cause the range source to emit exactly one element, because filter may need to inspect multiple upstream elements to find one matching value. The filter operator can request additional data to compensate for discarded elements, while still guaranteeing that the number of elements emitted downstream does not exceed downstream demand.

This shows that demand is coordinated through the pipeline rather than being a single number copied verbatim across every operator. Operators like buffer can group multiple elements into one batch; flatMap can track multiple inner publishers concurrently; publishOn can use a queue and prefetching to decouple pacing between two schedulers.

### 6.1. Prefetch and Prefetched Data Volume

Some operators proactively prefetch an amount of data to improve throughput. This prefetched amount is commonly called prefetch. It prevents downstream from having to wait for each individual element before starting the next step, yet also means data may be held in internal queues.

For instance, flatMap can process multiple inner publishers concurrently and each inner publisher has a prefetch level. Increasing concurrency or prefetch can improve throughput when downstream has enough capacity, yet can also increase pending data volume and memory pressure.

Therefore, when tuning a pipeline, consider all at once:

- Final subscriber demand.
- Prefetch levels of intermediate operators.
- Number of inner publishers processed concurrently.
- Queue or buffer capacity.
- Speed and limits of downstream services.

Do not conclude that request(1) on a subscriber always means only one element exists in the entire pipeline. It bounds elements emitted to the subscription at that boundary; intermediate operators may have prefetched data held in buffers.

## 7. How Does Backpressure Protect the System?

Suppose a source emits one thousand elements per second, while a consumer can only process one hundred elements per second. Without throttling, the speed mismatch causes backlog to grow steadily. An unbounded queue can exhaust memory; a bounded queue must eventually reject, block, drop, or offload data elsewhere.

Backpressure allows the consumer to signal the amount of data it can receive. With a contract-compliant Reactive Streams source, the publisher does not emit onNext beyond remaining demand. When the consumer is slow and has not requested more, the publisher must slow down or pause emission at that subscription boundary.

However, backpressure does not automatically solve every case:

- It throttles element count, not byte count directly. A very large element can still occupy significant memory.
- External sources such as callback APIs, socket adapters, or sensor devices may not support pausing. The adapter must choose to buffer, drop, keep the latest value, or signal an error.
- Operators with prefetch or buffers can retain prefetched data.
- If the subscriber makes an unbounded request, it has deliberately removed the demand limit at that subscription.

For non-pausable sources, choose a policy matching data semantics. Payment events or order status changes usually cannot be arbitrarily dropped. Location update streams or display metrics may only need the latest value. Bounded buffers fit when absorbing short load bursts with explicit full-buffer behavior.

## 8. Testing the request and onNext Relationship with StepVerifier

StepVerifier lets you set initial demand and replenish requests step by step. This verifies that a publisher does not emit beyond the requested element count.

For example, starting with zero demand, then requesting two, two, and one element in turn:

    import reactor.core.publisher.Flux;
    import reactor.test.StepVerifier;

    StepVerifier.create(Flux.range(1, 5), 0)
        .expectSubscription()
        .thenRequest(2)
        .expectNext(1, 2)
        .thenRequest(2)
        .expectNext(3, 4)
        .thenRequest(1)
        .expectNext(5)
        .verifyComplete();

Here:

1. Initial request is 0 so the verifier has not requested any elements yet.
2. thenRequest(2) allows the publisher to emit two elements.
3. After verifying the first two elements, the verifier requests two more.
4. Finally, the verifier requests one element and verifies the fifth element.
5. verifyComplete confirms the source terminates normally after emitting all data.

You can test a source shorter than demand. The subscriber requests five elements while the source has only two:

    StepVerifier.create(Flux.just("A", "B"), 0)
        .expectSubscription()
        .thenRequest(5)
        .expectNext("A", "B")
        .verifyComplete();

The publisher emits two elements and completes. There is no error because the source does not need to fulfill the entire requested count.

## 9. Common Mistakes When Working with request

**Assuming request(n) is the number of elements the publisher must emit.** It is the maximum permitted emission under current demand. The source may terminate early or signal an error.

**Forgetting that multiple requests accumulate.** request(2) followed by request(3) creates a total demand of five elements if no onNext has consumed demand yet.

**Calling request(0) to pause.** A non-positive value is not a pause command; it is an invalid request leading to onError. To pause, the subscriber simply refrains from requesting more elements.

**Failing to replenish demand after consuming everything.** The publisher stops emitting onNext when finite demand reaches zero. If the subscriber wants to continue, it must call request again.

**Equating downstream demand with whole-pipeline capacity.** Intermediate operators can prefetch and buffer data. Account for internal queues and concurrency when estimating memory.

**Using unbounded demand for every source.** Long.MAX_VALUE is convenient yet offers no protection when a consumer is slow. Only use it when the application can tolerate that consumption pattern.

## 10. Checklist for Reading a Demand-Driven Pipeline

When analyzing a Reactive Streams pipeline, determine:

1. Which Subscription is being controlled and which subscriber owns it?
2. What is the initial demand: zero, finite, or unbounded?
3. Where are additional request calls made, and how much is requested each time?
4. How many onNext signals have been emitted at the observed subscriber boundary?
5. Which operators filter, batch, prefetch, or spawn multiple inner streams?
6. When demand hits zero, will the pipeline wait, buffer, drop, or terminate?
7. Does the source genuinely support backpressure, or does the adapter need a dedicated policy?

Once you can answer these questions, you can predict the maximum number of elements emitted to each subscriber, explain why a pipeline pauses, and choose an appropriate throttling strategy. The relationship between request and onNext is precisely the quantitative mechanism enabling Reactive Streams to coordinate pace between producers and consumers in an asynchronous system.
