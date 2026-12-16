# Designing Connections to Databases, Files, and External Services

In **dataflow programming**, programs typically ingest data from multiple sources, transform it through operators, and write results to one or more destinations. Sources can be databases, files, or external services accessed via HTTP/gRPC/message APIs. Each system has different data representations, load limits, authentication mechanisms, and failure semantics. Therefore, connection design must clearly define data contracts and behavior at every I/O boundary.

A reliable pipeline does more than open a connection. It must answer: whether data is read as a snapshot or a change stream; when a record is considered processed; how outputs are committed; whether retries can produce duplicate side effects; how partially written files are detected; and from which checkpoint the system recovers after a failure.

This lesson covers organizing sources, sinks, and adapters for databases, files, and external services; normalizing schemas; and managing transactions, checkpoints, retries, timeouts, idempotency, backpressure, security, and operational observability. Java examples use adapter interfaces and CompletableFuture to compose asynchronous data sources.

## 1. Connection Model in a Dataflow Graph

A pipeline typically has three component groups:

- **Source:** reads or receives data from databases, files, brokers, or APIs.
- **Operator:** validates, normalizes, joins, enriches, aggregates, or transforms data.
- **Sink:** writes results to databases, files, APIs, or message brokers.

```mermaid
flowchart LR
    DB["Database source"] --> S["Source adapter"]
    F["File source"] --> S
    API["External API"] --> S
    S --> C["Canonical data contract"]
    C --> V["Validate / normalize"]
    V --> T["Transform / enrich"]
    T --> O["Output contract"]
    O --> D["Database sink"]
    O --> X["File sink"]
    O --> R["External service sink"]
```

Adapters translate external protocols and structures into data contracts the pipeline understands. Operators execute business logic; sinks translate outputs to target protocols.

Separating adapters from business logic lets you:

- Swap databases or HTTP clients with minimal impact on operators.
- Test operators with mock data without needing external systems.
- Apply timeouts, retries, rate limits, and metrics per dependency.
- Manage credentials and connection pools at the right boundaries.
- Clearly define commit points, checkpoints, and recovery.

## 2. Defining Data Contracts Before Connecting

A pipeline may receive JSON from APIs, rows from databases, and CSV from files. If each source keeps its own raw representation, downstream operators accumulate source-specific branches, making the graph hard to maintain.

Define a **canonical data contract** or an appropriate set of internal schemas:

```json
{
  "eventId": "evt-2048",
  "source": "orders-db",
  "entityId": "order-901",
  "version": 7,
  "eventTime": "2026-12-06T10:15:30Z",
  "operation": "UPDATE",
  "payload": {
    "customerId": "customer-42",
    "amountCents": 125000
  }
}
```

Commonly needed fields:

| Field | Purpose |
| --- | --- |
| `eventId` | Identifies a single event for deduplication |
| `source` | Traces emitting source or connector |
| `entityId` | Identifies the business entity |
| `version` / `sequence` | Detects stale, out-of-order, or newer updates |
| `eventTime` | Time when the business event occurred |
| `operation` | `INSERT`, `UPDATE`, `DELETE`, or equivalent event type |
| `payload` | Normalized business data |
| `schemaVersion` | Schema version for handling evolution |

Not every pipeline needs every field. Choose fields based on actual semantics; never generate a new `eventId` on each retry if deduplication across redeliveries is required.

### 2.1. Normalizing Data Types

Sources can represent the same concept in different ways:

| Concept | Database | JSON API | CSV |
| --- | --- | --- | --- |
| Time | TIMESTAMP | ISO-8601 string | Text in defined format |
| Money | DECIMAL | Number or string | Decimal text |
| ID | UUID/BIGINT | String | Text |
| Missing value | NULL | `null` or absent field | Empty field |
| Record deletion | DELETE/CDC tombstone | DELETE event | Row marker or separate file |

Normalization should specify:

- Whether timestamps use UTC or a specific timezone.
- Exact decimals or integer minor units for money, avoiding floating-point.
- Whether IDs are case-sensitive.
- Semantics of `null`, absent fields, and default values.
- Decimal scale, rounding, and overflow behavior.
- File encoding, delimiter, escaping, and newlines.

### 2.2. Schema Validation and Schema Evolution

When source schemas change, the pipeline must decide how to handle them:

- Adding optional fields can be backward compatible.
- Changing field types can break older consumers.
- Removing fields can leave operators without required inputs.
- Changing field semantics is riskier than renaming fields.

Version schemas, test compatibility during deployment, and define policies for invalid events: reject, quarantine, dead-letter, or apply deliberate defaults. Never silently ignore unknown fields or coerce parse failures into zero.

## 3. Adapter Design and Responsibility Boundaries

Adapters should handle protocol-level concerns:

- Opening/closing connections or clients.
- Reading/writing via the external system's API.
- Converting wire formats to canonical contracts.
- Mapping protocol errors to internal error categories.
- Propagating metadata such as offsets, versions, ETags, or request IDs.
- Handling timeouts, authentication, and resource cleanup.

Operators should focus on business logic:

- Checking business rules.
- Joining/enriching/aggregating.
- Deciding outputs to emit.
- Constructing commands or events with clear schemas.

Do not let operators open connections per event or scatter SQL/HTTP retry policies across multiple locations. Connection pools and retry policies belong in adapters/clients or a shared orchestration layer.

### 3.1. Source/Sink Interfaces

Internal interfaces can abstract sources and sinks:

```java
interface Source<T> extends AutoCloseable {
    T readNext() throws Exception;
    @Override
    void close() throws Exception;
}

interface Sink<T> extends AutoCloseable {
    void write(T value) throws Exception;
    void commit() throws Exception;
    @Override
    void close() throws Exception;
}
```

This is a simple abstraction. Real streaming sources typically require polling, subscriptions, offsets/ACKs, and cancellation; asynchronous sinks may return a `CompletionStage` or publisher. Do not force every connector into a synchronous interface if doing so sacrifices backpressure or native semantics.

## 4. Connecting to Databases

Databases are typically structured, transactional sources. Pipelines can read initial snapshots, read via cursors or watermarks, or consume changes via Change Data Capture (CDC).

### 4.1. Batch Snapshot Reads

For large tables, do not load the entire table into heap. Read by key ranges or cursors:

```sql
SELECT order_id, customer_id, amount, updated_at
FROM orders
WHERE order_id > ?
ORDER BY order_id
FETCH FIRST 1000 ROWS ONLY;
```

This is keyset pagination by `order_id`. It avoids some issues of offset pagination on large tables, though it only works properly when the key has a stable order and a matching index exists.

If reading by `updated_at`, multiple rows can share identical timestamps. Add a tie-breaker such as the primary key:

```sql
SELECT order_id, updated_at, amount
FROM orders
WHERE (updated_at, order_id) > (?, ?)
ORDER BY updated_at, order_id
FETCH FIRST 1000 ROWS ONLY;
```

Tuple comparison syntax and row limit clauses depend on the database. If unsupported, write the equivalent condition using the two columns explicitly.

### 4.2. Consistent Snapshots

If a pipeline reads multiple related tables, queries running at different times may observe inconsistent versions of data. Determine whether a consistent snapshot is needed:

- A transaction with appropriate isolation.
- Snapshot tokens or consistent snapshots provided by the database.
- Exporting a snapshot combined with CDC starting from a consistent log position.
- Accepting eventual consistency with documented limits.

Not every database retains long-lived snapshots for free. Long-running read transactions can hold MVCC versions, increasing storage pressure or affecting vacuum/cleanup. Choose a snapshot strategy matching data volume and runtime duration.

### 4.3. Reading Changes with CDC

CDC turns inserts/updates/deletes from transaction logs or change-tracking mechanisms into events:

```mermaid
flowchart LR
    DB["Database transaction log"] --> CDC["CDC connector"]
    CDC --> B["Change stream"]
    B --> P["Dataflow operators"]
    P --> V["Materialized view / sink"]
```

CDC is useful when continuous synchronization is needed without polling entire tables. Events must carry enough information to apply changes: primary key, operation, version/position, and old/new values if downstream computations need to retract prior contributions.

Some connectors emit only changed fields; others emit full rows; deletes may be represented as tombstones. Pipelines must understand connector semantics instead of assuming every event is a complete record.

### 4.4. Database Writes and Transactions

Database sinks should write in batches where appropriate to reduce round-trips. Specify:

- Does a transaction cover a single row, a batch, or a logical event group?
- When one row fails, roll back the entire batch or commit valid rows?
- Are unique keys or upserts available for retries?
- In what order are outputs and source offsets/checkpoints committed?
- Are deadlocks/serialization failures retried for the whole transaction?

Conceptual upsert example:

```sql
INSERT INTO customer_totals(customer_id, order_count, total_cents, version)
VALUES (?, ?, ?, ?)
ON CONFLICT (customer_id)
DO UPDATE SET
  order_count = EXCLUDED.order_count,
  total_cents = EXCLUDED.total_cents,
  version = EXCLUDED.version
WHERE customer_totals.version < EXCLUDED.version;
```

This uses PostgreSQL-style syntax; other databases may use `MERGE` or different syntax. The version condition prevents stale updates from overwriting newer versions when versions are managed properly.

### 4.5. Connection Pools and Concurrency Limits

Never open a database connection per event. Use a bounded pool with lifecycle management:

- Size the pool to database capacity.
- Configure acquire timeouts to avoid waiting indefinitely.
- Configure query timeouts and transaction timeouts.
- Release connections in `finally` or `try-with-resources`.
- Limit the number of concurrent operators sharing the pool.

Adding more workers does not mean the database can handle more connections. If the pool has 20 connections, spawning 200 workers only leaves workers waiting for connections; queues and latency rise without increasing throughput.

## 5. Connecting to Files

File sources/sinks can be CSV, JSON Lines, Parquet, Avro, XML, or binary. Files typically do not provide database-style transactions; pipelines need explicit conventions for files being written, partially written on failure, or reread.

### 5.1. Streaming File Reads

For large files, read record by record or in chunks:

```text
Open file
  -> read bounded chunk
  -> decode
  -> validate
  -> emit records
  -> close file
```

Never load entire files into memory when sizes are unbounded. For CSV, use a parser that handles quotes, delimiters, and newlines inside quoted fields; never use `split(",")` because commas can appear inside quoted values.

### 5.2. Encoding and Format

A file contract should specify:

- Charset, usually UTF-8.
- Presence of headers and column names.
- Delimiter, quote, and escape characters.
- Newline conventions.
- Null representations.
- Date/time formats and timezones.
- Compression and checksums if needed.
- Schema version or manifest.

With JSON Lines, each line is an independent JSON object; files can be read line-by-line and processed incrementally. Still, a truncated line at the end of a file must be detected and handled per policy.

### 5.3. Atomic File Output

If consumers read files while the pipeline is writing, they can see incomplete files. A common pattern:

1. Write to a temporary file on the same filesystem.
2. Flush and close the file.
3. If high durability is needed, force data to storage via platform APIs.
4. Atomically rename the temporary file to the final name if supported by the filesystem.
5. Publish a manifest/marker only once outputs are ready.

```mermaid
flowchart LR
    W["Write output.tmp"] --> F["Flush / close"]
    F --> R["Atomic rename"]
    R --> M["Publish manifest"]
    M --> C["Consumer reads final file"]
```

Atomic rename is generally guaranteed only within the same filesystem and depends on storage. Object storage like S3 lacks filesystem-style atomic renames; the right pattern is uploading objects under temporary/versioned keys, verifying completion, and publishing a manifest or pointer to final objects.

### 5.4. Checkpointing File Reads

Checkpoints can be:

- File path + byte offset.
- Record number.
- Partition/file ID + row group.
- Manifest version + file sequence.

Byte offsets are safe only when the format supports resuming on record boundaries and the file is immutable. For compressed files or columnar formats, raw offsets may not align with record boundaries; checkpoint by block/row group or use manifests.

If a file is overwritten while a job is reading it, path-only checkpoints could point into different contents. Store file size, modification/version ID, or checksums to confirm the source is still the exact same object.

### 5.5. Repeated Arrivals and Duplicate Files

File-ingestion pipelines need stable identity:

- Object key/path.
- Version ID or ETag/checksum.
- Manifest entry ID.
- Producer batch ID.

File names alone may be insufficient if producers rewrite files under the same name. Deduplication should rely on stable identities and store processed status alongside outputs/checkpoints using a consistent protocol.

## 6. Connecting to External Services

External services are typically invoked via HTTP/gRPC or messaging protocols. Unlike databases, a request can succeed on the server while the client times out before receiving the response. On retry, side effects can occur a second time.

### 6.1. API Clients and Adapters

Adapters should manage:

- Base URL and endpoint version.
- Authentication tokens/API keys.
- Connect timeouts and request/read timeouts.
- Serialization/deserialization.
- Status code mapping.
- Error-specific retry policies.
- Rate limits and concurrency limits.
- Correlation IDs and idempotency keys.

Do not retry all errors:

| Error Group | Appropriate Behavior |
| --- | --- |
| Transient DNS/connect timeout | Bounded retries |
| HTTP 429 | Honor `Retry-After`, slow down |
| HTTP 5xx | Retry if operation is safe or idempotent |
| HTTP 400 validation | Do not retry identical request |
| HTTP 401/403 | Refresh credentials or fail; do not retry infinitely |
| HTTP 404 | Depends on endpoint semantics; usually do not retry immediately |
| HTTP 409 conflict | Read state/version and resolve per business logic |

### 6.2. Timeouts Must Cover the Entire Request

An operation can span:

1. Waiting for the connection pool.
2. DNS/connect/TLS.
3. Sending the request.
4. Waiting for the response.
5. Parsing the body.

Timeouts should cover distinct phases if the client supports them. A timeout on socket reads alone may leave connection pool waits or pre-request queues unbounded.

### 6.3. Retries with Backoff and Jitter

A basic policy:

\[
delay_n=\min(maxDelay,baseDelay\times2^n)+jitter
\]

Where \(n\) is the number of retries performed. Jitter prevents many workers from retrying in lockstep after an outage.

Retries need:

- Maximum attempt count and total retry duration limits.
- Respecting `Retry-After` if present.
- Retrying only errors classified as transient.
- A retry budget to avoid retry storms.
- Idempotency keys whenever requests have side effects.
- Dead-letter or terminal failure paths after exhausting retries.

### 6.4. Idempotency Keys

For APIs creating payments/orders/jobs, sending the same logical request multiple times must return the same result or avoid duplicate side effects. Clients can send a stable idempotency key per logical operation:

```http
Idempotency-Key: order-901-capture-v1
```

Keys must not be regenerated on each retry. Servers must store the key alongside the outcome and handle duplicates atomically within committed semantics.

Idempotency alone does not prevent every race. If two processes send the same key concurrently, the server needs locks/unique constraints or transactions so only one operation executes.

### 6.5. Rate Limits and Concurrency Limits

Rate limits control request count per time interval; concurrency limits control in-flight request count. Services may enforce both.

If an API allows 100 requests/second while each request takes 2 seconds, achieving 100 requests/second can require around 200 concurrent requests by Little's Law in steady state. However, never increase concurrency blindly if providers cap concurrent connections or latency is rising.

When receiving HTTP 429s or growing queue wait times, the pipeline should slow down rather than adding more workers.

## 7. Combining Multiple Sources and Asynchronous Processing

An operator may need data from both a database and an API:

```mermaid
flowchart TD
    E["Order event"] --> D["Load customer from DB"]
    E --> A["Fetch risk score from API"]
    D --> J["Join by customerId"]
    A --> J
    J --> O["Enriched order"]
```

Two branches can run concurrently if independent. When combining results, determine:

- Wait for both, or is one branch optional?
- If one branch times out, use a cache/fallback?
- Do data from both sources share a snapshot/version?
- Can partial results be returned?
- What is the overall operator timeout?
- If the caller cancels, are child requests cancelled?

CompletableFuture simplifies composing async work, but does not automatically create distributed transactions. If the database query succeeds and the API call fails, the pipeline needs policies for partial completion, retries, or compensation.

## 8. Consistency Across Databases, Files, and APIs

A pipeline may read a database, write a file, and call an API. These three systems rarely share a transaction. You cannot assume an ACID transaction spans all three just because they are invoked from the same method.

### 8.1. Transaction Boundaries

Identify the commit point for each system:

| System | Completion Boundary |
| --- | --- |
| Database | Transaction commits successfully |
| File | File completed, published/renamed/manifested |
| HTTP API | Server confirms operation per contract; may require status lookup on timeout |
| Message broker | Output committed and offset/ACK confirmed per semantics |

### 8.2. Transactional Outbox

If a database update needs to emit an event for pipelines to call APIs or write files, use a transactional outbox:

1. Write business data and outbox row in the same database transaction.
2. Commit the transaction.
3. Publisher reads the outbox and emits events.
4. Consumers process events idempotently.
5. Mark outbox events as published per protocol.

The outbox closes the gap between committing data and publishing events. It does not guarantee messages are sent strictly once; publishers may redeliver, so consumers still need deduplication/idempotency.

### 8.3. Sagas and Compensation

When a workflow spans multiple side effects that cannot sit inside one transaction:

```mermaid
flowchart LR
    A["Reserve inventory"] --> B["Capture payment"]
    B --> C["Create shipment"]
    C --> D["Completed"]
    B -. "failure" .-> X["Release inventory"]
    C -. "failure" .-> Y["Refund / compensation"]
```

Sagas model independently committed steps and compensating actions when later steps fail. Compensation is not necessarily an exact rollback; for instance, a refund is a new business operation, not erasing capture history.

Use sagas only when the business accepts eventual consistency and explicitly defines intermediate states, retries, and compensations.

## 9. Checkpointing and End-to-End Exactly-Once

Checkpoints record read progress alongside recoverable state. If source offsets commit before outputs, crashes can lose outputs. If outputs are written first while offsets remain uncommitted, crashes can reprocess events.

Coordination approaches:

- Transactions covering both outputs and offsets when brokers/databases support integrated commits.
- Idempotent sinks using keys/versions so rewrites are safe.
- Outbox/inbox patterns coordinating messages and databases.
- Deduplication tables recording event IDs and results in one transaction.

Never claim end-to-end exactly-once simply because a broker or framework offers an exactly-once feature within a narrow scope. Explicitly state the boundary: source-to-state, state-to-sink, or end-to-end including API side effects.

## 10. Connection Security

Credentials and data passing through connectors must be protected:

- Store secrets in secret managers or secure config stores, never hard-coded in source.
- Use TLS for network connections and verify certificates.
- Apply least privilege to database accounts and API tokens.
- Separate credentials per environment and service.
- Rotate credentials and maintain revocation procedures.
- Never log passwords, tokens, full authorization headers, or sensitive data.
- Restrict network egress and allowed endpoints.
- Validate inputs from files/APIs as untrusted data.
- Use encryption at rest for files/state when required by security policies.

### 10.1. SQL Injection

Never concatenate inputs into SQL:

```java
// Avoid: SQL injection risk
String sql = "SELECT * FROM orders WHERE customer_id = '"
        + customerId + "'";
```

Use parameterized queries:

```java
String sql = "SELECT * FROM orders WHERE customer_id = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, customerId);
```

Table/column names generally cannot be bound as value parameters; if dynamic selection is needed, use fixed allowlists rather than raw input.

### 10.2. File Path Traversal

Never concatenate user-provided filenames onto a base directory and open them directly. Canonicalize paths, verify they remain under the permitted root, and enforce name/extension allowlists when appropriate. Account for symlinks and race conditions when environments allow external filesystem changes.

## 11. Resource and Lifecycle Management

Connectors typically own connection pools, HTTP clients, file handles, thread pools, or subscriptions. Define owners and lifecycles:

- Create clients/pools once per service lifecycle, not per event.
- Close file handles upon completion or cancellation.
- Close HTTP/database clients on application shutdown.
- Bound connection counts, requests, and file descriptors.
- Use timeouts when acquiring resources.
- Return resources in `finally`/`try-with-resources`.
- Never let one operator close a shared client still used by other operators.

For unbounded streams, implement cancellation and graceful shutdown to stop accepting inputs, drain active work within time limits, commit checkpoints, and close connectors.

## 12. Backpressure and Bounded Buffering at I/O Boundaries

Sources can emit faster than sinks can write. If adapters read unboundedly into unbounded queues, heap grows until GC stalls or processes fail.

When arrival rate \(\lambda\) exceeds service rate \(\mu\), backlogs grow:

\[
\frac{dQ}{dt}\approx\lambda-\mu
\]

Mitigations:

- Bounded queues and small-batch requests/polls.
- Bounding concurrent requests to APIs/databases.
- Pausing/resuming sources when downstream fills up.
- Using brokers or durable spools for backlogs needing long retention.
- Shrinking batch sizes when memory or latency exceeds thresholds.
- Rejecting or dead-lettering per policy when no more data can be accepted.

Not every connector propagates backpressure across networks. If an API source does not support pausing, apply client-side rate limits or ingest into a durable queue with explicit capacity.

## 13. Observing Connections and Data Quality

Metrics should be tagged per connector/dependency, not only pipeline-wide:

| Metric | Meaning |
| --- | --- |
| `connector_requests_total` | Read/write request count |
| `connector_errors_total` | Errors by connector category |
| `connector_latency` | Connection/request latency |
| `connection_pool_active` | Active connections in use |
| `connection_pool_wait` | Time spent waiting for connections |
| `source_records_read` | Records read count |
| `sink_records_written` | Records written count |
| `source_lag` | Lag behind source position |
| `checkpoint_age` | Age of latest checkpoint |
| `retry_total` | Retry count |
| `dead_letter_total` | Records routed to dead-letter |
| `schema_validation_failures` | Schema-invalid records |
| `duplicate_events_total` | Duplicate events filtered |
| `in_flight_requests` | Pending/active requests |
| `backpressure_duration` | Time spent throttled |

Logs should include correlation IDs, event IDs, connector names, operations, and error categories. Avoid logging full payloads or credentials. Traces can link source reads, operators, and sink writes to pinpoint stages adding latency.

### Data Reconciliation

For data-movement pipelines, track:

- Records read vs. records written.
- Rejected/quarantined record counts.
- Total amounts/counts per partition or time window.
- Source offsets and sink commit versions.
- Published file/object counts against manifests.

Discrepancies are not always bugs when filters/drops are defined; however, every discrepancy must be explainable via metrics or audit records.

## 14. Java Example: Combining Database, File, and API via Adapters

The Java 17 example below illustrates the program structure:

- A database adapter loads an order.
- A file adapter appends an audit record.
- An API adapter fetches enrichment data from an external service.
- `CompletableFuture` chains the asynchronous I/O stages.
- Dedicated executors bound resources independently for database, file, and API.

To remain self-contained without external libraries, adapters use simulated implementations. In real applications, replace implementations with JDBC, NIO/file storage, and HTTP clients while preserving interfaces and orchestration at appropriate boundaries.

```java
import java.time.Instant;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ExternalConnectionsPipelineDemo {
    record Order(
            String orderId,
            String customerId,
            long amountCents,
            Instant createdAt
    ) {}

    record Enrichment(String riskLabel, String region) {}

    record Output(
            String orderId,
            String customerId,
            long amountCents,
            String riskLabel,
            String region
    ) {}

    interface OrderRepository {
        Order findById(String orderId) throws Exception;
    }

    interface RiskService {
        Enrichment enrich(Order order) throws Exception;
    }

    interface AuditFile {
        void append(Output output) throws Exception;
    }

    static final class DemoOrderRepository implements OrderRepository {
        @Override
        public Order findById(String orderId) {
            return new Order(
                    orderId,
                    "customer-42",
                    125_000,
                    Instant.parse("2026-12-06T10:15:30Z"));
        }
    }

    static final class DemoRiskService implements RiskService {
        @Override
        public Enrichment enrich(Order order) throws InterruptedException {
            try {
                Thread.sleep(80); // Simulate remote I/O latency.
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }
            return new Enrichment("LOW", "APAC");
        }
    }

    static final class DemoAuditFile implements AuditFile {
        @Override
        public void append(Output output) {
            // Console output stands in for a file append in this demo.
            System.out.println("AUDIT " + output);
        }
    }

    private final OrderRepository repository;
    private final RiskService riskService;
    private final AuditFile auditFile;
    private final ExecutorService databaseExecutor;
    private final ExecutorService apiExecutor;
    private final ExecutorService fileExecutor;

    ExternalConnectionsPipelineDemo(
            OrderRepository repository,
            RiskService riskService,
            AuditFile auditFile,
            ExecutorService databaseExecutor,
            ExecutorService apiExecutor,
            ExecutorService fileExecutor) {
        this.repository = repository;
        this.riskService = riskService;
        this.auditFile = auditFile;
        this.databaseExecutor = databaseExecutor;
        this.apiExecutor = apiExecutor;
        this.fileExecutor = fileExecutor;
    }

    CompletableFuture<Output> process(String orderId) {
        CompletableFuture<Order> orderFuture =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        return repository.findById(orderId);
                    } catch (Exception ex) {
                        throw new CompletionException(ex);
                    }
                }, databaseExecutor);

        return orderFuture.thenCompose(order -> {
            CompletableFuture<Enrichment> enrichmentFuture =
                    CompletableFuture.supplyAsync(() -> {
                        try {
                            return riskService.enrich(order);
                        } catch (Exception ex) {
                            throw new CompletionException(ex);
                        }
                    }, apiExecutor);

            return enrichmentFuture.thenApply(enrichment ->
                    new Output(
                            order.orderId(),
                            order.customerId(),
                            order.amountCents(),
                            enrichment.riskLabel(),
                            enrichment.region()));
        }).thenApplyAsync(output -> {
            try {
                auditFile.append(output);
                return output;
            } catch (Exception ex) {
                throw new CompletionException(ex);
            }
        }, fileExecutor);
    }

    public static void main(String[] args) {
        ExecutorService dbPool = Executors.newFixedThreadPool(2);
        ExecutorService apiPool = Executors.newFixedThreadPool(4);
        ExecutorService filePool = Executors.newFixedThreadPool(1);

        try {
            ExternalConnectionsPipelineDemo pipeline =
                    new ExternalConnectionsPipelineDemo(
                            new DemoOrderRepository(),
                            new DemoRiskService(),
                            new DemoAuditFile(),
                            dbPool,
                            apiPool,
                            filePool);

            Output result = pipeline.process("order-901").join();
            System.out.println("RESULT " + result);
        } finally {
            dbPool.shutdown();
            apiPool.shutdown();
            filePool.shutdown();
            try {
                dbPool.awaitTermination(5, TimeUnit.SECONDS);
                apiPool.awaitTermination(5, TimeUnit.SECONDS);
                filePool.awaitTermination(5, TimeUnit.SECONDS);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Save as `ExternalConnectionsPipelineDemo.java`, compile, and run on JDK 17+:

```text
javac ExternalConnectionsPipelineDemo.java
java ExternalConnectionsPipelineDemo
```

Output:

```text
AUDIT Output[orderId=order-901, customerId=customer-42, amountCents=125000, riskLabel=LOW, region=APAC]
RESULT Output[orderId=order-901, customerId=customer-42, amountCents=125000, riskLabel=LOW, region=APAC]
```

### Analyzing the Example

- `OrderRepository`, `RiskService`, and `AuditFile` are ports/interfaces used by the pipeline.
- Demo implementations simulate DB, API, and file; production swaps in real adapters.
- Each I/O type has its own executor so concurrency is configured independently.
- `thenCompose` chains an async task depending on the database read result.
- `thenApplyAsync` shifts the output to the dedicated file executor.
- Adapter exceptions are wrapped in `CompletionException` to propagate through `CompletableFuture`.

This example only shows how adapters and stages compose. It does not implement cross-system transactions across DB, file, and API; nor does it include timeouts, retries, idempotency, bounded queues, or durable checkpoints. In production, add those semantics according to business needs. Notably, if a file append succeeds while the caller times out before seeing the result, a retry could write duplicate lines; the audit sink needs event IDs or deduplication.

## 15. Error-Handling Patterns by Connector

Do not use the same retry policy across every connector:

| Connector | Common Errors | Behavior |
| --- | --- | --- |
| Database source | Connection reset, deadlock, snapshot expired | Retry transaction/chunk read appropriately; verify snapshot and cursor |
| Database sink | Unique violation, serialization failure, timeout | Classify constraints vs. transient; upsert/idempotency |
| File source | Missing file, file mid-write, parse error | Wait for manifest/ready marker; quarantine invalid records |
| File sink | Disk full, permissions, partial write | Never publish temp files; cleanup/retry by file identity |
| External API | 429, timeout, 5xx, 4xx | Backoff/jitter; honor `Retry-After`; never retry validation errors |
| Message broker | Rebalance, redelivery, commit failure | Recover offsets; handle duplicates; commit after outputs |

### 15.1. Error Classification

Standardize categories:

- **Transient:** likely self-healing, e.g. network reset or HTTP 503.
- **Permanent:** invalid request/schema/permission; retrying will not help.
- **Conflict:** conflicting version or business state; reload and decide.
- **Resource exhaustion:** exhausted pool, full disk, rate limit; apply backpressure or reduce load.
- **Data quality:** malformed record; quarantine for separate handling.

Permanent errors should not be retried infinitely. Transient errors also need retry budgets to avoid increasing load when a dependency is degraded.

## 16. Testing Adapters and Pipelines

Testing should be layered:

### Operator Unit Tests

- Use canonical contract inputs.
- Verify transforms, filters, joins, and aggregates.
- No real database/API connections needed.

### Adapter Contract Tests

- Verify schema and data type mappings.
- Verify null/missing fields.
- Verify status/error mappings.
- Verify pagination, cursors, versions, and idempotency headers.

### Integration Tests

- Database transaction rollbacks/commits.
- Partial file writes and atomic publishing.
- API timeouts, 429s, 5xxs, and duplicate requests.
- Broker redelivery, checkpoints, and consumer restarts.

### Failure/Recovery Tests

- Process crashes between source read and sink commit.
- Process crashes after output commit but before offset commit.
- File replaced while job is reading it.
- API executes side effect while response is lost.
- Credentials expire or rotate.
- Queues fill and downstream slows down.

Tests should verify output data, side-effect counts, offsets/checkpoints, and retry/dead-letter states.

## 17. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Letting operators open connections per event | Resource waste and poor control | Adapters manage pools/clients by lifecycle |
| Lacking a canonical contract | Business logic depends on each source's format | Normalize schemas and versions |
| Loading entire files/tables into memory | Heap spikes and easy OOMs | Streaming/chunking/keyset pagination |
| Using offset pagination on mutating tables | Missed or duplicated rows | Stable cursors, keysets, or snapshots |
| Committing offsets before outputs | Crashes can lose data | Coordinate output commits and checkpoints |
| Retrying non-idempotent API side effects | Duplicate orders/payments/jobs | Idempotency keys and server-side deduplication |
| Writing final files directly | Consumers read half-written files | Temp files, publish markers/manifests |
| Assuming object storage renames are atomic | Consumers observe inconsistent states | Versioned objects and manifests/pointers |
| Retrying all HTTP 4xx/5xx | Amplifies load and loops permanent errors | Classify statuses and enforce retry budgets |
| Unbounded concurrency | Exhausts connection pools or API quotas | Bulkheads, rate/concurrency limits |
| Logging credentials/payloads | Leaks secrets and sensitive data | Secret management and redaction |
| Calling multiple systems in an assumed single transaction | Cannot roll back synchronously | Outboxes, sagas, and compensation |

## 18. Practice Exercises

### Exercise 1 — Choosing a Source Strategy

A table of 500 million orders needs an initial bootstrap followed by continuous change sync. What reading approaches should be combined?

**Hint:** Consistent snapshot for bootstrap combined with CDC starting from the matching log position so no changes during the snapshot are missed.

### Exercise 2 — API Retries

A client sends a payment creation request; the server creates the payment, but the response times out. Should the request be resent with a new idempotency key?

**Hint:** No. Reuse the logical operation's idempotency key and look up/retrieve the previous outcome per the server's contract.

### Exercise 3 — Incomplete Files

A producer is writing CSV files into an ingest directory; a consumer sees a file appear before writing finishes. What design is needed?

**Hint:** Write to a temporary file and publish via atomic rename/ready marker/manifest only after closing and verifying the file.

### Exercise 4 — Checkpoints

A pipeline commits output to a database but crashes before committing the source offset. On restart, the event is read again. What is needed to avoid duplicates?

**Hint:** An idempotent sink by event ID/version or a transaction coordinating output and offset; relying on offsets alone is not enough.

### Exercise 5 — Combining DB and API

A database query succeeds, but API enrichment times out. Should the database read be rolled back?

**Hint:** A read does not necessarily need rollback; define retry/fallback/partial-result policies and an overall timeout. If the database already wrote a side effect, explicit transactions/compensation are needed.

### Exercise 6 — Protecting Downstream

An API allows 50 concurrent requests and 200 requests per second. A pipeline runs 20 processes. What limits are needed?

**Hint:** A global concurrency budget of at most 50 and a global rate limit within the 200/s quota, potentially backed by per-process local limits.

## 19. External Connection Design Checklist

Before implementation, determine:

1. Are sources and sinks databases, files, APIs, or brokers?
2. What are the canonical data contract and schema versions?
3. How are snapshots, cursors, offsets, or changelogs managed?
4. Do connectors support pagination/streaming and bounded buffering?
5. Which database transaction boundaries and isolation levels fit?
6. How are files published atomically or via manifests?
7. Do APIs have timeouts, retry budgets, rate limits, and idempotency keys?
8. Are output commits and source checkpoints coordinated?
9. How are duplicates, out-of-order arrivals, and partial failures handled?
10. Are outboxes, inboxes, CDC, or sagas needed?
11. How are credentials, TLS, least privilege, and redaction configured?
12. Who owns connection pools, executors, and client lifecycles?
13. What is the backpressure/overflow policy?
14. Which metrics monitor lag, errors, retries, and data reconciliation?
15. Are there integration tests for crashes across commit boundaries?

## 20. Summary

Designing connections to databases, files, and external services begins by defining **data contracts**, responsibility boundaries for sources/operators/sinks, and commit semantics for each system. Databases require snapshots, cursors, transactions, and CDC; files require schemas, encodings, atomic publishing, and format-aware checkpoints; APIs require timeouts, classified retries, rate limits, and idempotency.

When multiple systems participate in one workflow, never assume a single shared transaction covers them all. Coordinate commits/checkpoints, use outbox/inbox or sagas where appropriate, bound buffering and concurrency, and protect credentials and data. Well-designed adapters hide protocol details while preserving the critical semantics pipelines need to recover and reconcile.

A reliable dataflow program does more than move data between systems; it explicitly defines which data has been read, which data has committed, which operations may be retried, and how to prove no results were lost or duplicated after failures.
