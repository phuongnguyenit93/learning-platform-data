# Choosing Acknowledgement Timing When Involving a Database or External Services

> **Chapter:** Consumer Acknowledgements  
> **Lesson:** Choosing Acknowledgement Timing When Involving a Database or External Services  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, and routing; sending/receiving via Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

## 1. Objectives and Decision Scope

In asynchronous systems, a consumer reading a message **does not automatically mean** the business work is done. The moment an acknowledgement (ACK) is sent can determine whether a message is lost, redelivered, or processed twice when a database or external service fails.

After this lesson, you will be able to:

1. Define the **ACK condition** per business contract: after local database commit, after verifying an external API truly completed, or after **durable handoff** into a transactional inbox/outbox.
2. Distinguish three boundaries that share no default transaction: **RabbitMQ broker**, **consumer database**, and **external service over HTTP/gRPC**.
3. Analyze **failure windows** before/after DB commit, before/after API call, and before/after the broker receives `basic.ack`.
4. Choose between **synchronous processing before ACK** and **commit inbox/outbox → ACK → worker calling external service** based on latency, durability, and decoupling needs.
5. Design **idempotency keys**, HTTP timeout/`5xx`/`409`/`4xx` classification, backoff retries, status queries, and reconciliation for **unknown** states.
6. Send ACK/NACK with the right delivery tag and channel, avoiding ACKing before commit or infinite `requeue=true` loops.
7. Practice Java + RabbitMQ Client + H2 + stateful HTTP mock persisting across restarts; connect with Spring AMQP `AcknowledgeMode.AUTO` and `MANUAL`, `@Transactional`, listener containers, and outbox.
8. Monitor Ready/Unacked, outbox counts, API latency, retries, and DLQ without confusing **an empty queue** with **finished downstream work**.

**Outcomes to verify:** (A) for database-only writes, ACK after commit, while unacked messages remain Unacked; (B) for external service side effects, if ACKing after **committing an intent to an outbox**, an independent worker can call HTTP afterward. Even if HTTP applied the effect yet the response was lost, retrying with the same idempotency key **does not create a second effect**.

> **Scope note:** examples are for a lab environment and do not perform real payments. RabbitMQ consumer ACK is not a cross-system transaction; never promise *exactly-once end-to-end* merely by putting ACK "in the right place." Never purge/delete/stop consumers on production queues to simulate failures.

## 2. Three Independent Acknowledgement Boundaries

Suppose a queue receives `commerce.order.created` and the consumer needs to:

1. Record fulfillment work in PostgreSQL.
2. Call an external shipping system to create a shipment request.
3. Tell RabbitMQ the delivery is handled.

```mermaid
flowchart LR
    P["Order publisher"] --> X{"RabbitMQ exchange"}
    X --> Q[("orders.created.q")]
    Q --> C["Consumer"]
    C -->|"Transaction COMMIT"| D[("Local database")]
    C -->|"HTTP POST /shipments"| S["External shipping service"]
    C -.->|"basic.ack"| Q
```

Distinguish clearly:

| Signal | Emitter | What is truly confirmed | What is **not** guaranteed |
|---|---|---|---|
| **Publisher confirm ACK** | RabbitMQ → publisher | Broker processed/accepted publish per related semantics. | Consumer finished processing or external service succeeded. |
| **Database commit** | Database → consumer | Local transaction committed per DB guarantees. | RabbitMQ message was ACKed; HTTP request succeeded. |
| **HTTP `2xx`** | External service → consumer | Service reports request accepted/completed **per API contract**. | Broker received ACK; API definitely committed if `202 Accepted` only means queued. |
| **Consumer `basic.ack`** | Consumer → RabbitMQ | Consumer asks broker to finish delivery on that queue. | Database or HTTP side effects automatically protected by broker. |
| **Outbox commit** | Database → consumer | Intent to call external service is durably saved in DB per outbox contract. | External service has executed yet. |

**There is no default atomic transaction spanning RabbitMQ, local DB, and HTTP services.** Even using RabbitMQ channel transactions alongside Spring database transactions does not automatically create a **distributed transaction** with atomic commit across all systems. Even less can an HTTP request roll back automatically just because a consumer gets a `SQLException`.

### 2.1 Ready and Unacked Still Describe Delivery, Not Business State

With manual ACK:

```text
Ready=1, Unacked=0, Total=1     Message waiting for delivery
Ready=0, Unacked=1, Total=1     Consumer received, processing
Ready=0, Unacked=1, Total=1     DB commit finished, not yet ACKed
Ready=0, Unacked=0, Total=0     Broker received ACK
```

A queue showing `Total=0` **does not** prove the external service was called successfully when a consumer uses **durable handoff**: the message left RabbitMQ, while the work sits in `PENDING` state inside the outbox. This is valid behavior provided the outbox is genuinely durable and has monitored workers/retries.

### 2.2 "Completion" Must Be Defined in the Contract

Valid completion criteria differ:

- **DB-only consumer:** "committed the business record and processed marker for `eventId`."
- **Direct synchronous consumer:** "received verified terminal success from the external service, consistent idempotency state, and committed required local state."
- **Inbox/outbox consumer:** "durably committed the event to inbox and the external execution request to outbox"; calling HTTP is a **subsequent step** tracked independently.
- **Long-running workflow/saga:** "persisted saga progress and next-step schedule to durable storage"; the workflow ends many steps later.

You cannot pick ACK placement by a "later is always better" rule: holding ACK too long raises Unacked, prefetch saturation, timeouts, and the number of deliveries reprocessed upon disconnect.

## 3. Choosing ACK Timing: Decision Table by Processing Pattern

| Architecture | Reasonable ACK timing | If crash happens right after ACK | Mandatory prerequisites |
|---|---|---|---|
| **Write to one database only** | After committing transaction containing business work + dedupe marker. | Result is already in DB. | Transaction and unique constraint/event ID. |
| **Call HTTP synchronously inside consumer** | After verified **terminal outcome** and required local state committed. | External effect already confirmed or reconciled. | Idempotency key, timeout, unknown-outcome handling, redelivery safety. |
| **DB + transactional outbox** | After committing **inbox + outbox intent** in the same transaction; **before** separate worker's HTTP call. | Worker still has intent to execute/retry. | Durable DB, active outbox dispatcher, monitoring/replay. |
| **Consumer executes initial saga step** | After saga state and next task committed durably. | Saga resumes from persisted state. | State machine/idempotency/compensation. |
| **Receive message then push into in-process RAM queue** | **Do not ACK at this point** if task loss is unacceptable. | Process crash loses work in RAM. | Needs durable handoff instead of RAM-only queue. |
| **Skip already-committed duplicate event** | After verifying ID and matching payload were handled/handed off. | Creates no new side effect. | Atomic dedupe and handling for mismatched payload on same ID. |
| **Permanently invalid data** | Do not "ACK as success" if business requires investigation; choose non-requeue reject/NACK or confirmed quarantine storage. | Avoids infinite error loops. | Configured DLX/quarantine, proper permissions and retention. |

**Two core strategies to remember:**

**Approach A — Synchronous Before ACK**

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Local DB
    participant E as External API
    Q->>C: Deliver M (manual ACK)
    C->>DB: Validate + commit local state
    C->>E: POST with Idempotency-Key
    E-->>C: Terminal success (per API contract)
    C->>DB: Commit external result if required
    C-->>Q: basic.ack
```

**Approach B — Durable Handoff Before ACK**

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Local DB
    participant W as Outbox worker
    participant E as External API
    Q->>C: Deliver M (manual ACK)
    C->>DB: BEGIN; inbox + outbox intent
    DB-->>C: COMMIT succeeded
    C-->>Q: basic.ack
    Note over Q,C: RabbitMQ delivery ends
    W->>DB: Fetch PENDING outbox
    W->>E: POST + stable Idempotency-Key
    E-->>W: 2xx / timeout / unknown
    W->>DB: DONE or keep PENDING to retry/reconcile
```

**Do not confuse "ACK before HTTP" in Approach B with dangerous premature ACK:** before ACKing, there is **a durable owner taking responsibility** for the unfinished HTTP step. Keeping the intent only in a Java variable or executor RAM means ACKing before HTTP can still lose work.

### 3.1 When to Choose Synchronous?

Fits short external operations supporting retry/idempotency, stable connections, when consumers must wait for the final outcome, and message volume is modest. Consider:

- An API returning `202 Accepted` may **not mean finished**; read the contract and use status query/callbacks.
- Long HTTP timeouts prolong Unacked duration and can breach consumer ack timeouts.
- Any crash or network error before ACK causes redelivery and repeated HTTP calls.
- A sequential consumer can bottleneck when downstream slows down.

### 3.2 When to Choose Inbox/Outbox?

Fits multi-step flows, slow/flaky external APIs, zero-task-loss needs, and decoupling RabbitMQ consumption rate from external service speed.

- Inbox dedupe prevents the same `eventId` from generating two requests.
- Outbox persists intents and states `PENDING`/`DONE`/`NEEDS_REVIEW`; workers can retry across restarts.
- Requires outbox monitoring **outside** RabbitMQ; `queue Ready=0` can still hide thousands of pending intents.
- Workers must send stable idempotency keys for HTTP side effects.
- Typically still achieves **at-least-once attempts** to external services; API idempotency or reconciliation is required to curb duplicate side effects.

### 3.3 Architecture Choice Does Not Replace Business Contracts

If legal or business rules require "only ACK once the provider actually captured funds," never treat an outbox commit as **payment completed**. Approach B only means RabbitMQ **handed responsibility off** to a durable workflow; order/payment status must remain `PENDING` until a final outcome arrives. Never emit `payment.completed` or `shipment.dispatched` before the source of truth confirms it.

## 4. Failure Windows: Gaps That Lose or Duplicate Work

### 4.1 Database Only

```text
T0: broker delivers event M, puts in Unacked
T1: consumer BEGINs DB transaction
T2: writes inbox processed_events + business row
T3: DB COMMIT
T4: consumer sends basic.ack
T5: broker receives ACK, message leaves queue
```

| Failure | What can broker do? | What must new consumer do? |
|---|---|---|
| Crash before T1 | M unacked → redelivery. | Process M for the first time. |
| Crash between T1–T2 | DB transaction rolls back, M unacked → redelivery. | Retry transaction; avoid writing state outside transaction. |
| Crash after T3 yet before T5 | M unacked at broker → possible redelivery despite DB commit. | Look up inbox by `eventId`, verify matching meaning, skip writing business row again; ACK new delivery. |
| After T5 | Broker removes M from queue. | Data is durable; no redelivery needed. |

**ACK after commit prevents premature ACK, yet does not eliminate potential duplicates.**

### 4.2 With External HTTP Service

```text
T0: receive M
T1: local DB commits some state
T2: send HTTP POST /external-action
T3: external service may commit side effect
T4: HTTP response received by client
T5: local DB records result
T6: consumer sends ACK
T7: broker receives ACK
```

| Failure | What is known for sure | What is **unknown** | Safe handling |
|---|---|---|---|
| Crash before T2 | HTTP not sent in this run. | Does an earlier side effect with same ID exist from prior retries? | Check idempotency ledger/inbox and state before calling. |
| Network timeout after T2 | Client did not receive result in time. | External **may** have committed at T3. | Retry with **same idempotency key**, or query status/reconcile; never mint a new key. |
| HTTP 200 at T4, crash before T5 | Client saw success. | Local DB may not have recorded DONE. | Redelivery/outbox retries same key; provider returns idempotent result/lookup. |
| Local DONE at T5 yet lost before T7 | DB recorded DONE. | Broker uncertain whether ACK arrived. | Redelivery checks DB, **skips calling external again when DONE**, ACKs new tag. |
| HTTP 202 Accepted | Provider only confirmed acceptance/queuing. | Final operation may still be `PENDING`. | Poll status/callback per API contract; do not mark business completed yet. |
| HTTP 409 Conflict | Provider rejected due to conflict. | Possibly same idempotency key with different payload. | Stop blind retries, move to `NEEDS_REVIEW`/reconcile. |

**Never equate HTTP 2xx with final completion unless the contract says so.** `201 Created` and `202 Accepted` carry different meanings; APIs vary in status codes, idempotency TTL, and operation queries. Design strictly to the **specific service's docs**, never by guesswork.

### 4.3 Why Is an External Timeout an "Unknown Outcome"?

This is a dangerous mistake:

```text
Client POST → external already wrote data → response lost
Client hits timeout → assumes FAILED → new POST with NEW key
Result: external executes twice
```

Safe path:

```text
Client POST with Idempotency-Key=event-123
External writes cleanly yet response lost
Client times out
Client queries status, or retries Idempotency-Key=event-123
External returns same result/already processed, DOES NOT create second effect
```

**Idempotency keys must stay stable across retries and restarts.** Persist the key in DB/outbox per agreed event ID or operation ID; never generate a new UUID on each HTTP retry.

## 5. Handling Idempotency with Databases and External Services

### 5.1 Atomic Inbox in the Consumer Database

Simple model:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE fulfillment_jobs (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL
);
```

The consumer starts a transaction, attempts to insert `event_id` into inbox, and if new writes `fulfillment_jobs` **in the same transaction**. If the event already exists with the same `order_id`, treat as duplicate; **ACK after verifying** the DB already handled it. If the same `eventId` has a different `orderId`, that is a **contract collision** requiring error reporting/quarantine, never silent swallowing and ACKing.

```mermaid
flowchart TD
    A["Receive eventId"] --> B{"Insert inbox in transaction"}
    B -->|"New event"| C["Insert business row + outbox intent"]
    C --> D["COMMIT"]
    B -->|"Unique conflict"| E{"Prior data matches?"}
    E -->|"Yes"| F["Do not recreate side effect"]
    E -->|"No"| G["Quarantine / investigate contract"]
    D --> H["ACK RabbitMQ"]
    F --> H
```

**Check-then-insert without a unique constraint is insufficient.** Two consumers can both see "not processed" and both produce side effects. A unique constraint/atomic UPSERT or transaction lock is the race barrier.

### 5.2 Inbox + Outbox in the Same DB Transaction

```sql
CREATE TABLE inbound_events (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL,
    accepted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE pending_external_actions (
    operation_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_error VARCHAR(500)
);
```

When the consumer receives `order.created`, the transaction:

1. Inserts `inbound_events(eventId, orderId)`; unique constraint blocks duplicates.
2. Inserts `pending_external_actions(operationId=eventId, orderId, status=PENDING)`.
3. **COMMITS** both.
4. **ACKs RabbitMQ**.

If a crash occurs between 1 and 2, the transaction rolls back both; the broker redelivers and the consumer retries. If a crash occurs after 3 yet before 4, the broker redelivers; the unique key shows the event was accepted and the outbox intent exists; the consumer ACKs the new delivery without inserting twice.

**Committing only inbox without outbox is a design flaw** when the external action is mandatory. The lab below keeps both tables in the **same transaction** to guarantee durable work exists after ACK.

### 5.3 External Idempotency Key and Retention

A provider supporting idempotency typically stores **(key, request identity/payload, result)**. When seeing the same key:

- Equivalent payload → returns cached result or already-processed status, **without repeating side effects**.
- Different payload → rejects/conflicts, rather than picking one copy arbitrarily.
- Key expired past TTL → may **no longer** be deduplicated; clients must understand retention, reconciliation/ledgers, and matching retry windows.
- API lacks idempotency support → query by business operation ID, or build an adapter/ledger layer; **never** just retry POST and claim exactly-once.

Every external action needs a sufficiently stable, scoped **operation ID**. If one event triggers two distinct calls (e.g., create shipment and send notification), never reuse an undifferentiated idempotency key; pick `eventId:shipment-create` and `eventId:notification-send` per provider contract.

### 5.4 External Operations Can Be Irreversible

Commands like "charge card," "place real order," or "send email" cannot roll back just because a DB transaction fails. For multi-step workflows, use **saga / compensation**:

- Durably persist progress and each step's operation ID.
- Execute new steps with explicit idempotency/retries.
- If a later step fails, emit a **compensating** step (refund, release reservation) per business logic.
- Compensation can also fail and require retries/reconciliation; it is not an atomic transaction undo.

RabbitMQ ACK can occur **after saving saga/outbox state**, without necessarily waiting for the entire saga to finish. However, public business status must distinguish `PENDING`, `COMPLETED`, and `FAILED/NEEDS_REVIEW`.

## 6. Classifying API Responses and Retry Policies

| External call result | What can be inferred? | Recommended action |
|---|---|---|
| `200/201` terminal success per API | Provider confirmed completion (read contract). | Durably save `DONE`; do not call again, finish workflow. |
| `202 Accepted` | Provider accepted/queued work, not necessarily done. | Save operation ID/`PENDING`, poll status or await callback. |
| `400/422` invalid request | Likely permanent contract error. | Stop retrying as-is, `NEEDS_REVIEW`/quarantine, never treat as success. |
| `401/403` | Wrong auth/permissions config or expired token. | Alert config issue, avoid hot retry loops; fix credentials/permissions then bounded retry if appropriate. |
| `404` | Target resource not found, semantics vary by API. | Check URL/ID/version and contract; never blindly retry forever. |
| `409` | Conflict; possibly reused key with different payload or operation in progress. | Read response and query status; route to `NEEDS_REVIEW` on inconsistency. |
| `408/429/5xx` | Possibly transient or uncertain outcome. | Backoff + jitter and `Retry-After` when appropriate; keep same idempotency key. |
| Network timeout/reset | **Unknown outcome**: provider may have already committed. | Never assume "not done"; query status/retry **same key**. |

### 6.1 Retry Budget Is More Than Attempt Count

A solid policy includes:

- **Maximum attempts** or maximum age per business requirements.
- **Exponential backoff with jitter**, avoiding thundering herds.
- **Circuit breaker/bulkhead** when the provider suffers broad outages.
- **Deadline** for processing and alerts when outbox items sit pending too long.
- **Provider idempotency key retention** long enough to cover the retry window.
- **Dead-letter/quarantine** for permanent failures and `NEEDS_REVIEW` workflows for prolonged unknown outcomes.
- **Observability**: event ID, operation ID, attempt count, sanitized last error, next retry, and provider status.

**Never ACK a message simply because HTTP was tried three times** without a terminal outcome or durable handoff. If needing to clear it from the main queue, commit the intent with pending-review status in DB or move to retry/DLQ **after verifying handoff durability**.

### 6.2 Choosing NACK and DLX Per Error Class

In manual ACK:

```java
channel.basicAck(tag, false);           // business work / handoff completed
channel.basicNack(tag, false, true);     // request requeue: easy hot-loop on permanent errors
channel.basicNack(tag, false, false);    // no requeue, DLX if validly configured
channel.basicReject(tag, false);        // reject one delivery, no requeue
```

If the DB transaction fails before commit, **do not ACK**. You can stop the consumer cleanly so the broker requeues, or move to a retry flow with explicit backoff/retention. Never immediately fire `basicNack(requeue=true)` in a tight loop while the database/downstream is down.

**Dead-lettering is not a guaranteed end-to-end transaction in every setup.** The source queue needs a valid DLX/binding, and dead-lettering can depend on reliability features and queue types. Verify messages actually arrive in the DLQ before treating it as a safe handoff.

### 6.3 Consumer Delivery Acknowledgement Timeout

Holding a delivery Unacked during a slow multi-minute API call can cause the broker to close the channel under consumer acknowledgement timeout (depending on RabbitMQ version/config). Then the message can redeliver while the old HTTP request is still running, increasing duplicate side effects.

**The primary fix** is not raising timeout infinitely, but choosing **durable handoff** for slow flows, splitting into durable steps, capping prefetch/concurrency, and using idempotency keys; adjust timeouts only after understanding real processing times.

## 7. Decision Question: ACK Before, During, or After the HTTP Call?

**There is no single answer for every system.** Yet there are three clear ways to spot bad decisions:

1. **ACK before sending HTTP without persisting a durable intent:** consumer crash loses the external job → **wrong** if the work must complete.
2. **Hold Unacked for hours while external processes asynchronously:** causes timeouts/backlogs and duplicates; if the provider only returns `202`, holding the delivery brings no final confirmation → requires saga/outbox.
3. **ACK on HTTP timeout assuming certain failure:** provider may have committed, or done nothing → message dropped while state is unknown.

A practical rule:

> **ACK at the point where durable evidence exists that the consumer's responsibility for this delivery is complete or safely handed off.** "Safely handed off" demands real durable storage/retry/monitoring at the receiver; "sent the request" is not enough.

Also weigh **RPO, SLA, side-effect nature, throughput, control over API idempotency, and outbox worker availability** before choosing architecture.

## 8. Integration Lab: RabbitMQ + H2 Inbox/Outbox + Idempotent HTTP Mock

This lab builds a **simulated external-service call pipeline**. The consumer ACKs only after committing a work request into local H2; a separate dispatcher calls the mock API with a **fixed Idempotency-Key**. The mock API also has its own H2 database to record side effects and supports testing a **lost response after server commit**.

The goal is not to build a real payment processor, but to **observe ACK boundaries** and failure windows accurately.

### 8.1 Topology and Component Responsibilities

```mermaid
flowchart LR
    P["Java Publisher"] -->|"default exchange / queue name"| Q[("lab.ack.external.inbox.q")]
    Q -->|"manual delivery"| C["Consumer"]
    C -->|"Transaction COMMIT"| DB[("Local H2\ninbound_events + external_outbox")]
    C -.->|"ACK after commit"| Q
    DB -->|"PENDING"| W["Dispatcher"]
    W -->|"HTTP POST\nIdempotency-Key"| S["Mock external service"]
    S --> RDB[("Remote H2\napplied_actions")]
    S -->|"200 / timeout"| W
    W -->|"DONE / RETRY / NEEDS_REVIEW"| DB
```

Modes of a single standalone Java class:

| Command | Role |
|---|---|
| `setup` | Declare lab queue, DLX/DLQ, create local H2 schema. |
| `publish evt-api-001` | Publish an event with stable ID; uses publisher confirms. |
| `receive` | Fetch via `basic.get(autoAck=false)`, commit inbox + outbox then ACK. |
| `receive-hold` | Same as `receive` yet waits for Enter **after commit, before ACK**; used to simulate crash. |
| `server` | Run HTTP mock on `127.0.0.1:8765`; each key applied at most once in remote H2. |
| `server-drop-first` | Run mock as above yet **first time applying a new operation**, server commits then drops response. Client sees error/timeout while remote effect was written. |
| `dispatch` | Pick one due `PENDING` outbox action, send POST with stable key; mark DONE or schedule retry/review. |
| `inspect` | View inbox/outbox counts by status and Ready messages in queue. |

**Demo data:** all queues/exchanges are prefixed `lab.ack.external.`; H2 files are saved **in the local project directory**. Never run on a production broker, never use PII, and never call real payment/shipping providers.

### 8.2 Maven Setup

Structure:

```text
rabbitmq-ack-external-lab/
├── pom.xml
└── src/main/java/demo/ExternalAckLab.java
```

`pom.xml` for Java 17 and RabbitMQ Client 5.x:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-ack-external-lab</artifactId>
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
            <version>2.18.3</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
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

Dependency versions only illustrate the API; real projects must use managed versions, verify CVEs/broker compatibility, and follow operational policies.

### 8.3 `ExternalAckLab.java` Code — Configuration and Database

Inside **one single Java file**, place all code blocks from sections 8.3 through 8.6 into class `ExternalAckLab` in exact order. The first block declares the class and helpers; subsequent blocks are **continuations inside the class**, not separate files or classes.

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ExternalAckLab {

    private static final String QUEUE =
            "lab.ack.external.inbox.q";
    private static final String DLX =
            "lab.ack.external.dlx";
    private static final String DLQ =
            "lab.ack.external.dead.q";

    private static final String LOCAL_DB =
            "jdbc:h2:file:./lab-local-inbox-outbox";
    private static final String REMOTE_DB =
            "jdbc:h2:file:./lab-remote-effects";
    private static final String API_URL =
            "http://127.0.0.1:8765/demo/external-action";

    private static final ObjectMapper JSON = new ObjectMapper();

    private record Event(String eventId, String orderId) {}
    private record Pending(String operationId,
                           String orderId,
                           int attempts) {}

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        return cf;
    }

    private static java.sql.Connection localDb() throws SQLException {
        return DriverManager.getConnection(LOCAL_DB, "sa", "");
    }

    private static java.sql.Connection remoteDb() throws SQLException {
        return DriverManager.getConnection(REMOTE_DB, "sa", "");
    }

    private static void setupLocalDb() throws SQLException {
        try (java.sql.Connection db = localDb();
             Statement stmt = db.createStatement()) {
            stmt.execute("""
                    CREATE TABLE IF NOT EXISTS inbound_events (
                        event_id VARCHAR(120) PRIMARY KEY,
                        order_id VARCHAR(120) NOT NULL,
                        received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """);
            stmt.execute("""
                    CREATE TABLE IF NOT EXISTS external_outbox (
                        operation_id VARCHAR(160) PRIMARY KEY,
                        order_id VARCHAR(120) NOT NULL,
                        status VARCHAR(20) NOT NULL,
                        attempt_count INTEGER NOT NULL DEFAULT 0,
                        next_attempt_at TIMESTAMP NOT NULL
                            DEFAULT CURRENT_TIMESTAMP,
                        last_error VARCHAR(500)
                    )
                    """);
        }
    }

    private static void setupRemoteDb() throws SQLException {
        try (java.sql.Connection db = remoteDb();
             Statement stmt = db.createStatement()) {
            stmt.execute("""
                    CREATE TABLE IF NOT EXISTS applied_actions (
                        operation_id VARCHAR(160) PRIMARY KEY,
                        order_id VARCHAR(120) NOT NULL,
                        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """);
        }
    }

    private static void setupQueue(Channel channel) throws IOException {
        channel.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(DLQ, true, false, false, null);
        channel.queueBind(DLQ, DLX, "invalid");

        channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of(
                        "x-dead-letter-exchange", DLX,
                        "x-dead-letter-routing-key", "invalid")
        );
    }

    private static String requiredText(JsonNode json, String name) {
        JsonNode value = json.get(name);
        if (value == null || !value.isTextual()
                || value.asText().isBlank()) {
            throw new IllegalArgumentException(
                    "Missing/invalid field: " + name);
        }
        return value.asText();
    }

    private static Event parse(byte[] body)
            throws JsonProcessingException {
        JsonNode json = JSON.readTree(body);
        if (json == null || !json.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }

        if (!"demo.external.requested".equals(
                requiredText(json, "eventType"))) {
            throw new IllegalArgumentException("Wrong eventType");
        }

        JsonNode version = json.get("schemaVersion");
        if (version == null || !version.canConvertToInt()
                || version.asInt() != 1) {
            throw new IllegalArgumentException(
                    "Unsupported schemaVersion");
        }

        Event event = new Event(
                requiredText(json, "eventId"),
                requiredText(json, "orderId")
        );

        if (!event.eventId().matches("[A-Za-z0-9._-]{1,100}")
                || !event.orderId().matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException("Invalid ID format");
        }

        return event;
    }

    private static String opId(String eventId) {
        return eventId + ":external-action";
    }

    private static String lookupLocalOrder(
            String table, String keyColumn, String id)
            throws SQLException {

        // Internal constants only: not interpolated from user input.
        try (java.sql.Connection db = localDb();
             PreparedStatement ps = db.prepareStatement(
                     "SELECT order_id FROM " + table
                     + " WHERE " + keyColumn + " = ?")) {
            ps.setString(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString(1) : null;
            }
        }
    }

    // One durable transaction recording both inbox and outbox intent.
    // true: new event; false: equivalent event was already committed earlier.
    private static boolean acceptEvent(Event event)
            throws SQLException {
        try (java.sql.Connection db = localDb()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO inbound_events"
                        + "(event_id, order_id) VALUES (?, ?)")) {
                    ps.setString(1, event.eventId());
                    ps.setString(2, event.orderId());
                    ps.executeUpdate();
                }

                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO external_outbox"
                        + "(operation_id, order_id, status)"
                        + " VALUES (?, ?, 'PENDING')")) {
                    ps.setString(1, opId(event.eventId()));
                    ps.setString(2, event.orderId());
                    ps.executeUpdate();
                }

                db.commit();
                return true;

            } catch (SQLException e) {
                db.rollback();

                if ("23505".equals(e.getSQLState())) {
                    String previous = lookupLocalOrder(
                            "inbound_events", "event_id",
                            event.eventId());
                    String outbox = lookupLocalOrder(
                            "external_outbox", "operation_id",
                            opId(event.eventId()));

                    // Invariant guard: inbox and outbox must exist
                    // together and share the same orderId.
                    if (event.orderId().equals(previous)
                            && event.orderId().equals(outbox)) {
                        return false;
                    }
                    if (previous != null) {
                        throw new IllegalArgumentException(
                                "Duplicate eventId with different "
                                + "payload or missing outbox");
                    }
                }
                throw e;
            }
        }
    }
```

### 8.4 Next Code — RabbitMQ Publish, Consume, and ACK

**Continue inside the same class** `ExternalAckLab` right after `acceptEvent` in section 8.3:

```java
    private static void publish(Channel channel, String eventId)
            throws Exception {

        Event event = new Event(eventId, "order-demo-001");
        if (!event.eventId().matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException("Invalid eventId");
        }

        byte[] body = JSON.writeValueAsBytes(Map.of(
                "eventId", event.eventId(),
                "eventType", "demo.external.requested",
                "schemaVersion", 1,
                "orderId", event.orderId()
        ));

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .messageId(event.eventId())
                        .build();

        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener(msg -> {
            returned.set(true);
            System.err.println(
                    "BASIC.RETURN: " + msg.getReplyText());
        });

        channel.confirmSelect();
        channel.basicPublish(
                "", QUEUE, true, props, body);
        channel.waitForConfirmsOrDie(5_000);

        if (returned.get()) {
            throw new IllegalStateException("Unroutable publish");
        }
        System.out.println("PUBLISHED eventId=" + event.eventId());
    }

    private static void receive(Channel channel, boolean hold)
            throws Exception {

        // basic.get for lab: one predictable Unacked delivery to observe.
        // Production normally uses basic.consume or @RabbitListener.
        GetResponse delivery = channel.basicGet(QUEUE, false);
        if (delivery == null) {
            System.out.println("No Ready message");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        System.out.println("DeliveryTag=" + tag
                + ", redelivered="
                + delivery.getEnvelope().isRedeliver());

        try {
            Event event = parse(delivery.getBody());
            boolean newEvent = acceptEvent(event);

            System.out.println(
                    "LOCAL COMMIT done. New inbox/outbox? " + newEvent);
            System.out.println("External action remains PENDING/DONE"
                    + " independently of queue ACK.");

            if (hold) {
                System.out.println(
                        "Now UNACKED. Observe the queue; "
                        + "press Enter to ACK, or Ctrl+C to crash.");
                System.in.read();
            }

            // ACK AFTER DB has durably saved both inbox/outbox.
            // Do not call HTTP directly inside this consumer.
            channel.basicAck(tag, false);
            System.out.println("ACK sent after durable handoff");

        } catch (JsonProcessingException | IllegalArgumentException e) {
            System.err.println(
                    "Invalid event: " + e.getMessage());
            channel.basicReject(tag, false); // lab DLX → DLQ

        } catch (SQLException e) {
            System.err.println(
                    "Local DB transaction failed: " + e.getMessage());
            // Do not ACK/NACK immediately to avoid hot retry on DB outage.
            // try-with-resources closes channel at end of run;
            // broker will requeue the unacked delivery.
        }
    }

    private static Pending dueAction() throws SQLException {
        try (java.sql.Connection db = localDb();
             PreparedStatement ps = db.prepareStatement("""
                     SELECT operation_id, order_id, attempt_count
                     FROM external_outbox
                     WHERE status = 'PENDING'
                       AND next_attempt_at <= CURRENT_TIMESTAMP
                     ORDER BY next_attempt_at, operation_id
                     LIMIT 1
                     """);
             ResultSet rs = ps.executeQuery()) {

            if (!rs.next()) {
                return null;
            }
            return new Pending(
                    rs.getString("operation_id"),
                    rs.getString("order_id"),
                    rs.getInt("attempt_count"));
        }
    }

    private static void markDone(String operationId)
            throws SQLException {
        try (java.sql.Connection db = localDb();
             PreparedStatement ps = db.prepareStatement("""
                     UPDATE external_outbox
                     SET status='DONE', last_error=NULL
                     WHERE operation_id=?
                     """)) {
            ps.setString(1, operationId);
            ps.executeUpdate();
        }
    }

    private static void markReview(String operationId, String reason)
            throws SQLException {
        try (java.sql.Connection db = localDb();
             PreparedStatement ps = db.prepareStatement("""
                     UPDATE external_outbox
                     SET status='NEEDS_REVIEW', last_error=?
                     WHERE operation_id=?
                     """)) {
            ps.setString(1, reason);
            ps.setString(2, operationId);
            ps.executeUpdate();
        }
    }

    private static void scheduleRetry(Pending action, String reason)
            throws SQLException {

        int nextAttempt = action.attempts() + 1;
        if (nextAttempt >= 5) {
            markReview(action.operationId(),
                    "Retry budget exhausted: " + reason);
            System.err.println(
                    "NEEDS_REVIEW: retry budget exhausted");
            return;
        }

        // Demo backoff 2, 4, 8, 16 seconds; production adds jitter
        // and each external API's Retry-After/deadline.
        long delaySeconds = 1L << nextAttempt;
        Timestamp nextAt = Timestamp.from(
                Instant.now().plusSeconds(delaySeconds));

        try (java.sql.Connection db = localDb();
             PreparedStatement ps = db.prepareStatement("""
                     UPDATE external_outbox
                     SET attempt_count=attempt_count+1,
                         next_attempt_at=?,
                         last_error=?
                     WHERE operation_id=?
                     """)) {
            ps.setTimestamp(1, nextAt);
            ps.setString(2, reason);
            ps.setString(3, action.operationId());
            ps.executeUpdate();
        }
        System.out.println(
                "PENDING retry in " + delaySeconds + " seconds");
    }
```

**Why does this consumer ACK even though remote has not received the request?** `acceptEvent` commits **inbox and outbox in the same transaction**. Once RabbitMQ receives the ACK and removes the message from the queue, the intent to call remote sits in the durable database under `PENDING` status. The dispatcher owns the next step; if it goes down, the outbox backlog grows and must be monitored, **never** silently treated as finished.

### 8.5 Next Code — Dispatcher Calling HTTP and Classifying Outcomes

```java
    private static void dispatchOnce() throws Exception {
        Pending action = dueAction();
        if (action == null) {
            System.out.println(
                    "No due PENDING outbox action");
            return;
        }

        System.out.println("Dispatching operationId="
                + action.operationId());

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        // Never mint a random key on each retry.
        String requestJson = JSON.writeValueAsString(Map.of(
                "operationId", action.operationId(),
                "orderId", action.orderId()
        ));

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(API_URL))
                .timeout(Duration.ofSeconds(3))
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", action.operationId())
                .POST(HttpRequest.BodyPublishers.ofString(
                        requestJson, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)
            );

            int code = response.statusCode();
            System.out.println("HTTP status=" + code);

            // HTTP mock here only returns 200 when the effect was
            // genuinely applied or already applied previously.
            if (code == 200 || code == 201) {
                markDone(action.operationId());
                System.out.println(
                        "OUTBOX DONE: " + action.operationId());

            } else if (code == 408 || code == 429
                    || code >= 500) {
                scheduleRetry(action, "HTTP " + code);

            } else {
                // 202/409/other 4xx require reading API contract, status
                // query/reconciliation. Never assume completion.
                markReview(action.operationId(), "HTTP " + code);
                System.err.println(
                        "NEEDS_REVIEW (not confirmed terminal success)");
            }

        } catch (IOException e) {
            // Timeout/reset after send: UNKNOWN OUTCOME.
            // DO NOT mark DONE, and never use a new key.
            scheduleRetry(action,
                    "Unknown HTTP outcome: "
                    + e.getClass().getSimpleName());

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw e; // PENDING stays for next run to retry.
        }
    }

    private static void inspect(Channel channel) throws Exception {
        AMQP.Queue.DeclareOk info =
                channel.queueDeclarePassive(QUEUE);
        System.out.println("RabbitMQ Ready="
                + info.getMessageCount()
                + ", consumers=" + info.getConsumerCount());
        System.out.println(
                "Check Unacked/Total using Management UI/CLI/API");

        try (java.sql.Connection db = localDb();
             Statement stmt = db.createStatement()) {

            try (ResultSet rs = stmt.executeQuery(
                    "SELECT COUNT(*) FROM inbound_events")) {
                rs.next();
                System.out.println("Local inbox count=" + rs.getInt(1));
            }

            try (ResultSet rs = stmt.executeQuery("""
                    SELECT status, COUNT(*) AS total
                    FROM external_outbox GROUP BY status
                    ORDER BY status
                    """)) {
                while (rs.next()) {
                    System.out.println(
                            "Outbox " + rs.getString("status")
                            + "=" + rs.getInt("total"));
                }
            }
        }
    }
```

**Demo limitation:** `dispatchOnce` fetches one `PENDING` row in a **single process**. If multiple dispatchers run concurrently, `SELECT` followed by POST is insufficient to stop two processes from picking the same row. Production needs **atomic claim/lease** via transaction, optimistic locking, or DB-specific `FOR UPDATE SKIP LOCKED`; external idempotency remains necessary because requests can repeat on lease expiration, result-commit failures, or network timeouts.

**Retry budget:** after several errors, the code moves the action to `NEEDS_REVIEW` for operator reconciliation. **Never auto-delete actions** or assume the external side never applied them. In real systems, schedule the dispatcher, add metrics, and choose retry policies per SLA, provider status APIs, and idempotency retention.

### 8.6 Next Code — Mock HTTP Service, Command-Line, and Closing Class

```java
    private static void writeJson(
            HttpExchange exchange, int code, String json)
            throws IOException {

        byte[] data = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json");
        exchange.sendResponseHeaders(code, data.length);

        try (OutputStream out = exchange.getResponseBody()) {
            out.write(data);
        }
    }

    private static String lookupRemoteOrder(String operationId)
            throws SQLException {
        try (java.sql.Connection db = remoteDb();
             PreparedStatement ps = db.prepareStatement(
                     "SELECT order_id FROM applied_actions"
                     + " WHERE operation_id=?")) {
            ps.setString(1, operationId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString(1) : null;
            }
        }
    }

    // true: new operation applied;
    // false: operation with same key and payload was already applied earlier.
    private static boolean applyRemote(
            String operationId, String orderId) throws SQLException {

        try (java.sql.Connection db = remoteDb()) {
            try (PreparedStatement ps = db.prepareStatement(
                    "INSERT INTO applied_actions"
                    + "(operation_id, order_id) VALUES (?, ?)")) {
                ps.setString(1, operationId);
                ps.setString(2, orderId);
                ps.executeUpdate();
                return true;

            } catch (SQLException e) {
                if ("23505".equals(e.getSQLState())) {
                    String previous = lookupRemoteOrder(operationId);
                    if (orderId.equals(previous)) {
                        return false; // Idempotent duplicate.
                    }
                    throw new IllegalArgumentException(
                            "Same idempotency key, different payload");
                }
                throw e;
            }
        }
    }

    private static void runServer(boolean dropFirst) throws Exception {
        setupRemoteDb();

        AtomicBoolean dropFirstApplied =
                new AtomicBoolean(dropFirst);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8765), 0);

        server.createContext("/demo/external-action", exchange -> {
            try {
                if (!"POST".equals(exchange.getRequestMethod())) {
                    writeJson(exchange, 405,
                            "{\"error\":\"method not allowed\"}");
                    return;
                }

                String key = exchange.getRequestHeaders().getFirst(
                        "Idempotency-Key");
                if (key == null
                        || !key.matches("[A-Za-z0-9._:-]{1,160}")) {
                    writeJson(exchange, 400,
                            "{\"error\":\"invalid idempotency key\"}");
                    return;
                }

                byte[] bytes = exchange.getRequestBody().readAllBytes();
                JsonNode json = JSON.readTree(bytes);
                if (json == null || !json.isObject()) {
                    writeJson(exchange, 400,
                            "{\"error\":\"expected object\"}");
                    return;
                }

                String operationId = requiredText(
                        json, "operationId");
                String orderId = requiredText(json, "orderId");

                if (!key.equals(operationId)) {
                    writeJson(exchange, 409,
                            "{\"error\":\"key mismatch\"}");
                    return;
                }

                boolean newlyApplied;
                try {
                    newlyApplied = applyRemote(operationId, orderId);
                } catch (IllegalArgumentException mismatch) {
                    writeJson(exchange, 409,
                            "{\"error\":\"key reused for another order\"}");
                    return;
                }

                System.out.println(
                        "[REMOTE] operation=" + operationId
                        + ", newlyApplied=" + newlyApplied);

                // Simulation: remote committed, yet response was lost.
                // Only done for a NEW action; retry using same key will
                // return 200 without writing a second effect.
                if (newlyApplied
                        && dropFirstApplied.compareAndSet(true, false)) {
                    System.err.println(
                            "[REMOTE] Dropped first response AFTER apply");
                    exchange.close();
                    return;
                }

                writeJson(exchange, 200,
                        "{\"status\":\"applied\"}");

            } catch (IllegalArgumentException invalid) {
                writeJson(exchange, 400,
                        "{\"error\":\"invalid request\"}");
            } catch (Exception e) {
                System.err.println("Remote mock error: " + e);
                try {
                    writeJson(exchange, 500,
                            "{\"error\":\"server failure\"}");
                } catch (IOException ignored) {
                    exchange.close();
                }
            }
        });

        server.createContext("/demo/applied-count", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                writeJson(exchange, 405,
                        "{\"error\":\"method not allowed\"}");
                return;
            }
            try (java.sql.Connection db = remoteDb();
                 Statement stmt = db.createStatement();
                 ResultSet rs = stmt.executeQuery(
                         "SELECT COUNT(*) FROM applied_actions")) {
                rs.next();
                writeJson(exchange, 200,
                        "{\"appliedCount\":" + rs.getInt(1) + "}");
            } catch (SQLException e) {
                writeJson(exchange, 500,
                        "{\"error\":\"database unavailable\"}");
            }
        });

        Runtime.getRuntime().addShutdownHook(
                new Thread(() -> server.stop(0)));

        server.start();
        System.out.println("Mock server at 127.0.0.1:8765");
        System.out.println(
                "Stop server with Ctrl+C (interactive terminal)");
        new CountDownLatch(1).await();
    }

    private static void usage() {
        System.out.println("Usage: ExternalAckLab "
                + "setup|publish <eventId>|receive|receive-hold"
                + "|dispatch|inspect|server|server-drop-first");
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            usage();
            return;
        }

        String mode = args[0];
        if (mode.equals("server")
                || mode.equals("server-drop-first")) {
            if (args.length != 1) {
                usage();
                return;
            }
            runServer(mode.equals("server-drop-first"));
            return;
        }

        if (mode.equals("dispatch") || mode.equals("inspect")) {
            if (args.length != 1) {
                usage();
                return;
            }
            setupLocalDb();
            if (mode.equals("dispatch")) {
                dispatchOnce();
            } else {
                try (Connection connection = factory().newConnection();
                     Channel channel = connection.createChannel()) {
                    inspect(channel);
                }
            }
            return;
        }

        if (!mode.equals("setup") && !mode.equals("publish")
                && !mode.equals("receive")
                && !mode.equals("receive-hold")) {
            usage();
            return;
        }

        if ((mode.equals("publish") && args.length != 2)
                || (!mode.equals("publish") && args.length != 1)) {
            usage();
            return;
        }

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            setupQueue(channel);
            setupLocalDb();

            switch (mode) {
                case "setup" ->
                        System.out.println("Lab topology and DB ready");
                case "publish" -> publish(channel, args[1]);
                case "receive" -> receive(channel, false);
                case "receive-hold" -> receive(channel, true);
                default -> throw new IllegalStateException(mode);
            }
        }
    }
} // End of ExternalAckLab class.
```

**Significance of the HTTP mock:** `applied_actions` in the **separate remote H2** simulates provider side effects that are not rolled back by the local inbox/outbox transaction. If the server wrote `applied_actions` and then lost the response, the dispatcher still cannot know for sure it succeeded; retrying **with the same `Idempotency-Key`** returns `200` without **incrementing the remote DB's effect count**.

**Never use the mock server example directly in real environments:** it binds only on loopback, lacks TLS/auth, lacks full request-size limits, and lacks concurrency controls/robustness. Use it to learn idempotency mechanics, not to replace a real payment/shipping provider.

## 9. Running the Lab: Three Scenarios of ACK and External Results

### 9.1 Preparing Credentials

The Java code connects by default to `127.0.0.1:5672`, vhost `/`, `guest/guest`. RabbitMQ normally restricts the `guest` user to loopback. If using a separate lab account, set environment variables and avoid hardcoding passwords in code.

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**Windows PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Run Maven commands from the **`rabbitmq-ack-external-lab` project directory** containing `pom.xml`. Ensure no other process is using the lab queue or port 8765.

### 9.2 Scenario A — ACK After Durable Handoff

**Step 1.** Declare queue and create schemas:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=setup
```

**Step 2.** Send an event with a stable ID:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args="publish evt-api-001"
```

If the queue was empty with no other consumers, RabbitMQ shows `Ready=1, Unacked=0, Total=1`.

**Step 3.** Deliver to consumer yet **do not ACK yet**:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=receive-hold
```

The console prints `LOCAL COMMIT done` and waits for Enter. **Do not press Enter yet.** At this moment:

```text
RabbitMQ:
  Ready=0
  Unacked=1
  Total=1

Local H2:
  inbound_events = 1
  external_outbox PENDING = 1

Remote HTTP service:
  Not yet called; applied_actions has not increased
```

**Step 4.** Press Enter on the consumer. The broker receives ACK and the queue drops to Total=0, **while the external outbox remains PENDING**. This behavior is **correct**, because it was durably handed off without yet completing the external step.

**Step 5.** In a separate terminal, start the HTTP mock:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=server
```

The service listens on `http://127.0.0.1:8765`; keep this terminal open and Ctrl+C when finished. In another terminal run the dispatcher:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=dispatch
```

On a `200` response, the dispatcher updates the local outbox to `DONE`. Run:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=inspect

curl "http://127.0.0.1:8765/demo/applied-count"
```

Expected:

```text
Local inbox count=1
Outbox DONE=1
Remote: {"appliedCount":1}
RabbitMQ: Ready=0, Unacked=0, Total=0
```

**Never purge the queue just to see Ready=0** if the lab has older events. Across multiple runs, compare increments by `eventId` rather than demanding global totals equal 1.

### 9.3 Scenario B — Consumer Dies After Commit but Before ACK

To prove ACK cannot be atomic with DB:

1. Send a new event `evt-api-002`.
2. Run `receive-hold`; wait for **`LOCAL COMMIT done`**.
3. **Ctrl+C before pressing Enter**. Process stops, and channel/connection closes once the broker detects it.
4. Observe the message can requeue back to Ready. Meanwhile local H2 already holds inbox/outbox for `evt-api-002`.
5. Run `receive`. This time `acceptEvent` hits the unique event ID, checks both inbox + outbox, prints **`New inbox/outbox? false`**, and ACKs.
6. Run `inspect`; inbox/outbox counts did not increase from redelivery.
7. Run `dispatch` and observe the remote effect for the new event.

**Interpretation:** RabbitMQ provides **at-least-once delivery** here; the **idempotent** consumer turns multiple deliveries of the same event into **one durable intent**.

### 9.4 Scenario C — Remote Executed, Yet Response Lost

This experiment differs from simulating only DB commit–ACK.

1. Do not run `server` mode simultaneously. Stop the normal server with Ctrl+C.
2. Start the mock in **`server-drop-first`** mode:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=server-drop-first
```

3. Publish a new event ID, e.g. `evt-api-003`, then `receive`:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args="publish evt-api-003"
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=receive
```

4. Run the dispatcher. The HTTP mock **writes `applied_actions` and commits**, then deliberately drops the response for the **first new** operation:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ExternalAckLab -Dexec.args=dispatch
```

5. The client normally hits `IOException`/response error; the outbox stays **PENDING** with `next_attempt_at` in the future. On the remote terminal, logs show:

```text
[REMOTE] operation=evt-api-003:external-action, newlyApplied=true
[REMOTE] Dropped first response AFTER apply
```

6. Check remote:

```bash
curl "http://127.0.0.1:8765/demo/applied-count"
```

The remote count rose by **1** for the new event even though the client never got a success response. Wait past the backoff (first attempt ~2 seconds) and run `dispatch` again with the **same operation ID**.

7. The mock sees the existing unique operation key, prints `newlyApplied=false`, and returns `200`. The dispatcher marks local outbox `DONE`. Remote **did not** create a second action for that event.

**Conclusion for Scenario C:** HTTP timeout/connection reset **does not prove the provider did nothing**. Retrying with the same idempotency key and an external-side ledger prevents executing side effects twice.

### 9.5 Running Modes in PowerShell

In PowerShell, quote Maven arguments:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=publish evt-api-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=receive-hold"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=server-drop-first"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=dispatch"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalAckLab" "-Dexec.args=inspect"

curl.exe "http://127.0.0.1:8765/demo/applied-count"
```

**Experiment lifecycle:** `server`/`server-drop-first` modes are **long-running**; run them in a separate terminal and Ctrl+C to stop. The code uses H2 files to persist state across restarts. Previous runs' data stays in the DB so totals may exceed expectations; track new event IDs rather than deleting database files needed for inspection.

### 9.6 Result Reconciliation Table

| Milestone | Ready | Unacked | Local outbox | External effect |
|---|---:|---:|---|---|
| Publish new event, not consumed | +1 | Unchanged | No new intent yet | No new action yet |
| Consumer committed inbox/outbox, awaiting ACK | -1 | +1 | PENDING +1 | Not called yet |
| After ACK | 0 (in isolated single-event queue) | 0 | **PENDING** | Not called yet |
| Remote succeeded and received 200 | 0 | 0 | **DONE** | 1 action recorded |
| Remote committed yet response lost | 0 | 0 | **PENDING / retry** | 1 action recorded |
| Retry with same idempotency key | 0 | 0 | **DONE** if 200 | **Still only 1 action** |
| Consumer died before ACK, message redelivered | May return to Ready | Depends on timing | Inbox/outbox already committed, not duplicated | No duplication needed |

**Remember:** RabbitMQ `Total=0` after ACK only indicates **the consumer handed responsibility off to the local outbox**. Whether external effects finished must be checked via **outbox status and remote ledger**, never inferred from queue depth.

## 10. Spring AMQP: ACK After Local Transaction and External Workflow

Spring AMQP uses `RabbitTemplate`, `@RabbitListener`, and listener containers. Even with a framework, commit order and ACK timing remain business decisions.

### 10.1 Distinguishing Three ACK Modes

| Mode | Who ACKs? | Practical meaning |
|---|---|---|
| RabbitMQ Java Client `autoAck=true` | Broker marks delivery settled on send without waiting for processing. | Risk of losing tasks on consumer crash. |
| Spring AMQP `AcknowledgeMode.AUTO` | Container normally ACKs after listener returns cleanly. | When listener processes synchronously, combines with transaction/error handling. |
| Spring AMQP `AcknowledgeMode.MANUAL` | Listener explicitly calls `basicAck`/`basicNack` using channel and delivery tag. | Lets you define an explicit post-commit/handoff ACK point. |
| Spring AMQP `AcknowledgeMode.NONE` | Mode that does not wait for manual acknowledgement. | Unsuitable when durable processing is needed before ACK. |

**Spring's `AUTO` is not equivalent to Java Client's `autoAck=true`.** Spring AUTO normally keeps the delivery Unacked while the listener runs and the container ACKs on clean callback return; Java `autoAck=true` does not wait for the callback at all.

### 10.2 Configuring a MANUAL Listener Factory

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DurableHandoffListenerConfig {

    @Bean("durableHandoffFactory")
    public SimpleRabbitListenerContainerFactory handoffFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();
        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        f.setPrefetchCount(10);
        f.setConcurrentConsumers(2);
        f.setMaxConcurrentConsumers(2);
        return f;
    }
}
```

Prefetch=10 and 2 consumers are only starting values for the lab; actual throughput/DB/API capacity determines sizing. With 2 consumers, total Unacked can exceed 10 under RabbitMQ's per-consumer prefetch semantics.

### 10.3 DB Service: Transaction Containing Both Inbox and Outbox

Illustrative **Spring JDBC + PostgreSQL** example. Tables must exist with unique constraints on `event_id` and `operation_id`. Statement ordering prevents duplicates from spawning extra outbox rows; `ON CONFLICT` is PostgreSQL syntax, not universal standard SQL.

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InboundHandoffService {

    private final JdbcTemplate jdbc;

    public InboundHandoffService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void acceptOnce(String eventId, String orderId) {
        int inserted = jdbc.update("""
                INSERT INTO inbound_events(event_id, order_id)
                VALUES (?, ?)
                ON CONFLICT (event_id) DO NOTHING
                """, eventId, orderId);

        if (inserted == 0) {
            String previousOrder = jdbc.queryForObject(
                    "SELECT order_id FROM inbound_events"
                    + " WHERE event_id=?",
                    String.class, eventId);

            String operation = eventId + ":external-action";
            String outboxOrder = jdbc.queryForObject(
                    "SELECT order_id FROM external_outbox"
                    + " WHERE operation_id=?",
                    String.class, operation);

            if (!orderId.equals(previousOrder)
                    || !orderId.equals(outboxOrder)) {
                throw new IllegalArgumentException(
                        "Duplicate ID conflict or outbox missing");
            }
            return; // Previously accepted; do not insert twice.
        }

        jdbc.update("""
                INSERT INTO external_outbox
                    (operation_id, order_id, status)
                VALUES (?, ?, 'PENDING')
                """, eventId + ":external-action", orderId);

        // Spring transaction interceptor COMMITS when method returns
        // to the caller via @Transactional proxy.
    }
}
```

When `acceptOnce` is invoked through a **Spring-managed proxy** from another bean, `@Transactional` commits the transaction before returning to the listener. If inserting the outbox fails, the transaction rolls back the inbound event marker as well; the listener **must not ACK as success**.

### 10.4 Listener ACKs After Service Commit

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class HandoffConsumer {

    private final InboundHandoffService business;
    private final ObjectMapper mapper;

    public HandoffConsumer(
            InboundHandoffService business,
            ObjectMapper mapper) {
        this.business = business;
        this.mapper = mapper;
    }

    @RabbitListener(
            queues = "lab.ack.external.inbox.q",
            containerFactory = "durableHandoffFactory")
    public void onEvent(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            JsonNode json = mapper.readTree(message.getBody());
            if (json == null
                    || !json.isObject()
                    || !"demo.external.requested".equals(
                            json.path("eventType").asText())
                    || json.path("schemaVersion").asInt(-1) != 1) {
                throw new IllegalArgumentException("Invalid schema");
            }

            String eventId = json.path("eventId").asText();
            String orderId = json.path("orderId").asText();
            if (eventId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing IDs");
            }

            // Local transaction + outbox commit before returning.
            business.acceptOnce(eventId, orderId);
            channel.basicAck(tag, false);

        } catch (JsonProcessingException
                | IllegalArgumentException permanent) {
            // Example: queue configured with DLX to quarantine.
            channel.basicReject(tag, false);

        } catch (DataAccessException temporaryDbFailure) {
            // Do not ACK. Let container/error strategy handle
            // backoff recovery; avoid hot requeue.
            // Do not swallow error leaving delivery Unacked forever.
            throw temporaryDbFailure;
        }
    }
}
```

**Full Spring error handling must be configured:** with `MANUAL`, throwing an exception before ACK without a clear policy can leave deliveries unsettled in unexpected ways; define how the listener container will reject/requeue/close the channel, and apply retry advice, backoff, DLX, or a controlled consumer stop flow. The snippet above only illustrates **ACK placement after local transaction**, not a complete production retry setup.

### 10.5 Dispatcher in Spring

Another service (possibly in a separate process) reads `PENDING` outbox rows, **claims** an action atomically, calls `WebClient`/`RestClient`/`HttpClient` with a stable idempotency key, and records DONE or a retry schedule.

```java
// Illustrative pseudocode; not a complete class:
var job = outbox.claimOneDueAction(); // transaction/lease!
var key = job.operationId();

try {
    var result = externalClient.post(job.payload(), key);
    if (result.isTerminalSuccess()) {
        outbox.markDone(key);
    } else if (result.needsReconciliation()) {
        outbox.markReview(key, result.description());
    } else {
        outbox.scheduleRetry(key, backoff.next(job.attempt()));
    }
} catch (TimeoutException unknown) {
    outbox.scheduleRetryWithSameKey(key);
}
```

**The dispatcher does not ACK RabbitMQ again.** The RabbitMQ delivery was ACKed when the inbox/outbox transaction committed. External effects live inside the **outbox action** lifecycle. When uncertain whether the external provider committed, use status queries or retry with the same key; never mark DONE simply because a request was **sent**.

### 10.6 Why Are `@Transactional` + RabbitMQ ACK Not Automatically Atomic?

A Spring `@Transactional` manages the configured **database transaction**. `channel.basicAck` is an independent AMQP operation; there is no default distributed XA transaction between DB and broker. Even when using `channelTransacted=true` on RabbitTemplate/containers or transaction synchronization, check exact semantics: **DB commit and AMQP commit can still fail at two different points in time**.

**Design solution:** keep the consumer idempotent, durably commit inbox/outbox, and ACK after DB transaction success. Accept redelivery when ACKs are lost and deduplicate by event ID. Never document "Spring automatically guarantees exactly-once" just because `@Transactional` is present.

## 11. Monitoring Across Two Backlogs: Queue and Outbox

### 11.1 RabbitMQ Metrics

In Management UI → **Queues and Streams** → queue:

- `Ready`: waiting for delivery.
- `Unacked`: delivered to consumer, not yet ACKed.
- `Total`: remaining in queue at measurement time.
- `Publish, Deliver/Get, Ack, Redeliver rates`: throughput flow, not just snapshots.
- `Consumers`, prefetch, and channel lifecycle: consumption capacity and retry behavior.
- `DLQ depth`: messages rejected/TTL-expired/delivery-limited and routed into quarantine queues.

CLI observation:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Inside Docker container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

With Management HTTP API, URL-encode vhost `/` as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.ack.external.inbox.q"
```

The JSON includes `messages_ready`, `messages_unacknowledged`, `messages`, and `consumers`. Numbers update periodically and fluctuate with producers/consumers; never draw conclusions about ACK health from a single snapshot.

### 11.2 Outbox and External API Metrics

Approach B requires a set of metrics **outside RabbitMQ**:

| Metric | Why it matters |
|---|---|
| `outbox_pending_total` | Operations ACKed at RabbitMQ yet **not yet completed externally**. |
| `outbox_oldest_pending_age_seconds` | Risk of SLA breach when dispatcher/external service slows down. |
| `outbox_done_total` | Operations confirmed by provider per contract. |
| `outbox_needs_review_total` | Items needing manual reconciliation, never silently ignored. |
| `external_attempt_total{result=...}` | Success rates, `429`, `5xx`, timeouts/unknowns. |
| `external_latency_seconds` | Basis for tuning timeouts, concurrency, and backoff. |
| `remote_duplicate_key_total` | Tracks retries where the provider returned an idempotent result. |
| `consumer_redelivery_rate` | Frequency of redeliveries from crashes/lost ACKs. |
| `inbox_duplicate_total` | Duplicate receipts of same event ID, from publisher retries or redeliveries. |

Example during an outage:

```text
RabbitMQ:
  Ready=0, Unacked=0
Local outbox:
  PENDING=2000, oldest pending age=45 minutes
External API:
  5xx rising, 429 rising
```

**Do not** conclude the system "finished processing everything" because RabbitMQ is empty. In reality, 2,000 tasks were durably handed off yet **remain incomplete**.

### 11.3 Logs and Tracing

Every flow should be traceable end-to-end:

```text
eventId → RabbitMQ messageId
       → local inbound_events
       → outbox operationId
       → HTTP Idempotency-Key
       → external response/status
       → DONE / NEEDS_REVIEW
```

Never put passwords, authorization headers, card numbers, PII, or sensitive payloads in logs, routing keys, or high-cardinality metric labels. Define retention for outbox/inbox and DLQ per business policy and restrict read permissions on them.

## 12. Interaction with Retry Queues, Dead-Lettering, Quorum Queues, and System Load

### 12.1 How ACK/NACK Affects Different Layers

- **Consumer ACK:** confirms delivery from the **source queue**. Does not mean external action ran when using an outbox.
- **Consumer NACK requeue=true:** asks the broker to redeliver from the source queue; can trigger hot requeue loops.
- **Consumer NACK/reject requeue=false:** can dead-letter through a configured DLX; does not guarantee DLQ persistence if routing/forwarding fails.
- **Retry queue with TTL/DLX:** can route messages into a delay queue and back to source; must protect against infinite loops and track attempt counts.
- **Outbox retry:** independent of the source RabbitMQ queue; dispatcher retries HTTP by `next_attempt_at` and persisted operation ID.
- **Quorum queue:** adds replication, delivery-limit, and version-specific reliability features; **does not** turn HTTP+DB+ACK into a distributed transaction.

### 12.2 Quorum Does Not Replace Idempotency

Even with quorum queues and publisher confirms, ACKs can fail to reach the broker due to network faults after databases/external providers committed. Messages can redeliver. **Idempotency at both consumer and provider** remains mandatory if side effects must not repeat.

### 12.3 Prefetch and External API Latency

Keeping synchronous external calls before ACK with slow APIs can cause:

- Unacked rising close to prefetch limits.
- Many HTTP connections waiting, tying up memory/thread pools.
- Delivery acknowledgement timeouts or crashes causing massive redelivery bursts.
- When the provider recovers, concurrent retries causing overload.

Approach B (outbox) reduces how long RabbitMQ messages stay Unacked, yet requires bounding **dispatcher concurrency**, with dedicated rate limits/backoff toward the provider. Never flush an entire backlog onto an external API at once without capacity planning.

## 13. Troubleshooting: ACK and External APIs

| Symptom | Possible cause | Check/remediation |
|---|---|---|
| Queue empty yet customer sees no result | Consumer ACKed after outbox commit; dispatcher not finished yet. | Check `outbox PENDING`, oldest age, external errors, retry schedule. |
| Ready=0, Unacked stays high | Waiting on synchronous HTTP, DB locks/slowness, missing ACK, high prefetch. | Measure handler latency, thread dumps, timeouts, and ack rates. |
| DB committed yet message redelivered | Broker never received ACK before channel/connection close. | Check `eventId` inbox, avoid duplicating side effects, ACK new delivery. |
| External provider executed twice | Retry minted a **new idempotency key**, provider lacks dedupe, or key expired. | Stabilize key, status query, provider retention, reconciliation. |
| External timed out yet effect later found created | Response was lost after commit. | Treat as unknown outcome; retry same key or query status, never mint new operation. |
| Outbox has two rows for same event | Missing unique constraint/transaction or operation key regenerated. | Atomic inbox/outbox, stable operation ID, and unique key. |
| Two dispatchers both sent same operation | `SELECT` then POST without claim/lock. | Atomic claim/lease and external idempotency; retry on lease expiry. |
| HTTP `202` yet outbox marked DONE | Confusing "accepted" with "completed." | Review API contract; store `PENDING_EXTERNAL` and poll/callback. |
| Repeated `409` errors | Same idempotency key with different payload, or API-specific semantics. | Stop blind retries, mark `NEEDS_REVIEW`, reconcile payload/operation. |
| Consumer channel closed after ACK | ACK wrong delivery tag/channel, double-ACK, protocol exception. | `multiple=false`, right channel, check `406 PRECONDITION_FAILED` logs. |
| Repeated NACK requeue | DB/API down or poison message. | Backoff retry, attempt cap, and DLQ/quarantine. |
| DLQ empty despite reject | Missing DLX/binding, queue type/transfer failures. | Verify topology, DLX policy, and broker logs/metrics. |
| "Received confirm ACK" yet consumer didn't process | Confusing publisher confirm with consumer acknowledgement. | Track publish confirms/returns separately from consumer ACK and business state. |
| H2 file locked between two processes | Same database file accessed in embedded mode from two JVMs. | Lab isolates local H2 for sequential consumer/dispatcher and remote H2 for server; never open remote file directly from dispatcher. Production uses shared DB server. |
| Cleanup destroys incident evidence | Purging queue or wiping outbox/remote ledger mid-investigation. | Keep retention and audit; only clean owned lab data after recording results. |

## 14. Pre-Implementation Design Checklist

| Question | Requires a clear answer |
|---|---|
| What is the "completion" condition? | DB commit? Provider terminal success? Or durable handoff? |
| Who owns the transaction? | Which database, which schema, which unique constraint? |
| Who owns queues and topology? | Vhost, exchange, binding, queue, DLX, type, policy, permissions. |
| What is the ACK mode? | Java manual/auto or Spring `AUTO`/`MANUAL`? |
| Where does ACK occur? | After proxy transaction commit? After terminal API result? |
| What if ACK is lost after commit? | Does redelivery dedupe by eventId/operationId? |
| What if HTTP times out? | Unknown outcome, status query/retry same key? |
| Does provider support idempotency? | Key scope, retention, payload conflict, and status query. |
| What does HTTP `202` mean? | Have operation ID, callback/poll, and workflow timeout? |
| What if provider is down 24 hours? | Retry budget, outbox retention, alerts, and SLO? |
| What if consumer/dispatcher runs multiple replicas? | Atomic claim/locking, prefetch, concurrency, uniqueness? |
| What if event data is malformed? | Reject/DLX, quarantine, alerts, no hot loops? |
| What if producer sends duplicates? | Stable event ID and consumer dedupe? |
| What if business effect is payment/email? | Idempotency/compensation and downstream reconciliation? |
| What if queue is empty yet outbox is pending? | Monitoring on both queue and outbox in place? |
| What if cluster/quorum fails? | Recovery, RTO, retention, data safety, and replay? |
| How is security handled? | TLS, secret manager, least privilege, log redaction, and PII. |

**Technical acceptance criterion** for this lesson: explain why **ACK after local outbox commit** can be safe even while external work is incomplete—only when the intent is durable with dispatcher/recovery—and prove why a lost external response must never be misinterpreted as "guaranteed failure."

## 15. Practice Exercises

### Exercise A — Choosing the ACK Point

Given four tasks:

1. Update a local DB table on receiving `customer.updated`.
2. Charge funds via an API with idempotency key and `GET /payments/{id}`.
3. Create a shipment via an API that may return `202 Accepted`.
4. Receive an event, write outbox `shipment-create-requested`, and ACK before the worker runs.

For each task, draw a timeline showing message receipt, durable save, API call, ACK, and when business state becomes `DONE`. Identify failure windows and dedupe policies.

**Hint:** (1) ACK after DB commit; (2) ACK after terminal success or durable workflow state; (3) do not treat 202 as completed; (4) ACK after inbox/outbox commit, workflow stays PENDING until provider confirms.

### Exercise B — Crash After DB Commit, Before ACK

Using `receive-hold`:

1. Publish `evt-homework-001`.
2. Wait for `LOCAL COMMIT done`, verify outbox PENDING.
3. Ctrl+C before Enter.
4. Watch message redeliver and run `receive`.
5. Prove only **one inbox row and one outbox row** exist for this event.

**PASS:** after redelivery, console prints `New inbox/outbox? false` and queue is ACKed; no duplicate intent created.

### Exercise C — Lost HTTP Response

Using `server-drop-first`:

1. Publish + receive `evt-homework-002`.
2. Run `dispatch`: remote commits yet drops the response.
3. Read `/demo/applied-count`.
4. Retry `dispatch` after backoff with the same operation key.
5. Verify outbox becomes DONE and remote applied count rises **once** for the new event.

**PASS:** explains why the client saw a failure while the remote effect occurred, and why a stable idempotency key must be used.

### Exercise D — Provider Lacks Idempotency Support

Suppose a shipment-creation API does not accept `Idempotency-Key`, returning an ID only on success; a timeout occurs after POST.

Design how to avoid creating duplicate shipments using business operation IDs, search/status APIs if available, or an adapter with a ledger and reconciliation. If the API allows neither querying nor deduplication, explain the **guarantee limits** and when manual handling is needed instead of blind retries.

### Exercise E — Fixing a Broken Design

Snippet:

```java
channel.basicAck(tag, false);
executor.submit(() -> externalClient.post(createRequest(event)));
```

Explain its two failure windows; fix it using both approaches: (A) synchronous + idempotency + ACK after terminal outcome; (B) transactional inbox/outbox then ACK, separate dispatcher.

### Lab Report Template

```text
Date & time:
RabbitMQ node/version/vhost:
Queue / DLX / DLQ:
Event ID:
Idempotency key:
ACK strategy: synchronous / durable handoff
Before receive: Ready=..., Unacked=..., Total=...
After local commit, before ACK:
  Inbox row exists?: ...
  Outbox state: ...
After ACK:
  RabbitMQ state: ...
  Outbox state: ...
External API:
  Attempt 1 HTTP result / timeout:
  Committed remotely?: ...
  Retry HTTP result:
  How much did remote applied count change?:
  Outbox DONE / NEEDS_REVIEW / PENDING:
Dedupe:
  Did redelivery occur?: ...
  Inbox/outbox duplicate?: ...
Failure window analysis:
UI/CLI/HTTP/DB/log evidence:
Conclusion PASS/FAIL:
```

## 16. Self-Check Questions

1. Why is "received message" not yet a valid condition to ACK?
2. For a DB-only consumer, should ACK occur before or after transaction commit?
3. If DB commit succeeds yet ACK never reaches the broker, what happens?
4. Why does `eventId` differ from `deliveryTag`?
5. For a consumer calling HTTP synchronously, does a response timeout prove the provider didn't execute?
6. Why must HTTP retries keep the same idempotency key?
7. When can a provider's `202 Accepted` response be considered "complete"?
8. Under what condition can ACKing before HTTP be safe?
9. Why is merely pushing HTTP work into an in-memory thread pool and ACKing dangerous?
10. Must an inbox/outbox transaction write both tables in the same or separate transactions?
11. If two workers receive the same event ID simultaneously, how does a unique constraint help?
12. If the same event ID arrives with a different order ID, what should you do?
13. What does Queue Total=0 yet outbox PENDING=500 mean?
14. How does Spring `AUTO` differ from Java Client `autoAck=true`?
15. Does Spring's `@Transactional` automatically create an atomic transaction between DB and RabbitMQ ACK?
16. What problem can repeated `basicNack(tag, false, true)` cause?
17. On API `409 Conflict`, should you automatically send a fresh POST with a new key?
18. If a provider's idempotency retention is only 24 hours, what must be considered when retrying after 3 days?
19. Do quorum queues replace consumer idempotency?
20. What mechanism do multi-instance dispatchers need before picking an outbox row?
21. Why might an HTTP side effect not roll back alongside the DB?
22. Which metrics does an outbox need to detect "empty queue yet unfinished work"?

**Suggested Answers:** (1) No durable outcome/handoff yet. (2) After commit. (3) Redelivery possible; dedupe required. (4) Stable business ID vs channel-scoped delivery tag. (5) No, outcome unknown. (6) Prevents duplicate side effects. (7) Only when the provider contract defines 202 as terminal or after status query/callback confirmation. (8) After durably committing intent for a worker to continue. (9) Crash loses in-memory tasks. (10) Same transaction. (11) Blocks races and duplicate intents. (12) Contract collision/quarantine. (13) Deliveries handed off yet external work still unfinished. (14) Spring AUTO ACKs after clean callback return; Java autoAck completes on delivery. (15) Not by default. (16) Hot-loop/requeue storm. (17) No, must query/reconcile the conflict. (18) Provider may have forgotten the key; needs reconciliation or bounded retry window. (19) No. (20) Atomic claim/lease and idempotency. (21) No default distributed transaction. (22) PENDING count, oldest age, retries, failures, NEEDS_REVIEW, provider latency, DONE rate.

## 17. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — consumer manual ACK, delivery tags, NACK, and publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — `basic.qos` and Unacked delivery counts.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers) — consumer lifecycle, acknowledgement timeout.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — connection failures, redeliveries, and recovery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — dead-lettering on reject/NACK and routing requirements.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — replication, delivery limit, related guarantees.
- [RabbitMQ — Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/) — `basic.get`, `basic.consume`, ACK, and channel behavior.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue depth, rates, and resource alarms.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `RabbitTemplate`, `RabbitAdmin`, `AcknowledgeMode`, listener containers, transactions, and error handling.
- [Microsoft Azure Architecture Center — Transactional Outbox](https://learn.microsoft.com/en-us/azure/architecture/databases/guide/transactional-outbox-cosmos) — outbox concept and ensuring work is saved before publishing/forwarding next steps.
- [Microservices.io — Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox) — outbox and the need for idempotent consumers.

> **Key Takeaway:** when a consumer touches a **database or external service**, the question is not merely "ACK after or before HTTP?", but **has responsibility been completed or durably handed off?** For databases, ACK after commit. For external APIs, ACK after verified terminal success, **or** after committing inbox/outbox and letting a durable worker continue. Keep idempotency keys stable, treat timeouts as unknown outcomes, monitor the outbox separately, and never claim exactly-once based solely on RabbitMQ ACK.
