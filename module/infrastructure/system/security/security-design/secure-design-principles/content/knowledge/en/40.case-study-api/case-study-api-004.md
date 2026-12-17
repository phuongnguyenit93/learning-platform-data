# Validation at the Boundary — Secure API Design Case Study

## 1. Learning Objectives: Why Validate Right at the Boundary?

An API does not merely turn JSON into objects. It receives data from a subject at a different trust level, interprets that data as **business commands**, and then exercises the server's own privileges to query databases, transfer funds, write files, invoke downstream services, or export data. **Validation at the boundary** is the set of input and context verification steps executed **before data is used to make decisions or produce side effects**, coupled with subsequent checks across internal boundaries.

For example, `POST /v1/invoices/{invoiceId}/refunds` accepts `amount`, `currency`, and `reason`. A syntactically valid JSON request can still:

- Carry an `invoiceId` belonging to another tenant.
- Supply an amount exceeding the refundable balance.
- Inject `approved=true` or `operatorRole=admin`.
- Contain type-valid strings with invalid encoding, length, or domain values.
- Replay multiple times after timeouts to issue duplicate refunds.
- Point to an internal callback URL to make the server call unauthorized resources.

Relying solely on `JSON.parse()` or schema checks ensuring "every field has the right type" can still fail on **authorization, business integrity, and trust-boundary enforcement**.

This lesson belongs to the **API Case Study** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. The module's scope covers applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identifying trust boundaries, minimizing attack surface, and evaluating architectural decisions before implementation.

After this lesson, learners can:

1. Identify trust boundaries as requests flow from clients to gateways, domain services, databases, queues, and partners.
2. Distinguish **transport/parsing, structural validation, semantic validation, business invariants, authentication, and authorization**.
3. Design **allowlist** schemas, size limits, type/Unicode/canonicalization handling, and safe responses.
4. Prevent **mass assignment, BOLA/IDOR, confused deputy, injection, SSRF, replay, and TOCTOU** with controls at the proper layer.
5. Build a refund endpoint with sound check ordering, idempotency, transactions, and non-fail-open error handling.
6. Write negative tests, property tests, and fault injection proving zero unauthorized side effects.

**Core thesis:** Validation is a chain of **verification grounded in source trustworthiness and intended effects**, not a type-checking function placed at the top of a controller followed by blindly trusting the resulting object.

## 2. Running Case Study: Refund API for a Multi-Tenant Platform

Consider a multi-tenant SaaS managing invoices and payments for businesses. Users are tenant finance staff; some are permitted to request refunds, while only authorized approvers may refund above a risk threshold. The Payment Service calls an external payment provider and emits events for the ledger.

**API to design:**

```http
POST /v1/invoices/inv_123/refunds HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: <opaque-key>

{
  "amount_minor": 250000,
  "currency": "VND",
  "reason_code": "CUSTOMER_REQUEST",
  "note": "Partial refund per customer request"
}
```

In this example, `amount_minor` is an integer representing the smallest currency unit under the system's currency contract; for VND, assume the convention is 1 unit = 1 dong. This is a **convention of the illustrative API**, not a claim that all currencies share the same decimal precision. Conversions must rely on trusted currency metadata.

A valid request must **simultaneously** satisfy:

- The caller is authenticated; the token has valid issuer, audience, expiry, and design bindings.
- The principal holds `refund.request` permission on an invoice **belonging to an authorized tenant**.
- The invoice exists and has an eligible payment; amount/currency/recipient match server-side data sources.
- Refund amount does not exceed remaining refundable balance or applicable approval thresholds.
- The request contains only caller-controllable fields; `status`, `tenant_id`, `approved_by`, and `payment_account` must be server-determined.
- The idempotency key is bound to principal/tenant/intent; repeated requests never issue two refunds.
- The payment provider is called over a path with restricted identity and credentials; responses are not trusted unconditionally.

### 2.1. Architecture and Boundary Diagram

```mermaid
flowchart LR
  C["Browser/mobile/partner client"] -->|B1: HTTP + token + JSON| G["API Gateway"]
  G -->|B2: verified identity + request| A["Invoice API"]
  A -->|B3: resource + action| P["Policy / authorization"]
  A -->|B4: scoped query + transaction| DB[("Invoice / refund DB")]
  A -->|B5: business intent| Q["Durable queue / outbox"]
  Q -->|B6: message| W["Refund worker"]
  W -->|B7: provider request| X["Payment provider"]
  X -->|B8: authenticated callback| H["Webhook ingress"]
  H --> DB
  W --> DB
```

| Boundary | What Can the Sender Control? | What Must the Receiver Verify? |
| --- | --- | --- |
| **B1** Client → Gateway | Method, path, headers, body, send rate | Protocol, size limits, authn, rate limits |
| **B2** Gateway → API | Proxied request and context | Workload/identity provenance, schema, input ambiguity |
| **B3** API → authorization | Actor, action, resource/context | Ownership, tenant, scope, policy version/freshness |
| **B4** API → database | Queries, identifiers, state transitions | Parameter binding, row scope, constraints, concurrency |
| **B5** API → outbox/queue | Intent and async metadata | Source of truth, integrity, schema/version, expiry |
| **B6** Queue → worker | Possibly duplicate, delayed, or out-of-order messages | Identity, state, idempotency, authorization at side effect |
| **B7** Worker → provider | Amount, recipient, credentials, timeouts | Binding to approved intent, endpoint/credentials, response |
| **B8** Provider → webhook | Headers, payload, event ID, outcome | Authenticity, freshness/replay, resource/amount, state transition |

**Key point:** passing through the Gateway does not make all fields at B2 trustworthy. The Gateway may verify identity, but the API must check **each resource**, the queue worker must verify **business intent**, and the webhook must verify **callback authenticity** independently.

## 3. Data Model: Untrusted Inputs and Authoritative Sources

Design begins by **classifying the provenance of each field**, not by deserializing everything straight into database entities.

| Attribute | Authoritative Source | Accepted from Client? | Control |
| --- | --- | --- | --- |
| `invoice_id` | Client-selected path, but permission is server-determined | Yes, as **identifier** only | Validate format, look up scoped invoice, authz |
| `amount_minor` | Client-proposed; capped by invoice/payment ledger | Yes | Integer, positive, bounded, remaining refundable |
| `currency` | Original payment's currency on server | Optionally to cross-check | Enum/format and equality with trusted source |
| `reason_code` | Public domain enum | Yes | Value allowlist, state-dependent rules |
| `note` | User display text | Yes | Type, length, Unicode, context-appropriate output handling |
| `tenant_id` | Identity, membership, and resource metadata | **No** | Never read from raw header/body to grant permissions |
| `approved_by` | Server-side approval workflow | **No** | Server-owned; policy and audit |
| `refund_status` | State machine and provider evidence | **No** | Conditional transition, no mass assignment |
| `payment_recipient` | Verified original payment intent | **No** | Disallow changing via refund request |
| `Idempotency-Key` | Client-generated intent ID; server binds scope | Yes | Syntax/length/entropy contract, uniqueness, payload binding |

Each field can be type-valid yet invalid in **authorization, semantics, or timing**. For instance, `amount_minor=250000` is a positive integer, yet the invoice has only `100000` remaining refundable; the schema must accept the type, while domain validation must **reject the operation**.

### 3.1. Layering Verification Levels

1. **Transport/protocol validation:** TLS, HTTP framing, content type, body size, timeouts, encoding.
2. **Parsing/canonical representation:** valid JSON syntax; consistent handling of duplicate keys, Unicode, and large numbers.
3. **Structural/schema validation:** exact object fields, types, length limits, patterns, and enums.
4. **Semantic validation:** cross-field relationships, currency, totals, dates/times, comparisons against known data.
5. **Authentication and context verification:** verified principal and workload identity.
6. **Authorization and business invariants:** actor–action–resource–tenant, state, quotas, approvals, concurrency.
7. **Sink-specific protection:** parameterized queries, object storage ACLs, SSRF egress policies, output encoding.
8. **Postcondition and audit:** zero side effects outside intent; state and decisions recorded safely.

These are **complementary** layers, not a rigid ordering mandate across every framework. For example, body-size limits must apply **before parsing**, while querying the invoice can serve authorization and semantic validation within the same transaction or a suitably designed workflow.

## 4. Controls at HTTP Ingress: Protecting Parsers and Resources

Before reading a JSON body, the system must establish barriers:

- Accept only supported methods, routes, and media types; reject invalid `Content-Type` when the contract requires JSON.
- Limit body size, header count, JSON nesting depth, collection element counts, read timeouts, and in-flight requests.
- Do not rely solely on client-declared `Content-Length`; configure proxies/servers to prevent ambiguous framing and inconsistent parsing.
- Enforce rate limits/quotas aligned to users, tenants, workloads, and resources; IP alone may not represent the caller behind NAT/proxies.
- Use TLS and peer verification between components; never permit retries over an unprotected endpoint.
- Reject unexpected formats rather than sniffing HTML/form/XML/JSON from body content.

### 4.1. Parser Differentials Are a Boundary Risk

If the Gateway decodes paths or bodies differently from downstream services, an attacker can make **one request be interpreted differently across two layers**. Cases to review:

- Path delimiters and percent-encoding.
- Duplicate JSON keys where parsers pick first vs. last value.
- Oversized integers exceeding a runtime's precision range or coerced into floats.
- Duplicate headers, header folding, and inconsistent HTTP request framing across proxies.
- Differing Unicode normalization between authorization keys and database lookups.

The safe path is **a single well-defined representation contract**, rejecting ambiguous inputs, aligning parser behavior across tiers, using maintained libraries/proxies, and running gateway–service integration tests.

**Never hand-roll HTTP parsers or rewrite raw request strings for "security normalization."** Differential bugs typically emerge precisely when multiple layers hold diverging views of message boundaries.

### 4.2. Logical Check Ordering

```mermaid
flowchart TD
  A["Receive HTTP request"] --> B{"Protocol/media type/body size valid?"}
  B -->|No| DENY["Controlled rejection"]
  B -->|Yes| C{"Single unambiguous parse?"}
  C -->|No| DENY
  C -->|Yes| D{"Schema + input bounds valid?"}
  D -->|No| DENY
  D -->|Yes| E{"Principal/context verified?"}
  E -->|No| DENY
  E -->|Yes| F{"Resource-level authz valid?"}
  F -->|No| DENY
  F -->|Yes| G{"Business invariants + state valid?"}
  G -->|No| DENY
  G -->|Yes| H["Transactional/idempotent side effect"]
  H --> I["Audit + properly scoped response"]
```

The diagram shows logical flow. In real implementations, token verification may run prior to body parsing to avoid expensive processing for anonymous callers; however, **size limits and parser safety must exist at their respective points**, never waiting for authorization before engaging.

## 5. Strict Schemas: Allowlists Instead of "Accept Any Field"

A refund request contract can be expressed with an illustrative JSON Schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["amount_minor", "currency", "reason_code"],
  "properties": {
    "amount_minor": {
      "type": "integer",
      "minimum": 1,
      "maximum": 1000000000
    },
    "currency": {
      "type": "string",
      "enum": ["VND"]
    },
    "reason_code": {
      "type": "string",
      "enum": ["CUSTOMER_REQUEST", "DUPLICATE_CHARGE", "SERVICE_ISSUE"]
    },
    "note": {
      "type": "string",
      "maxLength": 500
    }
  }
}
```

This is an **example** schema only; bounds for `amount`, `currency`, and `note` must reflect real business rules. The schema also cannot know whether the invoice exists, whether currency matches the payment, or whether the actor is permitted to refund.

**`additionalProperties: false` blocks unapproved fields** such as `approved_by`, `refund_status`, or `tenant_id` on this endpoint. Not every API must reject unknown fields everywhere; on sensitive endpoints, however, strict contracts reduce mass assignment and client/server drift. If extensibility is mandatory, **strictly isolate extension data from privilege-controlling fields** and never map them straight onto sensitive entities.

### 5.1. Do Not Silently Coerce Types

Some frameworks coerce `"100"` into `100`, `"true"` into a boolean, or accept `null` for optional fields. On monetary or authorization operations, implicit conversions create mismatches between validators and domain logic.

Best practices:

- Require genuine JSON integers for `amount_minor`; reject floats, `NaN`, `Infinity`, and strings.
- Reject numbers exceeding supported domain bounds; if traversing JavaScript, prevent precision loss on large integers.
- Distinguish **missing field**, `null`, and empty values per contract; never collapse all three into "skip check."
- Enforce length limits on the whole body, individual fields, and collections; note that libraries vary in counting characters, Unicode code points, or bytes.
- Specify exact behavior for unknown enums: deny by default, never map `UNKNOWN` to `APPROVED` or a privileged value.

### 5.2. Preventing Mass Assignment

The following snippet shows **what not to do**:

```python
# INSECURE: client can supply server-owned fields.
payload = parse_json(request.body)
refund = Refund(**payload)
database.save(refund)
```

With a dedicated input DTO, the server selects only valid fields:

```python
def to_refund_input(validated_body):
    return RefundInput(
        amount_minor=validated_body["amount_minor"],
        currency=validated_body["currency"],
        reason_code=validated_body["reason_code"],
        note=validated_body.get("note"),
    )

# refund_id, tenant_id, approved_by, status, recipient,
# and provider_reference must all be server-determined.
```

**DTO allowlisting does not replace authorization:** allowing `amount_minor` to be submitted does not mean the client may refund any amount.

## 6. Canonicalization, Unicode, and Resource Identifiers

**Canonicalization** converts a representation into a standard form for consistent comparison or processing. Doing it incorrectly creates bypasses: the authorization layer inspects string A while the query layer resolves string B, yet both refer to the same resource.

### 6.1. Scenarios Requiring Explicit Decisions

| Data | Potential Ambiguity | Strategy |
| --- | --- | --- |
| Path `/invoices/{id}` | Percent-encoding, delimiters, unexpected path segments | Standard router, identifier restrictions, reject non-contract paths |
| Email/username | Casing, Unicode, whitespace, normalization | Use defined identity rules; never ad-hoc lowercase |
| Resource ID | `00123` vs `123` treated identically | Treat IDs as opaque strings matching a consistent format |
| Monetary amounts | `1.0`, `1e0`, floats, integers, range bounds | Smallest-unit integers, strict typing, bounds |
| Identity headers | Casing and duplicate headers | Use framework parser, reject ambiguity per contract |
| Destination URL | DNS rebinding, redirects to internal networks | Do not let callers pick arbitrary URLs; egress policy and target checks |
| Free-form text | Unicode, control characters, null bytes, HTML rendering | Purpose-driven validation + context-appropriate output encoding |

**Do not "sanitize everything" with one generic function.** SQL injection, XSS, command injection, and path traversal target **different sinks**. For example, HTML output encoding belongs when rendering into HTML, while database queries need parameter binding; stripping quotes from input is not a reliable SQL injection defense.

### 6.2. Sound Rules for Identifiers

If invoice IDs are server-generated opaque IDs, the API can restrict accepted characters and lengths to the published format without truncating or guessing alternatives. **Authorization must verify the resource loaded from an authoritative source**, never granting access based on an `inv_` prefix or an ID "looking valid."

If a field requires normalization, perform it **once under a verified contract**, then pass that exact canonical value to cache keys, policy decisions, database lookups, and audits. Never authorize on a raw path and execute on a path that underwent another decoding pass.

## 7. Authentication and Verifying Security Context

Boundary validation does not inspect only the request body. **Identity and authorization context** are also data crossing boundaries:

- Client-submitted tokens must be verified via applicable mechanisms: signature/issuer/audience, lifetime, allowed algorithms, key selection, and revocation or session contracts.
- Service-to-service calls require workload identity and appropriate scopes; sharing a VPC does not mean blanket trust.
- Client-set headers like `X-Tenant-ID`, `X-User-ID`, or `X-Role` hold **no authority** to grant privileges.
- A tenant field in a request may be checked for **consistency** with verified context, never used to **establish** the tenant independently.
- Correlation IDs, trace IDs, and idempotency keys are tracking/coordination data, **not credentials**.

### 7.1. Avoiding Confused Deputy

The Order Service may call the Refund Service using a service account authorized across multiple tenants. If the Refund Service checks only "caller is Order Service" and trusts `invoice_id` and `tenant_id` from the body, a tenant A user can exploit the service's privileges to act on tenant B invoices.

Proper protection:

1. Verify the **workload identity** permitted to call the internal API.
2. Verify the **authorized business actor or intent**, with scope and expiration.
3. Load the invoice from an authoritative source and verify tenant/ownership.
4. Check `refund.request` action and approval conditions.
5. Only then allow execution to proceed to side effects.

**Defense in depth:** Gateway blocks anonymous clients, domain services block resource-level privilege violations, and databases/workers enforce protections where real data and effects live.

## 8. Resource-Level Authorization: Valid Schema Can Still Be Unauthorized

A validly formatted ID does not mean the caller may use it. This layer protects against **Broken Object Level Authorization (BOLA/IDOR)**.

### 8.1. Sample Permission Matrix

| Actor | Invoice | Action | Correct Outcome |
| --- | --- | --- | --- |
| Tenant A finance staff with grant | Valid tenant A invoice | `refund.request` within limit | Conditional Allow |
| Tenant A Viewer | Tenant A invoice | `refund.request` | Deny |
| Tenant A finance staff | Tenant B invoice | `refund.request` | Deny; disclose no tenant B metadata |
| Tenant A finance staff | Fully refunded invoice | `refund.request` | Deny per business state |
| Approver with valid grant | In-scope pending refund | `refund.approve` | Controlled Allow, audited |
| Payment worker | Approved intent, matching tenant | `refund.execute` | Allow within workload scope and state |
| Payment worker | Newly fabricated request outside intent | `refund.execute` | Deny |

### 8.2. Avoid Checking at the Gateway and Trusting Forever

Gateway authn can produce a `VerifiedPrincipal`, yet the Refund Service must still verify **actor–action–resource–context**. If requests bypass the Gateway via internal APIs, cron jobs, webhooks, or queues, **those paths must still have enforcement points**.

In some APIs, returning `404` rather than `403` for another tenant's resources limits enumeration. Status-code choice does not replace permission checks, however; error paths must never expose owner, invoice title, or amounts.

### 8.3. Field-Level and Operation-Level Permissions

`invoice.read` does not implicitly grant `invoice.export`, `invoice.refund`, or `invoice.approve`. Within the same action, `note` may be editable by the user, whereas `approved_by` must be populated by the approval workflow. Checking by **action and field** avoids relying on overly broad "update" rights.

## 9. Semantic Validation: Constraining Amount, Currency, and State

Even after valid authn/authz, operations must satisfy business constraints:

- The invoice is in an eligible state for refunding.
- The payment genuinely belongs to the invoice and tenant under evaluation.
- Paid and refunded amounts come from the ledger/server, never the client body.
- Amount is positive and does not exceed `paid_minor - refunded_minor - pending_refunds_minor` per contract.
- Currency matches the original payment; currency conversion must follow an approved separate process, never implicit conversion from client `currency`.
- States such as `REFUNDED`, `CANCELLED`, and `DISPUTED` have explicit rules; unknown states must be handled safely.
- Requests exceeding thresholds require an approval workflow; never let clients attach `approved=true`.
- Refund destination/recipient must match the original payment method and anti-fraud rules; never pull bank accounts from `note`.

### 9.1. Invariants Must Be Checked Where State Resides

For a payment:

\[
0 \le \mathrm{refunded} + \mathrm{reserved\_refund} \le \mathrm{paid}
\]

This is an **illustrative** invariant in a single currency, assuming validated amounts and excluding special chargeback/adjustment cases. If two requests simultaneously try to refund `100000` when `150000` remains, both can read "sufficient balance" if checked outside a transaction. Business validation must therefore pair with **concurrency control** in the database or source-of-truth store.

### 9.2. Do Not Check State Only at Read Time

TOCTOU example:

```text
T1: Request A reads remaining_refundable = 150000.
T2: Request B also reads remaining_refundable = 150000.
T3: A requests refund of 100000 and writes successfully.
T4: B requests refund of 100000 based on stale value.
Unintended outcome: total refunded exceeds 150000.
```

The solution protects checks and updates with transactions, locking, or conditional updates depending on the database and ledger model. An `if amount <= remaining` check in a controller **cannot enforce the invariant** under concurrent requests.

## 10. Database Boundary: Parameter Binding, Tenant Scope, and Transactions

### 10.1. Injection Is a Sink Problem

Never concatenate client data into SQL, shell commands, templates, or expression evaluators. For SQL, use **prepared statements / parameter binding**; dynamic table or column names require server-controlled allowlists because they generally cannot be bound as values.

Example:

```python
# INSECURE: concatenates untrusted identifier into query.
query = "SELECT * FROM invoices WHERE id = '" + invoice_id + "'"

# Safe idea: parameterized + scoped to verified tenant.
row = db.query_one(
    "SELECT id, tenant_id, paid_minor, refunded_minor, status "
    "FROM invoices WHERE id = :invoice_id AND tenant_id = :tenant_id",
    {"invoice_id": invoice_id, "tenant_id": verified_principal.tenant_id},
)
```

In multi-tenant systems, **tenant-scoped queries** prevent accidental cross-tenant reads, though they do not fully replace domain role/ownership checks. Row-level security, database permissions, narrow views, and isolated accounts provide additional verifiable layers.

### 10.2. Atomic Reservation for Refunds

One pattern reserves pending refund funds inside a transaction using database-enforced constraints and state. This pseudo-SQL illustrates the concept only; real schemas and transactions depend on the database engine:

```sql
BEGIN;

-- Lock or serialize on payment so two operations cannot exceed limit.
SELECT paid_minor, refunded_minor, reserved_refund_minor, version
FROM payments
WHERE id = :payment_id
  AND tenant_id = :verified_tenant_id
FOR UPDATE;

-- Inside transaction, verify:
-- amount_minor > 0
-- refunded_minor + reserved_refund_minor + amount_minor <= paid_minor
-- invoice/payment remains in refundable state.

UPDATE payments
SET reserved_refund_minor = reserved_refund_minor + :amount_minor,
    version = version + 1
WHERE id = :payment_id
  AND tenant_id = :verified_tenant_id;

-- INSERT refund_intents with unique scoped idempotency key.
-- INSERT outbox event in the same transaction.
COMMIT;
```

Checks must execute in the same transaction as updates, handling missing rows, deadlocks/serialization conflicts, and unique constraints. Comments do not constitute deployable logic. Avoid calling external providers **inside long-running database transactions** whenever possible; persist durable intents/outbox records and process asynchronously with idempotency.

### 10.3. Data Privilege Boundaries

The Refund Service's database credentials should not hold DB admin rights, backup read rights, policy write rights, or HR table access. If the service is compromised, **database least privilege** limits blast radius. Verify in practice that the runtime account cannot act outside scope rather than inspecting role names alone.

## 11. Idempotency: Validating "the Same Intent"

Network calls can time out **after the payment provider already executed the refund**. If retrying clients generate a new key on every attempt, duplicate refunds occur.

A proper idempotency mechanism must:

1. Validate `Idempotency-Key` format/bounds; treat it as opaque input, not an access credential.
2. Bind the key to tenant/principal or a designed scope, action, and **canonical payload/intent**.
3. Enforce concurrency safety via unique constraints/transactions.
4. For the same key and same intent, return existing state/results without producing new side effects.
5. For the same key with a different payload, return a conflict per API contract.
6. For commands sent to the provider with unknown outcomes, hold `UNKNOWN`/`PENDING_RECONCILIATION`; never assume failure.
7. Set TTL/retention aligned with retry windows and active states; never reuse keys prematurely for in-flight transactions.

| Case | Correct Behavior |
| --- | --- |
| New key, valid intent | Create one refund intent with explicit owner/tenant/amount |
| Existing key, same payload | Return existing operation/status; never create a second refund |
| Existing key, different amount/currency | Reject conflict; leave original request intact |
| Same key, different tenant | Neither fetch nor expose cross-tenant data; isolate scope |
| Provider processed, response lost | Reconcile via stable key/reference; never emit a new intent |
| Message redelivered | Worker deduplicates / applies conditional transition at side effect |

**Validation does not end after checking JSON:** cross-call consistency is a form of **temporal input semantics**.

## 12. Outbound Boundary: URLs, SSRF, and Partner Calls

Boundaries do not exist only on **incoming** data. When a server makes outbound requests, it can be turned into a privileged proxy if attackers control destination URLs, hosts, headers, or credentials.

For example, if an API accepts a `callback_url` for refund status, a syntactically valid HTTPS URL may still point to an unauthorized destination—private networks, metadata services, loopback addresses, or hosts performing unexpected redirects.

### 12.1. Safe Destination Policy

- **Prefer not letting clients supply URLs** when business flows only require callbacks to pre-registered, verified partner endpoints.
- If URLs must be accepted, use a standard URL parser, policy allowlists on scheme/host/port, disable embedded URL credentials, and restrict redirects.
- Validate the actual connected IP under egress/network policies rather than just inspecting hostname strings; account for DNS re-resolution, proxies, and redirects.
- Never send service tokens or sensitive data to arbitrary endpoints just because the URL looks valid.
- Cap timeouts, response sizes, and redirect counts; parse and validate provider responses as low-trust data.
- Pin provider endpoints and credentials to approved environments/tenants; never allow request bodies to alter them arbitrarily.

**A `^https://` regex is not sufficient SSRF protection.** Destination policies and network-boundary enforcement are required.

### 12.2. Do Not Trust Provider Responses Merely Because TLS Succeeded

TLS authenticates the transport connection to the provider, yet responses still require checking schema, status, currency/amount, reference, match with the refund intent, and late or duplicate arrivals. A `success=true` response must never update an intent belonging to a different tenant or amount.

## 13. Async Boundary: From Request to Queue and Worker

When the Refund API writes an event for worker processing, a **new trust boundary** emerges. Queue messages can be redelivered, arrive out of order, originate from unauthorized producers, or carry stale payloads after user permissions change.

An appropriate message may carry only a **reference** to a controlled persisted business intent:

```json
{
  "event_type": "RefundRequested",
  "event_version": 1,
  "event_id": "evt_987",
  "refund_intent_id": "rfi_456",
  "created_at": "2026-12-03T08:00:00Z"
}
```

Values are illustrative; **the message itself is not proof of refund authorization**. The worker must:

1. Authenticate workload/producer ACLs or appropriate origin evidence.
2. Parse schema/version and validate message ID, size limits, and expiry if present.
3. Load the refund intent from an authoritative source and verify state, tenant, amount, and workload processing rights.
4. Check approved authorization conditions for background execution; never trust self-declared `actor_role` fields in messages.
5. Claim the task idempotently and execute only valid transitions.
6. Call the provider with a stable downstream key; treat timeouts as unknown state.
7. Acknowledge only after processing outcomes are durably stored per contract; maintain DLQs and reconciliation.

### 13.1. Permissions at Execution Time

When a user's permissions are revoked after creating a request but before the worker runs, behavior must be **defined in the authorization model**: some pre-approved operations may proceed within a bounded scope/window, while others require rechecking current rights before side effects. Never store user access tokens indefinitely in queues and never treat old events as permanent permits.

## 14. Webhook Boundary: Source Verification, Replay, and Content

A `POST /webhooks/payment` callback is **another public entry point**, never trustworthy solely because the payload contains `"status": "SUCCEEDED"`.

Minimum steps:

1. Receive body within size and media-type limits.
2. **Authenticate webhook origin** per provider docs and security specs: signature over raw bytes or canonical representation **exactly per contract**, environment-matching key/identity, and timestamps/windows where applicable.
3. Extract event ID and prevent replays via deduplication; never trust timestamps from unauthenticated inputs.
4. Parse and validate schema, event type, required fields, and data bounds.
5. Correlate provider reference with an **existing refund intent** on the server; compare tenant/amount/currency/status against authoritative records.
6. Apply only valid state transitions via transactions/conditional updates; never transition mismatched intents to `SUCCEEDED`.
7. Write minimal audits without logging signing keys, full tokens, or sensitive payment data.

**Note on signatures:** if the provider signs raw bytes, parsing and re-serializing before verification can alter bytes and break checks. Follow the provider's exact contract; never invent custom canonicalization rules or force one pattern across all providers.

### 14.1. When the Callback Arrives Before the HTTP Response

Distributed calls can interleave as:

```text
T1 Worker calls provider to create refund.
T2 Provider commits refund.
T3 Provider sends SUCCEEDED webhook.
T4 Worker receives HTTP timeout on initial call.
T5 Worker reads intent state.
```

If the worker handles the timeout by overwriting `SUCCEEDED → FAILED`, the system breaks. The state machine must check **current state and evidence source**, never setting final outcomes by arrival order.

```mermaid
stateDiagram-v2
  [*] --> PENDING: Intent approved
  PENDING --> PROCESSING: Worker claim
  PROCESSING --> SUCCEEDED: Valid provider evidence
  PROCESSING --> FAILED: Valid terminal failure evidence
  PROCESSING --> UNKNOWN: Timeout / uncertain
  UNKNOWN --> SUCCEEDED: Webhook or reconciliation confirms
  UNKNOWN --> FAILED: Reconciliation confirms terminal failure
  UNKNOWN --> PROCESSING: Permitted retry, same key
  SUCCEEDED --> [*]
  FAILED --> [*]
```

This model is illustrative and not exhaustive for every provider. Refunds requiring separate approval can add `AWAITING_APPROVAL` and related transitions; the rule is **never infer failure from a timeout**.

## 15. Endpoint Design: Boundary-by-Boundary Verification

The following pseudocode illustrates **architectural intent**, not copy-paste production code:

```python
def create_refund(request):
    # A. Protocol limits already enforced by gateway/server prior to reading body.
    principal = verified_auth_context(request)
    if principal is None:
        return error(401, "unauthenticated")

    # B. Strict parse and schema validation; reject extra/server-owned fields.
    invoice_id = parse_invoice_id(request.path.invoice_id)
    body = parse_json_strict(
        request.body,
        reject_duplicate_keys=True,
        reject_ambiguous_numbers=True,
    )
    inp = validate_refund_schema(body)
    key = validate_idempotency_key(request.headers["Idempotency-Key"])

    # C. Load tenant-scoped resource and check specific action.
    # Never trust client-supplied tenant/role.
    invoice = load_invoice_for_authorization(invoice_id)
    if invoice is None:
        return safe_not_found()

    decision = authorize(
        principal=principal,
        action="refund.request",
        resource=invoice,
        context=trusted_request_context(request),
    )
    if not decision.valid_allow:
        return safe_denial()

    # D. Inside transaction, read authoritative state and enforce constraints.
    with database.transaction() as tx:
        current = tx.lock_payment(invoice.payment_id, invoice.tenant_id)
        if current is None or not same_authorized_resource(current, invoice):
            return safe_conflict()

        # Look up prior intent BEFORE checking remaining balance: repeated
        # requests must not fail just because the first request reserved funds.
        payload_hash = canonical_intent_hash(inp, invoice.id)
        existing = tx.find_refund_intent_by_key(
            tenant_id=invoice.tenant_id,
            invoice_id=invoice.id,
            idempotency_key=key,
        )
        if existing is not None:
            if existing.payload_hash != payload_hash:
                return error(409, "idempotency_conflict")
            return accepted(existing.public_reference, existing.status)

        enforce_refund_state_and_amount(
            payment=current,
            amount_minor=inp.amount_minor,
            currency=inp.currency,
            reason_code=inp.reason_code,
            decision=decision,
        )

        # DB unique key prevents two concurrent requests from creating intents.
        # On unique conflict, reload intent and compare payload_hash.
        intent = tx.create_refund_intent_uniquely(
            tenant_id=invoice.tenant_id,
            invoice_id=invoice.id,
            actor_id=principal.id,
            idempotency_key=key,
            payload_hash=payload_hash,
            amount_minor=inp.amount_minor,
            currency=inp.currency,
        )
        tx.reserve_refundable_amount(current, intent)
        tx.insert_outbox_once(intent.id, "RefundRequested")

    # E. Never call provider before transaction + authorization complete.
    return accepted(
        operation_id=intent.public_reference,
        status=intent.status,
    )
```

### 15.1. Parts That Must Be Clarified in Real Implementations

- `verified_auth_context` must have concrete provenance and verification; never convert client headers into `principal`.
- `parse_json_strict` must use a parser with tested semantics; not every library supports those illustrative flags.
- `authorize` must bind tenant, owner, action, resource, and freshness of critical attributes.
- `load_invoice_for_authorization` must never disclose metadata if the principal lacks permission.
- **Idempotency scope and ordering** must ensure retries are not wrongly rejected because funds were already reserved; e.g., check existing intent inside the transaction before checking remaining balance for **new requests**, while still verifying the caller is authorized to view/resume that intent.
- `create_refund_intent_uniquely` needs a unique constraint handling concurrent requests; upon unique conflict, roll back or retry the transaction cleanly, reload the intent to compare payload hashes, and return the proper state. Never ignore transaction errors or assume a prior existence check eliminated races.
- On exceptions, transactions must roll back per DB semantics; never commit half an intent without its outbox record.
- Consumers at boundary B6 require independent idempotency, signature/origin verification, and reconciliation; the endpoint alone does not guarantee the provider executes only once.
- `accepted`/`operation_id` is not a universal pass to read status; the status endpoint must still enforce tenant authorization.

### 15.2. Avoiding Confusion Between Validation and Escaping

`note` is free-form text. Length and control-character validation may apply, yet when rendered in HTML it requires **HTML output-context encoding**; when stored in SQL it requires parameterization; when exported to CSV it needs spreadsheet formula-injection mitigations; when logged it needs data minimization. No single `sanitize(note)` helper safely handles every sink without corrupting valid content.

## 16. API Contracts and Safe Error Codes

Responses should help clients act properly without leaking sensitive state or metadata.

| Case | Illustrative HTTP Status | What Should Be Conveyed |
| --- | --- | --- |
| Malformed JSON, extra field, wrong type | `400` or `422` per contract | Stable error code, offending field without exposing internals |
| Unauthenticated | `401` | Prompt valid auth flow |
| Insufficient permission | `403` or `404` per policy | Never leak resource existence, name, or tenant |
| Authorized invoice in non-refundable state | `409` or `422` | Business conflict without out-of-scope details |
| Idempotency key reused with different payload | `409` | Do not create a second intent |
| Rate limited | `429` | Permitted retry/limit guidance |
| Dependency/policy unavailable | `503` if appropriate | Never treat as allow; preserve safe state |
| Intent accepted, processing | `202` | Opaque operation ID and authorized status endpoint |

**Error responses should carry stable codes and correlation IDs**, never stack traces, SQL, credentials, token contents, or unauthorized tenant metadata. `operation_id` must also be opaque/unpredictable or protected by authorization checks; never use IDs as bearer tokens.

### 16.1. Failing Securely Differs from Generic Errors Everywhere

When the PDP or tenant metadata service times out, sensitive refunds must not proceed uncontrolled. Yet a public endpoint may continue serving cached public data per policy. **Failing securely means preserving invariants**, not halting the entire application indiscriminately regardless of operation risk.

## 17. Boundary Validation Test Matrix

Tests must traverse **real processing paths**: Gateway → API → database/outbox → worker/webhook in a sandbox using synthetic data and mock providers. Assert not only HTTP status codes, but also **database state, events, provider calls, audits, and created objects**.

### 17.1. Structural and Protocol Tests

| Test Input | Expected |
| --- | --- |
| Empty body when schema expects JSON | Rejected; no refund created |
| Malformed JSON, or duplicate keys where parser detects them | Reject ambiguous input |
| `amount_minor` as string, float, boolean, `null`, or out-of-range | Reject wrong type/bounds; no silent coercion |
| Extra `approved_by`, `status`, `tenant_id` | Reject per strict schema; no mass assignment |
| `currency` outside allowlist | Reject; no implicit conversion |
| Overlong `note` or oversized body | Blocked prior to side effects; no resource exhaustion |
| Disallowed `Content-Type` | Rejected per contract |
| Path with encoding tricks or abnormal ID format | Parsed consistently in one canonical way or rejected |
| Deeply nested arrays/objects | Parser and resource limits engage |

### 17.2. Authorization and Business Tests

| Scenario | Expected |
| --- | --- |
| Tenant A finance staff refunds valid invoice A | Allowed within valid amount/scope |
| Tenant A finance staff submits tenant B invoice B | Denied; provider not called and invoice B not leaked |
| Tenant A Viewer calls refund | Denied; no outbox written |
| Client sends `X-Role=admin` | Does not alter authz outcome |
| Client sends `approved=true` | Does not self-grant approval |
| Amount exceeds remaining refundable | Rejected or routed through dedicated approval workflow if policy requires |
| Currency mismatches original payment | Rejected; no auto-conversion |
| Fully refunded or locked invoice | No invalid-state side effects |
| Two concurrent requests spend remaining balance | Total reserved/refunded never exceeds paid |
| Resource changes tenant/status between check and commit | Transaction blocks/retries cleanly; no out-of-scope write |

### 17.3. Distributed and Fault-Injection Tests

| Scenario | Expected |
| --- | --- |
| Same idempotency key, identical payload | Single refund intent; no duplicate side effects |
| Same key, different amount | Conflict; original intent untouched |
| Provider commits then response drops | `UNKNOWN`/reconciliation; no duplicate refund |
| Queue redelivery after worker commit | Dedup/conditional transition; single effect |
| Forged or invalid-signature webhook | Rejected; state unchanged |
| Valid webhook with mismatched amount/reference | Never applied to wrong intent |
| `SUCCEEDED` webhook arrives before response timeout | Never overwrites valid terminal state to failed |
| Expired/revoked token | Follows auth policy; no privilege-elevating fallback |
| PDP/tenant metadata timeout | No unauthorized refund executed |
| Mandatory audit or outbox failure | Follows transaction/audit policy; no fake success |
| Gateway and service parse path/JSON differently | Caught by contract tests; zero bypass |
| SSRF URL or unknown provider endpoint | Egress/allowlist blocks; no credentials sent |

### 17.4. Property-Based Tests

An important property:

```text
For all principals p, invoices i, requests r and entrypoints e:
  if p is not authorized to perform refund.request on i,
     no refund intent may be approved or executed for (p, i),
     regardless of fields, headers, retry count, queue path or API version.

For all payment intents x:
  sum(final_refunds(x)) + sum(valid_reservations(x))
    must not exceed confirmed_paid_amount(x)
    under the accounting rules of the domain.
```

Properties must be tailored to pending refunds, chargebacks, currencies, tenants, thresholds, and real domain states. Use **synthetic data** and sandbox providers; never trigger real refunds in testing.

## 18. Observability and Audit: Detecting Bypasses Without Leaking Data

Every boundary needs signals pinpointing where validation failed:

| Signal | Meaning | Data Control |
| --- | --- | --- |
| `request_validation_failed_total` | Schema/type/size rejections | Bounded error-category labels; never attach raw bodies |
| `authorization_denied_total` | Action-level denials | Never log tokens, PII, or sensitive resource metadata |
| `idempotency_conflict_total` | Client reused key with different intent | Omit raw keys unless needed |
| `refund_invariant_violation_total` | Amount/state constraint failures | Never expose out-of-scope payment details |
| `pdp_unavailable_total` | Policy dependency outages | Alert on fail-secure mode; never default allow |
| `webhook_invalid_signature_total` | Unauthenticated callbacks | Log error code; omit secrets/sensitive headers |
| `refund_unknown_age_seconds` | Operations lacking terminal state | Track reconciliation and SLAs |
| `provider_retry_attempts` | Detect retry storms | Group by operation category; cap label cardinality |
| `cross_tenant_denial_tests` | Track negative test health | Run on synthetic data; omit sensitive IDs |

**Audits** must capture authoritative decisions and business state: actor/workload, action, appropriate resource reference, policy version, event/outcome, timestamp, and correlation ID. **Traces** aid latency/flow analysis and may be sampled; they do not replace mandatory audits. Store audits in systems with proper ACLs, integrity, retention, and need-to-know access.

### 18.1. Anomalies Worth Investigating

- Sharp `400/422` spike post-release: may reflect client drift or overly tight schemas, yet do not rush to disable validation.
- Sudden drop in `403` under steady traffic: possible bypass or unintended policy loosening.
- Growing `UNKNOWN` refund backlog: requires reconciliation, not simply raising retries.
- Same client generating near-identical intents: possible missing idempotency or buggy client SDK key generation.
- Single tenant probing other tenants' IDs: enumeration signal; protect privacy in logs/responses.
- Validator and domain disagreeing on enums/currencies/IDs: parser differential or contract migration risk.

## 19. Rollout, Versioning, and Backward Compatibility

Introducing stricter validation to an API with legacy clients needs a roadmap, yet bypass paths must never persist indefinitely.

### 19.1. Safe Rollout Sequence

1. **Survey real contracts** via minimized logs, client/SDK inventories, and current test suites.
2. **Classify changes:** fixing authorization holes is mandatory; tightening string/enum bounds or adding required fields may warrant versioning/transitions.
3. **Establish shared invariants** across all API versions: tenant isolation, no mass assignment, anti-duplication, no fail-open.
4. **Create versioned DTOs/schemas** sharing the same domain authorization and state machine; avoid duplicating security logic that drifts.
5. **Canary rollout** by tenant/cohort, monitoring rejections and false positives; never leave relaxed validation on indefinitely as a permanent per-tenant flag.
6. **Update SDKs/docs** with stable error codes and retry semantics; communicate new limits clearly.
7. **Test mixed-version and rollback states** so older code cannot accept fields/states considered unsafe by newer versions.
8. **Retire old paths** once support windows expire and zero callers remain; revoke leftover permissions, API keys, and feature flags.

### 19.2. Do Not Trade Security for Compatibility

| Legacy Behavior | Appropriate Change | Behavior to Avoid |
| --- | --- | --- |
| Client sends `tenant_id` | Accept if required, but cross-check strictly against server-verified tenant | Trusting client `tenant_id` to grant access |
| Client sends float `amount` | Migrate cleanly to minor-unit integers | Silently rounding/coercing and losing money |
| API v1 accepts extra fields | Version DTO and block server-owned fields; sunset plan | Mapping extra fields onto refund entities |
| Old token lacks valid audience | Require refresh/upgrade via proper auth flow | Dropping audience checks to avoid client errors |
| Provider timeout | Return operation ID and reconcile | Retrying with a new key for the same intent |
| New enum unknown to old client | Contract versioning and bounded unknown handling | Mapping unknown to `APPROVED` or `SUCCEEDED` |

## 20. Capstone Exercise: Fixing an Insecure Refund API

**Problem statement:** A legacy system has the endpoint:

```python
# ILLUSTRATIVE BUGS — DO NOT USE IN PRODUCTION
def refund_bad(request):
    if not verify_token(request.authorization):
        return unauthorized()
    body = parse_json(request.body)
    invoice = db.get_invoice(request.path.invoice_id)
    refund = Refund(**body)
    refund.invoice_id = invoice.id
    refund.status = "APPROVED" if body.get("approved") else "PENDING"
    provider.refund(
        amount=body["amount"],
        account=body["refund_account"],
    )
    db.save(refund)
    return {"status": "SUCCESS"}
```

This endpoint may use an over-privileged database account, imposes no body bounds, skips resource-level authorization, lets clients choose payout accounts, lacks idempotency, and writes to the database after calling the provider.

### 20.1. Questions to Answer

1. Identify at least **eight insecure flaws or trust assumptions** in the endpoint above.
2. Draw trust boundaries from client to provider and database; indicate where PEPs/validation belong.
3. Propose a strict request schema and a list of **server-owned** fields.
4. Design tenant/ownership, amount/currency/recipient checks, and the approval workflow.
5. If the provider already refunded yet the response drops, what status must the API return and how are duplicates prevented?
6. Write at least five negative tests and three fault-injection tests.
7. If legacy clients depend on the `approved` field, how do you migrate without continuing to let clients self-approve?

### 20.2. Reference Analysis

**Key weaknesses:** valid token lacks `refund.request` check on the invoice; missing tenant/owner check; deserialization mass assignment; client sets `approved`; client picks destination account; no amount/currency/remaining checks; no idempotency; provider call precedes durable intent persistence; timeouts misinterpreted; missing size/type/enum limits; potentially over-privileged DB account; no audit or anti-replay.

**Fixed architecture:** Gateway enforces HTTP limits and authn. Domain API uses strict DTOs, resolves server-side principal/tenant, loads authoritative invoice, and authorizes actor–action–resource. Inside a transaction, it checks state and amount, creates a refund intent with a scoped idempotency key, reserves balance, and writes an outbox record. Workers verify business intent and call the **configured provider endpoint** with a stable downstream idempotency key; webhooks verify signatures and apply conditional state transitions. Return `202` for pending intents; status API enforces separate authorization.

**Minimum negative tests:**

| Input/Scenario | Safe Outcome |
| --- | --- |
| Tenant A token + tenant B invoice | Denied; provider never called |
| Client-supplied `approved=true` or `refund_account` | Strict schema rejects; no privilege grant or destination change |
| Negative, float, or excessive amount | Rejected; no balance reserved |
| Token lacking required scope/role | Denied; no outbox created |
| JSON with duplicate keys or extra fields | Ambiguous/non-conforming input rejected |
| Same key, different amount | Conflict; original state untouched |

**Fault-injection tests:** (i) provider commits then response times out, (ii) queue redelivery post-commit, (iii) PDP/tenant metadata timeout. PASS when zero duplicate refunds occur, zero privilege violations occur, and unknown states reconcile properly. Optionally add forged-signature webhooks, mismatched-amount callbacks, and concurrent requests against near-empty balances.

**Compatibility:** Never accept `approved` as an authorization command even from legacy clients. Older schemas may be supported via an adapter that **ignores or rejects with notice** forbidden fields along a deprecation schedule; approvals come strictly from server-side approval workflows. Choosing ignore vs. reject must consider whether clients might mistakenly believe a request was approved, so response contracts must be transparent.

## 21. API Boundary Security Design Review Checklist

Before promoting a sensitive endpoint to production, reviewers should require:

1. **Boundary map:** Is there a diagram covering client → gateway → service → DB/queue/provider/webhook, showing actors and traversing data?
2. **Input provenance:** Which fields are client-controlled, which come from identity/DB/provider, and which are server-owned?
3. **HTTP limits:** Are method/media-type, body/header size, parse depth, timeout, and rate limits enforced where processing actually occurs?
4. **Parsing consistency:** Do gateway and service agree on path decoding, duplicate JSON keys, large numbers, encoding, and Unicode?
5. **Schema contract:** Are only required fields/types/enums/lengths accepted without mass assignment or silent coercion?
6. **Authentication:** Are tokens/sessions/workload identities verified for issuer, audience, expiry, and scope via appropriate mechanisms?
7. **Authorization:** Do all entry paths—including admin/v1/worker/webhook—verify actor–action–resource–tenant before side effects?
8. **Business constraints:** Are amount, currency, recipient, state, approval, and remaining balance bound to authoritative sources?
9. **Concurrency:** Do transactions/unique constraints/conditional updates protect invariants against concurrent requests?
10. **Idempotency:** Are key scope/payload binding, retry windows, `UNKNOWN` states, and reconciliation defined?
11. **Sink controls:** Are query parameterization, context-aware output encoding, network egress, storage ACLs, and secrets scopes protected?
12. **Async validation:** Are queue producers/consumers, event schemas, replay, DLQ, intent authorization, and callback signatures checked?
13. **Fail securely:** When PDP, DB, queue, provider, audit, or validators fail, does the system deny or maintain a safe state?
14. **Error privacy:** Are cross-tenant data, tokens, SQL, stack traces, and internal network details excluded from responses/logs?
15. **Negative tests:** Do tests cover cross-tenant, mass assignment, unknown states, bad types, parser differentials, replays, and forged webhooks?
16. **Side-effect evidence:** Do tests verify DB, provider, events, object storage, and audits had zero unauthorized effects?
17. **Versioning:** Do old and new APIs share invariants, do rollbacks avoid reopening bypasses, and do SDKs/clients have a migration plan?
18. **Ownership:** Are owners assigned for contracts/policies, incident response, reconciliation, test coverage, and open exceptions?

**Deliverables** can include: contract schemas, trust-boundary diagrams, field provenance classifications, permission and invariant matrices, pseudocode/implementation diffs, negative/fault test results, audit evidence, policy versions, and residual risk registers with accountable owners.

## 22. Summary

**Validation at the boundary** is the practice of verifying data and context **where trust levels change**, while continuing validation wherever information and authority exist to produce effects. Valid JSON typing is necessary but insufficient; a request executes only when **identity, action, resource, business state, and side-effect scope are all valid**.

Applying secure design principles:

- **Least privilege:** endpoints, workloads, databases, and provider credentials hold only permissions needed for approved tasks.
- **Secure defaults:** ambiguous inputs, unknown enums, missing tenant/identity/policy, or invalid signatures never default to allow.
- **Defense in depth:** gateways check protocols, domain services check authorization/semantics, databases enforce invariants, and workers/webhooks verify provenance and state.
- **Attack surface minimization:** strict DTOs, body limits, egress allowlists, field projections, and removing unnecessary legacy APIs/credentials.
- **Fail securely:** on timeouts, dropped responses, parser mismatches, or policy/provider failures, protect intents and data; never skip checks just to "keep things running."

When reviewing an API, always ask: **"If every caller-supplied field were crafted to deceive the system, where do we verify the source of truth and stop that input from turning into unauthorized privileges or side effects?"** Only an answer backed by **clear contracts, boundary enforcement, sound transactions, and side-effect-checking negative tests** provides real engineering assurance.
