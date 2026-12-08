# Testing Communication with Databases, Caches, and Queues

An application often relies on multiple components to store, retrieve, and transmit data. Databases hold durable state; caches speed up data access; queues and messaging systems let components process work asynchronously. These components can work well when tested in isolation yet still fail when wired to the application: data is written partially, caches return stale values, messages are processed repeatedly, or jobs disappear after a consumer crashes.

Within the scope of **VALIDATION_TESTING_STRATEGY**, testing communication with databases, caches, and queues focuses on data contracts, state, consistency, error handling, and resilience at integration boundaries. The goal is to prove that components collaborate properly under both normal and failure conditions while ensuring users receive accurate and explainable outcomes.

## 1. Defining Communication Boundaries and Testing Goals

### Identifying Components and Data Flows

Before writing scenarios, identify which component sends requests, which receives them, which direction data flows, and where authoritative state lives.

| Component | Common Role | Questions to Validate |
|---|---|---|
| Database | Stores durable state, relations, transactions, and history | Do writes/reads match schemas, constraints, transactions, and permissions? |
| Cache | Holds data copies to reduce latency or query load | Is data fetched with the right keys, expired, and refreshed on time? |
| Queue | Holds pending jobs or messages awaiting processing | Are messages published, received, acknowledged, retried, and processed properly? |
| Broker or messaging platform | Routes, stores, and distributes messages | Are topics, partitions, subscriptions, permissions, and retention policies correct? |
| Application or worker | Issues requests, processes data, and updates state | Does it handle responses, errors, timeouts, and duplicate messages properly? |

A real flow may traverse multiple components. For example, a user creates an order; the application writes the order to the database; an event is placed onto a queue; a worker deducts inventory; the cache is refreshed; the notification service sends confirmation. Testing each component independently is insufficient to prove final state consistency.

Draw a data flow diagram, marking synchronous and asynchronous points, where side effects occur, where retries can happen, and where authoritative state is stored. The diagram should reflect key error branches and recovery steps.

~~~mermaid
flowchart LR
    U["User Request"] --> API["Application / API"]
    API --> DB[("Database")]
    API --> Q[["Queue / Broker"]]
    Q --> W["Processing Worker"]
    W --> DB
    API --> C[("Cache")]
    W --> C
    W --> N["Notification Service"]
~~~

This diagram is an example only. In a real system, caches may be updated by events, workers may call other services, and queues may be partitioned. Verify the actual architecture and flow with component owners.

### Identifying Goals to Verify

Common goals include:

- Data is written and read accurately, without unintended loss or duplication outside business rules.
- Constraints, transactions, and isolation levels protect state against concurrent updates.
- Caches return properly scoped data without exceeding acceptable expiration or staleness.
- Messages are published and consumed with the right schemas, routing keys, ordering, and retention policies.
- Transient errors are retried with bounds; unprocessable errors are routed to an appropriate investigation flow.
- Consumers can recover after stopping mid-flight without losing or duplicating side effects.
- Access permissions and sensitive data are protected across all boundaries.
- Logs, metrics, and traces are sufficient to follow a transaction across multiple components.

Each goal should tie to a concrete journey and consequence. For example, in payment operations, correctness and idempotency take priority. For near-real-time display data, sync latency and cache staleness may matter more.

### Distinguishing Unit Tests from Integration Tests

Unit tests can mock databases, caches, or brokers to verify local logic—for instance, that the application constructs the right query or handles an error response. However, mocks do not prove that the query executes on the real database, that serializer settings match the broker, or that cache TTL policies behave as intended.

Integration tests need to connect to real components or representative environments to verify contracts at the boundary. A balanced strategy commonly uses:

- Unit tests for local rules and processing branches.
- Contract or component integration tests for schemas, APIs, queries, serializers, and configurations.
- Integration tests with real databases, caches, or brokers in an isolated environment.
- System tests for journeys spanning multiple components.
- Resilience and operational tests for failures, retries, backlogs, and recovery.

Not every run needs full real infrastructure. Choose the smallest method capable of producing reliable evidence for the risk under evaluation.

## 2. Testing Communication with Databases

### Verifying Schemas, Data Types, and Mappings

The application and database must agree on data structure and meaning. Tests should verify:

- Table names, column names, data types, lengths, and nullability.
- Primary keys, foreign keys, unique constraints, and check constraints.
- Default values, sequences, or identifier generation mechanisms.
- Encoding rules, collations, case sensitivity, and normalization.
- Decimal precision, currency, time zones, and date/time types.
- Mappings between application data types and storage data types.
- Behavior when schemas change or migrations are applied.

For example, if an application uses floating-point types to store money, representation errors can skew totals. For financial data, choose appropriate decimal types and rounding rules, then verify both persisted and returned values.

Also test cases where the schema changes while an older application version is still running. During rolling deployments, two versions may access the database simultaneously. Migrations must remain compatible during the transition window, or the release process must ensure no old version uses the new schema in an unsupported way.

### Testing CRUD and Queries

For create, read, update, and delete operations, verify outcomes on both the application and database sides:

- Creating valid records yields the right identifier or state.
- Reading by key, filter, pagination, and sorting produces expected results.
- Updates modify only permitted fields.
- Deletes obey soft-delete, hard-delete, and dependent-relation rules.
- Queries never return data belonging to another tenant or user.
- Queries handle missing, duplicate, boundary, and special-character data properly.
- Written data can be read back according to promised consistency rules.

Do not check only row counts. Inspect contents, states, relationships, and side effects. For example, deleting a customer may need to preserve invoice history or update reference states instead of wiping all related records.

### Verifying Transactions and Atomicity

Transactions group multiple changes into a logical unit. If one step fails, changes belonging to the transaction must roll back per rules. Tests should verify:

- When all operations succeed, final state is committed.
- When one step fails, changes within the transaction roll back.
- Mid-flight exceptions leave no partial data behind.
- Transactions open and close properly without holding locks unexpectedly long.
- Nested transactions or savepoints are used according to the database's exact semantics.
- Connection drops during commit are handled cautiously because the outcome may be ambiguous to the caller.

A critical scenario occurs when a client loses connection immediately after sending commit. The application may not know whether the transaction committed. For operations with side effects, do not automatically rerun everything based solely on a timeout; use proper status-query or idempotency mechanisms.

### Testing Constraints and Data Integrity

Database constraints serve as the last line of defense for many rules. Test:

- Foreign keys reject nonexistent references.
- Unique constraints prevent duplicate data under concurrency.
- Check constraints reject values outside valid domains.
- Not-null constraints protect required fields.
- Cascade or restrict rules when deleting parent records.
- Optimistic locking or version columns prevent overwriting newer updates.

Tests should also verify application responses. Constraint errors must translate into appropriate messages or error codes without exposing SQL statements or internal details to users.

### Testing Concurrent Transactions and Isolation Levels

Many database bugs appear only when two or more requests operate on the same data. For example, two users buy the last item in stock simultaneously; if checking stock and deducting stock are not atomic, both may be confirmed.

Scenarios to consider:

- Two transactions updating the same record concurrently.
- Two requests concurrently creating records with a unique business key.
- Reading data and then updating based on the stale value.
- Deadlocks when two transactions lock resources in opposite orders.
- Lost updates, dirty reads, non-repeatable reads, or phantom reads depending on isolation level.
- Optimistic locking detecting conflicts and requiring retries.
- Isolation levels configured differently across environments.

Concurrency tests must control execution timing, worker counts, and shared data. Verify final state, record counts, and business invariants—do not rely solely on both requests receiving success responses.

### Testing Connection Pools and Timeouts

Connection pools enable connection reuse, yet misconfiguration can exhaust connections or hold resources too long. Test:

- Connection limits and behavior when the pool is full.
- Connection timeout, query timeout, and transaction timeout.
- Dropped connections or database restarts.
- Stale connections detected and evicted.
- Connections returned to the pool after both successes and exceptions.
- Concurrent load not exhausting the pool or causing unbounded queues.

Track active connections, waiting connections, pool wait times, query durations, and error rates. An application with fast queries can still stall if every request waits for the pool to grant a connection.

### Testing Migrations and Schema Compatibility

Migrations are versioned changes to database structure or data. Verify:

- Migrations run cleanly against the current schema and finish properly.
- Legacy data is transformed while preserving meaning.
- Migrations are repeatable or have clear state-tracking mechanisms.
- Large data volumes do not cause lock durations exceeding allowed thresholds.
- Old and new application versions remain compatible during transition periods.
- Rollbacks or recovery plans are defined and tested when appropriate.

Do not assume every migration can roll back safely. Dropping a column or performing lossy data transformations may be irreversible. Ensure backups, recovery plans, and stop criteria exist before running on critical data.

## 3. Testing Communication with Caches

### Understanding Cache Roles and Patterns

Caches store copies of data to reduce latency or load on primary data sources. A cache may reside in the application process, on a separate host, or in a distributed service. Common patterns include:

- Cache-aside: the application reads the cache first; on a miss, it reads the primary source and populates the cache.
- Read-through: the cache layer loads data from the primary source on a cache miss.
- Write-through: data is written through the cache, updating the primary source synchronously.
- Write-behind: data is written to the cache first and flushed asynchronously to the primary source.
- Refresh-ahead: data is refreshed before expiration according to policy.

Each pattern carries different consistency, latency, and risk characteristics. The team must understand the pattern in use before selecting oracles and scenarios.

~~~mermaid
flowchart TD
    A["Application Reads Data"] --> B{"Cache hit?"}
    B -->|Yes| C["Return Data from Cache"]
    B -->|No| D["Read Primary Source"]
    D --> E["Store in Cache with TTL"]
    E --> C
~~~

### Testing Cache Hits, Cache Misses, and Keys

For each read path, test:

- Cache hits return the right data for the right tenant or user.
- Cache misses query the primary source and store data under the right key.
- Keys include sufficient components to differentiate data, such as tenant, locale, permissions, or version.
- Keys do not accidentally contain sensitive data or values that leak via logs.
- Concurrent cache misses do not trigger excessive duplicate queries.
- Missing entries are handled properly, avoiding negative caches holding stale absence too long.

Keys missing a tenant or role can cause one user to receive data cached for another. This is a severe data-isolation defect even when every individual database query is correct.

### Testing TTL and Expiration

TTL determines how long a cache entry is considered valid. Test:

- Entries exist before expiration and are evicted or refreshed after TTL.
- TTLs match data types and business policies.
- Zero, negative, or unconfigured TTLs have deterministic behavior.
- Caches do not keep serving expired entries due to clock skew or faulty eviction policies.
- Refreshes do not create error gaps for users if the system requires stale-while-revalidate.
- TTLs are applied consistently across instances and environments.

TTL alone does not guarantee fresh data. Data can change right after being cached. If the business requires immediate updates, an appropriate invalidation or synchronization mechanism is needed.

### Testing Invalidation and Data Updates

Cache invalidation is a subtle source of bugs because stale data still looks valid. Critical scenarios:

- Updating the primary source and reading data back through the cache.
- Deleting a record and verifying the cache stops returning it.
- Changing permissions or tenant status and verifying stale caches do not leak data.
- Updating part of a record while the cache holds a full copy.
- Multiple instances holding local caches and receiving invalidation signals.
- Invalidation events lost, delayed, or processed twice.

Define operation ordering clearly. If the application updates the database and then deletes the cache entry, there may be a brief window where other requests read stale cache. If it deletes the cache entry before database commit, another request may load stale data back into the cache. Choose ordering and synchronization based on product consistency requirements.

### Testing Stale Data and Acceptable Consistency Levels

Not all data types require the same consistency. Article lists may tolerate several seconds of lag; account balances, access permissions, or payment statuses may demand stricter guarantees.

For each data type, define:

- The authoritative data source.
- Maximum acceptable staleness.
- States where stale data must never be served.
- Behavior when the cache is unavailable.
- How to detect and repair cache drift from the primary source.

A strategy may bypass caching for sensitive data or re-read the primary source to confirm before critical operations. This must be grounded in actual business requirements and architecture.

### Testing Cache Stampedes, Eviction, and Capacity Limits

When a popular key expires, many requests may hit the primary source simultaneously and rebuild the cache together. This phenomenon can cause load spikes. Check:

- Are concurrent misses on the same key coalesced or throttled?
- Are TTLs spread with jitter to avoid synchronized expiration?
- Is there appropriate locking or single-flight protection?
- Does cache eviction affect correctness, or only increase primary queries?
- Does a full cache or memory limit behave as expected?
- Can one large key or high-cardinality keys cause abnormal memory growth?

Caches must be treated as performance optimizations. If the cache loses entries, the product must maintain correctness via the primary data source, even if slower.

### Testing Cache Unavailability

Simulate cache timeouts, connection refusals, restarts, or network loss. Verify:

- Does the application fall back to the primary source when appropriate?
- Is fallback rate-limited to avoid overloading the database?
- Do cache errors break primary-source write operations?
- After cache recovery, is data refreshed or invalidated properly?
- Do users avoid receiving false success states when critical operations fail?

Do not always bypass the cache on error. For permission or sensitive data, fallback must follow security policies; never serve stale data or default to broad permissions just to preserve availability.

## 4. Testing Communication with Queues and Messaging Systems

### Distinguishing Queues, Topics, and Consumers

Queues typically hold jobs awaiting consumer processing. Pub/sub systems can broadcast one event to multiple subscribers. A broker may provide queues, topics, partitions, and subscriptions with distinct semantics.

Before testing, determine:

- Which producer emits messages?
- Which queue, topic, exchange, or subscription receives them?
- How are routing keys or partition keys used?
- Which consumer group processes the messages?
- How long are messages retained and when are they deleted?
- How do ack, retry, visibility timeout, or offset commits work?
- Is there a dead-letter queue (DLQ) or error-handling flow?

Do not infer semantics solely from technology names. Different brokers handle acknowledgements, ordering, retries, and retention differently.

### Testing Message Schemas and Payloads

Producers and consumers must share the same contract. Verify:

- Event names, schema versions, and content types.
- Required fields, data types, units, and default values.
- Event IDs, correlation IDs, aggregate IDs, or partition keys.
- Timestamps, time zones, and version ordering.
- Whether sensitive data is minimized or masked.
- How consumers handle unknown fields, missing fields, or newer versions.
- Whether schema evolution stays compatible with running legacy consumers.

A syntactically valid message can still be semantically wrong. For instance, a numeric `amount` field without currency units may be interpreted differently by consumer and producer. Contracts must define data meaning as well.

### Verifying Message Publishing and Receiving

On the producer side, check:

- Messages reach the right queue/topic.
- Routing keys or partition keys are accurate.
- Producers receive confirmations per broker semantics.
- Publish errors, timeouts, and broker unavailability are handled.
- One business operation does not emit unintended duplicate messages.
- Critical messages are not lost if the application crashes between writing data and publishing.

On the consumer side, check:

- Consumers connect to the right subscription with proper permissions.
- Valid messages are processed and acknowledged at the right time.
- Failed messages are not acked before processing completes.
- Consumers can resume after restarts.
- Duplicate messages are handled safely.
- Consumers do not over-consume beyond capacity, causing uncontrolled backlogs.

### Understanding At-Most-Once, At-Least-Once, and Exactly-Once

Delivery semantics terms describe how systems deliver messages:

- **At-most-once:** messages are delivered at most once; they may be lost if failures happen at an unfortunate moment.
- **At-least-once:** messages are redelivered until acknowledged per broker mechanism; consumers may receive duplicates.
- **Exactly-once:** some platforms provide processing guarantees within specific scopes and conditions, though this should not be taken to mean every external side effect occurs exactly once system-wide.

In many systems, consumers must be designed to be idempotent even when the broker offers deduplication. If a consumer updates a database and crashes before sending an ack, the broker may redeliver the same message. The next processing attempt must recognize the event was already applied or guarantee the operation causes no duplicate effects.

For example, use a unique event ID and an inbox/processed-events table to record processed messages within the same transaction as business changes. Exact mechanisms must fit the broker, database, and latency requirements.

### Testing Acknowledgements and Ack Timing

Acking too early can lose work if a consumer crashes before completion. Acking too late can cause the broker to redeliver messages even after side effects occurred.

Test these timings:

1. Consumer receives a message but has not started processing.
2. Consumer stops mid-processing.
3. Database commit succeeds, but ack has not been sent.
4. Ack is sent, but the response is lost.
5. Consumer handles transient errors or unrecoverable errors.
6. Consumer restarts while messages are still locked or visibility timeouts are expiring.

Verify final state, side-effect counts, and message statuses. Do not check only logs showing that the handler was invoked.

### Testing Retries, Backoff, and Dead-Letter Queues

Retries suit transient errors such as timeouts or brief dependency outages. Invalid data or business rule violations generally require different handling.

Test:

- Classification of retryable vs. non-retryable errors.
- Maximum retry counts and wait intervals.
- Exponential backoff and jitter when needed to prevent thundering herds.
- Whether messages preserve IDs and correlation IDs across retries.
- Whether messages move to the DLQ properly after exhausting retries.
- Whether DLQ entries preserve error info, attempt counts, and payload needed for investigation.
- Whether data repair and message replay procedures are controlled.
- Whether replaying can produce duplicate side effects.

A DLQ is not a place to forget messages. Ensure alerts fire on new DLQ entries, with clear ownership, analysis workflows, and replay or discard criteria.

### Testing Ordering and Concurrent Processing

Some business rules require event ordering per entity—for example, creating an order before updating shipping status. Brokers may guarantee order only within a partition or queue, not globally.

Check:

- Partition keys or routing keys keep related events in the required order.
- Consumers can process in parallel without breaking business rules.
- Late-arriving events do not revert state to an older version.
- Duplicate events do not create side effects.
- One poisoned message does not unintentionally block the entire queue.
- Scaling consumers up or down does not drop or mishandle in-flight messages.

If global ordering is not guaranteed, the application may need sequence numbers, version checks, or rules rejecting stale updates.

### Testing Backlogs, Retention, and Throughput Capacity

Growing backlogs can delay user outcomes even when the initial API returned success. Tests should consider:

- Producer and consumer rates under representative load.
- Queue depth and age of the oldest message.
- Average and high-percentile processing times.
- Behavior when consumers slow down or stop.
- Memory limits, storage capacity, and broker quotas.
- Retention, TTL, compaction, or message deletion policies.
- Ability to scale consumer count while preserving order and correctness.
- Alerting mechanisms when backlog or message age exceeds thresholds.

Do not measure only messages per second. Measure the time from event emission to completion of the business effect, as this is the latency that impacts users and business processes.

## 5. Testing Consistency Across Databases, Caches, and Queues

### Avoiding Committed Writes with Lost Events

A common bug occurs when the application commits to the database and then fails to publish the message. Business state changed, yet downstream workers never learn there is work to do.

A common solution is the transactional outbox: write business changes and an outbox record in the same database transaction; a separate process reads the outbox and publishes events. Test:

- Business changes and outbox rows commit or roll back together.
- The publisher can republish after timeouts without creating duplicate side effects.
- Outbox rows are marked sent safely according to rules.
- The worker recovers after stopping between publishing and updating row status.
- Outbox backlog is monitored with a remediation process.

~~~mermaid
flowchart LR
    A["Business Request"] --> T["Single Transaction"]
    T --> DB[("Business Tables")]
    T --> O[("Outbox Table")]
    O --> P["Outbox Publisher"]
    P --> Q[["Broker / Queue"]]
    Q --> C["Consumer"]
    C --> D[("Target Database")]
~~~

An outbox binds business state changes to the intent to emit events, yet the publisher can still send duplicates. Consumers must still handle messages idempotently.

### Avoiding Duplicate Side Effects on Consumer Retries

A consumer can perform side effects and fail before acknowledging the message. Redelivery will run the handler again. Verify how the consumer tracks event IDs, processing states, and business outcomes.

When updating a database and marking an event processed, perform both in the same transaction when targeting the same database. When side effects occur in external services, implement idempotency keys or reconciliation workflows suited to that service.

### Testing Database and Cache Update Ordering

If the database is the authoritative source, the cache must reflect changes per defined rules. Test scenarios:

- Database commits, but cache invalidation fails.
- Cache is deleted before database commit.
- Cache-update events arrive late or out of order.
- Two concurrent updates target the same key.
- Cache is refreshed from a lagging database replica.
- Cache still holds data after access permissions have been revoked.

Define acceptable consistency windows and recovery methods when invalidations are lost. For sensitive data, bypass caching or re-verify permissions from the authoritative source.

### Testing End-to-End Journeys

A representative system test should trace one transaction across all components. For instance, when a user creates an order:

1. API validates the request and writes the order to the database.
2. The transaction writes an event to the outbox.
3. Publisher sends the event to the queue.
4. Consumer handles inventory and updates status.
5. Cache is invalidated or refreshed.
6. Notification service sends the outcome to the user.

Inspect final state across the database, cache, queue, and UI. Verify no unexpected stuck events exist, no duplicate records appear, and notifications reflect the authoritative state.

## 6. Designing Test Environments and Data

### Using Real Components or Representative Environments

For databases, caches, and brokers, use containers, test instances, or managed sandboxes to verify real behavior. Mocks remain useful for unit tests, though they do not replace integration evidence.

Record environment details:

- Versions of databases, cache servers, and brokers.
- Schema, index, isolation level, and connection pool configurations.
- Cache eviction, TTL, and replication policies.
- Queue/topic, partition, retention, ack, and retry policies.
- Access permissions, secrets, certificates, and network policies.
- Worker settings, consumer counts, and concurrency levels.
- Differences from production that could affect results.

When sharing containers or environments, isolate database names, schemas, key prefixes, queues/topics, and consumer groups so runs do not interfere with one another.

### Creating Repeatable Data

Test data must be created and cleaned up deterministically. A dataset should include:

- Valid records with complete relationships.
- Missing, duplicate, and boundary values.
- Before- and after-transition states.
- Multiple tenants or roles to verify data isolation.
- Sufficient data volume to check queries, indexes, or pagination when needed.
- Valid, malformed-schema, duplicate, late, and unprocessable messages.

Avoid production data or real secrets without authorization and approved procedures. Use synthetic or de-identified data, and define retention limits and deletion procedures.

### Isolating State Across Runs

Databases, caches, and queues can all retain state after tests finish. Without cleanup, subsequent runs may read stale cache entries, receive leftover messages, or hit unique key collisions.

Useful isolation techniques:

- Dedicated databases/schemas per suite or run ID.
- Dedicated key prefixes for caches.
- Dedicated queues/topics or subscriptions where the environment allows.
- Unique event IDs and correlation IDs per run.
- Verified setup and teardown that can be rerun safely.
- Clear cleanup windows for leftover data.

Never delete shared data or queues without agreed permissions and scope. For systems holding critical data, identify owners and recovery plans before running destructive scenarios.

## 7. Verifying Failures and Resilience

### Building a Failure Matrix by Component

Fault testing must be deliberate. A simple matrix guides scope:

| Component | Failure Scenario | Behavior to Verify |
|---|---|---|
| Database | Connection lost before query | Clear timeout; resources not held indefinitely |
| Database | Error mid-transaction | Rollback or deterministic final state |
| Database | Deadlock or conflict | Bounded retries or handleable error returned |
| Database | Pool exhausted | Appropriate backpressure, timeouts, and alerts |
| Cache | Cache miss or key expiration | Reads primary source and refreshes properly |
| Cache | Cache unavailable | Controlled fallback without leaking data |
| Cache | Lost invalidation | Detects stale data and resynchronizes |
| Queue | Broker unavailable on publish | Error retained or outbox waits to publish |
| Queue | Consumer crashes before ack | Message redelivered and handled safely |
| Queue | Invalid payload | Routed to error flow/DLQ per policy |
| Queue | Growing backlog | Alerting, throttling, and recovery capability |

### Testing Controlled Timeouts and Retries

Simulate latency, dropped connections, or transient errors at exact boundaries. Check retry counts, wait intervals, total duration, and side effects. Unbounded retries can worsen outages by amplifying load on degraded components.

For non-idempotent operations, check outcomes before resending or use idempotency keys. For queues, know whether retries are controlled by the broker or the application so two retry layers do not multiply attempt counts.

### Testing Restarts and Recovery After Disruption

Stop database connections, cache nodes, brokers, or workers at different moments. After components recover, verify:

- Connections re-establish and stale resources are released.
- In-flight transactions or jobs reach clear states.
- Unacknowledged messages are redelivered per semantics.
- Outboxes or backlogs resume processing.
- Caches refresh or re-invalidate.
- No data is lost and no duplicate side effects occur outside rules.
- Alerts fire and events are logged sufficiently for investigation.

Do not inject faults into production or shared services without proper procedures, scope, and authorization.

## 8. Security and Privacy at Data Boundaries

Databases, caches, and queues can all store or transmit sensitive data. Tests should verify:

- Service accounts hold only least-privilege permissions.
- Tenants or users cannot read each other's data.
- Sensitive data is encrypted or masked as required.
- Secrets never appear in public configs, logs, or unnecessary payloads.
- Cache keys and queue routing do not expose sensitive information.
- Message brokers authenticate producers and consumers per policy.
- DLQ data has controlled access permissions and retention windows.
- Test data is managed and deleted per policy.

Tenant-isolation testing must cover caches and queues as well. A database query with a valid tenant filter still leaks data if the cache key omits the tenant. Likewise, a consumer with overly broad permissions can read messages beyond its intended scope.

## 9. Observability and Diagnostics

### Using Appropriate Signals per Component

Metrics to monitor include:

| Component | Metrics or Signals | Meaning |
|---|---|---|
| Database | Query latency, error rate, connection pool usage, lock wait, deadlocks | Detects slow queries, pool exhaustion, and contention |
| Cache | Hit ratio, miss ratio, evictions, memory usage, latency, timeouts | Evaluates cache effectiveness and degradation risks |
| Queue | Queue depth, oldest message age, publish/consume rate, retries, DLQ count | Detects backlogs, slow consumers, and failed messages |
| Worker | Processing duration, failure rate, retry count, concurrency | Identifies throughput capacity and bottlenecks |
| Journey | Time from request to business state completion | Measures end-to-end experience rather than a single component |

Do not optimize a single metric in isolation. For instance, a high cache hit ratio is bad if the cache serves stale data; low queue depth is bad if messages are dropped before processing. Combine metrics with business state verification.

### Cross-Component Tracing

Use correlation IDs or trace IDs to link requests from APIs to databases, publishers, brokers, consumers, and downstream services. Record key timestamps such as outbox write, publish, consume, commit, and ack.

Never log passwords, tokens, secret keys, or unnecessary personal data. Logs need enough context for investigation while adhering to security and privacy policies.

### Verifying Alerts and Runbooks

Tests should not merely check that metrics are emitted, but also verify that alerts trigger properly when thresholds are breached. For example:

- Prolonged connection pool waits or rising database errors.
- Unusual spikes in cache timeouts or evictions.
- Queue backlogs and message ages exceeding thresholds.
- New messages appearing in the DLQ.
- Growing outbox backlogs or stalled publishers.
- Continuous worker retries or zero active consumers.

Runbooks should state owners, scoping steps, diagnostic procedures, replay conditions, and final-state verification steps. An alert without an owner or clear actions provides no real resilience.

## 10. Example: Testing an Asynchronous Order Creation Journey

Suppose a commerce application lets users create orders. The API writes the order to the database and creates an outbox record in the same transaction. A publisher sends the `order-created` event to the broker. A consumer checks inventory, updates status, and emits the next event. A cache holds a copy of order status for fast UI reads.

### Goals and Risks

| Goal | Risk | Evidence to Collect |
|---|---|---|
| Order is persisted durably | Incomplete transaction rollback | Order and outbox rows after failure |
| Events are not lost | Publish fails after commit | Outbox backlog, published event count |
| Consumer avoids duplicate processing | Broker redelivers after worker crash | Event ID, side-effect count, order status |
| Cache reflects fresh status | Invalidation lost or delayed | Database and cache values over time |
| Journey recovers cleanly | Broker or database temporary outage | Final state after recovery and reconciliation |

### Representative Scenarios

1. Submit a valid order creation request; verify order and outbox commit together.
2. Trigger a failure before commit; verify neither order nor outbox exists.
3. Pause the broker after database commit; verify outbox remains pending and the publisher resends upon recovery.
4. Let the consumer process the event and crash before ack; verify redelivery occurs without duplicate order processing.
5. Send the same event ID multiple times; verify consumer idempotency.
6. Disconnect the cache; verify the application falls back per policy and returns no corrupt data.
7. Delay invalidation; verify stale-data bounds and resynchronization mechanism.
8. Drive producer rate above consumer rate during testing; observe backlog, message age, and catch-up behavior.
9. Send a malformed-schema payload; verify the message follows error policy and remains investigable.

Reconcile results across multiple locations: database, outbox, broker, processing state, cache, and UI. Do not rely solely on API logs to conclude an order completed.

## 11. Common Mistakes

- **Using only mocks to test integration:** mocks do not prove real database, cache, or broker behavior.
- **Checking only API responses:** a success response does not prove data committed or messages were processed.
- **Ignoring concurrency:** race conditions, lost updates, or overselling appear only when multiple requests act concurrently.
- **Treating caches as authoritative data sources:** caches can expire, evict entries, or drift from primary sources.
- **Assuming queues guarantee exactly-once processing:** delivery semantics and side effects must be verified explicitly.
- **Acking before processing completes:** mid-flight worker crashes can lose work.
- **Unbounded retries:** can trigger cascading load or duplicate side effects.
- **Ignoring the DLQ:** failed messages accumulate with nobody investigating or replaying them.
- **Not isolating test data:** shared cache keys, queues, and databases cause runs to interfere with each other.
- **Measuring only throughput:** misses message age, end-to-end latency, and business state.
- **Not testing cross-component permissions:** data can leak through caches or queues even when database queries are right.
- **Failing to verify recovery:** systems work normally yet lose data or drift in state after outages.

## 12. Deliverables Needed Before Finalizing Integration Testing

A plan for testing database, cache, and queue communication should include:

1. **Dependency and data flow diagram:** producers, consumers, authoritative data sources, synchronous and asynchronous points.
2. **Communication contracts:** schemas, data types, keys, routing, permissions, timeouts, retries, TTLs, acks, and retention.
3. **Goals and risks:** integrity, consistency, performance, security, resilience, and user impact.
4. **Scenario matrix:** happy paths, errors, boundaries, concurrency, duplicates, late arrivals, disconnects, and recovery.
5. **Environments and data:** versions, configurations, synthetic data, isolation, and cleanup approaches.
6. **Oracles and pass criteria:** database, cache, queue states, side effects, and end-to-end outcomes to verify.
7. **Observability plan:** metrics, logs, traces, alerts, and transaction tracing methods.
8. **Responsibilities:** component owners, test executors, investigators, and approvers.
9. **Limitations and residual risks:** unsimulated behaviors, environment differences, and areas requiring extra checks.

Before execution, review:

- Are authoritative data sources and consistency semantics defined?
- Are schemas and contracts across producers, consumers, and databases verified?
- Do transactions preserve business state and outbox records properly?
- Do cache keys, TTLs, invalidation, and fallbacks meet requirements?
- Do queue tests verify acks, retries, DLQs, ordering, and idempotency?
- Are concurrency, timeouts, process crashes, and recovery scenarios covered?
- Are test data and environments isolated, protected, and cleaned up?
- Can a single transaction be traced across components?
- Is final state verified against the authoritative data source?

Testing communication with databases, caches, and queues delivers value when it proves state and side effects across boundaries, including under failure conditions. Update scenarios whenever schemas, cache policies, broker semantics, load, or business flows change. Doing so gives the team reliable evidence that components not only work individually, but also collaborate properly to fulfill product goals.
