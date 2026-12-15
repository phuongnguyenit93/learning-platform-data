# Using a Shared Secret Across All Clients: An Anti-Pattern That Breaks HMAC Identity Boundaries

## 1. Lesson Objectives

The lesson **Using a Shared Secret Across All Clients** belongs to the **HMAC Anti-patterns** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. This module teaches how to authenticate HTTP requests using **HMAC with a shared secret**, utilizing a **canonical request** that binds the HTTP method, URI, headers, or body bytes according to a signing contract. Learners must also handle timestamp/nonce for replay protection, manage key rotation, test proxies/gateways, and distinguish **authentication** from **authorization**.

In HMAC terminology, a *shared secret* is a secret key shared between **the signer and the verifier**. That **does not mean** the same secret should be issued to all partners, applications, or tenants. If client A and client B both know a key K, a valid signature under K only proves that the signature creator has the ability to use **K**; it does not tell whether that actor is **A or B**.

This is an anti-pattern of **identity design and trust domain isolation**. It is not fixed by choosing HMAC-SHA512 instead of HMAC-SHA256, encrypting the connection with TLS, renaming headers, or increasing secret length, because the problem is that **too many principals share the same signing capability**.

After this lesson, learners will be able to:

1. Recognize that using a single shared secret for multiple clients/tenants is different from validly sharing one credential between a signer and a verifier.
2. Prove via requests and code that a client holding a shared secret can validly sign under another client's `clientId`/`keyId`.
3. Analyze the consequences for authentication, authorization, auditing, quotas, nonce replay, incident response, key rotation, and gateway re-signing.
4. Design credentials **isolated per client and trust boundary**, binding a key ID to its owner, tenant, audience, algorithm, canonical version, and state.
5. Use Java/JCA along with JUnit 5 tests to detect cross-client impersonation and verify key isolation.
6. Plan a migration from a global secret to per-client secrets **without reactivating compromised keys**.
7. Test systems operating across multiple nodes, multiple regions, proxies/gateways, and secure provisioning channels using a test matrix with positive/negative controls.

## 2. Opening Scenario: "Valid HMAC" — But Which Client Sent It?

Suppose an API has two partners:

- `partner-a` is allowed to view orders for tenant A.
- `partner-b` is allowed to view orders for tenant B.

The system issues both the exact same secret value `GLOBAL_HMAC_KEY`. A client sends:

```http
GET /api/tenants/tenant-b/orders/42 HTTP/1.1
Host: api.example.test
X-Client-Id: partner-b
X-Key-Id: global-v1
X-Timestamp: 1795852800
X-Nonce: example-nonce-789
X-Signature: <BASE64URL_HMAC_SIGNED_WITH_GLOBAL_KEY>
```

If `partner-a` knows `GLOBAL_HMAC_KEY`, they can easily construct the request above and compute a valid signature. **The HMAC verifier cannot distinguish** whether this request was created by B's signer or A's signer. If the application takes `X-Client-Id: partner-b` as the principal after the MAC under the global key matches, A can be authenticated as B. Then authorization checks "is principal B allowed to read tenant B?" and answers **yes**, because the principal was constructed incorrectly.

```mermaid
sequenceDiagram
    participant A as Client A (knows global secret)
    participant G as Gateway
    participant DB as Registry / tenant policy
    A->>G: X-Client-Id=B, HMAC(global secret)
    G->>G: Verify MAC with global secret → PASS
    G->>G: Trust X-Client-Id=B → principal B (WRONG)
    G->>DB: Does B have permission for tenant B?
    DB-->>G: Yes
    G-->>A: Return B's data to A
```

This is a **hypothetical attack model used to identify the flaw**, not instructions for operating against someone else's system. When practicing, only use keys, tenants, and endpoints in an authorized test environment.

**Key question:** What does "valid MAC" mean?

- **True:** the request was signed by a party knowing secret K, and the MAC-protected fields were not modified after signing.
- **False:** the request definitely came from a specific principal when **multiple different principals share the same secret K**.
- **False:** that principal has permissions for every route/tenant; authorization still must be performed separately.
- **False:** the request has never been sent before; replay protection still requires a timestamp/nonce.

### 2.1. Why Signing the Client ID Is Still Not Enough

Suppose the canonical request includes the client ID:

```text
HMAC-V1
GET
/api/tenants/tenant-b/orders/42
partner-b
1795852800
example-nonce-789
<HEX_SHA256_EMPTY_BODY>
```

A party knowing the global secret can still choose the string `partner-b` and validly re-sign **the entire canonical string**. Adding the client ID into the MAC **prevents outsiders who do not know the secret from tampering with the claim**, but **does not prevent a member holding the shared secret from signing under another member's identity**.

The required change is to **bind one credential to one trusted owner**. For example:

```text
keyId=partner-a-k1 → secret KA → registry owner=partner-a
keyId=partner-b-k1 → secret KB → registry owner=partner-b
KA != KB
```

The verifier looks up the key ID, retrieves the secret, checks that the credential is active and verifies the HMAC, and then **derives the client ID/tenant from the registry**, not from an unverified assertion in the request. If A knows KA but tries to sign with `keyId=partner-b-k1`, the server uses KB to verify, so the MAC does not match.

## 3. Exact Definition of the Anti-Pattern

### 3.1. Designs Commonly Confused with Each Other

| Design | Assessment | Reason |
|---|---|---|
| One client and one verifier know the same secret for that credential | **Valid under the HMAC model**, still depends on overall system security | Inherent nature of symmetric MAC |
| Multiple gateway replicas access **one** client's secret under RBAC | Can be valid | Replicas are verifying the same credential, not issuing the secret to multiple clients |
| Each client has an independent key ID/secret in the registry | **Recommended** | Enables per-credential revocation, auditing, and permission scoping |
| All clients use a single `HMAC_SECRET` variable | **Anti-pattern** | Every client can impersonate another if identity relies on the shared key |
| Each client has its own key ID, but the secret bytes are identical | **Still an anti-pattern** | Distinct key IDs do not compensate for all parties knowing the same secret |
| The same root secret is issued to clients so they derive keys themselves | **Very risky** | A client with the root can derive other clients' keys |
| Root stays only in KMS; each client receives a derived key via a reviewed KDF | Can be designed securely, though root compromise has a large blast radius | Requires domain separation, key isolation, revocation, and separate lifecycles |
| Gateway→backend uses one internal secret for an authorized gateway group | Acceptable within a defined trust group | Do not reuse that key to directly authenticate multiple Internet clients |
| Client-side mTLS, one global HMAC key for everyone | Does not fix it automatically if HMAC is used as client identity | Requires identifying a trusted mTLS identity and binding it to the request |
| One secret per **environment** but shared across all tenants in that environment | Still carries cross-tenant risk | Separating prod/staging does not solve identity isolation between tenants |

An HMAC key **shared within a group truly defined as a single security principal** can be an intentional system choice—for example, a gateway cluster identifying itself as the same service to the backend. In that case, the API must represent the principal at the **group level** and must not assume individual members can be distinguished from the HMAC signature alone. If members require separate permissions/auditing/revocation, separate credentials must be used.

### 3.2. Anti-Pattern Variants Outside Code

- `application.yml` or an `HMAC_SECRET` environment variable injected identically into every tenant-facing client.
- A portal issues distinct key IDs per partner, but the backend looks up a single `GLOBAL_SECRET` to verify.
- A client SDK contains a hard-coded shared secret in a config file, mobile app, or publicly downloadable library.
- All integration partners are sent the same "API signing secret" via email.
- Using the same secret for production and staging, or between client HMAC and gateway-to-backend HMAC.
- A service has permission to sign every request for every client because secrets are embedded in code artifacts instead of managed via a vault.
- A `client` table has distinct rows, yet the `secret_hash`/`secret_value` column reflects the same key.
- A function `verifySignature(body, GLOBAL_SECRET)` is called for every request, followed by reading `X-Tenant-Id` as the identity.

**Do not just search for the string `GLOBAL_SECRET` in code.** A design might use a variable named `DEFAULT_SIGNING_KEY` or a secret resolved at runtime; you must inspect the **actual credential→owner→secret mapping** and the provisioning flow.

## 4. Security Consequences: From Impersonation to Cross-Tenant Access

### 4.1. Client Impersonation and Confused Deputy

Suppose A has `orders:read` permission for tenant A, and B has `orders:delete` permission for tenant B. If the gateway verifies the global HMAC and then trusts `X-Client-Id=B`:

1. A builds a canonical request with `clientId=B`, method `DELETE`, tenant B, and an arbitrary body.
2. A signs it using the valid global secret.
3. The gateway reports `authentication success` for "B".
4. Authorization sees principal B has DELETE permission on tenant B.
5. The backend may delete B's data.

Here, **authorization may have executed its logic correctly on the wrong principal**. You cannot simply claim "having Spring Security authorizeHttpRequests makes it safe": the initial `Authentication` construction flow already swapped the identity.

If the registry maps `keyId` to an owner, yet different keys hold **the same secret**, A can claim `keyId=B` and compute a valid MAC with the shared secret. Therefore, you must verify the **uniqueness of secret material across independent trust domains**.

### 4.2. Blast Radius When One Client Leaks a Secret

| Design | Client A leaks secret | Result |
|---|---|---|
| Global secret for A, B, C | A leaks K | B and C are also affected; K must be treated as compromised for all owners |
| Separate secrets KA, KB, KC | A leaks KA | Can be contained to A if the provisioning source/registry/KMS is not also compromised |
| Same root derivation key sent to A, B | A leaks root | Can compute the keys of other clients |
| KMS holds root, only issues KA to A | A leaks KA | Does not automatically leak KB; still requires investigating KMS/provisioning |
| One key shared between ingress and internal gateway | Client leaks key | Can spoof both clients or the gateway depending on how hops reuse the secret |

**Per-client secrets are not an absolute guarantee.** If the entire vault, root KMS, or admin account is compromised, the blast radius can still span many keys. The goal is to eliminate **unnecessary** dependencies between clients and enable scoping revocation to the actual impact.

### 4.3. Inability to Revoke One Client Independently

When A and B both use K, there are two bad options:

- **Do not revoke K** so B keeps working: A (or an attacker holding K) can still sign requests.
- **Revoke K** to block A: B and all other clients using K are disrupted too.

If the system only "disables clientId=A" while allowing requests claiming `clientId=B` to use K, A can still sign as B. Disabling based on a self-asserted ID is only meaningful when that ID is **tightly bound to a credential that other clients cannot use**.

Such a rotation turns into updating thousands of SDKs simultaneously, increasing the risk of unsynchronized rollouts, prolonged old-key overlap, and bypasses from a node with a stale cache.

### 4.4. Audit and Non-Repudiation: Limits of Symmetric HMAC

HMAC **does not provide non-repudiation in the asymmetric digital signature sense** because the verifier also knows the secret and can compute the MAC. Sharing a secret across multiple clients weakens attribution even further:

- A log entry "`partner-b signed the request`" lacks sufficient cryptographic evidence to distinguish A from B.
- Client A can repudiate a request attributed to A because multiple parties know key K.
- IP addresses, mTLS peer certificates, device identities, or secure logs can provide **supplementary evidence**, but require an explicit binding and trust model.
- Security events should only record the level of assurance actually achieved: "MAC verified using global credential K," without attributing a specific principal unless independent evidence exists.

If strong per-client signing proof is required such that the verifier cannot forge a client's signature, evaluate **asymmetric signatures** (each client holds a private key, the server holds the public key) or an appropriate mTLS identity with a dedicated HTTP signing contract. This is an architectural decision, not an indication that HMAC is always wrong.

### 4.5. Tenant Isolation and Authorization Failures in the Gateway

A header like `X-Tenant-Id` or `X-Verified-Client-Id` is only trustworthy if:

1. It is created or confirmed by a **trusted component** after valid identity proof.
2. It is bound by an internal MAC/signature when forwarded to the backend.
3. The backend checks audience, method, route/resource, and appropriate scopes.

If the gateway only checks a global HMAC and forwards `X-Verified-Client-Id=B`, the backend may trust a false claim stamped by the gateway. This is a **confused deputy** across a trust boundary.

## 5. HMAC Authentication Is Not Authorization

These decisions must be separated:

```mermaid
flowchart TD
    A["HTTP request with keyId, timestamp, nonce, signature"] --> B["Lookup credential by keyId"]
    B --> C{"Credential/secret/policy trustworthy?"}
    C -- "No" --> X["401 or 5xx depending on cause"]
    C -- "Yes" --> D["Canonicalize actual request + verify MAC"]
    D --> E{"MAC valid?"}
    E -- "No" --> F["401 auth failure"]
    E -- "Yes" --> G["Timestamp + atomic nonce claim"]
    G --> H{"Freshness valid?"}
    H -- "No" --> F
    H -- "Store unavailable" --> I["503/5xx fail-closed"]
    H -- "Yes" --> J["Principal from credential registry"]
    J --> K{"Scope/tenant/resource authorization"}
    K -- "Insufficient permissions" --> L["403/404 per policy"]
    K -- "Authorized" --> M["Business handler"]
```

**Never derive the principal directly from** `X-Client-Id`, `X-Tenant-Id`, or `X-Key-Id` sent by the requester before the HMAC and credential policy are verified. `keyId` only helps **locate the credential**, whereas owner/tenant/scope must come from the trusted registry.

Even after implementing per-client secrets and validating the MAC, a client may lack permissions. A request from A with a valid KA accessing B's resource must result in **403 Forbidden** or 404 under a resource-hiding policy. That is an **authorization failure**, not an HMAC error.

### 5.1. Why Rate Limiting by Self-Asserted Key ID Can Be Abused

If a gateway rate-limits requests by `X-Key-Id=B` **before the MAC passes**, an attacker can send thousands of requests with invalid MACs claiming key ID B, causing B to be throttled. With a global secret, even when the MAC passes, attributing the identity to B remains untrustworthy because multiple clients hold the key.

You should layer controls:

- Pre-authentication: limit based on ingress/network signals and a hardened parser, without treating a claimed key ID as a principal.
- Post-MAC/freshness/credential policy: enforce quotas by **verified client ID** from the registry.
- Per-tenant resource authorization: check permissions separately, not based on quota success.

## 6. How Is Anti-Replay Affected by Shared Secrets?

A valid HMAC signature can still be replayed. Protocols use a timestamp + nonce to restrict replaying signed requests. However, **nonce namespaces** and attribution become difficult to manage when all clients use a global key.

### 6.1. Namespaces Based on Unauthenticated Client IDs

A flawed design:

```text
nonce_key = "nonce:" + request.header("X-Client-Id") + ":" + nonce
```

If clients A and B share K, A can claim to be B, sign a request, and occupy B's nonce namespace. If the nonce is claimed **before** the MAC is verified, any attacker who does not even know K can consume another client's nonces.

Related mistakes:

| How the nonce key is built | Risk |
|---|---|
| `nonce:<rawXClientId>:<nonce>` | Unverified ID; easy to spoof/DoS and hard to attribute |
| `nonce:<globalKeyId>:<nonce>` | Independent clients share one namespace, risking unintended collisions |
| `nonce:<localNode>:<nonce>` | Multi-node replay bypass |
| `nonce:<credentialId>:<nonce>` with per-client credentials | Suitable when the uniqueness contract is per credential |
| `nonce:<verifiedClientId>:<audience>:<nonce>` | Suitable when uniqueness is required across multiple credentials of the same client |
| `nonce:<tenantId>:<nonce>` too broad | May collide between clients of the same tenant if not designed upfront |

With per-client credentials, namespace by **credentialId from the registry** or verified client+audience per contract. Claiming must be an **atomic** operation shared across all verifiers that need to share replay protection.

### 6.2. Atomic Claim and TTL

A Redis pattern:

```text
SET hmac:nonce:<credentialId>:<nonceDigest> 1 NX EX 630
```

Here, `NX` ensures creation only when the key does not exist, `EX` sets state retention duration, and `nonceDigest` is a bounded representation, safely hashed/formatted per policy. This is an example of **atomically claiming a nonce**; doing `GET` then `SET` introduces a race condition.

`630` seconds is only an **illustrative parameter**: choose the TTL based on the timestamp window, future/past clock skew, and safety margin. For example, if timestamps from 300 seconds in the past to 300 seconds in the future are accepted, a nonce claimed at the early edge must remain remembered until the late edge expires; the TTL must cover **future allowance + past allowance + safety margin** per contract.

- Invalid MAC: do not claim the nonce.
- Nonce already exists after a valid MAC: authentication fails with `nonce_replay`.
- Redis timeout/unknown result: **fail-closed 503/5xx**; do not treat it as definitely fresh or definitely a replay.
- Revoked key: reject immediately based on credential state, regardless of a fresh nonce.
- Operations with side effects: business idempotency is still necessary even when nonces are always fresh.

**Per-client secrets do not replace replay protection**; the two mechanisms protect different properties: **who is allowed to sign** and **how many times a proof is accepted**.

## 7. Configuration Mistake: Separate Key IDs, Same Secret

A configuration that easily fools reviewers:

```yaml
# UNSAFE: illustrative example, do not use in production.
clients:
  partner-a:
    key-id: partner-a-k1
    secret-ref: vault/shared/global-hmac-secret
  partner-b:
    key-id: partner-b-k1
    secret-ref: vault/shared/global-hmac-secret
  partner-c:
    key-id: partner-c-k1
    secret-ref: vault/shared/global-hmac-secret
```

On the surface, there are three key IDs. Yet all three `secret-ref` entries point to the exact same secret. Partner A knows the secret issued to them and can forge signatures under key ID B; the verifier fetches secret B, which is in fact also K.

Replace this with an isolated mapping:

```yaml
# DESIGN EXAMPLE, contains no plaintext secrets.
credentials:
  partner-a-k1:
    credential-id: cred-a-1
    owner-client-id: partner-a
    tenant-id: tenant-a
    algorithm: HMAC-SHA256
    canonical-version: HMAC-REQ-1
    secret-ref: vault/clients/partner-a/cred-a-1
    state: ACTIVE
    audience: orders-api
  partner-b-k1:
    credential-id: cred-b-1
    owner-client-id: partner-b
    tenant-id: tenant-b
    algorithm: HMAC-SHA256
    canonical-version: HMAC-REQ-1
    secret-ref: vault/clients/partner-b/cred-b-1
    state: ACTIVE
    audience: orders-api
```

This is an illustrative schema, not a configuration file automatically recognized by Spring Security. The goal is to give each `keyId` a distinct credential and **independent secret bytes**, while **principal/tenant** are derived from metadata after authentication succeeds.

### 7.1. Preventing Accidental Duplicate Secret Issuance

Provisioning should:

1. Generate an independent random secret using a CSPRNG/KMS for each credential with sufficient entropy (e.g., at least 256 bits for HMAC-SHA256).
2. Never clone a secret from one partner's or environment's template to another partner.
3. Never use the same predictable seed/counter to generate keys.
4. Record owner/tenant/audience/algorithm/version/rotation state metadata and audit provisioning.
5. Run automated checks to detect `secretRef` pointing to the same object across **different owners/trust boundaries**.
6. If duplicate **material** detection is needed even when `secretRefs` differ, perform it inside the secret store or a privileged, restricted workflow; never expose plaintext or secret hashes on dashboards.
7. Treat key sharing as a **formal exception** when a genuine group principal exists, complete with owner/risk acceptance, rather than implicitly normalizing system-wide sharing.

For high-entropy secrets, a safe fingerprint for duplicate checking can be computed via mechanisms inside a vault/HSM or via HMAC with a protected **dedicated audit key**, outputting only a duplicate/non-duplicate signal to admins. Do not place fingerprints into public telemetry. Do not build your own table of plaintext secrets or hashes of low-entropy secrets and treat that as protection.

## 8. Java 17: Anti-Pattern in an HMAC Verifier

An intentionally **insecure** example:

```java
// ANTI-PATTERN — do not copy into production.
final class SharedSecretAuth {
    private static final byte[] GLOBAL_SECRET = loadOneSecretForAll();

    AuthenticatedClient authenticate(HttpRequest req) {
        byte[] canonical = canonicalize(req);
        if (!verifyHmac(GLOBAL_SECRET, canonical,
                        req.header("X-Signature"))) {
            throw new UnauthorizedException();
        }

        // Dangerous: clientId is an arbitrary claim from anyone knowing K.
        return new AuthenticatedClient(req.header("X-Client-Id"));
    }
}
```

Even if `X-Client-Id` is included in the canonical string, the problem remains: **A knowing K can sign client ID B**. If key IDs are separate yet `loadOneSecretForAll()` still returns a shared K, the problem is unchanged.

Another anti-pattern:

```java
// WRONG: whoever claims any tenant gets assigned that tenant after global MAC.
Authentication authentication = new UsernamePasswordAuthenticationToken(
        request.getHeader("X-Tenant-Id"),
        null,
        List.of(new SimpleGrantedAuthority("SCOPE_orders:delete")));
```

There are **two** flaws here: the principal comes from a header not bound to an isolated owner, and granted authorities are hard-coded rather than derived from the registry/policy. Fixing HMAC while still granting overly broad scopes leaves authorization broken.

## 9. Proper Design: One Secret Per Credential, Identity from Registry

### 9.1. Recommended Architecture

```mermaid
flowchart LR
    A["Client A (KA)"] -- "keyId A + HMAC(KA)" --> G["Gateway HMAC verifier"]
    B["Client B (KB)"] -- "keyId B + HMAC(KB)" --> G
    G --> R["Credential registry / vault"]
    G --> N["Atomic nonce store"]
    G -- "principal A/B after authentication" --> P["Authorization policy"]
    P --> H["Business handler"]
    G -- "re-sign with gateway key KG" --> D["Backend HMAC verifier"]
```

Invariants:

- **KA, KB, and KG are independent**; never issue the gateway secret to clients.
- `keyId A` and `keyId B` specify the credential to look up, not a proven principal.
- The registry stores `ownerClientId`, `tenantId`, `state`, `algorithm`, `canonicalVersion`, `audience`, `scope policy`, and `secret reference`.
- HMAC is computed over the **actual method/raw URI/body bytes** per the contract at the verification point.
- Timestamp + nonce are MAC-protected and checked/claimed atomically.
- The principal is created only after all authentication checks pass.
- Authorization checks the exact client/tenant/scope/resource; never grant full access simply because authentication succeeded.
- The gateway re-signs requests across another trust boundary with its own gateway secret after any rewrites; the backend verifies the actual outbound request received.

### 9.2. Recommended Credential Metadata

| Field | Example | Why is it needed? |
|---|---|---|
| `credentialId` | `cred-b-17` | Immutable internal identifier for audit/nonce namespaces |
| `keyId` | `partner-b-k3` | Selects credential on the wire; must never be implicitly trusted as identity |
| `ownerClientId` | `partner-b` | Trusted owner principal from registry |
| `tenantId` | `tenant-b` | Data and authorization boundary |
| `secretRef` | `vault/partner-b/cred-b-17` | Manages secrets via vault, avoiding keys in config |
| `algorithm` | `HMAC-SHA256` | Enforces fixed algorithm per credential |
| `canonicalVersion` | `HMAC-REQ-1` | Avoids parser ambiguity during protocol upgrades |
| `audience` | `orders-api` | Blocks reusing the same key on the wrong service/hop |
| `state` | `ACTIVE`, `SUSPENDED`, `REVOKED` | Revocation/rotation lifecycle |
| `notBefore`, `expiresAt` | UTC instants | Bounds credential validity |
| `policyRevision` | `105` | Manages cache freshness and cutover |
| `scopes` | `orders:read` | Used exclusively to build authorization policy, never self-asserted by client |

**It is not required to create a new TCP connection per HTTP request.** Keep-alive/HTTP/2 can reuse connections, but each request must verify credential, HMAC, timestamp, and nonce independently; never cache `authenticated=true` per socket.

## 10. Java 17 Example: Verifying MAC with Per-Client Secrets

The code below is a **self-contained core model** to verify client/key binding. It does not replace a full Spring Security filter, has no networking, and does not implement repository/vault access, timestamp checking, a nonce store, or authorization. Those steps are described separately in the pipeline in the next section.

### 10.1. Canonical Request and Credential

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record SignedHttpRequest(
        String method,
        String rawPath,
        String rawQuery,
        String keyId,
        String timestamp,
        String nonce,
        byte[] body,
        String signature) {
}

record MacVerifiedCredential(
        String credentialId,
        String ownerClientId,
        String tenantId) {
    // Only proves MAC with credential; not yet an authenticated principal.
}

final class HmacCredential {
    private final String credentialId;
    private final String keyId;
    private final String ownerClientId;
    private final String tenantId;
    private final boolean active;
    private final byte[] secret;

    HmacCredential(String credentialId, String keyId,
            String ownerClientId, String tenantId,
            boolean active, byte[] secret) {

        this.credentialId = Objects.requireNonNull(credentialId);
        this.keyId = Objects.requireNonNull(keyId);
        this.ownerClientId = Objects.requireNonNull(ownerClientId);
        this.tenantId = Objects.requireNonNull(tenantId);
        this.active = active;
        this.secret = Arrays.copyOf(
                Objects.requireNonNull(secret), secret.length);
        if (secret.length < 32) {
            throw new IllegalArgumentException("Weak test key material");
        }
    }

    String credentialId() { return credentialId; }
    String keyId() { return keyId; }
    String ownerClientId() { return ownerClientId; }
    String tenantId() { return tenantId; }
    boolean active() { return active; }

    byte[] computeMac(byte[] canonicalBytes) {
        try {
            // Create a new Mac per request; Mac is not thread-safe.
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(canonicalBytes);
        } catch (GeneralSecurityException failure) {
            // Production: this is a server/config error, not a bad MAC.
            throw new IllegalStateException("HMAC provider unavailable",
                    failure);
        }
    }
}

interface HmacCredentialRepository {
    // Missing credential => Optional.empty().
    // Registry outage must throw a dedicated exception mapped to 503/5xx.
    Optional<HmacCredential> findByKeyId(String keyId);
}

final class HmacV1Canonical {
    private static final Set<String> METHODS = Set.of(
            "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE");

    static byte[] bytes(SignedHttpRequest r) {
        Objects.requireNonNull(r);
        if (!METHODS.contains(r.method())) {
            throw new IllegalArgumentException("Unsupported method");
        }
        String path = Objects.requireNonNull(r.rawPath());
        String query = r.rawQuery() == null ? "" : r.rawQuery();
        if (!path.startsWith("/")) {
            throw new IllegalArgumentException("Invalid path");
        }

        String keyId = requiredToken(r.keyId());
        String timestamp = requiredToken(r.timestamp());
        String nonce = requiredToken(r.nonce());
        rejectCRLF(path);
        rejectCRLF(query);

        byte[] digest;
        try {
            digest = MessageDigest.getInstance("SHA-256")
                    .digest(Objects.requireNonNull(r.body()));
        } catch (GeneralSecurityException failure) {
            throw new IllegalStateException(failure);
        }

        String canonical = String.join("\n",
                "HMAC-REQ-1",
                r.method(),
                path,
                query,
                keyId,
                timestamp,
                nonce,
                HexFormat.of().formatHex(digest));

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static String requiredToken(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9._-]{1,128}")) {
            throw new IllegalArgumentException("Invalid signing token");
        }
        return value;
    }

    private static void rejectCRLF(String value) {
        if (value.indexOf('\r') >= 0 || value.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("CRLF in signed field");
        }
    }
}
```

**Why does the example use `class HmacCredential` instead of a `record` holding the secret?** A `record` typically generates `toString()` and accessors, making it easy to accidentally leak the key when logging objects or expose mutable array references. The class above provides no secret getter or `toString()`; it copies the input array and only allows computing MACs. This is **not yet production key management**: the JVM still holds key bytes on the heap, copies may exist, and secret retrieval/expiry/caching/zeroization must be designed around vault/KMS and access controls.

A real system should not keep every customer's secrets permanently in RAM if unnecessary. Each verifier should only access the secrets it needs according to permissions and an approved caching strategy, with freshness upon revocation.

### 10.2. MAC Verification Without Reading Principal from Headers

```java
final class IsolatedHmacMacVerifier {
    private final HmacCredentialRepository repository;

    IsolatedHmacMacVerifier(HmacCredentialRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    Optional<MacVerifiedCredential> verifyMac(
            SignedHttpRequest request) {
        // Request signs metadata including keyId, method, raw URI, nonce, body.
        // Source of principal = registry, not X-Client-Id.
        Optional<HmacCredential> resolved =
                repository.findByKeyId(request.keyId());

        if (resolved.isEmpty()) {
            return Optional.empty();
        }
        HmacCredential credential = resolved.get();
        if (!credential.active()
                || !credential.keyId().equals(request.keyId())) {
            return Optional.empty();
        }

        // Header/method/body/raw URI limits must be enforced
        // before reaching core per the HTTP contract.
        byte[] canonical;
        try {
            canonical = HmacV1Canonical.bytes(request);
        } catch (IllegalArgumentException invalid) {
            return Optional.empty();
        }

        byte[] received;
        try {
            String signature = Objects.requireNonNull(
                    request.signature());
            // HMAC-SHA256 = 32 bytes = 43 Base64URL chars no-padding.
            if (signature.length() != 43) {
                return Optional.empty();
            }
            received = Base64.getUrlDecoder().decode(signature);
            if (received.length != 32) {
                return Optional.empty();
            }
            // This contract only accepts canonical Base64URL without padding.
            if (!Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(received).equals(signature)) {
                return Optional.empty();
            }
        } catch (IllegalArgumentException | NullPointerException invalid) {
            return Optional.empty();
        }

        byte[] expected = credential.computeMac(canonical);
        if (!MessageDigest.isEqual(expected, received)) {
            return Optional.empty();
        }

        return Optional.of(new MacVerifiedCredential(
                credential.credentialId(),
                credential.ownerClientId(),
                credential.tenantId()));
    }
}
```

**Important limitations of this class:**

- `verifyMac` only checks **the MAC and the active flag in the fixture**. A `MacVerifiedCredential` result **does not** complete authentication: production must also verify credential audience/expiry, policy revision, timestamp window, and atomic nonce claim before creating a Spring Security `Authentication`.
- Do not let `Optional.empty()` mask registry outage errors: the repository should throw a dedicated infrastructure exception, mapped by the handler to **503/5xx fail-closed**.
- Under a key-existence oracle threat model, a dummy-key work path can be added for unknown/revoked credentials to reduce timing differences; never allow the dummy key to produce a principal.
- `MessageDigest.isEqual` is used on the raw MAC to avoid early-exit custom comparators. Signature length/Base64 checks and lookup can still introduce timing differences; dedicated timing testing is needed.
- Policy/canonical verification time is not tied to client-asserted `X-Client-Id`. There is **no need** to accept a client ID header when the server can derive identity from the credential.
- If clients migrate algorithms/canonical versions, algorithm and version must be bound to the credential/contract. Never pass an uncontrolled `alg` header into `Mac.getInstance` and never try multiple algorithms and pick whichever matches.
- `HmacV1Canonical` uses an illustrative canonical form; Spring does not automatically normalize raw path/query/body identically. You must test proxy rewrites, percent-encoding, duplicate signed headers, and actual body bytes.

### 10.3. Practical Pipeline with Nonce and Authorization

```text
HTTP parser / trust boundary
  → limit method/path/header/body size, reject ambiguous framing
  → read keyId from header to look up credential
  → registry OK? (timeout → 503)
  → credential state/audience/algorithm/version/policy revision
  → canonical(actual method, raw URI, signed headers, body bytes)
  → compute HMAC with looked-up credential secret
  → constant-time MAC comparison
  → signed timestamp in allowed window
  → atomic claim nonce by credential/verified owner (Redis SET NX TTL)
  → build principal from registry ownerClientId/tenantId/scopes
  → authorize(request.method, route, tenant, resource, scopes)
  → controller/business handler
```

Never include a step "build principal from `X-Client-Id`" in the pipeline. If the MAC fails, the nonce is not claimed. If the nonce claim fails due to Redis timeout, the request must not proceed. For gateway re-signing, each hop has its own credential/audience.

## 11. JUnit 5: Proving Shared Secrets Allow Impersonation

### 11.1. Controlled Test Fixture

In these unit tests, two principals are simulated in memory, **without calling a real API**. The test intentionally assigns the same secret to A and B to demonstrate the anti-pattern, and then assigns independent secrets to prove isolation.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class SharedSecretAntiPatternTest {
    private static final byte[] GLOBAL = bytes(
            "0123456789abcdef0123456789abcdef");
    private static final byte[] KEY_A = bytes(
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA");
    private static final byte[] KEY_B = bytes(
            "BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB");

    private static byte[] bytes(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    private static HmacCredential credential(
            String keyId, String owner, String tenant, byte[] secret) {
        return new HmacCredential(
                "cred-" + keyId, keyId, owner, tenant, true, secret);
    }

    private static SignedHttpRequest unsignedForB() {
        return new SignedHttpRequest(
                "GET",
                "/api/tenants/tenant-b/orders/42",
                "mode=full",
                "partner-b-k1",
                "1795852800",
                "nonce-new-001",
                new byte[0],
                "");
    }

    private static SignedHttpRequest signedBy(
            SignedHttpRequest unsigned, HmacCredential signer) {
        byte[] canonical = HmacV1Canonical.bytes(unsigned);
        String signature = java.util.Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(signer.computeMac(canonical));
        return new SignedHttpRequest(
                unsigned.method(), unsigned.rawPath(),
                unsigned.rawQuery(), unsigned.keyId(),
                unsigned.timestamp(), unsigned.nonce(),
                unsigned.body(), signature);
    }

    @Test
    void globalSecretLetsClientASignAsClientB() {
        HmacCredential credentialA = credential(
                "partner-a-k1", "partner-a", "tenant-a", GLOBAL);
        HmacCredential credentialB = credential(
                "partner-b-k1", "partner-b", "tenant-b", GLOBAL);

        Map<String, HmacCredential> registry = Map.of(
                credentialA.keyId(), credentialA,
                credentialB.keyId(), credentialB);

        IsolatedHmacMacVerifier verifier = new IsolatedHmacMacVerifier(
                keyId -> Optional.ofNullable(registry.get(keyId)));

        // A holds GLOBAL and chooses keyId B in the canonical request.
        SignedHttpRequest forged = signedBy(
                unsignedForB(), credentialA);

        Optional<MacVerifiedCredential> result =
                verifier.verifyMac(forged);

        // This assertion proves the system IS VULNERABLE:
        assertTrue(result.isPresent());
        assertEquals("partner-b", result.get().ownerClientId());
        // Must not be treated as a safety certification! This test proves the flaw.
    }

    @Test
    void uniqueSecretsRejectClientATryingToSignAsB() {
        HmacCredential credentialA = credential(
                "partner-a-k1", "partner-a", "tenant-a", KEY_A);
        HmacCredential credentialB = credential(
                "partner-b-k1", "partner-b", "tenant-b", KEY_B);

        Map<String, HmacCredential> registry = Map.of(
                credentialA.keyId(), credentialA,
                credentialB.keyId(), credentialB);

        IsolatedHmacMacVerifier verifier = new IsolatedHmacMacVerifier(
                keyId -> Optional.ofNullable(registry.get(keyId)));

        SignedHttpRequest forged = signedBy(
                unsignedForB(), credentialA);

        assertTrue(verifier.verifyMac(forged).isEmpty());
    }

    @Test
    void legitimateBWithOwnSecretPassesTheMacCheck() {
        HmacCredential credentialB = credential(
                "partner-b-k1", "partner-b", "tenant-b", KEY_B);

        IsolatedHmacMacVerifier verifier = new IsolatedHmacMacVerifier(
                keyId -> "partner-b-k1".equals(keyId)
                        ? Optional.of(credentialB)
                        : Optional.empty());

        SignedHttpRequest fromB = signedBy(
                unsignedForB(), credentialB);

        assertEquals("partner-b",
                verifier.verifyMac(fromB).orElseThrow().ownerClientId());
        // Separate timestamp/nonce and authorization checks are still required afterward.
    }

    @Test
    void revokedCredentialMustFailEvenWithMatchingMac() {
        HmacCredential revokedB = new HmacCredential(
                "cred-b", "partner-b-k1", "partner-b", "tenant-b",
                false, KEY_B);
        IsolatedHmacMacVerifier verifier = new IsolatedHmacMacVerifier(
                keyId -> Optional.of(revokedB));

        SignedHttpRequest signed = signedBy(
                unsignedForB(), revokedB);

        assertTrue(verifier.verifyMac(signed).isEmpty());
    }
}
```

**Explanation of the first test:** `assertTrue(result.isPresent())` intentionally proves the **shared-secret flaw** in the anti-pattern model, not an acceptance test expecting production to behave that way. The isolation test in the second case and the positive control in the third case reflect what we want to guarantee after migration.

Each test uses a fixed timestamp because it only measures **cryptographic MAC binding**; end-to-end tests with timestamp/nonce validation must use a fake clock or fresh timestamps/nonces. The test data above is **test-only**; never use it in production and never commit real secrets.

### 11.2. A Security Regression Test Should Have Both Sides

```text
GIVEN:
  - credential A active, secret KA
  - credential B active, secret KB, KA != KB
  - B has access permission to tenant B
WHEN:
  - A builds a canonical request with keyId B and tenant B
  - A signs with KA
THEN:
  - server looks up B → computes expected HMAC with KB
  - MAC mismatch → public 401
  - authenticated principal B is NOT created
  - authorization/handler does NOT run
  - nonce of the invalid-MAC request is NOT claimed

CONTROL:
  - B signs an equivalent request with KB, valid timestamp/nonce
  - MAC passes, nonce claim succeeds
  - authorization decides actual permissions
```

With only a negative test, a verifier that always returns false would still pass. The positive control ensures the verifier actually accepts valid credentials. If the route does not allow B to view the resource yet, authorization returns 403/404 per policy and must **not** be treated as a MAC error.

## 12. Operational Consequences: Rotation, Revocation, Support, and Observability

### 12.1. Rotating One Client Becomes System-Wide Rotation

When global K is leaked from A, the proper action is to treat **all clients using K** as affected, not only A. Issuing a new global K to everyone merely repeats the anti-pattern and sets up the next crisis.

The response plan should:

1. Inventory all clients/key IDs/tenants/routes/hops/regions using K.
2. Audit read access to the secret store and the root cause of the leak; if the control plane is compromised, do not issue new keys over that channel.
3. Block or revoke K according to the severity of compromise; do not keep an overlap for a compromised key merely to avoid downtime.
4. Issue **each client an independent new secret** along with a new key ID.
5. Distribute via an authenticated channel/portal with RBAC; never send via regular chat/email.
6. Measure verified new traffic, negative old-key tests, and applied policy revisions across all gateways/backends/DR.
7. Remove the global secret from configs, vaults, CI, code, and backups in accordance with retention and evidence procedures.
8. Check every direct backend path or legacy route that still accepts K.

If the global secret **has not been compromised** and migration is a planned improvement, a bounded temporary overlap period may be used, provided you recognize **the entire group can still impersonate one another during the overlap**. Never declare tenant isolation achieved until the global secret is completely blocked.

### 12.2. Auditing "Valid Signature" Is Insufficient for Accountability

With a global secret, a log entry:

```json
{
  "requestId": "req-8fd3",
  "keyId": "global-v1",
  "claimedClientId": "partner-b",
  "macResult": "MATCHED",
  "authResult": "SUCCESS"
}
```

does not prove `partner-b` was the actor. The label `authResult=SUCCESS` may only mean the **group credential** passed; if `verifiedClientId=partner-b` is logged based on the claim, the event carries false confidence.

After migration, a more useful event:

```json
{
  "requestId": "req-9e11",
  "credentialId": "cred-b-17",
  "keyId": "partner-b-k3",
  "verifiedClientId": "partner-b",
  "tenantId": "tenant-b",
  "credentialState": "ACTIVE",
  "authResult": "SUCCESS",
  "authorizationResult": "ALLOWED",
  "routeTemplate": "/api/orders/{id}"
}
```

This still does not prove which human at B pressed the button; the event proves the request was bound to **B's credential**, not non-repudiation. B's HMAC secret could have leaked or B's machine could be compromised. Attribution requires combining audit logs, device/network signals, and investigation.

**Never log raw secrets, expected MACs, raw signatures, nonces, or canonical requests containing PII**, even during investigations. You may retain request ID, credential ID, bounded internal reasons, and hop in a protected event store under RBAC/retention.

### 12.3. Quotas and Monitoring by Verified Identity

Appropriate metrics:

| Metric / event | Meaning |
|---|---|
| `hmac_auth_decisions_total{hop,outcome,reason}` | Track HMAC success/failure by a bounded set of reasons |
| `hmac_credentials_active_total{algorithm,region}` | Inventory of active credentials excluding secret material |
| `hmac_legacy_shared_key_usage_total` | Requests authenticated with group/global credentials during migration |
| `hmac_new_isolated_key_usage_total` | New requests authenticated with per-client credentials |
| `hmac_credential_revocations_total{reason}` | Revocation outcomes by bounded internal reason |
| `hmac_nonce_claim_total{result,hop}` | Claimed/replay/error, without confusing Redis failures |
| `hmac_policy_revision_lag_seconds` | Delay in applying revocations across gateways/backends |
| Protected security event store | Per-client analysis and historical key mappings with RBAC |

**Do not use key IDs, arbitrary client IDs, raw URIs, signatures, nonces, or request IDs as Prometheus labels.** If per-partner reporting is needed, aggregate from a controlled event store; assign `verifiedClientId` only after proper proof.

## 13. Migration: From Global Secret to Per-Client Credentials

### 13.1. Low-Surprise Roadmap

```mermaid
flowchart LR
    A["INVENTORY: locate all global K usages"] --> B["PREPARE: per-client registry, SDK, gateway"]
    B --> C["ISSUE: independent KA/KB/KC, new key IDs"]
    C --> D["CANARY: test new keys, authz/nonce/route"]
    D --> E["CUTOVER: clients migrate, block global K"]
    E --> F["VERIFY: all-region old denied, new accepted"]
    F --> G["REMOVE: delete legacy code and secret K"]
```

**If K is compromised**, the top priority is containment: block the old key before or in parallel with issuing new ones, accepting controlled disruption. Do not prolong exposure of a compromised K just for a smooth canary.

### 13.2. Every Phase Needs Clear Decisions

| Phase | Action | Completion evidence |
|---|---|---|
| Inventory | List every place knowing/issuing K: owner, environment, route, gateway/backend, DR | Reviewed scope list |
| Prepare | Add credential registry and derive principal from registry | Cross-client deny tests, positive control |
| Issue | Generate independent KA, KB, KC via CSPRNG/KMS | Distinct secret refs, no plaintext in logs/CI |
| Delivery | Deliver keys via authenticated portal/secret manager | Owner ACK + access audit |
| Client cutover | Signer picks the right per-client keyId+secret on every attempt | Verified traffic using new keys |
| Enforce | Disable acceptance of global K on all routes/nodes | Old valid-MAC negative tests FAIL at verifier |
| Cleanup | Remove legacy configs/keys post-retention, update backups/DR | No direct bypasses or stale caches |
| Close | Monitor success/401/403/5xx, close incident/migration | Approval + test matrix and audit evidence |

**Do not measure completion by the number of new keys created.** A client may have received the new secret while a cron job or secondary region still signs with global K. Rely on **verified new traffic**, owner confirmation, sufficient observation window, and canary old-key rejection.

### 13.3. A "Dual Key Period" Needs Safe Boundaries

During a **non-compromise** migration, the verifier may temporarily accept:

- Legacy global K, strictly for a very limited set of routes/operations and with a hard deadline;
- New KA/KB/KC per distinct owner, scope, tenant, and audience.

However, if legacy K remains accepted for operations that can affect B, A can still impersonate B using global K. Risk-reduction measures:

1. **Do not grant new tenant privileges to the legacy group credential.**
2. Restrict legacy routes to low-sensitivity operations; never authorize based on self-asserted client IDs.
3. Treat the global credential as **a single group principal** with no tenant distinction; if a business API requires tenant isolation, block legacy immediately on that route.
4. Set a concrete deadline; allow no fallback from new credentials to K.
5. Separate legacy traffic/metrics from per-client traffic; alert if old usage persists post-cutover.
6. Never issue old K to new clients; onboarding always uses isolated credentials.
7. After revoking K, do not re-enable it for an unmigrated SDK without Security review.

### 13.4. Migrating APIs Step-by-Step Without "Trusting Claims"

A common mistake:

```text
If keyId startsWith("new-"): verify per-client
Else: verify global secret and trust X-Client-Id
```

The legacy branch still allows impersonation and can become a permanent route bypass. Instead:

```text
If keyId is a registered per-client credential:
    verify with its unique secret
    principal = registry owner
Else if keyId is an explicitly allowed legacy group credential:
    verify global HMAC under restricted group policy
    principal = LEGACY_SHARED_GROUP
    deny tenant-scoped or privileged routes
Else:
    authentication failure
```

If the legacy group still needs to attribute requests to a specific partner, there must be **independent trusted identity proof** (for instance, a verified mTLS identity bound to the partner), not `X-Client-Id` alone. This is a bridging measure requiring security review; it does not turn a global HMAC into per-client proof.

## 14. Secret Provisioning and Credential Lifecycle

### 14.1. Independent Key Generation

A proper credential issuance flow:

```text
Authenticated partner admin / approved service owner
  → authorized credential issuance request
  → create new keyId (public identifier)
  → generate new secret via CSPRNG/KMS (not derived from clientId/time)
  → write secret to vault with narrow access policy
  → write owner/tenant/algorithm/audience/expiry/state metadata
  → record audit: who, when, why, operationId
  → one-time secret delivery or retrieval via secure portal
  → client signer update + signed canary
```

Secrets must not be sent via query parameters, support tickets, regular chat, plain-text email, or public API responses. Partners should not need to send their secret back to prove configuration; they can send a signed test request using their secret to an authorized test environment.

### 14.2. Never Use Predictable Data as a Secret

```java
// WRONG: predictable strings are not high-entropy secrets.
String bad1 = "hmac-" + clientId;
String bad2 = clientId + "-" + System.currentTimeMillis();
String bad3 = "my-company-api-shared-secret";
```

Java 17 test key generation code:

```java
import java.security.SecureRandom;
import java.util.Arrays;

final class KeyMaterialExample {
    private static final SecureRandom RNG = new SecureRandom();

    static byte[] newIndependentKey() {
        byte[] key = new byte[32]; // 256 bits
        RNG.nextBytes(key);
        return key;
    }

    static void testOnly() {
        byte[] keyA = newIndependentKey();
        byte[] keyB = newIndependentKey();
        try {
            if (Arrays.equals(keyA, keyB)) {
                throw new AssertionError("Unexpected key collision");
            }
            // Production: store securely in vault under separate credentials.
            // NEVER print bytes, Base64, or key fingerprints to logs.
        } finally {
            Arrays.fill(keyA, (byte) 0);
            Arrays.fill(keyB, (byte) 0);
            // JVM wipe is best effort; other copies may still exist.
        }
    }
}
```

The purpose is to illustrate **independent keys**. Production should use a policy-governed provisioning service/KMS, rather than letting arbitrary services generate keys and distribute them over unverified channels.

### 14.3. Independent Rotation and Revocation Freshness

With independent KA, KB, and KC:

- Partner A can rotate KA → KA2 while B/C continue operating.
- A leaked key A can be revoked immediately without forcing B/C to update.
- Credential A old/new overlap only when policy allows, never prolonged if compromised.
- Registry `ACTIVE/REVOKED` state and revision/freshness must be enforced across all verifiers, including DR.
- Open keep-alive/HTTP2 connections must not keep "A authenticated" for new requests after revocation.

If a gateway still caches `ACTIVE` for a revoked key, that is a separate yet severe problem; isolating keys only reduces the blast radius, whereas **revocation propagation** must have SLO/consistency guarantees and negative tests.

## 15. Gateway/Proxy: One Secret Per Trust Boundary

In a gateway architecture:

```mermaid
sequenceDiagram
    participant A as Client A (KA)
    participant G as Gateway
    participant B as Backend
    participant R as Credential registry
    A->>G: X-Key-Id=A + HMAC(KA)
    G->>R: Lookup credential A
    R-->>G: KA secret handle, owner=A, tenant=A
    G->>G: Verify MAC, timestamp, atomic nonce
    G->>G: Build trusted principal A
    G->>G: Rewrite raw URI/body per contract
    G->>B: HMAC(KG) + signed claim client A
    B->>B: Verify gateway key KG, audience, nonce
    B->>B: Authorization for verified A/tenant/resource
    B-->>G: Response
    G-->>A: Response
```

Three principles:

1. **KA is not KG.** Never issue the gateway secret to Internet clients and never use a client secret to re-sign internal requests.
2. If the gateway alters the method, raw path/query, or body bytes, verify the client's signature **before** transforming and sign outbound **after** transforming per the backend contract; never retain the old HMAC over new bytes.
3. The backend must not blindly trust `X-Verified-Client` headers sent from the Internet; the gateway must strip spoofed headers and generate signed claims per the internal contract.

### 15.1. Can an Internal Gateway Key Be Shared?

If multiple gateway instances jointly make requests **under one controlled service identity**, they may share a service credential under a reviewed design. When per-instance auditing/revocation or reduced blast radius between workloads is required, use **per-service/per-workload credentials**; do not treat "gateway group" as a reason to issue a global client secret.

Identity semantics are crucial: an internal key shared across a trust group cannot distinguish individual group members from the MAC alone; if the application needs to distinguish them, issue separate keys or workload identities.

### 15.2. When Proxies Alter Headers, Algorithm Confusion Can Occur

A proxy may normalize headers, change URL encoding, compress bodies, or duplicate `X-Key-Id`. The verifier must:

- Reject duplicate signing headers or apply clearly standardized rules tested end-to-end.
- Pin algorithm and canonical version in the credential registry; never use a self-asserted `X-Alg` as policy.
- Sign the actual method/URI/body at the **verification point**; if translation is needed, the gateway re-signs with an internal key.
- Enforce header/body size limits and parse HTTP framing consistently to prevent request smuggling.
- Ensure client A cannot alter key ID/tenant/audience across a hop without a new MAC.

Signing the key ID into the canonical string remains good practice, but **does not replace secret separation**.

## 16. Testing Spring Security at the Request Boundary

### 16.1. Spring MVC / Servlet

A custom `OncePerRequestFilter` can:

1. Read HMAC headers and canonical inputs within bounds.
2. Look up the credential from the registry and check policy.
3. Verify the MAC/body hash.
4. Check timestamp + atomic nonce.
5. Create `Authentication` with principal/scopes from the registry.
6. Allow the request to proceed to authorization.

Note: when a custom filter runs before `ExceptionTranslationFilter`, authentication failures must be properly mapped via `AuthenticationEntryPoint`; do not throw unchecked exceptions that return an HTML 500. `SecurityContextHolder` is a request/thread-scoped context integrated with the framework, not a static global or connection-wide principal holder.

### 16.2. Spring WebFlux

An `AuthenticationWebFilter` or custom `WebFilter` uses per-request Reactor Context, never caching the principal per Netty channel. If the body is signed, hash the actual received body bytes, bound memory/backpressure, and replay the body downstream appropriately. Do not call `block()` or manually `subscribe()` inside the filter; Redis/credential lookups need reactive drivers or bounded-scheduler offloading for blocking I/O.

### 16.3. MockMvc/WebTestClient End-to-End Intent

```text
GIVEN:
  - keyId A, secret KA, registry principal=A/tenant=A
  - keyId B, secret KB, registry principal=B/tenant=B
  - A's scope only allows tenant A
WHEN:
  A signs a request with keyId B using KA (fresh nonce)
THEN:
  verifier looks up B, expected MAC under KB
  generic HTTP 401, no principal created, backend not called
  nonce not claimed because MAC is invalid

WHEN:
  A signs a request with keyId A using KA, requesting tenant B
THEN:
  MAC/timestamp/nonce pass
  principal=A created from registry
  authorization 403/404 per policy; B's data untouched

WHEN:
  B signs a request with keyId B using KB, requesting tenant B
THEN:
  authentication passes; authorization follows B's permissions
```

If the first scenario returns `405` because the route does not support the method, or `401` due to an expired timestamp, the test **does not prove** isolation. Choose a route where the verifier runs, use a fake clock or fresh timestamp and an unused nonce. Use a spy/service recorder to verify the handler is not invoked and the DB/outbox remains unchanged.

## 17. Error Contract and Client Support

A public error contract can define:

| Case | HTTP | Meaning |
|---|---:|---|
| Unknown key, revoked key, wrong MAC, key/algorithm mismatch | **401** | No valid authentication proof |
| Valid MAC + invalid timestamp or nonce replay | **401** | Invalid freshness |
| Authenticated principal lacking tenant/resource permission | **403** (or 404 per policy) | Authorization denied |
| Credential registry/nonce store unavailable | **503/5xx** | Unable to verify; fail-closed |
| Request body exceeds limit | **413** | Input limit |
| Gateway/backend timeout | **502/504/503** by cause | Infrastructure failure, not disguised as invalid HMAC |
| Rate limit | **429** | Throttling |

Example unified 401:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="partner-api"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-test-7a2c

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-test-7a2c"
}
```

`HMAC` is an **API-defined** authentication scheme that should be documented for clients. Public responses should not say "partner-b key exists, but secret does not match" as that creates a key-existence oracle. Internally, reasons can be logged using a bounded enum, while ensuring secrets, expected MACs, and raw bodies are never logged.

**Do not use HTTP 401 to report Redis timeout errors**: if the nonce cannot be checked, the request must be blocked due to unavailable infrastructure, and clients need to know it is not their secret at fault. Conversely, do not allow clients with wrong MACs to retry endlessly via 5xx responses.

## 18. Audit and Telemetry: Detecting the Anti-Pattern in Practice

### 18.1. Safe Inventory

A Security-approved offline job can inventory:

```text
For each HMAC credential in authoritative registry:
  collect credentialId, owner, tenant, audience,
          algorithm, keyId, secretRef, state and policyRevision

  for distinct security owners:
      flag references to the same secret object
      flag known reused key material from authorized secret-store checks
      flag deployment templates injecting a global secret

  report only affected credential IDs, scope and remediation owners
  NEVER export plaintext secrets
```

If operators only have metadata read permissions, they can still check for duplicate `secretRef` values. If distinct secret refs point to the same bytes, only the secret store or a dedicated privileged audit workflow should verify that—never build a dashboard displaying arbitrary hashes/fingerprints.

### 18.2. SQL Check for Reused `secretRef`

Assuming the registry has an `hmac_credential` table with `credential_id`, `owner_client_id`, `secret_ref`, and `state`:

```sql
-- Checks metadata only; does not read secret bytes.
-- Must be combined with lineage/aliases because two different secretRefs
-- can still resolve to the same secret material.
SELECT secret_ref,
       COUNT(DISTINCT owner_client_id) AS owner_count,
       COUNT(*) AS credential_count
FROM hmac_credential
WHERE state = 'ACTIVE'
GROUP BY secret_ref
HAVING COUNT(DISTINCT owner_client_id) > 1
ORDER BY owner_count DESC;
```

This is illustrative SQL, not a default production schema. Reports must protect read access to `secretRef` and tenant ownership; if a single group principal is allowed multiple owner labels, require a security review instead of deleting automatically.

### 18.3. Change Controls to Prevent Regression

- Mandatory code review for any changes to credential provisioning/lookup logic.
- Lint/policy-as-code detecting default global HMAC secrets on production endpoints; ban inline secrets in configs.
- CI tests with at least two clients **having different secrets**, cross-client negative assertions, revoked keys, and provider outages.
- Verify manifests/Helm/env templating do not inject the same `secretRef` across multiple tenants.
- Vault audits and IAM policies ensuring only the proper provisioning service can issue keys, and signers only read their own secrets.
- Canaries across gateway/backend/DR verifying key A cannot authenticate as B.
- Migration dashboard tracking requests still using legacy group keys and the revocation deadline.
- Periodic drills: leaking key A only affects A, without forcing B/C to change keys.

## 19. Incident Response When a Shared Secret Is Discovered

If an audit finds 500 clients using global K, **do not treat the absence of alerts as proof of safety**. Even without a known compromise, all clients currently have the capability to sign under one another's identities if the system trusts the request's client ID.

### 19.1. Recommended Runbook

1. **Confirm the mapping:** which source of truth issued K, how many clients/tenants/regions/hops use it, and are there distinct client key IDs sharing the same bytes?
2. **Assess authorization paths:** which routes assign principals from client/tenant headers, which routes have side effects, and are there direct backend bypasses?
3. **Set severity:** if immediate cross-tenant access exists, contain early; if there is no abuse evidence yet, still open remediation because the identity boundary is broken.
4. **Isolate risk:** temporarily deny privileged tenant-scoped routes for legacy K, restrict exposure and monitor, or revoke K if compromised.
5. **Fix provisioning:** generate independent secrets per credential from a trusted CSPRNG/KMS; separate ingress and gateway keys.
6. **Issue new keys:** `key ID`, `secretRef`, `owner/tenant/audience/scopes`, `expiry`, `version`, `policy revision`; distribute securely per owner.
7. **Deploy per-key verifier:** no global secret fallback for new key IDs; identity from registry; keep timestamps/nonces/authz.
8. **Canary:** each owner has a positive request, cross-client forged requests fail, old K is rejected on routes requiring isolation.
9. **Cutover & revoke:** ensure key K is no longer accepted at gateways/backends/DR/direct routes; verify cache freshness.
10. **Postmortem:** find why the shared key existed, check for secret leaks/impersonation, update threat model/CI/policies.

If K is compromised, **do not wait for all clients to receive new keys before revoking K** if waiting lets attackers retain access; containment may require blocking the API and supporting controlled recovery.

### 19.2. Why Rolling Back to the Global Secret Is Dangerous

If one client fails to migrate in time, re-enabling global K for them means **every client knowing K can continue using it**. There is no way to make global K valid only for "the one unmigrated client" when client ID is not bound to an independent trusted factor.

A safer rollback:
- Re-issue an independent credential for the unmigrated client.
- Temporarily pause affected routes/operations or switch to a reviewed authentication channel.
- Authenticate the partner via the control plane and assist them in updating their SDK signer.
- Keep the policy denying global K and record the incident/business impact.

Never treat reduced 5xx rates or closed support tickets as sufficient proof that security has been restored.

## 20. Acceptance Test Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| S01 | A and B share secret K, B's key ID claimed by A | Anti-pattern test **proving** B can be impersonated |
| S02 | A uses KA to sign a request with B's key ID/tenant B | 401, principal B not created |
| S03 | B uses KB validly on B's request | MAC passes, freshness passes if valid |
| S04 | A uses valid KA then accesses tenant B | 403/404 per policy, no B data leaked |
| S05 | A claims `X-Client-Id=B` but signs with KA and keyId A | Principal remains A; claim B not trusted |
| S06 | A claims keyId B with malformed signature | 401, does not leak B's existence |
| S07 | Key B revoked, MAC validly computed with KB | 401, no principal created |
| S08 | Key A revoked, key B active | A blocked, B continues operating |
| S09 | New key B issued but secret bytes match KA | Provisioning policy FAILS |
| S10 | Two different `secretRefs` yet material matches | Authorized duplicate check FAILS |
| S11 | Global K still active on legacy direct route | Cutover FAILS |
| S12 | Gateway caches global K active after revocation | Freshness/negative test FAILS |
| S13 | DR restarts from snapshot holding old key | Does not accept old before applying new policy |
| S14 | Multiple requests over the same HTTP/2 connection | Auth per request, no mixed principals |
| S15 | Expired/future timestamp with valid MAC | 401 freshness, no principal created |
| S16 | Same nonce replayed across two gateway instances | At most one atomic claim per namespace |
| S17 | Redis nonce store timeout | 503/5xx, fail-closed |
| S18 | Registry unavailable | 503/5xx, not treated as unknown key |
| S19 | Gateway re-signs with KG, client signs with KA | Backend verifies KG for right hop/audience |
| S20 | Client uses KA trying to spoof internal gateway KG | Internal MAC fails, signed claims rejected |
| S21 | Proxy modifies raw URI/body after signing | MAC fails at the corresponding hop |
| S22 | Client SDK retries same HMAC nonce | 401 replay; fix signer per attempt |
| S23 | Client retries with new nonce and same business idempotency key | No duplicate operation |
| S24 | Ingress rate limits by claimed key ID | Test detects spoof/DoS potential |
| S25 | Valid HMAC but missing business scope | 403/404, not conflated with 401 |
| S26 | Client A views tenant B dashboard | 403/404, API filters by verified identity |
| S27 | Public error leaks secret or expected MAC | Security test FAILS |
| S28 | Old global key still signs past revocation deadline | Migration FAILS |
| S29 | New secret sent over unauthenticated channel | Provisioning compliance FAILS |
| S30 | Multi-client app config injects same `secretRef` | Configuration policy FAILS |
| S31 | Key rotation reuses same secret K for new key | Rotation security objective FAILS |
| S32 | Self-selected algorithm header or fallback to old | Reject per credential algorithm policy |

### 20.1. False Positives to Eliminate

- Request A→B returns 401 due to an **already-used nonce**, which does not prove KA and KB are independent.
- Request A→B returns 404 before the filter, which does not prove HMAC binding.
- Valid request B returns 403 due to missing permissions, which does not prove MAC failure.
- Request using global K gets 401 due to stale timestamp, which does not prove K is revoked.
- Dashboard shows zero legacy traffic because the exporter broke; does not prove K is disabled.
- Test only has one client, which cannot detect **cross-client impersonation**.
- Test compares distinct `secretRef` names while both alias the same secret bytes, failing to prove key independence.
- Test mocks an already-authenticated principal, bypassing the real HMAC verifier; only tests authorization.

Use a fake clock or in-window timestamp, an unclaimed fresh nonce, exact raw URI/body bytes, positive controls, and internal reasons in the test environment. Receiving 401 due to a Redis timeout command must be treated as a mapping bug; do not count it as a PASS for isolation testing.

## 21. Hands-on Exercise

A hypothetical system has three partners:

- `partner-a`: only allowed to view tenant A orders.
- `partner-b`: allowed to view and update tenant B orders.
- `partner-c`: allowed to create tenant C payments.

Initially all three use `GLOBAL_SECRET`; the Spring Security gateway validates HMAC over a canonical string with method, raw URI, key ID, timestamp, nonce, and SHA-256 body, but reads the principal from `X-Client-Id`. The backend trusts `X-Verified-Client-Id` forwarded by the gateway. Redis namespaces nonces using the raw client ID. During security review, the team discovers A's secret is embedded in an SDK and B/C's code holds the exact same material.

**Tasks:**

1. **Threat model:** draw the client→gateway→backend trust boundary; pinpoint where client ID is falsely trusted and how the shared secret breaks isolation.
2. **Controlled reproduction:** in a test harness, use the secret issued to A to sign a request claiming B; prove the global verifier passes and wrongly assigns principal B.
3. **Design credential registry:** key ID, client owner, tenant, audience, algorithm/canonical version, `secretRef`, state, expiry, policy revision.
4. **Generate independent keys:** issue separate KA/KB/KC via CSPRNG/KMS; ensure `secretRef` and material do not collide across owners.
5. **Update verifier:** look up by key ID, compute MAC with that credential's secret; take principal from registry, **not** from `X-Client-Id`; handle unknown/revoked keys uniformly with 401.
6. **Fix anti-replay:** claim nonce after valid MAC scoped by credential or verified client+audience; Redis atomic `SET NX` with TTL matching the timestamp window.
7. **Fix authorization:** A validly signing with KA but requesting tenant B → 403; B validly signing with KB and sufficient permissions → business handler runs.
8. **Fix gateway re-sign:** gateway constructs trusted claims from registry and signs outbound with its own KG; backend verifies KG and checks tenant/resource.
9. **Execute migration:** disable global K on routes requiring tenant isolation; issue new keys per owner, audit and canary, with no fallback.
10. **Test revocation:** revoke KA, ensuring B/C are unaffected; test a new request with a valid MAC under old K and confirm it is blocked across all routes/DR.
11. **Test infrastructure:** registry/Redis timeout must fail-closed 503, creating no principal; never fall back to the global secret.
12. **Review logging/metrics:** fix places attributing unverified client IDs from headers into dashboards; never expose raw secrets or signatures.
13. **Write acceptance report:** S02, S03, S04, S08, S11, S15, S16, S17, S19, S28 verified with per-hop evidence.

### Self-Assessment Questions

1. Why does "HMAC uses a shared secret" **not** mean "all clients share one secret"?
2. If the canonical string signs `X-Client-Id` but the secret is global K, can A sign under client ID B? Why?
3. Do separate key IDs fix records that hold identical secret bytes?
4. Why can authorization still be bypassed even if scope/tenant rules in Spring Security are correct?
5. How does leaking A's secret affect B/C in a global vs. per-client design?
6. Why can't you independently revoke A by denying `X-Client-Id=A` when everyone knows K?
7. Does HMAC provide non-repudiation equivalent to asymmetric digital signatures?
8. Why is rate-limiting by `X-Key-Id` before MAC verification easily abused?
9. What risks does a nonce namespace based on raw client ID introduce?
10. Do per-client secrets replace timestamp/nonce or business idempotency?
11. When is a gateway→backend key allowed to be shared among instances, and what is its identity limitation?
12. Why must the gateway re-sign after rewrites using an internal secret distinct from client secrets?
13. During migration, why does an unblocked legacy group K mean cross-client risk still exists?
14. If global K is compromised, should you keep an old/new overlap to avoid downtime?
15. Why do you need both the negative test **A using KA spoofing B** and the positive control **B using KB validly**?
16. Does a test returning 401 for an expired timestamp prove cross-client isolation?
17. When the registry is unavailable, why must you not fall back to a global key?
18. How can you detect duplicate secret material when `secretRefs` point to different aliases without exporting plaintext?
19. Why must the principal be built from the registry **after** MAC/freshness, instead of from self-asserted headers?
20. If a system has a gateway group that truly acts as a single principal, what condition distinguishes a shared gateway key from a global key issued to all clients?

**Expected outcome:** learners identify and eliminate the **shared secret across all clients** anti-pattern by issuing independent credentials/secrets per client and trust boundary, constructing principals from a trusted registry, binding HMAC to canonical requests, protecting timestamps/nonces, enforcing authorization separately, limiting blast radius upon key compromise, supporting independent rotation/revocation, testing gateways/proxies, and proving that **client A cannot produce an accepted signature under client B's credential merely because A knows its own key**.
