# Distinguishing Hot Streams, Cold Streams, and Replayability in Design

## 1. Why Must We Distinguish Hot, Cold, and Replay?

In **DATAFLOW_PROGRAMMING**, a publisher can emit data to multiple subscribers. Crucial questions are when data starts being produced, which portion of data a new subscriber sees, and whether the system can replay old data after a consumer fails.

Three concepts are often mentioned together yet describe different properties:

- **Cold stream:** each subscriber typically creates its own source execution and receives a sequence of data starting from the beginning of that execution.
- **Hot stream:** the source emits independently of individual subscribers; a subscriber only receives data during the period it is subscribed, unless buffering/replay is provided.
- **Replay:** the ability to re-emit previously emitted data, either for a late subscriber or for reprocessing after an error.

A cold source can rerun when subscribed again without necessarily producing the exact same data if a database has changed. A hot source can retain history so new subscribers can read back. A broker can emit live events while allowing consumers to reread from an offset. Therefore, hot/cold and replayability are not two ends of a single axis.

```mermaid
flowchart TD
    S["Source"] --> C{"Subscription"}
    C -->|Each subscriber creates own source| Cold["Cold execution"]
    C -->|Independent source emission| Hot["Hot shared source"]
    Cold --> R1["Subscriber A: sequence from start"]
    Cold --> R2["Subscriber B: separate execution"]
    Hot --> L["Live subscribers"]
    Hot --> H{"Has history buffer / durable log?"}
    H -->|Yes| Replay["Late subscriber can replay"]
    H -->|No| Miss["Late subscriber misses prior data"]
```

This lesson belongs to the **Flow and Reactive Streams** chapter of the **DATAFLOW_PROGRAMMING** module. The module teaches pipeline design, stream composition, scheduling, backpressure, distributed processing, and implementations with CompletableFuture or Reactive Streams. This lesson focuses on subscription semantics, multicast, replay, caching, retention, and choosing the right model for business requirements.

After this lesson, you will be able to:

- Distinguish cold, hot, and warm/shared streams.
- Distinguish replay on resubscription from replay to late subscribers.
- Understand that the Java Flow API does not prescribe whether a publisher is hot or cold.
- Analyze the impact of multiple subscribers on execution, side effects, and resources.
- Choose among multicast, caching, replay buffers, or durable logs.
- Design backpressure and policies for slow subscribers.
- Use offsets/checkpoints and idempotency for safe replay after failures.
- Write Java 17 examples using Flow.Publisher and SubmissionPublisher.

## 2. What Does a Subscription Determine?

Reactive Streams describe a protocol between Publisher, Subscriber, and Subscription. A Subscriber receives onSubscribe, then requests data via request(n), receives items via onNext, and eventually may receive onComplete or onError.

Subscription is the control boundary for one subscriber's demand and cancellation. It does not by itself answer whether the publisher creates a new source per subscriber or whether multiple subscribers observe a single source.

### 2.1. Publisher Is an Abstraction, Not a Hot/Cold Policy

The Java Flow API provides the interfaces:

- Flow.Publisher<T>
- Flow.Subscriber<T>
- Flow.Subscription
- Flow.Processor<T,R>

Flow.Publisher only defines how to register subscribers and emit signals per protocol. The API does not label a publisher hot or cold, does not require sources to replay, and does not mandate that new subscribers receive historical data.

Two publishers both implementing Flow.Publisher can have very different semantics:

- a publisher that opens a new cursor/file reader on every subscribe;
- a publisher that shares a single socket and emits new events to current subscribers;
- a publisher that reads a log from an offset requested by the subscriber;
- a publisher that retains a recent buffer so new subscribers receive part of the history.

### 2.2. Read the Implementation's Contract

When using a Reactive Streams library, check:

- does the source start running at assembly time or subscription time;
- does each subscriber get its own subscription/source execution;
- do multiple subscribers share a single upstream;
- which items does a late subscriber receive;
- how many items or how long does cache/replay retain;
- does a slow subscriber make the producer wait, buffer, drop, or fail;
- does cancelling one subscriber stop upstream or only remove that subscriber.

Method names like publish, share, cache, or replay suggest behavior, yet exact semantics depend on the library and operator.

## 3. Cold Streams: Each Subscription Gets Its Own Execution

With a cold stream, the source usually starts when a subscriber arrives. Each subscription creates an independent execution, so each subscriber can receive a sequence starting from the beginning of that source.

Example:

```text
Subscriber A subscribes -> read source -> item 1, 2, 3, 4
Subscriber B subscribes -> read source -> item 1, 2, 3, 4
```

If the source is an immutable list, A and B can receive identical values. If the source is a database query, two subscriptions may read two different snapshots because data changed in between.

### 3.1. Cold Source Example

A repository adapter can open a new cursor on each subscribe:

```java
Flow.Publisher<Order> coldOrders =
        subscriber -> {
            OrderCursor cursor = repository.openCursor();
            subscriber.onSubscribe(
                    new CursorSubscription<>(subscriber, cursor));
        };

// Each subscribe call invokes the lambda and opens a new cursor.
coldOrders.subscribe(subscriberA);
coldOrders.subscribe(subscriberB);
```

CursorSubscription is an application adapter responsible for executing demand, cancellation, and closing the cursor. The key point in the example is that openCursor() sits inside subscribe: each subscriber gets its own cursor. Opening the cursor outside and sharing it could make the publisher shared/hot or unicast depending on the implementation.

### 3.2. Cold Does Not Mean Immutable Data

Cold only describes how execution is created upon subscription. It does not guarantee:

- that source data never changes;
- that two subscribers receive byte-for-byte identical results;
- that a subsequent subscription will always succeed;
- that the source can still be reread if retention expired;
- that side effects of the source are not repeated.

For example, a cold publisher calls an API to generate a report on each subscribe. Two subscribers may trigger the API twice and create two different reports. If a source performs side effects, determine whether rerunning is intentional or whether one execution should be shared.

### 3.3. When Does Cold Fit?

- Reading files or datasets that can be reopened.
- Pure computations over existing inputs.
- Queries requiring independent execution per consumer.
- Each subscriber needing independent demand and cancellation.
- Tests needing controlled recreation of data sources.

Cold fits when creating a new execution is desired and the cost/side effects of rerunning have been accounted for.

## 4. Hot Streams: Source Emits Independently of Subscribers

With a hot stream, the producer has its own lifecycle. It can receive events from sockets, sensors, callbacks, brokers, or timers even when no subscriber is attached. A subscriber joins at a point in time and typically only sees events from that point onward.

Example:

```text
Time:       t1       t2       t3       t4       t5
Producer:   A        B        C        D        E
Sub A:               subscribe ---------------->
Sub B:                                  subscribe ->
Sub A sees:            B        C        D        E
Sub B sees:                                  E
```

Late subscriber B does not see A, B, C, or D if the publisher does not retain history. This is a critical property when designing event notifications, live telemetry, and continuous data streams.

### 4.1. Hot Example with SubmissionPublisher

Java 9+'s SubmissionPublisher is a publisher supporting emitting data to currently registered subscribers. It does not replay items submitted before a subscriber registered.

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
try (SubmissionPublisher<String> events =
             new SubmissionPublisher<>(executor, 64)) {
    events.subscribe(subscriberA);
    events.submit("event-1");
    events.submit("event-2");

    // Subscriber B registers after the first two events.
    events.subscribe(subscriberB);
    events.submit("event-3");
}
```

Subscriber A can receive all three events. Subscriber B is only expected to receive events emitted after it successfully registered; the prior two events are not replayed by SubmissionPublisher. When the publisher closes, active subscribers receive a terminal signal per the publisher's lifecycle.

SubmissionPublisher manages per-subscriber buffers and honors each subscription's demand. If a subscriber is slow, its buffer can fill; submit may have to wait, while offer lets the caller choose a handling policy when enqueueing is not possible. Thus, even a hot multicast example still requires capacity and slow-subscriber policies.

### 4.2. Hot Does Not Necessarily Mean Multicast

A hot source can:

- broadcast the same items to all subscribers;
- distribute items among consumers in a group;
- permit only a single subscriber;
- route by specific topics/filters.

Broadcast and competing-consumer are two distinct semantics. In broadcast, each subscriber typically needs to receive every event. In competing-consumer, one event is typically processed by only one consumer in the group. Do not infer semantics merely from a source being hot.

### 4.3. Where Does Data Go When There Are No Subscribers?

Depending on the publisher:

- events are ignored;
- the producer still generates data without storing it;
- data is buffered in memory;
- data is written to a durable log;
- the producer is backpressured or paused;
- the system refuses emission because no consumer exists.

This is part of the data-loss policy and must be documented in the contract.

## 5. Warm/Shared Streams and Connection Timing

Some libraries offer an intermediate model: a source is configured as cold, yet once connected it shares a single upstream execution across multiple subscribers. Common names include connectable, publish, share, or refCount.

### 5.1. Connectable Sources

A connectable source decouples pipeline construction from emission start time:

1. Build the source and operators.
2. Register one or more subscribers.
3. Call connect to start upstream.
4. Subscribers share data from the shared execution.

This avoids the first subscriber starting the source before remaining subscribers have registered.

### 5.2. Share/refCount

A share/refCount operator typically connects upstream when the first subscriber joins and may disconnect when the last subscriber leaves. Details around races, reconnection, and replay depend on the library.

If the last subscriber cancels, upstream may be cancelled. A subsequent subscriber arriving later may start a new execution, resume the old execution, or be unable to reconnect depending on the contract.

### 5.3. Warm Streams Do Not Automatically Provide Replay

Sharing one execution only answers "how many upstreams are running". It does not automatically store history. If late subscribers need previously emitted data, a replay/cache buffer or durable source is needed.

## 6. Replay Has Two Meanings to Separate

In stream discussions, the word replay usually refers to two distinct scenarios:

1. **Replay on resubscription:** the same consumer resubscribes and the source restarts from the beginning or a specified position.
2. **Replay to late subscriber:** a new consumer joins an already-running source and receives part of previously emitted history.

Cold sources often support rerunning on resubscription if the source is rereadable. Hot sources can replay to late subscribers if they keep a buffer or read from a log. The two behaviors are not the same.

### 6.1. Replay on Resubscription

For example, a cold file publisher reopens the file on each subscribe. The first subscriber reads from the first byte; the second subscriber also opens the file and reads from the start. This is a fresh execution, not the publisher retaining history in memory.

With a broker, a consumer can resubscribe from a saved offset or reset the offset to an earlier position. This is replay with position and retention managed by the broker.

### 6.2. Replay to Late Subscribers

A hot publisher with a replay buffer retains the latest N items or retains data for a time window. When a new subscriber joins, the publisher replays the history still in the buffer and then continues sending live events.

Example:

```text
Replay buffer size = 3
History: A, B, C, D, E
Late subscriber joins
Receives: C, D, E, then live F, G, ...
```

The subscriber only receives whatever history is still retained. If all events from the very beginning are needed, a bounded buffer cannot satisfy that.

### 6.3. Replay Is Not Necessarily Deterministic

If the source depends on clocks, randomness, external APIs, mutable databases, or side effects, rerunning can produce different results. For deterministic replay, store inputs/events, logic/schema versions, ordering, and required dependencies.

## 7. Cache, Replay Buffers, and Durable Logs

These mechanisms have different goals:

| Mechanism | Where Stored | History Scope | Durability on Process Death |
|---|---|---|---|
| No storage | None | No replay | No |
| In-memory replay buffer | RAM | Bounded item count or duration | Usually no |
| Cache/replay operator | RAM or cache backend | Per library policy | Depends on backend |
| Append-only file | Local/shared storage | Per retention and cleanup | Depends on storage |
| Durable event log/broker | Replicated storage | Per retention/compaction | Can be high if configured properly |
| Database event table | Database | Per retention/query | Depends on transactions/backups |

### 7.1. Size-Based Replay Buffers

Keeping the latest N items bounds item counts in memory. However, if payloads vary in size, an item-count limit does not guarantee a byte limit. Bounding both item count and total bytes may be necessary.

### 7.2. Time-Based Replay Buffers

Retaining events for T minutes suits subscribers that typically reconnect within a short window. If a consumer disconnects longer than T, it needs a fresh snapshot or must read from a durable source.

### 7.3. Cache and Replay Differ

A cache usually serves previously computed results, with keys, TTLs, and invalidation. A replay buffer retains a sequence of events in emission order. A cache storing "latest value per key" cannot replace event history if consumers must process every state transition.

### 7.4. Durable Logs and Offsets

Broker logs retain records by partition and let consumers read from offsets. Consumer groups can store committed offsets; upon restart, consumers resume from the committed offset per broker semantics. Retention must be long enough for outages, recovery, and backfills.

## 8. Comparing Hot, Cold, Shared, and Replay

| Property | Cold | Hot Without Replay | Shared/Warm | Hot With Replay |
|---|---|---|---|---|
| When source runs | Usually on subscribe | Independent of subscribers | On connect or first subscriber | Independent or on connect |
| Upstream executions | Usually one per subscriber | One shared source | One shared source while shared | One shared source |
| Late subscriber | Runs new execution | Sees only new events | Usually sees only live part | Receives history per policy |
| Source cost | May multiply per subscriber | Shared | Shared | Shared + history storage |
| Cancelling one subscriber | Usually stops that subscriber's execution | Does not necessarily stop source | May affect refCount | Does not necessarily stop source |
| Replay after process restart | Must rerun source if still available | None unless persisted | Depends on source | Durable only if history is durable |
| Example | Query/file publisher | Live notifications | Shared polling | Broker log or replay operator |

No column automatically guarantees exactly-once. Replay can produce duplicates; offset commits, idempotency, or transactions at the sink are needed to manage side effects.

## 9. Multiple Subscribers and Fan-Out

When a publisher broadcasts to N subscribers, each event can generate N deliveries:

\\[
DeliveryRate\\approx EventRate\\times N
\\]

If a source emits 5,000 events/second to 4 subscribers, total deliveries can approach 20,000 items/second, excluding retries or replays.

### 9.1. Cold Fan-Out

If each subscriber creates its own execution, the source can be invoked N times. With database queries or external APIs, this multiplies load and may produce different snapshots.

### 9.2. Hot Multicast

Hot multicast shares a single source execution and distributes items to subscribers. It reduces upstream work, though each subscriber still has its own queue/demand or distribution policy.

### 9.3. One Slow Subscriber

A slow subscriber can:

- backpressure the producer if the source must ensure every subscriber receives everything;
- accumulate its own queue up to capacity;
- have items dropped;
- receive only the latest item;
- be disconnected;
- be moved to a durable log to catch up independently.

No single policy fits every stream. Telemetry can accept drops or latest-value; ledgers/event histories usually require durable retention and replay.

## 10. Backpressure in Cold and Hot Streams

Backpressure expresses demand/capacity and how producers react when consumers fall behind. Hot/cold does not by itself determine the backpressure mechanism.

### 10.1. Cold Streams

With a cold source, each subscriber can have its own demand. The publisher can read from the source only when demand exists, avoiding generating excess data. However, if the source is a blocking query or file reader, the implementation must coordinate demand with I/O and cancellation.

### 10.2. Hot Streams

A hot producer may be unable to stop, such as a sensor or callback from an external system. When subscribers are slow, the publisher needs buffering, dropping, sampling, latest-value, disconnection, or writing to a durable log. If every subscriber must receive everything, the source must be pausable or persist data durably.

### 10.3. Multicast with Uneven Demand

Suppose subscriber A requests 100 items while B requests only 1 item. A multicast publisher must decide whether to:

- wait for B and slow down the entire source;
- buffer separately for B;
- drop for B when its buffer fills;
- split subscribers into independent consumer groups on a durable log.

A shared source does not mean every subscriber progresses at the same pace. Define an explicit slow-consumer policy.

## 11. Ordering and Consistency During Replay

Replay must specify data ordering. With a single stream, emission order can be preserved. Across multiple partitions, a global total order does not necessarily exist; ordering usually exists only within each partition/key.

### 11.1. Snapshot Then Stream Delta

A UI or consumer needing current state can receive a snapshot and then continue with new events. To avoid losing or double-applying events between the two steps, a watermark/version/offset is needed to mark the snapshot boundary.

General pattern:

1. Pin a snapshot at version/offset V.
2. Read the corresponding snapshot.
3. Subscribe to deltas starting from V+1.
4. Deduplicate or check sequences if overlap exists.

If the snapshot and stream do not share a consistency boundary, gaps or duplicates can occur.

### 11.2. Event Time and Processing Time

Replay can run faster than the original rate. Processing time during replay differs from when events actually happened. If logic depends on event time, use timestamps inside events and handle watermarks/late events consistently.

### 11.3. Schemas and Logic Versions

Replaying old data through new code can change results. Schema compatibility, event versioning, and decisions on migration/reprocessing are needed. For audit/financial processing, record logic versions or explainable recomputation rules.

## 12. Safe Replay and Side Effects

Replay can send the same event through a pipeline multiple times. If a sink produces non-idempotent side effects, a replay can create duplicate emails, payments, or records.

### 12.1. Stable Identity

Each event or command needs a stable identity, such as eventId, transactionId, or source partition + offset. Identity must stay intact across retries and replays.

### 12.2. Idempotent Sinks

A sink can:

- upsert by event/business key;
- store an inbox/dedup record in the same transaction as the business update;
- pass an idempotency key to external APIs;
- check version/sequence to discard older events;
- write outputs to staging and commit on checkpoints.

### 12.3. Exactly-Once Requires Considering the Whole Pipeline

A broker may guarantee offsets/transactions within its boundary, yet side effects in databases or HTTP APIs can still duplicate without coordination. Treat sources, operator state, checkpoints, sink commits, and external side effects as a single chain of semantics.

### 12.4. Controlled Replay

Before replaying:

1. Choose offset/range and verify retention.
2. Determine whether the sink overwrites, upserts, or creates new side effects.
3. Preserve event IDs and correlation IDs.
4. Dry-run in staging or isolated outputs.
5. Throttle replay rate to avoid overloading dependencies.
6. Reconcile input/output counts, duplicates, and missing records.

## 13. Choosing a Model by Use Case

| Use Case | Typically Suitable Model | Reason |
|---|---|---|
| Reading a file for each independent request | Cold | Each request gets its own execution |
| Pure computation over a collection | Cold | Can rerun independently |
| Live sensors/notifications | Hot | Source emits in real time |
| Multiple dashboards viewing one feed | Hot multicast/shared | Shares source execution |
| New subscriber needing a few recent events | Replay buffer | Bounded history |
| Audit/ledger needing long-term rereading | Durable log/database event history | Durable retention and offsets |
| API needing precomputed cached results | Cache | Avoids recomputation, has TTL/invalidation |
| Consumer needing to catch up after outage | Durable log + offsets | Replay from saved position |
| One consumer group sharing load | Competing consumers | Each partition/event delivered per group semantics |

### 13.1. UI and Dashboards

Dashboards usually need an initial snapshot followed by live events. Use snapshot + delta stream, a small replay buffer, or a latest-state cache. Do not rely solely on a hot stream without replay if newly opened UIs need current state.

### 13.2. Telemetry and Metrics

Some telemetry accepts drops when subscribers are slow, especially if newer data matters more than history. However, if telemetry is used for billing, auditing, or incident investigation, durable retention is required.

### 13.3. Financial/Event Processing

Prefer durable logs, explicit offsets, idempotent sinks, checkpoints, and reconciliation. An in-memory hot publisher can be used for secondary notifications, but should not be the sole store for events that cannot be lost.

## 14. Java 17: Hot Multicast with SubmissionPublisher

The example below shows a publisher emitting events to current subscribers. A subscriber registering later will not receive previously submitted items.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class HotFlowDemo {
    static final class PrintSubscriber
            implements Flow.Subscriber<String> {
        private final String name;

        PrintSubscriber(String name) {
            this.name = name;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            subscription.request(Long.MAX_VALUE);
        }

        @Override
        public void onNext(String item) {
            System.out.println(name + " received " + item);
        }

        @Override
        public void onError(Throwable error) {
            System.err.println(name + " failed: " + error);
        }

        @Override
        public void onComplete() {
            System.out.println(name + " completed");
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try (SubmissionPublisher<String> publisher =
                     new SubmissionPublisher<>(executor, 32)) {
            publisher.subscribe(new PrintSubscriber("A"));
            publisher.submit("event-1");
            publisher.submit("event-2");

            // B registers after event-1 and event-2.
            publisher.subscribe(new PrintSubscriber("B"));
            publisher.submit("event-3");
            publisher.close();
        } finally {
            executor.shutdown();
        }
    }
}
```

Output callbacks are asynchronous, so log lines between A and B can interleave. Semantically, A registered before the first two events were submitted; B registered afterward, so those two events are not replayed to it. The example focuses on subscription timing and should not be used as a benchmark.

## 15. Java 17: Designing a Cold Publisher per Subscription

A cold publisher must create a new source/cursor on each subscribe call. The snippet below illustrates the source-creation boundary; CursorSubscription is an application-implemented adapter complying with the Flow protocol:

```java
Flow.Publisher<Order> coldOrders =
        subscriber -> {
            OrderCursor cursor;
            try {
                cursor = repository.openCursor();
            } catch (RuntimeException sourceFailure) {
                subscriber.onSubscribe(EmptySubscription.INSTANCE);
                subscriber.onError(sourceFailure);
                return;
            }
            subscriber.onSubscribe(
                    new CursorSubscription<>(subscriber, cursor));
        };

// Two subscriptions open two independent cursors.
coldOrders.subscribe(subscriberA);
coldOrders.subscribe(subscriberB);
```

A protocol-compliant CursorSubscription must:

- emit at most the requested number of items;
- handle invalid request(n) with onError;
- emit no onNext after onComplete/onError/cancel;
- serialize signals to one subscriber;
- close the cursor on completion, error, or cancel;
- avoid keeping cursors open indefinitely when subscribers do not request more.

EmptySubscription is a no-op Flow.Subscription defined by the adapter to guarantee the subscriber receives onSubscribe before onError when opening the cursor fails. This snippet is illustrative wiring; OrderCursor, CursorSubscription, EmptySubscription, and repository are application types, not part of standard Java.

If repository.openCursor creates a new snapshot on each call, two subscribers may read two different snapshots. If business logic requires the exact same snapshot, pass a fixed snapshot/version into the factory.

## 16. Java 17: Distinguishing Replay Using Offsets

A publisher reading from a durable log can take a starting offset per subscriber. The same source can serve live tailing or replay from an older position:

```java
interface EventLog {
    Flow.Publisher<Event> readFrom(long offset);
    long latestOffset();
}

EventLog log = obtainEventLog();

// New consumer: only read new events after current offset.
long liveStart = log.latestOffset() + 1;
Flow.Publisher<Event> live = log.readFrom(liveStart);

// Recovering consumer: reread from committed offset.
long committedOffset = offsetStore.load("billing-consumer");
Flow.Publisher<Event> replay = log.readFrom(committedOffset + 1);
```

EventLog is an application abstraction, not a standard Java Flow interface. The implementation must ensure retention, per-partition ordering, access permissions, and semantics when an offset has expired.

### 16.1. Commit Offsets After Sink Processing

If offsets are committed before the sink writes successfully, crashes can lose events on restart. If the sink writes successfully before committing the offset, events may be replayed and idempotency is required. For stronger guarantees, coordinate source offsets and sink writes transactionally or use inbox/outbox patterns depending on the system.

## 17. Testing and Observing Semantics

Do not test only item values. Test how many times the source runs, subscription timing, received history, demand, and slow-subscriber behavior.

| Test | What to Verify |
|---|---|
| Two cold subscribers | Source factory runs twice |
| Two hot subscribers | Source runs once, both receive live events |
| Late hot subscriber | Does not receive pre-subscription events without replay |
| Late replay subscriber | Receives the retained item/time window |
| Cold resubscribe | Creates a new execution/cursor |
| Durable log resubscribe | Starts from the chosen offset |
| Cancel one subscriber | Verify whether other subscribers are affected |
| Slow subscriber | Buffers, drops, pauses, or disconnects per policy |
| Source failure | Proper terminal error and cleanup |
| Process restart | Only retained data can be replayed |
| Duplicate replay | Sink creates no duplicate side effects |
| Snapshot + delta | No gaps or duplicates outside policy |

### 17.1. Metrics to Track

- active subscriber count;
- subscription start/cancel/terminal counts;
- source execution count;
- incoming and outgoing item/byte rates;
- per-subscriber lag or queue depth;
- replay buffer size/oldest item age;
- dropped item count;
- broker offset lag and retention headroom;
- replay duration and replay throughput;
- duplicate/dedup count;
- source open/close counts and resource leaks.

### 17.2. Alerts

Alert when subscriber lag grows continuously, replay buffers approach capacity, drop rates exceed thresholds, offset lag breaches SLAs, or retention is insufficient for expected outages. With in-memory replay, warn clearly that process restarts erase history.

## 18. Practice Exercises

**Exercise 1 — Cold execution.** A Flow.Publisher opens a new file inside each subscribe call. Two subscribers register on the same publisher. How many file cursors are opened? If the file changes between the two subscriptions, are both subscribers guaranteed to receive identical content?

**Exercise 2 — Hot late subscriber.** SubmissionPublisher has already submitted A, B, and C before a new subscriber registers. Then the publisher submits D. Which item is the new subscriber expected to receive?

**Exercise 3 — Replay terminology.** Explain the difference between a cold source rerunning from the start upon resubscription and a hot source replaying a buffer to a late subscriber.

**Exercise 4 — Shared side effects.** Each subscribe calls an API to generate a report. Three subscribers register. What risk arises if the source is cold? When should a single execution be shared?

**Exercise 5 — Slow subscribers.** A hot publisher broadcasts to three subscribers; two are fast and one is slow. List four usable policies and their trade-offs.

**Exercise 6 — Replay retention.** A broker retains events for 48 hours, yet a consumer experiences a 60-hour outage. Can the consumer replay completely? How should this be handled?

**Exercise 7 — Offsets and side effects.** A consumer writes to a database successfully and then crashes before committing the offset. What happens on restart? What mechanism prevents duplicate writes?

**Exercise 8 — Snapshot + delta.** A dashboard reads a snapshot and then subscribes to live events. Why do the snapshot and stream need a shared version/offset?

**Exercise 9 — Choosing models.** Choose models for live telemetry, an audit ledger, and a dashboard needing current state plus continuous updates. Explain your choices.

### Answer Hints

- **Exercise 1:** Two cursors are opened because the factory runs on each subscribe. If the file changes between openings, the two subscribers can read different content.
- **Exercise 2:** The new subscriber is only expected to receive D; SubmissionPublisher does not replay A, B, and C submitted prior to registration.
- **Exercise 3:** Cold resubscription creates a new source execution; hot late-subscriber replay rereads history retained by the publisher and then continues receiving live events.
- **Exercise 4:** The API may be called three times, generating three reports and extra load. Share one execution when subscribers need the same result/side effect and can share a lifecycle.
- **Exercise 5:** Whole-source backpressure, per-subscriber buffers, drop/sample/latest, or disconnect/offload to a durable log. Choose based on whether item loss is allowed and whether the source can pause.
- **Exercise 6:** Cannot replay completely from the broker if old events expired past retention. Need backups/archives, a new snapshot, or a reconciliation/backfill procedure.
- **Exercise 7:** The event may be redelivered because the offset was uncommitted. Use idempotent upserts, inbox/dedup in the same transaction as database updates, or transactional coordination of offsets and sinks.
- **Exercise 8:** Version/offset establishes a consistent boundary to determine which events are already in the snapshot and which must apply afterward, preventing gaps/duplicates.
- **Exercise 9:** Live telemetry can use a hot stream with drop/latest if loss is acceptable; audit ledgers need durable logs and offset-based replay; dashboards need snapshot + delta or a versioned replay buffer/cache.

## 19. Summary

Cold, hot, shared, and replay describe different facets of lifecycles and data rereadability. Cold typically creates a new execution per subscriber; hot emits independently and late subscribers usually miss prior history without replay; shared/warm shares an upstream execution; replay can mean rerunning a source on resubscription or emitting history to late subscribers.

In **DATAFLOW_PROGRAMMING**, the Java Flow API only defines the Publisher/Subscriber/Subscription protocol; it does not determine hot/cold. Read publisher and library contracts, determine multicast vs. competing-consumer, buffers/retention, backpressure, cancellation, and offsets. For recoverable data, use durable logs/checkpoints and idempotent sinks; for live notifications or telemetry, choose drop/buffer/latest per semantics. Replay must have explicit identity, ordering, retention, and consistency boundaries to reprocess data without introducing business discrepancies.
