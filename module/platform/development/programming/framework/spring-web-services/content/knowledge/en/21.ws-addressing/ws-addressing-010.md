# Distinguishing WS-Addressing from Reliable Messaging and Transaction Coordination

In enterprise SOAP systems, a message may be **sent to the right address yet lose its reply**, **delivered twice causing duplicate business effects**, or **delivered once while a multi-service flow still fails midway**. These three problems look similar because they all appear when distributed systems are imperfect; however, they belong to **three distinct solution layers**:

1. **WS-Addressing** answers: *who is this message directed to, which action does it belong to, where should replies/errors go, and which request does a reply relate to?*
2. **Reliable delivery** (such as WS-ReliableMessaging, abbreviated WS-RM) answers: *which messages have been delivered, do any need retransmission, are any duplicates or out of order?*
3. **Transaction / workflow coordination** (WS-Coordination, WS-AtomicTransaction, WS-BusinessActivity, sagas, or application orchestration) answers: *do multiple business steps complete, roll back, or compensate together under a consistent rule?*

This lesson belongs to the **WS-Addressing** chapter in the `SPRING_WEB_SERVICES` module. Its context is **contract-first** Spring Web Services (Spring-WS) development: XSD/WSDL design, JAXB, SOAP endpoints and clients, SOAP Faults, interceptors, XML security, WS-Security/certificates, and interoperability testing. What matters is not just knowing standard names, but **never using a standard at layer A to promise guarantees belonging to layer B or C**.

> **Principle:** Having a `wsa:MessageID` does not mean “received exactly once”; having a WS-RM acknowledgment does not mean “order committed”; having a local database transaction does not mean “all downstream systems committed together.”

## 1. Three Problem Layers in One Real-World Scenario

Suppose an e-commerce system calls a `CreateOrder` SOAP service. Next, it must reserve warehouse inventory and call a payment partner. The client hits a timeout creating the order, a retry creates two orders, and later inventory reservation succeeds while payment gets declined.

```mermaid
flowchart TD
    A["Application A sends CreateOrder over SOAP"] --> B["Routing / correlation"]
    B --> C["Message transported"]
    C --> D["Order service processes and commits"]
    D --> E["Reserve inventory"]
    E --> F["Authorize payment"]
    B -. "WS-Addressing: To / Action / ReplyTo / MessageID" .-> X["Who receives? Who replies? Which message is linked?"]
    C -. "WS-RM: Sequence / Ack / Retransmit" .-> Y["Under what guarantee is the message received and delivered?"]
    D -. "Idempotency key + durable state" .-> Z["Do not create two orders for one intent"]
    F -. "Saga / transaction coordination" .-> W["If payment fails, how are completed steps handled?"]
```

Breaking down each question:

| Question | Appropriate tool/mechanism | What must not be promised |
| --- | --- | --- |
| Which operation is the request calling? | `wsa:Action`; WSDL action; server endpoint mapping | Does not prove caller authorization |
| Which request does this response belong to? | `wsa:RelatesTo` referencing `wsa:MessageID` | Does not prove the server committed business state |
| Where should the reply be sent? | `wsa:ReplyTo` or default response mechanism | Does not guarantee the callback target is safe |
| Message lost in transit? | WS-RM or transport retries per profile | Does not automatically ensure one-time business effect |
| How many times did the message arrive? | WS-RM sequence/ack/dedupe | Does not automatically prove how many times payment ran |
| Client times out after creating an order? | Idempotency key, operation status query, reconciliation | Cannot infer “timeout = unprocessed” |
| Inventory reserved but payment fails? | Saga/compensation or suitable transaction protocol | WS-Addressing does not roll back inventory |
| Local DB commits, broker publish fails? | Transactional outbox + consumer deduplication | WS-RM does not replace local ACID/outbox |

### One Message Can Carry Multiple Standards Simultaneously

A SOAP Envelope can contain `wsa:Action`, `wsrm:Sequence`, and `wsse:Security` together. That **does not merge those standards into one**. Each extension has its own namespace, role, lifecycle, security policy, support scope, and faults. An integration system must design the **right combination** instead of thinking “enable WS-Addressing to get reliable delivery.”

## 2. WS-Addressing: Message-Level Routing and Correlation Metadata

WS-Addressing standardizes a set of **Message Addressing Properties (MAPs)** and **Endpoint References (EPRs)** independent of transport URL naming and routing. Common properties in WS-Addressing 2005/08:

| SOAP Header/property | Role | What it is not |
| --- | --- | --- |
| `wsa:To` | Logical destination address of the message | Recipient authentication or sender authorization |
| `wsa:Action` | URI describing action/operation semantics | Idempotency key or proof of processing |
| `wsa:MessageID` | Unique identifier of one message for correlation | Durable business deduplication |
| `wsa:ReplyTo` | EPR receiving replies, possibly anonymous | Proof that a callback URL is trusted |
| `wsa:FaultTo` | EPR receiving SOAP Faults when supported by profile | Guarantee that Faults will definitely be delivered |
| `wsa:RelatesTo` | Links current message to a prior message | Proof of business transaction commit |
| Reference parameters in EPR | Parameters identifying endpoint when routing messages | Authentication token or default domain transaction ID |

WS-Addressing has multiple historical specification versions/namespaces. This lesson consistently uses the **W3C WS-Addressing 2005/08** namespace:

```text
http://www.w3.org/2005/08/addressing
```

**Do not mix this namespace with older submissions/versions** just because headers share local names. A partner using an older profile may not understand 2005/08 headers, and vice versa.

### Action Name Is a URI, Not Necessarily a Fetchable URL

`wsa:Action = urn:example:orders:v1:CreateOrder` identifies the message type; it does not force the client to HTTP GET a URL named `CreateOrder`. The transport endpoint can still be `https://orders.example/ws` for dozens of operations.

## 3. Example SOAP Request with WS-Addressing and an XSD Contract

Suppose a contract-first order service publishes part of an XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.com/orders/v1"
           xmlns:ord="https://example.com/orders/v1"
           elementFormDefault="qualified">
    <xs:element name="CreateOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestKey" type="xs:string"/>
                <xs:element name="sku" type="xs:string"/>
                <xs:element name="quantity" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
    <xs:element name="CreateOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Example SOAP 1.1 over HTTPS (security headers omitted for brevity):

```http
POST /ws HTTP/1.1
Host: orders.example
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:CreateOrder"
```

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Header>
        <wsa:To>https://orders.example/ws</wsa:To>
        <wsa:Action>urn:example:orders:v1:CreateOrder</wsa:Action>
        <wsa:MessageID>
            urn:uuid:5f452c31-a31b-4a24-8153-5bc4af0d4a1a
        </wsa:MessageID>
        <wsa:ReplyTo>
            <wsa:Address>
                http://www.w3.org/2005/08/addressing/anonymous
            </wsa:Address>
        </wsa:ReplyTo>
    </soap:Header>
    <soap:Body>
        <ord:CreateOrderRequest>
            <ord:requestKey>business-intent-000000041</ord:requestKey>
            <ord:sku>BOOK-007</ord:sku>
            <ord:quantity>2</ord:quantity>
        </ord:CreateOrderRequest>
    </soap:Body>
</soap:Envelope>
```

This example illustrates **both identifiers coexisting**:

- `wsa:MessageID` identifies a **specific SOAP message** to correlate replies.
- `ord:requestKey` identifies **one order-creation intent** so the application prevents duplicates on retries.
- `wsa:Action` classifies the **SOAP action**.
- `wsa:To` names the **logical destination**, which may need alignment with the HTTP endpoint per profile.
- `wsa:ReplyTo` uses the **anonymous** address, normally compatible with synchronous request–response; it does not mean the sender requests a separate HTTP callback.

Not **every header in this example is mandatory** in every message; WS-Addressing, WSDL, and partner profiles dictate the exact constraints. Several properties have contextual defaults/conditions depending on the pattern.

## 4. Request–Response Linkage: `MessageID` and `RelatesTo`

A response may contain:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Header>
        <wsa:Action>urn:example:orders:v1:CreateOrderResponse</wsa:Action>
        <wsa:RelatesTo>
            urn:uuid:5f452c31-a31b-4a24-8153-5bc4af0d4a1a
        </wsa:RelatesTo>
        <wsa:MessageID>
            urn:uuid:0cd204f0-ed75-40ae-bd05-2afbb8d7b232
        </wsa:MessageID>
    </soap:Header>
    <soap:Body>
        <ord:CreateOrderResponse>
            <ord:orderId>ORD-9001</ord:orderId>
            <ord:status>CREATED</ord:status>
        </ord:CreateOrderResponse>
    </soap:Body>
</soap:Envelope>
```

`RelatesTo` links the response to the request it answers. However:

1. Having a **response** and a **matching `RelatesTo`** proves only the message relationship reported by the server; it does not replace identity verification, integrity checks, or business state validation.
2. A response can be lost **after the server has committed**. The client times out without ever receiving `RelatesTo`, yet the order may already exist.
3. A malicious sender can attach a spoofed `RelatesTo`. Where trust is required, apply WS-Security/trust policies to protected headers.
4. `MessageID` is not necessarily persisted long-term in a database or exposed as a status query API.
5. When retrying a business intent, a new SOAP message **may need a new MessageID**, whereas **`requestKey` must remain unchanged** for business deduplication.

### Why Not Use `MessageID` as an Idempotency Key?

You could build a custom profile defining `MessageID`-based deduplication, yet **WS-Addressing itself never promises** that the server stores every ID, compares payloads for the same ID, blocks concurrent duplicates, or replays prior results. A financial API needs an **explicit business idempotency contract**, not reliance on that header's presence.

## 5. `EndpointReference`, `ReplyTo`, and `FaultTo` Are Not Delivery Guarantees

An **EndpointReference (EPR)** names an endpoint address and may include reference parameters/metadata. Condensed example:

```xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>https://callback.partner.example/soap-replies</wsa:Address>
    <wsa:ReferenceParameters>
        <ctx:ConversationId
            xmlns:ctx="https://example.com/context/v1">conv-42</ctx:ConversationId>
    </wsa:ReferenceParameters>
</wsa:ReplyTo>
```

An EPR can help a partner **route a response to a logical conversation** or tenant. Still:

- `ReplyTo` is only the **requested destination address**; it does not guarantee the server sent it, the receiver processed it, or it arrived exactly once.
- `FaultTo` indicates the target for Faults (if applicable); it provides no durable queue, retries, or acknowledgments.
- An externally supplied EPR is **untrusted data**. Never connect to an arbitrary URL just because the SOAP Header is syntactically valid.
- Reference parameters **are not automatically credentials**; tenant/role values inside them must still be authenticated and authorized.

### SSRF Risks with Callbacks

A sender might set `ReplyTo` to an internal address:

```xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>http://127.0.0.1:8080/admin</wsa:Address>
</wsa:ReplyTo>
```

If the server opens connections to that address automatically, it can be exploited for **SSRF**. Safe callback design requires:

1. Using **pre-registered callback endpoints bound to authenticated partners** whenever possible.
2. Enforcing scheme/host/port, DNS, and redirect checks via allowlist/egress policies.
3. Blocking loopback, link-local, internal networks, and sensitive resources per policy.
4. Scoping callbacks to permitted operations and tenant permissions.
5. Never forwarding sensitive tokens/Bodies to unknown addresses.
6. Dedicated mechanisms for retries, callback receiver authentication, result persistence, and reconciliation if callbacks fail.

Even a `ReplyTo` signed with a partner's key still requires **destination authorization**: the signature proves who requested that URL, not that the URL is permitted by your system.

## 6. WSDL and WS-Addressing: An Action Contract Does Not Create Guarantees

In WSDL 1.1, operations and SOAP bindings may declare actions:

```xml
<!-- Fragment in wsdl:binding, SOAP 1.1 document/literal -->
<wsdl:operation name="CreateOrder">
    <soap:operation
        soapAction="urn:example:orders:v1:CreateOrder"/>
    <wsdl:input><soap:body use="literal"/></wsdl:input>
    <wsdl:output><soap:body use="literal"/></wsdl:output>
</wsdl:operation>
```

A WSDL may also include **WS-Addressing metadata** or WS-Policy to define `wsa:Action` for input/output and mandate addressing. Namespace/attribute names vary across `wsaw`, `wsam`, and older WS-Addressing profiles; inspect the **actual published WSDL**.

| What WSDL/XSD describes | What WSDL/XSD does not solve automatically |
| --- | --- |
| QNames of global input/output elements | Whether messages actually survive network transit |
| Request/response and business fault structure | Duplicate deliveries caused by retries |
| SOAP binding and `SOAPAction` | Idempotency of payment commands |
| WS-Addressing action metadata if declared | Multi-service rollback |
| WS-Policy/profile if published | Guaranteeing all implementations agree and enable the policy |

A WS-RM policy can be advertised via WS-Policy in supporting stacks, yet merely declaring `wsa:Action` in WSDL **does not enable reliable messaging**. Likewise, a `wsdl:fault` describing a business error does not make a transaction atomic.

## 7. WS-Addressing in Spring-WS: Routing and Callbacks

Spring-WS provides WS-Addressing utilities in supporting versions and configurations. On the server side, `@Action` together with **`AnnotationActionEndpointMapping`** maps WS-Addressing actions to endpoint methods. On the client side, `ActionCallback` attaches WS-Addressing metadata prior to transmission.

Illustrative server-side example:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.addressing.server.annotation.Action;

@Endpoint
public class OrdersAddressingEndpoint {

    @Action("urn:example:orders:v1:CreateOrder")
    @ResponsePayload
    public CreateOrderResponse create(
            @RequestPayload CreateOrderRequest request) {

        // Real applications must enforce authentication/authorization,
        // schema validation, and business idempotency before creating orders.
        return orderApplicationService.createIdempotently(request);
    }
}
```

This is an **illustrative fragment**: `orderApplicationService` is an undeclared application dependency here, and `CreateOrderRequest`/`CreateOrderResponse` are JAXB classes generated from XSD. Verify exact annotations, input/output action declarations, and mapping infrastructure on your **current Spring-WS version**; this does not replace servlet, message factory, or endpoint adapter configuration.

On the client side:

```java
import java.net.URI;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.addressing.client.ActionCallback;

public final class OrdersAddressingClient {
    private final WebServiceTemplate template;

    public OrdersAddressingClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object createOrder(CreateOrderRequest request) {
        return template.marshalSendAndReceive(
                "https://orders.example/ws",
                request,
                new ActionCallback(
                        URI.create("urn:example:orders:v1:CreateOrder")));
    }
}
```

`ActionCallback` is for **WS-Addressing** and differs from `org.springframework.ws.soap.client.core.SoapActionCallback` for `SOAPAction`. Some profiles require **consistent HTTP `SOAPAction` and `wsa:Action`**, while others use the SOAP 1.2 media-type action; follow your partner's SOAP binding/WSDL/policy.

**Do not put `@Action` and `@SoapAction` together and assume Spring-WS checks a logical AND of both.** They may be evaluated by separate endpoint mappings; verify precedence and enforce consistency policies explicitly if required by contract.

### Does Spring-WS Provide Full WS-RM or WS-AT Out of the Box?

**Never infer from Spring-WS's WS-Addressing support that full WS-ReliableMessaging, WS-AtomicTransaction, or transaction orchestration is included.** Those mechanisms require durable state, sequence managers/acks/retransmissions or coordinators, participant registration, and dedicated transaction protocols. If a project mandates specific WS-* standards, verify the **actual capabilities of your stack/extensions, versions, and partners**, or implement idempotency/sagas at the application layer.

## 8. What Does WS-ReliableMessaging Solve?

**WS-ReliableMessaging (WS-RM)** defines mechanisms for a source and destination to **reliably manage SOAP message delivery** within a sequence under configured delivery assurances. Common concepts include:

- **Sequence Identifier:** identifies a stream of messages.
- **MessageNumber:** ordinal position of a message within a sequence.
- **SequenceAcknowledgement:** reports which message numbers/ranges have been recorded at the RM destination.
- **Retransmission:** resends when acknowledgments are missing per policy.
- **Duplicate elimination:** prevents delivering the same message multiple times within the agreed sequence/assurance scope.
- **Ordering:** enforces delivery ordering when required by profile.
- **Sequence lifecycle:** sequence creation/termination, timeouts, and handling state desynchronization.

Condensed SOAP Header example using the OASIS WS-RM 1.1 namespace:

```xml
<wsrm:Sequence
    xmlns:wsrm="http://docs.oasis-open.org/ws-rx/wsrm/200702">
    <wsrm:Identifier>
        urn:uuid:b892c4b4-7ebf-47a8-b6ae-e31b0ff62d8d
    </wsrm:Identifier>
    <wsrm:MessageNumber>42</wsrm:MessageNumber>
</wsrm:Sequence>
```

This is a **fragment**, not the full WS-RM protocol: systems also need sequence setup/lifecycle, acknowledgments, and control messages.

### How Does WS-RM Differ from WS-Addressing?

| Concern | WS-Addressing | WS-ReliableMessaging |
| --- | --- | --- |
| Logical destination | `wsa:To` / EPR | Relies on managed endpoints/sequences |
| Message type | `wsa:Action` | Not a business operation identifier |
| Request–reply correlation | `wsa:MessageID` / `RelatesTo` | Sequence identifier, number, acknowledgment |
| Retransmission on loss | **Not defined** | Protocol-level retransmission mechanisms |
| Duplicate delivery detection | **Not guaranteed** | Can be provided per delivery assurance |
| Ordering guarantees | **Not defined** | Can be provided per policy/protocol |
| Business transaction atomicity | **No** | **No** |
| Undoing payment/inventory | **No** | **No** |

WS-RM can **use WS-Addressing** for message routing and correlation, yet that does not turn WS-Addressing into a reliable delivery protocol.

## 9. WS-RM Delivery Assurances and the Scope of “ExactlyOnce”

Reliable messaging specs/implementations commonly define:

| Delivery assurance | Intended meaning at the delivery layer | Remaining risk |
| --- | --- | --- |
| **AtMostOnce** | A message is delivered to the destination at most once within protocol scope | May be **dropped** on failure |
| **AtLeastOnce** | Attempts to deliver a message at least once given proper protocol/retention | May deliver **duplicates** |
| **ExactlyOnce** | Combines no loss and no duplicate delivery at the **defined delivery layer** | Does not guarantee single DB commit / single payment |
| **InOrder** | Messages are delivered in sequence order | Does not order transactions across independent services |

Never interpret “ExactlyOnce” as **system-wide exactly-once business effects**. For example:

1. The RM destination receives and acknowledges a `ChargePayment` message.
2. The application calls the payment gateway and triggers an external charge.
3. The server crashes before persisting the business outcome.
4. After recovery, application-level or partner-level replay can charge again if **business idempotency is missing**.

An RM acknowledgment typically reflects **delivery state at the RM layer**, not a bank confirmation that funds were settled. Real guarantees depend on **durable storage at both RM source and destination, transaction integration, sequence retention, cluster failover, and concrete implementation guarantees**. Where these are unverified, never claim absolute guarantees.

## 10. Sequence Acknowledgment Is Not Application Confirmation

Suppose a client sends SOAP message #42 in sequence S, and the destination returns an acknowledgment for #42.

```mermaid
sequenceDiagram
    participant C as WS-RM source
    participant R as WS-RM destination
    participant A as Application service
    participant D as Database
    C->>R: Sequence S / MessageNumber 42
    R-->>C: SequenceAcknowledgement(42)
    R->>A: Hand off message for processing
    A->>D: Execute CreateOrder
    D--xA: Database unavailable
    Note over C,D: Delivery ack does not equal business commit
```

This **illustrative ordering** highlights the boundary between layers; implementations may deliver messages to the application and generate acknowledgments in a different order depending on storage/transaction integration. The takeaway remains: an RM acknowledgment **cannot prove a business transaction committed**.

If the client needs confirmation that an order was created, return a **business response or operation-status API**. If responses get lost, add reconciliation and idempotency. If downstream sent an email even though the transaction rolled back, design outbox/compensation or idempotent consumers.

### Duplicate Messages vs. Duplicate Business Effects

One message can be delivered exactly once yet the application **causes two effects** by retrying an external API internally. Conversely, a message can arrive three times yet the application creates **only one order** thanks to idempotency keys, unique constraints, and persisted state. Therefore, test separately:

- Count of **transport/RM deliveries**.
- Count of **endpoint invocations**.
- Count of **committed business effects**.
- Count of **external side effects** such as charges, emails, or events.

## 11. What Do WS-Coordination and WS-AtomicTransaction Handle?

When an operation spans **multiple participants** whose outcome must obey a coordinated rule, you need a transaction or workflow coordination protocol—not just routing or correlation.

**WS-Coordination** defines the framework for coordination contexts and participant registration protocols. **WS-AtomicTransaction (WS-AT)** models distributed atomic transactions in supporting environments, typically involving **prepare/commit/rollback** across participants. **WS-BusinessActivity (WS-BA)** targets long-running activities where compensation replaces immediate rollback.

| Mechanism | Core question | Suitability |
| --- | --- | --- |
| WS-Coordination | Who coordinates, and which context do participants register with? | Coordination foundation |
| WS-AtomicTransaction | Do supporting participants execute prepare/commit/rollback together? | Short-lived distributed transactions with compatible coordinator/resources |
| WS-BusinessActivity | How should a long-running activity complete/compensate? | Long-lived workflows with compensation |
| Application saga | Which business steps and compensations are coordinated? | Microservices and systems without XA/WS-AT |
| Local DB transaction | Do changes in one DB commit atomically? | Single resource manager / local transaction |
| Transactional outbox | Are state updates and event-publish intents committed together locally? | Integrating DBs with brokers/event pipelines |

Distinguish **orchestration** from **choreography**:

- **Orchestration:** a workflow coordinator directs the next step, tracks state, and initiates compensation.
- **Choreography:** multiple services react to events/agreements without necessarily having a central coordinator.
- Both are **business coordination patterns** that do not inherently depend on WS-Addressing or WS-AT.

### No Distributed Atomicity from a SOAP Header Alone

A `CoordinationContext` carrying transaction metadata **does not make participants commit or roll back automatically**. You need a running coordinator, protocol-capable participants, transaction managers / resource enlistment, deadlines, security/trust policies, and crash-recovery handling. If a partner **does not support WS-AT**, adding a coordination SOAP Header on the client does not create a distributed transaction.

## 12. Illustrating Coordination Context vs. `MessageID`

A message in a WS-Coordination profile may carry a **coordination context** in its SOAP Header. Conceptually:

```text
WS-Addressing:
  To        = logical endpoint
  Action    = SOAP message type
  MessageID = ID of one specific message
  RelatesTo = links to another message

WS-Coordination:
  CoordinationContext.Identifier = coordination context ID
  CoordinationType               = coordination protocol
  RegistrationService            = where participants register

Business idempotency:
  requestKey = ID of a business intent, persisted by business service
```

These ID families have **different lifecycles**:

| ID | Scope | Example lifetime |
| --- | --- | --- |
| `wsa:MessageID` | One message | Message/correlation lifetime |
| WS-RM Sequence ID | One delivery sequence | Until sequence completes/expires per RM |
| WS-Coordination context ID | One transaction/coordination activity | Until activity finishes or times out |
| Business idempotency key | One business intent | Per retention/reconciliation contract |
| Internal trace ID | Observability trail | Per tracing/log retention |

Never reuse a single UUID across **every** field hoping their semantics “match.” You can carry a shared business correlation key to link logs, yet each mechanism requires its own scoped ID and policy.

## 13. Long-Running Business Flows: Sagas and Compensation

Suppose creating an order involves three steps:

1. `CreateOrder` — record the order.
2. `ReserveInventory` — reserve stock.
3. `AuthorizePayment` — authorize funds.

If step 3 fails, you may need to **release inventory** and move the order to `PAYMENT_FAILED`. WS-Addressing can help route and correlate the messages, yet **never decides** that stock must be released.

```mermaid
flowchart TD
    A["Start CreateOrder saga"] --> B["Create order: PENDING"]
    B --> C["Reserve inventory"]
    C --> D{"Reserve succeeded?"}
    D -->|"No"| E["Mark FAILED"]
    D -->|"Yes"| F["Authorize payment"]
    F --> G{"Payment succeeded?"}
    G -->|"Yes"| H["Confirm order"]
    G -->|"No"| I["Compensate: Release inventory"]
    I --> J["Mark PAYMENT_FAILED"]
    E --> K["End"]
    H --> K
    J --> K
```

This is a **business workflow**, not a protocol executed automatically by WS-A. Every step and compensation must have:

- Its own business key and idempotency scope.
- Durable state persistence to resume after crashes.
- Timeouts, retries, reconciliation, and authorization checks.
- Explicit intermediate states such as `PENDING`, `RESERVING`, and `PAYMENT_UNKNOWN`.
- Safe compensation when a step occurred yet its response was lost.
- Monitoring for stuck sagas and operational intervention when compensation fails.

**Compensation is not perfect rollback.** You cannot “unsend” an email; refunds can incur fees or delays; releasing inventory can fail if downstream conditions changed. Design compensating actions with clear business semantics rather than mislabeling them as atomic transactions.

## 14. Timeouts, Retries, and Idempotency: Bridging Delivery and Business Logic

In SOAP over HTTP, a client may hit a read timeout **after the server committed**. With WS-RM, the source may retransmit a message when acknowledgments are missing per policy. In both cases, the **application must not repeat business side effects merely because another attempt arrived**.

A durable handling pattern:

```text
Business scope:
  (verifiedPrincipal, authorizedTenant, operation, idempotencyKey)

On first request:
  atomic claim scope/key + requestFingerprint
  execute business change and store outcome
  commit transaction

On duplicate same fingerprint:
  return stored outcome / operation status

On duplicate different fingerprint:
  reject as IDEMPOTENCY_KEY_REUSED

On in-progress / uncertain outcome:
  query / wait bounded / reconcile; never re-execute blindly
```

### Why Concurrency Checks Matter

If a server merely executes:

```java
// Anti-pattern across multiple pods:
if (!repository.existsByKey(key)) {
    createOrder(request);
    repository.save(key);
}
```

two concurrent requests can both see no existing key and **both create orders**. Enforce **unique constraints, atomic claims, locking/transactions**, or equivalent durable mechanisms wherever side effects occur.

### Example DDL Storing Keys and Business Outcomes

```sql
CREATE TABLE order_idempotency (
    actor_id       VARCHAR(128) NOT NULL,
    tenant_id      VARCHAR(128) NOT NULL,
    operation_name VARCHAR(64)  NOT NULL,
    request_key    VARCHAR(128) NOT NULL,
    request_hash   CHAR(64)     NOT NULL,
    state          VARCHAR(24)  NOT NULL,
    order_id       VARCHAR(80),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (actor_id, tenant_id, operation_name, request_key)
);
```

This is a **design template**; it does not cover every concurrent state transition, crash-recovery path, TTL, or external side effect. Depending on your database, use appropriate isolation/locking to enforce single-execution per intent at the business layer.

**Do not confuse an idempotency key with a security token.** Any client can submit any key; the server must still authenticate the caller and verify tenant/operation/resource authorization. The key identifies intent **after identity and allowed scope are established**.

## 15. Transactional Outbox and Inbox: When RM Does Not Span Downstream

If `CreateOrder` commits to the database and must emit an `OrderCreated` event, write the order and an **outbox record inside the same local transaction**:

```text
BEGIN TRANSACTION
  INSERT orders(order_id, ...)
  INSERT order_idempotency(..., state='SUCCEEDED')
  INSERT outbox(event_id, aggregate_id, payload, ...)
COMMIT
```

An outbox worker publishes the event post-commit. If the worker publishes the event then crashes before marking it “sent,” the event may be **published again**. Consumers need an inbox/deduplication store or idempotent handlers keyed on `event_id`.

Key differences:

- **WS-RM** manages reliable SOAP message delivery within an RM protocol sequence/scope.
- **Transactional outbox** atomically ties event-publish intent to the DB commit.
- **Inbox/deduplication** stops consumers from duplicating side effects on redelivery.
- **Sagas** govern business steps and compensations across services.

A system can combine all four, yet none automatically replaces the others. **Exactly-once at one pipeline segment does not imply exactly-once across the rest.**

## 16. Layer-by-Layer Guarantee Comparison

| Criterion | WS-Addressing | WS-RM | WS-AT / WS-BA | Idempotency + saga/outbox |
| --- | --- | --- | --- | --- |
| Identifies destination/action | **Primary** | Relies on transport/WS-A | Used to contact participants | Needs operation/target, not an addressing spec |
| Request–reply correlation | **Yes** via `MessageID`/`RelatesTo` | Dedicated sequence/correlation | Coordination context | Business key/state |
| Retransmits messages | No | **Yes** per protocol | Not primary purpose | Application/transport governs retries |
| Delivery acknowledgment | No | **Yes** | Not an RM ack | Separate business ack/status |
| Duplicate delivery elimination | No | Possible per assurance | Not WS-AT's goal | Handles duplicate business intent |
| Message ordering | No | Can provide `InOrder` | Not primary purpose | Workflow/state machine |
| Atomic multi-resource commit | No | No | **WS-AT**, if participants support | Not default; uses saga/compensation |
| Long-running compensation | No | No | WS-BA defines protocol | **Saga**, defined by business logic |
| Prevents double charging | No | **Insufficient** | Depends on transaction scope | Business idempotency + downstream support |
| Requires durable state | Not promised | Needed for recovery per profile | Needs coordinator/participants | Needs DB/state store and recovery |
| Deployment prerequisites | WS-A compatible stack | RM-compatible source/destination | Supporting coordinator & participants | Business contract & app architecture |

**There is no “single system-wide exactly-once checkbox.”** Define explicit guarantees at **every boundary**: client → RM destination, RM destination → application, DB → broker, broker → consumer, and application → payment provider.

## 17. WS-Addressing and WS-Security: Protect MAPs Properly

WS-Addressing metadata lives in sender-constructed SOAP Headers. A malicious client can send:

- `wsa:To` targeting another endpoint/tenant.
- `wsa:Action` requesting a privileged operation.
- `wsa:ReplyTo` pointing to an internal host or attacker-controlled address.
- A duplicate or spoofed `wsa:MessageID`.
- A `wsa:RelatesTo` referencing someone else's request.

**Routing headers do not grant identity or permissions.** To execute a business operation:

1. Use TLS/mTLS, tokens, or WS-Security per profile to authenticate the caller.
2. Verify XML Signatures and the **exact signed nodes**; never trust simply seeing `wsse:Security`.
3. When policy requires integrity of `wsa:To`, `Action`, `MessageID`, `ReplyTo`, or reference parameters, ensure they lie within verified signed coverage.
4. Enforce **authorization by principal–tenant–operation–resource**, not by action URI.
5. Enforce security replay prevention via nonces/timestamps/caches **independently** of business idempotency.
6. Defend against XML Signature Wrapping: ensure endpoints consume the **exact nodes** verified by security.
7. Bound XML size/depth, block XXE/external entities, and avoid logging tokens/signatures.

### Security and Idempotency Interact in Subtle Ways

A valid retry may have to **build a new SOAP message** with a fresh WS-Security timestamp, nonce, and signature; resending the exact previously signed Envelope can be rejected by replay prevention. Meanwhile, the **business idempotency key must stay the same** to avoid creating new effects.

That means:

```text
Attempt 1: MessageID=M1, Timestamp=T1, BusinessKey=K
Attempt 2: MessageID=M2, Timestamp=T2, BusinessKey=K
Attempt 3: MessageID=M3, Timestamp=T3, BusinessKey=K

M1/M2/M3: distinct SOAP messages.
K: the same business intent.
```

Never change the business key per attempt just to “get past the WS-Security replay cache”: doing so defeats duplicate-business-effect protection.

## 18. SOAP Faults Across the Three Mechanisms

A system can encounter very different errors:

| Error type | Where generated/detected | Response to inspect |
| --- | --- | --- |
| Invalid WS-Addressing header | WS-A processor/mapping/policy | Addressing-related SOAP Fault per WS-A version/profile |
| WS-A action mismatches contract | Endpoint mapping/contract check | Routing/contract Fault; never assume RM error |
| Invalid WS-RM sequence/ack | WS-RM source/destination | RM protocol Fault per profile |
| RM retransmission budget exhausted | RM/transport layer | Delivery failure/uncertain; inspect state |
| WS-AT coordinator/participant fails | Transaction protocol | Transaction-specific status/fault and recovery |
| Saga fails to compensate | Application orchestration | Workflow state needing intervention/reconciliation |
| Invalid XSD request | XML/schema validation | SOAP `Client`/`Sender` or matching fault policy |
| Invalid WS-Security token/signature | Security layer | Security Fault or transport error per profile |
| Reused business key with different payload | Application idempotency | Business Fault such as `IDEMPOTENCY_KEY_REUSED` |
| Server DB commits, response lost | Transport/application | Client may see only timeout; **no Fault to read** |

SOAP 1.1 uses codes like `Client`, `Server`, `MustUnderstand`; SOAP 1.2 uses `Sender`, `Receiver`, `MustUnderstand` and `Code/Subcode/Reason/Detail`. WS-* standards may define **dedicated fault details/subcodes**; never collapse all errors into a generic `Server` fault that blinds clients.

### A Fault Does Not Substitute for Transaction State

If the server committed an order and a TCP reset dropped the response, the client receives **neither a SOAP Fault nor a success response**. Retain the business key and query `GetOperationStatus` or retry with the same key under the server's published guarantees. Even a `Receiver` Fault does not necessarily mean the transaction never committed; determine the **failure phase**.

## 19. Practical Architectural Options with Spring-WS

### Option A — Standard SOAP HTTPS + Business Idempotency

Suited to most request–response integrations with standard requests/responses:

- `WebServiceTemplate` + HTTP sender, TLS/mTLS, `SOAPAction`/WS-A when required by contract.
- XSD/WSDL publishing operations, inputs/outputs, and business Faults.
- Backend storing idempotency key + fingerprint + business result in a database.
- Client enforcing timeouts, bounded retries, and operation-status queries.
- Outbox/inbox or sagas when downstream side effects exist.

**Advantage:** avoids full WS-RM/WS-AT stack dependencies. **Limitation:** the application must build and test deduplication/reconciliation itself.

### Option B — WS-RM When Both Sides Fully Support It

Suited to systems requiring reliable SOAP delivery under a specific standard profile:

- Both client and server must support the **exact same WS-RM version and policy**, sequence lifecycle, acks, and durable storage/recovery.
- Test message loss, duplicates, out-of-order arrival, reconnects, and failover.
- Still enforce **business idempotency** for side effects outside delivery guarantees.
- Address sequence security and durable RM state across multi-node clusters.

**Risk:** cannot be enabled merely by adding `wsa:MessageID` or swapping `ActionCallback`; requires verifying live capabilities and interoperability.

### Option C — WS-AT or Sagas for Multi-Service Transactions

When coordinating transactions across systems:

- If all participants support a compatible protocol coordinator/transaction manager, evaluate WS-AT/WS-BA against transaction constraints.
- Otherwise, build an **application saga/orchestration** with a state machine, idempotent steps, and compensation.
- For external payments/emails, reconciliation and outboxes are generally more realistic than expecting instant distributed rollback.

**Selection rule:** pick the right mechanism for the **required guarantee**, never just because a spec includes the words “reliable,” “addressing,” or “transaction.”

## 20. Contrasting Scenarios: One SOAP Request, Three Failure Classes

### Scenario 1 — Missing `RelatesTo`

A client receives an asynchronous SOAP response yet cannot match it to any pending request because `wsa:RelatesTo` is missing or wrong. This is a **correlation/addressing** issue. Enabling a DB unique constraint on `CreateOrder` will not fix it; inspect the WS-A profile, action/`MessageID` generation, and reply path.

### Scenario 2 — Valid `RelatesTo`, Yet Client Receives Two Replies

The server or gateway delivers the same reply twice to the callback endpoint. `RelatesTo` tells you both messages **relate to the same request**, yet does not stop the callback consumer from running twice. You need reliable delivery deduplication or an **idempotent consumer** keyed by business key/message outcome.

### Scenario 3 — All Messages Delivered Cleanly, Payment Fails

WS-RM acknowledged the request, and `CreateOrder` and `ReserveInventory` succeeded, yet `AuthorizePayment` declined. This is a **workflow/transaction coordination** issue, not a `wsa:Action` bug. A saga must mark `PAYMENT_FAILED`, execute `ReleaseInventory`, and handle failed compensations.

All three can happen together. **Classifying the right layer** prevents treating symptoms with unrelated tools.

## 21. Testing Each Guarantee Separately

Do not test only HTTP 200 or “endpoint method called once in a unit test.” Each guarantee requires its **corresponding observation point**.

| Layer | Tool / test approach | What must be proven |
| --- | --- | --- |
| WS-A client | Spring-WS `WebServiceTemplate` / `ActionCallback`, message assertions | `To`, `Action`, `MessageID`, `ReplyTo`, and security scope match profile |
| WS-A server | `MockWebServiceClient` / endpoint mapping tests | Right endpoint selected; response `RelatesTo`/fault matches contract |
| HTTP/network | Integration tests through proxies/TLS | Dropped responses, redirects, and timeouts are never disguised as success |
| WS-RM | Test harness supporting sequence/ack fault injection | Retransmission, duplicate elimination, and ordering match policy |
| Business idempotency | DB integration, concurrent requests | One key / same payload commits at most one effect |
| Transactional outbox/inbox | Broker + consumer redelivery tests | Event redelivery causes no duplicate side effects |
| Saga/coordination | Workflow failure injection | Compensation/recovery runs when participants fail or time out |
| Partner interoperability | Java/.NET clients generated from real WSDL and policy | QNames, actions, callbacks, Faults, signing, and versions interoperate |

### Why `MockWebServiceClient` Alone Is Insufficient

Mock endpoints verify annotation mappings and SOAP responses, yet do not simulate network drops, TLS handshakes, RM retransmissions, or post-commit database crashes. Use **controlled transport integration and fault injection** for those scenarios.

## 22. 37-Case Matrix Separating WS-A, RM, and Transactions

| Case | Input / fault | Outcome to verify |
| --- | --- | --- |
| A01 | Valid `wsa:Action`, valid Body QName | Right endpoint selected |
| A02 | `wsa:Action` for wrong operation | Contract/mapping rejects per policy |
| A03 | `wsa:To` violates profile address | Explicit addressing Fault or rejection |
| A04 | Missing `wsa:MessageID` when required by profile | Rejected per rule; never assume all profiles mandate it |
| A05 | Response has `RelatesTo` pointing to request M1 | Client matches the exact message pair |
| A06 | Response has spoofed `RelatesTo` M2 | Does not bind to another user's transaction |
| A07 | `ReplyTo` is anonymous | Synchronous response over transport per profile |
| A08 | `ReplyTo` is a valid registered callback URL | Delivered to authorized destination |
| A09 | `ReplyTo` targets loopback/internal IP | SSRF blocked before outbound connect |
| A10 | `FaultTo` URI outside allowlist | No Fault/tokens sent to untrusted host |
| A11 | Reference parameter carries spoofed tenant | Not elevated to authorized tenant |
| A12 | Client uses legacy WS-A namespace | Profile/version mismatch detected |
| A13 | HTTP `SOAPAction` differs from `wsa:Action` | Mismatch caught when profile requires consistency |
| A14 | WS-A header altered post-signing | Signature validation rejects per security policy |
| A15 | Valid XML request, unauthorized caller | Authorization rejects; business logic skipped |
| R01 | WS-RM loses message #42 | Retransmission/ack obeys sequence policy |
| R02 | WS-RM sends message #42 twice | Delivery assurance/dedupe works within scope |
| R03 | Message #43 arrives before #42 | `InOrder` policy verified when required |
| R04 | Ack #42 is lost | Source retransmits/reconciles sequence properly |
| R05 | RM source crashes then restarts | Durable RM state/sequence recovers as guaranteed |
| R06 | RM destination crashes then restarts | Neither dropped nor duplicated outside guarantee |
| R07 | RM ack succeeds, yet business DB fails | Business success never inferred from RM ack |
| R08 | RM delivers reliably, downstream charges twice | Business idempotency catches/reduces duplicates |
| R09 | Sequence expires | Fault/recovery follows profile |
| R10 | Client/server support different WS-RM versions | Interop test rejects/negotiates per policy |
| T01 | Server commits order, response lost | Retry with same business key creates no second order |
| T02 | Same key, same request, concurrent across two pods | DB atomic claim allows only one effect |
| T03 | Same key, different payload | `IDEMPOTENCY_KEY_REUSED`; no new write |
| T04 | Same key, different principal | Never leaks outcome across callers/tenants |
| T05 | Payment succeeds, local DB crashes | Reconciliation/downstream key prevents double charge |
| T06 | `ReserveInventory` succeeds, Payment fails | Saga runs release/compensation |
| T07 | Compensation release fails | Workflow enters retry/reconciliation state |
| T08 | Outbox event published twice | Consumer dedup prevents duplicate email/charge |
| T09 | WS-AT participant lacks coordination support | Never assume distributed transaction works |
| T10 | New retry SOAP message carries fresh WS-Security timestamp | Business key preserved; avoids replay-cache block |
| T11 | Client timeout / HTTP 502 with no SOAP Envelope | Not misparsed into a fake SOAP Fault |
| T12 | Java and .NET clients use live WSDL/policy | WS-A metadata, Faults, signing, and business outcomes interoperate |

**Important:** cases `R01–R10` apply only if the system genuinely implements WS-RM and provides fault injection for that protocol; never “test WS-RM” merely by calling `WebServiceTemplate` HTTP twice. Cases `T01/T05/T06/T08` are what actually verify **cross-boundary business effects**.

## 23. Diagnosing Common Misconceptions

| Symptom | Misconception | Proper fix |
| --- | --- | --- |
| Has `wsa:MessageID` yet duplicate callbacks arrive | “Addressing guarantees exactly-once” | Use idempotent consumer / proper RM policy |
| Has `RelatesTo` yet order created twice | “Response correlation prevents duplicates” | Business key + DB unique constraint |
| Has `ReplyTo` yet response is lost | “Knowing a URL makes delivery reliable” | Controlled reliable delivery/retries + status query |
| RM acknowledgment succeeds yet order missing | “Ack means DB committed” | Distinguish RM destination from application commit |
| RM `ExactlyOnce` yet double charged | “Exactly-once delivery = system-wide exactly-once” | Idempotency at payment API and transaction boundary |
| SOAP has `CoordinationContext` yet participant won't roll back | “Header automatically triggers distributed transaction” | Verify coordinator, enlistment, and protocol support |
| WS-AT timeouts hold locks too long | “Atomic transactions always beat sagas” | Evaluate coupling, deadlines, and long-running workflows |
| Payment fails yet stock remains held | “WS-A rolls back because same conversation” | Saga compensation/recovery |
| Unknown host in `wsa:To` gets called by server | “EPRs are always trustworthy” | Allowlists, SSRF protection, principal authorization |
| `SOAPAction` right, `wsa:Action` wrong | “They are completely identical” | Verify binding/profile consistency |
| Retry blocked by WS-Security replay cache | “Must change the business key” | Build a new SOAP message, keep the business key |
| Gateway retries POST after timeout causing duplicates | “Transport retries are enough” | Control retry ownership + idempotency |
| Spring-WS supports `ActionCallback` yet no WS-RM sequence appears | “Both are WS-* so RM is automatic” | Verify dedicated RM stack/configuration |
| Mock tests pass, interop fails | “Mocks prove the whole protocol” | Test real transport, RM/WS-AT profiles, and broker/DB |

### Boundary-by-Boundary Investigation Workflow

1. **Is there a real SOAP request/response?** Check TLS/HTTP, `Content-Type`, and SOAP Envelope version.
2. **Is WS-Addressing right?** Check `To`, `Action`, `MessageID`, `RelatesTo`, EPRs, and WSDL/policy.
3. **If reliable delivery is needed, is RM actually enabled?** Verify sequence ID/number, acks, source/destination state, version, and policy.
4. **Did the application commit?** Check idempotency key and transaction logs/DB records; never look only at HTTP 200 or RM acks.
5. **Were downstream effects triggered?** Inspect outbox, consumer inbox/dedup, payment IDs, and email events.
6. **What state is the workflow in?** Inspect saga/coordinator, participant states, compensation, and recovery.
7. **Does security align?** Verify WS-Security signature scope, timestamps, caller principal, tenant, and callback allowlists.
8. **Add regression tests** at the right layer, especially *server commits but client misses response* and *callback delivered twice*.

## 24. Case Study: Designing a Non-Duplicating SOAP Order Workflow

**Context:** A SOAP partner requires `wsa:Action`, `MessageID`, and `ReplyTo`. The client sends `CreateOrder` to server A; server A creates the order and calls warehouse B over HTTP, then calls payment provider C. Some requests time out and users click retry, creating duplicate orders; occasionally inventory is reserved while charging fails.

**Task:** design an integration architecture and specify what each mechanism handles.

**Guided solution:**

1. **WS-Addressing:** use `To` and `Action` per WSDL, per-message `MessageID`, and `RelatesTo` on replies; restrict `ReplyTo` to pre-registered callbacks. Test action mismatches and callback SSRF.
2. **Transport/reliable delivery:** enforce timeouts and retry budgets. If both sides genuinely support WS-RM, evaluate sequence/ack/dedup/ordering per policy; otherwise do not assume delivery guarantees exist.
3. **Business idempotency:** `CreateOrderRequest` carries a `requestKey` generated once and preserved across retries; the server enforces a unique constraint scoped by principal/tenant/operation plus fingerprint and stores outcomes.
4. **Downstream effects:** when order creation succeeds, write an outbox record and use idempotent consumers; payment calls carry their own transaction/request key plus status queries to prevent double charges.
5. **Workflow:** implement a saga with states `PENDING → INVENTORY_RESERVED → PAYMENT_AUTHORIZED/FAILED`; on payment failure, run safe `ReleaseInventory` compensation with retries and reconciliation.
6. **Security:** authenticate principals via tokens/certificates/WS-Security, sign protected headers, and enforce tenant/operation authorization. Never treat `wsa:MessageID` as a token.
7. **Responses/Faults:** contract publishes business codes like `IN_PROGRESS`, `IDEMPOTENCY_KEY_REUSED`, and `PAYMENT_FAILED`. Never assume a timeout means the server never created the order.
8. **Testing:** inject faults post-DB-commit before response, send concurrent same-key requests across multiple pods, duplicate callbacks, outbox redeliveries, payment-success + local-crash, and compensation failures.

**Success criteria:** two submissions of one intent create only one order; duplicate callbacks cause zero repeated effects; payment failures transition the workflow cleanly with compensation/reconciliation. Achieving this requires **combining the layers**, not just adding `wsa:Action` to the SOAP Header.

## 25. Checklist Before Combining WS-Addressing with Other Guarantees

1. **Ask the right question:** addressing/correlation, reliable message delivery, or business transaction coordination?
2. **Confirm the partner's WS-A namespace/version**; never mix 2005/08 with legacy versions.
3. **Check `To`/`Action`/`MessageID`/`RelatesTo`/`ReplyTo`/`FaultTo` against the profile** rather than assuming all are mandatory.
4. **Align WSDL/XSD**: `SOAPAction`, payload QNames, WS-Addressing action metadata, and declared business faults.
5. **Distinguish `@Action` from `@SoapAction`** in Spring-WS; test live endpoint mappings.
6. **Never use `wsa:MessageID` as an exactly-once guarantee** or `RelatesTo` as proof of business commit.
7. **Block callback SSRF**: pre-register/allowlist destinations, authenticate callers, and enforce egress controls.
8. **If WS-RM is needed, verify both sides support** the same version, sequence/ack/retransmission/ordering, and durable state.
9. **Never treat an RM acknowledgment as application success**; provide separate operation responses, status checks, and reconciliation.
10. **Never treat WS-RM `ExactlyOnce` as exactly-once payment/DB effects** outside verified scope.
11. **If distributed atomicity is needed, verify WS-AT coordinator/participants**, not just passing coordination headers.
12. **For long-running workflows, design sagas/compensation** and recoverable states rather than expecting global rollback.
13. **Enforce durable business idempotency keys**, scoped by principal/tenant/operation with explicit fingerprints and TTLs.
14. **Prevent concurrent duplicates** using unique constraints/atomic claims rather than check-then-insert.
15. **Pair DB commits with an outbox and consumer deduplication** whenever emitting downstream events.
16. **Preserve the business key across retries while rotating `MessageID`/timestamps/signatures** per security policy.
17. **Separate SOAP Faults, transport timeouts, RM faults, and transaction faults** in client code and monitoring.
18. **Protect MAPs with WS-Security**, verifying signature scope, replay caches, tokens, and authorization.
19. **Test fault injection post-commit**, duplicate callbacks, sequence recovery, and compensation failures at their proper layers.
20. **Never claim end-to-end guarantees after testing only one layer**; document assumptions, state retention limits, and remaining failure modes.
21. **Run Java/.NET client interoperability tests against live WSDLs/policies**, over required HTTPS/mTLS/WS-Security and protocol versions.

**Conclusion:** **WS-Addressing** equips SOAP messages with clear identities, actions, destinations, and request–reply correlation; it is **not** a reliable delivery or distributed transaction protocol. **WS-ReliableMessaging** can provide acknowledgments, retransmissions, duplicate elimination, and ordering **within an agreed delivery scope**, yet does not replace business idempotency. **WS-Coordination/WS-AtomicTransaction/WS-BusinessActivity** or sagas address multi-participant coordination, while unique constraints, outbox/inbox patterns, and reconciliation protect real business effects. In contract-first Spring-WS systems, reliability requires **accurate routing, controlled delivery, non-duplicating business effects, and recoverable workflows**—with every guarantee implemented and tested at its proper boundary.
