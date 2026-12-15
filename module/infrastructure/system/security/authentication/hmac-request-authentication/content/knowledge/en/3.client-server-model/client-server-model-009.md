# Authorization After Authentication in the HMAC Client–Server Model

## 1. Two Different Questions on the Same Request

In the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module, the client uses a **shared secret** to compute an HMAC over a **canonical request** per the signing contract. The canonical request may contain the HTTP method, raw URI, selected required headers, and a hash of the raw body. The server can verify the signature, validate timestamp/nonce to prevent replay, and identify the party holding the secret.

However, a valid signature **does not grant permission to perform every operation**. The system must answer two questions in sequence:

- **Authentication:** “Which party sent this request, and did they prove possession of a valid shared secret?”
- **Authorization:** “Is this authenticated party permitted to perform a *specific action* on a *specific resource* in the *current context*?”

For example, partner application `client-17` holds a valid secret and permission to create payments for `merchant-42`. The request below can have a completely valid HMAC and still must be denied:

```http
POST /v1/merchants/merchant-99/payments HTTP/1.1
Content-Type: application/json
X-HMAC-Key-Id: client-17:v3
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 2cbe36cfeb154e97b838d5b2462d96d1
X-HMAC-Signature: <base64-hmac-sha256>

{"amountMinor":125000,"currency":"VND","destinationAccount":"A123"}
```

Once the server verifies successfully, the result establishes only that the request came from registered application `client-17`. This application's permissions belong to `merchant-42`, whereas the URI requests creating a payment for `merchant-99`. Without valid delegation, **authorization must return `403 Forbidden`**, even though HMAC, timestamp, and nonce are all valid.

### Learning Objectives

After this lesson, you will be able to:

1. Interpret the flow **client → gateway/server → authenticated principal → policy → resource**.
2. Design mappings from `keyId` and shared secret to a **trusted principal**, separated from access permissions.
3. Enforce permissions across **endpoint, action, tenant, resource, and business attributes**.
4. Recognize risks of **IDOR/BOLA, identity spoofing, confused deputy, stale cached permissions**, and gateway bypasses.
5. Test scenarios where HMAC passes while authorization fails, including during key rotation and through reverse proxies.

## 2. Principals Must Be Created by the Server

### 2.1 Distinguishing Key ID, Secret, Principal, and Permissions

| Item | Role | Trustworthy Immediately Upon Receiving HTTP Request? |
| --- | --- | --- |
| `X-HMAC-Key-Id` | Hint to select a secret/version to *attempt verification*. | **No**. Client supplies this value. |
| Shared secret | Secret used to compute/verify HMAC. | Must come only from a server-managed key store; never accepted from the request. |
| HMAC signature | Proof of integrity for **signed bytes** and that sender knows the secret. | Only after the server builds the exact canonical request and compares signatures. |
| Timestamp + nonce | Bounds replay of a signed request. | Must check time window and atomically record nonce in a shared store. |
| `AuthenticatedPrincipal` | Verified application/partner identity; e.g., `client-17` belonging to `tenant-42`. | Yes, **if** built by the server after completing authentication. |
| Scope/role/grant | Actions/resources the principal may use. | Yes, **if** retrieved from a server-managed policy/identity store and still active. |
| `merchantId`, `paymentId`, `tenantId` in URI/body | Target resource or context requested by the client. | **Not automatically**. Even when signed, they remain client-chosen data. |

A relationship might look like:

```text
keyId "client-17:v3"
    └─ active key, valid secret
          └─ HMAC + timestamp + nonce PASS
                └─ principal { applicationId: "client-17",
                               homeTenant: "tenant-42" }
                      └─ server-side grants:
                          payments:create on merchant-42
                          payments:read   on merchant-42
```

`keyId` often embeds a version number to support **key rotation**. Do not split `client-17:v3` by string slicing and treat `client-17` or `v3` as a permission. The mapping from valid keys to identities and key states must live server-side. When two keys belong to the same application during rotation, they usually map to the same principal while having separate signature-acceptance states.

### 2.2 Minimum Chain of Responsibility

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant V as HMAC verifier
    participant N as Nonce store
    participant P as Policy/authorization
    participant D as Domain/DB
    C->>V: Signed request: method/URI/headers/body
    V->>V: Validate syntax, key, timestamp, canonical HMAC
    alt Authentication fails
        V-->>C: 401 Unauthorized (or appropriate format error)
    else Signature and key valid
        V->>N: Atomically reserve nonce
        alt Duplicate nonce
            N-->>C: Reject replay
        else Nonce store unavailable
            N-->>C: 503 / fail-closed
        else Fresh nonce
            V->>P: AuthenticatedPrincipal + action + resource
            P->>D: Lookup permissions/ownership, resource state
            alt Insufficient permissions
                P-->>C: 403 Forbidden (or 404 per policy)
            else Authorized
                P->>D: Execute business logic within tenant boundary
                D-->>C: Result
            end
        end
    end
```

Create the principal only after signature and anti-replay checks succeed. Never construct a principal directly from unverified `X-Client-Id`, `X-Tenant-Id`, `X-Role`, or `keyId` values. **Reserving the nonce before authorization** ensures that an authenticated request denied by permissions cannot be reused later if policy changes during the timestamp window.

### 2.3 Different HTTP Statuses Carry Different Meanings

| Outcome | Common Meaning | Scenario |
| --- | --- | --- |
| `400 Bad Request` | Request violates protocol format/syntax. | Unparseable timestamp, duplicate headers; exact handling per API contract. |
| `401 Unauthorized` | Authentication did not succeed. | Invalid key, wrong HMAC, expired request, or failed authn conditions. |
| `403 Forbidden` | Authenticated, yet **not permitted** to perform this action. | `client-17` creates a payment for a merchant outside its grants. |
| `404 Not Found` | Resource does not exist, or system **intentionally hides** existence of resources caller may not view. | Accessing another tenant's payment under anti-enumeration policy. |
| `503 Service Unavailable` | Cannot guarantee verification due to dependent infrastructure failure. | Required nonce store or key-status check mechanism unavailable. |

An API may unify authentication responses to avoid revealing whether a key ID exists. `403` vs. `404` on sensitive resources needs a clear, consistent convention; do not let differing status codes inadvertently leak IDs belonging to another tenant.

## 3. Signing Contract Directly Impacts Authorization

Authorization checks **method, action, resource, and business data**. If a client can alter a field affecting any of these without invalidating the HMAC, the trust boundary is broken.

### 3.1 Data That Must Be Protected

Illustrative HMAC-SHA256 contract signing these values:

```text
HMAC-SHA256
POST
/v1/merchants/merchant-42/payments
content-type:application/json
x-hmac-key-id:client-17:v3
x-hmac-timestamp:1795838400
x-hmac-nonce:2cbe36cfeb154e97b838d5b2462d96d1
body-sha256:<lowercase-hex-sha256-of-raw-body>
```

The `body-sha256:...` line must hold the real hash when signing. Client and server must agree precisely on format, UTF-8, raw query/percent-encoding handling, and headers. In the contract above, **method, merchant in path, anti-replay headers, and body bytes** are covered by the signature. Changing `POST` to `DELETE`, `merchant-42` to `merchant-99`, or `amountMinor` in the body without knowing the secret will invalidate the signature.

Distinguish two different risks:

- **Tampering without the secret:** signature verification prevents modifying signed fields, including resource/amount if the contract covers them.
- **Client with secret exceeding authority:** the client can **sign a brand-new request** for `merchant-99`. The signature remains valid, and only **authorization** stops the unauthorized access.

Never reason “this field was signed, so the sender is allowed to use that value.” HMAC protects **data integrity**, whereas permission to use values is decided by server-side policy.

### 3.2 Selecting Components to Sign Based on Permission Decisions

| Request Component | Consequence If Omitted from Signing Contract | Recommendation |
| --- | --- | --- |
| Method | Action can be swapped when one URI supports multiple methods. | Sign the actual method. |
| Raw path and query | Resource ID, tenant ID, filter parameters, or security-relevant pagination can be changed. | Sign raw request target per contract, specifying canonicalization clearly. |
| Body bytes or digest | Amount, destination account, or target entity can be altered. | Sign SHA-256 of raw body or protect content per chosen signing standard. |
| Policy-affecting headers | Idempotency key, audience, impersonation request, or business-impacting headers can be changed. | Sign security-relevant headers; standardize reading/trimming/duplicate rules. |
| Timestamp, nonce, key ID | Anti-replay parameters or key identifier can be tampered with. | Mandatory to cover when used in authentication. |
| Client-sent `X-Tenant-Id` or `X-Role` | Spoofing risk if code trusts values directly. | Preferably derive tenant/role from server-side principal; if a header is a request parameter, still authorize it. |

**Proxies/gateways require special attention:** a gateway may rewrite URIs, normalize percent-encoding, change `Host`, or decompress bodies. If the backend verifies against a transformed request differing from the signed bytes, signatures fail; if layers **authorize against different resource interpretations**, authorization vulnerabilities can arise. Align on a single interpretation of method, route, and tenant/resource across verifier, authorizer, and business execution.

## 4. Permissions Must Be Checked in Multiple Layers

A B2B application might hold the `payments:create` scope, yet that is usually **not enough** to create payments for every merchant. At least these layers are needed:

1. **Endpoint/action permission:** does the principal hold `payments:create`, `payments:read`, or `payments:refund` corresponding to the invoked action?
2. **Tenant/resource permission:** is the principal allowed to act on the specific `merchantId` or `paymentId`? Permission may stem from ownership, an ACL, or a delegation grant.
3. **Attribute conditions (ABAC):** does the request fall within permitted monetary limits, transaction types, environments, partner statuses, or destination accounts?
4. **Business and data rules:** is the resource in a valid state for the operation, is the request valid, and is idempotency guaranteed?

Scopes, RBAC, and ABAC complement each other. A `payments:refund` permission may come from a server-stored role, yet refund authorization still checks **which tenant owns the payment**, **whether the amount exceeds what was paid**, and **whether status allows refunding**.

### 4.1 Example Permission Matrix

Suppose the server holds this policy:

| Authenticated Client | Scope | Server-Side Resource Permission | Example Decision |
| --- | --- | --- | --- |
| `client-17`, tenant `tenant-42` | `payments:create`, `payments:read` | `merchant-42` | Allowed to create payment for `merchant-42` when extra conditions pass. |
| `client-17`, tenant `tenant-42` | `payments:create`, `payments:read` | `merchant-42` | **Denied** creating payment for `merchant-99`. |
| `client-17`, tenant `tenant-42` | `payments:create`, `payments:read` | `merchant-42` | **Denied** refund, lacking `payments:refund`. |
| `client-18`, tenant `tenant-99` | `payments:read` | `merchant-99` | Allowed to read payments of its own merchant; no create right. |
| `client-partner` | `payments:create` | `merchant-42` via active grant | Allowed within delegation scope; cannot infer rights to other merchants. |

**Deny by default** when no active policy/grant is found. A principal must never inherit an entire tenant's privileges simply by sharing a secret or having a key ID containing the tenant's name. Grant least privilege per application, per action, and per resource set.

### 4.2 Never Trust Client-Claimed Tenant/Resource IDs

In multi-tenant APIs, an attacker holding a valid secret for **tenant A** can repeatedly send requests targeting IDs of **tenant B** to probe for **Broken Object Level Authorization (BOLA/IDOR)**.

**Weak approach:**

```java
// WRONG: a validly HMAC-signed request does not prove ownership of merchantId.
Payment payment = paymentRepository.findById(paymentId).orElseThrow();
return payment;
```

**Correct direction:**

```java
// principal comes from the verifier after key verification, never from body/headers.
// Bind read access to the specific merchant/tenant and payment.
if (!grants.canReadPayment(principal.applicationId(), principal.tenantId(), paymentId)) {
    throw new ForbiddenException();
}
return paymentRepository.findVisibleToAuthorizedMerchant(
        paymentId, principal.tenantId()).orElseThrow();
```

In production systems, scope and permission checks can also be pushed into tenant/merchant-scoped DB queries to reduce the risk of querying the wrong resource. For updates/deletes, keep ownership conditions inside the **transaction and update statement**, rather than checking once and then updating purely by ID. When cross-tenant delegation exists, the query model must support **explicit grants** rather than hardcoding `resource.tenantId == principal.tenantId` everywhere.

## 5. Java Example: Authorizer Behind the HMAC Verifier

This example uses **Java 17+** to show an authorization layer independent of the HTTP framework. Input `HmacPrincipal` is assumed to be created **only when** the verifier has checked active key status, valid canonical HMAC-SHA256, timestamp within window, and atomic nonce reservation. `scopes` come from server configuration, never from client-asserted headers or JSON.

```java
import java.util.Objects;
import java.util.Set;

// Internal principal created after HMAC + anti-replay PASS.
record HmacPrincipal(
        String applicationId,
        String tenantId,
        Set<String> scopes) {
    HmacPrincipal {
        Objects.requireNonNull(applicationId);
        Objects.requireNonNull(tenantId);
        scopes = Set.copyOf(Objects.requireNonNull(scopes));
    }
}

// merchantId comes from a signature-protected route;
// body contains amount and destination account verified via raw-body hash.
record CreatePaymentCommand(long amountMinor, String destinationAccount) {}

interface MerchantGrantRepository {
    // Queries active server-side permission config;
    // checks principal, tenant, merchant, and action.
    boolean hasActiveGrant(
            String applicationId,
            String principalTenantId,
            String merchantId,
            String action);
}

interface PaymentPolicy {
    long maxAmountMinor(String applicationId, String merchantId);
    boolean destinationAllowed(String merchantId, String destinationAccount);
}

final class PaymentAuthorizer {
    private final MerchantGrantRepository grants;
    private final PaymentPolicy policy;

    PaymentAuthorizer(MerchantGrantRepository grants, PaymentPolicy policy) {
        this.grants = grants;
        this.policy = policy;
    }

    boolean mayCreate(
            HmacPrincipal principal,
            String merchantIdFromPath,
            CreatePaymentCommand request) {
        if (principal == null || request == null
                || merchantIdFromPath == null || merchantIdFromPath.isBlank()) {
            return false; // default deny
        }

        // Layer 1: action permission
        if (!principal.scopes().contains("payments:create")) return false;

        // Layer 2: active resource grant; never trust client-asserted tenant.
        if (!grants.hasActiveGrant(
                principal.applicationId(),
                principal.tenantId(),
                merchantIdFromPath,
                "payments:create")) {
            return false;
        }

        // Layer 3: attribute policy. Business validation is still needed.
        if (request.amountMinor() <= 0
                || request.destinationAccount() == null) return false;
        if (request.amountMinor()
                > policy.maxAmountMinor(principal.applicationId(), merchantIdFromPath)) {
            return false;
        }
        return policy.destinationAllowed(
                merchantIdFromPath, request.destinationAccount());
    }
}
```

Usage in a service/controller after successful authentication:

```java
// Application-layer pseudocode: verifiedPrincipal comes solely from a trusted verifier.
HmacPrincipal verifiedPrincipal = securityContext.requireHmacPrincipal();
String merchantId = pathVariables.get("merchantId");

CreatePaymentCommand command = validatedBody; // raw body already signed.
if (!paymentAuthorizer.mayCreate(verifiedPrincipal, merchantId, command)) {
    throw new ForbiddenException();
}

// Only now execute the command; DB operations need transactions and tenant binding.
return paymentService.createAuthorized(
        verifiedPrincipal, merchantId, command, idempotencyKey);
```

In Spring Security, coarse-grained route checks can be added via `hasAuthority("payments:create")` or an equivalent permission; **resource checks must still execute in the service/domain layer**. If the app uses authority names like `SCOPE_payments:create`, configuration must match that exact naming; never assume Spring Security automatically understands a custom HMAC principal.

The snippets illustrate **logical boundaries**; production code also needs input validators, DB/policy error handling, transactions, appropriate query locking, auditing, and idempotency. `PaymentAuthorizer` must never be called on a principal constructed from an unverified request.

## 6. Gateway Authenticates on Behalf of Backend: How to Propagate Identity Properly?

Two architectures are common:

### Model A — Backend Verifies HMAC Itself

```text
Internet client
   │ signed HTTP request
   ▼
Gateway (routing, rate limit, preserves signed data)
   │
   ▼
Backend HMAC verifier ──► principal ──► authorization ──► domain
```

The gateway must preserve bytes/values protected by the signing contract, or provide original metadata over a trusted channel. The backend **must not** rely on an externally spoofable `X-Authenticated-Client` header. With percent-encoded paths/queries, duplicate query keys, or proxy rewrites, verify consistency between the verification route and the authorization route.

### Model B — Gateway Verifies HMAC

```text
Internet client
   │ signed HTTP request
   ▼
Trusted gateway: verify HMAC + nonce, create principal
   │ internal authenticated channel + trusted identity context
   ▼
Backend: check endpoint/resource permissions + domain transaction
```

For the backend to accept a principal from the gateway, all of the following must hold:

- **No public path directly reaches the backend** bypassing the gateway. Enforce appropriate network policies and service authentication.
- The gateway **strips or overwrites** all client-sent internal identity headers (such as `X-Verified-Client`, `X-Tenant-Id`, `X-Scopes`); the backend receives them only from an authenticated gateway, e.g., via mTLS, signed internal assertions, or secure infrastructure context propagation.
- If the gateway verifies while the backend uses a rewritten resource path, both must agree on the **actual requested endpoint/resource**, preventing route ambiguity and confused deputy bugs.
- The backend **must still authorize** based on the principal and current policy, even if the gateway already checked coarse scopes. The gateway lacks DB context regarding ownership and payment state.
- Client permissions must not expand when crossing multiple services; when service A calls service B on behalf of a principal, propagate identity/delegation via a trusted protocol with narrowed scope. Never use an over-privileged service account that accidentally bypasses caller permissions.

**Confused deputy** occurs when a high-privilege service is tricked into acting for an unprivileged client. A client's HMAC signature to service A does not automatically grant A the right to use internal credentials to access all data in service B.

## 7. How Do Policy Changes, Key Rotation, and Replay Relate to Permissions?

### 7.1 Permissions Can Be Revoked While the Secret Remains Valid

Suppose `client-17` loses its `payments:refund` permission while HMAC key `v3` stays active. From the moment the policy takes effect, refund requests with valid signatures **must still be denied**. Do not bake permissions immutably into secret metadata updated only on key rotation; permissions and key verification states are two separate lifecycles.

When using authorization caches, define TTLs, revocation invalidation mechanisms, and required business consistency. Stale caches create an unauthorized access window. For sensitive permissions, ensure timely revocation propagation or query an authoritative policy source. If a required policy store is unreachable, **never default to granting access**.

### 7.2 Rotating Keys Does Not Mean Expanding Permissions

An application may concurrently use `client-17:v2` and `client-17:v3` during key transition. Both verified keys should map to the same `applicationId=client-17` and the same policy, unless the organization intentionally configures different permissions. The server must manage `active/verify-only/revoked` per key; a revoked key must be blocked immediately at authentication. Never infer scopes from suffixes like `v2` or `v3`.

If a shared secret leaks, an attacker can sign a *new* request with a fresh nonce and valid timestamp. The nonce store cannot prevent that forgery; revoke the secret, review grants, and investigate actions within granted permissions. Least-privilege policies limit the impact of key compromise.

### 7.3 Replay Protection and Idempotency Are Separate Controls Too

- **HMAC**: verifies the sender knows the shared secret and the integrity of signed fields.
- **Timestamp + nonce**: prevents resending the same signed request within the protection window; requires a shared nonce store and atomic writes.
- **Authorization**: decides whether the principal has permission to act on this resource/tenant.
- **Idempotency**: safely handles a client sending multiple requests **with different nonces yet the same business intent**, e.g., retrying payment creation after a timeout.

For example, `client-17` is authorized to create payments for `merchant-42` and sends two requests with valid HMACs, valid timestamps, **two distinct nonces**, and the same `Idempotency-Key`. Authorization permits both; the system must still use appropriate idempotency to avoid double-charging. If `Idempotency-Key` is client-supplied and carries business impact, include it in signed headers and bind it to principal, operation, and request contents.

## 8. Common Mistakes and How to Avoid Them

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| “Valid HMAC means admin” | Secrets only authenticate the app, not grant blanket privileges. | Server-side principal + policy by action and resource. |
| Using `X-Tenant-Id`/`X-Role` as identity | Clients can claim or sign arbitrary values using their own secret. | Fetch tenant/role from trusted identity/policy stores; request headers still need authorization. |
| Checking only scope `payments:read` | Global ID lookups can expose another tenant's payments. | Check ownership/ACL; scope queries by tenant/merchant. |
| Authorizing only at the gateway | Gateways usually lack internal ownership or data state. | Backend enforces resource-level permissions and business conditions. |
| Backend trusts internal headers from internet | Attackers can spoof principals/roles or hit backend directly. | Strip/overwrite headers, protect internal paths, block gateway bypasses. |
| Signing contract omits critical path/body | Others can change resource/action/amount without breaking signature. | Sign all fields affecting identity/action/resource per contract. |
| Caching policy too long after revocation | Valid keys continue exercising revoked grants. | Bound cache TTL, invalidate on permission changes, enforce consistency. |
| Check ownership then update purely by ID | Race/TOCTOU or wrong-tenant lookup can update the wrong resource. | Enforce permissions and tenant predicates inside update transactions/statements. |
| Treating nonces as idempotency | Clients can sign new requests with new nonces and identical business intent. | Business idempotency keys/transactions independent of replay protection. |
| Logging secrets, raw signatures, or sensitive bodies | Exposes material, increasing forgery risks. | Log correlation ID, non-sensitive key ID, decision result, and policy version appropriately. |

## 9. Test Matrix for Authorization After Authentication

Do not stop at “valid HMAC returns `200`.” At least two test groups are needed: **authentication/replay** and **authorization/resource**. For every case, verify business side effects and audit logs, not just HTTP status codes.

| Case | Test Condition | Expected Result |
| --- | --- | --- |
| A01 | Valid key, valid signature, fresh nonce; `client-17` creates payment for `merchant-42` with valid scope/grant. | Allowed when business rules pass; record principal, resource, and idempotency. |
| A02 | Valid signature, but scope is only `payments:read`; calls POST create. | `403`; no payment created. |
| A03 | Valid signature, has `payments:create`, but path is ungranted `merchant-99`. | `403`/`404` per policy; no payment created for other merchant. |
| A04 | Valid signature, client reads `paymentId` belonging to another tenant. | Blocked by object-level authorization; no data/metadata leaked. |
| A05 | Valid signature, right scope and merchant, but exceeds limit or uses disallowed destination account. | Denied by policy/rules; no transfer executed. |
| A06 | Sender adds `X-Role: admin` or `X-Tenant-Id: tenant-99` to request. | Privileges unchanged; untrusted headers ignored or verified as signed parameters. |
| A07 | Modify method, path, query, or raw body after signing. | Authentication fails if field is covered by signing contract. |
| A08 | Keys `v2` and `v3` both valid during rotation for same `applicationId`. | Same authorization policy; no privilege change by version. |
| A09 | Revoke `payments:refund` grant while keeping secret valid. | Validly HMAC-signed refund requests rejected once policy takes effect; test cache invalidation. |
| A10 | Request hits backend bypassing gateway or carrying forged `X-Verified-Client`. | No principal created; no authentication bypass. |
| A11 | Replay exact request with valid timestamp and already-used nonce. | Rejected prior to authorization; business logic never runs twice. |
| A12 | Critical nonce store or policy store loses connection. | Fail-closed, never grant permission or execute business logic; appropriate operational error. |
| A13 | Two requests with different nonces yet same `Idempotency-Key` and transaction content. | No duplicate business execution even though both pass authentication and authorization. |
| A14 | Gateway rewrites URI with percent-encoding or route alias before backend. | Verifier, authorizer, and controller interpret the resource consistently; contract mismatches rejected. |
| A15 | Client holds a time-bounded delegation grant into another merchant. | Allowed only for matching action/merchant while grant is active; revocation works. |

Write integration tests following **signed client → API gateway → auth verifier → nonce store → authorization service → database**. Use a fixed clock and test secrets to generate test vectors with matching canonical bytes/HMAC; authorization outcomes are driven by clear mock/test policies. Tests must prove that a request **passing authentication yet denied by authorization** mutates no data.

### Self-Check Questions

1. Why is a `keyId` named like a tenant insufficient to conclude the request has access to that tenant?
2. A client can sign a valid HMAC request changing `merchantId` from 42 to 99. Which layer must reject it and why?
3. Why is checking `payments:read` scope at the gateway insufficient when the backend fetches payments by ID?
4. When rotating from key `v2` to `v3`, must application permissions change?
5. Why should an already-reserved nonce not be returned to the store even when the request receives `403`?
6. If the gateway verifies HMAC, how must the connection and identity headers from gateway to backend be protected?
7. Why can two validly HMAC-signed requests with different nonces still cause duplicate payments?

## 10. Applied Exercise

**Scenario:** `client-vendor` is granted `orders:read` for `tenant-A`, without `orders:update`. This client sends a properly signed request:

```http
PUT /v1/tenants/tenant-B/orders/order-88 HTTP/1.1
X-HMAC-Key-Id: client-vendor:v2
X-HMAC-Timestamp: <epoch-seconds>
X-HMAC-Nonce: <unique-nonce>
X-HMAC-Signature: <valid-signature>

{"status":"SHIPPED"}
```

Assume timestamp/nonce are valid, the key is active, and the server verifies the signature successfully. Determine how the server handles it.

**Analysis:** Authentication succeeds, proving the sender holds `client-vendor`'s secret. Authorization must deny for **two independent reasons**: the client lacks `orders:update` permission and holds no grant for `tenant-B`/`order-88`. The server must not update the order, must not use `tenant-B` from the path as the principal, and must audit the permission denial appropriately. For resources whose existence policy hides, the server may return `404` instead of `403`; neither must result in retrieving or updating the data.

**Key Takeaway:** In the HMAC client–server model, the signature is the step that **authenticates sender origin and integrity of signed fields**. After checking replay, the server builds a trusted principal and **independently authorizes** by action, tenant, resource, grant, and business policy. Enforce checks at the right trust boundaries, keep permissions anchored in server-side data, and ensure proxy/gateway, verifier, authorizer, and database interpret every request consistently.
