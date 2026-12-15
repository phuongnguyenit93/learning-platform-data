# Canonical Tenant Context in Multi-tenant HMAC Authentication

## 1. The Problem: Valid HMAC Signature but Wrong Tenant Context

A multi-tenant API serves multiple organizations on shared infrastructure. Each organization (tenant) has its own data, policies, quotas, and access permissions. In an **HMAC request authentication** system, the client signs a **canonical request** with a shared secret; the server verifies the signature to determine who owns the credential. However, **successful HMAC verification does not by itself prove that the request is allowed to access a given tenant**.

For example, the application `billing-agent-a` is only allowed to process data for tenant A. A request is sent:

~~~http
POST /v1/invoices HTTP/1.1
Host: api.example.test
X-Key-Id: key-billing-a-07
X-Tenant-Id: tenant-b
X-Timestamp: 2026-11-28T04:30:00Z
X-Nonce: c49d4b47-c12e-4d22-9fd2-e62a927bfcb3
X-Signature: <base64-hmac-sha256>

{"invoiceId":"inv-420","amount":180000}
~~~

If the server only verifies the signature against the secret for `key-billing-a-07`, and then **immediately trusts `X-Tenant-Id: tenant-b` to select the database/schema**, a client belonging to A can request processing of B's data. Even when `X-Tenant-Id` is included in the signed HMAC string, the holder of secret A can still sign the value `tenant-b`; the signature only protects data from **tampering in transit**, and does not grant permission to choose an arbitrary tenant.

**Canonical tenant context** is a standardized and reliably established tenant context that remains consistent across authentication, authorization, and business processing layers. It includes at least:

1. **Requested tenant:** the value in the path/header/host per the API contract; upon receiving the request, this is merely an untrusted **claim**.
2. **Credential owner tenant:** the relationship stored by a trusted registry for the authenticated key ID/client.
3. **Authorized target tenant:** the tenant on which the authenticated principal is actually permitted to operate; usually identical to the owner tenant, or different when explicit delegation exists.
4. **Effective tenant:** the final canonical value used to select data, generate audit logs, select policies, and propagate across services.

Do not conflate these four concepts before verification. The key point: **the effective tenant must be established from authentication evidence together with an authorization decision**, and then must not be overwritten by arbitrary client input in subsequent layers.

## 2. What Attributes Does a Tenant Context Have?

A reference internal structure:

| Field | Example | Trusted Source / Usage |
| --- | --- | --- |
| tenantId | `tenant-a` | Authenticated and authorized canonical value |
| principalId | `billing-agent-a` | Identity associated with the credential in the registry |
| credentialId | `key-billing-a-07` | Key ID from the request, after lookup and HMAC verification |
| credentialOwnerTenant | `tenant-a` | Mapping stored in the registry, not taken from self-asserted headers |
| requestedTenant | `tenant-a` | Caller input, after format validation and binding into the signature |
| authorizationMode | `OWN_TENANT` | Server-evaluated policy, or `DELEGATED` with an explicit grant |
| requestId | `req-8f1b` | ID for tracing, not data for deciding the tenant |
| canonicalContractVersion | `HMAC-REQUEST-V1` | Server-approved signing contract |

At the moment headers are first read, there is only a **candidate context**. Only after verifying the signature, credential/client status, validity period, timestamp/nonce, and tenant policy may an **authenticated/authorized tenant context** be created.

Do not trust a tenantId taken from:

- An unauthenticated `X-Tenant-Id` header.
- A `?tenant=...` query parameter or `tenantId` field in JSON merely because the client sent it.
- An HTTP Host or subdomain controlled by the sender, unless matched against a trusted tenant mapping.
- `X-Forwarded-Host`, `X-Original-URI`, or `X-Authenticated-Tenant` headers arriving directly from the Internet.
- Cache entries keyed only by key ID when key IDs may collide across tenants or the cache lacks namespace conditions.

**A canonical tenant ID** should be a stable internal identifier, referentially immutable, and free of data that carries intrinsic security meaning. For example, a canonical lowercase UUID or a tightly allocated and controlled ASCII code can be used. Organization display names, custom domains, and schema names should not be used in place of a tenant ID if they can change or have multiple representations.

## 3. Resolving the Tenant Across Credential Models

### 3.1. Single-Tenant Credential (Recommended Default for Easier Control)

The registry binds each key ID to exactly one principal and owning tenant:

| key_id | principal_id | owner_tenant | key_state | client_state |
| --- | --- | --- | --- | --- |
| key-billing-a-07 | billing-agent-a | tenant-a | ACTIVE | ENABLED |
| key-billing-b-03 | billing-agent-b | tenant-b | ACTIVE | ENABLED |

For a request claiming `X-Key-Id: key-billing-a-07` and `X-Tenant-Id: tenant-b`, the server looks up the credential by key ID and finds **requested tenant != owner tenant**. The request must be rejected under the single-tenant model policy, even though the signature with key A is completely valid.

In this model, **effective tenantId = credential's ownerTenant** after the HMAC is valid and all authentication conditions are satisfied. The tenant field sent by the client can serve as an additional binding check and must match; it **must not be used to change the owner**.

If a key ID is only unique within a tenant scope rather than globally unique across the system, the request may need the pair (claimed tenant ID, key ID) to locate a candidate credential. In that case, the claimed tenant ID is **only an untrusted lookup index**. The server must verify the HMAC with the located key, cross-check the owner tenant mapping, evaluate state and policy, and only then accept that tenant. Never treat a successful lookup alone as authenticating the tenant.

### 3.2. A Client Authorized to Serve Multiple Tenants

For example, a payment platform `payment-processor` may process invoices for tenants A and B under a delegation agreement. Using a single credential to serve multiple tenants is only safe when:

- The principal from the credential is authenticated before any operation is permitted.
- The target tenant is explicitly specified and **included in the signed canonical request**.
- The registry/policy stores specific grants: which principal is permitted to operate on which tenant, with which actions/resources, and within what time window.
- The effective tenant is the target tenant **that has passed authorization**, not defaulting to the owner tenant.
- Grant revocation or disabling a tenant/client takes effect across all processing paths, including caches and downstream services.

For instance, the principal `payment-processor` owns a credential under service tenant `tenant-processor`, but holds a `CREATE_INVOICE` grant at `tenant-a`. A request selecting `tenant-b` must be rejected if no appropriate grant exists, even if the HMAC is valid.

This multi-tenant policy cannot be replaced by a simple condition like "principal has role ADMIN" without checking the target tenant. Permissions must be checked against the tuple `(principalId, effectiveTenant, action, resource)`.

## 4. Designing Tenant ID Canonicalization Rules

The word "canonical" here has **two layers** to distinguish:

- **Canonical tenant identifier:** a uniform representation for a tenant, preventing the same tenant from having multiple equivalent strings or two different tenants from being mistakenly merged.
- **Canonical request:** the byte sequence constructed per the HMAC signing contract; every field affecting security decisions (especially the target tenant) must be bound according to the rules.

### 4.1. Formatting and Normalization

Suppose the system uses lowercase ASCII tenant codes of the form:

~~~text
tenant-a
tenant-b
tenant-internal-01
~~~

The contract may require the regex `[a-z0-9][a-z0-9-]{0,62}` and **reject** uppercase letters, leading/trailing whitespace, visually similar Unicode characters (homoglyphs), and empty values. Choosing to **reject non-canonical representations** is usually easier to audit than silently rewriting strings at the last minute and hoping client and server normalize identically.

| Received Data | Result Under Example Contract |
| --- | --- |
| `tenant-a` | Valid |
| `Tenant-A` | Rejected; do not silently lowercase if not defined by the protocol |
| ` tenant-a ` | Rejected, avoiding differences between framework and signer |
| `tenant-a,tenant-b` | Rejected, multiple tenants in one header are not accepted |
| Two `X-Tenant-Id` headers | Rejected prior to canonicalization |
| `tenant/a` or `tenant%2Fa` | Rejected under the current tenant ID format |
| Tenant ID not in registry | No access granted; do not disclose existence in public responses |

If the tenant ID is a UUID, the canonical lowercase `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx` form can be enforced. Whichever format is chosen, the parser, signer, gateway, and verifier must agree on **the exact UTF-8 string and byte order**. Do not rely on a framework automatically trimming, changing case, or merging duplicate headers to produce different signed values.

### 4.2. Choosing One Authoritative Tenant Source

An API may pass the tenant in the path, host, or header:

~~~http
GET /tenants/tenant-a/orders/123 HTTP/1.1
Host: api.example.test
X-Tenant-Id: tenant-a
~~~

If the system allows multiple sources to coexist, there must be **explicit reconciliation rules**. For example: the path is the target tenant identifier of the resource, and the header is a required value for signing; they must be equal after parsing per the contract. If they do not match, **reject** rather than selecting by an implicit precedence order.

For a subdomain `tenant-a.api.example.test`, do not assume the host itself is a trusted tenant. Validate the host against trusted gateway configuration, map domain → tenant in the registry, and sign or bind host information if it affects the tenant decision. Forwarded headers must be **stripped and reset** by the gateway over an authenticated connection; never accept user-supplied values directly.

## 5. Including Tenant Context in the HMAC Canonical Request

An example signing contract `HMAC-REQUEST-V1` specifies:

1. Uppercase HTTP method in exact format.
2. Canonical path and query per agreed URI rules.
3. Canonical tenant ID.
4. Credential Key ID.
5. Canonical UTC timestamp.
6. Fixed-format nonce.
7. Lowercase hex SHA-256 of the **actual body bytes**.

Example request:

~~~http
POST /v1/invoices?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: key-billing-a-07
X-Tenant-Id: tenant-a
X-Timestamp: 2026-11-28T04:30:00Z
X-Nonce: c49d4b47-c12e-4d22-9fd2-e62a927bfcb3
X-Signature: <base64-hmac-sha256>

{"invoiceId":"inv-420","amount":180000}
~~~

The canonical request is defined as a UTF-8 string of lines terminated by `LF` (with no trailing blank line unless required by the contract):

~~~text
HMAC-REQUEST-V1
POST
/v1/invoices?currency=VND
tenant-a
key-billing-a-07
2026-11-28T04:30:00Z
c49d4b47-c12e-4d22-9fd2-e62a927bfcb3
<sha256-hex-of-body-bytes>
~~~

The digest line is only a placeholder to show structure; it must be replaced with the actual SHA-256 value of the body to produce test vectors. If the path or query also contains the tenant, that content must still be signed and verified for consistency with `X-Tenant-Id`. The signing contract must specify URL before/after proxy rewrite, path/query encoding rules, parameter ordering, Unicode characters, slashes, and empty bodies.

The signature is computed as:

\[
\text{signature} =
\operatorname{Base64}\left(
  \operatorname{HMAC\mbox{-}SHA256}
    (K_{\text{key-billing-a-07}},\ \operatorname{UTF8}(\text{canonicalRequest}))
\right)
\]

**Outcome when an attacker modifies `X-Tenant-Id`:** if an intermediary changes `tenant-a` to `tenant-b`, the canonical request reconstructed by the server will differ and the HMAC will not match. However, if a **legitimate client of A** chooses `tenant-b` and re-signs with `K_A`, the signature may still be valid. Therefore, the server must still check the target tenant against the **registry and authorization decision**.

This is the fundamental difference between **protecting the integrity of signed data** and **having permission to operate within the target tenant**.

### Why do key ID or tenant ID need to be bound into the signature?

The key ID instructs the server which secret to select; the tenant ID selects the data boundary. If either can be altered without altering the signed data, the request may be misrouted or verified under a different context than the one the client intended to sign.

The contract should sign security-relevant identifiers and use consistently parsed values, disallowing duplicate headers, ambiguous prefixes, or arbitrary aliases. Signing does not replace verifying the **key → principal → tenant relationship and policy**.

## 6. Flow for Building a Trusted Tenant Context

~~~mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as Gateway / Verifier
    participant R as Credential + Tenant Registry
    participant N as Nonce Store
    participant A as Authorization
    participant S as Business Service
    C->>G: HTTP + keyId + requestedTenant + signature
    G->>G: Validate format, duplicate headers
    G->>R: Lookup keyId and owning client/tenant
    R-->>G: Principal, ownerTenant, state, secretRef
    G->>G: Check client/tenant/key still enabled
    G->>G: Canonicalize signed fields
    G->>G: Verify HMAC using exact keyId secret
    G->>G: Check server timestamp
    G->>N: Atomically register nonce if unused
    N-->>G: Anti-replay result
    G->>A: Principal + requestedTenant + action + resource
    A-->>G: Allow / deny
    G->>G: Create trusted effective TenantContext
    G->>S: Propagate tenant context over authenticated channel
    S->>S: Query tenant-scoped data and check permissions
    S-->>C: Business result
~~~

Key execution steps:

**Step 1 – Parse the request as untrusted data.** Validate length/charset of key ID and tenant ID, missing headers, duplicate headers, timestamp/nonce, and signature format. Do not set a trusted `TenantContext` into a thread-local directly from headers.

**Step 2 – Look up the exact credential and check state.** The key ID or (candidate tenant, key ID) pair must point to a specific record. Verify the credential belongs to the appropriate principal/owner tenant; the client is not DISABLED, the tenant is still active, the key version is ACTIVE, and `valid_from <= serverNow < expires_at`. If state data cannot be read reliably, reject under a fail-closed policy.

**Step 3 – Verify the signature with the exact secret.** Construct the canonical request per the **server-permitted contract version**, with the defined requested tenant field. Only use the secret of the looked-up credential; never try other keys until a signature matches. Compare signature bytes in a way that does not leak match degree via timing.

**Step 4 – Prevent replay.** Verify the timestamp is within the allowed window using server time; record the nonce using an atomic insert-if-absent operation on a store shared across verifiers **after the HMAC is valid**. The replay key may be `(credentialId, nonce)` or `(credentialId, tenantId, nonce)` if the contract scopes nonces per tenant; the choice must be consistent across nodes and the TTL must cover the entire accepted timestamp window. Using `(credentialId, nonce)` is simpler for preventing nonce reuse across multiple tenants.

**Step 5 – Authorize for the target tenant.** In `OWN_TENANT` mode, require `requestedTenant == ownerTenant`. In `DELEGATED` mode, check the exact grant between principal, target tenant, action, and resource; also check the target tenant's state. Never accept an `"isAdmin=true"` claim in the request in place of policy.

**Step 6 – Create an immutable context and pass it downstream.** Only after authentication and authorization succeed should `AuthenticatedTenantContext` be created. Business services must use `context.effectiveTenantId` for data queries and auditing, without re-reading untrusted tenant headers or query parameters.

If a system verifies the signature before checking credential state or tenant policy, the technical ordering may vary. **The mandatory condition** is that no code path accepts the request or executes business logic before all relevant checks complete.

## 7. Java 17 Example: Resolving Tenant Only After Authentication

The following example illustrates a policy for constructing a **trusted tenant context** from HMAC-verified information and the principal in the registry. Lookup, secret retrieval, signature verification, and timestamp/nonce checks are modeled through interfaces to keep responsibilities separate.

~~~java
import java.time.Instant;
import java.util.Objects;

public final class CanonicalTenantContextResolver {
    enum ClientState { ENABLED, DISABLED }
    enum CredentialState { ACTIVE, SUSPENDED, REVOKED, RETIRED }

    record Credential(
        String keyId,
        String principalId,
        String ownerTenantId,
        String secretRef,
        ClientState clientState,
        CredentialState credentialState,
        Instant validFrom,
        Instant expiresAt
    ) {}

    record RequestClaim(
        String keyId,
        String requestedTenantId,
        String canonicalRequest,
        String signatureBase64,
        String timestamp,
        String nonce
    ) {}

    // Issued only after verification; do not expose public constructor
    // through HTTP deserialization or bind directly from headers.
    record AuthenticatedTenantContext(
        String principalId,
        String credentialId,
        String ownerTenantId,
        String effectiveTenantId,
        String authorizationMode
    ) {}

    interface CredentialRegistry {
        Credential findByKeyId(String keyId);
        boolean isTenantEnabled(String tenantId);
    }

    interface HmacVerifier {
        // Must use exact secretRef and canonical bytes per contract.
        boolean validSignature(
            String secretRef,
            String canonicalRequest,
            String signatureBase64
        );
    }

    interface ReplayGuard {
        // Check server timestamp and atomically accept a new nonce;
        // return false if timestamp is invalid or nonce was already seen.
        boolean accept(String credentialId, String timestamp, String nonce);
    }

    interface Authorizer {
        boolean mayAct(
            String principalId,
            String targetTenantId,
            String action,
            String resourceId
        );
    }

    static AuthenticatedTenantContext resolve(
        RequestClaim request,
        String action,
        String resourceId,
        Instant serverNow,
        CredentialRegistry registry,
        HmacVerifier verifier,
        ReplayGuard replayGuard,
        Authorizer authorizer
    ) {
        String tenant = requireCanonicalTenant(request.requestedTenantId());
        Credential key = registry.findByKeyId(request.keyId());

        if (key == null
                || !Objects.equals(key.keyId(), request.keyId())
                || key.clientState() != ClientState.ENABLED
                || key.credentialState() != CredentialState.ACTIVE
                || serverNow.isBefore(key.validFrom())
                || !serverNow.isBefore(key.expiresAt())
                || !registry.isTenantEnabled(key.ownerTenantId())
                || !registry.isTenantEnabled(tenant)) {
            throw new SecurityException("authentication_failed");
        }

        // canonicalRequest is constructed by the VERIFIER from the raw request;
        // never accept a self-asserted canonical string from the HTTP client.
        if (!verifier.validSignature(
                key.secretRef(), request.canonicalRequest(),
                request.signatureBase64())) {
            throw new SecurityException("authentication_failed");
        }

        if (!replayGuard.accept(
                key.keyId(), request.timestamp(), request.nonce())) {
            throw new SecurityException("authentication_failed");
        }

        // Default mode: one credential serves only its owner tenant.
        // If delegation is supported, the authorizer must check an explicit grant.
        boolean ownTenant = tenant.equals(key.ownerTenantId());
        if (!ownTenant
                || !authorizer.mayAct(
                    key.principalId(), tenant, action, resourceId)) {
            throw new SecurityException("access_denied");
        }

        return new AuthenticatedTenantContext(
            key.principalId(),
            key.keyId(),
            key.ownerTenantId(),
            tenant,
            "OWN_TENANT"
        );
    }

    private static String requireCanonicalTenant(String value) {
        if (value == null
                || !value.matches("[a-z0-9][a-z0-9-]{0,62}")) {
            throw new SecurityException("invalid_request");
        }
        return value;
    }
}
~~~

**Scope of the example:** `RequestClaim.canonicalRequest` is a value **generated by the verifier layer from the raw HTTP request**, per the signing contract, and includes the exact `keyId`, `requestedTenantId`, timestamp, nonce, method, URI, and body digest. The Java record constructor remains public within its corresponding visibility scope; the application must ensure this class is only instantiated by an internally controlled component and never bound directly from client data. Consistency must be verified between the `RequestClaim` fields and the components inside the canonical request; production should use an internal data type that cannot be separated or forged by the caller.

`ReplayGuard.accept` is an illustrative interface for two steps: checking the timestamp and registering the nonce atomically. The TTL must be computed from the timestamp acceptance window, ensuring a nonce is not evicted while an old request could still be accepted. If the system supports delegated tenants, the `!ownTenant` check must be replaced with an actual grant check; never delete the condition and accept every tenant.

**Critical warning on processing order:** Never create a context concluding `tenant-a` solely because `key.ownerTenantId()` is `tenant-a` without verifying the HMAC and preventing replay. The owner tenant information is trusted metadata, but **the current request** has not yet been authenticated.

## 8. Registry and the Tenant – Client – Credential Relationship

A minimal schema can separate tenants, principals/clients, and credentials:

~~~sql
CREATE TABLE tenants (
    tenant_id VARCHAR(63) PRIMARY KEY,
    state VARCHAR(16) NOT NULL
        CHECK (state IN ('ENABLED', 'DISABLED'))
);

CREATE TABLE hmac_clients (
    client_id VARCHAR(128) PRIMARY KEY,
    owner_tenant_id VARCHAR(63) NOT NULL
        REFERENCES tenants(tenant_id),
    state VARCHAR(16) NOT NULL
        CHECK (state IN ('ENABLED', 'DISABLED'))
);

CREATE TABLE hmac_credentials (
    key_id VARCHAR(128) PRIMARY KEY,
    client_id VARCHAR(128) NOT NULL
        REFERENCES hmac_clients(client_id),
    secret_ref VARCHAR(256) NOT NULL,
    state VARCHAR(16) NOT NULL
        CHECK (state IN
            ('PENDING', 'ACTIVE', 'SUSPENDED', 'REVOKED', 'RETIRED')),
    valid_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    key_version INTEGER NOT NULL CHECK (key_version > 0),
    UNIQUE (client_id, key_version),
    CHECK (expires_at > valid_from)
);
~~~

From the tables above, the trust chain is `key_id → client_id → owner_tenant_id`. Whatever tenant a request claims must be checked against that relationship under the permitted model. **Do not** design data access so that a user can select a `tenant_id` not belonging to the client simply by passing an extra query parameter.

For cross-tenant delegation, there should be a dedicated grant table, such as `client_tenant_grants(client_id, target_tenant_id, action, valid_from, expires_at, state)`, with foreign keys, uniqueness, policy versioning, and audit history. Do not create default wildcard `*` grants without a clear business requirement and approval workflow.

In a shared-database system, every tenant data query must include the condition `tenant_id = :effectiveTenantId` from the trusted context; if separate schemas or databases are used, the resolver must select the schema/database from a managed tenant mapping rather than concatenating arbitrary schema names from headers.

Repository example:

~~~sql
SELECT invoice_id, amount, status
FROM invoices
WHERE tenant_id = :effective_tenant_id
  AND invoice_id = :invoice_id;
~~~

The `:effective_tenant_id` parameter must come from the authenticated tenant context **after** authentication and authorization, not from the body or query string. For mutating operations, `UPDATE/DELETE` also need the tenant condition in the `WHERE` clause; use transactions and database-level access controls (e.g., row-level security where appropriate) as an additional layer of defense.

## 9. Preserving Tenant Context Across the Gateway and Services

In a microservice architecture, HMAC may be verified at the gateway and the result propagated to downstream processing services. This trusted handoff carries a **confused deputy** risk: a service receives the wrong tenant due to forged headers or lost context.

A trust-flow diagram:

~~~mermaid
flowchart LR
    C["Client: claim tenant-a"] --> G["Gateway: verify HMAC + policy"]
    G --> T["Authenticated tenant context"]
    T --> S1["Orders service"]
    S1 --> S2["Billing service"]
    S1 --> DB[("Tenant-scoped data")]
    S2 --> DB
    U["Client-supplied X-Authenticated-Tenant header"] -.-> G
~~~

Operational controls:

- The gateway must **strip all forged internal headers** from external connections and only emit headers/context under its own control.
- Services must only trust context from the gateway over an authenticated and authorized channel, such as mTLS or a signed internal token with explicit signature, expiry, audience, and tenant claims. Self-sent plaintext headers over an unauthenticated internal network are insufficient.
- Disallow direct access bypassing the gateway to endpoints requiring tenant context, unless the service itself enforces an equivalent authentication/authorization layer.
- Propagate context across asynchronous tasks using an envelope with trusted provenance and a validated tenant ID; the consumer must still verify permissions/tenant appropriate for its work.
- When using thread-local/MDC/reactive context, clean up the context after the request to prevent one tenant from "leaking" into another request via thread or callback reuse.
- If the destination service also receives tenant information from the path or body, it must **reconcile** it with the authenticated effective tenant, never prioritizing the caller-specified value.

Example of a dangerous bug: the gateway authenticates tenant A, but a downstream service reads `X-Tenant-Id: tenant-b` (the client-sent header) and uses B for queries. A valid HMAC signature at the gateway **does not protect against context confusion downstream**. The contract between the gateway and services must require a single context of authenticated origin across the entire processing path.

### Signing Data Behind a Proxy Rewrite

If the client signs `/tenants/tenant-a/orders` but the gateway rewrites it to `/orders`, a service verifying the HMAC against the rewritten target may compute a different signature. Decide on **the verification point** and **the canonical URI defined by the signing contract**; if verification must happen behind a proxy, only use the original URI propagated over a trusted channel from the proxy and never accept a client-supplied original URI header. Test end-to-end with actual methods, paths, queries, headers, and bodies.

## 10. Caching, Key Rotation, and Tenant-Scoped Revocation

In a multi-tenant system, caching is a distinct source of errors that must be controlled:

| Cache | Recommended Key / Namespace | Risk |
| --- | --- | --- |
| Credential cache | Global key ID; or tenant + key ID when keys are only tenant-unique | Returning wrong secret/principal for another tenant |
| Tenant-state cache | Tenant ID and state version | Using data of a DISABLED tenant |
| Authorization cache | Principal + target tenant + action + resource + policy revision | Applying A's permissions to B |
| Response/business cache | Tenant ID + resource key + appropriate permission context | Cross-tenant data leakage |
| Replay nonce | Credential ID + nonce (or tenant-scoped per contract) | Allowing replayed requests to be accepted on another node |

Do not cache `authorized = true` solely by `principalId`: the same principal may be authorized in A while unauthorized in B. Likewise, never cache a `TenantContext` on a connection/thread and reuse it for another request.

**Key rotation:** multiple key versions of a principal may be ACTIVE simultaneously. The new key must remain bound to the proper owner tenant and use an independent new secret. Issuing a new key does not change the client's tenant context or create cross-tenant grants. If the tenant is already DISABLED, a new key must still be rejected even with a valid HMAC.

**Revocation:** when a client, tenant, credential, or delegated grant is revoked, every verifier must learn the new state within a latency matching the security SLA. Outbox/events, monotonic revisions to prevent out-of-order events, lag monitoring, and fail-closed verification when freshness cannot be proven are required. A cache with a 60-second TTL can still accept requests for 60 seconds after revocation if relying solely on TTL; never call that "instant revocation."

## 11. Common Attack Scenarios and Misconfigurations

### 11.1. Modifying Tenant After Signing

The client signs for `tenant-a`; an intermediary edits `X-Tenant-Id` to `tenant-b`. If the tenant ID is in the canonical request and normalized consistently, the HMAC must fail. If the tenant ID is **not** signed yet is used to select data, that is a critical design flaw: a value controlling data boundaries can be altered undetected.

### 11.2. Client A Intentionally Signing a Request to Tenant B

Client A owns `K_A` and signs `tenant-b` itself. The HMAC can still be valid. The registry and authorization must reject it because A has no permissions in B. **Signing the tenant ID does not replace tenant authorization.**

### 11.3. Duplicate Key IDs Across Multiple Tenants

Tenants A and B both have `key-1`, and the server caches solely by the string `key-1`. The result may fetch the wrong secret or owner. The system should issue globally unique key IDs or key caches/lookups by `(tenant, keyId)`, then verify ownership after authentication.

### 11.4. Two Conflicting Tenant Sources

The path contains `/tenants/tenant-a/` while header `X-Tenant-Id: tenant-b`. If the API requires both, it must reject the mismatch. Never pick the path at the gateway and the header at the service, as that easily leads to routing one tenant and querying another's data.

### 11.5. Gateway Trusting Client-Sent Internal Headers

An attacker sends `X-Authenticated-Tenant: tenant-b` alongside an HMAC request for A. If the gateway forwards this header without stripping it, downstream services may bypass the verified context. Strip external headers and regenerate internal metadata across a protected trust boundary.

### 11.6. Replay Store Improperly Partitioned by Tenant

A valid request to tenant A carries nonce `N`, and an attacker replays it to another region using a separate nonce cache. If each region accepts the nonce locally, the request may be processed twice. The nonce store needs atomic writes and sufficiently strong consistency across all verification points accepting the same credential; the nonce key scope must follow the contract. Replay protection remains mandatory even when the tenant is already in the HMAC.

### 11.7. Authorizing Based on Owner Tenant Instead of Target Tenant

A platform is permitted to process tenant A's data via a grant, but the service checks authorization using the platform's owner tenant without checking target tenant A. This can result in overly broad access. With delegation, authorization must always evaluate the **specific target tenant, action, and resource**, along with grant expiration.

## 12. Error Responses, Auditing, and Monitoring

The server should return consistent authentication failure responses for nonexistent key IDs, revoked credentials, or disabled clients/tenants, avoiding information that helps enumerate tenants or keys. `401` is typically used for missing/invalid authentication per the API contract; `403` is reserved for cases that are authenticated but lack permissions for the target tenant/resource. Never return a message like "tenant B exists but client A lacks permission" to an unauthenticated party.

Internal logs and audits should distinguish error codes:

| Internal Code | Meaning |
| --- | --- |
| INVALID_TENANT_FORMAT | Tenant ID does not match canonical format |
| TENANT_CLAIM_MISMATCH | Tenant from path/header or credential does not match |
| CREDENTIAL_NOT_ACTIVE | Key not yet active, expired, or revoked |
| CLIENT_OR_TENANT_DISABLED | Client/tenant not permitted to continue |
| SIGNATURE_MISMATCH | HMAC invalid per canonical request |
| REPLAY_DETECTED | Timestamp/nonce invalid or already used |
| TENANT_ACCESS_DENIED | Authenticated principal lacks grant/permission at target tenant |
| CONTEXT_PROPAGATION_FAILURE | Trusted context not received downstream |

A useful audit event includes request/correlation ID, authenticated principal, appropriately protected key ID, owner tenant, requested tenant, effective tenant (if accepted), action/resource, policy revision, verifier ID, and outcome code. **Never log shared secrets, HMAC signatures, sensitive bodies, or full canonical requests.** Tenant/client details can be sensitive and require log-reading access controls; avoid using high-cardinality tenant IDs as blanket Prometheus labels.

Metrics to monitor: tenant mismatch counts, HMAC failures by gateway/route, cross-tenant authorization failures, requests rejected due to disabled tenant/client, state propagation lag, signs of gateway bypass, and data queries missing a tenant filter. Metrics aid investigation but do not replace actual tenant isolation testing.

## 13. Test Suite to Implement

| Case | Expectation |
| --- | --- |
| Key A, requested tenant A, valid HMAC, valid state | Passes authentication; proceeds to authorization |
| Key A, requested tenant B, valid HMAC, no grant | Rejected, no data of B queried |
| Key A, requested tenant B, valid grant for action/resource | May create context B if all checks pass |
| Key A, tenant in header modified after signing | HMAC mismatch |
| Path tenant A but header tenant B | Rejected for source mismatch |
| Missing required tenant header | Rejected |
| Two `X-Tenant-Id` headers | Rejected, do not arbitrarily pick one |
| Uppercase tenant ID or whitespace outside contract | Rejected for format |
| Valid tenant format but absent from registry | No access granted; public response discloses no details |
| Tenant DISABLED, key still ACTIVE | Rejected |
| Client DISABLED, tenant still ENABLED | Rejected |
| Credential REVOKED, client/tenant ENABLED | Rejected |
| Duplicate Key ID across two tenants when lookup/cache lacks namespace | Detected and rejected; no secret/owner mix-up |
| Key rotation A with K3 and K4 both ACTIVE | Both remain restricted to tenant A per policy |
| New key created for tenant A signing a tenant B request | Does not implicitly grant access to B |
| Valid HMAC but duplicate nonce on another gateway | Rejected as replay |
| Valid HMAC but timestamp outside window | Rejected |
| Valid HMAC but principal cannot view resource in tenant | Rejected by authorization |
| Gateway path/query rewrite alters canonical bytes | HMAC mismatch detected, no silent tenant switch |
| Client sends forged `X-Authenticated-Tenant` | Gateway strips it and service does not trust external header |
| Service has thread pool, request A runs before B | Context A does not leak into B |
| Async task carries context A to B's worker | Worker verifies context origin and correct tenant |
| Tenant A just DISABLED while gateway caches stale ENABLED | Enforces freshness/fail-closed per SLA |
| Older state-version event arrives after newer version | Cache does not revert to old state |
| Registry or nonce store unavailable | Does not skip safety checks; fails closed |

### Analysis Exercise

A SaaS platform has tenants `tenant-a` and `tenant-b`. Client `collector-a` owns key `key-a-12`, permitted only in A. The API gateway successfully verifies the HMAC signature for `POST /tenants/tenant-a/reports`, but the `X-Tenant-Id` header is `tenant-b`. The gateway forwards `X-Tenant-Id` intact to the report service, which selects the database using that header.

Answer for yourself:

1. Why does successful HMAC verification not prove `tenant-b` is an authorized tenant?
2. Which tenant identifiers must the gateway reconcile before creating a context?
3. From which source must the report service obtain the tenant ID? How should it behave if trusted context is missing?
4. If `collector-a` is delegated to operate on B in the future, what conditions must exist before granting access?
5. During key rotation, does issuing `key-a-13` change the client's permitted tenant?

**Guidance:** (1) HMAC proves secret possession, not cross-tenant authorization. (2) Path/header/credential owner and policy grants; reject if sources disagree per the contract. (3) From `AuthenticatedTenantContext` established by a trusted gateway or verifier; if missing, fail closed. (4) An explicit grant for principal–tenant–action–resource, a request signed for tenant B, state checks, and replay protection. (5) No; the new key remains bound to the owner and permissions defined by policy.

## 14. Canonical Tenant Context Deployment Checklist

Before running in production, verify that:

- A canonical tenant ID format and single authoritative target tenant source are defined; all non-canonical or conflicting values are rejected.
- Target tenant and key ID are bound into the canonical request under a signing contract consistent across client, proxy, and server.
- Each key resolves to the exact owning principal/tenant; key IDs are not reused and caches are properly namespaced.
- Client/tenant/credential have valid states; changing key versions never bypasses DISABLED or REVOKED states.
- HMAC is verified with the exact secret; timestamp/nonce anti-replay operates atomically across all verifiers.
- Authorization evaluates principal, **effective tenant**, action, and resource; delegated grants are managed separately, time-bounded, and revocable.
- Downstream services receive tenant context only over an authenticated channel; never re-read self-asserted tenant headers or leak context across requests.
- Data reads/writes use the authenticated tenant; both gateway and storage enforce the tenant boundary.
- State, grant, and key-rotation caches enforce freshness, revisioning, invalidation, and fail-closed policies.
- Audit and end-to-end testing cover mismatched tenants, proxy rewrites, multiple gateways, cross-tenant data access, and in-flight requests during revocation.

**Canonical tenant context** is truly trustworthy only when the tenant value used to execute business logic is bound to an **authenticated credential**, **authorization policy**, and a **tenant-bound canonical request**. HMAC protects request integrity; determining the effective tenant and isolating data require verifying ownership, grants, and consistent propagation from the gateway to every service.
