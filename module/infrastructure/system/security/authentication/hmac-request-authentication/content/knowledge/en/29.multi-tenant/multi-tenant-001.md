# Tenants in HMAC Authentication: Identity Binding, Signing Keys, and Multi-Tenant Data Boundaries

> **Chapter:** Multi-tenant  
> **Lesson:** Tenants in authentication  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — authenticating HTTP requests with HMAC using a shared secret and a canonical request protecting method, URI, headers, or body per the signing contract. This lesson focuses on **tenant identity at the authentication step**: how to bind credentials to tenants, how to protect the tenant in a signed request, preventing cross-tenant identity/routing confusion, handling replay/idempotency, key rotation, proxies/gateways, and distinguishing authentication from authorization.

## 1. The Problem: A Single API Serving Multiple Tenants

A SaaS payment service serves two merchants:

```text
Tenant merchant-a                      Tenant merchant-b
  principal service-a                    principal service-b
  keyId merchant-a-k1                    keyId merchant-b-k1
  shared secret K_A                      shared secret K_B
  payment/order data A                   payment/order data B
            \                                 /
             \                               /
              +-------- api.example.test ---+
```

Merchant A's client sends:

```http
POST /v1/tenants/merchant-a/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Tenant-Id: merchant-a
X-Key-Id: merchant-a-k1
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
Idempotency-Key: order42-payment
X-Signature: v1=<BASE64URL_HMAC_SHA256_TAG>

{"amount":100000,"currency":"VND"}
```

What happens if the caller replaces `merchant-a` with `merchant-b` in the path, header, or query? If the verifier only checks `HMAC(K_A, body)` and the backend uses `X-Tenant-Id` as the tenant context, a legitimate client of tenant A can create/read tenant B's data — a **cross-tenant authorization bypass**, or a form of *confused deputy*.

To prevent this, the system must answer **three distinct questions**:

1. **Who is proving possession of the secret?** The Key ID resolves to a **credential** in a trusted registry; HMAC proves possession of the corresponding secret.
2. **Which tenant is the request asking to operate in?** The target tenant is determined from the route/authority/resource per the contract and is **bound into the HMAC signing input** so it cannot be modified after signing.
3. **Is that credential/principal permitted to operate in the target tenant?** This is **authorization**, which must be checked against trusted policies, memberships, or resource ownership; it must never be inferred from a caller-asserted tenant name.

**Invariant:** A valid signature does not automatically grant permission to act on any tenant. A signed tenant ID also **does not by itself prove** the caller has rights to that tenant. It only proves that the holder of the secret **signed that exact value**.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish tenant, principal, credential, key ID, requested tenant, and resource owner.
- Design the mapping `keyId → authenticated credential → principal / tenant grants`.
- Sign method, authority, path, query, tenant header, and body to block target tampering.
- Define a trusted **tenant context** across the gateway and backend.
- Defend against duplicate headers, host rewrites, parser differentials, and tenant parameter spoofing.
- Isolate replay stores, idempotency stores, quotas, secret lifecycles, and authorization by scope.
- Design single-tenant credential and multi-tenant principal models, along with their trade-offs.
- Implement a Java 17+ verifier with tests for tenant mismatch, replay, rotation, bad HMAC, revoked keys, and store outages.
- Build a multi-tenant/multi-region test matrix across proxies/gateways and databases.

## 2. Common Vocabulary: Tenant ≠ Principal ≠ Credential

| Term | Meaning | Example | Who Is the Source of Truth? |
| --- | --- | --- | --- |
| **Tenant** | Security/data boundary for an organization/customer, typically with separate resources and policies. | `merchant-a` | Tenant directory / authoritative control plane. |
| **Principal** | Authenticated entity: service account, client application, or user. | `integration-123` | Credential registry after successful HMAC. |
| **Credential** | Means of proving identity, including key ID, secret reference, lifecycle state, and owner. | `cred-9f...` | Controlled registry/secret manager. |
| **Key ID** | Opaque selector provided by the caller for the verifier to locate the credential. | `merchant-a-k1` | **Untrusted** input for lookup; not a secret. |
| **Shared secret** | Key bytes used for HMAC. | `K_A` | Provisioned client side and server secret manager. |
| **Requested tenant** | Tenant on which the HTTP request wants to operate. | `merchant-b` in path/header. | **Untrusted claim** until signed and authorized. |
| **Tenant membership/grant** | Relationship allowing a principal to perform an action/resource operation in a tenant. | `integration-123 → merchant-a:payments.write` | Authorization service/policy database. |
| **Resource owner** | Actual tenant owning an order/payment according to the business database. | `order-42.tenantId=merchant-a` | Authoritative business data, not just query string. |
| **Verified tenant context** | Tenant identified and enforced at the trust boundary. | `VerifiedContext(merchant-a, principal-A, ...)` | Result **after** authentication and authorization. |

### Example of Four Different Values

```text
Header X-Key-Id:         merchant-a-k1      // caller claimed
Header X-Tenant-Id:      merchant-b         // caller claimed
Path:                    /v1/tenants/merchant-b/payments
Registry key lookup:     principal=merchant-A, tenant=merchant-a
Business orderId=42:     owner=merchant-a
```

Even if the holder of `K_A` actively signs a request targeting `merchant-b`, the system must still **deny cross-tenant access** because the credential/principal has no permission for `merchant-b`. Never let "HMAC verified" turn `X-Tenant-Id` data into an authorization grant.

### Tenant Authentication vs Tenant Authorization

Some sources refer to assigning a tenant to a principal as *tenant authentication*. More specifically:

- **Authentication:** Verifying the key ID and possession of the shared secret; returning a trusted principal/credential ID.
- **Tenant binding:** Checking that the target tenant in the request matches the credential scope or grants, and protecting the tenant claim inside the signature.
- **Authorization:** Checking the action, role, and resource ownership against the selected tenant, including policies that may change after credential issuance.

In a **single-tenant credential** model, a tenant mismatch can be rejected very early by policy. In a **multi-tenant principal** model, you cannot merely compare `requestedTenant == credential.tenant`; you must query **tenant grants** by principal, action, and resource.

## 3. Three Models for Assigning Credentials to Tenants

### 3.1. Model A — One Credential per Tenant (Recommended for Operational Simplicity)

```text
cred-A1 → keyId=ka-1, principal=service-A, tenant=merchant-a
cred-B1 → keyId=kb-1, principal=service-B, tenant=merchant-b
```

Pros:

- A compromised secret affects only **one tenant/credential scope** when authorization is properly enforced.
- The registry resolves a fixed principal and tenant immediately after HMAC.
- Replay namespaces and rate limits can be scoped to a stable credential identity.
- Per-tenant rotation/revocation is independent; auditing is easy to separate.

Cons: An integration serving 100 tenants may have to manage more credentials, provisioning, and rotations.

### 3.2. Model B — One Principal with Multiple Credentials, Each for One Tenant

```text
principal=integration-P
    cred-P-A → merchant-a, K_A
    cred-P-B → merchant-b, K_B
```

This can fit partner/SaaS integrations. The principal is shared, while secrets for A and B are distinct. If `cred-P-A` is compromised, only credential A is revoked; credential B can remain ACTIVE.

**Do not rely solely on the principal ID** to select the tenant when a principal is multi-tenant; use **credential binding and requested resources/grants**.

### 3.3. Model C — One Credential Permitted for Multiple Tenants

```text
credential=partner-global-k1
principal=integration-P
allowedTenants={merchant-a, merchant-b}
```

There may be business reasons to use this credential, but its blast radius is large: anyone holding the shared key can sign requests for any tenant in the allowed scope. It requires:

- Authenticated principal and **dynamic grants** per tenant/action/resource.
- Target tenant included in signed components, **never using an unsigned X-Tenant-Id**.
- Revocation, auditing, and rate limiting designed around both credential **and tenant**.
- A replay nonce namespace not based solely on `requestedTenant`; a signing attempt must have a unique identity even if the caller switches tenants.
- Easy revocation per tenant without revoking the entire key, provided grants are robust.

**The Java lab below chooses Model A**, which clearly illustrates binding a credential to a tenant. When extending to C, replace the tenant-matching policy with authorized membership/grant checks, and **never** stop signing the tenant.

### Comparison Matrix

| Model | Key Material | Blast Radius on Secret Leak | Complexity | Decision Rule |
| --- | --- | --- | --- | --- |
| A: per-tenant credential | One key per tenant | Typically small if authz is correct | Low–medium | Credential tenant must match requested tenant. |
| B: partner with multiple per-tenant credentials | One key per tenant, shared principal possible | Isolated per key | Medium | Use credential binding + tenant action policy. |
| C: multi-tenant credential | One key for a set of tenants | All grants of the key | High | Verify HMAC → grants by principal/tenant/action/resource. |

## 4. Choosing the Request Tenant Source: Path, Host, Header, or Token?

An API can represent the tenant in several places:

| Location | Example | Primary Risk |
| --- | --- | --- |
| Path | `/v1/tenants/merchant-a/payments` | Proxy rewrite/percent-encoding/path confusion; resource owner must still be verified. |
| Host/subdomain | `merchant-a.api.example.test` | Host/`:authority` spoofing, reverse proxy mapping, and custom domains. |
| Header | `X-Tenant-Id: merchant-a` | Easily altered by caller if unsigned; duplicate/normalization issues. |
| Query | `?tenant=merchant-a` | Parameter pollution, duplicate keys, percent-encoding. |
| JSON body | `{"tenantId":"merchant-a"}` | Business parser may read differently from verifier; body must be signed. |
| Registry/default tenant | `credential.tenantId` | Reasonable for single-tenant keys, but target resource mismatch must not be ignored. |

**Do not allow all of them simultaneously without a precedence rule.** If the path says A, the header says B, and the body says C, picking "the last one" is a recipe for ambiguity.

### Lesson Contract

The `TENANT-HMAC-V1` example requires:

```text
Path:              /v1/tenants/{tenant}/payments
X-Tenant-Id:       {tenant}
Credential scope:  record.tenantId = {tenant}
Authority:         api.example.test
```

If the **path tenant** and **header tenant** differ, the request is rejected by policy; if they agree but the credential belongs to a different tenant, the request is rejected after authentication. The body may contain order/payment fields, but must not override the verified tenant context.

For existing resources (e.g., `GET /orders/{id}`), check `order.ownerTenantId` in the database rather than trusting only the `/tenants/A` path.

## 5. The HMAC Contract Must Sign the Target Tenant, Not Just the Body

Illustrative design:

```http
POST /v1/tenants/merchant-a/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Tenant-Id: merchant-a
X-Key-Id: merchant-a-k1
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
Idempotency-Key: order42-payment
X-Signature: v1=<BASE64URL_NO_PADDING_TAG>

{"amount":100000,"currency":"VND"}
```

**This is a request fixture; the tag has not been computed.** Timestamp/nonce are fixed for illustration and must not be reused in production.

### 5.1. Byte-Level Canonical Request

For the exact raw body in the example, the signing input in this lesson has the following lines, joined by LF `\n` with **no trailing newline**:

```text
POST
api.example.test
/v1/tenants/merchant-a/payments
orderId=42
content-type:application/json
idempotency-key:order42-payment
x-key-id:merchant-a-k1
x-nonce:87a3d56ea72d40af89f5b68cb3e831d4
x-tenant-id:merchant-a
x-timestamp:1767225600
content-type;idempotency-key;x-key-id;x-nonce;x-tenant-id;x-timestamp
<SHA256_HEX_OF_EXACT_RAW_BODY_BYTES>
```

```text
bytesToSign =
    UTF8("HMAC-SHA256/TENANT-HMAC-V1\n" + canonicalRequest)

rawTag =
    HMAC-SHA256(secretForExactlySelectedKeyId, bytesToSign)

X-Signature =
    "v1=" + Base64URLNoPadding(rawTag)
```

The full 32-byte HMAC-SHA256 output encodes to **43 characters** in unpadded Base64URL, so the entire `X-Signature` value is 46 characters including `v1=`.

In this contract:

- Method, authority, **path containing the tenant**, query, **X-Tenant-Id**, key ID, nonce, timestamp, idempotency key, and body digest are all present in the signature.
- `signedHeaders` is a fixed list; the client cannot arbitrarily omit `x-tenant-id` or `x-nonce`.
- The HMAC tag does not sign itself.
- Raw body hash uses lowercase hex SHA-256 over **the exact received bytes**, not an object after parsing and re-serializing.
- The URI/query fixture uses a fixed format to avoid ambiguity; production needs a canonicalizer for percent-encoding, duplicate keys, and path normalization.
- Each security header is **strictly a single field**; reject duplicates including case variants before framework coalescing.
- Do not "normalize" the tenant with silent lowercasing/trimming or different Unicode handling across layers; the example grammar accepts only ASCII lowercase slugs.

### 5.2. Why Sign the Tenant Twice (in Path and Header)?

This is an **intentional protocol choice in the example**, not mandatory for every design. The path tenant serves routing/resource identification; the header helps middleware convey explicit tenant intent. Signing **both** and requiring them to match ensures:

- A proxy cannot alter one without invalidating the HMAC.
- The verifier cannot pick tenant A while the business layer picks tenant B from another field.
- Cross-language clients have explicit values to cross-check.

The downside is an extra field that can cause mismatches if a gateway adds or alters headers. A production API may **use only the path tenant**, provided every layer trusts the same source and HMAC protects the exact target. Avoid adding redundant fields and resolving conflicts via ambiguous precedence rules.

### 5.3. The Tenant Header Must Not Become an "Admin Override"

**Wrong:**

```java
String tenant = request.getHeader("X-Tenant-Id");
database.setTenant(tenant);
paymentService.createPayment(requestBody);
```

This code **does not verify** whether the tenant header was HMAC-signed, matches the path/resource, or is permitted for the principal.

**Right in principle:**

```text
trustedCredential = verifyHmacAndRegistry(request)
requestedTenant   = validateSignedTenantAgainstTarget(request)
verifiedTenant    = authorizeTenantBinding(
                      trustedCredential.principal,
                      requestedTenant,
                      operation,
                      resourceOwner
                    )
businessService.execute(VerifiedContext(...))
```

Only a `VerifiedContext` created by the trusted layer has the authority to set the tenant context downstream.

## 6. Multi-Tenant Threat Model: What Capabilities Does an Attacker Have?

### 6.1. Legitimate Client A Curious About Tenant B

The attacker **knows `K_A`** because they are a real client of A. They can sign any canonical request with `K_A`, including one claiming tenant B. "Valid HMAC" cannot be treated as a defense against tenant traversal.

```text
Attacker K_A:
  signs path=/v1/tenants/merchant-b/payments
  signs X-Tenant-Id=merchant-b
  HMAC(K_A, bytesToSign) matches
  registry(keyId=A-k1) -> tenant=merchant-a
  policy -> FORBIDDEN, no business effect
```

**A tenant binding/authorization check is mandatory after a valid HMAC.**

### 6.2. Proxy/Middleware Changing Tenant After Signing

If a gateway rewrites the path from A to B, downstream HMAC verification will fail **if verified against the contract target**. However, if the gateway verifies before rewriting and the backend then reads tenant from an untrusted `X-Tenant-Id`, **split-trust** occurs.

Controls:

- Pick **a single trust boundary** that determines the canonical request and target tenant.
- The gateway can verify and forward a **verified tenant context** over a protected internal channel (mTLS/service identity, stripping untrusted headers).
- The backend must not allow a raw client `X-Tenant-Id` to override the verified tenant.
- If the backend verifies the HMAC, it must receive the trusted original target or avoid rewriting covered components prior to verification.

### 6.3. Two Tenants Sharing the Same Key ID

```text
tenant A: keyId = integration-k1
tenant B: keyId = integration-k1
```

If registry lookup uses only `keyId` and allows collisions, the server may select the wrong secret or principal. Two safe designs are available:

1. **Global-unique opaque key ID:** one `keyId` maps uniquely to a credential record; simplest for public HMAC APIs.
2. **Composite key lookup** `(trustedTenantScope, keyId)`: only when the tenant scope has been reliably established and routing/authorization design avoids circular dependencies. Avoid using a raw unsigned tenant header as a selector that can arbitrarily route to other tenants' secrets.

**The demo uses globally unique key IDs**, with `tenantId` stored in the record returned by the registry.

### 6.4. Tenant Slugs and Unicode/Normalization

Strings like `Merchant-A`, `merchant-a`, Unicode lookalikes resembling Latin letters, percent-encoded paths, or trailing spaces can be interpreted differently by routers, proxies, and applications.

In the example:

```text
tenantSlug = [a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?
```

This is an **ASCII lowercase** grammar, up to 32 characters, with no leading or trailing hyphens. A tenant with a Unicode display name can still have a separate **opaque stable tenant ID**; never use display names as security keys when normalization differs across layers.

### 6.5. Duplicate Tenant Parameters

```http
X-Tenant-Id: merchant-a
x-tenant-id: merchant-b
```

HTTP field names are case-insensitive, so these are **two occurrences of one field**. If the gateway picks the first and the backend picks the last, the two layers may authenticate/write data in two different tenants. Reject immediately at ingress **before** the framework merges them.

### 6.6. Substituting the Tenant via the Body

If the request body contains `"tenantId":"merchant-b"` while the path/header specifies tenant A, the API must enforce a policy:

- Reject the body tenant if the field is not allowed by the contract, or
- Verify the body field matches the **verified tenant** if the schema requires keeping that field.

A JSON parser may handle duplicate keys differently:

```json
{"tenantId":"merchant-a","tenantId":"merchant-b"}
```

Never rely on a JSON body parser that disagrees with the verifier/authorization layer to decide the tenant. Reject duplicate schema keys unless contract semantics explicitly define them, and sign the exact raw bytes.

## 7. Credential Registry: Source of Truth for Tenant and Principal

Logical table model:

| credentialId | keyId | principalId | tenantId | secretRef | state | revision |
| --- | --- | --- | --- | --- | --- | --- |
| `cred-A-1` | `merchant-a-k1` | `service-A` | `merchant-a` | `kv/.../merchant-a-k1` | ACTIVE | 7 |
| `cred-A-2` | `merchant-a-k2` | `service-A` | `merchant-a` | `kv/.../merchant-a-k2` | PREPARED | 1 |
| `cred-B-1` | `merchant-b-k1` | `service-B` | `merchant-b` | `kv/.../merchant-b-k1` | ACTIVE | 4 |

**Important:**

- The `X-Key-Id` header is an **untrusted selector**. The verifier only looks up against a constrained grammar and never treats the key name string as proving the tenant.
- Principal/tenant binding, key state, and `secretRef` come from an access-controlled **control plane**.
- Never concatenate raw `keyId`/tenant headers into a Vault path. The registry must point to pre-provisioned paths following least privilege.
- Each key ID represents exactly **one** secret version/credential. Never try other tenants' secrets on an HMAC mismatch.
- When rotating `k1→k2` within tenant A, principal/tenant binding may remain the same, while the **credential identity** is new.
- `REVOKED` state must block new requests even if the secret remains in Vault/cache.

### Illustrative PostgreSQL Schema

```sql
CREATE TABLE hmac_credentials (
    credential_id VARCHAR(128) PRIMARY KEY,
    key_id VARCHAR(128) NOT NULL UNIQUE,
    principal_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    secret_ref VARCHAR(512) NOT NULL,
    state VARCHAR(32) NOT NULL,
    revision BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT ck_hmac_credential_state CHECK (
        state IN ('PREPARED','ACTIVE','VERIFY_ONLY','REVOKED')
    )
);

CREATE INDEX idx_hmac_credential_tenant
    ON hmac_credentials (tenant_id, state);
```

The presence of `tenant_id` in the registry **does not** eliminate resource/operation-level authorization. When a credential of tenant A is mistakenly granted cross-tenant rights, the HMAC still passes; the application must check grants, ownership, and resource scope separately.

### Policy for a Multi-Tenant Principal

An independent grants table:

```sql
CREATE TABLE principal_tenant_grants (
    principal_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    action VARCHAR(128) NOT NULL,
    permitted BOOLEAN NOT NULL,
    revision BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (principal_id, tenant_id, action)
);
```

For example, a principal may hold `payments.read` on tenant A without `payments.write`; grants must be checked against the **actual received operation and actual resource**, not an arbitrary client-chosen scope.

## 8. Secure Verifier Pipeline in a Multi-Tenant System

```mermaid
flowchart TD
    A["Ingress: strict HTTP field & target validation"] --> B{"Method/path/query/headers/body grammar valid?"}
    B -->|No| Z1["Reject malformed"]
    B -->|Yes| C["Global-unique keyId → trusted credential lookup"]
    C --> D{"Credential ACTIVE/VERIFY_ONLY and secret valid?"}
    D -->|No| Z2["Reject authentication / fail closed"]
    D -->|Yes| E["Rebuild canonical bytes, HMAC-SHA256 verify"]
    E --> F{"Constant-time tag match?"}
    F -->|No| Z3["Reject authentication"]
    F -->|Yes| G{"Signed timestamp fresh?"}
    G -->|No| Z4["Reject stale"]
    G -->|Yes| H{"Shared atomic nonce claim?"}
    H -->|Duplicate| Z5["Reject replay"]
    H -->|Store error| Z6["Fail closed"]
    H -->|New| I["Determine requested tenant from signed target"]
    I --> J{"Credential binding/grants + resource owner + action?"}
    J -->|No| Z7["403 / no business effect"]
    J -->|Yes| K["Create VerifiedTenantContext"]
    K --> L["Idempotency by stable principal+tenant+operation"]
    L --> M["Business transaction scoped to verified tenant"]
```

**Order may vary slightly by policy:** Some systems check tenant membership after HMAC but before claiming the nonce so an authenticated-but-forbidden request does not consume a nonce; what matters is that **no request bypassing any layer** executes business logic, idempotency cache lookups never bypass authentication/authorization, and nonces are never claimed before a valid HMAC.

### 8.1. Responsibility Diagram Across Services

```mermaid
sequenceDiagram
    participant C as Client tenant A
    participant G as API Gateway
    participant V as HMAC Verifier
    participant R as Credential Registry
    participant N as Replay Store
    participant Z as Authorization
    participant B as Business DB
    C->>G: Signed POST for tenant A
    G->>V: Original signed method/URI/headers/body
    V->>R: Lookup global keyId
    R-->>V: secretRef + principal A + credential tenant A + ACTIVE
    V->>V: HMAC + timestamp
    V->>N: Atomic claim credentialIdentity:nonce
    N-->>V: New
    V->>Z: principal A, requested tenant A, operation
    Z->>B: Verify resource owner tenant A when needed
    B-->>Z: Ownership/grants
    Z-->>V: Allowed
    V->>B: Execute with VerifiedTenantContext A
```

If the path specifies tenant B while the credential belongs to tenant A, the HMAC may **still be valid** if client A signed for B itself. That is why `FORBIDDEN` is a post-authentication policy decision, not a "broken HMAC."

## 9. Tenant Context: A Trusted Object Instead of a String from a Header

Common anti-pattern:

```java
String tenant = request.getHeader("X-Tenant-Id");
TenantContext.setTenant(tenant);
try {
    return paymentService.create(...);
} finally {
    TenantContext.clear();
}
```

Even though `finally` prevents `ThreadLocal` leakage to the next request, **the tenant context was created from an untrusted header**. If middleware merely uses `tenant` to select a DB schema, caller A can route into schema B.

### Proper Separation of Responsibilities

```java
record VerifiedTenantContext(
        String principalId,
        String credentialId,
        String tenantId,
        String action,
        long credentialRevision) {}

VerifiedTenantContext verifyAndAuthorize(
        IncomingHttpRequest rawRequest) {
    // 1. Strict parsing from authenticated trust boundary.
    // 2. HMAC/freshness/nonce checks.
    // 3. Tenant binding, grants and resource owner checks.
    // 4. Return immutable context; NEVER caller-supplied context.
    throw new UnsupportedOperationException("Contract sketch");
}
```

This is an **interface sketch**, not standalone runnable code. The point is that constructing `VerifiedTenantContext` sits strictly behind security checks. A real implementation can use constructors/private factories/package boundaries and internal identity attestation to prevent callers from forging a context.

### Thread-Local and Async

If a framework uses `ThreadLocal` for tenant context:

- Always clear in `finally`.
- Do not pass implicit thread-locals across async thread pools without safe context propagation.
- Never treat an MDC logging field as an authorization context.
- For reactive pipelines, use the framework's dedicated request context or coroutine context mechanism.
- Never read tenant from a global mutable `currentTenant` singleton; concurrency will cause cross-request leakage.

### Trusted Headers Between Gateway and Backend

```http
X-Verified-Tenant: merchant-a
X-Verified-Principal: service-A
```

These two headers are meaningful only when **the gateway is trusted and the backend cannot be called directly by clients**. The gateway must strip identically named headers from the Internet, set them after verification, and protect the channel via mTLS/service identity or a signed internal assertion with appropriate audience/expiry/nonce. The backend **must not** trust client-supplied fields as internal verified identity.

## 10. Authorization: Binding the Tenant Down to the Business Resource

Suppose merchant A knows merchant B's order ID: `orderId=42`. The same numeric ID can exist in multiple tenants. The following SQL statement is very dangerous:

```sql
-- WRONG if order IDs are not guarded/queried by tenant.
SELECT * FROM orders WHERE order_id = :orderId;
```

Put the verified tenant into the predicate:

```sql
SELECT order_id, tenant_id, status
FROM orders
WHERE tenant_id = :verifiedTenant
  AND order_id = :orderId;
```

For state mutations:

```sql
UPDATE payments
SET status = 'CAPTURED'
WHERE tenant_id = :verifiedTenant
  AND payment_id = :paymentId
  AND status = 'AUTHORIZED';
```

Never fetch a record by ID and check the tenant too late if side effects, emitted events, or logged data for the caller have already occurred.

### 10.1. PostgreSQL Row-Level Security (RLS)

RLS can serve as **defense in depth**:

```sql
ALTER TABLE payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments FORCE ROW LEVEL SECURITY;

CREATE POLICY payments_tenant_isolation
ON payments
USING (
    tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)
);
```

**However**, RLS does not replace authentication/authorization:

- `app.tenant_id` must only be set from **VerifiedTenantContext** after authorization.
- With connection pools, use `SET LOCAL` **inside a transaction** and clean up properly so tenant A does not remain on a connection reused by tenant B.
- Database roles, table owners, superusers, `BYPASSRLS`, and `SECURITY DEFINER` have special rules that must be configured and tested in practice.
- If an attacker has SQL injection or privileges to `SET` runtime settings, RLS relying on custom settings must not be treated as the sole control.
- Resource ownership and action grants must still be checked independently.
- A service-to-service call must propagate the authenticated tenant context over a trusted channel, never unlocking RLS from raw headers.

### 10.2. Shared Table, Schema-per-Tenant, Database-per-Tenant

| Storage Model | Isolation Mechanism | Critical Authn/Authz Risks |
| --- | --- | --- |
| Shared tables + `tenant_id` | Predicates/RLS, composite indices. | Missing tenant predicate causes data leak; policies must be mandatory. |
| Schema per tenant | Select schema/`search_path` from verified tenant. | Schema name from raw header, connection pool `search_path` leak. |
| DB per tenant | Connection routing from verified tenant. | Choosing DB from untrusted tenant header, faulty registry routing, credential reuse. |

**HMAC does not replace database isolation**; a request with a valid signature can still query the wrong tenant if the business layer loses its verified context.

## 11. Replay Database and Namespace in Multi-Tenant Systems

Replay protection prevents a signed request from being re-submitted as **the exact same signing attempt**. For example, a signed timestamp and 128-bit nonce:

```http
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
```

The server accepts freshness within:

\[
N-P \le T \le N+F
\]

Where `N` is server time, `P` is the past window, and `F` is the future window. A claimed nonce must be retained until at least:

\[
\mathrm{expiresAt} = T + P + \mathrm{margin}
\]

### 11.1. Recommended Replay Store Key

```text
replayKey = (stableCredentialIdentity, nonce)
```

Example:

```text
(cred-A-1, N1) = already claimed
(cred-B-1, N1) = different credential / independent nonce domain
```

In a single-tenant-per-credential model, the stable credential identity already implicitly binds the tenant. If a credential is **multi-tenant**, do not use only `(requestedTenant, nonce)`: an attempt might be re-signed or target-modified in other scenarios; namespacing by credential identity preserves the **one-time nonce per credential** invariant.

Issuer/environment/domain separators can be added to the replay key, provided **a consistent scope is enforced across all verifiers/gateways**. If two regions have uncoordinated replay stores, the same request could be claimed twice.

### 11.2. Do Not Rely on Raw Key ID or Self-Asserted Tenant as the Entire Trust Boundary

```text
BAD:
  nonceKey = request.header("X-Tenant-Id") + ":" + nonce
  -> untrusted namespace selector, mutable if unsigned.

BETTER:
  nonceKey = credential.immutableId + ":" + nonce
  -> identity from registry after HMAC verification.
```

**However:** A trusted-origin replay key by itself does not eliminate tenant authorization or the requirement that the tenant be signed.

### 11.3. Can Business Logic Run When the Replay Store Fails?

No. When an endpoint requires anti-replay, timeouts, unavailability, or ambiguous claims must **fail closed**. Never fall back to a per-pod `ConcurrentHashMap` if the application runs across multiple instances or regions.

## 12. Idempotency in Multi-Tenant Systems: Same Key, Different Tenant

`Idempotency-Key` protects **business intent** across retries. Suppose:

```text
Tenant A / order 42:
  Idempotency-Key = order42-payment

Tenant B / order 42:
  Idempotency-Key = order42-payment
```

The two strings are identical yet represent **two independent business intents**. Keying globally solely by `Idempotency-Key` can cause tenant A to collide with tenant B's record, leading to rejections or cached response leaks.

**Recommended scope:**

```text
(principalId, verifiedTenantId, logicalOperation, idempotencyKey)
```

Accompanied by a business fingerprint covering tenant, operation, path/query/body, and parameters affecting business state. A new attempt for the same business intent has a **new timestamp, nonce, and signature**, while **keeping the same Idempotency-Key**.

| Scenario | Correct Behavior |
| --- | --- |
| Tenant A first POST `order42-payment`. | Atomically reserve ownership for A. |
| A retries with new nonce, valid HMAC, same body. | Return A's outcome; do not create a second payment. |
| B uses the same raw idempotency key on its own order. | B's namespace is independent; never sees A's response. |
| A sends the same key with a different amount. | Fingerprint conflict; no new side effect. |
| A rotates credential `k1→k2`, same stable principal and tenant. | Same idempotency record; no duplicate payment. |
| Unauthenticated caller B knows A's idempotency key. | Do not look up or return cached response; authn/authz first. |
| Store unavailable, unable to reserve atomically. | Fail closed, never "process first and cache later." |

### Database Uniqueness

```sql
CREATE TABLE tenant_idempotency (
    principal_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    operation_id VARCHAR(128) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    fingerprint_sha256 CHAR(64) NOT NULL,
    state VARCHAR(32) NOT NULL,
    business_ref VARCHAR(128),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (
        principal_id, tenant_id, operation_id, idempotency_key
    )
);
```

The unique constraint and atomic reservation must occur **before** side effects. If the payment DB and idempotency store live in separate transactions, recovery/reconciliation (external PSP keys, outbox/unique business constraints) is also needed to avoid duplicates on crashes between commit and response persistence. **HMAC + replay + idempotency do not by themselves provide distributed exactly-once semantics.**

## 13. Key Rotation, Credential Deletion, and Tenant Isolation

Suppose tenant A has:

```text
merchant-a-k1 -> principal A, tenant A, K_A1, state VERIFY_ONLY
merchant-a-k2 -> principal A, tenant A, K_A2, state ACTIVE
merchant-b-k1 -> principal B, tenant B, K_B1, state ACTIVE
```

When `K_A1` is suspected of compromise:

- Revoke `merchant-a-k1` in the registry and propagate the state to all verifiers.
- Do not revoke `merchant-b-k1` unless evidence links it to the compromise.
- Disallow `K_A1` verification even if Vault/caches still retain the key material.
- Client A signs with `K_A2` using fresh timestamps, nonces, and HMAC tags.
- The replay store retains nonces of `K_A1` until freshness expiry; do not delete early.
- A's idempotency history **must not** be cleared just because the key ID changed: payments created under `k1` must still be recognized when retried under `k2`.
- When `k1` is purged, retain a tombstone/non-reuse record for the key ID and appropriate audit logs.

### Is Tenant Reassignment Dangerous?

A credential `cred-A-1` was originally bound to tenant A. If an admin directly edits `tenant_id=A → B` while keeping the same shared secret, whoever holds `K_A` suddenly gains the ability to sign requests for tenant B. This is **privilege escalation via credential migration**.

**Recommended policy:** Treat a credential's tenant binding as **immutable**, or run a formal reissue/reprovision workflow creating a new credential with a new secret and explicit authorization approval. Never "move a tenant" via a raw SQL `UPDATE` when principals/grants change.

### Duplicate Key IDs After Deletion

Never re-issue a previously used key ID to a different tenant if the registry uses globally unique IDs. Tombstones prevent resurrection, audit confusion, and cached lookups resolving to the wrong principal.

## 14. Proxies/Gateways, Service Mesh, and Tenant Context

```mermaid
flowchart LR
    C["Internet Client A"] --> G["Gateway: duplicate reject / original target"]
    G --> V["Verifier: credential + HMAC + nonce"]
    V --> X["Authorized tenant context A"]
    X --> S["Service mesh with mTLS"]
    S --> B["Business service: tenant-aware queries"]
    B --> D["Tenant-scoped DB / RLS"]
```

A proxy may:

- Rewrite `/public/tenants/A/...` to `/internal/...`.
- Modify `Host`/`:authority` across HTTP/1.1↔HTTP/2.
- Add `X-Forwarded-Host`, `X-Original-URI`, `X-Tenant-Id`.
- Alter `Content-Type`, decompress bodies, or re-serialize JSON.
- Coalesce duplicate headers before the backend sees them.

**Do not sign raw HTTP wire framing**, but bind the agreed semantic components into the HMAC. If the gateway verifies before rewriting, the backend must rely solely on the **verified context over a trusted channel**; if the backend verifies after rewriting, it must receive the trusted original signed target.

### Two Deployment Patterns

**Pattern 1 — Gateway as Sole Verifier:**

```text
Internet request
  → Gateway validates exact fields and HMAC
  → Gateway claims nonce atomically
  → Gateway authorizes tenant binding or securely asserts principal+target
  → Backend validates trusted assertion + business authorization
  → DB access scoped to verified tenant
```

The gateway must strip internal identity headers sent from the Internet, and the backend must block direct access bypassing the gateway.

**Pattern 2 — Service Self-Verification:**

```text
Internet request
  → Gateway preserves signed target/headers/body
  → Service validates HMAC+timestamp+nonce
  → Service resolves requested tenant and authorization
  → Business uses verified context
```

Do not let the gateway claim the nonce and then have the service **claim it again as a new request**, or valid requests will be falsely rejected. If multiple verification points exist, clearly define delegation and claim ownership.

### Custom Domains

Tenant A may own `a.customer.example` while tenant B owns `b.customer.example`. When hostnames act as tenant selectors:

- Map the **verified hostname** to a tenant using a trusted registry/domain-ownership store.
- Enforce TLS/SNI/Host/`:authority` consistency under the trust model; never infer the tenant solely from an Internet-supplied `X-Forwarded-Host`.
- Canonical HMAC must bind the authority/tenant target and defend against host confusion.
- Never allow DNS/certificate/custom-domain remapping to implicitly grant credential A rights on tenant B.

## 15. On Errors: Is a Tenant Mismatch 401 or 403?

There is no single absolute HTTP status mapping for every API; the contract must distinguish security outcomes.

| Scenario | Internal Outcome | Reference Response |
| --- | --- | --- |
| Malformed request, duplicate `X-Tenant-Id`, invalid tenant slug. | `BAD_REQUEST`. | 400 or appropriate 4xx. |
| Missing/incorrect key ID or secret, bad tag, revoked key. | `UNAUTHENTICATED`. | 401 per scheme contract. |
| Valid signature, requested tenant differs from credential's assigned tenant. | `FORBIDDEN` or masked not-found. | 403/404 per privacy policy, no side effect. |
| Valid signature, valid tenant, but principal lacks `payments.write`. | `FORBIDDEN`. | 403. |
| Path tenant and signed header tenant differ. | `TENANT_CONFLICT` / malformed policy. | 400/409, not executed. |
| Authenticated for the right tenant, but resource belongs to another tenant. | `FORBIDDEN` or not-found masking. | 403/404, do not disclose resource. |
| Expired timestamp. | `STALE`. | Authentication/freshness error. |
| Nonce already used. | `REPLAY`. | Reject, no duplicate side effect. |
| Credential/nonce registry unavailable. | `UNAVAILABLE`. | 503, fail closed. |
| Idempotency key conflict. | `IDEMPOTENCY_CONFLICT`. | 409 per API contract. |

**Do not build an error oracle:** Caller tenant A should not be able to distinguish "tenant B exists and owns payment 42" from "tenant B does not exist" unless policy permits. Return generic external errors while categorizing internal diagnostic logs.

## 16. Observability, Quotas, and Abuse Prevention in Multi-Tenant Systems

Useful metrics:

| Metric | What It Detects |
| --- | --- |
| `hmac_auth_success_total` | Total requests with valid HMAC by credential class. |
| `credential_tenant_mismatch_total` | Credential A validly signed a request for tenant B. |
| `tenant_header_path_mismatch_total` | Header/path inconsistency. |
| `hmac_invalid_signature_total` | Wrong key/transport/canonicalization bugs. |
| `tenant_authorization_denied_total` | Principal lacking action/resource permission. |
| `tenant_replay_rejected_total` | Repeated nonce under a stable credential identity. |
| `tenant_idempotency_replayed_total` | Retries of the same business intent within a tenant. |
| `credential_lookup_unavailable_total` | Registry/secret manager unavailability. |
| `tenant_context_missing_total` | Downstream request missing a verified tenant context. |
| `tenant_context_leak_suspected_total` | Async/thread-local/connection-pool tenant leakage. |
| `tenant_key_rotation_lag_seconds` | Client/server still using old state during rotation. |
| `tenant_rate_limited_total` | A tenant/client exceeding its traffic budget. |

### Rate Limiting from Trusted Sources

Before authentication, only **untrusted** signals exist, such as IP, malformed key ID, and claimed tenant; rate limiting can use ingress/IP/anonymous buckets to curb abuse.

Once HMAC and tenant binding pass, enforce rate limits by `principal/credential/verifiedTenantId`. **Never** let an attacker claiming `X-Tenant-Id=merchant-b` deplete tenant B's quota before verification — that is **cross-tenant quota exhaustion**.

### Logging

- Never log shared secrets, Vault tokens, full HMAC signatures, or sensitive request bodies.
- Key IDs may appear in restricted audit logs; avoid exposing them as high-cardinality labels or enumeration vectors.
- Log verified principal/tenant **only after** authentication; clearly separate them from claimed tenant input.
- Include correlation ID, credential revision, authn/tenant-binding/authz/replay decisions, and gateway route.
- Never log raw tenant headers everywhere as though they were authenticated identities.

---

## 17. Java 17+: Simulating Tenant Binding in an HMAC Verifier

The following example runs offline on **JDK 17+** using only the standard library. It cleanly separates:

1. `X-Key-Id` as a selector to a globally unique credential in a trusted registry.
2. The credential mapping to `credentialId`, `principalId`, `tenantId`, shared key, and state.
3. HMAC signing the **path tenant** and `X-Tenant-Id`; other payload/metadata fields are also in the canonical input.
4. The verifier checking tag, timestamp, and nonce, then comparing the **signed tenant intent** against the credential tenant binding.
5. Only when all pass does the verifier produce a `VerifiedTenantContext` for business use.
6. Replay keying by **stable credential identity**, not by raw tenant header.
7. Idempotency scoping differing between A and B while staying unchanged across `K1→K2` rotation in A.
8. Revoked credentials and registry/replay store outages all **failing closed**.
9. A concurrency test ensuring two attempts with **the same nonce on one credential** result in only one request accepted within a single JVM.

### 17.1. Scope of the Code

This program **is not an HTTP server**. The `Request` class simulates fields extracted from the wire by an HTTP adapter, and method/authority/query/Content-Type are fixed so it is not mistaken for a general canonicalizer. In production:

- The adapter must expose all header occurrences to reject duplicates before merging.
- Path/raw query must follow a clearly standardized URI canonicalization policy.
- Credential/nonce stores must use a **shared, durable database/store with sufficient consistency**.
- The `TenantPolicy` step must evaluate grants, actions, and **actual business resource ownership**.
- Never propagate `VerifiedTenantContext` to the backend via a header that an Internet caller could set.
- Idempotency must be atomic with real workflows and recovery/transactions; the code only illustrates scope.
- Test keys/epoch timestamps/nonces here are strictly for testing and must never be used in production.

### 17.2. Complete Java Code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MultiTenantHmacDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final long PAST = 300L;
    private static final long FUTURE = 300L;
    private static final long NONCE_MARGIN = 60L;
    private static final String PREFIX =
            "HMAC-SHA256/TENANT-HMAC-V1\n";
    private static final String SIGNED_NAMES =
            "content-type;idempotency-key;x-key-id;"
            + "x-nonce;x-tenant-id;x-timestamp";
    private static final String TENANT_SLUG =
            "[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?";
    private static final Pattern TENANT_PATH =
            Pattern.compile(
                "^/v1/tenants/(" + TENANT_SLUG + ")/payments$");

    private MultiTenantHmacDemo() {}

    enum State { ACTIVE, VERIFY_ONLY, REVOKED }

    enum Decision {
        ACCEPT, BAD_REQUEST, UNAUTHENTICATED, STALE,
        REPLAY, FORBIDDEN, UNAVAILABLE
    }

    // Global-unique key ID -> exactly one trusted credential.
    record Credential(
            String credentialId,
            String keyId,
            String principalId,
            String tenantId,
            byte[] secret,
            State state) {
        Credential {
            Objects.requireNonNull(credentialId);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(secret);
            Objects.requireNonNull(state);
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    interface CredentialRegistry {
        Credential get(String keyId);
    }

    static final class InMemoryRegistry
            implements CredentialRegistry {
        private final ConcurrentHashMap<String, Credential> rows =
                new ConcurrentHashMap<>();
        volatile boolean unavailable;

        void put(Credential credential) {
            rows.put(credential.keyId(), credential);
        }

        @Override
        public Credential get(String keyId) {
            if (unavailable) {
                throw new IllegalStateException(
                    "Credential registry unavailable");
            }
            return rows.get(keyId);
        }
    }

    // Model of the HTTP adapter after rejecting duplicate headers.
    record Request(
            String method,
            String authority,
            String rawPath,
            String rawQuery,
            String contentType,
            String tenantHeader,
            String keyId,
            String timestamp,
            String nonce,
            String idempotencyKey,
            byte[] rawBody,
            String signature) {
        Request {
            Objects.requireNonNull(method);
            Objects.requireNonNull(authority);
            Objects.requireNonNull(rawPath);
            Objects.requireNonNull(rawQuery);
            Objects.requireNonNull(contentType);
            Objects.requireNonNull(tenantHeader);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(timestamp);
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(idempotencyKey);
            Objects.requireNonNull(rawBody);
            Objects.requireNonNull(signature);
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    record VerifiedTenantContext(
            String principalId,
            String credentialId,
            String tenantId,
            String operation) {}

    record Result(Decision decision, VerifiedTenantContext context) {}

    record BusinessIntentKey(
            String principalId,
            String tenantId,
            String operation,
            String idempotencyKey) {}

    interface NonceStore {
        boolean claim(String scopedNonce, long expiresAt, long now);
    }

    // Atomic ONLY within 1 JVM; does not replace a shared DB/Redis replay store.
    static final class LocalNonceStore implements NonceStore {
        private final ConcurrentHashMap<String, Long> used =
                new ConcurrentHashMap<>();

        @Override
        public boolean claim(
                String scopedNonce, long expiresAt, long now) {
            if (expiresAt <= now) {
                throw new IllegalStateException(
                    "Invalid nonce expiration");
            }
            AtomicBoolean claimed = new AtomicBoolean(false);
            used.compute(scopedNonce, (ignored, oldExpiry) -> {
                if (oldExpiry == null || oldExpiry <= now) {
                    claimed.set(true);
                    return expiresAt;
                }
                return oldExpiry;
            });
            return claimed.get();
        }
    }

    interface TenantPolicy {
        boolean mayCreatePayment(
                Credential credential, String targetTenant);
    }

    // Single-tenant-credential policy for this teaching example.
    static final class SingleTenantPolicy implements TenantPolicy {
        @Override
        public boolean mayCreatePayment(
                Credential credential, String targetTenant) {
            return credential.tenantId().equals(targetTenant);
        }
    }

    private static Result reject(Decision decision) {
        return new Result(decision, null);
    }

    private static String pathTenant(String path) {
        Matcher m = TENANT_PATH.matcher(path);
        if (!m.matches()) {
            throw new IllegalArgumentException(
                "Unsupported tenant resource path");
        }
        return m.group(1);
    }

    private static void validate(Request r) {
        if (!"POST".equals(r.method())
                || !"api.example.test".equals(r.authority())
                || !"orderId=42".equals(r.rawQuery())
                || !"application/json".equals(r.contentType())
                || !r.tenantHeader().matches(TENANT_SLUG)
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || !r.timestamp().matches("[1-9][0-9]{9,10}")
                || !r.nonce().matches("[0-9a-f]{32}")
                || !r.idempotencyKey()
                    .matches("[A-Za-z0-9._-]{1,64}")
                || r.rawBody().length > 64 * 1024) {
            throw new IllegalArgumentException(
                "Bad TENANT-HMAC-V1 request grammar");
        }
        pathTenant(r.rawPath());
    }

    private static String canonical(Request r)
            throws GeneralSecurityException {
        validate(r);
        byte[] digest = MessageDigest
                .getInstance("SHA-256").digest(r.rawBody());

        return String.join("\n",
                r.method(),
                r.authority(),
                r.rawPath(),
                r.rawQuery(),
                "content-type:" + r.contentType(),
                "idempotency-key:" + r.idempotencyKey(),
                "x-key-id:" + r.keyId(),
                "x-nonce:" + r.nonce(),
                "x-tenant-id:" + r.tenantHeader(),
                "x-timestamp:" + r.timestamp(),
                SIGNED_NAMES,
                HEX.formatHex(digest));
    }

    private static byte[] tag(
            Request r, byte[] secret)
            throws GeneralSecurityException {
        if (secret.length != 32) {
            throw new IllegalStateException(
                "Invalid registered secret length");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] input = (PREFIX + canonical(r))
                .getBytes(StandardCharsets.UTF_8);
        return mac.doFinal(input);
    }

    private static String encodeTag(byte[] rawTag) {
        if (rawTag.length != 32) {
            throw new IllegalArgumentException(
                "Expected full HMAC-SHA256 tag");
        }
        return "v1=" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(rawTag);
    }

    private static byte[] decodeTag(String value) {
        if (!value.matches("v1=[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException(
                "Invalid HMAC signature grammar");
        }
        String b64 = value.substring(3);
        byte[] rawTag = Base64.getUrlDecoder().decode(b64);
        if (rawTag.length != 32
                || !b64.equals(Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(rawTag))) {
            throw new IllegalArgumentException(
                "Noncanonical Base64URL signature");
        }
        return rawTag;
    }

    private static Request copy(
            Request r, String rawPath, String tenantHeader,
            byte[] rawBody, String signature) {
        return new Request(
                r.method(), r.authority(), rawPath, r.rawQuery(),
                r.contentType(), tenantHeader, r.keyId(),
                r.timestamp(), r.nonce(), r.idempotencyKey(),
                rawBody, signature);
    }

    static Request unsigned(
            String pathTenant, String headerTenant,
            String keyId, String timestamp, String nonce,
            String idempotencyKey, String json) {
        return new Request(
                "POST", "api.example.test",
                "/v1/tenants/" + pathTenant + "/payments",
                "orderId=42", "application/json",
                headerTenant, keyId, timestamp, nonce,
                idempotencyKey,
                json.getBytes(StandardCharsets.UTF_8), "");
    }

    static Request sign(Request unsigned, byte[] clientKey)
            throws GeneralSecurityException {
        return copy(
                unsigned, unsigned.rawPath(),
                unsigned.tenantHeader(), unsigned.rawBody(),
                encodeTag(tag(unsigned, clientKey)));
    }

    static Result verify(
            Request request,
            CredentialRegistry registry,
            NonceStore replay,
            TenantPolicy tenantPolicy,
            Clock clock) {
        try {
            validate(request);
            byte[] suppliedTag = decodeTag(request.signature());

            Credential credential = registry.get(request.keyId());
            if (credential == null
                    || credential.state() == State.REVOKED
                    || !credential.keyId().equals(request.keyId())) {
                return reject(Decision.UNAUTHENTICATED);
            }

            byte[] expectedTag =
                    tag(request, credential.secret());
            if (!MessageDigest.isEqual(expectedTag, suppliedTag)) {
                return reject(Decision.UNAUTHENTICATED);
            }

            long timestamp = Long.parseLong(request.timestamp());
            long now = clock.instant().getEpochSecond();
            if (timestamp < now - PAST
                    || timestamp > now + FUTURE) {
                return reject(Decision.STALE);
            }

            // Tenant path/header mismatch is a contract violation.
            // Check AFTER HMAC so an attacker cannot use unsigned
            // claimed tenant to choose another secret.
            String tenantFromSignedPath =
                    pathTenant(request.rawPath());
            if (!tenantFromSignedPath.equals(
                    request.tenantHeader())) {
                return reject(Decision.BAD_REQUEST);
            }

            // Namespace from AUTHENTICATED credential identity,
            // NOT caller's X-Tenant-Id header alone.
            String nonceKey = credential.credentialId() + ":"
                    + request.nonce();
            long expiresAt = Math.addExact(
                    Math.addExact(timestamp, PAST), NONCE_MARGIN);
            if (!replay.claim(nonceKey, expiresAt, now)) {
                return reject(Decision.REPLAY);
            }

            if (!tenantPolicy.mayCreatePayment(
                    credential, tenantFromSignedPath)) {
                return reject(Decision.FORBIDDEN);
            }

            // Business layer must separately check action and
            // actual resource ownership; see lesson explanation.
            VerifiedTenantContext verified =
                    new VerifiedTenantContext(
                        credential.principalId(),
                        credential.credentialId(),
                        tenantFromSignedPath,
                        "POST:/v1/tenants/{tenant}/payments");
            return new Result(Decision.ACCEPT, verified);
        } catch (IllegalArgumentException malformed) {
            return reject(Decision.BAD_REQUEST);
        } catch (GeneralSecurityException cryptoFailure) {
            return reject(Decision.UNAVAILABLE);
        } catch (RuntimeException storeFailure) {
            return reject(Decision.UNAVAILABLE); // Fail closed.
        }
    }

    private static BusinessIntentKey scope(
            VerifiedTenantContext ctx, String idempotencyKey) {
        return new BusinessIntentKey(
                ctx.principalId(), ctx.tenantId(),
                ctx.operation(), idempotencyKey);
    }

    private static void check(
            boolean yes, String message) {
        if (!yes) {
            throw new AssertionError(message);
        }
    }

    private static void expect(
            Result result, Decision wanted) {
        check(result.decision() == wanted,
                "Expected " + wanted
                + " but got " + result.decision());
        if (wanted != Decision.ACCEPT) {
            check(result.context() == null,
                    "Unverified request leaked tenant context");
        }
    }

    public static void main(String[] args) throws Exception {
        // PUBLIC test key bytes; NEVER provision them to real tenants.
        byte[] keyA1 = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] keyA2 = HEX.parseHex(
                "f0e0d0c0b0a090807060504030201000"
              + "ffeeddccbbaa99887766554433221100");
        byte[] keyB1 = HEX.parseHex(
                "101112131415161718191a1b1c1d1e1f"
              + "202122232425262728292a2b2c2d2e2f");

        Credential a1 = new Credential(
                "cred-A-1", "merchant-a-k1",
                "service-A", "merchant-a", keyA1,
                State.VERIFY_ONLY);
        Credential a2 = new Credential(
                "cred-A-2", "merchant-a-k2",
                "service-A", "merchant-a", keyA2,
                State.ACTIVE);
        Credential b1 = new Credential(
                "cred-B-1", "merchant-b-k1",
                "service-B", "merchant-b", keyB1,
                State.ACTIVE);

        InMemoryRegistry registry = new InMemoryRegistry();
        registry.put(a1);
        registry.put(a2);
        registry.put(b1);
        TenantPolicy policy = new SingleTenantPolicy();
        Clock fixed = Clock.fixed(
                Instant.ofEpochSecond(1767225600L),
                ZoneOffset.UTC);
        String json =
                "{\"amount\":100000,\"currency\":\"VND\"}";
        String idKey = "order42-payment";
        String t = "1767225600";

        Request requestA = sign(unsigned(
                "merchant-a", "merchant-a",
                "merchant-a-k1", t,
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                idKey, json), keyA1);
        Request requestB = sign(unsigned(
                "merchant-b", "merchant-b",
                "merchant-b-k1", t,
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                idKey, json), keyB1);

        LocalNonceStore replay = new LocalNonceStore();
        Result acceptedA = verify(
                requestA, registry, replay, policy, fixed);
        expect(acceptedA, Decision.ACCEPT);
        expect(verify(requestA, registry, replay, policy, fixed),
                Decision.REPLAY);

        // Same nonce text is not cross-tenant replay when it
        // belongs to a different credential identity.
        Result acceptedB = verify(
                requestB, registry, replay, policy, fixed);
        expect(acceptedB, Decision.ACCEPT);
        check(!acceptedA.context().tenantId().equals(
                acceptedB.context().tenantId()),
                "Tenant context improperly shared");

        BusinessIntentKey scopeA =
                scope(acceptedA.context(), idKey);
        BusinessIntentKey scopeB =
                scope(acceptedB.context(), idKey);
        check(!scopeA.equals(scopeB),
                "Different tenants must have distinct idem scopes");

        // Tamper X-Tenant-Id after signing: HMAC must fail.
        Request changedTenantHeader = copy(
                requestA, requestA.rawPath(),
                "merchant-b", requestA.rawBody(),
                requestA.signature());
        expect(verify(changedTenantHeader, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.UNAUTHENTICATED);

        // Tamper path after signing: HMAC must fail as well.
        Request changedTenantPath = copy(
                requestA,
                "/v1/tenants/merchant-b/payments",
                requestA.tenantHeader(), requestA.rawBody(),
                requestA.signature());
        expect(verify(changedTenantPath, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.UNAUTHENTICATED);

        // Tenant mismatch can be a correctly SIGNED request.
        // HMAC alone is insufficient to authorize tenant B.
        Request explicitlyTargetB = sign(unsigned(
                "merchant-b", "merchant-b",
                "merchant-a-k1", t,
                "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
                idKey, json), keyA1);
        expect(verify(explicitlyTargetB, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.FORBIDDEN);

        // Path/header disagreement, signed with correct K_A.
        Request inconsistentTenant = sign(unsigned(
                "merchant-a", "merchant-b",
                "merchant-a-k1", t,
                "cccccccccccccccccccccccccccccccc",
                idKey, json), keyA1);
        expect(verify(inconsistentTenant, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.BAD_REQUEST);

        // Same key ID A but signed with B's secret: not valid.
        Request wrongSecret = sign(unsigned(
                "merchant-a", "merchant-a",
                "merchant-a-k1", t,
                "dddddddddddddddddddddddddddddddd",
                idKey, json), keyB1);
        expect(verify(wrongSecret, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.UNAUTHENTICATED);

        // Modify business body while retaining old HMAC.
        Request tamperedAmount = copy(
                requestA, requestA.rawPath(),
                requestA.tenantHeader(),
                "{\"amount\":900000}".getBytes(
                    StandardCharsets.UTF_8),
                requestA.signature());
        expect(verify(tamperedAmount, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.UNAUTHENTICATED);

        // Rotation from A-k1 to A-k2:
        // principal/tenant and idempotency scope remain stable.
        Request rotatedA = sign(unsigned(
                "merchant-a", "merchant-a",
                "merchant-a-k2", t,
                "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
                idKey, json), keyA2);
        Result acceptedA2 = verify(
                rotatedA, registry, replay, policy, fixed);
        expect(acceptedA2, Decision.ACCEPT);
        BusinessIntentKey scopeA2 =
                scope(acceptedA2.context(), idKey);
        check(scopeA.equals(scopeA2),
                "Rotation must not reset business idempotency");

        // Revoking A-k1 must not revoke B or A-k2.
        registry.put(new Credential(
                a1.credentialId(), a1.keyId(),
                a1.principalId(), a1.tenantId(),
                keyA1, State.REVOKED));
        expect(verify(requestA, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.UNAUTHENTICATED);
        expect(verify(rotatedA, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.ACCEPT);
        expect(verify(requestB, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.ACCEPT);

        // Still correctly signed, but older than freshness P.
        Request stale = sign(unsigned(
                "merchant-a", "merchant-a",
                "merchant-a-k2", "1767225299",
                "ffffffffffffffffffffffffffffffff",
                idKey, json), keyA2);
        expect(verify(stale, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.STALE);

        Request missingTenant = sign(unsigned(
                "merchant-a", "merchant-a",
                "merchant-a-k2", t,
                "11111111111111111111111111111111",
                idKey, json), keyA2);
        Request badTenant = copy(
                missingTenant, missingTenant.rawPath(),
                "", missingTenant.rawBody(),
                missingTenant.signature());
        expect(verify(badTenant, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.BAD_REQUEST);

        // No access to credential registry => no acceptance.
        registry.unavailable = true;
        expect(verify(rotatedA, registry,
                new LocalNonceStore(), policy, fixed),
                Decision.UNAVAILABLE);
        registry.unavailable = false;

        // Shared nonce store outage => no acceptance.
        NonceStore brokenReplay = (key, expiry, now) -> {
            throw new IllegalStateException("Replay store down");
        };
        expect(verify(rotatedA, registry,
                brokenReplay, policy, fixed),
                Decision.UNAVAILABLE);

        // Two concurrently verified copies of SAME signed attempt:
        // one accept and one replay in this ONE-JVM demo.
        Request race = sign(unsigned(
                "merchant-a", "merchant-a",
                "merchant-a-k2", t,
                "22222222222222222222222222222222",
                "order-race", json), keyA2);
        LocalNonceStore raceReplay = new LocalNonceStore();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch go = new CountDownLatch(1);
        Callable<Decision> task = () -> {
            ready.countDown();
            go.await();
            return verify(race, registry, raceReplay,
                    policy, fixed).decision();
        };
        try {
            Future<Decision> f1 = pool.submit(task);
            Future<Decision> f2 = pool.submit(task);
            check(ready.await(5, TimeUnit.SECONDS),
                    "Workers did not get ready");
            go.countDown();
            Decision d1 = f1.get(5, TimeUnit.SECONDS);
            Decision d2 = f2.get(5, TimeUnit.SECONDS);
            check(
                (d1 == Decision.ACCEPT && d2 == Decision.REPLAY)
                || (d2 == Decision.ACCEPT && d1 == Decision.REPLAY),
                "Atomic nonce claim broken");
        } finally {
            go.countDown();
            pool.shutdownNow();
        }

        System.out.println(
            "PASS: tenant binding / HMAC / replay / isolation");
    }
}
```

Copy the Java block into a file named `MultiTenantHmacDemo.java` on a JDK 17+ practice machine and run:

```bash
javac MultiTenantHmacDemo.java
java MultiTenantHmacDemo
```

Expected output **if actually run and assertions pass**:

```text
PASS: tenant binding / HMAC / replay / isolation
```

**Verification note:** This is illustrative material for learners to compile; writing Markdown is not a build/Content QA pass. The example contains no production secrets, sends no real HTTP requests, and does not verify distributed consistency properties.

### 17.3. Reading the Results: What Is Actually Proven?

| Test in the Demo | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| A and B sign with separate credentials/tenants. | Principal/tenant contexts remain independent after HMAC. | Real multi-cluster authz/RLS. |
| A modifies tenant header while keeping signature. | Signed tenant value cannot be altered while preserving the tag. | Body parser/proxy mismatches in real systems. |
| A **signs its own** request to B. | HMAC can pass, while **policy still returns FORBIDDEN**. | Multi-tenant principal permissions under dynamic grants. |
| Path and header disagree despite valid signature. | API must reject contract ambiguity. | All URI normalizations outside the fixture. |
| A uses B's secret. | Key selector must point to the exact key material. | Secret leaks via Vault/caches. |
| A rotates `k1→k2`. | Business idempotency scope remains stable by principal/tenant. | Exactly-once payment under PSP/network crashes. |
| A-k1 revoked. | Registry state blocks the credential even if old secret remains. | Instant revocation propagation across regions. |
| Atomic replay across two threads. | A single JVM does not accept the same credential+nonce twice. | Redis/DB failover, partitions, or multi-region setups. |

### 17.4. Upgrading `TenantPolicy` for a Multi-Tenant Principal

A service integration can hold grants:

```text
principal integration-P:
  merchant-a : payments.write = ALLOW
  merchant-b : payments.read  = ALLOW
  merchant-b : payments.write = DENY
```

An upgraded policy should check:

```java
boolean mayCreatePayment(
        Credential credential, String targetTenant) {
    // Trusted grants database or policy engine:
    // hasGrant(principal, tenant, "payments.write")
    // AND target resource belongs to tenant.
    throw new UnsupportedOperationException("Policy sketch");
}
```

Never use a client-sent boolean such as `admin=true` or `tenant=merchant-b` to unlock access. When grants change after credential issuance, the policy must reflect the **current** state with appropriate consistency and SLAs.

## 18. Multi-Tenant HMAC Test Matrix (70 Scenarios)

Run these scenarios across unit signer/verifier tests, registry integration, replay/idempotency DB, HTTP gateway, and multi-instance/multi-region setups. Use only public fixture secrets, never production keys.

| # | Scenario | Expected Result |
| --- | --- | --- |
| 1 | Tenant A with `K_A`, valid HMAC, and target A. | Authentication passes, tenant binding/action policy passes. |
| 2 | Tenant B with `K_B`, valid HMAC, and target B. | Authentication passes, tenant B context. |
| 3 | A and B use the same raw `Idempotency-Key`. | Two independent business namespaces. |
| 4 | A and B use the same nonce text with different credentials. | No false replay across credentials. |
| 5 | Replay exact signed attempt A. | Replay store rejects. |
| 6 | A modifies `X-Tenant-Id=A→B` after signing. | HMAC mismatch. |
| 7 | A modifies path `tenants/A→tenants/B` after signing. | HMAC mismatch. |
| 8 | A changes method `POST→DELETE`. | Contract/HMAC rejection. |
| 9 | A modifies query `orderId=42→99`. | HMAC rejection. |
| 10 | A modifies body amount while keeping tag. | HMAC mismatch. |
| 11 | A modifies Content-Type while keeping tag. | HMAC mismatch. |
| 12 | A modifies key ID while keeping tag. | HMAC mismatch or wrong key lookup. |
| 13 | A signs target B using its own `K_A`. | HMAC valid, but tenant binding returns **FORBIDDEN**. |
| 14 | Path tenant A, header tenant B, both validly signed. | Reject mismatch before business logic. |
| 15 | Body tenant B while path/header is A. | Reject or require body tenant to match verified context. |
| 16 | JSON duplicate `tenantId` keys. | Reject ambiguity per schema/parser policy. |
| 17 | Missing `X-Tenant-Id`. | Reject malformed/contract violation. |
| 18 | Two `X-Tenant-Id` occurrences. | Reject duplicate at ingress. |
| 19 | `X-Tenant-Id` with different header name casing. | Field names are case-insensitive; the same single field is read. |
| 20 | `X-Tenant-Id` containing Unicode homoglyph. | Reject strict ASCII slug, avoid tenant confusion. |
| 21 | Tenant slug with uppercase/trailing space/leading hyphen. | Reject grammar if contract allows lowercase ASCII only. |
| 22 | Path with percent-encoded slash/`..` traversal. | Reject ambiguous route or canonicalize consistently. |
| 23 | Duplicate query parameter `orderId`. | Reject/normalize per signed contract, avoid parser split. |
| 24 | Global-unique Key ID lookup. | Resolves exact single credential/principal. |
| 25 | Duplicate Key ID in registry. | Unique constraint blocks provisioning. |
| 26 | Caller fabricates a key ID absent from registry. | Reject authn; do not construct arbitrary Vault paths. |
| 27 | `K_A` payload signed with `K_B` while claiming `keyId` A. | Reject authentication, no fallback to B. |
| 28 | Credential A revoked while secret remains in Vault. | Reject authentication. |
| 29 | A rotates `k1→k2`, same principal/tenant. | Correct key binding, idempotency scope unchanged. |
| 30 | A compromised while B has separate credential. | Revoke A independently; B remains unaffected per policy. |
| 31 | Revoke event for A has not reached region B. | Test detects stale acceptance; requires fencing/isolation. |
| 32 | Credential A "moved" to tenant B without reissue. | Reject during migration/authorization review. |
| 33 | Principal P has A-write, B-read, but not B-write. | B payment POST is denied. |
| 34 | Principal P loses B-read grant after key issuance. | Subsequent authorization must reflect denial. |
| 35 | Tenant A supplies B's resource ID. | Business owner check denies. |
| 36 | SQL query missing tenant predicate. | Integration security test fails. |
| 37 | Shared-table RLS enabled, but app sets tenant from raw header. | Security test catches bypass; must use verified tenant. |
| 38 | Connection pool reuses connection `A→B`. | Must not retain prior `SET LOCAL`/`search_path`. |
| 39 | Async task loses verified tenant context. | Reject/propagate safely, never use a default tenant. |
| 40 | `ThreadLocal` tenant not cleared. | Test detects context leak across requests. |
| 41 | Gateway strips signed tenant header. | Reject; do not infer tenant from untrusted fallback. |
| 42 | Gateway rewrites signed authority/path. | Verifier mismatch or secure original-target contract used. |
| 43 | HTTP/1.1→HTTP/2 lowercasing of field names. | Canonical semantics still match. |
| 44 | Gateway sets `X-Verified-Tenant` after HMAC. | Backend only trusts assertions over authenticated internal channel. |
| 45 | Internet caller sends `X-Verified-Tenant=B`. | Gateway strips it; never overrides trusted context. |
| 46 | Backend called directly bypassing gateway. | Service auth/mTLS/network policy blocks bypass. |
| 47 | Custom domain A mis-mapped to tenant B. | Mapping/cert/authority test rejects; no routing to B's business logic. |
| 48 | Caller-supplied `X-Forwarded-Host`. | Must not determine trusted tenant. |
| 49 | Duplicate `X-Key-Id`/`X-Nonce` headers. | Reject before coalescing. |
| 50 | Bad HMAC with fresh nonce. | Do not claim nonce before signature check. |
| 51 | Stale timestamp with valid tag. | Reject freshness. |
| 52 | Modified timestamp/nonce with original tag. | HMAC mismatch. |
| 53 | Nonce store outage. | Fail closed, do not execute business logic. |
| 54 | Two pods using per-process replay maps. | Cross-node replay test catches double acceptance. |
| 55 | Multi-region eventual replay replication. | Strong claim/routing or fail closed, no double acceptance. |
| 56 | Replay key includes only requested tenant/nonce. | Test catches caller-controlled namespace. |
| 57 | POST A retried with new nonce, same idem key/body. | Return original business outcome, do not create P2. |
| 58 | POST A retried with different amount, same idem key. | Fingerprint conflict. |
| 59 | POST B with same idem key as A. | B must not read A's cached outcome. |
| 60 | Idempotency cache lookup before HMAC/authorization. | Security test fails; data leak risk. |
| 61 | Idempotency DB unavailable. | Fail closed, no uncontrolled side effects. |
| 62 | Credential registry unavailable. | Fail closed; do not accept seemingly valid key IDs. |
| 63 | Secret manager returns secret not matching key ID. | Reject; do not try another tenant's secret. |
| 64 | Gateway rate-limits by raw tenant B before authn. | Test catches cross-tenant quota exhaustion. |
| 65 | Rate-limit after authn by verified tenant A. | Accurately accounts quota to authenticated tenant/principal. |
| 66 | Logging claimed tenant as verified tenant. | Audit test detects incorrect provenance. |
| 67 | Tenant A admin attempts to rotate/revoke B's credential. | Admin authorization denies. |
| 68 | Tenant B request has valid HMAC but lacks resource permission. | 403/404 per contract, no side effect. |
| 69 | Credential B keyId re-issued after PURGED in tenant A. | Tombstone/global uniqueness blocks reuse. |
| 70 | Proxy/body parser interprets bytes/JSON fields differently from verifier. | Reject ambiguity, do not execute differently from signed intent. |

### Assertions to Measure Beyond HTTP Status Codes

- Every successful request creates a **VerifiedTenantContext** from a trusted credential/principal, not from raw headers.
- A cross-tenant request **validly signed** with key A still cannot operate on B without a grant.
- No reads or writes to tenant B's data occur in the database/service when A's request is denied.
- Duplicate fields differing in case are rejected before the parser/framework drops occurrences.
- An unused nonce in credential A does not cause a false replay in credential B; however, a claimed nonce in A is never accepted a second time on another node.
- The signature always protects the target tenant and method/URI/header/body components per contract.
- Key rotation for the same principal/tenant does not reset idempotency.
- Any store/credential/authorization failure produces no business effect and leaks no cached response.
- Context across async/thread-local/connection pools never retains a previous tenant.
- No trusted tenant headers may pass from the Internet to the backend without channel authentication.

## 19. Runbook for Deploying Tenant Authentication on an API Gateway

### Phase A — Finalize Design

1. Choose one primary tenant selector (path/authority/credential), or explicitly define consistency rules if multiple are used.
2. Lock down canonical `tenantId` (opaque stable ID/strict slug), case policy, URL normalization, and duplicate handling.
3. Choose per-tenant credentials or multi-tenant partner credentials with explicit grants.
4. Put the tenant selector/target resource into HMAC signed components.
5. Choose globally unique `keyId` and immutable credential identity; `secretRef` must never come from raw client input.
6. Separate authentication, replay, authorization, idempotency, and business routing.
7. Design error masking so callers cannot enumerate tenants/resources.
8. Choose consistency models for credential revocation, grant updates, and multi-region nonce claims.

### Phase B — Provisioning and Integration

1. Generate per-tenant shared secrets via CSPRNG and provision over a trusted channel.
2. Store secrets in Vault/secret manager with least-privilege ACLs and auditing.
3. Register `keyId → principal/tenant/status/secretRef` in the trusted registry.
4. Client SDK signs frozen method/authority/path/query/headers/body; fresh nonce per attempt.
5. Gateway rejects duplicate headers and preserves verified target/identity.
6. Backend uses `VerifiedTenantContext`, verifies resource ownership, and queries with tenant predicates/RLS.
7. Idempotency store uses a composite key including the verified tenant; record retention matches business SLA.

### Phase C — Testing and Cutover

1. Golden HMAC vectors for tenants A and B, comparing byte-level canonical requests across client/gateway/service.
2. Test validly signing B with secret A: **HMAC passes for key A, yet tenant authorization must deny**.
3. Test header/path disagreement, duplicate headers, and alternate Unicode/path encodings.
4. Test HTTP/1.1/HTTP/2, proxy rewrites, custom-domain mappings, and redirects.
5. Test concurrent nonce claims across multiple pods and multi-region failures.
6. Test DB row ownership, RLS, connection pooling, and async context propagation.
7. Test rotation/revocation of A without impacting B, and POST A retries across `k1→k2` without duplicates.
8. Alert on spikes in tenant mismatches or services receiving requests without context.

### Phase D — Operations

- Audit credential grants/rotations/revokes by tenant and principal.
- Review custom domain mappings, tenant reassignments, and service-to-service identities.
- Monitor cross-tenant denials, missing tenant contexts, DB policy bypasses, and key lookup failures.
- During an incident in tenant A, contain blast radius by revoking A rather than opening access to B as a workaround.
- Never disable HMAC/body signatures/replay checks to fix proxy mismatches; fix the trust boundary instead.

## 20. Common Anti-Patterns

| Anti-Pattern | Risk | Alternative |
| --- | --- | --- |
| "If the signature is valid, any tenant is allowed." | Credential A can sign target B. | Tenant authorization by credential/principal/action/resource. |
| `X-Tenant-Id` header becomes `TenantContext` directly. | Cross-tenant spoofing/SQL routing. | Create verified tenant context only after HMAC + authz. |
| Signing the body without signing path/header tenant. | Attacker/proxy alters target while tag stays valid. | Sign method, authority, target, tenant header, and body per contract. |
| Selecting secret via raw tenant header + key ID. | Tenant-controlled secret lookup, key collisions. | Globally unique key ID and trusted registry. |
| Two clients using the same global key ID. | Principal confusion/cache collision. | Unique credential selector or trusted composite scope. |
| Letting key A fall back to trying key B when signature fails. | Credential confusion/downgrade. | Strictly one key ID → exactly one secret. |
| Using Unicode display name as tenant security ID. | Normalization/homoglyph mismatch. | Opaque stable tenant ID and strict grammar. |
| Gateway verifies A while backend routes by header B. | Split-trust and confused deputy. | Authenticated internal assertion; single source of truth. |
| Connection pool retaining stale tenant schema. | Cross-request data leak. | Transaction-scoped context + cleanup + tests. |
| Treating RLS as sole authn/authz. | Misconfiguration/SQL injection/session control issues. | HMAC, grants, tenant-scoped queries, and RLS defense in depth. |
| Replay key using only a global nonce. | False collisions across independent credentials. | Namespace by stable credential ID. |
| Replay key using only an unsigned tenant. | Caller picks namespace to bypass checks. | Key by authenticated credential identity. |
| Global idempotency record keyed solely by key string. | Cross-tenant collisions/leaks. | Scope by `principal + verified tenant + operation + key`. |
| Key rotation wiping idempotency history. | POST retries can create duplicate payments. | Stable principal/tenant business intent. |
| Rate-limiting by raw `X-Tenant-Id` before authentication. | Tenant A can exhaust B's quota. | Unauthenticated buckets before, verified tenant buckets after. |
| Passing trusted principal headers from Internet through gateway. | Backend authentication bypass. | Strip/overwrite; internal mTLS/service assertion. |
| Logs recording claimed tenant as verified tenant. | False audit identity, hard to investigate. | Record clear provenance and log verified context only after authn. |
| Turning off tenant authz because "we already use Vault/HMAC." | Vault protects secrets, not resource authorization. | Separate each defense layer. |

## 21. Practice Exercises

### Exercise A — Threat Model for Two Merchants

With A and B having separate secrets, map out `keyId → credential → principal → tenant` and `request target → resource owner`. Have client A self-sign a request reading an order belonging to B.

**Completion criteria:** HMAC may validate, yet tenant authorization denies; no business query leaks B's data.

### Exercise B — Designing Canonical Tenant Binding

Define a signing contract for:

```http
POST /v1/tenants/merchant-a/payments?orderId=42
X-Tenant-Id: merchant-a
X-Key-Id: merchant-a-k1
```

Specify byte-level canonical input, duplicate header rules, percent-encoding, Unicode slugs, timestamp/nonce, and body digest. Cross-check golden fixtures in Java against an independent signer.

**Completion criteria:** Modifying any target tenant component without re-signing causes an HMAC mismatch; signed path/header disagreement is rejected.

### Exercise C — Multi-Tenant Partner Authorization

Design principal P with permissions `A:payments.write` and `B:payments.read`, but not `B:payments.write`. One credential may serve multiple tenants per policy.

**Completion criteria:** The tenant remains signed; action/grants/resource owner are checked after HMAC; P cannot create payments in B.

### Exercise D — Cross-Tenant Replay and Idempotency

Send two requests from A and B with the same nonce text but different credential IDs. Then retry A's POST with a new key during rotation, keeping the same `Idempotency-Key` and business intent.

**Completion criteria:** No false replay across credentials; same credential+nonce is rejected; A's retry does not create a second payment; B cannot read A's cached outcome.

### Exercise E — Gateway Tenant Context

Have the gateway verify HMAC and rewrite `/v1/tenants/A` to internal route `/payments`. Design an internal assertion containing verified principal/tenant/operation via mTLS or a signed internal token, defending against client spoofing.

**Completion criteria:** Backend rejects/ignores raw `X-Verified-Tenant` from the Internet and enforces permissions on the verified context and resource ownership.

### Exercise F — Database Isolation

On a shared-table PostgreSQL database, write tenant predicates/RLS with a transaction-scoped tenant setting. Simulate connection pooling across request A then B, and a SQL query missing its tenant predicate.

**Completion criteria:** No `A↔B` leak; database role and `SET LOCAL` are verified; application authorization does not rely solely on RLS.

### Exercise G — Credential Compromise and Rotation

`K_A1` is compromised and must be revoked while B continues operating. Provision `K_A2` with a new secret and attempt to retry a payment already committed under `A1`.

**Completion criteria:** `A1` cannot authenticate after revocation, B is not mistakenly revoked, `A2` has the right tenant binding, idempotency is preserved, and no bypass exists through gateways/caches.

## 22. Self-Check Questions

**Question 1.** Does an HMAC-signed tenant ID prove the caller is authorized for that tenant?

*Answer:* No. It proves the key holder signed that tenant value. Authorization still depends on credential binding, principal grants, action, and resource owner.

**Question 2.** Why should `X-Tenant-Id` not be used as the tenant context immediately upon receiving an HTTP request?

*Answer:* The caller controls the header and can spoof another tenant. You must verify HMAC, target tenant, and authorization before constructing a verified context.

**Question 3.** Is a Key ID a shared secret?

*Answer:* No. It only selects the credential record; possession of the secret is proven via HMAC and credential state.

**Question 4.** What are the advantages of one shared key per tenant?

*Answer:* Smaller blast radius, independent per-tenant secret rotation/revocation/auditing, and clearer identity mapping; authorization is still required.

**Question 5.** Can a partner have a single principal across multiple tenants?

*Answer:* Yes. However, explicit grants per tenant/action/resource and a signing contract protecting the target tenant are required. Never infer blanket permissions from a shared HMAC credential.

**Question 6.** When client A signs a request for tenant B using `K_A`, can the HMAC be valid?

*Answer:* Yes, because client A owns `K_A`. The verifier must still evaluate tenant binding/grants and deny if A lacks permission on B.

**Question 7.** Why must the path tenant and `X-Tenant-Id` match if the contract requires both?

*Answer:* So the proxy, verifier, and business layer do not select two different tenants; signed disagreements must be rejected.

**Question 8.** What happens if the gateway alters `Host` or URI after client signing?

*Answer:* Signature mismatch if covered; verify at the right trust boundary or pass the original target over a protected channel. Never drop the signed URI just to make verification pass.

**Question 9.** Can one of two `X-Tenant-Id` fields differing only in case be chosen?

*Answer:* Not under a single-field contract; header names are case-insensitive, and duplicates must be rejected before the framework merges them.

**Question 10.** Why is a globally unique registry key ID useful?

*Answer:* One selector points to one credential, avoiding secret/principal confusion and eliminating reliance on untrusted tenant input to locate keys.

**Question 11.** Should a secret be fetched by building `kv/data/` + raw tenant/key ID from the caller?

*Answer:* No. Look up a fixed `secretRef` from a trusted registry and enforce least-privilege Vault ACLs.

**Question 12.** Should the replay key use `(tenantHeader, nonce)` or `(credentialIdentity, nonce)`?

*Answer:* Usually the stable credential identity after authentication. Caller-supplied tenant headers must not choose the replay namespace; one-time nonce policy applies per credential.

**Question 13.** Why is the same nonce text across A and B not necessarily a replay?

*Answer:* Nonces are one-time within a **credential's own** namespace. Two independent credentials can generate colliding strings without replaying the same signed attempt.

**Question 14.** Should the idempotency store be keyed solely by `Idempotency-Key`?

*Answer:* Not in a multi-tenant API; different tenants can use the same key string. Scope by principal, verified tenant, operation, and idempotency key, along with a fingerprint.

**Question 15.** When rotating `A-k1→A-k2`, should old idempotency records be deleted?

*Answer:* No. The same principal/tenant/business intent must return the committed outcome even when the signing credential changes.

**Question 16.** Why does RLS not replace HMAC and authorization?

*Answer:* RLS is a data barrier; it does not prove credential possession and does not decide all action/resource grants; misconfigured session roles or SQL injection can also break isolation.

**Question 17.** If a tenant B request has a valid HMAC but the order belongs to tenant A, should it be processed?

*Answer:* Not under an isolation policy. Business logic must verify resource ownership in a trusted data source before reads, writes, or side effects.

**Question 18.** When the shared nonce store is unavailable, should each pod fall back to a local map?

*Answer:* No, not in a multi-instance system requiring cluster-wide anti-replay. It must fail closed or use an equivalent shared atomic authority.

**Question 19.** Can the gateway pass the verified tenant to the backend via a raw header?

*Answer:* Only if the gateway strips caller-sent headers, the internal channel is authenticated/protected, the backend blocks bypasses, and additional authorization checks run. A header named like a trusted header is not inherently trustworthy.

**Question 20.** If one tenant leaks a key, must all other customers be revoked?

*Answer:* Not by default. With per-tenant credentials, revoke the affected key and investigate blast radius; other tenants remain active unless evidence shows shared exposure/configuration.

**Question 21.** Why is rate limiting by raw tenant header before HMAC risky?

*Answer:* Caller A can supply B's name to exhaust B's quota. Apply anonymous/IP controls before authentication, and verified tenant quotas after authentication.

**Question 22.** Is valid authentication enough to delete another tenant's credential?

*Answer:* No. Admin operations require dedicated authentication and authorization scoped by tenant/credential, with proper approvals and auditing.

---

## References

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): foundation of HMAC and shared secrets; does not define tenant authorization.
- [RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): test vectors validating HMAC-SHA256 implementations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, header semantics, authentication, and authorization.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): header names, `:authority` pseudo-headers, and HTTP request mapping.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): authority/path/query/percent-encoding.
- [RFC 4648 — Base16, Base32, Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL and canonical encoding.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard HTTP signing with covered components, **distinct from** the custom `TENANT-HMAC-V1` in this lesson.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny-by-default, authorization per resource/action.
- [OWASP — API Security Top 10 (Broken Object Level Authorization)](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): risk of accessing resource IDs not belonging to the tenant.
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies): restricting secret lookups by workload/tenant.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): RLS defense in depth using verified tenant context.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic idempotency reservation/unique constraints.
- [Oracle Java SE 17 — `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HmacSHA256 over raw secret bytes.
- [Oracle Java SE 17 — `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 body hash and raw-byte tag comparison.
- [Oracle Java SE 17 — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic nonce claim in a **single-JVM** demo, not a replacement for a distributed store.
- [Oracle Java SE 17 — `Clock`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): testing signed timestamp freshness against a fixed UTC clock.

**Key Takeaway:** **A tenant in authentication is not a header string for the caller to pick permissions.** Map the key ID to a **trusted credential/principal**, bind the requested tenant with **signed method/authority/path/query/tenant header/body**, verify credential bindings or grants by action and **resource owner**, and only then construct a **VerifiedTenantContext** for the backend. Scope replay namespaces by **stable credential identity**, and idempotency by **principal + verified tenant + operation + business key**, never by raw tenant headers or standalone keyId. Key rotation/revocation, gateway rewrites, caching, and database isolation must all preserve the trust boundary. **HMAC proves secret possession; tenant binding and authorization determine the permitted scope** — missing any layer can cause cross-tenant data leakage.
