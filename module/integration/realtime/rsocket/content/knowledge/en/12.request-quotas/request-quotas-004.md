# Procedures for granting, renewing, and consuming quotas

In an RSocket stream, the data receiver does not necessarily consume every item as soon as the sender produces it. Reactive Streams solves this with demand: the Subscriber informs the Publisher how many more items it is ready to receive. Demand can be thought of as an item quota currently granted to a stream.

When opening a request-stream or request-channel, the requester grants initial demand via the initial request N field. When that demand is exhausted or nearly exhausted, the requester sends REQUEST_N to grant more. The responder may emit items only within the remaining demand. This mechanism forms a cycle of granting, consuming, and renewing quotas, helping regulate data flow and bound queued work on the consumer side.

The demand quota here is the number of items allowed to be emitted under the protocol. It differs from business quotas such as 100 requests per minute, per-tenant connection limits, or API cost limits. An application may need both: demand to control data flow and rate limits to protect business resources.

## 1. Demand and the quota of a stream

In Reactive Streams, a Subscriber receives a <code>Subscription</code> through <code>onSubscribe</code>. The Subscriber uses <code>request(n)</code> to request up to <code>n</code> more items. The argument must be positive; calling with 0 or a negative number violates the specification.

Demand is the number of items a Subscriber is still entitled to receive from requests already sent but not yet fulfilled. It is not a guarantee of how many items will definitely be emitted: the Publisher may emit fewer, pause, or terminate before exhausting demand.

Example:

~~~text
Requester                               Responder
    |                                      |
    |--- grant initial demand: 10 -------->|
    |                                      |
    |<------------- item 1 ----------------|
    |<------------- item 2 ----------------|
    |<------------- item 3 ----------------|
    |                                      |
    |--- renew with additional: 5 -------->|
    |                                      |
    |<------------- item 4 ----------------|
    |<------------- item 5 ----------------|
    |                                      |
~~~

After granting 10 items, the requester has permitted the responder to emit at most 10 items under that demand. If the responder has emitted only 3 items, 7 items of unused demand remain. When the requester sends 5 more, total remaining demand becomes 12: the 7 old items plus 5 new items.

Therefore, additional requests are cumulative. If 7 remain and the requester sends 10 more, the new demand is 17, rather than replacing 7 with 10.

## 2. Lifecycle of granting, consuming, and renewing quotas

A flow-control cycle typically has four phases:

~~~text
        OPEN STREAM
            |
            v
   GRANT INITIAL DEMAND
        initial N
            |
            v
      RECEIVE ITEMS
      consume credits
            |
            v
   CHECK REMAINING DEMAND
       /            \
   enough         running low
     |                |
     |                v
     |          SEND REQUEST_N
     |                |
     +<---------------+
            |
            v
   COMPLETE / ERROR / CANCEL
      stop granting more
~~~

**Step 1 — Grant initial demand.** When the requester opens a stream, it determines how much data it can accept immediately and sends that amount in initial request N. This value should be based on the client's processing capacity, memory, and pending task count.

**Step 2 — Consume quota.** Each item emitted by the responder and received by the requester consumes one unit of demand. If 10 were granted and 4 received, remaining demand is 6.

**Step 3 — Renew.** When remaining demand hits a low threshold, the requester sends REQUEST_N with an additional amount. Renewal can be done per item or in batches. Batch renewal typically reduces control frames and helps the responder maintain a steady data stream.

**Step 4 — Terminate.** When the stream completes, emits an error, or is canceled, stop granting demand for that stream. If data must be received again after cancellation or error, the application usually opens a new stream according to its policy.

## 3. Initial request N and REQUEST_N in RSocket

RSocket maps demand to protocol fields:

| Mechanism | Frame | Role |
| --- | --- | --- |
| Initial demand | REQUEST_STREAM or REQUEST_CHANNEL | Grants initial response item count when opening the interaction. |
| Demand renewal | REQUEST_N | Grants additional items for an active stream. |
| Demand cancellation | CANCEL | Stops receiving data on the corresponding stream. |
| Normal completion | PAYLOAD with COMPLETE or corresponding completion signal | Closes the data direction upon completion. |
| Error termination | ERROR | Reports an error and terminates the stream or connection depending on error scope. |

Initial request N and REQUEST_N are per-stream quotas. They are not a shared budget for the entire connection. A connection can carry multiple streams, each with its own demand. Thus, a client can request many items for a critical telemetry stream and fewer items for a UI update stream.

For request-channel, both sides can emit data in both directions. Demand for the response direction and demand for the request direction are two separate regulation flows; granting demand for server-sent data does not automatically grant permission for the client to emit more data to the server.

Request-response has at most one response, so it does not require a multi-item renewal cycle like request-stream. Fire-and-forget has no business response stream, so it does not use response demand the way request-stream does.

At the Java layer, Reactive Streams represents demand using the <code>long</code> type. On the wire, RSocket uses integer fields per the protocol format for REQUEST_N and initial request N; the library is responsible for mapping demand from Java APIs to valid frames. Applications should use <code>Subscription.request</code> or Reactor APIs instead of manually packing frame bytes.

## 4. Calculating remaining demand

To manage the quota, you can use the formula:

\[
\text{remaining demand} =
\text{total granted demand} -
\text{items received}
\]

When granting an additional amount <code>n</code>:

\[
\text{new demand} =
\text{remaining demand} + n
\]

For example, a client sets a demand window of 20 items and a renewal threshold of 5:

| Moment | Remaining demand before action | Action | Remaining demand after action |
| --- | ---: | --- | ---: |
| Open stream | 0 | Grant initial 20 | 20 |
| Receive 8 items | 20 | Consume 8 | 12 |
| Receive 7 more | 12 | Consume 7 | 5 |
| Hit threshold | 5 | Grant 15 more | 20 |
| Receive 12 more | 20 | Consume 12 | 8 |

When demand drops to 5, the client grants 15 more to bring the window back to 20. If the client granted 20 more at this point, demand would rise to 25 and could exceed intended processing capacity.

In code, avoid negative demand caused by decrementing counters past the granted item count. Ensure each item is counted as consumed only once and renew only while the stream remains active.

## 5. Choosing window size and renewal threshold

Window size is the maximum number of items the client allows to be in-flight under granted but unreceived demand. Larger windows reduce REQUEST_N frequency and can improve throughput over high-latency links. However, overly large windows can increase buffering memory and queued items waiting to be processed.

The renewal threshold determines when the client sends additional demand. Renewing only when demand hits 0 can force the responder to wait for a REQUEST_N frame before emitting again. Renewing earlier helps the client sustain a steadier flow, though total pending items must still be controlled.

Factors to consider:

- Average time to process one item.
- Average payload size.
- Memory allocated for queues and buffers.
- Round-trip latency between requester and responder.
- Number of concurrent streams on a connection.
- Throttling capability of the server-side data source.

For example, if each payload averages 4 KB and the application allows up to 500 pending items per stream, raw data can reach roughly 2 MB for that stream alone, excluding object overhead, serializer buffers, and data in schedulers. With 100 streams configured the same way, total potential memory grows substantially.

There is no single optimal window for every application. Start with small values, measure throughput, latency, and memory, then tune based on actual load.

## 6. Batch renewal with Reactor

If the application does not need to manage individual <code>request(n)</code> calls manually, Reactor provides the <code>limitRate</code> operator to regulate upstream demand in batches.

~~~java
Flux<PriceUpdate> prices = requester
    .route("prices.watch")
    .data(new PriceWatchRequest("ACME"))
    .retrieveFlux(PriceUpdate.class)
    .limitRate(32, 8);
~~~

The example above caps upstream demand in batches with a high tide of 32 and a low tide of 8. When demand is consumed down to the appropriate threshold, Reactor requests more items to maintain the window. Read the semantics of your Reactor version when choosing parameters, as this operator adjusts demand rather than limiting requests per second.

If direct control is needed, you can use <code>BaseSubscriber</code>. The example below grants 20 items initially and renews when remaining demand reaches 5:

~~~java
final class WindowedSubscriber<T> extends BaseSubscriber<T> {

    private static final long WINDOW = 20;
    private static final long LOW_WATERMARK = 5;

    private long outstanding;

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        outstanding = WINDOW;
        request(WINDOW);
    }

    @Override
    protected void hookOnNext(T value) {
        outstanding--;
        process(value);

        if (outstanding <= LOW_WATERMARK) {
            long additional = WINDOW - outstanding;
            outstanding += additional;
            request(additional);
        }
    }

    @Override
    protected void hookOnError(Throwable error) {
        log.error("Stream failed", error);
    }

    @Override
    protected void hookOnComplete() {
        log.info("Stream completed");
    }

    private void process(T value) {
        // Process one item before continuing.
    }
}
~~~

In this example, <code>outstanding</code> is the demand granted but not yet consumed. After each item, the counter decreases by one. When 5 or fewer remain, the Subscriber requests the exact amount needed to restore the window to 20.

This example illustrates sequential processing. If <code>process</code> merely submits work to an executor and returns immediately, demand may be renewed before the work actually finishes. In that case, account for both in-flight and queued tasks, or use a pipeline with bounded concurrency and prefetch so the demand window reflects real processing capacity.

## 7. Granting quotas based on processing capacity

A practical way to choose demand is to tie it to how many tasks the client can process concurrently. Suppose the client allows at most 8 running tasks and each task occupies one slot. When a task completes, the slot is freed and the client can grant one more unit of demand.

~~~text
Concurrency limit: 4

Initially:
  demand = 4
  processing = 0

Receive 4 items:
  remaining demand = 0
  processing = 4

One task completes:
  processing = 3
  grant additional demand = 1

Receive new item:
  remaining demand = 0
  processing = 4
~~~

In this model, the client renews after finishing an item rather than immediately upon receiving it. As a result, total running tasks do not exceed the intended limit. If processing is asynchronous, updating slot counts and requesting more demand must be thread-safe when multiple tasks complete nearly simultaneously.

With Reactor, you can use <code>flatMap</code> with bounded concurrency:

~~~java
Flux<Result> results = source
    .flatMap(this::processAsync, 4);
~~~

The concurrency parameter limits how many inner Publishers are subscribed concurrently. The operator also has its own prefetch; when tight memory control is needed, review concurrency, prefetch, and upstream source buffers together.

## 8. When should quota granting stop?

Stop granting further demand in the following situations:

- The stream has received <code>onComplete</code>.
- The stream has received <code>onError</code>.
- The client has called cancel or disposed the subscription.
- The application is shutting down and accepting no new work.
- The tenant or user has had stream permissions revoked.
- Memory, queue depth, or running task count has hit operational limits.

Upon cancellation, the client must release associated resources and propagate cancellation to the source if possible. Once a stream has ended, requesting more cannot reopen the old stream. To continue receiving data, the application must create a new interaction.

## 9. Distinguishing demand credits from business quotas and rate limits

The term "quota" is often used for multiple kinds of limits. In RSocket, distinguish them clearly:

| Mechanism | Unit | Scope | Example |
| --- | --- | --- | --- |
| Reactive demand | Item count | One Subscription or one stream direction | Allow receiving 20 more items. |
| RSocket REQUEST_N | Item count at protocol level | One stream ID | Renew demand for an active stream. |
| Rate limit | Operations per time period | User, tenant, route, or service | At most 100 requests per minute. |
| Concurrency limit | Active tasks | A service, tenant, or resource group | At most 8 concurrent tasks. |
| Payload/queue limit | Bytes or buffered items | Connection, stream, or process | Queue holds at most 1,000 items or 16 MB. |

REQUEST_N does not stop a client from opening thousands of new streams, nor does it limit request-response call frequency per minute. To protect the system from excessive stream creation or overly rapid route calls, add application-layer or gateway quotas/rate limiters.

Conversely, a rate limiter does not replace backpressure. A client can obey 100 requests per minute yet still open a stream emitting millions of items into a slow Subscriber. Demand and rate limits protect two different aspects.

## 10. Handling limits, overflow, and multiple streams

When managing demand with counters, pay attention to these cases:

- Never call <code>request(0)</code> or request negative numbers.
- Never add demand beyond the arithmetic limit of the data type.
- Never renew after the stream has terminated or been canceled.
- Never share a single demand counter across multiple independent streams.
- Never confuse granted item counts with received item counts or in-flight task counts.
- Never treat demand as the number of items the server is guaranteed to send.

In Reactive Streams, cumulative demand is typically handled by saturating at <code>Long.MAX_VALUE</code> rather than overflowing into negative numbers. Spec-compliant libraries are responsible for handling demand addition at the Subscription layer. If building custom counters for an application window, still guard against overflow and update synchronously or atomically.

When there are multiple streams, two layers of limits can be applied:

1. A per-stream quota to regulate that stream's items.
2. A total client or tenant quota to cap total items and tasks across all streams.

For example, a client may have at most 4 streams, each with a 20-item window. The total limit must account for 80 potential items plus buffers and concurrency; if every stream uses its full window, total resources must stay within the client's budget.

## 11. Observing and testing quotas

To evaluate a demand policy, monitor these metrics:

| Metric | Meaning |
| --- | --- |
| Initial demand | Number of items granted when opening a stream. |
| REQUEST_N count | Number of demand renewals. |
| Requested elements | Total items requested. |
| Received elements | Total items received. |
| Outstanding demand | Remaining demand at a point in time. |
| Processing in-flight | Number of items currently being processed. |
| Buffer size | Number of items or bytes waiting in buffers. |
| Cancelled streams | Number of streams canceled by the client. |

Avoid attaching high-cardinality stream IDs or user IDs to metric labels if the metrics system is not designed for it. Use controlled logging or tracing to diagnose a specific stream.

Use <code>StepVerifier</code> to verify that a Publisher does not emit past demand:

~~~java
StepVerifier.create(Flux.range(1, 5), 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenRequest(2)
    .expectNext(4, 5)
    .verifyComplete();
~~~

A thorough test suite should verify:

- The stream emits no items before demand exists.
- Initial request N allows emitting the exact initial amount.
- REQUEST_N supplements demand cumulatively with unused demand.
- Multiple renewals do not cause demand to exceed the intended application window.
- Cancel stops data emission and frees resources.
- Complete or error prevents granting additional demand.
- Multiple streams maintain independent counters and do not consume each other's quotas.
- Concurrency and buffers stay within configured limits under rising load.

## 12. Common mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Stream stalls after a few items | Initial demand ran out and client did not send REQUEST_N. | Check renewal policy and Subscription state. |
| Server emits too many queued items | Large demand window or unbounded buffer/concurrency. | Reduce window, set low-watermark, and bound buffers. |
| Demand grows beyond expectation | Renewing by full window instead of remaining demand. | Compute addition as window minus outstanding. |
| Client slows down despite large demand | Blocking processing callback or congested downstream scheduler. | Optimize processing, offload blocking work to an appropriate scheduler, and measure queues. |
| Quota shared across streams | Shared counter or Subscription. | Manage demand per stream; add a separate total budget if needed. |
| Work continues after cancel | Source did not propagate cancellation or was detached from original Publisher. | Return the Publisher from the handler and chain cancellation to the source. |
| Rate limit fails to stop buffer growth | Confusing rate limit with demand. | Combine rate limit, backpressure, concurrency, and queue limits. |

## 13. Takeaways

- Demand is the number of items a Subscriber is still entitled to receive; additional requests accumulate onto unused demand.
- Initial request N grants the initial quota when opening a stream; REQUEST_N renews demand for an active stream.
- Each stream has its own demand; request-channel has separate throttling for both data directions.
- Demand windows and renewal thresholds should reflect processing speed, latency, payload size, and concurrent stream count.
- Batch renewal reduces control frames; per-item renewal fits when strict bounds on active tasks are required.
- Cancel, complete, and error are stopping points for granting demand on a stream.
- Demand, rate limits, concurrency limits, and queue limits are distinct mechanisms; realtime applications typically need to coordinate all of them.
