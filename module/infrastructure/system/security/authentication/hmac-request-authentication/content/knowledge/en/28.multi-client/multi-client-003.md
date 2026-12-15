# Per-Client Key ID

## 1. Why does a multi-client system need per-client Key IDs?

In **HMAC HTTP request authentication with a shared secret**, the client and verifier both hold a secret to sign/verify the bytes of a **canonical request**: HTTP method, URI, selected headers, and body or body digest. When a system serves **multiple independent clients**, the security question is not just “is the HMAC valid?”, but **“which exact client and which exact secret version does this signature belong to?”**.

Suppose an API accepts two independent merchants:

```text
Client merchant-42                 API gateway + HMAC verifier
  secret A42       -- signed request -->
                                  look up exact credential of merchant-42
Client merchant-73                 verify signature + freshness + nonce
  secret B73       -- signed request --> verified principal + authorization
```

If both sign with a **global shared secret** and the server relies solely on a caller-asserted `X-Client-Id` header, anyone knowing the shared secret can sign requests using **someone else's client ID**. If the system stores keys solely by `keyId` when that key ID is only unique per client, the server can **look up the wrong owner's secret**, causing cross-tenant authentication or erratic failures.

**Per-client Key ID** means each client has an **independent set of credentials and secrets**, identified within a clear namespace. A Key ID can be a local name inside each client—e.g., both having `key-2026-b`—or a **system-wide unique** ID string. Regardless of the model chosen, the verifier must map **one request to one exact credential record with a declared owner**, never guessing identity from a self-asserted ID or trying all keys.

This lesson belongs to the **Multi-client** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, focusing on HMAC HTTP authentication and canonical method/URI/headers/body, replay protection with timestamps/nonces, key rotation, gateways/proxies, and distinguishing **authentication** from **authorization**. Accordingly, examples examine tenant isolation, rotation, store consistency, and business authorization—not just how to name a field.

After this lesson, you can:

- Distinguish **client ID, key ID, key version, raw secret, and verified principal**.
- Choose an `(environment, clientId, keyId)` namespace or global opaque key ID, with appropriate unique constraints.
- Design provisioning for **independent secrets** and multiple active key versions per client.
- Include **ClientId and KeyId in canonical HMAC input** and validate ownership before producing a verified principal.
- Prevent key confusion, cross-tenant credential lookup, duplicated headers, and raw secret reuse.
- Scope the nonce/replay store and idempotency **by verified principal**, not by key ID.
- Test in Java 17 with three golden HMAC vectors and scenarios sharing the same local KeyId across different clients.
- Operate across gateways/HTTP/2/3, multiple replicas, and a secret manager without leaking credentials or bypassing authorization.

**Core invariant:** a valid signature can only produce a principal **bound to the owner of the server-verified credential**. There must be no path for `merchant-42`'s key to become `merchant-73`'s authority merely by editing headers.

## 2. Do not confuse Key ID with Client ID or secret

### 2.1. Five distinct concepts

| Component | Example | Function | Considered secret? |
| --- | --- | --- | --- |
| **Client ID** | `merchant-42` | Identifies the application/tenant calling the API | Not by default; control enumeration |
| **Key ID** | `key-2026-b` | Selects a credential version within the client or global namespace | Not a secret |
| **Raw HMAC secret** | 32 random bytes | Generates and verifies HMAC-SHA256 tags | **Must be secret** |
| **Credential record** | owner, status, policy, secret reference | Links secret to client, environment, version, and usage permissions | Record contains sensitive data |
| **Verified principal** | `merchant-42` after MAC/freshness | Authenticated identity used for authorization | Output of trusted verifier, not self-asserted input |

Example:

```text
environment: prod
clientId: merchant-42
keyId: key-2026-b
ownerClientId: merchant-42
algorithm: HmacSHA256
status: ACTIVE
secretRef: secret-manager/prod/merchant-42/key-2026-b
scope: orders:create
```

`secretRef` is a **reference to the secret manager**, not the raw secret. A secret record may also carry `notBefore`, `expiresAt`, allowed versions, quotas, and audit metadata. Conversely, `KeyId` does not inherently carry `orders:create`; effective permissions must come from trusted policy at processing time.

### 2.2. Key ID is not an authenticated identity

Before verification, a client might send:

```http
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Signature: <43-char-Base64url-HMAC>
```

Both `X-Client-Id` and `X-Key-Id` are **caller-asserted**. The verifier uses them solely as **lookup selectors**, then checks secret/policy and canonical HMAC input. Specifically:

```text
Untrusted input:
  X-Client-Id = merchant-42
  X-Key-Id    = key-2026-b

Server-side lookup:
  (prod, merchant-42, key-2026-b)
      -> credential owner = merchant-42
      -> status ACTIVE, HmacSHA256, secret S42B

Verify MAC + timestamp + atomic nonce claim:
      -> VerifiedPrincipal("merchant-42")

Business authorization:
      -> Is merchant-42 permitted to create an order for this account?
```

**Never call** `Principal.fromHeader("X-Client-Id")` before the MAC matches. A valid client `merchant-42` also does not automatically gain access to `merchant-73`'s invoices/orders; authentication and authorization are two independent steps.

### 2.3. Rotation creates a new Key ID, not a new client

One client may simultaneously hold:

```text
prod / merchant-42 / key-2026-a -> secret A (VERIFY_ONLY)
prod / merchant-42 / key-2026-b -> secret B (ACTIVE)

verified principal = merchant-42 in both cases
```

The Key ID changes with the credential version, yet the **principal remains that same client**. That is why Key ID is excluded from the scope of the authorization principal, nonce replay, or idempotency just to distinguish two signing instances when policy requires continuity across rotation.

## 3. Two sound ways to organize Key IDs in multi-client

### 3.1. Option A: Key ID unique within each client (composite namespace)

A common design:

```text
Credential identity = (environment, clientId, keyId)

prod / merchant-42 / key-2026-b --> secret S42B
prod / merchant-73 / key-2026-b --> secret S73B
prod / merchant-42 / key-2026-c --> secret S42C
```

Here the string `key-2026-b` appears **twice validly** because it is unique only **within the owner**. The verifier **must query all 3 fields**, never `findByKeyId("key-2026-b")` and take the first record.

Pros:

- Enables human-friendly per-client Key IDs such as `v2`, `current`, `key-2026-b`.
- Naturally supports scoping keys by environment/tenant.
- Keeps local credential inventories and key rotation timelines simple.
- Storage unique constraint is straightforward on the composite key.

Cons:

- A single `KeyId` header is **not enough** for a global lookup without client/context.
- Logs, caches, metrics, and audits must always carry the namespace; an intermediary storing only `keyId` causes collisions.
- Queries, serialization, cache keys, and secret paths must be **consistent** with the composite key.

### 3.2. Option B: Global opaque Key ID

Another option:

```text
globallyUniqueKeyId -> credentialRecord

kid_q2h8m_9x7... -> {owner=merchant-42, secret S42B, env=prod}
kid_r3k1n_4a2... -> {owner=merchant-73, secret S73B, env=prod}
```

Here the Key ID is issued **uniquely system-wide**, allowing direct lookup of the record, then reading the **trusted owner from the record** and cross-checking the signed client ID (if the contract includes client ID). Random opaque IDs/UUIDs may be used, though **Key ID entropy does not replace HMAC secret entropy**.

Pros:

- Lookup/caching by a single Key ID can be simpler.
- Avoids local-naming collisions across tenants.
- Can reduce reliance on claimed client ID during initial lookup.

Cons:

- Requires a global unique constraint and ID-issuance process; IDs must never be reused for new secrets.
- Exposed Key IDs can still aid enumeration/traffic correlation; do not treat them as secret tokens.
- Even when globally unique, **owner/environment/status must still be validated**; never assume `KeyId` alone is the principal.

### 3.3. Which option to choose?

| Criterion | Composite `(env,clientId,keyId)` | Global unique Key ID |
| --- | --- | --- |
| Same Key ID across clients | Valid | Invalid |
| Credential lookup | Full 3-field namespace | Global ID + check owner/environment |
| Preventing cross-tenant leakage | Exact tuple and owner binding | Record owner binding and signed client check |
| Rotation within one client | New Key ID under same owner | New global ID pointing to same owner |
| Cache key | Must be composite | Can be global ID, still check policy |
| User-friendly IDs | High | Typically opaque |
| Migration | Local-to-global requires mapping/cutover | Global-to-local requires explicit namespace |

**This lab chooses Option A** to illustrate the subtlest failure mode: **two clients sharing the exact same Key ID string yet requiring different secrets**. This does not mean every API must allow duplicate Key IDs; if a product declares global uniqueness, enforce Option B strictly.

### 3.4. Do not pick namespaces from data easily forged past a trust boundary

If a gateway verifies HMAC yet the backend receives only an `X-Key-Id` header without a verified client, the backend may look up the wrong key or let callers overwrite principal info. Pass the verified identity via a trusted security context (e.g., an authenticated service-to-service channel), rather than letting clients put identity into forwarded headers and trusting them blindly.

## 4. Threat model of per-client Key IDs

### 4.1. Typical failure modes

| Threat / bug | Example | Potential consequence |
| --- | --- | --- |
| **Global shared secret** | Two merchants issued the same raw secret | Client A can sign requests claiming client B if the verifier mis-trusts claims |
| **Lookup by local Key ID alone** | `findByKeyId("key-2026-b")` | Picks wrong secret/owner or produces nondeterministic results |
| **Tenant-less cache key** | `cache["key-2026-b"]` | One tenant's credential overwrites another's |
| **ClientId omitted from signed input** | ClientId used for routing but unsigned | Tampering/identity binding confusion |
| **KeyId omitted from signed input** | Key ID used for lookup but outside MAC | Key-version confusion |
| **Owner mapping unchecked** | Key record for merchant-42 yields principal merchant-73 | Cross-tenant identity spoofing |
| **Raw secret copied during onboarding** | New client B reuses A's secret | Shared blast radius and authentication confusion |
| **Duplicate signed headers** | Two `X-Client-Id`/`X-Key-Id` differing in case | Gateway/backend parser disagreement |
| **Proxy alters value casing** | `merchant-42` → `Merchant-42` | Wrong lookup or MAC mismatch |
| **Key rotation reuses same ID** | Overwrite A with secret B under one ID | Cache inconsistency, ambiguous audit trail |
| **Stale cache on key revocation** | Edge keeps ACTIVE after revocation | Compromised client/key continues operating |
| **Replay namespace keyed by KeyId** | Same client rotates key and reuses nonce | Anti-replay resets across rotation |
| **Idempotency scope keyed by KeyId** | Retrying an order with a new key | Duplicate side effect after lost response |
| **Secrets in logs** | HMAC key printed in startup config | Anyone reading logs can sign requests |
| **Business authz trusts ClientId header** | Caller asserts another merchant | Cross-tenant resource access |

### 4.2. Blast radius analysis

When `N` clients share a single secret S, compromising S can affect **all clients the server authenticates with S**, depending on contract and authorization. With an **independent secret** per client, compromising client A should limit HMAC forgery capability to owner A, **provided** the verifier enforces ownership binding and proper authorization.

```text
Shared S:    merchant-42 ----\
                              > same key -> large blast radius
             merchant-73 ----/

Isolated:    merchant-42 -> S42 -> principal merchant-42
             merchant-73 -> S73 -> principal merchant-73
```

This **reduces blast radius**; it does not guarantee client A cannot attack B via other vectors. Authorization bugs, shared admin accounts, SSRF, or credential store compromise can still enable cross-tenant attacks. Defense in depth is required.

### 4.3. Why secrets must be independent, not just different IDs

A team might provision:

```text
merchant-42 / key-2026-b -> rawSecret = "same-shared-key"
merchant-73 / key-2026-b -> rawSecret = "same-shared-key"
```

Even with proper namespacing, `merchant-42` knows `merchant-73`'s raw secret. Even if ClientId/KeyId are HMAC-signed, a party holding secret S can **compute a fresh HMAC** for a message asserting client B, because it knows S. **Signing ClientId does not fix issuing the same secret to two owners.**

Provision **32 independent raw random bytes** via a CSPRNG (256-bit in this lab) through a protected secret manager/provisioning flow. Never derive from a predictable client ID, use weak passwords, reuse one environment variable across tenants, or copy secrets between prod and staging.

## 5. Data model and integrity constraints

### 5.1. Suggested schema with composite key

```sql
-- Conceptual SQL; adapt to your actual DB engine.
CREATE TABLE client_credentials (
    environment        VARCHAR(32)  NOT NULL,
    client_id          VARCHAR(128) NOT NULL,
    key_id             VARCHAR(128) NOT NULL,
    owner_client_id    VARCHAR(128) NOT NULL,
    secret_ref         VARCHAR(512) NOT NULL,
    algorithm          VARCHAR(32)  NOT NULL,
    status             VARCHAR(20)  NOT NULL,
    not_before_epoch   BIGINT       NOT NULL,
    expires_at_epoch   BIGINT       NOT NULL,
    credential_version BIGINT       NOT NULL,
    PRIMARY KEY (environment, client_id, key_id),
    CHECK (expires_at_epoch > not_before_epoch),
    CHECK (credential_version > 0),
    CHECK (owner_client_id = client_id)
);
```

These constraints guard against bad writes; production must also enforce write permissions, secret-material uniqueness, valid key states/protocol versions, transaction isolation, and auditing. If business rules have distinct principal types, `owner_client_id = client_id` can become an owner FK + verified mapping, while never allowing a record to point to an unchecked owner.

A companion table manages clients:

```sql
CREATE TABLE api_clients (
    environment VARCHAR(32) NOT NULL,
    client_id   VARCHAR(128) NOT NULL,
    status      VARCHAR(20) NOT NULL,
    PRIMARY KEY (environment, client_id)
);
```

Credentials should have an appropriate foreign key to the client if the DB supports it. Use unique indexes on `(environment, client_id, key_id)` and manage `ACTIVE`/`VERIFY_ONLY` per credential; **never** allow only one active key ID across the whole environment in a way that disrupts other clients.

### 5.2. Right and wrong queries

```sql
-- WRONG if Key ID is only unique per client:
SELECT * FROM client_credentials
WHERE key_id = :key_id;

-- RIGHT with composite namespace:
SELECT * FROM client_credentials
WHERE environment = :environment
  AND client_id = :claimed_client_id
  AND key_id = :claimed_key_id;
```

Even after the query, **do not yet return a principal**. Verify `owner_client_id`, active status, algorithm, not-before/expiry, secret, and HMAC, followed by timestamp/nonce.

Even with global key IDs, the proper query still enforces `environment`/owner policy. Never use `SELECT ... LIMIT 1` to hide bad duplicate rows, and never try multiple records if key IDs collide outside the contract.

### 5.3. Key IDs and secret references must not be arbitrarily reused

When a client rotates its secret:

```text
merchant-42/key-2026-b -> secret B42, state VERIFY_ONLY
merchant-42/key-2026-c -> secret C42, state ACTIVE
```

Do not overwrite raw key B42 with C42 under the same ID. If stale caches/verifiers still hold B42, requests will verify inconsistently across nodes. **Immutable KeyId per material version** keeps auditing, controlled rollback, and revocation unambiguous.

Do not use `key-2026-b` as a path segment without validation/escaping per the storage contract. Key IDs need an ASCII grammar and length limits; all filesystem/secret-manager paths must prevent traversal and never construct queries from unvalidated strings.

### 5.4. Cache key and config isolation

```text
Wrong:  credentialCache[keyId]
Right:  credentialCache[(environment, clientId, keyId, credentialGeneration)]
```

With a global key ID, the cache may index by the global ID while still validating environment/owner and enforcing status. Invalidations on revocation/rotation must reach all replicas. Prevent client A from filling the cache with B's IDs or extracting B's secret metadata via error messages.

**Key IDs are not secrets**, yet that does not justify exposing a public `GET /credentials/{keyId}` endpoint leaking other tenants' owners, statuses, or secret refs. Prevent enumeration with rate limits, generic auth errors, and properly authorized admin APIs.

## 6. Per-client Key ID issuance lifecycle and multi-client management

### 6.1. Credential onboarding respecting tenant boundaries

An issuance workflow for a new client needs authenticated, audited steps:

1. **Authenticate client administrator**: the control plane knows who is authorized to create keys for `merchant-42`. Never accept an admin request's `X-Client-Id` and issue a key without checking authorization.
2. **Select environment and owner**: `prod/merchant-42` is distinct from `staging/merchant-42`. Never share raw secrets between environments merely because the client ID matches.
3. **Generate a new local Key ID** (or global opaque key ID under that strategy) and enforce uniqueness. Never reuse a Key ID for different secret material.
4. **Generate an independent raw secret** using `SecureRandom` or Secret Manager/KMS per policy—e.g., a 256-bit HMAC-SHA256 key. Avoid timestamps/PINs/passwords as randomness sources.
5. **Store the secret in a protected store** and record only `secretRef`/version/owner/policy in the credential catalog; establish encryption-at-rest, IAM, auditing, and backups.
6. **Distribute the secret to the client** over an authenticated, least-privilege provisioning channel; avoid debug logs, plain email, Git, shared chat, and arbitrary re-display.
7. **Define states and validity bounds** such as `PREPARED`, `ACTIVE`, `VERIFY_ONLY`, `REVOKED`, `notBefore`, and `expiresAt`.
8. **Canary with an HMAC request**: the client signs with the exact KeyId/ClientId, the verifier confirms the right principal, nonce/idempotency/authorization pass, while another tenant's key fails.
9. **Record audit and inventory**: creator, key ID, owner, environment, source credential version, secret distribution status, and rotation deadline. Never log the raw secret.

```mermaid
flowchart TD
    A["Authorized tenant admin merchant-42"] --> B["Credential provisioning service"]
    B --> C["Validate tenant/env/roles"]
    C --> D["Generate unique KeyId in tenant namespace"]
    D --> E["Generate independent HMAC secret using CSPRNG"]
    E --> F["Store protected secret and immutable owner mapping"]
    F --> G["Controlled one-time provisioning to merchant-42"]
    G --> H["Canary signed HMAC request"]
    H --> I["VerifiedPrincipal merchant-42"]
    I --> J["Audit, activation and rotation policy"]
```

**Never treat creating a new key as automatically changing permissions.** Before enabling a credential, the server must determine which APIs and resources the client is currently permitted to access. If the account is disabled, a new secret does not re-enable access.

### 6.2. Multiple key versions for one client

```text
prod / merchant-42:
  key-2026-a  status=VERIFY_ONLY  expiresAt=deadline
  key-2026-b  status=ACTIVE       preferredForSigning=true
  key-2026-c  status=PREPARED     notBefore=next rollout

prod / merchant-73:
  key-2026-b  status=ACTIVE       independent secret
```

This satisfies two seemingly conflicting needs:

- **One client needs to rotate keys without losing identity**: the old key stays valid during a deadline-bounded overlap for gradual SDK rollout.
- **Two clients must never share the same secret**: despite sharing the local string `key-2026-b`, each record has its own owner and secret.

Do not swap `rawSecret` in an existing record under the same `keyId` during rotation. Clients and gateways may cache stale data, causing inconsistent verification across nodes. Key IDs should be **immutable per secret material version**.

### 6.3. Per-client rotation, revocation, and emergency response

Suppose `merchant-42/key-2026-b`'s secret leaks:

- Revoke only the affected credential of `merchant-42` and issue a new version; **do not** break `merchant-73/key-2026-b` despite the matching key ID string.
- Verify status/revocation propagation across all gateways and regions; do not serve old keys from cache.
- Review business operations signed by the compromised key, not just whether HMAC passed.
- Ensure the new key is independent and the provisioning environment is clean; if the leak vector remains open, the new key will leak too.
- Retain forensic/audit backups per policy, without automatically reactivating revoked keys during disaster recovery.

**During a key-compromise incident**, do not leave the exposed secret in `VERIFY_ONLY` for long merely for a smooth migration; `VERIFY_ONLY` **still permits** valid HMACs with the old secret during overlap. Prioritize containment/revocation based on severity.

### 6.4. Thinking about multi-client quotas and permissions

A tenant may hold multiple keys, yet quotas/rate limits generally belong on the **verified principal** (and operation), not just the key ID. Splitting quotas by key ID lets a client mint more keys to bypass limits. Nor should the claimed ClientId serve as the sole rate-limiter key before MAC verification, since an attacker can spoof it to DoS another tenant; pre-authn abuse controls should use threat-appropriate signals/quotas, while post-authn policies use the verified principal.

## 7. HMAC contract binding exact ClientId and KeyId

The lab contract named **`HTTP-HMAC-MULTICLIENT-V1`** illustrates **both IDs signed under HMAC**. It is an educational format, not an HTTP signature standard supported out of the box by gateways.

### 7.1. Sample HTTP request

```http
POST /v1/orders?source=mobile HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Timestamp: 1790000015
X-Nonce: QEFCQ0RFRkdISUpLTE1OTw
X-Idempotency-Key: order-903
X-Signature: k88G7GtqZC4YPpljSKQjHEt5klgV6Hz3hFfbpXRM-2M

{"orderId":"ord-903","amount":125000,"currency":"VND"}
```

**Version 1** signing rules:

1. Method `POST`, raw path `/v1/orders`, raw query `source=mobile`, and trusted external authority `api.example.test` are captured at the authentication boundary.
2. Enforce exact singleton headers `content-type`, `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce`, `x-idempotency-key`; `X-Signature` is also singleton, yet is an output **excluded from canonical input**.
3. **Catch duplicate header occurrences** case-insensitively at ingress before framework/proxy coalescing. Never pick first/last when two `X-Client-Id` or `X-Key-Id` headers exist.
4. Canonical HTTP field names are lowercase ASCII; header values `merchant-42` and `key-2026-b` are **case-sensitive**. Lab grammar for IDs is `[A-Za-z0-9._-]{1,64}`.
5. Fixed content type `application/json`. Body SHA-256 is computed over **exact signed UTF-8 bytes**, without re-serializing JSON. No trailing LF in the body fixture.
6. Timestamp is canonical decimal Unix epoch seconds. Nonce is 16 raw bytes unpadded Base64url (**22 chars**); signature is raw 32-byte HMAC-SHA256 unpadded Base64url (**43 chars**).
7. Key lookup uses `(environment, clientId, keyId)`; environment comes from server routing/config, never a self-asserted header. Looking up a record grants no rights until the MAC matches.
8. The canonical request has **12 lines**, UTF-8, joined by LF byte `0x0A` with **no trailing LF**; the first line is domain prefix `HTTP-HMAC-MULTICLIENT-V1`.
9. The server validates key owner/status/algorithm/not-before/expiry, HMAC tag by raw byte comparison, timestamp, and atomic nonce claim before returning a verified principal.
10. Business authorization checks account/resource/action separately, while idempotency uses verified principal/operation/key to protect side effects on retries.

### 7.2. Signed identifiers and trust boundaries

The two lines:

```text
x-client-id:merchant-42
x-key-id:key-2026-b
```

must appear in the canonical string. If an attacker changes `X-Client-Id` to `merchant-73` while keeping 42's HMAC tag, the server **cannot verify** it with 73's secret (unless the system mistakenly issued duplicate raw secrets, which is a provisioning bug), and 42's secret also signed a **different** canonical string.

Important point: **anyone holding secret A can still compute a new tag** for an arbitrary payload. Thus signed fields prevent **tampering by parties lacking the secret**, while client isolation requires independent raw secrets, owner mapping, and authorization.

### 7.3. Alternative Authorization header format

An API might carry selectors inside:

```http
Authorization: HMAC Version=1,ClientId=merchant-42,KeyId=key-2026-b,Signature=<tag>
```

instead of separate `X-Client-Id`, `X-Key-Id`, `X-Signature` headers. If choosing that approach, canonical input must use the **parsed/validated values** of `ClientId` and `KeyId`, with protocol/version MAC-bound, never signing the raw `Authorization` header containing the `Signature` output.

**Do not mix both conventions** on the same endpoint and accept whichever is present. During migration, enforce explicit protocol/versioning, duplicate/mismatch rejection, and matching parsers across gateway and backend. This lesson continues using `HTTP-HMAC-MULTICLIENT-V1`'s X-headers for byte-level testing.

### 7.4. Why simply adding KeyId to a header is not enough

A flawed implementation might do:

```text
secret = credentialStore.findByKeyId(xKeyId).secret
principal = xClientId
if HMAC(secret, method+path+body) == signature:
    allow request
```

Wrong in **three places**: lookup lacks tenant scope, principal comes from a claimed header, and ClientId/KeyId are unsigned. Even if the raw HMAC matches, the request can be attributed to the wrong owner.

Correct order:

```text
validate HTTP/parser/duplicate/length
  -> read environment from trusted routing
  -> parse claimed ClientId & KeyId
  -> lookup EXACT (env,ClientId,KeyId)
  -> check credential owner/status/algorithm/validity
  -> compute canonical HMAC including both identifiers
  -> constant-time raw tag comparison
  -> signed timestamp window
  -> atomic nonce claim by VERIFIED principal
  -> VerifiedPrincipal(owner)
  -> authorization and idempotency/business
```

**No branches** for `findAnyKeyIfMissing`, `tryAllKeys`, `trustClaimedClient`, or `returnCachedResponseBeforeAuth`.

## 8. Independent golden vectors: two clients sharing a local KeyId

### 8.1. Shared fixture data

For straightforward testing, all three fixtures share method, path, query, content type, timestamp, nonce, idempotency key, and exact body. What **differs** is client ID, key ID, and raw secret per credential.

```text
Method: POST
Raw path: /v1/orders
Raw query: source=mobile
External authority: api.example.test
Content-Type: application/json
Signed timestamp: 1790000015
Signed nonce Base64url: QEFCQ0RFRkdISUpLTE1OTw
Signed idempotency key: order-903

Exact JSON body:
{"orderId":"ord-903","amount":125000,"currency":"VND"}

Body UTF-8 bytes: 54
SHA-256(body) lowercase hex:
86c07293b5e5828fd51865e1c563a2d7c525d7451fdf2790c11081253974df6f

Nonce raw bytes hex (40..4f):
404142434445464748494a4b4c4d4e4f
```

**Fixed timestamp/nonce/keys are only for cryptographic test vectors.** In real HTTP traffic, each client must generate a fresh CSPRNG nonce and current clock timestamp; if the same verified client replays nonce N across two key versions, the shared replay store must reject the second request.

### 8.2. Canonical request for merchant-42/key-2026-b

```text
HTTP-HMAC-MULTICLIENT-V1
POST
/v1/orders
source=mobile
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-b
x-timestamp:1790000015
x-nonce:QEFCQ0RFRkdISUpLTE1OTw
x-idempotency-key:order-903
86c07293b5e5828fd51865e1c563a2d7c525d7451fdf2790c11081253974df6f
```

The canonical string has **12 lines, 302 UTF-8 bytes**, joined by LF with **no trailing LF**. Fixtures `merchant-73/key-2026-b` and `merchant-42/key-2026-c` change only the `x-client-id`/`x-key-id` line accordingly. All share the same 302-byte length because the fixture IDs have equal lengths.

### 8.3. Three credentials and public test secrets (testing only)

| Fixture | Scope `(env,clientId,keyId)` | Test secret bytes | HMAC-SHA256 raw tag hex | Unpadded Base64url |
| --- | --- | --- | --- | --- |
| **A** | `(test,merchant-42,key-2026-b)` | `00..1f` | `93cf06ec6b6a642e183e996348a4231c4b79925815e87cf78457dba5744cfb63` | `k88G7GtqZC4YPpljSKQjHEt5klgV6Hz3hFfbpXRM-2M` |
| **B** | `(test,merchant-73,key-2026-b)` | `20..3f` | `fdc3aba1aff0393d64b083d1255ce71e796f3c674d50cf20b5472276cb903d4b` | `_cOroa_wOT1ksIPRJVznHnlvPGdNUM8gtUcidsuQPUs` |
| **C** | `(test,merchant-42,key-2026-c)` | `50..6f` | `6bc4feeb01c87ccb2e07c5318342920101f4e0bcb0883b2f547fd0bb2f2ab578` | `a8T-6wHIfMsuB8Uxg0KSAQH04LywiDsvVH_Quy8qtXg` |

Full public test keys in hexadecimal:

```text
A: 000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f
B: 202122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f
C: 505152535455565758595a5b5c5d5e5f606162636465666768696a6b6c6d6e6f
```

These values are computed **independently** from SHA-256/HMAC-SHA256. They catch a bug that `sign() == verify()` within the same implementation can miss: both sides forgetting to sign ClientId or both using the same buggy key lookup.

### 8.4. Reading the vectors from a multi-client perspective

- **A and B** share `KeyId=key-2026-b`, body, timestamp, and nonce, yet have different secrets and client IDs. Each must map to the credential of the **right owner**; differing tags are expected.
- **A and C** belong to the **same verified principal `merchant-42`** with different key IDs/secrets: this demonstrates key rotation for one client.
- **B must not authenticate with A's secret**, nor may A become principal B by altering claimed ClientId.
- **C cannot reuse A's nonce** inside `merchant-42`'s shared replay namespace. Cryptographic golden vectors are verified **before the nonce claim step** or with separate replay stores when testing each MAC independently.
- **A and B may share the same nonce bytes N** in two distinct verified principal namespaces under the illustrative policy; that does not violate “once per client”, yet real clients must still generate independent nonces.

With the fixtures, `Clock.fixed` at epoch `1790000000` can verify timestamp `1790000015` (+15 seconds) inside a 30-second future window. **Do not send this fixed timestamp in live traffic today**; it is strictly for deterministic tests.

## 9. Java 17: verifier that never confuses clients when KeyId collides

### 9.1. Scope of the example

`MultiClientHmacV1` is a **lab verifier** receiving fields already processed by an HTTP adapter. It does not read raw socket requests directly and **cannot detect duplicate occurrences if a gateway already merged them**. Ingress must therefore reject duplicate `X-Client-Id`, `X-Key-Id`, `X-Signature`, and other signed headers, and provide trusted external authority, raw URI/query, and exact body bytes.

The code fixes a single endpoint so golden vectors are reproducible; production requires canonicalization contracts and routing/versioning across many endpoints. Security-wise, the class performs:

```text
Validate fields and header semantics (HTTP adapter)
    -> tuple lookup (environment, claimedClientId, claimedKeyId)
    -> record owner/status/algorithm validity
    -> HMAC-SHA256 over signed ClientId AND KeyId
    -> raw MAC constant-time comparison
    -> trusted server timestamp window
    -> atomic claim nonce under VERIFIED principal
    -> VerifiedPrincipal(ownerFromTrustedRecord)
    -> authorization by business service (outside class)
```

### 9.2. Class MultiClientHmacV1

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MultiClientHmacV1 {
    private static final String CONTEXT =
        "HTTP-HMAC-MULTICLIENT-V1";
    private static final String MAC_ALGORITHM = "HmacSHA256";
    private static final long PAST_TOLERANCE_SECONDS = 300;
    private static final long FUTURE_TOLERANCE_SECONDS = 30;
    private static final long NONCE_MARGIN_SECONDS = 60;

    public enum CredentialState {
        PREPARED, ACTIVE, VERIFY_ONLY, REVOKED
    }

    // Built AFTER HTTP adapter validated names/duplicates,
    // raw URI/authority, and exact body bytes at trust boundary.
    public record SignedRequest(
        String method,
        String rawPath,
        String rawQuery,
        String trustedAuthority,
        String contentType,
        String claimedClientId,
        String claimedKeyId,
        String timestamp,
        String nonce,
        String idempotencyKey,
        byte[] exactBodyBytes
    ) {
        public SignedRequest {
            if (exactBodyBytes == null) {
                throw new IllegalArgumentException("Missing body");
            }
            exactBodyBytes = exactBodyBytes.clone();
        }

        @Override
        public byte[] exactBodyBytes() {
            return exactBodyBytes.clone();
        }
    }

    public record Credential(
        String ownerClientId,
        String keyId,
        String algorithm,
        CredentialState state,
        boolean ownerEnabled,
        long notBeforeEpoch,
        long expiresAtEpoch,
        byte[] secret
    ) {
        public Credential {
            if (secret == null) {
                throw new IllegalArgumentException("Missing secret");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }

        @Override
        public String toString() {
            return "Credential[redacted]";
        }
    }

    public record VerifiedPrincipal(
        String clientId, String verifiedKeyId
    ) {}

    // Idempotency and authorization MUST NOT take principal from headers;
    // receive only VerifiedPrincipal after verify() succeeds.
    public interface CredentialStore {
        Optional<Credential> find(
            String environment,
            String claimedClientId,
            String claimedKeyId);
    }

    public interface NonceStore {
        // Real implementation: atomic insert-if-absent with TTL
        // on shared store, not a local JVM map.
        // Exception/timeout/unknown outcome -> fail closed.
        boolean claim(
            String environment,
            String verifiedClientId,
            byte[] rawNonce,
            long expiresAtEpochSeconds);
    }

    private MultiClientHmacV1() {}

    private static void validate(SignedRequest r) {
        if (r == null
                || !"POST".equals(r.method())
                || !"/v1/orders".equals(r.rawPath())
                || !"source=mobile".equals(r.rawQuery())
                || !"api.example.test".equals(
                    r.trustedAuthority())
                || !"application/json".equals(r.contentType())
                || r.exactBodyBytes().length > 1_048_576
                || r.claimedClientId() == null
                || !r.claimedClientId().matches(
                    "[A-Za-z0-9._-]{1,64}")
                || r.claimedKeyId() == null
                || !r.claimedKeyId().matches(
                    "[A-Za-z0-9._-]{1,64}")
                || r.idempotencyKey() == null
                || !r.idempotencyKey().matches(
                    "[A-Za-z0-9._-]{8,64}")
                || r.timestamp() == null
                || !r.timestamp().matches(
                    "[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                "Malformed or unsupported signed request");
        }

        try {
            Long.parseLong(r.timestamp());
        } catch (NumberFormatException overflow) {
            throw new IllegalArgumentException(
                "Timestamp not representable as long", overflow);
        }
        strictDecode(r.nonce(), 22, 16, "nonce");
    }

    public static byte[] strictDecode(
            String value, int textLength,
            int byteLength, String field) {
        if (value == null || value.length() != textLength
                || !value.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException(
                "Bad Base64url " + field);
        }

        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(value);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException(
                "Invalid " + field, malformed);
        }
        String canonical = Base64.getUrlEncoder()
            .withoutPadding().encodeToString(raw);
        if (raw.length != byteLength
                || !canonical.equals(value)) {
            throw new IllegalArgumentException(
                "Noncanonical " + field);
        }
        return raw;
    }

    private static String bodyHash(SignedRequest request)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(request.exactBodyBytes());
        return HexFormat.of().formatHex(digest);
    }

    public static byte[] canonicalBytes(SignedRequest request)
            throws GeneralSecurityException {
        validate(request);

        String canonical = String.join("\n",
            CONTEXT,
            request.method(),
            request.rawPath(),
            request.rawQuery(),
            "authority:" + request.trustedAuthority(),
            "content-type:" + request.contentType(),
            "x-client-id:" + request.claimedClientId(),
            "x-key-id:" + request.claimedKeyId(),
            "x-timestamp:" + request.timestamp(),
            "x-nonce:" + request.nonce(),
            "x-idempotency-key:" + request.idempotencyKey(),
            bodyHash(request)
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeMac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException(
                "HMAC secret missing or below lab policy");
        }
        // Mac is mutable: create one for each calculation,
        // never share an instance across concurrent requests.
        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, MAC_ALGORITHM));
        return mac.doFinal(input);
    }

    // Test only. Production client uses properly provisioned
    // secret + current key ID, freshly generated nonce/time.
    public static String signForTest(
            SignedRequest request, byte[] testSecret)
            throws GeneralSecurityException {
        byte[] tag = computeMac(
            testSecret, canonicalBytes(request));
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(tag);
    }

    public static Optional<VerifiedPrincipal> verify(
            SignedRequest request,
            String receivedSignature,
            String environment,
            CredentialStore credentialStore,
            NonceStore nonceStore,
            Clock trustedClock
    ) throws GeneralSecurityException {
        // Both client/key IDs are UNTRUSTED selectors here.
        byte[] input = canonicalBytes(request);
        byte[] suppliedTag = strictDecode(
            receivedSignature, 43, 32, "signature");

        // Critical: exact lookup on THREE fields, never keyId-only.
        Optional<Credential> selected = credentialStore.find(
            environment,
            request.claimedClientId(),
            request.claimedKeyId()
        );
        if (selected.isEmpty()) return Optional.empty();

        Credential c = selected.get();
        long now = trustedClock.instant().getEpochSecond();
        boolean allowedState =
            c.state() == CredentialState.ACTIVE
            || c.state() == CredentialState.VERIFY_ONLY;

        // Owner is from TRUSTED record, checked against claimed ID.
        if (!allowedState || !c.ownerEnabled()
                || !request.claimedClientId().equals(
                    c.ownerClientId())
                || !request.claimedKeyId().equals(c.keyId())
                || !MAC_ALGORITHM.equals(c.algorithm())
                || now < c.notBeforeEpoch()
                || now >= c.expiresAtEpoch()) {
            return Optional.empty();
        }

        byte[] expectedTag = computeMac(c.secret(), input);
        if (!MessageDigest.isEqual(expectedTag, suppliedTag)) {
            return Optional.empty();
        }

        long signedTs = Long.parseLong(request.timestamp());
        final long earliest, latest, nonceExpiry;
        try {
            earliest = Math.subtractExact(
                now, PAST_TOLERANCE_SECONDS);
            latest = Math.addExact(
                now, FUTURE_TOLERANCE_SECONDS);
            nonceExpiry = Math.addExact(
                signedTs,
                PAST_TOLERANCE_SECONDS + NONCE_MARGIN_SECONDS);
        } catch (ArithmeticException overflow) {
            throw new IllegalStateException(
                "Unsafe trusted server clock arithmetic", overflow);
        }
        if (signedTs < earliest || signedTs > latest) {
            return Optional.empty();
        }

        byte[] rawNonce = strictDecode(
            request.nonce(), 22, 16, "nonce");

        // Scope by VERIFIED owner, not by key ID.
        // Two clients may each use the same raw nonce bytes,
        // but one client cannot reuse it after key rotation.
        if (!nonceStore.claim(
                environment, c.ownerClientId(),
                rawNonce, nonceExpiry)) {
            return Optional.empty();
        }

        // Authentication is done; still require authorization
        // for account/action/resource before any business effect.
        return Optional.of(new VerifiedPrincipal(
            c.ownerClientId(), c.keyId()));
    }
}
```

### 9.3. Do not misunderstand the scope of the code

**The code demonstrates** canonical signing of key ID, composite-tuple lookup, record-owner validation, HMAC verification, and nonce scoping by verified principal. It **does not by itself solve**:

- HTTP parser ambiguity if `X-Client-Id`/`X-Key-Id` appear twice, proxies pick different values, or header injection occurs.
- Multi-replica credential stores, key rotation/revocation cache lag, or secret material copied between clients.
- KMS IAM, secret provisioning, source code/CI leaks, log redaction, and auditing.
- JSON canonicalization/URI percent-encoding, HTTP/2 pseudo-headers, or trusted authority after gateway rewrites.
- Account/resource ownership, per-client quotas, fraud rules, and business authorization.
- Idempotency stores/transactions when two HTTP attempts carry fresh nonces/HMACs for the same order intent.
- Pipeline-wide error-response and timing-leak policies; `MessageDigest.isEqual` is only a primitive for raw tag comparison.

In particular, `Credential` returned by `CredentialStore` is a trusted server-side object. **Never deserialize a credential or owner directly from the caller's request body/headers** and use it as a trust anchor. On store timeouts/outages, the verifier must fail closed; never return a “provisional” principal from headers.

## 10. Java 17: testing namespacing, tenant isolation, and concurrency

### 10.1. Simulated nonce store scoped by verified client

In this lab, to prove two clients can share the same raw nonce bytes while one client **cannot reuse a nonce across two key versions**, use `ConcurrentHashMap.compute` keyed by:

```text
(environment, verifiedClientId, canonicalRawNonce)
```

This store is atomic **only within one process**, with no durability or replication; production requires Redis/DB conditional writes with proper TTL and fail-closed behavior on uncertain outcomes.

```java
import java.time.Clock;
import java.util.Base64;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

public final class MultiClientNonceStoreV1
        implements MultiClientHmacV1.NonceStore {
    private record ReplayKey(
        String environment,
        String verifiedClientId,
        String nonceB64url) {}

    private final Clock clock;
    private final ConcurrentHashMap<ReplayKey, Long> expiryByKey =
        new ConcurrentHashMap<>();

    public MultiClientNonceStoreV1(Clock clock) {
        if (clock == null) throw new IllegalArgumentException();
        this.clock = clock;
    }

    @Override
    public boolean claim(
            String environment, String verifiedClientId,
            byte[] rawNonce, long expiresAtEpochSeconds) {
        long now = clock.instant().getEpochSecond();
        if (environment == null || environment.isEmpty()
                || verifiedClientId == null
                || verifiedClientId.isEmpty()
                || rawNonce == null || rawNonce.length != 16
                || expiresAtEpochSeconds <= now) {
            throw new IllegalStateException(
                "Invalid replay key or expiry");
        }

        ReplayKey replayKey = new ReplayKey(
            environment, verifiedClientId,
            Base64.getUrlEncoder().withoutPadding()
                .encodeToString(rawNonce));

        AtomicBoolean winner = new AtomicBoolean(false);
        expiryByKey.compute(replayKey, (k, previousExpiry) -> {
            if (previousExpiry == null
                    || previousExpiry <= now) {
                winner.set(true);
                return expiresAtEpochSeconds;
            }
            return previousExpiry;
        });
        return winner.get();
    }
}
```

When timestamps are signed and the server accepts the window:

```text
serverNow - 300 <= signedTimestamp <= serverNow + 30
```

the record must remain at least until the end of the interval in which the request could be accepted. For example, the lab uses `nonceExpiry = signedTimestamp + 300 + 60`; the 60s buffer mitigates race/clock-skew risks. **Do not** use just a 300-second TTL from arrival time when future skew can reach 30 seconds.

Also, the `ConcurrentHashMap` above has no background cleanup, so memory grows over long runs. It is strictly a test double; a production replay store requires eviction/storage TTL, cross-region consistency, and monitoring.

### 10.2. Class MultiClientChecksV1

The harness below tests all three vectors A/B/C, identical Key ID across different clients, cross-client nonce namespaces, same-client cross-key replay, owner mismatch, revoked credentials, tampering, and 32 concurrent requests.

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HexFormat;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.ArrayList;
import java.util.List;

public final class MultiClientChecksV1 {
    private static final Clock FIXED_CLOCK = Clock.fixed(
        Instant.ofEpochSecond(1790000000L), ZoneOffset.UTC);

    private static final String TAG_A =
        "k88G7GtqZC4YPpljSKQjHEt5klgV6Hz3hFfbpXRM-2M";
    private static final String TAG_B =
        "_cOroa_wOT1ksIPRJVznHnlvPGdNUM8gtUcidsuQPUs";
    private static final String TAG_C =
        "a8T-6wHIfMsuB8Uxg0KSAQH04LywiDsvVH_Quy8qtXg";

    private record Scope(
        String environment, String clientId, String keyId) {}

    private static byte[] secretA() {
        return HexFormat.of().parseHex(
            "000102030405060708090a0b0c0d0e0f"
          + "101112131415161718191a1b1c1d1e1f");
    }

    private static byte[] secretB() {
        return HexFormat.of().parseHex(
            "202122232425262728292a2b2c2d2e2f"
          + "303132333435363738393a3b3c3d3e3f");
    }

    private static byte[] secretC() {
        return HexFormat.of().parseHex(
            "505152535455565758595a5b5c5d5e5f"
          + "606162636465666768696a6b6c6d6e6f");
    }

    private static MultiClientHmacV1.SignedRequest request(
            String claimedClient, String claimedKey) {
        return new MultiClientHmacV1.SignedRequest(
            "POST", "/v1/orders", "source=mobile",
            "api.example.test", "application/json",
            claimedClient, claimedKey,
            "1790000015", "QEFCQ0RFRkdISUpLTE1OTw",
            "order-903",
            "{\"orderId\":\"ord-903\","
          + "\"amount\":125000,\"currency\":\"VND\"}"
                .getBytes(StandardCharsets.UTF_8)
        );
    }

    private static MultiClientHmacV1.Credential credential(
            String clientId, String keyId, byte[] secret,
            MultiClientHmacV1.CredentialState state) {
        return new MultiClientHmacV1.Credential(
            clientId, keyId, "HmacSHA256",
            state, true,
            1789990000L, 1790100000L, secret
        );
    }

    private static Map<Scope, MultiClientHmacV1.Credential>
            activeRecords() {
        // Note two records with different clients but identical key ID.
        return Map.of(
            new Scope("test", "merchant-42", "key-2026-b"),
            credential("merchant-42", "key-2026-b",
                secretA(), MultiClientHmacV1.CredentialState.ACTIVE),
            new Scope("test", "merchant-73", "key-2026-b"),
            credential("merchant-73", "key-2026-b",
                secretB(), MultiClientHmacV1.CredentialState.ACTIVE),
            new Scope("test", "merchant-42", "key-2026-c"),
            credential("merchant-42", "key-2026-c",
                secretC(), MultiClientHmacV1.CredentialState.ACTIVE)
        );
    }

    private static MultiClientHmacV1.CredentialStore store(
            Map<Scope, MultiClientHmacV1.Credential> records) {
        return (env, client, key) ->
            Optional.ofNullable(
                records.get(new Scope(env, client, key)));
    }

    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        var reqA = request("merchant-42", "key-2026-b");
        var reqB = request("merchant-73", "key-2026-b");
        var reqC = request("merchant-42", "key-2026-c");

        // 3 independent golden tags: A/B share local key ID,
        // different owner+secret. C is merchant-42's key rotation.
        check(MultiClientHmacV1.canonicalBytes(reqA).length == 302,
            "A canonical length");
        check(MultiClientHmacV1.canonicalBytes(reqB).length == 302,
            "B canonical length");
        check(MultiClientHmacV1.canonicalBytes(reqC).length == 302,
            "C canonical length");

        check(TAG_A.equals(
            MultiClientHmacV1.signForTest(reqA, secretA())),
            "A golden tag");
        check(TAG_B.equals(
            MultiClientHmacV1.signForTest(reqB, secretB())),
            "B golden tag");
        check(TAG_C.equals(
            MultiClientHmacV1.signForTest(reqC, secretC())),
            "C golden tag");

        var credentials = store(activeRecords());
        var sharedNonces = new MultiClientNonceStoreV1(FIXED_CLOCK);

        // Same nonce bytes N are allowed in DIFFERENT
        // verified principal namespaces per lab contract.
        var a = MultiClientHmacV1.verify(
            reqA, TAG_A, "test", credentials,
            sharedNonces, FIXED_CLOCK);
        var b = MultiClientHmacV1.verify(
            reqB, TAG_B, "test", credentials,
            sharedNonces, FIXED_CLOCK);
        check(a.isPresent()
                && "merchant-42".equals(a.get().clientId()),
            "A must become merchant-42");
        check(b.isPresent()
                && "merchant-73".equals(b.get().clientId()),
            "B must become merchant-73");

        // Same principal merchant-42 cannot reuse nonce N after
        // rotating KeyId from key-2026-b to key-2026-c.
        check(MultiClientHmacV1.verify(
            reqC, TAG_C, "test", credentials,
            sharedNonces, FIXED_CLOCK).isEmpty(),
            "Nonce replay across key rotation must fail");

        // The crypto/key C is otherwise valid with an isolated
        // test replay store (do not deploy isolated stores!).
        check(MultiClientHmacV1.verify(
            reqC, TAG_C, "test", credentials,
            new MultiClientNonceStoreV1(FIXED_CLOCK),
            FIXED_CLOCK).isPresent(),
            "Key C must verify for merchant-42");

        // Same request twice -> replay rejection.
        check(MultiClientHmacV1.verify(
            reqA, TAG_A, "test", credentials,
            sharedNonces, FIXED_CLOCK).isEmpty(),
            "Same-client nonce reuse must fail");

        // Cross-client HMAC substitution fails, not remapped owner.
        check(MultiClientHmacV1.verify(
            reqA, TAG_B, "test", credentials,
            new MultiClientNonceStoreV1(FIXED_CLOCK),
            FIXED_CLOCK).isEmpty(),
            "B tag must never prove merchant-42");
        check(MultiClientHmacV1.verify(
            reqB, TAG_A, "test", credentials,
            new MultiClientNonceStoreV1(FIXED_CLOCK),
            FIXED_CLOCK).isEmpty(),
            "A tag must never prove merchant-73");

        // Tampering KeyId across rotation invalidates the HMAC.
        check(MultiClientHmacV1.verify(
            reqC, TAG_A, "test", credentials,
            new MultiClientNonceStoreV1(FIXED_CLOCK),
            FIXED_CLOCK).isEmpty(),
            "Old tag cannot authenticate new KeyId");

        // Trusted credential points to wrong owner:
        // even a mathematically correct tag B must not grant B.
        var poisonedOwner = store(Map.of(
            new Scope("test", "merchant-73", "key-2026-b"),
            credential("merchant-42", "key-2026-b",
                secretB(), MultiClientHmacV1.CredentialState.ACTIVE)
        ));
        check(MultiClientHmacV1.verify(
            reqB, TAG_B, "test", poisonedOwner,
            new MultiClientNonceStoreV1(FIXED_CLOCK),
            FIXED_CLOCK).isEmpty(),
            "Owner mismatch must fail authentication");

        // Revoke A (merchant-42/key-b) while B (merchant-73/key-b)
        // remains active despite identical local KeyId text.
        var revokedA = store(Map.of(
            new Scope("test", "merchant-42", "key-2026-b"),
            credential("merchant-42", "key-2026-b",
                secretA(), MultiClientHmacV1.CredentialState.REVOKED),
            new Scope("test", "merchant-73", "key-2026-b"),
            credential("merchant-73", "key-2026-b",
                secretB(), MultiClientHmacV1.CredentialState.ACTIVE)
        ));
        check(MultiClientHmacV1.verify(
            reqA, TAG_A, "test", revokedA,
            new MultiClientNonceStoreV1(FIXED_CLOCK),
            FIXED_CLOCK).isEmpty(),
            "Revoked A must be rejected");
        check(MultiClientHmacV1.verify(
            reqB, TAG_B, "test", revokedA,
            new MultiClientNonceStoreV1(FIXED_CLOCK),
            FIXED_CLOCK).isPresent(),
            "B must not be affected by revoking A");

        // Unknown environment must not fall back to test credentials.
        check(MultiClientHmacV1.verify(
            reqA, TAG_A, "prod", credentials,
            new MultiClientNonceStoreV1(FIXED_CLOCK),
            FIXED_CLOCK).isEmpty(),
            "Never fall back across environments");

        // Bad MAC is rejected BEFORE atomic nonce claim.
        AtomicInteger claimCount = new AtomicInteger();
        MultiClientHmacV1.NonceStore spy =
            (env, owner, nonce, expiry) -> {
                claimCount.incrementAndGet();
                return true;
            };
        check(MultiClientHmacV1.verify(
            reqA, "A" + TAG_A.substring(1),
            "test", credentials, spy, FIXED_CLOCK).isEmpty(),
            "Modified HMAC must fail");
        check(claimCount.get() == 0,
            "Bad HMAC must not poison nonce state");

        // 32 requests for same verified client/nonce:
        // at most one claim in one JVM.
        var concurrentNonces =
            new MultiClientNonceStoreV1(FIXED_CLOCK);
        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> futures = new ArrayList<>();
        try {
            for (int i = 0; i < 32; i++) {
                futures.add(pool.submit(() -> {
                    start.await();
                    return MultiClientHmacV1.verify(
                        reqA, TAG_A, "test", credentials,
                        concurrentNonces, FIXED_CLOCK).isPresent();
                }));
            }
            start.countDown();
            int successes = 0;
            for (Future<Boolean> f : futures) {
                if (f.get()) successes++;
            }
            check(successes == 1,
                "Expected exactly one nonce-claim winner");
        } finally {
            pool.shutdownNow();
        }

        System.out.println(
            "Golden, client isolation, replay and concurrency OK");
    }
}
```

### 10.3. Limitations of the test harness

- The test uses **one process**; multi-replica/Redis/DB tests are required to validate atomic claims and real key revocation propagation.
- Reusing nonce N across A and B checks **proper namespacing**, not that fixed nonces are safe. Production must generate 16 fresh random bytes per attempt and keep valid timestamps.
- Public test-fixture HMAC secrets are **test data**; never deploy them to production or ship them in released client SDKs.
- The mocked `CredentialStore` does not prove IAM, secret manager, backup/DR, or live client-state consistency.
- Unit tests return `VerifiedPrincipal` without invoking the business handler; integration tests must verify authorization and order side effects.
- The concurrency test with `ConcurrentHashMap` proves atomicity inside the JVM, not system-wide isolation or exactly-once payment semantics.
- If client IDs/key IDs differ only by Unicode normalization, percent-encoding, or case, the lab **does not try to fix them**; the contract accepts ASCII case-sensitive IDs to prevent ambiguity.

**Note on security guarantees:** one cannot conclude “two clients are completely isolated” from three golden HMAC vectors alone. Independent secret distribution, trusted credential ownership, strict parsing, revocation, authorization, and business-service data isolation must all be combined.

## 11. Replay, idempotency, and authorization with multiple client keys

### 11.1. Nonce replay namespace must use verified owner

A nonce identifies a **single-use request authentication**, not a secret key or a business intent.

Two independent clients could collide on a 16-byte random nonce with tiny probability, or tests may intentionally use the same nonce bytes. If the anti-replay store scopes only by global raw nonce, client A can cause errors for B upon collision (cross-tenant DoS). If the store scopes by **bare Key ID**, both clients sharing `key-2026-b` would unexpectedly share a replay namespace; moreover, when one client rotates keys, an old nonce could be replayed under the new key.

Lab contract:

```text
replayKey = (environment, verifiedClientId, rawNonce)
replayExpiresAt = signedTimestamp + pastTolerance + safetyMargin

Allowed:
  merchant-42 / nonce N  -> first claim
  merchant-73 / nonce N  -> first claim in different namespace

Disallowed:
  merchant-42 / key-b / nonce N -> claim SUCCESS
  merchant-42 / key-c / nonce N -> DUPLICATE under same verified owner
```

**Order:** Verify HMAC/credential/timestamp first, take the principal from the trusted record, **then** atomically claim the nonce by principal. Never treat a claimed client ID header as the trusted owner for nonce state before HMAC verification. On storage error/timeout/unknown outcome, never skip the replay check merely because the client's credential is ACTIVE.

Across multiple replicas/regions, the replay store can use shared Redis `SET NX` with atomic TTL, database conditional inserts, or consistently partitioned designs; a local per-replica map cannot prevent double acceptance. If the server supports multiple environments, environment is part of the replay namespace so staging and prod remain separate.

### 11.2. Idempotency namespace must not leak across tenants

An idempotency key identifies a **business intent** across valid attempts. For example, both merchants can send `X-Idempotency-Key: order-903` and create separate orders:

```text
Idempotency scope =
  (environment, verifiedPrincipal, stableOperation, idempotencyKey)

(test, merchant-42, POST /v1/orders, order-903) -> 42's order
(test, merchant-73, POST /v1/orders, order-903) -> 73's order
```

If store lookups use only global `idempotencyKey`, client B could **receive A's cached response**, hit a false conflict, or cause cross-tenant DoS. If the scope includes `keyId`, client A rotating from key B to C could create **two orders** for the same idempotency key. Both cases are wrong when the contract defines business identity by verified principal.

Processing rules:

1. Every HTTP attempt must have a **valid HMAC, valid timestamp, and fresh nonce**; idempotency does not replace authentication.
2. **Current authorization** is evaluated before looking up or returning a cached result, even if the record is already `COMPLETED`.
3. Look up by verified owner/operation/key; compare a **stable operation fingerprint** covering business effects.
4. Same key + same fingerprint → return persisted result or `PENDING`; do not re-run side effects.
5. Same key + different fingerprint → conflict (e.g., `409`); do not modify the prior record.
6. Key rotation may change KeyId/timestamp/nonce/signature, yet **must not change business scope/fingerprint**.

If the operation calls an external payment provider outside the DB, atomic idempotency reservation alone does not guarantee end-to-end exactly-once; outbox, unique business references, and reconciliation are needed.

### 11.3. Authorization must not rely on KeyId alone

Suppose `merchant-42` and `merchant-73` both have `key-2026-b` and both HMACs are valid. The server returns two distinct `VerifiedPrincipal`s:

```text
VerifiedPrincipal(clientId="merchant-42", keyId="key-2026-b")
VerifiedPrincipal(clientId="merchant-73", keyId="key-2026-b")
```

Wrong check:

```java
// WRONG: same local KeyId across multiple tenants.
// Does not verify owner/resource.
if (principal.verifiedKeyId().equals("key-2026-b")) {
    allowCreateOrder();
}
```

Conceptually correct approach:

```text
authorize(
  verifiedPrincipal = merchant-42,
  action = "orders:create",
  resource = account-42,
  currentTenantPolicy = trustedPolicyStore
)
```

**Key ID is neither a role nor a scope.** A new key version does not automatically become an admin. If a client has multiple key IDs for different purposes, permission policies must be **trusted** from credential/client configuration and checked against principal/resource, never from key naming conventions like `key-admin` or caller-sent `X-Role` headers.

### 11.4. Rate limiting, quotas, and storage partitioning

When a merchant creates additional keys, business quotas should bind to **verified client + operation** if the policy is “1,000 orders/minute per merchant”. If the limiter keys only on `KeyId`, a client can multiply its quota by minting new keys, or—with overlapping local Key IDs across merchants—clients can affect each other's quotas.

Separate:

- **Pre-authn rate limiting**: abuse protection based on request source/trusted signals; do not key buckets on claimed client ID where spoofing can DoS a victim.
- **Post-authn quota/rate limiting**: based on verified principal, scopes/tenant plan, and operation.
- **Credential-management quotas**: cap key versions per client to prevent key sprawl, stale secrets, and unbounded KMS lookups.
- **Storage partitions/shards**: select partitions from the verified principal or validated trusted ownership; never let clients pass an unsigned raw internal shard ID to steer routing.

### 11.5. Per-client secret backup and disaster recovery

Backups must bind encrypted secrets to **environment + owner client ID + KeyId + material version** via metadata/AAD/approved restore targets. Never take a backup secret of `merchant-42` and attach it to `merchant-73` merely because both use local `key-2026-b`.

An old backup may show a credential as `ACTIVE` when it is currently `REVOKED`. During restore:

- Decrypt into quarantine; **do not auto-activate**.
- Reconcile owner/key ID, environment, and current revocation/rotation state independently of the snapshot.
- Restore/reconcile replay nonce history and the idempotency/business journal before opening traffic.
- Verify the client uses the right secret/key ID and current authorization policy.
- If a secret was compromised, issue a new one and revoke rather than restoring the old secret.

**Merely having HMAC pass after restore is not enough** to declare a multi-client API safe: isolation/authorization and absence of duplicate side effects must be verified.

## 12. Gateways, HTTP/2/3, and multi-client operations across replicas

### 12.1. Parsers and proxies must not decide credential ownership

```mermaid
flowchart TD
    A["Public HTTP request over TLS"] --> B{"Trusted ingress: duplicates, size, syntax?"}
    B -- "Invalid" --> X["Reject before authentication"]
    B -- "Valid" --> C["Trusted method/URI/authority/body"]
    C --> D["Claimed ClientId + KeyId parse (untrusted)"]
    D --> E["Exact lookup environment/client/key"]
    E --> F{"Trusted owner/state/algorithm valid?"}
    F -- "No" --> Y["Generic auth failure"]
    F -- "Yes" --> G["Canonical HMAC includes ClientId + KeyId"]
    G --> H{"Tag/time/nonce checks pass?"}
    H -- "No" --> Y
    H -- "Yes" --> I["VerifiedPrincipal from credential record"]
    I --> J{"Current authorization for tenant/resource?"}
    J -- "No" --> Z["Deny access"]
    J -- "Yes" --> K["Idempotency + business handler"]
```

A gateway may verify HMAC and forward the principal, or the backend may verify over trusted request data. Both models require **one consistent authentication boundary**. If the gateway verifies and the backend re-verifies against the **same nonce store**, the backend could treat a valid request already claimed by the gateway as a replay; designate **one owner of the nonce-claim step** or use an explicit trusted assertion mechanism rather than relaxing replay rejection.

### 12.2. Common proxy bugs

| Scenario | Multi-client risk | Expected behavior |
| --- | --- | --- |
| HTTP/1.1 → HTTP/2 lowercases **header names** | `X-Key-Id` becomes `x-key-id` | Semantic field unchanged |
| Proxy lowercases **values** `merchant-42` or `key-2026-b` | Tenant/key IDs mutated | Lookup/MAC rejects per contract |
| Duplicate `X-Client-Id` with differing case | Gateway picks A, backend picks B | Reject before coalescing |
| Duplicate `X-Key-Id` | May select a different credential | Reject, no first/last |
| Gateway drops `X-Key-Id` | Service guesses a default key | Reject; never pick an arbitrary secret |
| Gateway rewrites path/query/authority | Server signs/executes different request | Verify at exact boundary or use trusted original representation |
| Proxy re-serializes JSON body | Signed body digest mismatches | Verify exact bytes before transformation |
| CDN/cache uses `KeyId` alone as cache key | Same local ID leaks across clients | Cache key includes scope/verified principal |
| Caller sends `X-Verified-Client: merchant-73` | Principal spoofing | Strip/distrust external forwarded headers |
| Caller hits backend directly | Bypasses HMAC/routing policy | Network isolation or equivalent verifier |
| Gateway derives client context from caller `Host` | Tenant misrouting | Trusted routing and owner/HMAC validation |
| Client A sends `Proxy-Authorization` | Confuses proxy credentials with API client credentials | Do not fall back |
| Two gateways share nonce via local caches | Same client accepted twice | Shared atomic replay store |
| Key revoked while edge cache is stale | Old compromised credential still accepted | Cache invalidation and revocation SLA |

HTTP field names are **case-insensitive**, yet **header values** must not be arbitrarily lowercased. `ClientId`, `KeyId`, HMAC tags, and idempotency keys may be case-sensitive per contract.

### 12.3. Identity propagation between gateway and backend

A backend must never trust:

```http
X-Verified-Client: merchant-73
X-Verified-Key-Id: key-2026-b
```

sent directly by an external caller. If the gateway performs verification, use **mTLS, authenticated service identity, or a signed internal security context**, strip spoofed headers from the Internet, and constrain assertion lifetime and scope. The backend must still enforce permissions and tenant data isolation using the **verified principal**, not the key ID alone.

Never use a self-asserted `X-Original-Client-Id` or `X-Forwarded-Client` to substitute the owner in credential lookups; if original metadata is required, it must come from a protected trusted ingress/security context.

### 12.4. Multi-region consistency and cache invalidation

For multi-region environments:

- Credential catalog/secret manager must replicate identity mappings and statuses consistently; never resolve `merchant-42/key-b` to another owner in region B.
- Revocation is a security event; caching must have TTLs/invalidations matching severity, with negative canary tests verifying **all** nodes reject revoked credentials.
- Replay state must achieve the consistency required by the threat model; local per-region nonce stores can permit double acceptance during failover.
- Idempotency/business journals must protect side effects across regions, not merely per instance.
- If central credential lookup/KMS/nonce store fails, **fail closed** instead of trying a “default key”, “default tenant”, or bypassing authentication.
- Backup/restore needs authoritative ownership/revocation state to prevent rollback, never importing a record with the wrong owner merely because the key ID matches.

Never assume eventual consistency of a cache is safe enough for revocation or nonce uniqueness; test against failure models and explicitly accept defined risks.

### 12.5. Migrating from a global secret to per-client secrets

If a legacy system uses a global HMAC secret, simply **adding KeyId to the table** while keeping the same raw secret fails to achieve isolation. Upgrade procedure:

1. Inventory clients and block creation of any new credentials using the global secret.
2. Design the Key ID namespace (composite/global), owner mapping, and canonical signed ClientId/KeyId.
3. Generate an **independent secret per client** via CSPRNG/secret manager; store protected references per environment.
4. Release new SDKs/signers, ensuring **no fallback** to the global secret when signing fails with a per-client key.
5. Use a **risk-reviewed** dual-acceptance period if needed, noting the global key keeps the system exposed broadly while still accepted.
6. Monitor **verified traffic by credential owner/version** and confirm clients finish migrating.
7. Revoke the global secret across all gateways/regions and delete legacy lookup/default-key paths; test tampering, cross-client substitution, and rollback.
8. Reconcile backups/catalog/replay/idempotency and audits adapted to tenant-scoped identities.

**Do not claim clients are isolated** while clients can still sign with a global secret accepted by the verifier. The plan needs a hard deadline and an emergency revocation procedure.

### 12.6. Observability and error policy

Internal error categories should distinguish:

```text
MISSING_OR_DUPLICATE_CLIENT_ID
MISSING_OR_DUPLICATE_KEY_ID
MALFORMED_CREDENTIAL_SELECTOR
UNKNOWN_COMPOSITE_CREDENTIAL
CREDENTIAL_OWNER_MISMATCH
CREDENTIAL_REVOKED_OR_EXPIRED
CREDENTIAL_ALGORITHM_NOT_ALLOWED
INVALID_HMAC
TIMESTAMP_OUT_OF_WINDOW
NONCE_REPLAY
CREDENTIAL_STORE_UNAVAILABLE
NONCE_STORE_UNAVAILABLE
AUTHORIZATION_DENIED
IDEMPOTENCY_CONFLICT
```

Public responses can group credential failures to limit enumeration; never return “this KeyId exists but belongs to merchant-73” to an unauthenticated caller. Logs must separate **claimed client ID** from **verified client ID**; never turn unvalidated claimed identifiers into unbounded metric labels or sensitive leaks.

Never log raw shared secrets, full HMAC signatures, full Authorization headers, full sensitive bodies, or KMS decrypt responses. Include trace IDs, error codes, verified principals (access-controlled), masked key versions, and appropriately permissioned audit logs.

Useful metrics: verification success rate by verified client/key version (cardinality-controlled), owner mismatch count, cross-client duplicate KeyId inventory, revocation propagation lag, nonce replay count, tenant-specific auth errors, and DR consistency.

## 13. Per-client Key ID test matrix

Tests must separate four outcomes: **HTTP parsing**, **credential lookup + HMAC authentication**, **nonce/idempotency/authorization**, and **business side effects**. A request with a valid tag that gets attributed to the wrong tenant or creates an order for another tenant remains a critical bug.

### 13.1. Header parser and canonical HMAC input

| Test | Action | Expected result |
| --- | --- | --- |
| P01 | Golden A `merchant-42/key-2026-b` | Exact 12-line/302-byte canonical |
| P02 | Exact JSON body fixture | SHA-256 `86c07293...74df6f` |
| P03 | Public test secret A `00..1f` | HMAC `k88G7GtqZC4YPpljSKQjHEt5klgV6Hz3hFfbpXRM-2M` |
| P04 | Public test secret B `20..3f` | HMAC `_cOroa_wOT1ksIPRJVznHnlvPGdNUM8gtUcidsuQPUs` |
| P05 | Public test secret C `50..6f` | HMAC `a8T-6wHIfMsuB8Uxg0KSAQH04LywiDsvVH_Quy8qtXg` |
| P06 | Omit `X-Client-Id` | Reject, no default tenant |
| P07 | Omit `X-Key-Id` | Reject, no default key selected |
| P08 | Duplicate `X-Client-Id` differing in case | Reject before header coalescing |
| P09 | Duplicate `X-Key-Id`, two different values | Reject, no first/last |
| P10 | Duplicate `X-Key-Id`, two identical values | Still reject duplicate |
| P11 | Lowercase header **names** for HTTP/2 | Canonical semantics unchanged |
| P12 | Change case of `merchant-42` **value** | Do not auto-lowercase; lookup/MAC rejects |
| P13 | Change case of `key-2026-b` **value** | Do not auto-lowercase; lookup/MAC rejects |
| P14 | Client ID/Key ID with CR/LF, Unicode, or too long | Reject syntax/size |
| P15 | `X-Signature` with `=` padding or `+`/`/` | Reject strict Base64url V1 |
| P16 | `X-Signature` truncated under 32 raw bytes | Reject |
| P17 | Change method/URI/query after signing | Reject route or MAC mismatch |
| P18 | Change one byte in JSON body while keeping signature | HMAC mismatch |
| P19 | Omit `x-client-id` or `x-key-id` line from canonical input | Golden test fails |
| P20 | Modify signed timestamp/nonce while keeping tag | HMAC mismatch, nonce not claimed |

### 13.2. Tenant-scoped lookup, owner mapping, and key lifecycle

| Test | Setup | Expected result |
| --- | --- | --- |
| K01 | `merchant-42/key-2026-b` | Exact lookup of credential A |
| K02 | `merchant-73/key-2026-b` | Exact lookup of credential B despite matching local ID |
| K03 | `merchant-42/key-2026-c` | Correct lookup of credential C for same owner |
| K04 | Query DB by `keyId=key-2026-b` alone | Negative test catches cross-tenant collision |
| K05 | Cache keyed only by `keyId` | Negative test catches client A/B cache overwrite |
| K06 | Record B has wrong `ownerClientId=merchant-42` | Reject owner mismatch, never return merchant-73 |
| K07 | Client A uses B's tag with matching KeyId text | Reject, no A/B cross-authentication |
| K08 | Client B uses A's tag | Reject, never return principal A |
| K09 | Change claimed ClientId A→B keeping tag A | Reject |
| K10 | Change KeyId b→c for client A keeping tag A | Reject |
| K11 | `merchant-42/key-b` is REVOKED | Reject despite mathematically valid HMAC A |
| K12 | Revoke key-b of merchant-42 | Does not affect key-b of merchant-73 |
| K13 | Owner/client account disabled | Do not return principal even while credential key is ACTIVE |
| K14 | Credential PREPARED/future not-before | Reject before activation |
| K15 | Credential past expiresAt | Reject after expiry |
| K16 | Credential algorithm is not HmacSHA256 | Reject, never pick algorithm from caller |
| K17 | Env prod lacks test-only fixture | Never fall back to test/staging |
| K18 | Clients A/B provisioned with same raw secret | Security provisioning audit test fails |
| K19 | Key ID reused for new raw secret under same owner | Lifecycle constraint/immutable version test fails |
| K20 | Credential store unavailable/unknown lookup result | Fail closed, never try another key/default tenant |

### 13.3. Replay, idempotency, authorization, and concurrency

| Test | Scenario | Expected result |
| --- | --- | --- |
| R01 | A claims raw nonce N | Succeeds first time |
| R02 | B claims same N under different verified client | Succeeds in B's separate namespace |
| R03 | A replays N | Replay reject |
| R04 | C re-signs with new key using A's N | Replay reject because verified client is still merchant-42 |
| R05 | C uses new nonce and new HMAC | Can pass authn if key ACTIVE |
| R06 | Two replicas claim N for same client A | At most one atomic winner |
| R07 | Two gateways use separate local maps for A | Negative test catches double acceptance |
| R08 | Nonce TTL shorter than future skew | Fuzz/integration test catches replay window |
| R09 | Bad MAC, unused nonce | Does not record/claim nonce |
| R10 | Nonce store times out after valid MAC | Fail closed, no execution |
| R11 | A/B share idempotency key `order-903` | Two namespaces per verified client, no cached-result leak |
| R12 | A retries same order with key C, fresh nonce | Same idempotency record, no second order |
| R13 | Idempotency namespace includes KeyId | Negative test catches duplicate order after rotation |
| R14 | Same scope/key with different body | Fingerprint conflict, no overwrite of result |
| R15 | B guesses A's idempotency key | Cannot read A's cached response |
| R16 | Client A authenticated yet lacks permission on account B | Authorization reject, business count=0 |
| R17 | Key ID has string `key-admin` | Does not grant admin role |
| R18 | 32 concurrent requests from A, same nonce | Only one authn nonce-claim success |
| R19 | Client rotates keys to bypass per-merchant quota | Quota by verified principal still enforced |
| R20 | Valid retry after lost response across rotation B→C | Persisted result returned after authn/authz |

### 13.4. Gateway, provisioning, incident, and disaster recovery

| Test | Scenario | Expected result |
| --- | --- | --- |
| I01 | HTTP/2 lowercases signed header names | Verifies right semantic representation |
| I02 | Proxy lowercases `ClientId`/`KeyId` values | Reject, no identity mutation |
| I03 | Gateway merges duplicate credential headers | Ingress blocks duplicates before coalescing |
| I04 | Gateway rewrites raw URI/query/authority/body | Signs exact boundary or rejects |
| I05 | Client sends forged `X-Verified-Client` | Backend distrusts Internet-supplied principal |
| I06 | Direct-backend path bypasses gateway | Network blocked or backend verifies |
| I07 | Gateway and backend both claim nonce | Test enforces consistent single replay owner |
| I08 | Gateway cache keyed solely by local KeyId | Negative test detects cross-tenant key collision |
| I09 | Multi-region revoke A while one region caches stale ACTIVE | Negative canary fails, measures propagation lag |
| I10 | Client B with same local KeyId breaks because A revoked | Tenant isolation regression catches bug |
| I11 | Provision new key using another tenant's raw secret | Provisioning test fails |
| I12 | Client A admin calls API to create key for B | Control-plane authorization denies |
| I13 | Production secret copied to staging | Provisioning/security policy denies |
| I14 | Restore A's backup into B's record | AAD/owner/approval check rejects |
| I15 | Restore old backup with status ACTIVE for revoked A | Anti-rollback check rejects |
| I16 | Nonce store lost while keys stay ACTIVE | DR fails closed or drains window safely |
| I17 | Idempotency record lost after order commit | Reconciliation prevents duplicate orders |
| I18 | Credential KMS/secret-manager outage | No global key fallback, fail closed |
| I19 | Access log prints raw secret/full Authorization/signature | Redaction test fails |
| I20 | Legacy global key still accepted after tenant migration | Rollout completion check fails; revoke global path |

**80 numbered test cases in total**: P01–P20, K01–K20, R01–R20, I01–I20. The test code in Section 10 illustrates a subset; cases for HTTP wire parsers, KMS, multi-region, database, and authorization require dedicated fixtures/integration environments.

### 13.5. Property-based testing, fuzzing, and failure injection

Add invariants to reduce the risk of “one example passes while the general system fails”:

- For every credential tuple `(env,clientId,keyId)`, lookup returns only a record with the **exact owner client** and environment, regardless of colliding local KeyIds in other clients.
- For any two clients with independent secrets, mutating `clientId` after signing while keeping the tag must never yield the other principal.
- For all key IDs under the same principal, a claimed nonce N cannot be re-claimed within the accepted timestamp window, even when Key ID changes.
- For any random/malformed/unknown KeyId, the verifier never chooses a default/global secret or tries all keys.
- For any disabled-owner/revoked credential, a mathematically valid HMAC never yields a verified principal.
- For any authenticated operation lacking resource permissions, the business side-effect count is 0.
- For any two-client same-idempotency-key test, A's result is never returned to B.
- For any gateway transformation outside the canonical contract, the old signature is rejected (barring negligible MAC collision probability).
- For any database/cache/nonce-store outage yielding an indeterminate outcome, authentication and replay checks are never skipped.
- For any concurrent calls sharing replay namespace and nonce, successful claims never exceed one within the declared consistency boundary.

Fuzz headers with mixed case, duplicate occurrences, comma folding, CRLF/obs-fold, Unicode confusables, invalid Base64url, leading/trailing whitespace, oversized IDs, and inconsistent request framing. **Do not** use a Java `Map<String,String>` that already lost occurrence data as the sole input to HTTP parser fuzzing.

### 13.6. Release gate and evidence

Before signing off on multi-client credential isolation, collect real evidence:

1. **Cryptographic oracle**: three golden vectors A/B/C, raw canonical bytes, and tags verified independently across signer/verifier.
2. **Identity oracle**: a holder of A's key cannot obtain principal B; owner mappings carry unique constraints.
3. **Isolation oracle**: identical KeyId text across two tenants never collides on secret, cache, nonce record, quota, idempotency result, or authorization.
4. **Lifecycle oracle**: revoking only client A's credential does not affect client B with the same local KeyId; expired/disabled statuses are enforced across replicas.
5. **Distributed oracle**: HMAC, timestamps, nonce store, and idempotency/transactions hold across gateways, failovers, and regions.
6. **Operations oracle**: provisioning, backup/DR, redaction, detection metrics, and emergency rotation meet policy.

**Merely seeing “HMAC returns 200 OK” does not prove multi-client safety.** Verified ownership and downstream business isolation must be verified.

## 14. Twelve real-world scenarios and resolutions

### A. “Is it dangerous for two merchants to share KeyId=key-2026-b?”

`merchant-42` and `merchant-73` both use local `key-2026-b`, yet each is issued its own secret and the credential store looks up by `(environment,clientId,keyId)`.

**Analysis:** Completely valid when **KeyId is unique within each client**, rather than globally. The risk lies in any layer (cache, DB query, audit, backup, or gateway) keying on **KeyId alone**. The full composite namespace must be preserved everywhere. If the product chooses globally unique IDs, it needs a global constraint and different design.

### B. “ClientId is signed, so letting all clients share one secret is still safe”

A team provisions the same raw HMAC secret S to both merchants while keeping `x-client-id` in the canonical request. One merchant attempts to spoof the other.

**Analysis:** Signing ClientId prevents **modifying the request without knowing the secret**. Yet a client knowing S can compute **a new tag** for any ClientId if the verifier uses S for every tenant. Therefore **secrets must be independent** per owner, not merely given distinct KeyId/ClientId names.

### C. “Cache by KeyId for speed”

The gateway caches `cache["key-2026-b"]`; a request from merchant-42 loads secret A, and a request from merchant-73 overwrites it with secret B.

**Analysis:** Credential lookup can select the wrong owner/secret and behave erratically. With local IDs, the cache key needs `(environment, clientId, keyId)` and proper status/version invalidation. Never use `LIMIT 1` or first-match to mask collisions.

### D. “Client swaps ClientId to view someone else's order”

Client A holds a valid HMAC; an attacker changes `X-Client-Id` to `merchant-73` while keeping the old signature.

**Analysis:** Because client ID is signed in the canonical request, the old tag mismatches; the server must not trust ClientId before verifying the MAC. Even when HMAC passes, authorization must still check resource ownership rather than just `isAuthenticated()`.

### E. “Record owner mismatches namespace”

Due to a botched migration, the record found at `(test,merchant-73,key-2026-b)` has secret B yet `ownerClientId=merchant-42`.

**Analysis:** The verifier must **reject** even when the HMAC may be mathematically valid. Never take the client ID from the header or a mismatched record to pick a principal. Enforce DB constraints, trusted provisioning sources, and owner-mismatch tests to catch this.

### F. “Key rotation makes an old nonce fresh again”

`merchant-42` signs a request with key B and nonce N, then signs again with key C using the same N. The replay store is keyed by `(clientId,keyId,nonce)`.

**Analysis:** The same principal gets two namespaces per key version, letting replays slip through. The lab policy keys on `(environment,verifiedClientId,rawNonce)`, so key C/N is rejected. Valid retries require a **new nonce, new timestamp if needed, and new signature**.

### G. “Two clients collide on a nonce so B gets rejected as replay”

The server stores nonces globally by raw N alone. Merchant-42 claimed N, and in testing merchant-73 also sends N.

**Analysis:** Under a per-client nonce policy, a store lacking verified-principal scope causes false conflicts and cross-tenant DoS. The nonce store should be keyed by verified client/environment while remaining atomic within that scope. Real clients still need a CSPRNG to minimize accidental nonce collisions.

### H. “Two merchants collide on idempotency key order-903”

Merchant A created an order using `order-903`. Merchant B sends a different intent with the same idempotency key string, and the server looks up globally by key alone.

**Analysis:** This can return A's cached result to B or trigger false conflicts. Scope by **verified principal + operation + idempotency key**. Omit KeyId from scope so a merchant rotating keys and retrying the same intent still receives **one** business outcome.

### I. “Revoking merchant-42/key-b also takes down merchant-73”

A runbook executes SQL `UPDATE credentials SET status='REVOKED' WHERE key_id='key-2026-b'`, affecting both merchants.

**Analysis:** With local IDs, revocations must specify **environment/clientId/keyId**, verify affected row counts, and run negative/positive canaries. `merchant-42/key-b` must reject while `merchant-73/key-b` remains valid if B's policy is unchanged.

### J. “HTTP/2 gateway lowercases the entire Authorization value”

A proxy lowercases `Merchant-42` or `Key-2026-B` along with the HMAC tag, thinking HTTP/2 requires lowercase headers.

**Analysis:** HTTP/2 canonicalizes **field names**, and must not alter header values. Under a case-sensitive contract, mutating values causes wrong lookups or MAC mismatches. Test HTTP/1.1/2/3, duplicate headers, and preservation of signed values.

### K. “Tenant A backup restored onto tenant B”

Both share local `key-2026-b`. The restore tool searches objects only by key ID name and imports A's secret into B's record.

**Analysis:** Backups must bind protected metadata/AAD to environment, owner, KeyId, material version, and an **approved destination**. Restore into quarantine, reconcile authoritative revocation/ownership, and activate only after approval. Never equate matching local KeyIds with the same credential.

### L. “Valid HMAC for A creates an order for tenant B”

Merchant-42 signs a request validly, yet the business handler checks only whether the principal is authenticated without checking which tenant owns the order.

**Analysis:** Key isolation tells you **who is calling**, not **what they may do**. Business authorization must verify action/scope/resource ownership against the verified principal and domain data. A valid Client ID/Key ID never unlocks another tenant's orders.

## 15. Per-client Key ID implementation checklist

- [ ] Clearly separate ClientId, KeyId, raw HMAC secret, credential record, key material version, and verified principal as distinct concepts.
- [ ] Choose an official namespace: **composite (environment,clientId,keyId)** or **globally unique opaque KeyId**.
- [ ] If KeyId is unique per client, databases/queries/caches/audits/backups/revocations must use the **full composite tuple**; never look up by local KeyId alone.
- [ ] If KeyId is global, enforce system-wide uniqueness while still validating owner/environment and authorization; the ID never becomes a secret.
- [ ] Each client has an **independent CSPRNG secret**, separated by environment/purpose per policy; never issue the same raw secret across tenants.
- [ ] Never derive raw secrets from ClientId/KeyId, timestamps, or weak passwords; never copy prod secrets to staging.
- [ ] Key IDs are immutable per raw secret version; rotation uses a new KeyId rather than overwriting one ID with a different secret.
- [ ] Client/key provisioning is a control-plane action with **authorization, auditing, and least privilege**; client A cannot create/revoke keys for B.
- [ ] Never store plaintext HMAC secrets in Git, CI/logs, committed config, email, chat, or public debug endpoints.
- [ ] Credential records carry trusted owner, status, algorithm, validity, allowed auth protocol versions, and secret reference.
- [ ] **Both ClientId and KeyId are signed in canonical HMAC input**; verify exact bytes with golden vectors/cross-language tests.
- [ ] HTTP parser/ingress detects duplicate `X-Client-Id`/`X-Key-Id`/`X-Signature` before coalescing and rejects CRLF/obs-fold/invalid schemas.
- [ ] Header names are case-insensitive; **header values are case-sensitive** per contract; never arbitrarily lowercase IDs or signatures.
- [ ] Method, path/query, trusted external authority, and exact body digest match the request handled by gateway/backend.
- [ ] Credential lookup is **exact by namespace**; no `tryAllKeys`, `findAnyKey`, or default global secret.
- [ ] Compare the record's owner against the claimed client selector; establish verified principal **only after HMAC/credential/time/nonce** pass.
- [ ] HMAC-SHA256 raw tag is full 32 bytes, strict unpadded Base64url; compare with `MessageDigest.isEqual` and reject truncated tags.
- [ ] Trusted server clock validates signed timestamp; 16-byte CSPRNG nonce is claimed atomically after MAC/time, store fails closed.
- [ ] Nonce replay is scoped by **environment + verified principal + raw nonce**, not local KeyId; history does not reset across rotation.
- [ ] Two verified clients may use identical nonce bytes without false conflict under per-client policy; the same principal cannot reuse a nonce.
- [ ] Idempotency namespace uses **environment + verified principal + operation + key**, not KeyId; never leak cached results cross-tenant.
- [ ] Authorization uses verified principal, action/scope, and resource; KeyId is not a role or permission.
- [ ] Business quotas apply per verified client/operation per policy; creating extra keys does not inflate quota.
- [ ] Key revocation uses exact tuple without impacting other clients sharing the same local KeyId; replicas/regions sync state and cache invalidation.
- [ ] Gateways/HTTP/1.1/2/3 preserve signed values, reject duplicates, and never trust external caller-supplied `X-Verified-Client`.
- [ ] If the gateway verifies and forwards the principal, use an authenticated internal security context and block direct-backend bypass.
- [ ] Secret backup/DR protects owner/environment/version, reconciles authoritative revocations, and never auto-activates old snapshots.
- [ ] Loss of replay/idempotency state during DR fails closed/reconciles before serving sensitive traffic.
- [ ] Maintain three independent golden vectors A/B/C: A/B **same local KeyId, different client**, A/C **same client, different key version**.
- [ ] Test owner mismatch, key-ID tampering, revoked keys, cross-client signature substitution, replay/idempotency, and concurrent claims.
- [ ] When migrating from a global secret, issue **independent secrets per client** and retire legacy global keys with deadlines and negative tests.
- [ ] Logs/metrics distinguish claimed vs verified identifiers, never leak raw secrets/full signatures, and enforce cardinality/access controls.
- [ ] Release gate confirms: A's credential **cannot yield principal B or access B's business data**, even when KeyId strings match.

**Conclusion:** *Per-client Key ID* is not just a naming convention, but a **binding among environment, client owner, credential version, and an independent HMAC secret**. You can use globally unique KeyIds or KeyIds unique only within each client, provided databases, caches, verifiers, and gateways all honor the exact same namespace. Signing both ClientId/KeyId in the canonical request, selecting the exact record owner, and verifying HMAC/timestamp/nonce before issuing a verified principal prevents key confusion. Replay protection, idempotency, authorization, rotation, and disaster recovery must all preserve **tenant isolation by verified principal**, both before and after KeyIds change.
