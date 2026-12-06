# Identifying the API Attack Surface and Trust Boundaries

## 1. An API Is Both a Communication Contract and an Entry Point for Untrusted Data

Suppose a sales platform exposes an API for shipping partners to create shipments, look up statuses, and receive notifications. The API clearly documents `POST /v1/shipments`, the JSON schema, HTTP status codes, and pagination. However, a single endpoint that allows reading another partner's shipment, a URL field that causes the server to connect to an internal address, or a webhook that does not verify its signature can severely compromise data and the system.

To design a secure API, you must first answer:

1. **Which assets need protection?** Customer data, orders, secrets, state-mutation capabilities, processing capacity, availability, and message integrity.
2. **Which inputs and interaction points can be abused?** URLs, query parameters, bodies, headers, files, tokens, webhooks, queues, outbound connections, and even administrative ports.
3. **Which components does data flow through?** Clients, CDNs, gateways, services, databases, caches, message brokers, and third parties.
4. **Where does information cross from a less trusted domain into a higher-privilege domain?** Those are the **trust boundaries** that must be verified and controlled.
5. **Who is responsible for verifying what at each boundary?** Do not let a single authentication layer create the illusion that all downstream data is automatically safe.

In the chapter **Protecting APIs Against Untrusted Input and Traffic** of the `INTEGRATION_API_FUNDAMENTALS` module, this lesson focuses on scoping protection. Techniques such as authentication, authorization, validation, rate limiting, HTTP security, and testing are only truly effective when placed **at the exact point where data crosses a trust boundary**.

> **Foundational Principle:** A request may come from a logged-in client, travel over HTTPS, and carry schema-valid JSON, yet the data or action inside must still **never be implicitly trusted**.

## 2. Distinguishing Attack Surface, Entry Points, and Trust Boundaries

### 2.1. What Is the Attack Surface?

The **attack surface** is the set of communication points, components, and behaviors with which an actor can interact to affect the **confidentiality, integrity, or availability** of a system. It is broader than a list of public URLs.

Examples of an API's attack surface include:

- Business endpoints such as `GET /v1/orders/{id}`, `POST /v1/shipments`, and `PATCH /v1/shipments/{id}`.
- Request structure: path parameters, queries, headers, cookies, JSON bodies, multipart uploads, and large messages.
- Authentication mechanisms: API keys, bearer tokens, TLS/mTLS, session cookies, webhook signatures, and token re-issuance steps.
- Indirect resources: downloadable files, signed URLs, object storage, callback URLs, and embedded documents.
- Asynchronous channels: webhooks, message queues, event streams, batch imports, and scheduled jobs.
- Operational interfaces: admin dashboards, debug/metrics endpoints, gateway configurations, CI/CD, and secret managers.
- **Outbound connections from the server** to internal services or partner systems.

An endpoint accessible only within an internal network still has an attack surface if other workloads, partners over VPN, operators, or a compromised component can send data to it.

### 2.2. What Is a Trust Boundary?

A **trust boundary** is the point where data, identity, or an action request passes between two zones with **different privilege levels, origins, or assurance levels**. When crossing a boundary, assumptions on the source side must be **re-verified according to the receiving side's requirements**.

Examples:

| Communication Step | Boundary Crossing Point | Why Control Is Needed |
| --- | --- | --- |
| Partner application → API Gateway | Internet/partner → public infrastructure | Clients control many parts of the HTTP request |
| Gateway → business service | Edge zone → service zone | Identity headers can be spoofed if not normalized by the gateway |
| Shipments Service → Orders Service | One service identity → another service | A service identity does not by itself prove authorization over a customer's order |
| Service → database | Interpreted input → data read/write privileges | Prevent injection, cross-tenant queries, and unauthorized business writes |
| Service → message broker | Request data → asynchronous event | Requires event contracts, publish permissions, and deduplication |
| Worker → partner callback URL | Server infrastructure → externally influenced destination | Must prevent connections to disallowed targets and control outbound data |
| Admin/operator → production configuration | Operator → high administrative privilege | Requires MFA, authorization, approval, audit logs, and change management |

**Boundaries do not necessarily align with subnets, containers, Kubernetes namespaces, or hostnames.** Two services in the same cluster may hold different privileges; a public gateway may be permitted to validate tokens but must not directly modify inventory.

### 2.3. Four Concepts Often Confused

| Concept | Answers the Question | Not Synonymous With |
| --- | --- | --- |
| **Data provenance** | Where did the information come from? | The content is guaranteed accurate or safe |
| **Identity** | Who has the subject been verified to be? | The subject is authorized to perform every action |
| **Authorization** | What is the subject allowed to do with this object? | Their data contains no malicious content |
| **Validation** | Does the data satisfy the contract's format and constraints? | The action is permitted or the service still has sufficient resources |

A partner authorized to create shipments may intentionally or accidentally send a very long string, a malformed URL, or an order ID belonging to another party. The API must verify **provenance, permissions, data, and resource usage**.

## 3. Building an End-to-End Example System

Assume there are four flows:

1. A partner calls `POST /v1/shipments` to create a shipment for an order.
2. A partner calls `GET /v1/shipments/{shipmentId}` to view its status.
3. A carrier sends `POST /v1/webhooks/carrier-events` to report pickup or delivery.
4. The platform sends notifications to a callback URL pre-registered by the partner.

An illustrative shipment creation request:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Idempotency-Key: create-SHP-9027
Content-Type: application/json
Accept: application/json

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "pickupAddressId": "ADDR-81",
  "packages": [
    {"weightGrams": 800},
    {"weightGrams": 1200}
  ]
}
```

The strings, URLs, IDs, and rules in this example are for instructional purposes only; they are not credentials or data from a real system.

### 3.1. Data-Flow and Boundary Diagram

```mermaid
flowchart LR
    subgraph EXT["External / untrusted-by-default domain"]
        C["Consumer / partner"]
        P["Carrier webhook sender"]
        R["Partner callback endpoint"]
    end
    subgraph EDGE["Ingress boundary: Edge"]
        G["API Gateway, TLS, auth, and load limits"]
    end
    subgraph APP["Business domain"]
        S["Shipments Service"]
        O["Orders Service"]
        W["Event Worker"]
    end
    subgraph DATA["Data and task domain"]
        D[("Database")]
        Q[("Message Broker")]
        F[("Object Storage")]
    end
    C -->|"HTTPS API request"| G
    P -->|"HTTPS webhook"| G
    G -->|"Verified identity + request"| S
    S <-->|"Internal API, separate identity"| O
    S -->|"Authorized query/transaction"| D
    S -->|"Validated event"| Q
    S -->|"Controlled file metadata"| F
    Q -->|"Contracted event"| W
    W -->|"Egress-controlled HTTPS callback"| R
```

The diagram does not imply that all components reside in the same trust domain. **Every arrow is a place to ask:** how does the receiver know the sender, which fields are trusted, what action permissions apply, to what extent is the data verified, and what happens if a message is duplicated or lost?

### 3.2. Assets to Protect in the Example

| Asset | Confidentiality | Integrity | Availability |
| --- | --- | --- | --- |
| Customer orders and addresses | Not leaked to other carriers/tenants | Unauthorized owner/address modifications blocked | Legitimate access uninterrupted |
| Shipment status | Sensitive metadata not exposed | Only the assigned carrier performs valid updates | Queries meet SLA |
| Access tokens and API keys | Never appear in logs/URLs | Not forged, altered, or used with wrong audience | Re-issuance process available when needed |
| Event queue | Multi-tenant messages not leaked | No spoofed events or erroneous duplicate processing | No unbounded backlog |
| Object storage | Files not exposed via ID or signed URL | Arbitrary file overwrites prevented | Protection against upload/download overload |
| Callback system | Data not sent to wrong URLs | Correct events and destinations ensured | Retries and outbound connections bounded |

These three axes prevent the mindset that "security is only about stopping strangers from reading data." An API can maintain confidentiality well yet still be spammed until it cannot serve traffic; or it can stay highly available while accepting invalid state updates.

## 4. Mapping Inputs: Where Can Data Come From?

Inspecting only the JSON body is insufficient. An HTTP request has many parts that the caller can influence.

### 4.1. HTTP Path and Query Parameters

Example:

```http
GET /v1/shipments/SHP-9027?expand=documents&limit=20 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
```

You must determine:

- Is `shipmentId` structurally valid, and more importantly, **is the caller authorized for this shipment**?
- Does `expand=documents` cause the service to return sensitive files that are outside normal shipment-viewing permissions?
- Is `limit` bounded between 1 and a maximum value to prevent scanning millions of objects?
- How does the parser handle repeated query parameters like `limit=20&limit=100000`, and do the gateway and backend interpret them identically?
- Can the caller arbitrarily specify `tenantId`, `ownerId`, sort field names, or query expressions?

**An ID is not a credential.** Even if an ID is a hard-to-guess UUID, permissions must still be checked at the object level. Likewise, a client-supplied filter must never become an authorization boundary.

### 4.2. HTTP Headers and Cookies

Fields such as `Authorization`, `Content-Type`, `Host`, `Origin`, `Forwarded`, `X-Forwarded-For`, `X-Tenant-Id`, and `X-Request-Id` carry different meanings. Some are sent by the client, while others are supposed to be generated by a trusted proxy.

| Header / Source | Directly Trustworthy? | What Needs to Be Done? |
| --- | --- | --- |
| `Authorization: Bearer ...` | Do not trust merely because the header is present | Verify issuer, audience, expiration, scopes, and policy |
| `Content-Type` | No | Parse only supported media types and limit body size |
| `Host` / authority | Do not blindly use as source for sensitive URL generation | Use configured trusted host / canonical origin and validate allowed hosts |
| `X-Forwarded-For` | No if coming directly from a client | Use only from a trusted proxy chain, normalized at ingress |
| `X-Tenant-Id` | No if self-asserted by caller | Map tenant from verified identity/policy |
| `Origin` | Does not replace auth | Use appropriately with CORS/CSRF and origin policy |
| `Idempotency-Key` | Not a credential | Scope by principal/operation and validate payload |
| Session cookie | Is a credential if the system uses sessions | Protect session, CSRF, and cookie attributes according to context |

A common bug pattern is a backend trusting an `X-Authenticated-User` header set by the caller because it assumes the gateway already authenticated it. **Only headers stripped/overwritten by the gateway and transmitted over a trusted channel can serve as trusted context**, and the backend must still enforce business authorization.

### 4.3. JSON Body, Multipart, and Files

In the sample `POST /shipments` body, `orderId`, `carrierId`, and `pickupAddressId` are all **references to other resources**. Beyond data-type checks, the server must verify relationships:

- Does the order belong to a scope permitted to create shipments?
- Is the carrier assigned to or permitted to service this route?
- May that address be used for that order and tenant?
- Is total `weightGrams` valid, and does the item count stay within limits?
- Are there non-writable fields such as `tenantId`, `ownerId`, or `internalStatus`?

For file uploads, the boundary also covers the declared content type, actual content, compressed/uncompressed sizes, metadata, filename, and storage/download handling. **Never let callers use filenames or paths to arbitrarily choose locations on the filesystem or object storage**, and do not trust file extensions as proof of safe content.

### 4.4. Sources Not Directly Visible in the Request

An event in a queue, a result from a partner API, a database record, or a log line can also contain **data originating from an untrusted party**. Stored data does not automatically become safe when read back. For example, a recipient name entered by a client yesterday still requires context-appropriate encoding when displayed in an admin UI today.

This is a **second-order** risk: input is accepted and stored in step one, then triggers a vulnerability when used in SQL, templates, reports, or execution commands in a later step. Data-flow diagrams must trace data provenance all the way to **privileged points of use**.

## 5. Identifying Points with Higher Privilege Than the Input

Not every ingestion point carries equal risk. Risk rises when low-trust data influences:

1. **Sensitive object selection:** order IDs, document IDs, tenants, accounts, or recipient lists.
2. **Side-effecting actions:** creation, deletion, refunds, state transitions, privilege grants, or sending notifications.
3. **Execution/fetch targets:** callback URLs, proxy addresses, file paths, bucket names, or database queries.
4. **Compute resources:** pagination sizes, JSON nesting depth, query duration, job counts, or connection counts.
5. **Trust context changes:** misvalidating tokens, trusting spoofed headers, forwarding credentials to the wrong audience, or using overly broad service accounts.

A practical mapping exercise is to ask beside every input field: **"What privilege can this field influence in the next step?"** Even though `callbackUrl` is just a JSON string, it can cause the server to send HTTP requests to a client-chosen target; that is fundamentally a different surface from `recipient.note`, which is merely stored and displayed.

## 6. Boundary 1: Internet → TLS, Edge, and API Gateway

### 6.1. TLS Protects the Channel, Not Business Intent

HTTPS protects HTTP confidentiality and integrity **across the TLS leg** and lets clients verify the server via certificates and hostname rules. If TLS terminates at the gateway, the gateway → backend service hop is a **new leg** requiring its own protection policy.

HTTPS **does not prove** that the client has permission to modify an order, that JSON matches the schema, or that a file is benign. Even with mTLS, peer authentication at the connection layer does not replace object-level authorization.

### 6.2. What Should the Gateway Do?

An appropriate ingress can perform:

- Support only protocol versions, HTTP methods, and request sizes allowed by policy.
- Terminate TLS, enforce host/route controls, and normalize requests before forwarding.
- Validate tokens/API keys or route requests to the designated authentication mechanism.
- Enforce rate limits, burst limits, concurrency caps, and body-size limits before expensive resources are consumed.
- Normalize/strip self-declared internal identity headers; forward verified context over a trusted channel.
- Attach a secret-free correlation ID; collect minimal logs and propagate appropriate status/`Retry-After` headers.

**The gateway does not fully understand business domain rules.** It may know that `token has scope shipments:write`, but it can rarely know which carrier is currently assigned to `SHP-9027` or whether the order has been cancelled. The service owning the object must continue enforcing permissions and invariants.

### 6.3. Parsers and Intermediaries Must Agree

If a CDN, reverse proxy, and backend **interpret request boundaries, duplicate headers, URL encoding, or body lengths differently**, routing flaws, cache poisoning, or cross-user request smuggling can occur. This requires:

- Consistent configuration and timely updates across HTTP parsers and gateways.
- Rejecting ambiguous request syntax and unsupported headers.
- Enforcing explicit limits on header count/size, body size, and read timeouts.
- Testing communication across every proxy hop, not only by calling the backend directly.

Do not invent a custom HTTP parser in each service when battle-tested libraries and gateways exist. In API security, **protocol ambiguity is a form of inconsistently handled trust boundary**.

## 7. Boundary 2: Credentials → Identity and Authorization

### 7.1. Authentication Does Not Equal Object Authorization

Example:

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <token-of-tenant-B>
```

Suppose the shipment belongs to `TENANT-A`, while `TENANT-B` holds a valid token with scope `shipments:read`. If the service checks only the token and scope and then runs `findById("SHP-9027")`, data can be leaked. This is **BOLA/IDOR**, even when IDs are not easily guessable.

A decision model:

```text
allow = token is valid for this API
    AND principal has action "shipments:read"
    AND shipment falls within permitted tenant/relationship scope
    AND object and field-level policies permit access
```

Depending on the system, time, location, carrier assignment, order state, or temporary delegation attributes may also apply. **Deny-by-default** whenever sufficient affirmative evidence is absent.

### 7.2. Claims from Tokens Also Require Proper Context

For access tokens, verify issuer, audience, signature/token status, validity period, and usage policy per token type. Do not accept an ID token or refresh token in place of an access token merely because it also looks like a JWT. Do not use a token issued for API A to call API B unless audience and delegation rules permit it.

An API key may represent an **application**, not necessarily an end user. If business logic requires per-user decisions, use an appropriate identity/authorization flow; never trust a self-asserted `userId` in the request body.

### 7.3. Choosing Intentional Denial Responses

| Situation | Usually Appropriate HTTP Response |
| --- | --- |
| Missing or invalid HTTP credentials | `401 Unauthorized` with appropriate `WWW-Authenticate` |
| Authenticated caller lacks action permission | `403 Forbidden` |
| API intentionally conceals resource existence | `404 Not Found` per policy |
| Body fails schema validation | `400` or `422` per contract |
| Resource state conflicts with a valid operation | `409 Conflict` may be appropriate |

Do not return bodies like "`SHP-9027 belongs to TENANT-A and you belong to TENANT-B`" if the goal is to conceal resources. Authorization checks must also apply to `HEAD`, `If-None-Match`/`304`, cached data, download links, and search results, not only detail `GET` endpoints.

## 8. Boundary 3: HTTP Data → Business Model and Database

### 8.1. Validate Format Before Use

For `POST /shipments`, the contract may require:

| Field | Static Validation | Semantic and Permission Checks |
| --- | --- | --- |
| `orderId` | String matching pattern, bounded length | Order exists, caller is authorized, order state permits shipment |
| `carrierId` | Valid identifier | Carrier is permitted to accept this order |
| `pickupAddressId` | Well-formed ID | Address belongs to the appropriate scope |
| `packages` | Array of 1–10 items | Item/package types match the order |
| `weightGrams` | Integer from 1 to 30,000 | Total weight and physical limits are satisfied |

Abbreviated schema example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderId", "carrierId", "packages"],
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[A-Z0-9]{4,12}$"
    },
    "carrierId": {
      "type": "string",
      "pattern": "^CAR-[0-9]{2,6}$"
    },
    "packages": {
      "type": "array",
      "minItems": 1,
      "maxItems": 10,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["weightGrams"],
        "properties": {
          "weightGrams": {
            "type": "integer",
            "minimum": 1,
            "maximum": 30000
          }
        }
      }
    },
    "pickupAddressId": {
      "type": "string",
      "pattern": "^ADDR-[0-9]{2,8}$"
    }
  }
}
```

**Schema validation provides only partial protection.** It does not verify authorization on `orderId` or `carrierId`. A schema-valid payload can still request an operation on someone else's resource or cause an invalid side effect due to business state.

### 8.2. Preventing Injection at Data Points of Use

A JSON string may be used in SQL, search queries, HTML, shell commands, or templates. Each context requires a different handling mechanism:

- **Database:** use parameterized queries or safe query builders; never concatenate input into SQL.
- **Sort/filter:** accept only field names, operators, or expressions from an allowlist; value parameterization does not make client-chosen column names safe.
- **HTML:** apply context-appropriate output encoding/escaping; stored data can still be untrusted data.
- **OS commands:** avoid invoking a shell when direct APIs exist; if external tools must run, separate arguments and restrict allowed inputs/capabilities.
- **Templates/documents:** never place customer data where it can become code/directives without proper sandboxing and handling.

There is no single regex that "strips dangerous characters" for every case. **Schema validation, parameterization, output encoding, and authorization solve distinct classes of risk.**

### 8.3. Do Not Mass-Assign Privileged Fields

If a model contains `tenantId`, `ownerId`, `isAdmin`, or `internalStatus`, and the API binds every JSON field directly into the model, a caller can attempt to alter ownership fields. Use per-operation DTOs/allowlists and assign privileged fields from **server-side policy**, never from a caller-supplied body.

Even when a field appears in a response, that does not mean clients may send it back for writes. `PUT`, `PATCH`, and privilege-transfer commands must have **dedicated schemas and field-level authorization**.

### 8.4. Check Permissions at Write Time to Prevent Races

If carrier assignment or order state changes between read and write, checking permissions once at the start of the request may be insufficient. A transaction or atomic conditional update must protect required invariants at the point of write.

For example, `If-Match` and ETags help detect that a resource version has changed, but **an ETag is not proof of authorization**. The backend must still verify that the caller has permission to perform the action on the object in its current state.

## 9. Boundary 4: Service to Service

### 9.1. Internal Networks Are Not Trusted by Default

A service that has passed the gateway may call `Orders Service` or `Documents Service`. Never assume that "requests coming from an internal pod" are allowed to read all data. A workload may be misconfigured, compromised, or authorized only for a narrow set of tasks.

An internal API must determine:

- **Service identity:** who is calling, and how is it proven (workload identity, mTLS, appropriate token, etc.)?
- **Audience:** was the credential issued for this specific service?
- **Action:** is the calling service authorized to invoke this method/route?
- **Original user context:** if acting on behalf of a person, are that person's permissions preserved?
- **Object:** does the accessed order/document belong to a valid scope?
- **Load limits:** does the backend protect against excessive request fan-out?

### 9.2. Avoiding the "Confused Deputy" Problem

Suppose `Shipments Service` holds a service token able to read all documents, while users may only view shipments in their own tenant. If the service takes `documentId` from a caller and uses its administrative privilege to fetch any document, it can become a **confused deputy**: a broad-privilege component tricked into performing an action the caller is not permitted to do.

Mitigations include scoping down service accounts, passing trusted delegation context, enforcing authorization in the resource-owning service, and avoiding one overly broad token across all flows.

### 9.3. Separating Data Plane and Control Plane Boundaries

An operations account permitted to deploy, change configuration, or view production logs belongs to the **control plane**, distinct from everyday business reads/writes in the **data plane**. An access token scoped only to read shipments must never be able to call debug endpoints, alter routing, raise quotas, or access secrets.

Admin APIs require strong identity policies, reasonable network scoping, MFA/approvals where appropriate, and auditing. "Only accessible over VPN" can be a defense layer, **not a replacement for authentication and authorization**.

## 10. Boundary 5: Synchronous Requests → Queues, Events, and Webhooks

### 10.1. Data in a Queue Does Not Become Automatically Trusted

After creating a shipment, the service emits an event:

```json
{
  "eventId": "EVT-0192",
  "eventType": "shipment.created",
  "shipmentId": "SHP-9027",
  "tenantId": "TENANT-A",
  "occurredAt": "2026-11-27T10:00:00Z"
}
```

A consuming worker must verify **trusted producer**, schema/version, subscription permissions, field trustworthiness, and the possibility of duplicate, delayed, or out-of-order delivery. Do not assume every event is valid merely because it came from an "internal" queue.

Key questions to specify:

- Who may **publish** to and **subscribe** from topics containing tenant data?
- Does the event carry personal data that is not strictly necessary?
- Is there an event ID or business key to prevent duplicate processing?
- On failure, how are retries, backoff, dead-letter queues, and retention specified?
- May an older event overwrite newer state?

### 10.2. Inbound Webhooks from Partners

A partner may send:

```http
POST /v1/webhooks/carrier-events HTTP/1.1
Host: logistics.example.test
Content-Type: application/json
X-Webhook-Id: evt-carrier-001
X-Webhook-Timestamp: 2026-11-27T10:05:00Z
X-Webhook-Signature: <signature-placeholder>

{
  "shipmentId": "SHP-9027",
  "status": "DELIVERED"
}
```

**Do not trust a request just because it hits the webhook URL.** If the contract uses HMAC or digital signatures, the server must verify the signature over the **exact message and canonicalization/raw body per signing rules**, using the right secret/public key for that partner, check the timestamp window, and defend against replay by event ID if designed.

An HTTP request with a valid signature must still be checked for **carrier–shipment relationship and whether the state transition is permitted**. For example, a carrier never assigned to a shipment must not mark it "delivered" merely because it holds valid credentials of its own.

### 10.3. Outbound Webhooks from the Server

In the reverse direction, the platform may send events to a partner's callback URL. This is an **egress boundary**: the server actively connects to an address influenced by external data or configuration.

If partners can register arbitrary URLs, you must prevent **SSRF** (*Server-Side Request Forgery*) and data leaks: accept only policy-approved destinations, validate scheme/host/network addresses, control DNS and redirects, restrict ports/methods, and apply outbound network policies, timeouts, and response-size limits.

Never forward inbound `Authorization` headers to a partner-specified callback URL. Credentials meant for the source API must not be sent by default to target APIs.

**URL-layer validation alone is insufficient** if DNS can change, redirects can point to disallowed addresses, or the network path still permits connections to metadata services or internal endpoints. **Multi-layer enforcement at actual connection time** is required.

## 11. Boundary 6: Files, Storage, Caches, and Reused Data

### 11.1. File Uploads and Post-Processing

Uploading proof images, PDFs, or CSVs creates multiple points of use after the HTTP request finishes:

1. The HTTP gateway receives the upload and enforces size limits.
2. The service verifies permission to create/attach documents to the shipment.
3. The backend verifies actual content type via appropriate controls rather than trusting `Content-Type` or filename extensions.
4. The file is stored at a server-chosen location with least-privilege permissions.
5. Workers may generate thumbnails, extract metadata, or parse spreadsheets; each parser is also an attack surface.
6. The download endpoint must verify permissions on the **file and related shipment**, or use scoped, time-limited capability URLs.

Never let users supply filenames with filesystem path semantics to pick arbitrary write locations. A file scanned/validated on upload must also be handled safely when rendered, indexed, or downloaded later.

### 11.2. Caches Can Cross Principal Boundaries

If a cache key is only `/v1/shipments/SHP-9027` while the response holds private data for tenant A, a shared cache risks serving A's copy to B. Identity/permission-aware caching policies, appropriate `Cache-Control` directives, and caching public content only when truly allowed are essential.

**`304 Not Modified` does not mean bypassing authorization.** When permissions are revoked, the server must not return `304` and let a client keep using a cached sensitive representation as if access were still granted.

### 11.3. Logs, Traces, and Monitoring Tools Can Leak Data

Logs need enough data for investigation, but should never contain:

- Bearer tokens, API keys, refresh tokens, private keys, or passwords.
- Card numbers, full delivery addresses, or personal documents unless specifically required and authorized.
- Full query strings or signed callback URLs when they carry bearer credentials.
- Complete request/response bodies merely for "easier debugging."

Logging and APM tools also form a **separate trust domain**: who can read logs, how long are they retained, and are they shared with third-party data processors? Redaction, retention limits, and access controls are required accordingly.

## 12. Boundary 7: Browsers, Cross-Origin, and User Sessions

Not all APIs are called from browsers, but when an SPA or admin portal exists:

- **CORS** is a browser-enforced mechanism controlling how one origin reads cross-origin responses; **it is not API authentication and does not replace authorization**. Server-to-server clients are not constrained the way browsers are.
- With session cookies automatically attached by browsers, state-changing APIs may need **CSRF** protection using SameSite, anti-CSRF tokens, and appropriate Origin/Referer checks for the model. Correctly configured CORS **does not automatically solve all CSRF**.
- Data rendered on pages needs XSS defenses via escaping/encoding, safe templating, and appropriate policies. XSS can expose data/sessions or trigger actions under the user's privileges.
- Never place server secrets inside JavaScript downloaded to users and expect them to remain secret.

An access token safe for backend use may be unsuitable for embedding in a public frontend. **The client model dictates how credentials are stored and proven**, not just the endpoint name.

## 13. Protecting Availability: Traffic Is Also Untrusted Input

Abusive traffic does not need to carry malicious payloads. A million schema-valid `GET` requests or overly expensive search queries can still render a system unable to serve traffic.

### 13.1. Cost Sources to Manage

| Cost Source | Example | Typical Appropriate Control |
| --- | --- | --- |
| Request rate / burst | One key sends 10,000 requests in seconds | Rate limits/quotas at appropriate scopes |
| Concurrency | Thousands of queries waiting on DB connections | Concurrency limits, bounded pools, and bounded queues |
| Large bodies | Oversized JSON or files | Early size limits, `413` |
| Deeply nested JSON | Parsing/validation consumes excessive CPU/stack | Depth and element-count limits |
| Expensive queries | Unindexed sort/filter, broad wildcard search | Query budgets, timeouts, allowlists, pagination |
| Fan-out | One request calls hundreds of downstream services | Call limits, timeouts, circuit breakers |
| Retry storm | Clients retry simultaneously after `503` | `Retry-After`, backoff + jitter, retry budgets |
| Queue backlog | Producer outpaces consumer | Backpressure, quotas, retention, and DLQs |

**Rate limiting is not authorization.** Allowing one tenant to slowly read another tenant's data is still a vulnerability even at 10 requests per minute. Conversely, proper authorization does not stop valid requests from overloading infrastructure.

### 13.2. What Do `429` and `503` Communicate?

When a client exceeds traffic-control policies, `429 Too Many Requests` is generally appropriate. When a service is temporarily unable to serve traffic due to overload or maintenance, `503 Service Unavailable` may be appropriate. Both can include `Retry-After`, but **this header only advises how long to wait—it does not prove that a previous write request did not happen**.

Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Too many requests",
  "status": 429,
  "detail": "Reduce request rate before retrying"
}
```

Clients must maintain **deadlines, retry budgets, and jittered backoff**. For side-effecting `POST` requests, use API-promised idempotency/reconciliation mechanisms when previous outcomes are unknown rather than blindly retrying on `5xx`.

## 14. From Attack Surface to Controls

A concise **threat modeling** table helps teams link inputs, what can go wrong, and corresponding controls:

| Interaction Point | Risk Scenario | Affected Property | Primary Controls |
| --- | --- | --- | --- |
| `GET /shipments/{id}` | Tenant B token reads A's ID | Confidentiality | Object-level authorization, tenant scoping |
| `PATCH /shipments/{id}` | Carrier alters owner/status outside permissions | Integrity | Action + field-level authorization; write-time checks |
| JSON body | Wrong type/oversized values or command-injection payloads | Integrity/Availability | Schema, bounds, parameterization, and output encoding |
| Query sort/filter | Input concatenated into arbitrary query expressions | Confidentiality/Availability | Allowlist, cost limits, safe query construction |
| Identity header | Client spoofs `X-User-Id` | Confidentiality/Integrity | Gateway normalization and backend trusting verified source |
| Access token | Leaked, wrong audience, or expired token | Confidentiality/Integrity | Secret protection, token validation, scope/tenant policy |
| Callback URL | Server sends requests to internal or invalid targets | Confidentiality/Integrity | Egress policy, destination verification, redirect/DNS limits |
| Inbound webhook | Spoofed or replayed events | Integrity | Signatures, replay defense, event ID, business auth |
| File upload | Malformed document crashes parser or writes to wrong location | Availability/Integrity | File type, size, sandbox, storage policy |
| Cache / CDN | Private response shared across callers | Confidentiality | Cache key, `Cache-Control`, authorization re-checks |
| Queue | Worker processes duplicate or out-of-order events | Integrity/Availability | Idempotent consumer, state transitions, DLQ |
| Admin/debug endpoint | Business credential invokes operational function | Confidentiality/Integrity | Control-plane separation, least privilege, auditing |

### 14.1. STRIDE as a Question Framework, Not a Mechanical Checklist

STRIDE suggests categories of threats:

- **Spoofing:** can anyone impersonate a principal, gateway, or token issuer?
- **Tampering:** can anyone alter requests, events, state, or parameters beyond their authority?
- **Repudiation:** does the system have sufficient audit trails to reconcile actions without logging secrets?
- **Information Disclosure:** can data leak through bodies, error codes, search counts, logs, or caches?
- **Denial of Service:** can any input or traffic pattern exhaust resources?
- **Elevation of Privilege:** can any step turn a regular user into an admin or abuse a broad-privilege service on a caller's behalf?

A useful practice is to **apply each question to every arrow of the data-flow diagram**, then define control evidence and test cases. You do not need to force every endpoint to have six vulnerabilities; STRIDE is a systematic questioning tool.

### 14.2. Inventory Table Format for Design Reviews

| Field to Record | Sample Question |
| --- | --- |
| Asset | What data, privilege, or resource needs protection? |
| Entry point | Who can invoke this endpoint, webhook, queue, or job? |
| Trust boundary | From which domain to which domain did the data just cross? |
| Principal | Is identity verified; which user/service/tenant? |
| Authorization | Are the action and target object permitted? |
| Input constraints | Schema, max size, range, enum, file type, query cost? |
| Side effects | What data can this request create, modify, delete, or send? |
| Egress | Does the server call externally controlled URLs/hosts? |
| Failure behavior | What happens on auth failure, timeout, partial failure, and retry? |
| Observability | Are request IDs, audits, and appropriate redaction in place? |
| Test evidence | Which negative tests prove this control works? |

## 15. Step-by-Step Practice for Identifying Surface and Boundaries in a New API

### Step 1 — Scope Assets

List sensitive data, business resources, credentials, administrative capabilities, and availability requirements. For the shipment API, key assets include orders, addresses, carrier permissions, and the callback system.

### Step 2 — Draw Data Flows, Not Just Service Boxes

Specify whether requests arrive from browsers, servers, or carriers, how they pass through the gateway, which services read the database, which events go to the broker, and where callbacks are sent. Annotate each flow with the **expected principal and permissions**.

### Step 3 — Mark Every Boundary Crossing

Distinguish Internet → edge, edge → service, service → database, service → service, sync → async, server → third party, and user → admin. Also mark where files, events, and logs are later reused.

### Step 4 — Separate Data from Authorization Decisions

Caller-supplied `orderId`, `carrierId`, and `tenantId` are **input values only**. The principal and permitted tenants must come from a verified source with per-resource authorization under server policy.

### Step 5 — Place Controls at the Right Layers

The gateway controls ingress, TLS, foundational identity, and load; services protect objects, fields, and business invariants; databases protect queries/transactions; workers protect events and outbound connections. Every control needs an **owner** and verification method.

### Step 6 — Define Error and Retry Behavior

For instance, `401` for missing/invalid credentials, `403` or `404` per access policy, `400`/`422` for invalid data, `413` for oversized bodies, `429` for rate limits, and `503` for temporary unavailability. Document when a request may already have caused side effects and provide idempotency/result-lookup mechanisms when responses are lost.

### Step 7 — Test the Denial Paths Too

For every expected success case, create at least one case with a **different caller, different tenant, different action, boundary data, and overload condition**. Inspect responses, logs, and side effects; returning a `403` status while the database was still modified is a failure.

### Step 8 — Update the Map When Architecture Changes

Adding a webhook, enabling file uploads, moving TLS termination, or introducing a new search index **changes the attack surface**. Re-evaluate trust boundaries right away rather than waiting for a security incident to redraw diagrams.

## 16. API Security and Trust Boundary Test Matrix

The following matrix illustrates test cases for the Logistics API, prioritizing observable behavior over internal implementation details.

| Test ID | Scenario | Expected Outcome to Assert |
| --- | --- | --- |
| I01 | No token sent on route requiring auth | `401`/appropriate challenge, no business logic executed |
| I02 | Expired token or wrong audience | Rejected; wrong-audience token unusable for API |
| I03 | Valid token from tenant B reads `SHP-9027` owned by A | `403`/`404` per contract, no data leaked |
| I04 | Client sends self-asserted `X-Tenant-Id: TENANT-A` | No privileges granted based on self-asserted header |
| I05 | Client sends `ownerId`/`internalStatus` in body | No mass assignment, restricted fields unmodified |
| I06 | Unassigned carrier attempts to update shipment status | Rejected; status unchanged |
| I07 | Child ID does not belong to parent ID in nested URI | Inaccessible by swapping child ID |
| I08 | Collection/search query with another tenant's ID | No leaked records, counts, facets, or cursors outside scope |
| I09 | `HEAD`/`304` after permissions are revoked | No unauthorized exposure of stale metadata/cache |
| V01 | Malformed JSON or unsupported media type | `400`/`415` per contract; no resource created |
| V02 | `weightGrams=0`, array exceeding limit | Validation error naming appropriate field/constraint |
| V03 | Oversized body | Rejected early without unbounded resource consumption |
| V04 | Filter/sort contains unsupported field name | Input not turned into arbitrary DB query |
| V05 | Client-supplied string rendered back on dashboard | Contextually encoded, not executed as HTML/script |
| W01 | Webhook missing or invalid signature | Shipment not updated |
| W02 | Valid webhook event delivered again | No duplicate business side effects |
| W03 | Validly signed webhook from another carrier | Does not update unassigned shipments |
| E01 | Callback URL points to disallowed network range | Server does not connect to disallowed target |
| E02 | Callback redirects to disallowed target | Egress policy remains enforced |
| E03 | Callback repeatedly fails/times out | Backoff, retry caps, and bounded queue |
| F01 | Unauthorized user downloads file using `documentId` | Cannot read document |
| F02 | Upload has wrong type/size or anomalous file | Rejected/isolated per policy |
| C01 | Cache holds A's entry, B requests same URI | A's data never served to B |
| R01 | Application quota exceeded | `429`/`Retry-After` per contract, backend not overloaded |
| R02 | Search/backend temporarily unavailable | Appropriate operational error returned, not disguised as "no data" |
| R03 | `POST` may have executed before response was lost | Retry/reconciliation does not create two unintended shipments |
| S01 | Internal service uses broad privilege to read doc by client ID | No caller privilege escalation via confused deputy |
| S02 | Business token calls admin/debug route | Rejected via control-plane separation |
| L01 | Request log contains bearer token or signed URL | Secrets redacted; logs do not leak credentials |

### 16.1. Sample Test Scenarios in Gherkin

```gherkin
Feature: Logistics API Trust Boundaries

  Scenario: Valid token cannot read another tenant's shipment
    Given shipment SHP-9027 belongs to TENANT-A
    And caller tenant B has a valid access token with scope shipments:read
    When caller sends GET /v1/shipments/SHP-9027
    Then the API rejects per published 403 or 404 policy
    And the response does not leak TENANT-A data
    And cache does not serve a record previously issued for TENANT-A

  Scenario: Self-asserted tenant header cannot bypass authorization
    Given caller is authenticated as TENANT-B
    When caller sends X-Tenant-Id as TENANT-A
    And calls GET /v1/shipments
    Then the list contains only resources permitted for the caller

  Scenario: Carrier replays delivery event
    Given the webhook is verified for the right partner and signature
    And event EVT-0192 has already been processed
    When the same event is delivered again
    Then the system does not trigger erroneous duplicate business side effects

  Scenario: Callback endpoint cannot access internal network
    Given a partner registers a callback URL outside egress policy
    When the system prepares to send the webhook
    Then the URL is rejected or the connection is blocked by policy
    And no internal credentials are sent to that destination
```

### 16.2. Measuring Postconditions Properly

Do not check HTTP status codes alone. For unauthorized requests, confirm that **no records were read/leaked**, **no state changed**, **no unauthorized events were emitted**, **no files were downloaded**, and **no disallowed callbacks were sent**.

For rate limits and overload, verify backend request counts, backoff behavior, and remaining queued jobs. For auth, also test tokens with valid signatures but **wrong audience, wrong tenant, or wrong object relationship**.

## 17. Case Study: Adding Delivery Notifications

The platform introduces two new endpoints:

```text
POST /v1/notification-subscriptions
GET  /v1/shipments/{shipmentId}/documents/{documentId}
```

Subscription request:

```json
{
  "shipmentId": "SHP-9027",
  "callbackUrl": "https://partner.example.test/hooks/shipments",
  "events": ["shipment.delivered"]
}
```

The system stores the callback, sends webhooks when status changes, serves delivery documents, and logs events.

**Assignment:** Draw your own data-flow diagram and mark at least six boundaries that must be verified. Answer these questions:

1. If tenant B knows `SHP-9027` belonging to tenant A, may it create a subscription for A's shipment? At which step must this be checked?
2. Is `callbackUrl` being a format-valid URL string enough to make server-side HTTP requests safe?
3. If the initial URL is valid but redirects to an internal target, which layer must block it?
4. If a partner forwards a signed document URL, why must the full URL be treated like a credential with bounded lifetime and scope?
5. If a webhook is sent twice due to retries, what does the consumer rely on to avoid duplicate processing?
6. If a worker is compromised and has permission to call `Documents Service`, what prevents it from reading documents across all tenants?
7. Is `X-Tenant-Id` from the request a trustworthy source for identifying the tenant?
8. Which data items must never appear verbatim in request logs or error responses?
9. When tenant A revokes a carrier's access, how should active cursors, caches, and still-valid tokens be handled?
10. When callbacks fail or a service is overloaded, how should retries be bounded to avoid amplifying an incident?

**Analysis Hints:** Authorization must bind principal–action–shipment rather than relying on a signed token alone; egress requires both validation and network policy; signed URLs are capabilities that must be managed; webhooks need source authentication and replay/duplicate protection; downstream services must not use broad privileges to bypass caller permissions; caches and cursors must reflect current permissions; callbacks and retries are attack surfaces for **both data confidentiality and availability**.

## 18. Misconceptions That Lead to Insecure Designs

| Misconception | Correct Understanding |
| --- | --- |
| "The API runs over HTTPS, so inputs are trustworthy." | TLS protects the channel; it does not verify authorization or content semantics |
| "Authenticated at the gateway means the backend needs no checks." | The gateway can verify the principal; the backend still needs object/action policies |
| "IDs are random UUIDs, so authorization isn't needed." | IDs can leak; knowing an ID does not grant permission |
| "An `X-Tenant-Id` header from the gateway is definitely trustworthy." | You must prove the gateway overwrites self-asserted headers and backend connections are protected |
| "Resources in a private subnet are all safe." | Internal services have differing privileges and can be misconfigured or compromised |
| "Schema-valid JSON cannot cause vulnerabilities." | Permissions, state, sink injection, and processing costs still apply |
| "Data in the database was checked once, so it's safe to display." | Data still requires encoding and authorization at points of use |
| "A valid webhook signature means the carrier can update any shipment." | The signature proves contracted origin; object-level permission is still required |
| "A callback URL starting with https is definitely safe." | Egress allowlists/policies, actual destination checks, and redirect controls are required |
| "CORS blocks all unauthorized clients from calling the API." | CORS is a browser control and does not replace auth/API policies |
| "We have rate limiting, so object authorization isn't needed." | Those two controls protect completely different goals |
| "`503` guarantees a write operation didn't run." | The gateway may return an error after the backend already processed it; reconciliation is required |
| "Log as much raw payload as possible." | Secrets and personal data can spread through monitoring systems |
| "Protecting the detail GET endpoint is enough." | Collections, search, batch, files, exports, caches, and webhooks can also leak |

## 19. Pre-Handoff Checklist for an Integration API

1. **Component and data-flow map exists:** Internet, gateway, services, databases, queues, storage, logs, and outbound connections.
2. **Assets listed:** secrets, customer data, action privileges, event integrity, and serving capacity.
3. **All trust boundaries identified:** never use "internal" as the sole guarantee.
4. **Untrusted inputs classified:** path/query/header/body/file/event/callback/config and data read back from storage.
5. **True identity established:** token/API key/mTLS, issuer/audience, trusted header origin, and delegated permissions.
6. **Object and field permissions verified:** tenant, owner, relationships, action, and current state, including nested/batch/list operations.
7. **Parsing and validation controlled:** schemas, size, time, element counts, media types, and ambiguous inputs across proxies.
8. **Data protected at point of use:** parameterized queries, output encoding, field allowlists, and file content controls.
9. **Async and egress protected:** producer/consumer identity, webhook signatures/replay defense, callback destinations, timeouts, and network policies.
10. **Caches and auxiliary data governed:** ETags, signed URLs, cursors, facets, counts, exports, and logs aligned with current permissions.
11. **Costs bounded:** quotas, concurrent calls, fan-out, queues, retry budgets, and appropriate `Retry-After`.
12. **Safe errors specified:** `401`/`403`/`404`, `400`/`422`/`413`, `429`/`503`; no sensitive details leaked.
13. **State mutations protected:** write-time conditions, transactions, idempotency, and race checks.
14. **Negative and postcondition tests written:** other callers/tenants, referenced IDs, files, webhooks, callbacks, caches, and intermediary services.
15. **Owners assigned and change management defined:** adding endpoints, proxies, plugins, services, or data stores triggers attack-surface re-evaluation.

## 20. Summary

An **API's attack surface** is more than its set of public endpoints; it encompasses everywhere data or requests can enter, be stored, transformed, replayed, or cause the system to connect outward. A **trust boundary** is where you must prove that the data, identity, action, and privilege level used on the receiving side truly comply with the contract.

Secure design starts with an **asset and data-flow map**, followed by input classification, source authentication, object authorization, validation, sink-level data protection, egress controls, resource-abuse prevention, and negative testing. An API can follow HTTP and schemas impeccably yet remain insecure if any secondary access path is overlooked. Accurately identifying the surface and boundaries helps integration systems protect data, preserve business state integrity, and operate reliably at scale.
