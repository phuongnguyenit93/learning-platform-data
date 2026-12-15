# Webhooks and Callbacks Containing Personal Data

> **Chapter:** APIs and Microservices  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — exploring privacy protection across the entire personal data lifecycle: purpose definition, collection minimization, transparency notices, data subject rights, Privacy by Design, sharing governance, retention, deletion, and privacy impact assessment.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish webhooks, callback APIs, and browser redirect URLs; pinpoint where personal data is sent to external systems.
2. Design events and payloads with **clear purpose, data minimization, recipient scope, and retention limits**.
3. Protect webhooks on both the sending and receiving sides via TLS, message authentication, tenant authorization checks, anti-replay, and SSRF prevention.
4. Implement asynchronous processing with idempotency, retries, dead-letter queues, and operational observability without sprawling personal data copies.
5. Organize data rectification/deletion, sharing revocation, and coordination with recipients upon data subject requests or incidents.

## 1. What Makes Webhooks and Callbacks Special for Privacy?

In API and microservices architectures, a **webhook** is typically an HTTP request proactively sent by an event-emitting system to a registered endpoint when an event occurs. A **callback** is a broader term for an invocation or response context executed after an operation completes; it may be a server-to-server HTTP callback or a URL redirecting a user's browser back after a workflow. Both can inadvertently carry personal data.

For example, an order service sends a webhook to a delivery partner when an order is confirmed. If the payload includes full name, phone, address, email, and entire purchase history, an operational event turns into **personal data sharing** with multiple fields potentially exceeding delivery needs.

~~~mermaid
flowchart LR
    A["App / Microservice A"] -->|"Business event"| Q[("Outbox / Queue")]
    Q -->|"HTTPS webhook"| R["Recipient endpoint"]
    R -->|"Process / store"| D[("Partner system")]
    B["Registration & Policy<br/>purpose, permissions, retention"] -.-> A
    B -.-> Q
    B -.-> R
~~~

A webhook can be retried upon network errors, stored in queues, dead-letter queues, API gateway logs, monitoring tools, and partner systems. Thus, you must account for **copy counts, who can access them, and how long they persist**, not merely the payload on a successful send.

### 1.1. Distinguishing Three Commonly Confused Flows

| Mechanism | Explanation | Example | Privacy Risk |
| --- | --- | --- | --- |
| **Server-to-server webhook** | Emitter proactively pushes events to a registered URL | `POST /hooks/order.status` to a partner system | Sent to wrong recipient, payload leaked via queue/retries, missing auth or data limits |
| **Server-to-server callback API** | System calls back an endpoint when an async job completes | Verification service returns outcome to requesting service | Wrong profile/tenant returned, sensitive details pushed in callback when only status is needed |
| **Browser redirect/callback URL** | Redirects user's browser back to a URL after login/payment | `https://app.example.test/callback?code=...` | URL data lands in browser history, proxy logs, or referrer; wrong callback URL leaks auth codes |

**Never treat a browser callback as authoritative proof of transaction completion.** For payments or identity verification, the backend must confirm status directly from a trusted system over an appropriate channel, cross-checking transaction IDs and permissions; the user's return URL serves solely for navigation or status display.

## 2. What Data Can Appear in a Webhook?

| Category | Example | Risk | Approach |
| --- | --- | --- | --- |
| Direct identifiers | Full name, phone, email, ID number, address | Identifies individuals and widens sharing scope | Send only fields strictly required for defined purpose |
| Indirect identifiers | `customerId`, `employeeId`, case ID, device ID | Partner can join data with profiles or behavior history | Use partner-scoped reference IDs when possible; restrict lookup access |
| Sensitive attributes | Health, financial, precise location, free-text notes | Severe impact if leaked and may expose private context | Keep out of generic webhooks; assess necessity and dedicated controls |
| Auth artifacts | Access token, refresh token, session cookie, API key | Account/privilege takeover risk | Never place credentials in payloads, URLs, or logs; use dedicated secret management |
| Metadata | URL, IP, user-agent, headers, trace baggage | Can link individuals and carry unexpected identifiers | Do not forward raw requests/responses; use field allowlists |
| Event info | Event type, timestamp, status, count | Can reveal sensitive behavior if event types are overly specific | Evaluate both event name and context; aggregate or coarsen when sufficient |

Fewer fields do not guarantee harmlessness: an event `medical_test.positive` paired with a case ID reveals health status by itself. Assess **event semantics, linkability, and recipients**, not merely the presence of email or phone numbers.

### 2.1. Overly Broad Payload vs. Recommended Payload

**Never send raw internal objects** (completely synthetic illustrative data):

~~~json
{
  "event": "order.confirmed",
  "order": {
    "id": "ord-4831",
    "customer": {
      "id": "cus-938127",
      "name": "Nguyen Van A",
      "email": "customer@example.test",
      "phone": "0900000000",
      "address": "123 Example Street",
      "birthDate": "1990-01-01"
    },
    "products": [{ "sku": "p-1", "name": "Example item" }],
    "internalNotes": "Internal note not meant for partners"
  }
}
~~~

**If the partner only needs to know a status changed**, use a **reference notification (thin event)**:

~~~json
{
  "schema_version": "1",
  "event_id": "evt_c7f4c69b-e4c0-45a4-92d8-c900f349b717",
  "event_type": "order.status_changed",
  "occurred_at": "2026-11-30T03:00:00Z",
  "resource_ref": "partner_order_ref_47e4",
  "status": "ready_for_pickup"
}
~~~

`resource_ref` should be partner-scoped, unpredictable, free of direct identifiers, and meaningful only within granted permissions. **A reference ID can still be personal data** if the recipient can tie it to an individual. Avoid guessable sequential integers as unauthenticated resource lookup keys.

If the partner genuinely needs name, phone, and address for shipping, consider two designs: (a) send **only** the agreed fields in a properly protected webhook; or (b) send a thin event and let the partner call an **authorized fetch API** to retrieve needed data within the permitted window. Option (b) reduces data duplication across retries, though it does not eliminate sharing and data protection duties when the API is called.

## 3. Privacy by Design: Decide Before Sending

Every webhook subscription or integration should bind to a **data contract**: reason for sending, recipient, event types, field list, dispatch timing, security, retention, and duties for fulfilling data subject rights.

| Design Question | Practical Decision |
| --- | --- |
| Why send? | Document specific purpose like delivery status update or case processing notice; never expand to ads/analytics without assessment |
| Who is the recipient? | Verify organization, endpoint, tenant, contract scope, and permissions per event type |
| Which fields are sent? | Build versioned allowlist schemas; never serialize full objects; strip free-text notes and metadata |
| Are identifiers needed? | Prefer event IDs, scoped resource references, or fetch-on-demand APIs over raw user IDs |
| Are users informed? | Provide appropriate transparency and processing/sharing basis under applicable laws; check when consent applies |
| Where does data go and for how long? | Audit processing locations, subprocessors, queues, logs, backups, and retention on both sides |
| When permissions change or purpose ends? | Halt subscriptions, revoke tokens, support rectification/deletion, and handle sent copies per obligations |

Do not assert that every webhook requires consent or that every webhook is "contract fulfillment": each party's **processing basis and legal role** depend on context and applicable law. For sensitive data, cross-border transfers, or broad tracking, evaluate privacy impact assessments and extra safeguards.

### 3.1. Sharing With the Right Tenant and Permissions

In multi-tenant systems, validating a webhook secret only proves a request relates to a specific subscription. You must still verify **which tenant owns the subscription, which tenant owns the event, and which event types/fields that tenant authorized**.

Never take `tenant_id` from an externally supplied header and trust it blindly. Bind subscription identity to tenant and permissions in trusted server config; check permissions both when creating the event and immediately before sending. If permissions are revoked while an event sits in retry, the worker must re-check so it stops sharing.

## 4. Protecting Connections, Identity, and Message Contents

A webhook must satisfy three distinct requirements:

1. **Transport security:** use HTTPS/TLS with certificate and hostname verification; avoid skipping verification. TLS protects the link, yet the recipient still reads the payload.
2. **Sender authentication and integrity:** use an appropriate mechanism such as an HMAC signature over the full raw body with a timestamp, or mTLS / service identity auth per design. HMAC signatures **do not encrypt contents**.
3. **Authorization for the right resource and recipient:** verify event type, tenant, subscription, resource access permissions, and purpose. A validly signed request must still be rejected if unauthorized or schema-invalid.

### 4.1. HMAC Signatures and Anti-Replay

A webhook convention may use these headers:

~~~http
POST /webhooks/order HTTP/1.1
Host: receiver.example.test
Content-Type: application/json
X-Webhook-Timestamp: 1796007600
X-Webhook-Signature: sha256=<64 hex characters>
~~~

Signing formula:

~~~text
signed_bytes = UTF8(timestamp + ".") || exact_raw_HTTP_body_bytes
signature = HMAC_SHA256(subscription_secret, signed_bytes)
~~~

The receiver recomputes the HMAC over the **exact bytes received over HTTP**, compares in constant time, and accepts only timestamps within an allowed window. Never parse JSON and re-serialize before verifying because key ordering, whitespace, and escaping can alter bytes; never omit the dot separator or agreed signature version format.

**Timestamps only narrow the replay window; they do not eliminate replay.** Store or check received `event_id`/`delivery_id` values and ensure idempotent handling for an appropriate window. Legitimate retries can arrive with the same body; process business effects at most once per ID as designed.

Signing keys should be **unique per subscription/recipient**, stored in a secret manager/KMS or approved vault, with rotation and revocation. Never place keys in URLs, source code, commits, traces, logs, or bug reports. Where cross-organization non-repudiation is required via asymmetric signatures or mTLS, pick established protocols and key management instead of inventing custom cryptography.

### 4.2. TypeScript Example: Verifying Signature on Raw Body

The snippet below shows minimal HMAC verification for the **receiver**. Header names and signing string apply only to the **illustrative convention** above; follow external providers' actual specifications when integrating third-party services.

~~~typescript
import { createHmac, timingSafeEqual } from "node:crypto";

type SignedHeaders = {
  "x-webhook-timestamp"?: string;
  "x-webhook-signature"?: string;
};

function verifyWebhook(
  rawBody: Buffer,
  headers: SignedHeaders,
  subscriptionSecret: Buffer,
  nowSeconds = Math.floor(Date.now() / 1000)
): boolean {
  const timestamp = headers["x-webhook-timestamp"];
  const signature = headers["x-webhook-signature"];

  if (!timestamp || !/^[0-9]{10,15}$/.test(timestamp)) return false;
  const sentAt = Number(timestamp);
  if (!Number.isSafeInteger(sentAt)) return false;
  if (Math.abs(nowSeconds - sentAt) > 300) return false;

  // Accept only the exact sha256=<64 hex chars> format.
  const match = /^sha256=([a-fA-F0-9]{64})$/.exec(signature ?? "");
  if (!match) return false;

  const signedBytes = Buffer.concat([
    Buffer.from(timestamp + ".", "utf8"),
    rawBody,
  ]);
  const expected = createHmac("sha256", subscriptionSecret)
    .update(signedBytes)
    .digest();
  const provided = Buffer.from(match[1], "hex");

  return provided.length === expected.length &&
    timingSafeEqual(provided, expected);
}
~~~

Once `verifyWebhook(...)` returns `true`, the receiver must sequentially: parse JSON with size and depth limits, validate schema and tenant/subscription, check event/resource permissions, check `event_id` in the idempotency store, and then execute business logic. Idempotency checks must be **atomic** (e.g., unique constraint/transaction) so concurrent deliveries cannot both execute.

Limitations of the example: HTTP framework integration must preserve exact `rawBody`, reject oversized bodies, enforce rate limits and timeouts, load keys from a secret manager, and support key rotation. Never print raw bodies or signature headers in error logs. If a sender's timestamp drifts or expires during retries, issue a fresh send with a new timestamp/signature per contract; never disable anti-replay checks as a "workaround."

### 4.3. Never Send Personal Data in URLs and Query Strings

**Bad practice:**

~~~text
https://partner.example.test/callback?email=customer%40example.test&phone=0900000000&token=SECRET
~~~

URLs can surface in browser history, proxy logs, access logs, monitoring, error reports, or referrers. Use fixed endpoints, pass events via minimal bodies and proper auth headers; credentials never belong in business payloads.

For **OAuth/OpenID Connect redirect callbacks**, follow the protocol: use registered redirect URIs, validate `state` and appropriate protections (such as PKCE for authorization codes), and avoid putting access tokens or personal data directly into URLs. Never confuse frontend redirects with server-to-server authenticated webhooks.

## 5. Webhook URLs Are Network Egress: Preventing SSRF and Misrouting

If customers or third parties can enter arbitrary `callback_url` values, the webhook dispatcher can be abused to call internal resources, loopback addresses, metadata services, or privileged endpoints. That is **Server-Side Request Forgery (SSRF)** and can also leak personal data to uncontrolled endpoints.

### 5.1. Controlling Registered Endpoints

- Allow endpoint registration only for authorized accounts/tenants and bind endpoints to a specific subscription.
- Prefer vetted domain/endpoint allowlists for enterprise integrations. If dynamic URLs are allowed, require HTTPS, restrict ports/protocols, verify endpoint ownership, and reject URL userinfo.
- Resolve and check destination IPs (IPv4/IPv6); reject loopback, link-local, private/internal, metadata IPs, special-use IPs, and unapproved ranges. Defend against DNS rebinding, CNAMEs, and multiple returned IPs; validate at connection time paired with egress policies.
- Never automatically follow HTTP redirects to new targets; either re-verify every redirect target or disable redirects completely.
- Apply egress proxies/firewalls and network segmentation so webhook workers cannot reach out-of-scope internal services.
- Enforce timeouts, response size limits, retry caps, and send rate limits; prevent using callback URLs as network scanners.
- When a partner changes domains or subscriptions, re-verify ownership to stop sending to relinquished endpoints.

Merely checking that a URL "starts with `https://`" or "does not contain `localhost`" is **insufficient**. A single DNS lookup at configuration save time does not guarantee ongoing safety either.

### 5.2. Verify Recipients Before Sending PII

When registering a new webhook, use a challenge/response check to prove endpoint control, and **send real events only after approving the subscription and data scope**. Maintain a fast kill switch to disable compromised or misconfigured endpoints. When recipients operate multiple environments, isolate staging endpoints and keys from production.

## 6. Designing Data and Asynchronous Queues

Webhook events are often created upon transaction completion and dispatched by workers. The **transactional outbox** pattern records events inside the same business transaction to avoid losing events if a failure occurs between DB commit and HTTP send.

~~~mermaid
sequenceDiagram
    participant App as Business Service
    participant DB as DB + Outbox
    participant Worker as Delivery Worker
    participant Partner as Recipient
    App->>DB: Update state + write minimal event (1 transaction)
    Worker->>DB: Fetch pending event
    Worker->>Worker: Check subscription, tenant, scope, sign payload
    Worker->>Partner: POST HTTPS webhook
    alt Success response per contract
        Partner-->>Worker: 2xx
        Worker->>DB: Mark delivery acknowledged
    else Timeout or transient error
        Partner-->>Worker: Timeout / retryable error
        Worker->>DB: Schedule retry with backoff
    end
~~~

**Outboxes do not have to hold full personal data.** Store a minimal event and resource reference, then have the worker fetch authorized fields right before dispatch. This requires clear snapshot/event semantics: if data changed or permissions were revoked, the worker must follow explicit rules on sending current state, canceling, or reconstructing permitted point-in-time data.

### 6.1. Retries, Idempotency, and Ordering

| Issue | Risk | Mitigation |
| --- | --- | --- |
| Request succeeds yet response is lost | Sender retries, receiver processes twice | Stable `event_id`; atomic idempotency scoped to subscription and event |
| Resending to stale endpoint | Sensitive payload shared repeatedly with wrong party | Re-verify endpoint, receiving rights, and subscription state before each send |
| Queue accumulates stale events | Personal data persists long and may expire | TTLs, retry caps, expiration deletion policies; backlog monitoring |
| Out-of-order arrivals | Stale update overwrites newer state | Event versions/sequences, version checks, or fetching current state |
| Payloads land in dead-letter queues | Expands storage of sensitive data | Avoid storing redundant plaintext; encryption, RBAC, TTL, audited handling |
| Inconsistent 4xx/5xx handling | Infinite retries or dropping critical events | Both sides agree on status codes, retryable errors, backoff, DLQ, alerts |
| Slow receiving endpoint | Worker stalls, extra copies, overload risk | Timeouts, concurrency caps, rate limits, fast ack after durable persist |

Do not assume every HTTP 4xx is non-retryable or every 5xx is safe to retry; follow the **delivery contract**. Typically, the receiver verifies and durably persists the event, returns quickly, and processes asynchronously. Return "success" only once agreed durability is reached; never return 2xx before ensuring the event is persisted or handled per contract.

### 6.2. Permissions Revoked Between Retries

Suppose a user withdraws sharing permission or a partner contract ends while events sit in the queue. Workers must not blindly finish sending merely because the event was valid at creation. Check current permission status and follow cancellation, deletion, or retention rules under applicable obligations. For events required under independent statutory obligations, define explicit policies and bases rather than applying one behavior everywhere.

## 7. Bidirectional Data and Trust Boundaries

An organization can act as **webhook sender**, **webhook receiver**, or both. Each role carries distinct obligations.

### 7.1. As the Sender

1. Identify valid partners, purposes, permissions, and allowed fields.
2. Standardize allowlist schemas and payload caps; never include extra sensitive data "for easier debugging."
3. Secure endpoint registration, DNS/redirects/egress, signing secrets, TLS, and rate limits.
4. Maintain per-tenant subscription states and halt delivery promptly when conditions change.
5. Record delivery history minimally without dumping raw personal data across all logs.
6. Manage leftover data in queues, dead-letter queues, backups, and deletion timelines.

### 7.2. As the Receiver

1. Authenticate sender signature or identity and check timestamps/replays.
2. Verify event type/schema, tenant, subscription, and permissions before executing business logic.
3. Process idempotently; bound payload size, rate, data types, and execution time.
4. Reject disallowed fields, avoid storing unknown payloads, and avoid unsafe parsing.
5. Persist only permitted data into DBs, traces, and logs; restrict access, sharing, and TTLs.
6. Support rectification/deletion per contract, purpose, and applicable laws.

**A valid signature does not mean business contents are trustworthy.** A payload might carry an expired `resource_ref`, a resource ID belonging to another tenant, or out-of-order state. Always verify permissions and state against trusted server data.

## 8. Logs, Tracing, and Monitoring Without Leaking Payloads

When webhooks fail, engineers often want to log raw requests/responses for debugging. That can copy emails, addresses, tokens, or sensitive conditions into logging, APM, alerts, and ops chat channels.

**A minimal delivery log can look like:**

~~~json
{
  "timestamp": "2026-11-30T03:00:01Z",
  "event_name": "webhook.delivery",
  "subscription_ref": "sub_7f4a",
  "delivery_id": "dlv_c9d4",
  "event_type": "order.status_changed",
  "attempt": 2,
  "http_status": 503,
  "latency_ms": 450,
  "outcome": "retry_scheduled"
}
~~~

This log supports monitoring without names, phone numbers, raw bodies, query strings, or secret headers. Still, `subscription_ref` and `delivery_id` can trace back to an order, so apply access control, retention, and access auditing.

Never log raw payloads, `Authorization` headers, signature strings, secrets, URLs with sensitive queries, or error objects containing raw bodies. In tracing, use route templates and event codes instead of personal identifiers in span attributes/baggage. Alerts should contain only incident reference IDs and links to access-controlled dashboards.

Useful operational metrics: webhook count by event type, delivery success rate, latency, retry counts, backlog, dead-letter count, signature errors, blocked replays, anomalous payload size shifts, and log export counts. Alerts must avoid disclosing the user data they aim to protect.

## 9. Retention, Data Subject Rights, and Impact Assessment

A webhook carrying personal data can sit in the source system, outbox, queues, intermediary services, receiving endpoint, partner DBs, backups, and logs. Upon access, rectification, deletion, or restriction requests, you must **know which party holds which copies**.

| Lifecycle Stage | Question | Handling |
| --- | --- | --- |
| **Purpose definition** | Do we need to send this event and these fields? | Define event contract, purpose, processing basis, and minimal fields |
| **Transparency notice** | Do users know recipient categories and sharing purposes? | Provide appropriate info on recipients, purposes, rights, and contact channels |
| **Transmission & processing** | Who can view plaintext? | TLS, auth, subscription/tenant authorization, share only needed data |
| **Third-party sharing** | Who determines purposes, who is processor? Subprocessors? | Define legal roles, processing/sharing contracts, purpose and onward-transfer limits |
| **Retention** | How long do queues, DLQs, and recipients retain data? | Purpose- and obligation-based TTLs, control backups, logs, exports, and copies |
| **Rectification** | If address/phone is wrong, how is the recipient updated? | Update event or authorized sync API, check version/ordering |
| **Deletion/withdrawal** | Can queued sends stop and received copies be deleted? | Halt scoped subscriptions, cancel queues where applicable, coordinate with recipients and track confirmation |
| **Impact assessment** | If a payload goes to the wrong place, what is the impact? | Build data-flow diagrams, analyze risks, record controls and residual risks |

**Already-sent webhooks cannot be "pulled back off the network" by deleting source events.** Workflows must coordinate with recipients to handle stored data, exports, and copies per agreements and legal duties. Retained data must reflect subject rights scope, evidentiary preservation, or retention obligations where applicable; never promise instantaneous deletion of every copy in all situations.

Encryption at rest, encryption in transit, and pseudonymization provide valuable protection yet **do not automatically remove personal data status** if linkage, decryption, or subject identification remains possible.

## 10. Practical Scenario: E-Commerce Delivery Webhook

A platform has `OrderService` and partner `DeliveryPartner`. When an order is confirmed, engineers propose sending the raw order JSON (including email, phone, address, internal notes, product history) to a partner-supplied callback URL. Payloads sit in the retry queue for 30 days; on errors, the logger prints the entire request.

### 10.1. Identifying the Flaws

- Delivery partners typically need **a bounded field set** to pick up and deliver, not full purchase history or internal notes.
- Unchecked callback URLs can be hijacked or pointed at invalid targets, causing PII misrouting and SSRF.
- No authorization model by tenant, event type, fields, or subscription state.
- The retry queue holds PII copies far too long; error logs duplicate data further.
- Missing message auth, anti-replay, idempotency, and data updates/deletions when orders cancel or addresses change.

### 10.2. Improved Design

1. Define a single purpose for the `shipment.created` subscription and necessary delivery fields; record appropriate notices/sharing conditions.
2. If feasible, send a **thin event** containing `event_id`, `shipment_ref`, and status; the partner fetches shipping info via an authenticated API only during the active window.
3. If the integration mandates recipient info in the payload, use a dedicated schema containing only approved fields—such as recipient name, delivery phone, and delivery address; exclude email, date of birth, personal notes, or unneeded items.
4. Verify endpoint ownership, block internal IPs/unapproved redirects, require HTTPS, and sign with partner-specific keys.
5. Implement outbox, backoff retries, idempotency, and active-subscription re-checks before each send; shrink queued data and set justified TTLs.
6. Replace raw body logs with `delivery_id`, `subscription_ref`, error type, HTTP code, and timestamp; protect logs and dashboards.
7. When customers update addresses, send versioned updates or let partners query current state; once purpose ends, support deletion and recipient confirmation.

**Target outcome:** partners still complete deliveries and ops still debug delivery failures, while sharing permissions and personal data copies remain deliberately bounded.

## 11. Security and Privacy Testing

### 11.1. Minimal Test Matrix

| Scenario | Expected Result |
| --- | --- |
| Receiver gets missing or invalid signature | Reject request before processing; do not log raw payload |
| Out-of-window timestamp or replayed request | Reject or ignore duplicate per idempotency; log error metrics without leaking data |
| Two valid requests with same `event_id` arrive concurrently | Only one business state transition; atomic handling |
| Event for Tenant A routed toward Tenant B subscription | Blocked before sending or rejected on receipt; zero cross-tenant leak |
| Payload has unlisted fields like `email` or `internalNotes` | Stripped by schema allowlist before sending; receiver enforces validation rules |
| Callback URL targets `127.0.0.1`, private IP, metadata IP, or DNS rebinding | Rejected by URL/egress policy; no internal network access |
| Endpoint redirects via HTTP to another domain | Do not auto-send payload to unverified/unapproved new target |
| Subscription revoked while events remain in queue | Emit no new webhooks violating active rights; handle queued events per policy |
| Endpoint fails continuously | Bounded retries; DLQ has TTL, encryption, least privilege; no PII-laden alert spam |
| Callback URL/query has token, secret header, or raw body | Never written to logs/tracing/monitoring or exceptions |
| Address updated, order canceled, or deletion requested | Recipient updated/handled per workflow, version, and applicable obligations |
| Domain ownership lost / partner endpoint changed | Subscription halted or re-verified before sending continues |

### 11.2. Test Data and Evidence

Use canary test data like `privacy-webhook-canary@example.test`, `CANARY_PHONE_001`, and `INTERNAL_NOTE_SHOULD_NOT_LEAVE`. Exercise both success and failure paths, then inspect **actual HTTP requests, outbox, queues, dead-letter queues, logs, APM, dashboards, alerts, and receiver storage**. Never use real PII, real tokens, or real signing keys in shared tests.

Separately test schema changes, adding events, vendor swaps, callback URL updates, key rotation, backup restores, and multi-tenant isolation. Preserve evidence of transmitted fields and retention durations so privacy impact assessments can verify them.

## 12. Common Misconceptions

| Misconception | Why Dangerous | Accurate View |
| --- | --- | --- |
| "Using HTTPS means the webhook is secure" | Can still send to the wrong party, leak at receiver, or lack authorization | Combine TLS with source auth, authorization, payload limits, and recipient controls |
| "Having an HMAC signature means payload is encrypted" | HMAC proves integrity/origin under shared key only | Protect confidentiality via TLS, encryption at rest, and access limits |
| "Customer-entered callback URLs can point anywhere" | Enables SSRF or hijacked destinations | Verify endpoints, restrict DNS/redirects/egress, and enforce subscription rights |
| "UUIDs or hashes are no longer personal data" | Can still link to personal profiles or behavioral history | Classify by identifiability and linkage tables |
| "Retries are purely technical with no privacy impact" | Every send raises spread; queues/logs keep copies | Re-verify rights, enforce TTLs, cap retries, use idempotency |
| "Deleting events on the sender side is enough" | Recipients, exports, caches, backups may keep data | Manage full lifecycle and coordinate rectify/delete across parties |
| "Valid signature means data is authorized to process" | Signatures do not replace tenant/resource authorization or purpose | Check authorization, schemas, and business state |

## 13. Implementation and Acceptance Checklist

- [ ] Every webhook/callback has a defined purpose, verified recipient, and approved field list.
- [ ] Determined processing basis, notices, legal roles of parties, sharing duties, and impact assessment where applicable.
- [ ] Uses versioned allowlist schemas and scoped reference IDs; never sends raw internal objects or unneeded sensitive payloads.
- [ ] Distinguishes server-to-server webhooks from browser redirects/callbacks; never trusts user-facing URLs as business proof.
- [ ] HTTPS endpoints verified, protected against SSRF/DNS rebinding/unsafe redirects, with restricted egress.
- [ ] Webhooks use message authentication and anti-replay; signing keys isolated per subscription, stored and rotated safely.
- [ ] Receivers verify tenant, resource, event type, and authorization after signature verification.
- [ ] Retries, atomic idempotency, ordering/versioning, and dead-letter queues designed, tested, and monitored.
- [ ] Queues, logs, traces, alerts, dashboards, and backups do not hold plaintext beyond needed purpose/duration.
- [ ] Sending halts when subscriptions/permissions are revoked; bidirectional rectify/delete workflows exist for shared copies.
- [ ] Real tests exist for signatures, replay, SSRF, tenant isolation, canary data, and access permissions.
- [ ] Partner contracts/measures specify purpose, security, retention, subprocessors, incident response, and subject rights execution.

## 14. Takeaways

**Webhooks and callbacks are cross-system data-sharing boundaries.** Even a small HTTP POST can carry identifiers, reveal behaviors, and spawn copies across queues, logs, retries, or partner platforms. Security does not stop at HTTPS and signatures; you must ensure the right recipient, right tenant, right purpose, and right data fields.

Design with **Privacy by Design**: minimize collection, provide transparency, govern sharing, protect keys and endpoints, verify every send/receive, limit retention, enforce rectification/deletion rights, and assess residual risks. That is how webhooks and microservices support business workflows while respecting privacy across the personal data lifecycle.
