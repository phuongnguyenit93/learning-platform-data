# Inbox Table and Database Unique Constraints

> **Chapter:** Business Consistency  
> **Lesson:** Inbox Table and Database Unique Constraints  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` — build asynchronous messaging systems with RabbitMQ, understand exchanges, queues, bindings, and routing; send and receive via Java or Spring AMQP; practice publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

## 1. Learning Objectives and the Problem

Suppose a RabbitMQ consumer receives a `points.awarded` event: add 100 reward points to a member's account. The PostgreSQL transaction has **COMMITTED**, but the application crashes before sending `basicAck`, or the ACK is sent but never reaches the broker. RabbitMQ can **redeliver the same message**. If the handler blindly adds 100 points on every delivery, the account receives **200 points** even though there was only one business event.

This is a classic case of **at-least-once delivery**: messages may be delivered repeatedly to avoid loss, so the application must protect business state from duplicate effects. A common approach is the **transactional inbox** — recording a marker for processed events in a database table with a **unique constraint**, writing that marker **in the same transaction** as the business update.

After this lesson, you will be able to:

1. Distinguish **message delivery**, **consumer ACK**, **database COMMIT**, and **business effect**; understand why there is no native atomic transaction spanning RabbitMQ and a database.
2. Design an inbox table with a **unique key `(handler_name, event_id)`** so an event is processed only once per handler scope.
3. Distinguish **producer message ID**, **business event ID**, **delivery tag**, **redelivered flag**, and **idempotency key**.
4. Use PostgreSQL `INSERT ... ON CONFLICT DO NOTHING RETURNING` to detect new vs. already-processed events under concurrent contention.
5. Place **inserting the inbox marker** and **updating business state** inside the **same DB transaction**; if an error occurs, roll back both.
6. Verify the **payload hash / contract fingerprint** when the same event ID appears with different content, rather than mistaking it for a valid duplicate.
7. Send consumer ACK **after COMMIT** and handle crash/lost-ACK windows using inbox deduplication.
8. Practice **Java 17 + RabbitMQ Java Client + PostgreSQL JDBC**: publish, receive, duplicate, rollback, crash before ACK, duplicate collision, and quarantine.
9. Integrate with **Spring AMQP** and `@Transactional` with proper proxy boundaries, transaction manager, exception policy, and listener ACK mode.
10. Analyze retention, partitioning, multi-consumer concurrency, event ordering, monitoring, security, and limitations when external HTTP APIs are involved.

**Acceptance criteria:** Publish the same `eventId` twice and receive both deliveries: the `loyalty_points` table **increases only once**; the `consumer_inbox` table has only **one row** for the `(handler,eventId)` pair. If the process is killed after COMMIT and before ACK, the message is redelivered, and the handler recognizes the duplicate and ACKs it **without adding points a second time**. If the event ID is the same but the payload differs, the consumer does **not** treat it as a valid duplicate and moves it to quarantine for investigation.

> **Principle:** RabbitMQ can guarantee delivery transfer according to ACK/requeue mechanics and conditional publisher confirms, but it **does not natively know whether PostgreSQL has COMMITTED the handler's side effects**. A unique constraint in the database is the enforcement point against duplicate effects right where the data is written.

## 2. Three Confirmation Boundaries Are Not One Transaction

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant C as Consumer
    participant DB as PostgreSQL
    P->>R: basic.publish(eventId = E1)
    R-->>P: publisher confirm ACK
    R->>C: basic.deliver(E1, deliveryTag = 7)
    C->>DB: BEGIN, INSERT inbox E1
    C->>DB: UPDATE business state
    DB-->>C: COMMIT succeeded
    Note over C,R: Crash before consumer basicAck
    R->>C: Redelivery E1 (new tag)
    C->>DB: INSERT inbox E1 ON CONFLICT DO NOTHING
    DB-->>C: Already exists, matching payload
    C-->>R: basicAck(new tag)
```

**Different events:**

| Event | What does it prove? | What does it NOT prove? |
|---|---|---|
| Publisher confirm ACK | The broker confirmed the publish according to queue/route semantics. | That the consumer ran; that the database wrote; that the event completed business processing. |
| Broker delivery | The consumer received the message for processing. | That the handler committed or that the message was never delivered before. |
| DB COMMIT | That the changes **within that transaction** have been committed to the DB. | That RabbitMQ received the consumer ACK. |
| Consumer `basicAck(tag,false)` | The consumer tells the broker that the delivery can be settled. | That the DB record is always right if the handler ACKed before commit. |
| `redelivered=true` | The broker marks that the delivery has a redelivery history. | That all duplicate publishes carry this flag; it is not a business ID. |

### 2.1 "Exactly once" must be scoped accurately

**Correct:** with a stable `eventId`, a unique constraint `(handler,eventId)`, and **all protected business writes placed inside the same DB transaction**, a handler can achieve **effectively-once** execution for side effects in that specific database even if the broker delivers multiple times.

**Incorrect:** "Having an inbox table means RabbitMQ only delivers once" or "one PostgreSQL transaction spans both RabbitMQ ACK and HTTP APIs."

- RabbitMQ can still deliver multiple times.
- The consumer still needs to ACK on the right channel after COMMIT.
- An API outside the DB (email/payment) **does not automatically become atomic** with the inbox; it requires an outbox, idempotency key, reconciliation, or saga.
- If business state is updated across **two different databases**, one local transaction only covers its own DB.

### 2.2 Why not ACK immediately upon reading?

```text
Risk of losing business work:
  receive E1 → ACK → process crash → DB not yet COMMITTED

Risk of duplication without an inbox:
  receive E1 → DB COMMIT → crash before ACK
  → broker redelivers E1 → DB UPDATE runs again

Correct design:
  receive E1 → BEGIN
          → INSERT UNIQUE inbox marker
          → UPDATE business data
          → COMMIT
          → ACK
  redelivery E1 → marker exists → no further UPDATE → ACK
```

You cannot completely eliminate "COMMIT succeeded but ACK has not arrived." Instead of trying to force RabbitMQ ACK and PostgreSQL COMMIT into a fake single transaction, we **design so that redelivery causes no duplicate side effects**.

## 3. Choosing the Idempotency Key: `eventId` Must Be Stable per Logical Event

An example message:

```json
{
  "eventId": "evt-points-2026-0001",
  "eventType": "points.awarded",
  "schemaVersion": 1,
  "accountId": "acct-1001",
  "points": 100
}
```

| Identifier | Who assigns it? | What is it used for? |
|---|---|---|
| `eventId` in payload/metadata contract | Producer at the time the **logical event** is created. | Key to prevent duplicate side effects, stable across publish retries and consumer redeliveries. |
| AMQP `BasicProperties.messageId` | Publisher. | Correlation, logging; should carry the same `eventId` per contract, though the broker does not automatically enforce uniqueness. |
| `deliveryTag` | Broker, per **channel**. | Only for `basicAck`/`basicNack`/`basicReject` on the right channel. Do not use as an inbox key. |
| `redelivered` | Broker. | Diagnostic hint; unreliable for deciding whether to process for the first time. |
| `correlationId` | Producer/workflow. | Tracing a request or saga; may span multiple events, not necessarily unique per event. |
| External `operationId`/idempotency key | Application/provider. | Preventing duplicate HTTP side effects per provider contract; different scope from inbox. |

### 3.1 Why not make `eventId` globally unique across the entire system?

A `points.awarded` message may be consumed independently by **two valid handlers**:

- `loyalty-points-v1` adds points.
- `engagement-analytics-v1` aggregates point statistics.

Both **need to run once** for the same `eventId`. If they share a single inbox table unique only by `event_id` without handler scope, the second handler could be treated as a duplicate of the first and skip its business work. Therefore, the sample design uses a **composite primary key `(handler_name, event_id)`**.

**Scope is a business decision:** you can use `(consumer_group, eventId)`, `(subscriberId,eventId)`, or `(handlerId,eventId,projectionVersion)` when rebuilding projections. Changing the handler name just to re-run is **not** an arbitrary fix for duplicate bugs; it requires a replay/schema migration procedure and a clear rationale.

### 3.2 Stable ID across retries and redrives

When a publisher times out before confirm, **do not generate a new UUID** for the same logical event on each retry. Two messages with different event IDs will bypass the unique constraint and award points twice.

If there is a **genuinely new business event** (for instance, another point award), it must get a new `eventId`. Do not use `accountId` alone as the inbox key: one account can validly receive many point-award events.

## 4. PostgreSQL Schema: Where Do Primary Keys and Audits Live?

The lab designs three tables, all residing in **one PostgreSQL database**:

```mermaid
erDiagram
    CONSUMER_INBOX {
      varchar handler_name PK
      varchar event_id PK
      char payload_sha256
      timestamptz processed_at
    }
    LOYALTY_POINTS {
      varchar account_id PK
      bigint total_points
    }
    POINTS_LEDGER {
      varchar handler_name PK
      varchar event_id PK
      varchar account_id
      bigint points
      timestamptz applied_at
    }
    CONSUMER_INBOX ||--|| POINTS_LEDGER : "processed / audit"
    LOYALTY_POINTS ||--o{ POINTS_LEDGER : "credited from"
```

### 4.1 Full DDL

```sql
CREATE TABLE IF NOT EXISTS consumer_inbox (
    handler_name    varchar(100) NOT NULL,
    event_id        varchar(128) NOT NULL,
    payload_sha256  char(64) NOT NULL,
    processed_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (handler_name, event_id)
);

CREATE TABLE IF NOT EXISTS loyalty_points (
    account_id      varchar(100) PRIMARY KEY,
    total_points    bigint NOT NULL DEFAULT 0
                    CHECK (total_points >= 0)
);

CREATE TABLE IF NOT EXISTS points_ledger (
    handler_name    varchar(100) NOT NULL,
    event_id        varchar(128) NOT NULL,
    account_id      varchar(100) NOT NULL,
    points          bigint NOT NULL CHECK (points > 0),
    applied_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (handler_name, event_id)
);

CREATE INDEX IF NOT EXISTS idx_consumer_inbox_processed_at
    ON consumer_inbox(processed_at);

CREATE INDEX IF NOT EXISTS idx_points_ledger_account_time
    ON points_ledger(account_id, applied_at);
```

**Key point:** `PRIMARY KEY(handler_name,event_id)` creates a **unique index atomically enforced by PostgreSQL** — even if multiple consumers/instances process E1 concurrently. A local Java map or Redis GET-then-SET outside the DB transaction **cannot** replace a unique constraint.

### 4.2 Why do both inbox and ledger have primary keys?

- `consumer_inbox` is the **marker that the handler processed the event** and stores the payload hash to verify duplicates/collisions.
- `points_ledger` is the **business effect / audit record**; its PK serves as an additional safeguard and aids reconciliation.
- `loyalty_points` is the cumulatively updated aggregate.

All three **must be written in the same transaction**. If the application inserts into inbox first in a separate transaction and adds points afterward, a crash in between creates a **processed marker without the business effect**; redelivery sees the inbox row and skips incorrectly.

### 4.3 Should inbox record `PROCESSED` or `PROCESSING`?

In this **single transaction** pattern, the inbox row is INSERTed at the beginning of the transaction **but is not visible** to other transactions until the transaction COMMITs. Therefore, only a committed row should be considered **processed**. There is no need for a persisted `PROCESSING` state.

In a **long-running asynchronous job** model, you may need `RECEIVED/PROCESSING/PROCESSED/FAILED` states, claim leases, expiration, and a recovery worker. Even then, you must **not** ACK merely because a `PROCESSING` row exists: that record must prove a **durable handoff** with a worker continuing to completion. That is a different architecture from the simple transactional inbox in this lesson.

## 5. Transaction Algorithm: Insert Inbox First, Business Effect After

### 5.1 Pseudocode

```text
onMessage(delivery):
    parse + validate eventId, schema, accountId, points
    digest = SHA256(raw_message_bytes)
    BEGIN database transaction
        INSERT consumer_inbox(handler, eventId, digest)
        ON CONFLICT (handler, eventId) DO NOTHING
        RETURNING eventId

        if INSERT succeeded:
            INSERT points_ledger(handler, eventId, accountId, points)
            UPSERT loyalty_points(accountId, increment points)
            COMMIT
            basicAck(deliveryTag)

        else:
            SELECT payload_sha256 FROM consumer_inbox
                WHERE handler = ? AND eventId = ?
            if existing hash equals digest:
                COMMIT (no new business change)
                basicAck(deliveryTag)
            else:
                ROLLBACK
                quarantine as EVENT_ID_COLLISION
    on database transient failure:
        ROLLBACK
        delayed retry / bounded NACK
    on permanent invalid payload:
        reject requeue=false to quarantine DLX
```

**Mandatory:** do not split `INSERT consumer_inbox` and the business update across **two transactions**. If the business write fails, rollback must also discard the marker so redelivery can reprocess once the issue is resolved.

### 5.2 SQL using `ON CONFLICT DO NOTHING RETURNING`

```sql
BEGIN;

INSERT INTO consumer_inbox (
    handler_name, event_id, payload_sha256
)
VALUES (
    'loyalty-points-v1',
    'evt-points-2026-0001',
    '9f5a...demo-hash...'
)
ON CONFLICT (handler_name, event_id) DO NOTHING
RETURNING event_id;

-- If 1 row returned: new event → perform business writes.
-- If 0 rows: must SELECT old digest and compare;
--            DO NOT add points again if genuine duplicate.

COMMIT;
```

`9f5a...demo-hash...` is just an illustrative placeholder. When executing, use a **real 64-character hex SHA-256** and JDBC prepared statements; do not paste this SQL directly into production as a complete transaction.

### 5.3 Contention between two consumers does not break uniqueness

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant DB as PostgreSQL (unique index)
    A->>DB: BEGIN; INSERT inbox (handler,E1)
    B->>DB: BEGIN; INSERT inbox (handler,E1)
    Note over DB: B waits for A's conflict resolution
    A->>DB: UPDATE business + COMMIT
    DB-->>A: COMMIT OK, E1 processed
    DB-->>B: ON CONFLICT DO NOTHING → 0 rows
    B->>DB: SELECT old digest, verify
    B->>DB: COMMIT (no business write)
    Note over A,B: Both can ACK their own deliveries
```

In PostgreSQL, a unique index coordinates locks/transactions so one `INSERT` can **wait for a competing transaction to COMMIT/ROLLBACK**. If A **ROLLBACKs**, B can succeed on INSERT and become the executor of the business work. Thus, "0 rows" cannot be assumed beforehand until the conflicting transaction has resolved; the SQL statement obeys DB concurrency semantics.

**Isolation:** the examples use PostgreSQL's default `READ COMMITTED`. Under `REPEATABLE READ`/`SERIALIZABLE` or lock timeouts, serialization errors or visibility subtleties can occur; you must **retry the entire transaction** on the appropriate SQLSTATE rather than skipping straight to ACK.

### 5.4 Hash/identity: duplicate content with different JSON formatting

Storing `SHA-256(raw message bytes)` makes the lab simple but has a limitation: the JSON

```json
{"eventId":"E1","accountId":"A1","points":100}
```

and

```json
{
  "points": 100,
  "accountId": "A1",
  "eventId": "E1"
}
```

may have the **same meaning** but different raw byte hashes. A production contract can hash a **canonical payload** (normalized key order, numeric format, encoding), or compare immutable business fields plus event type/schema version.

**Do not** drop collision checking just to "handle duplicates more easily." When a producer reuses the same event ID for **two events with different content**, silently ACKing the second one can hide a serious integrity bug.

## 6. Failure Windows and Correct Actions

| Time of failure | Database | RabbitMQ state | What the handler must do |
|---|---|---|---|
| Crash before BEGIN | Unchanged | Delivery un-ACKed; may redeliver | Process as a new event. |
| Crash after inbox INSERT but **before COMMIT** | Transaction rolls back (both marker and business write) | Redelivery | INSERT again, process normally. |
| Business SQL error; rollback succeeds | Marker also rolls back | Un-ACKed | Retry with backoff/budget, do not mark processed. |
| **COMMIT succeeds** but crash before ACK | Marker + effect committed | Broker may redeliver | Conflict + hash match → ACK without adding again. |
| `basicAck` sent but connection dies | COMMITTED | ACK may arrive or be lost | If redelivered, dedupe; do not assume duplicates are impossible. |
| DB timeout on `COMMIT` (outcome unknown) | May have committed or rolled back | Un-ACKed | Reconcile via unique key/DB state; do not create a new event ID. |
| Malformed message | Not written to DB | Reject requeue=false | Quarantine via DLX/valid binding. |
| Same event ID but different digest | Keep old effect | Reject/incident | Do not credit twice; investigate producer conflict. |
| DLX/target unavailable on reject | Not written to DB | With at-most-once dead-lettering, message may be lost | Manage topology, DLQ capacity, consider quorum at-least-once. |
| Quorum delivery-limit reached before handler fixed | May not be committed | Dead-lettered/dropped per DLX | Check version/limit and inbox; do not assume payload is poison by default. |

### 6.1 DB COMMIT outcome UNKNOWN

If JDBC `commit()` throws a connection error, you **cannot** be sure the DB rolled back. The consumer can stop and let the broker redeliver (or NACK after closing the transaction connection per policy); next time it checks the inbox/ledger. If the marker already committed along with the business effect, the duplicate path ACKs; if not, it processes as new.

**Do not** ACK just because a JDBC timeout "probably means the DB saved it," and do not attempt to write the same event ID through a path bypassing the unique constraint.

### 6.2 RabbitMQ delivery tag is not a durable marker

Receiving tag=7 on channel A and switching to channel B to ACK tag=7 is invalid. RabbitMQ closes the channel if the ACK tag is invalid; the unsettled message may be requeued. The inbox table must be designed for **redelivery across multiple channels, processes, and nodes**, independent of tags.

## 7. SQL Design Protecting Aggregates and Audits

### 7.1 Awarding points via atomic UPSERT

```sql
INSERT INTO loyalty_points(account_id, total_points)
VALUES (:accountId, :points)
ON CONFLICT (account_id)
DO UPDATE SET total_points =
    loyalty_points.total_points + EXCLUDED.total_points;
```

Within the same DB transaction, a new event that inserted into inbox can add points and write to the ledger. PostgreSQL coordinates row locks on `loyalty_points` so that two **different events** adding points to the same account do not cause a lost update from application-level read-modify-write.

**Do not:** read `total_points` into Java, add in memory, and run `UPDATE total_points=?` without locking/version checks under concurrent consumers. Two different events could overwrite each other even though each event's inbox row is unique.

### 7.2 The ledger as the source of reconciliation

```sql
INSERT INTO points_ledger(
    handler_name, event_id, account_id, points
)
VALUES (
    :handler, :eventId, :accountId, :points
);
```

The ledger's primary key is also `(handler_name,event_id)`, helping detect data corruption outside the inbox. You can compare `SUM(points_ledger.points)` with `loyalty_points.total_points` per account when all points come from this flow, after accounting for domain-specific adjustments or deductions.

### 7.3 Do not use database unique constraints to guarantee event ordering

Two different events `E1` and `E2` are both allowed to be processed once, but that does **not** mean E1 is processed before E2. If the domain requires ordering per account/order, you need per-aggregate sequences, optimistic locking, key/partition routing, single-active-consumer where appropriate, or a state machine capable of handling out-of-order events.

An inbox solves **duplicate side effects**, not **ordering** or **distributed transactions**.

## 8. End-to-End Lab: RabbitMQ + PostgreSQL + Java 17

The lab processes `points.awarded` events. Two deliveries with the same `eventId` must result in **one** inbox row, **one** ledger row, and **one** increment to `loyalty_points`.

### 8.1 Topology and component responsibilities

```mermaid
flowchart LR
    P["Java Publisher\nmessageId=eventId\nconfirm ACK/NACK"] --> W[("lab.inbox.003.points.q\nclassic, durable")]
    W --> C["Java consumer\nmanual ACK"]
    C -->|"BEGIN + unique inbox\nledger + points, COMMIT"| DB[("PostgreSQL\nconsumer_inbox\npoints_ledger\nloyalty_points")]
    C -->|"ACK after COMMIT/dedupe"| W
    C -->|"Invalid ID / collision\nREJECT requeue=false"| X{"lab.inbox.003.dead.x"}
    X -->|"key=invalid"| D[("lab.inbox.003.dead.q\nquarantine")]
```

| Resource | Name / setting | Role |
|---|---|---|
| Source queue | `lab.inbox.003.points.q`, classic durable | Receives events; delivers one at a time to the lab consumer. |
| DLX | `lab.inbox.003.dead.x`, direct durable | Routes invalid events/collisions out of the work queue. |
| DLQ | `lab.inbox.003.dead.q`, durable | Holds messages requiring inspection; does not auto-fix errors. |
| PostgreSQL | `inbox_lab` | Holds inbox/ledger/points within **one transaction**. |
| `consumer_inbox` | PK `(handler_name,event_id)` | Blocks duplicate effects. |
| `points_ledger` | PK `(handler_name,event_id)` | Audit. |
| `loyalty_points` | PK `account_id` | Total reward points. |

**Why use a classic queue?** This lesson demonstrates inbox/ACK and does not rely on quorum delivery-limit-specific semantics. The same inbox algorithm remains useful for a **quorum queue**, though with quorum you must verify the RabbitMQ version, delivery limit, and DLX strategy to avoid unintentionally losing poison messages.

### 8.2 Lab commands

| Mode | Action |
|---|---|
| `setup` | Declares DLX, DLQ, source queue, and the three PostgreSQL tables. |
| `publish <eventId> <accountId> <points>` | Publishes valid JSON, persistent message, publisher confirm. |
| `publish-bad <eventId>` | Publishes malformed JSON with a valid message ID. |
| `receive-once` | Receives one delivery, validates → atomic inbox + business writes → ACK, or quarantine/requeue. |
| `receive-fail-before-commit` | Simulates a failure **after inbox insert but before business update**; rolls back, NACKs with requeue=true once. |
| `receive-hold-after-commit` | COMMITs first, then waits for Enter **before ACK**; press Ctrl+C to simulate a crash. |
| `inspect` | Passive queue stats, reads inbox/ledger and point aggregates. |
| `inspect-dead` | Fetches one DLQ delivery, prints `x-death`, and NACKs with requeue=true to keep it; affects delivery state. |

### 8.3 Environment and versions

- Java 17+, Maven 3.9+.
- RabbitMQ AMQP endpoint reachable from the test environment, ideally a dedicated vhost.
- PostgreSQL 15/16 or equivalent supporting `INSERT ON CONFLICT`.
- RabbitMQ user with configure/read/write permissions for the lab queues/exchanges.
- PostgreSQL user with permissions to create schema/tables in the **test database** and insert/select/update the three tables.
- No other consumers reading the source queue while running ordered tests.

**Do not use real reward points data.** The lab disables HTTPS/TLS to keep localhost commands concise. Production must use TLS/secret managers, pooling, timeouts, quotas, alerts, and dedicated governance topology.

### 8.4 Test PostgreSQL via Docker (optional)

If you do not have a PostgreSQL lab instance, here is a Docker CLI example with a persistent volume:

```bash
# Use a separate terminal; do not store real passwords in documentation.
export PG_PASSWORD='CHOOSE_A_LOCAL_TEST_PASSWORD'

docker run -d --name inbox-003-postgres \
  -e POSTGRES_DB=inbox_lab \
  -e POSTGRES_USER=lab_user \
  -e POSTGRES_PASSWORD="$PG_PASSWORD" \
  -p 127.0.0.1:15432:5432 \
  -v inbox003_pgdata:/var/lib/postgresql/data \
  postgres:16

export PG_URL='jdbc:postgresql://127.0.0.1:15432/inbox_lab'
export PG_USER='lab_user'
```

**Windows PowerShell:**

```powershell
$env:PG_PASSWORD = Read-Host "PostgreSQL lab password"
$env:PG_URL = "jdbc:postgresql://127.0.0.1:15432/inbox_lab"
$env:PG_USER = "lab_user"

docker run -d --name inbox-003-postgres -e POSTGRES_DB=inbox_lab -e POSTGRES_USER=lab_user -e POSTGRES_PASSWORD=$env:PG_PASSWORD -p "127.0.0.1:15432:5432" -v inbox003_pgdata:/var/lib/postgresql/data postgres:16
```

This is a *practice option*, not a requirement to install Docker on production machines. The database password is only for the lab; avoid hardcoding credentials in `pom.xml`, source code, logs, and production shell history. If a container with that name already exists, do not re-run `docker run`; use an existing lab PostgreSQL instance with authorization.

Wait for PostgreSQL readiness using `docker logs inbox-003-postgres` or:

```bash
docker exec inbox-003-postgres \
  pg_isready -U lab_user -d inbox_lab
```

**Note:** the container uses a volume that persists data across restarts; next time the inbox/ledger/points tables will still exist. For a completely clean run, use a **new lab database/vhost** rather than deleting tables containing someone else's data.

### 8.5 Connecting to RabbitMQ via environment variables

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ test password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**Windows PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ test password"
```

The RabbitMQ `guest` user is usually only allowed from localhost. The Java lab **requires** non-empty `PG_PASSWORD` and `RABBITMQ_PASS` instead of embedding credentials in source files.

## 9. Maven Project

### 9.1 Structure

```text
rabbitmq-inbox-consistency-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── InboxConsistencyLab.java
```

### 9.2 `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-inbox-consistency-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>

        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.19.2</version>
        </dependency>

        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <version>42.7.5</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

These versions illustrate library usage. Production should use a dependency BOM/platform constraints and check CVEs/support policies. This Markdown guide **has not been compiled with Java/Maven** inside the module; the code is provided for learners to create their own lab project.

## 10. Java Code Part 1 — Connection, Topology, and Validation

Concatenate the Java blocks in **Sections 10–12** sequentially, without adding intermediate `package` statements, into **one file** `src/main/java/demo/InboxConsistencyLab.java`. Section 10 opens the class, and the final block in Section 12 closes the class.

### 10.1 Imports, constants, and ConnectionFactory

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class InboxConsistencyLab {

    private static final String WORK =
            "lab.inbox.003.points.q";
    private static final String DLX =
            "lab.inbox.003.dead.x";
    private static final String DEAD =
            "lab.inbox.003.dead.q";
    private static final String DEAD_KEY = "invalid";

    private static final String HANDLER = "loyalty-points-v1";
    private static final ObjectMapper JSON = new ObjectMapper();

    private record Award(
            String eventId, String accountId, long points) {}

    private static final class InvalidEvent
            extends RuntimeException {
        InvalidEvent(String reason) {
            super(reason);
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing required env variable: " + key);
        }
        return value;
    }

    private static ConnectionFactory rabbitFactory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "lab-admin"));
        cf.setPassword(required("RABBITMQ_PASS"));
        cf.setRequestedHeartbeat(30);
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static java.sql.Connection dbConnection()
            throws SQLException {

        return DriverManager.getConnection(
                env("PG_URL",
                    "jdbc:postgresql://127.0.0.1:15432/inbox_lab"),
                env("PG_USER", "lab_user"),
                required("PG_PASSWORD"));
    }

    private static void setup(Channel ch) throws Exception {
        ch.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);

        ch.queueDeclare(
                DEAD, true, false, false,
                Map.of("x-queue-type", "classic"));

        ch.queueBind(DEAD, DLX, DEAD_KEY);

        ch.queueDeclare(
                WORK, true, false, false,
                Map.of(
                        "x-queue-type", "classic",
                        "x-dead-letter-exchange", DLX,
                        "x-dead-letter-routing-key", DEAD_KEY
                ));

        try (java.sql.Connection db = dbConnection();
             Statement st = db.createStatement()) {

            st.execute("""
                CREATE TABLE IF NOT EXISTS consumer_inbox (
                    handler_name varchar(100) NOT NULL,
                    event_id varchar(128) NOT NULL,
                    payload_sha256 char(64) NOT NULL,
                    processed_at timestamptz NOT NULL DEFAULT now(),
                    PRIMARY KEY (handler_name, event_id)
                )
                """);

            st.execute("""
                CREATE TABLE IF NOT EXISTS loyalty_points (
                    account_id varchar(100) PRIMARY KEY,
                    total_points bigint NOT NULL DEFAULT 0
                                 CHECK (total_points >= 0)
                )
                """);

            st.execute("""
                CREATE TABLE IF NOT EXISTS points_ledger (
                    handler_name varchar(100) NOT NULL,
                    event_id varchar(128) NOT NULL,
                    account_id varchar(100) NOT NULL,
                    points bigint NOT NULL CHECK (points > 0),
                    applied_at timestamptz NOT NULL DEFAULT now(),
                    PRIMARY KEY (handler_name, event_id)
                )
                """);
        }

        System.out.println(
                "Ready: RabbitMQ work/DLX/DLQ + PostgreSQL schema.");
    }

    private static void validateId(
            String label, String value) {

        if (value == null
                || !value.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new InvalidEvent(
                    label + " INVALID_ID");
        }
    }

    private static Award parseEvent(
            byte[] body, String messageId) {

        final JsonNode root;

        try {
            root = JSON.readTree(body);
        } catch (JsonProcessingException e) {
            throw new InvalidEvent("INVALID_JSON");
        } catch (Exception e) {
            throw new InvalidEvent("INVALID_PAYLOAD");
        }

        if (root == null || !root.isObject()) {
            throw new InvalidEvent("INVALID_JSON_OBJECT");
        }
        if (!"points.awarded".equals(
                root.path("eventType").asText())) {
            throw new InvalidEvent("UNSUPPORTED_EVENT_TYPE");
        }
        if (root.path("schemaVersion").asInt(-1) != 1) {
            throw new InvalidEvent("UNSUPPORTED_SCHEMA");
        }

        String eventId = root.path("eventId").asText("");
        String accountId = root.path("accountId").asText("");
        long points = root.path("points").asLong(-1);

        validateId("eventId", eventId);
        validateId("accountId", accountId);

        if (points < 1 || points > 1_000) {
            throw new InvalidEvent("INVALID_POINTS");
        }
        if (!eventId.equals(messageId)) {
            throw new InvalidEvent(
                    "MESSAGE_ID_EVENT_ID_MISMATCH");
        }

        return new Award(eventId, accountId, points);
    }

    private static String sha256(byte[] body) {
        try {
            return HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(body));
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(
                    "SHA-256 not available", impossible);
        }
    }
```

**Data note:** Under validation, the broker `messageId` must match `eventId` in the payload; RabbitMQ does not enforce this automatically. `sha256` computes over **raw bytes**, so different JSON formatting/whitespace yields a different hash even when business fields match. This is an explicit illustrative choice; a production contract can canonicalize the payload and validate signatures/schemas before computing the fingerprint.

### 10.2 Publisher with publisher confirms and mandatory routing

```java
    private static void publish(
            com.rabbitmq.client.Connection connection,
            String eventId,
            String accountId,
            long points,
            boolean malformed) throws Exception {

        validateId("eventId", eventId);
        validateId("accountId", accountId);

        if (!malformed && (points < 1 || points > 1_000)) {
            throw new IllegalArgumentException(
                    "points must be 1..1000");
        }

        String payload = malformed
                ? "{\"eventId\":"
                : """
                    {"eventId":"%s","eventType":"points.awarded",
                     "schemaVersion":1,
                     "accountId":"%s","points":%d}
                    """.formatted(
                        eventId, accountId, points).trim();

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .type("points.awarded")
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        try (Channel ch = connection.createChannel()) {
            ch.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);
            ch.addReturnListener((replyCode, replyText,
                    exchange, routingKey, properties, body) -> {

                returned.set(true);
                System.err.println(
                        "BASIC.RETURN reason=" + replyText
                        + " messageId=" + properties.getMessageId());
            });

            ch.basicPublish(
                    "",      // default exchange
                    WORK,    // queue name is the routing key
                    true,    // mandatory
                    props,
                    payload.getBytes(StandardCharsets.UTF_8));

            ch.waitForConfirmsOrDie(5_000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Publish unroutable, not success.");
            }

            System.out.println(
                    "PUBLISH CONFIRMED eventId=" + eventId
                    + " accountId=" + accountId
                    + " points=" + points
                    + " malformed=" + malformed);
        }
    }
```

**Limitation:** The lab publisher sends messages one by one and waits sequentially for confirms. When an application publishes at high throughput, it needs bounded outstanding confirms and sequence/correlation ID mapping; `AtomicBoolean` used for a **single in-flight publish** here is insufficient when sending concurrently. Confirm ACK means the broker confirmed the initial publish; it does **not** mean the consumer committed or the DLX routed successfully later.

## 11. Java Code Part 2 — Atomic Inbox Transaction and Delivery Handling

### 11.1 PostgreSQL transaction with unique constraint

```java
    private static boolean applyOnce(
            Award award,
            byte[] raw,
            boolean simulateFailureBeforeCommit)
            throws SQLException {

        String fingerprint = sha256(raw);

        try (java.sql.Connection db = dbConnection()) {
            db.setAutoCommit(false);

            try {
                boolean isNew;

                // Unique key must be enforced by PostgreSQL.
                // Do not SELECT first and then INSERT due to race conditions.
                try (PreparedStatement insert = db.prepareStatement("""
                        INSERT INTO consumer_inbox (
                            handler_name, event_id, payload_sha256
                        ) VALUES (?, ?, ?)
                        ON CONFLICT (handler_name, event_id)
                        DO NOTHING
                        RETURNING event_id
                        """)) {

                    insert.setString(1, HANDLER);
                    insert.setString(2, award.eventId());
                    insert.setString(3, fingerprint);

                    try (ResultSet rs = insert.executeQuery()) {
                        isNew = rs.next();
                    }
                }

                if (isNew) {
                    if (simulateFailureBeforeCommit) {
                        // Test: inbox INSERT NOT YET committed;
                        // rollback must also discard the marker.
                        throw new SQLException(
                                "Synthetic failure before commit",
                                "08006");
                    }

                    // Store audit effect in the SAME transaction.
                    try (PreparedStatement ledger =
                                 db.prepareStatement("""
                                    INSERT INTO points_ledger(
                                        handler_name,
                                        event_id,
                                        account_id,
                                        points
                                    ) VALUES (?, ?, ?, ?)
                                    """)) {

                        ledger.setString(1, HANDLER);
                        ledger.setString(2, award.eventId());
                        ledger.setString(3, award.accountId());
                        ledger.setLong(4, award.points());
                        ledger.executeUpdate();
                    }

                    // Atomic cumulative UPSERT:
                    // no Java read-modify-write.
                    try (PreparedStatement balance =
                                 db.prepareStatement("""
                                    INSERT INTO loyalty_points(
                                        account_id, total_points
                                    ) VALUES (?, ?)
                                    ON CONFLICT (account_id)
                                    DO UPDATE
                                    SET total_points =
                                        loyalty_points.total_points
                                        + EXCLUDED.total_points
                                    """)) {

                        balance.setString(1, award.accountId());
                        balance.setLong(2, award.points());
                        balance.executeUpdate();
                    }

                } else {
                    // This event already has a COMMITTED marker from
                    // a previous worker or a competing transaction.
                    String oldHash;

                    try (PreparedStatement query =
                                 db.prepareStatement("""
                                    SELECT payload_sha256
                                    FROM consumer_inbox
                                    WHERE handler_name=?
                                      AND event_id=?
                                    """)) {

                        query.setString(1, HANDLER);
                        query.setString(2, award.eventId());

                        try (ResultSet rs = query.executeQuery()) {
                            if (!rs.next()) {
                                // Abnormal isolation/visibility case:
                                // retry, DO NOT ACK.
                                throw new SQLException(
                                        "Inbox marker not visible",
                                        "40001");
                            }
                            oldHash = rs.getString(1).trim();
                        }
                    }

                    if (!fingerprint.equals(oldHash)) {
                        throw new InvalidEvent(
                                "EVENT_ID_COLLISION");
                    }

                    // Also cross-check ledger as a guardrail:
                    // a committed inbox row must correspond to an effect.
                    try (PreparedStatement check =
                                 db.prepareStatement("""
                                    SELECT account_id, points
                                    FROM points_ledger
                                    WHERE handler_name=?
                                      AND event_id=?
                                    """)) {

                        check.setString(1, HANDLER);
                        check.setString(2, award.eventId());

                        try (ResultSet rs = check.executeQuery()) {
                            if (!rs.next()) {
                                throw new InvalidEvent(
                                        "MISSING_BUSINESS_LEDGER");
                            }

                            if (!award.accountId().equals(
                                    rs.getString(1))
                                    || award.points()
                                    != rs.getLong(2)) {

                                throw new InvalidEvent(
                                        "BUSINESS_EFFECT_CONFLICT");
                            }
                        }
                    }

                    // Do not re-run ledger / UPSERT points.
                }

                db.commit();
                return isNew;

            } catch (SQLException | RuntimeException failure) {

                // Roll back inbox and business effect together.
                // If commit outcome is ambiguous, rolling back here
                // does NOT prove commit did not occur.
                try {
                    db.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;
            }
        }
    }
```

### 11.2 Why is this not `SELECT` followed by `INSERT`?

A common pattern that breaks under concurrency:

```java
// WRONG: two consumers can both observe the event is not yet present.
if (!existsInInbox(eventId)) {
    creditPoints(accountId, points);
    insertInbox(eventId);
}
```

Both A and B can observe `exists=false` before any transaction performs an INSERT. A unique constraint can force **one transaction to roll back** if everything runs in the same transaction; however, pre-checking still fails to cleanly solve the race/identity check. You should let the **unique-constrained INSERT serve as the first claim operation** inside the transaction; only after knowing `isNew` do you apply the business update.

### 11.3 Delivery handling and consumer ACK

```java
    private static void receiveOne(
            Channel channel,
            boolean simulateFailureBeforeCommit,
            boolean holdAfterCommit) throws Exception {

        GetResponse delivery = channel.basicGet(
                WORK, false); // NO autoAck

        if (delivery == null) {
            System.out.println("No Ready message on work queue.");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        String messageId =
                delivery.getProps().getMessageId();

        System.out.println(
                "DELIVERY messageId=" + messageId
                + ", redelivered="
                + delivery.getEnvelope().isRedeliver()
                + ", tag=" + tag);

        try {
            Award award = parseEvent(
                    delivery.getBody(), messageId);

            boolean newEffect = applyOnce(
                    award,
                    delivery.getBody(),
                    simulateFailureBeforeCommit);

            System.out.println(
                    "PostgreSQL COMMIT OK; new business effect="
                    + newEffect + ", eventId=" + award.eventId());

            if (holdAfterCommit) {
                System.out.println(
                    "AFTER DB COMMIT, BEFORE RabbitMQ ACK.");
                System.out.println(
                    "Press Ctrl+C NOW to simulate crash "
                    + "and force redelivery.");
                System.out.println(
                    "Or press Enter to allow normal ACK.");

                int input = System.in.read();
                if (input < 0) {
                    // Non-interactive terminal:
                    // not ACKed yet, close connection to redeliver.
                    throw new IllegalStateException(
                            "Interactive input required");
                }
            }

            // ACK ONLY after commit/dedupe succeeds.
            channel.basicAck(tag, false);
            System.out.println("ACK after commit/dedupe.");

        } catch (InvalidEvent invalid) {
            // Collision or invalid contract: do not
            // credit more points, quarantine for investigation.
            System.err.println(
                    "QUARANTINE messageId=" + messageId
                    + " errorCode=" + invalid.getMessage());

            channel.basicReject(tag, false);

        } catch (SQLException dbFailure) {
            // 1 command/1 delivery in lab, no hot loop.
            // If COMMIT outcome is UNKNOWN, next time
            // unique key + ledger will reconcile.
            System.err.println(
                    "DATABASE FAILED/UNKNOWN messageId="
                    + messageId
                    + ", sqlState=" + dbFailure.getSQLState());

            channel.basicNack(tag, false, true);

            System.err.println(
                    "Requeued once; production needs "
                    + "bounded delayed retry/backoff.");
        }
    }
```

**Note:** `channel.basicReject(tag,false)` only ensures the source queue attempts to dead-letter via the DLX; classic at-most-once DLX does **not** guarantee the target received the message when the exchange/binding/target fails. Critical production systems require monitoring and choosing durable/at-least-once quorum DLX when requirements demand it.

### 11.4 Do not ACK when status is uncertain

If `db.commit()` throws due to a dropped connection, the marker might have committed without the client receiving the response. The lab code NACKs with requeue once so the broker has a chance to redeliver; **before the next business write**, it still goes through the unique insert/ledger check. Production should classify specific SQLSTATEs and DB/connection health, set a retry budget/backoff, and pause/stop listeners during widespread database outages to prevent a retry storm.

Never catch every `RuntimeException` and `basicAck` anyway; that turns a DB inconsistency into silent message loss. Undetermined exceptions **do not automatically mean a message is poison**.

## 12. Java Code Part 3 — Inspection and Command Line

### 12.1 Inspect RabbitMQ + PostgreSQL

```java
    private static void inspect(Channel channel)
            throws Exception {

        for (String q : new String[] {WORK, DEAD}) {
            AMQP.Queue.DeclareOk info =
                    channel.queueDeclarePassive(q);

            System.out.printf(
                    "%s Ready=%d, consumer subscriptions=%d%n",
                    q,
                    info.getMessageCount(),
                    info.getConsumerCount());
        }

        try (java.sql.Connection db = dbConnection();
             Statement statement = db.createStatement()) {

            try (ResultSet rs = statement.executeQuery("""
                    SELECT handler_name, event_id,
                           payload_sha256, processed_at
                    FROM consumer_inbox
                    ORDER BY processed_at DESC
                    LIMIT 20
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                            "INBOX handler=%s eventId=%s hash=%s%n",
                            rs.getString(1),
                            rs.getString(2),
                            rs.getString(3).trim());
                }
            }

            try (ResultSet rs = statement.executeQuery("""
                    SELECT account_id, total_points
                    FROM loyalty_points
                    ORDER BY account_id LIMIT 20
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                            "BALANCE accountId=%s points=%d%n",
                            rs.getString(1),
                            rs.getLong(2));
                }
            }

            try (ResultSet rs = statement.executeQuery("""
                    SELECT handler_name, event_id,
                           account_id, points
                    FROM points_ledger
                    ORDER BY applied_at DESC LIMIT 20
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                            "LEDGER eventId=%s accountId=%s "
                            + "points=%d handler=%s%n",
                            rs.getString(2),
                            rs.getString(3),
                            rs.getLong(4),
                            rs.getString(1));
                }
            }
        }

        System.out.println(
                "Passive queue count is Ready only. "
                + "For Unacked/Total use Management UI/CLI.");
    }

    private static void inspectDead(Channel channel)
            throws Exception {

        // This is NOT a read-only peek:
        // basicGet + NACK requeues the delivery.
        GetResponse delivery = channel.basicGet(
                DEAD, false);

        if (delivery == null) {
            System.out.println("DLQ has no Ready message.");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();

        try {
            System.out.println(
                    "QUARANTINE messageId="
                    + delivery.getProps().getMessageId());

            System.out.println(
                    "Synthetic body="
                    + new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8));

            Map<String, Object> headers =
                    delivery.getProps().getHeaders();

            if (headers != null) {
                System.out.println(
                        "x-death=" + headers.get("x-death"));
                System.out.println(
                        "x-first-death-reason="
                        + headers.get("x-first-death-reason"));
                System.out.println(
                        "x-first-death-queue="
                        + headers.get("x-first-death-queue"));
            }

        } finally {
            // Keep the message for investigation.
            channel.basicNack(tag, false, true);
        }
    }

    private static void usage() {
        System.out.println("""
                Usage:
                  InboxConsistencyLab setup
                  InboxConsistencyLab publish <eventId> <accountId> <points>
                  InboxConsistencyLab publish-bad <eventId>
                  InboxConsistencyLab receive-once
                  InboxConsistencyLab receive-fail-before-commit
                  InboxConsistencyLab receive-hold-after-commit
                  InboxConsistencyLab inspect
                  InboxConsistencyLab inspect-dead
                """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length < 1 || args.length > 4) {
            usage();
            return;
        }

        String mode = args[0];

        boolean isPublish = mode.equals("publish");
        boolean isBad = mode.equals("publish-bad");

        if ((isPublish && args.length != 4)
                || (isBad && args.length != 2)
                || (!isPublish && !isBad
                    && args.length != 1)) {
            usage();
            return;
        }

        try (com.rabbitmq.client.Connection broker =
                     rabbitFactory().newConnection();
             Channel channel = broker.createChannel()) {

            switch (mode) {
                case "setup" -> setup(channel);

                case "publish" -> publish(
                        broker,
                        args[1],
                        args[2],
                        Long.parseLong(args[3]),
                        false);

                case "publish-bad" -> publish(
                        broker, args[1], "not-used", 0, true);

                case "receive-once" -> receiveOne(
                        channel, false, false);

                case "receive-fail-before-commit" ->
                        receiveOne(channel, true, false);

                case "receive-hold-after-commit" ->
                        receiveOne(channel, false, true);

                case "inspect" -> inspect(channel);
                case "inspect-dead" -> inspectDead(channel);

                default -> usage();
            }
        }
    }
}
```

### 12.2 Known lab limitations

- **Single process / per invocation:** this is a demonstration; PostgreSQL's unique index protects concurrent processing, though the lab does not spin up a consumer pool/load generator to stress-test races automatically.
- **No production credentials/data:** commands print simulated points and event IDs; use only lab accounts/test vhosts.
- **No publisher outbox:** `publish` mode waits for confirms without saving the event to the DB beforehand. Production systems requiring atomic business write → publish need a separate transactional outbox.
- **No DB connection pool:** uses `DriverManager` for readability; production should use a `DataSource` + pooling + timeouts.
- **No robust DLQ transfer:** classic source queues and default DLX are at-most-once; when the target is missing, message retention cannot be guaranteed.
- **No distributed RabbitMQ+PostgreSQL transaction:** the consumer inbox makes business effects idempotent in the DB, while ACK remains independent.
- **No automatic retry delay:** `receive-fail-before-commit` NACKs with requeue=true for one delivery and exits; production uses backoff, retry budgets, and circuit breakers/pausing.
- **Not read-only:** `inspect-dead` alters delivery state even with requeue=true. Do not use it on production quarantine queues.
- **No dynamic schema/handler version changes:** if you need to reprocess all history, plan the handler scope and data migration rather than changing `HANDLER` arbitrarily on each run.

## 13. Practice and Observing Each Scenario

### 13.1 Create topology and schema

From the Maven project directory:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=setup
```

After `setup` succeeds, run:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect
```

In a fresh database/vhost, there are no messages, `consumer_inbox`/`points_ledger`/`loyalty_points` have no rows, and queues show Ready=0. If run previously, the tables retain data so do not assume they are empty.

**Verify effective source queue arguments:** `x-dead-letter-exchange=lab.inbox.003.dead.x`, `x-dead-letter-routing-key=invalid`. The direct DLX must have a binding `invalid` to `lab.inbox.003.dead.q`.

### 13.2 Scenario A: first event, credited only once

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish evt-points-0001 acct-1001 100"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect
```

Expected logs:

```text
PUBLISH CONFIRMED eventId=evt-points-0001 ...
DELIVERY messageId=evt-points-0001 redelivered=false ...
PostgreSQL COMMIT OK; new business effect=true
ACK after commit/dedupe.
INBOX handler=loyalty-points-v1 eventId=evt-points-0001 ...
BALANCE accountId=acct-1001 points=100
LEDGER eventId=evt-points-0001 accountId=acct-1001 points=100 ...
```

**PASS:** there is one inbox marker and one ledger row for `evt-points-0001`, and the account aggregate increases by 100.

### 13.3 Scenario B: publisher sends duplicate with same event ID/payload

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish evt-points-0001 acct-1001 100"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once
```

Expected:

```text
PostgreSQL COMMIT OK; new business effect=false
ACK after commit/dedupe.
```

`loyalty_points.total_points` remains **100** if no other events were added. `consumer_inbox`/`points_ledger` still have one row for `(loyalty-points-v1,evt-points-0001)`.

**Do not use `redelivered` to detect duplicates:** this is a *newly published message sent again by the publisher*, so it can have `redelivered=false` while carrying the same event ID.

### 13.4 Scenario C: event ID collision

Intentionally publish the same event ID with a different amount:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish evt-points-0001 acct-1001 777"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect-dead
```

Expected:

```text
QUARANTINE messageId=evt-points-0001
errorCode=EVENT_ID_COLLISION
x-first-death-reason=rejected
```

**PASS:** does not add 777 points, preserves the original business record, and isolates the colliding message to investigate the producer contract. `x-death.reason=rejected` is only RabbitMQ's technical reason and does not replace the application error code.

### 13.5 Scenario D: DB failure between inbox insert and business write

Use an event ID **never processed before**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish evt-points-rollback-001 acct-1001 50"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-fail-before-commit

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect
```

Expected after the failing command:

```text
DATABASE FAILED/UNKNOWN messageId=evt-points-rollback-001
sqlState=08006
Requeued once; production needs bounded delayed retry/backoff.
```

The SQL transaction rolls back: **no** marker/ledger row exists for `evt-points-rollback-001`, and the account has not increased by 50. The work queue returns to Ready if no other consumer is active. Run `receive-once` again:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once
```

The next attempt succeeds, the account increases by 50 once, and the inbox row appears. **PASS:** no "processed successfully" marker was committed when the business write rolled back.

### 13.6 Scenario E: crash after COMMIT but before ACK

Use a new event:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish evt-points-crash-001 acct-1001 25"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-hold-after-commit
```

After the console prints:

```text
PostgreSQL COMMIT OK; new business effect=true
AFTER DB COMMIT, BEFORE RabbitMQ ACK.
Press Ctrl+C NOW to simulate crash and force redelivery.
Or press Enter to allow normal ACK.
```

**Press Ctrl+C** while the program is waiting; **do not press Enter**. Once the broker closes the connection/channel or detects the loss, the un-ACKed delivery is requeued. Then run:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect
```

Expected:

```text
DELIVERY messageId=evt-points-crash-001 redelivered=true ...
PostgreSQL COMMIT OK; new business effect=false
ACK after commit/dedupe.
```

**PASS:** the account only increased by 25 once, and inbox/ledger each have one row for the event. If the broker has not yet detected the closed connection, the message may remain Unacked briefly; wait until the broker detects connection loss and verify Ready/Unacked before concluding.

**If `System.in.read()` encounters non-interactive stdin:** the program may throw an exception before ACK and close the connection instead of pausing at the prompt. Use an interactive terminal to observe the exact state; do not assume the demo failed merely because an IDE/CI environment does not support stdin input.

### 13.7 Scenario F: malformed JSON does not create an inbox row

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish-bad evt-points-bad-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect-dead
```

Expect `INVALID_JSON` and the message in the DLQ with `x-death.reason=rejected`; the database has no marker/ledger for that event. Do not keep retrying malformed JSON indefinitely; investigate producer serialization.

### 13.8 PowerShell commands

Windows PowerShell: for values containing spaces, pass `"-Dexec.args=..."` as a single quoted argument:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=publish evt-points-0001 acct-1001 100"

mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=receive-once"

mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=inspect"

mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=publish evt-points-crash-001 acct-1001 25"

mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=receive-hold-after-commit"
```

### 13.9 SQL inspection with psql (read-only)

With the container from Section 8.4:

```bash
docker exec inbox-003-postgres \
  psql -U lab_user -d inbox_lab \
  -c "SELECT handler_name,event_id,processed_at FROM consumer_inbox ORDER BY processed_at;"

docker exec inbox-003-postgres \
  psql -U lab_user -d inbox_lab \
  -c "SELECT account_id,total_points FROM loyalty_points ORDER BY account_id;"

docker exec inbox-003-postgres \
  psql -U lab_user -d inbox_lab \
  -c "SELECT handler_name,event_id,account_id,points FROM points_ledger ORDER BY event_id;"
```

Only inspect data in your own lab database/vhost. These commands are **SELECTs**, not purges/deletes. If an account had prior events applied, use the ledger by event ID to compute the delta rather than asserting the aggregate must equal exactly 100/125/150.

### 13.10 Acceptance table

| Scenario | Inbox row for event | Ledger effect | Loyalty balance | RabbitMQ |
|---|---:|---:|---|---|
| New E1 +100 | +1 | +1 | +100 | ACK after COMMIT. |
| E1 replay +100 | **0 added** | **0 added** | **+0** | ACK duplicate. |
| E1 collision +777 | 0 added | 0 added | +0 | REJECT(false) → quarantine. |
| New E2 simulated error before COMMIT | 0 | 0 | +0 | NACK(true) once; Ready again. |
| E2 retry after recovery | +1 | +1 | +50 | COMMIT → ACK. |
| New E3 COMMIT/crash before ACK | +1 | +1 | +25 | Unacked → redelivery. |
| E3 redelivery | 0 added | 0 added | +0 | Conflict + hash match → ACK. |
| Malformed JSON | 0 | 0 | +0 | REJECT(false) → quarantine. |

**Preconditions:** no other consumers, source queue has no other backlog, valid PostgreSQL schema and DLX. In particular, **RabbitMQ Ready=0 does not prove all business effects have committed**; always cross-check inbox, ledger, and aggregate.

## 14. Spring AMQP: Place the Transaction on the Service, ACK in the Listener

In Spring Boot/Spring AMQP, separate responsibilities:

- **`@RabbitListener`** receives the delivery, parses/validates, calls the service, and ACKs/NACKs/REJECTs.
- **`@Transactional` service** performs atomic inbox + business writes in PostgreSQL, e.g. using `JdbcTemplate`/JPA.
- **`RabbitTemplate`/publisher** handles publishing, confirms, and returns; do not bundle it into the PostgreSQL transaction.
- **Topology** is provisioned on RabbitMQ, e.g. using `QueueBuilder`/RabbitAdmin or IaC.

### 14.1 Configuring MANUAL ACK, prefetch, and concurrency

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InboxListenerConfiguration {

    @Bean("inboxManualContainerFactory")
    SimpleRabbitListenerContainerFactory inboxFactory(
            ConnectionFactory rabbitConnectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(rabbitConnectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);

        return factory;
    }
}
```

`prefetchCount(10)` and concurrency=2 are **illustrative**, not optimal defaults. One consumer/connection can hold multiple in-flight Unacked deliveries; transaction duration and DB connection pools govern throughput. Increasing prefetch will not allow the same `eventId` to be credited twice if the unique constraint is right, though it can increase lock contention, retries, memory usage, and latency.

### 14.2 `@Transactional` service sharing the inbox and business tables

Assume `AwardEvent` is validated and contains `eventId, accountId, points`. A straightforward transaction can be implemented with `JdbcTemplate`:

```java
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record AwardEvent(
        String eventId, String accountId, long points) {}

class EventCollisionException extends RuntimeException {
    EventCollisionException(String message) {
        super(message);
    }
}

@Service
public class LoyaltyInboxService {

    private static final String HANDLER = "loyalty-points-v1";
    private final JdbcTemplate jdbc;

    public LoyaltyInboxService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(
            AwardEvent event, String fingerprint) {

        int inserted = jdbc.update("""
                INSERT INTO consumer_inbox(
                    handler_name, event_id, payload_sha256
                ) VALUES (?, ?, ?)
                ON CONFLICT (handler_name, event_id)
                DO NOTHING
                """,
                HANDLER,
                event.eventId(),
                fingerprint);

        if (inserted == 0) {
            List<String> known = jdbc.query("""
                    SELECT payload_sha256
                    FROM consumer_inbox
                    WHERE handler_name=? AND event_id=?
                    """,
                    (rs, row) -> rs.getString(1).trim(),
                    HANDLER,
                    event.eventId());

            if (known.size() != 1) {
                throw new IllegalStateException(
                        "Inbox conflict row not visible");
            }

            if (!fingerprint.equals(known.get(0))) {
                throw new EventCollisionException(
                        "EVENT_ID_COLLISION");
            }

            // If production requires strict integrity,
            // also cross-check ledger against event fields.
            return false;
        }

        jdbc.update("""
                INSERT INTO points_ledger(
                    handler_name,event_id,account_id,points
                ) VALUES (?,?,?,?)
                """,
                HANDLER,
                event.eventId(),
                event.accountId(),
                event.points());

        jdbc.update("""
                INSERT INTO loyalty_points(
                    account_id,total_points
                ) VALUES (?,?)
                ON CONFLICT (account_id)
                DO UPDATE SET total_points =
                    loyalty_points.total_points
                    + EXCLUDED.total_points
                """,
                event.accountId(),
                event.points());

        return true;
    }
}
```

**Why must `@Transactional` be on a service called through a Spring proxy?** If a listener places `@Transactional` on a private/own method and invokes `this.applyOnce()`, the Spring AOP proxy can be bypassed, losing the transaction. With the structure above, `@RabbitListener` calls a **separate service bean**, so the Spring transaction interceptor COMMITs successfully **before `applyOnce` returns**.

**Verify the actual transaction manager:** Spring Boot apps can have multiple `DataSource`s or `PlatformTransactionManager`s; specify the right manager for the database holding the inbox and business tables. `@Transactional` only takes effect if transaction management and beans/proxies are configured properly.

### 14.3 Listener ACKs after the service returns

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
public class PointsListener {

    private final LoyaltyInboxService service;
    private final AwardPayloadDecoder decoder;

    public PointsListener(
            LoyaltyInboxService service,
            AwardPayloadDecoder decoder) {

        this.service = service;
        this.decoder = decoder;
    }

    @RabbitListener(
            queues = "lab.inbox.003.points.q",
            containerFactory = "inboxManualContainerFactory")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag =
                message.getMessageProperties().getDeliveryTag();

        try {
            AwardEvent event = decoder.decodeAndValidate(
                    message.getBody(),
                    message.getMessageProperties().getMessageId());

            String sha256 = decoder.fingerprint(
                    message.getBody());

            boolean applied =
                    service.applyOnce(event, sha256);

            // Transaction proxy has COMMITTED before
            // service.applyOnce() returns successfully.
            channel.basicAck(tag, false);

        } catch (EventCollisionException
                 | PermanentPayloadException permanent) {

            // DLX/quarantine is configured on SOURCE.
            channel.basicReject(tag, false);

        } catch (DataAccessException transientDb) {
            // Demo: requeue this once; production needs
            // backoff/budget and circuit breaker.
            channel.basicNack(tag, false, true);
        }
    }
}
```

`AwardPayloadDecoder` and `PermanentPayloadException` are components **that the application must define**; this listener snippet is an architectural skeleton, **not a complete production-ready Spring Boot application**. You need handling for exceptions outside those two catch blocks, error handlers for MANUAL mode, a retry strategy, and monitoring. Do not copy directly to production without integration tests verifying transaction proxies and container error behavior.

### 14.4 Spring `AUTO` vs. Java Client `autoAck=true` are not the same

- Spring `AcknowledgeMode.AUTO`: the container normally ACKs **after the listener succeeds** per Spring AMQP semantics.
- Spring `AcknowledgeMode.MANUAL`: application code manually ACKs/NACKs using the delivery tag.
- Spring `AcknowledgeMode.NONE`: no-ack mode; the broker does not wait for the application to finish processing.
- Java Client `autoAck=true`: the broker expects no manual ACK, unsuitable when a DB COMMIT is required before settling.

Even when using Spring AUTO after a transaction, you must still **configure the unique constraint and transaction correctly**. Never treat the container ACK mode as proof that the DB transaction committed if the service is not actually managed by the Spring transaction proxy.

### 14.5 Consumer exceptions and redelivery

When `DataAccessException` occurs before COMMIT, Spring rolls back the transaction and no marker is kept. When a failure occurs **after COMMIT but before/during ACK**, RabbitMQ can redeliver and `applyOnce` finds the committed marker.

**Do not treat every `DataAccessException` as infinitely recoverable:** broken schema migrations or permanent SQL constraint violations may require incident response rather than hot requeueing. Classify by SQLSTATE/exception cause, set retry budgets, throttle consumers, and quarantine with audits.

## 15. Real Contention: Two Consumers with the Same Event ID

### 15.1 Unique index as the synchronization point

Suppose a producer publishes two copies of E1 simultaneously; Consumer A and Consumer B both process them:

```text
T1 / Consumer A                  T2 / Consumer B
BEGIN                            BEGIN
INSERT inbox E1 → succeeds       INSERT inbox E1 → waits on unique conflict
INSERT ledger E1
UPSERT account +100
COMMIT                           ON CONFLICT → 0 rows
ACK A                            SELECT hash + ledger
                                 COMMIT with no business write
                                 ACK B
```

**Key insight:** there is no need to lock the entire queue with a Java mutex; the unique index is **shared across all instances of the handler**. In practice, PostgreSQL can encounter deadlocks/serialization failures/statement timeouts under complex transactions; you must retry transactions in a controlled manner.

### 15.2 When A rolls back, B is eligible to process

```text
T1 / Consumer A                  T2 / Consumer B
BEGIN                            BEGIN
INSERT inbox E1                 INSERT inbox E1 → waits
UPDATE business fails
ROLLBACK                         INSERT E1 succeeds after rollback
                                 UPDATE business +100
                                 COMMIT
```

**Key insight:** the marker is not committed prematurely, so B becomes the handler for the event after A fails. If the marker were inserted in a separate autocommit database operation, B could skip the event even though A never wrote the business effect — a design flaw.

### 15.3 Transaction duration and contention

**Never hold a database transaction open while making external HTTP calls.** A long DB transaction holds locks/unique conflict waits open, increasing deadlocks, connection pool exhaustion, latency, and throughput degradation. For external APIs, use inbox + outbox to perform a **durable handoff of intent**, commit, ACK RabbitMQ, and let a dispatcher call the API afterward.

When business writes touch multiple rows, consider consistent lock ordering, indexing, and proper transaction isolation; an inbox unique constraint only protects **one logical event** and does not automatically prevent all database concurrency anomalies.

### 15.4 Multi-tenant scope

If `eventId` is only unique **within each tenant**, the key should include tenant scope:

```sql
CREATE TABLE tenant_consumer_inbox (
    tenant_id varchar(100) NOT NULL,
    handler_name varchar(100) NOT NULL,
    event_id varchar(128) NOT NULL,
    payload_sha256 char(64) NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, handler_name, event_id)
);
```

However, only include `tenantId` from the payload in the key after authenticating **publisher identity/authorization**, preventing a client from arbitrarily changing `tenantId` to bypass deduplication. Design a consistent event ID namespace and tenant mapping across broker routes/vhosts aligned with your security model.

## 16. When Business Logic Involves External HTTP/APIs: Inbox Is Not Enough

### 16.1 A problem that cannot be atomic with a local DB

```mermaid
flowchart TD
    Q[("RabbitMQ delivery")] --> C["Consumer"]
    C --> DB[("PostgreSQL inbox + business state")]
    C --> API["External HTTP API"]
    API -->|"200 then response lost"| U["Outcome UNKNOWN"]
    U --> R["May call twice on retry"]
```

If a consumer does:

```text
BEGIN SQL
INSERT inbox E1
HTTP POST /charge
COMMIT SQL
ACK RabbitMQ
```

there is still a dangerous window: the external API charged successfully, the network timed out, the SQL transaction rolled back, and redelivery could POST a second charge. **Do not keep a DB transaction open hoping an HTTP call will magically join the transaction**.

### 16.2 Inbox + outbox in the same DB transaction

A widely used pattern:

```mermaid
flowchart LR
    Q[("RabbitMQ")] --> C["Consumer"]
    C --> TX[("One DB transaction\ninbox + business + outbox intent")]
    TX -->|"COMMIT"| A["ACK RabbitMQ"]
    TX --> O["Outbox dispatcher\nstable operationId"]
    O --> H["External API"]
    H -->|"Confirmed or reconciled"| M["Mark outbox DONE"]
```

Illustrative outbox table addition:

```sql
CREATE TABLE IF NOT EXISTS external_outbox (
    operation_id varchar(128) PRIMARY KEY,
    event_id varchar(128) NOT NULL,
    operation_type varchar(80) NOT NULL,
    payload_json jsonb NOT NULL,
    status varchar(24) NOT NULL DEFAULT 'PENDING',
    attempt_count integer NOT NULL DEFAULT 0,
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN (
      'PENDING', 'IN_PROGRESS', 'DONE', 'NEEDS_REVIEW'
    ))
);
```

**The consumer only ACKs after** atomically committing `consumer_inbox` and the **outbox intent**. The dispatcher is responsible for Durably claiming the operation, calling the API with a **stable idempotency key**, classifying outcomes, reconciling on timeout, and marking DONE. Do not treat HTTP 202 Accepted as completion of the external side effect if the provider processes asynchronously.

### 16.3 Do not confuse two "inbox" tables across two systems

An application that acts as both a RabbitMQ consumer and a publisher of new events may have:

- **Consumer inbox**: prevents reprocessing **incoming events**.
- **Publisher outbox**: guarantees **outbound events / external calls** are not lost after DB commit.

The names sound similar, but their roles differ. Having an inbox without an outbox can still lose outbound events if you crash after business DB COMMIT before publishing. Having an outbox without an inbox can still duplicate inbound business effects if duplicates arrive.

### 16.4 External idempotency is also required outside the DB

When the dispatcher POSTs a payment, sends an email, or creates a ticket:

1. Send a fixed **operationId** per logical operation via the provider's idempotency header/contract.
2. Never generate a new key on retry when the outcome is UNKNOWN.
3. Check how long the provider retains idempotency keys and enforces request body consistency.
4. If the provider does not support idempotency, you need status queries/reconciliation or sagas/compensation, and you must **not claim exactly-once side effects**.
5. Guard outbox claim/lease under concurrency so two dispatchers do not invoke the same external operation simultaneously even though the inbox deduplicated the inbound event.

## 17. Retention and Lifecycle of the Inbox Table

### 17.1 Do not delete markers too early

Inbox markers serve as the "memory of processed events" protecting against **redeliveries, republishes, and manual redrives**. If markers are purged after 1 day while queues/DLQs/publisher outboxes can replay an event after 30 days, the event will look brand new and its business effect may be applied again.

**Dedupe retention must cover the maximum duration an event can reappear**, including:

- Message TTL/retry windows and maximum broker redelivery time.
- DLQ quarantine retention and when operators might perform manual redrives.
- Producer outbox replays or backup restores.
- Disaster recovery/cluster failover and delayed/retry queues.
- How long a consumer/handler might be turned off and restarted.
- Business audit/reconciliation regulations (especially sensitive domains like loyalty points, money, or inventory).

There is no single safe default inbox TTL for every domain. If the maximum replay horizon is unknown, **retain markers longer** or maintain a durable domain ledger/monotonic sequence as a stronger deduplication anchor.

### 17.2 Archiving, partitioning, and unique constraints

At millions of events per day, the inbox can grow large. Options include:

- **Appropriate indexes**: PK `(handler_name,event_id)`, index `processed_at` for time-based cleanup/archiving.
- **Rate-limited batch deletion**; avoid massive deletes that lock large tables or cause disk spikes.
- **Archiving** or an external durable identifier ledger when business replay horizons are long.
- **PostgreSQL partitioning** by time/tenant when needed; note that PostgreSQL requires a **unique constraint on a partitioned table to include all partition keys** in standard partitioning schemes. Hence partitioning by `processed_at` with a unique key of only `(handler,event_id)` **cannot enforce globally unique event IDs across all partitions**.
- **Right scope**: if dedupe must be global per handler/event, keep a compact **unpartitioned** key table with that PK, and partition logs/details separately by time.

Never replace a DB unique index with an unconfirmed Bloom filter or cache solely to save storage: caches have TTLs/evictions and false positives, and cannot replace transactional proof.

### 17.3 Intentionally reprocessing the same event

For example, analytics projection v2 must be rebuilt from history, but inbox `analytics-v1` already has markers for every event. You can declare **handler scope `analytics-v2`** and write results to projection v2 via a rebuild procedure:

1. Explicitly confirm whether this business flow allows **independent** reprocessing.
2. Create a separate projection/output or reset with a migration plan.
3. Never use a v2 handler scope for **payment/loyalty credit** when the action must occur strictly once.
4. Mark replay start/end boundaries and cutover points, checking ordering and versions.
5. Monitor duplicates/side effects before enabling live traffic.

**Changing `handler_name` changes the deduplication scope**—it is not a harmless logging tweak.

## 18. Monitoring, Reconciliation, and Security

### 18.1 Monitor RabbitMQ and PostgreSQL as two sources of truth

| Signal to monitor | Meaning | Response |
|---|---|---|
| `rabbitmq_work_ready` / `unacked` | Backlog of queued/in-flight deliveries. | Check DB locks, consumer lag, prefetch, retries. |
| `consumer_inbox_new_total` | New events actually applied in the DB. | Compare against publisher confirms and business ledger count. |
| `consumer_inbox_duplicate_total` | Deliveries detected as duplicates. | Expected to spike after broker failover/ACK loss; inspect root cause. |
| `consumer_inbox_collision_total` | Same ID, different content. | Alert integrity immediately; do not ACK as duplicate. |
| `consumer_db_commit_latency_seconds` | Transaction duration and lock waits. | Optimize SQL/indexes, shrink transaction scope, tune connection pool. |
| `postgres_unique_conflict_wait_seconds` | Contention when identical event IDs arrive concurrently. | Check producer retries and concurrent consumers. |
| `postgres_deadlock_total` / `serialization_failure_total` | Transaction concurrency anomalies. | Retry transactions, enforce lock ordering and proper isolation. |
| `consumer_commit_outcome_unknown_total` | JDBC timeout during COMMIT. | Reconcile inbox/ledger; do not blindly ACK. |
| `consumer_ack_failure_total` | ACK failed / channel closed. | Dedupe redeliveries, check channel/connection stability. |
| `consumer_quarantine_total{reason}` | Invalid payload/collision, not a general DB outage. | Investigate producer contract/permissions. |
| `inbox_rows_total` / `inbox_oldest_age` | Size and retention. | Controlled archiving/cleanup within the replay horizon. |
| `ledger_balance_discrepancy_total` | Audit does not match aggregate. | Halt automated redrives, investigate integrity. |
| `outbox_pending_age_seconds` | If external outbox is present, outbound backlog. | Check dispatcher capacity, provider health, idempotency window. |

These metric names are **application/dashboard naming suggestions**, not guarantees that RabbitMQ/PostgreSQL emit those exact names natively. Use supported Prometheus exporters, custom app metrics, and structured logs; do not put `eventId`/`accountId` into Prometheus labels due to high cardinality and privacy risks.

### 18.2 Distinguishing valid duplicates from producer bugs

A spike in `consumer_inbox_duplicate_total` after a connection reset can be a **normal consequence of at-least-once delivery**; what matters is that `points_ledger`/balance **do not increase with duplicates**.

Conversely, `consumer_inbox_collision_total > 0` proves the same scope + event ID was used for different payloads. Investigate producer ID generation, serialization/versioning, and event-sourcing semantics; do not simply bump retry counts and ignore it.

### 18.3 Reconciliation via SQL queries

Read-only examples:

```sql
-- Inbox has a marker but ledger entry is missing:
SELECT i.handler_name, i.event_id
FROM consumer_inbox i
LEFT JOIN points_ledger l
  ON l.handler_name = i.handler_name
 AND l.event_id = i.event_id
WHERE l.event_id IS NULL;

-- Ledger has a record but inbox marker is missing:
SELECT l.handler_name, l.event_id
FROM points_ledger l
LEFT JOIN consumer_inbox i
  ON i.handler_name = l.handler_name
 AND i.event_id = l.event_id
WHERE i.event_id IS NULL;

-- Total points per account from the ledger:
SELECT account_id, SUM(points) AS ledger_points
FROM points_ledger
GROUP BY account_id
ORDER BY account_id;
```

In the lab there is only one event type `points.awarded` and no point deductions, so `SUM(points)` can match `loyalty_points.total_points`. In production with bonus reversals, expirations, manual adjustments, migrations, or multiple sources, use **domain-defined reconciliation**; do not jump to a mismatch conclusion without accounting for valid entry types.

### 18.4 Security and privacy

- `eventId`, `accountId`, and payload hashes can still be sensitive metadata; log according to policy, access control, and retention rules.
- Runtime PostgreSQL accounts should only receive SELECT/INSERT/UPDATE on **the required tables**, not routine schema owner/admin privileges.
- Runtime RabbitMQ accounts should only get read access on the source and appropriate publish/exchange rights, not Management admin.
- When quarantining collision/malformed payloads, restrict body access to authorized investigators; never log tokens, PII, or passwords into logs or shared chat.
- If using an HMAC fingerprint to verify integrity across trust boundaries, manage keys/rotation; plain SHA-256 is **not** a producer authentication signature.
- For multi-tenant setups, validate tenant scope outside the message body and audit all manual redrives.
- Connect to PostgreSQL and RabbitMQ over TLS in production, manage secrets via a secret manager, and never commit hardcoded credentials in `application.yml` to Git.

## 19. Troubleshooting Matrix: Inbox Looks Right, Results Are Still Wrong?

| Symptom | Possible cause | How to fix |
|---|---|---|
| Points credited twice for the same event | Unique key lacks proper scope; marker inserted outside transaction; publish retry created a new ID. | PK `(handler,eventId)`, atomic transaction, stable event ID. |
| Both consumers see `SELECT not exists` and update | Check-then-insert race. | `INSERT ON CONFLICT` claim before business writes, DB unique index. |
| Inbox marker exists but ledger row is missing | Marker COMMITTED separately before business write; operator deleted ledger/transaction bug. | Single transaction and reconciliation; do not ACK on integrity mismatch. |
| Ledger has effect but inbox row is missing | Split transactions / premature cleanup. | Atomic write and sufficiently long dedupe retention. |
| DB timeout at COMMIT, consumer ACKed anyway | Guessed uncertain commit outcome. | Never ACK when UNKNOWN; let redelivery reconcile via PK. |
| DB COMMITTED yet message arrives again | Consumer ACK lost/crash. | Expected at-least-once; duplicate path ACKs without updating. |
| `redelivered=false` yet payload already processed | Publisher published a new message with the same event ID. | Dedupe by business ID, not the redelivered flag. |
| High inbox conflicts slow down the DB | Concurrent identical events waiting on unique lock, long transactions. | Shorten transaction duration, curb producer retry bursts, monitor locks. |
| Different event IDs on same account lose an update | App read-modify-write without locking/upsert. | Atomic `ON CONFLICT DO UPDATE`, optimistic locking where suitable. |
| Old event ID credited again after archival | Marker deleted before maximum redrive horizon. | Retention, durable audit keys, or archive lookup. |
| New handler fails to process the same event | Inbox keyed solely by eventId without handler scope. | Composite handler/consumerGroup + eventId. |
| New handler accidentally replays payments | Changed `handler_name`, treating all events as new. | Never replay business side effects if the domain forbids it. |
| Different hash for JSON with same business fields | Raw-byte hash differs due to whitespace/property order. | Canonicalization/fingerprint contract; do not remove collision audit. |
| Same hash yet conflicting semantics | Hash excludes contract/schema/context or event ID was reused. | Validate event type/version, tenant scope, semantic fingerprint. |
| Outbox sends 2 emails despite unique inbox | Outbound API sits outside DB transaction, dispatcher retried. | Stable external idempotency key, outbox claim/lease, reconciliation. |
| Outbox intent never dispatched | No worker/recovery, ACKed after handoff without monitoring outbox. | Monitor `PENDING/NEEDS_REVIEW`, dispatcher SLO. |
| Quarantine missing collision message | DLX missing exchange/binding/permissions; default at-most-once lost message. | Check topology, target availability, strategy. |
| `406 PRECONDITION_FAILED` on setup | Queue with same name already exists with different x-arguments. | New test vhost/prefix or migration; never purge production. |
| Spike in SQLSTATE `40001` / `40P01` | Serialization/deadlock under contention. | Retry the **entire** DB transaction (not a partial SQL fragment) with backoff. |
| PostgreSQL unique conflict timeout | Competing transaction with same event ID holds lock too long. | Set timeouts, commit promptly, avoid HTTP calls inside transactions. |
| Spring `@Transactional` fails to roll back | Self-invocation, wrong transaction manager, service bypassed proxy. | Integration tests, separate service bean, right DataSource/tx manager. |
| Spring listener ACKs even though DB did not commit | Listener ACKed before service transaction finished or unpersisted async work. | COMMIT before ACK, durable handoff if async. |
| Quorum delivery-limit routes message to DLQ with no inbox row | Repeated failures/crashes hit limit, prefetch/in-flight batch. | Version-aware retry config, DLQ, distinguish poison from infra outage. |
| System writes two DBs and inbox is only in one | No atomic transaction spanning two DBs. | Outbox/saga/compensation; avoid claiming global exactly-once. |
| Queue Ready=0 yet work remains unfinished | Message is Unacked, outbox pending, or falsely ACKed. | Check RabbitMQ Unacked and DB/outbox state. |

### 19.1 Investigation priority order

```mermaid
flowchart TD
    A["Duplicate / lost effect detected"] --> B{"Inbox marker?"}
    B -->|"No"| C{"Delivery un-ACKed?"}
    C -->|"Yes"| D["Check DB rollback/retry\nand DLQ"]
    C -->|"No"| E["Possible premature ACK\nor marker cleanup"]
    B -->|"Yes"| F{"Ledger / business effect?"}
    F -->|"Yes and correct"| G["Normal duplicate\nidempotent ACK"]
    F -->|"Missing/wrong"| H["Transaction boundary / corruption\nintegrity incident"]
    F -->|"External API outside DB"| I["Reconcile outbox/provider\nstable operationId"]
```

**Accountability rule:** when a single-DB transaction for marker/ledger/balance is correct and the broker redelivers, that is normal behavior requiring idempotency. If a marker committed while the ledger entry is missing, you cannot blame "RabbitMQ sent duplicates"; inspect atomicity, operations outside the transaction, or improper cleanup.

## 20. Production Deployment Checklist

### 20.1 Designing the idempotency contract

- [ ] Producer generates `eventId` **once per logical event** and preserves it across publishes/retries/redrives.
- [ ] AMQP message ID and eventId are clearly aligned; delivery tag is never used as identity.
- [ ] Handler/subscriber scope in the unique key is accurate; does not accidentally block other handlers.
- [ ] Schema/version/account/points validation happens before any business effect.
- [ ] Collision/fingerprint policy is enforced; no silent ACK if the same ID carries conflicting content.
- [ ] Producers have a mechanism not to mint a new event ID for the same external operation on timeout.
- [ ] Multi-tenant event ID namespaces are authenticated via trusted identity/routing.

### 20.2 Atomic database transactions

- [ ] `consumer_inbox` has the right PK/unique constraint; does not rely on check-then-insert.
- [ ] Inbox insert + ledger + aggregate update occur in the **same transaction**.
- [ ] Marker rolls back when any business write fails.
- [ ] PostgreSQL isolation/lock ordering/timeouts and SQLSTATE retries have been evaluated.
- [ ] No transactions are held open across HTTP/email/payment calls or multi-minute waits.
- [ ] DB commit outcome UNKNOWN → reconcile via unique key and effect, never ACK by guessing.
- [ ] Concurrent unique conflict contention between two consumers is covered by integration tests.
- [ ] Transaction tracing/metrics expose lock waits and database pool saturation.

### 20.3 RabbitMQ acknowledgements and failure routing

- [ ] Publisher confirms/mandatory returns are used for outbound publishing where appropriate.
- [ ] Consumer manual ACK occurs **after commit or durable handoff**; never ACK before business effect.
- [ ] Broker redelivery after connection/channel crash has been tested.
- [ ] Duplicate with matching hash/meaning → ACK new delivery without re-updating business state.
- [ ] Permanent invalid/collision → quarantine with DLX exchange + target binding + monitoring.
- [ ] Transient DB errors use bounded retry/backoff/circuit breakers, not infinite hot NACK loops.
- [ ] Queue type/version (classic/quorum) and delivery limit/DLX reliability have been verified.
- [ ] Design never assumes RabbitMQ ACK + PostgreSQL COMMIT form one atomic transaction.

### 20.4 Lifecycle and operations

- [ ] Inbox retention exceeds the maximum redrive/replay horizon of the entire pipeline.
- [ ] Archival/partitioning does not break the protected uniqueness scope.
- [ ] Domain-aligned reconciliation runs across inbox/ledger/aggregate.
- [ ] Alerts exist for event ID collisions, missing ledger rows, unacked age, and DB commit timeouts.
- [ ] Quarantine reads/replays are guarded by RBAC and audited.
- [ ] External side effects have outbox/operationId/idempotency/reconciliation as needed.
- [ ] Schema upgrades/handler rebuilds have migration plans that do not replay financial effects.
- [ ] Database HA/backup/restore cannot lose inbox markers while preserving business effects.
- [ ] Stress-tested under multiple consumers, broker failover, DB failover, ACK loss, and retry storms.
- [ ] TLS/secrets management, least privilege, log sanitization, and proper retention are in place.

## 21. Practice Exercises

### Exercise A — One event delivered twice

Using the Java lab:

1. Run `setup` on your test database/vhost.
2. Publish `evt-lab-A1` for `acct-A` +100; run `receive-once`.
3. Publish the **exact same** `evt-lab-A1` again; run `receive-once`.
4. Inspect `consumer_inbox`, `points_ledger`, and `loyalty_points`.
5. Record the event ID, hash, and `new business effect=true/false` log lines.

**PASS:** points only increase by +100, and inbox and ledger each contain one row for the event ID.

### Exercise B — Same event ID, different payload

1. Following Exercise A, publish `evt-lab-A1` for `acct-A` with points=500.
2. Receive the message; verify `EVENT_ID_COLLISION`.
3. Check the DLQ and `x-death.reason`.
4. Explain why this event must **not** be treated as a valid duplicate.
5. Propose an incident investigation: producer code, ID generation, audit, and redrive approval.

**PASS:** aggregate does not increase by +500 and the message is quarantined rather than retried indefinitely.

### Exercise C — Rolling back inbox and business write together

1. Publish `evt-lab-rollback-001` for `acct-A` +50.
2. Run `receive-fail-before-commit`.
3. Run SQL `SELECT` to verify no marker/ledger exists for that event.
4. Run `receive-once` after removing the simulated failure.
5. Verify points only increase by 50 once with one committed inbox marker.

**PASS:** no "processed marker with missing business effect" remains after rollback.

### Exercise D — Crash after COMMIT before ACK

1. Publish `evt-lab-crash-001` +25.
2. Run `receive-hold-after-commit` in an interactive terminal.
3. After seeing `COMMIT OK`, press Ctrl+C before ACK.
4. Wait for the broker to redeliver and run `receive-once`.
5. Explain why the record already exists when RabbitMQ redelivers the message.
6. Prove the aggregate only increased once.

**PASS:** the second processing is deduped, `new business effect=false`.

### Exercise E — Concurrent consumers

Use two processes calling `receive-once` on two copies of `eventId=E2` (publisher sends twice) or build a multi-worker integration test:

1. Observe two transactions concurrently attempting `INSERT ON CONFLICT`.
2. Confirm one succeeds on INSERT while the other hits a conflict.
3. Let the first worker roll back and confirm the second worker can process it.
4. Measure unique index conflict waits, DB commit latency, and ledger row count.
5. Explain why `exists()` then `insert` is prone to races.

**PASS:** exactly one effect committed for `(handler,E2)` under concurrency; no process-local mutex is relied upon as the sole guard.

### Exercise F — Two valid handlers

The same E3 is routed to queues for `loyalty-points-v1` and `analytics-projection-v1`.

- If uniqueness were on `event_id` alone, what bug would happen?
- What should the composite key contain?
- Distinguish two valid business handlers from duplicates within the same handler.
- When rebuilding analytics v2, can you change handler scope? Why can't you apply the same trick to payment/loyalty credits?

**PASS:** ability to scope idempotency keys by handler/subscriber and domain side effect.

### Exercise G — Retention and partitioning

A producer can replay its outbox after 14 days; DLQs can be redriven within 90 days; legal audits require ledger records for 2 years.

1. Choose a justified minimum inbox retention window.
2. Explain why inbox TTL=7 days is dangerous.
3. If partitioning by `processed_at`, how do you preserve global `(handler,eventId)` uniqueness?
4. Once markers are archived, what prevents duplicates before crediting points?
5. Write a migration/cleanup plan that avoids purging tables during peak traffic.

**PASS:** dedupe evidence is preserved across the entire possible replay window; uniqueness remains enforced.

### Exercise H — Non-atomic external API

A consumer receives an event requiring points to be sent to a partner API with side effects.

- Design inbox + outbox within one transaction.
- Choose operationId and idempotency key.
- If the provider processes the request but the response is lost, what must happen?
- At which step do you ACK RabbitMQ?
- Why can't you claim system-wide exactly-once just because an inbox exists?

**PASS:** ACK after durable handoff, dispatcher retries/reconciles idempotently, provider-specific contracts are verified.

### Exercise I — Debugging Spring `@Transactional`

A listener invokes `this.applyOnce()` on a `@Transactional` method in the same class, then ACKs. Under testing, an inbox marker exists but the aggregate failed to increment when an exception occurred.

Requirements:

1. Identify how `self-invocation` can bypass the Spring proxy.
2. Refactor into a separate Spring-managed service bean.
3. Verify both inbox and business writes share the same transaction manager/database.
4. Write an integration test injecting a fault between marker insert and balance UPSERT.
5. Confirm ACK never executes before service COMMIT.

**PASS:** the transaction boundary actually operates via the proxy, not just via an annotation.

### Test report template

```text
Date/time / environment:
RabbitMQ version / vhost / queue name / type:
PostgreSQL version / isolation / schema:
Handler scope and eventId:
Message ID / payload fingerprint:
Publisher confirm ACK/NACK/UNKNOWN:
Consumer delivery tag / redelivered:
Inbox row before / after:
Ledger row before / after:
Account balance before / after:
DB BEGIN / COMMIT / ROLLBACK / UNKNOWN:
Consumer ACK/NACK/reject:
Quarantine x-death reason:
Parallel consumers? transaction wait:
Outbox pending/done (if any):
Inbox retention and replay horizon:
UI/CLI/PostgreSQL/log evidence:
PASS/FAIL, root cause, and next action:
```

## 22. Knowledge Self-Check

1. Why can RabbitMQ still redeliver even after PostgreSQL has COMMITTED?
2. Does a publisher confirm ACK prove that the consumer COMMITTED?
3. Does consumer `basicAck` participate in the PostgreSQL transaction?
4. What problem does an inbox table solve?
5. Why must `eventId` remain stable across publisher retries?
6. Why not use `deliveryTag` as a unique key?
7. Does `redelivered=false` guarantee an event is new from a business standpoint?
8. What does `PRIMARY KEY(handler_name,event_id)` protect against?
9. When do you need to add `tenant_id` to the key scope?
10. Why can uniqueness on `event_id` alone block a second handler?
11. Why is `SELECT EXISTS` followed by `INSERT` insufficient under concurrency?
12. What does `INSERT ON CONFLICT DO NOTHING RETURNING` distinguish?
13. If two transactions insert the same PK, how does PostgreSQL handle the conflict?
14. If transaction A rolls back, can transaction B insert the same event?
15. Why must the marker and business update share the same transaction?
16. What should happen when an error occurs after marker insert and before COMMIT?
17. If the DB commits successfully but ACK is lost, how does the next delivery get handled?
18. Why can raw JSON hashes differ even when business meanings are identical?
19. If the event ID matches but the payload differs, is it safe to ACK as a duplicate?
20. Why keep `points_ledger` in addition to the inbox?
21. Updating `loyalty_points` via UPSERT prevents what race condition?
22. Does an inbox guarantee event E1 runs before E2?
23. When JDBC `commit()` times out, can you assume a guaranteed rollback?
24. When DB COMMIT outcome is UNKNOWN, what is the safe path?
25. When is Spring `@Transactional` bypassed?
26. Should the listener ACK before or after the transactional service returns successfully?
27. Is Spring `AcknowledgeMode.AUTO` equivalent to Java Client `autoAck=true`?
28. Why are external HTTP timeouts not solved by an inbox alone?
29. How does a publisher outbox differ from a consumer inbox?
30. Should an external API's operationId change on each retry?
31. Which replay windows must inbox retention be sized against?
32. What happens if inbox markers are deleted too early?
33. How can time-based PostgreSQL partitioning break global uniqueness?
34. Is a spike in inbox duplicate metrics after a broker restart always a bug?
35. Which metric indicates an event ID collision?
36. Does quarantining a collision message prove the DLX successfully delivered it?
37. When multiple consumers receive duplicates, how do locks/unique indexes help?
38. Why shouldn't a DB transaction be kept open while calling a slow HTTP API?
39. When rebuilding analytics-v2, can you use a new handler scope?
40. Can a new handler scope be used to re-credit old payment rewards?
41. If source queue Ready=0, is that proof that all business work is complete?
42. How can a consumer with a valid inbox still send duplicate emails?
43. Why is a secondary unique constraint on the ledger helpful?
44. How should a `MISSING_BUSINESS_LEDGER` error be interpreted?
45. What is the most important takeaway of the `INSERT inbox → business writes → COMMIT → ACK` pattern?

**Suggested answers:** (1) ACK did not reach the broker / crash. (2) No. (3) No. (4) Prevents duplicate business side effects under at-least-once delivery. (5) To dedupe the same logical event. (6) Tags are channel-scoped. (7) No, the producer may publish a fresh duplicate. (8) One effect per handler-event when transactions are properly scoped. (9) When the event ID namespace is only unique per authenticated tenant. (10) Two legitimate handlers share the same event. (11) Check-then-insert race. (12) New insert vs. conflict. (13) Arbitrates unique conflicts; competing transactions can wait for COMMIT/ROLLBACK. (14) Yes. (15) Avoids marker-only commits. (16) Roll back both and retry. (17) Hash/ledger match → ACK without re-applying. (18) Raw bytes differ due to whitespace/field order. (19) No, investigate collision. (20) Audit/reconciliation of business effects. (21) Lost updates across different events on the same account. (22) No, separate ordering/sequencing is needed. (23) No, outcome is UNKNOWN. (24) Reconcile via key/ledger and idempotent redelivery. (25) Self-invocation, wrong manager, or unproxied bean calls. (26) After COMMIT. (27) No, Spring AUTO lets the container settle after the listener succeeds. (28) External side effect outside transaction, unknown outcome. (29) Inbound dedupe vs. outbound durable delivery. (30) No, stable per logical operation. (31) Broker redelivery, DLQ redrive, outbox retry/DR/replay. (32) Old events get reprocessed. (33) Unique keys on partitioned tables must include partition keys; may fail to enforce global handler/event uniqueness. (34) No, often normal if business work dedupes. (35) `consumer_inbox_collision_total`. (36) No, monitor the DLX target. (37) One transaction claims it while the other hits conflict/waits. (38) Lock/connection exhaustion and non-atomic HTTP. (39) Yes, if projection business logic allows independent rebuilds. (40) Never arbitrarily. (41) No; Unacked, outbox, or premature ACK may still exist. (42) Calling external APIs before commit, or retrying without idempotency/outbox. (43) Defense-in-depth and reconciliation. (44) Integrity inconsistency; do not ACK as a harmless duplicate. (45) Atomic marker + effect, ACK after COMMIT.

## 23. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — differences between producer confirms and consumer ACKs, redelivery/requeue, delivery tags.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — failures, publisher confirms, and consumer acknowledgements.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues) — queue types, message ordering, redelivery, queue properties.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — reject requeue=false, DLX policy/x-arguments, failure modes, and quarantine.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — delivery limits, at-least-once dead-lettering, version-dependent semantics.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — queue declaration, manual ACK, basic.get, and connection handling.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — listener containers, ACK modes, RabbitTemplate, and exception handling.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — proxy-based `@Transactional`, transaction managers, and rollbacks.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — atomic conflict handling, `DO NOTHING`, `RETURNING`.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) — atomic COMMIT/ROLLBACK.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — concurrency, visibility, and serialization.
- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) — unique constraints and primary keys.
- [PostgreSQL — Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html) — uniqueness constraints on partitioned tables.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — transactional dedupe in consumers.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — durable outbound messaging/external operations after DB commit.

> **Remember:** **An inbox does not stop RabbitMQ from sending duplicates; an inbox stops one handler from applying the same business effect multiple times.** Use `PRIMARY KEY(handler_name,event_id)` (or an appropriate scope), **`INSERT ... ON CONFLICT` inside the same transaction as the business ledger/aggregate**, roll back both on failure, and **only ACK RabbitMQ after DB COMMIT**. Crashes or lost ACKs after COMMIT can still cause redeliveries, but subsequent transactions detect the committed marker and avoid repeating side effects. For HTTP/APIs outside the database, add an **outbox, stable idempotency keys, and reconciliation** — never promise exactly-once based solely on an inbox.
