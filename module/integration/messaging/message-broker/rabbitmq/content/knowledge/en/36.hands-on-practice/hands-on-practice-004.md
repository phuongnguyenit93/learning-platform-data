# Experimenting with Connection Loss Around Publisher Confirms and Consumer ACKs

## 1. Context, Objectives, and Outcomes to Prove

This lesson belongs to the **Comprehensive Hands-On Practice** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. The module aims at building asynchronous messaging systems with RabbitMQ: understanding exchanges, queues, bindings, and routing; integrating via the Java Client or Spring AMQP; and applying publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, backpressure, security, and cluster operations.

**Scenario:** Service `orders-api` creates order E-101 in the database and publishes `orders.created` to RabbitMQ. `orders-worker` receives the message, records processed state in the database, and sends a consumer ACK. The network can drop at any moment:

1. The publisher writes AMQP frames but does not yet know whether the broker received the message.
2. The broker persisted the message and sent a confirm, yet the confirm never reached the publisher.
3. The consumer received the message and committed the database, yet the ACK never reached the broker.
4. The broker received the ACK, while the client hits a TCP failure and cannot tell whether the ACK was applied.

The takeaway is not "just retry and it works," but proving the limits of protocol signals and building an **at-least-once + idempotent effects** system.

### 1.1. Learning Outcomes

By the end of this lesson, you will be able to:

1. Distinguish publisher confirm `ack`, `nack`, `basic.return`, and the `UNKNOWN` state on connection loss.
2. Understand why publisher confirm **does not confirm** consumer business processing.
3. Distinguish consumer ACK, NACK/requeue, channel closure, and redelivery; never confuse a delivery tag with a business event ID.
4. Stand up RabbitMQ, Toxiproxy, and a test database; inject bounded faults **independently** on the publisher or consumer path.
5. Deliberately construct the window where **the broker received the message, yet the publisher did not receive confirm**.
6. Deliberately construct the window where **the DB committed, yet the consumer ACK was not sent/did not reach the broker**.
7. Design a transactional outbox on the producer side and an inbox/idempotency ledger on the consumer side.
8. Build a fault-injection matrix with explicit checkpoints and assertions **on unique event IDs**, without demanding deterministic outcomes for inherently non-deterministic events.
9. Implement Java Client and Spring AMQP examples with proper confirm/return/ACK semantics.
10. Measure recovery time, backlog, duplicates, poison retries, DLQ, and acceptance criteria.
11. Distinguish a single-node lab from a three-member quorum queue; never infer HA from one RabbitMQ container.
12. Write deployment and rollback runbooks for TCP resets and rolling deployments.

### 1.2. Core Thesis

> **Not receiving a publisher confirm does not prove the publish failed. Failing to send a consumer ACK does not prove the DB transaction failed. You need a stable business ID, a replayable event source, and idempotent processing.**

The term "exactly once" must be scoped accurately: AMQP 0-9-1 does not provide an atomic transaction spanning **producer database → broker → consumer database**. A system can achieve **effectively-once business side effects** using a transactional outbox, a consumer inbox, and unique constraints, even when message transport permits duplicates.

### 1.3. Versions and Boundaries

- Lab protocol: **AMQP 0-9-1**, with RabbitMQ **4.4** as reference baseline.
- Java Client: `ConnectionFactory`, `Channel`, `ConfirmListener`, `DeliverCallback` APIs.
- Spring AMQP: `RabbitTemplate`, correlated confirms/returns, `@RabbitListener` with `MANUAL` or `AUTO`.
- Toxiproxy HTTP API: controls TCP ports and per-proxy delay/drop/disable.
- Database: **lab** PostgreSQL, containing no real customer data.
- Single-node RabbitMQ suffices to study ambiguity and requeueing; quorum/leader failover requires **a cluster of at least three nodes with real member placement**.
- Never run fault injection against production or shared brokers; never delete PVCs/queues or restart production brokers.

## 2. Two Independent Confirmation Paths, One Data Problem

### 2.1. Overall Flow

```mermaid
flowchart LR
    API["Orders API"] --> DB1["Orders DB + Outbox"]
    DB1 --> PUB["Outbox publisher"]
    PUB -->|"basic.publish"| EX["Exchange orders.events"]
    EX -->|"orders.created"| Q["Queue orders.work"]
    Q -->|"basic.deliver"| CON["Orders consumer"]
    CON --> DB2["Orders DB + Inbox"]
    Q -.->|"publisher confirm"| PUB
    CON -.->|"basic.ack after DB commit"| Q
    Q -.->|"requeue / DLX"| DLQ["orders.dlq"]
```

Two distinct signals travel across two separate connections:

- **Publisher confirm:** the broker sends `basic.ack`/`basic.nack` to the publisher on a channel with `confirm.select` enabled. This answers how far the broker accepted responsibility for the publish.
- **Consumer ACK:** the consumer sends `basic.ack(deliveryTag)` to the broker on the exact channel that received the delivery, indicating the consumer no longer needs the broker to redeliver that delivery.

Both use AMQP `basic.ack`, yet **direction, sequence numbers, and responsibilities differ**. Publisher confirm ACK does not imply a consumer DB commit; consumer ACK gives no signal to the publisher.

### 2.2. Publisher Outcome Matrix

| Observed outcome | Safe interpretation | Action |
| --- | --- | --- |
| `confirm ack`, routable to required queue | Broker accepted the publish per queue semantics; with persistent messages/durable queues, matching durability conditions apply | Record confirmed evidence; **do not** treat as consumer-processed |
| `confirm nack` from broker | Broker did not accept responsibility for the publish | Retry per policy, keeping eventId |
| `basic.return` with `mandatory=true` and `NO_ROUTE` | Message reached no queue; **may still accompany confirm ack** | Fix binding/routing; do not mark delivered |
| Channel/connection closes before confirm | **UNKNOWN**: publish may or may not have been persisted | Reconcile/retry under control; accept duplicates |
| Publisher's `basicPublish` returns normally | Only proves frames were written to the client/socket path | **Never** treat as proof of broker persistence |
| Publish during/after auto-recovery while recovering | May throw exception; Java Client does not buffer outbound messages | Outbox manages retries after recovery |

**Important:** `mandatory=true` does not replace confirm mode. `mandatory` asks the broker to **return** unroutable messages; publisher confirm may still ACK a **returned** message because the exchange confirmed it finished routing with no matching queue. To confirm "routed," check **both return and confirm**.

### 2.3. Consumer Outcome Matrix

| Milestone | What the broker knows | What the app knows | If connection drops immediately after |
| --- | --- | --- | --- |
| `basic.deliver` just sent | Outstanding delivery exists under manual ack | Client may not have parsed the frame yet | Redelivery may occur |
| Consumer starts DB transaction | No proof processing finished | In progress | Broker requeues if channel closes |
| DB commit succeeded | Broker does **not yet** know DB committed | DB knows eventId committed | Redelivery; consumer must skip duplicate |
| Consumer sends `basicAck(tag,false)` | May or may not have received the method | No consumer-side ACK-of-ACK | Outcome **uncertain** if TCP drops |
| Broker processed ACK | Delivery is no longer outstanding | Client may not distinguish over TCP error | No redelivery for that delivery, barring another duplicate publish |

RabbitMQ automatically **requeues unACKed deliveries** when the consumer channel/connection closes. It does not know whether the DB committed. `redelivered=true` hints the broker delivered the message earlier, not whether the DB processed it.

### 2.4. Timeline of the Two Ambiguity Windows

```mermaid
sequenceDiagram
    participant P as Publisher
    participant MQ as RabbitMQ
    participant C as Consumer
    participant DB as Application DB
    P->>MQ: basic.publish(E-101)
    MQ->>MQ: Accept/persist E-101
    MQ--xP: publisher confirm lost on TCP link
    Note over P: UNKNOWN, must retain outbox E-101
    MQ->>C: basic.deliver(E-101, tag=15)
    C->>DB: Commit eventId E-101 + business effects
    DB-->>C: COMMITTED
    C--xMQ: basic.ack(tag=15) lost/disconnect
    MQ->>MQ: Requeue outstanding delivery
    MQ->>C: Redeliver E-101 with new tag
    C->>DB: Event E-101 already committed -> skip duplicate
    C->>MQ: ACK new delivery tag
```

This diagram illustrates what can happen, **not a rigid ordering** guaranteed on every fault injection. Exact outcomes of a TCP drop depend on when the broker receives frames, socket flushes, client callbacks, and reconnects.

## 3. Success Criteria and Safety Principles

### 3.1. Invariants to Uphold

Let `S` be the set of all event IDs **committed to the outbox**, and `A` be the event IDs whose business side effects completed in the consumer DB.

- **I1 — Never lose source events:** once committed to DB/outbox, an event remains in the outbox/journal until a valid recovery path completes.
- **I2 — No double side effects:** each business `eventId` produces at most one committed side-effect transaction, regardless of delivery attempts.
- **I3 — Events eventually settle:** once broker/network recover, given sufficient retry policy and valid events, every in-scope event progresses to processed or an owned terminal state (e.g., DLQ).
- **I4 — Never conflate confirms:** `RETURN + ACK` must never be treated as routed.
- **I5 — Unknowns must be tracked:** never drop a record simply because a callback has not arrived; retries must reuse the same `eventId`.
- **I6 — Never ACK early:** the consumer ACKs only after transaction commit; if the transaction fails, never ACK as success.
- **I7 — Never ACK on the wrong channel:** a delivery tag is valid only on the channel that received the delivery, never across recovery generations.
- **I8 — Evidence-backed conclusions:** base conclusions on event IDs, database commits, confirm/return logs, and queue state, never just `Ready=0`.

### 3.2. Immediate Stop Conditions

- Fault injection affects production or shared RabbitMQ/database endpoints.
- The lab uses real customer data or PII.
- Event counts exceed budget, or DB/outbox/queue disk nears capacity.
- A real queue outside test scope loses quorum.
- Producer retry storm, infinite consumer hot requeue, or unexpected DLQ spike.
- Test risks sending real emails, charging cards, transferring funds, or triggering external side effects.
- Unable to identify the source event journal or clean up the lab safely.

**Cleanup:** run `docker compose down -v` strictly inside a lab directory whose volumes are confirmed to belong to the lab. Never run volume-deletion commands in workspace/prod contexts.

### 3.3. Measurement Reporting Template

| Metric | Definition | Source |
| --- | --- | --- |
| `outbox_total` | Total unique events committed at producer DB | SQL `outbox_events` |
| `confirm_acks` | Publisher received broker ACK | Confirm callback |
| `confirm_nacks` | Broker/framework reported NACK; distinguish causes | Confirm callback/connection logs |
| `returns_NO_ROUTE` | Messages returned because unroutable | Return callback |
| `publish_unknown` | Publish attempted without reliable broker confirm before disconnect/deadline | Outbox state |
| `deliveries_total` | Total deliveries received by consumer, including redeliveries | Consumer logs |
| `unique_commits` | Count of distinct business event IDs actually committed | SQL `processed_events` |
| `duplicate_skips` | Delivery attempts deduplicated | Consumer code/metrics |
| `acked_deliveries` | ACK methods sent; **does not prove broker receipt** | Client logs |
| `messages_ready`/`messages_unacknowledged` | Queue waiting/in-flight counts | RabbitMQ monitoring |
| `recovery_elapsed_ms` | Elapsed time from faults cleared to business processing caught up | GameDay measurements |

Do not put raw `eventId` values into Prometheus labels (high cardinality). For specific events, use structured logs with appropriate access controls.

## 4. Lab Architecture with Two Independent Proxy Paths

### 4.1. Why Two AMQP Proxies?

```mermaid
flowchart LR
    P["Java/Spring Publisher"] -->|"localhost:8666"| PP["Toxiproxy proxy pub"]
    PP -->|"rabbitmq:5672"| R["RabbitMQ (Docker network)"]
    C["Java/Spring Consumer"] -->|"localhost:8667"| PC["Toxiproxy proxy con"]
    PC -->|"rabbitmq:5672"| R
    A["Fault controller"] -.->|"HTTP 8474"| PP
    A -.->|"HTTP 8474"| PC
    R --> DB["PostgreSQL lab"]
```

- Cutting **pub** without severing **con** proves the broker received the message even though the publisher never received confirm.
- Cutting **con** after DB commit without affecting the publisher enables observing redelivery.
- If both clients share one connection or one proxy, causes become entangled and tests may fail to isolate the exact failure window.
- Every AMQP client in tests must go through its proxy (never bypass via `localhost:5672`).

### 4.2. Docker Compose Template for **Lab-Only** Environments

Save the example below as `compose.yaml` in a **personal lab directory** when practicing; the lesson itself does not create that file for you.

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.4-management
    hostname: rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: lab-only-password
      RABBITMQ_DEFAULT_VHOST: /lab
    ports:
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitlab-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 20

  toxiproxy:
    image: ghcr.io/shopify/toxiproxy:2.12.0
    ports:
      - "127.0.0.1:8474:8474"
      - "127.0.0.1:8666:8666"
      - "127.0.0.1:8667:8667"
    depends_on:
      - rabbitmq

  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-password
      POSTGRES_DB: orders_lab
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - pg-lab-data:/var/lib/postgresql/data

volumes:
  rabbitlab-data:
  pg-lab-data:
```

**Notes:** Image tags illustrate a release family; pin supported patch versions/digests in CI. Passwords here are **local dummy values**; never copy them into shared environments. Never expose Toxiproxy's HTTP control API to the Internet or shared networks; anyone reaching it can toggle lab connections.

### 4.3. Starting the Lab

```bash
docker compose up -d
docker compose ps

# Check only the localhost-bound lab HTTP API:
curl.exe --fail http://127.0.0.1:8474/version
```

On Windows PowerShell, `curl.exe` invokes the real curl binary; `curl` may be an alias for `Invoke-WebRequest`. On Linux/macOS, substitute `curl` for `curl.exe`. These commands are examples run **by the learner in the lab**, not changes to the module workspace.

### 4.4. Creating Two Proxies via the Toxiproxy HTTP API

```bash
curl.exe -sS -X POST http://127.0.0.1:8474/proxies \
  -H "Content-Type: application/json" \
  -d '{"name":"pub","listen":"0.0.0.0:8666","upstream":"rabbitmq:5672"}'

curl.exe -sS -X POST http://127.0.0.1:8474/proxies \
  -H "Content-Type: application/json" \
  -d '{"name":"con","listen":"0.0.0.0:8667","upstream":"rabbitmq:5672"}'

curl.exe -sS http://127.0.0.1:8474/proxies
```

**Shell note:** the block above uses Bash line continuations. In **Windows PowerShell**, place each `curl.exe` command on **one line** (PowerShell does not use `\` for line continuation), or use `Invoke-RestMethod -Method Post -ContentType application/json -Body (...)` with properly quoted JSON. Do not use the `curl` alias without verifying command resolution.

From clients running on the host:

- Producer AMQP endpoint: `127.0.0.1:8666`.
- Consumer AMQP endpoint: `127.0.0.1:8667`.
- Management: `http://127.0.0.1:15672` (lab user/pass).
- PostgreSQL: `127.0.0.1:5432`.

If clients also run inside the Docker network, use appropriate service names/ports, **never** `127.0.0.1` of another container.

### 4.5. Toggling a Single Link via PATCH

```bash
# Cut publisher link; existing connections may be closed:
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/pub \
  -H "Content-Type: application/json" -d '{"enabled":false}'

# Restore publisher link:
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/pub \
  -H "Content-Type: application/json" -d '{"enabled":true}'

# Same for consumer:
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/con \
  -H "Content-Type: application/json" -d '{"enabled":false}'

curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/con \
  -H "Content-Type: application/json" -d '{"enabled":true}'
```

Toxiproxy ≥2.6 supports `PATCH` for updating proxies (POST updates remain supported but deprecated). Setting `enabled=false` closes active connections; that injects a **client↔proxy** network drop without restarting RabbitMQ. Multi-line `curl.exe` invocations will fail if pasted verbatim into PowerShell; put each on one line as noted above.

### 4.6. Injecting One-Way Latency (Useful for Confirm Experiments)

Add the toxic **only after the AMQP connection handshake completes**:

```bash
# Delay broker -> publisher by 60 seconds:
curl.exe -sS -X POST http://127.0.0.1:8474/proxies/pub/toxics \
  -H "Content-Type: application/json" \
  -d '{"name":"delay_confirms","type":"latency","stream":"downstream","toxicity":1.0,"attributes":{"latency":60000,"jitter":0}}'

# When clearing the fault:
curl.exe -sS -X DELETE \
  http://127.0.0.1:8474/proxies/pub/toxics/delay_confirms
```

- `downstream` means RabbitMQ/server toward publisher/client.
- Latency toxics do not distinguish confirm frames from heartbeats or other AMQP frames; they can trigger side effects and connection timeouts.
- Cut the proxy after a few seconds and maintain independent observation via the consumer link.
- **Do not** make deterministic assertions on confirm arrival timing; assert on business event IDs.

### 4.7. Cleaning Up the Environment

```bash
# Before running, verify you are in the LAB compose directory.
docker compose down

# ONLY when you want to wipe all LAB RabbitMQ/PostgreSQL data:
# docker compose down -v
```

Do not run `docker compose down -v` while you still need to inspect event states; it deletes lab database and RabbitMQ volumes, destroying evidence.

## 5. Experiment Topology, Message Properties, and Source Records

### 5.1. Standard Topology

```text
Vhost:         /lab
Exchange:      lab.orders.events (direct, durable)
Routing key:   orders.created
Queue:         lab.orders.work (durable, classic for 1-node lab)
DLX:           lab.orders.dlx (direct)
DLQ:           lab.orders.dlq (durable)
DLX key:       orders.failed

Publisher:
  delivery_mode = 2 (persistent)
  messageId = eventId
  headers: eventType, schemaVersion

Consumer:
  autoAck = false
  prefetch = 10 or smaller during injection
  ACK after PostgreSQL COMMIT
```

When testing quorum queues, create `x-queue-type=quorum` on a dedicated three-node cluster and verify three-member majority; **never** assume a single-node quorum queue survives node failure.

### 5.2. Declaring Topology via the Java Client

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import java.util.Map;

static void declareLabTopology(Channel channel) throws Exception {
    channel.exchangeDeclare("lab.orders.events", BuiltinExchangeType.DIRECT, true);
    channel.exchangeDeclare("lab.orders.dlx", BuiltinExchangeType.DIRECT, true);

    channel.queueDeclare(
        "lab.orders.dlq", true, false, false, null);
    channel.queueBind(
        "lab.orders.dlq", "lab.orders.dlx", "orders.failed");

    channel.queueDeclare(
        "lab.orders.work", true, false, false,
        Map.of(
            "x-dead-letter-exchange", "lab.orders.dlx",
            "x-dead-letter-routing-key", "orders.failed"
        ));
    channel.queueBind(
        "lab.orders.work", "lab.orders.events", "orders.created");
}
```

This is a **method inside a lab Java class**, not a standalone file. If a queue was previously declared with a different type/arguments, redeclaring may throw `PRECONDITION_FAILED`; use a clean vhost or new queue name in the lab rather than deleting queues with real data.

### 5.3. PostgreSQL Schema

```sql
-- Run ONLY against database orders_lab, never a production DB.
CREATE TABLE IF NOT EXISTS outbox_events (
    event_id       VARCHAR(80) PRIMARY KEY,
    payload_json   JSONB NOT NULL,
    state          VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempt_count  INTEGER NOT NULL DEFAULT 0,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS processed_events (
    event_id       VARCHAR(80) PRIMARY KEY,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS business_effects (
    event_id       VARCHAR(80) PRIMARY KEY,
    order_id       VARCHAR(80) NOT NULL,
    effect_type    VARCHAR(40) NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

**Transaction rules:**

- The producer writes the event to `outbox_events` **in the same DB transaction** as creating the source order/event (the lab may simplify by creating only the outbox row).
- The consumer writes `processed_events` and `business_effects` in the **same DB transaction**.
- If `processed_events.event_id` already exists, **do not** execute the side effect again, though you may ACK the new delivery after safe checks.
- `outbox_events.state` is not just a "broker ACK" boolean: track `PENDING/IN_FLIGHT/CONFIRMED/UNKNOWN/RETURNED` along with retry/reconciliation deadlines.
- Do not delete outbox rows immediately on confirm if business DR requires replay within a retention window; define retention/archival and independent event sourcing.

### 5.4. Seed Events and Invariant

```sql
INSERT INTO outbox_events (event_id, payload_json)
VALUES
  ('E-101', '{"eventId":"E-101","orderId":"O-101","type":"OrderCreated"}'),
  ('E-102', '{"eventId":"E-102","orderId":"O-102","type":"OrderCreated"}'),
  ('E-103', '{"eventId":"E-103","orderId":"O-103","type":"OrderCreated"}')
ON CONFLICT (event_id) DO NOTHING;

SELECT state, COUNT(*) FROM outbox_events GROUP BY state;
SELECT COUNT(*) AS unique_processed FROM processed_events;
SELECT COUNT(*) AS business_effects FROM business_effects;
```

**Expected:** before running the publisher and consumer, outbox holds three rows while processed/effects are 0. After successful processing (regardless of retry count), both `processed_events` and `business_effects` contain **exactly three unique event IDs**.

## 6. Modeling Publish and Settlement States Properly

### 6.1. Publisher State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: event + outbox commit
    PENDING --> IN_FLIGHT: publish attempt started
    IN_FLIGHT --> CONFIRMED: broker ack + routed
    IN_FLIGHT --> RETURNED: basic.return unroutable
    IN_FLIGHT --> NEGATIVE: broker nack
    IN_FLIGHT --> UNKNOWN: disconnect / confirm timeout / client recovery
    UNKNOWN --> IN_FLIGHT: retry same eventId after backoff
    NEGATIVE --> IN_FLIGHT: policy retry
    RETURNED --> PENDING: topology fixed / explicit replay
    CONFIRMED --> [*]: archive/retention per business DR
```

This is a logical state machine; the SQL implementation must support transactional retries, row locking/leasing, and crash recovery. The `CONFIRMED` state requires **no return** for publishes requiring routing. A timeout without a confirm is **not a broker NACK**.

### 6.2. Consumer State Machine

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: basic.deliver
    RECEIVED --> PROCESSING: begin transaction
    PROCESSING --> COMMITTED: DB business + inbox commit
    PROCESSING --> FAILED: rollback
    COMMITTED --> ACK_SENT: basicAck(deliveryTag,false)
    COMMITTED --> CONNECTION_LOST: TCP closed before ACK
    ACK_SENT --> [*]: broker settles if ACK reached
    ACK_SENT --> CONNECTION_LOST: no consumer-side ack-of-ack
    CONNECTION_LOST --> REDELIVERED: broker requeues if outstanding
    REDELIVERED --> COMMITTED: eventId already present -> skip side effect
    FAILED --> RETRY_OR_DLX: policy NACK/requeue or DLX
```

Never ACK using an old `deliveryTag` on a new channel; a tag is valid only on the channel that received the delivery. On redelivery, use the tag of the **new delivery**.

### 6.3. Decision State Table

| Producer state | Consumer state | Valid interpretation |
| --- | --- | --- |
| `UNKNOWN` | Event already committed in DB | Broker received it despite confirm loss; retries may create duplicates |
| `CONFIRMED` | Delivery not yet received | Broker accepted; consumer may not have run yet |
| `CONFIRMED` | `COMMITTED` but ACK lost | Broker may redeliver; inbox prevents double effect |
| `RETURNED` | Event not in queue | Routing error; no consumer work from that publish |
| `NEGATIVE` | Event present in another queue? | Possible via alternate routes or multiple attempts; reconcile by eventId |
| `IN_FLIGHT` | Client socket write succeeded | No proof yet that broker accepted |

## 7. Collecting Baseline Evidence Before Fault Injection

### 7.1. Broker Baseline

```bash
# Run inside the lab rabbitmq container:
docker compose exec rabbitmq rabbitmq-diagnostics -q status
docker compose exec rabbitmq rabbitmqctl list_queues -p /lab \
  name type messages_ready messages_unacknowledged consumers
docker compose exec rabbitmq rabbitmqctl list_connections name user state channels
```

If the topology has not been created yet, `list_queues` will not list `lab.orders.work`. In Windows PowerShell, merge `\` line continuations into **one line**.

### 7.2. Database Baseline

```bash
docker compose exec postgres psql -U lab -d orders_lab \
  -c "SELECT event_id,state,attempt_count FROM outbox_events ORDER BY event_id"

docker compose exec postgres psql -U lab -d orders_lab \
  -c "SELECT event_id,processed_at FROM processed_events ORDER BY event_id"

docker compose exec postgres psql -U lab -d orders_lab \
  -c "SELECT event_id,order_id FROM business_effects ORDER BY event_id"
```

Use the same `eventId` across the outbox, AMQP `messageId`, consumer inbox, and business effects. A unique constraint preventing double effects is a stronger assertion than merely counting total deliveries.

### 7.3. Minimum Structured Log Fields

```json
{
  "event": "amqp.producer.confirm",
  "eventId": "E-101",
  "attemptId": "A-101-2",
  "connectionId": "producer-session-7",
  "publishSeqNo": 12,
  "confirmOutcome": "UNKNOWN",
  "returned": false,
  "elapsedMs": 3000
}
```

Consumer:

```json
{
  "event": "amqp.consumer.settlement",
  "eventId": "E-101",
  "connectionId": "consumer-session-9",
  "deliveryTag": 7,
  "redelivered": true,
  "businessCommit": "ALREADY_COMMITTED",
  "settlementAttempt": "ACK_SENT"
}
```

These fields are **application instrumentation**, not a built-in RabbitMQ JSON format. `ACK_SENT` differs from `ACK_CONFIRMED`: AMQP consumers have no ACK-of-ACK. Never put passwords, PII payloads, or high-cardinality event IDs into Prometheus labels.

## 8. Java Client: Publisher with Correlated Confirms and Returns

### 8.1. Channel and Attempt Rules

A publisher uses a dedicated `Channel` with a single publishing thread or serialized writer. Before each `basicPublish`:

1. Generate a new `attemptId` while **preserving the same `eventId`** across retries.
2. Enable `channel.confirmSelect()` once per channel.
3. Read `channel.getNextPublishSeqNo()` before publishing.
4. Insert `sequenceNumber → Attempt` into the outstanding map **before sending**.
5. Publish with `mandatory=true`, `deliveryMode=2`, and `messageId=eventId`.
6. `basic.return` flags the attempt **unroutable**; `confirm ack` finishes as `CONFIRMED` only if not returned.
7. Broker `basic.nack` is `NEGATIVE`; TCP/shutdown before confirm is `UNKNOWN`.
8. Forward callback outcomes to the outbox via a separate writer/queue; **never run slow SQL inside an I/O callback**.

### 8.2. Java Class Demonstrating the Correct Mechanism

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ConfirmCallback;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

final class ConfirmingLabPublisher implements AutoCloseable {
    enum Outcome { CONFIRMED, RETURNED, NEGATIVE, UNKNOWN }

    static final class Attempt {
        final String eventId;
        final String attemptId;
        final AtomicBoolean returned = new AtomicBoolean(false);
        final CompletableFuture<Outcome> outcome = new CompletableFuture<>();

        Attempt(String eventId, String attemptId) {
            this.eventId = eventId;
            this.attemptId = attemptId;
        }
    }

    private final Connection conn;
    private final Channel channel;
    private final ConcurrentNavigableMap<Long, Attempt> outstanding =
        new ConcurrentSkipListMap<>();
    private final Map<String, Attempt> byAttemptId =
        new ConcurrentHashMap<>();

    ConfirmingLabPublisher(ConnectionFactory factory) throws Exception {
        // LAB: disable auto-recovery for exact session control during injection.
        // Production usually enables auto-recovery and pairs it with a separate outbox.
        factory.setAutomaticRecoveryEnabled(false);
        conn = factory.newConnection("publisher-lab");
        channel = conn.createChannel();
        channel.confirmSelect();

        channel.addReturnListener((replyCode, replyText, exchange,
                routingKey, properties, body) -> {
            // Correlate return to attempt; DO NOT use consumer deliveryTag.
            Map<String, Object> headers = properties.getHeaders();
            if (headers == null) return;
            Object token = headers.get("attemptId");
            Attempt attempt = byAttemptId.get(String.valueOf(token));
            if (attempt != null) {
                attempt.returned.set(true);
                // Lab: log NO_ROUTE. Production enqueues outcome event
                // for outbox writer instead of running slow DB queries in callback.
                System.out.println("RETURN " + attempt.eventId
                    + " " + replyCode + " " + replyText);
            }
        });

        ConfirmCallback ackHandler = (seqNo, multiple) ->
            settle(seqNo, multiple, true);
        ConfirmCallback nackHandler = (seqNo, multiple) ->
            settle(seqNo, multiple, false);
        channel.addConfirmListener(ackHandler, nackHandler);

        channel.addShutdownListener(signal -> {
            // Channel lost: pending confirms were not observed.
            for (Attempt a : outstanding.values()) {
                a.outcome.complete(Outcome.UNKNOWN);
            }
            outstanding.clear();
            byAttemptId.clear();
        });
    }

    // Only one publishing thread may call this method at a time.
    synchronized Attempt publish(String eventId, String json,
                                 String routingKey) throws IOException {
        String attemptId = UUID.randomUUID().toString();
        Attempt attempt = new Attempt(eventId, attemptId);
        long seqNo = channel.getNextPublishSeqNo();

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .contentType("application/json")
            .deliveryMode(2)
            .messageId(eventId)
            .headers(Map.of("attemptId", attemptId))
            .build();

        byAttemptId.put(attemptId, attempt);
        outstanding.put(seqNo, attempt);

        try {
            channel.basicPublish(
                "lab.orders.events",
                routingKey,
                true,                 // mandatory: return if unroutable
                props,
                json.getBytes(StandardCharsets.UTF_8));
        } catch (IOException failure) {
            if (outstanding.remove(seqNo, attempt)) {
                byAttemptId.remove(attemptId, attempt);
                attempt.outcome.complete(Outcome.UNKNOWN);
            }
            throw failure;          // cannot conclude broker did not receive it
        }

        return attempt;
    }

    private void settle(long seqNo, boolean multiple, boolean ack) {
        // Snapshot so we do not iterate over a view mutated by another thread.
        var candidates = multiple
            ? new ArrayList<>(outstanding.headMap(seqNo, true).entrySet())
            : new ArrayList<>(outstanding.subMap(seqNo, true,
                                                 seqNo, true).entrySet());

        for (var entry : candidates) {
            Attempt a = entry.getValue();
            if (outstanding.remove(entry.getKey(), a)) {
                byAttemptId.remove(a.attemptId, a);
                Outcome value = !ack ? Outcome.NEGATIVE :
                                a.returned.get() ? Outcome.RETURNED :
                                                   Outcome.CONFIRMED;
                a.outcome.complete(value);
            }
        }
    }

    static ConnectionFactory factory(int port) {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");
        f.setPort(port);
        f.setVirtualHost("/lab");
        f.setUsername("lab");
        f.setPassword("lab-only-password");
        f.setRequestedHeartbeat(30);
        return f;
    }

    static Outcome await(Attempt attempt, long timeoutMillis)
            throws Exception {
        try {
            return attempt.outcome.get(timeoutMillis, TimeUnit.MILLISECONDS);
        } catch (TimeoutException timeout) {
            // Do not treat as broker NACK. Callback may arrive LATE.
            return Outcome.UNKNOWN;
        }
    }

    @Override
    public void close() throws Exception {
        channel.close();
        conn.close();
    }
}
```

**Code scope:** this is the Java Client core of the practice lab, not a full production outbox implementation. In production, `outbox_events` state must be updated **durably** inside transactions handling races between late callbacks, timeouts, app crashes, lease ownership, and retries. An `Attempt` corresponds to one publish; `eventId` is the identity across attempts.

**Note on callback ordering:** With `mandatory=true`, RabbitMQ sends `basic.return` before confirm for the same message. The code sets `returned` in the return callback and classifies `RETURNED` when the ACK arrives. With multiple producers, only one thread publishes per channel; for higher throughput use multiple channels with clear ownership instead of sharing `basicPublish` concurrently.

**Note on timeouts:** When `await` returns `UNKNOWN` on deadline, the original attempt might still be active and confirm later. Production uses state transitions with attempt/version fencing: late `CONFIRMED` can be recorded when valid, while an older attempt's callback must never overwrite a newer attempt's terminal state incorrectly.

### 8.3. Calling the Publisher with a Source Event

```java
try (ConfirmingLabPublisher publisher =
         new ConfirmingLabPublisher(
             ConfirmingLabPublisher.factory(8666))) {

    var a = publisher.publish(
        "E-101",
        "{\"eventId\":\"E-101\",\"orderId\":\"O-101\"}",
        "orders.created");

    var outcome = ConfirmingLabPublisher.await(a, 3000);
    System.out.println("attempt=" + a.attemptId
        + " event=" + a.eventId
        + " outcome=" + outcome);
}
```

In a fault-free baseline with valid topology, expect `CONFIRMED`. With a wrong routing key, expect `RETURNED`. On disconnect, `UNKNOWN` must not be rewritten as "BROKER_REJECTED"; keep the source event in the outbox.

### 8.4. Should You Retry Directly Inside `ConfirmCallback`?

**Do not publish retries directly inside a RabbitMQ Java Client confirm callback**, because callbacks can execute on I/O threads. Blocking inside a callback can stall network processing. The safe pattern is for the callback to push lightly into a bounded queue/dispatcher while an outbox worker retries with backoff, bounded concurrency, and the same `eventId`.

```text
Confirm callback:
  record outcome -> bounded event queue
  return quickly

Outbox writer:
  update SQL with attemptId + optimistic version/lease
  if UNKNOWN/NEGATIVE -> schedule retry with exponential backoff
  if RETURNED -> route fix/alert (no hot retry)
  if CONFIRMED and routed -> maintain archive per DR retention
```

## 9. Java Client: Consumer ACK After DB Commit and Deduplication

### 9.1. Proper Processing Transaction

A consumer **cannot** make an AMQP ACK part of a SQL transaction automatically. The standard approach:

1. Receive delivery and extract `eventId` from AMQP `messageId` or validated payload.
2. Open DB transaction.
3. Attempt to insert `processed_events.event_id` with a unique constraint.
4. If the insert is new, write the business effect in the **same transaction**.
5. If the event ID already exists, skip the side effect.
6. COMMIT successfully.
7. Send `basicAck(deliveryTag,false)` on the **exact Channel**.
8. If the connection drops before ACK, wait for redelivery; never ACK the old tag on a new channel.

### 9.2. Java JDBC + RabbitMQ Consumer Sample

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import javax.sql.DataSource;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class IdempotentLabConsumer {

    private final DataSource dataSource;

    IdempotentLabConsumer(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void start() throws Exception {
        ConnectionFactory factory = ConfirmingLabPublisher.factory(8667);
        factory.setAutomaticRecoveryEnabled(false); // fault-injection LAB
        Connection conn = factory.newConnection("consumer-lab");
        Channel channel = conn.createChannel();
        channel.basicQos(10);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProperties().getMessageId();

            if (eventId == null || eventId.isBlank()) {
                // Permanent invalid input -> route to DLQ if topology is valid.
                channel.basicReject(tag, false);
                return;
            }

            try {
                commitOnce(eventId);
            } catch (SQLException dbError) {
                // LAB: send DB errors to an owned DLQ.
                // Production classifies transient errors and applies bounded/backoff retries.
                channel.basicNack(tag, false, false);
                return;
            }

            // Do not catch this IOException and NACK the same tag:
            // the broker may already have settled or requeued the message.
            channel.basicAck(tag, false);
        };

        channel.basicConsume(
            "lab.orders.work", false, callback, consumerTag -> {});

        // Real applications keep conn/channel across lifecycle with
        // graceful shutdown/drain; never create a channel per delivery.
    }

    private void commitOnce(String eventId) throws SQLException {
        try (java.sql.Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);
            try {
                int fresh;
                try (PreparedStatement ps = db.prepareStatement(
                    "INSERT INTO processed_events(event_id) VALUES (?) "
                  + "ON CONFLICT (event_id) DO NOTHING")) {
                    ps.setString(1, eventId);
                    fresh = ps.executeUpdate();
                }

                if (fresh == 1) {
                    // LAB: simple effect. Production parses/validates
                    // body and orderId first; never substitute eventId for orderId.
                    try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO business_effects"
                      + "(event_id,order_id,effect_type) VALUES (?,?,?)")) {
                        ps.setString(1, eventId);
                        ps.setString(2, "LAB-" + eventId);
                        ps.setString(3, "ORDER_ACCEPTED");
                        ps.executeUpdate();
                    }
                }
                db.commit();
            } catch (SQLException error) {
                db.rollback();
                throw error;
            }
        }
    }
}
```

**Technical notes:**

- `Connection` and `Channel` in `start()` must be managed over the application lifecycle; this snippet focuses on callbacks and JDBC and omits `AutoCloseable`/shutdown hooks.
- `DataSource` is supplied by the application via a connection pool (such as HikariCP in Spring Boot).
- The transaction writing `processed_events` and `business_effects` must be atomic.
- A `SQLException` caused by temporary DB unavailability needs an appropriate retry/NACK policy rather than blindly dead-lettering every transient error; `basicNack(..., false)` here is a **lab simplification**.
- `basicAck` has no server-side confirmation response; log `ACK_SENT`, never assume `ACK_DURABLE_ON_BROKER`.
- If consumer callbacks dispatch to other threads, do not carelessly call `basicAck(tag,true)` because out-of-order completions can ACK uncommitted events.

### 9.3. Intentional Anti-Pattern: ACK Before Commit

```java
// WRONG: anti-pattern demonstration.
channel.basicAck(tag, false);
commitOnce(eventId);  // If DB fails here, the broker will not redeliver.
```

Fix: **COMMIT before ACK**, accepting possible duplicates/redeliveries and guarding via the inbox.

### 9.4. Intentional Anti-Pattern: `autoAck=true`

```java
// WRONG: broker considers delivery settled upon dispatch.
channel.basicConsume("lab.orders.work", true, callback, cancelTag -> {});
```

Auto-ack gives at-most-once delivery semantics: a consumer crash before DB commit can lose the business event with no redelivery. Reliability labs should use `false` (manual ACK).

## 10. Lab A — Fault-Free Baseline

### 10.1. Procedure

1. Start Compose; create the `pub` and `con` proxies.
2. Create `lab.orders.events`, `lab.orders.work`, `lab.orders.dlx`, and the DLQ.
3. Run SQL to create the three tables and seed E-101, E-102, E-103.
4. Start the consumer via `127.0.0.1:8667`, `autoAck=false`, `prefetch=10`.
5. Start the publisher via `127.0.0.1:8666`; publish each `eventId` with confirm/return tracking.
6. Wait for confirm ACK on all three messages, verifying zero returns.
7. Consumer commits DB/inbox and ACKs each delivery.
8. Inspect PostgreSQL and RabbitMQ queue counts.
9. Verify zero redeliveries or duplicates in the baseline.

### 10.2. Expected Evidence

```text
outbox events:          E-101 E-102 E-103
publisher outcomes:     CONFIRMED CONFIRMED CONFIRMED
returned/unroutable:    0
consumer deliveries:    3
processed event IDs:    E-101 E-102 E-103
business effect IDs:    E-101 E-102 E-103
messages_ready:         0
messages_unacknowledged:0
DLQ:                    0
```

`CONFIRMED` alone does not guarantee consumer processing; querying processed/effects tables is an independent verification step. If confirms do not arrive, debug topology/publisher before injecting faults.

### 10.3. Acceptance SQL

```sql
SELECT event_id FROM processed_events ORDER BY event_id;
SELECT event_id FROM business_effects ORDER BY event_id;

-- Zero duplicate DB effects enforced by PRIMARY KEY:
SELECT event_id, COUNT(*) FROM business_effects
GROUP BY event_id HAVING COUNT(*) > 1;

-- Verify all in-scope source events were processed:
SELECT o.event_id
FROM outbox_events AS o
LEFT JOIN processed_events AS p ON p.event_id = o.event_id
WHERE p.event_id IS NULL;
```

Expect **0 rows** from the last query once all three events are processed. During fault labs, temporary pending rows are expected, yet they must eventually settle or transition to an owned terminal state.

## 11. Lab B — Broker Holds Message While Publisher Misses Confirm

This is the core experiment for publisher ambiguity. Do not try to "make the broker fail to receive the message": instead, construct a scenario where **the consumer proves the broker received E-201** while the publisher has not received confirm.

### 11.1. Preparation

1. Ensure both `pub` and `con` proxies are enabled with no lingering toxics.
2. Create a fresh `eventId` `E-201`, never published before.
3. Start an independent consumer via `con` with structured logging enabled.
4. Start the publisher, **wait for the AMQP handshake and confirm mode to initialize**, but **do not publish** E-201 yet.
5. Ensure an outbox/journal source record exists for E-201 so it can be retried after failure.

### 11.2. Injecting Downstream Delay

At T0, add Toxiproxy toxic `delay_confirms` on `pub`:

```bash
curl.exe -sS -X POST http://127.0.0.1:8474/proxies/pub/toxics \
  -H "Content-Type: application/json" \
  -d '{"name":"delay_confirms","type":"latency","stream":"downstream","toxicity":1.0,"attributes":{"latency":60000,"jitter":0}}'
```

At T1, the publisher calls `basicPublish(...,mandatory=true,...)` for E-201. Traffic flows unobstructed on the client→broker direction. The broker can receive and deliver E-201 to the consumer on the separate `con` connection.

At T2:

- The consumer sees E-201 and commits DB/inbox; **this proves the broker received the message**.
- The publisher sees no confirm within its short timeout (e.g., 3 seconds) and temporarily classifies it `UNKNOWN`.
- Never conclude the broker NACKed merely because the publisher timed out waiting.
- Observing the event processed by the consumer before the publisher times out is **intentional in this lab**.

At T3, disable the publisher proxy:

```bash
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/pub \
  -H "Content-Type: application/json" -d '{"enabled":false}'
```

At T4, remove the toxic and re-enable the publisher link:

```bash
curl.exe -sS -X DELETE http://127.0.0.1:8474/proxies/pub/toxics/delay_confirms
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/pub \
  -H "Content-Type: application/json" -d '{"enabled":true}'
```

**If the consumer did not receive E-201**, the injection missed the target window. Mark the run inconclusive and rerun with a new event ID; never claim the broker committed merely because `basicPublish` returned.

### 11.3. Replaying the Same `eventId` from Outbox

The publisher establishes a new connection/channel (or runs its recovery path) and republishes **E-201 with the same messageId/eventId**, using a new `attemptId`.

```text
E-201 attempt A1:
  basicPublish returned locally
  no confirm observed before TCP down
  observed consumer DB commit of E-201
  producer outcome = UNKNOWN

E-201 attempt A2:
  basicPublish same eventId E-201, new attemptId
  broker confirm ack received (and no basic.return)
  producer outcome = CONFIRMED

Consumer:
  First delivery E-201 -> insert processed_events and business_effects.
  Second delivery E-201 -> duplicate inbox, skip business_effects.
  Ack each successful delivery on its own delivery tag.
```

### 11.4. Exact Assertions

- `E-201` exists in the source journal/outbox.
- Evidence exists that **A1 received no confirm before the deadline**.
- The consumer on the independent path processed E-201 before publisher A1 lost its connection.
- `A2` carries `eventId=E-201` with `attemptId != A1`.
- `business_effects` has **exactly one** row for `E-201`, even if the broker delivered E-201 twice.
- Zero `NO_ROUTE` if topology is intact.
- `publish_attempt_count >= 2`; `duplicate_skips >= 1` when both publishes reach the consumer.
- After recovery, queue Ready/Unacked return to 0 with no infinite retry loop.

**Lesson:** publisher replay after `UNKNOWN` is mandatory for data safety when lost vs. accepted cannot be distinguished. **Deduplication** makes retries safe. Choosing not to retry to avoid duplicates risks dropping events whenever the broker never received them.

### 11.5. Characteristics of One-Way Fault Injection

Downstream latency toxics do not exclusively "block publisher confirms." They also delay heartbeats and other AMQP control frames, which can cause connection timeouts or recovery triggers; that is why the lab uses a brief window before disabling the proxy. Never write brittle tests asserting "confirm ack must arrive/fail at exact second 3"; the only invariant to assert is that **broker acceptance was proven via consumer/DB while the publisher had not yet observed confirm when scheduling retry**.

## 12. Lab C — DB Commit Succeeds, Consumer ACK Is Lost

### 12.1. Objective

Prove that the broker **does not know** the consumer committed the DB merely because the DB commit succeeded. When the channel/connection closes with an outstanding delivery, the message is requeued and redelivered. The consumer must handle duplicates idempotently.

### 12.2. Test Hook at the COMMIT → ACK Boundary

Instead of relying on fragile timing, give the lab consumer test hooks:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class ConsumerAckGate {
    final CountDownLatch committed = new CountDownLatch(1);
    final CountDownLatch allowAck = new CountDownLatch(1);
    volatile boolean abortBeforeAck;

    void afterBusinessCommit() throws InterruptedException {
        committed.countDown();
        if (!allowAck.await(20, TimeUnit.SECONDS)) {
            throw new IllegalStateException("lab ACK gate timeout");
        }
        if (abortBeforeAck) {
            // TEST-ONLY: do not send ACK/NACK from callback.
            // Caller will close/abort the connection in the test harness.
            throw new IllegalStateException("lab forced stop before ACK");
        }
    }
}
```

The hook must sit **after DB commit** and **before `channel.basicAck(tag,false)`**. If an exception is caught by an error handler that then sends ACK/NACK, the test no longer proves the target scenario; use a controlled test-only flow that closes the channel prior to ACK. Never ship this hook in production code.

### 12.3. Steps

1. Reset test state with fresh event `E-301` (without wiping DB data from other labs).
2. Start separate publisher/consumer through proxies; consumer uses `autoAck=false`.
3. Publisher sends E-301 and receives `CONFIRMED` (no return).
4. Consumer receives E-301, COMMITS `processed_events` + `business_effects`, and pauses at `ConsumerAckGate`.
5. Wait for the `committed` latch; verify DB holds E-301 once.
6. Verify `messages_unacknowledged=1` while the channel remains open.
7. Set `abortBeforeAck=true`, disable proxy `con` **or** close the consumer channel in the test harness before allowing the callback to ACK.
8. Ensure **no consumer ACK was sent** for the old tag in this session.
9. Re-enable `con`, start a new consumer/channel, and receive redelivered E-301.
10. Consumer checks the unique inbox: E-301 already committed, skips side effects, and ACKs the **new delivery tag**.
11. Verify business effects count remains 1 and duplicate skips incremented.
12. Assert Ready/Unacked return to 0 after the new consumer ACKs.

### 12.4. Toggling the Consumer Proxy

```bash
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/con \
  -H "Content-Type: application/json" -d '{"enabled":false}'

curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/con \
  -H "Content-Type: application/json" -d '{"enabled":true}'
```

Network cuts may not be detected by the broker immediately; for deterministic tests, **explicitly close the lab client channel/connection** after the `committed` latch and before ACK. Merely disabling the proxy without closing the channel or waiting for heartbeat expiry can time out tests because unacked messages have not requeued yet. Never lower global heartbeat timeouts aggressively in production just to speed up tests.

### 12.5. Expected Timeline

```mermaid
sequenceDiagram
    participant P as Publisher
    participant MQ as Broker
    participant C1 as Consumer session 1
    participant DB as DB + Inbox
    participant C2 as Consumer session 2
    P->>MQ: basic.publish(E-301)
    MQ-->>P: publisher confirm ack
    MQ->>C1: basic.deliver(E-301, tag=7)
    C1->>DB: Commit E-301
    DB-->>C1: COMMIT OK
    Note over C1,MQ: LAB: drop connection before consumer basic.ack
    MQ->>MQ: Outstanding delivery requeued
    MQ->>C2: basic.deliver(E-301, NEW tag)
    C2->>DB: Check unique eventId
    DB-->>C2: E-301 already processed; no new side effect
    C2->>MQ: basic.ack(new tag)
```

### 12.6. Acceptance

```sql
SELECT COUNT(*) FROM processed_events WHERE event_id = 'E-301';
SELECT COUNT(*) FROM business_effects WHERE event_id = 'E-301';
```

Both counts **equal 1**. The broker delivered E-301 at least twice across two consumer sessions. Never call two deliveries "two business operations"; the unique DB key separates transport from business state.

### 12.7. Harder Variant: Dropping **Immediately After Writing ACK**

In AMQP 0-9-1, consumer `basicAck` is a one-way method with **no broker acknowledgement back** for the ACK itself. If a disconnect happens right after the client writes ACK:

- The broker may have settled the delivery ⇒ no redelivery.
- The broker may not have received the method ⇒ redelivery.
- The client cannot know with certainty from `basicAck()` returning or throwing `IOException`.

Tests for this variant must accept **both valid outcomes**. The shared invariant is **exactly-once business effect**. Writing a test that demands "must redeliver" on every disconnect is testing the wrong semantics.

## 13. Lab D — `mandatory=true`, `NO_ROUTE`, Yet Confirm ACK

### 13.1. Objective

This experiment separates **routing** failures from **durability/confirm** failures. If an exchange exists but has no binding matching the routing key, RabbitMQ **returns the message** when `mandatory=true`, and can then send **publisher confirm ACK** on the same channel.

An application checking only `confirm.isAck()` may wrongly mark the outbox `SENT` even though **zero queues received the message**.

### 13.2. Procedure

1. Keep exchange `lab.orders.events`, queue `lab.orders.work`, and binding `orders.created`.
2. Publish `E-401` with routing key **`orders.missing`**, `mandatory=true`, and messageId E-401.
3. Register `ReturnListener` and `ConfirmListener` before publishing.
4. Await outcome; with no matching binding, expect `basic.return` with `NO_ROUTE` and a publisher confirm ACK.
5. Check queue Ready/Unacked: E-401 is **not** in `lab.orders.work`.
6. Verify the consumer did not commit E-401.
7. Fix the routing key to `orders.created` and republish E-401.
8. Upon confirm ACK **and** no return, the consumer processes and DB/inbox commits E-401.

### 13.3. Expected Results

```text
A1: eventId=E-401, routingKey=orders.missing
    basic.return: 312 NO_ROUTE
    confirm:     ACK
    derived app outcome: RETURNED (NOT CONFIRMED_ROUTED)

A2: eventId=E-401, routingKey=orders.created
    basic.return: none
    confirm:     ACK
    derived app outcome: CONFIRMED_ROUTED

DB processed_events: E-401 exactly once
```

**Note:** Publishing to a **non-existent exchange** causes the broker to close the channel with a protocol exception; that is **different** from publishing to an existing exchange with no route and typically produces no `basic.return`. Test those two errors separately.

### 13.4. Assertions

- Each `attemptId` correlates both return and confirm;
- `RETURNED+ACK` is never marked as routed delivery success;
- No infinite hot retry loop with the same bad routing key;
- Repair topology/routing via IaC without deleting queues holding real data;
- After repair, the same `eventId` remains idempotent in the consumer DB.

## 14. Lab E — Connection Loss **Before** Publish vs. Post-Send UNKNOWN

### 14.1. Objective

Control experiment contrasting with Lab B: when the client has **not yet connected**, no AMQP publish attempt exists for the broker to receive. RabbitMQ Java Client automatic recovery **does not** handle initial connection failure the same way it recovers an already-established connection.

### 14.2. Procedure

1. In the lab, ensure the publisher process has no open connection yet.
2. `PATCH /proxies/pub {"enabled":false}`.
3. Publisher attempts `newConnection()` on 8666. Expect initial connection establishment to fail.
4. Do not mark the outbox `CONFIRMED`; the new event stays `PENDING`.
5. No consumer delivery occurs for an event existing only in the outbox.
6. Re-enable proxy `pub`.
7. Client application retries **initial connection** with backoff.
8. Once connected and `confirmSelect` succeeds, publish the event and wait for broker confirm ACK.
9. Consumer processes the event and ACKs after DB commit.

### 14.3. When Can You Not Be Sure the Broker Did Not Receive It?

If the publisher **already had a connection** and one thread called `basicPublish` right as the proxy was disabled:

- Whether local `basicPublish` throws `IOException` or returns normally does not prove the broker received or missed the message;
- In-flight TCP frames may have been transmitted partially or completely;
- The broker may have published/confirmed before the client could read the frame;
- Treat the status as `UNKNOWN` with a replayable event source rather than treating the exception as proof of `NOT_PUBLISHED`.

Lab E therefore places the fault **before connection setup** as a clean control. Do not extrapolate that deterministic result to mid-connection publish errors.

### 14.4. Implementing Backoff Retries

```text
Initial connect failure:
    PENDING, log endpoint/client exception
    retry in 1s, 2s, 4s, ... with jitter and maximum delay
    only publish when a new AMQP channel is ready
    use persistent outbox event with stable eventId

Network failure after publish:
    UNKNOWN, schedule reconcilable retry with same eventId
    do not create brand-new business eventId
```

Never retry infinitely inside an API request thread. A transactional outbox worker lets the HTTP handler commit the business operation once and publish asynchronously.

## 15. Lab F — Consumer Disconnect **Before** DB Commit

### 15.1. Objective

Lab C proves **commit before ACK** causes duplicate delivery without duplicate side effects. Lab F proves **failing before commit causes the broker to redeliver**.

### 15.2. Procedure

1. Create fresh event `E-501`; publisher receives confirm ACK.
2. Consumer receives delivery on a new tag with `autoAck=false`.
3. Consumer opens a transaction, executes business logic, but **does not commit yet**, pausing on a latch/gate before DB commit.
4. Verify `messages_unacknowledged=1` while the channel stays alive.
5. Cut consumer proxy `con`, **close the lab client session**, and roll back the DB transaction.
6. Verify zero `processed_events` or `business_effects` rows are committed for E-501.
7. Restore proxy, start a new consumer, and receive redelivered E-501 with a **new delivery tag**.
8. The second consumer commits DB/inbox and ACKs.
9. Reconcile that E-501 has exactly one business effect.

### 15.3. Crucial Condition

If another thread commits the DB transaction after the network drop but before rollback, you are no longer testing "before commit." The gate must therefore control the **transaction boundary** and verify real DB state on a separate connection rather than trusting a `BEGIN` log line.

### 15.4. Comparing Labs C and F

| Cut point | Event committed in DB? | Broker ACK received? | After recovery |
| --- | --- | --- | --- |
| **Lab C**: after DB COMMIT, before ACK | Yes | No, intentionally withheld | Redelivery; inbox skips side effect |
| **Lab F**: before DB COMMIT | No | No | Redelivery; worker commits for the first time |
| Variant after `basicAck` write | Yes | **Uncertain** | May or may not redeliver; effect still happens once |

Every outcome must be judged by **DB transaction success**, not by when `processing started` was logged.

## 16. Lab G — Publishing/Consuming 100 Events Under Flaky Networking

### 16.1. Objective

A single injection may hit only one event; running 100 events verifies overall system guarantees:

- No unique source `eventId` is lost once committed to the outbox.
- No double business side effects despite client retries and broker redeliveries.
- No infinite loops as the network toggles.
- Bounded memory, outbox retries, and prefetch.
- Full catch-up once proxies recover and DB has capacity.

### 16.2. Seed Dataset

```text
Source journal:
  E-6000 ... E-6099 = 100 unique events

Outbox states:
  PENDING -> IN_FLIGHT -> CONFIRMED / UNKNOWN / RETURNED

Consumer:
  up to 5 concurrent listeners, prefetch 10 per consumer
  DB inbox keyed by eventId
  ACK after commit
```

### 16.3. Phased Test Plan

| Phase | Fault injection | Observations |
| --- | --- | --- |
| 0 — Baseline | No fault, 20 events | Confirms/ACKs/DB steady |
| 1 — Publisher link down | Disable `pub` mid-burst of 20 events | `UNKNOWN` or network errors; outbox retains events |
| 2 — Publisher link restore | Enable `pub` | Retry same eventId, confirms OK |
| 3 — Consumer link down | Disable `con` during DB processing | Unacked requeued after close, redeliveries |
| 4 — Both links down | Disable both `pub` and `con` in lab | Outbox stays pending, queue backlog holds/grows |
| 5 — Restore | Enable `pub` and `con` | Backlog drains, all 100 unique events processed |
| 6 — Repeat | Re-run fault window with fixed random seed | Zero lost or duplicated DB side effects |

### 16.4. Distinguishing Metrics

```text
events_in_source_outbox       = 100
publish_attempts             >= 100 (due to retries)
broker_deliveries            >= 100 (due to redeliveries/republished copies)
unique_processed_event_ids   = 100
business_effects             = 100
unexplained_missing_eventIds = 0
outbox_permanently_unknown   = 0 after bounded reconciliation
unowned_DLQ_events           = 0
```

**Do not** assert `publish_attempts == deliveries == 100` because at-least-once permits duplicates. Do not assert every event shows `redelivered=true`; an event **published twice** creates two distinct messages, so the first delivery of the second message can have `redelivered=false` despite sharing the same `eventId`.

### 16.5. Load Boundaries

- Use a bounded worker executor and prefetch matched to the DB; never push 100,000 concurrent attempts.
- If the PostgreSQL pool saturates, reduce consumer concurrency instead of increasing retries.
- If RabbitMQ hits a disk alarm, fix capacity/backpressure rather than restarting to clear the alarm.
- Never dump full logs into an unfiltered topic that could leak payloads or credentials.
- When benchmarking on a single broker container, do not extrapolate performance or HA to a production cluster.

## 17. Lab H — Negative ACKs, DLQ, and Poison Messages Under Fault Injection

### 17.1. Separating Three Types of Negative Outcomes

**Publisher NACK:** Broker sends `basic.nack` in confirm mode when it cannot accept responsibility for a message. This is rare; never assume a TCP timeout is a NACK.

**Consumer NACK:** Client actively calls `basicNack(tag,false,requeue)` or `basicReject`; this decides whether the message is requeued or dead-lettered and says nothing about whether a publisher confirm ACK succeeded earlier.

**Framework-generated NACK:** Spring AMQP can complete `CorrelationData` negatively when a channel/connection closes, supplying a `cause`; never equate every `isAck()==false` callback with a broker protocol `basic.nack`.

### 17.2. DLQ Experiment

1. Publish event `E-701` with an intentionally invalid payload.
2. Publisher receives `CONFIRMED` (message is routable and queue accepts it).
3. Consumer detects a permanent error before DB commit.
4. Consumer calls `basicNack(tag,false,false)` or `basicReject(tag,false)`.
5. DLX moves the event to `lab.orders.dlq` if bindings are correct.
6. Verify the `eventId`/payload identity in the DLQ and confirm zero business side effects.
7. Fix the application or mapping bug and replay under an audited process—never auto-requeue poison messages forever.

### 17.3. Comparison with Connection Loss

| Situation | Settlement | Main consequence |
| --- | --- | --- |
| Consumer `basicAck(tag,false)` after COMMIT | ACK | Broker removes outstanding delivery |
| Consumer `basicNack(tag,false,false)` | NACK, no requeue | DLX if properly configured; otherwise may discard |
| Consumer `basicNack(tag,false,true)` | NACK, requeue | May redeliver quickly; needs bounded policy |
| Consumer TCP disconnect with Unacked | No settlement | Broker requeues outstanding delivery after detecting closure |
| Broker publisher NACK | Negative confirm | Producer keeps outbox/retries |
| Publisher `UNKNOWN` due to timeout | No authoritative result | Producer retry may duplicate |
| Unroutable + mandatory | `basic.return` + possible confirm ACK | Fix routing; do not treat as queue accepted |

### 17.4. Special Considerations for Quorum Queues in 4.3+

If migrating the lab to quorum queues:

- Queue Raft majority governs publish/confirm acceptance.
- RabbitMQ 4.0+ quorum queues have a default delivery limit (commonly 20) per release/config.
- In RabbitMQ 4.3+, `delivery-count` and `acquired-count` are distinguished; **consumer channel/connection crashes can increment failure counts**, whereas `basic.nack` and some requeue patterns may not count as failures.
- Quorum `consumer_timeout` supports per-queue/consumer timeouts; on AMQP 0-9-1 clients supporting consumer cancel notifications, timeouts may cancel the consumer rather than closing the entire channel.
- During repeated fault injection, an event may move to the DLQ due to delivery limit and **leave the work queue**; tests must check the DLQ rather than concluding the message "vanished."

To study this accurately, set explicit `delivery-limit`/policies and verify `x-delivery-count`, `x-acquired-count`, and headers on your exact version instead of relying on RabbitMQ 3.x documentation.

## 18. Optional Extension — Three-Node Quorum Queue and Leader Failover

### 18.1. What Differs from the Single-Node Lab?

A single RabbitMQ container can create durable classic queues and a single-member quorum queue for learning concepts, **but provides no node-level HA**. To test node loss:

1. Use **three RabbitMQ nodes** with a three-member quorum queue `lab.orders.quorum`.
2. Verify quorum members are actually placed on **three distinct nodes** and running.
3. Preserve persistent volumes, node identities, and the Erlang cookie.
4. Confirm Khepri cluster metadata majority (2/3) and queue majority (2/3).
5. Use a **client endpoint** capable of reconnecting to healthy nodes via address lists or a suitable LB.
6. Never kill two queue members simultaneously in a 3-member group.

### 18.2. Read-Only Preflight

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p /lab lab.orders.quorum
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Run these in a **test cluster** and specifically targeting the node scheduled to stop during maintenance. If a queue has already lost majority, inject no further faults.

### 18.3. Controlled Leader Loss Test

1. Publish a batch of 100 events with confirms, recording event IDs in the outbox.
2. Identify the current queue leader.
3. Stop **one test node** cleanly without dropping its PVC, leaving 2/3 quorum members.
4. Observe leader election, pending publisher confirms, reconnects, and consumer redeliveries.
5. Do not treat a `basicPublish` return before leader loss as "confirmed."
6. Once the cluster recovers, the outbox retries **unconfirmed/UNKNOWN** events with stable event IDs.
7. Consumer inbox guarantees each business effect occurs once.
8. Restart the stopped node with its original data directory/identity and wait for follower catch-up.
9. Verify zero unexplained missing events, DB/queue health, and RTO.

**Never** stop a node with `docker compose down -v` or wipe its data directory: that turns a node failover test into a destructive storage-loss test outside this lab's scope.

### 18.4. Do Not Expect a Fixed Duplicate Count

On fast leader failovers, publisher confirms may arrive before the node stops, yielding zero retries and zero duplicates. On slower ones, confirms may not arrive, forcing producer retries and duplicates. The **unique business effects invariant** must hold in both cases.

## 19. Spring Boot/Spring AMQP: Equivalent Configuration

### 19.1. How Does It Differ from the Raw Java Client?

- `RabbitTemplate` integrates publisher confirms/returns, correlation data, and channel caching.
- `@RabbitListener`/listener containers own consumer channel lifecycle, recovery, and ACK mode.
- Use `CorrelationData.getFuture()` instead of manually mapping publish sequence numbers.
- In `AcknowledgeMode.AUTO`, the **container automatically ACKs** after listener success; never call manual `basicAck`.
- In `MANUAL`, the listener receives `Channel` and `deliveryTag` and settles once.
- Spring manages connection recovery; never open raw Java connections or layer manual recovery over the container lifecycle without clear design.

### 19.2. Application YAML for Dual Proxy Ports

An app can configure publisher and consumer with **two separate ConnectionFactories** for independent testing. Example using **two profiles/instances**:

```yaml
# Publisher process (profile lab-publisher):
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 8666
    virtual-host: /lab
    username: lab
    password: lab-only-password
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

```yaml
# Consumer process (profile lab-consumer):
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 8667
    virtual-host: /lab
    username: lab
    password: lab-only-password
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 1
```

**Do not place both blocks in one file assuming a single `CachingConnectionFactory` splits across two AMQP endpoints.** Run **two processes/profiles**, or explicitly declare two named connection factories, a `RabbitTemplate`, and a listener container factory so each fault hits its intended proxy.

This uses plaintext AMQP and dummy passwords **for local labs only**. In real systems use AMQPS/TLS, a Secrets Manager, least privilege, and network policies; never expose broker credentials.

### 19.3. Spring Publisher with `CorrelationData`

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@Service
public class SpringConfirmPublisher {
    private final RabbitTemplate template;

    public SpringConfirmPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public String publishOnce(String eventId, String json) throws Exception {
        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(attemptId);

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(
            org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props);

        template.send(
            "lab.orders.events", "orders.created", message, correlation);

        try {
            CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);

            // Spring AMQP 3.x/4.x API: getReturned()
            // Older CorrelationData APIs may use a different method name.
            if (correlation.getReturned() != null) {
                return "RETURNED";  // basic.return can accompany confirm ACK
            }
            return confirm.isAck() ? "CONFIRMED" : "NEGATIVE_OR_CLIENT_FAILURE";
        } catch (TimeoutException timeout) {
            // Future may complete late; outbox must reconcile by attemptId.
            return "UNKNOWN";
        } catch (Exception connectionOrCallbackFailure) {
            // Could be a client-synthesized nack/close; do not claim broker
            // did not receive it. Keep record for retry/idempotency.
            return "UNKNOWN";
        }
    }
}
```

**Implementation notes:**

- `spring.rabbitmq.publisher-confirm-type=correlated` and `publisher-returns=true` must be enabled; `RabbitTemplate.mandatory=true` enables returns.
- In current Spring AMQP, `CorrelationData.getFuture()` returns the confirm future; `getReturned()` is documented in 3.x/4.x Javadocs (some older releases used different names). Pin the release and verify APIs at compile time.
- `confirm.isAck() == false` can result from a broker NACK **or a framework-synthesized failure on channel closure**. Inspect `reason`/channel shutdown evidence to tell them apart; never treat every `false` as a broker rejection.
- Callbacks/futures do not replace a persistent outbox; the method's string return is illustrative, whereas production updates DB state with transactions, leases, and correlation.
- `catch (Exception)` here classifies uncertainty—**never swallow payload encoding or input validation errors**; production separates deterministic local bugs from AMQP transport outcomes.

### 19.4. Spring MANUAL Consumer with Commit Before ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class SpringIdempotentConsumer {
    private final BusinessInboxService inbox;

    public SpringIdempotentConsumer(BusinessInboxService inbox) {
        this.inbox = inbox;
    }

    @RabbitListener(
        queues = "lab.orders.work",
        ackMode = "MANUAL",
        id = "orders-consumer-lab"
    )
    public void consume(
            org.springframework.amqp.core.Message message,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag)
            throws IOException {

        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null) {
            channel.basicReject(tag, false);
            return;
        }

        try {
            inbox.commitIdempotently(eventId, message.getBody());
        } catch (PermanentBusinessException ex) {
            channel.basicReject(tag, false); // DLQ if configured
            return;
        } catch (TransientBusinessException ex) {
            // Demo: DLQ and external retry orchestration.
            channel.basicNack(tag, false, false);
            return;
        }

        // Never ACK in finally; never NACK after an ACK IOException
        // because the broker may have settled before disconnect.
        channel.basicAck(tag, false);
    }
}
```

`BusinessInboxService`, `PermanentBusinessException`, and `TransientBusinessException` are application abstractions not built into Spring; define and test them explicitly. `commitIdempotently` needs a DB transaction wrapping both the inbox and business effect as shown in Section 5 SQL.

### 19.5. Using Spring AUTO When Manual ACK Is Unnecessary

```java
@RabbitListener(queues = "lab.orders.work", ackMode = "AUTO")
public void consume(String json) {
    inbox.commitIdempotently(json);
    // Spring container ACKs when the method returns normally.
    // Do not call Channel.basicAck here.
}
```

- If the listener throws an error, `defaultRequeueRejected` and advice/recoverers determine requeue vs. DLQ.
- If you **catch an exception and return normally**, the container will ACK even if the DB never committed.
- For async processing, use Spring-supported async return types (such as `CompletableFuture`) with MANUAL completion semantics rather than fire-and-forget `@Async void` under AUTO.
- Never confuse Spring `AUTO` with RabbitMQ `autoAck=true`; Spring `AUTO` is container-managed acknowledgement after listener processing.

### 19.6. Testing Spring vs. Java: Lifecycle Differences

- Do not point both Spring publisher and consumer to the same Toxiproxy port if you want fault isolation.
- Persist `CorrelationData`/outbox state for every publish attempt.
- Under Spring container recovery, an old consumer callback may finish after its channel closed; never use an old `deliveryTag` on a new channel.
- Monitor connection factory/cache channel usage; never call `channel.close()` arbitrarily from a listener to simulate errors in production.
- Test `MANUAL` and `AUTO` in **two separate container factories**; never mix manual-ACK inside Spring AUTO.
- When a confirm future completes with a client-generated negative/cause, classify it separately from a broker negative confirm.

## 20. Automating with JUnit 5: Network Control and Invariant Verification

### 20.1. Why Not Use `Thread.sleep(1000)` to "Guess" Fault Timing?

Trying to cut the network right after `basicPublish` or right before `basicAck` with a sleep fails because:

- Varying CPU, scheduler, and Docker network speeds push the cut before or after the target moment;
- Confirms may arrive before the sleep ends, causing false-negative "lost confirm" tests;
- Consumers may COMMIT/ACK before the proxy cuts;
- Slow CI environments produce flaky failures;
- Timing alone cannot prove what the broker actually persisted.

Instead, use **test hooks/latches** tied to application checkpoints and independent observation:

| Window to construct | Deterministic checkpoint | Fault controller |
| --- | --- | --- |
| Broker accepted publish, confirm unobserved | Consumer on `con` sees/commits event; publisher `pub` downstream is delayed | Toxiproxy toxic + `pub` disable |
| Consumer DB COMMIT, no ACK yet | JDBC commit returns, `committed` latch fires | Consumer ACK gate + close channel |
| Consumer before DB COMMIT | DB transaction uncommitted, `beforeCommit` latch fires | Rollback + close channel |
| Publisher initial connection failure | Proxy disabled before `newConnection` | Fail initial connect, application retries |
| Unroutable publish | Exchange exists, routing key has no binding | `mandatory=true` + return listener |

### 20.2. Java HTTP Client Controlling the Proxy from Tests

Toxiproxy's HTTP API supports `PATCH /proxies/{name}` to toggle proxies. Invoke it directly with Java 11+:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

final class FaultProxyController {
    private static final HttpClient HTTP = HttpClient.newHttpClient();
    private static final String BASE = "http://127.0.0.1:8474";

    static void enabled(String name, boolean value) throws Exception {
        if (!name.equals("pub") && !name.equals("con")) {
            throw new IllegalArgumentException("only lab proxies allowed");
        }
        String body = "{\"enabled\":" + value + "}";
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/proxies/" + name))
            .header("Content-Type", "application/json")
            .method("PATCH", HttpRequest.BodyPublishers.ofString(body))
            .build();

        var response = HTTP.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Toxiproxy HTTP " + response.statusCode()
                + ": " + response.body());
        }
    }

    static void resetAll() throws Exception {
        // Test-only: clear toxics and re-enable lab proxies.
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/reset"))
            .POST(HttpRequest.BodyPublishers.noBody())
            .build();

        var response = HTTP.send(
            request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Toxiproxy reset: " + response.statusCode());
        }
    }
}
```

Use `resetAll()` strictly against a **lab Toxiproxy instance**. It re-enables all proxies and removes all toxics; never run it on a shared team proxy server or you will disrupt someone else's fault injection.

### 20.3. JUnit 5 Test for Initial Connection Failure

```java
import com.rabbitmq.client.ConnectionFactory;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProxyConnectionIT {
    @AfterEach
    void restoreProxy() throws Exception {
        FaultProxyController.enabled("pub", true);
    }

    @Test
    void initialConnectionFailsWhilePublisherProxyIsDisabled()
            throws Exception {

        FaultProxyController.enabled("pub", false);

        ConnectionFactory factory =
            ConfirmingLabPublisher.factory(8666);

        assertThrows(Exception.class,
            () -> {
                try (var ignored =
                    factory.newConnection("lab-should-fail")) {
                    fail("initial connection should not succeed");
                }
            });
    }

    @Test
    void connectionSucceedsAfterRestoringProxy() throws Exception {
        FaultProxyController.enabled("pub", true);

        ConnectionFactory factory =
            ConfirmingLabPublisher.factory(8666);

        try (var conn = factory.newConnection("lab-after-recovery")) {
            assertTrue(conn.isOpen());
        }
    }
}
```

**Limitation:** `assertThrows(Exception.class)` in the demo does not classify the root exception; stricter tests should assert `IOException`/`TimeoutException` per your Java Client version and separate auth/config errors from network errors. The key invariant verified is that **the initial connection fails** when the proxy is disabled before connecting.

### 20.4. JUnit Fault Harness for the Consumer ACK Gate

When using `ConsumerAckGate` from Section 12, design a test fixture exposing:

```text
fixture.publishAndAwaitConfirm(eventId)
fixture.waitForConsumerAfterDbCommit(eventId)
fixture.terminateConsumerBeforeAck()
fixture.restartConsumer()
fixture.awaitProcessed(eventId, timeout)
fixture.getDeliveryAttempts(eventId)
fixture.getBusinessEffects(eventId)
```

This is a **proposed test harness interface**, not built-in RabbitMQ Java Client methods. An illustrative test:

```java
// JUnit PSEUDOCODE: fixture is a test-project helper you implement.
@Test
void dbCommitBeforeAckConnectionLossIsIdempotent() throws Exception {
    fixture.publishAndAwaitConfirm("E-301");
    fixture.waitForConsumerAfterDbCommit("E-301");
    fixture.terminateConsumerBeforeAck();

    fixture.restartConsumer();
    fixture.awaitProcessed("E-301", Duration.ofSeconds(20));

    assertTrue(fixture.getDeliveryAttempts("E-301") >= 2);
    assertEquals(1, fixture.getBusinessEffects("E-301"));
}
```

**Key point:** To guarantee `deliveryAttempts >= 2`, the fixture must **withhold the ACK** in the old session and close the channel before opening the new session. If you only cut the network *after* `basicAck`, redelivery becomes non-deterministic, so assertions must allow both zero and positive redeliveries.

### 20.5. Deadline-Bounded Eventually Assertion

```java
import java.time.Duration;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.fail;

static void eventually(Duration timeout, BooleanSupplier condition)
        throws InterruptedException {

    long deadline = System.nanoTime() + timeout.toNanos();
    while (System.nanoTime() < deadline) {
        if (condition.getAsBoolean()) {
            return;
        }
        Thread.sleep(100); // Polls a bounded condition ONLY; DOES NOT drive fault timing
    }
    fail("condition not satisfied within " + timeout);
}
```

Polling here waits up to a deadline for **observed outcomes**, never to time a network cut. For network/event-driven assertions, use `CountDownLatch`, `CompletableFuture`, Awaitility, or Testcontainers wait strategies as supported by your stack.

### 20.6. JUnit Cleanup Rules

- Give every test **unique event IDs** or dedicated vhost/queue namespaces; tests must remain order-independent.
- Reset proxies/toxics in `@AfterEach`, even when assertions fail.
- Close Java connections/channels cleanly; shut down and join worker executors.
- Database cleanup deletes only **test rows in the lab schema**; never run `TRUNCATE CASCADE` against shared DBs.
- Capture stdout/stderr/logs/traces on failure; never log credentials or PII payloads.
- Enforce bounded timeouts: never block indefinitely on `waitForConfirmsOrDie()` or `CountDownLatch.await()`.
- If a test actually requires a 3-node quorum cluster, provision that environment separately rather than drawing failover conclusions from a single-node Compose setup.

## 21. Outbox Dispatcher: From Pseudocode to Durable Retry

### 21.1. Why Is a `ConcurrentHashMap` Insufficient?

`ConfirmingLabPublisher` keeps an in-memory map per process. If the process crashes alongside a network drop while publishing:

- The outstanding map is lost.
- The broker may already have persisted the message.
- The app cannot tell how far the attempt progressed without an outbox DB.
- Generating a fresh `eventId` on restart breaks deduplication.
- Auto-reconnect alone does not replay unconfirmed publishes from the library.

**A persistent outbox with attempt records and leases** is required to recover state after application crashes.

### 21.2. Adding Lease and `attemptId` Columns

```sql
-- Run only against the lab DB created in Section 5.
ALTER TABLE outbox_events
ADD COLUMN IF NOT EXISTS lease_until TIMESTAMPTZ;

ALTER TABLE outbox_events
ADD COLUMN IF NOT EXISTS last_attempt_id VARCHAR(80);

ALTER TABLE outbox_events
ADD COLUMN IF NOT EXISTS last_error VARCHAR(250);
```

An outbox worker claims up to 50 events:

```sql
WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE state IN ('PENDING', 'UNKNOWN')
       OR (state = 'IN_FLIGHT' AND lease_until < now())
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 50
)
UPDATE outbox_events AS o
SET state = 'IN_FLIGHT',
    attempt_count = attempt_count + 1,
    lease_until = now() + INTERVAL '30 seconds',
    updated_at = now()
FROM picked
WHERE o.event_id = picked.event_id
RETURNING o.event_id, o.payload_json, o.attempt_count;
```

**Production needs more:** a transaction wrapping claim, lease owner/version fencing, jitter/backoff, retry limits, dead-letter/manual intervention, and lock-contention control. After claiming, each publish attempt gets a unique `attemptId` stored in `last_attempt_id`; confirm DB updates must verify the active attempt/lease generation.

### 21.3. Recording Attempt Outcomes with Fencing

```sql
-- Example: update only if the callback matches the attempt currently owning the row.
UPDATE outbox_events
SET state = 'CONFIRMED',
    lease_until = NULL,
    updated_at = now(),
    last_error = NULL
WHERE event_id = :event_id
  AND last_attempt_id = :attempt_id
  AND state = 'IN_FLIGHT';
```

Record `UNKNOWN`, `RETURNED`, and `NEGATIVE` with audit history to distinguish retry causes. If a **late** callback from attempt A1 arrives after A2 claimed the row, prevent A1 from overwriting A2's state while still retaining evidence that A1 may have confirmed. Business reconciliation must handle the fact that multiple attempts of the same `eventId` may reach the broker.

Never set `state='CONFIRMED'` merely because `channel.basicPublish(...)` returned; that violates protocol semantics.

### 21.4. Why Should You Not Blindly Retry Every `RETURNED`?

`RETURNED` typically indicates a topology/routing bug or policy mismatch rather than a transient network blip. Fast-retrying the same bad routing key wastes resources in a useless loop. Move the event to `NEEDS_ROUTING_FIX`, alert the owner, fix the exchange/binding, and replay under control. For broker `NACK` or `UNKNOWN`, apply capped exponential backoff and escalate to DLQ/manual intervention once beyond SLA.

### 21.5. Outbox Retention

If outbox rows are deleted **immediately** upon broker confirm, and the entire RabbitMQ cluster subsequently loses message data before the consumer DB commits, no replay source remains. Retain an event journal/archive per business RPO/retention policies or rely on another authoritative source of truth. Never confuse `producer CONFIRMED` with `consumer DB COMMITTED`.

## 22. 60-Scenario Test Matrix

### 22.1. Publisher — 15 Cases

| ID | Injection / condition | Expectation to prove |
| --- | --- | --- |
| PUB-01 | Normal persistent publish → durable queue | Confirm ACK, no return |
| PUB-02 | Publish to existing exchange with no binding, `mandatory=true` | `basic.return NO_ROUTE`, confirm may ACK |
| PUB-03 | No binding, `mandatory=false` | Confirm may ACK while message is dropped/unroutable |
| PUB-04 | Non-existent exchange | Channel-level error; do not confuse with NO_ROUTE |
| PUB-05 | Disable proxy before `newConnection` | Initial connection fails, outbox stays pending |
| PUB-06 | TCP cut mid-`basicPublish` | `UNKNOWN`; assume neither lost nor succeeded |
| PUB-07 | Broker receives E, downstream confirm delayed | Consumer receives E while publisher sees no confirm |
| PUB-08 | Confirm delayed then publisher link cut | `UNKNOWN`; retry E with same `eventId` |
| PUB-09 | Retry same `eventId` after `UNKNOWN` | Duplicate deliveries possible, unique DB effect |
| PUB-10 | Confirm ACK received before consumer commits | Outbox evidence distinct from business completion |
| PUB-11 | Real broker protocol NACK | `NEGATIVE`, retry policy; avoid destructive forced NACK |
| PUB-12 | Spring future `isAck=false` due to channel closure | Distinguish client-synthesized NACK vs. broker NACK |
| PUB-13 | Confirm callback arrives late after deadline | Outbox fencing/attempt history stays intact |
| PUB-14 | Concurrent publishes on shared raw Channel | Test detects unsafe interleaving; use dedicated channels |
| PUB-15 | Client automatic recovery after TCP reset | Publishes are not auto-replayed; outbox owns retries |

### 22.2. Consumer — 15 Cases

| ID | Injection / condition | Expectation to prove |
| --- | --- | --- |
| CON-01 | Manual ACK after DB commit | Unique effect=1, outstanding returns to 0 |
| CON-02 | TCP loss before DB commit, rollback | Redelivery, next attempt commits |
| CON-03 | TCP loss after DB commit but before ACK | Redelivery, duplicate skipped, effect=1 |
| CON-04 | TCP loss immediately after ACK write | Redelivery or no redelivery both valid, effect=1 |
| CON-05 | Consumer `autoAck=true` then crash before DB | Risk of losing business event |
| CON-06 | ACK before DB commit then DB fails | Broker may not redeliver; anti-pattern |
| CON-07 | Channel closes with Unacked | Broker requeues outstanding |
| CON-08 | Delivery tag from old channel ACKed on new channel | Protocol violation; must use new tag on redelivery |
| CON-09 | Double ACK same tag | `PRECONDITION_FAILED unknown delivery tag` |
| CON-10 | Concurrent workers using `basicAck(multiple=true)` | Can prematurely ACK lower tags; caught by test |
| CON-11 | High prefetch, DB pool exhausted | Unacked climbs; requires backpressure |
| CON-12 | Consumer NACK `requeue=false`, valid DLX | Event reaches DLQ |
| CON-13 | Consumer NACK `requeue=true` infinitely | Hot loop; must enforce bounded retries |
| CON-14 | Event ID already in inbox | Skip side effect, ACK new delivery |
| CON-15 | Lost ACK when DB commit outcome is unknown | Verify DB transaction outcome; never ACK blindly |

### 22.3. Fault Injection / Network — 10 Cases

| ID | Injection / condition | Expectation to prove |
| --- | --- | --- |
| NET-01 | Toggle `pub` only | Consumer link unaffected |
| NET-02 | Toggle `con` only | Publisher confirms unaffected if broker is healthy |
| NET-03 | Toxic downstream delay on `pub` | Confirm/control frames delayed; do not assume confirm-only |
| NET-04 | Toxic upstream delay on `pub` | `basic.publish` reaches broker slowly; observe outcome |
| NET-05 | Toggle both links | Outbox pending, consumer requeues, system recovers |
| NET-06 | Proxy cut before broker detects dead TCP | Bounded wait/explicit close in deterministic tests |
| NET-07 | Toxiproxy reset in `@AfterEach` | One test never leaks faults into the next |
| NET-08 | Test relying on `sleep` timing | Flaky; replace with barriers/latches and observers |
| NET-09 | Client connects bypassing proxy | Fault injection ineffective; preflight must fail |
| NET-10 | Proxy control API exposed outside localhost | Safety/security failure |

### 22.4. Spring AMQP — 10 Cases

| ID | Injection / condition | Expectation to prove |
| --- | --- | --- |
| SPR-01 | `publisher-confirm-type=correlated` | `CorrelationData` future receives outcome |
| SPR-02 | `publisher-returns=true` + mandatory | Return callback/`getReturned()` reports `NO_ROUTE` |
| SPR-03 | Confirm ACK paired with `basic.return` | Not marked as routed success |
| SPR-04 | `RabbitTemplate.send()` returns locally | Not marked broker accepted |
| SPR-05 | Future timeout | `UNKNOWN`, outbox retries; late callbacks handled |
| SPR-06 | Spring AUTO listener succeeds | Container ACKs after method returns |
| SPR-07 | Spring AUTO + raw manual ACK | Double-settlement; prohibited |
| SPR-08 | Spring MANUAL ACK after DB commit | Single ACK on matching channel |
| SPR-09 | Spring async listener future | Framework completion ACKs/NACKs; no double ACK |
| SPR-10 | Spring reconnect between commit/ACK | Inbox deduplicates; tags never carried across recovery |

### 22.5. Quorum / Operations — 10 Cases

| ID | Injection / condition | Expectation to prove |
| --- | --- | --- |
| OPS-01 | Classic durable queue on one-node broker | Tests local reliability; never infer HA |
| OPS-02 | 3-member quorum, leader loss | 2/3 remain, leader re-election and `UNKNOWN` retries |
| OPS-03 | Quorum loses 2 members (simulated only, never on shared cluster) | Lacks majority; writes do not confirm |
| OPS-04 | RabbitMQ 4.3+ quorum consumer timeout | Consumer cancel/requeue per supported client behavior |
| OPS-05 | Repeated channel crashes and delivery-limit | Inspect DLQ/failure counts; do not assume lost message |
| OPS-06 | Broker disk alarm mid-burst | Publishers blocked; resolve capacity/ingress |
| OPS-07 | DLQ missing binding | NACK `requeue=false` may discard; test topology |
| OPS-08 | Outbox lease expires before late confirm | Fencing/attempt correlation stays intact |
| OPS-09 | Test RTO measured solely by Pod Ready | Fail; must measure business event completion |
| OPS-10 | Recovery state after all faults cleared | Source IDs reconciled, unique effects, no stuck backlog |

**Total: 60 cases** (15 + 15 + 10 + 10 + 10). Real regression suites need not run every case on every commit; split into smoke/CI/nightly/chaos drills while preserving core integrity verification.

## 23. Experiments Must Distinguish *Observed* from *Inferred*

### 23.1. Examples of Invalid Conclusions

| Observation | Wrong conclusion | Correct conclusion |
| --- | --- | --- |
| `basicPublish` returns | Broker definitely persisted it | Frames written to client path; confirm still required |
| No confirm within 3 seconds | Broker definitely missed the message | Outcome is `UNKNOWN` |
| `confirm ack` | Consumer definitely committed DB | Broker accepted publish per queue semantics |
| `confirm ack` + `basic.return` | Event delivered successfully | Failed to route to any queue |
| `basicAck` does not throw | Broker definitely received ACK | Consumer ACK has no ACK-of-ACK |
| `redelivered=false` | Brand-new business eventId | Duplicate publish created a new message with same eventId |
| `messages_ready=0` | Zero remaining work | May be Unacked or not yet published |
| `messages_unacknowledged=0` | All DB commits finished | Could be autoAck, early ACK, or timeout/requeue |
| Unique DB row count matches | Zero duplicate deliveries | Deduplication may have skipped multiple attempts |
| Queue/exchange present after restore | Old messages recovered | Definitions-only restore holds no payloads |
| Connection auto-recovered | Unconfirmed publishes replayed | Java Client does not buffer/retransmit |
| No exceptions in logs | Zero data gaps | Must reconcile event IDs and business effects |

### 23.2. Review Principle

**Measure event IDs across all three stores:**

1. **Producer source:** committed outbox/journal events.
2. **RabbitMQ:** accepts/confirms, queues, DLQ, deliveries/redeliveries.
3. **Consumer business DB:** inbox/unique committed effects.

No single store alone can reliably deduce the state of all three across network partitions. An experiment succeeds when learners explain these observability limits rather than trying to force a fixed duplicate count.

## 24. GameDay Runbook from Preflight to Postflight

### 24.1. Preflight: Only Inject When Ready

1. **Correct environment:** Docker Compose lab or dedicated RabbitMQ test cluster; never overlap production credentials/endpoints.
2. **Correct topology:** exchanges, bindings, work queue, and DLQ have expected names and arguments.
3. **Correct proxies:** producer points only to `pub:8666`, consumer only to `con:8667`.
4. **Correct auth:** test service user has `write` on exchange, `read` on queue, and scoped vhost.
5. **Correct data:** generated event IDs are unique, PII-free, and DB outbox/inbox schemas exist.
6. **Correct ACK modes:** publisher confirm mode active, `mandatory=true`; consumer manual ACK, bounded prefetch.
7. **Correct logs:** `eventId`, `attemptId`, channel connection/session, confirm/return, delivery tag, and DB commit logged.
8. **Correct safety budget:** capped event count, fault duration, retries, disk/RAM, and rollback triggers.
9. **Clean baseline:** zero stale toxics, stale test connections, or broken queues from prior runs.
10. **Clear roles:** one person controls faults, one observes consumer/DB, and one evaluates invariants.

### 24.2. Loop Timeline Template

```text
T0  Baseline: RabbitMQ, PostgreSQL, proxies ready
T1  Outbox event E created, DB committed
T2  Producer AMQP connected, confirm.select active
T3  Inject fault (before publish / after publish / before ACK)
T4  Observe broker queues and independent consumer/DB
T5  Record publisher state CONFIRMED/RETURNED/NEGATIVE/UNKNOWN
T6  Restore proxy or reconnect client
T7  Replay pending/UNKNOWN same eventId with bounded backoff
T8  Consumer idempotent processing/ACK, DLQ triage
T9  Compare outbox IDs vs processed IDs vs business effects
T10 All settled, stop fault injection and capture report
```

Not every test needs all ten steps; the essential rule is **placing observation points outside the disconnected actor**, otherwise you cannot know what the broker or DB actually did.

### 24.3. Postflight: Five Required Verification Groups

**A — Broker and Connections**

- RabbitMQ process healthy, AMQP listeners active.
- Both `pub` and `con` Toxiproxy links enabled, zero lingering toxics.
- Fresh publisher/consumer connections re-established, no 406 channel errors.
- Resource alarms (disk/memory) not ignored.

**B — Publisher**

- All outbox `eventId`s properly classified; zero `PENDING/UNKNOWN` stuck past approved deadlines.
- `RETURNED` events have owners/routing fixes, never marked `CONFIRMED_ROUTED`.
- Confirm ACK/NACK correlated via `attemptId`; late callbacks do not corrupt state.
- Publisher not trapped in a retry storm from a transient glitch.

**C — Consumer**

- Work queue `Ready/Unacked` return to steady thresholds.
- Dedupe counts and redeliveries reported, never silently dropped.
- Consumer never ACKs before DB commit.
- DLQ has an owner, tracked message age, and replay plan if populated.

**D — Business DB**

- Source unique `eventId` set reconciled against processed/effects sets.
- Each business `eventId` has **at most one** side effect.
- No source-committed `eventId` remains missing at the destination indefinitely outside policy.
- Unprocessable event IDs hold an owned terminal state; never claim zero-loss without evidence.

**E — Evidence and Cleanup**

- Archive test results (pass/fail), test event IDs, logs/traces, and fault timestamps.
- Mark "inconclusive timing" runs to improve fixtures instead of faking PASS.
- Clear test toxics, close connections, and retain DB evidence until review finishes.
- To reset the lab completely, verify every project volume **belongs exclusively to the lab**.

### 24.4. Set-Difference Verification SQL

```sql
-- Events committed at producer lacking a consumer inbox row:
SELECT o.event_id
FROM outbox_events o
LEFT JOIN processed_events p ON p.event_id = o.event_id
WHERE p.event_id IS NULL
ORDER BY o.event_id;

-- Effects lacking a corresponding source outbox row (unexpected):
SELECT b.event_id
FROM business_effects b
LEFT JOIN outbox_events o ON o.event_id = b.event_id
WHERE o.event_id IS NULL;

-- Inbox committed without a business effect (transaction boundary violation):
SELECT p.event_id
FROM processed_events p
LEFT JOIN business_effects b ON b.event_id = p.event_id
WHERE b.event_id IS NULL;

-- Rows by outcome for incident timeline:
SELECT state, COUNT(*) AS n, MIN(created_at), MAX(updated_at)
FROM outbox_events
GROUP BY state
ORDER BY state;
```

**Interpretation:** In partial-publish tests, missing rows are temporarily expected. After faults clear and recovery deadlines pass, missing rows must drop to 0 or have documented terminal outcomes. Production setups may involve multiple business endpoints, archival/retention, and inbox workers; adapt queries to your data contract rather than copying verbatim.

## 25. Troubleshooting: When Results Differ from Expectations

| Symptom | Likely cause | Right direction to check |
| --- | --- | --- |
| `curl.exe /proxies` does not return JSON | Toxiproxy not ready or port 8474 occupied | `docker compose ps` and logs |
| Proxy creation fails with duplicate name | `pub/con` left over from earlier run | `GET /proxies`; reuse or reset lab only |
| Publisher still confirms after disabling `pub` | Client bypassed proxy or confirm arrived before cut | Connection endpoint and T0–T3 timeline |
| Publisher fails to connect even in baseline | Proxies not created, wrong credentials/vhost | Proxy GET, AMQP login, compose config |
| 60s toxic causes immediate broker disconnect | Heartbeats/control frames also delayed | Use shorter observation windows; don't assume confirm-only blocking |
| Consumer misses E-201 | Publish didn't reach broker, wrong binding, or consumer off | Queue Ready, returns, independent consumer logs |
| Publisher times out yet consumer committed E-201 | Expected ambiguous outcome | Keep `UNKNOWN`, retry same `eventId` |
| Producer confirms ACK yet queue Ready=0 | Consumer already ACKed or message routed elsewhere | DB processed table and routing metadata |
| Confirm ACK received yet consumer hasn't received | Consumer offline/backlog/DB; confirms are orthogonal | Queue Ready/Unacked and listener logs |
| `NO_ROUTE` despite queue existing | Binding/routing key mismatch | `list_bindings`, not just `list_queues` |
| Non-existent exchange, channel 404/406 | Protocol exception distinct from NO_ROUTE | Broker reply-text and topology declarations |
| Consumer proxy cut yet Unacked stays un-requeued | Broker hasn't detected dead TCP/channel yet | Explicit client close in tests, heartbeat/prefetch |
| Lab C shows no redelivery | ACK sent/received before cut or autoAck enabled | Gate placement, manual ACK, event timeline |
| Lab F has DB row despite expecting rollback | Transaction committed before cut or auto-commit on | DB isolation/connection logs, fixture latch |
| E-301 processed twice | Inbox check and business effect not atomic | Unique constraint + single transaction |
| `processed_events`=1, `business_effects`=0 | Inbox insert and side effect in separate transactions | Fix DB transaction boundary |
| Two publish attempts yet 1 delivery | One attempt never reached broker or consumer/TTL differed | Confirms/returns, source/queue logs |
| Two deliveries yet both show `redelivered=false` | Two publish attempts created two distinct messages | Dedupe by `eventId`, never by `redelivered` flag |
| `basicAck` returned yet event requeued | ACK lost during connection drop | DB idempotency, channel logs |
| Consumer `unknown delivery tag` | Double ACK, wrong channel, autoAck mode, `multiple=true` race | Trace exact channel/tag |
| Spring `isAck=false` on connection loss | Framework-synthesized negative result | Inspect `cause`; don't assume broker NACK |
| Spring `getReturned()` null despite bad route | Mandatory/returns disabled or wrong `CorrelationData` | Validate settings and unique ID |
| Spring AUTO listener calls `basicAck` | Double settlement | Use container ACK in AUTO or switch to MANUAL |
| Worker retries spawn thousands of pending futures | Missing bounded executor/lease/backoff | Bound concurrency/prefetch |
| Connection auto-recovers yet outbox rows stay stuck | Java Client does not auto-replay publishes | Dispatcher retries and reclaims leases |
| Quorum failover test retains majority? | Only one member lost; metadata vs. queue majorities differ | `quorum_status` and cluster status |
| Quorum message moves to DLQ after crashes | Delivery limit triggered | Track failed/acquired counters and DLQ ownership |
| Disk alarm mid-burst | Backlog, outbox replay, quorum logs | Throttle ingress, add capacity |
| DB has 100 effects while outbox still shows `UNKNOWN` | Outbox callbacks/leases unreconciled | EventId reconciliation, retry/backoff; never mark blind success |
| `compose down -v` wiped evidence | Lab volumes deleted before saving report | Restore or note lost evidence; fix cleanup workflow |

### 25.1. Safe Read-Only Lab Inspection Commands

```bash
docker compose ps
docker compose logs --tail=100 rabbitmq
docker compose logs --tail=100 toxiproxy
docker compose logs --tail=100 postgres

curl.exe -sS http://127.0.0.1:8474/proxies

docker compose exec rabbitmq rabbitmqctl list_queues -p /lab \
  name messages_ready messages_unacknowledged consumers

docker compose exec rabbitmq rabbitmqctl list_bindings -p /lab \
  source_name destination_name destination_kind routing_key
```

Do not fetch payloads via Management "Get messages" on test queues actively served by consumers unless you understand its requeue/ack impact; it mutates queue state and skews measurements.

### 25.2. PowerShell-Native Commands for Proxy Control

Since many Java developers work on Windows, here are equivalent commands avoiding `curl.exe` quoting issues:

```powershell
$base = "http://127.0.0.1:8474"

# Disable pub:
Invoke-RestMethod -Method Patch -Uri "$base/proxies/pub" `
  -ContentType "application/json" `
  -Body (@{ enabled = $false } | ConvertTo-Json -Compress)

# Enable pub:
Invoke-RestMethod -Method Patch -Uri "$base/proxies/pub" `
  -ContentType "application/json" `
  -Body (@{ enabled = $true } | ConvertTo-Json -Compress)

# Inspect both proxies:
Invoke-RestMethod -Method Get -Uri "$base/proxies"
```

In **PowerShell**, the line continuation character is a backtick (as shown in the code block); in **Bash**, it is a backslash. Pasting multi-line Bash commands into PowerShell without converting syntax will fail. Match commands to your shell rather than blaming the Toxiproxy API.

## 26. RPO, RTO, and Reconnection Recovery Capability

### 26.1. RPO in This Lab

When the producer's `outbox_events` remains intact, the consumer enforces inbox idempotency, and outbox retention is sufficient:

- During temporary broker outages, **business source events** recover by republishing the same `eventId`.
- This resilience is a property of the **end-to-end architecture**, not publisher confirms or RabbitMQ durability alone.
- If the source DB/outbox is also lost without backups/journals, zero data loss cannot be claimed.
- If outbox rows are deleted right after publisher confirm and broker data is later lost before consumer commit, replay capability is lost.

Evaluate **RPA** (recovery point achieved) by checking the set of source-committed `eventId`s that cannot be recovered, rather than merely counting messages in RabbitMQ.

### 26.2. RTO Does Not End When the AMQP Port Reopens

```text
T0  Fault starts
T1  Broker/DB remain or become available
T2  Publisher proxy restored, client reconnects
T3  Consumer proxy restored, client reconnects
T4  All required outbox events confirmed/routed or terminally classified
T5  All required unique event IDs committed at consumer DB
T6  DLQ and remaining errors triaged, business SLO met
```

Actual recovery time (**RTA**) must be measured through **T5/T6**, not T2. If a client reconnects in 1 second while a 10,000-event outbox backlog takes 3 minutes to drain, business recovery was not 1 second.

### 26.3. Estimating Replay Load

Suppose while the broker is unreachable:

- Producer generates **200 events/s**;
- Outage lasts **60 seconds**;
- Average payload is **2 KiB**;
- Durable outbox holds all events.

```text
Events to replay ≈ 200 × 60 = 12,000 events
Raw payload      ≈ 12,000 × 2 KiB = 24,000 KiB ≈ 23.4 MiB

When writing to a 3-member quorum queue:
  Replica payload writes total roughly ~70 MiB across all three members
  (excluding Raft metadata/logs/indexes, retries, dead-lettering, memory,
   normal live traffic, or network replication overhead).
```

This is a **rough capacity estimate**, not a measured disk footprint. Rate-limit replays so network recovery does not trigger a RabbitMQ disk alarm, DB saturation, or a consumer retry storm.

### 26.4. Key Metrics to Track

| Metric | Why measure it |
| --- | --- |
| Publisher confirm p95/p99 | Broker acceptance latency, spikes after faults |
| `UNKNOWN` outbox age | Detects stuck retries/reconciliation |
| Outbox pending/lease-expired count | Dead workers or lost callbacks |
| Connection/channel reopens | Diagnoses recovery storms |
| Queue Ready/Unacked age/count | Backlog and consumer in-flight depth |
| Consumer processing p95 / DB tx p95 | Downstream bottlenecks |
| Redeliveries/duplicate skips | At-least-once behavior after disconnects |
| DLQ age/count | Poison/retry failures needing owners |
| Unique processed event IDs/s | True business throughput |
| Fault start → business caught-up | Accurate GameDay RTA |

Never use `eventId` or `deliveryTag` as Prometheus labels due to high cardinality. Place them in structured logs governed by privacy policies for per-event tracing.

## 27. Lab Acceptance Checklist

### 27.1. Environment and Safety

- [ ] Toxiproxy control API bound strictly to localhost/lab network.
- [ ] Producer connects through `pub`, consumer through `con`, never bypassing.
- [ ] RabbitMQ, PostgreSQL, exchanges, bindings, queues, DLX, and DLQ match lab scope.
- [ ] Zero production credentials, real business payloads, or PII used.
- [ ] Durable source journal/outbox storing unique `eventId`s.
- [ ] Controlled test hooks/latches at commit/ACK boundaries.
- [ ] Explicit stop conditions for disk, CPU, retries, and blast radius.
- [ ] Every test has deadlines, cleanup, and captured evidence.

### 27.2. Publisher

- [ ] `confirmSelect`/correlated confirms enabled.
- [ ] Persistent messages + durable queues, with guarantee scope understood.
- [ ] `mandatory` enabled and `basic.return` handled independently of confirms.
- [ ] Correlated `publishSeqNo`, `attemptId`, and stable `eventId`.
- [ ] `basicPublish` returning never treated as broker ACK.
- [ ] Timeouts/TCP resets before confirm recorded as `UNKNOWN`.
- [ ] Retries keep the same `eventId`, use a fresh `attemptId`, and apply bounded backoff.
- [ ] Late callbacks/lease expirations do not corrupt event state.
- [ ] No direct retry publishing inside raw Java I/O callbacks.
- [ ] Spring `CorrelationData.getReturned()` checked before declaring routed success.
- [ ] Framework-synthesized negative results never conflated with protocol broker NACKs.

### 27.3. Consumer

- [ ] `autoAck=false` on manual Java Client consumers.
- [ ] Spring AUTO and MANUAL maintain a single ACK owner.
- [ ] DB commits before consumer ACK.
- [ ] Inbox unique `eventId` and business effect share the same DB transaction.
- [ ] Redelivery after connection drop never double-applies side effects.
- [ ] ACK sent on the exact delivery tag/channel; old tags never reused after reconnect.
- [ ] Never batch-ACK lower uncommitted tags in worker pools.
- [ ] Bounded retry/backoff and DLQ configured for poison messages.
- [ ] Prefetch/concurrency sized to DB pool, preventing unbounded Unacked.
- [ ] `redelivered` flag never substituted for business deduplication.

### 27.4. Per-Lab Outcomes

- [ ] **Lab A:** three baseline events confirmed, committed, and ACKed.
- [ ] **Lab B:** broker received E-201 while publisher missed confirm; retry with same `eventId` caused zero double effects.
- [ ] **Lab C:** E-301 committed before lost ACK; redelivery occurred yet effect remained once.
- [ ] **Lab D:** `basic.return NO_ROUTE + confirm ACK` classified as `RETURNED`.
- [ ] **Lab E:** initial connection failure distinguished from post-publish ambiguity.
- [ ] **Lab F:** failure before DB commit rolled back; redelivery performed the first commit.
- [ ] **Lab G:** 100 unique event IDs reconciled across flaky network toggles.
- [ ] **Lab H:** producer NACK, consumer NACK, and DLQ distinguished; poison messages do not hot-loop.
- [ ] **Quorum extension:** 3 members/majority/leader health verified if failover tested.

### 27.5. Postflight

- [ ] Proxies re-enabled, toxics cleared.
- [ ] Zero unexplained missing source `eventId`s.
- [ ] Every business `eventId` has at most one committed side effect.
- [ ] Pending/UNKNOWN outbox rows reconciled or assigned terminal state owners.
- [ ] Work queue Ready/Unacked and DLQ age back within approved thresholds.
- [ ] Evidence gathered for publisher confirms, consumer ACKs, retries, and reconnects.
- [ ] Report includes RPA/RTA, actual observations, test failures, and remediation actions.
- [ ] Compose volumes preserved until review completes.

## 28. Self-Check Questions with Answers

1. **Does publisher confirm prove the consumer committed the DB?** — No; confirm only acknowledges broker acceptance per queue semantics.
2. **Does consumer ACK notify the publisher?** — No; the two mechanisms are independent.
3. **Does `basicPublish` returning mean the broker definitely stored the message?** — No.
4. **Should an unconfirmed publish after a TCP drop be treated as failed?** — No; its outcome is `UNKNOWN`.
5. **Why can retrying `UNKNOWN` cause duplicates?** — The broker may have accepted the message while only the confirm was lost.
6. **How do you prevent duplicate business side effects?** — Stable `eventId` + inbox unique constraint + transaction.
7. **Why use `attemptId` in addition to `eventId`?** — To correlate each publish attempt while keeping event identity stable across retries.
8. **What does publisher confirm `ack` paired with `basic.return` mean?** — The exchange could not route to any queue per `mandatory`; not a routed success.
9. **Can `mandatory=false` with an unroutable message still give confirm ACK?** — Yes, yet the message is dropped.
10. **Which Java API enables confirms?** — `channel.confirmSelect()` on the publisher channel.
11. **When is the publisher sequence number retrieved?** — `getNextPublishSeqNo()` right before `basicPublish`.
12. **Should multiple producer threads share one raw Channel?** — No; use dedicated channels per owner or a leased pool.
13. **Does Java Client automatic recovery replay all unconfirmed publishes?** — No; the application must manage an outbox and retries.
14. **Does an initial `newConnection` failure trigger recovery for a non-existent connection?** — No.
15. **Should consumer ACK be sent before or after DB commit?** — After commit.
16. **What happens to Unacked deliveries when a consumer connection drops?** — The broker requeues them once it detects closure/loss.
17. **What happens if DB commits and then the ACK is lost?** — Redelivery may occur; the inbox must skip the side effect.
18. **If TCP drops right after sending ACK, did the broker definitely receive it?** — Uncertain; consumers have no ACK-of-ACK.
19. **Why must tests cutting the link after writing ACK not assert redelivery always occurs?** — The ACK may have reached the broker before the disconnect.
20. **Is a delivery tag an `eventId`?** — No; it is valid only on the channel that received the delivery.
21. **Does the second arrival of the same business `eventId` always have `redelivered=true`?** — No; a duplicate publish creates a new message that can have `redelivered=false`.
22. **Why use two proxies?** — Independent fault injection on publisher and consumer paths.
23. **Which direction is `downstream` in Toxiproxy?** — Broker/server → client.
24. **Does downstream delay affect only confirm frames?** — No; it also delays control frames and heartbeats.
25. **Why place a latch before consumer ACK?** — To create a deterministic fault window instead of fragile sleeps.
26. **How can you verify the broker received an event when the publisher missed confirm?** — An independent observer/consumer on the other proxy plus DB/eventId evidence.
27. **Does `messages_ready=0` prove all events are processed?** — No; check Unacked and source/DB states too.
28. **Where must inbox and business effect writes reside?** — In the same DB transaction.
29. **What happens if the inbox insert commits and the effect fails afterward?** — Risk of lost side effects; rollback must be atomic.
30. **If consumer DB fails, should you ACK as success?** — No.
31. **Does `basicNack(tag,false,false)` always place messages in the DLQ?** — No; a valid DLX/binding is required, otherwise messages can be discarded.
32. **Does a single-member RabbitMQ quorum queue provide node-failure HA?** — No.
33. **How many member losses can a 3-member quorum queue tolerate with a 2/3 majority?** — Normally one.
34. **What can RabbitMQ 4.3+ quorum consumer timeouts do?** — Cancel the consumer if supported, or close the channel in applicable cases, followed by redelivery.
35. **Is Spring `AcknowledgeMode.AUTO` equivalent to broker `autoAck=true`?** — No; the Spring container ACKs when the listener returns normally.
36. **What should a Spring MANUAL listener accept?** — The delivery's `Channel` and `AmqpHeaders.DELIVERY_TAG`.
37. **What is Spring `CorrelationData.getFuture()` for?** — Observing the confirm outcome of a publish attempt.
38. **Is a failed Spring confirm future always a broker protocol NACK?** — No; the framework can synthesize one on connection closure.
39. **Does test RTO end when RabbitMQ's TCP port reopens?** — No; when unique business events are processed and SLOs stabilize.
40. **What is the primary pass criterion of this entire lesson?** — Every in-scope source event is processed or terminally classified, with zero double business effects despite retries and redeliveries.

## 29. Summary

Experiments show that **publisher confirms** and **consumer ACKs** only reduce uncertainty on individual hops of a distributed system; they never create an atomic transaction spanning database and broker.

- **Publisher network loss around confirm:** if no confirm is observed, the state is **UNKNOWN**, not definitively failed. Retrying with the same `eventId` can duplicate deliveries, requiring an outbox and idempotency.
- **Consumer network loss around ACK:** if the DB commits before ACK and the connection drops, the broker may redeliver. A consumer inbox with a unique constraint prevents duplicate business execution.
- **`mandatory` and returns:** a confirm ACK can accompany `NO_ROUTE`, so check **both confirm and return** when routing is required.
- **Java Client/Spring AMQP:** manage channels and ACK ownership properly, never expect auto-reconnect to replay publishes, and never ACK before DB commit.
- **Toxiproxy/JUnit fault injection:** construct clear observation points and assert **data invariants**, rather than forcing network-timing-dependent results into brittle expectations.
- **Quorum and operations:** majority/leader failover provides cluster HA within scope, yet never replaces source events, outbox retention, DLQ policies, backups, or business reconciliation.

**A reliable system does not necessarily "deliver every message once"; it proves that even when messages are re-sent or redelivered, required business side effects happen accurately and remain auditable.**

## References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): two independent ACK paths, timing, mandatory returns, requeue/redelivery, publisher confirm semantics.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): TCP drops, retransmitting unconfirmed messages, duplicates, and idempotency.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): confirms, routing, mandatory flag, publisher reliability.
- [RabbitMQ — Tutorial 7 (Java Publisher Confirms)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): `confirmSelect`, `waitForConfirms`, async callbacks, publish sequence mapping.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): automatic connection/channel recovery, no publish buffering, channel thread safety.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): manual ACK, consumer timeout, cancellation, and 4.3+ quorum-specific behavior.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum durability, majority, delivery-limit, dead-lettering.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject/nack, DLX routing, and data safety.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): node identity, availability, networking, and cluster recovery.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue Ready/Unacked, node/connection metrics, diagnostics.
- [Spring AMQP — AmqpTemplate (Publisher Confirms/Returns)](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData`, returns, ACK/NACK callbacks.
- [Spring AMQP — Asynchronous Listener Returns](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): MANUAL acknowledgement semantics with async completion.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): AUTO/MANUAL/NONE, prefetch/concurrency/requeue.
- [Spring Boot — RabbitMQ AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): connection properties, listener configuration, confirms/returns.
- [Shopify — Toxiproxy](https://github.com/Shopify/toxiproxy): HTTP API, proxy enabled, one-way latency toxics, upstream/downstream semantics.
- [Testcontainers — Toxiproxy Module](https://testcontainers.com/modules/toxiproxy/): Java test network fault injection tooling.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): lifecycle, timeouts, assertions, and integration tests.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row-level locks, transaction semantics.
- [PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html): unique constraints/`ON CONFLICT` for consumer inbox deduplication.
