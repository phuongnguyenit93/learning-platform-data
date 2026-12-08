# Synchronizing PostgreSQL Data to Elasticsearch Using Outbox or CDC

In this lab, you build a synchronization pipeline from PostgreSQL to Elasticsearch. PostgreSQL is the source of truth; Elasticsearch holds a document projection for search and analytics. Every business change is recorded via a transactional outbox or captured via Change Data Capture (CDC), then translated into index/update/delete operations in Elasticsearch.

The lab focuses on the requirements that make a synchronization pipeline reliable: writing data and events in the same transaction, stable document IDs, source versions to prevent stale writes from overwriting newer data, duplicate handling, per-item retries, durable checkpoints, tombstones for deletes, and data reconciliation. You will implement the outbox polling flow first; the final section describes replacing the polling relay with Debezium CDC.

## 1. Lab Objectives and Architecture

After completing this lab, you can:

- Design the `outbox_events` table and write events atomically within the business transaction.
- Create an Elasticsearch index with appropriate mapping and read/write aliases.
- Claim events in batches using leases so multiple workers do not process the same event concurrently.
- Write bulk documents with external versioning so older events do not overwrite newer state.
- Retry transient errors, route data errors to a dead-letter queue (DLQ), and track checkpoints.
- Handle deletes with tombstones to prevent deleted documents from reappearing.
- Verify completeness and synchronization lag.
- Compare polling outbox against Debezium CDC.

```mermaid
flowchart TD
    APP[Spring Boot / business service] --> TX[PostgreSQL transaction]
    TX --> P[(products table)]
    TX --> O[(outbox_events table)]
    O --> R[Outbox relay]
    R --> B[Bulk request + source version]
    B --> ES[(Elasticsearch index)]
    ES --> Q[Search API / read alias]
    R --> CP[Checkpoint, retry, DLQ]
    O -. Alternative .-> CDC[Debezium CDC]
    CDC --> K[Kafka / durable event stream]
    K --> C[Elasticsearch consumer]
    C --> B
```

There are two implementation options:

| Approach | Mechanism | When Appropriate |
|---|---|---|
| Transactional outbox + polling relay | Application writes events to PostgreSQL; worker claims events and sends them to Elasticsearch | Small labs, minimal infrastructure, direct control over retries/checkpoints |
| Transactional outbox + Debezium CDC | Debezium reads PostgreSQL WAL and emits outbox events to Kafka | High throughput, durable streaming, decoupled producer/consumer |
| Direct CDC on business tables | Debezium captures source table inserts/updates/deletes | Can accept row-change event structures and handle transformations |

Do not run both a polling relay and Debezium publishing from the same outbox table unless two independent consumers are explicitly intended. If both write to the same index, events will be duplicated; idempotency reduces harm but does not replace clear ownership.

## 2. Preparing the Local Environment

The example uses PostgreSQL 16 and Elasticsearch 8.17.4. You may substitute compatible versions used by your project. The configuration below is strictly for an isolated local machine; Elasticsearch disables security to minimize setup steps. Do not use this configuration for staging or production.

Create `compose.yaml`:

```yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: catalog_app
      POSTGRES_PASSWORD: local_catalog_password
    ports:
      - "5432:5432"
    volumes:
      - pg-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U catalog_app -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 20

  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.17.4
    environment:
      discovery.type: single-node
      xpack.security.enabled: "false"
      ES_JAVA_OPTS: "-Xms1g -Xmx1g"
    ports:
      - "9200:9200"
    volumes:
      - es-data:/var/share/elasticsearch/data

volumes:
  pg-data:
  es-data:
```

Start the services:

```bash
docker compose up -d
docker compose ps
```

Check PostgreSQL and Elasticsearch:

```bash
docker compose exec postgres pg_isready -U catalog_app -d catalog
curl http://localhost:9200
```

If Docker runs on Linux and Elasticsearch reports a low memory map limit, set `vm.max_map_count` as required by your Elasticsearch version on the host. Inspect logs if a container is not healthy:

```bash
docker compose logs postgres
docker compose logs elasticsearch
```

## 3. Creating the PostgreSQL Schema

The `products` table stores current business state. The `outbox_events` table stores immutable events created in the same transaction as product changes. Each event has a monotonically increasing `aggregate_version` per product.

```sql
CREATE TABLE products (
    product_id       text PRIMARY KEY,
    name             text NOT NULL,
    price            numeric(12, 2) NOT NULL CHECK (price >= 0),
    status           text NOT NULL,
    deleted          boolean NOT NULL DEFAULT false,
    version          bigint NOT NULL DEFAULT 1 CHECK (version > 0),
    updated_at       timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE outbox_events (
    event_id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    aggregate_type    text NOT NULL,
    aggregate_id      text NOT NULL,
    aggregate_version bigint NOT NULL CHECK (aggregate_version > 0),
    event_type        text NOT NULL CHECK (event_type IN ('UPSERT', 'DELETE')),
    payload           jsonb NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT clock_timestamp(),
    published_at      timestamptz,
    attempts          integer NOT NULL DEFAULT 0,
    next_attempt_at   timestamptz NOT NULL DEFAULT clock_timestamp(),
    locked_until      timestamptz,
    lock_owner        text,
    lease_token       uuid,
    last_error        text,
    dead_letter_at    timestamptz,
    UNIQUE (aggregate_type, aggregate_id, aggregate_version)
);

CREATE INDEX outbox_pending_idx
    ON outbox_events (next_attempt_at, created_at)
    WHERE published_at IS NULL AND dead_letter_at IS NULL;

CREATE INDEX outbox_aggregate_order_idx
    ON outbox_events (aggregate_type, aggregate_id, aggregate_version)
    WHERE published_at IS NULL;
```

PostgreSQL 13 and above include `gen_random_uuid()` built-in. On older versions, verify and install the extension providing this function. `event_id` identifies a single event; `aggregate_id` is the product ID; `aggregate_version` defines change ordering for that product.

The `published_at`, lease, attempts, and retry schedule columns support the polling relay. If choosing the Debezium Outbox Event Router, use a separate append-only outbox table rather than updating lease/ack columns on a table captured by the connector; the CDC section in Section 12 explains this difference.

## 4. Writing Data and Outbox Events in the Same Transaction

The core principle of transactional outbox is that business changes and events commit or roll back together. Do not write to PostgreSQL and then call Elasticsearch directly inside the same HTTP request as an ad-hoc dual-write: two systems do not share an ACID transaction, so one side can succeed while the other fails.

### Upserting a Product

The CTE below both inserts/updates `products` and creates an event containing the full document state:

```sql
WITH changed AS (
    INSERT INTO products (
        product_id, name, price, status, deleted, version, updated_at
    )
    VALUES (
        'p-100', 'Mechanical Keyboard', 129.90,
        'ACTIVE', false, 1, clock_timestamp()
    )
    ON CONFLICT (product_id) DO UPDATE
    SET name       = EXCLUDED.name,
        price      = EXCLUDED.price,
        status     = EXCLUDED.status,
        deleted    = false,
        version    = products.version + 1,
        updated_at = clock_timestamp()
    RETURNING product_id, name, price, status, deleted, version, updated_at
)
INSERT INTO outbox_events (
    aggregate_type, aggregate_id, aggregate_version, event_type, payload
)
SELECT
    'product',
    product_id,
    version,
    'UPSERT',
    jsonb_build_object(
        'product_id', product_id,
        'name', name,
        'price', price,
        'status', status,
        'deleted', deleted,
        'source_version', version,
        'updated_at', updated_at
    )
FROM changed;
```

Run the statement multiple times with the same `product_id`: `version` increments on every update. The unique constraint on `(aggregate_type, aggregate_id, aggregate_version)` prevents creating two distinct events for the same version. In a real application, pass parameters via prepared statements or repositories; never concatenate SQL strings from user input.

### Soft Delete

In this lab, deletion is represented as a tombstone document. PostgreSQL marks `deleted=true`, increments the version, and writes a `DELETE` event:

```sql
WITH changed AS (
    UPDATE products
    SET deleted = true,
        version = version + 1,
        updated_at = clock_timestamp()
    WHERE product_id = 'p-100'
      AND deleted = false
    RETURNING product_id, version, updated_at
)
INSERT INTO outbox_events (
    aggregate_type, aggregate_id, aggregate_version, event_type, payload
)
SELECT
    'product',
    product_id,
    version,
    'DELETE',
    jsonb_build_object(
        'product_id', product_id,
        'source_version', version,
        'deleted', true,
        'updated_at', updated_at
    )
FROM changed;
```

If the product is already deleted, the statement emits no new event. The tombstone is kept in Elasticsearch so an older delayed update event cannot recreate the product. When the application requires physical deletion, clean up only after the replay horizon and retention period of older events have elapsed.

### Why Do Events Contain Full State?

Full-state events let the consumer overwrite the document with a complete state, simplifying retries and replays. Delta events containing only changed fields save space, but require strict ordering, gap handling, and patching against exact prior state. For this lab, full state is used to simplify idempotency.

## 5. Creating the Index and Aliases in Elasticsearch

Create an index with an explicit mapping. `source_version` stores the business version; `deleted` supports tombstones; `price` uses `scaled_float` with two decimal places.

```http
PUT products-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "1s"
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "status": { "type": "keyword" },
      "deleted": { "type": "boolean" },
      "source_version": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  }
}
```

The shard/replica count above is suitable only for a single-node lab. Production requires replicas, shard counts, refresh intervals, lifecycle policies, and analyzers sized to actual workload.

Create read and write aliases:

```http
POST _aliases
{
  "actions": [
    {
      "add": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v1",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

The application searches via `products-read`; the relay writes via `products-write`. In Elasticsearch, an alias only routes requests. It does not filter tombstones automatically, so application queries must add `deleted=false`.

Verify:

```http
GET _alias/products-read
GET _alias/products-write
GET products-v1/_mapping
GET _cluster/health
```

## 6. Claiming Events by Lease and Preserving Per-Product Ordering

The polling relay needs to claim events so multiple workers can run concurrently without processing the same event twice. A timed lease lets another worker take over if the current worker stops unexpectedly.

Before publishing, the relay claims a batch in a short transaction:

```sql
WITH candidates AS (
    SELECT e.event_id
    FROM outbox_events e
    WHERE e.published_at IS NULL
      AND e.dead_letter_at IS NULL
      AND e.next_attempt_at <= clock_timestamp()
      AND (e.locked_until IS NULL OR e.locked_until < clock_timestamp())
      AND NOT EXISTS (
          SELECT 1
          FROM outbox_events older
          WHERE older.aggregate_type = e.aggregate_type
            AND older.aggregate_id = e.aggregate_id
            AND older.aggregate_version < e.aggregate_version
            AND older.published_at IS NULL
      )
    ORDER BY e.created_at, e.event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_events e
SET locked_until = clock_timestamp() + interval '2 minutes',
    lock_owner = :worker_id,
    lease_token = gen_random_uuid(),
    attempts = attempts + 1
FROM candidates c
WHERE e.event_id = c.event_id
RETURNING e.*;
```

`:worker_id` is a named parameter supplied by the application. Commit the claim transaction immediately after fetching the batch; do not hold a PostgreSQL row lock while calling Elasticsearch. `lease_token` identifies the specific claim instance, preventing a stale worker from mistakenly acknowledging an event after its lease expired and another worker reclaimed it.

The `NOT EXISTS` condition prevents claiming a newer version event while an older version event for the same aggregate remains unpublished. If an event is dead-lettered, subsequent events for that same product are blocked until an operator fixes/replays it or makes an audited decision to skip it. This is a deliberate trade-off to avoid corrupting state ordering.

A two-minute lease is only an example. Choose a lease duration longer than normal batch processing time; if requests may run longer, renew the lease before expiration. Do not claim batches so large that the lease expires before the worker finishes processing them.

## 7. Translating Events into Bulk API Requests

Each event is translated into a pair of NDJSON lines: action metadata and document source. Use `_id` equal to `aggregate_id` and `version` equal to `aggregate_version`.

Example upsert version 1:

```http
POST _bulk
{"index":{"_index":"products-write","_id":"p-100","version":1,"version_type":"external_gte"}}
{"product_id":"p-100","name":"Mechanical Keyboard","price":129.90,"status":"ACTIVE","deleted":false,"source_version":1,"updated_at":"2026-11-29T10:00:00Z"}
```

Example tombstone version 2:

```http
POST _bulk
{"index":{"_index":"products-write","_id":"p-100","version":2,"version_type":"external_gte"}}
{"product_id":"p-100","source_version":2,"deleted":true,"updated_at":"2026-11-29T10:10:00Z"}
```

`external_gte` accepts versions greater than or equal to the existing version. Thus, duplicate events with the same version can be reapplied; the payload of a given aggregate version must remain immutable and identical. Events with a lower version are rejected, preventing stale snapshots from overwriting newer state.

The Bulk request must end with a newline after the last line. When sending multiple events, preserve the positional mapping between each event and each response item so you acknowledge/retry the right items.

### Handling Per-Item Responses

The Bulk API can return HTTP 200 while individual items fail. The relay must inspect `errors` and each item:

| Item Result | Handling |
|---|---|
| 200/201 | Mark the event as published |
| 409 version conflict from an older event | Verify the current document has `source_version` >= event; if true, mark the older event as superseded |
| 429 or transient 5xx | Retry with backoff and jitter |
| Timeout/network error | Unknown whether server processed it; retry with the same ID and source version |
| 400 mapping/parse error | Route to DLQ; fix schema or payload before replaying |
| 401/403 | Stop worker and fix credentials/privileges; do not retry continuously |

Do not acknowledge an entire batch solely because the HTTP status is 200. If 99 items succeed and 1 item fails, acknowledge the 99 items and retry/DLQ the remaining item.

## 8. Acknowledgment, Retry, and Dead-Lettering

After an item is confirmed successful, update `published_at` matching both event ID and lease token:

```sql
UPDATE outbox_events
SET published_at = clock_timestamp(),
    locked_until = NULL,
    lock_owner = NULL,
    lease_token = NULL,
    last_error = NULL
WHERE event_id = :event_id
  AND lease_token = :lease_token
  AND published_at IS NULL;
```

If the update affects 0 rows, the lease may have expired or the worker no longer owns the event. Never force an acknowledgment by dropping the token condition.

For transient errors, compute a delay using exponential backoff with jitter. For example, `base=1s`, `max=5m`, up to 8 attempts; tune numbers based on SLOs and error types. Update the retry schedule:

```sql
UPDATE outbox_events
SET locked_until = NULL,
    lock_owner = NULL,
    lease_token = NULL,
    next_attempt_at = clock_timestamp() + (:delay_seconds * interval '1 second'),
    last_error = left(:error_message, 2000),
    dead_letter_at = CASE
        WHEN attempts >= 8 THEN clock_timestamp()
        ELSE NULL
    END
WHERE event_id = :event_id
  AND lease_token = :lease_token
  AND published_at IS NULL;
```

Upon reaching max attempts, the event is marked dead-lettered and requires manual intervention. Preserve the payload, event ID, aggregate ID/version, and redacted error cause. Do not delete failed events immediately because auditability and replay are needed.

If an older event is dead-lettered, newer events for the same aggregate remain blocked by the ordering query. Operators must fix the data/pipeline and replay the event, or record an audited skip decision and reconcile the final state from PostgreSQL.

## 9. Verifying Synchronized Data

After the relay runs, inspect documents via the read alias:

```http
GET products-read/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "deleted": false } },
        { "term": { "status": "ACTIVE" } }
      ]
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ]
}
```

Fetch a specific document:

```http
GET products-read/_doc/p-100
```

Tombstones still exist, so business queries must exclude `deleted=true`. You can place the filter in the repository/service or in a filtered read alias; do not assume a filtered alias provides access control or replaces authorization.

Reconcile against PostgreSQL:

```sql
SELECT product_id, name, price, status, deleted, version
FROM products
ORDER BY product_id;

SELECT count(*) AS pending_events
FROM outbox_events
WHERE published_at IS NULL AND dead_letter_at IS NULL;

SELECT count(*) AS dead_letter_events
FROM outbox_events
WHERE dead_letter_at IS NOT NULL;
```

Counts in PostgreSQL and Elasticsearch are directly comparable only when using the same filters, the same tombstone rules, and the same point-in-time observation. An event might already be indexed but not yet acknowledged if a worker crashed; in that case the event remains pending while the document exists. Replaying with the same ID/version completes the acknowledgment safely.

## 10. End-to-End Practice Scenarios

Execute the following scenarios sequentially. For each scenario, record the event ID, aggregate version, Bulk API outcome, and outbox state.

### Scenario A: Creating a Product

1. Run the upsert statement from Section 4 for `p-100`.
2. Verify PostgreSQL has the product at version 1 and one `UPSERT` outbox event at version 1.
3. Run the relay to claim and bulk-send the event.
4. Verify the outbox has `published_at` set and Elasticsearch has `_id=p-100`, `source_version=1`.
5. Searching via `products-read` with `deleted=false` must return the product.

### Scenario B: Updating a Product

1. Re-run the upsert for `p-100` with a different name or price.
2. Confirm `products.version` increments to 2.
3. Have the relay send version 2.
4. Elasticsearch must show `source_version=2` and the updated values.

### Scenario C: Duplicate Replay

1. Resend the same version 2 event.
2. With `external_gte`, Elasticsearch accepts the identical version and document state stays unchanged.
3. The relay can safely acknowledge the duplicate event after confirming the response.
4. Verify no second document is created thanks to the stable `_id`.

### Scenario D: Out-of-Order Event

1. Attempt sending a version 1 event after the document already has version 2.
2. Elasticsearch returns a version conflict.
3. Read the current `source_version`; if it is greater than the stale event, mark the stale event as superseded per policy.
4. Confirm the document did not regress to version 1.

### Scenario E: Delete and Tombstone

1. Run the soft delete statement for `p-100`; version increments to 3.
2. Have the relay index tombstone version 3.
3. Business searches with `deleted=false` no longer return the product.
4. Resend a version 2 upsert; the external version guard must reject the stale event.
5. Verify the tombstone retains `source_version=3`.

### Scenario F: Temporary Elasticsearch Unavailability

1. Stop the Elasticsearch container while pending events exist in the outbox.
2. Run the relay; requests fail and events are scheduled for retry.
3. Confirm `published_at` remains null, `attempts` increments, and `next_attempt_at` is in the future.
4. Restart Elasticsearch.
5. Wait for retry and confirm events are published without creating duplicate documents.

### Scenario G: Mapping Error

1. Create an event containing a field absent from the strict mapping or with a wrong data type.
2. Elasticsearch returns `mapper_parsing_exception` for that item.
3. The relay does not retry infinitely; the event moves to the DLQ after the retry policy or is immediately classified as non-retryable.
4. Fix the mapping/payload per migration procedures and replay the event.

## 11. Initial Backfill for Existing Tables

The lab above creates products via the outbox from scratch. For systems with millions of existing rows, an initial snapshot must be loaded before streaming ongoing changes.

Two common approaches:

**Maintenance window:** pause writes, read the full table or keyset batches, bulk index into Elasticsearch, then enable outbox/CDC and resume writes. This is easy to verify but requires write downtime.

**Online snapshot + CDC:** start change capture from a watermark T0 supported by the database/connector, take a matching consistent snapshot, load the snapshot into Elasticsearch, and replay events after T0. Each document carries `source_version`; use external versioning so older snapshot data does not overwrite newer events if both streams run concurrently.

Do not use application wall-clock time as a watermark instead of a log position. Snapshot and CDC must be aligned using a consistent database/connector protocol. When using Debezium, prefer the connector-managed initial snapshot and replication slot.

For keyset backfill, read in primary key order:

```sql
SELECT product_id, name, price, status, deleted, version, updated_at
FROM products
WHERE product_id > :last_seen_id
ORDER BY product_id
LIMIT :batch_size;
```

Update the `last_seen_id` checkpoint only after the batch is successfully written or every error is durably saved to the DLQ. If the source snapshot is unstable while reading, rows can be missed or read twice; use a properly designed consistent snapshot or CDC catch-up.

## 12. Replacing the Polling Relay with Debezium CDC

Debezium can read the PostgreSQL Write-Ahead Log (WAL) via logical replication and emit change events to Kafka. Two common patterns exist:

1. **Capturing business tables:** the connector watches `products`; the consumer transforms row changes into Elasticsearch documents. Delete events, schema evolution, and source versions must be handled explicitly.
2. **Outbox Event Router:** the application writes `outbox_events` inside its transaction; Debezium reads inserts from the WAL and transforms events into aggregate-keyed messages. Consumers read messages and write to Elasticsearch.

With Outbox Event Router, use an append-only table: events are inserted once and polling-worker columns like `published_at`, lease, or attempts are never updated. Kafka Connect offsets and the replication slot track capture progress. Cleaning up old events must account for retention and offset/consumer lag.

### Preparing PostgreSQL Logical Replication

PostgreSQL requires `wal_level=logical` and an appropriate replication slot/publication configuration. Changing `wal_level` typically requires restarting PostgreSQL. Create a least-privilege replication user granted only read access to captured tables and required replication privileges. Never use a superuser for the connector.

Example publication for the outbox:

```sql
CREATE PUBLICATION catalog_outbox_publication
FOR TABLE outbox_events;
```

The connector can auto-create publications if configured and permitted; if publications are managed manually, connector settings must match the publication name and table list. Replication slots retain WAL unacknowledged by the connector; if the connector stops for too long, WAL can grow and fill disk. Monitor slot lag and set alert/retention policies.

### Conceptual Debezium Configuration

The fields below illustrate a PostgreSQL connector and Outbox Event Router configuration. Property names and behavior depend on the Debezium version; consult the documentation for your exact version before deploying:

```json
{
  "name": "catalog-outbox-connector",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "database.hostname": "postgres",
    "database.port": "5432",
    "database.user": "debezium",
    "database.password": "${file:/secrets/db.properties:password}",
    "database.dbname": "catalog",
    "topic.prefix": "catalog",
    "plugin.name": "pgoutput",
    "slot.name": "catalog_outbox_slot",
    "publication.name": "catalog_outbox_publication",
    "publication.autocreate.mode": "disabled",
    "table.include.list": "public.outbox_events",
    "transforms": "outbox",
    "transforms.outbox.type": "io.debezium.transforms.outbox.EventRouter",
    "transforms.outbox.table.field.event.id": "event_id",
    "transforms.outbox.table.field.event.key": "aggregate_id",
    "transforms.outbox.table.field.event.type": "event_type",
    "transforms.outbox.table.field.event.payload": "payload",
    "transforms.outbox.table.field.event.timestamp": "created_at",
    "transforms.outbox.route.by.field": "aggregate_type"
  }
}
```

Secrets in the example are sourced from an external config provider; never store real passwords in connector JSON or Git. If using a polling schema with lease/ack columns, do not configure Debezium to route every `UPDATE` on that table as a business event. Create a separate append-only table or configure capture/transforms to emit insert-only events per connector documentation.

### Kafka-to-Elasticsearch Consumer

The consumer reads messages per partition, parses `aggregate_id`, `aggregate_version`, `event_type`, and payload, then builds bulk actions with stable `_id` and external version. Commit the Kafka offset only after the Elasticsearch item succeeds or the event is durably routed to a DLQ according to policy.

To preserve ordering, use `aggregate_id` as the partition key so all events for the same product land in the same partition. A source version guard is still necessary because consumers can retry, rebalance, or reprocess messages. Kafka offsets only guarantee order within a partition; never compare offsets across partitions to order versions of the same aggregate if key partitioning is not guaranteed.

## 13. Observability and Operations

Minimum metrics:

| Metric | Meaning | Alert When |
|---|---|---|
| `outbox_pending_count` | Unpublished events | Continuously rising or exceeding threshold |
| `outbox_oldest_pending_age_seconds` | Age of oldest pending event | Exceeds freshness SLO |
| `outbox_claimed_count` | Events currently leased | Leases climb without publishing progress |
| `outbox_retry_total` | Retry count | Sudden spike |
| `outbox_dead_letter_count` | Events in DLQ | Any new increase requiring triage |
| `elasticsearch_bulk_item_failure_total` | Failed bulk items | Rising on mapping/429/5xx errors |
| `cdc_lag_seconds` | CDC lag if using Debezium | Exceeds SLO or climbs steadily |
| `postgres_replication_slot_lag_bytes` | WAL retained by slot | Approaching disk limits |
| `sync_end_to_end_lag_seconds` | Time from source commit to searchable | Exceeds business requirement |

Do not use `event_id`, `aggregate_id`, or document ID as metric labels due to high cardinality. Put them into structured logs/traces to investigate individual events. You may log fields such as `event_id`, `aggregate_id`, `aggregate_version`, `event_type`, attempt, worker ID, truncated lease token, and outcome; avoid logging full payloads if they contain sensitive data.

### Measuring End-to-End Lag

`created_at` is when the event was created in PostgreSQL. When the consumer indexes successfully, you can record a metric from `created_at` to completion time. Do not use the Elasticsearch document's `updated_at` as a CDC checkpoint; checkpoints must rely on event IDs/offsets or durable relay state.

For the polling relay, monitor the oldest pending event and expired-lease events. For Debezium, monitor connector status, replication slot lag, Kafka consumer lag, and DLQ. If WAL retention is exceeded, the connector may no longer resume from the old slot; have a snapshot/recovery runbook ready.

## 14. Security and Access Control

In production:

- The PostgreSQL app user has only required permissions on business and outbox tables.
- The Debezium user has replication privileges and read access to captured tables, never superuser.
- The Elasticsearch relay/consumer uses a dedicated API key with write privileges limited to target aliases/indices and needed metadata.
- The search application uses read-only credentials.
- Enable HTTPS, verify CA/hostname, and store secrets in a secret manager.
- Never log passwords, API keys, sensitive payloads, or Authorization headers.
- Restrict Kafka topic access and protect connector configs/secrets.
- Use network policies/firewalls to restrict connections between services, databases, brokers, and Elasticsearch.

Never disable Elasticsearch security in production. The local Compose configuration in Section 2 is strictly for running the lab on a personal machine.

## 15. Lab Acceptance Criteria

The lab is complete when all of the following checks have been executed and verified:

- [ ] A transaction creating/updating a product atomically creates exactly one outbox event.
- [ ] Rolling back a transaction leaves no orphan events in the outbox.
- [ ] The relay claims events via leases and does not hold DB transactions open while calling Elasticsearch.
- [ ] Events are indexed with stable `_id` and source versions.
- [ ] Duplicate events neither create duplicate documents nor corrupt state.
- [ ] Older version events do not overwrite newer document versions.
- [ ] Deletes produce tombstones and business queries exclude deleted products.
- [ ] Bulk responses are inspected per item; transient errors are retried.
- [ ] Mapping errors are routed to the DLQ with a replay procedure.
- [ ] A worker restarting after Elasticsearch write success but before ack still recovers safely.
- [ ] Outbox pending/oldest age/retry/DLQ metrics are observable.
- [ ] If using CDC, the connector starts from a valid watermark, consumers commit offsets after durable processing, and replication slot lag is monitored.
- [ ] Counts, IDs, source versions, and sample records are reconciled between PostgreSQL and Elasticsearch.

## 16. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| PostgreSQL commits without an event | App writes business table and outbox in two separate transactions | Put both writes into the same transaction |
| Event published twice | Worker crashed after ES success before ack | Stable ID, external version, and lease-token ack |
| Document reverts to older data | Events processed out of order or missing source version | Use external version guard and per-aggregate ordering |
| Deleted product reappears | Stale backfill/update arrived after delete | Retain versioned tombstones and clean up after replay horizon |
| Pending events do not decrease | Worker errors, expiring leases, ES overload, or items DLQ'd | Check worker logs, leases, bulk responses, and queues |
| A product receives no new updates | Older event for same aggregate is dead-lettered and blocking order | Fix/replay event or perform audited skip |
| Bulk returns 200 but documents missing | Some items failed | Inspect `errors` and per-item response entries |
| PostgreSQL disk grows rapidly with CDC | Replication slot retaining WAL while connector is stopped | Monitor slot lag, restore connector, or manage slot per runbook |
| Consumer commits offset before indexing | Crash drops event even though Kafka marked it processed | Commit only after ES success or durable DLQ write |
| Elasticsearch search misses newly written doc | Refresh has not occurred yet | Wait for refresh or use an appropriate refresh policy in tests |

## 17. Post-Lab Extensions

Once the basic flow works, you can extend it along these directions:

1. Switch from the polling relay to Debezium Outbox Event Router to decouple publisher and consumer.
2. Partition Kafka by aggregate ID and use consumer groups to scale horizontally.
3. Add a schema version to event payloads and test backward/forward compatibility.
4. Create a dedicated DLQ topic/table, error inspection tooling, and audited replay operations.
5. Separate versioned indices and aliases to reindex when mappings change.
6. Execute an initial snapshot alongside CDC using a consistent watermark.
7. Add a periodic reconciliation job comparing counts/hashes per partition.
8. Measure end-to-end freshness SLOs and automatically throttle batch/concurrency when Elasticsearch returns 429.

A reliable PostgreSQL-to-Elasticsearch pipeline rests on a transactional outbox or durable CDC, stable document IDs, source versions, controlled retries, and checkpoints that advance only after safe processing. Polling outbox is great for starting with fewer components; Debezium fits WAL capture and large-scale streaming. Whichever approach you choose, inspect individual bulk items, preserve tombstones for deletes, monitor lag, and reconcile data before relying on Elasticsearch as an up-to-date projection for search applications.
