# Links, Callbacks, and Webhooks Within Supported Versions

An ordering REST API has three distinct needs: after creating an order, telling the client how to read it; when an order changes state, sending an event to a customer-registered URL; and for partner APIs, documenting the webhook format so receivers implement it accurately. **OpenAPI provides three separate mechanisms** for those needs: **Link Object**, **Callback Object**, and **top-level Webhooks Object**. They are not interchangeable, and usability depends on both OpenAPI version and documentation tooling.

This lesson belongs to the **OpenAPI Contracts** chapter of the **INTEGRATION_API_REST** module, connecting resource design, URIs, HTTP methods/statuses, data contracts, authentication/authorization, idempotency, and Java/Spring testing. The running example is a multi-tenant SaaS providing an orders API and status notifications. Objective: author specs matching the right version, understand HTTP call directions, secure callback and webhook URLs, and handle retries without duplicating business effects.

## 1. Choosing the Right Concept and OpenAPI Version

| Mechanism | Description | Where Declared | Interaction Direction |
|---|---|---|---|
| **Links** | Connects a response to **another operation** that may follow; maps request/response data as parameters | `responses.<status>.links` | Client calls another API operation after receiving the response |
| **Callbacks** | Describes HTTP requests proactively sent by the **API provider** to a callback URL resolved from a **parent operation's** request/response | `paths.<path>.<method>.callbacks` | Provider → client/partner after registration operation |
| **Webhooks** | Describes HTTP requests the **provider** can send to receivers, **without tying to a specific parent operation** | `webhooks` at OpenAPI root | Provider → webhook consumer/partner |

### 1.1. Support Matrix Across Common Versions

| Standard Capability | OpenAPI **3.0.x** | OpenAPI **3.1.x** |
|---|---|---|
| `responses[*].links` / Link Object | Yes | Yes |
| `callbacks` / Callback Object | Yes | Yes |
| Document-level `webhooks` | **Not a standard element** | **Yes** |
| Runtime expressions for Link/Callback | Yes | Yes |
| JSON Schema modeling | OAS 3.0 Schema Object, differing from full JSON Schema | Compatible with JSON Schema 2020-12 per 3.1 rules |

**Publishing rule:** if a document declares `openapi: 3.0.3`, do not place `webhooks:` at the root and claim it is valid under 3.0. You can use `callbacks` when webhooks attach to a registration call, or a custom extension like `x-webhooks`, **though extensions are non-standard for interoperability**. To declare standard top-level webhooks, use **3.1.x and verify that your parser, linter, UI, generator, and gateway actually support it**.

Even when an OpenAPI document is valid, a code generator may ignore Links or callbacks during SDK generation. OpenAPI describes the **contract**; it does not create subscriptions, dispatch webhooks, verify signatures, or guarantee runtime behavior. Never equate "present in spec" with "tooling executes it automatically".

## 2. Links: From One Response to the Next Operation

Suppose a client sends `POST /api/v1/orders` and receives:

```http
HTTP/1.1 201 Created
Location: /api/v1/orders/ord-901
Content-Type: application/json

{"id":"ord-901","status":"PENDING"}
```

A Link Object on **response 201 of operation `createOrder`** shows the client how to call `getOrder`. Example `links` snippet (placed inside `responses["201"]`; section 5 has the full document):

```yaml
links:
  GetCreatedOrder:
    operationId: getOrder
    parameters:
      orderId: "$response.body#/id"
    description: Read the newly created order
```

`getOrder` must be a unique operation ID accepting path parameter `orderId`; the expression extracts `ord-901` from the response body for the subsequent GET. Links can also use `operationRef` pointing directly to an Operation Object; **declare only one of `operationId` or `operationRef`**. Links can map `requestBody` when needed, yet do not define automatic execution.

| Runtime Expression | Referenced Data |
|---|---|
| `$response.body#/id` | `id` field of the JSON response via JSON Pointer |
| `$response.header.Location` | `Location` response header |
| `$request.path.orderId` / `$request.query.locale` | Path/query parameter of the source request |
| `$request.body#/callbackUrl` | `callbackUrl` field in the JSON request |
| `$method` / `$statusCode` / `$url` | Method/status/URL of the source operation |

In Links, runtime expressions are normally **values** like `"$response.body#/id"`; in Callback URLs, they are **keys** like `'{$request.body#/callbackUrl}'`. Quote strings containing special YAML characters. If `id` is missing or the body does not match the schema, the link cannot resolve: add contract tests between the source response and target operation parameters.

**Distinction:** `links` lives in the **OpenAPI document** and does not automatically insert links into JSON responses or the HTTP `Link` header. `201`'s `Location` is an independent header. A Link Object **grants no permissions**; the subsequent GET must still authenticate and enforce tenant authorization when invoked.

## 3. Callbacks: Reverse HTTP Requests Tied to an Operation

The client registers an event receiver:

```http
POST /api/v1/order-subscriptions HTTP/1.1
Authorization: Bearer <access_token>
Content-Type: application/json

{"callbackUrl":"https://partner.example.invalid/hooks/order-status",
 "eventTypes":["order.status.changed"]}
```

The provider authenticates the subscriber, **verifies the URL and tenant permissions**, and saves the subscription. When an event occurs, the **provider** sends a JSON POST to the partner's callback URL—the client does not poll `/order-subscriptions`. In OpenAPI, describe this reverse request **inside the parent operation**:

```yaml
paths:
  /api/v1/order-subscriptions:
    post:
      operationId: createSubscription
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [callbackUrl]
              properties:
                callbackUrl: { type: string, format: uri }
      responses:
        "201": { description: Subscription created }
      callbacks:
        onOrderChanged:
          '{$request.body#/callbackUrl}':
            post:
              requestBody:
                required: true
                content:
                  application/json:
                    schema: { $ref: "#/components/schemas/OrderEvent" }
              responses:
                "204": { description: Event received }
```

The key `'{$request.body#/callbackUrl}'` is a **runtime expression** resolving the target URL from the registration request; Callback Objects can also reference other source data using standard syntax. This snippet depends on `components.schemas.OrderEvent` in the outer document; section 5 provides a minimal self-contained 3.0.3 document.

A Callback Object **does not execute** subscriptions, guarantee delivery/retries, check for SSRF, or prove callback URL ownership. Those policies are part of the contract and implementation in sections 7–9.

## 4. Webhooks: Top-Level in OpenAPI 3.1

Webhooks typically attach to **business events** such as "order changed status" without requiring a specific registration HTTP operation in the same API. OpenAPI 3.1 allows declaring these HTTP requests at the **document root**:

```yaml
openapi: 3.1.0
info:
  title: Order Events
  version: 1.0.0
webhooks:
  orderStatusChanged:
    post:
      summary: Event delivered by the API provider to a consumer
      parameters:
        - in: header
          name: X-Webhook-Timestamp
          required: true
          schema: { type: string }
        - in: header
          name: X-Webhook-Signature
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/OrderEvent"
      responses:
        "204": { description: Event accepted and processed }
        "400": { description: Invalid event payload }
        "403": { description: Invalid signature or source not authorized }
components:
  schemas:
    OrderEvent:
      type: object
      required: [id, type, schemaVersion, subjectId, occurredAt, data]
      properties:
        id: { type: string }
        type: { type: string, enum: [order.status.changed] }
        schemaVersion: { type: string }
        subjectId: { type: string }
        occurredAt: { type: string, format: date-time }
        data:
          type: object
          required: [status]
          properties:
            status: { type: string, enum: [PENDING, SHIPPED, CANCELLED] }
```

`webhooks.orderStatusChanged` is the **event/webhook name in the specification**, not a promise that the provider exposes an HTTP path `/orderStatusChanged`. The receiving endpoint URL is managed/registered by the **consumer** via a separate channel (portal, registration API, account settings). Document URL provisioning/update policies outside Path Items if needed.

### 4.1. Choosing Callback vs. Webhook

| Question | Callback Object | Top-Level Webhooks Object |
|---|---|---|
| Event ties directly to an operation creating/starting a flow? | Often suitable | Not required |
| Receiver URL comes from the parent operation's request/response? | Can use runtime expression | Not defined by the top-level webhook itself |
| Event exists independently of operations in this API? | Awkward without a parent operation | Often suitable |
| Need standard description in OpenAPI 3.0.x? | Yes | No, except non-standard extensions |
| Need standard webhook description in OpenAPI 3.1.x? | Possible if tied to an operation | Yes, directly under `webhooks` |

**Do not distinguish them by HTTP POST**: both callbacks and webhooks can use POST. The difference is the **contractual relationship** and placement in the spec. In practice, a system can use top-level webhooks to document events while also exposing `POST /subscriptions` to manage registrations.

## 5. Valid OpenAPI 3.0.3 Document: Links and Callbacks

A self-contained example **without top-level webhooks**:

```yaml
openapi: 3.0.3
info: { title: Orders API, version: 1.0.0 }
paths:
  /orders:
    post:
      operationId: createOrder
      responses:
        "201":
          description: Created
          content:
            application/json:
              schema:
                type: object
                required: [id]
                properties:
                  id: { type: string }
          links:
            GetOrder:
              operationId: getOrder
              parameters:
                orderId: "$response.body#/id"
  /orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema: { type: string }
      responses:
        "200": { description: Order representation }
  /subscriptions:
    post:
      operationId: createSubscription
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [callbackUrl]
              properties:
                callbackUrl: { type: string, format: uri }
      responses:
        "201": { description: Subscription created }
      callbacks:
        orderChanged:
          '{$request.body#/callbackUrl}':
            post:
              requestBody:
                required: true
                content:
                  application/json:
                    schema:
                      type: object
                      required: [id, type]
                      properties:
                        id: { type: string }
                        type: { type: string }
              responses:
                "204": { description: Event received }
```

This sample only proves **syntax and placement**. Before production, add security schemes, tenant ACLs, 401/403/429/5xx codes, full event schemas, Problem Details errors, callback verification, retries, and ACKs. If top-level webhooks are needed, author a **3.1.x** document as in section 4—never sneak 3.1 structures into a 3.0 file.

## 6. Defining an Event Envelope to Prevent Confusion and Evolve Schemas

Webhook/callback messages must carry sufficient identifiers and metadata for receivers to process them:

```json
{
  "id": "evt-1001",
  "type": "order.status.changed",
  "schemaVersion": "1",
  "subjectId": "ord-901",
  "occurredAt": "2026-11-18T08:00:00Z",
  "data": {
    "status": "SHIPPED"
  }
}
```

| Field | Role |
|---|---|
| `id` | **Immutable event ID** across redeliveries of the same event; used for inbox deduplication |
| `type` | Business event type, not an endpoint name |
| `schemaVersion` | Payload version; separate from `openapi: 3.1.0` and the API version |
| `subjectId` | Related source resource; does not itself grant read access to full resource details |
| `occurredAt` | Timestamp when event was generated; does not replace signature/attempt timestamps |
| `data` | Payload governed for fields, enums, compatibility, and PII |

**Distinguish three versions:** `openapi: 3.1.0` is the **specification language** version; `info.version` is the **API contract/documentation** version; `schemaVersion` is the **event payload** version. Never collapse these three into a single number and assume webhooks are compatible.

A *delivery attempt* can have its own ID for logging/retries, **without changing the event ID**. If events arrive out of order, consumers use the entity's state/version or per-aggregate sequence to avoid overwriting newer state with stale state. Never rely strictly on client-side `occurredAt` for business ordering.

## 7. Securing Callback URLs: Blocking SSRF and Cross-Tenant Access

Registering a `callbackUrl` grants **control over outbound HTTP from provider infrastructure**. If arbitrary URLs are accepted and requested, attackers can probe cloud metadata services, internal IPs, localhost, or admin interfaces. This is **SSRF**, and it is not solved merely by declaring `format: uri` in OpenAPI.

**Safe registration workflow:**

1. Authenticate the actor; verify subscription creation permissions, tenant, quotas, and allowed event types.
2. Accept only HTTPS, permitted hosts/ports, and URLs without embedded credentials; apply consistent URL parsing/normalization.
3. Verify the subscriber **owns/controls the endpoint** via a confirmation challenge (when applicable) before dispatching sensitive events.
4. Block loopback, private, link-local, multicast IPs, and cloud metadata endpoints; **check after DNS resolution and at connection time**, handling DNS rebinding and redirects per policy.
5. Configure an outbound egress proxy, connection/byte/redirect/concurrency/retry limits; never accidentally forward internal `Authorization` headers to external URLs.
6. Scope every subscription to a tenant/owner; govern view, edit, pause, delete, and audit rights separately.

Host allowlists can be very strong when integrating fixed partners; platforms supporting user-supplied URLs need additional egress controls. Avoid exposing internal backend IPs or details in error messages returned to subscribers.

## 8. Authenticating Senders and Preventing Webhook Replay

HTTPS protects the transport, yet **is insufficient** for a consumer to prove a request came from the provider if the endpoint is public. The contract needs a mechanism such as **HMAC signatures**, mTLS, or managed credentials; example using HMAC:

```http
POST /hooks/order-status HTTP/1.1
Host: partner.example.invalid
Content-Type: application/json
X-Webhook-Timestamp: 1795000000
X-Webhook-Signature: v1=<hex-hmac-sha256>

{"id":"evt-1001","type":"order.status.changed","schemaVersion":"1",
 "subjectId":"ord-901","occurredAt":"2026-11-18T08:00:00Z",
 "data":{"status":"SHIPPED"}}
```

Example application-defined signing scheme: `HMAC-SHA256(secret, UTF8(timestamp + ".") || rawBody)`. Both parties must agree **precisely** on algorithm, version, encoding, and signed bytes. Signatures computed over parsed and re-serialized JSON can differ due to whitespace or key ordering; always verify against the **raw request body**.

Consumers must:

- Cap body size, validate the timestamp within an allowed window (e.g., ±5 minutes), and compare signatures using a constant-time comparison function.
- Store secrets in a secret manager/KMS; rotate keys and support dual secrets concurrently during transition windows per contract.
- Validate schema, tenant, and event type; never trust `subjectId` or data outside the subscribed scope.
- **Persistently deduplicate event IDs** in the same transaction as business mutations; timestamps and signatures only prove **request** authenticity and freshness—they do not stop valid events from being delivered more than once.

Never log secrets or real signatures. When a signature is invalid, an example can return **403 Forbidden**; `401 Unauthorized` has challenge semantics and needs an appropriate `WWW-Authenticate` header if used.

## 9. Delivery: ACK, Retries, and Idempotency

Webhooks/callbacks are usually delivered **at-least-once**. Providers must document retry policies; redeliveries of the same event **keep the event ID**, while optionally carrying a new delivery attempt ID.

| Consumer Response | Provider Behavior to Agree Upon |
|---|---|
| **204** | Processed or durably accepted; stop retrying |
| **202** | Only ACK if **durably persisted** to a queue/inbox |
| **400/403/409** | Invalid input, signature, or state; usually stop/investigate, do not blindly retry |
| **429/503**, timeout | Retry with backoff, jitter, budget, and `Retry-After` if present; timeout **does not prove uncommitted** |

```mermaid
sequenceDiagram
  participant P as Provider
  participant R as Webhook receiver
  participant DB as Inbox + Business DB
  P->>R: POST signed event E
  R->>DB: Transaction: claim E + apply
  DB-->>R: Commit
  R--xP: 204 response lost
  P->>R: Retry same E
  R->>DB: Claim E duplicate, skip apply
  R-->>P: 204
```

An inbox with a unique key on consumer + event, written **in the same transaction** as business changes:

```sql
CREATE TABLE webhook_inbox (
  consumer_id text NOT NULL,
  event_id text NOT NULL,
  processed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_id, event_id)
);

-- Within the same transaction:
INSERT INTO webhook_inbox(consumer_id, event_id)
VALUES (:consumer_id, :event_id)
ON CONFLICT DO NOTHING;
-- Only if INSERT succeeded: mutate business state; COMMIT before ACK.
```

Never just `SELECT` then `INSERT` because concurrent requests can both see no existing row. Out-of-order events need sequences/versions or state machines to avoid rolling state backwards; never infer order from HTTP arrival time. If a handler calls external payment/email providers outside the DB, the inbox **does not automatically guarantee exactly-once** for those side effects: add an outbox, downstream idempotency, or reconciliation.

## 10. Java/Spring Boot: Receiver Verifies Signature Before Parsing

This Spring Boot 3 / Java 17 example receives **raw bytes**, checks HMAC first, and only then parses JSON. `WebhookInboxService` is an application service using a database transaction + unique event ID; classes must be wired via Spring and a secret manager.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.JsonProcessingException;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

record OrderEvent(String id, String type, String schemaVersion,
                  String subjectId, String occurredAt) {}

@RestController
@RequestMapping("/integrations/webhooks")
class OrderWebhookController {
    private final HmacWebhookVerifier verifier;
    private final ObjectMapper json;
    private final WebhookInboxService inbox;

    OrderWebhookController(HmacWebhookVerifier verifier,
            ObjectMapper json, WebhookInboxService inbox) {
        this.verifier = verifier; this.json = json; this.inbox = inbox;
    }

    @PostMapping(path = "/orders", consumes = "application/json")
    ResponseEntity<Void> receive(
            @RequestHeader("X-Webhook-Timestamp") String timestamp,
            @RequestHeader("X-Webhook-Signature") String signature,
            @RequestBody byte[] raw) {
        if (!verifier.verify(timestamp, raw, signature))
            return ResponseEntity.status(HttpStatus.FORBIDDEN).build();
        OrderEvent event;
        try {
            event = json.readValue(raw, OrderEvent.class);
        } catch (JsonProcessingException invalid) {
            return ResponseEntity.badRequest().build();
        }
        if (event.id() == null || event.type() == null)
            return ResponseEntity.badRequest().build();
        inbox.applyOnce(event);          // Commit business state + inbox.
        return ResponseEntity.noContent().build(); // After commit.
    }
}
```

A verifier matching `HMAC(secret, UTF8(timestamp + ".") || rawBody)` from section 8:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacWebhookVerifier {
    private final byte[] secret;
    HmacWebhookVerifier(byte[] secret) { this.secret = secret.clone(); }

    boolean verify(String timestamp, byte[] raw, String signature) {
        if (signature == null || !signature.startsWith("v1=")) return false;
        try {
            long sent = Long.parseLong(timestamp);
            long now = Instant.now().getEpochSecond();
            if (sent < now - 300 || sent > now + 300) return false;
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            mac.update((timestamp + ".").getBytes(StandardCharsets.US_ASCII));
            byte[] expected = mac.doFinal(raw);
            byte[] supplied = HexFormat.of().parseHex(signature.substring(3));
            return MessageDigest.isEqual(expected, supplied);
        } catch (Exception invalid) { return false; }
    }
}
```

**Deduplication transaction:** `inbox.applyOnce(event)` must `INSERT (consumer_id,event_id) ... ON CONFLICT DO NOTHING`; only if a new row is inserted should it update business state **in the same transaction**, committing before returning 204. If applying fails, roll back the inbox record too. Under concurrent requests with the same event ID, the unique constraint is the final safeguard—never rely on `SELECT` then `INSERT`.

Add validation for `id`/`type`/`schemaVersion`/`tenant`/`data`, body size caps, secret rotation, and out-of-order event policies. This abbreviated DTO omits `data.status`; production must align DTOs with the event schema in sections 4 and 6. Spring Security must be configured **specifically for the signature-verified route** without disabling protection on other endpoints or loosely bypassing CSRF when cookies are used.

## 11. Provider Side: Durable Event Delivery

When business state changes, record the **event ID and outbox entry** in the same transaction. Workers pick subscriptions belonging to the right tenant and verify confirmed URLs and egress policies (HTTPS, DNS, IP, redirects, timeouts) before sending. Sign the **raw payload** with the subscription's secret, attach timestamp and signature, log the delivery attempt, and retry within a bounded policy. Retries **preserve the event ID**, even though attempt timestamps and signatures may change; lost ACKs can trigger redelivery. If receivers trigger side effects on third-party systems, add dedicated idempotency or reconciliation.

Never hold DB transactions open during partner HTTP calls. Never forward internal Authorization tokens to callback URLs, and never log secrets, sensitive payloads, or responses containing PII.

## 12. Testing Specifications and Delivery

| Group | Key Scenarios | What to Assert |
|---|---|---|
| **Version** | OAS 3.0.x with Links/Callbacks; testing top-level `webhooks` in 3.0; using `webhooks` in 3.1 | Version-accurate parser/linter; 3.0 rejects top-level webhooks as non-standard |
| **Links** | POST returns `id`; body missing `id`; link to another tenant | `$response.body#/id` maps cleanly to target operation/param; target GET still checks permissions |
| **Callbacks** | Valid URL; internal/localhost URL, DNS rebinding, private-IP redirect | Registration/ownership and egress policies enforced at runtime |
| **Webhook schema** | Valid event, missing required field, enum/`schemaVersion` change | Payload and consumer align on schema/compatibility |
| **Signature** | Valid signed raw body; single-byte tamper; expired timestamp; secret rotation | Accepted or rejected with 403 per policy, no unauthorized mutation |
| **Deduplication** | Sequential/concurrent duplicate events; DB commits but 204 drops | Single business effect; retries ACK without re-applying |
| **Ordering** | Older event arrives after newer event | State/sequence never regresses |
| **Retry** | Timeout, 429/503, `Retry-After`, dead-letter | Same event ID; backoff/jitter/budget and alerting |
| **Authorization** | Tenant B actor modifies A's subscription | 403/404, no URL/secret/event leaked |
| **Toolchain** | Parser accepts spec yet generator/UI drops callbacks/webhooks | Expose tool gaps by testing generated SDKs and portals |

### 12.1. MockMvc: Forged Signatures Must Be Rejected

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class WebhookContractTest {
    @Autowired MockMvc mvc;

    @Test
    void badSignatureCannotApplyEvent() throws Exception {
        mvc.perform(post("/integrations/webhooks/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .header("X-Webhook-Timestamp", "1795000000")
                .header("X-Webhook-Signature", "v1=0000")
                .content("{\"id\":\"evt-1\",\"type\":\"order.status.changed\"}"))
            .andExpect(status().isForbidden());
        // Also assert inbox and business state remain UNCHANGED.
    }
}
```

Tests must permit the route into the signature handler while keeping all other routes protected. Valid-case tests must sign exact **raw bytes** with an in-window timestamp (e.g., via an injected `Clock`); integration tests against a real DB with two concurrent requests are needed to prove atomic inbox deduplication. In CI pipelines, pin OAS and parser/linter versions, check unique `operationId`/`$ref`/runtime expressions, and run contract tests with real payloads. Valid OpenAPI **does not** prove gateways, SDKs, or portals support everything.

## 13. Practice Exercise: Order SaaS and Shipping Partners

A SaaS exposes `POST /orders` (`201 + Location`), `GET /orders/{id}`, and `POST /subscriptions` accepting `callbackUrl`. Some partners register webhooks only through a portal. All subscriptions/resources are tenant-scoped; the provider may redeliver after lost ACKs.

**Requirements:** (1) Write a response Link mapping `$response.body#/id` to `getOrder`; (2) write a callback using `'{$request.body#/callbackUrl}'`; (3) describe a standard top-level webhook in a 3.1 document and explain why 3.0.3 does not support it; (4) define an event envelope with ID/type/`schemaVersion`/`subjectId`/data; (5) secure tenant isolation, URL/SSRF, and HMAC/replay; (6) design outbox/inbox/ACK/retry; (7) write at least 10 test cases including bad signatures, DNS rebinding, concurrent duplicates, out-of-order events, and cross-tenant access.

**Pass criteria:** Links never bypass authorization, callbacks bind to the right operation, 3.1 webhooks represent **provider → consumer** requests, event IDs stay stable, signatures verify raw bytes, inbox deduplication shares the DB transaction, and ACKs happen after commit.

## 14. Anti-Patterns and Release Checklist

**Mistakes to avoid:** (1) declaring top-level `webhooks` in OAS 3.0 and calling it standard; (2) treating Links as hyperlinks auto-injected into JSON; (3) using callbacks to describe webhooks that have no parent operation; (4) conflating event `schemaVersion` with the OpenAPI version; (5) accepting arbitrary `callbackUrl` values vulnerable to SSRF; (6) verifying signatures on re-serialized JSON instead of raw bytes; (7) changing event IDs on retries; (8) returning 204 before DB commit; (9) using Links or hard-to-guess IDs instead of authorization; (10) assuming parser acceptance means runtime support.

**Checklist:**

- [ ] Selected OpenAPI 3.0.x/3.1.x based on parser, generator, and portal capabilities; no features beyond the version.
- [ ] Links reference valid `operationId`/`operationRef`, parameters, and response schemas; never grant access.
- [ ] Callbacks sit on the parent operation; URLs use valid runtime expressions with registration/verification policies.
- [ ] Top-level webhooks used only when supported by the standard version; webhook names distinguished from consumer URLs.
- [ ] Event envelope defines immutable IDs, type/`schemaVersion`, payload, and compatibility policy.
- [ ] Registration enforces tenant ACLs, ownership verification, HTTPS, egress/SSRF checks, and timeout/redirect/quota limits.
- [ ] Signatures/mTLS, timestamp/replay windows, and secret rotation defined; sanitized logging in place.
- [ ] Retries use backoff, preserve event IDs, use inbox/outbox, ACK after commit, and monitor failures.
- [ ] Contract tests cover schemas, tooling, network failures, duplicates, ordering, and cross-tenant isolation.

## 15. Official References

- **OpenAPI Specification 3.0.3:** Link Object, Callback Object, Runtime Expression. https://spec.openapis.org/oas/v3.0.3
- **OpenAPI Specification 3.1.0:** Webhooks Object alongside Links/Callbacks. https://spec.openapis.org/oas/v3.1.0
- **RFC 9110 — HTTP Semantics:** POST, 201/202/204, 4xx/5xx, and `Retry-After`. https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json` error format when used by the contract. https://www.rfc-editor.org/rfc/rfc9457.html
- **OWASP SSRF Prevention Cheat Sheet:** callback URL, DNS, redirect, and egress controls. Cross-check security guidance against real infrastructure.

**Takeaway:** **Links** describe follow-up operations after a response; **callbacks** describe reverse requests attached to an operation; top-level **webhooks** describe provider-initiated requests independent of a parent operation and are standard in **OpenAPI 3.1.x**. Specifications do not automatically secure or execute those flows: verify tool versions, tenant permissions, callback URL validation, signatures, idempotency, retries, and lost-ACK tests.
