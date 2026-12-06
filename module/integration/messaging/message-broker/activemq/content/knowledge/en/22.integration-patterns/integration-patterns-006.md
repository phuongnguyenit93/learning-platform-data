# Fan-Out, Result Aggregation, and Handling Missing Responses

> **Chapter:** Integration Patterns  
> **Scope:** Apache ActiveMQ Classic or ActiveMQ Artemis, Java JMS, and persistent aggregation state storage. Focuses on the **Scatter–Gather** pattern: fanning out one request to multiple independent tasks, correlating replies, and finalizing results when all arrive or the deadline expires. Examples use three workers (`pricing`, `inventory`, `risk`) and PostgreSQL for coordinator state.

## 1. The problem: one request needs three results, but cannot wait forever

The `CheckoutQuote` API concurrently needs:

- `pricing` to calculate the final price;
- `inventory` to confirm stock availability;
- `risk` to evaluate transaction risk.

Each service can take a different amount of time, restart, or reply twice. The API sets a 2-second deadline. If only two replies arrive by the deadline, the system must return an **explicitly partial** result rather than blocking forever or assuming the missing branch succeeded.

```mermaid
flowchart LR
    API["Checkout API"] --> CO["Coordinator<br/>requestId + deadline"]
    CO --> P["pricing.requests<br/>Pricing worker(s)"]
    CO --> I["inventory.requests<br/>Inventory worker(s)"]
    CO --> R["risk.requests<br/>Risk worker(s)"]
    P --> Q["fanout.replies<br/>shared reply queue"]
    I --> Q
    R --> Q
    Q --> A["Aggregator<br/>DB state + dedupe"]
    A --> RES["Final result / event<br/>COMPLETE or TIMED_OUT"]
```

This is **fan-out → gather**, not "sending one message to a queue with three consumers":

- **One queue with three competing consumers:** each message normally goes to **one** consumer; that distributes work, and does **not** ensure all three services receive it.
- **Three task-specific queues:** the coordinator sends three physical messages to three destinations; each worker team handles its own function.
- **Topic with three separate subscriptions:** can also fan out one message to three subscriptions, but requires durable subscriptions if services must receive while offline. Each subscription keeps its own backlog.

In the example, **three separate queues** explicitly express the expected responder set and isolate permissions per task.

### 1.1. Coordination must answer four questions

1. **Wait for whom?** The request's fixed responder set: `{pricing, inventory, risk}`.
2. **Correlate where?** Stable `requestId` and `JMSCorrelationID` on requests and replies.
3. **When to finalize?** All valid replies received **or** deadline reached.
4. **What if something is missing?** Return explicit `missingResponders` and outcome `TIMED_OUT`; never fabricate a value for the missing branch.

A message returning a business error is still **a reply**. Do not equate "replied" with "succeeded".

## 2. Message contract: identity, correlation, responder, and deadline

### 2.1. Request contract

Each command sent to a worker has example fields:

```json
{
  "schemaVersion": 1,
  "requestId": "11111111-1111-1111-1111-111111111111",
  "responderId": "pricing",
  "orderId": "O-100",
  "currency": "VND"
}
```

Recommended JMS headers/properties:

| Field | Example | Purpose |
|---|---|---|
| `JMSCorrelationID` | `11111111-1111-1111-1111-111111111111` | Links requests/replies of the same fan-out batch |
| `JMSReplyTo` | Queue `fanout.replies` | Destination where workers send replies |
| Property `responderId` | `pricing` | Identifies the target branch; part of application contract |
| Property `schemaVersion` | `1` | Contract version check |
| Property `deadlineEpochMs` | Epoch milliseconds | Hint for workers to skip overdue work; **DB deadline is the final authority** |
| Body | JSON as above | Business data to process |

`JMSCorrelationID` and `JMSReplyTo` are **JMS headers**. `responderId`/`schemaVersion` are **application properties**, not standard JMS headers. `JMSMessageID` is assigned by the provider on send and should **not** be used as the business `requestId`: producer retries can create new physical messages with different IDs.

`deadlineEpochMs` must be interpreted per contract (UTC epoch milliseconds). Workers may inspect the deadline to save resources, but must not treat worker-machine clocks as the sole arbiter for finalization.

### 2.2. Reply contract

```json
{
  "schemaVersion": 1,
  "requestId": "11111111-1111-1111-1111-111111111111",
  "responderId": "pricing",
  "resultStatus": "SUCCESS",
  "data": {
    "totalMinor": 129900,
    "currency": "VND"
  }
}
```

Replies must preserve the **same `JMSCorrelationID`** as the request; the `responderId` property must identify which worker replied. A `replyEventId` stable across retries can be included, but the logical key of **one reply slot** in this lesson is:

```text
(requestId, responderId)
```

Because the request needs only **one final result per branch**, that key prevents a single worker from incrementing the completion counter twice. If the business requires multiple reply revisions from the same worker, explicitly define `attempt/version` and a winning-version rule; never overwrite the first copy accidentally.

**Do not blindly trust any `responderId` declared in a message.** The aggregator must verify it against the registered expected set and client publish permissions; an arbitrary sender must not be allowed to inject a fake `"risk=SUCCESS"` reply.

### 2.3. Why a durable reply queue is usually better than a temporary queue

`JMSReplyTo` can point to a `TemporaryQueue` for short RPCs, but a temporary destination's lifecycle is tied to its owning connection. If the coordinator dies/restarts, the temporary queue can vanish, leaving slower replies with no valid destination.

For aggregations waiting seconds or minutes that must survive restarts, prefer an **explicitly provisioned standard reply queue**, such as `fanout.replies`. Multiple aggregator instances can compete on that queue while sharing **the same PostgreSQL database** for state synchronization. The reply queue needs proper ACLs, TTL/retention, and capacity.

## 3. State machine: completion, error results, and missing responses

We choose **ALL-RESPONSES** for the hands-on exercise: finalize early only when every branch has replied; if the deadline elapses, finalize with what has arrived.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Register expected set + deadline
    PENDING --> PENDING: Accept first reply from a responder
    PENDING --> FINALIZED: All expected replied
    PENDING --> FINALIZED: Deadline elapsed
    FINALIZED --> FINALIZED: Duplicate / late reply: observe only
    FINALIZED --> [*]
```

`state=FINALIZED` is an **immutable terminal state**. Outcome nature is stored separately:

| `outcome` | Condition | Meaning |
|---|---|---|
| `ALL_SUCCEEDED` | All replied, all `SUCCESS` | Every branch completed successfully |
| `COMPLETED_WITH_ERRORS` | All replied, one or more `ERROR` | No missing responses, but partial business failure |
| `TIMED_OUT` | Deadline reached while at least one reply still missing | Finalized partial result; explicitly lists missing responders |

Example:

```json
{
  "requestId": "11111111-1111-1111-1111-111111111111",
  "outcome": "TIMED_OUT",
  "received": {
    "pricing": {"resultStatus": "SUCCESS", "totalMinor": 129900},
    "inventory": {"resultStatus": "SUCCESS", "available": true}
  },
  "missingResponders": ["risk"],
  "finalized": true
}
```

**Never use raw reply count to decide completion.** If pricing sends three replies due to network retries, three messages cannot substitute for inventory and risk responses.

### 3.1. Deadline definition requires a time source and decision point

For example, `deadlineAt = createdAt + 2 seconds` is stored in PostgreSQL as `TIMESTAMPTZ`. In this design, a reply is **accepted into the result set** only if the aggregator acquires the request's transaction lock and checks the **database clock** showing the deadline has not passed. This is a **deadline measured at aggregator processing time**, not when the worker claims to have sent it.

Consequence: a reply might be sent before the deadline yet reach the DB after the deadline due to backlog/network and be treated as **late**. That is a consistent policy; if an SLA must be judged by broker-receipt time, design trustworthy timestamp evidence rather than trusting worker-reported timestamps by default.

### 3.2. Policies other than ALL-RESPONSES

| Policy | When to finalize early? | Things to watch |
|---|---|---|
| **All** | All branches received | Easy to reason about; slowest branch dictates latency |
| **Quorum** | `k` replies **valid per criteria** | Must specify whether `k` means `k` successes or `k` replies regardless of error |
| **First-success** | First successful reply | Does not mean waiting for all branches to aggregate |
| **Best-effort until deadline** | Finalize only at deadline | Always uses the full window for late-arriving replies |

For pricing/inventory/risk, **a 2/3 quorum is not necessarily safe**: missing risk may disallow checkout. Choose the policy from business rules, not merely to reduce latency.

## 4. Persisting state reliably in PostgreSQL

Do not hold aggregation state only in an in-memory `ConcurrentHashMap<UUID, List<Reply>>`:

- Process restarts lose expected responders and received replies.
- Multiple aggregator instances do not share state.
- There is no strong lock to resolve the **last reply vs. timeout** race.
- There is no reliable final record for API polling/redrive.

Minimal schema proposal:

```sql
CREATE TABLE fanout_jobs (
    request_id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    deadline_at TIMESTAMPTZ NOT NULL,
    state TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (state IN ('PENDING', 'FINALIZED')),
    outcome TEXT
        CHECK (outcome IS NULL OR outcome IN
              ('ALL_SUCCEEDED', 'COMPLETED_WITH_ERRORS', 'TIMED_OUT')),
    finalized_at TIMESTAMPTZ,
    CONSTRAINT ck_fanout_final
      CHECK ((state = 'PENDING' AND outcome IS NULL AND finalized_at IS NULL)
          OR (state = 'FINALIZED' AND outcome IS NOT NULL
              AND finalized_at IS NOT NULL))
);

CREATE TABLE fanout_expected (
    request_id UUID NOT NULL
        REFERENCES fanout_jobs(request_id),
    responder_id TEXT NOT NULL,
    PRIMARY KEY (request_id, responder_id)
);

CREATE TABLE fanout_replies (
    request_id UUID NOT NULL,
    responder_id TEXT NOT NULL,
    reply_event_id TEXT NOT NULL,
    result_status TEXT NOT NULL
        CHECK (result_status IN ('SUCCESS','ERROR')),
    payload_json JSONB NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (request_id, responder_id),
    FOREIGN KEY (request_id, responder_id)
        REFERENCES fanout_expected(request_id, responder_id)
);

CREATE TABLE integration_outbox (
    outbox_id BIGSERIAL PRIMARY KEY,
    dedupe_key TEXT NOT NULL UNIQUE,
    destination TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_fanout_jobs_due
    ON fanout_jobs (deadline_at)
    WHERE state = 'PENDING';

CREATE INDEX idx_integration_outbox_unpublished
    ON integration_outbox (created_at)
    WHERE published_at IS NULL;
```

### 4.1. Why have both `expected` and `replies` tables?

- `fanout_expected` is the **locked-in contract**: the aggregator knows which responders it is waiting for.
- `fanout_replies` holds at most one row per `(requestId, responderId)`.
- Missing responders are computed by **set difference**, not `"3 minus total messages received"`.

```sql
SELECT e.responder_id
FROM fanout_expected e
LEFT JOIN fanout_replies r
  ON r.request_id = e.request_id
 AND r.responder_id = e.responder_id
WHERE e.request_id = ?
  AND r.request_id IS NULL
ORDER BY e.responder_id;
```

The foreign-key constraint prevents saving a responder outside the expected set. Still, the application should validate input early to route invalid replies to quarantine instead of retrying endlessly.

### 4.2. Why `reply_event_id` and the unique key solve different problems

`reply_event_id` is useful for tracing **physical/logical reply messages** and producer retries. However, the unique business slot is one responder per request. Thus `PRIMARY KEY(request_id, responder_id)` is what enforces **one branch counted at most once**.

If two replies share the same slot with different payloads, never silently use `ON CONFLICT DO NOTHING` and assume a harmless duplicate. Compare `result_status` and normalized `payload_json`, record a contract violation, and apply a handling policy. `JSONB` compares JSON objects semantically at the PostgreSQL level, though it does not replace business schema normalization.

## 5. Initializing the aggregate and fan-out: avoid "job exists but requests never sent"

A particularly dangerous bug occurs when the coordinator commits the DB record and then crashes **before sending all three JMS requests**.

**Unsafe approach:**

```text
INSERT fanout_jobs(requestId)
COMMIT DB
send pricing request -> OK
send inventory request -> crash
send risk request -> never ran
```

The job will wait for two branches that **were never asked**, eventually timing out. The system could retry separately, yet it is hard to know which requests were already sent.

### 5.1. Outbox for fan-out tasks

Within **one DB transaction**, insert:

1. `fanout_jobs` with the deadline.
2. Three `fanout_expected` rows for pricing, inventory, risk.
3. Three `integration_outbox` rows, each holding a destination and one branch's JSON request.

Example SQL structure:

```sql
BEGIN;

INSERT INTO fanout_jobs(request_id, deadline_at)
VALUES (?, clock_timestamp() + INTERVAL '2 seconds');

INSERT INTO fanout_expected(request_id, responder_id)
VALUES (?, 'pricing'),
       (?, 'inventory'),
       (?, 'risk');

-- 3 outbox records; payload is normalized JSON request.
INSERT INTO integration_outbox
    (dedupe_key, destination, event_type, payload_json)
VALUES
    (?, 'pricing.requests', 'FanoutRequest', CAST(? AS jsonb)),
    (?, 'inventory.requests', 'FanoutRequest', CAST(? AS jsonb)),
    (?, 'risk.requests', 'FanoutRequest', CAST(? AS jsonb));

COMMIT;
```

Here `?` are JDBC parameters; the three `dedupe_key` values must be distinct, for example:

```text
fanout:11111111-1111-1111-1111-111111111111:dispatch:pricing
fanout:11111111-1111-1111-1111-111111111111:dispatch:inventory
fanout:11111111-1111-1111-1111-111111111111:dispatch:risk
```

**Note on short deadlines:** with a 2-second SLO, outbox relay latency consumes part of the deadline. If you need to separate request acceptance time from actual dispatch time, store `dispatchAt`/per-branch deadlines and define an explicit policy.

A background outbox publisher sends persistent messages to each destination and marks `published_at` after broker acceptance. If a crash occurs after JMS send but before updating the outbox, messages may be published **more than once**. This is **at-least-once publication**, requiring idempotency in workers and the aggregator.

Do not pretend that the outbox PostgreSQL transaction and the JMS commit form an XA transaction.

### 5.2. Simpler approach for a single-broker demo

If you do not need a database outbox in an exploratory test, you can send all three messages in **one JMS transacted Session**: either all three commit, or the JMS send batch rolls back. This approach is **not** atomic with creating `fanout_jobs` in PostgreSQL; use it only to learn/measure JMS fan-out before implementing the full outbox.

## 6. Java JMS: sending a three-queue fan-out batch

The `jakarta.jms` API example suits Spring Boot 3.x with the Artemis Jakarta client. If using ActiveMQ Classic, use a Jakarta-compatible client and matching OpenWire transport; do not mix `javax.jms` and `jakarta.jms`.

### 6.1. Java snippet sending three requests in one transacted Session

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.Destination;
import jakarta.jms.JMSException;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import java.util.Map;
import java.util.UUID;

public final class FanoutPublisher {
    private static final Map<String, String> DESTINATIONS = Map.of(
        "pricing", "pricing.requests",
        "inventory", "inventory.requests",
        "risk", "risk.requests"
    );

    public static void sendThree(
            ConnectionFactory connectionFactory,
            UUID requestId,
            Map<String, String> requestJsonByResponder,
            long deadlineEpochMs) throws JMSException {

        Connection connection = connectionFactory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                MessageProducer producer = session.createProducer(null);
                try {
                    Queue replyQueue =
                            session.createQueue("fanout.replies");

                    for (Map.Entry<String, String> target
                            : DESTINATIONS.entrySet()) {
                        String responder = target.getKey();
                        String payload =
                                requestJsonByResponder.get(responder);
                        if (payload == null) {
                            throw new IllegalArgumentException(
                                    "Missing payload for " + responder);
                        }

                        Destination destination =
                                session.createQueue(target.getValue());

                        TextMessage request =
                                session.createTextMessage(payload);
                        request.setJMSCorrelationID(
                                requestId.toString());
                        request.setJMSReplyTo(replyQueue);
                        request.setStringProperty(
                                "responderId", responder);
                        request.setIntProperty("schemaVersion", 1);
                        request.setLongProperty(
                                "deadlineEpochMs", deadlineEpochMs);

                        producer.send(
                                destination,
                                request,
                                DeliveryMode.PERSISTENT,
                                4,
                                0L); // Do not use TTL as aggregation deadline.
                    }

                    session.commit(); // Same JMS transaction.
                } catch (JMSException | RuntimeException error) {
                    try {
                        session.rollback();
                    } catch (JMSException rollbackError) {
                        error.addSuppressed(rollbackError);
                    }
                    throw error;
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

**Code limitations:** this is an **in-app producer helper**, excluding DB job creation or outbox relaying. `Map.of` does not guarantee iteration order; order is unnecessary because the **three tasks are independent**, and the coordinator correlates results by `responderId` rather than send order.

`timeToLive=0` means no automatic JMS expiration is set on requests; the business deadline is managed by `deadlineAt` in the DB. You can set an appropriate TTL to shed overdue work, yet if a message expires before a worker processes it, the aggregator must still **finalize with missing responders** accurately.

All queue names must be provisioned and authorized in production. On Artemis, verify ANYCAST queues/bindings and security roles; on Classic, verify authorization and destination policies.

### 6.2. Sending one topic message instead of three queues: when does it make sense?

If multiple services all need **the exact same event body**, a topic `checkout.quote.requested` can fan out to three **distinct subscriptions**:

```text
Topic checkout.quote.requested
  ├─ pricing-subscription   -> Pricing
  ├─ inventory-subscription -> Inventory
  └─ risk-subscription      -> Risk
```

Key differences:

- Non-durable topics do not retain backlogs for offline subscribers.
- Durable subscriptions need stable identities and client/broker configuration; they cannot be treated as three competing consumers on **one** unshared durable subscription.
- With Artemis MULTICAST, each subscription maps to a queue/binding; with Classic, standard JMS Topic/durable subscription semantics apply.
- The coordinator still needs to know the **expected responder set**; simply sending to a topic does **not** tell you who was subscribed at that moment.

When the three services have different command bodies, ACLs, or schemas, **three explicit queues** are usually simpler.

## 7. Worker replying with the right correlation and destination

A worker receives from its own queue, computes a result, and sends a reply to `JMSReplyTo`. If both receive and reply send occur on **the same broker and the same JMS transacted Session**, both JMS operations can commit together.

```java
import jakarta.jms.*;

public final class PricingWorkerOnce {

    public static boolean runOnce(ConnectionFactory factory)
            throws JMSException {

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue requestQueue =
                        session.createQueue("pricing.requests");
                MessageConsumer consumer =
                        session.createConsumer(requestQueue);
                MessageProducer producer =
                        session.createProducer(null);

                try {
                    connection.start();
                    Message incoming = consumer.receive(10_000L);
                    if (incoming == null) {
                        return false;
                    }

                    try {
                        String correlationId =
                                incoming.getJMSCorrelationID();
                        Destination replyTo =
                                incoming.getJMSReplyTo();

                        if (correlationId == null || replyTo == null) {
                            throw new IllegalArgumentException(
                                    "Missing correlation/reply destination");
                        }

                        // Production: parse/validate request body,
                        // compute real pricing, and verify replyTo ACL.
                        TextMessage reply = session.createTextMessage(
                            "{\"resultStatus\":\"SUCCESS\","
                            + "\"totalMinor\":129900,"
                            + "\"currency\":\"VND\"}");

                        reply.setJMSCorrelationID(correlationId);
                        reply.setStringProperty(
                                "responderId", "pricing");
                        reply.setStringProperty(
                                "replyEventId", correlationId + ":pricing");
                        reply.setStringProperty(
                                "resultStatus", "SUCCESS");

                        producer.send(replyTo, reply,
                                DeliveryMode.PERSISTENT, 4, 0L);

                        session.commit(); // Receive + reply send.
                        return true;
                    } catch (JMSException | RuntimeException error) {
                        try {
                            session.rollback();
                        } catch (JMSException rollbackError) {
                            error.addSuppressed(rollbackError);
                        }
                        throw error;
                    }
                } finally {
                    try {
                        producer.close();
                    } finally {
                        consumer.close();
                    }
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

The `inventory` and `risk` workers follow the same structure with different destinations, `responderId` values, and payloads.

**Limitations you must understand:**

1. `replyEventId` in the example is constructed **deterministically** from `requestId + responderId`; never generate a fresh random ID each time the same request is redelivered.
2. This is a **local JMS transaction**: it does not cover databases or HTTP calls the pricing worker might make. If a worker deducts stock in a DB and crashes before JMS commit, worker business logic needs idempotency.
3. `JMSReplyTo` should be validated/allowlisted against the designed reply queue; never let untrusted messages direct the worker to send to arbitrary destinations.
4. Replies may **arrive out of order**, which is fine: the coordinator does not assume "second reply = inventory"—it reads `responderId`.
5. `IllegalArgumentException` on malformed messages triggers rollback; production needs bounded retries/quarantine to avoid an infinite poison loop.

## 8. Aggregator: correlating replies with transactions and unique constraints

Now all three workers send to **the same queue** `fanout.replies`. Two aggregator instances may receive replies for the same request almost simultaneously. We must guarantee:

- Each `(requestId,responderId)` slot is counted **at most once**.
- Each job finalizes **only once**, when all replies arrive or the deadline expires.
- There is never a state in the database where the job is "FINALIZED without the final event recorded".
- If DB commit succeeds but JMS ACK fails, redelivering the reply **does not produce a second finalization**.

### 8.1. Algorithm inside a single DB transaction

```text
BEGIN
  SELECT fanout_jobs WHERE request_id = ? FOR UPDATE

  If not found:
    reject/quarantine unknown requestId
  If state = FINALIZED:
    record duplicate/late (if needed), do not alter outcome
  If deadline elapsed per database clock:
    finalize TIMED_OUT with existing replies
  Else:
    verify responderId belongs to fanout_expected
    INSERT fanout_replies ON CONFLICT DO NOTHING
    if duplicate: compare payload against stored reply
    if all responders have replied:
      finalize ALL_SUCCEEDED or COMPLETED_WITH_ERRORS
      INSERT final event into integration_outbox
COMMIT DB
After successful commit: JMS ACK/commit reply
```

**The single decision point** is the transaction holding the row lock on `fanout_jobs`. When the final reply and the timeout scanner run concurrently, both contend on **the same row lock** rather than updating independently.

### 8.2. SQL upserting a reply

Inside the transaction holding the job lock:

```sql
INSERT INTO fanout_replies
    (request_id, responder_id, reply_event_id,
     result_status, payload_json)
VALUES (?, ?, ?, ?, CAST(? AS jsonb))
ON CONFLICT (request_id, responder_id) DO NOTHING;
```

Check `executeUpdate()`:

- `1`: a new response slot was accepted.
- `0`: slot already existed; query the existing row to compare `result_status` and `payload_json`. If different, record a **conflicting duplicate** and do not overwrite automatically.
- FK violation because responder is not in the expected set: **must not** be counted as success; route to malformed/unauthorized reply handling.

Count completed branches **against the expected set**:

```sql
SELECT
  (SELECT COUNT(*)
     FROM fanout_expected e
    WHERE e.request_id = ?) AS expected_count,
  (SELECT COUNT(*)
     FROM fanout_replies r
    WHERE r.request_id = ?) AS received_count;
```

Because `fanout_replies` has an FK and unique primary key, `received_count` cannot exceed `expected_count` while data integrity holds. When the two counts match, every branch has **replied**; outcome still depends on whether any `ERROR` exists:

```sql
SELECT COUNT(*) AS error_count
FROM fanout_replies
WHERE request_id = ?
  AND result_status = 'ERROR';
```

### 8.3. Finalize and write the final event in the **same DB transaction**

```sql
UPDATE fanout_jobs
SET state = 'FINALIZED',
    outcome = ?,
    finalized_at = clock_timestamp()
WHERE request_id = ?
  AND state = 'PENDING';
```

Immediately after the UPDATE in the **same transaction**, write:

```sql
INSERT INTO integration_outbox
    (dedupe_key, destination, event_type, payload_json)
VALUES
    (?, 'fanout.results', 'FanoutFinalized',
     CAST(? AS jsonb))
ON CONFLICT (dedupe_key) DO NOTHING;
```

`dedupe_key` can be:

```text
fanout:11111111-1111-1111-1111-111111111111:final
```

`payload_json` must be the **final snapshot** containing the outcome, each received reply, and `missingResponders`, built from the data inside the locked transaction. When the DB commits, **FINALIZED status and the outbox final event coexist**. The relay can still send the final event more than once if it crashes at the publish/mark boundary, so downstream also needs idempotency by `requestId`.

## 9. Spring Boot 3.x: listener ACKs after DB state commits

### 9.1. Dependencies and baseline configuration

Using Spring Boot dependency management:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
```

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
    user: aggregator_app
    password: $¤{ARTEMIS_PASSWORD}
  datasource:
    url: jdbc:postgresql://localhost:5432/checkout
    username: checkout_app
    password: $¤{DB_PASSWORD}

fanout:
  timeout-scan-ms: 1000
```

This is **Artemis native** configuration. If using Classic, switch starter/provider/properties to Classic; never reuse URIs or clients without checking protocol compatibility. Queues must be provisioned on the broker with appropriate ACLs.

### 9.2. Listener factory using a local JMS transaction

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.boot.autoconfigure.jms
        .DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration(proxyBeanMethods = false)
@EnableJms
public class AggregateJmsConfiguration {

    @Bean("aggregateReplyListenerFactory")
    DefaultJmsListenerContainerFactory replyListenerFactory(
            ConnectionFactory connectionFactory,
            DefaultJmsListenerContainerFactoryConfigurer configurer) {
        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setSessionTransacted(true);
        factory.setConcurrency("1-4");
        factory.setPubSubDomain(false);
        return factory;
    }
}
```

This is the listener's **JMS transaction**: when the callback returns normally, the container commits/ACKs; when an exception escapes, the container rolls back so the broker can redeliver.

### 9.3. Listener extracts metadata only and delegates DB work to a separate service

```java
import jakarta.jms.JMSException;
import jakarta.jms.TextMessage;
import java.util.UUID;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class FanoutReplyListener {
    private final FanoutAggregationService service;

    public FanoutReplyListener(FanoutAggregationService service) {
        this.service = service;
    }

    @JmsListener(
        destination = "fanout.replies",
        containerFactory = "aggregateReplyListenerFactory"
    )
    public void onReply(TextMessage message) throws JMSException {
        String correlation = message.getJMSCorrelationID();
        String responder = message.getStringProperty("responderId");
        String replyEventId =
                message.getStringProperty("replyEventId");
        String resultStatus =
                message.getStringProperty("resultStatus");

        if (correlation == null || responder == null
                || replyEventId == null || resultStatus == null) {
            throw new IllegalArgumentException(
                    "Missing required reply metadata");
        }

        FanoutReply reply = new FanoutReply(
                UUID.fromString(correlation),
                responder,
                replyEventId,
                resultStatus,
                message.getText());

        // This service needs its OWN DB transaction, committed
        // before callback returns so the container ACKs JMS.
        service.acceptReply(reply);
    }
}

// Java 17 DTO example:
record FanoutReply(
    UUID requestId,
    String responderId,
    String replyEventId,
    String resultStatus,
    String jsonBody
) {}
```

If messages arrive as `BytesMessage` or another AMQP mapping, add a proper decoder instead of blindly casting to `TextMessage`. Invalid metadata needs a quarantine path and bounded retries; throwing infinitely on poison messages is not a complete solution.

### 9.4. DB transaction logic in the service

The snippet below illustrates the **core logic**; `assertExpected`, `verifyDuplicate`, `finalizeLocked`, and `rejectUnexpectedReply` are application methods you must implement per the SQL in section 8, not built-in Spring APIs:

```java
import java.time.OffsetDateTime;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class FanoutAggregationService {
    private final JdbcTemplate jdbc;

    public FanoutAggregationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional // DB manager, not JMS manager.
    public void acceptReply(FanoutReply reply) {
        JobState job = jdbc.queryForObject(
            "SELECT state, deadline_at FROM fanout_jobs "
            + "WHERE request_id = ? FOR UPDATE",
            (rs, rowNum) -> new JobState(
                rs.getString("state"),
                rs.getObject("deadline_at", OffsetDateTime.class)),
            reply.requestId());

        if (job == null) {
            throw new IllegalStateException("Unknown requestId");
        }

        // Row lock is held inside the DB transaction.
        if (!"PENDING".equals(job.state())) {
            // Late/duplicate: record separate metric/audit if needed.
            return;
        }

        OffsetDateTime dbNow = jdbc.queryForObject(
            "SELECT clock_timestamp()",
            (rs, rowNum) -> rs.getObject(1, OffsetDateTime.class));

        if (!dbNow.isBefore(job.deadlineAt())) {
            finalizeLocked(reply.requestId(), "TIMED_OUT");
            return;
        }

        assertExpected(reply.requestId(), reply.responderId());

        int inserted = jdbc.update(
            "INSERT INTO fanout_replies "
            + "(request_id, responder_id, reply_event_id, "
            + "result_status, payload_json) "
            + "VALUES (?, ?, ?, ?, CAST(? AS jsonb)) "
            + "ON CONFLICT (request_id, responder_id) DO NOTHING",
            reply.requestId(),
            reply.responderId(),
            reply.replyEventId(),
            reply.resultStatus(),
            reply.jsonBody());

        if (inserted == 0) {
            verifyDuplicate(reply); // Do not count again.
        }

        long expected = jdbc.queryForObject(
            "SELECT COUNT(*) FROM fanout_expected "
            + "WHERE request_id = ?",
            Long.class, reply.requestId());
        long received = jdbc.queryForObject(
            "SELECT COUNT(*) FROM fanout_replies "
            + "WHERE request_id = ?",
            Long.class, reply.requestId());

        if (received == expected) {
            long errors = jdbc.queryForObject(
                "SELECT COUNT(*) FROM fanout_replies "
                + "WHERE request_id = ? AND result_status = 'ERROR'",
                Long.class, reply.requestId());
            finalizeLocked(reply.requestId(),
                errors == 0 ? "ALL_SUCCEEDED"
                            : "COMPLETED_WITH_ERRORS");
        }
    }

    private record JobState(
        String state, OffsetDateTime deadlineAt) {}

    // The methods below are contracts to implement based on
    // section 8 SQL; not built-in Spring/JMS APIs.
    private void assertExpected(UUID id, String responder) {
        throw new UnsupportedOperationException("Implement expected check");
    }
    private void verifyDuplicate(FanoutReply reply) {
        throw new UnsupportedOperationException("Implement conflict check");
    }
    private void finalizeLocked(UUID id, String outcome) {
        throw new UnsupportedOperationException("Implement final + outbox");
    }
}
```

**Intentional caveat of the example:** this is an **algorithm skeleton**, not a complete runnable class. The last three methods must be implemented before deployment. `@Transactional` here must bind to the **database transaction manager**. If the project has both a `JmsTransactionManager` and a DB manager, specify `@Transactional(transactionManager="businessDbTransactionManager")` and confirm that manager actually governs the `DataSource` in use.

Key points that must not be missed:

- Spring invokes `acceptReply` **through a bean proxy**, so the DB transaction commits/rolls back before returning to the listener.
- Only after the DB commits does the listener return and the JMS container commit the ACK.
- A crash **after DB commit and before JMS ACK** can trigger redelivery; unique keys and job state safely ignore it.
- `finalizeLocked` must update `fanout_jobs` and insert into `integration_outbox` **in the same DB transaction**, without calling JMS send directly while holding the row lock.
- If the job is already finalized, the service returns cleanly and the listener ACKs; if reply data conflicts with the stored payload or is invalid, apply appropriate auditing/quarantine.

## 10. Timeout scanner: finalizing even when zero replies arrive

A system that checks deadlines **only when a reply arrives** has a flaw: if **no worker replies**, no callback ever runs to finalize the job. Therefore, a scanner/timer independent of the reply flow is required.

### 10.1. SQL selecting expired jobs with locking

In PostgreSQL, so multiple scanner instances do not process the same jobs twice:

```sql
BEGIN;

SELECT request_id
FROM fanout_jobs
WHERE state = 'PENDING'
  AND deadline_at <= clock_timestamp()
ORDER BY deadline_at
LIMIT 100
FOR UPDATE SKIP LOCKED;

-- For each locked request_id:
-- UPDATE fanout_jobs -> FINALIZED / TIMED_OUT
-- INSERT integration_outbox -> FanoutFinalized
-- (build result snapshot from expected/replies)
COMMIT;
```

`FOR UPDATE SKIP LOCKED` lets a scanner skip jobs currently locked by another transaction instead of all scanners piling up on the same row. Limit batch size and transaction duration so locks are not held too long.

This can be implemented with Spring `@Scheduled` and `TransactionTemplate` on the **DB manager**; a 1-second scan interval is only an operational parameter. With a 2-second deadline, polling every second can add up to 1s post-deadline latency; if SLAs are tight, evaluate scheduler, queue, and database latencies.

### 10.2. Race between the last reply and timeout

```text
T1: Risk reply arrives right near the deadline
T2: Timeout scanner sees job nearly overdue

Both request SELECT fanout_jobs ... FOR UPDATE.

If T1 acquires lock before deadline:
  T1 inserts risk, reaches 3 replies, FINALIZED/ALL_SUCCEEDED.
  T2 reads FINALIZED state -> cannot time it out anymore.

If T2 acquires lock after deadline has passed:
  T2 sets FINALIZED/TIMED_OUT with missing risk.
  T1 arrives later -> late reply, cannot alter finalized result.
```

The **linearization point** is the decision inside the DB transaction holding the lock on the same `request_id`. The outcome never depends on thread log order or the luck of a `ConcurrentHashMap`.

**Never combine** per-JVM in-memory timers with a DB timeout scanner lacking shared locking/transactions: both sides could emit conflicting final events.

### 10.3. How should replies arriving after the deadline be handled?

With an **immutable** final result, there are three options:

- **ACK and record a late-reply metric/audit:** do not modify the finalized `fanout_jobs` row.
- **Store in a separate `late_replies` table** if latency diagnostics are needed, ensuring it cannot accidentally count as an on-time expected reply.
- **Emit a new correction event** only if the business domain explicitly models result revisions/versions. That is a new flow, **never** a silent overwrite of the already published final event.

If an API returns `202 Accepted` with `requestId` and supports polling, `FINALIZED` status must remain consistent regardless of which instance serves the poll.

## 11. Operations: timeout does not mean workers stopped running

After the coordinator finalizes `TIMED_OUT`, workers may still be processing received messages. There is no standard JMS command that **cancels in-flight work across all workers** merely by updating aggregate state.

- If cancellation is required, send a dedicated **cancellation command** to each worker, treating it as **best-effort**; workers must check status before side effects.
- If the payload triggers irreversible actions (charging money, reserving stock), never "assume canceled" on timeout; use explicit business states and compensation.
- TTL or broker message expiry cannot recall work that has already started processing.
- Reaching the deadline does not mean workers failed: it only means the coordinator **did not receive accepted replies in time**.

### 11.1. How should HTTP respond?

With a 2-second deadline and possible partial results, two API styles are common:

| Style | Advantage | Must decide |
|---|---|---|
| `POST /checkout-quotes` returns `202` + `requestId` | Does not tie up HTTP threads while broker/workers run | Requires `GET /checkout-quotes/{id}` or event/callback for final result |
| HTTP waits up to a deadline then returns result | Convenient integration for synchronous callers | Caller timeout must cover overhead; specify partial result and retry rules |

When a caller retries `POST` due to HTTP timeout, use the **original request's idempotency key** to avoid spawning a **new fan-out job** for the same business operation. `requestId` is reused, not randomly regenerated on each retry.

### 11.2. Key metrics

| Metric | Operational question |
|---|---|
| `fanout_jobs_pending` | How many requests are still waiting? |
| `fanout_completion_latency` | How long from job creation to finalized? |
| `fanout_timeout_total` | Rate of finalizations due to missing replies? |
| `fanout_missing_responder_total{responder}` | Which branch is missing most often? |
| `fanout_reply_duplicate_total` | Are worker/client retries causing duplicate replies? |
| `fanout_reply_late_total` | Which replies pass the deadline or arrive after finalization? |
| `fanout_reply_conflict_total` | Are differing payloads appearing for the same slot? |
| `fanout_outbox_pending_age` | Is the request/final-event outbox relay falling behind? |
| `fanout_replies_queue_depth` | Is the aggregator keeping up with reply consumption? |

Do not log full payloads containing sensitive data; logging `requestId`, `responderId`, finalization timestamp, outcome, and latency is sufficient for investigation.

## 12. Common pitfalls and how to avoid them

| Pitfall | Consequence | Fix |
|---|---|---|
| Sending one message to a queue with three competing consumers | Only one worker processes it, not three branches | Three queues or a topic with three independent subscriptions |
| Using `JMSMessageID` as long-lived `requestId` | Retries create new IDs, breaking reply correlation | Stable business `requestId` + `JMSCorrelationID` |
| Matching by 1st/2nd/3rd reply instead of `responderId` | Out-of-order replies misattribute content | Key by `(requestId,responderId)` |
| Counting only total replies | One responder duplicating fills in for a missing branch | Unique constraint and expected set |
| Storing aggregate state in memory | Restarts lose state; multiple instances race | PostgreSQL state + row lock |
| No independent timeout scanner | Zero replies → job waits forever | Timer/sweeper with DB transaction |
| Timeout and reply callback finalize independently | Two conflicting final results | Same lock on job row, idempotent finalization |
| Returning partial result while hiding missing responders | Caller treats unknown data as success | Explicit `outcome` + `missingResponders` |
| Editing final result when late reply arrives | Caller already acted on old event; inconsistency | Immutable final or versioned correction event |
| Creating DB job then sending JMS requests without outbox | Crash leaves branches undispatched | Outbox + at-least-once relay |
| ACKing reply before DB commit | Crash loses the reply from the aggregator | DB commit before JMS ACK |
| Calling remote APIs inside a transaction holding row locks | Lock contention, backlogs, timeouts | Validate outside transaction; keep DB transactions short |
| Equating JMS transaction with database transaction | Crash between the two commits causes duplicates | Inbox/idempotency and outbox |
| Using `TemporaryQueue` for long-lived jobs | Coordinator restart loses the reply destination | Provisioned durable reply queue |
| Using an arbitrary quorum for the risk branch | Checkout proceeds without mandatory risk check | Policy grounded in business rules |

## 13. Mandatory test matrix

| Case | Scenario | Verification required |
|---|---|---|
| **All three, on time** | Pricing, inventory, risk all return SUCCESS | One `ALL_SUCCEEDED`, empty missing list |
| **All three, one ERROR** | Risk returns `ERROR` before deadline | `COMPLETED_WITH_ERRORS`; risk is not listed as missing |
| **One missing** | Risk does not reply | `TIMED_OUT`, `missingResponders=["risk"]` |
| **No replies** | All three workers down | Scanner still finalizes `TIMED_OUT`; no callback needed |
| **Duplicate** | Pricing replies three identical times | Still one response slot; no premature finalization |
| **Conflicting duplicate** | Pricing sends two different bodies for same `requestId` | Alert/quarantine; no silent overwrite |
| **Reply wrong `requestId`** | Correlation absent from DB | Not merged into another job; handled as unknown reply |
| **Reply wrong responder** | Responder not in expected set | Not counted; rejected/quarantined |
| **Out-of-order** | Risk arrives before pricing | Matched correctly by `responderId` |
| **Aggregator crash before DB commit** | Transaction rolls back, JMS unACKed | Redelivery and reprocessing; reply not lost |
| **Crash after DB commit before JMS ACK** | Reply redelivered | Unique key/state prevents double counting or second final event |
| **Last reply races timeout** | Two transactions near deadline | Exactly one final outcome |
| **Multiple aggregator instances** | 4 consumers on same reply queue | Shared DB lock/unique key; no multiple finals |
| **Outbox relay crash** | JMS send done, not marked published | Duplicate possible, yet workers/aggregator are idempotent |
| **Late reply** | Risk arrives after FINALIZED | Final unmodified; late metric/audit increments |
| **Coordinator restart** | Restart while PENDING | Reloads DB state; scanner still finalizes |

When testing concurrency, run **multiple independent processes/Sessions**; do not share one JMS Session across threads and mistake thread-safety bugs for aggregation bugs.

## 14. Applied exercises

1. A `checkout.requests` queue has three different consumers. Why do they **not** automatically perform a three-branch fan-out?
2. Pricing sends three reply copies with the same `requestId`. If the aggregator uses `count++` per message, what can happen? State the unique key required.
3. Inventory returns `ERROR`, risk does not respond. What outcome should appear at the deadline? Distinguish `ERROR` from `missingResponders`.
4. The coordinator creates the DB job then crashes after sending pricing and before inventory. How do you design the outbox so dispatches are never missed?
5. Why may `JMSReplyTo=TemporaryQueue` be unsuitable for aggregates that must survive coordinator restarts?
6. The last reply and the timeout scanner both try to finalize. Write the lock/transaction order required so only one outcome commits.
7. The DB commits the final risk reply, yet JMS ACK fails. Can redelivery create a second final event if designed properly? Why or why not?
8. With `quorum=2`, two replies are `SUCCESS` while risk has not answered yet; should payment complete immediately? Answer from domain requirements rather than counting alone.
9. After timeout, the pricing worker is still calling an external API. Can the coordinator cancel that side effect simply by deleting the message in the broker?
10. Design a polling endpoint returning `PENDING` or `FINALIZED` and a JSON contract with `outcome`, `received`, and `missingResponders`; explain how to keep the response immutable after finalization.

## 15. References

- [Enterprise Integration Patterns — Scatter-Gather](https://www.enterpriseintegrationpatterns.com/patterns/messaging/BroadcastAggregate.html): fan-out and aggregating multiple replies.
- [Enterprise Integration Patterns — Aggregator](https://www.enterpriseintegrationpatterns.com/patterns/messaging/Aggregator.html): correlation, completeness conditions, and aggregation algorithms.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): `JMSCorrelationID`, `JMSReplyTo`, Queue/Topic, session transactions.
- [Spring Framework — JMS](https://docs.spring.io/spring-framework/reference/integration/jms.html): listener containers and `JmsTemplate`.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): `SELECT ... FOR UPDATE` and row locks.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): unique keys and duplicate handling.
- [PostgreSQL — SELECT / SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html): concurrent scanners with `FOR UPDATE SKIP LOCKED`.
- [ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): ANYCAST/MULTICAST and queues/subscriptions.
- [ActiveMQ Classic — JMS](https://activemq.apache.org/components/classic/documentation/jms): JMS API and broker.

**Conclusion:** Reliable fan-out requires **a durably stored expected branch set**, **a stable `requestId` and accurate correlation**, **a single reply slot per responder**, **a deadline with an authoritative time source**, and **a single transaction that finalizes the outcome**. When responses are missing, return a partial result with `missingResponders` instead of waiting indefinitely; when replies arrive late or are redelivered, never mutate the published final state. Outbox publishing for dispatches/final events and idempotent workers complete the Scatter–Gather pattern so it survives crashes between the DB and JMS.
