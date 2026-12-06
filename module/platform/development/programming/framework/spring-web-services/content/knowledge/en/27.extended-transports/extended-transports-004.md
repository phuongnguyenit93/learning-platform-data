# JMSReplyTo, Correlation, and Matching Requests to Responses

When SOAP uses **JMS as a transport**, the request is sent to a destination and the response is a separate JMS message. The client needs to tell the responder where to send the reply and match the incoming reply to the exact waiting request. The two primary mechanisms are **`JMSReplyTo`** and **`JMSCorrelationID`**.

- **`JMSReplyTo`** specifies the destination that receives the response.
- **`JMSCorrelationID`** links the reply to the request/conversation.
- **`JMSMessageID`** is an identifier assigned to a message by the JMS provider.
- **Business request key** identifies business intent and serves idempotency; it is distinct from JMS identifiers.

In **Spring Web Services (Spring-WS)**, the SOAP Envelope, XSD/WSDL, JAXB, endpoints, SOAP Faults, and WS-Security define SOAP content/policies. JMS transports the messages. A request/reply design must define destinations, correlation, timeouts, concurrency, retries, redelivery, transactions, and business state.

> **Rule of thumb:** `JMSReplyTo` answers “where should the response go?”; `JMSCorrelationID` answers “which request does this response belong to?”. Neither mechanism proves that business logic committed exactly once.

## 1. Request/Reply Flow

Suppose a partner sends a SOAP `GetOrder` request to the `orders.request` queue. The service receives the request, processes the SOAP Body, and sends the response to the destination in `JMSReplyTo`.

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant Q as JMS request queue
    participant S as Spring-WS service
    participant R as JMS reply destination
    C->>Q: SOAP request + JMSReplyTo + correlation
    S->>Q: Receive request
    S->>S: Process SOAP operation
    S->>R: SOAP response + matching JMSCorrelationID
    R-->>C: Reply message
    C->>C: Match reply with pending request
```

Request and reply are two distinct JMS messages. A client may time out after the broker accepts the request; a response may arrive late; a consumer may redeliver; a responder may crash between business commit and reply send. **Message lifecycle** must be distinguished from **business lifecycle**.

## 2. Four Types of Identifiers

| Value | Creator | Scope | Purpose |
| --- | --- | --- | --- |
| `JMSMessageID` | JMS provider | Single JMS message | Message identification |
| `JMSCorrelationID` | Application/pattern | Message relationship | Pairing reply with request |
| `JMSReplyTo` | Producer | Reply destination | Response routing |
| WS-A `MessageID`/`RelatesTo` | SOAP sender/responder | SOAP message pair | SOAP-layer correlation |
| Business request key | Application | Single business intent | Idempotency and status lookup |

Example:

```text
Request:
  JMSMessageID       = ID:broker-123
  JMSCorrelationID   = corr-8f27
  JMSReplyTo         = temporary://reply-queue-91
  businessRequestKey = create-order-421

Response:
  JMSMessageID       = ID:broker-456
  JMSCorrelationID   = ID:broker-123
```

If a client retries the same business intent, the provider may assign a new `MessageID`. Never use `JMSMessageID`/`JMSCorrelationID` as a default idempotency key.

## 3. `JMSReplyTo`: Where to Send the Response

`JMSReplyTo` is a JMS header field of type `Destination`. A request producer can attach a queue or topic:

```java
// JMS API pseudocode
Message request = session.createTextMessage(soapEnvelope);
request.setJMSReplyTo(replyQueue);
producer.send(request);
```

The responder reads the destination:

```java
Destination replyTo = request.getJMSReplyTo();
if (replyTo != null) {
    Message response = session.createTextMessage(soapResponse);
    producer.send(replyTo, response);
}
```

This is pseudocode, not a complete Spring-WS configuration. The application must also manage sessions, transactions, serialization, correlation, and broker errors.

If `JMSReplyTo` is missing, the operation may be one-way. For operations requiring a reply, reject or handle the error per contract. Responders should never invent destinations arbitrarily.

### Security Risks

An untrusted producer could specify an arbitrary destination and trick the responder into sending sensitive data to an attacker-controlled queue. Authenticate producers, enforce destination allowlists, configure broker ACLs for send/receive/create-temporary-destination, and limit returned data.

**`JMSReplyTo` is routing metadata, not an authorization policy.**

## 4. `JMSCorrelationID`: Matching Replies

When multiple requests are in flight, replies can arrive out of order:

```text
Pending:
  corr-A -> GetOrder(42)
  corr-B -> GetOrder(43)
  corr-C -> GetOrder(44)

Arrival:
  corr-C -> response for GetOrder(44)
  corr-A -> response for GetOrder(42)
  corr-B -> response for GetOrder(43)
```

The client uses a pending registry such as `correlationId → future` to complete the right call. A correlation ID should be unique within scope, use a consistent format, be cleaned up after success/fault/timeout, contain no secrets, and never act as a tenant identity.

## 5. Two Correlation Patterns

### Pattern A: Echo Request `JMSCorrelationID`

The client generates an ID before sending:

```java
String correlationId = UUID.randomUUID().toString();
request.setJMSCorrelationID(correlationId);
request.setJMSReplyTo(replyQueue);
producer.send(request);
```

The responder echoes the ID:

```java
response.setJMSCorrelationID(request.getJMSCorrelationID());
replyProducer.send(request.getJMSReplyTo(), response);
```

Since the client knows the ID before sending, it can register the pending future prior to the request.

### Pattern B: Request `JMSMessageID`

The client sends the request and retrieves the provider-assigned ID:

```java
request.setJMSReplyTo(replyQueue);
producer.send(request);
String requestId = request.getJMSMessageID();
```

The responder uses the request `MessageID` as the reply's correlation ID:

```java
response.setJMSCorrelationID(request.getJMSMessageID());
replyProducer.send(request.getJMSReplyTo(), response);
```

| Criterion | Pattern A | Pattern B |
| --- | --- | --- |
| Generated by | Client | JMS provider |
| Known before send | Yes | Usually no |
| Reply correlation | Echoes request correlation | Equals request `MessageID` |
| Requirement | Responder echoes properly | Provider generates `MessageID` |
| Business idempotency | Needs separate key | Needs separate key |

**Choose one consistent pattern.** In Pattern B, compare the reply `JMSCorrelationID` against the request `JMSMessageID`, not the request `JMSCorrelationID`. If the provider disables `MessageID` generation, Pattern B will not work.

## 6. Temporary vs. Static Reply Queues

A temporary queue can be scoped to the connection/session lifecycle. The client should create the destination and register its consumer before sending the request:

```mermaid
sequenceDiagram
    participant C as Client
    participant B as Broker
    participant S as Service
    C->>B: Create temporary queue and consumer
    C->>B: Send request + ReplyTo + correlation
    B->>S: Deliver request
    S->>B: Send reply to ReplyTo
    B-->>C: Deliver reply
```

Temporary destinations are convenient for short-lived calls but do not act as durable inboxes across restarts; clusters may restrict cross-node delivery. For long-running workflows, use a durable named reply queue/inbox and persist pending state durably.

A static reply queue can serve many requests. The client needs a dispatcher matching by correlation. If multiple processes consume the same queue while holding separate in-memory pending registries, one process can consume another process's reply and drop it. Use per-instance queues, a centralized dispatcher, or a shared durable registry.

## 7. Selectors and Pending Registries

A JMS selector can filter by correlation:

```java
String selector =
        "JMSCorrelationID = '" + escapedCorrelationId + "'";
MessageConsumer consumer =
        session.createConsumer(replyQueue, selector);
```

Never concatenate untrusted values into selectors; escape quotes per JMS syntax and constrain ID formats.

| Strategy | Advantage | Trade-off |
| --- | --- | --- |
| Consumer per request | Easy matching | Many consumers |
| Single consumer + dispatcher | Few consumers | Requires thread-safe pending map |
| Dedicated queue per client | Isolation | Many destinations |
| Durable inbox | Restart recovery | Requires persistence/cleanup |

A pending registry needs atomic registration, single completion/failure, timeout cleanup, late/duplicate handling, and capacity bounds.

## 8. Pending Registry Example

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class PendingReplies<T> {
    private final ConcurrentMap<String, CompletableFuture<T>> pending =
            new ConcurrentHashMap<>();

    public CompletableFuture<T> register(String id) {
        CompletableFuture<T> future = new CompletableFuture<>();
        if (pending.putIfAbsent(id, future) != null) {
            throw new IllegalStateException("Duplicate correlation id");
        }
        return future;
    }

    public boolean complete(String id, T reply) {
        CompletableFuture<T> future = pending.remove(id);
        if (future == null) return false;
        future.complete(reply);
        return true;
    }
}
```

This is an in-memory example without timeout scheduling, restart recovery, or persistence. The flow is: generate ID, register pending before sending, send request, reply consumer looks up correlation, complete future, and clean up. Replies arriving after timeout are late replies; never let the map grow unbounded.

In Pattern B, the pending key depends on the `MessageID` obtained after sending; ensure fast replies are not missed via an appropriate dispatcher/sender.

## 9. Spring-WS JMS Transport and Versions

Spring-WS supports JMS transport in corresponding versions/modules. The architecture can include `WebServiceTemplate`, JAXB marshaller/unmarshaller, JMS message sender/receiver, connection factory, and listener/container. Exact artifacts/APIs depend on Spring-WS, Spring Framework, and the JMS API namespace: `javax.jms` or `jakarta.jms`.

```text
SOAP client
  WebServiceTemplate + JAXB
  JMS WebServiceMessageSender
    ConnectionFactory + request destination
    JMSReplyTo + correlation

JMS broker
  request queue
  reply destination

SOAP service
  JMS listener/receiver
  SOAP processing + EndpointMapping
  EndpointInterceptor / WS-Security
  Application service + JMS reply
```

Conceptual bean wiring:

```java
// Pseudocode: API depends on Spring-WS version.
@Bean
WebServiceTemplate soapOverJmsTemplate(
        Jaxb2Marshaller marshaller,
        WebServiceMessageSender jmsSender) {
    WebServiceTemplate template = new WebServiceTemplate();
    template.setMarshaller(marshaller);
    template.setUnmarshaller(marshaller);
    template.setMessageSender(jmsSender);
    return template;
}
```

The JMS sender must configure destinations, reply handling, timeouts, and correlation. Do not assume HTTP URLs or `SoapActionCallback` govern JMS metadata automatically.

Before deploying, verify: `javax`/`jakarta` API; JMS transport artifact; whether the sender creates temporary queues automatically; correlation pattern; whether the receiver copies/echoes IDs; timeout and transaction/ack semantics; and cluster support for temporary destinations. Cross-check dependencies/Javadoc and test against a real broker.

## 10. `JMSReplyTo` Differs from WS-Addressing `ReplyTo`

A SOAP Header may carry a WS-Addressing `ReplyTo`:

```xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>https://callback.example.com/soap</wsa:Address>
</wsa:ReplyTo>
```

| Criterion | `JMSReplyTo` | WS-Addressing `ReplyTo` |
| --- | --- | --- |
| Location | JMS header | SOAP Header |
| Address type | JMS `Destination` | `EndpointReference` |
| Processed by | JMS provider/adapter | WS-Addressing/SOAP |
| Role | JMS response destination | SOAP response/fault routing |
| Correlation | `JMSCorrelationID` | `MessageID`/`RelatesTo` |

Never automatically treat a WS-Addressing URI as a JMS destination or vice versa. If both are used, the contract must specify the source of truth and consistency validation.

## 11. Timeouts, Late Replies, and Unknown State

A request already in the broker may still be processing when the caller times out:

```mermaid
sequenceDiagram
    participant C as Client
    participant B as Broker
    participant S as SOAP service
    C->>B: Send request
    B->>S: Deliver
    S->>S: Commit business transaction
    Note over C: Receive timeout expires
    C--xB: Stop waiting
    S->>B: Publish reply
    B-->>B: Reply remains in destination
```

A timeout does not prove the request was canceled; canceling a future does not retract a sent message. Business cancellation requires a dedicated cancellation operation with authorization and race handling.

| Situation | Meaning |
| --- | --- |
| Send timeout | Producer/broker did not finish sending |
| Receive timeout | No reply observed within the wait window |
| Message TTL expired | Broker discarded message per policy |
| Slow consumer processing | Check concurrency/redelivery |
| Overall deadline | Caller ran out of wait time |

When it is unknown whether the business transaction committed, the client should hold state `UNKNOWN` or `PENDING`. Empty, nonexistent, or duplicate correlations must be rejected or quarantined; never match by arrival order.

## 12. Transactions and Idempotency

A listener may receive a JMS request, parse/verify SOAP, call an application service, commit the database, build a reply, and acknowledge the JMS receive. The DB commit and JMS reply send are typically **two separate resources**, not atomic by default.

| Crash point | DB | Request | Reply | Handling approach |
| --- | --- | --- | --- | --- |
| Before processing | Uncommitted | Can redeliver | None yet | Controlled retry |
| After DB commit, before reply | Committed | Depends on ack | None yet | Idempotency/status |
| After reply, before ack | Committed | May redeliver | May exist | Dedupe/recovery |
| After ack, before DB commit | Uncommitted | Acked | None | Avoid early ack / durable work |

A JMS transaction does not automatically cover the database. XA/JTA can coordinate resources at the cost of extra complexity; recovery and idempotency are still needed.

```sql
CREATE TABLE soap_request_dedup (
    caller_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    operation_name VARCHAR(80) NOT NULL,
    business_request_key VARCHAR(128) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    state VARCHAR(24) NOT NULL,
    result_reference VARCHAR(128),
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (
        caller_id, tenant_id, operation_name, business_request_key
    )
);
```

Same key and fingerprint can return the stored result/status; same key with a different payload must be rejected. Claiming the key must be atomic via unique constraints/transactions/locking. **Correlation does not prevent duplicate business effects.**

## 13. Retries, Redelivery, and DLQs

Distinguish client retries (sending a new message); broker redelivery (re-delivering a message); SOAP retries (re-sending an envelope); and business retries (retrying the same intent with the same key).

| Type | Trigger | Risk |
| --- | --- | --- |
| Broker redelivery | Provider/container | Endpoint runs again |
| Client retry | SOAP client | Duplicate business effect |
| Downstream retry | Application | Duplicate external side effect |
| DLQ redrive | Operations | Replaying stale data |

A retry policy needs fault classification, backoff/jitter, budgets, max delivery limits, DLQs, replay approvals, idempotency, and rules for keeping or rotating correlation IDs. Do not retry every SOAP Fault.

## 14. Securing Destinations and Correlation

JMS transport is not automatically safe simply because the broker sits on an internal network.

| Principal | Permissions |
| --- | --- |
| SOAP client partner A | Send to assigned request queue; receive A's replies |
| SOAP service | Consume requests; send to allowed replies |
| Operations | Manage destinations/DLQs per procedure |
| Monitoring | View metrics without needing to read Bodies |
| Other partner | Cannot consume A's reply queue |

Secure the broker with TLS/mTLS or appropriate authentication, ACLs on queues/topics/temporary destinations, service identities, and retention policies. Never log raw SOAP or tokens.

Guessable or spoofed correlations can cause mismatches on shared queues. Use unique, hard-to-guess IDs, scope pending registries by partner/tenant/destination, enforce ACLs, and validate source identity. **Correlation only pairs messages; it does not authenticate the sender.**

## 15. SOAP Faults, Message Bodies, and Ordering

SOAP Faults can be wrapped in JMS replies while preserving correlation. Clients must distinguish SOAP Faults, JMS exceptions, timeouts, malformed SOAP replies, and correlation mismatches. Never convert every broker error into a SOAP `Receiver` fault; broker errors may lack a SOAP Envelope altogether.

JMS supports `TextMessage`, `BytesMessage`, `ObjectMessage`, `MapMessage`, and `StreamMessage`. Which body type the Spring-WS adapter uses depends on implementation/version. Choose a representation supported by both transport and partners; avoid native Java serialization for untrusted messages. XSD Body validation does not automatically validate JMS headers/properties or attachments.

`JMSCorrelationID` **does not guarantee ordering**. When business ordering matters, use broker grouping/partition/ordering features or application sequencing; never use correlation IDs as sequence numbers.

## 16. Testing and 40-Case Matrix

Mock sessions verify headers are set, but **do not prove** temporary queue routing, selectors, broker ACLs, redelivery, DLQs, expiration, or cluster failover. Run broker integration tests against the actual provider/version.

| Level | Test | Proves |
| --- | --- | --- |
| JMS header unit | `ReplyTo`/`CorrelationID`/`MessageID` | Pattern accuracy |
| Pending registry | Concurrent calls, out-of-order replies | Accurate matching |
| Responder | Echo/copy correlation | Right reply ID |
| Temporary queue | Create/receive/close | Lifecycle |
| Shared queue | Multiple clients/consumers | No cross-process misdelivery |
| Timeout/late reply | Reply after timeout | Cleanup/reconciliation |
| Redelivery/transaction | Crash injection | Idempotency/recovery |
| SOAP contract | XSD/JAXB/QName/Fault | WSDL/XSD compliance |
| Security | Broker ACL/WS-Security | Destination isolation |
| Cluster | Reconnect/failover | State recovery |

| Code | Scenario | Outcome to verify |
| --- | --- | --- |
| J01 | Valid `ReplyTo` | Reply goes to right destination |
| J02 | Missing `ReplyTo` on one-way | Matches contract |
| J03 | Missing `ReplyTo` when reply required | Rejected |
| J04 | Nonexistent destination | Error classified |
| J05 | Producer lacks destination permission | ACL denies |
| J06 | Temporary queue | Reply follows lifecycle |
| J07 | Connection closed before reply | Late-reply handling |
| J08 | Temporary destination not cross-node | Test catches it |
| J09 | Static queue with multiple pending | Dispatcher matches |
| J10 | Two processes share queue | No dropped replies |
| J11 | Pattern A | Correlation echoed |
| J12 | Pattern B | Correlation matches `MessageID` |
| J13 | `MessageID` generation disabled | Fails fast |
| J14 | Wrong correlation compared in Pattern B | Test catches it |
| J15 | Out-of-order replies | Right future completed |
| J16 | Duplicate correlation | Duplicate rejected |
| J17 | Empty correlation | Rejected/quarantined |
| J18 | Unmatched correlation | Late/unknown metrics |
| J19 | Duplicate reply | Not completed twice |
| J20 | Reply after timeout | Late-reply policy |
| J21 | Selector with quotes | Safely escaped |
| J22 | Multiple selector consumers | Correct provider behavior |
| J23 | Correlation contains secret | Rejected/not logged |
| J24 | Guessing another client's ID | ACL/scope prevents match |
| J25 | WS-A `MessageID` differs from JMS ID | No layer confusion |
| J26 | WS-A `RelatesTo` valid, JMS wrong | Rejected |
| J27 | SOAP Fault reply | Correlated properly |
| J28 | Malformed XML reply | Not treated as success |
| J29 | Wrong XSD/QName | Validation rejects |
| J30 | Broker redelivery after rollback | Idempotent |
| J31 | Retry with same business key | No duplicate result |
| J32 | Crash after DB commit, before reply | Status/reconcile |
| J33 | Crash after reply, before ack | Recovery |
| J34 | TTL expired | Expired/timed out |
| J35 | DLQ redrive | Replay audit/idempotency |
| J36 | Broker failover | Destinations/correlation intact |
| J37 | Multi-consumer cluster | Pending state on right node |
| J38 | Shutdown with pending requests | Cleanup |
| J39 | Reply sent to different tenant | ACL/auth prevents leak |
| J40 | Spring-WS + real broker | Interoperability |

For replay/redrive/payment tests, measure **committed business effects**, not just listener invocation counts. Use synthetic data only in isolated environments.

## 17. Diagnostics, Exercise, and Checklist

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Timeout, yet service created order | Slow/lost reply or closed temp queue | Business key/status |
| Reply in queue, call still pending | Correlation mismatch | Pattern and IDs |
| Reply never arrives | `ReplyTo`/ACL/destination error | Headers/broker logs |
| Another process grabs reply | Shared queue lacking ownership | Consumer/pending scope |
| Concurrent calls fail | Duplicate IDs/unsafe map | Atomic registration |
| Out-of-order replies corrupt data | Matching by arrival order | Match correlation |
| Request runs multiple times | Redelivery/retry | Delivery count/idempotency |
| Fault treated as success | Fault not parsed | Fault mapping |
| Temporary queue lost on restart | Non-durable | Inbox/operation state |
| WS-A right, JMS wrong | Conflating two layers | Contract mapping |

### Investigation Procedure

1. Confirm the producer sent the message and the broker received it.
2. Record sanitized metadata: destination, `MessageID`, correlation, reply destination, timestamp, delivery count.
3. Confirm the responder read the right `JMSReplyTo`.
4. Confirm Pattern A/B and the reply value.
5. Check consumer/selector/dispatcher/pending registry in the right process.
6. Check timeout, TTL, temporary destination, and late replies.
7. Check SOAP Envelope/Fault/XSD after correlation matches.
8. Look up business key and DB state.
9. Check ack/redelivery/DLQ/failover.
10. Run regression tests against the actual provider/version.

### Exercise: `GetOrder` with 500 Concurrent Requests

A Spring-WS client sends 500 `GetOrderRequest` messages to `orders.request`; the client uses a static reply queue per partner; each request has variable latency and some calls time out.

The design needs: reply queue restricted by ACL; explicit choice of Pattern A or B; consumer/dispatcher opened prior to send; dispatcher consulting a pending map; timeouts transitioning calls to `UNKNOWN`/`TIMED_OUT`; a late-reply policy; separate business keys for side-effecting commands; SOAP Faults sent as correlated replies; and tests for concurrency, out-of-order replies, duplicate/wrong correlation, timeouts, redelivery, failover, and tenant isolation.

**Acceptance criteria:** every pending call receives its exact reply; unknown/late replies never falsely complete calls; timeouts are never misread as rollbacks; redelivery never causes duplicate business effects.

### Checklist

1. Lock down the transport binding and actual JMS provider/version.
2. Specify `JMSReplyTo`: queue/topic, static/temporary, owner, and ACLs.
3. Choose one correlation pattern and document it.
4. Never mix both patterns without a mapping contract.
5. Create the pending registry before sending.
6. Match by correlation, never by arrival order.
7. Scope correlation by partner/tenant/destination.
8. Design temporary queue lifecycles; use durable inboxes for long workflows.
9. Protect shared reply queues with ACLs/dispatcher ownership.
10. Validate `JMSReplyTo` is permitted.
11. Keep SOAP and JMS correlation separate; map WS-A only when defined by contract.
12. Distinguish `MessageID`, `CorrelationID`, and business keys.
13. Define timeout, TTL, deadline, cancellation, and late-reply behavior.
14. Decide transaction boundaries across JMS ack, DB commit, and reply send.
15. Maintain durable idempotency for side effects.
16. Classify retry/redelivery/DLQ policies; never retry every SOAP Fault.
17. Secure brokers/payloads and never log secrets/raw SOAP.
18. Handle SOAP Faults as correlated replies, separate from JMS exceptions.
19. Verify thread safety, capacity, and cleanup.
20. Test against a real broker for temporary destinations, selectors, redelivery, DLQs, and failover.
21. Test on the actual Spring-WS version; never assume API parity across releases.
22. Measure pending counts, reply latency, timeouts, late correlations, and DLQ depth.
23. Verify Java/.NET clients against the SOAP/WSDL/transport profile.
24. Document guarantee limits: a correlated reply does not mean exactly-once or atomic transactions.

**Conclusion:** `JMSReplyTo` tells the responder where to send the response; `JMSCorrelationID` lets the client pair the response with the right request. Two common patterns are echoing a client-generated correlation ID and using the request's `JMSMessageID` as the reply's correlation ID; both sides must agree on one consistent approach. In Spring-WS, the SOAP contract and JMS transport carry distinct metadata: WS-Addressing `MessageID/RelatesTo` do not automatically equate to JMS correlation. Enterprise designs must also govern reply destinations, shared consumers, selectors, timeouts, late replies, transactions, redelivery, DLQs, security, and business idempotency. Once those boundaries are defined and tested against a real broker/provider, request/reply operates reliably under concurrent load and distributed failures.
