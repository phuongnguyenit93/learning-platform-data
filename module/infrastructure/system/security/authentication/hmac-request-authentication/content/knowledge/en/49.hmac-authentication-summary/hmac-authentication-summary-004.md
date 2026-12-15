# Key Security Checklist: Summary of Key Protection in HMAC Request Authentication

## 1. Objective and How to Use This Checklist

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, two parties share a secret to generate and verify an **HTTP request HMAC**. The signed payload is a **canonical request** defined by contract: method, URI/path/query, selected headers, and/or body hash. Timestamps/nonces prevent replay; key rotation, gateways/proxies, and Spring Security govern runtime consistency; and **authentication** must be separated from **authorization**.

An implementation can be mathematically sound with HMAC-SHA256 yet still insecure: secrets end up in logs, two partners share one key, clients pick algorithms arbitrarily, servers accept revoked keys from cache, the nonce store fails and requests still go through, or a valid signature is mistaken for admin privileges. Therefore, this summary organizes the requirements into an **evidence-backed key security checklist** spanning the entire credential lifecycle.

**Practical purpose:** use this checklist for pre-production design reviews, evaluating key/algorithm/canonical contract changes, preparing security tests, and rehearsing incident response.

### 1.1. How to Record Results

Each control has three possible statuses:

- **PASS:** backed by concrete evidence from code/config, tests, audits, and matching runtime behavior.
- **FAIL:** deviation detected; record owner, risk severity, remediation action, and deadline.
- **N/A:** not applicable **with an approved justification**; never use N/A to evade a mandatory control.

A checkbox may be ticked `[x]` only when **evidence exists**, not merely because documentation asserts "it is secure."

### 1.2. Priority Levels

| Level | When Used | Response |
| --- | --- | --- |
| **P0 — Block traffic** | HMAC or replay guard can be bypassed, revoked keys accepted, secrets exposed, or wrong permissions granted | Block affected rollout/traffic, trigger remediation or IR |
| **P1 — Fix before release** | High risk: key shared across tenants, rotation without cutoff, missing critical signed fields, sensitive logging | Create remediation, re-test |
| **P2 — Operational improvement** | Missing dashboards/drills/golden vectors for some cases or incomplete retention | Assign owner and time-bound plan |
| **N/A** | Component absent from architecture with proof | Document reason, scope, and approver |

This is an **illustrative scale for the lesson**, not a replacement for an organization's formal risk classification or approval workflow.

## 2. System-Wide View: Where Does a Key Travel?

An HMAC secret exists at least at the **client signer** and **server verifier**. Key metadata, logs, gateways, and backups introduce additional boundaries.

```mermaid
flowchart TD
    A["CSPRNG + key provisioning"] --> B["Client secret store"]
    A --> C["Server secret manager / KMS"]
    B --> D["HMAC client signer"]
    D --> E["Signed HTTP request\nmethod/URI/headers/body hash"]
    E --> F["TLS Gateway / reverse proxy"]
    F --> G["Spring HMAC verifier"]
    C --> H["Trusted key registry\nkey ID / version / state"]
    H --> G
    G --> I{"MAC + key state\n+ timestamp + atomic nonce"}
    I -->|Reject / unavailable| J["401 / 5xx fail closed"]
    I -->|Accepted| K["Verified principal"]
    K --> L["Authorization\nscope + tenant + resource"]
    L -->|Denied| M["403"]
    L -->|Allowed| N["Business handler"]
    H --> O["Rotation / revoke / audit"]
    O --> P["Backup / restore with anti-rollback"]
```

**Core invariant:** a request reaches business execution only when full HMAC verification and anti-replay succeed, current key policy allows it, and the principal is authorized under authorization policy.

### 2.1. Boundary Checklist

- [ ] **KS-01:** diagram covers **every location storing/using keys**: client, signer, key registry, secret manager, KMS/HSM, caches, CI, backups, and gateway.
- [ ] **KS-02:** distinguishes **raw shared secret**, **secret reference**, **key ID**, **key version**, **verified client identity**, **authorities**, and **nonce state**.
- [ ] **KS-03:** every trust boundary has an owner, IAM, encryption, and failure-handling behavior when dependencies break.
- [ ] **KS-04:** no business endpoint bypasses the verifier via `permitAll` matchers, routing rules, or fallbacks.

**Evidence:** architecture diagram, threat model, route inventory, security chain configuration, and an HTTP E2E test traversing ingress and service.

## 3. Key Generation Checklist: Secret Quality Determines Security

HMAC is no stronger than the quality of the shared secret and the algorithm/key management behind it.

### 3.1. Secret Generation Requirements

- [ ] **KS-05 — CSPRNG:** secrets are generated from a cryptographically secure random source (provider-backed `SecureRandom` in Java), never from timestamps, weak UUID variants, `Random`, passwords, or predictable strings.
- [ ] **KS-06 — Entropy:** length/entropy meets security policy. In the HMAC-SHA256 lab, **32 random bytes (256 bits)** is a common practical choice; never assume a 32-character ASCII string carries 256 bits of entropy.
- [ ] **KS-07 — Isolated keys:** each client/tenant/credential version has its own secret per threat model; never share one global secret across all partners.
- [ ] **KS-08 — Purpose isolation:** do not reuse the shared secret to encrypt backups, sign JWTs, hash passwords, generate CSRF tokens, or sign another protocol without explicit key separation and review.
- [ ] **KS-09 — Environment isolation:** dev/test/staging/prod use separate keys; **public golden-vector secrets must never be accepted in production**.
- [ ] **KS-10 — Inventory:** every key records owner, environment, intended audience, algorithm/purpose, created-at timestamp, version, and lifecycle state.

### 3.2. Java Example for Generating Test-Environment Secrets

```java
import java.security.SecureRandom;
import java.util.Base64;

SecureRandom random = new SecureRandom();

byte[] secret = new byte[32];
random.nextBytes(secret);

// Use this Base64 representation only in controlled lab fixtures.
// Never print or log a production secret.
String testOnlySecretBase64 =
        Base64.getEncoder().encodeToString(secret);
```

**Never** store `testOnlySecretBase64` in production source code or logs. Base64 is **encoding, not encryption**: anyone who reads the string can recover the key bytes.

### 3.3. Alarming Failure Patterns

```java
// WRONG: unsuitable randomness for secret keys.
byte[] secret = Long.toString(System.currentTimeMillis())
        .getBytes(StandardCharsets.UTF_8);

// WRONG: all clients share one global signing key.
byte[] secret = config.getSharedHmacSecretForAllClients();
```

A shared key expands the blast radius of a single secret leak and prevents revoking an individual partner independently.

## 4. Key Provisioning and Distribution Checklist

When creating a new key, both client and server must hold the **exact value/version**, yet the secret must never traverse an unauthenticated channel.

- [ ] **KS-11 — Secure enrollment:** provision through an authenticated, authorized provisioning channel (e.g., protected admin portal, mTLS/strongly authenticated API, or secret manager).
- [ ] **KS-12 — Never put keys in URLs:** never pass shared secrets via query strings, route paths, referers, analytics, email/chat, or tickets.
- [ ] **KS-13 — Never log secrets during provisioning:** never write response bodies containing secrets or secret bytes into HTTP access logs, debug logs, traces, exceptions, or audits.
- [ ] **KS-14 — Client confirmation:** client verifies service identity, key ID/version, algorithm, contract version, and intended audience before enabling the signer.
- [ ] **KS-15 — Provisioning audit:** emit metadata events for issuance/revocation, owner, approval, and effective timestamps; never include raw secrets.
- [ ] **KS-16 — Revocable:** each credential can be disabled/revoked independently without forcing all clients to rotate.
- [ ] **KS-17 — Recovery channel:** when a client loses a secret or suspects exposure, use **re-provisioning/rotation** instead of resending the secret via email or logs.

**Evidence:** enrollment demo with test credentials, TLS/identity verification, log/proxy inspection, lost-key procedure, and audit events.

### 4.1. One-Time Delivery Does Not Mean "Safe Forever"

A secret delivered over a trusted channel can still leak through runtime environments, config files, CI artifacts, crash dumps, or logs. The checklist must therefore cover **storage, usage, rotation, revocation, and investigation**, not just onboarding.

## 5. Client and Server Secret Storage Checklist

| Boundary | Do | Avoid |
| --- | --- | --- |
| **Client signer** | Secret manager/credential store, explicit identity and scope | Hard-coding in SDK or git |
| **Server verifier** | Read/verify via secret manager/KMS with scoped role | Logging keys, keys in exceptions |
| **KMS/HSM** | Use provider-supported HMAC primitives or permitted key material lifecycle | Assuming every "non-exportable" KMS key yields raw bytes for `Mac` |
| **Runtime cache** | TTL, memory access controls, revocation invalidation, least privilege | Unbounded cache or global mutable key |
| **Backup** | Encryption, integrity, restore drills, separate backup keys from HMAC secrets | Uncontrolled plaintext backups |
| **CI/test** | Dedicated test secrets, masking, and artifact scanning | Using prod keys to generate golden vectors |
| **Logging/APM** | Structured allowlists, secret redaction, and privacy | Dumping canonical requests/headers/expected MACs |

### 5.1. Detailed Checklist

- [ ] **KS-18:** raw secrets never appear in source code, Docker images, logged environment dumps, command-line arguments, unit snapshots, or frontend bundles.
- [ ] **KS-19:** applications use proper workload identity/IAM; secret-read permissions are separated from key-metadata, audit, and backup permissions.
- [ ] **KS-20:** secret references are **version-pinned** where contract/rotation requires it; never silently resolve `latest` and sign with a different key.
- [ ] **KS-21:** in-memory secrets are never serialized via `toString()`, SLF4J arguments, MDC, trace baggage, or exception serialization.
- [ ] **KS-22:** every secret/key-metadata cache has bounds, eviction, and a mechanism ensuring **revocation takes effect** across all replicas.
- [ ] **KS-23:** KMS/HSM configuration matches HMAC primitives and performance needs: if using remote MAC/verify services, verify operation support, quotas, and access policies.
- [ ] **KS-24:** when the secret manager/KMS is unreachable, the verifier **never accepts requests by skipping checks or falling back to another key**.

**Note:** Java `SecretKeySpec` and JCA providers may make copies of secrets in heap or native memory. Calling `Arrays.fill(secret, (byte) 0)` clears only one caller-held array, **not proving** all copies are erased. Exposure management needs defense in depth rather than relying on JVM zeroization as an absolute guarantee.

## 6. Metadata and Key Registry Checklist

Key metadata describes **which key is allowed**, not the key material itself.

### 6.1. Reference Schema

```yaml
# Illustrative format from a trusted registry; contains NO secret bytes.
credential_id: "cred-lab-partner-a"
client_id: "partner-a"
tenant_id: "tenant-a"
key_id: "partner-a-key-v4"
key_version: 4
secret_ref: "vault://lab/hmac/partner-a/v4"
algorithm_id: "HMAC-SHA256"
signing_contract_version: "HMAC-REQ-V2"
lifecycle_status: "ACTIVE"
valid_from: "2026-11-28T00:00:00Z"
valid_until: null
revoked_at: null
record_revision: 1287
security_policy_epoch: 244
authority_policy_ref: "orders-reader-v3"
```

`secret_ref` is sensitive metadata and must not be logged indiscriminately. If a metadata store holds encrypted/wrapped key blobs, that is still **encrypted key material** and must be protected under an appropriate key recovery policy.

### 6.2. Checklist

- [ ] **KS-25:** each key ID maps unambiguously to one credential/secret version within its namespace; never let the verifier iterate through an arbitrary secret list.
- [ ] **KS-26:** metadata tracks client/tenant binding, algorithm allowlist, contract version, created/expiry/revoked state, and policy revision.
- [ ] **KS-27:** key ID in an HTTP request is an **unverified lookup hint**; lookup success does not mean client identity is proven.
- [ ] **KS-28:** state transitions are audited and validated (`PENDING → ACTIVE → PREVIOUS_ALLOWED → REVOKED/EXPIRED` per policy).
- [ ] **KS-29:** a `REVOKED` key must never return to `ACTIVE` with the same identity/version due to restore or rollback.
- [ ] **KS-30:** authorities and tenant permissions come from **trusted server-side policy**, never from caller-declared `X-Role`/`X-Tenant-Id`.
- [ ] **KS-31:** key metadata caches enforce policy epochs/invalidation sufficient to block revoked keys, including across multi-region deployments.

### 6.3. Inconsistent Records Must Be Blocked

For example, the active pointer points to key v5 yet the secret manager holds only v4, or `clientId=partner-a` maps to `partner-b`'s secret ref. Never "fix" this by falling back to "try v4 then v3 until the signature matches." Treat it as an inconsistency requiring safe remediation.

## 7. HMAC Algorithm and Key Usage Checklist

HMAC-SHA256 is a common choice, yet a primitive name alone does not define an HTTP signing protocol.

- [ ] **KS-32:** algorithms are constrained by **global and per-credential allowlists**; never call `Mac.getInstance(rawAlgorithmHeader)`.
- [ ] **KS-33:** client and server agree on wire names (e.g., `HMAC-SHA256`), JCA names (`HmacSHA256`), and MAC length/encoding.
- [ ] **KS-34:** version, algorithm, and key ID are bound into canonical bytes or an equivalently reviewed contract binding mechanism.
- [ ] **KS-35:** HMAC-only APIs reject `alg=none`, arbitrary MD5/SHA1, unspecified truncation, or fallbacks to legacy schemes.
- [ ] **KS-36:** keys enforce **purpose/audience separation**: never use the same secret across two independent protocols/services without domain separation and appropriate policy.
- [ ] **KS-37:** never switch between HMAC-SHA256 and SHA512 **merely because of HTTP 401s**; migrations require validated policy, cutoffs, and golden vectors.
- [ ] **KS-38:** each sign/verify operation uses isolated `Mac` state; never share an unsynchronized mutable `Mac` singleton across threads.

### 7.1. Allowlist Enum Example

```java
enum HmacAlgorithm {
    HMAC_SHA256("HMAC-SHA256", "HmacSHA256", 32),
    HMAC_SHA512("HMAC-SHA512", "HmacSHA512", 64);

    final String wireId;
    final String jcaName;
    final int macBytes;

    HmacAlgorithm(String wireId, String jcaName, int macBytes) {
        this.wireId = wireId;
        this.jcaName = jcaName;
        this.macBytes = macBytes;
    }

    static HmacAlgorithm parse(String wireId) {
        for (HmacAlgorithm alg : values()) {
            if (alg.wireId.equals(wireId)) {
                return alg;
            }
        }
        throw new IllegalArgumentException(
            "Unsupported HMAC algorithm");
    }
}
```

Even after parsing the enum, the verifier must still confirm **that algorithm is permitted for the key in use**. A client-supplied algorithm name never proves authorization to use it.

## 8. Canonical Request and Key Binding Checklist

A strong shared secret cannot rescue a signing contract **missing critical fields**. If method/path/body are omitted from the MAC, an attacker can repurpose the signature for another operation where permitted.

### 8.1. Example Canonical Request With Domain Separation

```text
HMAC-REQ-V2
alg:HMAC-SHA256
kid:partner-a-key-v4
method:POST
target:/api/orders?region=vn
content-type:application/json
body-sha256:<BASE64_REAL_SHA256_EXACT_BODY_BYTES>
timestamp:<EPOCH_SECONDS>
nonce:<FRESH_NONCE>
```

`<...>` tokens are placeholders only, **not literal text to sign**. This protocol is a lesson-specific example, not a standard HTTP HMAC automatically supported by frameworks.

### 8.2. Checklist

- [ ] **KS-39:** protocol/canonicalization version is explicitly defined with domain separation and test vectors.
- [ ] **KS-40:** the actual HTTP method is signed; no `X-HTTP-Method-Override` changes the action post-verification outside the contract.
- [ ] **KS-41:** URI raw path/query or canonical target is specified **byte-for-byte**, including percent-encoding, query order, empty queries, and duplicate parameters.
- [ ] **KS-42:** signed headers are defined by an allowlist; header name casing, value whitespace, duplicates, encoding, and missing values are handled unambiguously.
- [ ] **KS-43:** if signing the body, hash the **exact request bytes** received at the server trust boundary, without re-serializing JSON after parsing.
- [ ] **KS-44:** key ID, algorithm, timestamp/nonce, and version are appropriately bound into the MAC; never accept multiple interpretations of the same signature.
- [ ] **KS-45:** Base64/hex, padding, MAC byte length, and charset are specified; malformed or wrong-length signatures are rejected.
- [ ] **KS-46:** client signer and server verifier validate against **independent golden vectors** so they cannot share the same canonicalization bug.
- [ ] **KS-47:** tampering with body/URI/headers post-signing must fail; negative cases must have a **positive control** and fresh nonces.
- [ ] **KS-48:** where host/audience binding is needed, signing contracts and credential scopes enforce that boundary; never reuse keys arbitrarily across services.

**Evidence:** contract spec, Java/Python/Go golden vectors, end-to-end tests through gateway, Unicode tests, JSON whitespace, binary bodies, GET/POST, and HTTP/1.1 and HTTP/2 if supported.

## 9. Timestamp, Nonce, and Anti-Replay Checklist

HMAC proves the MAC over a message, **not that the message was never sent before**. Freshness requires timestamps and reliable anti-replay state.

- [ ] **KS-49:** timestamp defines explicit units (Unix epoch seconds/millis), UTC, and accepted skew/window; server rejects timestamps too far in the past or future.
- [ ] **KS-50:** timestamp is **MAC-bound**, not an unsigned self-declared header.
- [ ] **KS-51:** every request uses a nonce with appropriate entropy/uniqueness (`SecureRandom` on Java clients), and the nonce is also MAC-bound.
- [ ] **KS-52:** nonce store performs **atomic reserve-once** across all replicas; never use separate `exists()` then `set()`.
- [ ] **KS-53:** nonce namespace includes required credential/contract scope, and TTL covers **the entire period the timestamp can remain valid**.
- [ ] **KS-54:** replays are rejected even when HMAC bytes match; no other server/node may accept the same nonce.
- [ ] **KS-55:** nonce store timeouts, uncertain failovers, or lost state → **fail closed**, never drop anti-replay.
- [ ] **KS-56:** client retries on write requests follow an idempotency policy; a fresh nonce does not prevent duplicated business transactions.

### 9.1. Redis Illustration

```text
SET replay:<credential-scope>:<nonce-tag> 1 NX EX <ttl-seconds>
```

This illustrates the primitive, not a production key pattern to copy blindly. Avoid storing/logging raw nonces unnecessarily; consider identifier protection and input length limits. `NX` gives atomic reservation on a single Redis authority, yet durability, replication/failover, and TTL must be evaluated if replay must be prevented across crashes.

**Distinguish outcomes:** `new` = may proceed after verification; `duplicate` = reject replay; `unavailable/unknown outcome` = fail closed. Never map unavailable to duplicate, as doing so masks infrastructure incidents.

## 10. Signature Verification and Constant-Time Comparison Checklist

### 10.1. Security Decision Flow

```mermaid
flowchart TD
    A["Parse HMAC metadata\nformat + size + duplicates"] --> B{"Algorithm/version\nallowlisted?"}
    B -->|No| X["401 / 400 per contract"]
    B -->|Yes| C["Lookup trusted key metadata"]
    C -->|Unavailable| U["5xx fail closed"]
    C -->|Unknown/revoked| X
    C --> D["Build canonical bytes\nfrom actual request"]
    D --> E["Compute expected HMAC\nwith allowed key/version"]
    E --> F{"Constant-time MAC compare\n+ exact decoded length"}
    F -->|Mismatch| X
    F -->|Match| G["Timestamp window + nonce atomic"]
    G -->|Expired/replay| X
    G -->|Unavailable| U
    G --> H["Verified principal"]
    H --> I["Authorization"]
```

### 10.2. Checklist

- [ ] **KS-57:** request headers/bodies enforce size limits, strict parsing, and rejection of ambiguous duplicates and encoded smuggling per gateway contract.
- [ ] **KS-58:** verifier never accepts raw secrets, expected MACs, or canonical requests from client-declared HTTP headers.
- [ ] **KS-59:** secret key lookup selects **one authoritative record** by key ID/version/policy; revoked/expired keys are rejected even if the MAC matches.
- [ ] **KS-60:** decoded signature has the exact algorithm byte length; byte comparison uses a suitable primitive minimizing data-dependent timing.
- [ ] **KS-61:** never use `String.equals` or a manual early-exit byte loop as the primary MAC comparison.
- [ ] **KS-62:** mismatches and unknown keys never disclose key existence or expected signatures via public responses/logs.
- [ ] **KS-63:** never emit an authenticated principal solely from a successful key lookup or a MAC match before nonce/key policy finish.
- [ ] **KS-64:** secret manager/provider/config/nonce store errors are distinguished from invalid credentials: **do not catch all exceptions into 401** and never fail open.

### 10.3. Minimal Java JCA Example

```java
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] suppliedSignature =
        Base64.getDecoder().decode(encodedSignature);

if (suppliedSignature.length != 32) {
    throw new BadCredentialsException("Invalid HMAC credential");
}

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
byte[] expected = mac.doFinal(canonicalBytes);

if (!MessageDigest.isEqual(expected, suppliedSignature)) {
    throw new BadCredentialsException("Invalid HMAC credential");
}
```

This snippet illustrates **the MAC step only**—without registry, input limits, algorithm policy, replay, authorization, or exception translation. `MessageDigest.isEqual` reduces timing risk relative to early-exit comparisons, **not guaranteeing** that every code path, lookup, and response is completely constant-time.

## 11. Key Rotation, Expiration, and Revocation Checklist

Key rotation changes the **secret/version**, without automatically altering signing contracts or access permissions.

### 11.1. Illustrative Lifecycle

```text
PENDING → ACTIVE → PREVIOUS_ALLOWED → REVOKED / EXPIRED
```

Models and state names can vary in real systems, but transitions must be controlled, audited, and carry effective timestamps.

| Scenario | Expected Behavior |
| --- | --- |
| Key v4 active | Server verifies if algorithm/contract/policy permit |
| Key v3 previous allowed during overlap | Verified only before the defined cutoff |
| Key v3 revoked | Rejected even if HMAC matches |
| Client still uses old key after cutoff | Authentication rejected; no fallback |
| Key registry/secret manager error | Fail closed with appropriate `5xx`, never try other keys |
| Permission revoked while key stays active | HMAC may pass authn; authorization denies `403` |

### 11.2. Checklist

- [ ] **KS-65:** keys have owners, cryptoperiod/rotation policies, and expiration alerts.
- [ ] **KS-66:** new keys are provisioned from CSPRNG with distinct key ID/version; never reuse old secrets under a new name.
- [ ] **KS-67:** rotations follow a defined sequence: issue → client adoption → controlled overlap → cutoff → revoke/retire.
- [ ] **KS-68:** overlap is **scoped per credential and time-bound**, never an indefinite global fallback.
- [ ] **KS-69:** revoked/expired states propagate to every verifier/cache/region within a verifiable SLA.
- [ ] **KS-70:** revoked keys **must never be resurrected by database restores or deployment rollbacks**.
- [ ] **KS-71:** every rotation/revocation records approval, audit metadata, monitoring, and a runbook when clients lag behind cutover.
- [ ] **KS-72:** requests rejected for an old key must not auto-retry under a legacy scheme or disallowed algorithm.

### 11.3. Cutoff Testing Scenario

1. Create `key-v1` and `key-v2` with distinct test secrets.
2. During overlap, v1 and v2 are accepted **only as allowed by policy**; use distinct nonces per request.
3. After cutoff, sign a valid canonical request with v1: must be rejected.
4. Sign the same target with v2 and a fresh nonce: must be accepted.
5. Disconnect cache invalidation on one replica in test: that replica must not keep accepting the revoked key, or must be fenced out of protected traffic.
6. Restore an old metadata snapshot: v1 must not become ACTIVE again.

## 12. Backup, DR, and Key-State Anti-Rollback Checklist

Metadata backups are essential yet can become a source of **revocation rollback** if an older snapshot is restored.

- [ ] **KS-73:** separate metadata backups (ID/state/policy/secret reference) from secret material recovery.
- [ ] **KS-74:** backups are encrypted, integrity/authenticity verified, with IAM separating backup writers from restore approvers.
- [ ] **KS-75:** snapshots/PITR are consistent across key records, active pointers, policy revisions, and event journal positions.
- [ ] **KS-76:** a trusted lifecycle/revocation authority or policy epoch floor exists that **does not roll back** with snapshots; a SHA-256 checksum alone is **insufficient for anti-rollback**.
- [ ] **KS-77:** restore into staging and reconcile all committed revocations/permission changes before publishing.
- [ ] **KS-78:** post-restore, verify secret references/versions, KMS access, cache invalidation, and synthetic signed tests.
- [ ] **KS-79:** if the nonce store loses state, apply a continuity/quarantine strategy; never open protected traffic with an unguarded replay window.
- [ ] **KS-80:** RPO/RTO and recovery drill results are **measured directly**, not assumed from "backup job succeeded."

Example: a 09:00 snapshot contains key v3 ACTIVE, yet the key was revoked at 09:30. Restoring that snapshot at 10:00 and immediately opening traffic can **resurrect a banned key**. Publish only after verifying authoritative revocation state and reconciling metadata.

If both the ledger and snapshots are lost and recent revocations cannot be confirmed, there is no safe basis to guess the "latest" backup. Depending on severity, fail closed and re-provision credentials or recover per organizational policy.

## 13. Gateway/Proxy and Signed Request Target Checklist

A request may traverse a TLS terminator, API gateway, reverse proxy, service mesh, and Spring service. Any hop can modify metadata.

```text
Client signed target: /public/v2/orders?region=vn
Gateway upstream:     /internal/orders?region=vn
```

If the contract signs the **public target**, a verifier behind a proxy must obtain the exact public representation across a trusted boundary, or verify at the edge before rewriting. Never try both paths until the MAC matches.

- [ ] **KS-81:** define **where HMAC is verified**: edge or service; no bypass path exists relying solely on client-supplied headers.
- [ ] **KS-82:** gateway strips/overwrites forwarded identity and original URI headers from untrusted sources.
- [ ] **KS-83:** client and server agree on public/internal target, percent-encoding, query order, signed headers, and body bytes.
- [ ] **KS-84:** test HTTP/1.1 and HTTP/2 translation, header duplication, and `Host`/`:authority` if the contract binds authority.
- [ ] **KS-85:** server never trusts `X-Verified-Client`, `X-Role`, or `X-Original-URI` from the Internet as HMAC proof.
- [ ] **KS-86:** gateway never silently alters signed `Content-Type`, body, or target; if transformation is needed, establish a matching verification/trust contract.
- [ ] **KS-87:** local bypasses, direct backend routes, or secondary chains still reject unauthenticated requests.
- [ ] **KS-88:** canonical mismatches are fixed via contract/gateway alignment, **never by re-enabling legacy schemes**.

RFC 7239 `Forwarded` conveys `for`, `by`, `host`, and `proto`—**not a standardized original path/query**. Custom headers like `X-Original-URI` require explicit contracts, trust policies, and proper gateway sanitization.

## 14. Authentication and Authorization Checklist — Two Layers Never to Merge

A client validly signing `GET /tenants/B/orders/42` does not prove permission to read tenant B's order, even if the path/tenant ID is in the canonical request.

| Step | Question | Source of Truth |
| --- | --- | --- |
| Authentication | Are HMAC, key policy, and timestamp/nonce valid? | Verifier + trusted key registry + replay store |
| Identity | Which client/tenant owns the verified credential? | Server-side key metadata |
| Coarse authorization | Does the principal hold `orders:read`/`orders:create`? | Trusted authority policy |
| Resource authorization | Is access permitted on **this specific order/tenant**? | Ownership/delegation/resource policy |
| Business | Are request and business state valid? | Controller/service, transaction rules |

- [ ] **KS-89:** never grant `ROLE_ADMIN` or scopes solely because a signature is valid.
- [ ] **KS-90:** never treat signed `X-Role`, `X-Tenant-Id`, or `X-Requested-Scope` headers as **granted authorities**.
- [ ] **KS-91:** resource ownership/tenant delegation is checked **after identity verification** and before business side effects.
- [ ] **KS-92:** valid HMAC lacking permission returns `403` (or `404` under intentional resource-hiding policy), never `401`.
- [ ] **KS-93:** data queries/updates are scoped by **authorized tenant/resource**, preventing IDOR/BOLA and TOCTOU.
- [ ] **KS-94:** policy store outages never `onErrorReturn(true)` or default to ALLOW; must fail closed.
- [ ] **KS-95:** authority caches and key caches have separate invalidations/epochs; secret rotation does not alter grants by itself.

### 14.1. Outcome Patterns to Test

```text
A. Valid MAC + fresh nonce + active key + correct tenant
   + orders:read       -> authenticated, authorized

B. Valid MAC + fresh nonce + active key + other tenant
   + no delegation     -> authenticated, authorization denied

C. Invalid MAC + claimed admin key ID
                       -> unauthenticated (no principal)

D. Valid MAC + replayed nonce
                       -> unauthenticated (replay denied)

E. Valid MAC + policy store outage
                       -> no business execution, fail closed
```

To prove case B, the test must sign the **exact cross-tenant target** using a valid credential and fresh nonce. Signing tenant A's path and mutating it to B fails at signature check before authorization, proving nothing about authorization.

## 15. Spring Security MVC/WebFlux Checklist

### 15.1. Servlet / Spring MVC

- [ ] **KS-96:** HMAC `OncePerRequestFilter` runs on protected routes in the right `SecurityFilterChain`, not double-registered as a container filter.
- [ ] **KS-97:** no overly broad `permitAll` matchers or Basic/API-key fallbacks accidentally protecting the route.
- [ ] **KS-98:** authentication filter never creates an authenticated `Authentication` before HMAC, freshness, and key state checks.
- [ ] **KS-99:** filter invokes `AuthenticationEntryPoint` on authn failure and **returns**, without calling `chain.doFilter(...)`.
- [ ] **KS-100:** catch only authn exceptions around the verifier; never swallow downstream authorization/controller exceptions into `401`.
- [ ] **KS-101:** `SecurityContextHolder` is properly cleared across dispatch/async lifecycles.
- [ ] **KS-102:** if the verifier reads the body, the request wrapper replays the **exact signed bytes** to the controller.
- [ ] **KS-103:** method/resource security is tested through real proxies, avoiding self-invocation bypasses.

### 15.2. Reactive / Spring WebFlux

- [ ] **KS-104:** `ServerAuthenticationConverter` creates only an **unverified candidate**, never granting principal/authorities from a raw key ID.
- [ ] **KS-105:** `ReactiveAuthenticationManager` verifies MAC, key state, timestamp, and atomic nonce before emitting an authenticated token.
- [ ] **KS-106:** key/nonce/policy stores use reactive drivers or proper blocking offload, never `block()` on Netty event loops.
- [ ] **KS-107:** signed `Flux<DataBuffer>` enforces body size limits, releases pooled buffers, and replays exact bytes.
- [ ] **KS-108:** Reactor retries/cancellations never emit false accepted audits or trigger side effects prior to authz.
- [ ] **KS-109:** identity uses the Reactor security context properly, never placing raw secrets/signatures into tracing baggage or MDC.
- [ ] **KS-110:** `SecurityWebFilterChain` has clear matchers/order, preventing HMAC bypass via global `WebFilter`s or other schemes.

Illustrative logical ordering:

```text
HTTP HMAC filter / AuthenticationWebFilter
    -> parse + verify credential
    -> MAC over canonical bytes
    -> freshness + nonce atomic
    -> verified Authentication
    -> AuthorizationManager / method policy
    -> resource ownership
    -> controller / handler
```

A single path invoking the controller before nonce checks or authorization can break the entire system's guarantees.

## 16. Error Codes and Fail-Closed Checklist

| Cause | Layer | Typical Response | Never Do |
| --- | --- | --- | --- |
| Missing/invalid HMAC credential | Authentication | `401` | Reveal secret/key existence |
| Malformed/duplicate auth metadata | Parse/authentication | `400`/`401` per contract | Ignore duplicates and pick arbitrarily |
| Expired timestamp / replayed nonce | Authentication/freshness | `401` per contract | Accept because MAC matched |
| Valid HMAC, missing authority | Authorization | `403` | Collapse into invalid signature |
| Resource ownership denied | Resource authorization | intentional `403`/`404` | Return cross-tenant data |
| Key/nonce store unavailable | Authentication dependency | `503`/`5xx` | Skip key lookup or nonce reserve |
| Policy engine unavailable | Authorization dependency | `5xx`, deny execution | Default to ALLOW |
| Invalid business input | Business validation | `400`/`422` per API | Blame HMAC |

- [ ] **KS-111:** public responses never include expected HMACs, detailed key states, secret refs, or raw canonical bytes.
- [ ] **KS-112:** store outages are distinguished in audits/metrics from bad credentials; never map every `Exception` to `401`.
- [ ] **KS-113:** no retry/fallback to old keys, old algorithms, or legacy auth schemes just because of a `401`.
- [ ] **KS-114:** any dependency unable to render a safe decision must **fail closed** and never reach the handler.
- [ ] **KS-115:** 429/5xx/timeouts enforce bounded retries and idempotency policies on writes, never blind replays.

## 17. Logging, Metrics, and Non-Leaking Telemetry Checklist

### 17.1. Expected Security Events

```json
{
  "event": "hmac.authentication.accepted",
  "request_id": "req-lab-102",
  "route_template": "/api/orders/{id}",
  "algorithm_class": "hmac_sha256",
  "verified_key_tag": "test-tag-42",
  "credential_lifecycle_class": "active",
  "result": "accepted"
}
```

`verified_key_tag` is derived only from **trusted stored key IDs post-authentication**, pseudonymized if policy requires; never use raw `X-Key-Id` as a verified identity.

### 17.2. Checklist

- [ ] **KS-116:** logs never contain shared secrets, supplied/expected MACs, full credential headers, raw bodies, or verbatim canonical requests.
- [ ] **KS-117:** audits distinguish `authentication.accepted`, `authentication.rejected`, `authentication.unavailable`, and `authorization.denied`.
- [ ] **KS-118:** `claimed_key_id` from unverified requests is **never treated as an authenticated client**; failure logs must not misattribute blame to partners.
- [ ] **KS-119:** metric labels use only **bounded enums/route templates**, never raw key IDs, signatures, nonces, URLs, or tenant/order IDs.
- [ ] **KS-120:** request IDs / trace IDs come from trusted sources or are validated at ingress; log injection from headers/paths is blocked/escaped.
- [ ] **KS-121:** logs/traces/audits enforce retention, access control, clock/ingestion timestamps, and secret non-leakage tests across all sinks.
- [ ] **KS-122:** alerts on accepted/rejected/replay/store-timeout/key-cutoff events have owners and runbooks; never count HTTP `401`s alone.

Metrics aid incident detection, yet a `401` spike does not automatically mean an attack; a broken client signer can generate massive `401` volume. Conversely, a compromised credential produces **accepted** HMAC requests, requiring correlation with business behavior rather than failure rates alone.

## 18. Testing, Golden Vectors, and Fault-Injection Checklist

Key security cannot be proven solely with unit tests computing valid MACs. You must prove **malformed inputs, races, restores, proxies, and access controls**.

| Test ID | Setup | Required Outcome |
| --- | --- | --- |
| **T01** | CSPRNG test secret + independent vector | Java signer/verifier match canonical bytes/MAC |
| **T02** | Change method post-signing | Reject, zero side effects |
| **T03** | Change path/query/percent-encoding post-signing | Reject per contract |
| **T04** | Change signed header/body bytes post-signing | Reject |
| **T05** | Missing/duplicate/malformed signature metadata | Reject without uncontrolled parser crash |
| **T06** | Wrong algorithm/`none`/unknown version | Reject, no fallback |
| **T07** | Out-of-window timestamp | Reject |
| **T08** | Replay signed request | Repeat rejected |
| **T09** | Two replicas receive same nonce concurrently | At most one accepted |
| **T10** | Redis nonce store outage/unknown reserve | Fail closed |
| **T11** | Revoked key with valid MAC from old secret | Reject after cutoff |
| **T12** | Rotation overlap current + previous | Only policy-allowed versions/algorithms accepted |
| **T13** | Restore pre-revocation backup | Does not resurrect revoked key |
| **T14** | Valid HMAC, missing authority | `403`, no controller side effect |
| **T15** | Valid HMAC, cross-tenant access | Resource denied |
| **T16** | Gateway public path rewrite matching contract | Valid request accepted |
| **T17** | Spoofed forwarded/original URI/identity headers | No bypass |
| **T18** | Logger/trace/metrics tested with test-only sentinel | No secret/signature/body token appears |
| **T19** | Concurrent `Mac` signing/verifying | No cross-request state/key leakage |
| **T20** | Key/authorization store error | `5xx` fail closed, never accepted |
| **T21** | Legacy scheme disabled | Does not accept Basic/API-key fallback |
| **T22** | Release/policy cache rollback | Does not re-accept banned key/scheme |

### 18.1. Testing Valid HMAC With Insufficient Permission

Example test input:

```text
Client: tenant-a, authority=orders:read
Target: GET /api/tenants/tenant-b/orders/42
Signature: valid for EXACT tenant-b target
Nonce: fresh, never used
Expected: authentication accepted, authorization denied
```

If you reuse a signature for tenant A's target and change the URL to tenant B, that case verifies only integrity, not authorization.

### 18.2. Avoiding False Positives in Tests

- Negative mutations use **fresh** nonces when proving signature mismatch, so replay checks do not mask the failure.
- Positive controls validly signing the new target must pass the verifier.
- Tests must not "pass" merely due to HTTP `404`, `403`, or the gateway failing to route to the service.
- Use test-only keys; **never run DDoS/fuzzing against production**.
- Tests account for log loss/sampling: seeing no event does not guarantee no request occurred.

## 19. Incident Response Checklist for Key Compromise

A leaked HMAC secret enables an attacker to sign valid requests within the credential's permissions while freshness/replay rules are met. **HMAC does not provide non-repudiation** because both client and server know the shared secret; a valid MAC alone cannot prove which human actor sent the request.

### 19.1. Response Workflow

1. **Triage:** classify suspected vs. confirmed exposure; identify affected credentials/versions/environments without pasting secrets into tickets.
2. **Containment:** restrict access to affected artifacts/logs/secret manager; temporarily disable credentials per severity.
3. **Key rotation/revocation:** provision a new secret/key ID over a trusted channel; revoke compromised keys and shorten overlap if the threat model demands it.
4. **Cache/region enforcement:** verify every instance stops accepting revoked keys, including across failovers/restores.
5. **Evidence:** collect security events, key lifecycle audits, deployment/config changes, and access/traces with proper ACLs; never use raw HMAC secrets as "sample evidence."
6. **Impact:** identify suspicious accepted requests, assess scope/tenant/authorization, and trace business side effects; never attribute attacks solely by IP or claimed key ID.
7. **Recovery:** monitor `401`/`403`/`5xx`, nonce/clock health, run active/revoked signed canaries, and verify secret non-leakage.
8. **Postmortem:** close the leakage vector, improve alerts/log retention, and re-evaluate cryptoperiod and ownership.

### 19.2. Checklist

- [ ] **KS-123:** runbook defines owner, key ID/version, severity, cutoff, communications, and revocation target.
- [ ] **KS-124:** key compromise triggers **credential rotation/revocation**, not merely deleting a log line containing the secret.
- [ ] **KS-125:** when preserving evidence, never replicate raw secrets into uncontrolled chat/tickets/wikis.
- [ ] **KS-126:** review accepted events post-exposure, evaluating granted permissions and real side effects.
- [ ] **KS-127:** inspect backups, snapshots, replicas, logging sinks, and CI artifacts that might retain secrets after cleanup.
- [ ] **KS-128:** post-remediation, run tests proving the revoked key is rejected across all routes/regions and after rollbacks.

## 20. Responsibility Matrix: Who Proves Each Control?

A checklist without owners and evidence quickly degrades into box-ticking.

| Control Group | Reference Owner | Minimum Evidence |
| --- | --- | --- |
| Key generation/provisioning | Security + client integration | CSPRNG/provisioning review, sample key policy |
| Secret storage/IAM | Platform/SRE | Secret manager policy, runtime identity, audit |
| Metadata/key lifecycle | Identity/security backend | Registry schema, revisions, rotation/revoke logs |
| Canonical contract | API/backend + SDK owner | Published contract, cross-language vectors |
| Crypto/verifier | Backend/security engineer | Unit & integration tests, provider policy |
| Anti-replay | Backend/SRE | Atomic reserve tests, failover/TTL drills |
| Gateway trust | Platform/API gateway owner | Route/header rewrite configs, E2E tests |
| Authorization | API/product security | Tenant/resource isolation tests |
| Telemetry/logging | SRE/security operations | Log redaction tests, dashboards, retention |
| Backup/restore | Platform/DR owner | Restore drills, revocation floor verification |
| Incident response | Security/operations | Runbooks, tabletop results, tracked actions |

In smaller teams, one group may own several items; **explicit ownership and evidence** are still required.

### 20.1. Practical Recording Example

```text
Control ID:      KS-69 (revocation applied across replicas)
Status:          FAIL
Environment:     staging
Evidence:        revoked test-key-v3 accepted on one stale pod
Impact:          unsafe key reuse after cutoff
Owner:           auth-platform
Action:          policy epoch fencing + cache invalidation
Release gate:    BLOCK
Validation:      multi-node revoked-key negative test + rollback drill
```

Never mark "PASS" just because config reads `revocationEnabled=true`; prove at runtime that old keys are rejected.

## 21. Pre-Production or Major-Change Review Process

### 21.1. Design Review Phase

1. Define the threat model: whether attackers can control headers, path/query, body, forwarded metadata, or client-side keys.
2. Define the **signed data set** and trust boundaries when gateways rewrite.
3. Review client/tenant scope, secret entropy, audience, and key/policy registry.
4. Define nonce namespace, atomic store, timestamp window, and failure modes.
5. Define separate route-level and resource-level authorization.
6. Lock rotation, cutoff, revocation, and backup recovery policies.

### 21.2. Implementation Review Phase

1. Review Java/JCA signer and canonicalization; never pass raw algorithm strings directly.
2. Review verifier: exact secret version, MAC length, constant-time comparison, key state.
3. Review Spring MVC/WebFlux security chains: matcher precedence, filter registration, body replay.
4. Review gateway: trusted forwarding/original URI, no identity spoofing, no fallbacks.
5. Review secret manager, IAM, logging, and caches.
6. Review `401`/`403`/`5xx` semantics and fail-closed paths.

### 21.3. Test / Release Gate Phase

1. Cross-language golden vectors and HMAC primitive known-answer tests.
2. Negative mutation tests with fresh nonces and positive controls.
3. Multi-node replay, concurrency, and chaos tests.
4. Revoked/expired keys, rotation overlap, and policy restore tests.
5. Valid HMAC with authz denied / cross-tenant tests.
6. End-to-end tests through the public gateway.
7. Secret leakage sentinel scans across logs, traces, metrics, and CI.
8. Runbooks and ownership sign-offs per P0/P1 severity.

**Never** approve a release with unresolved P0 findings lacking approved risk elimination.

## 22. Capstone Exercise: Audit an Intentionally Flawed HMAC System

Assume an `orders-api` system with these properties:

- Clients sign using HMAC-SHA256 over canonical method/public URI/Content-Type/raw JSON body hash, timestamp, and nonce.
- Server runs Spring Boot on two replicas behind a gateway, resolving key versions from a secret manager and storing nonces in Redis.
- Credential `client-A` is allowed only to read tenant A's orders.
- The system is rotating from `key-v3` to `key-v4`.
- A metadata backup was taken **before** `key-v3` was revoked.
- The gateway occasionally rewrites percent-encoded paths.
- One pod uses a key cache that does not pick up revocation updates immediately.
- When Redis errors, a code branch skips the nonce check.
- Debug logs may record raw signatures/secrets when exceptions occur.
- The HMAC filter has a branch assigning `ROLE_ADMIN` upon MAC match.

### 22.1. Tasks

1. Audit against `KS-01…KS-128`, marking **PASS/FAIL/N/A** with evidence.
2. Assign P0/P1/P2 severities; explain why **fail-open nonces, accepted revoked keys, and default `ROLE_ADMIN`** are P0.
3. Author an independent golden vector with concrete method, path, headers, body, timestamp, and nonce using a **test secret**.
4. Write a negative test altering the public target post-signing, using a fresh nonce and a positive control.
5. Write an integration test where HMAC succeeds yet `client-A` reads tenant B's order → authorization denied.
6. Run a multi-node concurrency test sending the exact signed request/nonce to two replicas; at most one may be accepted.
7. Simulate a Redis timeout; every nonce-dependent protected request must fail closed and never call the handler.
8. Simulate `key-v3` revoked, one replica with stale cache, and an old metadata snapshot; zero nodes may accept `key-v3`.
9. Verify secret non-leakage across logback appenders, responses, gateway logs, traces, and metrics using a **test-only** sentinel.
10. Write a rotation/revocation + backup recovery runbook anchored by a trusted epoch/revocation journal.
11. Verify that a new key restores only authentication; authorities and tenant ownership do not change implicitly.
12. Deliver a risk register, test outputs, owners, remediation deadlines, and a rollback plan that does not reopen weak schemes.

### 22.2. Sample Risk Register

| Finding | Severity | Test Evidence | Remediation |
| --- | --- | --- | --- |
| Redis outage → accept HMAC skipping nonce | **P0** | Fault-injection test accepted request | Fail closed `5xx` |
| Revoked v3 accepted on stale pod | **P0** | Multi-node revoked-key test | Cache fencing + authoritative revoke |
| MAC match → `ROLE_ADMIN` | **P0** | Valid HMAC + cross-tenant mutation | Trusted policy authz |
| Raw secret appears in logs | **P0** | Test-only sentinel scan | Stop leak, rotate affected key |
| Missing gateway encoded-path vector | P1/P2 per exposure | E2E route coverage gap | Contract vectors + ingress policy |
| Restore RTO unmeasured | Common P2 | DR drill missing | Schedule drill and report |

This is a **hypothetical intentionally flawed case**, not a real production finding. Never test against production keys or send requests to unauthorized systems.

## 23. Self-Assessment Questions

1. Does a 32-character ASCII secret derived from a user password inherently have 256 bits of entropy? Why or why not?
2. Can a key ID in an HTTP header serve as the authenticated principal as soon as a record lookup succeeds?
3. Why should each client/tenant have its own secret instead of sharing a global HMAC key?
4. Why does signer and verifier computing the same MAC not prove canonicalization is correct?
5. Why must algorithm ID and signing protocol version be bound to the MAC and policy?
6. Is a valid HMAC signature sufficient to accept a request replaying an old nonce?
7. When the nonce store returns a timeout or unknown reserve result, what should be returned and why?
8. If key v3 has a valid MAC yet is revoked, how must the server respond?
9. Is a backup with a valid integrity checksum taken before key revocation safe to publish directly?
10. Why does HMAC authenticating a client not prove that client may read orders of another tenant?
11. Does `Forwarded` standardize the original path/query? How should a proxy protect the signed target?
12. Before concluding a `401` spike is an attack, what other evidence is needed?
13. An HMAC secret leaked into CI logs: is deleting the log line sufficient, or what else is required?
14. Why can retrying `401` with legacy Basic/API-key auth create a downgrade vulnerability?
15. What risks does a multi-threaded shared `Mac` singleton introduce?
16. How do you prove a revoked key is rejected across deployment rollbacks and multi-region cache failovers?

**Guiding answers:** secrets require CSPRNG/true entropy; key IDs are hints only; MACs do not prevent replay or grant permissions; revocation needs anti-rollback authority; gateway trust boundaries must be explicit; dependency errors must fail closed; secret exposures require rotation/revocation and investigation; test evidence must cover the exact security stage under evaluation.

## 24. Final Acceptance Checklist and Conclusion

### 24.1. Ten Mandatory Pre-Acceptance Conditions

- [ ] **K1:** shared secrets are CSPRNG-generated, separated per credential/purpose/environment, and never exposed during provisioning, runtime, or logging.
- [ ] **K2:** key IDs, versions, and secret references reside in a trusted registry with lifecycle and audit; no global secrets or cross-tenant confusion.
- [ ] **K3:** algorithms/contracts are allowlisted and domain/MAC-bound; canonical method/URI/headers/body are independently tested.
- [ ] **K4:** verifier compares MACs using the exact key/version, rejecting revoked/expired keys and malformed signatures.
- [ ] **K5:** timestamps/nonces prevent replay across the distributed system via atomic state; dependency outages fail closed.
- [ ] **K6:** key rotation uses bounded overlap/cutoffs; revocations are enforced across caches, replicas, regions, and restores.
- [ ] **K7:** gateways preserve signed request semantics or supply verified edge trust assertions; spoofed identities/URIs are rejected.
- [ ] **K8:** authenticated principal and authorization are separated; permissions never come from raw headers or MAC matches alone.
- [ ] **K9:** logs, traces, and metrics protect secrets and carry audit reason codes and owners for investigation.
- [ ] **K10:** regression, fault-injection, DR, and incident drills verify invariants—not just the happy path.

### 24.2. When Is a Checklist Truly Valuable?

A checklist works when every item specifies **the right condition, responsible owner, repeatable evidence, and action on failure**. It does not replace threat modeling, automatically prove compliance, or substitute for real security testing. Yet it turns "HMAC is installed" into concrete questions:

- Does the secret have high entropy and isolated purpose?
- Does the signed request cover every field needing protection?
- Can a revoked key or replayed request still be accepted?
- Does the gateway alter signed fields or introduce trust confusion?
- Are valid HMACs lacking authority rejected prior to side effects?
- Can a restore or rollback resurrect an old vulnerability?

**Conclusion:** HMAC key security is a **lifecycle and systems** problem, not merely `Mac.getInstance("HmacSHA256")`. A strong shared secret must be provisioned, stored, scoped, versioned, rotated/revoked, and recovered safely. A sound canonical request must remain identical across client, gateway, and verifier, paired with atomic freshness/nonce checks and independent authorization policies. When backed by execution evidence and incident plans, learners can evaluate an HTTP HMAC implementation by its **real operational security**, rather than just seeing a signature match in a unit test.
