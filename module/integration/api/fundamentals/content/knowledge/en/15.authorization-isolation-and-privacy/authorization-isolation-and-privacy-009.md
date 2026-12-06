# Data Masking, Information Reduction, and Resistance to Inference

## 1. Not Returning Raw Sensitive Data Is Not Enough to Protect Privacy

A customer management API exposes:

```http
GET /v1/customers/CUS-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json
```

A naive design returns the entire database object, including address, phone number, internal notes, verification status, and payment details. The engineering team patches it by masking part of the phone number:

```json
{
  "id": "CUS-1042",
  "name": "Nguyen An",
  "phone": "***-***-4321",
  "email": "an@example.org",
  "internalRiskScore": 87,
  "isHighValueCustomer": true,
  "verified": true
}
```

The response hides the full phone number, yet still exposes **email, internal risk scores, and flags enabling inference of sensitive attributes**. Even if those fields were dropped, a search endpoint or error message could reveal whether a customer holds an account. A misconfigured shared cache could even serve Customer A's representation to Customer B.

Protecting data over an API therefore requires combining **three approaches**:

1. **Data masking/redaction** when a caller needs only a partial view or is barred from seeing the value.
2. **Data minimization:** collecting, processing, returning, and retaining strictly what the published purpose needs.
3. **Inference and enumeration resistance:** controlling facts inferable from status codes, result counts, filters, response sizes, timing, caches, and indirect paths.

In the **Authorization, Data Isolation, and Privacy** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, this lesson treats all three as part of the **inter-system communication contract**. The goal is not merely returning “schema-valid JSON,” but ensuring callers receive only data aligned with their permissions and purpose without easily inferring forbidden facts from side signals.

## 2. Threat Model: Who Wants to Learn What from an API?

To design fitting controls, separate actors and access capabilities. “Logged-in user” **never means** “allowed to view every resource.”

| Actor | What Can They Do? | Information That Must Not Leak |
| --- | --- | --- |
| Unauthenticated caller | Probe public endpoints, observe errors and latencies. | Private account existence, verification codes, internal data. |
| Valid User A | Read permitted resources and supply filters/IDs. | User B's orders, emails, addresses, or account state. |
| Support agent | Access limited info needed to assist customers. | Passwords, tokens, financial data outside their task. |
| Integration partner | Call APIs within delegated tenant/partner scope. | Other partners' data and out-of-purpose attributes. |
| Intermediary system | Forward, cache, or log requests/responses. | Sensitive data where storage/reading is unauthorized. |
| Log/metrics viewer | Analyze operations within separate permissions. | Payloads, credentials, or personal IDs unneeded for ops. |

A practical threat model answers:

- Which **entities** need protection: customers, orders, payment methods, shipments, employees, or accounts?
- Which **attributes** are sensitive: email, phone, address, birth date, spend level, access history?
- Which **relationships** are sensitive: whether two people share an address, which org a person belongs to, which tenant owns an order?
- Which **signals** are observable: JSON bodies, HTTP statuses, headers, pagination links, counts, filter hits, response sizes, latency?
- Which **legitimate purposes** must remain supported: support, self-service viewing, payments, reconciliation, reporting?

**Disclosable data scope** must be determined by product and authorization policies; a masking helper cannot decide that on its own.

## 3. Distinguishing Masking, Redaction, Minimization, Pseudonymization, and Encryption

These terms are often swapped carelessly, yet carry very different security effects.

| Technique | Description | Example | Critical Limitation |
| --- | --- | --- | --- |
| **Data minimization** | Collect/return only info needed for a defined purpose. | List view returns only `id`, `status`, `totalMinor`. | Does not stop leaks if another endpoint still returns excess data. |
| **Masking** | Show a partial value or obscured format. | `"***-***-4321"`. | Remaining characters stay sensitive, especially alongside other data. |
| **Redaction** | Remove the entire sensitive value or segment from output. | Omit `secretToken` from JSON/logs. | Metadata or the field's mere presence can still leak info. |
| **Pseudonymization** | Replace identifiers with pseudonyms linkable via additional data. | `CUS-1042` → `PSE-8f2a` in reports. | **Not anonymous**, especially where mapping keys exist. |
| **Anonymization** | Process data so individuals are unidentifiable within relevant context and re-identification risk. | Aggregated report assessed for identification risk. | Hard to achieve; renaming fields does not make data anonymous. |
| **Encryption** | Protect confidentiality via keys and cryptography. | Encrypting data at rest or in transit. | Parties authorized to decrypt can still return excess data. |
| **Hashing** | Compute a one-way cryptographic digest. | Fingerprint for constrained matching. | Small-domain inputs are guessable; hashing is rarely anonymization. |
| **Tokenization** | Substitute data with a representative token stored in a protected vault. | Payment method reference token. | Tokens may still enable lookups/inference; vaults need authz and lifecycle rules. |

### 3.1. Partial Masking Is Not Authorization

A user lacking permission to view someone else's payment account **must not** receive:

```json
{
  "paymentMethod": "**** 4321"
}
```

merely because the card digits were masked. The last four digits, bank name, expiry, card type, or even the existence of a payment method can still be restricted info. **Authorization decides whether a representation may be returned; masking merely shapes the representation after permission is granted.**

### 3.2. Renaming Fields Is Not Redaction

Renaming `internalRiskScore` to `score` or `customerSegment` does not make the value less sensitive. Nor is an API safe merely because JSON omits secret fields if the same data leaks into `Location`, `X-Debug`, logs, exports, notification emails, or aggregate queries.

## 4. Core Principle: Authorize First, Minimize and Serialize After

A conceptual response pipeline:

```mermaid
flowchart TD
    A["Request + authenticated identity"] --> B["Resolve tenant and access purpose"]
    B --> C["Authorize operation and resource"]
    C -->|Not allowed| X["Safe error per policy"]
    C -->|Allowed| D["Fetch data within permitted scope"]
    D --> E["Enforce field/relationship permissions"]
    E --> F["Select minimal use-case representation"]
    F --> G["Apply intentional masking/redaction"]
    G --> H["Serialize response via allowlist"]
    H --> I["Apply appropriate cache/log policies"]
    I --> J["HTTP response"]
```

This is a **logical decision sequence**, not a rigid code order. Databases should enforce tenant predicates **directly in queries**, rather than loading everything and filtering afterward. Field-level policies can live in queries, serializers, or both, provided no alternate code path bypasses them.

### 4.1. Authorization Layers Cannot Substitute for One Another

| Layer | Question |
| --- | --- |
| Authentication | Who is the caller; are credentials valid? |
| Operation authorization | May the caller invoke `GET /customers` or `POST /refunds`? |
| Object-level authorization | May the caller access **CUS-1042** or order **ORD-1042**? |
| Property/field-level authorization | May the caller see `email`, `phone`, or `riskScore`? |
| Relationship authorization | May the caller view linked customers, addresses, or payment methods? |
| Purpose-based restriction | Is data used for support, delivery, analytics, or reporting? |
| Output minimization | Among permitted fields, **which ones** does this use case truly need? |

An access token with `scope=customers:read` never automatically permits viewing every customer ID and field. The resource server must enforce policies against actual resources and trusted context.

## 5. Minimize Data Directly in the Response Contract

One API often serves multiple consumers: list pages, detail views, delivery apps, reconciliation tools. Each consumer needs an **explicit data-access purpose**.

| Consumer / Use Case | Needed Data | Usually Unneeded |
| --- | --- | --- |
| Buyer's order list | Order ID, status, total amount, created timestamp. | Internal notes, tokens, risk scores. |
| Delivery courier | Delivery address, delivery instructions, authorized contact channel. | Marketing email, full purchase history. |
| Support agent | Limited identity info, ticket status, masked contact hint. | Auth secrets, full payment details. |
| Analytics service | De-identified statistics matching reporting goals. | Individual emails or phone numbers unless needed. |
| Reconciliation partner | Transaction ID, status, amount, currency, reference. | Shipping addresses or personal customer profiles. |

Returning excessive data creates risk across **transmission, caches, logs, backups, test fixtures, and partner systems**. Minimizing at the boundary shrinks both payload size and sensitive-data footprint.

### 5.1. Default Projections Must Be Safe

`GET /v1/customers/CUS-1042` should not return every ORM column by default. Define a safe public DTO and separate purpose-built DTOs:

```json
{
  "id": "CUS-1042",
  "displayName": "Nguyen An",
  "accountStatus": "active"
}
```

If the API supports `fields=id,displayName,phone`, that parameter selects only **within an authorized field allowlist**. Adding `fields=internalRiskScore` can never grant the caller permission.

### 5.2. Data Minimization Differs from Stripping All Useful Info

Over-trimming forces consumers into extra API calls or guesswork, causing **under-fetching** or risky workarounds. Balance minimization with **legitimate purpose**, documenting clearly which fields appear in each context.

## 6. Masking Policies by Field and Purpose

Suppose a support agent is allowed to verify a customer using part of a phone number, yet not retrieve the full number.

```http
GET /v1/support/customers/CUS-1042/summary HTTP/1.1
Host: api.shop.example
Authorization: Bearer <support-access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "customerId": "CUS-1042",
  "displayName": "Nguyen An",
  "phoneHint": "••••4321",
  "verification": "not-disclosed"
}
```

Here, `phoneHint` is **reduced display data**, not a full phone number; `verification: "not-disclosed"` is an **application convention**, not the customer's actual verification state. Omit even that field if verification status is outside the agent's permissions.

### 6.1. An Explicit Policy Table

| Field | Owner | Support | Delivery Courier | Other Partners |
| --- | --- | --- | --- | --- |
| `displayName` | Full when valid | Per support need | Recipient name if needed for delivery | Hidden by default |
| `phone` | Full after auth & per policy | `phoneHint` only | Relay contact channel where possible | Hidden |
| `email` | Full for account purposes | Masked or omitted | Hidden | Hidden |
| `deliveryAddress` | Per order permissions | Only when task requires | Assigned delivery stops only | Hidden |
| `internalRiskScore` | Hidden from customer API | Hidden | Hidden | Hidden |
| `authSecret` | **Never returned via business API** | No | No | No |

This is an **illustrative policy table**, not an industry mandate. Real systems evaluate each field, purpose, tenant, credential type, consent/processing basis, and live access controls.

### 6.2. Why Keeping Even the Last Four Digits Carries Risk

A hint like `••••4321` may let an agent confirm “we're looking at the right card,” yet never makes data anonymous. Paired with a name, email, or transaction time, the suffix still helps **link identities**. Never output trailing digits, length clues, or hints that a payment method exists if the use case doesn't need them.

### 6.3. Never Use One `mask()` Function for All Data Types

- Phone numbers: format rules vary by country and supported formats; do not blindly slice the last four characters if extensions, spaces, or symbols exist.
- Emails: partial masking may still reveal organization, full name, or sensitive domain; often **omitting the email** is safer.
- Accounts/cards: display rules depend on standards and purpose; never keep extra digits merely for “easier matching.”
- Birth dates: year, month, and day vary in identifiability; reduce to age brackets only if truly needed.
- Addresses: city/region suffices for reports; house numbers and exact coordinates can be highly sensitive.
- Tokens, passwords, recovery codes, private keys: **there is no default “partially mask and return” in business APIs**; secrets must never be returned.

## 7. Differences Between Omitted, `null`, and Masked

Three representations:

```json
{}
```

```json
{"phone":null}
```

```json
{"phone":"••••4321"}
```

carry three distinct meanings:

| Representation | Possible Interpretation | Risk |
| --- | --- | --- |
| `phone` omitted | Field excluded from projection, unauthorized, or undisclosed. | Clients cannot distinguish causes unless contract defines it. |
| `phone: null` | Empty or unknown value per schema. | May inadvertently disclose that the field exists and is empty. |
| `phone: "••••4321"` | A value exists and partial info is returned. | Confirms existence and exposes suffix. |

**Never convert “forbidden to read” into `null`**, as callers may mistake it for “customer has no phone number.” Contracts can **omit forbidden fields** or return errors when unauthorized fields are explicitly requested; keep the rule consistent and safe.

### 7.1. Never Treat Masked Values as Source Data

`phoneHint` is display-only—not a number for sending SMS, checking uniqueness, or submitting back in `PATCH`/`PUT` as `phone`. Avoid reusing the field name `phone` for both full numbers and masked strings if SDKs or clients might echo masked values into updates.

Example of cleanly separated fields:

```json
{
  "contact": {
    "phoneHint": "••••4321",
    "contactable": true
  }
}
```

Even `contactable: true` signals personal state; include it only when the feature truly requires it.

## 8. Object and Tenant Authorization: Field Masking Cannot Cure BOLA

An authentication-valid request:

```http
GET /v1/orders/ORD-9000 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <user-a-token>
```

If `ORD-9000` belongs to Tenant B, Orders API **must not** read the order, mask the customer name, and return total amount and status to User A. First verify **permissions on the object itself**.

### 8.1. Anti-Pattern: Look Up by ID Then Mask Afterward

```typescript
// WRONG: id comes from URL with no tenant or ownership constraint.
const order = await db.orders.findById(request.params.id);
return maskCustomerFields(order);
```

Even if `maskCustomerFields()` strips email and phone, the status, total amount, and order existence still belong to another tenant.

### 8.2. Querying and Authorizing Within Authoritative Scope

```typescript
// Illustrative: tenantId must come from trusted auth context.
const order = await db.orders.findOne({
  id: request.params.id,
  tenantId: auth.tenantId
});
if (!order) {
  throw notFound();
}
authorizeReadOrder(auth, order);
return projectOrderSummary(order, auth);
```

In production, also evaluate policies on **owner**, action, attributes, state, and embedded relationships. Never accept `tenantId` from query/body as proof of authority. Tenant-scoped queries curb loading out-of-bounds data into memory or logs; row-level security can complement this when suitable for the database and threat model.

### 8.3. Cross-Tenant Relationships Must Also Be Protected

If `expand=customer,addresses,paymentMethods` is supported, every relationship requires its own policy. Batch loaders and DataLoader caches must not share cached records across callers/tenants using keys containing only `customerId` when IDs are not globally unique or access depends on the user.

Access to a parent resource **does not automatically grant** access to all child resources. Conversely, an order may store a **snapshotted delivery address** different from the customer's current address: picking the wrong data causes business bugs on top of privacy risks.

## 9. Concealing Resource Existence: `403` vs. `404`

When a caller lacks permission to view a resource, two responses apply:

- `403 Forbidden`: server understands the request yet refuses to fulfill it.
- `404 Not Found`: server finds no current representation **or declines to disclose whether the target resource exists**.

RFC 9110 allows `404` when hiding existence of forbidden resources, though **it does not mandate every API return `404` instead of `403`**.

### 9.1. Consistent Design for Private Resources

```http
GET /v1/customers/CUS-PRIVATE HTTP/1.1
Authorization: Bearer <other-user-token>
```

A safe concealment response:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: private, no-store

{
  "type": "https://api.example.org/problems/resource-unavailable",
  "title": "Resource not found",
  "status": 404,
  "code": "RESOURCE_NOT_AVAILABLE"
}
```

The body avoids saying `"existsButOwnedByAnotherUser"` or naming another tenant ID. For genuinely missing IDs, return the **exact same public error shape** if distinguishing them must be avoided.

### 9.2. `404` Alone Does Not Make an API Probe-Proof

An attacker can still:

- Compare response **lengths** or metadata.
- Measure **latency** across repeated probes.
- Use search, list, aggregate, or `expand` endpoints to test an ID.
- Observe cache hits/misses or rate-limiter behavior.
- Compare GET, HEAD, PATCH, and DELETE behavior on the same resource.

You need **cross-endpoint policy**, aligned error bodies, response metadata controls, query restrictions, rate limits, and probing alerts. Never promise that returning `404` eliminates all side channels.

## 10. Enumeration: Confirming an Account Exists Is Also a Leak

Sign-up, login, password recovery, and invite APIs commonly accept emails or phones. Returning:

```json
{"error":"EMAIL_NOT_FOUND"}
```

for nonexistent accounts, versus:

```json
{"message":"Recovery email sent"}
```

for real accounts lets unauthorized callers test email lists to **identify who uses the service**.

### 10.1. Uniform Policy-Driven Public Responses

Example recovery request endpoint:

```http
POST /v1/account-recovery/requests HTTP/1.1
Host: identity.example.org
Content-Type: application/json

{"email":"person@example.org"}
```

Identical public response for cases that must not be distinguished:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches an account, instructions will be sent via the registered channel."
}
```

`202` here is an **illustrative contract choice** for accepting a request to process, not a universal rule for every recovery endpoint. Unmatched requests need **not send any email**; the system confirms acceptance for review without disclosing existence.

### 10.2. Watch Out for Other Side Signals

Even with identical messages, inference remains possible if:

- Matching accounts run noticeably slower due to synchronous email sending.
- One branch returns `200` and the other returns `202` or differing headers.
- Captcha or rate limits trigger in observably different ways.
- Responses include `userId`, `maskedEmail`, `deliveryChannel`, or existence-dependent `retryAfter`.
- Another endpoint like `/users/check-email` directly reveals the answer.

Use asynchronous flows and uniform responses **when the threat model demands it**, without claiming perfect constant-time behavior across distributed networks.

### 10.3. Balancing Security and Usability

For already authenticated and authorized workflows, specific error messages can be valid. Not every “email already in use” error on every screen needs identical masking. **The question is whether the recipient is authorized to know that fact**, and at what scale attackers could automate queries.

## 11. Inference via Filtering, Sorting, Counts, and Pagination

An API may omit sensitive fields from responses yet still let callers infer them through queries:

```text
GET /v1/customers?riskScoreMin=80
GET /v1/customers?hasOverduePayments=true
GET /v1/customers?sort=-annualSpend
```

Returning IDs, `totalCount`, or ordering tells the caller which customers have high risk scores or overdue debts—even when the body **omits** `riskScore` and `hasOverduePayments`.

| Signal | Inference Vector | Mitigation |
| --- | --- | --- |
| Filter predicate | Whether an ID appears in results. | Allow filtering only on permitted attributes; enforce row authz before counting. |
| Sort order | Relative comparison of sensitive values. | Restrict sortable fields, not just response fields. |
| `totalCount` | Number of matching records. | Authorize aggregate access; omit or coarsen accuracy by purpose. |
| Pagination cursor | Presence of next page, position, shifts across queries. | Bind cursors to scope/query; avoid readable sensitive payloads inside cursors. |
| Facets / grouped counts | Small-group intersections identifying individuals. | Cap tiny buckets, statistical purpose, and repeated queries. |
| Search suggestions | Confirming names/emails exist. | Enforce query rules, min prefix lengths, permissions, and rate limits. |
| Export counts | Row counts even when files are redacted. | Export and count strictly within authorized scope. |

**Not all aggregates are sensitive.** Public sales totals differ from counts of people with rare medical conditions in a tiny cohort. Protection must scale with sensitivity, dataset size, linkability, and audience.

### 11.1. Differencing Risk Across Two Queries

Suppose an endpoint filters on `city` and `ageRange` and returns `totalCount`. An attacker runs:

```text
Q1: count(city=Hanoi)                    => 101
Q2: count(city=Hanoi, excludes=personA)  => 100
```

This is a **conceptual illustration of differencing**, not required API syntax. Whenever callers can craft two queries differing by one person while probing a sensitive attribute, counts disclose personal info without returning a single record.

### 11.2. Reducing Precision Does Not Automatically Protect All Queries

Controls depending on requirements:

- Omit counts/facets for consumers that do not need them.
- Compute strictly over records the caller may view.
- Round or bucket statistics, **testing** whether subtraction still leaks values.
- Enforce minimum bucket thresholds before publishing group results where fitting.
- Rate-limit correlated queries and monitor query patterns.
- Consider statistical privacy mechanisms like **differential privacy** when quantitative aggregate guarantees are truly required; design privacy budgets with specialists rather than “adding random noise.”

Thresholds like 5 or 10 records are used in some reporting systems, yet **are not universal guarantees against re-identification**. Attackers can combine external sources or overlapping queries; evaluate system-wide.

## 12. Inference via Response Size, Timing, and Errors

Even with identical public statuses and bodies, side signals can still diverge.

### 12.1. Response Timing

Example account lookup:

```text
No account found:  12 ms
Account exists:   180 ms because the system calls an extra verification service
```

One noisy measurement proves little, yet **thousands of samples** let attackers separate the two classes. Review sharply divergent branches, consider async processing, caching policies, and query rate limits.

Never simply insert `sleep(200ms)` and claim a “constant-time API.” Across distributed systems, queues, caches, network jitter, and load shift continuously; fixed sleeps degrade SLOs without reliably hiding timing differences.

**When comparing secrets or MACs with timing risk**, use constant-time comparison functions from a vetted cryptography library rather than byte loops that break on the first mismatch. That is a very different problem from forcing an entire HTTP endpoint to take identical milliseconds.

### 12.2. Response Length and Compression

If an existing resource returns 1 KB while a hidden one returns 200 B, attackers can observe payload size or compression behavior. Security controls should **avoid generating unauthorized content in the first place**; response padding can be weighed for specialized threat models, though never as a substitute for authorization.

When secrets and attacker-controlled inputs share a compression context whose output size is observable, assess compression side channels. For typical apps, foundational defenses remain **never reflecting secrets, isolating data, enforcing TLS, and restricting access**.

### 12.3. Headers Are Also Information Channels

Headers and metadata can leak:

- `Location`: URI of a resource the caller has no right to know exists.
- `ETag`/`Last-Modified`: change, state, or version metadata of a representation.
- `Link` and `next` pagination: whether further records exist.
- `X-Debug-*` or trace headers: infrastructure, shards, user IDs, or internal details.
- `Content-Length`/`Content-Disposition`: sizes, filenames, or resource identifiers.
- `Retry-After`: activity or rate-limit state inference if poorly scoped.

A “masked JSON” response still leaks via these headers. Review the **entire HTTP response**, not just the body.

## 13. Securing Flexible Queries: `fields`, `expand`, GraphQL, and Search

Letting clients pick fields helps minimization:

```text
GET /v1/orders?fields=id,status,totalMinor
```

Yet allowing:

```text
GET /v1/orders?fields=id,internalMargin,customer.ssn
```

is a **property-level authorization flaw**, not a payload optimization feature.

### 13.1. Consumer- and Context-Specific Allowlists

1. Define public/permitted field catalogs.
2. Validate every requested field, including nested paths.
3. Check resource permissions before returning fields.
4. For disallowed fields, **reject or omit per published policy**, never silently sending sensitive data.
5. When fields are omitted, emit no metadata revealing true values or masking mechanics.

### 13.2. Expanded Relationships Can Leak Indirectly

`expand=customer`, `expand=address`, `expand=paymentMethods` each need separate authorization. Even a link to a related resource or an empty array can confirm **whether a relationship exists or is absent**.

Disallow cyclic or unbounded traversals to prevent **data leaks and denial of service**. Enforce depth limits, relation limits, cost budgets, pagination, and permission checks inside every resolver and batch loader.

### 13.3. GraphQL Does Not Automatically Solve Sensitive Properties

GraphQL lets clients query schema-defined fields, yet resolvers must still enforce **object-level and field-level permissions**. Schema introspection, filter arguments, error paths, nested links, and aggregate resolvers can all create inference channels. Apply query cost/depth caps, role-scoped schema visibility where fitting, and per-field authorization tests.

## 14. Caches and CDNs: Cross-User Data Leaks Despite Clean Backend Code

An API returns a private representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":"CUS-1042","displayName":"Nguyen An"}
```

This is a **conservative** policy curbing private-info caching. `no-store` forbids caches from storing the response; `private` bars shared caches from storing it. `no-cache` **differs** from `no-store`: `no-cache` permits conditional storage while requiring revalidation before reuse.

### 14.1. Cache Keys Must Reflect Permission Scope

If a CDN caches `GET /v1/orders/ORD-1` by URL while **ignoring Authorization/caller context**, User B gets User A's response. Masking email in the body **never fixes** broken cache isolation.

Prevention:

- Keep private responses out of shared caches unless a safe isolation design is proven.
- Use `Cache-Control` suited to data sensitivity, ensuring CDNs/gateways do not override it improperly.
- For internal permissioned caches, keys must bind **tenant and identity/policy variant** as needed, with matching scoped invalidation.
- Be cautious with `Vary`: it lists **request header fields** affecting representation, never replacing authorization or tenant isolation.
- Test caching across logouts, permission changes, `fields`/`expand` projections, and `ETag` changes.

### 14.2. `ETag` and `304` Still Require Authorization

`ETag` validates representations; `304 Not Modified` carries no body. Yet conditional GETs **must not skip permission checks** merely because the client sent a matching `If-None-Match`. An unauthorized caller must never receive `304` confirming someone else's resource matches a version.

If read access is revoked, evaluate current policy before cache/revalidation decisions. Representation and scope validators must never be shared across unauthorized users.

## 15. Logs, Metrics, Traces, and Error Messages Also Need Minimization

An API may return safe responses while still logging:

```text
INFO request token=<raw-access-token> email=an@example.org
INFO response {"cardNumber":"...","passwordResetCode":"..."}
```

When logs centralize across teams, sensitive data spreads into downstream tools with longer retention than the source system.

### 15.1. Logging Principles

| Data | Handling to Consider |
| --- | --- |
| `Authorization`, session cookies, refresh tokens, API keys | **Never log raw credentials**; redact at gateway/APM and app layers. |
| Passwords, OTPs, recovery codes, private keys | Never write to logs or traces. |
| Emails/phones/addresses | Log only with clear ops need and strict access/retention; prefer correlation IDs. |
| Request bodies | Never log in full by default; restrict by endpoint/field sensitivity. |
| Problem Details `detail` | Never embed stack traces, SQL, secrets, or other-tenant data. |
| Metrics labels | Never use user IDs/tokens/emails as unbounded high-cardinality labels. |
| Correlation IDs | Use opaque IDs without PII; protect reverse lookups in log stores. |

Instead of logging full payloads:

```json
{
  "requestId": "req-a71b",
  "route": "GET /v1/customers/{id}",
  "responseStatus": 404,
  "durationMs": 23,
  "publicErrorCode": "RESOURCE_NOT_AVAILABLE"
}
```

This is a minimized log example. In some domains, separate audit trails must capture actor, purpose, resource, and decision cleanly for reconciliation, with **strict access controls and retention**. “Don't log PII” never means “no auditing” across all systems.

### 15.2. 4xx/5xx Errors Must Not Expose Internal Data

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.org/problems/access-denied",
  "title": "Operation not permitted",
  "status": 403,
  "code": "ACCESS_DENIED"
}
```

Problem Details (RFC 9457) provides a uniform error envelope; `code` is an API extension. Never echo `userEmail`, internal tenant IDs, or database names in `detail` “for easier debugging.” Internal logs/traces can retain verified diagnostic reasons when properly secured and governed.

## 16. Sample API Design: Three Customer Representation Tiers

Suppose Orders API serves three distinct use cases:

1. Customers viewing their own account info.
2. Support agents viewing info needed to verify and handle tickets.
3. Delivery partners fetching info required for **an assigned delivery**.

**Never build one endpoint returning all data hoping the UI hides fields by role.** Instead, use distinct read models/representations with server-side authorization.

### 16.1. Account Owner: Info Within Own Permissions

```http
GET /v1/me/profile HTTP/1.1
Authorization: Bearer <customer-access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "CUS-1042",
  "displayName": "Nguyen An",
  "email": "an@example.org",
  "preferredLocale": "vi-VN"
}
```

Even `/me` endpoints must verify tokens, permissions, and account status, revealing nothing beyond purpose to unauthorized subjects. Secrets like password hashes never appear.

### 16.2. Support Agent: Only Enough Info to Verify

```http
GET /v1/support/customers/CUS-1042/summary HTTP/1.1
Authorization: Bearer <support-access-token>
Accept: application/json
```

```json
{
  "customerId": "CUS-1042",
  "displayName": "Nguyen An",
  "contactHint": "••••4321",
  "openCases": 1
}
```

`openCases` is an aggregate **valid only if the support agent is authorized to know it**. A support agent without access to that specific profile must still be denied despite holding a general `support:read` scope.

### 16.3. Delivery Partner: A Read Model Scoped to the Delivery

```http
GET /v1/deliveries/DEL-19/contact HTTP/1.1
Authorization: Bearer <delivery-partner-access-token>
```

```json
{
  "deliveryId": "DEL-19",
  "recipientDisplayName": "Nguyen An",
  "deliveryAddress": {
    "city": "Hanoi",
    "street": "Illustrative address"
  },
  "contactChannel": "/v1/deliveries/DEL-19/call-recipient"
}
```

Here, the API can expose a **relay contact channel** instead of the raw phone number when functionality and infrastructure allow. The endpoint must verify the partner is assigned to `DEL-19`, access holds only during permitted delivery states/windows, and quotas apply.

### 16.4. Do Not Rely on Endpoint Names for Privacy

Names like `/summary` or `/contact` do not make content safe by themselves. Enforce schemas, tests, server-side authorization, access durations, auditing, and side-effect controls. Once a partner is unassigned from a delivery, **access must stop**, regardless of whether they still know the URI.

## 17. Pseudocode: Authorization and Allowlist Projection

The TypeScript below illustrates design thinking, **not a runnable production library**:

```typescript
type Actor = {
  userId: string;
  tenantId: string;
  scopes: Set<string>;
};

type CustomerRecord = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  displayName: string;
  email: string | null;
  phone: string | null;
  internalRiskScore: number;
  passwordHash: string;
};

function projectOwnProfile(customer: CustomerRecord) {
  // Explicit allowlist: never spread {...customer} and delete a few keys.
  return {
    id: customer.id,
    displayName: customer.displayName,
    email: customer.email
  };
}

function safePhoneHint(phone: string | null): string | null {
  if (phone === null) return null;
  // Demo: input normalized separately per contract prior to this step.
  const digits = phone.replace(/[^0-9]/g, "");
  if (digits.length < 4) return null;
  return "••••" + digits.slice(-4);
}

function projectSupportSummary(customer: CustomerRecord) {
  return {
    customerId: customer.id,
    displayName: customer.displayName,
    contactHint: safePhoneHint(customer.phone)
  };
}

async function readCustomer(
  customerId: string,
  actor: Actor,
  view: "own" | "support"
) {
  const customer = await repository.findByIdAndTenant(
    customerId,
    actor.tenantId
  );
  if (!customer) throw resourceNotAvailable();

  if (view === "own") {
    if (customer.ownerUserId !== actor.userId) {
      throw resourceNotAvailable();
    }
    return projectOwnProfile(customer);
  }

  // Support scope is only a prerequisite; must verify case assignment
  // or purpose-based policy on the specific customer.
  if (!actor.scopes.has("support:read") ||
      !await hasActiveSupportAssignment(actor, customer)) {
    throw resourceNotAvailable();
  }
  return projectSupportSummary(customer);
}
```

### 17.1. Why Not `JSON.stringify(ormEntity)`?

ORM entities can gain `passwordHash`, `internalRiskScore`, or new relations over time. Direct serialization or “spread then delete a few keys” turns internal model additions into data leaks. **Explicit allowlist DTOs/serializers** keep new fields hidden by default until explicitly approved for disclosure.

### 17.2. Limitations of the Example

`safePhoneHint` illustrates trailing-digit masking, **not a standard international phone masking algorithm**. Apply proper formatting, validation, and regional rules; if callers must not know whether a phone exists, never return `null`/hints that confirm existence. The snippet also omits auth middleware, rate limiting, tracing, response caching, and session lifecycle.

In production, query only needed columns where feasible, avoiding loading `passwordHash` into memory on endpoints that never use it. If using internal caches, bind keys to tenant and permission context. Support assignment checks must read authoritative data and synchronize with revocations.

## 18. Contracts and OpenAPI 3.1: Specifying What May Be Seen

A concise specification can separate schemas by **representation purpose** instead of one mega-DTO marking everything optional.

```yaml
openapi: 3.1.0
info:
  title: Customer Privacy API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OwnProfile:
      type: object
      additionalProperties: false
      required: [id, displayName]
      properties:
        id:
          type: string
        displayName:
          type: string
        email:
          type: [string, "null"]
          format: email
          description: >
            Only for owner and authorized use cases.
    SupportCustomerSummary:
      type: object
      additionalProperties: false
      required: [customerId, displayName]
      properties:
        customerId:
          type: string
        displayName:
          type: string
        contactHint:
          type: [string, "null"]
          description: >
            Masked contact hint; must not be used as a phone number.
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
paths:
  /me/profile:
    get:
      summary: Read caller's own profile
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Profile within caller's permission scope
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OwnProfile"
        "401":
          description: Missing or invalid credentials
  /support/customers/{customerId}/summary:
    get:
      summary: Customer summary for assigned support
      security:
        - bearerAuth: []
      parameters:
        - name: customerId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Minimal info for support handling
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/SupportCustomerSummary"
        "404":
          description: No available resource within permission scope
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
```

This is **illustrative OpenAPI**, omitting full auth schemes, purpose permissions, rate limits, retention, and auditing. Schemas declare which fields may appear; **they do not enforce ownership or tenant authorization**. Constraints like “owner-only read,” “support needs case assignment,” and “never leak cross-tenant emails” must be implemented and tested at runtime.

### 18.1. Separate Public and Private Schemas

A common mistake is defining a `Customer` schema with email, phone, address, and riskScore and reusing it everywhere with optional fields. That confuses consumers about permitted fields, widens attack surface, and generates mis-scoped client models. Where use cases have distinct permissions, **separate schemas and operations** are much easier to audit.

### 18.2. Masked Fields Need Dedicated Names and Semantics

If an API returns `phoneHint`, document that:

- It is a **display string**, unusable for contacting or identity matching.
- Formatting may vary by locale/policy and should not be parsed numerically.
- Whether it appears when no phone exists or caller lacks permission.
- Whether it may drive business decisions (usually **no**).

Never document `phone` as “standard phone format” and then return `••••4321`; those are **two distinct data types**.

## 19. Protecting Privacy in Data Exports and Webhooks

Leaks go beyond GETs. CSV exports, PDF reports, webhooks, and event buses push the same data into external systems with **different retention and read policies**.

### 19.1. Refuse Full Exports When Only Aggregates Are Needed

If a partner asks for daily sales totals, the API should not emit a file packed with individual emails, phone numbers, and street addresses. A better representation:

```json
{
  "day": "2026-11-27",
  "currency": "VND",
  "orderCount": 124,
  "totalMinor": 92800000
}
```

Still, small-cohort aggregates can leak info; evaluate purpose and re-identification risk.

### 19.2. Webhooks Carry Only Essential Event Data

```json
{
  "eventId": "EV-91",
  "eventType": "order.paid",
  "resourceId": "ORD-1042",
  "occurredAt": "2026-11-27T08:20:00Z"
}
```

Partners can query further details via authorized APIs if genuinely needed. Never stuff full customer profiles into every webhook “to save one request,” especially when queues, dead-letter queues, retry logs, and receivers retain events long-term.

### 19.3. Signatures Do Not Make Payloads Less Sensitive

HMAC/signed webhooks let receivers verify origin and integrity per mechanism; they **do not encrypt** payloads. TLS protects properly configured transport hops, while payloads can still be logged or stored downstream. Minimize data right when creating events.

## 20. Privacy by Design Across the Data Lifecycle

A record appears across many stages:

```mermaid
flowchart LR
    I["Client sends input"] --> P["API processes"]
    P --> D["Database"]
    P --> C["Cache"]
    P --> L["Logs/traces"]
    D --> E["Exports/Analytics"]
    P --> W["Webhooks/Events"]
    E --> R["Retention/Deletion"]
    L --> R
    W --> R
```

**Data minimization applies on every branch**, not only HTTP responses. For every copy of data, ask:

- Is there a defined purpose and valid processing authority?
- Are all fields needed, or only identifiers/aggregates?
- Who may read it, and for how long?
- Is it encrypted, audited, and deleted per policy?
- Must third-party recipients' scopes and retention be verified?
- Do deletions/edits at the source propagate to caches, backups, exports, and event consumers as feasible/required?

Never assert a universal retention period or legal basis from API design alone: requirements vary by country, industry, data type, and organization. Regardless of context, **collecting and duplicating less data** shrinks what must be defended.

### 20.1. Separate Product Data from Debugging Data

Operations may need `PAYMENT_PROVIDER_TIMEOUT`, request IDs, and latency, without needing card details or user auth codes. Structured logging handles incidents safely without turning on “log full requests.”

## 21. Compatibility When Changing Disclosure Policies

Privacy hardening can alter responses; still, **reducing disclosed data is a contract change** consumers need to know about.

| Change | Risk |
| --- | --- |
| Removing `email` from summary | Legacy clients may crash or mis-route emails. |
| Changing `phone` to `phoneHint` | Different type/semantics; clients must not send hints back to contact users. |
| Returning `404` instead of `403` to hide existence | Clients and monitoring must adapt branching; assess operational impact. |
| Dropping or rounding `totalCount` | Pagination UIs/reports may miscalculate if unaware of new contract. |
| Changing default projection | Clients omitting `fields` may lose expected fields. |
| Adding new sensitive field to model | Auto-serializers/schemas may expose it unless allowlisted. |
| Adding resource-level authorization | Previously tolerated queries may start returning `403`/`404`; support valid migration without dropping controls. |
| Changing cache policy | Alters latency and offline behavior; test CDNs and client caches. |

Never leave security vulnerabilities open simply because “legacy clients rely on it.” Plan migrations, notices, versioning/deprecations, and **authorized** endpoints for legitimate needs—never ship unauthorized fields for backward compatibility.

### 21.1. Access Levels Must Be Verified on the Live API

Hiding fields in a frontend or changing UI layouts **is not** a server policy change. If responses still carry sensitive data, users can read them in the Network tab or call endpoints directly. Contract tests must verify **live JSON**, headers, and side effects through the gateway.

## 22. Testing Data Minimization and Inference Resistance

| Test | Setup | Expected Outcome |
| --- | --- | --- |
| Cross-tenant object | User A requests Tenant B order | No object returned; `403`/`404` per policy, no existence leak. |
| Masking ≠ authorization | Unauthorized user requests masked payment method | No last-four digits or account metadata returned. |
| Field-level access | Support requests `internalRiskScore` | Value excluded, even via `fields`/`expand`. |
| Server serialization | ORM model adds `passwordHash` | Field absent from all public DTOs. |
| Null/omission semantics | Caller forbidden from reading `phone` | No existence leaked via `null`/hints outside policy. |
| Generic account recovery | Existing vs. nonexistent email | Uniform public response per contract; no obvious enumeration. |
| Query inference | Caller filters/sorts on sensitive field | Blocked or constrained to prevent attribute inference. |
| Count differencing | Two aggregate queries differing by one person | Cannot infer sensitive attribute beyond published policy. |
| Related object expansion | Expand `customer.paymentMethods` | No unauthorized links/IDs returned. |
| Cursor isolation | User A's cursor used by User B | Rejected or barred from accessing A's dataset. |
| Shared cache | A calls first, B calls same URI | B never receives A's response; `Cache-Control` verified. |
| Conditional GET | B sends ETag from A's resource | Never gets `304` signaling existence without permission. |
| Logs/traces | Request carries tokens, PII, reset codes | Sensitive credentials/PII absent beyond policy. |
| Gateway errors | Proxy returns HTML/5xx | Contains no user payloads, stack traces, or trust details. |
| Exports | Partner exports aggregate report | Excludes emails, phones, addresses if unneeded for purpose. |
| Webhooks | `order.paid` event retried | Minimal payload; no sensitive data dumped into DLQs/logs. |
| Timing | Repeated queries for existing vs. missing IDs | Exploitable gaps audited; monitoring/rate limits active; no impossible perfection promised. |
| Revocation | Support unassigned from case | Object/field read access ends within stated SLA. |

### 22.1. Combining Functional and Security Testing

A single JSON snapshot test never proves enumeration resistance. Test across **roles, tenants, resource states, token versions, filters, pages, and gateway responses**. Likewise, testing masking without testing authorization still misses BOLA/BOPLA.

### 22.2. Monitoring Data-Probing Behavior

Signals worth monitoring:

- Spikes in `404`/`403` across many resource IDs.
- Queries combining excessive filters or sweeping single parameters.
- Recovery/registration bursts from one source across many emails.
- Repeated `fields`/`expand` requests targeting unsupported attributes.
- Unusual cross-tenant cache/cursor probing.
- Sharp latency or unusual response ratios following a release.

Never log raw emails, customer IDs, or sensitive queries into metric labels to track these signals. Use aggregate keys, governed pseudonymous IDs, and authorized investigation workflows.

## 23. Case Study: Hiding Emails While Still Leaking Customer Status

### 23.1. Scenario

A B2B API returns tenant customer lists with `email` and `phone` omitted from responses. Later, developers add:

```text
GET /v1/customers?hasOutstandingDebt=true&includeTotal=true
```

The system authenticates partners but checks only `customers:read`, omits tenant scoping in the query, and permits filtering on sensitive financial attributes.

### 23.2. What Can Be Inferred

Partner A sees neither addresses nor phone numbers from Tenant B, yet by probing customer IDs and filters can discover:

- Whether a customer ID exists in the system.
- Whether that customer has unpaid debt.
- How many customers fall into a given financial tier.
- When data changes if queries repeat over time.

Dropping `email`/`phone` fails to fix this because **the flaw lies in object-level authorization and query semantics**.

### 23.3. Redesign

1. Enforce tenant predicates from trusted identity **directly in the query**, rejecting arbitrary tenant parameters.
2. Allow filtering, sorting, and aggregating only on fields the consumer is authorized to use.
3. Omit sensitive `totalCount` values when the use case does not need them; assess small groups and differencing if aggregates are exposed.
4. Separate public/partner summaries from internal financial views using distinct schemas/DTOs.
5. For out-of-scope resource IDs, return policy-safe errors and audit statuses, bodies, headers, timing, and linked endpoints.
6. Configure caches by scope and permission, never sharing cached representations across tenants.
7. Apply query rate/cost limits and monitor enumeration signals without logging raw PII.
8. Run contract/security tests across tenants, IDs, field projections, filters, exports, and webhooks.

### 23.4. Target Outcome

Partners query only permitted customers and attributes; pages, totals, sorts, links, and errors **never become cross-tenant leak channels**. Data minimization and authorization must work together from query execution through HTTP response.

## 24. Practice Exercises

**Exercise 1 — Masking or authorization?** User A lacks permission to view User B's card. The server plans to return `{"card":"****4321"}`. Why can masking the leading digits still be wrong?

**Exercise 2 — Minimal response.** A delivery list screen needs shipment ID, status, and recipient name. The API also returns birth date, email, and risk assessment notes. Propose a better representation.

**Exercise 3 — Null or omitted.** For a caller barred from reading phone numbers, what can `{"phone":null}` leak compared to omitting the field? Why is an explicit contract needed?

**Exercise 4 — 403 vs. 404.** A user GETs an order in another tenant. When is `404` appropriate over `403`? Which other channels still need protection?

**Exercise 5 — Account enumeration.** A recovery endpoint returns `404 EMAIL_NOT_FOUND` for missing emails and `200 EMAIL_SENT` for real emails. What is the risk? Propose a safer contract.

**Exercise 6 — Timing.** Even with identical recovery bodies, existing accounts take 300 ms while missing accounts take 10 ms. Can this be inferred? Why is `sleep(290ms)` not a complete fix?

**Exercise 7 — Filter inference.** An API omits `riskScore` from responses yet allows filtering `riskScoreMin=80` and returns IDs. Does info still leak?

**Exercise 8 — Counting results.** An API returns customer totals for small groups; callers can craft two filters differing by one customer. What is the risk, and how can it be limited?

**Exercise 9 — Fields/expand.** A client adds `fields=internalNotes` or `expand=paymentMethods`. Why is having those columns in the database not enough reason to return them?

**Exercise 10 — Shared cache.** A CDN caches profile GETs by URI, ignoring Authorization/caller context. Even with masked phones in the body, what goes wrong?

**Exercise 11 — Conditional GET.** User A holds a resource's ETag. Unauthorized User B sends `If-None-Match` with that ETag. May the server return `304` without checking permissions?

**Exercise 12 — Logs.** An API returns clean responses yet logs raw `Authorization` headers and request bodies holding OTPs. What are the risks and fixes?

**Exercise 13 — Pseudonymization.** A report swaps email for `PSE-123` while keeping a mapping table and exact transaction timestamps. Is the data truly anonymous?

**Exercise 14 — Webhooks.** An `order.paid` event sends full name, phone, address, and payment method to a partner needing only order ID and status. Propose a safer payload.

**Exercise 15 — Security vs. compatibility.** Legacy clients read `email` from a summary endpoint; an audit finds that field violates purpose limits. How do you migrate without continuing to leak data?

<details>
<summary>Answer Hints</summary>

1. Anyone barred from knowing a payment method exists must not receive suffixes; masking never replaces object/field authorization and still confirms existence.
2. Return only `shipmentId`, `status`, and `recipientDisplayName` per delivery permissions. Drop fields unnecessary for display from the DTO.
3. `null` can indicate the field was checked and is empty, while omitting the field prevents state inference under a clear contract. Establish consistent rules for missing vs. unauthorized data.
4. `404` can conceal existence per policy and RFC 9110. Still protect headers, bodies, response sizes, timing, query counts, caches, and other endpoints.
5. Callers can enumerate registered emails. Return uniform public responses such as `202` with conditional wording; control timing, quotas, and distinguishing metadata.
6. Yes, especially across multiple samples. Fixed sleeps do not eliminate jitter, caches, queues, and other signals; reduce branch disparity, process async, rate limit, and test realistically.
7. Yes. Returned IDs reveal which customers meet `riskScore ≥ 80`. Filters and sorts need authorization just like response fields.
8. Differencing lets callers infer an individual's attribute by comparing two nearly identical sets. Omit/restrict unnecessary counts, guard small buckets and overlapping queries; consider properly designed differential privacy for specialized statistical datasets.
9. Authorization must govern objects, fields, and relationships; database schemas never dictate API permissions. Use allowlists/projections and caller policies.
10. B can receive A's name, status, or private details; masked suffixes do not fix cross-user leaks. Enforce scoped cache policies/keys or disable shared caching.
11. No. Conditional GETs must check permissions before returning validators/`304`; a `304` can leak existence and version.
12. Log readers or leaked APM/backup data can reuse tokens/OTPs. Redact secrets at all layers, curb body logging, design minimal audits, and enforce retention/access controls.
13. No. Linkage/re-identification remains possible via mapping tables and auxiliary attributes; protect data according to residual risk.
14. Send `eventId`, `eventType`, `orderId`, `occurredAt`; partners fetch details via authorized APIs if genuinely needed. Webhook signatures never replace minimization.
15. Close the leak, notify consumers, provide an authorized representation for legitimate needs with a migration/version plan if required; never leave unauthorized fields active just for old clients.

</details>

## 25. Checklist When Releasing APIs Handling Private Data

1. **Purpose:** Does every endpoint have a clear access purpose; which fields do consumers truly need?
2. **Threat model:** Which entities, attributes, relationships, and inference channels need defense?
3. **Authentication:** Are credentials verified, never trusting self-declared identities or tenants?
4. **Authorization:** Are operation, object, field, relationship, and purpose enforced consistently?
5. **Tenant isolation:** Do queries, batch loaders, cursors, caches, and exports enforce trusted scope?
6. **Default deny:** Are new database columns kept out of responses by default?
7. **Masking:** Purpose-aligned, leaking no suffixes/metadata to unauthorized callers? Do field names clearly indicate masked values?
8. **Omission/null:** Does missing data differ consistently from forbidden-to-read data per policy?
9. **Enumeration:** Are registration, recovery, login, object lookups, error bodies, and timing safe from probing?
10. **Query inference:** Are filters, sorts, counts, facets, pagination, cursors, search, and GraphQL prevented from leaking hidden attributes?
11. **HTTP metadata:** Do `Location`, `ETag`, `Last-Modified`, `Link`, response lengths, and debug headers leak anything?
12. **Caching:** Are `Cache-Control`/`Vary` configured accurately, cross-user shared caches blocked, and permissions checked before `304`?
13. **Logs and traces:** Are raw tokens/secrets excluded, with PII present only when justified and properly governed?
14. **Exports/webhooks:** Are full objects withheld from third parties instead of blindly serialized, with clear retention and scope?
15. **Reliability:** Do rate limits, cost budgets, and probing alerts avoid creating bottlenecks or false positives locking out valid users?
16. **Tests:** Do suites cover multiple roles/tenants, fields, expands, counts, statuses, timings, gateways/caches, and concurrency?
17. **Compatibility:** Do privacy-driven schema changes include migration plans for valid use cases without keeping vulnerabilities open?
18. **Governance:** Are read permissions, audits, retention limits, deletion/revocation, and downstream controls defined?

## 26. References and Conclusion

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `403`, `404`, validators, conditional requests, and response metadata.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Cache-Control`, `Vary`, and response reuse conditions.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured public errors without leaking internal data.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): security schemes, response schemas, and per-operation representations.
- [OWASP API Security Top 10 (2023) — API1 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): protecting every resource/object from unauthorized access.
- [OWASP API Security Top 10 (2023) — API3 Broken Object Property Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/): restricting reading/writing unauthorized properties.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authentication, authorization, input validation, HTTP security, and sensitive data handling.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): reducing data exposure via application and audit logs.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): practices to reduce account enumeration in authentication/recovery responses.
- [NIST SP 800-122 — Guide to Protecting the Confidentiality of Personally Identifiable Information](https://csrc.nist.gov/pubs/sp/800/122/final): identifying, risk-assessing, and safeguarding PII.

**Key takeaway:** **Masking** cuts visible detail; **minimization** cuts data collected, processed, and emitted; **inference resistance** protects facts inferable from filters, counts, statuses, headers, timings, and caches. No technique replaces **object/field/relationship authorization, tenant isolation, and purpose-built API contracts**. A trustworthy API exposes strictly what callers are authorized and need to know—including via indirect signals.
