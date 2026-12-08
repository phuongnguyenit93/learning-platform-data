# Concurrency Limits, Prefetch, and the Impact of Slow Inner Sources

In **REACTIVE_PROGRAMMING**, we often compose multiple asynchronous Publishers into a pipeline using operators like `flatMap`, `flatMapSequential`, and `concatMap`. Each input element can produce an inner Publisher, such as an HTTP call or database query. When multiple inner Publishers are active together, two parameters to pay attention to are **concurrency limit (concurrency)** and **prefetch count (prefetch)**.

These two parameters influence the number of running tasks, the amount of data requested, and the number of elements that may have to wait in buffers. A slow inner Publisher can occupy a concurrency slot, forcing subsequent input elements to wait; with order-preserving operators, early-completing results may also sit in a buffer waiting for earlier results. Understanding these interactions helps choose the right operator and avoid putting excessive load on downstream services.

## 1. Composing asynchronous streams creates multiple active tasks

Suppose an application reads a stream containing many orders. For each order, the application calls a remote service to fetch delivery information:

```java
Flux<DeliveryInfo> deliveries = orderIds
    .flatMap(id -> deliveryClient.findByOrderId(id));
```

`flatMap` receives each `id`, invokes the mapper function to create an inner Publisher, and merges the elements emitted from those inner Publishers into a single result stream. Because calls can run concurrently, results may arrive in completion order rather than input order.

If upstream emits many `id`s faster than remote calls complete, the operator must control how many inner Publishers are subscribed at once and how data is requested from them. Without a concurrency bound, a large burst of inputs can spawn too many concurrent calls, exhausting connection pools or exceeding service quotas.

## 2. Concurrency limits the number of subscribed inner Publishers

Reactor provides overloads of `flatMap` accepting a concurrency parameter:

```java
Flux<DeliveryInfo> deliveries = orderIds
    .flatMap(id -> deliveryClient.findByOrderId(id), 8);
```

The parameter `8` sets a maximum of eight inner Publishers being processed concurrently at this operator. When an inner Publisher finishes, that slot is freed and the operator can subscribe to the next inner Publisher.

Concurrency acts like a valve regulating active tasks:

```text
Order ID source
       |
       v
    flatMap (concurrency = 3)
       |
       +---- Inner A: slow -----------------+
       +---- Inner B: completes fast -------+----> Merged results
       +---- Inner C: processing -----------+
       |
       +---- Inner D: waiting for a free slot
```

While A, B, and C occupy all three slots, D has not yet been started at that operator. When B finishes, a slot is freed and the operator can proceed with D.

Concurrency does not necessarily equal the number of in-flight network requests in every implementation. An inner Publisher may defer creating a request, emit multiple elements, or represent a multi-step workflow. Still, in the common pattern where each inner Publisher executes one asynchronous request, concurrency is a direct way to bound in-flight requests.

## 3. Prefetch controls the amount of data requested in advance

`prefetch` is the number of elements an operator requests ahead from a Publisher associated with it. It helps keep data ready for the operator to process, reducing idle gaps between elements. In exchange, a large prefetch can increase the amount of data held in buffers.

With `flatMap`, both concurrency and prefetch can be configured:

```java
Flux<DeliveryInfo> deliveries = orderIds
    .flatMap(
        id -> deliveryClient.findByOrderId(id),
        8,   // maxConcurrency: number of concurrently active inner Publishers
        16   // prefetch: number of elements requested ahead from each inner Publisher
    );
```

The two parameters solve two different problems:

- `maxConcurrency` limits the number of inner Publishers subscribed concurrently.
- `prefetch` tunes the number of elements requested in advance from each inner Publisher so the operator can consume them.

When each inner Publisher is a `Mono` emitting at most one element, a prefetch greater than one usually adds little benefit for that inner Publisher itself. With an inner `Flux` emitting multiple elements, prefetch can noticeably affect how much data is pre-fetched and buffered.

With `concatMap`, prefetch has a different meaning at the stream composition boundary: it controls how many outer elements are requested in advance to wait for sequential mapping. `concatMap` subscribes to only one inner Publisher at a time, yet can still pre-request outer elements within the prefetch limit.

## 4. A slow inner source occupies a concurrency slot

Suppose `flatMap` has concurrency 4. Three inner Publishers complete fast, yet the fourth inner Publisher takes 10 seconds to emit its result. The slow inner's slot remains occupied throughout that time. As long as the remaining slots continue freeing up, the operator can still process new elements; one slow inner does not automatically block all other inners in `flatMap`.

However, if all concurrency slots become occupied by slow inner Publishers, new outer elements must wait. While the outer source keeps emitting or earlier stages have buffers, data can accumulate there. A concurrency limit protects downstream from too many concurrent tasks, yet does not eliminate the latency of already-running tasks.

An example with two calls having different completion times:

```java
Flux<Integer> results = Flux.just(1, 2, 3)
    .flatMap(id -> {
        Duration delay = (id == 1)
            ? Duration.ofMillis(300)
            : Duration.ofMillis(100);

        return Mono.delay(delay).thenReturn(id);
    }, 2);
```

The first two inner Publishers start. The Publisher for `2` completes after 100 ms, freeing a slot so the Publisher for `3` can start. The Publisher for `3` can complete before the Publisher for `1`. Therefore, `flatMap` can emit results in the order `2`, `3`, `1`.

This behavior fits when throughput matters more than input order. If results must preserve order, another operator must be chosen, accepting buffering costs or sequential processing.

## 5. Comparing flatMap, flatMapSequential, and concatMap

The three common operators coordinate inner Publishers differently:

| Operator | Concurrent inner Publishers | Result emission order | Impact of a slow inner Publisher |
|---|---:|---|---|
| `flatMap` | Can be many, bounded by concurrency | In order results become ready; can interleave | Slow inner holds one slot; other inners can still emit results |
| `flatMapSequential` | Can be many, bounded by concurrency | Preserves order by outer element | Later inner results completing early may wait in buffer behind slow inner |
| `concatMap` | One inner Publisher at a time | Preserves order | Slow current inner delays subscribing to and processing the next inner |

### `flatMap`: prioritizing completion progress

Choose `flatMap` when results are independent and downstream accepts completion order. A slow inner Publisher does not stop other active inners from emitting data.

### `flatMapSequential`: concurrent while preserving order

`flatMapSequential` subscribes to multiple inner Publishers simultaneously yet emits results in order corresponding to input. If the first inner is slow, results from the second or third inner may already be ready but must wait. They are held in a buffer until preceding results are emitted.

This phenomenon is called head-of-line blocking: an element at the head of the queue delays emitting elements behind it, even though those elements have already completed.

### `concatMap`: serializing work

`concatMap` subscribes to the next inner Publisher only after the current inner finishes. It preserves order and avoids running multiple inner Publishers simultaneously, though a slow inner directly extends the wait time for all elements behind it.

## 6. Buffering and head-of-line blocking in flatMapSequential

Suppose there are three inner Publishers in input order:

```text
Inner 1: ----------------------> result 1
Inner 2: ----> result 2
Inner 3: ------> result 3

Times results are ready: 2, 3, 1
Order downstream needs: 1, 2, 3
```

With `flatMap`, downstream can receive `2`, `3`, `1`. With `flatMapSequential`, results `2` and `3` must wait for result `1`; the buffer holds completed results whose turn to emit has not yet arrived.

If the first inner remains slow for a long time and many subsequent inners complete, the buffer can grow. Concurrency and prefetch bound parts of the process, yet you still must consider the number of pre-fetched elements and their size. Preserving order carries a resource cost when completion times across inner Publishers vary widely.

## 7. Estimating the amount of data that may be held

A rough initial estimate for the data pre-fetched from inner Publishers in `flatMap` is:

\[
\text{Prefetched inner elements} \approx C \times P
\]

Where:

- \(C\) is maximum concurrency.
- \(P\) is prefetch per inner Publisher.

For example, concurrency 8 and prefetch 16 can allow the operator to pre-request on the order of 128 elements from inner Publishers, depending on source semantics and how the operator consumes/emits data.

This only estimates part of the buffering, not a total memory bound. There are also requested outer data, queues of other operators, in-flight elements, auxiliary objects, and buffers in clients or drivers. If elements are large, the same element count can consume vastly different amounts of memory.

Therefore, treat concurrency and prefetch as knobs for tuning pipeline demand and operation, then measure heap, queues, latency, and throughput in a realistic environment.

## 8. Configuring concurrency and prefetch in Reactor

An example fetching customer information from an external service:

```java
Flux<CustomerView> customerViews = orderIds
    .flatMap(
        id -> customerClient.findByOrderId(id)
            .map(customer -> CustomerView.from(id, customer)),
        12,
        4
    );
```

Here, up to 12 inner Publishers are subscribed concurrently; each inner Publisher can be pre-requested up to four elements per the operator's prefetch policy. If the API only returns `Mono<Customer>`, each inner has at most one element, so prefetch 4 does not mean each request produces four customers.

For sequential tasks requiring ordering:

```java
Flux<Receipt> receipts = orderIds
    .concatMap(
        id -> receiptService.createReceipt(id),
        8
    );
```

Only one inner Publisher is subscribed at a time. Prefetch 8 allows the operator to pre-fetch a batch of `id`s from the outer source to reduce gaps between mappings. It does not increase the number of concurrently running `createReceipt` operations.

## 9. Testing the impact of slow inner sources with virtual time

`StepVerifier.withVirtualTime` helps test emission order without waiting on a real clock. The example below simulates the first inner taking 300 ms and the next two inners taking 100 ms:

```java
StepVerifier.withVirtualTime(() ->
        Flux.just(1, 2, 3)
            .flatMap(id -> {
                Duration delay = (id == 1)
                    ? Duration.ofMillis(300)
                    : Duration.ofMillis(100);

                return Mono.delay(delay).thenReturn(id);
            }, 2)
    )
    .expectSubscription()
    .thenAwait(Duration.ofMillis(300))
    .expectNext(2, 3, 1)
    .verifyComplete();
```

With `flatMap`, early-completing results are emitted first. If changed to `flatMapSequential` with the same concurrency and delays, downstream still receives `1`, `2`, `3`, even though `2` and `3` are ready earlier. If changed to `concatMap`, inners run one by one, so total virtual time is roughly 500 ms and the result is also `1`, `2`, `3`.

When using virtual time, construct the pipeline inside the supplier passed to `withVirtualTime` so that time sources like `Mono.delay` use the virtual scheduler installed for the test. Virtual time does not speed up arbitrary blocking calls.

## 10. Choosing concurrency and prefetch by workload characteristics

Do not choose a high concurrency merely to maximize running tasks. If downstream dependencies such as databases or HTTP services are already near their limits, raising concurrency can increase latency and errors instead of improving throughput.

Some selection guidelines:

- **Independent asynchronous I/O:** can use `flatMap` with moderate concurrency to overlap I/O wait times.
- **Need ordering while still running concurrently:** consider `flatMapSequential`, while monitoring buffers and completion-time spread across inner Publishers.
- **Need sequential processing or preserving side-effect order:** use `concatMap`; pick just enough prefetch to avoid over-requesting outer elements.
- **Inner Publisher emits multiple elements:** tune prefetch based on element size, downstream speed, and buffering capacity.
- **Inner Publisher emits only one element:** raising inner prefetch typically brings no corresponding benefit; focus on concurrency and external service limits.
- **Time-based quotas exist:** concurrency does not replace a rate limiter. Add a mechanism to limit requests per second or per time window.

Start with small limits, measure throughput, latency, active inner count, and queues, then adjust gradually. Base limits on the capacity of downstream dependencies rather than just the application's CPU core count.

## 11. Monitoring signs of slow inner Publishers

In operations, the following metrics can be observed:

1. Number of active inner Publishers and active duration of each inner.
2. Wait time from when an outer element arrives until its inner is subscribed.
3. Completion time of inner Publishers and timeout rate.
4. Number of elements waiting in buffers or queues in order-preserving operators.
5. Demand requested upstream, prefetch, and actual number of elements emitted.
6. Input throughput, output throughput, and end-to-end latency.
7. Connection pool status, quotas, and latency of called services.

If concurrency consistently hits the cap and inner duration rises, outer elements will wait longer. If using `flatMapSequential` and the first inner is frequently slow, subsequent results can accumulate in buffers. If using `concatMap`, a slow inner causes the whole chain behind it to wait in sequence.

## 12. Checklist before composing multiple inner Publishers

Before choosing an operator, determine:

1. Must results strictly preserve input order?
2. How many inner Publishers are allowed to be active concurrently?
3. Does each inner Publisher emit one element or multiple elements?
4. At which boundary is prefetch applied and what data could buffers hold?
5. If an inner Publisher is slow or never finishes, how is its concurrency slot released? Are `timeout` or cancellation needed?
6. If preserving order, how long might early-completing results wait and how much memory could they occupy?
7. Can downstream dependencies tolerate the chosen concurrency?
8. Is time-based rate limiting needed in addition to backpressure?

Concurrency controls how many inner Publishers are processed concurrently; prefetch tunes how many elements are requested ahead. `flatMap` prioritizes emitting results when ready, `flatMapSequential` preserves order by potentially buffering early results, and `concatMap` serializes inner Publishers. When slow inner sources exist, this choice determines whether other work keeps progressing, results wait in order, or the entire chain stretches out. Setting sensible bounds and observing buffers helps pipelines balance throughput, ordering, and resources.
