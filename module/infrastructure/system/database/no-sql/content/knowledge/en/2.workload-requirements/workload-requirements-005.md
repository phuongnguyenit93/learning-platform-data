# Distinguishing Transactional, Event, Document, Time-Series, and Derived Data

When designing a storage system, the first question should not be “Should we use SQL or NoSQL?”, but rather **what does this data mean, how does it originate, how does it change, and how must the application read it?** A single system may simultaneously store orders, action histories, user profiles, device measurements, and summary reports. Those datasets have vastly different requirements for consistency, write speed, query styles, and retention periods.

Five commonly encountered concepts are:

1. **Transactional data:** Records business state and changes that must obey correctness rules.
2. **Event data:** Records an occurrence that happened at a point in time.
3. **Document data:** Represents information as structured documents, typically objects with fields and nested structures.
4. **Time-series data:** Observations or measurements organized primarily along time.
5. **Derived data:** Results computed, transformed, or indexed from other data.

These are **not five mutually exclusive buckets**. They describe different perspectives: business role, origin, representation shape, access pattern, and source–target lineage. For example, an order may be stored as a JSON document **and** simultaneously be transactional data; a stream of sensor readings may be ingested as events; a daily revenue report is both derived data and a time series.

## 1. Concept Map: Distinguishing by the Question Answered

| Group | Identifying Question | Representative Examples | Common Characteristics |
| --- | --- | --- | --- |
| **Transactional** | “Which business state must be updated accurately?” | Orders, balances, bookings, payments | Invariant rules, update operations, consistency, and concurrency control |
| **Event** | “What happened, to whom, and when?” | `OrderPlaced`, `PaymentSucceeded`, `UserLoggedIn` | Append-only events, timestamps, IDs, replay, and asynchronous processing |
| **Document** | “Which information can be packaged into one object to read/write together?” | Product profiles, user profiles, orders with line items | Flexible fields, nested objects/arrays, document-level retrieval |
| **Time-series** | “Which values change over time?” | Minute-by-minute temperature, per-second CPU, hourly prices | Timestamps, time ranges, sampling, windowed aggregations |
| **Derived** | “Which outputs are produced from source data for another need?” | Daily total revenue, search indexes, caches, leaderboards | Data lineage, transformation formulas/pipelines, and refresh mechanisms |

The key point: **“transactional,” “event,” “time-series,” and “derived” mostly describe purpose, origin, or workload; “document” emphasizes how data is organized**. Therefore, you cannot rely on a `.json` file extension, the presence of a `timestamp`, or the name of a DBMS to automatically classify data.

To classify accurately, examine four axes together:

```text
                  DATA TO BE STORED
                         │
          ┌──────────────┼────────────────┐
          ▼              ▼                ▼
    Business meaning   Shape          Origin
    - state            - table        - source
    - occurrence       - document     - measurement
    - measurement      - record       - transformation
          └──────────────┼────────────────┘
                         ▼
               Operational requirements
         write/read, concurrency, latency,
         consistency, retention, replay
```

## 2. Transactional Data: Business State That Must Be Correct

**Transactional data** describes entities and state that the operating system relies upon to enforce business rules. For instance, an order has a current status, a warehouse has remaining stock, an account has a balance, and a ticketing system has available seats.

Suppose a retail system holds a record:

```json
{
  "orderId": "O-1042",
  "customerId": "C-08",
  "status": "PAID",
  "totalVnd": 350000,
  "updatedAt": "2026-10-12T09:15:00Z",
  "version": 3
}
```

For this data, the question is not merely “can we read the record?”, but also **does the record reflect a valid, permitted business state?** For example:

- A completed payment must never be recorded twice just because a client retried the request.
- Inventory must not be oversold if system rules forbid negative stock.
- Two tasks modifying the same order concurrently must have a way to detect or resolve conflicts.
- When one business action spans multiple records, the system must clearly define which changes must succeed or fail together.

### “Transaction” Has Two Related Meanings

A **business transaction record** is data about an operational activity, such as an order or a money transfer. A **database transaction** is a mechanism that groups one or more read/write operations under specific guarantees. The two concepts are related yet distinct: a database transaction can update a user profile even though that record is not a “financial transaction.”

The **ACID** properties are commonly used when discussing database transactions:

| Property | Meaning in Update Operations |
| --- | --- |
| **Atomicity** | Operations within the same transaction commit or roll back as a single defined unit. |
| **Consistency** | The transaction is designed to preserve defined data constraints; protecting business rules also requires proper application logic. |
| **Isolation** | Concurrent transactions are isolated under a specified guarantee level; each isolation level permits different anomalies. |
| **Durability** | Committed changes are persisted durably per the DBMS guarantees and deployment configuration. |

Do not assume every NoSQL system lacks transactions: many document or key–value DBMSs support atomic single-record operations, and several support multi-document transactions. The scope, isolation level, overhead, and limits of those guarantees vary by product.

### Common Access Patterns and Requirements

- Look up current state by `orderId`, `accountId`, or business key.
- Conditional updates, version checks (*optimistic concurrency control*), constraint validation.
- Low-latency reads and writes requiring clear acknowledgment semantics.
- Duplicate protection via request IDs or *idempotency keys* when receiving retried commands.
- Change audit trails when compliance requires them, since a current-state record does not inherently contain full history.

RDBMSs like PostgreSQL or MySQL are often considered for requirements with rich constraints and joins. Document DBMSs such as MongoDB can also manage transactional state when the data model and transaction guarantees fit. **The “transactional” label describes data correctness requirements—it does not dictate a single DBMS family.**

## 3. Event Data: Something That Happened

An **event** is a record of an occurrence known to have taken place. Event names are typically in the past tense: `OrderPlaced`, `PaymentSucceeded`, `PackageDelivered`. An event differs from a **command**: `PayOrder` requests that an action be performed, whereas `OrderPaid` announces that the occurrence was successfully recorded.

Example:

```json
{
  "eventId": "EVT-9008",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "aggregateId": "O-1042",
  "occurredAt": "2026-10-12T09:15:00Z",
  "payload": {
    "paymentId": "P-77",
    "amountVnd": 350000
  }
}
```

Here `orderId`/`aggregateId` links the event to the order, `eventId` uniquely identifies each event, `eventType` states what happened, and `occurredAt` records when it happened. `schemaVersion` helps consumers handle schema evolution over time.

### Events Are Typically Appended and Consumed by Multiple Parties

Event streams are commonly designed as **append-only**: appending new events rather than silently mutating old event contents. Notification services, inventory updaters, analytics pipelines, or search indexers can all consume the same event type to perform different tasks.

Example:

```text
OrderPaid
    │
    ├──> Notification consumer: send notification
    ├──> Analytics consumer: increment paid order count
    └──> Search projection: update order status for search
```

In distributed systems, event processing typically requires explicit design decisions:

- **Possible duplicates:** Many platforms deliver events with *at-least-once* semantics; consumers must handle duplicates safely via `eventId` or business keys.
- **Late or out-of-order arrival:** Global ordering is often expensive or unguaranteed; define per-order, per-device, or per-partition ordering if the domain requires it.
- **Clarify timestamps:** `occurredAt` is when the event happened; `ingestedAt` is when the system received it; `processedAt` is when a consumer handled it. All three can differ.
- **Manage schema changes:** Older consumers may fail to parse newer event versions if changes lack backward/forward compatibility.
- **Define retention and replay:** Retention windows, replay capability, and history scope must match business and audit needs.

Events can be stored in database tables, document collections, event logs, or event streaming platforms like Apache Kafka. **An event streaming platform does not automatically replace a transactional datastore.** Always know whether each component holds the authoritative source or merely forwards messages.

### Event Sourcing Does Not Simply Mean “Using Events”

In a conventional system, the current order record may be the **primary source of truth**; events are emitted so other services can react. In **event sourcing**, the event sequence itself is chosen as the authoritative source to reconstruct state, while the current-state record is a *projection* derived from that sequence.

```text
Conventional state-storage model:
    Current Order (source of truth) ──> OrderPaid event

Event sourcing model:
    OrderPlaced + OrderConfirmed + OrderPaid (source of truth)
                       │
                       ▼
               Current Order projection
```

The two models handle bug fixes, replays, event retention, and data ownership very differently. Publishing `OrderPaid` to a topic does not automatically make a system event-sourced.

## 4. Document Data: Packaging Information Around an Object

**Document data** describes organizing information into relatively self-contained documents with many fields, frequently featuring **nested objects and arrays**. JSON is the familiar representation; MongoDB stores documents as BSON, while other document DBMSs use their own physical encodings and APIs.

Example order document:

```json
{
  "_id": "O-1042",
  "customer": {
    "id": "C-08",
    "displayName": "An"
  },
  "items": [
    { "sku": "BOOK-1", "quantity": 2, "unitPriceVnd": 100000 },
    { "sku": "PEN-3", "quantity": 3, "unitPriceVnd": 50000 }
  ],
  "shippingAddress": {
    "city": "Da Nang",
    "country": "VN"
  },
  "status": "PAID",
  "totalVnd": 350000
}
```

An order detail screen can load nearly all required information with a single document read. This is convenient when subfields are typically **read and updated as a unit**. However, embedding data introduces trade-offs:

- **Embedding** keeps data together for reads, but if a shared value is embedded across thousands of documents, updating that value may require modifying many places.
- **Referencing** avoids duplicating shared data, but reads may require extra queries or join mechanisms.
- **Flexible schemas** allow documents to vary in fields, yet applications still need validation rules, version compatibility, and handling for missing or mismatched types.
- **Document size and atomic update boundaries** depend on the product. In a document model, the unit “read/written together” must be weighed against the DBMS’s practical limits.

Because “document” primarily describes **shape and data boundaries**, a document can play any role:

- An `order` document is **transactional data** if it represents the authoritative state of the order.
- An `auditEvent` document is **event data** if it records an occurrence that happened.
- A `dailySales` document is **derived data** if it is aggregated from orders.

Furthermore, a relational system like PostgreSQL can also store JSON/JSONB columns. **Storing JSON is not enough to classify a system as NoSQL**, and storing documents does not exempt data from business constraints.

## 5. Time-Series Data: Observations Placed on a Timeline

**Time-series data** is a sequence of timestamped observations paired with values, usually distinguished by measurement source, entity, or tags. Examples: per-minute sensor temperature, API requests per second, API latency, CPU utilization, timestamped stock prices, or hourly order counts.

A single data point might look like:

```json
{
  "deviceId": "SENSOR-17",
  "measuredAt": "2026-10-12T09:15:00Z",
  "temperatureC": 28.4,
  "humidityPercent": 72.1,
  "locationId": "WAREHOUSE-2"
}
```

The same device might emit a record every 10 seconds, forming a sequence of values over time. Typical questions are not “what is the current record?” but rather:

- Over the past hour, what were the average, minimum, and maximum temperatures?
- Was any threshold breached continuously for 5 minutes?
- How fast did temperature rise compared to 30 minutes ago?
- Are any points missing, delayed, or arriving out of order?
- Can we purge raw detailed points after 30 days while keeping hourly aggregates for one year?

### Attributes That Drive Time-Series Design

| Attribute | Design Significance |
| --- | --- |
| **Event time / measurement time** | Timestamp when the reading was actually captured or the occurrence happened. |
| **Ingestion time** | Timestamp when the system received the data; may lag behind measurement time. |
| **Sampling frequency** | E.g., 1 point/sec/device; governs aggregate write rate and storage volume. |
| **Tags and series cardinality** | `deviceId`, `region`, `metric`; tags with excessive unique values inflate index and series-management overhead. |
| **Windowed queries** | Fetch data in `[start, end)`, group by minute/hour, compute averages, percentiles, or deltas. |
| **Retention and downsampling** | Retention policies, TTL, compression, *downsampling*, and *rollups* to balance granularity against cost. |

Example hourly aggregation in SQL over a readings table (exact syntax varies by DBMS):

```sql
SELECT date_trunc('hour', measured_at) AS hour_bucket,
       AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE device_id = 'SENSOR-17'
  AND measured_at >= TIMESTAMP '2026-10-12 00:00:00'
  AND measured_at <  TIMESTAMP '2026-10-13 00:00:00'
GROUP BY date_trunc('hour', measured_at)
ORDER BY hour_bucket;
```

This SQL snippet illustrates the **time-window query pattern**; it does not mean time-series workloads require SQL or a relational DBMS. Candidate technologies include InfluxDB, PostgreSQL-based TimescaleDB, dedicated metric stores, or other DBMSs with suitable time-based indexing and partitioning.

### Distinguishing Time-Series from Events

Events typically answer **“what happened?”**; time series focus on **“how does a value change over time?”**. They can overlap without being identical:

- `OrderPaid` at 09:15 is a **business event**.
- `temperatureC = 28.4` at 09:15 is a **time-series data point**.
- A temperature threshold breach can emit a `TemperatureThresholdExceeded` event; that event is derived from the measurement series.
- An hourly series of paid order counts can be **derived from `OrderPaid` events**.

Merely having a `timestamp` field in a document does not make it time-series data. What matters is **repeated measurements over time and queries comparing or aggregating along the time axis**.

## 6. Derived Data: Outputs Generated from Source Data

**Derived data** is data computed or transformed from one or more other sources. Common goals are speeding up reads, supporting different query shapes, or providing a tailored view for an application.

For example, from paid orders, a system computes daily revenue:

```json
{
  "day": "2026-10-12",
  "paidOrderCount": 124,
  "totalRevenueVnd": 42800000,
  "computedAt": "2026-10-12T23:59:59Z",
  "sourceWatermark": "2026-10-12T23:58:00Z"
}
```

This is the output of an aggregation; `computedAt` records when it was calculated, while `sourceWatermark` may indicate up to which source timestamp data has been processed. This field is meaningful only if the system defines and maintains it consistently; a watermark alone does not guarantee all late-arriving events were accounted for.

Common forms of derived data:

| Form | Source | Purpose |
| --- | --- | --- |
| **Materialized view / read model** | Business records or event streams | Create a read-optimized structure for a specific screen or query. |
| **Summary table** | Detailed records | Daily revenue, hourly orders, operational KPIs. |
| **Search index** | Products, orders, articles | Fast full-text search, filtering, and ranking. |
| **Cache** | Source DBMS or service | Reduce latency and repeated read load. |
| **Analytical features** | Raw data and transformation rules | Serve reporting, analytics, and predictive models. |

The crucial point is knowing **which store is the source of truth**. If outputs can be reproduced deterministically from source data plus the algorithm/configuration version, derived data can usually be deleted and rebuilt. Yet rebuildability is not automatic: source records may have expired due to retention, business definitions may have changed, or derived outputs may hold manual adjustments not captured elsewhere.

### When Derived Data Is Updated

Two common approaches:

1. **Synchronous:** Updating the source and read-serving views is coordinated within the same transactional boundary, if the DBMS/architecture supports it.
2. **Asynchronous:** Source changes emit events or change records; another process updates the derived store afterward.

With asynchronous updates, **update delay (*projection lag*)** is a property that must be designed and monitored. A user may have just paid for an order while summary dashboards have not incremented yet. If a screen requires immediate accuracy, never silently treat a potentially lagging derived view as the authoritative source for business decisions.

Common operational issues include duplicate updates, late events, historical recomputation (*backfills*), changing aggregation rules, index rebuilds, progress tracking, and source-to-target reconciliation.

## 7. A Single Business Action Can Produce All Five Types

Consider a customer paying for order `O-1042`. A system might maintain the following representations:

| Representation | Role in the System | Source of Truth? |
| --- | --- | --- |
| Order record `O-1042`, `status = PAID` | **Transactional:** current business state | Possibly yes, depending on architecture. |
| Event `OrderPaid` with unique `eventId` | **Event:** payment success recorded | Can be primary source in event sourcing, or a notification from primary state. |
| Order detail document with `items`, address, status | **Document:** structure for reading together | Can be primary record or a read projection. |
| Payment requests/minute and processing latency | **Time-series:** monitoring system load and health | Raw measurement points are the source for observability. |
| Daily revenue, paid-order cache, search index | **Derived:** outputs for reporting and search | Typically not the authoritative source of payment state. |

A common flow when **transactional state is the source of truth**:

```text
Customer confirms payment
               │
               ▼
   Validate business rules
               │
               ▼
   Write order status
   + write outbox in same transaction
               │
               ▼
         COMMIT succeeds
               │
               ▼
     Publisher turns outbox
       into OrderPaid event
               │
      ┌────────┼───────────┐
      ▼        ▼           ▼
  Revenue   Order        Search index
  reports   read model   for lookup

Independent metrics pipeline:
  API/app ──> latency, request count per minute
                           │
                           ▼
                    Time-series store
```

A **transactional outbox** ensures that the business record and the intent to emit an event are persisted in the same transaction on the source DBMS. It does not guarantee every consumer receives, processes exactly once, or finishes updating immediately upon `COMMIT`; the publisher may still send duplicates, and consumers must handle idempotency. **Change Data Capture (CDC)** is another approach to extract changes from a source datastore, typically from the DBMS change log. Choosing outbox, CDC, or another mechanism depends on event delivery guarantees and actual infrastructure.

In an **event sourcing** architecture, the dependency direction flips: events are the authoritative source, while current state and read views are reconstructed from them. Therefore, establish ownership and the primary source of truth before labeling any record as “source” or “derived.”

## 8. Connecting Data Categories to Workload Characteristics

In the **Workload and Requirements** chapter, the value of distinguishing these five types is not neat labeling. The goal is deriving **workload shapes** and required guarantees. The table below summarizes common patterns, not rigid boundaries:

| Aspect | Transactional | Event | Document | Time-Series | Derived |
| --- | --- | --- | --- | --- | --- |
| **Write pattern** | Conditional insert/update | Mostly append-only | Insert or full/partial document update | High-rate timestamped points | Rewritten or updated from source |
| **Read pattern** | By key, status, constraints | By stream, key, time, offset | By document, attributes, arrays | Time ranges, tags, aggregations | Per specific read/report interface |
| **Ordering & concurrency** | Write conflicts, isolation, versions | Per-key ordering, duplicates, late arrivals | Document atomicity scope and related updates | Late arrivals, out-of-order, time windows | Refresh lag, replay, recomputation |
| **Correctness focus** | Business invariants, commits | Event interpretation, no loss/bad duplicates | Constraints and schema evolution | Timestamps, resolution, missing points | Formula accuracy and source sync |
| **Data lifecycle** | Per business, legal, and audit needs | Retention, replay, audit | Depends on entity and business rules | Retention, TTL, compression, downsampling | Refreshable/rebuildable while source exists |
| **Common bottlenecks** | Lock contention, long transactions | Throughput, consumer lag, hot partitions | Large documents, mismatched queries/indexes | Write volume, cardinality, long scans | Write amplification, stale data, backfills |

### Worked Load Estimation Example

Suppose there are **2,000 sensors**, each sending **1 point every 10 seconds**. Running steadily over a day:

```text
Points/sec = 2,000 / 10 = 200 points
Points/day = 200 × 86,400 = 17,280,000 points
```

This time-series write workload looks quite different from a system with **20,000 orders/day**, even though each order holds many fields. When sizing storage, also include per-record size, metadata, indexes, replication, compression, and retention duration. Average write rates also hide peaks: for instance, if all sensors report simultaneously at the top of each minute, sharp bursts will occur.

For event streams, a single business action may emit **many events**, and each event may be processed by **many consumers**. Thus, business transaction count does not equal event-log record count or total downstream work. For derived data, one source change can also update multiple projections, causing **write amplification**.

To design properly, measure or estimate separately:

1. **Write frequency and burstiness:** records/sec, peak/sec, batch size, consumer count.
2. **Read patterns:** by ID, field projection, full-text, multi-entity joins, time windows, aggregate windows.
3. **Consistency requirements:** where reads must immediately reflect writes, where lag is acceptable, and how much lag is allowed.
4. **Constraints and concurrency:** single- vs. multi-record mutations, version bounds, duplicate handling.
5. **Size and growth:** entity counts, field counts, document sizes, key/tag cardinality, retention windows.
6. **Recoverability:** requirements for replay, projection rebuilds, backfills, backup restoration, and source–target reconciliation.

## 9. Data Drives Model and Technology Choice, Not Vice Versa

There is no rigid mapping of “transactional → SQL,” “events → Kafka,” “document → MongoDB,” “time-series → InfluxDB,” “derived → Redis.” Each technology addresses part of the problem; the same data category can use multiple DBMSs, and one DBMS can store multiple categories of data.

| Primary Need | Technical Options to Evaluate | What Still Needs Evaluation |
| --- | --- | --- |
| Recording order state with strong constraints | RDBMS, document DBMS with suitable transactions | Atomicity, isolation, locking/versioning, recoverability |
| Collecting, streaming, and replaying events | Event log/stream platform, event tables, document store | Delivery semantics, ordering, durability, retention, replay, schema |
| Fast retrieval of nested object structures | Document DBMS, JSON in RDBMS | Query patterns, document size, indexes, schema changes |
| High-volume measurement writes & time queries | Time-series DBMS, time-partitioned RDBMS, wide-column store | Throughput, partitioning, compression, downsampling, cardinality |
| Search, analytics, or caching from primary source | Search engine, materialized views, Redis/cache, analytics store | Refresh lag, backfills, source drift, operational cost |

Some systems deploy multiple datastores under **polyglot persistence**, optimizing each store for a specific group of queries and guarantees. Yet more stores mean higher operational overhead for synchronization, observability, failure handling, and security. At smaller scale or simpler requirements, **a single capable DBMS** may be more sensible than many specialized components.

### Additional Scenario: An IoT Platform

A cold-chain warehouse monitoring system might use:

- **Documents** for device configuration: `deviceId`, location, temperature thresholds, calibration info.
- **Time-series** for continuous temperature/humidity readings and range queries.
- **Events** to record `TemperatureThresholdExceeded` or `DeviceDisconnected` when conditions trigger.
- **Transactional** storage for device procurement, contracts, access permissions, or alert-acknowledgment workflows where business rules must be protected.
- **Derived** views for a “daily peak temperature” table or a list of devices needing attention.

These forms serve different purposes; forcing everything into one generic structure can make queries hard to optimize, weaken constraints, or allow unbounded data growth.

## 10. Common Misconceptions to Avoid

**Misconception 1 — “A record with `createdAt` is time-series data.”** Almost all business records have timestamps. Treat time-series characteristics as the design centerpiece only when analyzing change over time is a primary objective.

**Misconception 2 — “A document cannot be transactional data.”** An order document can still be the authoritative business record subject to consistency constraints; “document” describes representation.

**Misconception 3 — “An event is the current state.”** `OrderPaid` describes a historical occurrence; to answer what an order’s **current** status is, read current state or compute it from all authoritative events per system rules.

**Misconception 4 — “Having an event stream means every record can be replayed forever.”** Replayability depends on retention, snapshots, durability, schema evolution, and how consumers manage state.

**Misconception 5 — “Any derived data can be deleted freely.”** That is safe only while source data, calculation rules, and rebuild inputs remain intact; an index missing past events or a projection holding manual edits may not rebuild as expected.

**Misconception 6 — “One data type maps to one NoSQL product.”** Data-type labels help frame questions about load and guarantees; DBMS selection must rest on concrete behavior, limits, costs, and operational capability.

**Misconception 7 — “Eventual consistency means wrong data is fine.”** Eventual consistency only describes when replicas/projections converge per system guarantees. It does not excuse duplicate-processing bugs, data loss, wrong formulas, or violated business invariants.

## 11. Context-Based Classification Exercise

Identify the **prominent role** for each dataset below; note that a single case may carry multiple labels:

| Case | Prominent Role | Rationale |
| --- | --- | --- |
| Remaining available seats on a flight, updated during booking | **Transactional** | Must ensure multiple buyers cannot claim the same seat under booking rules. |
| `SeatReserved` message emitted after a seat is booked | **Event** | Records what happened for downstream consumers to process. |
| Product profile containing description, technical specs, and image array | **Document** | Nested structured fields typically retrieved together. |
| API requests/second over 24 hours | **Time-series** | Focus is on values and trends across time intervals. |
| Monthly revenue table computed from successful orders | **Derived**, also with a time axis | Aggregated output from source records, grouped by month. |
| JSON storing a `SeatReserved` event | **Document + event** | JSON is the representation; content carries the meaning of an occurrence. |
| Order detail read model built by consumers from `OrderPlaced`, `OrderPaid` | **Document + derived** | Document structure for reading, built from source events. |

When encountering a debatable case, do not force a single label. Ask further: **“Is this the authoritative source?”, “Is the record mutated or mainly appended?”, “What is the most critical query?”, “If this record were lost, could it be reconstructed?”** Those answers describe technical requirements far better than a single category name.

## 12. Incorporating Classification into Requirements Documentation

For each dataset planned for storage, a brief specification should cover:

```text
Dataset name: Order status
Primary role: Transactional
Shape: Can be a table or document
Source of truth: Order service
Identifier unit: orderId
Write pattern: Create order, conditional status updates
Read pattern: By orderId, order list by customerId/status
Consistency requirement: Never confirm payment twice
Duplicate/conflict handling: Idempotency key, version/concurrency control
Growth: Orders/day, record size, peak-hour load
Retention: Per business/legal requirements
Downstream dependencies: OrderPaid event, search projection, reports
```

For event data, add event keys, ordering, delivery semantics, retention duration, and replay strategy. For time-series data, add sampling frequency, tags, cardinality, watermarks, late-arriving data handling, and downsampling policies. For derived data, specify sources, calculation logic, processing progress, acceptable lag, and rebuild strategy.

**Key takeaway:** *Transactional* emphasizes accurate business state; *event* emphasizes what happened; *document* emphasizes object structure; *time-series* emphasizes observations over time; *derived* emphasizes transformation lineage from sources. These five perspectives help articulate **workload and data requirements** accurately before selecting a storage model, DBMS, or streaming technology.
