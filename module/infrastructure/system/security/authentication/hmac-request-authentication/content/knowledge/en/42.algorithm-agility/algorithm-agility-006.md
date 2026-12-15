# Dual algorithm period: operating two HMAC algorithms during transition

## 1. Objectives and context

The **Dual algorithm period** lesson belongs to the **Algorithm agility** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module teaches how to design HTTP request authentication using **HMAC with a shared secret** over a **canonical request** with an explicit signing contract covering HTTP method, URI, headers, and/or body. Alongside MAC verification, the system must handle timestamp/nonce anti-replay, manage key rotation, test gateways/proxies, and distinguish **authentication** from **authorization**.

**Algorithm agility** is the ability to change cryptographic algorithms according to policy and system lifecycle without breaking all clients simultaneously. A **Dual algorithm period** is a transition window during which the server **intentionally** accepts two approved signing algorithms, while each credential/client remains bound by its algorithm policy, key state, deadlines, and verification conditions.

Illustrative example: a system currently supports `HMAC-SHA256`, wants to add `HMAC-SHA512` for certain clients, and eventually stops accepting the older algorithm on new APIs. **This is strictly a migration example**; HMAC-SHA256 remains a strong algorithm and is widely used when implemented properly. Do not automatically conclude it is insecure simply because SHA-512 produces a longer output. Reasons for switching can include organizational policy, compliance, system standardization, or new design requirements.

After this lesson, learners can:

1. Distinguish **MAC algorithm**, **canonicalization version**, **credential/key rotation**, **signature encoding**, and **HTTP/TLS transport**.
2. Design a request contract that explicitly records algorithm, version, and key ID; prevent **algorithm confusion** and **downgrade** from unprotected negotiation mechanisms.
3. Define server-side policy **per credential/client** instead of trying every algorithm until one signature matches.
4. Operate a deadline-bounded dual period, enforcing active/revoked key states, timestamps/nonces, and controlled rollbacks.
5. Write a Java/JCA verifier with an algorithm allowlist and safe MAC comparison; never pass client-supplied algorithm strings directly into `Mac.getInstance(...)`.
6. Write test vectors, unit/contract/integration tests, and track migration progress across gateways/backends.
7. Recognize when a dual period **must not** be opened: when the old algorithm or shared secret has lost trust.

## 2. What does a dual algorithm period actually accept?

An HMAC request comprises at least three independent layers:

```text
HTTP request bytes
  └─ canonicalization contract/version
       └─ MAC algorithm + secret belonging to the credential
            └─ wire signature encoding
```

Consider the table:

| Attribute | Old value | New value | Must they change together? |
|---|---|---|---|
| MAC algorithm | `HMAC-SHA256` | `HMAC-SHA512` | No, but must be bound to credential and policy |
| Body hash algorithm | `SHA-256` | Can remain `SHA-256` | No. Body digest is distinct from MAC algorithm |
| Canonical format | `HMAC-REQ-1` | `HMAC-REQ-2` when contract must change | No. A single canonical version can be shared |
| Secret/key ID | `partner-a-old` | `partner-a-new` | Should use independent keys when changing algorithms |
| Signature encoding | Unpadded Base64URL | Can keep the same encoding | No. Output length changes with MAC |
| Transport | HTTP/1.1 + TLS | HTTP/2 + TLS | Not directly tied to MAC algorithm |
| Client authorization | Scope/tenant/resource | Remains per principal and policy | Never escalate permissions just for using a new algorithm |

An API can use a **SHA-256 body digest** in both contracts while computing the outer MAC using either HMAC-SHA256 or HMAC-SHA512. Never confuse `SHA-256(body)` with `HMAC(secret, canonical)`; body SHA-256 is **unkeyed** and has integrity protection only because that digest sits inside the signed canonical request.

**The goal of a dual period is not** "just try both SHA-256 and SHA-512 and trust whichever matches". The goal is **two identified configurations supported concurrently**, with each request evaluated strictly against **one bound configuration**.

### 2.1. Three distinct operational states

```mermaid
flowchart LR
    A["PREPARE: only old allowed in production"] --> B["DUAL: old for legacy, new for migrated clients"]
    B --> C["NEW_ONLY: only new accepted"]
    C --> D["REMOVE: retire legacy code/keys/policies after retention"]
```

In **PREPARE**, the server may already deploy code understanding the new algorithm without enabling it for live clients. In **DUAL**, both old and new may be accepted **within policy scope**. In **NEW_ONLY**, all legacy credentials have expired or been revoked; never try old as a fallback. In **REMOVE**, clean up legacy keys/tokens, legacy code branches, and leftover policies/metrics once required audit records are retained.

If the old algorithm is broken under the threat model or the old secret is compromised, **never keep accepting old during a grace period** just for compatibility. Prioritize revocation, provisioning new credentials, and safe outage/recovery handling.

## 3. Threats when two algorithms coexist

### 3.1. Uncontrolled downgrade

Suppose a client has migrated to HMAC-SHA512, yet some component encounters an error and automatically "retries with HMAC-SHA256". If error hints or negotiation endpoints are unauthenticated, an attacker able to tamper with negotiation responses can trick the client into **signing with the legacy mechanism** if it still retains the old secret.

```text
Client wants to send NEW
  → receives message "server does not support NEW"
  → SDK auto-falls back to OLD, using still-stored old secret
  → old request is accepted by DUAL server
```

Never automatically downgrade because of 401, 403, or 5xx. Clients should **pin** the signing configuration per provisioned account/endpoint/credential; switching algorithms is an **authorized configuration decision**, never driven by an arbitrary Internet response.

Once a client/credential is marked **NEW_ONLY**, the server must reject old even if the old key remains in the secret store for audit/recovery. Never use a global flag `acceptOld=true` to bypass per-client policy.

### 3.2. Algorithm confusion

A request declares `X-HMAC-Algorithm: HMAC-SHA512`, yet the verifier picks an algorithm based on another header name, signature length, or sequential trial. Inconsistent branches lead to **algorithm confusion**. Other variants:

- Using `"SHA256"`, `"HmacSHA256"`, `"HS256"`, `"hmac-sha256"` as aliases across hops without a contract.
- Accepting `alg=none`, empty strings, unlisted algorithms, or calling `Mac.getInstance(algFromHeader)`.
- Receiving two duplicate `X-HMAC-Algorithm` headers where the gateway reads the first and the backend reads the last.
- Allowing one key ID to pick arbitrarily across multiple unbound algorithms and secrets.
- Falling back to old when the new signature check fails.
- Trusting algorithms inside JWTs/metadata from untrusted sources as if they were server policy.

**Simply putting an algorithm string in a header provides zero protection.** The header must lie within the MAC-protected data (or an equivalent binding layer), while the server resolves policy from a trusted source.

### 3.3. Confusing key rotation with algorithm migration

Key rotation and algorithm changes can happen together, yet differ fundamentally:

- **Key rotation:** changing shared secret/key ID, possibly keeping HMAC-SHA256.
- **Algorithm migration:** switching `HmacSHA256` to `HmacSHA512`, requiring aligned canonical contract/signature length/policy.
- **Revocation:** a credential is no longer permitted even when a valid MAC can be computed.
- **Authorization:** determining whether the authenticated principal may call a method/resource/tenant.

Reusing the exact same secret across old and new blurs operational/revocation audit boundaries and increases cross-protocol risks. **Use independent secrets and key IDs per credential/algorithm**, generated by a CSPRNG and stored in a secret store. Never reuse production secrets in test vectors.

## 4. Illustrative signing contract: algorithm as a bound component

A protocol should choose **finite wire algorithm names** with explicit internal mappings:

| Wire algorithm | JCA name | Raw MAC bytes | Unpadded Base64URL |
|---|---|---:|---:|
| `HMAC-SHA256` | `HmacSHA256` | 32 | 43 characters |
| `HMAC-SHA512` | `HmacSHA512` | 64 | 86 characters |

These lengths apply to full HMAC-SHA256/HMAC-SHA512 outputs. If a contract supports truncation, define exact minimum length, generation, and verification rules; **never silently accept shortened signatures**.

An architectural teaching contract **HMAC-REQ-2** might look like:

```text
HMAC-REQ-2
<ALGORITHM>
<METHOD>
<RAW_PATH>
<RAW_QUERY_OR_EMPTY>
<KEY_ID>
<TIMESTAMP_SECONDS>
<NONCE>
<LOWER_HEX_SHA256_BODY>
```

Mandatory rules:

1. Join lines with a single LF byte (`\n`), UTF-8 encoded, with no trailing newline.
2. `ALGORITHM` is strictly one of `HMAC-SHA256` or `HMAC-SHA512`. **Never** accept another algorithm from requests without a new version/policy.
3. `METHOD` comes from the actual method at the verification point with contract-defined casing; never rely on an unauthenticated `X-Original-Method`.
4. `RAW_PATH` and `RAW_QUERY` are defined at the **exact signing/verification boundary**. A rewriting gateway must verify ingress first, then construct a fresh outbound canonical string if re-signing.
5. `KEY_ID` points to a credential in the registry. Each credential has a fixed `algorithm`, independent secret, `ACTIVE/REVOKED` state, owner, audience, and validity window.
6. `TIMESTAMP_SECONDS` and `NONCE` are inside the signed payload; the server enforces clock skew and atomically claims the nonce.
7. `LOWER_HEX_SHA256_BODY` hashes the **actual received body bytes** (after removing HTTP framing, before parsing/re-serializing content).
8. If any other header (`Content-Type`/`Content-Encoding`/Host/tenant claim...) affects backend behavior, bind it via signed headers or fixed, tested policy.
9. Enforce size limits on method/path/headers/signature/body and reject LF/CR characters in metadata to prevent ambiguity across canonical lines.

Example POST request with body `{"amount":100}` and headers:

```http
POST /v2/payments?mode=fast HTTP/1.1
Host: api.example.test
X-HMAC-Version: HMAC-REQ-2
X-HMAC-Algorithm: HMAC-SHA512
X-Key-Id: partner-a-new
X-Timestamp: 1795800000
X-Nonce: n-unique-42
X-Signature: <BASE64URL_HMAC_SHA512_SIGNATURE>
Content-Type: application/json
```

Illustrative canonical string:

```text
HMAC-REQ-2
HMAC-SHA512
POST
/v2/payments
mode=fast
partner-a-new
1795800000
n-unique-42
<LOWER_HEX_SHA256_OF_EXACT_BODY_BYTES>
```

Putting version/algorithm in the canonical input stops an attacker from **swapping only the algorithm header while keeping the old signature** to force a different interpretation. Still, full downgrade resistance requires **server-side policy and client-side pinning**: when a client genuinely signs old with its old secret during the DUAL period, that remains valid if policy still permits it.

### 4.1. One signature or two signatures per request?

Simple design in this lesson: **each request carries one algorithm, one key ID, and one signature**. During migration, clients send either old or new per their provisioned config; the server never tries both.

Some systems opt for **dual-signature** (a single request carrying both old and new HMACs) to verify readiness or guard high-risk transitions. That is a **different protocol** requiring explicit specification of whether both signatures cover the same canonical bytes, how metadata is protected, `AND` vs. `OR` verification semantics, audience, anti-replay, header limits, and rollback. If the server permits unconditional `OR`, a single valid old signature can defeat enforcing NEW.

Never add two signature headers just to "increase security" without a contract; it creates proxy/parser ambiguity.

### 4.2. What if the legacy canonical format lacked an algorithm field?

Many older HMAC APIs sign only:

```text
<METHOD>
<RAW_URI>
<TIMESTAMP>
<NONCE>
<BODY_DIGEST>
```

You cannot pretend the algorithm/version was signed when absent from legacy canonical bytes. Acceptable transition paths:

- Keep a **separate legacy parser/validator** that selects `HMAC-SHA256` exclusively from the **old** key ID, endpoint, or trusted policy—never from a client-controlled `alg`.
- Issue **distinct key IDs** for the new `HMAC-REQ-2` contract; server policy binds new keys strictly to HMAC-SHA512 and V2 canonicalization.
- Never "try both V1 and V2 canonical formats for the same signature". A fallback pass can cause downgrade or hide contract bugs.
- Once a key/client moves to NEW_ONLY, reject V1 even if the old secret remains in the vault.
- Plan legacy code removal after the deadline and test that every route/gateway node enforces the policy.

This is a **protocol migration** boundary, not just swapping a Java library algorithm name parameter.

## 5. Credential policy: authority resides on the server

A registry model:

| Field | Example | Nature |
|---|---|---|
| `credentialId` | `cred-17` | Immutable internal ID |
| `keyId` | `partner-a-new` | ID sent in request, looked up in registry |
| `ownerClientId` | `partner-a` | Taken from registry, never directly from client header |
| `tenantId` | `tenant-a` | Access binding and cross-tenant protection |
| `algorithm` | `HMAC-SHA512` | **Server-defined**, fixed for the credential |
| `canonicalVersion` | `HMAC-REQ-2` | Only accepts matching contract |
| `secretRef` | `vault://...` | Controlled locator, never exposed in logs/clients |
| `state` | `ACTIVE` or `REVOKED` | Credential validity independent of MAC |
| `notBefore`/`expiresAt` | UTC timestamps | Disallow key usage outside validity bounds |
| `audience`/`allowedRoutes` | `partner-payments` | Prevents misdirected credential use |
| `policyRevision` | `42` | Used for auditing and stale cache detection |
| `migrationPhase` (per client) | `DUAL` or `NEW_ONLY` | Actual policy permitting old/new |

**Select algorithm from policy**, never:

```java
// WRONG: never pass unchecked Internet strings into JCA.
Mac mac = Mac.getInstance(request.getHeader("X-HMAC-Algorithm"));
```

Even if JCA rejects `none`, doing so hands algorithm/provider choice to untrusted requests and bypasses migration policy.

Safe decision flow:

```mermaid
flowchart TD
    A["HTTP request + signing headers"] --> B["Validate size, syntax, header uniqueness"]
    B --> C["Lookup credential by keyId"]
    C --> D{"Registry available?"}
    D -- "No" --> X["503/5xx fail-closed"]
    D -- "Yes" --> E["Read server-side algorithm, canonical version, state, phase"]
    E --> F{"Requested metadata matches policy?"}
    F -- "No" --> N["401 generic auth failure"]
    F -- "Yes" --> G["Canonical bytes with actual HTTP fields + signed alg/version"]
    G --> H["HMAC with credential's pinned JCA algorithm"]
    H --> I{"Fixed-length MAC match?"}
    I -- "No" --> N
    I -- "Yes" --> J["Timestamp window + atomic nonce claim"]
    J -- "Store error" --> X
    J -- "Rejected" --> N
    J -- "Accepted" --> K["Authenticated principal from registry"]
    K --> L["Authorization by scope/tenant/resource"]
```

To mitigate timing oracles on key existence/revocation, a **dummy-key work path** can be executed on lookup miss per the threat model, provided it **never** issues a principal. Timing and dummy MAC defenses are orthogonal to which algorithms the dual period supports: lookup/cache differences and public responses must be controlled.

## 6. Designing separate keys for old and new

A DUAL state typically holds:

```text
Client: partner-a
  cred-old-17:
    keyId=partner-a-2025
    algorithm=HMAC-SHA256
    canonicalVersion=HMAC-REQ-1
    secretRef=vault/partner-a/old
    state=ACTIVE until migration deadline

  cred-new-31:
    keyId=partner-a-2026
    algorithm=HMAC-SHA512
    canonicalVersion=HMAC-REQ-2
    secretRef=vault/partner-a/new
    state=ACTIVE, notBefore=<cutover plan>
```

Old and new keys are **two independently auditable credentials**. The registry enables:

- Revoking old without interrupting new.
- Measuring old/new usage by **actually authenticated credential**, not self-declared `X-Key-Id`.
- Setting distinct deadlines per client/tenant/audience.
- Bumping policy revision and invalidating caches when moving to NEW_ONLY.
- Tracing requests using the old algorithm while still permitted.

### 6.1. Why not reuse the same secret?

HMAC can compute over different algorithms with the same secret, yet **separating keys** limits blast radius:

1. Old keys can be revoked immediately once a client finishes migrating.
2. Secret exposure in a legacy system does not grant access to new credentials.
3. Simplifies access control and auditing per key ID/algorithm/audience.
4. Prevents a gateway from switching algorithms using the same secret if request metadata is altered.
5. Simplifies retiring old key issuance and purging from secure storage after retention.

If infrastructure constraints force sharing root material, use a reviewed **key derivation function with domain separation** and cryptographic policy—never naively concatenate the algorithm name onto the secret. For practical exercises, **generating independent random secrets** is easier to test and operate.

### 6.2. Still guard nonces across both algorithms

Suppose each credential has its own replay namespace:

```text
nonce:cred-old-17:N100
nonce:cred-new-31:N100
```

A client holding both secrets could sign **two identical business requests** using the same nonce `N100` for old and new, passing separate replay guards. That is not necessarily an attack—the two signatures are valid requests. However, if anti-replay is required at the **client/audience level** throughout the dual period, consider a shared namespace:

```text
nonce:<tenantId>:<verifiedClientId>:<audience>:<nonce>
```

Use only `verifiedClientId` from a trusted credential registry/state, never from self-declared headers. Align the client contract: nonces must be **unique across all active credentials** if using a shared namespace. Use atomic operations and a TTL matching the timestamp window + clock skew; handle overly long namespaces or unusual nonces via controlled hashing to avoid Redis key abuse.

**Limitation:** nonces only prevent **repeating the same nonce within a namespace**. They do not stop creating two new requests for the same business action using **distinct nonces**; payments/orders still need business-layer idempotency keys. Also, never claim nonces before MAC validation; if the store is uncertain due to timeout, **fail closed**.

## 7. Java 17: defining explicit algorithms and policies

The following code illustrates a **verifier core**: validating algorithm/version against the registry, computing MAC via JCA per credential, and comparing signatures. It does not replace the HTTP parser, credential store, timestamp/nonce checks, authorization, or policy lifecycle; those layers wrap around it.

### 7.1. Algorithm enum, credential, and input

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import java.util.Set;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

enum HmacAlgorithm {
    HMAC_SHA256("HMAC-SHA256", "HmacSHA256", 32),
    HMAC_SHA512("HMAC-SHA512", "HmacSHA512", 64);

    private final String wire;
    private final String jca;
    private final int macBytes;

    HmacAlgorithm(String wire, String jca, int macBytes) {
        this.wire = wire;
        this.jca = jca;
        this.macBytes = macBytes;
    }

    String wire() { return wire; }
    String jca() { return jca; }
    int macBytes() { return macBytes; }

    static HmacAlgorithm parseExactWire(String candidate) {
        for (HmacAlgorithm item : values()) {
            if (item.wire.equals(candidate)) {
                return item;
            }
        }
        throw new IllegalArgumentException("Unsupported HMAC algorithm");
    }
}

enum CredentialState { ACTIVE, REVOKED }

record HmacCredential(
        String keyId,
        String ownerClientId,
        String tenantId,
        HmacAlgorithm algorithm,
        String canonicalVersion,
        CredentialState state,
        byte[] secret) {
}

record IncomingSignedRequest(
        String method,
        String rawPath,
        String rawQuery,
        byte[] body,
        String versionHeader,
        String algorithmHeader,
        String keyId,
        String timestamp,
        String nonce,
        String signature) {
}
```

In production, never store secrets in a mutable byte-array `record` that generates `toString()`: records auto-generate `toString` and accessors that can leak secrets in debug output or expose shared array references. **The code above only illustrates types and JCA usage;** production code should use a credential descriptor holding IDs/policy plus a secure secret handle, avoiding DTOs with raw secrets in uncontrolled logs/caches. If the app must handle `byte[]` in RAM, minimize lifetime, restrict access, copy carefully, and dispose per secret store practices.

### 7.2. Canonicalization and HMAC

```java
final class HmacV2Crypto {
    private static final String VERSION = "HMAC-REQ-2";
    private static final Set<String> METHODS = Set.of(
            "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE");

    static String canonical(
            IncomingSignedRequest req,
            HmacAlgorithm algorithm) {

        if (!VERSION.equals(req.versionHeader())) {
            throw new IllegalArgumentException("Wrong canonical version");
        }
        if (!METHODS.contains(req.method())) {
            throw new IllegalArgumentException("Unsupported method");
        }

        String path = Objects.requireNonNull(req.rawPath());
        String query = req.rawQuery() == null ? "" : req.rawQuery();
        requireSignedField(req.keyId());
        requireSignedField(req.timestamp());
        requireSignedField(req.nonce());

        if (!path.startsWith("/")) {
            throw new IllegalArgumentException("Invalid raw path");
        }
        requireNoNewline(path);
        requireNoNewline(query);

        byte[] bodyBytes = Objects.requireNonNull(req.body());
        byte[] digest;
        try {
            digest = MessageDigest.getInstance("SHA-256")
                    .digest(bodyBytes);
        } catch (GeneralSecurityException failure) {
            throw new IllegalStateException(failure);
        }

        return String.join("\n",
                VERSION,
                algorithm.wire(),
                req.method(),
                path,
                query,
                req.keyId(),
                req.timestamp(),
                req.nonce(),
                HexFormat.of().formatHex(digest));
    }

    static byte[] compute(
            HmacAlgorithm algorithm, byte[] secret, String canonical) {
        Objects.requireNonNull(secret);
        try {
            // Algorithm comes from an allowlisted enum; NEVER pass an
            // arbitrary string from an HTTP header straight into Mac.getInstance.
            Mac mac = Mac.getInstance(algorithm.jca());
            mac.init(new SecretKeySpec(secret, algorithm.jca()));
            return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException failure) {
            throw new IllegalStateException(
                    "Approved MAC algorithm/provider unavailable", failure);
        }
    }

    static String sign(
            HmacAlgorithm algorithm, byte[] secret, String canonical) {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(compute(algorithm, secret, canonical));
    }

    private static void requireSignedField(String value) {
        if (value == null || !value.matches("[A-Za-z0-9._-]{1,128}")) {
            throw new IllegalArgumentException("Bad signing field");
        }
    }

    private static void requireNoNewline(String value) {
        if (value.indexOf('\r') >= 0 || value.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Ambiguous canonical field");
        }
    }
}
```

**Important:** this is an illustrative format contract. Production should define a strict canonical schema for absolute/relative URIs, empty queries, duplicate signed headers, `Content-Encoding`, decoded/percent-encoded paths, body sizes, raw HTTP methods, and authorization-relevant fields. `requireSignedField` is minimal example validation and does not replace HTTP parsing/hardening.

### 7.3. Checking MAC against pinned policy

```java
final class HmacV2VerifierCore {
    private HmacV2VerifierCore() {}

    static boolean verify(
            IncomingSignedRequest req,
            HmacCredential credential,
            boolean ownerAllowsAlgorithm) {

        // Metadata already parsed from unique HTTP headers with bounded sizes.
        if (credential == null || !ownerAllowsAlgorithm) {
            return false;
        }
        if (credential.state() != CredentialState.ACTIVE) {
            return false;
        }
        if (!credential.keyId().equals(req.keyId())) {
            return false;
        }
        if (!"HMAC-REQ-2".equals(credential.canonicalVersion())
                || !credential.canonicalVersion()
                    .equals(req.versionHeader())) {
            return false;
        }

        HmacAlgorithm requested;
        try {
            requested = HmacAlgorithm.parseExactWire(
                    req.algorithmHeader());
        } catch (IllegalArgumentException unsupported) {
            return false;
        }
        if (requested != credential.algorithm()) {
            // Never try HMAC-SHA256 or HMAC-SHA512 as a fallback.
            return false;
        }

        String canonical;
        try {
            canonical = HmacV2Crypto.canonical(req, requested);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        byte[] expected = HmacV2Crypto.compute(
                credential.algorithm(), credential.secret(), canonical);

        byte[] received;
        try {
            String value = Objects.requireNonNull(req.signature());
            int expectedChars = requested == HmacAlgorithm.HMAC_SHA256
                    ? 43 : 86;

            // This contract uses unpadded Base64URL and canonical encoding.
            if (value.length() != expectedChars) {
                return false;
            }
            received = Base64.getUrlDecoder().decode(value);
            if (received.length != requested.macBytes()) {
                return false;
            }
            if (!Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(received).equals(value)) {
                return false;
            }
        } catch (IllegalArgumentException | NullPointerException failure) {
            return false;
        }

        return MessageDigest.isEqual(expected, received);
    }
}
```

**Security and implementation limitations to note:**

- `ownerAllowsAlgorithm` merely represents a **trusted policy result** (accounting for tenant/client, audience, migration phase, route, and time). Never pass a boolean derived from a client header.
- `verify` must use a credential looked up by key ID from a trusted registry; establish principal/identity **only after** MAC and freshness verification, never from a self-declared key ID.
- The function returns a boolean for straightforward unit testing; a **real application** must separate 401 from 503 (secret/replay store failures) and never treat provider/JCA failures as client bad signatures.
- The example is not constant-time across the **entire verifier**: parsing, lookup, state checks, and format validation branch differently. `MessageDigest.isEqual` avoids early-exit loops during MAC comparison; design dedicated timing-oracle defenses where the threat model demands them.
- If the HMAC-SHA512 secret is an independent random key, it need not be exactly 64 bytes matching the output length; secret length must meet security policy, typically generated by a CSPRNG with high entropy (e.g., at least 256 bits).
- `MessageDigest.isEqual` accepts only two decoded byte arrays. Never use `String.equals` on Base64 signatures as the final cryptographic check.
- The verifier core **does not check timestamp, nonce, expiry, audience, scope, key rotation, body limits, or authorization**; do not deploy this class into production as a complete authentication filter.

### 7.4. Authentication orchestration layer

The application should follow this overall pipeline:

```text
HTTP parser / trusted proxy boundary
  → validate signing header uniqueness, size, syntax
  → lookup credential + owner policy (fail-closed if store unavailable)
  → check credential state, policy revision, allowed algorithm/canonical version
  → canonicalize actual method/raw URI/body bytes
  → compute HMAC per credential.algorithm, compare signature
  → validate signed timestamp / bounded clock skew
  → atomic claim nonce (Redis SET NX EX or equivalent)
  → create authenticated principal from registry
  → authorization by scope, tenant, method/resource
  → handler; safe logs/metrics
```

Depending on the threat model, early timestamp validation may save resources, though it alters timing/attribution behavior. **Never claim a nonce before the MAC is valid**, preventing attackers from exhausting legitimate clients' nonces with bad requests. Regardless of ordering, a request lacking trusted credential state or unverified for nonces **must never proceed**.

## 8. Client-by-client migration: avoid "global enable flags"

A safe dual period plan requires **measurable operational milestones**. Purely hypothetical example:

| Phase | Server | Client | Exit condition |
|---|---|---|---|
| 0. Inventory | Inventory active algorithms/versions/credentials | Identify SDKs and owners | Know which clients still use old |
| 1. Prepare | Deploy new parser/allowlist, test gateway + rollback | Provision new keys, SDK supports new | Contract and load tests pass |
| 2. Opt-in DUAL | Accept old for legacy and new for new credentials | Individual clients pin new for canary | Sufficient valid new traffic, zero signing bugs |
| 3. Enforce per-client NEW_ONLY | Revoke old allowance for migrated clients | No fallback | Zero verified old traffic for that client |
| 4. Global cutover | Block old across all nodes/routes; revoke old credentials | Use new only | Zero legitimate clients depend on old |
| 5. Remove | Delete old code, purge secrets on schedule, retain audit logs | Update documentation | Security review and cleanup complete |

No single automatic migration date suits every system. Agree on deadlines with partners based on risk, SLAs, and support policies. **After the deadline**, even validly signed requests using old keys must be rejected. If the old algorithm is found weak or banned, shorten or eliminate DUAL per risk decision.

### 8.1. Per-client policy and pinning

Example registry policy:

```json
{
  "clientId": "partner-a",
  "audience": "partner-payments",
  "phase": "DUAL",
  "policyRevision": 42,
  "legacyCredentials": ["cred-old-17"],
  "newCredentials": ["cred-new-31"],
  "newAlgorithm": "HMAC-SHA512",
  "legacyAcceptUntil": "2026-12-31T00:00:00Z"
}
```

This is **illustrative data**, not a live policy. Once a client moves to `NEW_ONLY`, the server must not let `cred-old-17` pass just because a global flag remains on; state + phase + deadline from the trusted source decide.

**SDK pinning rule:** The SDK stores the `HMAC-REQ-2/HMAC-SHA512/keyId-new` selection from verified/controlled configuration. Upon receiving `401`, the SDK **never** re-signs with the old key. On `503`, the SDK may retry with backoff/idempotency policy, never changing algorithms to "try its luck".

### 8.2. Races during policy updates and caching

Suppose at 10:00 the registry switches `partner-a` from DUAL to NEW_ONLY, while Gateway B caches old state until 10:05. During that stale window, Gateway B could keep accepting old signatures. Therefore:

- Update policy revision/version and credential state in the authoritative source.
- Invalidate caches / push events to all verifiers; track acks, propagation lag, and unreachable nodes.
- Where immediate cutoff is mandatory, use freshness checks/epochs or strong authoritative queries, failing closed if freshness cannot be proven.
- Define **effective time** and any permitted **eventual consistency window**; never promise "instantaneous" solely by publishing an event.
- Test new requests with old keys over persistent keep-alive/HTTP/2 connections after cutover. Never reuse authentication results from an earlier request.

When a request is verified **before** cutover yet is still executing business logic as cutover occurs, define an explicit policy: whether cutover applies only to new authentication decisions or also re-checks before sensitive commits.

### 8.3. Bounded rollback

A technical rollback may be necessary if a new SDK fails for some client cohort. Yet "flipping the flag back to DUAL" can **reopen downgrade** for clients already at NEW_ONLY. Rollback procedures require approval, scope by client/tenant/audience, an end timestamp, reason, and audit trail, without arbitrarily resurrecting revoked keys.

If rolling back would require reusing an old key suspected of compromise, **never** sacrifice security for availability; issue new credentials under a safe algorithm/policy or use an approved recovery path.

## 9. Downgrade resistance and what a dual period cannot guarantee

A logical principle to grasp:

> **While the server intentionally accepts valid old signatures, you cannot claim to have completely eliminated use of the old algorithm.**

Risk-reduction controls:

1. Let **owner policy** dictate valid algorithms; never let clients request re-enabling old.
2. Once migrated, clients **pin new**; never use public error messages to trigger fallback.
3. Provision independent new secrets/key IDs; keep old strictly for unmigrated credentials.
4. Bind version/algorithm in the new canonical format; keep legacy parsing/versioning separate.
5. Never try multiple algorithms or canonical formats and accept the first match.
6. Block unsupported `alg`, duplicate metadata headers, and unsigned algorithm aliases.
7. Maintain deadlines, metrics, and alerts for last verified old usage and stale nodes.
8. At period end, **revoke old credentials** rather than merely hiding docs or UI.
9. Apply NEW_ONLY to backup/DR, canary, and secondary regions as well; a stale node becomes a bypass path.

If an attacker **already knows the old secret while old remains ACTIVE**, they can craft valid old requests during the DUAL period. No server-side algorithm check fixes that risk. Only revoking/blocking the old key and bounding scope/permissions closes that avenue.

### 9.1. Do not advertise the old algorithm in 401 errors

Never return a response like:

```json
{
  "error": "HMAC-SHA512 invalid; retry with HMAC-SHA256",
  "knownKeyId": true,
  "legacyAllowedUntil": "2026-12-31T00:00:00Z"
}
```

It invites automated client downgrade and leaks key existence and migration schedules. Return a generic public error per contract, guiding upgrades via an **authenticated control plane**, versioned SDK docs, and authorized support channels.

## 10. Error mapping during the dual period

Even while accepting two algorithms, error responses should retain consistent client semantics:

| Scenario | Public HTTP | Controlled internal reason |
|---|---|---|
| Unknown key ID, revoked key, wrong MAC, algorithm disallowed for credential | **401** | `unknown_key` / `revoked_key` / `invalid_mac` / `algorithm_not_allowed` |
| Legacy credential blocked because client is NEW_ONLY | **401** | `legacy_algorithm_disabled` |
| Timestamp outside window / nonce replay | **401** | `timestamp_window` / `nonce_replay` |
| Valid HMAC lacking route/tenant/resource permission | **403** (or 404 per policy) | `authorization_denied` |
| Malformed HTTP header syntax at parser | **400/431** per parser | `malformed_http` / `header_too_large` |
| Body exceeds limit | **413** | `payload_too_large` |
| Rate limit/quota exceeded | **429** | `rate_limited` |
| Credential registry, KMS/vault, or nonce store unavailable | **503/5xx**, fail-closed | `credential_store_unavailable` / `nonce_store_unavailable` |
| Gateway–backend internal key signing error | Internal 401, public **5xx** per gateway policy | `internal_gateway_auth_error` |
| Upstream timeout | **504** | `upstream_timeout` |

Illustrative public 401:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="partner-api"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-9f12

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-9f12"
}
```

`HMAC` in `WWW-Authenticate` is an **API-defined scheme**, not a universal built-in scheme in all clients. A 401 must carry an appropriate challenge per HTTP semantics, yet **never** expose per-credential allowed algorithms in the response. Successfully migrating algorithms does not alter authorization: principal/tenant/scopes come from the registry, not self-declared client headers.

## 11. Unit testing: algorithm pinning and downgrade detection

The JUnit 5 samples below exercise the Java code in section 7. Because `HmacV2VerifierCore` checks only the MAC, these tests **do not replace** tests for timestamps, nonces, registry key states, and Spring Security.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class DualAlgorithmVerifierTest {

    private static final byte[] OLD_SECRET =
            "old-secret-32-bytes-for-tests!!!"
                    .getBytes(StandardCharsets.UTF_8);

    private static final byte[] NEW_SECRET =
            "new-secret-32-bytes-for-tests!!!"
                    .getBytes(StandardCharsets.UTF_8);

    private static HmacCredential credential(
            String keyId, HmacAlgorithm algorithm, byte[] secret) {
        return new HmacCredential(
                keyId, "partner-a", "tenant-a", algorithm,
                "HMAC-REQ-2", CredentialState.ACTIVE, secret);
    }

    private static IncomingSignedRequest unsigned(
            String keyId, String algorithm, String nonce) {
        return new IncomingSignedRequest(
                "POST", "/v2/payments", "mode=fast",
                "{\"amount\":100}".getBytes(StandardCharsets.UTF_8),
                "HMAC-REQ-2", algorithm, keyId,
                "1795800000", nonce, "");
    }

    private static IncomingSignedRequest signed(
            IncomingSignedRequest base,
            HmacAlgorithm algorithm,
            byte[] secret) {
        String canonical = HmacV2Crypto.canonical(base, algorithm);
        String signature = HmacV2Crypto.sign(algorithm, secret, canonical);
        return new IncomingSignedRequest(
                base.method(), base.rawPath(), base.rawQuery(),
                base.body(), base.versionHeader(), base.algorithmHeader(),
                base.keyId(), base.timestamp(), base.nonce(), signature);
    }

    @Test
    void bothApprovedAlgorithmsCanWorkDuringDualPhase() {
        HmacCredential old = credential(
                "partner-a-old", HmacAlgorithm.HMAC_SHA256, OLD_SECRET);
        HmacCredential fresh = credential(
                "partner-a-new", HmacAlgorithm.HMAC_SHA512, NEW_SECRET);

        IncomingSignedRequest oldReq = signed(
                unsigned(old.keyId(), "HMAC-SHA256", "nonce-old-1"),
                old.algorithm(), old.secret());
        IncomingSignedRequest newReq = signed(
                unsigned(fresh.keyId(), "HMAC-SHA512", "nonce-new-1"),
                fresh.algorithm(), fresh.secret());

        assertTrue(HmacV2VerifierCore.verify(oldReq, old, true));
        assertTrue(HmacV2VerifierCore.verify(newReq, fresh, true));
        // true represents DUAL policy computed from a trusted registry.
    }

    @Test
    void newOnlyClientRejectsOldEvenWithValidMac() {
        HmacCredential old = credential(
                "partner-a-old", HmacAlgorithm.HMAC_SHA256, OLD_SECRET);
        IncomingSignedRequest oldReq = signed(
                unsigned(old.keyId(), "HMAC-SHA256", "nonce-old-2"),
                old.algorithm(), old.secret());

        assertFalse(HmacV2VerifierCore.verify(oldReq, old, false));
        // false represents NEW_ONLY policy: strictly no fallback.
    }

    @Test
    void changedAlgorithmHeaderCannotReuseSignature() {
        HmacCredential fresh = credential(
                "partner-a-new", HmacAlgorithm.HMAC_SHA512, NEW_SECRET);
        IncomingSignedRequest correct = signed(
                unsigned(fresh.keyId(), "HMAC-SHA512", "nonce-new-2"),
                fresh.algorithm(), fresh.secret());

        IncomingSignedRequest tampered = new IncomingSignedRequest(
                correct.method(), correct.rawPath(), correct.rawQuery(),
                correct.body(), correct.versionHeader(), "HMAC-SHA256",
                correct.keyId(), correct.timestamp(), correct.nonce(),
                correct.signature());

        assertFalse(HmacV2VerifierCore.verify(tampered, fresh, true));
    }

    @Test
    void noFallbackFromSha512ToSha256ForSameCredential() {
        HmacCredential fresh = credential(
                "partner-a-new", HmacAlgorithm.HMAC_SHA512, NEW_SECRET);
        IncomingSignedRequest base = unsigned(
                fresh.keyId(), "HMAC-SHA256", "nonce-new-3");
        // Simulate a client signing SHA256 using a secret against policy.
        IncomingSignedRequest wrong = signed(
                base, HmacAlgorithm.HMAC_SHA256, NEW_SECRET);

        assertFalse(HmacV2VerifierCore.verify(wrong, fresh, true));
    }

    @Test
    void revokedCredentialNeverAuthenticatesEvenWithMatchingMac() {
        HmacCredential active = credential(
                "partner-a-new", HmacAlgorithm.HMAC_SHA512, NEW_SECRET);
        HmacCredential revoked = new HmacCredential(
                active.keyId(), active.ownerClientId(), active.tenantId(),
                active.algorithm(), active.canonicalVersion(),
                CredentialState.REVOKED, active.secret());

        IncomingSignedRequest req = signed(
                unsigned(active.keyId(), "HMAC-SHA512", "nonce-new-4"),
                active.algorithm(), active.secret());

        assertFalse(HmacV2VerifierCore.verify(req, revoked, true));
    }

    @Test
    void unsupportedAlgorithmIsNotAccepted() {
        HmacCredential fresh = credential(
                "partner-a-new", HmacAlgorithm.HMAC_SHA512, NEW_SECRET);
        IncomingSignedRequest bad = unsigned(
                fresh.keyId(), "none", "nonce-new-5");

        assertFalse(HmacV2VerifierCore.verify(bad, fresh, true));
    }
}
```

**Scope limitation of the example:** both `old` and `new` in the tests use canonical `HMAC-REQ-2` to isolate the effect of the **algorithm**. If production has legacy `HMAC-REQ-1`, separate V1 canonicalizer and tests with explicit policy/state are needed; do not treat these tests as proof of V1 compatibility.

The secrets in the examples are **test-only fixtures**, unfit for production. In a real application, generate securely at random, store via vault/KMS, never print in logs, and never commit real secrets.

### 11.1. Tests must have positive controls

If a verifier always returns false, every negative test above still passes. Therefore, maintain positive controls:

- Old credential allowed in DUAL + valid old MAC → auth passes.
- New credential allowed + valid new MAC → auth passes.
- New key pinned NEW_ONLY + valid new MAC → auth passes.
- Valid HMAC but principal lacks business permission → authentication passes, authorization returns **403**.

For end-to-end tests, verify the handler executes only when both authentication and authorization pass.

## 12. Test vectors and multi-language SDK compatibility

Java/Node.js/Python/Go client SDKs must agree on **canonical bytes** and signature encoding. If both the Java signer and server share a buggy function, internal positive tests still pass. Independent vectors with reviewed expected outputs are needed.

Sample test vector schema:

```json
{
  "contractVersion": "HMAC-REQ-2",
  "macAlgorithm": "HMAC-SHA512",
  "keyId": "partner-a-new",
  "secretBase64Url": "<TEST_ONLY_32_BYTE_SECRET>",
  "httpMethod": "POST",
  "rawPath": "/v2/payments",
  "rawQuery": "mode=fast",
  "timestampSeconds": "1795800000",
  "nonce": "nonce-fixture-01",
  "bodyUtf8": "{\"amount\":100}",
  "bodySha256Hex": "<CALCULATED_TEST_VALUE>",
  "canonicalUtf8": "<EXACT_CANONICAL_BYTES>",
  "signatureBase64UrlNoPadding": "<CALCULATED_EXPECTED_MAC>",
  "expectedMacBytes": 64,
  "expectedAuthenticationWhenPolicyAllows": true
}
```

These placeholders are **not yet computed vectors**. CI needs real vectors with test secrets, canonical UTF-8 bytes, and expected signatures computed and reviewed by an independent reference implementation; never use production secrets. Publish `HMAC-SHA256` and `HMAC-SHA512` vectors in parallel along with mutations:

- Change `X-HMAC-Algorithm` while preserving the signature.
- Change `keyId`, canonical version, method, raw path/query, or body.
- Flip one signature byte, Base64URL padding, or length.
- Duplicate algorithm header, duplicate key ID, or unlisted aliases/casing.
- Swap old secret for new or vice versa.
- Send a validly signed request when the credential is revoked or disallowed by NEW_ONLY policy.

A test **must never** assert "if the server rejects SHA512, the SDK retries SHA256": that is precisely the downgrade behavior to prohibit.

## 13. Contract testing through Spring Security

Spring layers must align errors and policies, not just MAC comparisons:

**Spring MVC/Servlet:**

- Custom HMAC authentication filter extracts actual method/URI/body, queries credential/policy, verifies HMAC, then creates `Authentication`.
- Authentication failures route through `AuthenticationEntryPoint` returning generic 401.
- Thereafter `AccessDeniedHandler` returns 403 if the principal lacks permissions.
- If the filter runs before `ExceptionTranslationFilter`, ensure proper exception handling rather than accidentally falling through to an HTML 500.
- Never cache `SecurityContextHolder` per TCP connection or reuse authentication across requests.

**Spring WebFlux:**

- `AuthenticationWebFilter` or a custom `WebFilter` sets the reactive security context per request.
- Read bodies with size limits and backpressure if body is in canonical data; never call `block()`/`subscribe()` on the event loop.
- Query keys/nonces via reactive drivers or isolate blocking I/O onto a bounded scheduler; fail closed on dependency errors.
- Use `ServerAuthenticationEntryPoint`/`ServerAccessDeniedHandler` for uniform response schemas.
- With HTTP/2 multiplexing, verify credentials and policy independently per stream/request; never reuse authentication from an earlier connection request.

An HTTP-boundary contract test can be expressed as:

```text
Given:
  - client partner-a, phase=NEW_ONLY
  - old HMAC-SHA256 credential remains in vault
  - old request validly signed over raw bytes
When:
  - POST /v2/payments using old key through gateway
Then:
  - HTTP 401 with generic AUTHENTICATION_FAILED
  - Not forwarded to backend/handler
  - No authenticated principal created
  - Fallback verifier never invoked
  - Internal event reason=legacy_algorithm_disabled
  - Policy revision and old secret omitted from response
```

When mutating the alg/header on a new request while retaining the new signature, authentication failure must still occur at the **verifier**, not merely 404/405 for a nonexistent route. Use a fake clock and fresh nonces to avoid false positives from expiration/replay.

## 14. Gateway/proxy: who verifies which algorithm?

In many architectures, a gateway terminates TLS, verifies the client HMAC, and re-signs requests to the backend using a **gateway credential**. Distinguish **two trust scopes**:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant B as Backend
    C->>G: Legacy HMAC-SHA256 or new HMAC-SHA512
    G->>G: Verify exact client credential/phase
    alt Authenticated + allowed
        G->>G: Policy rewrite, build internal claims
        G->>B: Separate gateway HMAC + outbound canonical
        B->>B: Verify gateway algorithm/key/audience
        B->>B: Authorize client/tenant/resource
        B-->>G: HTTP response
        G-->>C: HTTP response
    else Client auth failure
        G-->>C: Generic public 401
    end
```

**Do not confuse:**

- Client sends old HMAC-SHA256 → gateway verifies old; gateway **re-signs with internal HMAC-SHA512**. That **does not prove the client migrated**; the client is still using old.
- Gateway keys also have their own algorithm migration and revocation. The backend must bind the gateway key ID to algorithm/audience and never trust Internet-supplied `X-Verified-Client` metadata.
- When the gateway rewrites raw path/query/body, it must verify the ingress signature **before** transforming; then compute the outbound signature over the **actual transmitted** method/URI/body. Never preserve a client signature after altering signed data.
- If the backend returns 401 due to an invalid gateway key, the gateway must not forward `WWW-Authenticate: HMAC realm="internal-gateway"` or tell the Internet client to rotate its secret; that is an internal integration error requiring appropriate 5xx mapping and alerts.
- Proxies/CDNs/WAFs may normalize duplicate headers, queries, or method casing differently across hops. Contract tests must confirm parsers do not pick the first `alg` at the gateway and the last `alg` at the backend.

### 14.1. Negative checklist through the gateway

| Fixture | Gateway ingress | Backend | Expected |
|---|---|---|---|
| Valid old client, DUAL, allowed by policy | Verify old passes | Verify internal gateway passes | Request proceeds if authorized |
| Valid new client, DUAL | Verify new passes | Verify internal gateway passes | Request proceeds if authorized |
| Valid old client, NEW_ONLY | Reject | Never receives request | Generic public 401 |
| Valid new signature, alg header swapped to old | Reject | Never receives request | No fallback |
| Client sends duplicate alg headers | Reject before/during contract validation | Never receives request | 400/401 per policy |
| Nonexistent client key ID | Reject | Never receives request | 401 without key probing |
| Gateway key revoked, valid new client | Ingress passes | Reject gateway MAC | Public 5xx per policy, not client 401 |
| Gateway re-signs yet backend sees rewritten method | Ingress passes | MAC mismatch | Diagnose internal canonical mismatch |
| Redis nonce store timeout | Fail-closed | Never receives request | 503/5xx; never skip nonce |
| Credential registry unavailable | Fail-closed | Never receives request | 503/5xx; never pretend unknown key |

Real tests through the gateway must exercise production-like proxy routes, not call the service directly. When both gateway and backend cache policy, test that **all instances** enforce the latest NEW_ONLY version.

## 15. Monitoring algorithm usage and retiring legacy

A migration cannot be declared complete merely because someone announced "the SDK is updated". Measure actual verified traffic by **actually authenticated credential and algorithm**.

| Metric/Event | Meaning | Decision it supports |
|---|---|---|
| `hmac_auth_decisions_total{algorithm,version,outcome,hop}` | Authentication distribution by server-selected algorithm | Track old/new share, detect errors |
| `hmac_verified_old_requests_total` | Old HMAC count **verified and allowed by policy** | Find unmigrated clients |
| `hmac_verified_new_requests_total` | Successful new HMAC count | Verify readiness |
| `hmac_legacy_rejections_total{reason}` | Old requests rejected by new policy | Catch un-updated clients after cutover |
| `hmac_algorithm_mismatch_total` | Alg metadata mismatches credential | Detect buggy SDKs, tampering, or abuse |
| `hmac_policy_propagation_seconds` | Policy commit → verifier receives version | Measure cache freshness |
| `hmac_unknown_algorithm_total` | Unlisted algorithms | Spot misconfiguration/algorithm probing |
| `hmac_nonce_claim_errors_total` | Replay store unavailable | Avoid confusing outages with alg migration |

**Cardinality:** `algorithm` and `canonicalVersion` are small enums suited for metric labels. **Never use** key ID, nonce, signature, raw URI, request ID, or arbitrary tenant as labels. Per-client analysis belongs in an access-controlled security event store where `verifiedClientId` is populated **only after successful authentication**. For bad MACs or unknown keys, header-declared algorithms/key IDs **are not proven identities**.

### 15.1. Reliable adoption ratio

Example:

```text
new_share =
  successful ingress HMAC verifications by approved NEW credentials
  / (successful ingress HMAC verifications by approved OLD + NEW credentials)
```

The denominator must separate **client→gateway ingress** from **gateway→backend**, otherwise gateway-re-signed new traffic makes dashboards falsely report migration completion. Scope by time window and tenant/client cohort and show sample sizes; a low-volume client showing `new_share=100%` from a single request does not prove all their services updated.

**Use last verified old use** to find clients still on old keys, combined with:

- Client owners confirming new signers/SDKs are deployed across all jobs/regions.
- Zero old traffic over an appropriate observation window.
- Successful canary and negative new-key tests.
- Clear policy deadline/approval.
- Support channels ready in case revocation breaks a lagging client.

## 16. Security testing: acceptance matrix

| Test ID | Input / state | Expected outcome |
|---|---|---|
| A01 | Old key ACTIVE, DUAL, valid SHA256 MAC | Auth passes, subject to freshness/policy |
| A02 | New key ACTIVE, DUAL, valid SHA512 MAC | Auth passes |
| A03 | NEW_ONLY, valid new key | Auth passes |
| A04 | NEW_ONLY, old key still computes valid MAC | **401**, no fallback |
| A05 | New key declares `HMAC-SHA256` and signs SHA256 | **401**, because key is pinned to SHA512 |
| A06 | New key declares `HMAC-SHA512` with SHA256 signature | **401**, length/MAC mismatch |
| A07 | Old key declares `HMAC-SHA512` and signs SHA256 | **401**, never switch algorithm per header |
| A08 | Alg header mutated after signing, keeping old MAC | **401**, never accept |
| A09 | `alg=none`, invalid aliases, empty string | Reject per contract, no unsigned mode |
| A10 | Duplicate `X-HMAC-Algorithm` or `X-Key-Id` | Reject; no proxy parser confusion |
| A11 | Mutate method/raw URI/body/timestamp/nonce after signing | MAC or freshness failure as appropriate, no handler |
| A12 | Revoked key even with valid SHA256/SHA512 MAC | **401**, never treat as active |
| A13 | Expired/not-yet-valid key | **401**, no principal issued |
| A14 | Unknown key ID | Generic public **401**, no key existence leak |
| A15 | Credential registry timeout | **503/5xx**, fail-closed |
| A16 | Nonce store timeout after valid MAC | **503/5xx**, do not allow through |
| A17 | Same nonce sent concurrently to two nodes | At most one accepted claim per namespace/contract |
| A18 | Same logical operation with different nonces and two keys | Business idempotency protects side effects if API requires it |
| A19 | Valid HMAC, client lacks DELETE/payment permission | Auth passes, authorization **403** |
| A20 | Old client through gateway re-signed with new internally | Must not inflate "client migrated" metric |
| A21 | Gateway key revoked | Backend rejects; public 5xx per boundary policy |
| A22 | One node caches DUAL phase after NEW_ONLY | Test detects stale acceptance and alerts |
| A23 | HTTP/2 multiple clients on one connection | Never reuse authentication/policy per connection |
| A24 | SDK receives 401 | Never auto-downgrade from new to old |
| A25 | Old secret leaked during dual period | Revoke old; do not keep grace period unconditionally |
| A26 | JCA provider lacks approved algorithm | Server/config error, never fall back to old |
| A27 | Invalid Base64/padding/MAC length | Reject; never crash or log secret |
| A28 | Test vectors across Java and another SDK language | Canonical bytes/signatures match per algorithm |
| A29 | CORS preflight `OPTIONS` route | Handled per dedicated security policy; never mistaken for unsigned business request |
| A30 | Oversized body, malformed HTTP headers | 413/400/431 at rejection point, no unbounded buffering |

### 16.1. Common false positives in migration tests

An old request getting 401 **does not automatically prove** NEW_ONLY policy is working: the timestamp may be expired, nonce reused, route missing, or MAC invalid. A negative test must:

1. Generate a **valid old signature** from the test secret and old canonical format.
2. Use a timestamp near the fake clock, an unclaimed nonce, and an existing credential in the registry.
3. Confirm the exact same fixture passes under DUAL policy.
4. Change only the policy to NEW_ONLY while holding all else constant.
5. Assert internal reason `legacy_algorithm_disabled`, generic public 401, and zero side effects.

Conversely, a new request with a valid MAC getting 403 for lacking permissions does not mean migration failed: authentication succeeded, and authorization is separate.

### 16.2. Acceptance criteria at cutover

A cutover should only be marked complete when:

- All verifiers/gateways/regions report the new policy revision or strong authoritative queries.
- Zero **authentication successes** occur with old credentials past the effective deadline per published SLO/consistency guarantees.
- NEW_ONLY clients do not auto-downgrade on HTTP 401.
- Old keys are genuinely revoked/expired in the registry and unusable on secondary legacy routes/canonicalizers.
- Dependency errors remain fail-closed and are never lumped into invalid signatures.
- Gateway rewrite, HTTP/2, duplicate header, nonce replay, and authorization tests all pass.
- Secrets/audits/logs follow retention policy; never delete audit evidence just to "clean up".

## 17. Exercise: migrating a partner from SHA-256 to SHA-512

Assumed system:

- `partner-a` signs `POST /v2/payments` with old secret `key-a-2025`, algorithm HMAC-SHA256.
- Spring Security gateway has a DB credential/phase store, versioned cache, Redis anti-replay, and tenant permissions.
- New credential `key-a-2026` uses HMAC-SHA512 and an independent secret; SHA-256 body digest/canonical format is standardized by contract.
- After verifying the client, the gateway re-signs requests to the backend with a **separate gateway key**, never reusing partner secrets.
- The API enforces payment idempotency using business idempotency keys rather than relying on nonces.

### Tasks

1. **Define the contract:** write the wire algorithm ↔ JCA name ↔ output bytes ↔ encoding mapping table; select canonical version and signed fields. If legacy lacks `alg` in canonical bytes, specify how V1/V2 are separated.
2. **Design registry/policy:** create two credentials with the same owner/tenant yet separate secrets, separate pinned algorithms, and explicit state/expiry/audience. Define per-client DUAL and NEW_ONLY phases.
3. **Implement Java signer/verifier:** use an allowlist enum, JCA MAC, and `MessageDigest.isEqual`; reject unknown algs, duplicate headers, and key–algorithm mismatches. No automatic fallback.
4. **Produce independent vectors:** compute canonical UTF-8 and signatures per algorithm using test keys. Mutate the algorithm header or method post-signing and verify failure.
5. **Test anti-replay:** use a fresh nonce per attempt with atomic claiming; choose an appropriate namespace if cross-key uniqueness is desired across old/new. Induce a Redis outage to verify fail-closed behavior.
6. **Run contract tests:** use MockMvc/WebTestClient for 401/403/503, verifying no alg policy/key state leaks in public responses and zero side effects on invalid MACs.
7. **Test through gateway:** allow old client in DUAL, allow new client in DUAL, then switch to NEW_ONLY. Compare actual algorithm **at ingress** vs. gateway re-sign; backend must verify its own distinct internal algorithm.
8. **Test stale cache:** switch to NEW_ONLY in DB while one gateway has not refreshed yet. Measure propagation lag and verify policy freshness meets guarantees.
9. **Simulate rollback:** handle a request to revert to old after old credentials were revoked. Document why it cannot be silently reactivated, proposing a new credential or approved path.
10. **Define exit criteria:** migrated client counts, last verified old usage, SLOs, revocation timing, and support/security responsibilities.

### Self-assessment questions

1. Does a dual algorithm period mean accepting **two bound configurations** or trying multiple algorithms until a MAC matches?
2. Why is an algorithm declared in a header insufficient proof that the server permits it?
3. What risks arise from `alg=none` or dynamic `Mac.getInstance(header)`?
4. Why can `SHA-256(body)` remain unchanged even though HMAC-SHA512 produces a 64-byte MAC?
5. Why does algorithm migration differ from key rotation, key revocation, and authorization?
6. Why should old and new keys be provisioned **separate secrets**?
7. Once a client is NEW_ONLY, why must a cryptographically valid HMAC-SHA256 request still receive 401?
8. If legacy canonicalization lacks a signed algorithm, how do you avoid ambiguous V1/V2 parser trials?
9. Why is falling back from SHA512 to SHA256 on 401 dangerous?
10. Why might per-key nonces fail to prevent cross-key replay during the dual period?
11. Why does gateway re-signing with the new algorithm not prove the Internet client switched algorithms?
12. When gateways cache old policy, why does publishing an invalidation event not prove cutover/revocation took effect on all nodes?
13. Can you conclude the old algorithm is no longer used while the server still accepts valid old signatures?
14. Why should Redis/credential store errors not return 401 as "algorithm mismatch"?
15. What is the difference between "new MAC verified cleanly" and "client is authorized to execute the payment"?

**Expected outcome:** learners build a **dual algorithm period** for HMAC request authentication with allowlists and per-credential/client pinning, algorithm/version-bound canonicalization, explicit key/nonce lifecycles, deadline-backed and audited DUAL → NEW_ONLY transitions, anti-fallback/anti-downgrade controls, gateway/proxy testing with a contract/security test matrix, and reliable metrics to know when legacy configurations can be safely retired without trading away authentication or authorization.
