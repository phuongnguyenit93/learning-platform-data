# Distinguishing Identification, Authentication, Authorization, and Auditing

A sales system calls the warehouse API to confirm reservation `res_8472`. The request carries `userId: "u_102"` and an access token. The API knows the user's name, validates the token successfully, and returns `200 OK`. Is that secure enough? **Not necessarily**: the reservation might belong to another customer, the user might only have read permission rather than confirmation permission, or the system might fail to record who made the change for later investigation.

The four tasks that are often lumped together as "permission checks" actually serve distinct purposes:

1. **Identification**: which identity is the subject **claiming or associated with**?
2. **Authentication**: is there sufficient **trustworthy evidence** that the subject is legitimately using that identity?
3. **Authorization**: is the authenticated subject **permitted to perform a specific action on a specific resource in the current context**?
4. **Auditing**: can the system **trace, reconcile, and verify** what happened, by whom or which system, when, and with what outcome?

This lesson belongs to the **Identity, Authentication, and Secrets** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. The module's goal is to build a foundation for designing APIs as **communication contracts between systems**, covering request–response semantics, data exchange and HTTP, error handling, security, reliability, performance, and compatibility. Therefore, we will examine these four concepts **through the API behavior that providers and consumers must agree on**, rather than through theoretical definitions alone.

Throughout this lesson, examples use `https://api.warehouse.example/v1/reservations` with two hypothetical tenants, `tenant-A` and `tenant-B`. All IDs, endpoints, permissions, token placeholders, and policies are **illustrative**, not an existing system.

## 1. One request, four independent questions

Suppose the API receives:

```http
POST /v1/reservations/res_8472/confirm HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: confirm-res_8472-1042

{"confirmedBy":"u_102"}
```

To process this correctly, the server cannot just read `confirmedBy` and execute the business logic. It must determine:

| Layer | Core question | Evidence/inputs to examine | Decision or output |
| --- | --- | --- | --- |
| **Identification** | **Who/what** is the request representing? | Subject/principal, client ID, tenant, claims from a trusted source | Candidate identity to verify |
| **Authentication** | Has that identity been **proven** using a supported mechanism? | Valid token, session, TLS certificate, signature, or managed credential | Accept/reject the authenticated identity |
| **Authorization** | Is this subject **allowed to confirm `res_8472`** right now? | Roles/permissions, ownership relationships, tenant, resource state, policies | Permit/deny by action and resource |
| **Auditing** | Can the outcome of this request be **proven and explained**? | Authenticated actor, action, resource, outcome, timestamp, correlation ID | Protected audit event/trace queryable by authorized parties |

**Answering one question does not replace the other three.** Identifying `u_102` does not prove the caller is `u_102`; successful authentication does not prove permission to modify a resource; an authorized operation does not automatically produce audit evidence; and a log record cannot make an unauthorized operation valid.

### 1.1. The four-question model

```mermaid
flowchart TD
    A["HTTP request<br/>sent to the API"]
    I["1. Identification<br/>Declared / mapped identity"]
    AU{"2. Authentication<br/>Valid identity evidence?"}
    U["401 or appropriate auth error"]
    Z{"3. Authorization<br/>Actor + action + resource + context?"}
    D["403 / 404 per policy<br/>Do not execute operation"]
    B["Execute business operation<br/>with concurrency control"]
    L["4. Record audit event<br/>actor, action, outcome, context"]
    R["Return HTTP response<br/>per contract"]
    A --> I --> AU
    AU -->|"No"| U --> L
    AU -->|"Yes"| Z
    Z -->|"Deny"| D --> L
    Z -->|"Permit"| B --> L
    L --> R
```

This diagram is a **conceptual flow**, not a requirement that every system wait for log persistence before returning a response. In real implementations, auditing can occur through different safe stages; for critical events, systems must ensure **evidence is not lost once the business operation has committed**. Durability guarantees, behavior when the audit store is unavailable, and transaction boundaries must be clearly defined.

## 2. Identification: names, identifiers, and subject claims

**Identification** is the act of determining or presenting a subject's **candidate identity**. An identity can represent a user, application, workload, organization, or device. For example:

- `userId = "u_102"`: logical identifier of a user.
- `client_id = "sales-service"`: identifier of an application participating in communication.
- `tenantId = "tenant-A"`: organizational scope in a multi-tenant system.
- `serviceAccount = "warehouse-sync"`: identity of a running process.
- `email = "agent@example.test"`: contact attribute, which may **not** be a stable identifier.

A request **can self-declare** an identity:

```http
POST /v1/reservations/res_8472/confirm HTTP/1.1
Host: api.warehouse.example
X-User-Id: admin
X-Tenant-Id: tenant-A
```

The two headers above **do not prove** the caller is admin or belongs to tenant A. Any client allowed to send a request to the endpoint can attempt to set those strings unless the server enforces a protected trust boundary.

### 2.1. Identifiers are not secrets

| Value | Primary purpose | Does it prove identity by itself? |
| --- | --- | --- |
| Username, email, `userId` | Identify an account or look up a profile | **No** |
| `client_id` | Identify an application to an authorization server or API | **No**, if it is only a public identifier |
| `tenantId` | Identify a data/organization boundary | **No** |
| `X-Request-Id` | Correlate requests and logs | **No** |
| Issued and verified secret API key | Can both identify a client and **authenticate** by proving possession of the secret | **Conditionally**, depending on the mechanism and key protection |
| Valid access token verified by the API | Can carry identity/scope and prove ability to use the token | **Conditionally**, depending on token, issuer, audience, lifetime, and policy |

Do not treat hard-to-guess IDs as an authorization mechanism. Even when `res_8472` or a UUID is difficult to guess, the API still needs to check **whether the caller has permission for that exact resource**. An unpredictable ID is a supporting property that reduces guessing, not a substitute for authorization.

### 2.2. Stable identifiers differ from mutable attributes

Email addresses, display names, or phone numbers can be changed or reassigned. A system that needs a long-lived identity key typically uses a stable **subject identifier** within a defined issuer/tenant scope, such as an `(issuer, subject)` pair. Never assume that two systems sharing `userId = 102` refer to the same person.

If an API supports multiple identity providers, there must be controlled **identity linking** rules. Two accounts sharing an email address does not prove they belong to the same subject, nor should accounts be merged automatically based solely on a client-declared email.

### 2.3. Identity proofing differs from per-login authentication

**Identity proofing** is the initial verification of information about an individual or organization during registration/identity issuance, at an appropriate assurance level. **Authentication** is the verification that a party is proving the right to use an identity/credential during a session or request.

A user may authenticate successfully with a password even though their underlying profile has never undergone real-world identity verification. Conversely, a thoroughly proofed account can still have its credentials stolen. These two types of assurance must be kept separate in systems with high security requirements.

## 3. Authentication: verifying evidence, not trusting claims

**Authentication** (*authn*) is the process by which the receiving party verifies credentials or proof mechanisms according to policy, and then establishes a **trusted principal** for subsequent steps to use.

Common mechanisms in API integration:

| Mechanism | Primary evidence | Use case | Limitations to understand |
| --- | --- | --- | --- |
| Account + password in a login flow | Secret the user knows, optionally with MFA | Establishing a user session/token | Should not send passwords to every business API; protect against credential stuffing and store hashes properly |
| Server-managed session cookie | Session identifier bound to a valid session | Web applications, BFF | Requires cookie flags, context-appropriate CSRF defense, session expiry, and logout |
| OAuth 2.x bearer access token | Ability to present a valid token | API clients using delegated or machine access | Anyone obtaining a bearer token can use it within its scope; must validate issuer/audience/scope/time |
| Secret API key | Key issued to the caller, sent over a protected channel | Relatively simple service integrations | Keys leak easily in logs/config; typically identify an application rather than individual users |
| Mutual TLS (*mTLS*) | Certificate and possession of the private key by the connecting peer | Service-to-service, environments managing workload identities | Proves the TLS peer, **does not automatically** authorize all resources |
| Request signing or proof-of-possession token | Signature/key-possession proof per protocol | Requirements to reduce replay risk or bind the caller | Requires standardized time handling, nonce, canonicalization, key rotation, and signing scope |

**Authentication is not just checking whether a string matches a format.** A parser reading a JWT does not prove the token is valid; the presence of an `Authorization` header does not prove the caller has permission; and an encrypted HTTPS connection does not automatically authenticate the end user of a business operation.

### 3.1. Bearer tokens in HTTP

Example API call:

```http
GET /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Accept: application/json
```

`Bearer` is an **HTTP authentication scheme**. With a bearer token, whoever possesses the token can use it if the API accepts it; therefore:

- Transmit tokens only over **properly verified TLS**, never via URLs/query strings, to avoid leaking them in history or logs.
- Never write token values into application logs, traces, analytics, or error responses.
- Restrict lifetime, audience, and scope to what is needed; support revocation/rotation via the issuing system.
- Determine **which client**, **which subject**, and **which API** the token was issued for, rather than relying on an unverified `sub` string.

### 3.2. When the access token is a JWT

JWT is a **token format**, not automatically synonymous with "secure" or "authorized." An **illustrative payload without a valid signature**:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-102",
  "aud": "warehouse-api",
  "exp": 1795773600,
  "iat": 1795770000,
  "scope": "reservations:read reservations:confirm",
  "tenant_id": "tenant-A"
}
```

The resource server must perform validation according to its **trust configuration**:

1. Accept only **configured signing algorithms**; never let an arbitrary algorithm in the token dictate trust.
2. Verify the **signature or corresponding token protection mechanism** using trusted keys; manage key IDs and rotation safely.
3. Verify `iss` matches an allowed issuer and `aud` targets **this API**; a token intended for another service is not automatically valid at the warehouse API.
4. Check `exp`, and `nbf` if present, with bounded clock skew; consider `iat`, maximum token lifetime policies, and token revocation if needed.
5. Extract `sub`, tenant, client, and scope according to the issuer's and application's semantics; **do not trust ad-hoc claims outside the contract**.
6. Perform authorization **on the actual resource** after authentication, rather than only checking that the token has a good signature.

**Base64URL-decoding the payload only reads its contents—it does not verify the signature.** Avoid accepting `alg: none` tokens or confusing public keys with symmetric keys due to misconfigured libraries. Use properly maintained standard libraries/middleware with explicit trust configuration.

### 3.3. Opaque tokens and token introspection

Not every access token is a JWT. An **opaque token** may be a string carrying no directly readable information for the resource server; the API or gateway must call the authorization server/token introspection endpoint using an agreed mechanism, or use a protected session/token cache layer.

What matters is the **verification result**, not whether the token has three dot-separated segments. With cached introspection, you must consider TTL, token revocation, latency, behavior when the authentication service is unavailable, and access control during failure states.

### 3.4. OAuth and OpenID Connect are not the same thing

- **OAuth 2.0** is primarily a framework for **delegated resource access authorization**; access tokens are used by APIs according to the corresponding protocol and profile.
- **OpenID Connect (OIDC)** is an **identity authentication** layer built on top of OAuth 2.0, providing ID tokens and rules for verifying end-user authentication.
- An **ID token** has an audience intended for the **client application** and should not be substituted for an access token to call a resource API unless the API has an explicit contract for it.

An access token with `scope = "reservations:confirm"` only indicates permissions **granted within the token's scope** by the issuer; it does not prove the caller may confirm **every** reservation across all tenants. Authorization must still check the target resource and server policies.

### 3.5. Client authentication differs from end-user authentication

When `sales-service` calls `warehouse-service` using client credentials, the API can authenticate the **application** `sales-service`. That does not prove **which user clicked the button**.

If work must be executed on behalf of a user, you must design **delegation/on-behalf-of** or another trusted context-propagation mechanism. Do not trust:

```json
{"actingUserId": "admin"}
```

just because the request was sent by an authenticated service. A service may be a valid principal yet still lack authority to **act on behalf of that specific user for that resource**.

## 4. Authorization: who can do what, to which resource, under what conditions?

**Authorization** (*authz*) is the decision to permit or deny based on the **authenticated principal, action, resource, and current context**.

It can be modeled as:

```text
allow = policy(
  principal,
  action,
  resource,
  tenant,
  resourceState,
  environment
)
```

In the warehouse API:

- `principal`: authenticated `user-102` or `sales-service`.
- `action`: `reservations:read`, `reservations:confirm`, `reservations:cancel`.
- `resource`: reservation `res_8472`, belonging to a specific warehouse and tenant.
- `tenant`: `tenant-A` within verified permission boundaries.
- `resourceState`: `reserved`, `confirmed`, or `cancelled`.
- `environment`: for example time policies, access zones, or step-up authentication levels if required by business rules.

### 4.1. RBAC, ABAC, and ReBAC

| Model | Basis for decision | Example | Limitations |
| --- | --- | --- | --- |
| **RBAC** (*Role-Based Access Control*) | Roles assigned to the principal | `warehouse-operator` is allowed to view and confirm reservations per assigned permissions | Checking roles alone easily misses tenant, ownership, and resource state |
| **ABAC** (*Attribute-Based Access Control*) | Attributes of actor, resource, and environment | Allow confirm only when `tenantId` matches, `warehouseId` is in scope, and status is `reserved` | Requires managing attribute sources, policy definitions, and combinatorial testing |
| **ReBAC** (*Relationship-Based Access Control*) | Graph relationships between actor and resource | User is assigned to the warehouse containing the reservation | Requires keeping the relationship graph fresh and managing query cost |
| **Scope-based check** | Permission scopes embedded in the token | Token has `reservations:confirm` | Scope does not replace per-resource and per-tenant permissions |

These models can be combined. For example:

```text
permit confirm(reservation) when:
  principal has scope "reservations:confirm"
  AND appropriate role per policy
  AND principal.tenantId = reservation.tenantId
  AND principal is permitted to operate on reservation.warehouseId
  AND reservation.status = "reserved"
```

Here, the last condition relates to **business state**. When authorization passes but the state is invalid, the API may separate this into a **`409` business conflict error** rather than classifying every failure as `403`. The classification boundary should be documented consistently without leaking information to unauthorized callers.

### 4.2. Endpoint permission differs from object-level permission

Incorrect:

```text
User has permission "reservations:read".
GET /v1/reservations/res_8472 => allow regardless of which tenant res_8472 belongs to.
```

Better:

```text
Is principal authenticated?
Does principal have permission to read the reservation resource type?
Does the specific reservation belong to an authorized tenant and warehouse scope?
Are there sensitive fields in the response that need masking?
=> Only when all checks pass, return the appropriate representation.
```

**Broken Object Level Authorization (BOLA)**, often manifested as **IDOR**, occurs when a system assumes that knowing an ID grants permission to access the corresponding object. Changing an ID in the path from `res_8472` to `res_8473` must never become a way to read or modify another tenant's data.

### 4.3. Field-level and operation-level permissions

Someone allowed to view a reservation is not necessarily allowed to view `internalCost` or `customerPhone`. Someone allowed to edit notes is not automatically allowed to modify `tenantId`, `status`, `unitPrice`, or `approvedBy`.

Avoid implementing updates like:

```javascript
// WRONG: copying every property sent by the client into the loaded record.
Object.assign(reservation, request.body);
```

The design must **allowlist writable fields**, check permissions by action and object, and then apply business rules. This prevents **mass assignment/over-posting**; it complements authorization rather than replacing it.

### 4.4. Authorization must check trusted sources

If a gateway authenticates requests and attaches internal headers containing user/tenant info, downstream services should trust those headers only when:

- The path from client to service prevents callers from bypassing the gateway or spoofing headers.
- The gateway **strips or overwrites client-supplied headers** before constructing the trusted context.
- Service-to-service communication has protected network/workload identity.
- Permission checks are not skipped on background jobs, WebSockets, batch processes, or internal endpoints.

A header like `X-Authenticated-User` **does not become trustworthy just because its name starts with "Authenticated"**. If a service can be called directly, it must verify identity appropriately itself or sit behind a firmly enforced trust boundary.

### 4.5. Default deny and principle of least privilege

A secure policy should:

1. **Deny by default** when an explicit allow decision is missing.
2. Grant only the minimum privileges needed by action, resource, tenant, and duration.
3. Separate read, create, confirm, cancel, admin, and purge permissions; avoid a broad `admin` permission when unnecessary.
4. Enforce permissions on **all execution paths**, including background tasks and cache-served responses.
5. Re-evaluate permissions when conditions change or requests are retried, not only at user login.

### 4.6. State changes between check and write

Suppose the server checks confirmation permission while the reservation is `reserved`, but before updating it another request transitions it to `cancelled`. Correct authentication/authorization **does not solve** concurrency issues.

For sensitive operations, combine:

- Tenant scope and permission checks on the actual resource.
- Atomic update conditions on state/version.
- `ETag`/`If-Match` or appropriate transactions to prevent lost updates.
- Audit outcomes that reflect the **committed result**, not merely passing the permission check.

## 5. Auditing: recording structured evidence, not just printing logs

**Auditing** is the capability to record and inspect noteworthy events to answer: **who did what, to which object, when, from where/via which channel, with what outcome, and why was the decision made?**

Auditing is needed for incident investigation, reconciliation, change control, and certain governance/compliance requirements. However:

- Auditing **is not authentication**: logging a client-supplied `userId` does not prove that user is real.
- Auditing **is not authorization**: logging an unauthorized action does not prevent that action from occurring.
- Auditing **is not merely debug logging**: it requires schema, completeness, protection, retention, and traceability.
- Auditing **does not by itself guarantee absolute non-repudiation**; evidence quality depends on the chain of trust, integrity, time synchronization, and operational controls.

### 5.1. Useful audit fields

| Attribute | Role | Notes |
| --- | --- | --- |
| `eventId` | Audit event identifier | Used for deduplication and correlation, not an error code |
| `occurredAt` | Timestamp when the event occurred | Includes timezone, trusted clock, and clear precision |
| `actor.type`, `actor.id` | Who/which system performed it | Taken from the authenticated context, never trusting self-declared body fields |
| `client.id` | Application that sent the request | May differ from the end user |
| `onBehalfOf` | Principal being delegated for, if any | Recorded only when the delegation source is verified |
| `tenantId` | Resource/actor scope | Not used as an authorization source just because it appears in the event |
| `action` | Business or administrative action | From a stable catalog |
| `resource.type`, `resource.id` | Affected target object | May need redaction/minimization depending on viewer permissions |
| `outcome` | `succeeded`, `denied`, `failed`, or `accepted` when asynchronous | Do not record "succeeded" when a job was only enqueued |
| `reasonCode` | Reason for denial/failure or policy rule | Use stable codes; do not rely on localized messages |
| `requestId`, `traceId` | Link to request/trace | Not an identity, does not validate the event |
| `policyVersion` | Authorization policy used for the decision | Useful when policies evolve |

A public API does not have to return all these fields to consumers. It can return just `requestId` while storing the full audit record in a controlled system. Collection scope must be **minimally sufficient for the purpose**, avoiding unnecessary accumulation of secrets.

### 5.2. Illustrative audit event

```json
{
  "eventId": "audit_evt_7021",
  "occurredAt": "2026-11-27T09:00:05Z",
  "actor": {
    "type": "user",
    "id": "user-102"
  },
  "client": {
    "id": "sales-web"
  },
  "tenantId": "tenant-A",
  "action": "reservation.confirm",
  "resource": {
    "type": "reservation",
    "id": "res_8472"
  },
  "outcome": "succeeded",
  "requestId": "req-7021",
  "traceId": "trace-9172",
  "policyVersion": "warehouse-authz-v3"
}
```

This event states that the operation **succeeded within the defined commit scope**. When a request is only enqueued, the audit log can record `outcome = accepted` and emit another event when the worker finishes; never record `succeeded` prematurely.

### 5.3. Denied events must also be recorded appropriately

If only successful operations are recorded, investigating unauthorized access attempts becomes difficult. For example:

```json
{
  "eventId": "audit_evt_7022",
  "occurredAt": "2026-11-27T09:00:08Z",
  "actor": {
    "type": "service",
    "id": "sales-service"
  },
  "tenantId": "tenant-A",
  "action": "reservation.read",
  "resource": {
    "type": "reservation",
    "id": "res_9001"
  },
  "outcome": "denied",
  "reasonCode": "RESOURCE_OUT_OF_SCOPE",
  "requestId": "req-7022"
}
```

For requests failing before authentication, the actor can be `unknown`/`unauthenticated` along with appropriate connection metadata, **without attributing a valid identity**. When logging IP or device info, consider proxies (`Forwarded`/`X-Forwarded-For` are only trustworthy at managed boundaries), privacy, and retention periods.

### 5.4. Audit events differ from access logs and distributed traces

| Observability data | Primary purpose | Example |
| --- | --- | --- |
| **Access log** | HTTP requests, status, latency | `POST /reservations/... 403 48ms` |
| **Distributed trace** | Path across gateway and services | Spans calling auth service, database, and queue |
| **Metric** | Count and timing trends | `403` rate by route; p95 latency |
| **Audit record** | Structured business/governance evidence | Whether `user-102` was permitted/denied confirming `res_8472` |

These systems should be **linked** via request/trace IDs, not substituted for one another. Traces may be sampled and thus incomplete; audits for critical actions may require **unsampled** collection policies and stricter protection than debug logs.

### 5.5. Preserving audits across network errors and retries

A request may commit before the client times out. The client retries with the same `Idempotency-Key` or ETag; the server must distinguish **two request receipts** from **one committed business change**.

Access logs can record every HTTP attempt, but business audit logs should align with transactions/events so they do not mistakenly emit **two independent success confirmations** when only one change occurred. When high reliability is needed, consider the transactional outbox pattern or equivalent durable mechanism, worker retries, and deduplication by event ID.

If the audit system is unavailable, there must be a clear policy: **fail closed for operations requiring mandatory auditing**, or write durably to an outbox for later forwarding; avoid "swallowing audit write errors" while claiming full traceability.

### 5.6. Protecting audit records

Audits are trustworthy only with proper controls:

- **Integrity:** actors performing operations should not automatically have permission to modify/delete logs; enforce separation of duties and restrict write/read permissions.
- **Retention:** retention periods aligned with practical policies, balancing retention obligations with privacy/data deletion.
- **Ordering and timestamps:** managed clocks, sequence numbers/offsets, or reconciliation mechanisms for late-arriving events.
- **Confidentiality:** encrypt in transit and at rest as required; avoid logging passwords, access tokens, API keys, or full sensitive payloads.
- **Availability and searchability:** query by actor, resource, action, time, and request ID; allow queries only by authorized personnel.
- **Tamper resistance:** append-only stores, immutability controls, signatures/hash chains, or equivalent mechanisms if the threat model requires them; understand each mechanism's limits.

An unmanaged free-text log file does not automatically satisfy these goals.

## 6. End-to-end flow: from user to service and audit

Suppose a business user in `tenant-A` logs in via an identity provider and uses the sales application to confirm a reservation:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Sales Application
    participant IDP as Identity / Authorization Server
    participant G as API Gateway
    participant S as Warehouse API
    participant DB as Reservation Store
    participant L as Audit / Outbox
    U->>C: Log in / initiate session
    C->>IDP: Appropriate authentication flow
    IDP-->>C: Issued token/session
    U->>C: Confirm res_8472
    C->>G: POST confirm + access token
    G->>G: Validate token and trust boundary
    G->>S: Forward protected principal/claims
    S->>DB: Load res_8472 in matching tenant
    S->>S: Check scope, role, tenant, object permissions
    alt Not permitted
        S->>L: Audit denied
        S-->>G: 403 / 404 per policy
        G-->>C: Error with appropriate public code
    else Permitted
        S->>DB: Check state + atomic update
        S->>L: Record durable audit event per policy
        S-->>G: 200 / 204 per contract
        G-->>C: Success
    end
```

This diagram illustrates **one way to separate responsibilities**. If the gateway handles authentication while the service handles object-level authorization, the service must receive a **trusted context** and must not allow checks to be bypassed via direct calls. If tokens are verified directly at the service, there is no need to assume the gateway is the sole authentication point.

### 6.1. Who is responsible for each step?

| Component | Example responsibilities | What not to assume |
| --- | --- | --- |
| Identity provider | Register/issue and verify identity details per chosen mechanism | That the IDP knows whether a user can edit every reservation |
| Authorization server | Issue tokens and scopes per issuance policy | That a valid access token is enough to access any object |
| Gateway | Protect the perimeter, optionally validate tokens/rate limits | That the gateway knows all resource state rules |
| Warehouse API | Enforce permissions by action/resource/tenant and business rules; execute operations | That client-declared `userId`/`tenantId` are trustworthy |
| Database | Provide state and constraints for atomic writes | That querying by ID without tenant scoping is safe |
| Audit pipeline | Collect, store, protect, and enable querying of events | That tracing/debug logs are automatically complete audits |
| API consumer | Send valid credentials, handle status/codes, protect secrets | That having a token guarantees every request will succeed |

## 7. Distinguishing 401, 403, and 404 in the API contract

HTTP status codes are observable by consumers. Use accurate semantics while avoiding sensitive information disclosure.

| Scenario | Appropriate status | Meaning |
| --- | --- | --- |
| No credentials provided for an endpoint requiring authentication | `401 Unauthorized` | Valid authentication required; server returns `WWW-Authenticate` per mechanism |
| Expired/invalid bearer token | `401 Unauthorized` | Request could not be authenticated under the chosen scheme |
| Principal is authenticated but lacks scope/permission for the action | `403 Forbidden` | Request understood but authorization refused |
| No permission to see the existence of another tenant's resource | `404 Not Found` may be chosen | Conceal existence per policy without saying the resource never existed |
| Principal has permission, but resource state prevents confirmation | `409 Conflict` if appropriate | Business conflict, **not automatically an authentication error** |
| `If-Match` precondition fails | `412 Precondition Failed` | HTTP precondition unmet, not a permission failure |
| Authorized, but request exceeds rate limit | `429 Too Many Requests` when appropriate | Rate limiting is a separate control mechanism |

**The name `401 Unauthorized` can be misleading**: in HTTP, it relates to requiring **authentication**. For a caller that is authenticated but lacks sufficient permissions, `403` usually reflects the situation more clearly. `404` can be used to avoid disclosing a forbidden resource per policy; avoid returning `403` along with detailed state of another tenant's resource.

### 7.1. Example of missing or invalid bearer token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="warehouse", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/authentication-failed",
  "title": "Unable to authenticate request",
  "status": 401,
  "code": "AUTHENTICATION_FAILED",
  "detail": "Authentication credentials are invalid or expired."
}
```

`WWW-Authenticate` has standard semantics and must match the scheme. When **no credentials are provided**, the bearer challenge may include only the realm without providing `invalid_token`. The example above applies when **a token was sent but is invalid**.

Never return raw tokens, sensitive JWT claims, secret keys, or detailed internal causes in `detail`.

### 7.2. Example of authenticated but unauthorized

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/insufficient-permission",
  "title": "Operation not permitted",
  "status": 403,
  "code": "INSUFFICIENT_PERMISSION"
}
```

When using Bearer authentication under the corresponding profile, the server can also send `WWW-Authenticate` with `error="insufficient_scope"` and the appropriate scope **if safe to disclose**. The error body is not required to expose the full list of internal permissions or detailed reasons.

### 7.3. Error responses are part of the contract

The API can use **Problem Details (RFC 9457)** with `Content-Type: application/problem+json`. The fields `type`, `title`, `status`, and `detail` belong to the standard model; `code` is an **extension field defined by the example API**.

Clients should handle **HTTP status + problem type or stable code**, rather than parsing prose in `detail`. If `requestId` is present, it supports tracing and **is not proof of identity or permission**.

## 8. Secrets: credentials must be managed across their lifecycle

This chapter is titled **Identity, Authentication, and Secrets** because many authentication mechanisms rely on credentials/secrets; if poorly managed, every authorization layer behind them can be abused.

### 8.1. Distinguishing IDs, credentials, and permissions

| Data | Is it secret? | What is it used for? |
| --- | --- | --- |
| `userId`, `client_id` | Usually **not** a secret | Identify principal/client |
| Password | **Yes** | Prove knowledge factor during authentication |
| Secret API key | **Yes** | Can authenticate a client per contract |
| OAuth client secret | **Yes** for confidential clients | Prove client identity per corresponding mechanism |
| Bearer access token | **Must be protected like a secret** | Allows API calls within token scope; leaked tokens can be replayed |
| Refresh token | **Highly sensitive** | Request new tokens per policy; requires strict storage/rotation/revocation |
| Private key, mTLS key | **Yes** | Prove key possession; never share arbitrarily |
| HTTP scope/role claim | Not inherently secret | Represents granted attributes/permissions, **does not replace authorization checks** |

### 8.2. Credential lifecycle

A managed credential should cover:

1. **Provisioning:** authoritative issuer, defined identity and purpose, least privilege.
2. **Storage:** secret manager/key vault or appropriate store; restricted read access, encrypted/protected according to risk. Never commit to Git.
3. **Distribution:** transmitted over protected channels; never embedded in query strings, URLs, or screenshots/debug logs.
4. **Usage:** constrained by audience, TTL, scope, rate limits, and leak protections. Never share one credential across all environments.
5. **Rotation:** planned key/token replacement with reasonable overlap periods and tested rollback.
6. **Revocation/expiration:** ability to invalidate upon employee departure, app compromise, leaked credentials, or permission changes.
7. **Monitoring:** detect anomalous usage and record safe audits without logging the **secret value itself**.

Environment variables can be a way to **inject configuration** into a process, but they are not inherently a secure secret store: secrets can still appear in dumps, admin dashboards, debug logs, or deployment systems. Never claim "putting it in an environment variable means it is encrypted and rotation-managed."

### 8.3. When a secret is leaked

Actions should depend on the secret type and policy:

- Revoke/disable the suspected compromised credential; issue a new one.
- Inspect usage history via secure audits and metrics.
- Determine affected tenants, APIs, time window, and permissions.
- Consider rotating related keys, updating clients, and testing.
- Never repost the token in tickets, emails, logs, or support responses.

A `requestId` helps trace an incident, but it does not make a leaked credential harmless.

## 9. Authorization decisions in a multi-tenant system

Suppose there are two reservations:

| Reservation | Tenant | Warehouse | Status |
| --- | --- | --- | --- |
| `res_8472` | `tenant-A` | `WH-HCM` | `reserved` |
| `res_9001` | `tenant-B` | `WH-HN` | `reserved` |

Authenticated principal:

```json
{
  "principalId": "user-102",
  "tenantId": "tenant-A",
  "roles": ["warehouse-operator"],
  "scopes": ["reservations:read", "reservations:confirm"],
  "allowedWarehouses": ["WH-HCM"]
}
```

This is a **trusted context verified/mapped by the API**, not a client-sent payload granting itself permissions.

### 9.1. Illustrative decision matrix

| Request | Authentication | Authorization | Outcome per example policy |
| --- | --- | --- | --- |
| `GET res_8472` by user-102 | Valid | Tenant/warehouse and read permission match | Allow, `200` |
| `POST res_8472/confirm` by user-102 | Valid | Has confirm permission; state valid | Allow if transaction checks pass |
| `GET res_9001` by user-102 | Valid | Different tenant | Deny; possibly `404` to avoid leaking resource |
| `POST res_8472/confirm` with token lacking confirm scope | Valid | Lacks operation permission | `403` |
| `GET res_8472` without credentials | Unauthenticated | No authenticated principal | `401` + appropriate challenge |
| `POST res_8472/confirm` when already `cancelled` | Valid | Has operation permission | `409` per business rule if API chooses |
| `POST res_8472/confirm` with stale `If-Match` | Valid | Has operation permission | `412` if HTTP precondition fails |

If a resource is not permitted to be viewed, the API must avoid letting **differences across `403`, `404`, error bodies, and response times** become an unintended existence oracle. Changing HTTP status codes alone cannot guarantee protection against all side channels; data policies, query limits, and system controls are also needed.

### 9.2. Never treat tenant from query string as source of truth

Incorrect:

```http
GET /v1/reservations/res_9001?tenantId=tenant-B HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <token-of-tenant-A>
```

where the server trusts the query `tenantId` to load tenant B's data. Instead, the API uses the **trusted principal context** to determine permitted tenants, then scopes the query:

```text
SELECT reservation
WHERE id = requestedId
  AND tenant_id IN authorizedTenantScope(principal)
```

This is a conceptual description; real applications need parameterized queries, action-based permission checks, state checks, SQL injection protection, and policies preventing errors/metrics from leaking data.

### 9.3. Pseudocode for object-level checks

```typescript
async function confirmReservation(request: RequestContext) {
  const principal = await authenticate(request); // trusted context
  if (!principal) {
    throw apiProblem(401, "AUTHENTICATION_REQUIRED");
  }

  const reservation = await repository.findInAuthorizedTenantScope(
    request.params.reservationId,
    principal.allowedTenantIds
  );
  if (!reservation) {
    throw apiProblem(404, "RESERVATION_NOT_FOUND");
  }

  if (!can(principal, "reservation.confirm", reservation)) {
    await auditDecision(principal, "reservation.confirm", reservation, "denied");
    throw apiProblem(403, "INSUFFICIENT_PERMISSION");
  }

  // Update atomically with status/version conditions; simplified example.
  const outcome = await reservationService.confirmAtomically(
    reservation,
    request.headers["if-match"]
  );
  await recordAuditResultDurably(principal, reservation, outcome);
  return outcome;
}
```

This is only **illustrative pseudocode for the verification flow**, not a production-ready implementation. You must ensure audit durability matches business commit guarantees, handle pre/post-commit errors, process `If-Match` per HTTP semantics, redact information based on permissions, and disallow writes to resources whose state changed between steps.

## 10. Identity when services call services or run background jobs

In integration systems, many operations do not originate directly from an interactive user session:

- A scheduler syncing inventory every 5 minutes.
- A worker processing a data recovery job.
- An API gateway calling an internal service.
- A payment service calling an invoicing service.

In these cases, **workload identity** is a real principal that needs authentication and authorization. Never use a shared `admin` account with unrestricted permissions that cannot distinguish actions by service.

### 10.1. Service authentication does not automatically carry user permissions

Suppose `sales-service` is authenticated via mTLS and wants to confirm a reservation on behalf of `user-102`. The server must determine:

1. Is `sales-service` allowed to **invoke** `reservation.confirm`?
2. Is it acting **for itself** or **on behalf of user-102**?
3. If on behalf of a user, how are the delegation source, lifetime, and target **verified**?
4. How are user permissions and service permissions combined? **Implicit privilege escalation** must never happen.
5. How must the audit record the **service actor** and the **on-behalf-of subject** from verified sources?

An audit model might look like:

```json
{
  "actor": {"type": "service", "id": "sales-service"},
  "onBehalfOf": {"type": "user", "id": "user-102"},
  "action": "reservation.confirm",
  "resource": {"id": "res_8472"},
  "outcome": "succeeded"
}
```

**Never record `onBehalfOf` from an arbitrary JSON field** if the server has not verified delegation. When a job runs hours later, the initiator's permissions may have changed; the system must specify clearly whether permissions are re-evaluated at execution time or governed by a time-bounded approved authorization grant per contract.

### 10.2. Queues and events are also trust boundaries

Receiving a message from a broker is not enough to assume it was published by an authorized service. Depending on the threat model, you need to protect publish/consume permissions, service identity, message integrity, and origin; and enforce replay/deduplication, tenant scoping, and authorization at the consumer.

A message containing `actorId` does not prove that actor is valid. Consumer audits must reflect the **verified message publisher** and applied policies, rather than copying arbitrary claims from an untrusted payload.

## 11. Performance and reliability must not break trust boundaries

### 11.1. Conditional caching for authentication/authorization

Remote token validation or relationship-based authorization lookups can be expensive. Caching can help performance, but must define:

- Cache keys by **token/principal/tenant/scope/resource/action**, not a generic `userId` missing context.
- Cache TTLs not exceeding token/permission revocation commitments if required by the mechanism.
- Invalidation or explicitly bounded staleness policies when roles or object ownership change.
- Never cache a "permit" for one object and apply it to another.
- Never serve tenant A's cached data to tenant B.

If the authorization service loses connectivity, sensitive systems typically choose **deny/fail closed** per policy rather than allowing traffic to keep `2xx` rates high. However, proper fallback mechanisms should be designed so the entire system does not go down due to an unprepared dependency.

### 11.2. Auditing has its own operational cost

Auditing every high-volume read can create significant load. Distinguish **mandatory full-capture events** (permission changes, sensitive operations, auditable data access) from operational logs/metrics that can be aggregated or sampled based on risk. Never stop recording contractually/policy-mandated events "for performance reasons."

Decoupling the audit pipeline from the response path is safe only when data is **persisted durably before or alongside the commit** at the required guarantee level; enqueueing non-durably and reporting success risks losing events if a process crashes.

### 11.3. Permission errors and retries

A `401` due to an expired token can trigger a **token refresh flow** via the appropriate mechanism, not endless retries with the old token. A `403` is generally not fixed by repeating the exact same request. A `404` may reflect a resource-hiding policy. A `5xx` does not automatically justify retrying a `POST` with side effects; idempotency/reconciliation must be considered.

Consumers need to distinguish **authentication errors**, **permission errors**, **business conflicts**, and **dependency failures**, because recovery actions differ.

## 12. OpenAPI contract for authentication requirements and error responses

The OpenAPI 3.1 example below uses OAuth 2.0 **client credentials** as an illustrative machine-to-machine mechanism. For end users, login/authorization flows differ and must be specified separately; never assume client credentials represent a logged-in user.

```yaml
openapi: 3.1.0
info:
  title: Warehouse Reservation API
  version: "1.0"
components:
  securitySchemes:
    warehouseOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            reservations:read: Read authorized reservations
            reservations:confirm: Confirm authorized reservations
paths:
  /v1/reservations/{reservationId}:
    get:
      security:
        - warehouseOAuth: [reservations:read]
      parameters:
        - in: path
          name: reservationId
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Authorized reservation
        "401":
          description: Caller could not be authenticated
        "403":
          description: Caller lacks read permission
        "404":
          description: Resource not found or not disclosed
  /v1/reservations/{reservationId}/confirm:
    post:
      security:
        - warehouseOAuth: [reservations:confirm]
      parameters:
        - in: path
          name: reservationId
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Confirmed successfully per contract
        "401":
          description: Caller could not be authenticated
        "403":
          description: Not authorized to confirm this reservation
        "404":
          description: Resource not found or not disclosed
        "409":
          description: Business state does not allow confirmation
```

This is a **condensed snippet** illustrating security schemes and responses, not sufficient for production: you also need request/response schemas, `application/problem+json`, `If-Match`/idempotency where applicable, tenant policies, rate limits, auditing, and explicit per-resource permission descriptions.

**Declaring scopes in OpenAPI does not enforce authorization.** If the implementation only checks the `reservations:confirm` scope while ignoring tenant/object checks, a vulnerability remains. The contract documentation must explicitly state that **operation permissions are bound to resources**.

## 13. Common misconceptions

| Misconception | Why it is wrong | Accurate understanding |
| --- | --- | --- |
| "Having `userId` means authenticated." | IDs can be self-declared by the caller | Requires verified credentials/session |
| "If a token decodes, it is valid." | Decoding does not verify signature, issuer, audience, or expiration | Validate fully against trust configuration |
| "OAuth 2.0 and OIDC are the same." | OAuth focuses on delegated authorization; OIDC adds authentication | Distinguish access tokens from ID tokens |
| "Having scope `admin` grants access to all tenants." | Scope/role alone is insufficient for per-resource access | Check tenant, relationships, and state |
| "UUIDs are hard to guess so permission checks aren't needed." | IDs leak via logs, links, or sharing | Every object request requires authorization |
| "Gateway handled authn so the service doesn't need authz." | Gateway may lack object/tenant/state knowledge | Protect boundaries and enforce permissions in the right place |
| "`403` means not logged in." | Caller may be authenticated yet denied | Distinguish `401` and `403` per HTTP semantics |
| "Audit logs are debug logs." | Debug logs can be sampled or lack actor/outcome | Audits need proper schema and durability/integrity |
| "Logging `actorId` from the body is enough for auditing." | Callers can spoof actors | Take principal from the authenticated context |
| "Credentials in environment variables are completely safe." | Can leak via dumps, logs, pipelines, OS permissions | Manage secrets across their full lifecycle |
| "Once authorized at request start, all later writes are valid." | State/permissions can change; race conditions occur | Check at the right time and write atomically |
| "Auditing successful requests is enough." | Misses evidence of denied and failed attempts | Log events per policy with accurate outcomes |

## 14. Contract and security test matrix

| ID | Test scenario | Observable expectation |
| --- | --- | --- |
| IAM-01 | Request without credentials to an endpoint requiring authn | `401` and appropriate challenge; operation not executed |
| IAM-02 | Expired bearer token | `401` with safe public error; no actor accepted from unverified claims |
| IAM-03 | JWT with invalid signature | Rejected; payload never decoded and accepted |
| IAM-04 | Valid token with `aud` for a different API | Rejected; valid issuer alone is insufficient |
| IAM-05 | Valid token lacking `reservations:confirm` scope | `403` per contract; not confirmed |
| IAM-06 | Token has scope, but object belongs to another tenant | Denied via object-level authorization; no cross-tenant data leak |
| IAM-07 | Caller swaps path ID to another reservation | Cannot read/modify if unauthorized; prevents BOLA/IDOR |
| IAM-08 | Caller spoofs `X-User-Id: admin` | Does not alter authenticated principal |
| IAM-09 | Caller spoofs tenant header from outside the gateway | Header untrusted; tenant verified from protected context |
| IAM-10 | Permission to read reservation but not confirm | Read permitted per policy; confirm denied |
| IAM-11 | Permission to confirm, but state is `cancelled` | Rejected per business rules, write does not succeed |
| IAM-12 | Authorized, but stale `If-Match` | `412` if HTTP precondition fails; no overwrite |
| IAM-13 | Body attempts to set `isApproved=true` or `tenantId` | Fields not writable; prevents mass assignment |
| IAM-14 | Authenticated service self-declares `onBehalfOf=admin` | Delegation rejected without proof |
| IAM-15 | Valid mTLS workload, but service lacks action permission | Denied at authz layer; mTLS does not grant all permissions |
| IAM-16 | Token revoked / permission changed within cache window | Behavior follows published TTL/invalidation/revocation policy |
| IAM-17 | Repeated identical requests with idempotency key | No duplicate side effects; audit accurately reflects business event |
| IAM-18 | Request denied due to insufficient permission | Audit records `denied` outcome per policy with actor from trusted source |
| IAM-19 | Request fails prior to authn | Audit records `unauthenticated` actor, no spoofed user identity |
| IAM-20 | Request creates an async job | Audit distinguishes `accepted` from worker `succeeded`/`failed` |
| IAM-21 | Audit sink temporarily unavailable | Enforces fail-closed or durable outbox policy; no loss of mandatory evidence |
| IAM-22 | Token/API key present in request | Does not appear in error responses, access logs, or traces |
| IAM-23 | Tenant A caller queries Tenant B audits | No cross-tenant event leakage |
| IAM-24 | Role downgraded while job is running | Behavior follows published reauthorization/delegation policy |
| IAM-25 | Gateway and service disagree on identity contexts | Mismatch detected; no silent privilege escalation |
| IAM-26 | SDK receives `401`, `403`, `404` | Classified accurately without blind retries |
| IAM-27 | Client uses OIDC ID token instead of access token | Resource API rejects if not issued for the API's audience/profile |
| IAM-28 | Audit event has valid `requestId` but unverified actor | `requestId` is not treated as authentication proof |

### 14.1. Given–When–Then acceptance criteria

```text
AC-IAM-01: Tenant isolation
Given principal user-102 is authenticated and belongs to tenant-A
And   res_9001 belongs to tenant-B
When  user-102 calls GET /v1/reservations/res_9001
Then  the API rejects per published 403/404 policy
And   returns no sensitive data or metadata from tenant-B
And   audit logs the attempt if required by policy

AC-IAM-02: Scope does not replace object authorization
Given a token with scope reservations:confirm
And   the principal is not assigned to the warehouse containing res_8472
When  the principal calls POST /v1/reservations/res_8472/confirm
Then  the API does not confirm the reservation
And   the response reflects an appropriate authorization error

AC-IAM-03: Audit attribution
Given sales-service is authenticated via workload identity
And   there is no delegation evidence for user-102
When  the service sends body {"actingUserId":"user-102"}
Then  the system does not treat user-102 as the authenticated actor
And   audit records the real actor as sales-service, or rejects per policy

AC-IAM-04: Invalid token
Given a JWT with an aud belonging to another resource server
When  the token is sent to warehouse-api
Then  no valid principal is established for this API
And   the request executes no actions with side effects
```

Tests must observe **database state, business outcomes, and audit records**, not just HTTP status codes. Cross-tenant access tests must run in authorized environments against test resources; never use unauthorized real data for testing.

## 15. Case-study exercises

### Scenario 1 — Client sets its own user ID

An API receives `X-User-Id: manager-01` and grants order approval permission because that manager exists in the database.

**Analysis:** This is only **self-declared identification**, not authentication. The server must verify trusted credentials/context, establish the principal, and then check approval permissions on the resource. Never trust headers from uncontrolled clients.

### Scenario 2 — Valid access token accessing another tenant

A token is issued by the right issuer, is unexpired, and has `reservations:read` scope. The caller tries to read `res_9001` belonging to another tenant.

**Analysis:** Authentication may succeed, but **authorization must deny** because the object is out of scope. Path IDs and scopes do not grant access to every object. The API can return `404` to avoid leaking existence when policy requires.

### Scenario 3 — Service calling on behalf of a user

`sales-service` uses client credentials and sends JSON containing `userId: "user-102"` to confirm an order.

**Analysis:** The credential proves the **service**, not the user in the body. If user delegation is required, use verified delegation/context; audit records must distinguish the service actor from the on-behalf-of user.

### Scenario 4 — `401` or `403`?

Request A has no token; request B has a valid token but lacks permission to cancel reservations.

**Analysis:** A typically receives **`401`** with an appropriate `WWW-Authenticate` header. B typically receives **`403`** because it is authenticated but unauthorized. If the API hides unauthorized resources, it can return `404` per policy.

### Scenario 5 — Audited as succeeded, yet job failed

An API receives a purge request, records `outcome: succeeded`, and returns `202 Accepted`. The worker later reports an error.

**Analysis:** `202` only means **accepted for processing**, not completed. Audits must distinguish `accepted`, `running`, `failed`, or `succeeded` across the job lifecycle; never record success prematurely.

### Scenario 6 — Secret present in logs

An application logs all request headers for debugging, including `Authorization: Bearer ...`.

**Analysis:** This is a credential leak. Mask/strip tokens in logs and traces, restrict log access, rotate/revoke if exposed, and check everywhere secrets might have been copied.

### Scenario 7 — Admin role after leaving the company

An employee's permissions are revoked, but the authorization cache keeps `permit` for several hours.

**Analysis:** A contract is needed for revocation, TTL/invalidation, and cache keys scoped properly to principal/resource/action/tenant. Permission revocation speed is a business/security requirement, not just a performance tuning detail.

### Scenario 8 — Audit logs username from body

A request is rejected due to an invalid token, yet the audit log records the actor as the username sent in the request.

**Analysis:** Wrong evidence source for auditing. When authn fails, record `unauthenticated` and controlled connection metadata; never assign a verified identity based on untrusted claims.

## 16. Checklist for designing resource-protecting APIs

1. **Identity:** Is the principal a user, service, or workload? Is there a stable identifier within issuer/tenant scope?
2. **Trust boundary:** Which claims come from verified sources and which are self-declared by clients? Are gateway headers protected against spoofing?
3. **Authentication:** Are credentials/tokens validated for issuer, audience, signature, expiration, and policy? Are access tokens distinguished from ID tokens?
4. **Secrets:** Are TLS, storage, distribution, rotation, revocation, log redaction, and access restrictions in place?
5. **Authorization:** Are action, object, tenant, role/scope/attributes, and state checked at the proper time?
6. **Object-level authorization:** Can changing an ID in the URI read or modify unauthorized objects?
7. **Field-level authorization:** Do responses and updates mask/disallow sensitive fields and prevent mass assignment?
8. **Delegation:** Does service-to-service communication distinguish the actor from the delegated user, without trusting self-declared `onBehalfOf`?
9. **HTTP:** Are `401`/`403`/`404`/`409`/`412` accurately distinguished with machine-readable error responses?
10. **Audit schema:** Are actor, action, resource, tenant, outcome, timestamp, and request ID trustworthy?
11. **Audit reliability:** Are critical records persisted durably, protected from tampering, reconciled on retries, and access-controlled for queries?
12. **Performance/availability:** Do authz caches have clear expiry/revocation policies; are auth service and audit sink failures handled according to risk?
13. **Compatibility:** Is there a consumer upgrade plan when changing scopes, policies, error codes, token issuers, or authentication requirements?
14. **Testing:** Are there tests for cross-tenant access, IDOR/BOLA, invalid tokens, missing scopes, spoofed headers, delegation, audit failures, and secret leakage?

## Key Takeaways

**Identification** answers "who is the claimed caller?". **Authentication** answers "what evidence proves that identity?". **Authorization** answers "is the authenticated subject allowed to perform this action on this resource in the current context?". **Auditing** answers "can we trace and verify what actually happened, and with what level of trust?".

In an integration API, these four layers must be **connected without being conflated**: identity comes from verifiable sources; credentials are protected across their lifecycle; authorization is enforced per resource and tenant; and audits capture trustworthy, protected evidence. Such a contract both prevents unauthorized access and supports investigation and operations as systems scale, evolve versions, or encounter failures.
