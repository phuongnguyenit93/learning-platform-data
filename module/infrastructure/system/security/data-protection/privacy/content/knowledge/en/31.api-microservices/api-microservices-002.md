# Minimal Request Design in APIs and Microservices

In an **API and microservices** architecture, a request can travel from a user's application through an API gateway, authentication service, business service, event queue, and partner systems. If a request carries too much data, every intermediary risks becoming a place where unnecessary information is collected, copied, logged, or exposed.

**Minimal request design** (*data-minimized API requests*) means determining the exact information required for **a specific operation** and requesting, transmitting, processing, or storing only those fields. This is a direct application of **Privacy by Design** and the **data minimization** principle within the **SECURITY_DATA_PROTECTION_PRIVACY** module, where privacy protection spans the entire personal data lifecycle: from processing purpose, minimal collection, transparency, and sharing governance to retention, deletion, and exercising data subject rights.

This lesson focuses on **client-to-API requests and microservice-to-microservice requests**. Although the primary topic is inputs, responses, logs, traces, events, and derived data must also be considered because that is where request data continues to propagate.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Translate a business requirement into a **minimal list of data fields** by purpose, recipient, and processing stage.
2. Identify over-collected fields, server-derivable data, and sensitive data that must not travel via URLs, queries, headers, or logs.
3. Design API contracts using **allowlists**, controlled schemas, and rejection of undeclared fields to prevent *mass assignment* and data leaks.
4. Narrow data scope when calling microservices, partners, and publishing asynchronous events; apply task-based access control.
5. Test to prove that out-of-purpose data is not collected, transmitted, stored, or left lingering after deletion.

## 2. "Minimal" Is Defined by Operation and Purpose

Good design does not apply a rigid "as few bytes as possible" rule. It minimizes **information capable of revealing or linking to an individual**, while keeping enough to perform the operation accurately and safely.

For example, a shipping workflow typically has two distinct steps:

- **Estimating shipping fees:** only needs a geographic zone granular enough to calculate rates, server-determined item type/weight, and delivery speed selection.
- **Creating an actual waybill:** only then may it need the recipient's name, specific delivery address, and contact method, depending on the delivery model.

Collecting the full street address at the quote step increases the amount of personal data handled by APIs and multiple services before it is needed.

| Design Question | Example Decision |
|---|---|
| What result does this operation actually produce? | Returns an estimated shipping fee; does not create a waybill yet. |
| Which data fields directly affect the result? | Delivery zone code, delivery speed, package weight. |
| Which fields already exist on the server and are authorized for the operation? | Shopping cart in the user's session; client does not need to resend the entire cart. |
| Which fields can be coarsened while maintaining sufficient accuracy? | Region code instead of street-level address. |
| Which fields are only needed at a later step? | Recipient's name, phone number, full address. |
| Which fields create secondary risks? | Email, ID numbers, cookies, identifiers in URLs and logs. |
| Which fields are needed for authentication or abuse prevention? | Session context and controlled request IDs, handled under dedicated policies. |

**Important:** Fields omitted from the body can still exist in **session cookies, access tokens, IP addresses, headers, traces, logs, and linkable data**. Evaluating a minimal request must examine the entire HTTP request and the full system flow.

## 3. Before-and-After Example: Shipping Fee Quote

Suppose the client sends a quote request as follows:

```http
POST /api/shipping/quote HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "customer_id": "customer_123",
  "customer_name": "Simulated Customer",
  "email": "sample@example.test",
  "phone": "+84-000-000-000",
  "home_address": "Fictional simulated address",
  "date_of_birth": "1990-01-01",
  "cart_items": [
    {"sku": "item-1", "quantity": 2, "unit_price": 100000}
  ],
  "destination_country": "VN",
  "destination_region": "HCM",
  "delivery_speed": "standard",
  "is_admin": false
}
```

This is **illustrative sample data**, not real customer information. The request has multiple issues:

- Name, email, phone, detailed address, and date of birth have no direct relevance to a regional shipping quote.
- The client re-sends `customer_id` even though the server already identifies the subject from the login session; this creates opportunities to manipulate another person's data if authorization checks are missing.
- Client-provided `cart_items` and `unit_price` could be wrong or tampered with; the server should read trusted cart data from the authoritative business source.
- `is_admin` is an authorization decision; it must never be trusted from the request body.
- Every extra field can be automatically serialized into logs, traces, events, or partner payloads.

Redesigned input:

```http
POST /api/shipping/quote HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "destination": {
    "country_code": "VN",
    "region_code": "HCM"
  },
  "delivery_speed": "standard"
}
```

The server identifies the authenticated subject's cart, retrieves item weight/type from a trusted system, and calculates the regional rate. The system does not need the recipient's name at this step. If the service cannot compute fees from a region code alone, add **only** the exact detail required by the algorithm—such as a postal code at an appropriate granularity—after a necessity assessment.

The response should also be minimal:

```json
{
  "currency": "VND",
  "estimated_fee": 30000,
  "delivery_speed": "standard",
  "quote_expires_at": "2026-12-01T00:00:00Z"
}
```

Do not include the user profile, saved account address, purchase history, or internal data merely because the API has access to retrieve them.

## 4. Data Map of a Request Across Microservices

```mermaid
flowchart TD
    A["Client: region_code + delivery_speed"] --> B["API Gateway: TLS, auth, limits"]
    B --> C["Shipping Quote API: validate allowlist"]
    C --> D["Cart Service: get cart from server context"]
    D --> C
    C --> E["Rate Engine: only weight, region, speed"]
    E --> C
    C --> F["Client: fee and quote expiration"]
    C --> G["Log: event code, status, request_id"]
    H["Delivery system"] -. "Only when creating waybill, with valid purpose" .-> I["Recipient data needed for actual delivery"]
```

Every arrow is **a data-sharing boundary**. Even when all microservices belong to the same organization, forwarding user information to every service does not become necessary.

At each point, clearly document:

1. **Producer:** who owns the data and sends it?
2. **Consumer:** who receives it and which fields are needed to make a decision?
3. **Purpose:** what purpose is that field used for?
4. **Access:** what read/action operations is the request allowed to perform? Where are permissions verified?
5. **Lifetime:** does the service store, cache, log, emit events, or forward the data?
6. **Evidence:** what tests or records prove that redundant data does not cross the boundary?

Minimization does not mean starving a service of data needed for authorization, fraud detection, or audit obligations. Those purposes require their own contracts, roles, and appropriate retention periods.

## 5. Four Core Request Design Principles

### 5.1. Accept Only Fields Needed for a Single Operation

Instead of a giant shared `User` or `Order` object reused across all endpoints, create **dedicated DTOs/request schemas** for each action:

| Endpoint | Appropriate Input | Fields That Should Not Be Accepted by Default |
|---|---|---|
| `POST /shipping/quote` | Delivery region and delivery speed. | Name, email, home address, date of birth, entire cart. |
| `POST /orders/{id}/cancel` | Cancellation reason from a catalog if needed; order ID in path. | Copy of entire order and buyer profile. |
| `PATCH /profile/language` | New language code. | Full profile, role, email, access history. |
| `POST /auth/password-reset/request` | Minimal lookup info actually needed by the verification flow. | Old password, multiple unnecessary backup identifiers. |
| `POST /delivery/create` | Minimal recipient data for actual delivery. | Date of birth, occupation, preferences, non-delivery info. |

A `PATCH` updating a single attribute should not force the client to resend the entire profile. Reusing a database model as a request DTO easily opens the door to writing fields that only the server should control.

### 5.2. Use Server-Trusted Data

Some fields do not need to be resent by the client because they already exist in the authentication context or database:

- `subject_id`: determined via verified session or token; do not trust `user_id` in the body to select an arbitrary subject.
- `tenant_id`: taken from the verified tenancy context; if tenant switching is allowed, access to that tenant must still be verified.
- `role`, `is_admin`, `permissions`: security decisions from the authorization system, not user-settable fields.
- Price, inventory, resource ownership: read from trusted business sources at execution time.

Fetching information server-side is only valid when **aligned with purpose and access permissions**, not a license to automatically look up extra data. If an endpoint serves unauthenticated users, an opaque cart reference with restricted permissions can be used instead of forcing identification details to be submitted.

### 5.3. Reduce Granularity When Purpose Permits

If an algorithm only needs a province/city or delivery zone, accept a region code. If analytics only needs age brackets, do not request exact dates of birth. If only eligibility status is needed, consider evaluating it in the data-owning system and returning a purpose-valid result.

**Do not over-coarsen when doing so breaks decisions.** Regional shipping rates may require a specific postal code; healthcare may require exact information to ensure safety. Granularity choices must rely on actual requirements, risk assessment, and utility validation.

### 5.4. Do Not Collect "For Later Use"

Saying "we might need email/date of birth later" is not enough to include a field in a current request. When a new purpose arises, re-evaluate the processing basis, necessity, transparency, retention, sharing, and privacy impact before rolling out a new schema.

## 6. Minimal API Contract with OpenAPI

Example schema for `POST /shipping/quote`:

```yaml
openapi: 3.1.0
info:
  title: Shipping quote API
  version: "1.0.0"
paths:
  /api/shipping/quote:
    post:
      summary: Estimate shipping fee by region
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [destination, delivery_speed]
              properties:
                destination:
                  type: object
                  additionalProperties: false
                  required: [country_code, region_code]
                  properties:
                    country_code:
                      type: string
                      pattern: "^[A-Z]{2}$"
                    region_code:
                      type: string
                      minLength: 1
                      maxLength: 12
                      pattern: "^[A-Z0-9_-]+$"
                delivery_speed:
                  type: string
                  enum: [standard, express]
      responses:
        "200":
          description: Returns minimal quote result
        "400":
          description: Invalid request
        "401":
          description: Unauthenticated
        "403":
          description: Forbidden
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

A clear contract helps:

- Require every field to have a name, type, constraints, and purpose.
- **Reject unlisted fields** (`additionalProperties: false`) at both the parent level and nested objects.
- Constrain enums instead of accepting free-form strings that could be abused to store arbitrary data.
- Establish a baseline for API docs, code review, contract tests, and data-sharing policies.

**Limitation:** OpenAPI describes the contract, but it does not automatically make the runtime block fields. You must configure a matching runtime validator and test nested JSON, arrays, duplicate keys, null values, and all `Content-Type` variants accepted by the API.

## 7. Runtime Request Validation and Preventing Mass Assignment

**Mass assignment** occurs when an application binds request properties directly to an internal model, allowing clients to modify fields that should be server-controlled.

Incorrect example:

```typescript
// ANTI-PATTERN: do not implement this way.
async function updateUser(req: { body: Record<string, unknown> }) {
  // If body contains role/is_admin, privileged attributes may be overwritten.
  return database.user.update(req.body);
}
```

Instead, parse into a narrow request type, reject unlisted fields, and explicitly map into the allowed operation. The plain TypeScript example below illustrates a framework-independent validation layer; all values are synthetic:

```typescript
type QuoteInput = Readonly<{
  destination: Readonly<{
    country_code: string;
    region_code: string;
  }>;
  delivery_speed: "standard" | "express";
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function rejectUnknownKeys(
  obj: Record<string, unknown>,
  allowed: readonly string[]
): void {
  for (const key of Object.keys(obj)) {
    if (!allowed.includes(key)) throw new Error("INVALID_REQUEST");
  }
}

function parseQuoteInput(raw: unknown): QuoteInput {
  if (!isRecord(raw)) throw new Error("INVALID_REQUEST");
  rejectUnknownKeys(raw, ["destination", "delivery_speed"]);

  const destination = raw.destination;
  if (!isRecord(destination)) throw new Error("INVALID_REQUEST");
  rejectUnknownKeys(destination, ["country_code", "region_code"]);

  const country = destination.country_code;
  const region = destination.region_code;
  const speed = raw.delivery_speed;

  if (typeof country !== "string" || !/^[A-Z]{2}$/.test(country)) {
    throw new Error("INVALID_REQUEST");
  }
  if (typeof region !== "string" || !/^[A-Z0-9_-]{1,12}$/.test(region)) {
    throw new Error("INVALID_REQUEST");
  }
  if (speed !== "standard" && speed !== "express") {
    throw new Error("INVALID_REQUEST");
  }

  return {
    destination: { country_code: country, region_code: region },
    delivery_speed: speed
  };
}

// Controller: authentication middleware has verified the session/token.
// Does not accept customer_id, tenant_id, or price from input.
async function handleQuote(rawBody: unknown, ctx: {
  authenticatedSubjectId: string;
}) {
  const input = parseQuoteInput(rawBody);
  const cart = await trustedCartService.getActiveCartForSubject(
    ctx.authenticatedSubjectId
  );

  return trustedRateService.estimate({
    shippingZone: input.destination,
    deliverySpeed: input.delivery_speed,
    chargeableWeight: cart.chargeableWeight
  });
}
```

`trustedCartService` and `trustedRateService` are illustrative interfaces that must be implemented and authorized in a real system. The example only demonstrates **allowlist parsing and constructing a new downstream object**, not a complete production endpoint.

Beyond schema checks, the runtime must still enforce **authentication, object-level authorization, request length limits, rate limiting, consistent error handling, resource limits, and TLS**. Rejecting unknown keys reduces the risk of redundant data being silently processed; error messages must not echo raw bodies containing sensitive info.

## 8. Minimizing URLs, Queries, Headers, and Bodies

Personal data does not live solely in JSON bodies:

| Location | Risk Example | Design Approach |
|---|---|---|
| **URL path** | `/users/email@example.test/orders`; frequently lands in access logs, analytics, history. | Use appropriate references when needed; for actions on the logged-in user, consider `/me/orders` and resolve subject from context. |
| **Query string** | `?token=...`, `?phone=...`, sensitive search terms. | Never put passwords, reset codes, or secrets in queries; evaluate search inputs that may be logged or shared via intermediaries. |
| **Headers** | Authorization, Cookie, session ID, trace baggage containing identifying data. | Keep secrets only in their intended headers; block logging and do not blindly forward all headers to every service. |
| **Body** | Raw profile/order objects, future-use fields. | Purpose-driven DTOs, allowlists, length limits, runtime validation. |
| **Multipart/file** | Files containing EXIF metadata, GPS, out-of-scope content. | Accept only required file types, cap sizes, strip metadata, and assess content against purpose. |
| **Telemetry/traces** | Auto-instrumentation capturing full URLs, queries, bodies, tokens. | Record only route templates, status, duration, random IDs; configure redaction at the source and collector. |

**POST does not guarantee privacy simply because data is in the body.** Bodies can be logged by middleware, reverse proxies, APM tools, or debugging systems. HTTPS protects data in transit between appropriate endpoints, but does not automatically limit who receives it, what gets logged, shared, or how long it is kept.

When a sensitive operation requires sending data in the body, protection design must examine **the entire path** to downstream services and partners.

## 9. Minimization Principles in API Authentication and Authorization

Access tokens, sessions, and security contexts can also contain personal data. In microservices, a common mistake is issuing a JWT containing the entire profile and forwarding that token to every service.

### 9.1. Limit Claims and Audience

Only include claims in a token that are needed to **verify permissions within the intended scope**, for example:

- `sub`: subject identifier required for authorization checks, not an email or ID document number by default.
- `aud`: exact service or group of services permitted to accept the token.
- `scope`: permissions needed for the current operation, rather than broad permissions.
- `exp`: controlled expiration timestamp.
- `iss`: trusted issuer, used to verify origin.
- `tenant`: only if genuinely needed and must be verified.

Do not arbitrarily add addresses, phone numbers, dates of birth, or behavioral profiles to tokens. Signed JWTs ensure integrity when properly verified; **standard JWT payloads are not automatically encrypted** and can be read by any party receiving the token.

### 9.2. Do Not Forward Unnecessary Privileges

Some API gateways/microservices forward the user's raw token to all downstream services. If a receiving service does not need every scope/claim, consider token exchange, audience-scoped tokens, service identities, or a minimized authenticated context aligned with the authorization model.

If a downstream service truly needs to access data for an individual, enforce **object-level authorization**: a minimal identifier does not automatically grant permission to read every matching record. Avoid trusting client-passed `user_id`/`tenant_id` without authentication and corresponding authorization checks.

## 10. Data Across Service Boundaries: Send Only What the Recipient Needs

For instance, a shipping fee calculation service does not need `customerName`, `email`, or `phone`. Inter-service messages should contain only:

```json
{
  "shipping_zone": {
    "country_code": "VN",
    "region_code": "HCM"
  },
  "delivery_speed": "standard",
  "chargeable_weight_grams": 1500
}
```

Similarly, a notification service might need a contact address, but a performance analytics service should not receive contact data just to compute delivery durations.

### 10.1. Avoid the "Pass the Whole Object" Pattern

This integration style easily spreads PII:

```text
Order Service --> Payment Service: full Order + full Customer
Order Service --> Analytics: full Order + full Customer
Order Service --> Notification: full Order + full Customer
```

Design for each party's specific needs:

```text
Payment: amount, currency, transaction reference, method-required data
Analytics: event type and low-identifiability metrics, aggregated where sufficient
Notification: required contact channel + minimal notification content
Shipping: delivery recipient info needed only when actually creating a waybill
```

There is no **single universal minimal payload for all services**. Minimality depends on each consumer's purpose and permissions. For external partners, review required fields in their contracts/APIs; do not expand sharing to optional fields simply because the partner supports them.

### 10.2. Watch Asynchronous Events and Copies

Events like `order.created` may be retained long-term by multiple consumers, ingested into data lakes, or used to generate derived data. Therefore:

- Topic events should contain just enough data, rather than publishing the entire source object by default.
- Do not include email, address, or phone number in broad events when a controlled reference suffices.
- Define who may subscribe and process, for which purposes, retention periods, and deletion or de-identification capabilities.
- If a consumer needs additional info, design an access-controlled query with appropriate logging; do not turn a reference into an unrestricted lookup gate.
- Check dead-letter queues, retry stores, event replays, snapshots, caches, analytics, and backups, as they also retain data.

A single random ID may reduce direct identifier exposure, yet **still allow behavioral linkage** when reused consistently across multiple events. It is not anonymized data by default.

## 11. Managing Data Across the Full Lifecycle

The goal of "minimal requests" fails if data removed from an API is still stored from another source in the same flow.

| Stage | Control Question | Verification Method |
|---|---|---|
| **Design** | What is the purpose of each field? Can less granular data be used? | Field – purpose – recipient – retention matrix. |
| **Collection** | If the client sends extra fields, does the new request reject them? | Validation, contract tests, SDK/telemetry inspection. |
| **Processing** | Does the service silently fetch extra profile/metadata out of purpose? | Dataflow review, tracing without sensitive payloads. |
| **Sharing** | Do downstream services and partners receive only task-necessary info? | Payload and recipient inventory, per-service contracts. |
| **Retention** | Do logs, caches, queues, events, databases, and copies have proper TTLs? | Retention matrix, cleanup jobs, deletion tests. |
| **Transparency/subject rights** | Can collected fields be explained and valid requests fulfilled? | Privacy notice, processing records, subject rights workflow. |
| **Re-evaluation** | Are reviews triggered when adding fields, SDKs, purposes, or partners? | Change checklist, risk assessment/DPIA where appropriate. |

Laws may require retaining certain data to execute transactions, prevent fraud, or demonstrate compliance. When so, clearly record the basis and retention period; you can still restrict **which services receive the data** and **the level of detail at each stage**.

### 11.1. Retention and Deletion

Removing a field from new requests does not delete data already present in logs, traces, caches, event queues, backups, or derived datasets. When narrowing a schema, assess:

1. In which stores is legacy data currently located?
2. Is there a basis to retain it, or must deletion/de-identification be applied per policy and applicable requirements?
3. Are copies stored with partners/vendors?
4. Can data subject requests be located and fulfilled?
5. Do legacy consumers still require removed fields; are contract migration and reasonable sunsetting needed?

Selective deletion in backups and event stores can be technically constrained; design lifecycles and handling policies upfront, and avoid promising instant physical deletion in every circumstance.

## 12. Logging, Monitoring, and Error Responses Must Also Be Minimal

An error can cause middleware to dump the entire request body or `Authorization` header. An authentication message might return too much information, helping an adversary enumerate existing accounts. Minimal request design must be paired with operational output controls.

**Logging example to avoid:**

```text
POST /api/shipping/quote failed; body=<entire request>;
Authorization=Bearer <secret>; Cookie=<session>
```

**Operational purpose-driven log example:**

```json
{
  "event": "shipping.quote_rejected",
  "reason_code": "INVALID_REQUEST",
  "status": 400,
  "service": "shipping-api",
  "route": "/api/shipping/quote",
  "request_id": "random-test-correlation-id"
}
```

Technical notes:

- Do not log bodies, tokens, cookies, query strings, and error messages that may contain private data.
- Use a `route template` instead of the full URL in logs and traces.
- Control metric labels and span attributes; avoid emails, user IDs, or tokens as labels.
- Generate or validate request/correlation IDs from a trusted source with length limits; do not let clients inject arbitrary PII strings as cross-system keys.
- Return standardized error codes; do not echo raw inputs in error responses or support tickets.
- Monitor schema changes, log exports, and anomalous data access.

Minimizing data in logs does not remove security audit requirements. For actions requiring subject traceability, use a **separate audit stream** with protected identifiers, access controls, and appropriate retention periods.

## 13. Testing Minimal Requests

### 13.1. Contract-Based Testing

For the quote request, build a test suite:

| Scenario | Expected Result |
|---|---|
| Send only valid `destination` and `delivery_speed` | Request validates properly and passes to business logic. |
| Send extra `email` | Rejected due to out-of-schema field; error message does not reflect the email value. |
| Send extra `is_admin: true` | Does not affect permissions, rejected; server does not map the field onto the model. |
| Omit `country_code` or `region_code` | Rejected due to missing rate-calculation data. |
| `delivery_speed` contains an arbitrary long string | Rejected as outside enum; does not land in raw logs. |
| Send another user's `tenant_id` | Untrusted; endpoint takes tenant solely from verified context and checks permissions. |
| Client sets arbitrary `cart_items`/prices | Request rejected; price and cart are determined from trusted server sources. |
| Enable APM/proxy logging | Produces no copies of sensitive bodies/headers in logs, traces, or alerts. |
| Payload shared with rate engine | Sees only region, speed, weight, and allowed fields. |

Tests **must inspect actual payloads between services**, not just objects declared in code. At runtime, libraries may automatically attach headers, context, or metadata.

### 13.2. Sample Code for Checking Extra Fields

```typescript
const valid = {
  destination: { country_code: "VN", region_code: "HCM" },
  delivery_speed: "standard"
};
const forbidden = {
  ...valid,
  email: "synthetic@example.test",
  is_admin: true
};

// parseQuoteInput is the illustrative function from Section 7.
parseQuoteInput(valid); // PASS
try {
  parseQuoteInput(forbidden); // Must fail
  throw new Error("Unexpectedly accepted forbidden fields");
} catch (err) {
  if (!(err instanceof Error) || err.message !== "INVALID_REQUEST") {
    throw err;
  }
}
```

This test example only proves the parser rejects two additional fields. Real testing requires a staging environment / synthetic data while inspecting network traffic, downstream requests, logs, caches, events, and responses. Never put real personal data into fixtures, screenshots, or bug reports.

### 13.3. Testing Contract Changes and Permissions

Beyond normal cases, test:

- **Nested objects/arrays:** disallow new fields sneaking through `metadata`, `attributes`, `items`.
- **Invalid types:** `null`, boolean, number instead of string, very long strings, special characters.
- **Duplicate keys and content types:** ensure HTTP/JSON parsers behave consistently; prevent parsing discrepancies between gateway and service.
- **Wrong login / cross-tenant:** verify data access permissions independently of body, path, or object IDs.
- **Version changes:** when fields are removed, ensure legacy contracts do not keep spreading data without a transition plan.
- **Malformed requests:** validation messages and logs must not echo sensitive data.
- **Rate and size limits:** prevent abusing small APIs for bulk data enumeration or overload.

## 14. Trade-Offs Worth Explaining

### 14.1. Passing Reference IDs vs. Full Data

**References** reduce fields crossing the network and avoid duplicating full records, but they can still be personal identifiers, linkable across systems, or guessable. Use unpredictable IDs, restrict lookup permissions by object and purpose, and apply appropriate scopes and lifetimes.

**Full data** may be required for a consumer actually processing a transaction, but should be restricted to specific endpoints and times; do not broadcast it into broad events or analytics channels.

### 14.2. Client-Side vs. Server-Side Computation

Computing on the client can avoid transmitting sensitive data when the algorithm permits and server verification is unnecessary. However, the client is not a trusted source for pricing, permissions, and resource state. Choose where to compute based on **correctness, security, and data reduction**, rather than sending everything to the server by default.

### 14.3. Batching Multiple Steps vs. Step-by-Step Requests

An API accepting the full profile upfront may reduce round-trips but collects data too early. Splitting into steps as needed reduces data exposure; however, if splitting too finely leaks extra information via logs or inflates unnecessary requests, re-evaluate holistically.

### 14.4. Does Restricting Free-Text Fields Hurt User Experience?

A free-text `notes` field can end up containing health information, addresses, or arbitrary secrets. Replace with structured selection lists whenever possible. If the business truly needs notes, enforce a maximum length, warn against inappropriate content, and control storage/sharing, access permissions, and retention.

## 15. Metrics and Implementation Evidence

Progress can be tracked with the following metrics:

| Metric | Meaning | Limitation |
|---|---|---|
| Personal fields per request type | Shows collection level at entry points. | Field counts do not fully reflect each field's sensitivity. |
| Number of recipients per sensitive field | Shows the data-sharing surface area. | Must include logs/queues/backups and third parties. |
| Rate of requests blocked due to out-of-schema fields | Detects outdated clients or out-of-purpose data submission. | Does not confirm all collection sources are controlled. |
| Percentage of contracts with clear purpose/owner/retention | Measures API governance quality. | Documentation must match actual implementation. |
| Sensitive fields detected in sampled logs/traces | Points to leaks requiring remediation. | Scanners can miss items and do not replace source controls. |
| Authorization and downstream payload test results | Proves forbidden fields do not cross boundaries. | Only valid for tested scenarios and environments. |

An approval record should store **schema version, purpose, data owner, allowed fields, necessity rationale, recipients, TTL, tests, residual risks, and decision**. Where a privacy impact assessment applies, this record serves as useful input for evaluating collection scale, linkability, and impact on data subjects.

## 16. Common Mistakes

| Mistake | Why It Is Risky | Fix |
|---|---|---|
| "Using HTTPS is enough." | HTTPS does not stop redundant data from entering services, logs, or partners. | Minimize by purpose and control the entire chain. |
| "We don't store extra fields, so accepting them is fine." | Requests can still be logged, queued, traced, or forwarded. | Do not request/accept extra fields right at the entry point. |
| "Reuse the database entity for requests." | Invites mass assignment, leaks internal fields, hard to control changes. | Separate DTOs and schemas per endpoint. |
| "A random ID is anonymous." | IDs can link behaviors or be mapped back from other systems. | Assess linkability risk, scopes, permissions, and lifetime. |
| "Gateway authenticated it, so every service trusts the body." | Authentication does not replace resource authorization and input validation. | Verify context, tenant/object authorization, and inputs at boundaries. |
| "Removing a field from the API means the data is gone." | Logs, events, caches, and backups may still hold the data. | Map lifecycles, retention, and delete per policy. |
| "Just describing the schema in OpenAPI is enough." | Runtime may ignore `additionalProperties` or auto-deserialize full objects. | Enforce at runtime and run integration checks. |
| "Only minimize fields at the gateway." | Microservices may still fetch full profiles themselves. | Apply minimization at every boundary and task. |

## 17. Applied Scenarios

### Scenario A — Promotion Eligibility Check Service

A marketing service needs to know whether an order is eligible for a promo code. The development team proposes sending the customer's entire personal info, purchase history, and address from the Order Service.

**Design approach:** Identify the required rules, such as order type, total order value, and allowed condition groups. If eligibility requires account data, consider having the data-owning service return **an eligibility result** or a small controlled attribute set; do not copy the full profile by default. Check access permissions and business rule fairness.

### Scenario B — Mobile App Sends `is_admin`

A mobile client sends `{ "language": "vi", "is_admin": true }` to a language update endpoint. The server only uses `language` when writing to the database and ignores `is_admin`.

**Design approach:** Out-of-schema requests should be rejected in a controlled manner so extra fields cannot be processed, logged, or forwarded by another code version. Create a contract containing only `language`, validate type/enum, log error codes instead of bodies, and add anti-mass-assignment tests.

### Scenario C — URL Query Containing Phone Number

A system uses `GET /search?phone=...` to look up customer profiles. Proxies and APM store full URLs for 90 days.

**Design approach:** Re-evaluate the search purpose and the level of data actually needed. If looking up sensitive information is required, use a properly protected endpoint/flow, enforce access controls, remove sensitive values from URLs and telemetry, and reduce retention per policy. Switching to a controlled POST body **does not replace** logging and authorization controls.

### Scenario D — Creating a Waybill

At waybill creation, the shipping partner needs the recipient's name, contact number, and detailed address; the earlier quote only needed the region. The team wants to use a single endpoint collecting all data upfront at quote time.

**Design approach:** Split the contract by the two purposes. Collect delivery recipient data only when delivery is actually confirmed, send only fields required by the partner, and restrict recipients and retention durations. Update data notices and subject rights workflows when third parties are involved.

## 18. Pre-Release Design Checklist

- [ ] Documented the **specific purpose** of the endpoint and the business decision it serves.
- [ ] Every field evaluated for necessity; data safely derivable on the server is not arbitrarily resubmitted by the client.
- [ ] Per-operation DTO/contract; `additionalProperties: false` or equivalent **enforced at runtime**, including nested objects.
- [ ] Authorization/tenant/role fields do not trust self-declared body values; resource-level authorization enforced.
- [ ] Avoided sensitive data in URLs/queries; protected headers, bodies, multipart uploads, and metadata.
- [ ] Each service/downstream/partner receives only fields needed for its purpose, with dedicated permissions and retention.
- [ ] Tokens have minimal audience, scopes, and claims; do not put full personal profiles into standard JWTs.
- [ ] Logs, traces, alerts, caches, and events do not automatically copy requests containing sensitive data.
- [ ] Retention/deletion policies exist for generated data, along with mechanisms to fulfill subject rights where applicable.
- [ ] Transparency notices, sharing governance, and privacy impact assessments documented where needed.
- [ ] Tested for extra fields, mass assignment, authorization, nested payloads, validation errors, and downstream flows.
- [ ] Designated schema owner and approval process when adding new fields or changing purposes/recipients.

## 19. Core Takeaways

**A minimal request is a request carrying only enough information for one authorized action, at the right time, for the right recipient.** Achieving this requires early design decisions: separating contracts by purpose, never trusting client-sent privileged fields, transmitting only necessary data between microservices, and checking all copies in logs, caches, events, backups, and partner systems.

When considering adding a field to an API, ask yourself: **"To perform this operation, what exactly does the service need to know; is there a less identifiable way; who can read that information; and when is it no longer needed?"** The answers must be reflected in schemas, runtime code, tests, and data governance records.

### Further Reading

- **OWASP API Security Top 10** — risk categories covering authentication, object/property-level authorization, and resource consumption in APIs.
- **OpenAPI Specification 3.1** — API contract specification and JSON Schema structures for validation.
- **OWASP Mass Assignment Cheat Sheet** — techniques to prevent uncontrolled mapping between requests and internal models.
- **NIST Privacy Framework** — methodology for managing privacy risks when designing and operating systems.

Technical standards guide implementation; requirements on processing basis, notices, sharing, retention, deletion, and data subject rights must be aligned with applicable laws and organizational policies.
