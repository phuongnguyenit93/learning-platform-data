# Consumption Demand via request in Java Flow

Java 9 introduces `java.util.concurrent.Flow`, a set of interfaces standardizing the Reactive Streams model in the JDK. In this model, the subscriber actively informs the publisher how many items it is ready to receive via `Flow.Subscription.request(n)`.

This mechanism is called *backpressure*: the data emission rate is coordinated according to consumption demand. A subscriber can request one item at a time, in batches, or unboundedly. The publisher must respect the granted demand and not emit more items than the subscriber has requested.

This topic focuses on `request`: understanding how demand accumulates, when to request more, how to cancel a subscription, and how `SubmissionPublisher` coordinates buffers with subscriber demand.

## 1. Flow Consists of Publisher, Subscriber, and Subscription

Three core interfaces form a data stream:

- `Flow.Publisher<T>`: source emitting items of type T; subscribers register via `subscribe`.
- `Flow.Subscriber<T>`: receiving side that processes items and receives completion or error signals.
- `Flow.Subscription`: dedicated link between a publisher and a subscriber; the subscriber uses it to request data or cancel the subscription.

Basic sequence:

1. Subscriber calls `publisher.subscribe(subscriber)`.
2. Publisher calls `subscriber.onSubscribe(subscription)` to grant a subscription.
3. Subscriber calls `subscription.request(n)` to grant demand.
4. Publisher emits up to the requested number of items via `onNext(item)`.
5. Subscriber may request more while processing items.
6. The stream terminates with `onComplete()`, or terminates with an error via `onError(error)`.

~~~text
Publisher                 Subscriber
    |                          |
    |<------ subscribe --------|
    |                          |
    |------ onSubscribe ------>|
    |                          |
    |<------- request(2) ------|
    |                          |
    |--------- onNext(1) ----->|
    |--------- onNext(2) ----->|
    |                          |
    |<------- request(2) ------|
    |                          |
    |--------- onNext(3) ----->|
    |--------- onNext(4) ----->|
    |                          |
    |------ onComplete ------->|
~~~

A subscriber receives exactly one subscription per registration. Demand belongs to that subscription; two different subscribers can have different consumption rates and different demand amounts even when receiving data from the same publisher.

## 2. request(n) Represents Demand Amount

Signature:

~~~java
void request(long n)
~~~

`request(n)` informs the publisher that the subscriber can accept up to n additional items. n must be positive.

Example:

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(5);
}
~~~

The subscriber grants permission to receive up to 5 items. The publisher may emit fewer if the data source ends or has no items yet; `request` does not force the publisher to produce data.

### Demand Accumulates

Multiple `request` calls add to the remaining demand:

~~~java
subscription.request(2);
subscription.request(3);
~~~

If no items have been emitted between the two calls, the publisher may emit up to 5 items in total. If some have already been emitted, the new request is added to the remaining demand.

This can be visualized as:

| Operation | Remaining Demand |
|---|---:|
| Initial | 0 |
| `request(2)` | 2 |
| Emit 1 item | 1 |
| `request(3)` | 4 |
| Emit 4 items | 0 |

This is the maximum number of items permitted to be emitted, not a promise that the publisher will emit that exact count immediately.

### Unbounded Request

~~~java
subscription.request(Long.MAX_VALUE);
~~~

`Long.MAX_VALUE` is used to represent unbounded demand. After requesting this, the subscriber no longer throttles the item count using batched requests.

Only use unbounded demand when the subscriber can handle a continuous stream of data and the publisher has appropriate resource mechanisms. Requesting unboundedly does not mean the system has infinite memory or that no source can be overloaded.

## 3. How Does Backpressure Control Consumption Rate?

Suppose a publisher receives data faster than a subscriber can process. If the publisher keeps emitting data regardless of reception capacity, the subscriber can become overloaded or have to store too many items in memory.

Backpressure establishes a contract:

- Subscriber decides how much data it is ready to receive.
- Publisher must not emit beyond the currently available demand.
- Subscriber requests more after finishing processing a portion of data.
- Publisher may hold data in a buffer, slow down emission, or apply a specific policy when no space remains.

Example of a subscriber processing only in batches of 10 items:

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(10);
}

@Override
public void onNext(Event event) {
    process(event);

    if (batchCompleted()) {
        subscription.request(10);
    }
}
~~~

The snippet above illustrates a batched request strategy; `process` and `batchCompleted` are application logic, not Flow API methods.

Do not request more right after every `onNext` if the subscriber is still busy processing a large batch. Choose batch size based on processing time, memory capacity, desired latency, and source emission capability.

## 4. Subscription Lifecycle and Key Rules

### request Must Only Be Called After onSubscribe

Subscriber receives the subscription in the `onSubscribe` callback. This is the usual place to store the subscription and send the initial request:

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1);
}
~~~

Without a subscription, the subscriber has no handle to control demand or cancel the subscription.

### request Must Be Positive

If the subscriber calls `request(0)` or `request(-1)`, that is an invalid request. Under the Flow contract, the publisher must report an error via `onError` with `IllegalArgumentException`.

Do not use 0 to pause. To temporarily stop receiving data, the subscriber simply stops requesting more once current demand is exhausted. When ready, the subscriber calls `request` with a positive number.

### Publisher Must Not Emit Beyond Demand

If the subscriber has requested 2 items, the publisher must not send a third item for that subscription until more demand is requested.

Publisher may emit fewer than demand if no data is available. Demand is an upper bound on `onNext` calls, not a mandatory count.

### Signals for a Subscriber Are Serialized

Calls to `onSubscribe`, `onNext`, `onError`, and `onComplete` for a subscription must follow Flow signal ordering. Publisher must not invoke signals concurrently to the same subscriber. Emission may happen on different threads at different times; subscriber should not assume callbacks always run on the thread that called `subscribe` or `request`.

Avoid performing long blocking work inside callbacks. For heavy processing, offload work to a separate executor and only request more when there is sufficient capacity to accept subsequent data.

## 5. request and cancel

`Flow.Subscription` has two methods:

~~~java
void request(long n);
void cancel();
~~~

`cancel()` asks the publisher to stop emitting data for that subscription:

~~~java
@Override
public void onNext(Event event) {
    if (shouldStop(event)) {
        subscription.cancel();
        return;
    }

    process(event);
    subscription.request(1);
}
~~~

After canceling, the subscriber should not continue requesting data. The publisher will stop sending subsequent signals per the subscription contract, though cancellation may not retract already-started work or an in-flight callback.

Cancel differs from request(0):

- `cancel()` is a request to terminate the subscription.
- `request(0)` is an invalid request and leads to an error signal under the Flow contract.

If a subscriber only wants to temporarily stop receiving more data, use a bounded demand strategy: refrain from calling `request` until ready.

## 6. SubmissionPublisher: Buffered Publisher in the JDK

Java 9 provides `SubmissionPublisher<T>`, an implementation of `Flow.Publisher<T>`. It supports asynchronous data emission via an Executor and temporarily stores items for subscribers in buffers.

~~~java
SubmissionPublisher<Integer> publisher =
    new SubmissionPublisher<>();
~~~

Key operations:

| API | Meaning |
|---|---|
| `subscribe(subscriber)` | Register a subscriber |
| `submit(item)` | Send an item to subscribers |
| `offer(item, ...)` | Attempt to send with a handling policy when the buffer cannot accept |
| `close()` | Stop accepting new items and signal completion after submitted items |
| `closeExceptionally(error)` | Terminate the publisher with an error |
| `getNumberOfSubscribers()` | Current number of subscribers |
| `estimateMinimumDemand()` | Estimate the minimum demand among subscribers |
| `estimateMaximumLag()` | Estimate the maximum lag in buffers |

### Buffers Do Not Replace Demand

When a subscriber has not requested yet, SubmissionPublisher can store items in its buffer. Once the subscriber grants demand, the publisher emits pending items within the requested limit.

If the buffer is full, `submit` may have to wait until space is available. `offer` lets you configure a wait duration and a handler function when an item cannot be accepted. Therefore, backpressure must still work alongside buffer policy and how the producer sends data.

### Independent Demand per Subscriber

When there are multiple subscribers, each subscriber has its own subscription and demand. A slow subscriber does not share the same demand as a fast subscriber. SubmissionPublisher maintains per-subscriber buffer/lag state; the producer needs to consider the impact of slow subscribers on sending data.

`estimateMinimumDemand()` and `estimateMaximumLag()` are estimation metrics for observation, not a synchronization mechanism or a guarantee that state will not change immediately after reading.

## 7. Runnable Java Example: Batched Requests

The example uses `SubmissionPublisher`. The subscriber initially requests 2 items, and after every 2 items requests 2 more. The publisher sends 5 numbers and then closes. `CountDownLatch` ensures the main program waits for the `onComplete` callback before exiting.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowRequestExample {
    public static void main(String[] args) throws InterruptedException {
        SubmissionPublisher<Integer> publisher =
            new SubmissionPublisher<>();
        CountDownLatch completed = new CountDownLatch(1);

        Flow.Subscriber<Integer> subscriber =
            new Flow.Subscriber<Integer>() {
                private Flow.Subscription subscription;
                private int received;

                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    this.subscription = subscription;
                    System.out.println("subscribed; request=2");
                    subscription.request(2);
                }

                @Override
                public void onNext(Integer item) {
                    received++;
                    System.out.println("onNext=" + item);

                    if (received % 2 == 0) {
                        System.out.println("request=2");
                        subscription.request(2);
                    }
                }

                @Override
                public void onError(Throwable error) {
                    System.out.println("onError="
                        + error.getClass().getSimpleName());
                    completed.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("onComplete");
                    completed.countDown();
                }
            };

        publisher.subscribe(subscriber);

        for (int item = 1; item <= 5; item++) {
            publisher.submit(item);
        }
        publisher.close();

        if (!completed.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Subscriber did not complete");
        }
    }
}
~~~

Save in file `FlowRequestExample.java`, compile, and run with Java 9 or higher:

~~~shell
javac --release 9 -Xlint:all FlowRequestExample.java
java FlowRequestExample
~~~

Exact stdout result:

~~~text
subscribed; request=2
onNext=1
onNext=2
request=2
onNext=3
onNext=4
request=2
onNext=5
onComplete
~~~

Explanation:

1. Subscriber receives the subscription and requests 2 items.
2. Publisher sends 1 and 2; initial demand is exhausted.
3. After the second item, subscriber requests 2 more.
4. Publisher sends 3 and 4; subscriber again requests 2 more.
5. Publisher sends the final item 5. Since the producer called `close` and no pending items remain, subscriber receives `onComplete`.
6. Subscriber only receives 5 items, matching the data sent by the producer; the last request may exceed the remaining items.

The example does not depend on specific thread ordering because subscriber callbacks are serialized and the main program awaits the completion signal. In real systems, do not rely on thread names or exact callback timing.

## 8. Choosing the Right Request Strategy

| Strategy | Usage | When Appropriate |
|---|---|---|
| One item at a time | `request(1)`, finish processing then request next | Sequential processing, each item is resource-heavy |
| Batched | `request(batchSize)`, request more when batch is processed | Batch processing, database writes, or grouped network sends |
| Large demand | Request a large finite amount | Subscriber has high processing capacity and source is controlled |
| Unbounded | `request(Long.MAX_VALUE)` | Subscriber can receive continuously and does not need demand throttling |

There is no single optimal batch size for all applications. Consider:

- Memory used to hold pending items.
- Average processing time and its variance.
- Latency acceptable to users.
- Producer's data emission capability.
- Number of subscribers and the slowest subscriber.
- Full-buffer behavior: block, reject, or drop data according to policy.

## 9. Common Pitfalls

- **Forgetting to call request in onSubscribe:** subscriber will receive no items from a Flow-compliant publisher until demand exists.
- **Calling request(0) to pause:** this is an invalid request; simply stop requesting more.
- **Requesting Long.MAX_VALUE in every case:** can bypass throttling capabilities and increase pressure on the subscriber.
- **Thinking request(n) guarantees receiving exactly n items:** n is an upper limit; the publisher may emit fewer.
- **Thinking each request replaces old demand:** requests accumulate onto remaining demand.
- **Confusing demand with items sitting in the buffer:** demand is the permitted emission count; buffer is storage for unconsumed data.
- **Calling cancel and continuing to request:** the subscription has been requested to cancel; do not continue using it.
- **Using cancel to stop the producer globally:** cancel terminates one subscription; the publisher may still have other subscribers.
- **Assuming callbacks run on the thread calling request:** SubmissionPublisher may emit asynchronously via an Executor.
- **Blocking long in onNext:** can slow consumption and impact buffers; offload heavy processing to an appropriate executor and control demand.
- **Treating SubmissionPublisher as an automatic solution against all overload:** you still need to choose buffer size, submit/offer policy, and demand strategy appropriately.

## 10. Official References

- [Flow — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Flow.html): Publisher, Subscriber, Subscription interfaces and signal contract.
- [SubmissionPublisher — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/SubmissionPublisher.html): buffers, submit, offer, close, and demand/lag metrics.
- [JEP 266: More Concurrency Updates](https://openjdk.org/jeps/266): introduces Flow API and SubmissionPublisher in Java 9.
- [Reactive Streams Specification](https://github.com/reactive-streams/reactive-streams-jvm): rules on demand, signals, and backpressure that Flow is based on.
