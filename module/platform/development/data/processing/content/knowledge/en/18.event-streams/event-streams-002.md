# Push Streams and Pull Streams from a Data Ingestion Perspective

A payment system needs to send `PAID` events to a revenue aggregation pipeline. There are two common ways to organize communication:

- **Push stream:** the event emitter proactively sends data to the receiver—for example, a payment service calls an **HTTP webhook** when a transaction occurs.
- **Pull stream:** the receiver proactively asks the source for new events—for example, a consumer **polls** an event log by partition/offset.

On the surface, both approaches deliver an event to a Java processing step. Yet from an **ingestion** perspective they differ substantially: which side decides when to send, which side limits the rate, who buffers events when the receiver slows down, when receipt is acknowledged, and what happens after a connection drop?

This lesson belongs to the **Event Streams** chapter of the **DATA_PROCESSING** module. We will use the payment example to connect data ingestion with **normalization, filtering, transformation, joins, grouping, and aggregation** using Java Collections and Stream API. At the same time, it analyzes differences across **batch, streaming, and distributed processing**, taking into account **state, time windows, backpressure, failures, replay, and result reconciliation**.

## 1. Push and Pull Describe Initiative at a Boundary

**Push** and **pull** describe *who initiates data transfer across a specific boundary*, not the entire architecture of a system.

| Question | Push | Pull |
| --- | --- | --- |
| Who initiates the data transfer? | Source/producer or an intermediary emitter | Consumer/receiver sends a request |
| What triggers it? | New event, push schedule, subscription notification | Poll command, pull schedule, or next-read request |
| Who usually controls the immediate ingestion pace? | Source must obey signals from the receiving side | Consumer chooses timing, batch size, and read frequency |
| When the receiver is slow? | Needs backpressure/flow control, bounded buffers, retries, or a broker | Consumer reduces polling/in-flight work; source retains backlog if designed to hold it |
| Where does read state typically live? | May require delivery/ack/retry tracking on the sender | Usually has a cursor, checkpoint, offset, or continuation token on the puller |
| Intuitive examples | Webhook, event subscription callback | HTTP polling API, consumer reading a broker by offset |

**A single pipeline can use both simultaneously.** For example:

```mermaid
flowchart LR
    A["Payment service"] -->|"PUSH webhook"| B["Ingress HTTP"]
    B -->|"Durable write"| C["Event log / broker"]
    D["Java consumer"] -->|"PULL poll"| C
    C -->|"Batch/records"| D
    D --> E["Validate → dedup → transform → aggregate"]
```

The webhook from the payment service to ingress is **push**. The consumer fetching records from the broker is **pull**. There is no contradiction: each word describes **one edge of the pipeline**.

> Do not equate "push = real time, pull = batch." A pull consumer can use **long polling** and receive data with low latency; a push system can also batch events before sending.

### 1.1. What "Data Has Arrived" Means Must Be Defined

An event may have:

1. Reached a network card or socket;
2. Been read by an HTTP handler or poll client;
3. Been placed into an in-memory queue;
4. Been durably written to a log/state store;
5. Been normalized/validated and decided upon;
6. Had its business output written to a sink;
7. Had its source progress checkpointed/committed.

These milestones are **not equivalent**. An HTTP `200 OK` response only confirms **what the endpoint's contract defines**; it does not prove the event has contributed to the revenue report. A consumer advancing an offset only indicates progress recorded by a specific mechanism; advancing it too early can lose data after a crash.

To compare push and pull fairly, separate:

- **Delivery:** transferring a record from source to consumer.
- **Durability:** where the event is stored to recover from failures.
- **Processing:** normalization, filtering, deduplication, joining, and computation.
- **Acknowledgement/commit:** signaling which portion of work is complete.
- **Publication:** which output results are visible to downstream consumers.

## 2. Push Streams: Source Sends Proactively, Receiver Must Be Ready

A typical push scenario is a webhook:

```mermaid
sequenceDiagram
    participant P as Payment producer
    participant I as Ingress API
    participant Q as Durable queue
    participant W as Processing worker
    P->>I: POST event E1 + delivery ID
    I->>I: Authenticate, check envelope, enforce size limits
    I->>Q: Durably write event
    Q-->>I: Write succeeded
    I-->>P: HTTP 2xx: received per ingress contract
    W->>Q: Receive event for processing
    W->>W: Validate, dedup, aggregate
    W->>Q: Ack/commit after persisting valid effects
```

In the diagram, ingress **only returns success after durable ingestion is confirmed**. That is a commonly used safe ingestion contract; not every webhook in practice behaves this way.

### 2.1. Advantages of Push

- **Low poll-wait latency** when the producer sends immediately upon event occurrence and the network is healthy.
- No need to send periodic requests only to get "no data yet" responses.
- Fits external sources that only support callbacks/notifications.
- Connections can be decoupled via ingress/broker so workers process and scale independently.

### 2.2. Challenges of Push

- **Bursts:** 10,000 events arriving at once can overwhelm workers, queues, connection limits, or RAM budgets.
- **Receiver unavailability:** the producer needs retry policies, backoff, and a way to retain payloads until acknowledged.
- **No control over external sources:** each partner has its own retry limits, timeouts, and status code semantics.
- **Endpoint security:** must authenticate sources, verify signatures/tokens, mitigate replays, and never trust incoming payloads blindly.
- **Multiple deliveries:** if a success response is lost, the producer may redeliver the same event.

Push does not mean "the source can send as much as it wants." A sound event-receiving server must **bound concurrent connections, payload size, processing time, in-flight items, and queued bytes**, and signal overload via protocol semantics.

### 2.3. ACK in Push: Received or Finished Processing?

Suppose an endpoint receives E1, pushes E1 onto an in-memory `ArrayDeque`, and immediately returns `200`. The server crashes before a worker processes it; E1 vanishes from RAM while the producer was told it succeeded. This is an **early ACK** bug.

Three common designs:

| Response Contract | Considered Complete When? | Requirements |
| --- | --- | --- |
| **Handed off to memory** | Server reads and buffers temporarily in RAM | Suitable only when data loss is explicitly acceptable |
| **Durably ingested** | Event is written to a durable log/inbox | Workers process asynchronously; producer can stop retrying |
| **Business processed** | Sink has written valid effects verifiably | Longer response latency, more complex timeouts/retries |

Never **return `2xx` first and hope** an undurable queue won't lose power if the contract requires zero event loss.

For HTTP webhooks, `429 Too Many Requests` or `503 Service Unavailable` can act as overload signals **if the sender has suitable retry rules**. Check the sender's documentation/agreement: not every webhook source retries every error code, and backoff/delays vary. Do not treat error codes as a durable queue if the producer does not guarantee retention and redelivery.

## 3. Pull Streams: Consumer Proactively Queries the Source

Pull typically takes two forms:

- **Polling API:** periodically calling an endpoint to fetch records or data newer than a cursor/timestamp.
- **Log/broker reading:** consumer requests data by partition/offset, fetches up to a limit per turn, and commits processed progress.

```mermaid
sequenceDiagram
    participant C as Java consumer
    participant B as Event broker
    participant S as Durable sink
    C->>B: poll(partition, offset, maxRecords)
    B-->>C: batch E1, E2, E3
    C->>C: Validate + dedup + aggregate
    C->>S: Write state/results per checkpoint
    S-->>C: Write succeeded
    C->>B: Commit appropriate offset
    C->>B: poll(next offset, maxRecords)
```

### 3.1. Advantages of Pull

- Consumer controls **batch size**, concurrency, and fetch frequency.
- Easy to **pause taking more work** when CPU, state, or sink is overloaded, provided the source holds backlog long enough.
- Can replay a range from a saved **offset/cursor** if the source supports retention and re-reading.
- Well suited for multi-partition ingestion, micro-batching, backfill, or key-grouped consumers.

### 3.2. Challenges of Pull

- **Empty polls:** polling too often wastes requests and CPU when events are sparse; polling too rarely increases latency.
- **Cursor/offset management:** an off-by-one error, skipping an offset range, or committing early can lose data; committing late can trigger replays.
- **Retention:** if the consumer falls behind longer than data retention, log segments may no longer have enough data for replay.
- **Pagination/rate limits:** API cursors may expire, pages may have insertions/deletions mid-pagination, or data may lack a stable order.
- **Partition skew:** one slow partition or hot key can raise latency even while overall throughput looks fine.

### 3.3. Short Polling, Long Polling, and Long-Lived Streams

| Mechanism | Reception Style | Notes |
| --- | --- | --- |
| Short polling | Send periodic requests; source responds immediately | Can cause many empty responses and inter-poll delay |
| Long polling | Send request; source waits until data arrives or timeout | Reduces empty polls; consumer still initiates requests |
| Server-Sent Events | Client opens connection; server emits events over it | Over the open connection, server **pushes** data; needs reconnect and cursor handling |
| WebSocket | Bidirectional after handshake | Must examine **who initiates each message**; don't label the whole connection push or pull |
| Reactive Streams / Flow | Publisher emits up to Subscriber's requested count | Combines **push-style delivery** with **demand-based backpressure** |
| Broker consumer poll | Consumer requests batches by position | Broker stores log and tracks progress per product design |

In Java, `java.util.concurrent.Flow` defines a publisher/subscriber protocol with `Subscription.request(n)`. The source can **call `onNext` to push**, but only according to **demand** requested by the subscriber. That is a counterexample to the belief that "push can never have backpressure."

Conversely, a pull consumer calling `poll` does not mean it has end-to-end backpressure: producers can still write to the broker faster than the consumer reads, causing **lag growth**.

## 4. Push and Pull Do Not Determine Delivery Guarantees

An event E1 can be delivered multiple times or lost in **both models**, depending on ACK, storage, retry, and commit mechanisms.

### 4.1. At-Most-Once, At-Least-Once, Exactly-Once Effect

| Interpretation | Typical Operation | Trade-off |
| --- | --- | --- |
| **At-most-once delivery** | Acknowledge/advance progress before durable effects complete | No duplication along that delivery path, but may lose data |
| **At-least-once delivery** | Acknowledge only after safe processing; failures may redeliver | No loss within guaranteed retention/retry bounds, but duplicates possible |
| **Exactly-once processing effect** | Dedup/transaction/state+sink+source progress coordinated properly | Logical effect occurs once; does not mean network transmitted once |

**Exactly-once is not an automatic property of push or pull.** If a webhook retries E1 due to timeout, or a consumer re-reads E1 after crashing before commit, the processing side must prevent a transaction from being added twice.

### 4.2. Distinguish Three Identifiers

```text
sourceRef          = orders-webhook/request-0082
deliveryAttemptId  = attempt-3
businessEventKey   = (tenantId=T1, eventId=E1)
```

- `sourceRef` traces where a record came from; an offset can serve as a log's source reference.
- `deliveryAttemptId` may change on every redelivery of **the same event**.
- `businessEventKey` is the logical identifier the pipeline uses to prevent double-counting when contracts guarantee stability.

**Do not deduplicate by HTTP request ID if every retry generates a new request ID.** Nor should you deduplicate solely by `eventId` when multiple tenants can generate the same ID. If the source sends two different payloads for the same event key, separate **version conflicts** from **identical duplicates**.

### 4.3. Crash Scenarios and ACK Decisions

```text
A. Receive E1
B. Normalize, dedup
C. Add to state
D. Write result snapshot or durable state
E. Commit offset / return ACK
```

If a crash happens **before D**, there must be a way to re-read E1; unpersisted RAM state cannot save itself. If a crash happens **after D but before E**, E1 may be redelivered; you must know **E1 already took effect at D** to avoid adding it again.

Solutions include **transactions** binding state and progress, **inbox/outbox**, idempotent upserts by key/version, or durable dedup state persisted alongside output. An in-memory `HashSet` is only an algorithmic illustration and is **insufficient after restart**.

## 5. Backpressure, Queues, and Resource Limits

Suppose a source generates `1,200 events/second` while processing completes only `900 events/second`:

```text
inputRate = 1200/s
processingRate = 900/s
backlogGrowth ≈ max(0, 1200 - 900) = 300/s
after 5 minutes ≈ 300 × 300 = 90.000 events
```

This assumes a steady rate; real traffic can burst and some records take far longer to process. If each queued event takes an average of 600 bytes roughly including payload/object, 90,000 records occupy about **54 MB**, excluding other overhead, dedup state, join buffers, GC, and checkpoints.

### 5.1. Push: Bound In-Flight Work and Push Back on Admission

A push ingress gateway should:

1. Bound **concurrent connections**, request size, payload bytes, and queued event count.
2. Authenticate requests and validate schemas/envelopes at the proper stage.
3. Once admitted, write the event to a **durable queue** or process/commit directly per contract.
4. When full, emit backpressure signals (demand, quota, protocol flow control) or return an overload response per agreement.
5. Track metrics: rejected admissions, queue depth, backlog, wait age, and retry rate.

**A full queue is not a valid excuse to silently drop accepted transactions.** A `false` return from `offer()` must be handled. Failing to persist a record after returning success is data loss.

### 5.2. Pull: Throttle Reads Without Losing Offsets

A pull consumer can tune:

- `maxRecords`, `maxBytes`, and concurrent requests/partitions;
- Processing worker count, sink write rate, and queueing between poll and processor;
- Poll frequency, long-poll timeout, and ingestion rate per source quota;
- Commit timing **after durable processing**, never upon buffering in RAM alone.

A log source with finite retention becomes a risk point if the consumer lags persistently: the broker backlog may outlive retention. Hence, **pull makes throttling reads easier, but you still cannot ignore capacity and backlog age**.

### 5.3. Bounded Buffers Count More Than Elements

A limit of `1000 records` is not enough if a single record can carry a 30 MB payload. Set **limits on count, bytes, field lengths, state key count, pending join capacity, and concurrency**.

If a source demands low response latency while the sink is very slow, decoupling ingress and workers with a durable broker helps absorb bursts. Still, a broker is not infinite storage: monitor disk capacity, retention, and end-to-end rate.

## 6. Shared Event Contract for Both Push and Pull

Push and pull paths should not produce different revenue interpretations simply because transport differs. After **safe ingestion**, the same business pipeline should process:

```text
Envelope:
  sourceSystem / sourceRef / partition / offset (if any)
  deliveryAttemptId
  tenantId, eventId, eventTime, ingestedAt
  schemaVersion, payload, integrity/authentication metadata

Domain:
  status: PAID | CANCELLED
  amountVnd: non-negative integer
  businessDay: LocalDate(eventTime at Asia/Ho_Chi_Minh)
  groupKey: (businessDay, tenantId)
```

`ingestedAt` shows when the receiver saw an event; `eventTime` indicates when the business event occurred. Those two clocks can diverge widely during network outages or consumer backlogs. **Do not substitute ingestion date for event date** when dashboards are defined by event time.

### 6.1. Ingestion Differs from Metric Inclusion

After parsing/normalization and validation:

```text
RECEIVED
  ├─ ACCEPTED_UNIQUE ─┬─ INCLUDED_BY_RULE  (PAID)
  │                  └─ EXCLUDED_BY_RULE  (CANCELLED)
  ├─ DUPLICATE_DELIVERY                 (same event key/content)
  └─ REJECTED                           (bad schema, amount, conflicting ID...)
```

In this example, branches are mutually exclusive within the same scope:

```text
received = acceptedUnique + duplicateDeliveries + rejected
acceptedUnique = includedByRule + excludedByRule
sum(group.count) = includedByRule
sum(group.sum) = sum(amountVnd of included events)
```

If there are `PENDING_REFERENCE`, `RETRYING`, or revision updates, the receipt equation must add branches or define an explicit finalization point. **Business REJECTED** (a quarantined contract decision) differs from **transient infrastructure error**: when audit/quarantine cannot be durably written, a record cannot be considered safely handled merely because parsing failed.

### 6.2. Ordering: Offset Is Not Event Time

- Logs usually guarantee **positional order within a partition**, not temporal order across all partitions.
- Webhooks from multiple sources can arrive **out of occurrence order**.
- Batch polls may fetch a slice by cursor while workers process **in parallel** and finish out of order.
- If two records are revisions of the same order, use **revision/version or arbitration rules**; do not assume "last arrived wins" when data arrives skewed.
- Sorting output by event time is a separate processing step, not a built-in guarantee of push or pull.

## 7. Java 17: Two Ingestion Modes, One Business Outcome

The example below uses **the same 10 deliveries** to simulate:

1. **Push:** the source feeds deliveries sequentially into an `ArrayDeque` of capacity 2. When full, the demo **processes one waiting delivery before accepting the next**; the number of limit hits is counted as `backpressureSignals`.
2. **Pull:** the consumer reads deliveries from a simulated log list in **batches of at most 3 records**, then records the cursor after processing the full batch.
3. Both paths share `normalize()` and `IngestionState`; both see one duplicate delivery with a differently formatted timestamp representing the same `Instant`, one invalid amount, and one conflicting event key.
4. Compare group sets, counts, and sums to prove that **different delivery modes do not have to change business outcomes**.

**This is a single-JVM simulation, not an HTTP server, broker, state store, or durable ACK protocol.** Queues and cursors live only in RAM. For real data, sources need retention and replay, and result publication plus checkpoints must coordinate durably. The example intentionally **does not execute build/specialized QA** during authoring.

### 7.1. Dataset

Across the 10 deliveries:

| Delivery | Tenant/eventId | Status | Amount VND | Decision |
| ---: | --- | --- | ---: | --- |
| 1 | T1/E1 | PAID | 100 | ACCEPTED |
| 2 | T1/E2 | PAID | 200 | ACCEPTED |
| 3 | T1/E3 | CANCELLED | 300 | ACCEPTED but EXCLUDED |
| 4 | T2/E1 | PAID | 50 | ACCEPTED, same eventId but different tenant |
| 5 | T1/E4 | PAID | 75 | ACCEPTED, belongs to 28/11 |
| 6 | T1/E5 | PAID | -5 | REJECTED: negative amount |
| 7 | T1/E2 | ` paid ` | 200 | DUPLICATE: same Instant after normalization |
| 8 | T2/E2 | PAID | 25 | ACCEPTED |
| 9 | T1/E6 | PAID | 125 | ACCEPTED |
| 10 | T1/E1 | PAID | 101 | REJECTED: ID conflicts with delivery 1 |

Correct output: **7 unique valid events**, of which **6 PAID** contribute **575 VND** and **1 CANCELLED** is excluded by rule; **1 duplicate**, **2 rejected**. Events are grouped by Vietnam business day and tenant.

### 7.2. Standalone Program

Save the following as `PushPullReceivingDemo.java` for practice:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class PushPullReceivingDemo {
    static final ZoneId BUSINESS_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    static final int PUSH_QUEUE_CAPACITY = 2;
    static final int PULL_BATCH_SIZE = 3;

    record Raw(String tenant, String eventId, String status,
               String amountVnd, String eventTime) {}
    record Delivery(int sourceOffset, Raw payload) {
        String sourceRef() { return "sample-log#" + sourceOffset; }
    }
    record EventKey(String tenant, String eventId) {}
    record Event(EventKey key, String status, BigDecimal amountVnd,
                 Instant eventTime, LocalDate businessDay) {}
    record GroupKey(LocalDate day, String tenant)
            implements Comparable<GroupKey> {
        @Override public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0 ? byDay : tenant.compareTo(other.tenant);
        }
    }
    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(count + other.count, sum.add(other.sum));
        }
    }
    record Decision(String sourceRef, String kind, String reason) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String reason) { super(reason); }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenant(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        return new Event(
            new EventKey(tenant, id), status, amount, time,
            time.atZone(BUSINESS_ZONE).toLocalDate()
        );
    }

    static final class IngestionState {
        final Map<EventKey, Event> unique = new LinkedHashMap<>();
        final Map<GroupKey, Stats> groups = new TreeMap<>();
        final List<Decision> audit = new ArrayList<>();
        long received, accepted, duplicate, rejected, included, excluded;

        void consume(Delivery delivery) {
            received++;
            Event event;
            try {
                event = normalize(delivery.payload());
            } catch (DataProblem ex) {
                rejected++;
                audit.add(new Decision(
                    delivery.sourceRef(), "REJECTED", ex.getMessage()));
                return;
            }

            Event previous = unique.putIfAbsent(event.key(), event);
            if (previous != null) {
                if (previous.equals(event)) {
                    duplicate++;
                    audit.add(new Decision(
                        delivery.sourceRef(), "DUPLICATE", "SAME_EVENT"));
                } else {
                    rejected++;
                    audit.add(new Decision(
                        delivery.sourceRef(), "REJECTED",
                        "CONFLICTING_EVENT_ID"));
                }
                return;
            }

            accepted++;
            audit.add(new Decision(
                delivery.sourceRef(), "ACCEPTED", "VALID_UNIQUE"));
            if (!event.status().equals("PAID")) {
                excluded++;
                return;
            }
            included++;
            GroupKey group = new GroupKey(
                event.businessDay(), event.key().tenant());
            groups.merge(group, new Stats(1, event.amountVnd()), Stats::plus);
        }

        long groupedCount() {
            return groups.values().stream().mapToLong(Stats::count).sum();
        }
        BigDecimal groupedSum() {
            return groups.values().stream().map(Stats::sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
        void checkInvariants() {
            if (received != audit.size()
                    || received != accepted + duplicate + rejected
                    || accepted != unique.size()
                    || accepted != included + excluded
                    || included != groupedCount()) {
                throw new IllegalStateException(
                    "INGESTION_RECONCILIATION_FAILED");
            }
        }
    }

    record PushResult(IngestionState state,
                      int peakQueueSize, int backpressureSignals) {}
    record PullResult(IngestionState state, int polls,
                      int committedExclusiveOffset) {}

    static PushResult simulatePush(List<Delivery> source) {
        ArrayDeque<Delivery> pending = new ArrayDeque<>();
        IngestionState state = new IngestionState();
        int peak = 0;
        int backpressureSignals = 0;

        for (Delivery delivery : source) {
            if (pending.size() == PUSH_QUEUE_CAPACITY) {
                // Simulate source waiting when ingress is full:
                // process one delivery before admitting another.
                backpressureSignals++;
                state.consume(pending.removeFirst());
            }
            pending.addLast(delivery);
            peak = Math.max(peak, pending.size());
        }
        while (!pending.isEmpty()) {
            state.consume(pending.removeFirst());
        }
        return new PushResult(state, peak, backpressureSignals);
    }

    static PullResult simulatePull(List<Delivery> source) {
        IngestionState state = new IngestionState();
        int nextOffset = 0;
        int committedExclusive = 0;
        int polls = 0;

        while (nextOffset < source.size()) {
            int end = Math.min(
                nextOffset + PULL_BATCH_SIZE, source.size());
            // Simulate polling a fixed log segment by position.
            for (int pos = nextOffset; pos < end; pos++) {
                state.consume(source.get(pos));
            }
            // Simulation variable only: no durable checkpoint yet.
            committedExclusive = end;
            polls++;
            nextOffset = end;
        }
        return new PullResult(state, polls, committedExclusive);
    }

    static void assertEquivalent(
            IngestionState pushed, IngestionState pulled) {
        pushed.checkInvariants();
        pulled.checkInvariants();
        if (pushed.received != pulled.received
                || pushed.accepted != pulled.accepted
                || pushed.duplicate != pulled.duplicate
                || pushed.rejected != pulled.rejected
                || pushed.included != pulled.included
                || pushed.excluded != pulled.excluded
                || !pushed.groups.equals(pulled.groups)
                || pushed.groupedSum().compareTo(pulled.groupedSum()) != 0) {
            throw new IllegalStateException("PUSH_PULL_MISMATCH");
        }
    }

    static void report(String mode, IngestionState state) {
        System.out.printf(
            "%s received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d sum=%s%n",
            mode, state.received, state.accepted,
            state.duplicate, state.rejected,
            state.included, state.excluded,
            state.groupedSum().toPlainString());
    }

    public static void main(String[] args) {
        List<Raw> data = List.of(
            new Raw("T1", "E1", "PAID", "100",
                "2026-11-28T17:01:00Z"),
            new Raw("T1", "E2", "PAID", "200",
                "2026-11-28T17:02:00Z"),
            new Raw("T1", "E3", "CANCELLED", "300",
                "2026-11-28T17:03:00Z"),
            new Raw("T2", "E1", "PAID", "50",
                "2026-11-28T17:04:00Z"),
            new Raw("T1", "E4", "PAID", "75",
                "2026-11-28T16:59:00Z"),
            new Raw("T1", "E5", "PAID", "-5",
                "2026-11-28T17:05:00Z"),
            new Raw("T1", "E2", " paid ", "200",
                "2026-11-29T00:02:00+07:00"),
            new Raw("T2", "E2", "PAID", "25",
                "2026-11-28T17:08:00Z"),
            new Raw("T1", "E6", "PAID", "125",
                "2026-11-28T17:10:00Z"),
            new Raw("T1", "E1", "PAID", "101",
                "2026-11-28T17:01:00Z")
        );
        List<Delivery> deliveries = IntStream.range(0, data.size())
            .mapToObj(i -> new Delivery(i, data.get(i)))
            .collect(Collectors.toList());

        PushResult push = simulatePush(deliveries);
        PullResult pull = simulatePull(deliveries);
        assertEquivalent(push.state(), pull.state());

        if (push.state().received != 10
                || push.state().accepted != 7
                || push.state().duplicate != 1
                || push.state().rejected != 2
                || push.state().included != 6
                || push.state().excluded != 1
                || push.state().groupedSum()
                    .compareTo(new BigDecimal("575")) != 0
                || push.peakQueueSize() > PUSH_QUEUE_CAPACITY
                || push.backpressureSignals() != 8
                || pull.polls() != 4
                || pull.committedExclusiveOffset() != 10) {
            throw new IllegalStateException("EXAMPLE_EXPECTATION_FAILED");
        }

        report("PUSH", push.state());
        System.out.printf(
            "PUSH peakQueue=%d capacity=%d backpressure=%d%n",
            push.peakQueueSize(), PUSH_QUEUE_CAPACITY,
            push.backpressureSignals());
        report("PULL", pull.state());
        System.out.printf(
            "PULL polls=%d batchSize=%d committedExclusive=%d%n",
            pull.polls(), PULL_BATCH_SIZE,
            pull.committedExclusiveOffset());
        pull.state().groups.forEach((key, stats) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenant(), stats.count(),
                stats.sum().toPlainString()));
        System.out.println("RECONCILIATION=PASS");
    }
}
```

Run in a Java 17 environment when practicing:

```text
javac PushPullReceivingDemo.java
java PushPullReceivingDemo
```

**Expected output:**

```text
PUSH received=10 accepted=7 duplicate=1 rejected=2 included=6 excluded=1 sum=575
PUSH peakQueue=2 capacity=2 backpressure=8
PULL received=10 accepted=7 duplicate=1 rejected=2 included=6 excluded=1 sum=575
PULL polls=4 batchSize=3 committedExclusive=10
2026-11-28 | T1 | count=1 sum=75 VND
2026-11-29 | T1 | count=3 sum=425 VND
2026-11-29 | T2 | count=2 sum=75 VND
RECONCILIATION=PASS
```

**Explanation:**

- `T1/E2` in delivery 7 has differently formatted status text yet the same normalized value and `Instant` as delivery 2, so it is treated as **DUPLICATE** and does not add 200 VND again.
- `T2/E1` does not collide with `T1/E1` because the logical key includes tenant.
- Delivery 6 has a negative amount and delivery 10 shares key `T1/E1` with a different amount; both are **REJECTED** per the example contract.
- The `CANCELLED` event is valid but excluded from revenue; it must not be lumped into the error branch.
- Event `T1/E4` occurred at `16:59Z`, so it still belongs to **November 28 in Vietnam**, even though most other events belong to November 29.
- The push queue never exceeded 2 items; the 8 subsequent admissions after filling forced the simulation to **process first before accepting**.
- Pull used batches 3, 3, 3, 1 and updated `committedExclusive=10`: in 0–9 numbering, position **10 is the next unread boundary**, not a processed delivery.

### 7.3. Limitations of the Demo Program

The program **makes no HTTP requests, reads no Kafka, and writes no database**; the `List` source, queue, and `Map` all reside in memory. It does not guarantee **no data loss after a crash**, even though it prints `RECONCILIATION=PASS`. This only verifies **processing logic across two ingestion paths on the same finite set**.

In production, you must design at least:

- Durable inbox/log for push; sources with clear retries and admission signals.
- Consumer progress/offsets linked with durably written state and sinks.
- Durable deduplication and replay horizon/TTL policies; if the source has **revisions**, do not use simple conflict handling like the demo.
- Byte and payload limits, authentication, checksums, timeouts, and traceable dead-letter/quarantine.
- Real flow control across threads/workers; e.g., `ArrayDeque` is not thread-safe and unsuitable for unsynchronized sharing in multi-threaded servers.
- `Map` and `audit` state in the demo grow with event/key counts. Large sources require state stores, batch checkpoints, partitioning, and proper retention.

### 7.4. From Collections/Stream API to Real Sources

`List.stream()`, `map/filter`, and `Collectors.groupingBy` are powerful when the processed set is **finite and fits in memory**. However, calling `toList()` or `collect(...)` on an unbounded stream will not produce an "always-ready" global result like a stateful/windowed streaming engine.

To ingest real **push**, an adapter can place events into a **bounded durable handoff** before ACKing. To ingest real **pull**, an adapter can poll batches, feed the same `normalize/consume` functions, and commit after sink/state confirmation. The rest of the pipeline can share **the same business logic** rather than building two different money-calculation algorithms.

## 8. Event Time, Windows, and Late Data

**Ingestion** time does not determine which window an event belongs to if metrics use **event time**.

Tumbling window example:

```text
window A = [10:00, 10:05)
window B = [10:05, 10:10)

E1.eventTime   = 10:03
E1.ingestedAt  = 10:12 (receiver recovered after disconnect)

E1 belongs to window A by event time,
not window B merely because it was ingested late.
```

In **push**, webhooks may retry minutes later. In **pull**, a consumer may lag 10 minutes due to a slow sink and then read an old offset. **Both** can produce late or out-of-order data. Never assign an event to a newer window just to hide operational lag.

### 8.1. Windows and Watermarks

- **Event time:** business occurrence timestamp recorded in the event, requiring accurate timezone/offset parsing.
- **Processing time:** when the worker actually processes it; shifts under retries or backlog.
- **Ingestion time:** when an ingestion boundary records the event; may differ from processing time.
- **Watermark:** estimated event-time progress used by engines to manage result emission and state cleanup; not absolute proof that no older event will arrive.
- **Allowed lateness:** extra window processing span for late data; must pair with update/retract/quarantine policies.

If window `[10:00,10:05)` already emitted `count=10, sum=500` yet E1 from 10:03 arrives at 10:12:

1. If policy still allows updates, **recompute window state** and emit an **upsert or changelog delta** under the same key/version.
2. If the window is finalized and state cleaned up, a **batch backfill** or separate late-event path may be needed; never add E1 to window 10:10.
3. Downstream consumers must distinguish **new snapshots** from **delta changes**. Summing both old and new snapshots as distinct groups doubles the numbers.

### 8.2. Backpressure Affects Lateness

Wait times in push queues and pull brokers widen the gap between event time and processing time. If you measure only in-worker latency without queue lag, dashboards can report "5 ms processing" while events actually waited 30 minutes.

Thus, measure **end-to-end event-time lag**, per-partition/tenant lag, queued record age, and late-event ratio. If watermarks stall because a partition has no data, configure **idle partition handling** per engine features/assumptions; never assume the entire system has passed a timestamp simply because one partition moved fast.

### 8.3. Push/Pull and Continuous Grouping

A call like:

```java
var groups = finiteBatch.stream()
    .collect(java.util.stream.Collectors.groupingBy(
        Event::businessDay));
```

only yields results after **the finite set ends**. In real streaming, you must maintain keyed state and windows, updating incrementally as events arrive rather than waiting for "all events to finish" in an unbounded stream. For finalized batches from a pull source, you can run `groupingBy` per batch and merge partials by key, **but never treat each batch as an independent final group** if keys span multiple batches.

## 9. Organizing Batch, Streaming, and Distributed Processing

### 9.1. Batch/Micro-Batch from a Pull Source

An ETL job might run every 5 minutes:

```text
previous checkpoint: offset 100
polled: offsets [100..149]
validate + transform + aggregate / write partials
commit output and new checkpoint: nextOffset=150
```

Agree on the **half-open boundary `[100,150)`** across read, process, and commit logic. If the job fails mid-run, replaying from the committed boundary may redeliver some records; partial/sink writes must be idempotent. If a source paginates via `nextPageToken` instead of numeric offsets, persist the token and corresponding snapshot/consistency contract.

**Micro-batching does not make pull batch-only**: a streaming system can poll multiple times per second, and a batch job can read from a push source buffered into an inbox.

### 9.2. Push Ingestion in Distributed Systems

Multiple ingress replicas balance HTTP traffic, but require ensuring:

- An `eventId` can hit **any replica**; dedup cannot live solely in each replica's in-memory `HashSet`.
- A source retrying to another replica must still yield **one logical effect**.
- Retry/ACK must align with durable queue/sink state, avoiding returning success and dropping payloads.
- If per-key ordering is required, design routing by `(tenantId,orderId)` or revisions; HTTP load balancers do not create business ordering automatically.
- Each replica needs quotas/limits, and the overall system needs overload protection and behavior for broker/sink unavailability.

### 9.3. Pull Ingestion Across Multiple Partitions

Consumer groups divide partitions for parallelism. Key considerations:

- `offset` normally belongs to **one partition**; never use one global offset across multiple partitions.
- On partition reassignment (rebalance), the old consumer must finish/flush state properly; the new consumer resumes from the official checkpoint.
- Same business keys should have a **partitioning scheme** or consistent state so entity revisions are not applied out of order.
- If a partition hits a poison record and stalls, do not silently commit past it without error handling and audit decisions.
- If a group checkpoint spans outputs from multiple partitions, publish results only at **a consistent boundary**.

### 9.4. Do Not Expect Global Order by Default

Suppose partition 0 has `E1(eventTime=10:05)` and partition 1 has `E2(eventTime=10:01)`. A consumer polling partition 0 first may process E1 before E2. This **does not prove the source is broken**: poll/arrival order and event-time order are separate concepts.

If results require global ordering over a finite snapshot, include a sort or comparator merge step. For unbounded streams, you cannot wait for the minimum future event indefinitely; define **windows, watermarks, and lateness limits**.

## 10. Security and Observability Considerations

### 10.1. Never Trust External Push/Webhook Payloads

For external ingress:

- Authenticate partners via **HMAC/signatures, mTLS, or an agreed mechanism**; handle key rotation and protocol version changes.
- Verify signatures over the **raw bytes and exact canonicalization rules** specified by the sender; parsing and re-serializing can alter bytes and break verification.
- Validate timestamps/nonces if present, bound replay windows, and use idempotency keys; **a valid signature does not prove a delivery is unseen**.
- Bound payload size, depth, and format; reject non-conforming payloads and never log tokens/secrets or full sensitive payloads.
- Separate **authentication failure** from **data validation failure**; responses and retention differ under security policy.

A webhook with a valid signature yet `amountVnd=-5` is still **business-invalid** under a non-negative money schema. Conversely, a well-structured business event with an invalid signature **must not be processed as trusted data**.

### 10.2. Pull Must Protect Cursors, Tokens, and Read Permissions

Pull consumers store credentials, cursors/offsets, subscription/group identities, and checkpoints. You need:

- Least-privilege topic/API permissions, TLS, and proper secret protection.
- Avoid logging access tokens, sensitive payloads, or unnecessary customer details.
- Detect expired cursors, offsets outside retention, and snapshots shifting mid-pagination.
- Record source, partition, offset, attempt, and version for reconciliation.
- Apply API rate limits/backoff instead of spinning infinitely on `429`.

Never treat `offset` as an event identifier **stable across all sources**, or use one partition's `offset` to deduplicate events from another partition.

## 11. Error Handling: Continue, Retry, or Stop

A pipeline must classify errors **before** choosing to ACK, retry, or commit offsets.

| Incident | What should Push do? | What should Pull do? | Invariant to Preserve |
| --- | --- | --- | --- |
| Valid record **redelivered** | Re-ACK after confirming proper effect applied | Dedup before adding, commit progress appropriately | Same event key never doubles revenue |
| Bad schema or negative amount | Quarantine/audit per contract, then ACK or deliberately return error | Durably write quarantine, then commit once error handled | Received reconciles with rejected |
| Same event ID, conflicting data | Never arbitrarily pick later delivery; route to conflict branch | Same; never blindly overwrite state | Never silently alter revenue |
| Network timeout **after** server received | Producer may retry with same logical ID | Poll may re-fetch batch after connection error | Idempotency handles duplicate deliveries |
| Broker or durable inbox failure | Stop returning success ACK; return overload/error per contract | Pause/reduce polling, retry on recovery | Never claim durable receipt before writing |
| Sink write failure | Do not finalize effect/ACK past checkpoint | Do not commit offsets past safely processed records | No lost data or duplication from retries |
| Queue full | Flow control, policy-based overload response, durable buffer | Throttle polls/in-flight work, keep backlog in broker | Never drop silently |
| Poison record on a partition | Block or move to DLQ per rules, with audit | Durably handle/quarantine before advancing offset | No untracked gaps |
| Reference/join service transient failure | Durable pending/retry; do not assign UNKNOWN_CUSTOMER | Pause or retry affected batch | Technical error doesn't become business error |
| Reference truly absent in complete snapshot | Apply agreed `REJECTED/PENDING` policy | Same | Distinguish miss from infra failure |
| Consumer slower than producer | Throttle, scale, cut overhead, protect durable queues | Tune batch/concurrency; monitor retention and lag | Keep data within committed scope |

### 11.1. Unbounded Retries Are Also a Design Bug

If a schema-invalid payload retries forever, it wastes resources endlessly without ever succeeding. Conversely, a transient network glitch may clear in seconds; sending it straight to a DLQ disrupts operations.

A good retry policy separates **recoverable errors** from **data errors that cannot self-heal**; enforce retry caps, jittered backoff, max wait age, and audit logs. If unresolved past the limit, manage **DLQ/replay** without breaking idempotency or per-key ordering.

### 11.2. ACK/DLQ Must Leave an Audit Trail

If a record with an invalid amount is quarantined, committing the offset or returning an ACK is safe only after **the quarantine decision is durably persisted** per contract; otherwise the record can be skipped with no trace of why.

When replaying from a DLQ, preserve the **logical event identity** and tag the source/replay run ID—never mint a new ID that treats the same transaction as a brand-new event.

## 12. Choosing an Ingestion Model by Scenario

| Need | Typical Choice | Why | Must Add |
| --- | --- | --- | --- |
| Payment SaaS offers only webhooks | **Push** to ingress | Source pushes proactively | Signature verification, durable inbox, dedup, retries |
| Durable log with consumer groups & offsets | **Pull** from broker | Consumer controls batching, replay | Checkpoints, retention, lag, partition ownership |
| UI needing fast updates over open socket | **Push** over SSE/WebSocket | Server pushes updates as data arrives | Reconnect, resume cursor, in-flight limits |
| Paginated API historical sync | **Pull** | Needs cursor, pagination, snapshot | Backfill, gap detection, rate limits |
| Partner sends huge bursts; workers have different pace | **Push ingress → broker → pull worker** | Decouples admission from processing | Durable ACK, quotas, capacity, end-to-end lag |
| Telemetry allowing contract-defined partial loss | Push/pull per protocol | Sampling may apply | Documented sampling/error & drop metrics |
| Ledger/finance needing exact reconciliation | Either works if designed right | Delivery mode doesn't dictate correctness | Immutable source, idempotency, audit, reconcile |

**Do not choose solely by desired latency.** Direct push into an overloaded service can be slower or drop more data than pulling from a well-run log. Conversely, 1-minute pull intervals add needless delay when long polling is supported. Weigh source control, durability, replay, burstiness, operations, security, and compute budget.

## 13. End-to-End Observability and Reconciliation

To tell whether a bug lies in ingestion or processing logic, emit metrics at **source**, **ingress/consumer boundary**, and **output**:

| Metric | Meaning | Anomaly Signal |
| --- | --- | --- |
| `source_emitted_count` | Logical events/deliveries emitted by source in scope | Mismatch with source guarantees |
| `push_requests_total/status` | Push requests by status code | Spikes in timeouts/429/503 |
| `push_ack_latency` | Time from receive to ACK | Slow receiver, queue or storage issue |
| `pull_poll_count`, `empty_poll_count` | Poll attempts and empty polls | Polling too tightly or quiet source |
| `pull_batch_records/bytes` | Count/bytes per poll | Batches too large, GC or slow sink |
| `inflight_records/bytes` | Events waiting in RAM | Near budget; crash data-loss risk |
| `broker_lag_records`, `oldest_unprocessed_age` | Backlog and age of oldest unprocessed record | Exceeding retention or SLO |
| `accepted_unique`, `duplicate_delivery` | Truly new events vs. redeliveries | Duplicate surge after disconnects |
| `rejected_by_reason`, `quarantine_write_failures` | Data errors and error-path durability | Cannot commit safely |
| `checkpoint_age`, `commit_failures` | Consumer durable progress | Growing replays or gaps |
| `event_time_lag_p95/p99`, `late_event_count` | Lag behind business occurrence time | Wrong window emission or heavy updates |
| `output_group_count/sum`, `reconciliation_diff` | Counts, totals, and drift vs. source | Double-counting, drops, join/group bugs |

### 13.1. Reconciliation Must Use the Same Scope

Never compare `sourceEmittedToday` against `consumerProcessedToday` if "today" is UTC at the source, `Asia/Ho_Chi_Minh` at the consumer, or if the consumer still has yesterday's backlog. Pin:

```text
sourceSnapshot / partitionOffsetVector
schemaVersion, filterRuleVersion, dedupRuleVersion
referenceSnapshot, eventTimeZone, windowVersion
sinkCheckpoint / outputVersion

received = acceptedUnique + duplicates + rejected [+ pending...]
acceptedUnique = included + excluded
sum(group.count) = included (for tumbling/non-multiplying groups)
sum(group.sum) = sum(included.amountVnd)
```

If a source has multiple partitions, the offset vector must reflect **the exact processed delivery set**. In streaming with overlapping windows, one event can contribute to multiple windows, so group-count equations must account for membership. For one-to-many joins, track multiplicity instead of blindly applying a count-conservation formula.

### 13.2. Required Boundary Tests

| Case | What to Verify |
| --- | --- |
| Empty source | Pull does not busy-spin; push ingress stays ready |
| Push burst above capacity | Backpressure/429/durable queue activates; no ACK-then-drop |
| Final pull batch smaller than `maxRecords` | All records processed and boundary committed |
| Lost push success response | Sender retries yet logical effect counts once |
| Crash after sink write before offset commit | Consumer replay does not double-count |
| Invalid schema or oversized payload | Rejected/quarantined with audit, never silently swallowed |
| Same event ID across tenants | Two valid distinct keys |
| Same key/revision with conflicting payload | Conflict policy applied, never arbitrarily last-wins |
| Two partitions arriving out of event-time order | Still grouped by event time accurately |
| Late data after window emitted | Upsert/retraction/backfill matches contract |
| Consumer lag exceeds retention | Gap/rebuild detected and handled, never falsely reports complete |
| Partition rebalance mid-processing | Two owners never commit conflicting effects |
| DLQ replayed after schema fix | No lost trace and no double-counting |
| Valid webhook signature with bad content | Still undergoes schema/business validation |

## 14. Practice Exercises

**Exercise 1 — Classify each boundary.** A payment service calls a webhook on ingress, ingress writes events to a broker, a consumer uses `poll` to read the log, and a dashboard receives updates over WebSocket. Classify push/pull **on each edge**, and explain why one single push/pull label cannot describe the whole system.

**Exercise 2 — Backpressure.** Producer emits 1,200 events/s while consumer processes 900 events/s. Over 5 minutes, roughly how many records does the queue gain without throttling? If an in-memory queue holds only 20,000 events, what should push and pull do to avoid silently losing events?

**Exercise 3 — ACK timing.** A webhook is placed into an `ArrayDeque` without durable logging. The server returns `200` and loses power. Why might the producer not retry? Propose a safer ACK/durable-inbox protocol.

**Exercise 4 — Cursor and retry.** Pull batch offsets `[100,150)` is processed and written to the output successfully, then crashes before committing next offset 150. After restart, the same batch is re-read. How do you preserve a single effect? Why is committing offset 150 before writing output also dangerous?

**Exercise 5 — Ordering and event time.** An event occurring at 10:03 arrives at 10:12 due to webhook retries; another consumer reads an event from the broker occurring at 10:07 right at 10:07. If metrics use 5-minute event-time windows, which window does each belong to? Can the receiver rely on arrival order for accuracy?

**Exercise 6 — Dedup.** Two events share `eventId=E1` across tenants T1 and T2; later the source redelivers `T1/E1` with a different `deliveryAttemptId`. Which dedup key do you choose? If `T1/E1` has the same key but a different amount, why must it not be treated as a simple duplicate?

**Exercise 7 — Choosing an architecture.** A partner offers only webhooks, traffic spikes 20x during shopping holidays, and aggregation workers have bounded capacity. Choose among direct push to workers, push to durable inbox then internal pull, or polling a partner API that doesn't exist. Justify via backpressure, ACK, replay, and lag.

**Exercise 8 — Distribution and offsets.** A consumer has 3 partitions with progress `p0=110, p1=95, p2=240`. Why is storing a single offset `240` for the whole job wrong? If p1 lags, how should source-to-output reconciliation define its scope?

**Exercise 9 — Java demo.** On the example's 10 deliveries, hand-compute `received`, `acceptedUnique`, `duplicate`, `rejected`, `included`, and `sum`. Why does the push simulation hit a full queue 8 times? Why does pull have 4 polls and final cursor 10? Does `RECONCILIATION=PASS` prove crash durability or exactly-once?

**Verification hints:** Ex. 1: payment→ingress push, consumer→broker pull, WebSocket dashboard receives server-pushed messages; Ex. 2 backlog grows by ~**90,000 events**, must throttle or retain durably; Ex. 3 RAM ACK risks data loss, confirm durable write first; Ex. 4 coordinate sink/state and offset, never commit early; Ex. 5 belong to `[10:00,10:05)` and `[10:05,10:10)`; Ex. 6 key `(tenantId,eventId)` with separate conflict handling; Ex. 7 push→broker→pull worker usually decouples burst load well for webhook-only sources; Ex. 8 needs offset vector; Ex. 9 `10=7+1+2`, `7=6+1`, total **575 VND**, full-queue hits **8**, pull has **4 batches**, next cursor **10**, yet demo lacks durability.

### Key Takeaways

- **Push** means the source initiates transfer; **pull** means the receiver requests data. Both can **coexist in one pipeline** and do not by themselves dictate speed, durability, or delivery guarantees.
- **ACK, durable handoff, cursors/offsets, and retries** need a consistent contract. Buffering in RAM is not enough to report safe storage; redeliveries require idempotency.
- **Push still has backpressure**, and pull can still lag past retention. Both need record/byte limits, capacity planning, and end-to-end lag monitoring.
- **Event time differs from processing/ingestion time**; both push retries and pull lag create late data. Watermarks, allowed lateness, window state, and update/backfill paths are needed.
- Across batch, streaming, and distributed systems, final metrics must be **normalized, filtered, deduplicated, joined, grouped, and reconciled on the same dataset/version**. Push vs. pull is a transport choice; correctness still rests on data, state, and commit design.
