# Minimizing Sensitive Data in Requests, Responses, URLs, and Logs

## 1. The Problem: A Properly Working API Can Still Leak Data

An e-commerce system integrates with a shipping partner. To create a shipment, the partner needs the recipient's name, delivery address, and contact phone number. Yet if the API also sends date of birth, purchase history, login tokens, and writes the entire HTTP request to logs, a completely valid transaction still creates **multiple copies of sensitive data beyond the required purpose**.

Example of a design to avoid:

~~~http
POST /v1/shipments?customerEmail=demo%40example.invalid&apiKey=<secret> HTTP/1.1
Host: shipping.example.net
Content-Type: application/json

{
  "customerId": "cus-501",
  "fullName": "Example Recipient",
  "phone": "+84-000-000-000",
  "address": "Illustrative address",
  "dateOfBirth": "1990-01-01",
  "purchaseHistory": ["item-a", "item-b"],
  "internalRiskScore": 87
}
~~~

Each piece carries a distinct risk:

- `apiKey` in the URL can land in access logs, browsing history, proxies, traffic analyzers, or monitoring tools.
- `customerEmail` in the query string is likewise prone to logging even when not intentionally shared.
- `dateOfBirth`, `purchaseHistory`, and `internalRiskScore` have no demonstrated need in creating a shipment.
- If the partner echoes all that data back, the system spawns another copy on the response side.
- If the backend logs request/response bodies for “easy debugging,” copies spread into log storage, traces, dashboards, and support tools.

**A `201 Created` status code does not mean a transaction is privacy-safe.** An API can follow the protocol, authenticate cleanly, and enforce permissions while still collecting, transmitting, storing, and exposing far too much data.

This lesson belongs to the **“Authorization, Data Isolation, and Privacy”** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. Its goal is designing APIs as **inter-system communication contracts** where data flowing through requests, responses, URLs, and logs is bounded by purpose, permission scope, and lifecycle.

### Learning Objectives

After this lesson, you will be able to:

1. Classify sensitive data in APIs: **secrets, credentials, personal data, financial data, identifiers, and internal business data**.
2. Apply **data minimization** on both requests and responses.
3. Explain why **URL paths and query strings** are particularly unsuitable for tokens and sensitive information.
4. Design logs, traces, and error messages that provide **observability without duplicating secrets**.
5. Distinguish **authorization**, **masking**, **encryption**, **pseudonymization**, and **anonymization**.
6. Embed data minimization rules into OpenAPI, contract testing, multi-tenant security, and operations.

## 2. Foundational Principle: Process Only Data Needed for a Defined Purpose

**Data minimization** limits data collected, transmitted, returned, logged, stored, and shared to what is **proportionate to a specific purpose**.

Questions to ask for every field:

1. **Purpose:** Which function genuinely requires this field?
2. **Recipient:** Which service, role, or tenant should see this value?
3. **Granularity:** Is the exact value needed, or only a status, bucket, or summary?
4. **Duration:** Does it need long-term retention, or only single-request processing?
5. **Placement:** Should this field sit in the body, metadata, URL, or logs?
6. **Lifecycle:** When must it be deleted, obscured, or expired?
7. **Alternatives:** Can a reference ID or computed outcome replace raw data?

For example, a shipping partner needs the **delivery address for the current shipment**, not **all past addresses of the customer**. Analytics needs **order counts by region**, not individual names and phone numbers.

### 2.1. Minimizing Does Not Mean “Deleting Useful Data”

Stripping `deliveryAddress` from a shipment-creation request prevents the partner from **performing the job**. Proper minimization retains **the minimum sufficient data** for the function to work at required accuracy.

This demands per-use-case design rather than one universal field allowlist across every endpoint.

### 2.2. Concepts That Must Not Be Equated

| Concept | What It Solves | Does It Replace Minimization? |
| --- | --- | --- |
| **Authentication** | Verifies who the caller is | No |
| **Authorization** | Checks what resources/fields the caller may access | No; must still avoid returning excess data to authorized callers |
| **Encryption** | Protects contents from parties lacking decryption keys | No; authorized decryptors can still receive unnecessary data |
| **Masking** | Hides part of a displayed value | No; original data may still be processed/stored elsewhere |
| **Pseudonymization** | Replaces direct identifiers with codes linkable via extra info | No; data can still be identifiable |
| **Anonymization** | Removes identifiability robustly enough for the usage context | Hard to achieve; renaming a column does not make it anonymous |
| **Data minimization** | Limits volume, detail, and lifecycle of data by purpose | Independent design principle complementing the controls above |

**HTTPS is necessary but insufficient**: it protects data over TLS segments, whereas legitimate proxies and services still read and write data after TLS terminates.

## 3. Identify Sensitive Data Before Designing Schemas

Data can be sensitive inherently, in combination, under organizational rules, or by linkability to a person or organization. It is not only fields named `password` that need protection.

| Category | Examples | Risk When Propagated |
| --- | --- | --- |
| **Credentials / secrets** | Passwords, API keys, access tokens, refresh tokens, session cookies, private keys | API hijacking, impersonation, persistent unauthorized access |
| **Direct personal identifiers** | Names, emails, phone numbers, government ID numbers | Exposure, unwanted contact, identity theft |
| **Indirect identifiers** | Customer IDs, IPs, device IDs, stable subject IDs, linkable correlation IDs | Profile/behavior linkage when combined with other datasets |
| **Financial / payment** | Account numbers, payment details, transaction history | Financial exposure, fraud |
| **Location and schedule** | Home addresses, destinations, delivery schedules, coordinates | Intrusion into privacy and personal safety |
| **Health or special categories** | Medical info and other sensitive personal attributes | Severe personal impact and compliance duties |
| **Internal business data** | Cost prices, pricing formulas, risk scores, contracts, ops codes | Leakage of trade secrets or internal decisions |
| **Combined data** | ID + timestamp + address + behavior | Re-identification even when single fields look harmless |

**Classification depends on context.** An `orderId` may mean nothing to an outsider, yet paired with a public lookup endpoint it can reveal the buyer and purchased items. Opaque identifiers therefore still require permission checks and logging policies.

### 3.1. Map Owners and Data Flows

An integration API often spans multiple hops:

~~~text
Client application
    |
    v
CDN / API Gateway / WAF
    |
    v
Business service
    |         \
    v          v
Database      Queue / Event bus
    |          |
    v          v
Analytics     Worker / Partner
    |
    v
Logs / Traces / Dashboards / Support tools
~~~

Every node can spawn new copies. **Privacy cannot be protected solely by checking the final service's JSON response**; inspect the full request path, metadata, and copies made by middleware.

### 3.2. Maintain a “Field Inventory Table” per API

| Field | Purpose | Permitted Recipients | Appears in Logs? | Retention Period |
| --- | --- | --- | --- | --- |
| `shipmentId` | Shipment reconciliation | Authorized clients, carrier | Only if safe per policy | Per business lifecycle |
| `recipientPhone` | Delivery contact | Fulfillment service & authorized staff | Never log raw value | Per delivery policy |
| `deliveryAddress` | Delivery routing | Authorized order handlers | Never log verbatim | Per retention rules |
| `internalRiskScore` | Internal fraud control | Specific internal service/role | Aggregated metadata if needed | Per dedicated policy |
| `accessToken` | API auth verification | Verifying component only | **Never log raw** | Per token lifetime |
| `requestId` | Incident tracing | Authorized observability systems | Loggable after review | Per log retention |

This table is a **decision template**, not a default policy. Actual storage owners, legal/business bases, and retention durations must be determined by the organization.

## 4. Threat Model: Where Can Data Leak From?

When reviewing a request/response flow, check at least four leak vectors:

1. **Unintended exposure:** URLs appearing in browser history, load-balancer logs, monitoring tools, or analytics.
2. **Privilege bypass:** an authenticated user reading another user's or tenant's fields.
3. **Excess data accumulation:** multiple systems storing copies solely for debugging or analytics, magnifying blast radius during incidents.
4. **Over-retention:** unneeded data lingering in logs, backups, traces, snapshots, or test environments.

### 4.1. A Single Transaction Has Many Data Surfaces

| Surface | Example Leakable Data | Design Action |
| --- | --- | --- |
| **URL path** | Emails or ID numbers inside route segments | Use opaque IDs with authorization checks |
| **URL query** | Tokens, emails, phone numbers, search terms | Never include secrets; keep sensitive filters/bodies out where appropriate |
| **Request headers** | `Authorization`, `Cookie`, API keys | Protect, never log raw, avoid over-forwarding |
| **Request body** | Addresses, phone numbers, payment data | Accept only needed fields; enforce schemas and lifecycles |
| **Response body** | Excess customer details, internal fields | Field allowlists, field-level authorization |
| **Response headers** | `Set-Cookie`, temp URLs with tokens, cache metadata | Hide tokens; set proper cache policies |
| **Error responses** | Echoed input, SQL queries, stack traces, credentials | Stable error codes, sanitized details |
| **Access/app logs** | Raw URLs, headers, bodies, exception context | Allowlist-driven structured logs |
| **Traces/metrics/analytics** | Span attributes, labels, user identifiers | Constrain metadata, cardinality, and access |
| **Queues/backups/exports** | Full copies made for secondary jobs | Enforce purpose, encryption, retention, and deletion |

Even an “internal-network-only” request has all these surfaces. **Internal networks do not replace access controls or data minimization.**

## 5. Minimizing Request Bodies: Ask Only for Truly Needed Data

For `POST /v1/shipments`, compare two payloads.

**Do not send everything merely because the source system has it:**

~~~json
{
  "orderId": "ord-501",
  "customerId": "cus-501",
  "customerName": "Example Recipient",
  "customerEmail": "demo@example.invalid",
  "phone": "+84-000-000-000",
  "address": "Illustrative address",
  "birthDate": "1990-01-01",
  "pastOrders": ["ord-001", "ord-002"],
  "internalRiskScore": 87,
  "marketingPreferences": ["email", "sms"]
}
~~~

**A tighter delivery contract:**

~~~json
{
  "externalOrderId": "ord-501",
  "recipient": {
    "displayName": "Example Recipient",
    "contactPhone": "+84-000-000-000",
    "deliveryAddress": "Illustrative address"
  },
  "package": {
    "weightGrams": 1200
  }
}
~~~

The second payload **still contains personal data**, yet has far fewer fields and a clear purpose. If the carrier does not even need `displayName` or needs only a pickup-point code, trim further.

### 5.1. Do Not Use Internal Domain Entities as Default Request DTOs

A `Customer` entity in a database might contain:

~~~text
Customer
  - internalId
  - fullName
  - phone
  - address
  - birthDate
  - paymentRiskScore
  - passwordHash
  - lastLoginIp
  - marketingConsent
~~~

Serializing the whole entity to JSON for a partner causes **mass data exposure**. Use **use-case-specific request DTOs/schemas** with an allowlist of fields the recipient is permitted and required to process.

### 5.2. Reject Undeclared Fields

If an API expects only `recipient` and `package`, sending `internalRiskScore` should be rejected or handled under a documented policy. For strictly governed APIs, **rejecting unknown fields** catches clients transmitting excess data. Because strictness can affect forward compatibility when adding fields, design versioning and migrations accordingly.

**Never log excess fields “for convenience”** even when the server ignores them during business processing.

### 5.3. Use References Instead of Raw Data When Appropriate

Passing `deliveryAddressId` instead of the raw address can work if the partner is authorized and has a valid lookup mechanism when needed. Yet **IDs do not automatically neutralize data**:

- The partner must still be authorized to dereference the ID.
- IDs must not be guessable for unauthorized access.
- Retention and usage scopes still apply.
- Forcing extra API callbacks for data that could be passed safely once increases complexity and reliability trade-offs.

Minimization is an **architectural choice**, not just renaming fields.

## 6. Credentials in Requests: Headers Are the Right Place, Yet Still Need Protection

A bearer access token is typically sent in a header:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

This is far better than query parameters. Still, the `Authorization` header **remains sensitive**: reverse proxies, APM agents, or HTTP debug loggers will capture headers unless configured otherwise.

### 6.1. Headers Requiring Tight Control

- `Authorization`: bearer tokens, credentials, and auth material.
- `Cookie`: session IDs, CSRF tokens, or session state.
- `Set-Cookie`: may carry server-issued session credentials.
- `Proxy-Authorization`: proxy credentials.
- Application headers like `X-API-Key` or `X-Auth-Token` when used.

**Custom header names do not make credentials safer.** An API key in `X-API-Key` still needs TLS, permissions, rotation, encryption at rest, and log exclusion.

### 6.2. Scope, Audience, and Least Privilege

A token for reading orders might need only:

~~~text
audience: orders-api
scope: orders:read
tenant: tenant-a
~~~

This is a conceptual example, not a universal token payload. Tokens should never carry `orders:write` or `billing:admin` merely for deployment convenience.

**Least privilege limits blast radius if a token leaks**, while **data minimization limits what can be seen even when requests are permitted**. Both principles must work together.

### 6.3. Do Not Forward Tokens Unconditionally

A service receiving a user token must not forward that exact token downstream to every service. Validate audience, scope, and trust boundaries, and use token exchange/delegation where required by architecture.

**A token valid for Service A is not automatically valid for Service B.** Blind forwarding spreads secrets and creates confused deputy risks.

## 7. URL Paths and Queries: Not a Place for Secrets

A URL can be copied and persisted across many layers: browser history, bookmarks, proxy/gateway access logs, reverse proxies, APMs, analytics, crash reporters, screenshots, and redirects.

### 7.1. URLs to Avoid

~~~text
# Avoid: token in query string
GET /v1/orders?access_token=<secret>

# Avoid: API key in query string
GET /v1/orders?api_key=<secret>

# Avoid: email or personal data in path unnecessarily
GET /v1/customers/demo@example.invalid/orders

# Avoid: government ID and birth date in query string
GET /v1/eligibility?idNumber=<identifier>&birthDate=1990-01-01

# Avoid: sensitive search terms in public/logged queries
GET /v1/search?q=<sensitive-free-text>
~~~

Percent-encoding **is not security encryption**: `demo%40example.invalid` is still a trivially decoded email; a URL-encoded token remains usable if leaked.

### 7.2. Redesigning URIs and Transport

Instead of:

~~~http
GET /v1/customers/demo@example.invalid/orders HTTP/1.1
~~~

use:

~~~http
GET /v1/customers/cus-501/orders HTTP/1.1
Authorization: Bearer <access-token>
~~~

`cus-501` is an illustrative ID. Since this identifier still links to a real person internally, protect it with **object-level authorization**, rate limits, and logging rules.

If a query carries sensitive search terms unsuitable for URLs, consider a search endpoint using a request body:

~~~http
POST /v1/customers/search HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "email": "demo@example.invalid"
}
~~~

This is a **contract design trade-off**, not a rule that all personal data demands POST. Bodies avoid some URL logging surfaces, yet **can still be logged, collected, or forwarded downstream**, and POST differs from GET in caching, retries, and idempotency. Document these protocol impacts clearly.

### 7.3. Query Filters Can Also Be Personal Data

Parameters like `phone`, `email`, `address`, or `patientId` in URLs can identify individuals. Even `search=...` or `filter=...` can reveal personal details depending on content.

If some parameters truly must appear in queries, evaluate sensitivity, restrict permissions, govern logging, and cap retention—never treat “GET has no body” as license to dump everything into URLs.

### 7.4. Signed URLs and Temporary Download Links

A **pre-signed URL** may embed a temporary signature/secret in its query string to download a file. This is an intentional exception, yet **the URL becomes a bearer credential**: anyone holding it can perform the signed action unless further constrained.

When using signed URLs:

- Restrict scope, object, HTTP method, TTL, and permissions as tightly as needed.
- Avoid logging raw secret-bearing URLs in logs, tickets, or analytics.
- Avoid sending URLs over untrusted channels or auto-previewing apps.
- Plan revocation or re-issuance mechanisms for incidents.
- Never assume short lifetimes eliminate all risks.

### 7.5. `Referrer-Policy` Mitigates Some Leaks, Not URL Design

Web apps can set an appropriate `Referrer-Policy` to limit URL details sent in `Referer` headers during navigation. However, this **never erases copies already saved** in access logs, browser history, or analytics. **Keeping secrets out of URLs from the start** remains the stronger rule.

## 8. Minimizing Responses: Never Return the “Entire Entity” to Every Client

Responses can leak data even when requests are valid and the caller is permitted to view **part** of a resource.

A customer API should never return by default:

~~~json
{
  "id": "cus-501",
  "displayName": "Illustrative User",
  "email": "demo@example.invalid",
  "phone": "+84-000-000-000",
  "birthDate": "1990-01-01",
  "passwordHash": "<never-return>",
  "internalRiskScore": 87,
  "deletedAt": null,
  "adminNotes": "Internal note"
}
~~~

Even if `passwordHash` were masked, **that field does not belong in a public response schema at all**. Build a dedicated response DTO:

~~~json
{
  "id": "cus-501",
  "displayName": "Illustrative User"
}
~~~

When a client genuinely needs email for a valid use case, expose it via **controlled permission levels and endpoints/projections**, rather than including it everywhere by default.

### 8.1. Object-Level Authorization vs. Property-Level Authorization

Two distinct questions:

1. **May the caller view record `cus-501`?** — object-level authorization.
2. **If permitted, which fields may they receive?** — property/field-level authorization.

| Caller | Record View Permission? | Returnable Fields |
| --- | --- | --- |
| Customer viewing own profile | Yes | Appropriate profile fields after permission checks |
| Assigned delivery driver | Yes, for delivery context | Display name, delivery contact, delivery address |
| Regular support agent | Limited | ID, status, and suitably masked contact details |
| Fraud team with special privileges | Yes, per business role | Permitted internal risk assessment fields |
| User in another tenant | No | Neither record nor out-of-scope metadata |

**Filtering rows by tenant and then serializing all internal columns is insufficient.** An object in the right tenant can still hold fields restricted to specific roles.

### 8.2. Field Selection Is Not Authorization

An API supporting:

~~~text
GET /v1/customers/cus-501?fields=id,displayName,email
~~~

must never treat client-supplied `fields` as an authorization decision. The server must still validate every field against permitted sets; `fields=passwordHash` must be rejected or handled per policy, never becoming a bypass around response DTOs.

### 8.3. Safe Defaults When Schemas Evolve

If tomorrow an internal entity gains `fraudDecisionReason`, **public responses must not automatically expose the new field** simply because a serializer does `return entity`. Use explicit allowlists/projections and review schema changes for privacy impact.

A “non-breaking additive field” can still be a **security incident** if that field carries sensitive data.

## 9. Multi-Tenant: Isolate Data Before Returning Items, Counts, or Metadata

A request such as:

~~~http
GET /v1/tenants/tenant-a/orders/ord-501 HTTP/1.1
Authorization: Bearer <access-token>
~~~

must be checked against **identity + tenant + resource + action**. Clients can edit `tenant-a` to `tenant-b`; the server must never skip authorization because of the path.

### 9.1. Isolation Across Every Data Layer

Pseudocode example:

~~~text
principal = authenticateAccessToken(request)
assert principal is permitted to read tenant-a

order = repository.findOrderByIdAndTenant(
  orderId = "ord-501",
  tenantId = "tenant-a"
)

assert principal may read this order
response = projectAllowedOrderFields(principal, order)
return response
~~~

**Do not invert the order** by loading orders without tenant checks, serializing everything, and filtering in the UI. Data fetched from downstream services or caches must likewise pass equivalent controls.

### 9.2. Metadata Can Leak Too

A collection returning `items: []` alongside `totalCount: 15237` across all tenants leaks record counts outside the caller's authority.

Similarly:

- `hasNext` must be computed **after authorization filtering**.
- `nextCursor` must not embed readable cross-tenant data.
- Facet/filter summaries like `statusCounts` must count within authorized scope.
- Error messages must not confirm another tenant's resource exists if policy mandates concealment.

### 9.3. Never Substitute Masking for Authorization

Returning a Tenant B record with `email="***"` to a Tenant A user still leaks **IDs, statuses, counts, timestamps, or existence**. Masking never fixes missing object-level authorization.

## 10. Response Headers and Caches: Prevent Out-of-Scope Copies

Responses carrying personal data can be cached by browsers, CDNs, or proxies unless policies prevent it.

Example response aiming to prevent HTTP caching:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-7fa

{
  "id": "cus-501",
  "displayName": "Illustrative User"
}
~~~

`Cache-Control: no-store` instructs HTTP caches not to store the response; it **cannot prevent data from appearing in application logs, databases, screenshots, browser memory, or other observability tools**.

### 10.1. `private` and `no-store` Differ

| Directive | Conceptual Meaning | When to Consider |
| --- | --- | --- |
| `private` | Shared caches must not store response per rules; private caches may | Personal data safely cacheable on the user's own device |
| `no-store` | Caches must not store request/response within directive scope | Sensitive data requiring stricter cache prevention |
| `no-cache` | May store, but must revalidate before reuse per HTTP rules | Does not mean “do not store” |
| `max-age` | Freshness lifetime when caching is allowed | Weigh data updates and permission revocations |
| `Vary` | Cache distinguishes representations by listed request headers | Never replaces authorization or `private`/`no-store` |

**Authentication alone does not make caching safe** if gateways/CDNs are misconfigured or internal app caches omit proper scoping.

### 10.2. Never Share Caches Across Users and Tenants

If `GET /v1/orders` returns data dependent on an access token, a cache key containing only `/v1/orders` can serve User A's response to User B. Caches must follow HTTP rules and credential/tenant partitioning; for personal data, many APIs disable **shared caching** altogether.

Never put raw access tokens into visible/logged cache keys just to “separate users.” Use safe cache scoping instead of duplicating secrets in metadata.

### 10.3. Never Leak Secrets in Redirects and Response Headers

`Location` or `Link` headers can carry URLs. If a URL holds a temporary token, protect it like a credential. `Set-Cookie` carries session IDs; never log it verbatim or attach it to inappropriate responses.

## 11. API Errors Are Also a Data-Leak Channel

When a client sends a bad request, an unsafe design **echoes the whole body or stack trace** “to help debugging.”

**Avoid:**

~~~json
{
  "error": "Validation failed",
  "receivedRequest": {
    "email": "demo@example.invalid",
    "password": "<secret>",
    "paymentCard": "<sensitive-number>"
  },
  "sql": "SELECT ...",
  "stackTrace": "internal/module/path/..."
}
~~~

**Aim for stable error codes and minimal detail:**

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-recipient",
  "title": "Invalid recipient information",
  "status": 422,
  "code": "INVALID_RECIPIENT",
  "invalidParams": [
    {
      "name": "recipient.contactPhone",
      "reason": "Does not match published format."
    }
  ],
  "requestId": "req-7fa"
}
~~~

`code`, `invalidParams`, and `requestId` are **API-defined extension members**, not required fields of RFC 9457.

### 11.1. What Should an Error Response Contain?

- Appropriate **HTTP status**.
- **Stable error code** for client branching.
- **Field location** to fix when safe.
- **Concise message** helpful to humans without echoing secret data.
- **Request ID** for server-side tracing.
- **Retry guidance** when meaningful, without leaking out-of-scope quotas or resources.

### 11.2. Do Not Reveal Existence of Out-of-Scope Resources

For `GET /v1/customers/cus-501`, the server may need to return **403 Forbidden** or **404 Not Found** per policy when the caller lacks permission. Never return messages like “This customer has 7 orders, but you lack permission,” which leaks info.

### 11.3. Detailed Tracebacks Belong in Controlled Operations Channels

Never emit stack traces, server file paths, environment variables, tokens, or raw request payloads in error responses. Operators can investigate via request IDs and **sanitized logs** in access-controlled tools. Debuggability does not require putting internal details in public responses.

## 12. Logging: Do Not Log Verbatim Requests/Responses by Default

A debug middleware might say:

~~~text
log("request", request.method, request.url, request.headers, request.body)
log("response", response.status, response.headers, response.body)
~~~

This duplicates **sensitive URLs, Authorization headers, cookies, personal data, and proprietary business info**. The impact worsens when logs ship to third parties, grant broad viewing permissions, or outlive the source data.

### 12.1. Allowlist-Driven Structured Logging

A better-designed log event:

~~~json
{
  "event": "api.request.completed",
  "requestId": "req-7fa",
  "method": "POST",
  "routeTemplate": "/v1/shipments",
  "statusCode": 201,
  "durationMs": 124,
  "clientCategory": "partner",
  "responseBytes": 178,
  "outcome": "success"
}
~~~

Key points:

- `routeTemplate` is the **route pattern**, not a raw URL carrying IDs, emails, or queries.
- Zero raw `Authorization`, `Cookie`, `Set-Cookie`, or request/response bodies.
- `clientCategory` is a classification label, not a secret token/ID.
- `requestId` must be generated/validated cleanly—never use raw credentials as correlation IDs.
- Even low-sensitivity log fields can become personal data in combination; govern purpose, permissions, and retention.

### 12.2. Allowlists Beat Simple Blacklists

**Blacklisting** field names like `password`, `token`, `secret` easily misses:

- Custom headers like `X-Api-Key`.
- Newer fields like `recoveryCode`, `paymentReference`, `sessionAssertion`.
- Secrets embedded inside error strings or URLs.
- Sensitive values inside deeply nested objects or arrays.
- Case variations on header names.

**Allowlists** specify upfront which fields may be logged. Adding any extra field for investigation requires reviewing purpose, sensitivity, and retention.

### 12.3. Separate Application Logs from Security Audit Logs

**Application/operational logs** focus on latency, status, dependencies, request IDs, and error codes.

**Audit/security logs** may need **who did what, to which resource, with what outcome** for business and control needs. Yet audits must also be minimized:

~~~json
{
  "event": "order.approval.denied",
  "actorReference": "usr-301",
  "resourceReference": "ord-501",
  "action": "approve",
  "outcome": "denied",
  "reasonCode": "INSUFFICIENT_PERMISSION",
  "requestId": "req-7fa"
}
~~~

There is no need to store access tokens, passwords, or full order contents in audit events. `actorReference` and `resourceReference` remain linkable data and require proper access control and retention.

## 13. Tracing and Observability Must Also Minimize Data

Distributed systems collect **traces**, metrics, profiles, crash reports, and dashboards beyond standard logs.

### 13.1. Trace Attributes Risk Accidental Data Duplication

Avoid attaching raw URLs, request bodies, full headers, or emails to every span. Safer attributes include:

~~~text
http.request.method = POST
http.route = /v1/shipments
http.response.status_code = 422
error.type = INVALID_RECIPIENT
service.name = shipping-api
duration_ms = 124
~~~

Attribute names and conventions vary by observability tool; this illustrates data **safer than raw bodies**. `http.route` should use the **route template** wherever possible, avoiding paths holding personal data.

### 13.2. Baggage, Correlation, and Propagation

Distributed tracing propagates metadata across services via headers. Never put emails, tokens, phone numbers, or user profiles into **baggage** just because it propagates easily; that metadata travels to many services and telemetry vendors.

A random, properly validated opaque correlation ID is far safer. Since **IDs can still link requests to users**, govern telemetry access and retention too.

### 13.3. Metrics Labels and Cardinality

Avoid `customerEmail`, `phone`, `orderId`, or raw URLs as metric labels:

~~~text
# Avoid
api_requests_total{customerEmail="demo@example.invalid", path="/customers/demo@example.invalid"}

# Better
api_requests_total{route="/v1/customers/{id}",status="200"}
~~~

High-uniqueness labels also cause **high cardinality**, inflating metric storage costs and risking data exposure on dashboards.

### 13.4. Library and Proxy Logging Must Be Configured Too

Even when application code uses a safe structured logger, HTTP libraries, reverse proxies, API gateways, WAFs, service meshes, and APMs can still log raw queries/headers/bodies automatically. Review **every collection point**, not only the main handler code.

## 14. Redaction, Masking, and Pseudonymization: Pick the Right Tool

### 14.1. Redaction Removes Sensitive Info from Outputs

Suppose a raw request has:

~~~json
{
  "email": "demo@example.invalid",
  "accessToken": "<secret>",
  "note": "Illustrative user note"
}
~~~

A redacted record might be:

~~~json
{
  "email": "[REDACTED]",
  "accessToken": "[REDACTED]",
  "note": "[REDACTED]"
}
~~~

Better yet, if logs do not even need to know those fields existed, **omit them entirely from the start**. Redaction mitigates risk; it does not replace data minimization.

### 14.2. Masking Displays Partial Values

A support UI might display:

~~~json
{
  "phoneMasked": "***-***-1234"
}
~~~

Still, the “last four digits” can remain sensitive when combined with other records. Use masking only when **the viewer is authorized** and has a valid reconciliation need. Never treat masking as access control.

### 14.3. Plain Hashes Are Often Insufficient for Small-Domain Data

An email, phone number, or ID hashed directly with a public algorithm can still be **dictionary-attacked** or matched against common values.

If you need a stable log-correlation key without logging raw IDs, consider **HMAC with a protected, lifecycle-managed secret key** or tokenization via an authorized service. Even pseudonymous values can link behavior over time, so **protect them like sensitive data where appropriate**.

### 14.4. Anonymization Is Not Just Renaming Fields

A dataset that drops email while retaining birth date, postal code, delivery timestamps, and purchase history can still identify individuals through combination. Never call a dataset anonymous merely because `customerId` was swapped for a `uuid`.

### 14.5. Pattern-Based Secret Detection Is Not Enough

Regex or DLP scanners catch some tokens/secrets, yet miss custom formats. **Start with schemas and allowlists**, then use redaction/scanning as extra defense layers.

## 15. Lifecycle Limits: Retention, Deletion, and Access Scope

Even data needed at processing time **does not need to be kept forever**.

### 15.1. Purpose-Driven Retention Design

| Storage Location | Purpose | Questions to Settle |
| --- | --- | --- |
| Business database | Fulfilling orders/deliveries | Which fields kept, until when, under what basis? |
| Application logs | Debugging errors and ops | How many days retained; any bodies/secrets logged? |
| Security audit logs | Action control and investigation | Who may view, retention, and integrity guarantees? |
| Traces/APM | Performance analysis | Sampling rate, which attributes allowed? |
| Event queues / DLQs | Retries/reconciliation | Does payload hold PII; what TTL/deletion applies? |
| Data lake/analytics | Purpose-specific analytics | How far can data be aggregated/reduced/anonymized? |
| Backups/snapshots | Disaster recovery | Expiration, restore re-deletion, erasure handling? |
| Test environments | System testing | Using genuinely synthetic/anonymized data? |

**Retention must follow data type, purpose, and applicable obligations**, never an arbitrary “keep logs 365 days just in case.”

### 15.2. Access Rights for Logs and Operational Data

An operations engineer may need latency and error codes without needing delivery addresses. Separate roles for audit, production support, and security incident response; log access to sensitive artifacts where appropriate.

Logs shipped to third-party vendors require reviewing responsibilities, storage region, access controls, sharing, and deletion within contract limits.

### 15.3. Data Deletion Does Not Stop at the Primary Database

A deletion or retention-reduction request can impact **caches, search indexes, event queues, backups, telemetry, and partner copies**. Stakeholders must agree on what can be deleted, when, by what mechanism, and which lawful retention exceptions apply.

This is a **data lifecycle** problem, unsolvable by deleting one row from the source table alone.

## 16. Schemas and OpenAPI: Turning Minimization into Testable Rules

An API contract should publish exactly **which fields are accepted** and **which fields are returned**, rather than reusing one internal object across every operation.

Concise OpenAPI 3.1 example:

~~~yaml
openapi: 3.1.0
info:
  title: Shipment Integration API
  version: 1.0.0
paths:
  /v1/shipments:
    post:
      summary: Create shipment
      description: >
        Accepts only necessary delivery info.
        Never pass tokens in query strings or log raw request bodies.
      security:
        - shipmentsOAuth: [shipments:write]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateShipmentRequest'
      responses:
        "201":
          description: Shipment created
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ShipmentCreated'
        "422":
          description: Invalid input data
components:
  securitySchemes:
    shipmentsOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://login.example.net/token
          scopes:
            shipments:write: Create authorized shipments
  schemas:
    CreateShipmentRequest:
      type: object
      additionalProperties: false
      required: [externalOrderId, recipient, package]
      properties:
        externalOrderId:
          type: string
        recipient:
          type: object
          additionalProperties: false
          required: [displayName, contactPhone, deliveryAddress]
          properties:
            displayName:
              type: string
            contactPhone:
              type: string
            deliveryAddress:
              type: string
        package:
          type: object
          additionalProperties: false
          required: [weightGrams]
          properties:
            weightGrams:
              type: integer
              minimum: 1
    ShipmentCreated:
      type: object
      additionalProperties: false
      required: [shipmentId, status]
      properties:
        shipmentId:
          type: string
        status:
          type: string
          enum: [CREATED, QUEUED]
~~~

This is an **incomplete learning specification**: token endpoints, scopes, and URIs are examples. Real specs must add error schemas, execution permissions, quotas, validation, and further fields only when purpose is proven.

### 16.1. `readOnly` and `writeOnly` Are Not Firewalls

In OpenAPI/JSON Schema, `readOnly` and `writeOnly` annotations document directional field usage in requests/responses. However:

- `writeOnly: true` **does not automatically stop runtime serialization** of the value.
- `readOnly: true` **does not grant permission** for every caller to read the field.
- A field omitted from the schema **can still leak** if code serializes a raw ORM entity.

Use **DTO response mapping, authorization, and runtime tests**, not annotations alone.

### 16.2. Sensitive Policy Fields Should Not Appear in Default Responses

If an internal endpoint truly needs `internalRiskScore`, design a dedicated response and strict security policy—never put it in the shared `ShipmentCreated` schema saying “clients that don't need it can ignore it.”

### 16.3. Query Parameters Are Also Part of the API Contract

OpenAPI must specify paths, queries, headers, and input controls. Putting an `email` filter in a URL can be a bad data decision even if the YAML is syntactically valid. Contract reviews must evaluate **where data travels**, not just YAML syntax.

## 17. End-to-End Example: From Bloated Requests to Minimal Fulfillment Flow

Suppose System A handles sales, System B handles shipping, and System C stores telemetry.

### 17.1. Unoptimized Flow

~~~mermaid
flowchart TD
    A["A: Orders Service holds full profile"] -->|"POST: full customer object, token in URL"| G["API Gateway"]
    G -->|"Raw URL, raw headers/body"| LOG["C: Logs/APM"]
    G --> B["B: Shipping Service"]
    B -->|"201: echoes full customer info"| A
    B -->|"Raw error body"| LOG
~~~

Flaws:

1. More data from internal profiles is sent to the partner than the domain needs.
2. Tokens sit in URLs, raising leak exposure in logs and telemetry.
3. The gateway logs raw headers and bodies.
4. The response echoes all input data instead of returning only shipment ID and status.
5. Errors can repeat personal info or credentials.

### 17.2. Redesigned Flow

~~~mermaid
flowchart TD
    A["A: Orders Service"] -->|"Minimal DTO, Authorization header"| G["API Gateway"]
    G -->|"Route template, status, requestId"| OBS["C: Allowlisted Logs/APM"]
    G -->|"Authenticated, scoped request"| B["B: Shipping Service"]
    B -->|"shipmentId + status"| A
    B -->|"Error code + requestId, no PII echo"| OBS
    B --> POLICY["Policy-driven authz, retention, and deletion"]
~~~

Illustrative request:

~~~http
POST /v1/shipments HTTP/1.1
Host: shipping.example.net
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
X-Request-Id: req-7fa

{
  "externalOrderId": "ord-501",
  "recipient": {
    "displayName": "Example Recipient",
    "contactPhone": "+84-000-000-000",
    "deliveryAddress": "Illustrative address"
  },
  "package": {
    "weightGrams": 1200
  }
}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Location: /v1/shipments/shp-901
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-7fa

{
  "shipmentId": "shp-901",
  "status": "CREATED"
}
~~~

Log:

~~~json
{
  "event": "shipment.create.completed",
  "requestId": "req-7fa",
  "routeTemplate": "/v1/shipments",
  "statusCode": 201,
  "durationMs": 124,
  "outcome": "success"
}
~~~

**Never log raw `Authorization` or raw `recipient`.** B still receives the exact fields needed to deliver, while A avoids leaking birth dates, purchase history, or risk scores.

### 17.3. Lesson on Balance

If B must verify a phone number on delivery, it may need the real phone number. Do not mask it to `"***"` and break shipping. Instead, protect that phone number via **explicit purpose, tight permissions, HTTPS transport, controlled storage, and retention**.

Conversely, A needs only `shipmentId` and status for reconciliation; B should not echo contact details back. That is the **distinction between required input data and minimal output data**.

## 18. Checks Across Gateway, Application, and Downstream

A system spans multiple control layers:

~~~text
Client request
  |
  +-- Gateway: authenticate, rate limit, never log raw secrets
  |
  +-- Application: validate, enforce purpose, object/field authz
  |
  +-- Repository: tenant-scoped queries, tight field projections
  |
  +-- Downstream: receives only data under dedicated contract
  |
  +-- Response serializer: allowlist + cache policy
  |
  +-- Telemetry pipeline: structured allowlist, redaction, retention
~~~

**Defense in depth** is essential, yet never over-rely on one layer:

- The gateway may lack full field-level authorization rules.
- The application may not control proxy access logs.
- A serializer may filter fields while a message queue emits the full entity.
- A log pipeline may redact `password` while missing `refreshToken`.
- A frontend client may display few fields while holding the full response in browser memory.

### 18.1. Minimize as Early as Possible

Wherever feasible, **never collect unneeded data** in the first place. When receipt is unavoidable, do not copy it where it is not needed. End-of-pipeline redaction is a safety net, yet data may already have crossed multiple systems beforehand.

### 18.2. Schema Validation and Size Limits

Cap field counts, body sizes, JSON nesting depth, and array lengths. This supports **resource protection** and curbs excess collection, especially in PII-bearing payloads.

Never equate “rejected request” with “unlogged request”; gateways often log failed requests before handlers run. Apply telemetry safeguards right at the capture point.

## 19. Testing API Security and Privacy

A strong contract verifies not only “right status” but also **no leaked fields** across data surfaces.

| Test | Expected Result |
| --- | --- |
| POST shipment with minimal DTO | Accepts/forwards only required fields |
| Request attempts adding `internalRiskScore` | Rejected or ignored without processing per policy |
| Request puts `access_token` in query violating contract | Unsupported transport rejected; raw token never logged |
| `Authorization` header carrying token | Raw value absent from access/application logs |
| Response to regular client | Omits `passwordHash`, secrets, internal notes, unauthorized fields |
| Response to privileged role | Returns only purpose-authorized fields |
| Tenant A caller requests Tenant B record | Returns no item or unauthorized metadata |
| GET collection with unauthorized filter | `totalCount` and `hasNext` leak no cross-tenant records |
| Validation error response | Never echoes passwords, tokens, raw inputs, or stack traces |
| Proxy access log | Logs safe route template/segments, no sensitive raw queries |
| Trace spans and baggage | No raw bodies, emails, phone numbers, or tokens |
| Metrics labels | No stable user IDs, emails, or raw URLs as labels |
| User A's cached response | Never served privately to User B |
| ORM entity adds new column | Public response DTO does not auto-expose it |
| Telemetry SDK added | Full request/response body capture stays disabled by default |
| Production debug mode | Never exposes secrets or personal data |
| Retention expiry | Logs/traces/queues/snapshots expire per policy |
| Backup/restore | Deleted/minimized data handling procedure verified |
| Support access | Unauthorized staff cannot view raw data in dashboards |
| Secret rotation | Old credentials restricted/revoked per policy, absent from logs |
| Expired signed URL | Grants no access; URL not persisted out of scope |
| Downstream partner | Receives only contracted and authorized fields |
| Multi-tenant error response | Never confirms existence of unauthorized resources in `detail` |

### 19.1. Allowlist-Based Automated Testing

Response pseudocode:

~~~text
allowed = {"shipmentId", "status"}

response = POST /v1/shipments with valid request

assert response.status == 201
assert keys(response.json) == allowed
assert "passwordHash" not in response.body
assert "internalRiskScore" not in response.body
~~~

Telemetry pseudocode:

~~~text
invoke API with synthetic token and synthetic PII
collect test logs, traces and metrics emitted by every layer

assert syntheticToken is absent everywhere
assert syntheticPhone is absent everywhere
assert syntheticEmail is absent where not explicitly permitted
assert only allowlisted telemetry fields are present
~~~

Use **synthetic data** in test environments—never put real tokens or PII into test suites where they can leak through test reports.

### 19.2. Test Negative Cases Too

Test not only authorized roles, but also:

- Unauthenticated callers.
- Valid token in wrong tenant.
- Authorized object read lacking a specific field permission.
- Payloads with extra out-of-schema fields.
- Parse/validation failures.
- Timeouts, 4xx, 5xx, and exceptions.
- Services running with debug logging enabled.
- Cache hits/misses and stale responses.
- Exports, batches, streams, and pagination.

Error paths are frequently where raw inputs get echoed or logged verbatim.

## 20. Trade-Offs: Privacy, Observability, and Performance

| Decision | Benefit | Cost / Risk to Weigh |
| --- | --- | --- |
| **Skip body logging** | Cuts leakage risk | Requires well-designed error codes, request IDs, and safe reproduction tools |
| **Minimal response DTOs** | Less data transmitted/stored | Clients may need extra endpoints for specialized use cases |
| **Separate endpoints per role/use case** | Clear permissions and easier auditing | More contracts to maintain |
| **Keep PII out of URLs** | Closes many metadata leak vectors | Some searches move to POST with different caching/retry semantics |
| **Minimal token claims** | Limits identity exposure if token leaks | May require UserInfo or internal API lookups when authorized |
| **`no-store` for sensitive data** | Curbs HTTP caching | May increase backend request load |
| **Pseudonymous correlation IDs** | Traces requests without logging raw emails | Still linkable to behavior; requires protection |
| **Short retention** | Less lingering data | Shorter investigation window; match policy carefully |
| **Support UI masking** | Fewer people see raw values | Unsuitable for tasks truly needing full values |

**Good design never forces a choice between “log everything” and “fly blind.”** Achieve observability through statuses, error codes, route templates, timings, request IDs, and vetted metadata instead of raw payloads.

## 21. Common Misconceptions

| Misconception | Why It Is Wrong |
| --- | --- |
| “HTTPS means payloads can be logged in full.” | TLS protects data in transit, not copies in log stores |
| “Data in request bodies never leaks.” | Proxies, middleware, APMs, and debug logs can capture bodies |
| “Tokens in query strings are safe over HTTPS.” | URLs still appear in logs, browser history, and analytics |
| “Percent-encoding a token encrypts it.” | Percent-encoding decodes trivially |
| “Only passwords are sensitive data.” | Tokens, session cookies, addresses, emails, linked IDs, and internal data can all be sensitive |
| “Turning IDs into UUIDs makes them anonymous.” | UUIDs still link to individuals and support lookups |
| “Hashing emails makes them completely anonymous.” | Emails can be guessed or matched; linkability must be assessed |
| “Masked fields need no authorization.” | Metadata or records can still leak out of scope |
| “A user in the right tenant can view all tenant fields.” | Field-level authorization is still needed |
| “If the UI hides a field, it didn't leak.” | If it was in the response, the client already received it |
| “A 200 response means privacy succeeded.” | HTTP status does not check data minimization |
| “204/404 hides everything.” | Headers, timing, counts, and errors can still disclose info |
| “`no-store` prevents copies everywhere.” | Cache directives do not control logs, crash dumps, or custom stores |
| “A safe app logger means the whole system is safe.” | Proxies, WAFs, APMs, traces, and crash reporters can still capture data |
| “Deleting from DB deletes all copies.” | Backups, queues, telemetry, and partners may retain copies |
| “Audits must log the raw request for proof.” | Log actor, action, outcome, resource reference, and request ID instead |
| “OpenAPI `writeOnly` stops field leaks automatically.” | Requires serializer controls, permission checks, and runtime tests |
| “Compressed or Base64 data is unreadable.” | Compression and Base64 are not encryption |
| “Short-lived signed URLs aren't secrets.” | Within their validity window, URLs grant access |
| “End-of-pipeline redaction replaces minimization.” | Originals may already have passed through multiple systems beforehand |

## 22. Self-Check Questions

**Q1.** Why avoid putting `access_token` in query strings even over HTTPS?

**A:** Because URLs are copied outside the TLS tunnel into proxy access logs, browser histories, analytics, and traces. Use an appropriate credential transport—typically the `Authorization` header—and exclude that header from logs.

**Q2.** An API returns 20 fields in a response, and the UI displays 3. Is the response minimized?

**A:** No. The client still receives all 20 fields, widening exposure. Use purpose- and permission-scoped DTOs/projections on the server rather than hiding fields in the UI.

**Q3.** Does `tenantId` in the URL replace tenant authorization checks?

**A:** No. Clients can modify URLs. The server must verify identity, tenant, resource, and action at the application and data layers.

**Q4.** Why is `Cache-Control: no-store` insufficient to keep data out of logs?

**A:** `no-store` governs HTTP cache storage within its specification scope, not application logging, crash reports, databases, or custom telemetry.

**Q5.** Does logging raw request bodies make debugging better?

**A:** It may help in isolated cases, yet creates severe leakage risks. Use allowlist-driven structured logs, request IDs, error codes, and synthetic test data to reproduce issues; sensitive debugging exceptions require controlled procedures.

**Q6.** Is hashing a phone number directly before logging enough to call it anonymized data?

**A:** No. The value space is small enough to guess, and hashes still permit linkage. Pseudonymization/HMAC cuts some risks, yet still requires data and access governance.

**Q7.** A response returns `items: []` while `totalCount` counts across all tenants. Does that leak?

**A:** Yes. Aggregate metadata must also be computed after applying scope-accurate filters and authorization.

**Q8.** Does `writeOnly: true` in OpenAPI ensure a secret never appears in responses?

**A:** No. It is a contract annotation; runtime serializers must enforce exclusion and tests must assert it is never returned.

**Q9.** If a carrier genuinely needs the phone number, should we mask it to reduce data?

**A:** Not if doing so breaks delivery. Transmit the real number only when needed, to the right partner, over secure transport, with restricted access and retention.

**Q10.** When rolling out logger changes, where else should we check besides application logs?

**A:** Gateway/proxy access logs, APMs, distributed traces, metrics, WAFs, queues, crash reporters, dashboards, and export/backup pipelines.

## 23. Checklist for Minimizing Sensitive Data in APIs

- [ ] **Processing purpose** defined for every field in requests and responses.
- [ ] Fields classified: secrets/credentials, personal data, internal business data, and linkable identifiers.
- [ ] Request bodies use **use-case-specific DTOs**, never serializing whole internal entities.
- [ ] Excess fields rejected or handled per clear unknown-field policy.
- [ ] Tokens, API keys, and session credentials **never appear in URLs/paths/queries** absent an explicitly evaluated exception.
- [ ] `Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, and variants are excluded from logs verbatim.
- [ ] Bearer tokens carry minimal scopes, audiences, and permissions and are never forwarded blindly.
- [ ] URLs use authorized opaque IDs; emails and government IDs stay out of paths when unnecessary.
- [ ] Sensitive search/filter operations use suitable channels and log protections.
- [ ] Responses use **field allowlists** and field-level authorization; internal fields never return by default.
- [ ] ORM schema additions never automatically widen public responses.
- [ ] **Object-level authorization** enforced across tenant, user, and individual resource.
- [ ] `totalCount`, `hasNext`, error details, cursors, and headers reviewed for leaks.
- [ ] Proper cache headers configured (`private`, `no-store`, `Vary` as needed); shared-cache leaks prevented.
- [ ] Error responses use stable codes and minimal detail, **never echoing secrets, raw payloads, or stack traces**.
- [ ] Logging uses **structured allowlists**, never raw bodies/headers/URLs by default.
- [ ] Gateways, WAFs, APMs, tracing, metrics, and crash reporting align with the same policy.
- [ ] Metric labels and trace baggage exclude sensitive identifiers and high-cardinality values.
- [ ] Redaction, masking, and pseudonymization used properly without mistaking them for authorization.
- [ ] Data and logs define retention, access controls, deletion flows, and backup/replica rules.
- [ ] Signed URLs treated as credentials while valid; never shared or logged carelessly.
- [ ] OpenAPI documents request/response DTOs, security, and validation; the server enforces real policies.
- [ ] Negative tests cover cross-tenant access, unauthorized fields, extra inputs, validation errors, and log leaks.
- [ ] Synthetic secrets/PII used in tests and asserted **absent** from all telemetry.
- [ ] Changes to schemas, log policies, observability vendors, or data flows undergo privacy and compatibility review.

## 24. Summary

**Protecting sensitive data starts before data is ever transmitted.** Ask **who needs which value, for what purpose, in which place, and for how long**. Requests carry only needed business fields; responses return only fields the caller is permitted and needs to see; URLs exclude secrets and unnecessary personal info; and logs, traces, and metrics keep only policy-approved observability metadata.

**Authorization, tenant isolation, encryption, masking, and minimization are complementary layers**, not substitutes for one another. HTTPS does not protect an access log storing tokens. `writeOnly` in OpenAPI does not replace serializer controls. An empty `items` array does not prevent counts or cursors from leaking data. A system cannot claim “we don't store sensitive info” if copies sit in APMs, queues, or backups.

In integration API contracts, align clearly on **input/output schemas, permission scopes, caching policies, error rules, loggable metadata, retention, and negative tests**. That lets systems communicate effectively while shrinking leak surfaces and incident blast radius.

**Guiding references:** RFC 9110 (*HTTP Semantics*); RFC 9111 (*HTTP Caching*); RFC 6750 (*OAuth 2.0 Bearer Token Usage*); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1; OWASP API Security Top 10 (especially object/property-level authorization); OWASP Logging Cheat Sheet; NIST Privacy Framework. Endpoints, data, IDs, retention rules, and permissions in this lesson are illustrative examples that must be validated against real systems, contracts, and compliance requirements.
