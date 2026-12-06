# Designing Webhook Subscriptions, Callback URLs, and Registration Lifecycles

## 1. From "Sending Events" to an Integration Contract With a Lifecycle

In the module **INTEGRATION_API_FUNDAMENTALS**, an API is understood as a **communication contract between systems**: request–response, HTTP, data, errors, versioning, and compatibility must go hand in hand with security, reliability, and performance. A webhook is also an API contract, except the interaction direction is reversed: **the event provider proactively calls the subscriber's HTTP endpoint** when relevant events occur.

For example, a commerce platform wants to notify a partner's warehouse system when an order is paid. Instead of the partner polling repeatedly:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: commerce.example.com
~~~

the platform can send:

~~~http
POST /integrations/commerce/webhooks HTTP/1.1
Host: hooks.partner.example
Content-Type: application/json
Webhook-Event-Id: evt_01

{
  "id": "evt_01",
  "type": "order.paid",
  "occurredAt": "2026-11-27T09:10:00Z",
  "data": {
    "orderId": "ORD-81",
    "paymentStatus": "paid"
  }
}
~~~

However, **merely knowing a URL is not enough to deliver safely**. The provider needs to know which partner registered, which events they are authorized to receive, whether the endpoint actually belongs under their control, whether the callback is healthy, which verification credentials apply, when retries are allowed, and what to do if the URL stops serving.

This is why webhooks require a **subscription** object with its own identity and lifecycle:

~~~mermaid
flowchart LR
    A["Subscriber / Partner"] -->|"Manage subscription"| B["Webhook Control API"]
    B --> C["Subscription Registry"]
    D["Business Service"] --> E["Event / Outbox"]
    E --> F["Delivery Worker"]
    C --> F
    F -->|"HTTPS POST + signature"| G["Callback Endpoint"]
    G --> H["Queue / Event Processor"]
~~~

The diagram shows **two independent yet tightly coupled planes**:

1. **Control plane:** Create, verify, update, pause, resume, rotate URL/secret, and delete subscriptions.
2. **Delivery plane:** Pick up eligible events, sign requests, deliver to callbacks, receive acknowledgments, retry, reconcile, and record history.

Good design is more than "POST JSON to a URL"—it specifies **who may subscribe**, **when a subscription becomes valid**, **what data is sent**, **how each delivery is processed**, and **how recovery works when connections fail**.

### Learning Objectives

After this lesson, learners will be able to:

- Model a subscription with ID, owner, tenant, event types, filters, schema version, callback URL, and status.
- Design HTTP APIs to create/read/update/pause/resume/delete subscriptions.
- Verify **callback control** without treating a challenge pass as automatic permission to receive data.
- Protect infrastructure from **SSRF, DNS rebinding, redirect abuse**, and secret leakage.
- Design signatures, secret rotation, retries, timeouts, dead letters, replay, and idempotent consumers.
- Publish explicit contracts for **at-least-once delivery, ordering, acknowledgments**, and schema evolution.
- Test state transitions, network errors, access control, and operational conditions.

## 2. Distinguishing Event, Subscription, Delivery, and Attempt

These four entities **must never be collapsed into one**.

| Entity | Answers the Question | Example ID |
| --- | --- | --- |
| **Event** | What happened in the source system? | `evt_01` |
| **Subscription** | Who wants which event types at which endpoint? | `whsub_81` |
| **Delivery** | Which specific event is being delivered to which subscription? | `whdel_91` |
| **Delivery attempt** | Which HTTP attempt number is this for that delivery? | `whattempt_03` |

One `order.paid` event may go to **three different subscriptions**; each subscription gets its own delivery. If one subscription's endpoint times out twice, that single delivery can have **three HTTP attempts**.

~~~text
Event: evt_01
  |
  +-- Subscription whsub_A -> Delivery whdel_A1
  |                            +-- Attempt 1: timeout
  |                            +-- Attempt 2: 503
  |                            +-- Attempt 3: 204 (ack)
  |
  +-- Subscription whsub_B -> Delivery whdel_B1
  |                            +-- Attempt 1: 200 (ack)
  |
  +-- Subscription whsub_C -> Delivery whdel_C1
                               +-- Attempt 1: 410 (terminal policy)
~~~

**Event ID** must stay stable so consumers recognize the same business event. **Delivery ID** stays stable across retries of the same event–subscription pair. **Attempt ID** changes each time an HTTP request is resent. Providers must document which IDs stay stable and which change; never force consumers to deduplicate by attempt ID.

### 2.1. A Subscription Is Not a Job

A subscription is a **rule for receiving future events**. An asynchronous job has an operation ID and usually a terminal outcome; a subscription may stay active for months, receive thousands of events, be paused, rotate secrets, or be revoked.

Therefore, never just return `202 Accepted` when creating a subscription and forget about its status and management permissions. It must be a **queryable, manageable resource**.

## 3. Before Designing Endpoints: Define the Event Contract

Subscriptions are meaningful only when the event catalog is sufficiently clear.

### 3.1. Event Types With Stable Business Semantics

Examples:

| Event Type | When Emitted? | Minimum Data |
| --- | --- | --- |
| `order.created` | Order created in source | `orderId`, `version` |
| `order.paid` | Payment confirmed per contract | `orderId`, `paymentId`, `version` |
| `order.cancelled` | Order cancellation effective | `orderId`, `reasonCode`, `version` |
| `refund.completed` | Refund confirmed completed | `refundId`, `orderId`, `version` |
| `customer.updated` | Customer details updated | `customerId`, `changedFields`, `version` |

Avoid a vague name like `payment.updated` if consumers must distinguish **request received**, **processing**, **confirmed success**, and **terminal failure**.

### 3.2. Choosing Snapshot Push vs. Reference Notification

**Full payload**:

~~~json
{
  "type": "order.paid",
  "data": {
    "orderId": "ORD-81",
    "status": "paid",
    "totalMinor": 125000,
    "currency": "VND"
  }
}
~~~

Pros: consumer processes fast with fewer extra API calls. Risks: payload may carry sensitive data, grow too large, or become stale when retried hours later.

**Thin event / reference payload**:

~~~json
{
  "type": "order.paid",
  "data": {
    "orderId": "ORD-81",
    "resourceVersion": 12
  }
}
~~~

The consumer uses its own credentials to call `GET /v1/orders/ORD-81` if it needs more data. Pros: **minimizes pushed data** and enforces object-level authorization at read time. Trade-off: extra round trip, and must handle resources that changed or were deleted. **GET of current state does not necessarily reflect the exact representation at event time.**

### 3.3. Versioning Must Be Defined Before Subscribers Exist

A subscription may select `eventSchemaVersion` or `apiVersion`. Answer:

- Do v1/v2 events coexist?
- Is the version pinned **per subscription** or per event type?
- Can new fields be added under compatibility policies?
- Do retried events preserve the **same payload version** as the initial attempt?
- When retiring an old version, how are subscribers warned and given a migration window?

Never silently alter the JSON structure of an in-flight retrying delivery just because the provider deployed a new release. A reconcilable approach is **freezing the delivery's event representation** within retention and policy bounds.

## 4. Subscription Data Model

An illustrative subscription:

~~~json
{
  "id": "whsub_81",
  "tenantId": "TENANT-81",
  "ownerClientId": "partner-erp-production",
  "description": "Notify partner warehouse about paid orders",
  "callbackUrl": "https://hooks.partner.example/integrations/orders",
  "eventTypes": ["order.paid", "order.cancelled"],
  "eventSchemaVersion": "2026-11-01",
  "filters": {
    "storeId": "STORE-7"
  },
  "status": "pending_verification",
  "verificationExpiresAt": "2026-11-27T10:00:00Z",
  "createdAt": "2026-11-27T09:00:00Z",
  "updatedAt": "2026-11-27T09:00:00Z",
  "revision": 1
}
~~~

### 4.1. Identity Is Not Permission

`subscriptionId` is a lookup key, **not a bearer token**. Callers must be authenticated and authorized to read/modify the subscription. The server must never trust a tenant inferred from an ID or body and skip authorization.

### 4.2. Fields to Include

| Group | Suggested Fields | Notes |
| --- | --- | --- |
| Identity | `id`, `ownerClientId`, `tenantId` | Tenant comes from trusted context, not blindly from body |
| Destination | `callbackUrl` | Canonicalized/validated URL per policy |
| Selection | `eventTypes`, `filters` | Restricted to events and scopes caller is allowed |
| Compatibility | `eventSchemaVersion` | Upgrade and deprecation rules |
| Lifecycle | `status`, `createdAt`, `updatedAt` | Backed by state machine |
| Verification | `verifiedAt`, `verificationExpiresAt` | Do not equate verified with always healthy |
| Security | `signingKeyId` or internal reference | Never return signing secret via GET |
| Concurrency | `revision`, `ETag` | Prevents lost updates when multiple admins edit |
| Operations | `failureCount`, `lastDeliveryAt`, `lastSuccessAt` | Observational metadata; avoid inferring "online" |
| Retention | `deliveryRetentionPolicy` | Separate from subscription retention |

`lastSuccessAt` only says the endpoint acknowledged one past delivery; **it does not prove the callback still belongs to the subscriber**.

### 4.3. Subscriptions Can Filter, Never Expand Permissions

Suppose a client may view orders only for `STORE-7`. If the body asks for `"storeId":"STORE-8"`, the server **must check authorization** and reject it. Filters can **narrow** the event set, never **expand** data access beyond granted scope.

A filter might be evaluated when the event occurs, when the delivery is created, or at send time. The contract must publish **filter evaluation timing** to avoid shifting event sets across retries.

## 5. Subscription Creation API

### 5.1. Illustrative Request

~~~http
POST /v1/webhook-subscriptions HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: create-whsub-orders-01

{
  "description": "Warehouse order notifications",
  "callbackUrl": "https://hooks.partner.example/integrations/orders",
  "eventTypes": ["order.paid", "order.cancelled"],
  "eventSchemaVersion": "2026-11-01",
  "filters": {
    "storeId": "STORE-7"
  }
}
~~~

The server must check:

1. Whether the credential has permission to manage subscriptions for the tenant.
2. Whether the event types exist and the caller is authorized to receive them.
3. Whether filters match schema and stay within granted scope.
4. Whether the callback URL satisfies HTTPS, hostname/port/network policies.
5. Whether the subscription count is within quota.
6. Whether retrying the same request with `Idempotency-Key` avoids creating duplicate subscriptions.
7. Whether the schema version is supported.

**Never treat registering a URL as authorization to immediately stream real data to an unverified endpoint.**

### 5.2. Response for an Unverified Subscription

~~~http
HTTP/1.1 201 Created
Location: /v1/webhook-subscriptions/whsub_81
Content-Type: application/json
Cache-Control: no-store
ETag: "whsub-81-v1"

{
  "id": "whsub_81",
  "status": "pending_verification",
  "callbackUrl": "https://hooks.partner.example/integrations/orders",
  "eventTypes": ["order.paid", "order.cancelled"],
  "eventSchemaVersion": "2026-11-01",
  "verification": {
    "state": "required",
    "expiresAt": "2026-11-27T10:00:00Z"
  }
}
~~~

**`201 Created`** here confirms **the subscription resource was created**, not that the callback proved control or deliveries are active. If creating a subscription requires a complex async operation, the API can return **`202 Accepted`** with an operation status resource; document that distinction clearly.

### 5.3. When Is the Webhook Signing Secret Distributed?

Receivers need a secret or public key/trust material to verify genuine webhooks. Options include:

- **Provider-generated secret:** Returned once over a protected channel to an authorized owner; receiver stores it in a secret manager.
- **Provider-to-provider key distribution:** Generated and stored in an authorized secret store without displaying plaintext in admin UIs/APIs.
- **Asymmetric signing:** Provider signs with a private key; subscriber fetches a trusted public key by key ID via an authenticated distribution mechanism.

If the create API returns `signingSecret` once, enforce policies for **no logging, no caching, never re-displaying in GET**, and dedicated provisioning permissions. This approach **is not mandatory for all providers**; designs must publish the exact provisioning flow.

## 6. Subscription Lifecycle: More States Than Active/Inactive

A recommended state machine:

~~~mermaid
stateDiagram-v2
    [*] --> pending_verification: create
    pending_verification --> active: verify success
    pending_verification --> disabled: verify expired/abuse policy
    active --> paused: owner pauses
    paused --> active: owner resumes after checks
    active --> disabled: policy or repeated failures
    paused --> disabled: policy
    disabled --> pending_verification: authorized recovery
    active --> pending_verification: callback URL changed
    paused --> pending_verification: callback URL changed
    active --> deleted: owner deletes
    paused --> deleted: owner deletes
    disabled --> deleted: owner deletes
    pending_verification --> deleted: owner deletes
    deleted --> [*]
~~~

There is no single standardized state machine for all webhook providers. What matters is that **each state has clear semantics and valid transitions regarding whether data may be emitted**.

### 6.1. State Table

| Status | Meaning | Emit New Business Events? |
| --- | --- | --- |
| `pending_verification` | Subscription created but callback not yet verified per policy | **No** |
| `active` | Permitted to deliver per published events/filters and limits | **Yes** |
| `paused` | Owner temporarily paused delivery | **Do not send**; handle backlog per contract |
| `disabled` | Provider disabled due to persistent failures, security, or policy | **No**, requires authorized recovery |
| `deleted` | Subscription ceased operational existence | **No**, history/audit handled per retention |

If `expired`, `suspended`, `pending_approval`, or `draining` exist, define them explicitly rather than letting clients guess.

### 6.2. Transitions Requiring Authority

A normal subscriber may pause their own subscription, yet **must not arbitrarily bypass a security-disabled lock due to suspected compromise**. Recovering from a security-driven disabled state may require endpoint re-verification, key rotation, or approval.

### 6.3. Do Not Send Sensitive Data Before Verification

In `pending_verification`, the sender should only send a **verification probe containing no customer data**, under safe limits. Document explicitly whether events occurring while pending are **buffered**, **dropped**, or **received only after activation**.

Never silently treat a syntactically valid URL as sufficient to start shipping order/customer events.

## 7. Why Must Callback URLs Be Verified?

An actor could submit any URL when creating a subscription, such as someone else's site or an internal address. If the provider fires webhooks immediately:

- Order contents could be leaked to an unauthorized third party.
- The server could make HTTP requests into **the provider's own internal infrastructure** (SSRF).
- Webhook infrastructure could be abused for port scanning, waking services, or traffic amplification against targets.
- Data could leak via redirects, URL queries, logs, or hijacked endpoints.

**Endpoint verification** generally confirms the registrant **controls expected behavior at the callback URL**. Yet you must distinguish:

1. **URL reachable:** Provider can connect to the endpoint.
2. **Control proof:** Endpoint answers a challenge correctly, showing the registrant can configure that endpoint to some degree.
3. **Authorization:** The subscription owner is entitled to receive events for the requested tenant/resources.
4. **Ongoing security:** The endpoint stays in a trusted network zone without DNS/ownership takeover or compromise.

**Proof of URL control neither replaces authorization nor acts as permanent validation.**

## 8. An Illustrative Verification Challenge Protocol

A design can use an **HTTPS POST challenge** carrying no business data.

### 8.1. Interaction Sequence

~~~mermaid
sequenceDiagram
    participant A as Partner Admin
    participant S as Subscription API
    participant V as Verification Worker
    participant R as Partner Callback
    A->>S: POST create subscription
    S-->>A: 201, status=pending_verification
    S->>V: Queue verification probe
    V->>R: HTTPS POST challenge nonce + subscription ID
    R-->>V: 200 JSON echo nonce
    V->>V: Check nonce, deadline, URL and policy
    V->>S: Mark verified/active
    A->>S: GET subscription
    S-->>A: status=active
~~~

### 8.2. Challenge Request

~~~http
POST /integrations/orders HTTP/1.1
Host: hooks.partner.example
Content-Type: application/json
Webhook-Verification: challenge-v1

{
  "type": "webhook.endpoint_verification",
  "subscriptionId": "whsub_81",
  "challenge": "nonce-from-secure-random-generator",
  "expiresAt": "2026-11-27T09:05:00Z"
}
~~~

`challenge` is an **unpredictable, short-lived random value**, not user data or an authorization credential. If sharing the signing mechanism for challenges, the receiver must have the verifier secret/trust material beforehand.

### 8.3. Challenge Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "challenge": "nonce-from-secure-random-generator"
}
~~~

The provider accepts only when **the challenge value matches exactly**, the probe has not expired, the subscription was not modified/deleted, the URL still meets policy, and the response came over a controlled callback connection. Alternative protocols like GET/HEAD, DNS ownership proofs, or signed challenges exist; this is a **design example**, not a mandatory webhook standard.

### 8.4. Challenges Also Trigger Outbound Requests: Defend Against SSRF

Saying "it only sends a harmless challenge" **does not make an outbound request harmless**. An empty HTTP POST or HTTP GET to an internal metadata service can still trigger unwanted effects.

Therefore, **URL/network checks must run before the verification probe**, not just before business deliveries.

### 8.5. Bounded Verification Retries

The API can expose:

~~~http
POST /v1/webhook-subscriptions/whsub_81/verification-attempts HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/json

{}
~~~

This endpoint is an **illustrative custom API**. The server must rate-limit it, audit it, and prevent callers from turning it into an unlimited probe generator targeting others' URLs. Verification failures should return **safe status/reason codes** to owners without leaking internal network details.

## 9. Validating URLs at Both Syntax and Network Destination Layers

A callback URL is dangerous input because it causes the server to **initiate an outbound HTTP connection**.

### 9.1. Minimum Checks

| Constraint | Reason |
| --- | --- |
| **HTTPS** mandatory in production | Prevents eavesdropping/tampering during delivery |
| Hostname/domain matches policy | Avoids anonymous endpoints or wrong network zones |
| No username/password in URL | Prevents leaking credentials via URLs/logs |
| Only allowed ports | Reduces SSRF / port-scanning risk |
| No fragment | Fragments are not sent to servers, causing contract confusion |
| Controlled query string | May contain tokens, PII, and end up in logs |
| Length/encoding limits | Prevents parser ambiguity and resource abuse |
| Valid TLS certificate, hostname check | Prevents connecting to spoofed endpoints |
| Bounded response size and redirects | Prevents arbitrary redirects and memory exhaustion |

Never try to "filter URLs" with a naive regex. The URL parser must handle **IDN/punycode, IPv4/IPv6, percent encoding, hostname normalization, userinfo, trailing dots, default ports**, and edge cases.

### 9.2. SSRF: Block Internal IPs Even After DNS Resolution

Destinations typically blocked for public webhooks:

- Loopback (`127.0.0.0/8`, `::1`).
- Private RFC 1918 (`10/8`, `172.16/12`, `192.168/16`).
- Link-local (`169.254/16`, `fe80::/10`).
- IPv6 unique-local (`fc00::/7`).
- Metadata endpoints and cloud-reserved address ranges.
- Multicast, unspecified, reserved addresses, and other internal destinations per policy.

This list is **not a complete filter by itself**. Use reliable IP/network classification, handle IPv4-mapped IPv6 addresses, and enforce **egress network policies** at the infrastructure layer.

### 9.3. DNS Rebinding and Re-Resolution

A hostname can resolve differently over time:

~~~text
At subscription creation: hooks.partner.example -> public IP
At delivery time later:   hooks.partner.example -> internal IP
~~~

Checking DNS only at registration and trusting it forever lets attackers exploit **DNS rebinding or DNS changes**.

You need to:

- Resolve and **validate the actual destination** before connecting, including on retries.
- Prevent HTTP libraries from re-resolving to a different IP **after validation** without binding/control.
- When connecting directly to the validated IP, preserve the proper hostname for **TLS SNI and certificate hostname verification**.
- Enforce **egress firewalls/proxies** blocking internal networks even if application validation is bypassed.
- Inspect all A/AAAA/CNAME records and client address-fallback behavior.

**Application-layer validation and egress policies are complementary layers**, not replacements for one another.

### 9.4. Do Not Auto-Follow Redirects

If a callback returns:

~~~http
HTTP/1.1 302 Found
Location: http://169.254.169.254/
~~~

the sender **must not auto-follow**. Even redirecting to another public domain changes signatures, ownership, and data recipients.

A simple policy is **never follow any 3xx for webhooks**, treating 3xx as an unacknowledged delivery per contract. If redirects are truly supported, you must re-validate the entire URL, host, IP, TLS, and chain length; however, that is complex and rarely needed.

### 9.5. HTTPS Does Not Eliminate All Risk

HTTPS protects the **transport channel**, not whether the tenant is allowed to receive events; it does not protect an already-verified yet compromised endpoint, and it does not stop SSRF to an internal HTTPS service.

## 10. Verifying an Endpoint Does Not Mean the Data Subscription Is Authorized

Suppose a Tenant A user fully controls `https://hooks.a.example` and passes the challenge. They still **must not** subscribe to Tenant B's `order.paid` events.

Verify independently:

1. Caller has `webhooks:manage` permission within the tenant.
2. Event types are granted to the caller/plan.
3. Filters stay within the caller's authorized resource scope.
4. Endpoint passes verification and network policy.
5. Signing credential is issued for that specific subscription.
6. Quotas and security policies are not violated.

**Both "authorized subscriber" and "valid endpoint" are required.** A URL echoing a challenge never proves it is authorized to receive any tenant's data.

### 10.1. Callback Ownership Changes After Verification

Domains can change hands, DNS can be altered, servers can be compromised. A subscription `active` because it verified yesterday does not guarantee future safety.

Events such as **callback URL changes, anomalous certificates/trust, security incidents, or credential owner changes** may require re-verification or pausing. Monitoring depth depends on event sensitivity and environment.

## 11. Querying, Updating, and Avoiding Lost Updates on Subscriptions

### 11.1. GET Subscription Metadata

~~~http
GET /v1/webhook-subscriptions/whsub_81 HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "whsub-81-v3"
Cache-Control: no-store

{
  "id": "whsub_81",
  "status": "active",
  "callbackUrl": "https://hooks.partner.example/integrations/orders",
  "eventTypes": ["order.paid", "order.cancelled"],
  "eventSchemaVersion": "2026-11-01",
  "revision": 3,
  "verifiedAt": "2026-11-27T09:01:00Z"
}
~~~

**Never return signing secrets in GET.** Metadata may include `signingKeyId` and rotation timestamps, restricted to authorized owners.

### 11.2. PATCH Subscription With Concurrency Control

~~~http
PATCH /v1/webhook-subscriptions/whsub_81 HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/merge-patch+json
If-Match: "whsub-81-v3"

{
  "eventTypes": ["order.paid"]
}
~~~

If accepted:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "whsub-81-v4"

{
  "id": "whsub_81",
  "status": "active",
  "eventTypes": ["order.paid"],
  "revision": 4
}
~~~

If another admin already updated the subscription from revision 3 to 4, the server can return **412 Precondition Failed**. `If-Match` prevents two admins from accidentally overwriting each other's changes.

### 11.3. Changing Event Types Must Account for Already-Queued Data

When changing `["order.paid","order.cancelled"]` to `["order.paid"]`, publish:

- Will `order.cancelled` events already placed in the delivery queue still be sent?
- Do only events **occurring after the new revision** apply the new filter?
- Are retrying deliveries cancelled or kept on their creation config?
- Are permissions re-checked if sensitive events are added?

An easily reconcilable policy is **persisting the subscription revision and filter decision when creating the delivery**. If backlog cancellation is needed, provide an explicit operation rather than silently rewriting the past with new filters.

## 12. Changing Callback URLs: Not Just Editing a Text Field

A callback URL is a **data distribution boundary**; changing it can redirect events to an entirely different system.

### 12.1. Safe Workflow

1. Caller has permission to manage the subscription and change endpoints.
2. Server validates the new URL against policy and egress restrictions.
3. Create a **candidate endpoint** or move the subscription to `pending_verification`.
4. **Never send business events to an unverified new URL.**
5. Send challenge to the new URL, validating response and timeout.
6. Only upon successful verification activate the new URL.
7. Explicitly define how pending deliveries and the old URL are handled.
8. Audit the endpoint change without logging secrets or raw sensitive payloads.

### 12.2. Two Operational Options

| Approach | Benefit | Risks / Conditions |
| --- | --- | --- |
| **Pause delivery while verifying new URL** | Never sends data to unverified destination; simpler security | Builds backlog; needs retention and recovery SLA |
| **Keep old URL active until atomic swap** | Minimal disruption | Unsuitable if old URL is compromised; must specify in-flight deliveries |

No single option fits every incident. **If changing the URL due to suspected compromise of the old destination, continuing delivery there for uptime is unsafe.**

### 12.3. Example Waiting for New URL Verification

~~~http
PATCH /v1/webhook-subscriptions/whsub_81 HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/merge-patch+json
If-Match: "whsub-81-v4"

{
  "callbackUrl": "https://hooks-v2.partner.example/integrations/orders"
}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "whsub-81-v5"

{
  "id": "whsub_81",
  "status": "pending_verification",
  "callbackUrl": "https://hooks-v2.partner.example/integrations/orders",
  "deliveryPolicy": "paused_until_verified"
}
~~~

This is an **illustrative policy**: the system actively pauses delivery from the endpoint change until the new URL verifies. If staging a candidate URL instead, schemas and statuses must clearly distinguish the currently active URL from the pending URL.

### 12.4. In-Flight Deliveries Do Not Vanish Because of a PATCH

An HTTP delivery to the old URL may already be in flight when the subscription is updated. Define:

- Use the subscription revision bound to the attempt or the latest revision?
- Abort open requests?
- If the old URL is compromised, is there an emergency **disable and revoke signing secret** mechanism?
- What happens to attempts whose body was already sent without an ACK?

**Never promise that PATCHing a URL instantaneously recalls bytes already sent over the network.**

## 13. Pause, Resume, Disable, and Delete

### 13.1. Subscriber-Requested Pause

~~~http
POST /v1/webhook-subscriptions/whsub_81/pause HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/json

{"reasonCode":"MAINTENANCE"}

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"whsub_81","status":"paused"}
~~~

This is an **illustrative action endpoint**, not mandated by HTTP. An API may use PATCH on `status` if transition rules remain strictly enforced.

### 13.2. Resume Must Check Preconditions

Resume must not simply set `status = "active"` in the database. The server should check:

- Caller still holds event permissions.
- Current endpoint still passes URL/network policies.
- Challenge/verification remains valid per policy.
- Subscription is not **security-disabled**.
- Signing material and event version remain usable.
- Backlog can recover within retention.

### 13.3. Provider Disables Due to Persistent Failures

For instance, an endpoint repeatedly returns 401 or 404, or its TLS certificate expires. The provider can transition `active → disabled` after a policy threshold:

~~~json
{
  "id": "whsub_81",
  "status": "disabled",
  "statusReason": "DELIVERY_FAILURE_THRESHOLD",
  "disabledAt": "2026-11-27T12:00:00Z"
}
~~~

Do not automatically treat any 401/404 as a permanently wrong URL after **a single attempt**; networks, proxies, or deployments may blip briefly. Disable thresholds and terminal error types must be documented.

### 13.4. Delete Does Not Require Immediate Audit History Erasure

~~~http
DELETE /v1/webhook-subscriptions/whsub_81 HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>

HTTP/1.1 204 No Content
~~~

Deletion should stop creating new deliveries; pending/in-flight attempts, retention, reporting, and audits must follow policy. Providers may keep **tombstone metadata** to prevent collisions or aid reconciliation without retaining unused secrets.

Repeated DELETEs may return 204 or 404 per contract. Identical response codes are not required for DELETE to have an idempotent intended effect.

## 14. Webhook Subscriptions Pair With Delivery Authentication

When a provider POSTs events to a callback, the receiver must distinguish **legitimate provider requests** from internet spoofs.

Available mechanisms:

- **HMAC signature:** Provider and receiver share a signing secret; provider signs defined bytes and receiver verifies.
- **Asymmetric signature:** Provider signs with a private key; receiver obtains the public key from a trusted configured source.
- **mTLS:** Both sides authenticate at the TLS layer if infrastructure and routing support it.
- **Additional authentication:** Mutually agreed tokens/credentials; consider expiry, rotation, and leakage risks.

**No security is guaranteed merely by delivering to a "secret URL."** Callback URLs must never be treated as credentials; URLs show up in deployment configs, logs, and monitoring.

### 14.1. HMAC Signatures Are an Accessible Starting Model

Suppose each subscription has its own signing secret `S_81` held solely by provider and receiver. Given the exact **raw body bytes** sent, the provider computes:

~~~text
canonicalPrefix =
    "v1\n" +
    timestamp + "\n" +
    subscriptionId + "\n" +
    eventId + "\n" +
    deliveryId + "\n" +
    attemptId + "\n" +
    keyId + "\n"

messageBytes = UTF8(canonicalPrefix) || rawBodyBytes
signature = HMAC_SHA256(signingSecret, messageBytes)
headerValue = "v1=" + HEX(signature)
~~~

This is a **lesson-defined signing format**, not a universal webhook standard. Using `\n` as a delimiter is safe only when fields are **strictly validated** with unambiguous canonicalization; production systems may use length-prefixing or standardized signing protocols.

### 14.2. Signed Delivery Request

~~~http
POST /integrations/orders HTTP/1.1
Host: hooks.partner.example
Content-Type: application/json
Webhook-Subscription-Id: whsub_81
Webhook-Event-Id: evt_01
Webhook-Delivery-Id: whdel_91
Webhook-Attempt-Id: whattempt_03
Webhook-Key-Id: wk_2026_b
Webhook-Timestamp: 2026-11-27T09:10:30Z
Webhook-Signature: v1=<hex-hmac-redacted>

{
  "id": "evt_01",
  "type": "order.paid",
  "schemaVersion": "2026-11-01",
  "occurredAt": "2026-11-27T09:10:00Z",
  "data": {
    "orderId": "ORD-81",
    "resourceVersion": 12
  }
}
~~~

All `Webhook-*` headers here are **illustrative API conventions**, not default HTTP headers. If adopted, publish exact syntax, signing recipe, encoding, field ordering, and algorithm version.

### 14.3. Signatures Must Cover Critical Metadata

If the server signs the body yet leaves `Webhook-Subscription-Id`, `Webhook-Event-Id`, or `Webhook-Delivery-Id` unprotected, attackers can tamper with those headers while keeping the body signature valid. Sign essential metadata or bind it via a separate trust mechanism.

`keyId` can help select a verifier key, but the receiver must look up `keyId` inside the **trusted key list for that exact subscription**, never letting a header point to an attacker-controlled public key URL.

## 15. Receivers Verify Signatures Before Trusting Content

A callback can receive valid JSON that is still a forged request.

### 15.1. Verification Flow

~~~text
receive HTTP POST with rawBodyBytes and webhook headers

reject if body exceeds configured maximum
validate header syntax and expected signature version

subscription = lookupTrustedSubscription(subscriptionId)
key = lookupActiveOrOverlappingKey(subscription, keyId)

require timestamp within allowed skew/replay window
canonicalPrefix = buildPrefixFromValidatedHeaders()
expected = HMAC_SHA256(key.secret, UTF8(canonicalPrefix) || rawBodyBytes)

if not constantTimeEqual(expected, signatureFromHeader):
    return authenticationFailure()

event = parseJsonWithSchemaLimits(rawBodyBytes)
require event.id == signedEventId
require event.type is allowedBySubscriptionPolicy

if inboxAlreadyHas(subscriptionId, deliveryId):
    return 204  # acknowledged duplicate

durablyRecordEventAndInboxDedup(subscriptionId, deliveryId, event)
return 204
~~~

This is **pseudocode**, omitting full error handling and transactions. Implement **atomic insert / unique constraints** for the inbox record and processing job rather than a race-prone two-step `alreadyHas` then write.

### 15.2. Why Must Raw Body Bytes Be Used?

If the receiver parses JSON and re-serializes it before computing HMAC, it may alter:

- Object key ordering.
- Whitespace and newlines.
- Unicode escaping.
- Number formatting.
- Line-ending normalization.

Even with identical JSON semantics, **the signed byte sequence changed**. Under this protocol, receivers compute HMAC on the **exact raw body bytes received**, before any middleware mutates the payload.

### 15.3. Timestamps Limit Replay, Yet Are Not Enough

Receivers may require `Webhook-Timestamp` within a ±5-minute window against a trusted clock. This is an **example policy**, not mandatory for all webhooks.

However, an attacker intercepting a validly signed request **can still replay it within 5 minutes**. Therefore combine:

- Signature verification.
- Timestamp window and clock synchronization.
- **Persistent deduplication** by appropriate delivery/event identity.
- Proper authorization/tenant scoping.
- Rate limits and body size limits.

A legitimate retry can arrive hours later; providers must **re-sign attempts with fresh timestamps** per contract. Never force receivers to accept stale timestamps just so retries work.

### 15.4. Signatures Do Not Encrypt Payloads

HMAC verifies **integrity and possession of the signing secret**, yet **does not make the body confidential**. HTTPS/TLS remains necessary to protect data in transit.

Nor does a valid signature mean the event describes a consumer-approved action; it only proves the message came from a trusted sender under configured keys and policies.

## 16. Zero-Downtime Signing Secret Rotation

Webhook secrets can leak, expire, or require periodic rotation. Avoid sharing a single secret across all tenants and subscriptions whenever possible.

### 16.1. Overlapping Rotation

~~~mermaid
sequenceDiagram
    participant A as Partner Admin
    participant P as Webhook Provider
    participant M as Partner Secret Manager
    participant R as Callback Receiver
    A->>P: Request signing-key rotation
    P-->>A: New Key ID + secret over protected channel
    A->>M: Store new secret
    M-->>R: Receiver gets new secret
    Note over P,R: Accept both old and new keys during bounded overlap
    P->>R: Send event signed with new key
    R-->>P: 204 ACK
    A->>P: Confirm migration
    P->>P: Deprecate/revoke old key per policy
~~~

An example policy:

1. Create `wk_new` without revoking `wk_old`.
2. Securely distribute the new key to the receiver.
3. Allow the receiver to verify signatures using **both old and new keys** during a bounded window.
4. Provider switches new attempts to sign with `wk_new`.
5. Monitor verification and ACK rates; check backup workers/regions.
6. Revoke `wk_old` and purge it from runtime/configs per policy.

If the old secret was compromised, **never extend the overlap window just for uptime**. Emergency revocation, pausing the subscription, and safe recovery may be necessary.

### 16.2. Secret Rotation Differs From URL Change

**Secret rotation** might not require re-verifying the callback URL if the address has not changed and policy allows; conversely, **changing the callback URL** usually requires proving control over the new destination.

However, if domain ownership takeover is suspected, rotating the secret alone **is insufficient**, because the new secret would still indirectly authenticate events sent to an untrusted endpoint.

### 16.3. Never Return Secrets via GET or Audit Logs

The management API can return:

~~~json
{
  "subscriptionId":"whsub_81",
  "signingKeys":[
    {"keyId":"wk_2026_a","status":"retiring"},
    {"keyId":"wk_2026_b","status":"active"}
  ]
}
~~~

Never return raw secrets, nor store them in `reason`, `description`, telemetry, or exports. If a receiver loses its secret, rotate/reissue per policy instead of offering a public GET to view it again.

## 17. Delivery Contract: What Does Acknowledgment Mean?

The provider must specify which HTTP responses count as **received** for a delivery.

Simple example contract:

| Callback Response | Meaning to Provider | Typical Behavior |
| --- | --- | --- |
| **200/201/202/204**, or accepted 2xx | Receiver **acknowledged the request** | Mark delivered, stop retrying that delivery |
| **400/422** | Payload rejected for format/semantics | Possibly terminal or DLQ, per policy |
| **401/403** | Receiver auth, permission, or config issue | Alert and possibly disable after threshold; do not retry forever |
| **404/410** | Callback path missing or retired | Possibly terminal/disable per policy |
| **408/425/429** | Receiver unready or rate-limiting | Bounded retry if contract allows |
| **500/502/503/504** | Transient receiver/gateway failure | Bounded retry |
| **3xx** | Callback suggests redirect | Usually **do not follow**; treat per failure policy |
| **Network timeout / TLS error** | No valid ACK received | Retry or reconcile; outcome uncertain |

**This table is an illustrative policy, not the sole standard.** One provider may treat all non-2xx as retryable within its window; another stops on 4xx. What matters is **publishing explicitly** while preventing retry storms or endless sends to broken endpoints.

### 17.1. 2xx Is Delivery ACK, Not Necessarily Business Success

The receiver may return:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"ingestionId":"ing_91"}
~~~

This can mean the receiver stored the work for later processing, **not that the order is already synced** in downstream databases.

To the provider, delivery is marked **acknowledged**. To the subscriber, business processing continues inside a separate queue/worker. Never use one `success` flag to describe both commitment levels.

### 17.2. ACK Quickly, Yet Durably as Required

Recommended flow for important events:

~~~mermaid
sequenceDiagram
    participant P as Webhook Provider
    participant R as Receiver
    participant Q as Durable Inbox/Queue
    participant W as Business Worker
    P->>R: Signed webhook event
    R->>R: Verify signature and basic schema
    R->>Q: Persist event + dedup atomically
    Q-->>R: Durable commit
    R-->>P: HTTP 204 ACK
    W->>Q: Read inbox event
    W->>W: Process idempotently
    W->>Q: Commit processed result
~~~

If the receiver returns **204 before durably saving**, and then crashes, the provider considers delivery finished and **will not resend**. That is real data loss despite a valid HTTP response.

If the receiver **persisted durably yet the ACK was lost**, the provider may retry: inbox/dedup prevents executing the business event twice.

### 17.3. Do Not Hold HTTP Callbacks Open for Long Business Processing

Webhooks typically have a **short response timeout** to protect provider workers. If a receiver holds the connection for 30 seconds running a report, the provider may time out, retry, and compound load on the receiver.

Verify quickly, **persist**, return ACK, and execute business work asynchronously. Exceptions require explicit agreement on timeouts and load rather than assuming providers wait forever.

## 18. At-Least-Once Delivery, Duplicates, and Ordering

Production webhook systems typically choose **at-least-once delivery within a published retry/retention window**.

### 18.1. Why Do Duplicates Happen?

~~~text
Provider -> Receiver: POST evt_01
Receiver: persist event successfully
Receiver -> Provider: 204 ACK
Network: ACK lost
Provider: no ACK => retry evt_01
Receiver: receives evt_01 again
~~~

The provider cannot know whether the receiver committed if the ACK never arrives. Retrying avoids lost deliveries, at the cost of **possible duplicates**.

### 18.2. Delivery Stable IDs

A consistent contract can publish:

~~~text
eventId:       evt_01   (same business event across subscriptions)
subscriptionId: whsub_81
deliveryId:    whdel_91 (stable across retries for same subscription)
attemptId:     attempt_1 -> attempt_2 -> attempt_3
~~~

Receivers deduplicate by **`(subscriptionId, deliveryId)`** if the goal is processing one delivery once. If the same business event arrives via multiple subscriptions and must execute only once globally, deduplicate by **`(business scope, eventId)`** or version, though check whether **two intentionally separate subscriptions** need independent handling.

### 18.3. Ordering Is Not Guaranteed by Default

Two events:

~~~text
evt_01: order.created (v1)
evt_02: order.paid    (v2)
~~~

can reach the receiver as **evt_02 then evt_01** due to retries, fan-out workers, or networks. Never infer sequential arrival from `occurredAt`.

If ordering matters:

- Include **aggregate ID and resource version/sequence** in events.
- Consumers apply updates by version, ignoring stale events or buffering pending ones.
- Providers may support per-aggregate/partition ordering, publishing scope and throughput trade-offs.
- Accept that **global total order** across all tenants/resources is costly or infeasible.

### 18.4. Receiver-Side Inbox Pattern

~~~text
transaction:
  INSERT inbox(subscriptionId, deliveryId, eventId, payload)
  ON CONFLICT(subscriptionId, deliveryId) DO NOTHING

  if newlyInserted:
      INSERT processing_jobs(... stable id ...)
commit

return HTTP 204
~~~

This pseudocode demonstrates **atomicity** between the dedup record and job enqueue within one storage boundary, if available. If the queue lives in another system, use an outbox or equivalent to prevent **ACKed yet missing durable job**.

**Exactly-once HTTP delivery** is not a universal webhook guarantee. You can engineer **non-duplicate business effects within a defined boundary** via stable IDs, transactions, and idempotent consumers.

## 19. Retry Policy, Deadlines, and Backoff

A provider must not retry forever just because the receiver fails to return 2xx.

### 19.1. Parameters to Publish

| Attribute | Must Define |
| --- | --- |
| Per-attempt timeout | Time to wait for connection and ACK |
| Maximum attempts | Maximum send tries |
| Retry window | Longest duration after delivery creation |
| Backoff | How wait grows, jitter |
| Retryable statuses | Which HTTP statuses / network errors trigger retries |
| Terminal statuses | When a delivery is marked permanently failed |
| `Retry-After` | Whether honored, and within what bounds |
| Paused/disabled behavior | Whether waiting deliveries queue, pause, or cancel |
| DLQ / dead delivery | Where terminally failed deliveries go and how they are viewed/recovered |

### 19.2. Illustrative Retry Schedule

~~~text
Attempt 1: immediately upon event enqueue
Attempt 2: after ~30 seconds + jitter
Attempt 3: after ~2 minutes + jitter
Attempt 4: after ~10 minutes + jitter
Attempt 5: after ~30 minutes + jitter
Retry window exhausted: mark failed_final, notify owner
~~~

This is an **example schedule**, not a standard default. Real timings depend on SLAs, event volume, partner load, and retention limits. Providers should enforce **per-subscription rate limits** so one broken endpoint cannot starve delivery capacity for other tenants.

### 19.3. 429 Responses and Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
~~~

The provider can honor the suggested delay while staying within the **retry window** and operational bounds. Never allow a receiver to request an infinite or excessive `Retry-After` that ties up queues unboundedly.

### 19.4. When No Response Arrives, Outcome Is Unknown

If a receiver persisted the event yet its ACK was lost, the provider observes a **timeout**. The provider must not assume the receiver did not process it; **retry with the same delivery ID** and let the receiver deduplicate.

### 19.5. Per-Delivery Retries Are Independent of Subscription Control

An `active` subscription can simultaneously have:

- 100 deliveries acknowledged.
- 3 deliveries waiting for retry.
- 1 delivery `failed_final`.

Never infer from `subscription.status = "active"` that **every event was delivered**. Subscription state and delivery state are separate state sets.

## 20. Managing Backlogs Across Pause, Resume, and Disable

While a subscription is inactive, new events may keep occurring.

### 20.1. Three Backlog Policies

| Policy | Meaning | Trade-Off |
| --- | --- | --- |
| **Do not enqueue while paused** | Events during pause are not stored for the subscription | Simple, yet creates a gap |
| **Enqueue and hold** | Create deliveries but withhold sending until resume | Requires retention, quotas, and backpressure |
| **Resume from event stream checkpoint** | On resume, replay event log from watermark | Requires retained event source and replay support |

**No single choice fits all APIs.** Providers must publish the policy so subscribers do not mistakenly assume pause/resume guarantees "zero missed events" when events are actually dropped during pauses.

### 20.2. Example Hold-Backlog Contract

~~~json
{
  "subscriptionId": "whsub_81",
  "status": "paused",
  "deliveryPolicy": {
    "onPause": "hold",
    "backlogRetentionHours": 72,
    "maxPendingDeliveries": 10000
  },
  "pendingDeliveries": 18
}
~~~

Values like 72 hours / 10,000 deliveries are illustrative. When quotas are exceeded, providers need an explicit rule: **reject new subscription workload, drop oldest with alert, dead-letter, or require resync** depending on commitments. Infinite backlog retention cannot be promised.

### 20.3. Resuming Past the Retention Window

If a subscription stays paused for 7 days while backlogs keep only 3 days, resuming cannot automatically recover expired events. The API can:

- Return a `BACKLOG_GAP` warning.
- Provide `oldestAvailableEventId` or `earliestReplayFrom` if supported.
- Instruct the subscriber to **reconcile via GET/export/change feed**.
- Allow replaying remaining retained events followed by incremental sync.

Never imply "resume succeeded" means the subscriber has complete history.

## 21. Replay, Redelivery, and Incident Operations

Distinguish **automatic retries** from **manual replay**.

- **Automatic retry:** Provider retries the same delivery still inside the retry policy.
- **Manual redelivery:** An admin requests resending one specific delivery.
- **Historical replay:** Resends a historical range of events subject to conditions and retention.
- **Reconciliation:** Consumer compares state against the authoritative source rather than relying solely on webhooks.

### 21.1. Redelivery Request API

~~~http
POST /v1/webhook-deliveries/whdel_91/redeliveries HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: redeliver-whdel-91-01

{"reasonCode":"PARTNER_INCIDENT_RECOVERY"}

HTTP/1.1 202 Accepted
Location: /v1/webhook-redelivery-operations/redelop_81
Content-Type: application/json

{
  "operationId": "redelop_81",
  "deliveryId": "whdel_91",
  "state": "queued"
}
~~~

This is an **illustrative API operation**, not a required standard. The server needs dedicated redelivery permissions, quotas, auditing, and an explicit rule on whether redelivery reuses the **same delivery ID** or creates a new delivery linked to the old event.

### 21.2. Replay Does Not Remove Deduplication Responsibility

When a subscriber triggers replay for missing events, already-processed events may arrive again. Consumers must stay idempotent by event/delivery identity and resource version. Never treat a new attempt ID as a "new event."

### 21.3. Dead-Letter and Terminal Failure

After exhausting retries:

~~~json
{
  "deliveryId": "whdel_91",
  "eventId": "evt_01",
  "subscriptionId": "whsub_81",
  "state": "failed_final",
  "attemptCount": 5,
  "lastFailureCode": "ENDPOINT_UNAVAILABLE",
  "lastAttemptAt": "2026-11-27T10:00:00Z"
}
~~~

Do not store plaintext endpoint response bodies containing PII/secrets; use **allowlisted error codes and metadata**. If storing response snippets for debugging, enforce size caps, redaction, access controls, and retention.

A DLQ does not heal data by itself. It needs **an owner, runbooks, alerts, requeue policies, expiry, and reconciliation**.

## 22. Tenant Permissions and Privacy in Delivery

### 22.1. Subscription Management Permissions

A multi-tenant API must check:

- Who can **create** subscriptions.
- Who can **edit callback URLs/event types/filters**.
- Who can **view signing key metadata or rotate secrets**.
- Who can **pause/resume/delete**.
- Who can **view delivery logs / replay**.
- Who can **export historical payloads**.

Never assume an actor with `webhooks:read` also holds `webhooks:manage`.

### 22.2. Data Exposure of Event Types

An `order.paid` subscription may carry order ID, payment ID, and metadata. `customer.updated` can touch personal data. Thus enforce **per-event-type subscription authorization** and field redaction policies.

Avoid pushing an entire customer object simply because a subscriber asked for `customer.updated`. Send a **thin event** and enforce authorization when the subscriber calls the API for details.

### 22.3. Permission Changes After Subscription

If a client's permissions are revoked while a subscription is active, the provider needs a policy:

- Pause/disable the subscription or narrow event scope.
- Do not continue pushing sensitive data just because the subscription was previously approved.
- Re-check permissions when adding sensitive event types or changing filters.
- Audit the reason and history of changes.

**An active subscription is not a permanent entitlement.**

### 22.4. Sent Data Cannot Be "Recalled From the Internet"

Once a sensitive event is POSTed to an old callback, changing URLs, pausing, or deleting **does not erase the receiver's copy**. Minimize data by design, avoid overly broad payloads, and maintain incident response procedures.

## 23. Auditing, Operational Observability, and Health Metrics

### 23.1. Administrative Events to Audit

| Action | Evidence |
| --- | --- |
| Subscription created | Actor, tenant, event types, callback hostname or ID, no secret logged |
| Verification attempted/succeeded/failed | Subscription ID, result code, attempt ID |
| Callback changed | Actor, old/new endpoint reference, revision, and verification state |
| Signing key rotated | Key IDs, actor, state, no key material logged |
| Subscription paused/resumed/disabled | Reason, actor, timestamp |
| Subscription deleted | Actor, policy for pending deliveries |
| Manual replay requested | Actor, scope, reason, operation ID |
| Delivery terminal failure | Delivery ID, event type, error class, attempt count |

Never log signing secrets, bearer tokens, raw `Authorization` headers, or sensitive event contents in audit records.

### 23.2. Useful Metrics

- Subscription counts across `pending_verification/active/paused/disabled`.
- Verification success/failure rates; URLs rejected by policy.
- Delivery acknowledgment rates per endpoint and event type.
- p50/p95/p99 callback latency.
- Queue depth and oldest pending delivery age.
- Attempts per delivery and retry amplification.
- 2xx/4xx/5xx/network timeout/TLS failure rates.
- `failed_final` counts and DLQ backlog.
- Subscriptions with no successful delivery for an extended time.
- Latency from `event.occurredAt` to `delivery acknowledgedAt`.

Never place `callbackUrl` with query strings, signing keys, or order/customer IDs into unbounded **metric labels**. Use subscription ID/tenant groupings per policy and appropriate aggregates.

### 23.3. Health Is Multi-Dimensional

~~~text
Subscription status: active
Callback verification: verified
Last delivery: failed
Current backlog: 400 events
Oldest backlog age: 2h
Signing key: rotation due
~~~

Showing only "Active" hides whether the endpoint is actually receiving data smoothly. Operations UIs should separate **subscription lifecycle state**, **callback verification state**, and **delivery health**.

### 23.4. Delivery SLOs Need Explicit Boundaries

Example:

> 99% of eligible events are **acknowledged by the callback** within 60 seconds after the event commits at the source, for active/healthy subscriptions under published conditions.

This is an **illustrative SLO statement**, not a standard promise for every webhook provider. SLOs must account for paused states, receiver downtime, backlogs, permanent errors, and measurement bases. Never confuse **webhook ACK** with **receiver business processing completion**.

## 24. Case Study: Registering an Order-Tracking Webhook for ERP

### 24.1. Context

A business operates with:

- Commerce API emitting `order.paid` and `order.cancelled`.
- Partner ERP needing to update inventory upon payment completion.
- Per-tenant subscription quotas based on plan.
- Callbacks restricted to public HTTPS on allowed ports.
- Events HMAC-signed with per-subscription secrets.
- Deliveries possibly duplicated with no global ordering guarantee.
- Clients able to pause, change URLs, or request redelivery within retention.

### 24.2. Step 1: Create Subscription

Partner uses credentials with webhook-management scope:

~~~http
POST /v1/webhook-subscriptions HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Idempotency-Key: tenant81-erp-orders-create-01
Content-Type: application/json

{
  "callbackUrl":"https://erp.partner.example/hooks/orders",
  "eventTypes":["order.paid","order.cancelled"],
  "eventSchemaVersion":"2026-11-01"
}
~~~

The `201` response includes `whsub_81`, status `pending_verification`. The signing secret is provisioned over a separate controlled channel and saved in the ERP's secret manager.

### 24.3. Step 2: Verify Callback

The provider sends a challenge to `https://erp.partner.example/hooks/orders`; the ERP echoes the matching nonce within the deadline. The provider transitions the subscription to `active`.

**Prior to `active`, no sensitive order events are sent.** Whether events generated prior to activation are replayed follows published policy.

### 24.4. Step 3: `order.paid` Event

~~~http
POST /hooks/orders HTTP/1.1
Host: erp.partner.example
Content-Type: application/json
Webhook-Subscription-Id: whsub_81
Webhook-Event-Id: evt_1001
Webhook-Delivery-Id: whdel_1001
Webhook-Attempt-Id: attempt_1
Webhook-Key-Id: wk_2026_b
Webhook-Timestamp: 2026-11-27T09:20:05Z
Webhook-Signature: v1=<hex-hmac-redacted>

{
  "id":"evt_1001",
  "type":"order.paid",
  "schemaVersion":"2026-11-01",
  "occurredAt":"2026-11-27T09:20:00Z",
  "data":{
    "orderId":"ORD-81",
    "resourceVersion":12
  }
}
~~~

ERP:

1. Verifies headers, timestamp, and HMAC over raw bytes.
2. Verifies subscription/key against trusted configuration.
3. Persists event into inbox with a unique dedup key.
4. Returns **204 No Content**.
5. Worker subsequently updates ERP respecting business version and authorization.

### 24.5. Step 4: Lost ACK

~~~text
ERP: persisted evt_1001, returned 204
Network: response lost
Provider: marks attempt_1 as timeout
Provider: retries whdel_1001 using attempt_2
ERP: inbox already has whdel_1001
ERP: returns 204 without duplicating stock operation
~~~

**Inventory is not decremented twice** even though the provider sent two HTTP requests.

### 24.6. Step 5: Changing URL During ERP Upgrade

Partner wants to move to `https://erp-v2.partner.example/hooks/orders`. Under the example policy, the API:

- Transitions subscription to `pending_verification`.
- Pauses delivery during verification.
- Verifies the new URL.
- Re-activates with a new revision.
- Resumes retained backlog.

If retention was exceeded, the API emits a **gap** warning and the ERP must reconcile against the authoritative data source.

### 24.7. Step 6: Disabled Due to Security Policy

The provider detects the URL resolving to an internal IP via DNS. The sender **sends neither probes nor data**, records the policy violation, and disables the subscription. The partner cannot bypass a security disable merely by sending `resume`; they must fix DNS, re-verify, and follow recovery rules.

## 25. What Must a Complete API Contract Specify?

### 25.1. Control Plane

- How to **create/list/get/update/delete** subscriptions.
- Authorization rules by tenant, event type, and filter.
- Subscription/event-type limits and quotas.
- URL verification, challenge expiration, and verification retries.
- Valid states and state transitions.
- Effect of pause/resume/delete on backlogs and in-flight deliveries.
- URL changes, re-verification, key rotation, and schema versioning policies.
- ETag/`If-Match` or lost-update protection.
- Metadata retrieval, delivery logs, redelivery, and auditing.

### 25.2. Delivery Plane

- Which events trigger webhooks and at what business milestone.
- Body schema, version, timezone, encoding, and maximum size.
- Event/delivery/attempt identifiers and stability of each ID.
- Authentication/signature format, replay window, and key rotation.
- Per-attempt timeout, accepted ACK statuses, retry window/backoff, and DLQ.
- Ordering, duplicates, and consistency expectations.
- Backlog retention, replay, and gap-recovery options.
- Privacy and permitted payload data.

### 25.3. Illustrative YAML Policy Sample

~~~yaml
webhook:
  subscription:
    requireAuthentication: true
    verifyCallbackBeforeActivation: true
    callbackScheme: https
    callbackRedirects: disallowed
    callbackNetworkPolicy: public-addresses-only
    states:
      - pending_verification
      - active
      - paused
      - disabled
      - deleted
    onCallbackChange: pause-and-reverify
  delivery:
    httpMethod: POST
    ackStatusClass: 2xx
    signatureVersion: v1
    signatureAlgorithm: hmac-sha256
    maxAttemptTimeoutSeconds: 5
    retries: bounded-with-backoff-and-jitter
    duplicateDeliveryPossible: true
    globalOrderingGuaranteed: false
    payloadFrozenAcrossRetries: true
  lifecycle:
    pauseBacklogPolicy: hold-until-retention
    deletePendingDeliveryPolicy: cancel
~~~

**This is a mock policy document, not a standard webhook YAML format.** Values like `5 seconds` and retry models must match the real system. Never put signing secrets into contract files.

### 25.4. Condensed OpenAPI for Subscriptions

~~~yaml
paths:
  /v1/webhook-subscriptions:
    post:
      summary: Create a webhook subscription
      security:
        - BearerAuth: []
      responses:
        "201":
          description: Subscription created, possibly pending verification
        "400":
          description: Invalid callback URL or event configuration
        "403":
          description: Not authorized to subscribe to selected events
        "409":
          description: Subscription or idempotency conflict
        "429":
          description: Subscription or verification quota exceeded
  /v1/webhook-subscriptions/{subscriptionId}:
    get:
      summary: Get authorized subscription metadata
      responses:
        "200":
          description: Subscription metadata without signing secret
        "404":
          description: Subscription unavailable to caller
    patch:
      summary: Update subscription using a revision precondition
      responses:
        "200":
          description: Updated, may require callback re-verification
        "412":
          description: ETag precondition failed
    delete:
      summary: Delete a subscription
      responses:
        "204":
          description: Deletion accepted/completed per API contract
~~~

This snippet is **not a complete OpenAPI spec** because it omits path parameters, request bodies, schemas, and detailed security schemes. Its purpose is highlighting the statuses and governance requirements needed between provider and subscriber.

## 26. Subscription and Callback Test Matrix

| Scenario | Outcome to Prove |
| --- | --- |
| Valid subscription creation | 201 / resource ID, status pending |
| Retry create with same `Idempotency-Key` | Does not create two subscriptions for the same intent |
| Create with unauthorized event type | 403 or equivalent contract error, not active |
| Create with another tenant's filter | Rejected, no cross-tenant data leaked |
| Create non-TLS HTTP callback | Rejected per production policy |
| URL with username/password or token in query | Rejected/controlled per policy |
| URL resolves to loopback/private/link-local/metadata IP | No outbound probe or delivery |
| Hostname DNS switches from public to private | Destination revalidated, delivery blocked |
| Callback returns 302 to internal IP | Redirect not followed |
| TLS certificate hostname mismatch | Payload not sent, failure logged safely |
| Callback fails to answer challenge | Remains pending, no business events sent |
| Callback echoes wrong/expired challenge | Not activated |
| Caller controls URL yet lacks tenant permission | Verification does not grant authorization |
| Callback verification succeeds | Active per state machine |
| GET subscription | Signing secret not returned |
| PATCH with stale ETag | 412, newer revision not overwritten |
| PATCH changes event types | Filters/queued deliveries follow published policy |
| PATCH changes callback URL | Re-verifies, never sends to new URL before verified |
| Pause subscription | Stops new sends; backlog handled per policy |
| Resume after long downtime | Gap/retention detected and handled |
| Disable due to persistent errors | Recovery requires authorization and checks |
| Delete subscription while delivery active | In-flight/pending follow policy, no new data sent |
| Event delivered twice due to lost ACK | Receiver executes business logic once |
| Out-of-order events v2 then v1 | Consumer does not overwrite newer state with older state |
| Attempt header altered without updating signature | Verification fails |
| Raw body modified by one byte | HMAC invalid |
| Timestamp too far from current time | Request rejected per replay policy |
| Replay within valid window | Deduplicated by stable delivery/event ID |
| Secret rotation with overlap | Old/new keys accepted within proper window |
| Old secret revoked | Rejected once effective |
| Receiver ACKs before persisting and crashes | Test catches event-loss risk |
| Receiver persists then ACK is lost | Provider retries, receiver deduplicates |
| Callback 429 and `Retry-After` | Retries within deadline/window and quota |
| Callback persistently returns 503 | Backoff, max attempts, DLQ, alert |
| Manual redelivery | Checks authorization and preserves business dedup |
| Delivery failure log contains sensitive response | No secret/PII leaked in audit |
| Multiple subscriptions for one event | Deliveries independent, no tenant mixing |
| Retrying delivery on older schema version | Schema/payload remains stable per contract |
| Provider restarts before sending | Outbox/queue retains committed events |

### 26.1. Testing DNS Rebinding Protection

In an **isolated test environment**, configure mock DNS:

~~~text
First resolve:  webhook.test.example -> approved public test IP
Later resolve:  webhook.test.example -> blocked private test IP
~~~

Expected: the sender never connects to the private address even though the subscription verified earlier. Never probe or call real production infrastructure metadata addresses.

### 26.2. Testing Lost ACK and Deduplication

~~~text
given subscription whsub_81 is active
and event evt_01 creates delivery whdel_91

when receiver durably commits whdel_91
and its HTTP 204 response is dropped
and provider retries whdel_91 with a new attempt ID

then:
    receiver validates both signatures
    receiver stores one logical inbox/dedup record
    receiver executes the business effect once
    provider eventually observes a valid 2xx ACK
~~~

This is **acceptance test pseudocode**. It does not claim exactly-once transport; the test proves an **idempotent effect** within controlled boundaries.

### 26.3. Testing URL Change While Older Deliveries Remain

1. Create an active subscription pointing to callback A.
2. Start an in-flight delivery to A.
3. PATCH the callback to B under the pause-until-verified policy.
4. Trigger new events and observe the queue.
5. Prove no new business payloads are sent to B before verification.
6. Verify B and resume.
7. Confirm old and new deliveries obey documented revision/cancellation rules.

The goal is catching **destination-transition leaks**, not merely checking that PATCH returned 200.

## 27. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Save callback URL and deliver right away | Data leak, SSRF, misdelivery | Verify + authorize before activation |
| Trust URL merely because it uses HTTPS | Fails to stop wrong tenant or internal hosts | Authz, network checks, TLS verification |
| Check DNS only at registration | Vulnerable to DNS rebinding post-verification | Revalidate destination on delivery + egress firewall |
| HTTP client auto-follows 3xx | Redirects to restricted networks | Disable redirects or revalidate everything |
| Use a "secret URL" as authentication | Leaked URL allows forged webhooks | Use HMAC/asymmetric signatures/mTLS |
| Sign JSON after parse/re-serialize | Signature mismatch despite equal JSON meaning | Sign raw bytes with canonical metadata |
| Sign body without signing key metadata | Header IDs can be tampered with | Bind subscription/event/delivery IDs in signature |
| Check timestamp only, no dedup | Replays succeed inside valid window | Signature + timestamp + persistent dedup |
| Use attempt ID for business dedup | Every retry becomes a new event | Stable event/delivery identity |
| ACK before durable save | Crashes drop events without retries | Persist inbox before 2xx |
| Run 30-second business work inside callback | Timeouts and retry storms | Enqueue then ACK fast |
| Treat every 2xx as business completed | Misreads downstream outcome | Separate delivery ACK from business outcome |
| Promise "exactly once delivery" without mechanisms | Fails when ACKs are lost | At-least-once + idempotent receiver |
| Assume deliveries arrive in order | Stale state overwrites newer state | Resource version/sequence |
| Unbounded retries/backlogs | Infinite overload and cost | Retry windows, caps, DLQ, alerts |
| Pause then resume ignoring gaps | Subscribers silently miss events | Retention contract + reconciliation |
| Change callback URL without re-verification | Sends data to unverified destination | Require `pending_verification` before `active` |
| Rotate secret and delete old key instantly | Receiver fails verification mid-flight | Bounded overlap rotation |
| Keep compromised old key long for uptime | Extends attack window | Emergency revoke/disable per policy |
| Check permissions only at creation | Keeps pushing after permissions revoked | Revalidate rights/policy as needed |
| Metadata GET returns signing secret | Exposure via API/logs/UI | One-time secret distribution, metadata-only GET |
| Display only `active` status | Hides backlog and delivery failures | Separate lifecycle state from delivery health |
| Manual replay lacks permissions and auditing | Abuse of event-emission system | RBAC, quotas, justification, audit |

## 28. Scenario Exercises and Guided Solutions

### Exercise 1 — One Event, Multiple Subscriptions

One `order.paid` event goes to two subscriptions A and B. A times out twice and succeeds on the third try; B succeeds on the first try. How many events, deliveries, and attempts?

**Hint:** **One event**, **two deliveries**, **four attempts** (A has 3, B has 1), under the lesson's ID definitions.

### Exercise 2 — New URL Not Yet Verified

A tenant has an active subscription to URL A. An admin PATCHes to URL B, which has not echoed the challenge yet. May order events go directly to B?

**Hint:** No. Under the example policy, the subscription enters `pending_verification` and delivery pauses. If keeping A active while staging B, define clear rules and never do so if A was compromised.

### Exercise 3 — DNS Rebinding

A hostname verified with a public IP, and later DNS returns a private IP at delivery time. Can you trust the creation-time check?

**Hint:** No. Re-resolve/validate the actual destination on every attempt and use an egress firewall blocking private/internal addresses.

### Exercise 4 — Redirect to Metadata Service

A public callback returns 302 pointing to a link-local IP. The sender's HTTP library has auto-follow enabled. Risk?

**Hint:** SSRF and internal service access. Disable redirect following or apply strict validation and network isolation; simplest is treating 3xx as non-ACK.

### Exercise 5 — HMAC Fails Despite Identical JSON

The provider signs raw bytes while the receiver parses and re-serializes JSON before verifying. Can it fail?

**Hint:** Yes. Whitespace, key order, and encoding change bytes. Verify the signature against received raw bytes before parsing.

### Exercise 6 — ACK Lost on the Network

The receiver persists the event and returns 204, yet the response drops. The provider retries; how do you avoid processing twice?

**Hint:** Provider keeps a stable delivery ID; receiver uses a durable inbox and unique dedup before ACKing.

### Exercise 7 — 2xx Before Work Finishes

The receiver returns 202 after enqueuing the event, and its worker processes it 20 minutes later. Can the provider assume the receiver's business logic already succeeded?

**Hint:** No. 202/2xx usually indicates receipt ACK under the delivery contract, not downstream business completion.

### Exercise 8 — Out-of-Order Events

`order.paid` version 12 arrives before `order.created` version 11. What should the consumer do?

**Hint:** Use resource version/sequence and out-of-order handling policy; never overwrite newer state with older events.

### Exercise 9 — 5-Day Pause, 3-Day Retention

A subscriber resumes after 5 days. Are they guaranteed to receive all events from during the pause?

**Hint:** No if the backlog expired. Warn of gaps, reconcile via GET/export/change feed, and publish retention limits.

### Exercise 10 — Tenant Controls Callback Without Scope

A Tenant A client passes the verification challenge on a URL they own, then requests `customer.updated` for Tenant B. Should it activate?

**Hint:** No. URL control does not replace authorization; block by tenant and event permissions.

### Exercise 11 — Leaked Signing Secret

A signing secret appears in CI logs. Should the old key stay active for an extra month for easy receiver upgrades?

**Hint:** Not by default. Treat as a compromise: revoke/disable per risk, issue a new secret, fix the leak, and audit potentially forged events.

### Exercise 12 — Manual Redelivery

An admin replays an already-ACKed delivery. The consumer receives the event again. How do you avoid updating inventory twice?

**Hint:** Deduplicate by stable event/delivery ID or business ID/version depending on intent, not by the new attempt ID.

### Exercise 13 — Callback Returns 429

The receiver returns `429 Retry-After: 120`, while only 30 seconds remain in the retry window. Should the provider wait 120 seconds unconditionally?

**Hint:** No. Respect the retry window and policy bounds; transition to terminal/dead-letter when expired.

### Exercise 14 — Active Subscription With 50,000 Backlog

The UI only shows a green "Active" badge. Does that reflect delivery health?

**Hint:** No. Separate control-plane state from queue age, ACK rate, retry counts, DLQ, and signing key state.

### Exercise 15 — Deleting Subscription With In-Flight Requests

The owner sends DELETE. Upon receiving 204, can you guarantee no prior HTTP attempt will reach the callback?

**Hint:** No. In-flight bytes may already be on the wire. The contract must define cancellation, cleanup, and retention without promising recall of transmitted data.

### Exercise 16 — Schema Version Changes Mid-Retry

A delivery is created on schema v1. The provider deploys v2 before attempt 3. Should attempt 3 change the body to v2 while reusing the old delivery ID?

**Hint:** No if the contract guarantees payloads are frozen across retries. Preserve the representation matching the delivery's creation version, or publish a migration/replay mechanism.

## 29. Secure Webhook Subscription Implementation Checklist

- [ ] Separated **event, subscription, delivery, and attempt** with clear stable identifiers.
- [ ] Event types, emission triggers, and payload schemas are defined by business semantics.
- [ ] **Event schema versioning** and compatibility/deprecation policies are established.
- [ ] Subscriptions store owner, tenant, callback URL, event types, filters, status, and revision.
- [ ] Control API enforces **authentication, authorization, object-level, and tenant scoping** on every operation.
- [ ] Creation uses **`Idempotency-Key`** or duplicate prevention on retries.
- [ ] New subscriptions remain in **`pending_verification`** until URL control is proven.
- [ ] Verification challenges carry no business data and enforce nonces/TTLs/limits.
- [ ] Callback URLs are validated for **HTTPS, hostname, port, userinfo, redirects, and IP/network**.
- [ ] **SSRF/DNS rebinding** defenses run at connection time alongside **egress isolation**.
- [ ] No business payloads are sent to a new callback before verification.
- [ ] Changing callback URLs triggers re-verification with explicit rules for old URLs and in-flight deliveries.
- [ ] State machine defines **`active/paused/disabled/deleted`**, transitions, and recovery permissions.
- [ ] Pause/resume/delete define **backlog, pending, retry window, and retention** policies.
- [ ] Signatures are verified over **raw body bytes and essential metadata**.
- [ ] **Timestamp/replay windows + persistent deduplication** complement signatures.
- [ ] Signing secrets/keys are stored securely and **never returned in GETs or audits**.
- [ ] Rotation supports bounded overlap; compromise supports **emergency revocation/disable**.
- [ ] ACK contract defines **2xx vs. non-2xx, 3xx, timeouts, and `Retry-After`**.
- [ ] Receivers **persist event/dedup before 2xx**, then process asynchronously.
- [ ] Delivery is designed **at-least-once**; consumers never assume exactly-once transport.
- [ ] Resource versions/sequences protect business state when ordering matters.
- [ ] Retries enforce **per-attempt timeouts, max attempts, backoff/jitter, and DLQ**.
- [ ] **Redelivery/replay** APIs/operations enforce permissions, quotas, and auditing.
- [ ] Event payloads minimize PII; data access does not auto-expand while active.
- [ ] Separate permissions guard delivery logs, exports, and URL/secret changes.
- [ ] Metrics track **ACK rate, p95/p99 latency, backlog age, `failed_final`, DLQ, and verification failures**.
- [ ] Tests cover lost ACKs, duplicates, out-of-order, crashes, callback changes, DNS rebinding, and secret rotation.
- [ ] API docs state clearly that **subscription status differs from delivery status**, alongside consistency and recovery bounds.

---

**Key takeaway:** A webhook subscription is **a resource with identity, permissions, and a lifecycle**, not just a callback URL. Providers must verify URLs and control network destinations before emitting data, block SSRF and dangerous redirects, restrict subscribers to authorized events, and govern **create → verify → activate → pause/resume → rotate URL/secret → disable/delete**. Deliveries require **verifiable signatures, fast ACKs after durable persistence, bounded retries, stable event identities, deduplication, and replay/reconciliation paths**. Most importantly, **an HTTP 2xx only proves the callback acknowledged delivery under the contract—not that all downstream business processing succeeded**. Designing each boundary carefully makes webhooks a secure, reliable, and long-term compatible integration channel.
