# Publisher Confirms, Outbox Marking, and Duplicate Publishes in RabbitMQ

## 1. Context and Objectives

An asynchronous system has two services:

- **Order Service** manages order state in PostgreSQL.
- **Billing Service** consumes `OrderPaid` from RabbitMQ to issue an invoice.

When payment succeeds, Order Service must do **two things**: write `orders.status='PAID'` to its database and emit the `OrderPaid` event. If the DB write commits and publishing fails, Billing never knows to create the invoice. If publishing succeeds and the DB transaction rolls back, Billing may issue an invoice for a state that never existed.

A **transactional outbox** solves **creating the business change and the event-emission intent in the same DB transaction**. Yet when the **outbox relay** forwards events to RabbitMQ, it must decide:

1. When is a message considered **successfully published**?
2. When can an outbox row transition to **SENT/PUBLISHED**?
3. What happens if RabbitMQ received the message but the publisher confirm was lost?
4. What happens if the broker confirmed yet the relay crashed **before marking `SENT`**?
5. How does the consumer avoid creating **two invoices** when the relay resends the same event?

This is the direct topic **"Publisher Confirms, Outbox Marking, and Duplicate Publishes"** in the **Business Consistency** chapter. It belongs to module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous messaging with RabbitMQ, understanding exchanges/queues/bindings/routing, programming with Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, flow control, security, and cluster operations.

### After studying this lesson, you will be able to

1. Distinguish **DB commit**, **AMQP publisher confirm**, **mandatory/`basic.return`**, **outbox `SENT`**, and **consumer ACK**.
2. Design a proper transaction storing **business state + outbox row**.
3. State the invariant: only mark an outbox row `SENT` after obtaining **evidence that the broker accepted the publish** and routing satisfied the contract.
4. Recognize that an **UNKNOWN confirm** does not mean NACK, and resending can generate duplicates.
5. Explain why **`SENT`** is not proof that the consumer processed the event.
6. Build a relay using `SELECT ... FOR UPDATE SKIP LOCKED`, leases, claim tokens, and backoff retries.
7. Write RabbitMQ Java client/JDBC and Spring AMQP code correlating confirms/returns with outbox IDs.
8. Preserve the **logical event ID** across retries, recovery, resends, and DLQ replays.
9. Pair with a consumer **transactional inbox/idempotency** check to achieve non-duplicating business effects.
10. Test crash points and monitor outbox lag, `UNKNOWN` outcomes, duplicate ratios, and misrouting.

> Scope: RabbitMQ AMQP 0-9-1, publisher confirms, and Java/Spring AMQP. PostgreSQL examples use PostgreSQL-specific transaction/row-locking mechanisms; on other databases, use equivalent concurrency primitives. Never label this "exactly-once delivery": the goal is **controlled at-least-once publishing + idempotent business effects**.

## 2. The Dual-Write Problem: Why a Transactional Outbox Is Needed

### 2.1. Wrong approach A — commit DB then publish directly

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as Order DB
    participant R as RabbitMQ
    API->>DB: UPDATE order status=PAID
    DB-->>API: COMMIT OK
    Note over API: Crash right here
    API--xR: Publish OrderPaid never occurs
    Note over DB,R: DB shows PAID yet Billing never gets the event
```

Even with publisher confirms enabled, execution never reached the publish call, so confirms cannot save it. A reconciliation job helps, yet structurally a **non-atomic gap exists between DB and broker**.

### 2.2. Wrong approach B — publish first, then commit DB

```mermaid
sequenceDiagram
    participant API as Order API
    participant R as RabbitMQ
    participant DB as Order DB
    API->>R: Publish OrderPaid
    R-->>API: Publisher confirm ACK
    API->>DB: UPDATE order
    DB-->>API: ROLLBACK / DB down
    Note over R,DB: Billing may process an event for uncommitted state
```

A publisher confirm only proves the broker took responsibility under publish semantics; it **does not commit the DB transaction**.

### 2.3. Right approach — one DB transaction writing business state and outbox intent

```mermaid
flowchart LR
    API["Order API"] --> TX["BEGIN DB transaction"]
    TX --> O["UPDATE orders<br/>PAID"]
    O --> OB["INSERT outbox<br/>OrderPaid(E-500)"]
    OB --> COMMIT["COMMIT same transaction"]
    COMMIT --> RELAY["Outbox Relay<br/>poll/claim"]
    RELAY --> P["basic.publish<br/>publisher confirm"]
    P --> SENT["Mark SENT<br/>if confirmed + routed"]
    P --> Q["RabbitMQ queue"]
    Q --> C["Billing Consumer<br/>idempotent"]
```

Within one database, updating `orders` and creating the outbox event **commit or roll back together**. Afterward, the relay can resend the outbox event as many times as necessary until broker acceptance is verified, while the receiver remains **idempotent**.

### 2.4. What does a transactional outbox solve and not solve?

| Goal | Does transactional outbox help? | Condition |
| --- | --- | --- |
| Never leave an order PAID without recording publish intent | **Yes** | Same DB transaction |
| Never emit an event if the order transaction rolls back | **Yes** | Outbox rolls back too |
| Recover when the publisher/relay process dies | **Yes** | Poll unsent rows |
| Know the broker accepted the publish | **Needs publisher confirms** | Outbox alone is insufficient |
| Know the message routed to the intended queue | **Needs routing contract, returns/monitoring** | Confirm ACK alone is insufficient |
| Guarantee zero duplicate publishes | **No** | Crashes/`UNKNOWN` can resend |
| Guarantee the consumer never processes twice | **No** | Needs idempotent inbox/business guards |
| Atomic transaction across DB and broker | **No** | Outbox is recovery, not XA |
| Guarantee all consumers finished processing | **No** | Consumer ACK/domain acknowledgement is separate |

## 3. Five Forms of "Confirmed" That Must Be Kept Distinct

### 3.1. One timeline spanning three systems

```text
T1 Order DB COMMIT
   - order PAID and outbox E-500 NEW durable in one DB.

T2 Relay basic.publish(E-500)
   - Client writes AMQP frames; not yet confirmed.

T3 RabbitMQ publisher confirm ACK
   - Broker confirms acceptance under relevant
     exchange/queue and durability semantics.

T4 Relay UPDATE outbox SET state=SENT
   - Order DB records proof of publish.
   - Failure can still strike between T3 and T4.

T5 Billing consumer receives/DB commit/ACK
   - A SEPARATE process, occurring after T4.
```

**Never collapse T3, T4, and T5 into one generic "ACK."** Publisher confirms and consumer acknowledgements are completely independent.

### 3.2. Meaning of each signal

| Event | Origin | What does it prove? | What does it **NOT** prove? |
| --- | --- | --- | --- |
| `COMMIT` order + outbox | Order Database | Business state and publish intent are durable | Broker received the event |
| `basic.publish` call returns in Java | Publisher process | Client API invoked publish | Broker accepted, persisted, or routed it |
| Publisher confirm **ACK** | RabbitMQ broker | Broker accepted publish per target type and persistence rules | Consumer committed business effect |
| Publisher confirm **NACK** | RabbitMQ broker | Broker declined responsibility for the publish | Message definitely didn't land anywhere |
| Confirm **timeout / connection lost** | Publisher observer | Uncertain whether broker accepted | Broker definitely did not receive it |
| `basic.return` with `mandatory=true` | RabbitMQ broker | Publish failed to route to any queue per mandatory rules | Whether a consumer processed it |
| Outbox `state=SENT` | Order Database | Relay legitimately recorded completion of the publish step | Billing finished |
| Consumer `basic.ack` | Billing consumer | Broker may discard that delivery | DB committed, if consumer code is buggy |
| Business `COMMIT` invoice | Billing Database | Invoice and inbox dedupe marker are durable | Order relay sent only one physical copy |

### 3.3. Read "Accepted" together with queue type and durability

- With a **persistent message** sent to a **durable classic queue**, a publisher confirm establishes broker responsibility according to that queue's storage semantics and broker config.
- With a **quorum queue**, confirms tie to message replication/commit under quorum semantics. A healthy majority is needed for intended guarantees.
- With **transient messages or non-durable queues**, a confirm ACK does not make data survive crashes.
- Brokers remain subject to disk limits, clustering, TTLs, max length, and discard/dead-letter policies. Confirms are not a guarantee that "the message lives forever" or "the consumer will succeed."

For critical events, combine **durable exchanges, proper durable target queues, persistent delivery mode**, publisher confirms, and well-operated RabbitMQ clusters.

## 4. How Do Publisher Confirms Work?

### 4.1. Enable confirm mode on the **publishing channel**

```java
Channel channel = rabbitConnection.createChannel();
channel.confirmSelect();  // confirm publishes on this channel

channel.basicPublish(
    "orders.events",
    "orders.paid",
    true,          // mandatory
    properties,
    body);

channel.waitForConfirmsOrDie(10_000);
```

`confirmSelect()` activates confirm mode; the broker replies with `basic.ack` or `basic.nack` tied to publishes. `basicPublish` returning normally **never means the publish is confirmed**.

### 4.2. Sequence numbers are scoped to the publish channel

```java
long seqNo = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, true, props, body);
```

`seqNo`:

- Increments on a confirm-enabled publish channel.
- Is **not** the domain `eventId`.
- Is **not** the `deliveryTag` on a consumer channel.
- Is **not** a business version or outbox ID.
- Resets when a new channel opens; never store sequence numbers as durable business identity.

In relays with multiple in-flight messages, maintain a map:

```text
publisher channel generation=G7
publishSeqNo=101 → outboxEventId=E-500
publishSeqNo=102 → outboxEventId=E-501
publishSeqNo=103 → outboxEventId=E-502
```

When confirmations arrive, match the exact outbox ID rather than updating the wrong row.

### 4.3. Confirm ACKs/NACKs may arrive out of application order

The broker confirms asynchronously. A confirm with `multiple=true` settles **multiple publish sequence numbers up to that tag** on that channel. Asynchronous callbacks must handle this accurately:

```text
ACK(tag=105, multiple=true):
  confirms all outstanding publishSeqNo <= 105
  on the SAME channel/generation,
  not just seqNo=105.

ACK(tag=108, multiple=false):
  confirms only seqNo=108.
```

Never treat **callback arrival order** as business event order. Separate channels confirm independently; on reconnect, reconcile unresolved outstanding entries as uncertain.

### 4.4. Confirm timeout is `UNKNOWN`, not `NACK`

Scenario:

```mermaid
sequenceDiagram
    participant P as Outbox Relay
    participant R as RabbitMQ
    P->>R: basic.publish E-500
    R->>R: Accepts/persists per queue semantics
    R--xP: Publisher confirm ACK lost
    Note over P: Timeout: UNKNOWN
    P->>R: Retries E-500 with same eventId
    R->>R: May retain two physical copies
```

**Mandatory rule:** on confirm timeout or dropped connection, **never mark `SENT`** for lack of proof. Leave the row `IN_FLIGHT` until lease expiration so it retries. If the first attempt actually succeeded, a duplicate is an expected consequence.

## 5. Publisher Confirm ACK Can Still Accompany `basic.return`

### 5.1. Why is `mandatory=true` critical?

If an exchange exists yet the routing key matches **no queues**, the broker can accept the publish into the exchange and drop it (or route to an alternate exchange). With `mandatory=false`, unroutable messages vanish or hit AE without sending `basic.return` to the publisher.

Even when a **message is unroutable**, the broker still sends a **publisher confirm ACK** because it processed the publish per exchange contract.

Example:

```text
Exchange: orders.events
Routing key: orders.paid
Binding is missing.

basic.publish(mandatory=true)
    → basic.return(NO_ROUTE)
    → publisher confirm ACK

If code checks only confirm ACK:
    → marks outbox SENT
    → Billing never sees the event in any queue.
```

### 5.2. The `SENT` marking contract must weigh **confirm and routing outcome**

A safe policy when requiring at least one destination queue:

```text
if publish-confirm ACK AND no mandatory return
   AND topology/routing contract matches:
     mark outbox SENT
else if publish was returned:
     mark RETRY / ROUTING_ERROR (not SENT)
else if publish-confirm NACK:
     schedule retry
else if timeout / connection lost:
     UNKNOWN → retry after lease / reconnection
```

**Note:** `mandatory=true` only catches **zero queues routed** under AMQP mandatory semantics; it **does not prove the message reached every expected business queue**. If an exchange routes to an audit queue while missing Billing's binding, no mandatory return occurs. Use topology/binding checks, consumer SLOs, audits, or end-to-end business confirmations when multiple subscribers are mandatory.

### 5.3. Order of broker return vs. confirm

RabbitMQ sends `basic.return` for an unroutable message **before** its corresponding publisher confirm on the channel. Still, application callbacks must correlate properly by publish/`seqNo` before marking `SENT`.

Never share one global `unroutable=false` flag across hundreds of concurrent channel publishes without correlation. In async/in-flight setups, tie `basic.return` to `messageId`/`CorrelationData` and evaluate alongside confirm.

### 5.4. Alternate Exchanges change routing outcomes

If an exchange sets an **alternate exchange (AE)**, unmatched messages route via the AE. Once an AE delivers to a fallback queue, `mandatory` will not send `basic.return`—yet that **does not mean** the intended business queue received the message.

Therefore:

- Enforce explicit routing contracts for business events.
- Never treat an audit/unrouted parking queue as proof of Billing delivery.
- Monitor alternate/unroutable queue depths.
- Test binding changes and alternate exchanges in staging.

## 6. Lifecycle of an Outbox Row

### 6.1. Suggested states

```mermaid
stateDiagram-v2
    [*] --> NEW: Business transaction COMMITs
    NEW --> IN_FLIGHT: Relay claims + lease
    RETRY --> IN_FLIGHT: next_attempt_at reached
    IN_FLIGHT --> SENT: confirmed ACK, routed OK, DB mark COMMITs
    IN_FLIGHT --> RETRY: returned/unroutable or definite NACK
    IN_FLIGHT --> UNKNOWN: timeout, channel error, process crash
    UNKNOWN --> RETRY: lease expires / operator recovers
    IN_FLIGHT --> RETRY: lease expired / reclaimed
    SENT --> [*]
```

This is an **application state model**, not built-in RabbitMQ states. Databases do not strictly require a literal `UNKNOWN` value: an `IN_FLIGHT` row whose `locked_until` has passed expresses "publish outcome unknown, reclaim for retry."

### 6.2. Exact state meanings

| State | Business state persisted? | Broker receipt proven? | Can relay resend? |
| --- | --- | --- | --- |
| `NEW` | Yes | Not yet | Yes |
| `IN_FLIGHT` | Yes | No durable DB proof yet | If lease expires or recovered |
| `RETRY` | Yes | Not accepted under policy | Yes, after backoff |
| `SENT` | Yes | Confirm ACK + routing contract proven and DB marked | Normally no |
| `UNKNOWN` (optional) | Yes | Uncertain outcome | Yes, accepting duplicate risk |

### 6.3. Three non-negotiable invariants

**Invariant I — Atomic DB + outbox:**

> If `orders.status='PAID'` committed from this command, the matching `OrderPaid` publish intent must exist in the outbox (same transaction).

**Invariant II — Never mark `SENT` early:**

> Outbox `SENT` may commit only after contract-valid publish proof, **never immediately after calling `basicPublish` or receiving an arbitrary callback**.

**Invariant III — Stable logical event identity:**

> Retries, relay failovers, and republishes must preserve `outbox_id/eventId`. Consumers must be idempotent so multiple physical copies produce **at most one valid business effect**.

### 6.4. `SENT` is only a publish state, not end-to-end completion

A `SENT` row does not mean:

- Billing consumed the event.
- Billing generated the invoice.
- The message survived TTL/overflow/DLX.
- The consumer ACKed.
- Every downstream subscriber received it.

To track end-to-end business completion, use response events (`InvoiceCreated`/`InvoiceRejected`), workflow/saga state, reconciliation, and consumer metrics—**never overload `outbox.status`**.

## 7. Crash Matrix: Why Can't Outbox Alone Prevent Duplicates?

| Failure point | Might RabbitMQ have received it? | DB outbox state | Next relay run | Result |
| --- | --- | --- | --- | --- |
| Before business DB COMMIT | Not published | Uncommitted | Invisible | No orphan event |
| After DB COMMIT, before claim | Not published | `NEW` | Claim & publish | Normal |
| After claim, before `basicPublish` | No | `IN_FLIGHT` | Reclaimed after lease | Delayed, not lost |
| While sending publish frames | **UNKNOWN** | `IN_FLIGHT` | Retried | Duplicate possible |
| Broker receives, confirm NACK | Check if broker partial effects apply | `IN_FLIGHT/RETRY` | Controlled retry | Duplicate/`UNKNOWN` possible |
| Broker receives, confirm ACK reaches relay | Yes | `IN_FLIGHT` | Relay about to mark | DB status pending |
| **After confirm ACK, before `UPDATE SENT`** | **Yes** | `IN_FLIGHT` | Retried | **Duplicate possible** |
| After `UPDATE SENT`, before DB COMMIT | Yes | Rolls back on crash | Retried | **Duplicate possible** |
| DB COMMIT `SENT` succeeds | Broker acceptance proven | `SENT` | Normally skipped | Consumer may not have processed yet |
| DB commit `SENT` succeeds, response lost to relay | Yes | Might be `SENT` | Query DB; resend if still `IN_FLIGHT` | Requires idempotency |
| Multiple relays overlap lease claims | Both might publish | At most one token marks `SENT` | Accept duplicate, prevent loss | Consumer dedupes |
| Consumer commits, loses ACK | Publishing already done | `SENT` | Relay uninvolved | **Consumer redelivery** also duplicates |

### 7.1. The irreducible window between two non-transactional systems

```text
RabbitMQ broker:
  E-500 accepted, confirm ACK sent

Outbox relay:
  receives ACK
  crashes BEFORE marking SENT in PostgreSQL

PostgreSQL:
  E-500 remains IN_FLIGHT/NEW/RETRY

Relay after restart:
  lacks durable DB proof of SENT
  must publish E-500 again

RabbitMQ:
  may hold two physical messages for E-500
```

If you choose **not to resend** to avoid duplicates, you risk **losing events** whenever the broker truly missed them. Choosing to **resend** avoids event loss while accepting duplicates if the broker already received them.

That is the core tradeoff of **at-least-once publishing**. Transactional outboxes **do not build an atomic commit between PostgreSQL and RabbitMQ**.

### 7.2. Dangerous mistake: marking `SENT` before confirm

```text
UPDATE outbox SET status='SENT'
COMMIT
basic.publish(E-500)
RabbitMQ connection refused / lost

Next relay skips E-500 because it is already SENT
→ Business event can be lost permanently.
```

**Never trade away at-least-once guarantees by marking early**, unless the business contract explicitly accepts event loss (which is no longer a reliable transactional outbox).

## 8. PostgreSQL Schema: Outbox with Identity, Claims, Retries, and `SENT`

Illustrative schema in PostgreSQL:

```sql
CREATE TABLE orders (
    order_id           TEXT PRIMARY KEY,
    state              TEXT NOT NULL,
    version            BIGINT NOT NULL CHECK (version >= 0),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id           UUID PRIMARY KEY,
    aggregate_id       TEXT NOT NULL,
    aggregate_version  BIGINT NOT NULL,
    event_type         TEXT NOT NULL,
    exchange_name      TEXT NOT NULL,
    routing_key        TEXT NOT NULL,
    payload            JSONB NOT NULL,

    state              TEXT NOT NULL DEFAULT 'NEW'
                       CHECK (state IN ('NEW','IN_FLIGHT','RETRY','SENT')),
    claim_token        UUID,
    locked_until       TIMESTAMPTZ,
    attempts           INTEGER NOT NULL DEFAULT 0
                       CHECK (attempts >= 0),
    next_attempt_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_error         TEXT,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at            TIMESTAMPTZ,

    CONSTRAINT uq_outbox_aggregate_event
      UNIQUE (aggregate_id, aggregate_version, event_type)
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (next_attempt_at, created_at, event_id)
    WHERE state IN ('NEW','RETRY');

CREATE INDEX idx_outbox_expired_claim
    ON outbox_events (locked_until)
    WHERE state='IN_FLIGHT';

CREATE INDEX idx_outbox_sent_retention
    ON outbox_events (sent_at)
    WHERE state='SENT';
```

### 8.1. Why are these columns needed?

- `event_id`: logical event identity preserved across every publish attempt.
- `aggregate_id/version`: supports ordering, auditing, and preventing duplicate events for one transition when required.
- `exchange_name/routing_key`: snapshot of routing destination; changing routing strategies requires versioning/migrations.
- `payload`: immutable snapshot; **never regenerate event contents on retry** without a versioned correction workflow.
- `state`: relay outcome.
- `claim_token`: fencing token blocking stale workers from overwriting newer leases.
- `locked_until`: enables recovery by another instance after crashes.
- `attempts`: counts **outbox publish attempts**, not consumer deliveries.
- `next_attempt_at`: backoff scheduling to curb retry storms.
- `last_error`: diagnostics; keep secrets/sensitive payloads out.
- `sent_at`: DB timestamp of recorded publish completion, not consumer completion time.

### 8.2. Use consistent database time for leases

Compute `locked_until` and `next_attempt_at` using SQL server `now()`, avoiding two relay hosts disagreeing on lease expiry due to clock skew.

**Note:** in PostgreSQL, `now()` returns transaction start time. In short single-claim statements `now()` works well; in longer transactions consider `clock_timestamp()` or shorten transactions. Never hold DB locks across broker confirm waits.

### 8.3. `orders`/`outbox` alone are not the whole system

Beyond this schema, production requires:

- Business command idempotency (preventing duplicate `PayOrder` calls from creating two versions).
- Outbox relay metadata and observability.
- Rate limits, access controls, schema migrations, and retention.
- Consumer `processed_events`/inbox tables.
- Independent dedupe scopes and workflow state per downstream consumer.

## 9. Business Transaction: Writing Order `PAID` and Outbox Event in the **Same COMMIT**

### 9.1. Illustrative SQL

```sql
BEGIN;

UPDATE orders
SET state = 'PAID',
    version = version + 1,
    updated_at = now()
WHERE order_id = :orderId
  AND state = 'PAYMENT_PENDING'
RETURNING version;

-- When UPDATE returns exactly 1 row, use that new version:
INSERT INTO outbox_events (
    event_id,
    aggregate_id,
    aggregate_version,
    event_type,
    exchange_name,
    routing_key,
    payload
) VALUES (
    :stableEventId,
    :orderId,
    :newVersion,
    'order.paid.v1',
    'orders.events',
    'orders.paid',
    CAST(:eventJson AS jsonb)
);

COMMIT;
```

**This is parameterized pseudocode SQL**, not a literal `psql` script, because the app reads `RETURNING version` and binds it to the subsequent INSERT in the same transaction.

### 9.2. Critical rules

- If `UPDATE` returns **0 rows**, never emit an `OrderPaid` event as if payment succeeded. Inspect current state and command idempotency.
- If `INSERT outbox` fails, **ROLLBACK the `orders` UPDATE as well**.
- If commit succeeds yet the API response drops, a retried `PayOrder` must rely on a command ID or transition guard so it doesn't generate a fresh `eventId` for the same transition.
- Never publish directly to RabbitMQ inside the transaction to "cut latency": broker confirm and DB commit remain non-atomic.
- Mint `eventId` **once** inside the outbox; relays **must never mint a new UUID per attempt**.

### 9.3. Outbox intent does not guarantee per-order publish ordering

If order O-1 generates events version 7 then 8, parallel relays can claim both rows and publish version 8 ahead of 7. `SKIP LOCKED` maximizes throughput, **not per-aggregate publish ordering**.

If the domain demands strict order, adopt one of:

- Key-sharded lanes per `aggregate_id`, serializing publishes per key.
- Claims permitting `version + 1` only after `version` is confirmed `SENT`, paired with DB invariants.
- CDC ordered by DB commit log and explicitly partitioned downstream.
- Consumer `aggregateVersion` guards + durable pending inbox for out-of-order arrivals.

An outbox prevents **missing events**; ordering is an independent concern.

## 10. Claiming Outbox Rows Across Multiple Relay Instances

If two workers both execute:

```sql
SELECT *
FROM outbox_events
WHERE state='NEW'
ORDER BY created_at
LIMIT 1;
```

both can pick the identical row. **Without an atomic claim**, the same event publishes twice even with zero crashes.

### 10.1. `FOR UPDATE SKIP LOCKED` for work distribution

```sql
WITH candidate AS (
    SELECT event_id
    FROM outbox_events
    WHERE
      (
        state IN ('NEW','RETRY')
        AND next_attempt_at <= now()
      )
      OR (
        state='IN_FLIGHT'
        AND locked_until < now()
      )
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE outbox_events o
SET state='IN_FLIGHT',
    claim_token=:newClaimToken,
    locked_until=now() + INTERVAL '120 seconds',
    attempts=o.attempts+1,
    last_error=NULL
FROM candidate
WHERE o.event_id=candidate.event_id
RETURNING o.event_id,
          o.exchange_name,
          o.routing_key,
          o.payload::text AS payload_json,
          o.aggregate_id,
          o.aggregate_version,
          o.claim_token;
```

The entire `UPDATE ... FROM candidate RETURNING` runs in **one short DB transaction** (even under autocommit, one SQL statement is atomic). Rows currently locked by peer workers are skipped.

### 10.2. Never hold DB transactions/row locks while awaiting confirms

**Wrong:**

```text
BEGIN
SELECT FOR UPDATE 100 outbox rows
basic.publish / waitForConfirms(10 seconds)
UPDATE SENT
COMMIT
→ Holds DB locks across network waits,
  hurts concurrency, and invites blocking/deadlocks.
```

**Right:**

```text
BEGIN/short statement:
  claim row with unique claimToken
  set IN_FLIGHT, locked_until
COMMIT

Publish outside DB transaction:
  wait for broker confirm / handle returns

BEGIN/short statement:
  if claimToken still matches:
    mark SENT or RETRY
COMMIT
```

### 10.3. Why is `claim_token` (fencing) needed?

```text
T0 Relay A claims E-500, token=A, lease until T0+120s
T1 Relay A publishes, stalls for 3 minutes
T2 Lease A expires; Relay B claims E-500, token=B
T3 Relay B publishes, confirms, marks SENT token=B
T4 Relay A wakes up with stale confirm
T5 Relay A attempts UPDATE E-500 WHERE token=A
   → 0 rows affected; forbidden from overwriting newer status.
```

SQL to mark `SENT`:

```sql
UPDATE outbox_events
SET state='SENT',
    sent_at=now(),
    claim_token=NULL,
    locked_until=NULL,
    last_error=NULL
WHERE event_id=:eventId
  AND claim_token=:claimToken
  AND state='IN_FLIGHT';
```

If `rowsAffected=0`, never treat it as "marked successfully": the lease was superseded or already finalized. Inspect state and record telemetry. **Fencing protects database state**—it cannot recall a physical publish already sent over RabbitMQ, so duplicates can still exist.

### 10.4. Leases must align with timeouts and shutdown grace periods

Example:

```text
Broker confirm timeout: 10s
Outbox claim lease:    120s
Worker shutdown grace: 20s
Retry backoff:          5..60s (+ jitter)
```

These values are illustrative. Under heavy load, batching, flow control, or disk alarms can stretch confirm latencies. If leases are shorter than real publish+confirm latency, workers reclaim prematurely and amplify duplicate rates. Overly long leases slow crash recovery. For large batches, renew leases with token checks or shrink batch sizes.

## 11. Java/JDBC: Creating the Outbox Row Inside the Business Transaction

This is the **Order Service** transaction layer preceding the relay. The objective is **business transition + stable event ID + outbox intent committing together**.

### 11.1. Minimal dependencies

Example using Java 17+, PostgreSQL JDBC, and Jackson. With Spring Boot, use `JdbcTemplate` and its transaction manager. Maven coordinates for API illustration:

```xml
<dependencies>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.5</version>
  </dependency>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.18.4</version>
  </dependency>
  <dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
  </dependency>
</dependencies>
```

These versions illustrate API usage rather than mandated or latest versions; follow your organization's BOM and security baselines.

### 11.2. Pure JDBC transaction class

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;

public final class OrderPaidCommand {
    private static final ObjectMapper JSON = new ObjectMapper();
    private final DataSource dataSource;

    public OrderPaidCommand(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // Returns committed event ID when transition actually happened.
    // May return null if state is no longer PAYMENT_PENDING;
    // caller must query state and classify idempotent command.
    public UUID markPaid(
            String orderId,
            String paymentId,
            BigDecimal amount,
            String currency)
            throws Exception {

        if (amount == null || amount.signum() <= 0 ||
                currency == null || currency.length() != 3) {
            throw new IllegalArgumentException(
                    "Invalid payment amount/currency");
        }

        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);

            try {
                Long version = null;

                try (PreparedStatement ps = db.prepareStatement(
                        "UPDATE orders " +
                        "SET state='PAID', version=version+1, " +
                        "updated_at=now() " +
                        "WHERE order_id=? " +
                        "AND state='PAYMENT_PENDING' " +
                        "RETURNING version")) {

                    ps.setString(1, orderId);

                    try (ResultSet rs = ps.executeQuery()) {
                        if (rs.next()) {
                            version = rs.getLong(1);
                        }
                    }
                }

                if (version == null) {
                    // Do not emit a new OrderPaid event if no transition occurred.
                    db.commit();
                    return null;
                }

                UUID stableEventId = UUID.randomUUID();

                String payload = JSON.writeValueAsString(Map.of(
                        "eventId", stableEventId.toString(),
                        "eventType", "order.paid.v1",
                        "orderId", orderId,
                        "aggregateVersion", version,
                        "paymentId", paymentId,
                        "amount", amount,
                        "currency", currency));

                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO outbox_events " +
                        "(event_id, aggregate_id, aggregate_version, " +
                        " event_type, exchange_name, routing_key, " +
                        " payload) " +
                        "VALUES (?, ?, ?, ?, ?, ?, " +
                        " CAST(? AS jsonb))")) {
                    ps.setObject(1, stableEventId);
                    ps.setString(2, orderId);
                    ps.setLong(3, version);
                    ps.setString(4, "order.paid.v1");
                    ps.setString(5, "orders.events");
                    ps.setString(6, "orders.paid");
                    ps.setString(7, payload);
                    ps.executeUpdate();
                }

                // Both order PAID and outbox E-id commit together.
                db.commit();
                return stableEventId;

            } catch (Exception failure) {
                db.rollback(); // both business change and outbox intent
                throw failure;
            }
        }
    }
}
```

### 11.3. Production adjustments needed

- Validate `paymentId`, real payment status, caller authorization, and `orderId`.
- When a client retries after an **UNKNOWN DB COMMIT**, `markPaid` may return null because the order is already PAID. The API must support a **command idempotency key** and inspect outbox/order state to return a proper response rather than treating null as failure.
- `stableEventId` is created inside the transaction; once committed, it lives in the outbox across all publish attempts.
- Notice there is no `rabbitTemplate.convertAndSend` or `basicPublish` here—intentionally preventing dual writes.
- Outbox unique key `(aggregate_id,aggregate_version,event_type)` catches duplicate generation for the same business transition.
- If one command legitimately emits **multiple** events for the same aggregate version and type, tailor the unique business key to the contract rather than over-constraining it.
- Enforce proper isolation, DB constraints, migrations, timeouts, and metrics.
- If PostgreSQL commit throws on connection drop, outcome is **UNKNOWN**; retried commands must reconcile state rather than minting new event IDs.

## 12. RabbitMQ Java Client: Publisher Confirms and Mandatory Returns

A plain-Java relay must link **outbox row → publish attempt → publisher confirm → routing outcome**.

### 12.1. Minimal Java publisher showing confirm path

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class OnePublishConfirmExample {

    public static void publishConfirmed(
            Connection rabbitConnection,
            UUID stableEventId,
            String jsonBody) throws Exception {

        try (Channel channel = rabbitConnection.createChannel()) {
            channel.confirmSelect();

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                        .messageId(stableEventId.toString())
                        .contentType("application/json")
                        .deliveryMode(2) // persistent
                        .build();

            channel.basicPublish(
                    "orders.events",
                    "orders.paid",
                    true, // mandatory: enable basic.return
                    properties,
                    jsonBody.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000);

            // Important: this ONLY checks confirm.
            // Without basic.return handling, DO NOT mark SENT
            // merely because waitForConfirmsOrDie returned.
        }
    }
}
```

**Do not copy this snippet standalone as a production outbox relay**: `waitForConfirmsOrDie` only checks confirm ACK/NACK/timeout; you must add `basic.return` correlation to detect unroutable publishes. Section 14 implements the safe pattern using Spring `CorrelationData`.

### 12.2. Using the Java client API directly

Without Spring, register confirm and return listeners:

```java
channel.confirmSelect();

// ACK/NACK callbacks receive the publish sequence number:
channel.addConfirmListener(
    (sequenceNumber, multiple) -> {
        // Look up outstanding by seqNo + channel generation.
        // multiple=true: settle all seqNo <= tag.
    },
    (sequenceNumber, multiple) -> {
        // NACK: classify outstanding, schedule retry.
    }
);

channel.addReturnListener(
    (replyCode, replyText, exchange, routingKey, props, body) -> {
        // Link props.getMessageId() → outbox event ID.
        // Mark ROUTING_ERROR, not SENT.
    }
);
```

Design a **per-outstanding state machine**: returned/not-returned, confirm ACK/NACK, channel generation, timeout, and idempotency key. For batched/in-flight publishes, never share one channel-wide `returned` boolean.

Furthermore, never share a single AMQP channel across threads **publishing concurrently** without synchronization—the Java client warns of frame interleaving and corrupt confirm sequences. Dedicate one channel per publisher worker.

### 12.3. Common false positive

```text
Publish E-500 mandatory=true
RabbitMQ basic.return(NO_ROUTE)
RabbitMQ publisher basic.ack(seqNo=7)

App:
  if (confirmAck) update outbox SENT

Result:
  Outbox says SENT, yet no Billing queue received E-500.
```

How to prevent it: correlate returns and confirms for the **same event**. In Spring AMQP `CorrelationData`, returned messages are attached before the confirm future completes (in framework versions supporting correlated confirms/returns), letting you evaluate both cleanly.

### 12.4. Delayed callbacks and timeouts

On confirm timeout, **never keep relying on that old outstanding seqNo as a definite answer**, nor mark `SENT`. When a channel closes, unreceived confirms are lost/`UNKNOWN`; publisher workers open a new channel/correlation generation on resend.

Never mint a new `eventId` to "label retries"; log a separate `publishAttemptId` while keeping `eventId` immutable.

## 13. Spring AMQP: Configuring Publisher Returns and Correlated Confirms

Spring AMQP supports `RabbitTemplate`, publisher confirms via `CorrelationData`, and returned messages.

### 13.1. Spring Boot configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Verify the actual `CachingConnectionFactory` enables **correlated publisher confirms** and **publisher returns**. When constructing connection factories manually outside Spring Boot auto-config, apply the equivalent programmatic settings.

- `publisher-confirm-type=correlated` delivers per-publish confirms matched to `CorrelationData`.
- `publisher-returns=true` delivers returned messages.
- `mandatory=true` instructs the broker to return unroutable messages per mandatory rules.
- Publishers must hold `write` permission on the exchange, with queues/bindings provisioned.
- Confirm your actual Spring AMQP/Boot BOM supports the exact APIs shown and back them with integration tests.

### 13.2. Correlating via outbox event ID

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData correlation =
        new CorrelationData(stableEventId.toString());
```

`correlation.getFuture()` resolves with confirm status; when returns are enabled, Spring AMQP sets `correlation.getReturned()` before completing the confirm future under documented correlated-return behavior.

Keep these identifiers distinct:

```text
CorrelationData.id
  = logical outbox event ID
  = used by app to correlate publisher results

AMQP MessageProperties.messageId
  = stable event ID in message metadata
  = lets consumers identify the logical event
  = never broker-generated

Publish sequence number
  = AMQP channel-local confirmation ID
  = managed by Spring RabbitTemplate when correlated
```

### 13.3. Never mark `SENT` in `ConfirmCallback` without return status

A naive callback like:

```java
rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    if (ack) {
        markSent(correlation.getId()); // INSUFFICIENT!
    }
});
```

breaks when `mandatory=true` emits a `basic.return`, and risks blocking I/O on callback threads racing with lease workers. Combine **confirm ACK + returned status + claim token**, updating the database in a worker with a clear lifecycle.

## 14. Spring JDBC + RabbitTemplate: Complete Row-by-Row Outbox Relay

This section serves as an **algorithmic reference** using Spring JDBC, Spring AMQP, and PostgreSQL. It prioritizes correctness; production builds need pool sizing, structured logs/metrics, graceful shutdown, scheduling tuning, schema migrations, and integration tests.

### 14.1. Immutable claim snapshot

```java
import java.util.UUID;

public record ClaimedOutbox(
        UUID eventId,
        String exchange,
        String routingKey,
        String payloadJson,
        UUID claimToken) {
}
```

Every publish attempt uses the **persisted outbox row's payload**, never rebuilding messages from live order state that may have mutated since.

### 14.2. Spring JDBC repository with claim, mark `SENT`, and `RETRY`

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public class OutboxJdbcStore {

    private final JdbcTemplate jdbc;

    public OutboxJdbcStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<ClaimedOutbox> claimOne() {
        UUID token = UUID.randomUUID();

        String sql = """
            WITH candidate AS (
                SELECT event_id
                FROM outbox_events
                WHERE (
                    state IN ('NEW', 'RETRY')
                    AND next_attempt_at <= now()
                ) OR (
                    state='IN_FLIGHT'
                    AND locked_until < now()
                )
                ORDER BY created_at, event_id
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            UPDATE outbox_events o
            SET state='IN_FLIGHT',
                claim_token=?,
                locked_until=now() + INTERVAL '120 seconds',
                attempts=o.attempts+1,
                last_error=NULL
            FROM candidate
            WHERE o.event_id=candidate.event_id
            RETURNING o.event_id,
                      o.exchange_name,
                      o.routing_key,
                      o.payload::text AS payload_json
            """;

        List<ClaimedOutbox> rows = jdbc.query(
            sql,
            (rs, rowNum) -> new ClaimedOutbox(
                rs.getObject("event_id", UUID.class),
                rs.getString("exchange_name"),
                rs.getString("routing_key"),
                rs.getString("payload_json"),
                token),
            token);

        return rows.stream().findFirst();
    }

    public boolean markSent(ClaimedOutbox job) {
        int rows = jdbc.update("""
            UPDATE outbox_events
            SET state='SENT',
                sent_at=now(),
                claim_token=NULL,
                locked_until=NULL,
                last_error=NULL
            WHERE event_id=?
              AND claim_token=?
              AND state='IN_FLIGHT'
            """,
            job.eventId(), job.claimToken());

        return rows == 1;
    }

    public boolean scheduleRetry(
            ClaimedOutbox job, String reason) {

        // Truncate reason to avoid secrets/huge stack traces.
        String safeReason =
            reason == null ? "UNKNOWN" :
            reason.substring(0, Math.min(reason.length(), 150));

        int rows = jdbc.update("""
            UPDATE outbox_events
            SET state='RETRY',
                next_attempt_at=now() + INTERVAL '15 seconds',
                claim_token=NULL,
                locked_until=NULL,
                last_error=?
            WHERE event_id=?
              AND claim_token=?
              AND state='IN_FLIGHT'
            """,
            safeReason, job.eventId(), job.claimToken());

        return rows == 1;
    }
}
```

**Why avoid wrapping `claimOne → send → markSent` inside `@Transactional`?** Each repository call runs its own brief DB transaction. Broker network waits happen **after claim commits** and before finalize commits, keeping PostgreSQL row locks completely free during AMQP waits.

**Why can `markSent` return false?** The claim token changed because the lease expired and another worker reclaimed the row, or state already transitioned. Never strip `claim_token` from `WHERE event_id=?`, or stale workers will overwrite newer state.

### 14.3. Publisher relay marks `SENT` only after **confirm ACK and no return**

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.Optional;
import java.util.concurrent.TimeUnit;

@Service
public class SpringOutboxRelay {
    private final OutboxJdbcStore store;
    private final RabbitTemplate template;

    public SpringOutboxRelay(
            OutboxJdbcStore store,
            RabbitTemplate template) {
        this.store = store;
        this.template = template;
    }

    // Invoked by a scheduler/worker with bounded concurrency.
    public boolean publishOne() {
        Optional<ClaimedOutbox> claimed = store.claimOne();
        if (claimed.isEmpty()) {
            return false;
        }

        ClaimedOutbox job = claimed.get();

        MessageProperties properties = new MessageProperties();
        properties.setMessageId(job.eventId().toString());
        properties.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding("UTF-8");
        properties.setDeliveryMode(
                MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            job.payloadJson().getBytes(StandardCharsets.UTF_8),
            properties);

        CorrelationData correlation =
            new CorrelationData(job.eventId().toString());

        try {
            // Template must enable mandatory+publisher returns
            // and correlated publisher confirms.
            template.send(
                job.exchange(),
                job.routingKey(),
                message,
                correlation);

            // Decide only after confirm arrives for this event.
            CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

            boolean routingFailed =
                correlation.getReturned() != null;

            if (confirm.isAck() && !routingFailed) {
                boolean updated = store.markSent(job);
                if (!updated) {
                    // Stale lease/another worker: state UNKNOWN.
                    // Never force-update without claim token.
                    System.err.println(
                        "SENT mark skipped: stale claim for "
                        + job.eventId());
                }
            } else {
                // Return or broker NACK needs retry
                // or topology repair. NEVER mark SENT.
                String reason = routingFailed
                    ? "UNROUTABLE"
                    : "PUBLISHER_NACK";

                store.scheduleRetry(job, reason);
            }
            return true;

        } catch (Exception unknownPublishOrDatabaseResult) {
            // CRITICAL: Never mark SENT on timeout,
            // channel shutdown, network error, or DB error.
            //
            // Leave IN_FLIGHT: expired lease allows reclaim,
            // possibly publishing duplicate with same eventId.
            //
            // Production: log/alert, exponential backoff,
            // prevent retry storms, separate DB vs AMQP errors.
            System.err.println(
                "Outbox publish outcome UNKNOWN: "
                + job.eventId() + " error="
                + unknownPublishOrDatabaseResult.getClass()
                                               .getSimpleName());
            return true;
        }
    }
}
```

### 14.4. Guarantees and limitations of this implementation

**Design guarantees:**

1. Only the holder of the current `claim_token` can mark `SENT`/`RETRY`.
2. Logical `eventId` stays unchanged across attempts and restarts.
3. `mandatory=true` and returned-message correlation are checked alongside publisher confirms.
4. `SENT` requires confirm ACK and zero returns.
5. On `UNKNOWN` confirm/DB errors, rows are not marked `SENT` early; expired leases enable recovery.
6. DB transactions are never held locked while waiting on RabbitMQ.

**Production additions required:**

- `store.scheduleRetry` uses a fixed **15 seconds**: replace with exponential backoff + jitter, attempt caps or escalation, and classify `UNROUTABLE` as a topology bug rather than hot-retrying.
- `catch (Exception)` groups transport and DB errors to highlight "don't mark early"; production should separate them for accurate alerts.
- If `markSent` committed yet returned an `UNKNOWN` connection drop, another relay sees `SENT` and skips; if it rolled back, the relay resends—idempotency remains mandatory.
- If a lease expired right before confirm, the old worker may have published while fenced out of updating DB state, creating a duplicate.
- Verify exact confirm/return config and Spring behavior via **integration tests**, ensuring `CorrelationData.getReturned()` populates before confirm future resolution in your version.
- Enforce routing contracts: no return means *some* queue accepted it, **not every intended queue**.
- Bound `@Scheduled`/worker concurrency, handle graceful shutdown and lease extensions, and scrub secrets from logs.
- Monitor message expiration, queue overflow, dead-lettering, and quorum health separately.

### 14.5. Why does the relay call `template.send` with `Message` instead of `convertAndSend` with a JSON string?

With Jackson converters configured, passing a JSON `String` to `convertAndSend` can double-serialize/escape it as a quoted JSON string. Sending raw `Message` bytes with explicit `contentType` ensures RabbitMQ receives the **exact JSON payload stored in the outbox**.

On retries, never rebuild payloads from current live order entities: the order may have advanced further, causing an old `eventId` to carry newer state.

## 15. Handling `CONFIRMED` / `RETURNED` / `UNKNOWN` Outcomes

### 15.1. Decision matrix

| Confirm | Return | Relay action | Rationale |
| --- | --- | --- | --- |
| ACK | No | **Mark `SENT`**, if topology contract holds | Broker accepted and routed per mandatory rules |
| ACK | Yes | **Not `SENT`**, routing error / retry | Unroutable publishes can still emit confirm ACK |
| NACK | No/Yes | **Not `SENT`**, retry/alert | Broker declined responsibility for publish |
| Timeout | Unknown | **Not `SENT`**, keep lease → retry | Outcome `UNKNOWN`, may already be published |
| Channel shutdown | Unknown | **Not `SENT`**, recover channel → retry | Outstanding unconfirmed deliveries |
| ACK, DB mark `SENT` fails | No | **Retry mark under claim token** or wait for lease expiry | Broker accepted; duplicate may occur |
| ACK, stale claim | No | Do not overwrite newer token | Another worker may already own it |
| Broker confirm ACK, yet Billing consumer errors | No | Outbox stays `SENT` | Handled by consumer retry/DLQ |
| `basic.return(NO_ROUTE)` from missing binding | Yes | Do not mark `SENT`, alert topology | Publisher must fix routing/contract |

### 15.2. When to mark `RETRY` instead of leaving `IN_FLIGHT`?

When the outcome definitely **failed the publish contract** (NACK, unroutable) and the worker still holds a valid token, transition to `RETRY` with an explicit retry timestamp.

When uncertain whether the broker accepted (timeout, connection reset), marking `RETRY` with backoff and the **same event ID** is acceptable under at-least-once semantics—never interpret it as "unsent." Keeping `IN_FLIGHT` until lease expiry simplifies the example and reduces accidental rapid retries.

### 15.3. `UNKNOWN` deserves distinct observability

Never flatten timeouts into `NACK` inside logs:

```text
publish_attempt_result:
  CONFIRMED_ROUTED
  RETURNED_UNROUTABLE
  CONFIRM_NACK
  CONFIRM_TIMEOUT_UNKNOWN
  CHANNEL_CLOSED_UNKNOWN
  DB_MARK_SENT_UNKNOWN
  STALE_CLAIM
```

Distinct outcome labels tell SREs about duplicate risk and help pinpoint broker vs. DB issues before adjusting concurrency.

## 16. Batch Publish Confirms: Higher Throughput, Stricter Correlation

### 16.1. Three confirmation strategies

| Approach | Pros | Cons |
| --- | --- | --- |
| **Per-message synchronous confirm** | Simple, one in-flight | RTT overhead, low throughput |
| **Batched synchronous confirms** | Amortizes wait overhead | Timeout marks entire batch `UNKNOWN`; needs correlation |
| **Async confirms + outstanding map** | High throughput, pipelines many publishes | Requires mapping seqNo/eventId/return, handling `multiple` ACK/NACK, channel recovery |

### 16.2. Outbox outstanding map

```text
channelGeneration=G12
publishSeqNo=301 ↔ outbox E-301, token T-301
publishSeqNo=302 ↔ outbox E-302, token T-302
publishSeqNo=303 ↔ outbox E-303, token T-303

Broker ACK(seq=302,multiple=true)
  → E-301, E-302 are confirmed
  → each still checks its own return outcome
  → only then qualifies to mark SENT.

Broker NACK(seq=303,multiple=false)
  → E-303 schedules retry, never marked SENT.
```

Never assume `multiple=true` confirms **every row in the DB**. It applies strictly to outstanding sequence numbers **on that channel**.

### 16.3. Keep DB transaction scope small even with batching

Do not:

1. Claim 10,000 rows and hold locks.
2. Publish and wait 60 seconds for confirms.
3. Only then commit the DB claim.

Instead:

- Claim micro-batches in brief transactions with leases.
- Bound **in-flight count and bytes**.
- Correlate ACK/return per individual event.
- Flush `SENT` marks in batch DB updates guarding `WHERE claim_token` per row.
- On channel close, treat all unresolved in-flight entries as `UNKNOWN`, never `SENT`.
- Bound scheduler/worker pools and handle backpressure during broker flow control.

### 16.4. Benchmark throughput without sacrificing correctness

A relay benchmark should compare:

```text
Scenario A:
  1 channel, sync confirm 1 message
Scenario B:
  1 channel, batch of 100 messages
Scenario C:
  1 channel, async confirms, max 500 outstanding
Scenario D:
  4 channels, async max 200 outstanding each

Hold constant:
  payload size, exchange/bindings, durable queue type,
  publisher confirms + mandatory returns,
  DB/schema, worker CPU/network limits.
```

If C/D run faster only because code marks `SENT` on another message's confirm or ignores returns, the benchmark is invalid because it sacrificed delivery correctness.

## 17. The Outbox's Mandatory Partner: Consumer Idempotent Inbox

A transactional outbox prevents **losing publish intent**, yet after confirm timeouts or crashes before marking `SENT`, the relay may emit the same event multiple times.

To achieve **business consistency**, the Billing consumer must handle multiple physical copies sharing one logical ID **without repeating business effects**.

### 17.1. Billing-side dedupe tables

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE invoices (
    invoice_id UUID PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    amount NUMERIC(19,2) NOT NULL,
    currency CHAR(3) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Why include `consumer_name` in the key?

- Both Billing and Loyalty can subscribe to the same `OrderPaid`.
- One consumer finishing never means another consumer finished.
- Deduplication must be scoped per **business effect**, not via one global flag blocking all subscribers.

### 17.2. Atomic guard alongside the business effect

```text
Receive OrderPaid(eventId=E-500)

BEGIN DB transaction

  INSERT INTO processed_events
  (consumer_name, event_id, payload_hash)
  VALUES ('billing.invoice.v1', E-500, H)
  ON CONFLICT DO NOTHING

  If inserted = 0:
    read stored marker, verify payloadHash/business fields
    if match: COMMIT no-op → ACK duplicate delivery
    if mismatch: CONTRACT ERROR → rollback / alert / DLQ

  If inserted = 1:
    create invoice (guarded by UNIQUE(order_id))
    update business state
    COMMIT

After COMMIT:
  basicAck(deliveryTag,false)
```

**Never ACK before COMMIT.** ACKing early followed by DB rollback loses the business event. Conversely, if DB commits and ACK is lost, redelivery hits the duplicate guard, executes no business effect, and ACKs the new delivery.

### 17.3. Two physical publishes can both carry `redelivered=false`

```text
Relay publishes E-500 attempt #1:
  broker accepts
  confirm lost → relay times out

Relay publishes E-500 attempt #2:
  broker accepts
  confirm received → marks SENT

Billing receives:
  physical copy A (redelivered=false)
  physical copy B (redelivered=false)
```

Both copies **can be first-time deliveries of distinct broker messages**. Never restrict deduplication to `redelivered=true`; every delivery must go through the **`eventId`/business identity guard**.

### 17.4. What does "exactly-once business effect" mean?

A testable specification:

```text
One logical OrderPaid event E-500
  physical publishes >= 1
  physical deliveries >= 1
  consumer handler invocations >= 1

Yet:
  invoices(orderId=O-1001) = 1 row
  billing processed_events(E-500) = 1 row
  payments captured for same operation = 1 (with key/guard)
```

This is **effectively-once within the designed business effect scope**, not RabbitMQ transport exactly-once. If Billing invokes external payment/email APIs outside the DB transaction, enforce separate **idempotency keys, sagas, and reconciliation**.

### 17.5. DLQ replays must also keep the original event ID

When operators or workers replay an event from a DLQ back to the main queue:

- Keep original `eventId`, `orderId`, `aggregateVersion`, and immutable business payload.
- Record `replayAttemptId`/`replayedBy`/`replayedAt` separately for audit.
- Never wipe dedupe history simply to "make a message run again."
- When business needs intentional **reprocessing** of an already-applied event, introduce a dedicated command/version contract instead of defeating prior event guards.

## 18. Publish and Outbox Order Do Not Always Match DB Commit Order

### 18.1. Two rows of the same aggregate can be sent out of order by relays

```text
Outbox O-1001:
  E-7 (version 7) created/committed before E-8 (version 8)

Relay A claims E-7, broker stalls 5s.
Relay B claims E-8, broker finishes in 20ms.

RabbitMQ enqueues E-8 ahead of E-7.
Billing receives version 8 before version 7.
```

`ORDER BY created_at` in claim queries **never enforces publish/confirm order across multiple workers**. Timestamps also cannot establish strict causal order across concurrent transactions/aggregates.

### 18.2. Rules to preserve per-aggregate ordering

When strict version ordering per `orderId` is required:

1. Producers assign monotonic `aggregateVersion` **inside the DB transaction**.
2. Each aggregate travels through a single active publish lane/partition at a time, or relays claim the next version only after the prior version is confirmed `SENT`.
3. Enforce an **idempotent consumer** with a `lastAppliedVersion` guard.
4. When v8 arrives ahead of v7, buffer in a durable pending inbox or repair workflow instead of ACKing as applied.
5. Resharding partitions requires draining/watermarking/migration protocols so an aggregate isn't split across lanes concurrently.

**Note:** `SENT` on v7 only means the broker received it, not that Billing committed v7. Subscribers needing strict execution order must serialize per key or enforce version gates; producer-side ordering alone isn't enough.

### 18.3. Never raise `prefetch` expecting it to fix ordering

High prefetch keeps multiple deliveries Unacked simultaneously. With async handlers or multiple replicas, version 8 can finish before version 7. No RabbitMQ knob replaces a **business version check**.

## 19. Quorum Queues, Persistence, and Confirm Limits

### 19.1. Combining mechanisms properly for critical events

```text
Order DB:
  business state + outbox committed.

Relay:
  publisher confirms enabled.
  mandatory returns checked.
  stable event ID, persistent message.

RabbitMQ:
  durable exchange and target queue.
  quorum queue when replicated storage and majority tolerance matter.
  governed topology policies and retention.

Billing:
  manual ACK / Spring AUTO after DB COMMIT.
  idempotent inbox.
  retries/backoff, DLX/DLQ, and monitoring.
```

### 19.2. Quorum queues do not eliminate duplicate publishes

Quorum replication improves broker durability and availability while a majority survives. Yet if a publisher confirm ACK **is lost after broker acceptance**, the relay stays `UNKNOWN` and resends.

Likewise, if a consumer loses its ACK after business commit, quorum queues still redeliver. **Outbox/inbox and idempotency remain required on both sides.**

### 19.3. TTL, overflow, and DLX can invalidate "`SENT` means it will be processed"

A confirmed/routed message can still:

- Expire via TTL before any consumer reads it.
- Get dead-lettered by reject/nack or delivery-limit exhaustion.
- Get dropped by queue max-length/overflow rules.
- Be consumed and ACKed prematurely before business commit.
- Sit in a DLQ past retention and get purged.
- Miss intended business consumers due to altered bindings/topology.

`SENT` is **one column in the publish lifecycle**, not business completion. Pair it with consumer outcomes, DLQ alerts, and reconciliation.

### 19.4. RabbitMQ flow control slows confirms down

Broker memory/disk alarms, network congestion, I/O saturation, or quorum leader/majority trouble elevate publish/confirm latencies. Relays should:

- Bound in-flight bytes/messages to protect heap and DB pools.
- Tune confirm timeouts **from real telemetry**, never hardcoding 1 second everywhere.
- Enforce retry budgets and backoff so thousands of workers don't resend simultaneously.
- Watch publish `UNKNOWN` spikes and latency; never mark `SENT` guessing "the broker is probably just slow."

## 20. Lab: Verifying Duplicate Publish After Confirm Before `SENT`

### 20.1. Lab objective

Reproduce this exact failure sequence:

1. Business transaction commits Order `PAID` + outbox E-500.
2. Relay publishes E-500 and receives publisher confirm ACK.
3. **Intentionally crash the relay right before `UPDATE outbox.state='SENT'`.**
4. After restart, lease expires and the relay re-publishes the **same E-500**.
5. Billing receives two physical copies, yet produces **only one invoice** via idempotent processing.

**Never run fault injection on production clusters.** Use an isolated broker/vhost, DB, and queue with bounded duration and explicit cleanup.

### 20.2. Setup

- Lab PostgreSQL with `orders/outbox_events` (Section 8) and `processed_events/invoices` (Section 17, optionally in a separate Billing DB to simulate microservices).
- Lab RabbitMQ with durable direct/topic exchange `orders.events` and durable queue `billing.orders.q` bound to `orders.paid`.
- Publisher confirms and returns enabled, `mandatory=true`.
- Relay worker using `claim lease`; shorten lease in the lab to avoid long waits without changing production defaults.
- Billing consumer with DB unique constraints and post-commit ACK.

### 20.3. Broker provisioning commands (lab admin privilege example)

```bash
rabbitmqadmin declare exchange \
  name=orders.events type=direct durable=true

rabbitmqadmin declare queue \
  name=billing.orders.q durable=true

rabbitmqadmin declare binding \
  source=orders.events \
  destination_type=queue \
  destination=billing.orders.q \
  routing_key=orders.paid
```

**`rabbitmqadmin` syntax varies across versions**, particularly v1 vs. v2. These commands illustrate topology rather than guaranteeing verbatim execution on all brokers. Provision via IaC or an AMQP admin client; withhold unnecessary `configure` privileges from runtime consumers.

### 20.4. Injecting the crash right on the boundary

In a **test-only build**, after confirm ACK and checking no-return, right before `markSent(job)`:

```java
if (testCrashAfterConfirmBeforeMarkSent) {
    // TEST-ONLY: simulate relay dying after broker acceptance.
    Runtime.getRuntime().halt(77);
}
boolean updated = store.markSent(job);
```

Upon restart:

```text
Order DB outbox E-500:
  state=IN_FLIGHT (old lease)
  sent_at=NULL

Wait for lease expiry:
  new worker claims E-500 with a new claimToken

Relay:
  publishes E-500 preserving messageId/eventId
  confirm ACK + no-return
  marks SENT

Billing:
  physical copies may equal 2
  applied business effect = 1
  duplicate detected = 1
```

**Two copies are not guaranteed to arrive in any fixed timing.** Even if the consumer processes and ACKs the first copy early, the second copy still gets deduplicated. Broker/network factors alter exact delivery timing.

### 20.5. Verification queries

```sql
-- Order DB
SELECT event_id, state, attempts, claim_token,
       sent_at, last_error
FROM outbox_events
WHERE event_id=:eventId;

-- Billing DB
SELECT consumer_name, event_id, processed_at
FROM processed_events
WHERE event_id=:eventId;

SELECT order_id, COUNT(*) AS invoice_count
FROM invoices
WHERE order_id=:orderId
GROUP BY order_id;
```

**Pass criteria:**

- Outbox reaches `SENT` after the successful publish.
- `attempts >= 2` after deliberate crash/reclaim (assuming no external relay dedup).
- Exactly one `processed_events` marker in Billing.
- Invoice count for the order equals one.
- Zero events ACKed before transaction commit in Billing.

## 21. Other Mandatory Failure Tests

| Case | How to fault-inject in staging | What to observe |
| --- | --- | --- |
| **A. Crash before business commit** | Kill Order API before COMMIT | Zero orphan outbox rows |
| **B. Crash after business commit before relay claim** | Stop relay | Outbox `NEW` persists and recovers on restart |
| **C. Crash after claim before publish** | Kill relay before `basic.publish` | Lease expires, resends without loss |
| **D. Confirm timeout `UNKNOWN`** | Cut publisher network after broker accepts | Outbox doesn't mark early; eventually resends |
| **E. Return `NO_ROUTE` + confirm ACK** | Remove/omit matching binding | Not marked `SENT`; routing error |
| **F. Confirm NACK** | Simulate broker NACK via test double or broker fault | Not marked `SENT` |
| **G. Crash after confirm before mark** | Test-only kill | Duplicate sent, consumer dedupes |
| **H. DB `UPDATE SENT` rollback** | Inject DB fault after confirm | Outbox recovers; duplicate possible |
| **I. Claim lease overlap** | Pause A, let B reclaim and publish | Fencing blocks stale overwrite; consumer dedupes |
| **J. Confirm callback `multiple=true`** | Batch publish and await batched ACK | Every outstanding seq maps to exact outbox ID |
| **K. Channel close with outstanding publishes** | Force-close mid-batch | Outstanding marked `UNKNOWN`, not `SENT` |
| **L. Billing crash after commit before ACK** | Kill consumer test process | Redelivery keeps single invoice |
| **M. Publisher returns with alternate exchange** | Route to AE/audit queue with missing Billing binding | Never confuse "routed somewhere" with intended target |
| **N. RabbitMQ quorum failover** | Kill leader in majority-healthy lab | Recovers confirms and enforces duplicate guard |
| **O. Persistent queue / TTL** | Let message expire before consumer handles it | Outbox `SENT` with pending business state triggers alert |
| **P. Invalid consumer schema** | Bad body | Routed to DLQ, never silently ACKed |
| **Q. Outbox retention and DLQ replay** | Replay event weeks later | Stable ID and dedupe remain intact |
| **R. Single `OrderPaid` fanned out to multiple queues** | Bind audit + Billing | Confirm never proves every subscriber finished |
| **S. Out-of-order aggregates** | Two relays claim v7/v8 | Version gate protects Billing |
| **T. Permission denied** | Remove write permission on exchange | Not marked `SENT`, permission alert fires |

### 21.1. Every test must enforce deadlines and cleanup

Never write unbounded "wait until message appears" loops. Enforce:

```text
max duration: 30s / case
max publish attempts: 5 / case
max messages: 100 / case
resource cleanup: test queues/exchanges/vhosts, DB test rows
after-test assertions: outbox/inbox/domain state
```

These bounds are **safe defaults**, not fixed RabbitMQ tuning constants.

### 21.2. Never use ACK counts as the primary test oracle

If the publisher sees two confirm ACKs and Billing receives two deliveries for one event while DB shows one invoice, **that can be the exact right outcome** under at-least-once + idempotency.

Conversely, if `outbox.state='SENT'` with no Billing binding in the lab, or Invoice count=0 after the consumer ACKed, the test **MUST FAIL**, regardless of how healthy broker counters look.

## 22. Metrics Must Track Both Streams: Relay Publishing and Business Consumption

### 22.1. Suggested metrics for the outbox relay

| Suggested metric | Meaning | Alert condition |
| --- | --- | --- |
| `outbox_new_count` | Unclaimed outbox rows | Growing continuously |
| `outbox_retry_count` | Rows waiting on backoff | Rising due to broker/routing faults |
| `outbox_inflight_count` | Currently claimed rows | Stuck claims or undercapacity |
| `outbox_expired_lease_count` | Expired claims | Dead workers or confirm timeouts |
| `outbox_oldest_pending_age_seconds` | Age of oldest unsent event | Publication SLA breached |
| `outbox_sent_total` | Rows successfully marked `SENT` | Actual publish throughput |
| `outbox_publish_attempts_total` | Total publish attempts | Attempts per event climbing |
| `outbox_confirm_ack_total` | Broker ACKed publishes | Never equate with routing success |
| `outbox_confirm_nack_total` | Broker NACKed publishes | Investigate publish rejections |
| `outbox_confirm_timeout_unknown_total` | Timeouts with uncertain outcome | Duplicate risk and latency |
| `outbox_returned_no_route_total` | Messages returned via `basic.return` | Broken bindings/routing |
| `outbox_mark_sent_fail_total` | DB mark `SENT` errors or false updates | Fencing conflicts or DB outages |
| `outbox_stale_claim_total` | Invalidated claim tokens | Lease too short / slow relays |
| `outbox_publish_latency_p99` | Time from publish to confirm | Broker/disk/quorum pressure |
| `outbox_db_claim_latency_p99` | Claim statement latency | DB locks or index contention |
| `outbox_db_mark_latency_p99` | `SENT` update latency | DB saturation |
| `outbox_inflight_bytes` | Payload bytes in flight | Backpressure and memory risk |
| `outbox_retry_amplification` | Attempts / unique events | Duplicate storms / network instability |

These names are **application instrumentation suggestions**, not metrics automatically exported verbatim by RabbitMQ exporters.

### 22.2. RabbitMQ and Billing metrics

- RabbitMQ: publish/confirm rates, returned/unroutable rates, queue Ready/Unacked, consumer count, consumer utilization, DLQ depth, quorum health, memory/disk alarms.
- Billing: `invoice_applied_total`, `business_duplicate_event_total`, `event_contract_conflict_total`, `business_commit_latency_p99`, `billing_oldest_unprocessed_event_age`.
- End-to-end: time from `outbox.created_at` to Billing invoice commit.
- Audit: count of logical `OrderPaid` events reconciled against invoices/business results.

**Never judge overall system health solely by outbox `SENT` rate.** A relay can blaze through `SENT` while Billing stopped consuming or the DLQ fills due to schema mismatches.

### 22.3. Structured logs instead of putting `eventId` into Prometheus labels

```text
eventId=7de4abf0-b26a-4f18-9ad3-c1e497318970
aggregateRefHash=sha256:...
outboxState=IN_FLIGHT
claimTokenHash=...
publishAttempt=3
exchange=orders.events
routingKey=orders.paid
confirmResult=ACK
returned=false
dbMarkResult=SENT
publishLatencyMs=42
outcome=CONFIRMED_ROUTED_AND_MARKED
```

Event IDs belong in **logs and traces**, never as high-cardinality Prometheus metric labels that blow up storage and alerting costs. Keep PII/secrets out of logged raw payloads.

### 22.4. Tracing backward from a missing invoice

```text
Order DB in PAID state?
  ↓ yes
Outbox row exists for that transition?
  ↓ yes
Outbox SENT or stuck NEW/IN_FLIGHT/RETRY?
  ↓ SENT
Publisher confirm / routing evidence?
  ↓ yes
Billing queue/DLQ/consumer healthy?
  ↓ yes
Billing inbox/eventId and business invoice state?
  ↓ missing
Investigate consumer ACK, schema, TTL/DLX, business errors.
```

If **no outbox row exists** even though the order is `PAID` from that transition, the bug lives in the DB transaction/command path—not a confirm timeout issue.

## 23. Troubleshooting Runbooks by Outbox Status

### 23.1. `NEW` keeps climbing

Check:

1. Are relay workers actually running?
2. Do `next_attempt_at` and the claim query hit proper indexes/filters?
3. Is the PostgreSQL pool exhausted or hitting lock contention?
4. Has a circuit breaker paused publishing during a broker outage?
5. Do broker user/vhost/exchange permissions hold?
6. Are outbox row sizes, serialization, or payloads invalid?

**Never "fix" it by manually flipping rows to `SENT`** without proof of broker acceptance.

### 23.2. Too many expired `IN_FLIGHT` rows

Possible causes:

- Relay processes crashing or hanging.
- Confirm timeout configured too low.
- Broker connections blocked by flow control.
- Lease shorter than real publish latency.
- DB errors while workers mark `SENT`.
- Too many workers creating inefficient DB queue scans.

Actions:

- Inspect `locked_until`, `attempts`, `last_error`, and logs per `eventId`.
- Never unlock every row simultaneously right when the broker recovers—that triggers a publish storm.
- Retry using backoff/jitter and capped concurrency.
- Keep `eventId` constant and watch consumer duplicate ratios.
- If extending leases, permit only the current `claim_token` holder to extend.

### 23.3. High confirm ACKs yet low outbox `SENT` rate

Possible causes:

- `basic.return` firing due to misrouting.
- Slow or rolling-back `SENT` DB updates.
- Claim tokens rotating from premature lease expiry.
- Confirm callback mismatched seqNo/eventId correlation.
- Spring publisher confirms/returns misconfigured.
- Callback threads blocking on I/O and stalling updates.

Cross-check **confirms + returns + DB updates**, not broker counters alone.

### 23.4. Outbox `SENT` yet Billing has no invoice

Never blindly resend a `SENT` outbox row before checking:

- Did the target queue binding exist at publish time?
- Did an alternate exchange / audit queue absorb the message instead?
- Did the message hit TTL, overflow, or dead-lettering into a DLQ?
- Did Billing consumer ACK prematurely before DB commit?
- Did a consumer guard falsely match the `eventId` against different state?
- Is Billing backed up with the event sitting in Ready or Unacked?
- Do outbox timestamps align with queue metrics?

When performing an **intentional replay**, keep the original `eventId`, attach separate replay metadata, verify idempotency, rate-limit, and audit.

### 23.5. Publisher retries spike duplicates unexpectedly

1. Compare broker confirm timeout threshold against actual p99 confirm latency.
2. Check broker disk/memory alarms, quorum majority, and network stability.
3. Inspect DB mark-`SENT` transaction timeouts and failures.
4. Compare lease duration against confirm latency.
5. Cap relays, channels, and in-flight counts.
6. Check consumer duplicate ratios—**is deduplication succeeding cleanly?**
7. Never "fix" it by disabling publisher confirms or marking `SENT` prior to confirm.

## 24. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Replacement |
| --- | --- | --- |
| Update order DB then publish directly without outbox | Crashes drop events | Single transaction for business state + outbox intent |
| Publish directly then commit order DB | Consumers process orphan events | DB transaction commits intent before relay |
| Mark `SENT` right after `basicPublish` | Broker may never receive message | Wait for publisher confirm |
| Mark `SENT` on confirm ACK despite `basic.return` | Event hit zero destination queues | Correlate returns + confirms |
| Treat confirm ACK as Billing commit | Blind to downstream failures | Consumer outcome / reconciliation |
| Treat confirm timeout as certain NACK | Misdiagnoses duplicates | Classify as `UNKNOWN` |
| Generate new UUIDs on resend | Disables downstream dedupe | Stable `eventId` / `outbox_id` |
| Dedupe only when `redelivered=true` | Two physical copies can both be false | Dedupe every delivery by ID |
| Hold `SELECT FOR UPDATE` while awaiting broker | Prolonged DB row locks | Brief claim TX + leases |
| Omit claim tokens | Stale workers overwrite newer states | Guard `WHERE claim_token + state` |
| Treat tokens as stopping two physical publishes | Overlapping leases still publish twice | Idempotent consumers |
| Scale relay concurrency unboundedly | Overloads broker/DB, scrambles order | Bounded workers/in-flight |
| Ignore `multiple=true` confirms | Marks wrong rows or misses confirmations | Track seqNo map and range-ack |
| Share one channel across concurrent publishing threads | Frame interleaving and wrong correlation | One dedicated channel per worker |
| `mandatory=false` with zero routing visibility | Silent unroutable loss | Mandatory returns / topology contract |
| Having an audit queue masks missing return | Confuses routed-anywhere with routed-to-Billing | Validate intended bindings |
| Delete `SENT` rows immediately | Eliminates audit/reconcile/replay source | Retention sized to SLO/DR |
| Overload `SENT` status as business completion | Masks consumer failures | Saga / inbox business state |
| Ignore DLQ/TTL/overflow | Confirmed messages never finish | DLQ/retention monitoring |
| Consumer ACKs before DB commit | Crashes drop business effects | Commit then ACK |
| Short-TTL Redis dedupe keys | Replays past TTL repeat side effects | Durable DB business uniqueness |
| Hash payload to invent event IDs | Distinct identical-body events collide | Independent stable logical IDs |
| Reshard queues without draining | Version n+1 publishes ahead of n | Ordered partitions / version guards |
| Retry `NO_ROUTE` every 1 ms | Broken topology burns CPU | Backoff/alert/repair |
| Raise confirm timeouts indefinitely | Slow recovery, stalled workers | Capacity and flow-control analysis |

## 25. Scenario Q&A

**Q1.** Why can't "write DB then immediately publish to RabbitMQ" replace a transactional outbox?

**A:** A crash window exists between DB commit and publish. Business state persists while the broker never sees the event; an outbox writes publish intent inside the **same DB transaction** so relays recover reliably.

**Q2.** Order API rolls back the DB, yet the broker received a publisher-confirmed `OrderPaid` event. What broke?

**A:** The producer published before DB commit or performed a non-atomic dual write. Consumers can act on an orphan event. Only relay **committed** outbox rows.

**Q3.** Is `basicPublish(...)` returning cleanly enough to mark outbox `SENT`?

**A:** No. That is not a publisher confirm ACK. Track both confirms and routing contracts.

**Q4.** Does a publisher confirm ACK prove Billing issued the invoice?

**A:** No. Confirms mean the broker accepted the publish; Billing has its own delivery, DB commit, and consumer ACK lifecycle.

**Q5.** The broker sends `basic.return(NO_ROUTE)` before confirm ACK. Should the relay mark `SENT`?

**A:** No. Despite the confirm ACK, no queue received the publish under mandatory rules. Fix routing, alert, and retry per policy.

**Q6.** Why can't `mandatory=true` prove every required queue received the event?

**A:** It only detects when zero queues match; if an exchange matches an audit queue while lacking Billing's binding, the publisher sees no return. Enforce topology contracts and consumer metrics.

**Q7.** The broker accepted E-500 and sent a confirm ACK, yet the ACK frame dropped on the wire. What does the relay observe?

**A:** `UNKNOWN` via timeout or connection drop. Do not mark `SENT`; retry with the **same `eventId`**, accepting a potential second physical copy.

**Q8.** The relay received confirm ACK and crashed before `UPDATE outbox SENT`. What should happen after restart?

**A:** The row stays `IN_FLIGHT` until lease expiry, then republishes E-500. Never discard the row without durable DB proof. Consumers must be idempotent.

**Q9.** Why does marking `SENT` before broker confirm risk event loss?

**A:** If the broker missed the publish before the connection died, the restarted relay skips the `SENT` row and the event is lost forever.

**Q10.** How should `event_id` change on the third publish retry?

**A:** **Keep it unchanged.** Only increment `attempts` or mint a separate `publishAttemptId` for logs. The same logical event needs a stable ID for consumer deduplication.

**Q11.** Can two physical copies of E-500 legitimately both have `redelivered=false`?

**A:** Yes. Each physical copy is delivered for the first time from the broker's perspective. `redelivered` is not a business dedupe key.

**Q12.** Is `getNextPublishSeqNo()` a durable event ID?

**A:** No. Sequence numbers only live within one confirm-mode publish channel. Map `seqNo + channelGeneration` back to the outbox ID.

**Q13.** What does receiving `basic.ack(tag=105,multiple=true)` mean?

**A:** It confirms all outstanding publish sequences **up to 105 on that channel**, not just 105. Per-message return status still must be checked before marking `SENT`.

**Q14.** Two relays both `SELECT` `NEW` rows and publish concurrently; how do you divide work safely?

**A:** Claim atomically using `FOR UPDATE SKIP LOCKED` updating to `IN_FLIGHT` in a short transaction, or an equivalent lock/lease. Never rely on bare `SELECT LIMIT 1`.

**Q15.** Why shouldn't `SELECT FOR UPDATE` stay open during a 10-second broker confirm wait?

**A:** Holding DB row locks across slow network waits triggers contention, deadlocks, and low throughput. Claim and commit first, publish outside any DB transaction, then mark `SENT` in a fresh short transaction.

**Q16.** Relay A holds claim token A, its lease expires, and B reclaims with token B. A gets a late confirm and tries to mark `SENT`. What must happen?

**A:** `UPDATE ... WHERE claim_token=A AND state='IN_FLIGHT'` must touch **0 rows**. A cannot overwrite B's ownership, even though A's physical publish might still have occurred.

**Q17.** Do claim tokens/fencing strictly stop two physical publishes?

**A:** No. They protect **database state transitions**. If A published right before or during B's reclaim, both publications can occur. Consumer idempotency remains mandatory.

**Q18.** Spring `CorrelationData.getFuture()` returns confirm ACK while `getReturned()!=null`. What should happen?

**A:** Never mark `SENT`. It was unroutable; record a routing error / `RETRY` with backoff and alert topology owners.

**Q19.** Spring relay `markSent` returns false even with confirm ACK. May code retry `UPDATE WHERE event_id=?` without the claim token?

**A:** No. It could be a stale claim. Inspect row state, honor tokens, emit telemetry, and let recovery policies handle it.

**Q20.** E-500 was confirmed and marked `SENT`, yet Billing's copy sits in a DLQ. Is the workflow finished?

**A:** No. `SENT` finishes only the **publish leg**. Billing's business effect still requires processing/reconciliation.

**Q21.** Do quorum queues eliminate the need for outbox/inbox?

**A:** No. Quorum strengthens queue durability, yet it never executes atomic transactions with Order DB, nor prevents publisher resends or consumer redeliveries.

**Q22.** Outbox E-7 (version 7) is claimed first by relay A while E-8 (version 8) is published/confirmed first by relay B. Does this break correctness?

**A:** Possibly, if the contract requires per-order publish/processing order. Parallel outbox claims don't preserve order; add per-key lanes and/or business version guards.

**Q23.** If the consumer committed an invoice yet lost its ACK, what happens?

**A:** The consumer receives E-500 again, detects the existing processed-event key / business uniqueness in its DB transaction, no-ops cleanly, and ACKs the new delivery without creating a second invoice.

**Q24.** Does `outbox.attempts=3` mean Billing received the message three times?

**A:** No. It counts relay publish attempts; some attempts may never have reached the broker, one may have delivered once, or `UNKNOWN` timeouts may have created duplicates.

**Q25.** Confirm timeouts spike during a broker disk alarm; should an operator mark pending rows `SENT` to drain backlog?

**A:** No. Address the disk alarm, throttle in-flight rates, tune timeouts/leases from metrics, and retry using the stable event ID; premature marking breaks at-least-once guarantees.

**Q26.** Can a message confirmed into a durable queue still miss Billing processing?

**A:** Yes. Consumers may be down, stalled behind backlogs, or hit by TTL/overflow/DLX/queue policies. Confirms never equal business completion.

**Q27.** Why store a payload snapshot in the outbox instead of having the relay read current order state on retries?

**A:** The order can mutate after the original transaction. Rebuilding bodies under an old `eventId` causes semantic drift and breaks duplicate verification.

**Q28.** When publisher confirm ACK arrives yet the DB `UPDATE SENT` times out with unknown commit outcome, what should the relay do?

**A:** Re-read DB state once recovered. If `SENT`, do nothing; if still `IN_FLIGHT` with expired lease, resend with the same `eventId`, accepting duplicates via consumer idempotency.

**Q29.** How do you evaluate an outbox relay accurately instead of trusting `confirm ACK/s`?

**A:** Track outbox oldest pending age, confirms + returns, `SENT` rates, retry/`UNKNOWN` rates, binding contracts, and **downstream business commits / invoice counts**.

**Q30.** What is the practical engineering goal of transactional outbox + publisher confirms + idempotent consumers?

**A:** **Never lose publish intent committed in a DB transaction**, push at-least-once via publisher confirms and recovery, **tolerate physical duplicates**, and guard **business effects** through stable IDs, unique constraints, and transactions.

## 26. Production Deployment Checklist

### 26.1. Pre-deployment verification

- [ ] **Business state and outbox event share one transaction**; rollback tested on both writes?
- [ ] `eventId/outboxId` minted once, persisted durably, and invariant across retries?
- [ ] Outbox snapshot stores `eventType`, `aggregateId`, `aggregateVersion`, exchange, routing key, and immutable payload?
- [ ] Uniqueness enforced per transition/domain event where appropriate?
- [ ] Command idempotency stops duplicate incoming requests from creating distinct outbox events?
- [ ] Actual RabbitMQ exchanges/queues/bindings satisfy the **routing contract**?
- [ ] Critical events publish persistently to durable target queues?
- [ ] Publisher confirms enabled and correlated cleanly to outbox rows?
- [ ] `mandatory=true` / publisher returns handled alongside confirms, checking alternate exchanges?
- [ ] Never mark `SENT` from `basicPublish` return alone or from confirm ACK when returned?
- [ ] Confirm timeouts / connection drops classify as `UNKNOWN`, not assumed `NACK`?
- [ ] Multi-relay setups use atomic claims, leases, and `claim_token`s?
- [ ] `SENT`/`RETRY` updates guard `WHERE claim_token=? AND state='IN_FLIGHT'`?
- [ ] No DB locks held while waiting for publisher confirms?
- [ ] Publish errors enforce backoff/jitter/attempt budgets to prevent storms?
- [ ] In-flight counts/bytes and publisher channels/connections bounded?
- [ ] Batch confirms map `seqNo` + channel generation and handle `multiple=true`, NACKs, and returns?
- [ ] Ordering requirements enforce dedicated lanes/partitions/aggregateVersion guards?
- [ ] Consumers enforce unique processed-events/inbox keys `(consumer_name,event_id)`?
- [ ] Consumers **commit DB then ACK**; valid duplicates no-op and ACK?
- [ ] Payment/email/external APIs enforce idempotency keys or reconciliation?
- [ ] DLX/DLQs, TTL/retention, and retry queues provisioned and tested?
- [ ] Dashboards track outbox pending/`SENT`/`UNKNOWN`/returned, queue depths/DLQs, and business outcomes?
- [ ] Latency percentiles (p95/p99) and alerts exist for stuck claims and oldest pending age?
- [ ] Post-`SENT` retention/archival supports audit, reconciliation, and replays?
- [ ] TLS, least-privilege vhost/DB roles, secret management, and PII-free logs enforced?
- [ ] Graceful shutdown drains safely and stops publishing after lease loss?
- [ ] Fault tests cover crash-after-confirm-before-mark, DB commit `UNKNOWN`, claim races, and lost consumer ACKs?
- [ ] Runbooks exist for broker outages, `NO_ROUTE`, DLQ spikes, and missing invoices?

### 26.2. Cases that must NEVER be "fixed" by manually marking `SENT`

Never force-mark `SENT` manually when:

1. Confirm timed out and broker acceptance is unverified.
2. `basic.return(NO_ROUTE)` fired without fixing routing first.
3. Only an audit/alternate queue received it while Billing lacks a binding.
4. Relay hit a DB fault post-publish with uncertain outcome.
5. It is unclear whether the outbox row kept its immutable payload.
6. The message never published yet an operator wants to "clear the backlog."

`SENT` asserts **contract-verified proof of publication**. Dropping an event intentionally by business policy requires an **audited cancellation/correction state**, never pretending the event published cleanly.

### 26.3. Acceptable state after fault injection

```text
Order DB:
  state=PAID
  outbox event E-500 eventually SENT

RabbitMQ:
  physical copies may be 1, 2, or more
  after UNKNOWN / lease overlap

Billing DB:
  exactly 1 invoice for the valid business operation
  exactly 1 processed-event marker per consumer/event

Observability:
  logs trace confirm/UNKNOWN/duplicate outcomes
  zero silent event loss
  never marks SENT when unroutable
```

**"Two physical messages appeared" is not a system failure** under at-least-once semantics. **"Two invoices appeared"** is an invariant breach requiring investigation.

## 27. Summary

**In a transactional outbox, publisher confirms answer "did RabbitMQ accept the publish?", `SENT` answers "did the relay save publish proof?", and consumer idempotency answers "if redelivered, will the business effect repeat?".**

Core principles:

1. **One transaction writes business state + outbox event.** Avoid direct DB + RabbitMQ dual writes.
2. **Only mark `SENT` after confirm ACK and valid routing outcome**; on mandatory `NO_ROUTE`, never mark `SENT` even with confirm ACK.
3. **Confirm timeout is `UNKNOWN`.** The broker may have kept it, so resending the same `eventId` can duplicate. Never mark early to dodge duplicates.
4. **Crash after confirm before DB mark `SENT` is the signature at-least-once window.** No local boolean flag or retry loop removes it.
5. **Claim tokens + leases guard multi-relay DB updates**, without eliminating simultaneous wire publishes.
6. **Quorum queues and publisher confirms strengthen broker reliability**, without replacing outbox/inbox transactions or downstream business tracking.
7. **Consumers must be idempotent** via stable business IDs, DB unique constraints, and pre-ACK commits; external HTTP/email actions need dedicated safeguards.
8. **`SENT` is not `DONE`.** Track Billing DB commits, DLQs, TTLs, version ordering, and reconciliation.
9. **Measure what matters:** oldest pending outbox age, confirm latencies/`UNKNOWN`, mandatory returns, claim races, duplicate ratios, and business invariants.

A mental blueprint to remember:

```text
              Inside Order Database
  ┌─────────────────────────────────┐
  │ UPDATE Order + INSERT Outbox    │
  │        single DB COMMIT         │
  └─────────────────────────────────┘
                    │
                    ▼
      Outbox Relay claims + publishes
                    │
                    ▼
       RabbitMQ confirm ACK
       + mandatory return check
                    │
          ┌─────────┴────────┐
          │                  │
   Confirmed+routed    UNKNOWN/returned
          │                  │
          ▼                  ▼
    Mark outbox SENT      Retry later
          │              (same eventId)
          └──────────┬───────┘
                     ▼
         One or more physical copies
          of the same logical event
                     │
                     ▼
          Billing idempotent inbox
            + DB business COMMIT
                     │
                     ▼
             Consumer ACK
```

**Final self-check question:** *If RabbitMQ confirmed an event, the relay crashed before writing `SENT`, and three relays later recovered while Billing also lost its ACK right after committing DB, can your design prove zero lost events and zero duplicate invoices?* Sound architecture provides proof across both databases, publisher/consumer confirms/ACKs, stable event IDs, and boundary crash tests.

### Official References

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide: Duplicate Messages](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers, Mandatory Returns and Routing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Exchange-to-Queue Routing](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Queues and Message Ordering](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide: Publisher Confirms and Thread Safety](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [Spring AMQP — RabbitTemplate: Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — RabbitTemplate API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html)
- [Spring AMQP — CorrelationData API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/connection/CorrelationData.html)
- [Spring AMQP — Transactions: Best Efforts One Phase Commit](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html)
- [PostgreSQL — INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — SELECT FOR UPDATE SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html)
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html)
