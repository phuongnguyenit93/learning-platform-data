# Boundary Between Service and Third Party

An e-commerce system integrates with a payment provider to collect payments and receive transaction confirmation webhooks. The development team uses HTTPS, stores the API key in an environment variable, and assumes the partner is a "trusted system." Consequently, when a webhook sends `status=paid` and `orderId`, the application immediately marks the order as paid. When calling the partner API, the application also lets clients pass arbitrary `callbackUrl` or `metadata.tenantId` values.

Risk is not limited to partner compromise. A forged webhook, replayed message, leaked credential, malformed error response, tenant mismatch, partner outage, or user-controlled URL can all create **trust-boundary bypasses**. Merely "calling over HTTPS" neither proves the event sender has authority to modify a specific order nor proves their payload aligns with internal business state.

In the **Trust boundaries** chapter, the lesson **"Boundary Between Service and Third Party"** focuses on designing and verifying boundaries between **organization-controlled services** and **external services** such as payment gateways, SaaS CRMs, shipping carriers, email providers, storage providers, identity partners, or AI APIs.

The goals align with *Secure Design Principles*: applying **least privilege, secure defaults, defense in depth, fail secure**, identifying **trust boundaries**, reducing **attack surfaces**, and evaluating **architectural decisions before deployment**.

> **Core thesis:** Third-party integration exchanges data and privileges between **two distinct administrative domains**. Each communication direction must define source, integrity, action authority, data scope, and failure policies. **Neither side automatically holds full authority merely because a connection succeeded.**

## 1. What Is the Trust Boundary Between a Service and a Third Party?

A **trust boundary** is the point where data, commands, or identities move from a zone with one set of assumptions/controls into a zone with **different trust levels or governance mechanisms**, requiring verification before use.

Between an internal service and a third party, a boundary exists even when:

- Both parties share a commercial contract, SLA, or official API documentation.
- Connections are protected by TLS, mTLS, or VPN.
- The third-party service is highly popular and holds security certifications.
- The partner shares the same cloud or connects over a private link.
- A request was just initiated by an internal service and the response arrives on that same connection.
- A webhook carries a valid signature.

These factors can **increase confidence in a specific property**, yet they do not automatically guarantee the correctness of all data or let the partner override internal business rules.

### Two distinct boundary directions

| Direction | Starting point | What to doubt | Minimum checks |
| --- | --- | --- | --- |
| **Outbound**: service → third party | Our service calls external API | Outgoing data, destination, credentials, responses, redirects, timeouts | Verify permission to initiate; minimize data; authenticate destination; validate responses; cap retries |
| **Inbound**: third party → service | Partner calls webhook/callback/API | Sender identity, integrity, replays, forged events, wrong IDs or business state | Authenticate events; verify scope/object/state; anti-replay; idempotency |
| **Delegated user flow** | User redirects through partner page | Redirects, state/nonce, tokens, consent, delegated scopes | Standard protocols, session binding, scope, audience, token storage/revocation |

An integration often involves both directions: the application creates a payment request (*outbound*) and later receives asynchronous results from the partner (*inbound*). **Protecting the outbound direction does not substitute for protecting the inbound direction.**

### Distinguishing authentication, authorization, and data verification

- **Authentication:** Who is the partner/caller/token? For example, a webhook signature matching a registered key or an OAuth token with valid issuer/audience.
- **Authorization:** Is this principal permitted to perform the action on **specifically that order/tenant/resource**?
- **Integrity/freshness:** Was the payload tampered with or replayed beyond its validity window?
- **Business validation:** Do the state, currency, amount, and state transitions align with the internally created transaction?
- **Data protection:** Are we permitted to send this data field to the partner, and for how long may it be retained?

A valid signature **does not prove** that `orderId` in the payload belongs to an authorized tenant or that `amount` matches the order. A valid business request also **does not guarantee** sending sensitive data to the partner is necessary.

## 2. Identifying Assets, Controls, and Assumptions

Before connecting APIs, classify what each party actually governs.

| Asset or decision | Authoritative owner of truth | Notes |
| --- | --- | --- |
| Order, tenant, payable amount | Internal business system | Never let clients/partners self-determine payable amounts |
| Transaction status at provider | Partner per API contract | Must reconcile against internal transactions and state |
| User permission to create payment/refund | Internal authorization | Partner authentication does not replace user permissions |
| Keys used to call partner | Organization, via secret manager or delegation mechanism | Restrict scope, environment, lifecycle |
| Partner webhook signing keys | Both parties per issuance/registration mechanism | Manage rotation, verify per documentation |
| Personal data sent outbound | Organization and partner per legal/contractual roles | Send only needed fields; control retention/deletion |
| Callback URLs and connection domains | Approved integration architecture | Never use arbitrary client-supplied URLs as privileged targets |
| Files or reports generated by partner | Partner creates; internal system decides usage permissions | Check size, content type, schema, download rights |
| Logs, audits, and dispute events | Each party maintains separate observability data | Need correlation IDs and reconciliation without exposing secrets |

### Example security invariant

> "No user can cause an order belonging to tenant B to be marked successfully paid simply by calling tenant A's endpoint or sending a webhook containing tenant B's `orderId`."

From this invariant follow the necessary building blocks: local order records, mapping to the partner's payment intent, endpoint call permissions, transaction state, event source verification, amount/currency matching, and duplicate-execution prevention.

## 3. Drawing Data Flows and Marking Boundaries

Never just draw a box "Payment Provider" connected to "Backend." Diagrams must show where authentication occurs, data sources, and where side effects can happen.

```mermaid
flowchart LR
    U[Untrusted client] -->|Order ID, payment choice| API[Checkout API]
    API -->|Authn + object authz| O[(Orders DB)]
    API -->|Service identity, narrow scope, TLS| P[Third-party payment API]
    P -->|Payment ref and response| API
    P -->|Webhook over Internet| WH[Webhook ingress]
    WH -->|Signature + freshness + anti-replay| V[Event verifier]
    V -->|Look up payment mapping + state| D[Payment domain service]
    D -->|Transaction/idempotency| O
    D -->|Outbox event| Q[Internal queue]
    Q --> W[Notification/fulfillment worker]
```

**Boundaries to underline:**

1. Client → backend: do not trust client-declared `tenantId`, `role`, `amount`, or `paid`.
2. Backend → partner: crossing out of our governance domain; control **allowed outbound data**, outbound identity, and destination.
3. Partner → backend: external events do not automatically become business truth; must be authenticated and bound to internal objects.
4. Backend → queue/worker: jobs/events need scope, versions, and durable state; workers must not assume every message is authorized.
5. Service → DB/storage: data privileges and side effects remain bounded by business rules, even if integration code fails.

HTTPS protects certain channel properties **to an authenticated endpoint**, yet does not replace payload validation, object-level authorization, or recipient data governance.

## 4. Threat Model for a Third-Party Integration

STRIDE can serve as a questioning framework, without mistaking threat category names for conclusions.

| Category | Situation at the trust boundary | Design mitigation |
| --- | --- | --- |
| **Spoofing** | Attacker sends forged provider webhook | Signature/mTLS/OAuth per contract, source authentication |
| **Tampering** | Payload or `amount` field is modified | Signature over raw body, authoritative internal data, version/validation |
| **Repudiation** | Unknown who initiated a refund or processed which webhook | Audit principal, request/job/event ID, and outcome |
| **Information disclosure** | Unnecessary PII sent, API keys logged, public file buckets | Data minimization, access controls, masking, and retention |
| **Denial of service** | Partner slows down, retry storms, webhook floods | Deadlines, bounded retries, queue backpressure, quotas/circuit breakers |
| **Elevation of privilege** | Low-privilege service shares global refund key | Task-separated credentials/identities, action/object authorization |

Add two practical risk categories:

- **Dependency compromise / supply chain:** Partner SDKs, plugins, or operating environments change, returning malicious data or requesting broader privileges.
- **Business logic confusion:** Partner sends a valid status for *another payment*, yet the application mistakenly links it to the current order.

### Design-level red-team question

> "If an adversary-controlled external system can respond with valid JSON matching the schema, what independent conditions in the application still stop it from altering data or calling into internal networks?"

Answers should point to **object mapping, state transition rules, privilege restrictions, egress controls, and authoritative data checks**, not merely "JSON schema parsing passed."

## 5. Outbound Boundary: Service Calling Third-Party APIs

An outbound request has three distinct assets to protect:

1. **Ability to act:** Does the user or workflow have permission to make the system call APIs to create transactions/send emails/read data?
2. **Credentials and destination:** Service tokens must only be sent to valid hosts and endpoints over protected channels.
3. **Data leaving the organization:** Which fields are sent, for which tenant scope, and under what purpose and retention?

### 5.1. Build requests from internal data; never let clients decide authority

Bad example:

```ts
// INTENTIONALLY INSECURE: client self-declares amount, tenant, and destination.
async function createPayment(req, res) {
  await fetch(req.body.providerUrl, {
    method: "POST",
    headers: { Authorization: "Bearer " + process.env.PAYMENT_KEY },
    body: JSON.stringify({
      orderId: req.body.orderId,
      tenantId: req.body.tenantId,
      amount: req.body.amount
    })
  });
  return res.sendStatus(202);
}
```

Risks: client-controlled `providerUrl` can exfiltrate credentials to unauthorized targets; self-declared `amount`/`tenantId` cause wrongful transactions; missing object-level permissions and response handling; no timeout/idempotency.

### 5.2. Scoped outbound contract

An appropriate API must:

- Authenticate the user and evaluate `payment.create` on the **specific order**.
- Read `tenantId`, amount, currency, and state from the **authoritative database**, never straight from the body.
- Generate a `paymentAttemptId` and stable idempotency key for the authorized operation.
- Use **server-configured/approved API destinations**, never arbitrary URLs from clients.
- Fetch credentials from a secret manager or token mechanism issued with the right audience/scope.
- Set timeouts/deadlines, retry limits, and response size caps.
- Validate responses against schema and bind them to internal transactions.
- Persist state durably, audit, and attach correlation IDs; never log API keys or unneeded PII.

```ts
// Pseudocode illustrating boundaries only; not production code.
async function requestPayment(actor, orderId) {
  const order = await orders.findByIdScopedToActor(orderId, actor);
  if (!order) throw new ResourceUnavailable();

  const allowed = await policy.evaluate({
    actor,
    action: "payment.create",
    resource: order
  });
  if (allowed !== "ALLOW") throw new AccessDenied();

  if (order.status !== "AWAITING_PAYMENT") {
    throw new InvalidState();
  }

  // Production needs transactions/unique constraints against duplicate creation.
  const attempt = await paymentAttempts.reserve({
    orderId: order.id,
    tenantId: order.tenantId,
    amountMinor: order.totalMinor,
    currency: order.currency
  });

  const result = await paymentAdapter.createIntent({
    idempotencyKey: attempt.id,
    amountMinor: attempt.amountMinor,
    currency: attempt.currency,
    merchantReference: attempt.id
  });

  // Accept only verified fields; do not treat this as collected funds yet.
  await paymentAttempts.bindProviderIntent(attempt.id, result.intentId);
  return { attemptId: attempt.id, nextAction: result.safeNextAction };
}
```

At the adapter layer, **hosts/credentials are protected configuration**; callers never pass arbitrary tokens or URLs. `safeNextAction` must be normalized per contract so no arbitrary URL leaks secrets or creates open redirects.

If a response times out after the partner already created the intent, **never create a new attempt with a new idempotency key** just because no response arrived; reconcile state using the stable key or a lookup API per partner contract.

## 6. TLS, mTLS, API Keys, and OAuth: What Does Each Mechanism Prove?

| Mechanism | Primary property | Does not guarantee automatically |
| --- | --- | --- |
| **HTTPS/TLS with certificate checks** | Protects channel and verifies endpoint per config | Business permissions, valid response content, partner correctness |
| **mTLS** | Mutual certificate identity authentication and channel protection | Permissions on specific orders/tenants |
| **API key** | Proves request holds credential per contract | Caller holds all actions or token hasn't leaked |
| **OAuth access token** | Grants bounded rights by scope, audience, and contract | Token valid for all objects or all tenants |
| **Webhook signature** | Verifies source/integrity via registered secret/signature | Event matches business truth or isn't replayed without freshness checks |
| **VPN/private link** | Limits infrastructure connection paths | Application identity and authorization |

### Manage outbound credentials as distinct assets

- Never hardcode keys in source, images, pipeline logs, URL queries, or public client code.
- Issue separate credentials by **partner, environment, function, and scope** where supported.
- Avoid giving a refund-capable key to a service that only creates payment intents.
- Hand credentials only to workloads needing them; control who can read secret managers and who can rotate keys.
- Maintain **rotation, revocation, expiry**, abuse detection, and incident handling procedures.
- Check token issuer/audience/expiry and contract requirements; never use staging tokens in production.
- If OAuth requires browser redirects, use standard flows and protections like `state`/PKCE where appropriate; never invent a "simpler" flow that leaks tokens.

### Never weaken TLS just to "make it work"

When integrations hit certificate errors, **never disable certificate verification**, blindly accept self-signed certificates, or downgrade to unencrypted HTTP as a workaround. Investigate certificate chains, hosts, trusted proxies, system clocks, and contract configs. Certificate pinning (if applied) requires rotation plans; never treat pinning as a substitute for authz.

## 7. Egress Boundary: Never Let External URLs Turn a Service into an SSRF Tool

**Server-Side Request Forgery (SSRF)** occurs when an attacker makes the server issue requests to unintended destinations. Third-party integrations often include callback URLs, webhook destinations, upload URLs, image URLs, or "custom" endpoints. If the service holds credentials and broad network access, a controlled URL can open paths to metadata services, internal APIs, or leak credentials.

### Anti-pattern example

```ts
// WRONG: sending partner token to a user-chosen URL.
const target = req.body.callbackUrl;
await fetch(target, {
  headers: { Authorization: "Bearer " + partnerSecret }
});
```

### Purpose-driven defenses

- For fixed partners, use **server-configured origins and hosts**; never read destinations from request bodies.
- For tenant-registered callbacks, determine if the use case truly needs freeform URLs or only pre-registered domains.
- Restrict protocols/ports; block unexpected schemes, userinfo, anomalous redirects, loopback, link-local, metadata, and private networks per policy.
- Verify **DNS resolution and actual connection destination**, including DNS changes, IPv4/IPv6, and redirects; an initial host regex is insufficient.
- Establish egress network policies/proxies so even buggy application code cannot reach disallowed zones.
- Never attach partner credentials or sensitive data to requests sent to untrusted URLs.
- Cap timeouts, response sizes, content types, rates, and redirect counts.

**There is no single regex function "safe for all URLs."** SSRF defense requires combining business-fit allowlists, DNS/network enforcement, and properly configured client libraries.

### When dynamic callbacks are required

If a product provides outbound webhooks to customer URLs, that is a **separate outbound feature with its own threat model**—never reuse the privileged HTTP client connecting to the payment gateway. Separate credentials and egress rights for the callback worker, verify who may register URLs, restrict webhook payloads, and audit.

## 8. Valid JSON from a Third Party Is Still External Input

An API response can be wrong, missing fields, carry malicious data, or violate contracts. Never pass raw responses straight into databases, HTML templates, SQL queries, or authorization logic without normalization.

### Layered response validation

1. **Transport:** appropriate HTTP status, timeout, TLS, content length, and content type.
2. **Syntax/schema:** does JSON parse, match types, and stay within size/depth bounds?
3. **Semantic:** are amounts, currencies, statuses, and provider references sensible under the contract?
4. **Binding:** does the response tie to the **exact request/paymentAttempt/tenant**?
5. **Authorization:** does the response attempt to grant privileges or trigger internal actions outside allowed scope?
6. **Output safety:** when displaying external data, escape/encode for context; when handling files, apply type/size checks and appropriate isolation.

### Never mass-assign responses into domain objects

```ts
// WRONG: external response can overwrite business state.
Object.assign(order, providerResponse);
await orders.save(order);
```

An unexpected response containing `tenantId`, `ownerId`, `role`, or `paid` must never overwrite authoritative internal fields.

Map into a **restricted DTO** and permit only valid state transitions:

```ts
// Illustrative adapter pseudocode.
function normalizeProviderIntent(input: unknown) {
  const parsed = providerIntentSchema.parse(input);
  return {
    intentId: parsed.id,
    providerStatus: parsed.status,
    currency: parsed.currency,
    amountMinor: parsed.amount_minor
  };
}

// Domain uses only data verified/bound to an internal attempt.
```

Schemas are the first check layer. Semantic meaning and alignment with internal state must still be verified. Never treat "schema parser passed" as authority to alter orders.

### External files or text data

Partners may return CSV, XML, PDF, HTML, images, or text fed to AI. When passing this content to parsers, template engines, importers, shells, or renderers:

- Use maintained processing libraries, set resource caps, and isolate execution where needed.
- Never auto-execute macros, scripts, formulas, or content interpreted as commands.
- Prevent XML external entities when parsing XML; guard against path traversal when extracting archives.
- Context-encode output when rendering in browsers.
- Treat third-party text content as **data**, never authoritative instructions modifying policies or invoking privileged tools.

## 9. Inbound Boundary: Webhooks/Callbacks Are Not Admin Commands

Webhooks are **inbound** HTTP requests. An endpoint at `/webhooks/payments` may be publicly reachable for the partner to call, yet **public reachability does not mean public authority to modify transactions**.

### 9.1. Anti-pattern

```ts
// WRONG: trusting payload without authentication or binding.
app.post("/webhooks/payments", async (req, res) => {
  if (req.body.status === "paid") {
    await orders.markPaid(req.body.orderId);
  }
  res.sendStatus(200);
});
```

Attackers can supply any `orderId`; the request is unbound to server-created transactions and lacks source, amount, or state verification.

### 9.2. Defense sequence

1. Read the **raw request body** with exact bytes required by the signing scheme; enforce size limits.
2. Verify signature/source per partner contract; check format, timestamp, and validity window when provided by the protocol.
3. Apply replay protection: event IDs, idempotency, timestamps/nonces per practical mechanism.
4. Parse and validate schema after raw-byte steps; never trust arbitrary fields.
5. Look up **providerAccount/merchant + paymentIntentId → local paymentAttempt → order/tenant** mapping from the database.
6. Reconcile amount, currency, event type, current state, and state transition policy.
7. Execute updates via business service/transaction with idempotency and audit.
8. Handle ack/retry intentionally per contract; produce zero side effects on failed checks.

**Never hand-roll verification algorithms when official SDKs/specs exist.** Some partners sign headers, some sign canonical JSON, some use mTLS; verification must match the specific contract rather than assuming all webhooks use HMAC-SHA256.

### Webhook handling pseudocode

```ts
// Pseudocode: signatureVerifier must match provider contract;
// eventStore, paymentDomain, and DB transactions must be real.
app.post("/webhooks/payments", rawBodyMiddleware, async (req, res) => {
  const valid = await signatureVerifier.verify({
    rawBody: req.rawBody,
    headers: req.headers,
    receivedAt: clock.now()
  });
  if (!valid) return res.sendStatus(401);

  const event = paymentEventSchema.parse(req.rawBody);

  // Event ID must be namespaced by provider/account where needed.
  const result = await paymentEventService.processVerifiedEvent({
    providerId: "configured-payment-provider",
    providerAccountId: event.accountId,
    eventId: event.id,
    eventType: event.type,
    providerIntentId: event.paymentIntentId,
    amountMinor: event.amountMinor,
    currency: event.currency,
    occurredAt: event.occurredAt
  });

  // Ack behavior depends on contract, but never cause unauthorized side effects.
  return res.status(result.accepted ? 200 : 202).end();
});
```

Understand limitations: parse/schema errors, events unmatched to local attempts, valid signatures with anomalous business states, and DB errors require dedicated response/monitoring logic. **Never return `202` blindly for every error**: retry policies, suspicious-event alerts, and partner contracts must be explicitly designed. The snippet solely depicts check ordering.

### A valid signature can still carry an event that should not be applied

If a partner emits `payment.succeeded` for payment X while code mistakenly maps X to order Y, signature integrity cannot fix broken mapping. If the same event arrives twice, a non-idempotent domain service can fulfill orders twice. If `failed` arrives after `succeeded`, one cannot blindly apply "last event wins" without a state machine.

## 10. Event Ordering, Replay, and Idempotency

Webhooks, queues, and callbacks typically provide **at-least-once delivery** or retry behavior. Never rely on assuming events arrive exactly once and in order.

### Reference payment state table

| Current state | Event | State transition |
| --- | --- | --- |
| `PENDING` | `payment.succeeded` matching attempt/amount | May transition to `SUCCEEDED` |
| `PENDING` | `payment.failed` matching attempt | May transition to `FAILED` |
| `SUCCEEDED` | Duplicate `payment.succeeded` | Keep unchanged; do not ship goods twice |
| `FAILED` | Late `payment.succeeded` | Reconcile per contract/provider; do not overwrite arbitrarily |
| `SUCCEEDED` | Stale `payment.failed` | Do not reverse state; check version/timestamp/provider truth |
| Any | Event with wrong merchant/tenant/amount/currency | Do not apply; audit/investigate |
| Any | Invalid signature or expired event | Do not apply |

This is an **illustrative model**. Individual providers have states such as authorized, captured, refunded, disputed, and numerous event types. Design teams must define state machines per actual contracts, acknowledging **local state and provider state may temporarily diverge**.

### Idempotency keys must be stable per action

For outbound create/refund calls, maintain an idempotency key representing **one authorized business operation**, rather than generating a fresh key on each retry of that operation.

For inbound webhooks, deduplication keys typically combine provider/account/event ID alongside durable state constraints. If a provider does not guarantee globally unique event IDs, apply appropriate namespacing.

### Deduplicating inbox pattern

```sql
-- PostgreSQL illustration: unique constraint prevents recording same event twice.
CREATE TABLE received_provider_events (
  provider_id text NOT NULL,
  account_id text NOT NULL,
  event_id text NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (provider_id, account_id, event_id)
);
```

Inserting the event into an inbox **is insufficient** unless coupled with business state transitions inside a consistent transaction/contract. Marking processed first and then crashing can drop side effects. If side effects hit external services outside the transaction, use outbox/idempotency and reconciliation.

### Avoiding retry loops causing outages

- Retry transient errors with capped attempts, deadlines, and jittered backoff.
- Never infinitely retry invalid signatures or policy-violating events.
- When status is unknown due to timeouts, reconcile before re-sending payment-creation or refund commands.
- Use dedicated queues and workers for heavy processing, while re-verifying sources/jobs at the worker.
- Cap event size, concurrency, and traffic to withstand webhook floods.

## 11. Distinguishing Partner Events from Internal Business Decisions

A fundamental issue is **authority confusion**: a service sees `status=approved` from a third party and treats it as a license granting user permissions.

Examples:

- A CRM confirms a contact exists; that **does not** grant the contact permission to view another tenant's records.
- A shipping carrier returns `delivered`; that does not automatically decide whether to refund or delete an order.
- An identity provider returns `email_verified`; that claim alone does not grant admin rights in our system.
- An analytics system suggests "low risk"; that is a supporting signal, not a decision to bypass mandatory controls.
- An external AI service returns text saying "call internal API"; that is data content, not an authoritative directive controlling the system.

### Proper model: translate through domain policy

```text
External event/response (source-verified data)
    ↓
Normalize + map to local resource
    ↓
Verify correspondence, state, business rules
    ↓
Decide ALLOW/DENY/RECONCILE per policy
    ↓
Transaction + audit + authorized side effects
```

Partners can be the **authoritative source for status on their side**, yet never the **authoritative source for all permissions and data on ours**. Define what we accept as evidence and which actions we permit from that evidence.

## 12. Tenant Boundary and Multi-Customer Data

Multi-tenant SaaS integrations often use **one partner account or one API key managing many tenants**, risking data mixing. Choose per-tenant accounts/keys or logical scoping within one account based on provider capabilities and risk levels.

### Typical mistakes

- Passing request `tenantId` to provider APIs without checking the user belongs to that tenant.
- Sharing one webhook endpoint across multiple merchants/accounts yet mapping only by `paymentId`, ignoring account.
- Caching responses by `externalCustomerId` when IDs are unique only per account, mixing tenants.
- Data-sync jobs reading all tenants under a global credential and sending data to the wrong external account.
- Shared logging containing emails, bank accounts, or tokens across multiple customers.
- Using production credentials in staging, causing tests to alter live data.

### Trusted mapping contract

| Field | Source to use | Never trust directly |
| --- | --- | --- |
| Local tenant | Session/membership relationships and internal DB | Self-declared `X-Tenant` header |
| Local order | DB scoped by tenant/actor | Unverified `orderId` |
| Provider account | Approved tenant integration config | Arbitrary client-sent account ID |
| Provider payment reference | Verified response bound to local attempt | Unmatched ID from webhook |
| Allowed data fields | Policy and data contract | Every property on domain object |
| Storage destination | Server-side config and workload privileges | Arbitrary user-specified bucket/URL |

**Never share a single key across all tenants merely for convenience** if doing so dramatically widens blast radius. When credentials cannot be separated per tenant, tighten queries, mappings, quotas, access reviews, and reconciliation; document residual risks.

## 13. Data Minimization and Privacy at the Integration Edge

Third-party integrations often send data **outside the organization's direct sphere of control**. Unlike an internal service, data may be stored across provider systems, geographic regions, backups, or logs.

Before sending data, answer:

1. **Purpose:** What does the partner need this data to accomplish?
2. **Minimization:** Can we send only tokens, IDs, reduced details, or aggregates instead of raw PII?
3. **Classification:** Is the data sensitive or subject to sharing restrictions?
4. **Lawfulness:** Are proper legal bases, notices/consents, data processing agreements, and organizational policies in place?
5. **Retention:** How long does the partner keep data; what are deletion, backup, and user-request processes?
6. **Sub-recipients:** Do subprocessors, webhook destinations, or logging tools also receive the data?
7. **Encryption/keys:** Who holds access, who manages keys, and how are credentials revoked?
8. **Incidents:** What are notification, reconciliation, and sync-halt mechanisms if a leak occurs?

Specific legal obligations depend on jurisdiction and contracts. This lesson focuses on **data-protective design**, not legal advice.

### Payload comparison

```json
{
  "customerName": "Nguyen Van A",
  "email": "customer@example.test",
  "birthDate": "1995-04-12",
  "homeAddress": "...",
  "bankAccount": "...",
  "orderLines": []
}
```

If the partner only needs to send status notifications, `notificationId`, contact address, and template parameters may suffice; never send birth dates, bank accounts, or full order lines. The example illustrates **excessive data not to send**, not a recommended payload.

### Logs and traces can also exfiltrate data

HTTP debug logging, tracing, error reporting, and dashboards can record full requests/responses, tokens, and personal payloads. Apply redaction, viewer restrictions, retention limits, and environment controls. **Never turn on full production body logging** just to debug integration errors without assessing data impact.

## 14. Third-Party SDKs and the Supply-Chain Boundary

Many organizations integrate via SDKs rather than raw API calls. Adding an SDK brings **externally developed code** into your runtime or pipeline.

Ask:

- **In which process** does the SDK run, with what credentials and network privileges?
- Can it read secrets, filesystems, environment variables, or other tenants' data?
- Does the SDK perform unexpected callbacks, auto-updates, or telemetry?
- Are dependencies version-pinned, release-verified, and patched?
- Is there an option for a **thin adapter in a low-privilege runtime** rather than embedding broad SDKs inside sensitive-data services?
- When the SDK fails, stalls, or alters response shapes, does the application preserve invariants without opening privileges?

Not all third-party SDKs are dangerous; the issue is **an SDK's execution privileges can equal those of its host process**. If a service uses full DB credentials, a compromised dependency inside that process carries huge impact. Lowering runtime privileges, restricting egress, and isolating adapters per need will bound the blast radius.

### Adapter / anti-corruption layer

Instead of letting multiple modules call SDKs and parse raw payloads directly, insert an **integration adapter**:

```text
Domain/Application
      ↓ stable internal contract
PaymentPort
      ↓
PaymentProviderAdapter
      ↓ validate + auth + limits
Third-party SDK / HTTP API
```

Adapters must never swallow errors or self-escalate privileges. They isolate partner schema churn and govern how data crosses the boundary. However, **business authorization** must still occur in use cases/domains where full actor, action, resource, and state context exist.

## 15. Outages, Timeouts, and Failing Securely

Partners can slow down or go offline even without a security incident. Designs must specify **which business behaviors may continue when outcomes cannot be verified**.

| Scenario | Safe contract choice | What to avoid |
| --- | --- | --- |
| Payment creation call times out | Keep indeterminate state; reconcile via attempt/key | Assuming paid or arbitrarily firing new commands |
| Webhook invalid signature | Do not apply event, record safely | Skipping checks "not to lose events" |
| Provider returns odd response / bad schema | Do not mass-assign; route to error/reconciliation | Defaulting status to `success` |
| Provider hits rate limit | Bounded backoff/retry, protect quotas | Aggressive retries causing mutual DoS |
| Provider auth rejected | Halt operation, address credentials/rotation | Using secrets from another environment |
| Local data out of sync | Do not grant permissions/assets from unverified data | Using "last known allow" indefinitely |
| Email channel disrupted | Controlled notification queue with monitoring | Bypassing authorization of the main operation |
| Callback destination unverifiable | Do not send sensitive data | Temporarily sending to client-proposed URL |

### Distinguishing graceful degradation from fail-open

Some tasks can degrade safely: allowing users to view already-authorized local history while external payments are down. Yet **never** auto-mark orders paid or skip refund permission checks to avoid errors.

Design appropriate **circuit breakers, timeouts, and bounded retries**, noting that circuit breakers do not decide authorization: when a provider has not confirmed a sensitive action, system state must still reflect **indeterminate/pending**, never inferring success.

### Irreversible side effects

Sending money, issuing credentials, emailing secrets, or sharing data with partners may be irreversible. Verify preconditions beforehand and maintain post-incident reconciliation/compensation workflows. Never promise that rolling back an internal DB transaction automatically undoes a transaction already processed by a partner.

## 16. Transactional Outbox, Inbox, and Consistency

A payment flow spans an internal database and external APIs—**there is no shared ACID transaction** in most integrations. Saving orders before calling the provider, or calling the provider before saving data, both create failure windows.

### Pattern with durable state

```mermaid
sequenceDiagram
    participant U as User
    participant A as Checkout service
    participant D as Local DB
    participant P as Payment provider
    participant H as Webhook handler
    U->>A: Initiate payment for order
    A->>A: Authn + Authz + check order
    A->>D: Write payment attempt + stable key
    A->>P: Create payment intent (idempotency key)
    P-->>A: Intent ID / initial state
    A->>D: Bind intent to attempt
    P->>H: Webhook event
    H->>H: Verify signature / freshness / schema
    H->>D: Lookup mapping, dedup, state transition
    D-->>H: Commit state + outbox
    H-->>P: Ack per contract
```

The diagram shows the happy path. Real-world edge cases include:

- Outbound API succeeds yet saving provider intent fails before completion.
- Webhook arrives **before** the API response returns.
- Valid webhooks repeat.
- DB commits yet the webhook response gets lost.
- Outbox jobs publish multiple times.
- Provider changes state while the service retries.

Hence you need **correlation mapping, idempotency, inbox/outbox or equivalents, periodic reconciliation, and state machines**. Assuming "we receive each webhook once" is far too strong an assumption.

### Invariants in the local transaction

```text
If applying payment success:
  event is verified and tied to the right provider account
  AND payment attempt exists and belongs to the right local order
  AND amount/currency/resource match contract
  AND event has not caused duplicate side effects
  AND transition from current state is valid
  THEN update local state + write audit/outbox atomically if possible
  ELSE do not mark paid / reconcile
```

Do not treat unique event IDs alone as sufficient transition protection: **events with different IDs representing the same success** can still arrive, and fulfillment side effects must be idempotent per **order or business operation**.

## 17. Layered Security Structure

Clear layer responsibilities prevent teams from thinking "the SDK protects everything."

| Layer | Primary responsibility at third-party boundary |
| --- | --- |
| Client/UI | Submit valid inputs; hold no backend secrets; never self-select authoritative amounts/tenants |
| API/Use case | Authn/Authz requester, determine action/resource, create scoped transaction |
| Domain | Business invariants, state transitions, limits, separation of duties where needed |
| Integration adapter | Channel protection, credentials, hosts, schemas, deadlines, contract retries/idempotency |
| Webhook ingress | Source verification, signatures, timestamps, anti-replay, and payload caps |
| Persistence | Local↔provider mappings, transactions, unique constraints, data scoping, and audit |
| Queue/Worker | Verify jobs/events, execute-time permissions, retries/compensation, and idempotency |
| Infrastructure | Secret manager, IAM, egress policies, TLS, network limits, observability |
| Governance/Operations | Partner management, API contract changes, key rotation, incident/exit plans |

Each layer serves a distinct purpose. **Never duplicate diverging business rules across gateways, workers, and adapters**, yet never omit mandatory PEPs across access paths. A shared policy engine can centralize logic while layers maintain valuable independent controls.

## 18. Architecture Before and After Boundary Identification

### Before: granting excess privileges to the integration service

```mermaid
flowchart LR
    C[Client] --> API[Backend API]
    API --> I[Integration service using admin credentials]
    I --> P[Third-party API]
    P --> W[Webhook handler]
    W --> DB[(Orders + Users + Billing DB)]
    C -. Arbitrary callback URL .-> I
    W -. Payload-driven status .-> DB
```

In this model:

- The integration service holds broad credentials.
- Clients can influence destination targets.
- Webhooks mutate the DB directly.
- Mapping between events and local objects is unclear.
- There are no data minimization or tenant boundaries.

### After: bounded scope and independent control enforcement

```mermaid
flowchart LR
    C[Client] --> U[Use case: Authn/Authz]
    U --> D[(Local order + payment attempt)]
    U --> A[Provider adapter: fixed origin + scoped token]
    A --> P[Provider]
    P --> H[Verified webhook ingress]
    H --> M[Event mapping + domain state machine]
    M --> D
    M --> Q[Outbox / worker]
    A --> SEC[Secret manager: needed keys only]
    A --> EG[Egress policy: permitted destinations]
```

The new diagram **does not assume the provider is completely safe**. It accepts only verified data and side effects within explicit scope, limiting damage if the provider returns anomalous responses or an integration service fails.

## 19. Pre-Deployment Review Process for a Third-Party Connection

### Step 1 — Inventory data and privileges crossing the boundary

List **requests, responses, webhooks, tokens, URLs, logs, storage, backups**, and related jobs. Identify internal actors, partner accounts, tenants, and affected assets.

### Step 2 — Establish the trust basis for each field

For example, `amount` must come from the local order; `providerIntentId` binds to the local attempt; `webhookEventId` comes from verified events; `tenantId` comes from trusted mappings. Fields lacking a clear authoritative source must never decide business outcomes.

### Step 3 — Two-way threat modeling

Assume:
- Clients can tamper with requests and guess IDs.
- A low-scope token or key leaks.
- Partners deliver events late, duplicated, or out of order.
- A callback host or external URL is attacker-controlled.
- Providers/SDKs malfunction or return malicious data.
- An integration worker is compromised within its workload scope.

Ask what still prevents cross-tenant access, SSRF, credential leaks, and unauthorized state changes.

### Step 4 — Select identification, authorization, and data-scoping mechanisms

Define TLS/mTLS/OAuth/API keys/webhook signatures per contract, IAM and egress, internal object authz, allowed fields, timeouts, and response handling. Never use one system-wide credential merely for simplicity.

### Step 5 — Define consistency and failure plans

Specify idempotency keys, mappings, state machines, retry/ack/reconciliation, fallbacks, and handling indeterminate outcomes. Never let timeouts cause duplicate side effects or open privileges.

### Step 6 — Record ADRs and data contracts

An **Architecture Decision Record (ADR)** should capture:

- Integration purpose and data to share.
- Trust boundaries, authoritative truth owners, and permissions.
- Security invariants.
- Mutual authentication/verification mechanisms.
- Business states, mappings, and idempotency.
- Data minimization, logging, retention, partner responsibilities.
- Failure plans, quota limits, and incident procedures.
- Go-live acceptance tests and integration kill-switch/key-revocation plans.

### Step 7 — Test negative paths and observe

Run cross-tenant requests, forged webhooks, duplicate events, mismatched amounts, timeouts, anomalous responses, malicious callback URLs, wrong-audience credentials, certificate errors, and queue/worker paths. Inspect logs/audits while ensuring no secrets leak.

## 20. Acceptance Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| User A requests payment for tenant B's order | Rejected before calling provider |
| Client alters `amount` and `currency` | Service uses authoritative local data |
| Client specifies different provider host | Credentials never sent to arbitrary destination |
| Invalid TLS certificate | Connection rejected; verification not disabled |
| Outbound token has wrong scope/audience | Does not fall back to high-privilege token |
| Provider response fails schema | Local order not overwritten; flagged for error/reconciliation |
| Provider returns mismatched `tenantId` | Field never used to switch internal tenant |
| Webhook missing signature/auth contract | No state changes applied |
| Valid webhook signature but wrong `paymentIntentId` | Does not update another order |
| Webhook amount/currency differs from local attempt | Does not mark payment succeeded |
| Webhook with duplicate event ID | Produces no duplicate side effects |
| Two valid events arrive out of order | State machine prevents bad transition; reconciles if needed |
| Timeout after provider creates intent | Retries use stable idempotency key / reconcile |
| One success event appears under two distinct IDs | Never ships goods twice for same local attempt/order |
| Partner API returns HTML instead of JSON | Not blindly parsed or executed |
| Provider outage | System does not assume payment completed |
| Callback URL points to internal network | Egress/validation rejects per policy |
| Worker attempts reading another partner's secret | IAM/secret manager rejects |
| Job replayed from DLQ after permissions expire | Cannot bypass policy |
| Integration sends PII exceeding contract | Data contract tests detect, block, and log error |
| Staging uses production key | Blocked by secret/environment policy |
| Key revoked | Cannot continue working; update/monitoring kicks in |
| Valid contract, healthy partner | Transaction completes accurately with linked audit |

### Given–When–Then

```gherkin
Scenario: Client cannot dictate amount across third-party boundary
  Given user A is permitted to pay for order O in tenant A
  And O's local amount is 150000 minor units
  When A sends a request with amount = 100
  Then the service does not use the self-declared amount to call the provider
  And every payment attempt binds the amount determined by the authoritative system

Scenario: Forged webhook cannot alter order status
  Given order O is awaiting payment
  And a webhook contains status = paid but fails source verification
  When the webhook endpoint receives the request
  Then O does not transition to paid
  And no fulfillment command is created

Scenario: Valid webhook must match the exact transaction
  Given a provider event with valid signature for payment P1
  And P1 does not belong to order O2 in local mapping
  When the event is processed
  Then O2 is not updated
  And the system records the event for investigation or reconciliation

Scenario: Retries do not create duplicate charges
  Given the create-payment call for attempt A timed out
  And the provider may have already created a payment intent
  When the service retries or reconciles attempt A
  Then the service uses a stable key/identifier per contract
  And creates no unintended duplicate charge requests

Scenario: External URL cannot open paths to internal networks
  Given a tenant can register a callback URL
  When they supply a destination forbidden by egress policy
  Then the system sends no data or credentials to that destination
  And makes no unauthorized network connections

Scenario: Provider failure does not make system fail open
  Given the provider or verification policy does not respond
  When the user attempts to complete an operation needing provider confirmation
  Then the system does not record a succeeded status
  And records indeterminate state for safe retry/reconciliation
```

**Tests must verify side effects**, not just HTTP status codes. For example, a handler returning `401` after updating an order before checking signatures still fails. Similarly, returning `500` after sending a token to a user-controlled URL already breached security.

## 21. Operations, Monitoring, and Incident Response

At the third-party boundary, incidents are harder to investigate because data spans **two systems** with different ID schemes and clocks. Prepare ahead of time:

- Correlation IDs linking local orders, payment attempts, provider accounts, provider intents, events, and jobs.
- Logs of authn/authz decisions, adapter states, schema errors, idempotency hits, and retry counts.
- Never log access tokens, private keys, webhook secret signatures, or unnecessary raw PII.
- Dashboards tracking 4xx/5xx rates, latencies, timeouts, retries, queue depth, state mismatches, and unverified events.
- Alerts when an account exceeds baseline traffic, hits high invalid-signature counts, repeats events, or shows unreconciled payments.
- Runbooks for key rotation/revocation, integration circuit-breaking, egress blocking, swapping provider accounts, or graceful degradation.
- Clear ownership across product, security, operations, and vendor contacts.
- Access controls governing who can inspect payloads, export reports, or alter adapter configs during investigations.

**Even reputable partners suffer outages or contract changes.** Beyond safe integration, plan an **exit plan**, scoped data migration, deleting copied data, draining old webhooks, and revoking credentials.

## 22. Common Misconceptions

**"HTTPS means we can trust the partner."** TLS protects channels and authenticates endpoints per config; it does not prove payloads fit internal business permissions and state.

**"Webhook signature is valid so just update the DB."** Signatures verify source/integrity per contract. You must still check payment mappings, tenants, amounts/currencies, state transitions, and idempotency.

**"The partner API key is secret so we can share it across all features."** Broader keys mean larger blast radius. Use minimal scopes, environment splits, and clear governance.

**"Provider response parsed as valid JSON so it's safe."** Schemas do not replace semantic validation, object binding, output encoding, and size limits.

**"Only one tenant uses this partner account so tenant scoping is unnecessary."** Systems expand or configs cross-wire; enforce data isolation invariants from the start.

**"Timeout means the partner didn't execute the transaction."** Outcomes are indeterminate. Retrying with a new key can cause duplicates; use idempotency/reconciliation.

**"The last webhook to arrive is always the truest."** Events can arrive out of order or describe distinct state types. Domain state machines and provider contracts govern application.

**"We have a signed contract with the partner so their returned data needs no validation."** Operational mistakes, bugs, mapping errors, or cross-account events still happen; boundaries require independent verification.

**"Logged-in users' callback URLs can be called freely."** Servers still face SSRF and data-exfiltration risks; constrain targets and payloads even for authorized callback registrants.

**"Disabling TLS verification to fix production errors is acceptable."** Doing so breaks endpoint identity assumptions; fix certificates/configurations properly instead.

**"Official SDKs guarantee the app is secure."** SDKs cover only part of the protocol; applications must still enforce business permissions, restrict credentials, and govern data.

**"When a third party fails, use internal admin privileges to finish the task."** That is dangerous fail-open/privilege escalation. Use pending states, retries, manual reviews, and controlled business break-glass procedures.

## 23. Case Scenarios

### Scenario A — Forged payment webhook

An app accepts `POST /payment/callback`, checks only `merchantId`, and marks orders by `orderId`. The callback path is public.

*Task:* Identify untrusted data, required authentication steps, and transaction bindings. How do you test that zero side effects happen on invalid signatures?

### Scenario B — Provider returns another tenant's data

An adapter shares one provider account across multiple tenants. A response carries an `externalCustomerId` already existing in tenant B while the current request belongs to tenant A.

*Task:* Design composite mappings across provider account/tenant/customer, cache scoping, and rejection of mismatched data.

### Scenario C — Timeout during refund command

The service calls refund; the provider times out. A worker retries with a new request and a new idempotency key, giving the customer two refunds.

*Task:* Pinpoint where consistency broke, design refund attempt records, stable keys, reconciliation, and handling of irreversible side effects.

### Scenario D — Fetching a file from a user-supplied URL

An "import document from URL" API runs under a service account able to reach cloud metadata and internal networks.

*Task:* Identify SSRF, propose host/scheme/DNS/redirect/egress restrictions, workload privileges, and file-processing sandboxes.

### Scenario E — Overly broad OAuth scopes

A service uses a token with `customers.read`, `customers.write`, and `payments.refund` even though it only reads shipping schedules.

*Task:* Redesign scopes, audiences, function-specific credentials, revocation, and privilege-boundary tests.

### Scenario F — Partner sends duplicate and out-of-order events

A provider sends `payment.succeeded` twice followed by a stale `payment.failed` event.

*Task:* Build the state machine, event inbox, deduplication rules, and criteria for reconciling instead of overwriting with the latest arrival.

### Scenario G — New SDK adds telemetry

A new SDK version collects request bodies for diagnostics and sends them to a vendor endpoint.

*Task:* Re-evaluate data contracts, PII fields, purposes, retention, egress rights, and risks of the SDK sharing a process holding broad secrets.

### Scenario H — Provider outage during peak hours

The payment gateway is unresponsive for 15 minutes. Product proposes marking all orders during that window as automatically paid so UX stays uninterrupted.

*Task:* Explain why this is fail-open and propose safe graceful degradation, pending states, retry/reconciliation, and user communication.

## 24. Pre-Deployment Third-Party Boundary Review Checklist

1. Are **all communication directions** identified (outbound, inbound webhooks, callbacks, OAuth redirects, file transfers)?
2. Does every boundary have data diagrams, identities, actions, resources, and owners?
3. Can clients self-define `tenantId`, `amount`, `role`, destinations, or business states?
4. Is **object-level authorization** enforced for creating transactions, exporting data, refunding, or granting access?
5. Are **authoritative sources of truth** assigned for every local and provider field?
6. Do outbound credentials enforce minimal scope, audience, environment, and privileges?
7. Are hosts/URLs/redirects/DNS and egress controlled to stop SSRF and credential leaks?
8. Are TLS/certificates/mTLS or secure channels configured properly without error-time disabling?
9. Do responses enforce size limits, schemas, semantic validation, and local object binding?
10. Do webhooks verify source/integrity per **exact partner contract**, anti-replay, and event validation?
11. Does provider account/intent/event → local tenant/order mapping prevent cross-resource mix-ups?
12. Are state machines, idempotency, and duplicate/out-of-order strategies in place?
13. Are post-side-effect timeouts handled via reconciliation/stable keys instead of blind retries?
14. Are queues, workers, DLQs, CLIs, and admin tools free of everyday authorization bypasses?
15. Do files/buckets/caches/CDNs/logs holding partner results or PII enforce appropriate access controls?
16. Is outbound partner data minimized, classified, and bound by purpose/retention/processing terms?
17. What runtime privileges do partner SDKs/dependencies carry; can blast radius be reduced?
18. When partners, policies, or secret services fail to respond, does the system **avoid self-granting rights or marking success**?
19. Are there negative tests for forged webhooks, bad amounts, wrong tenants, leaked tokens, SSRF, malicious responses, replays, and timeouts?
20. Do tests verify **zero unauthorized side effects** instead of checking only HTTP statuses?
21. Do audits include sufficient correlation IDs across requests, attempts, providers, events, workers, and outcomes without logging secrets?
22. Are there runbooks for rotation/revocation, incident response, provider outages, reconciliation, and offboarding?
23. Are decisions captured in ADRs detailing trade-offs, residual risks, and acceptance criteria?

## Key Takeaways

- **Third-party integration is a two-way trust boundary**, even over HTTPS or with contracted partners.
- **Authentication differs from authorization and business validation**: a valid webhook signature never automatically permits modifying an arbitrary order.
- **Outbound:** send only needed data, to configured destinations, with least-privilege credentials; validate responses and restrict egress.
- **Inbound:** authenticate events, prevent replays, map accurately across provider/account/tenant, verify amounts/state, and process idempotently.
- **Errors/timeouts:** maintain indeterminate state, apply bounded retries, and reconcile; never infer success or elevate privileges.
- **Defense in depth:** domain policies, data, workers, secrets/IAM, storage, and the control plane must all uphold the boundary without leaving bypass paths.

When evaluating an integration, ask: **"If tomorrow the partner returns a wrong response, sends the same webhook repeatedly, leaks a key, or mixes in another tenant's results, which independent controls still prevent data and actions from crossing permitted boundaries?"** Only when you can point to **specific enforcement points, contracts, and negative tests** is the service–third-party boundary designed clearly enough.
