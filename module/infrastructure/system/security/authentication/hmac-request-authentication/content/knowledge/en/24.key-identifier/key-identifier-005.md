# Key ID Rotation in HMAC Request Authentication

## Learning Objectives

After this lesson, you will be able to:

- Explain **Key ID** (`keyId` or `kid`) as a **key version identifier**, not a shared secret and not proof of identity before HMAC verification.
- Design **key ID rotation**: issue a **new key with a new key ID**, allow the server to accept old and new keys concurrently for a bounded window, cut clients over to signing with the new key, and then revoke the old key.
- Distinguish **keys permitted for signing new requests** from **keys permitted only for verifying previously issued requests**, along with `PREPARED`, `ACTIVE`, `VERIFY_ONLY`, and `REVOKED` states.
- Design exact-scope lookups using **environment + audience + clientId + keyId**, never looking up key IDs globally, never swapping secrets behind the same key ID, and never falling back to trying every key.
- Bind `keyId` inside the **canonical request** alongside method, raw URI, Host, signed headers, timestamp/nonce, and body SHA-256; use HMAC-SHA256 to authenticate the exact key version.
- Write a Java 17+ example using `javax.crypto.Mac`, `SecretKeySpec`, `MessageDigest.isEqual`, a lifecycle-aware key registry, a signer choosing `ACTIVE` keys, and a verifier accepting bounded `VERIFY_ONLY` keys.
- Build runbooks for rollback, emergency revocation, cache invalidation, multi-replica/multi-region coordination, and handling retries/idempotency when clients switch keys.
- Test end-to-end through proxies/gateways; distinguish **HMAC authentication**, **replay protection**, and **authorization**.

**Context:** This lesson belongs to the **Key identifier** chapter, topic **Key ID rotation**, in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module covers designing HTTP request authentication with a **shared secret** and **canonical request** containing HTTP method, URI, headers, or body per signing contract; learners practice signature verification, replay protection with timestamp/nonce, key rotation management, proxy/gateway testing, and separating authentication from authorization. Here the focus is **the identifying role of key ID throughout the entire lifecycle of rotating HMAC secrets**, not merely generating a new ID string.

> **Scope:** `HMAC-V1`, the `client`/`keyid`/`ts`/`nonce`/`sig` parameters, and the `hmac-key-rotation-v1` contract below are **custom protocols defined for this example**. They are not default wire formats of other HMAC platforms. Client, verifier, and gateway must share the exact same specification before deployment.

## 1. What Is Key ID and Why Is Rotation Needed?

A partner `partner-17` can be issued a shared secret to compute HMACs for requests:

```text
Client holds: clientId = "partner-17"
              keyId    = "k-2026-11-a"
              secret   = 32 system-issued raw bytes (KEEP SECRET)

Server holds: (environment, audience, clientId, keyId)
                       -> key record containing secret, owner, state, policy
```

`keyId` is **a label to select the right key record**. It can appear in HTTP headers without exposing the secret itself. A predictable key ID **does not weaken HMAC** if the secret is strong, protected, and all lookups enforce scope. Conversely, a secret key ID **never replaces** the shared secret.

### Key ID Has Three Duties

1. **Select key version:** the verifier knows whether the client asks to verify the request using `k-2026-11-a` or `k-2027-01-b`.
2. **Support zero-downtime rotation:** during overlap, tags can be verified against **either of two permitted records**—while **each request looks up only one specific key ID**.
3. **Monitoring and revocation:** observe which key still signs traffic, identify clients that have not cut over, and revoke the exact version on expiry or compromise.

**Key ID does not self-authenticate the caller:** until the HMAC matches, `client="partner-17"` and `keyid="k-2027-01-b"` are **self-asserted sender metadata**. The server may use them for a **bounded candidate lookup**, while the real principal is constructed from the key record only after verification.

### Rotation Differs from Algorithm Changes

| Operation | What changes | Is it key ID rotation? |
|---|---|---|
| Replace old HMAC secret with new random secret, issue new key ID | Secret bytes + key record | **Yes** |
| Rename `keyid` only, keeping the same secret | Label only; creates no new key | **Not substantive secret rotation** |
| Replace secret while **keeping the same key ID** | Breaks mapping immutability; causes cache/key confusion | **Should never be done** |
| HMAC-SHA256 → HMAC-SHA512 | Algorithm, tag length, contract | This is an **algorithm/protocol migration** needing a separate version |
| Transition key from signing to verify-only | Lifecycle state/permitted usage | One phase **of** rotation |
| Revoke compromised secret | Status and verification eligibility | **Emergency revocation**, possibly with zero overlap |

**Foundational rule:** within the same `(environment, audience, clientId)` namespace, **one `keyId` must bind immutably to one secret material/algorithm policy**. When creating a new secret, **issue a new key ID**. Never let verifier A's cache interpret `k2` as secret X while verifier B interprets `k2` as secret Y.

## 2. What Does a Properly Scoped Key ID Look Like?

Suppose `orders-api` serves multiple partners across `sandbox` and `production` environments. We define the key record identifier:

```text
KeyRef(
  environment = "production",
  audience    = "orders-api",
  clientId    = "partner-17",
  keyId       = "k-2027-01-b"
)
```

**`keyId` does not have to be globally unique across the Internet.** Another partner may use the same string `k-2027-01-b` if the system permits; lookup must use the **full `KeyRef`**. You may choose globally unique key IDs to reduce operational confusion, while still protecting **owner and audience scope**.

| Attribute | Source | When trusted? |
|---|---|---|
| `environment` | Established server/ingress configuration | Never let clients assert it arbitrarily to look up production secrets |
| `audience` | Endpoint/service authenticating or trusted route | Binds request to target API; never trust a spoofed `Host` |
| `clientId` | Self-asserted auth-param | **For lookup only** pre-HMAC; principal bound only post-HMAC |
| `keyId` | Self-asserted auth-param | Selects **one candidate key**; the key ID value itself must be signed |
| `principal` | Verified key record | Used by backend for authorization |

### Where Is Key ID Placed?

Several valid designs exist: a dedicated `X-Key-Id`, a field inside `Authorization`, or another scheme parameter. This profile uses:

```http
Authorization: HMAC-V1 client="partner-17", keyid="k-2027-01-b", ts="<epoch-seconds>", nonce="<nonce>", sig="<tag>"
```

This is a **credential container**, not a place to send the secret. Never fall back arbitrarily to a query parameter `?keyId=...` when the header is absent: client and server might sign one ID while the backend picks another.

Some systems name the field `kid`; **`kid` and `keyid` are not automatically interchangeable**. The protocol must mandate one exact name, casing/serialization, duplicate policy, and key-record mapping rules.

## 3. Key Lifecycle During Rotation

Key rotation is not "overwrite the value in the database and hope every client updates in time." Separate **signing permission** from **verification permission**.

| State | Allowed for new client signing? | Allowed for verifier verification? | Meaning |
|---|---|---|---|
| `PREPARED` | **No** | **No** | Secret/key ID provisioned but not yet activated |
| `ACTIVE` | **Yes** (within validity) | **Yes** | Key used to sign new requests |
| `VERIFY_ONLY` | **No** per signer policy | **Yes, temporarily** until deadline | Accepts certain in-flight/older requests during cutover |
| `REVOKED` | **No** | **No** | Retired due to expiry, secret exposure, incident, or security decision |

You can add `EXPIRED`/`DESTROYED` to represent archival, zeroization, and destruction, without altering the rule that **once REVOKED, verification is forbidden**.

### Relationship Between Key State and Deadlines

Each key record can have:

- `notBefore`: must not verify before the published activation timestamp.
- `signCutover`: timestamp when clients stop **issuing new signatures** with the old key. Typically enforced as signer deployment policy.
- `verifyUntil`: **hard deadline on the verifier's clock** after which the key may no longer verify.
- `state`: current eligibility; `REVOKED` overrides all configured deadlines.

**An important security detail:** as long as the server keeps the old key in `VERIFY_ONLY`, **anyone who still knows the old secret can forge a brand-new request** with a valid HMAC until the verify deadline, absent additional trusted controls. Request timestamps are **self-asserted** by whoever holds the secret and do not cryptographically prove a signature was created **before `signCutover`**. Therefore, enforce a **bounded overlap and hard `verifyUntil`**—never leave verify-only open indefinitely.

### Lifecycle Diagram

```mermaid
stateDiagram-v2
    [*] --> PREPARED: Provision new secret + new keyId
    PREPARED --> ACTIVE: Activation / client rollout
    ACTIVE --> VERIFY_ONLY: Cut over signing to new key
    VERIFY_ONLY --> REVOKED: Hard verify deadline / retirement
    PREPARED --> REVOKED: Cancel unsafe key
    ACTIVE --> REVOKED: Emergency key compromise
    VERIFY_ONLY --> REVOKED: Emergency key compromise
    REVOKED --> [*]: Controlled archival / destruction
```

To avoid confusion: **two key records for the same client can be in different states simultaneously**. For instance, k1=`VERIFY_ONLY` and k2=`ACTIVE`—never "mutate" a single secret into another secret under the same key ID.

## 4. Zero-Downtime Key ID Rotation Runbook

An auditable plan should have at least five phases.

### Phase A — Prepare and Distribute New Key

1. Generate a **new, independent secret** using a suitable CSPRNG/KMS/HSM; e.g., 32 random bytes for HMAC-SHA256 per policy.
2. Issue a **new key ID** `k2`; never reuse `k1`, and never embed secrets inside the key ID.
3. Create key record `(production, orders-api, partner-17, k2)` in state `PREPARED` with owner metadata, policy, timestamps, and audit trail.
4. Deliver the new secret to the authorized client over a secure channel using a secret manager and recipient authentication.
5. Ensure **all verifiers can look up k2 and understand the contract version** before the client starts using it; otherwise rollout triggers a wave of 401s.

### Phase B — Activate Verification and New Signing

- Transition `k2` to `ACTIVE` on a controlled schedule, syncing state across all replicas.
- Have clients **prefer k2 as the signing key**; each HTTP attempt sets `keyid="k2"` in Authorization and uses **secret k2** for HMAC.
- Keep `k1` in `VERIFY_ONLY` with a bounded policy window if needed to drain in-flight requests or lagging clients.
- **Do not** let clients automatically retry k1/k2 sequentially on generic signature errors without explicit configuration/justification; automatic downgrade can prevent rotation from ever finishing.

### Phase C — Monitor Overlap

Measure traffic verified by k1 vs. k2 broken down by client, region, SDK version, and endpoint. Identify clients still signing with the old key, queues/offline workers holding stale config, and unrefreshed lifecycle caches.

Never emit raw secrets in metrics; use filtered `keyId`, state, and aggregated stats. Never log raw `Authorization` headers or personal body data.

### Phase D — Retire Verification of Old Key

Upon reaching the **hard `verifyUntil`** or meeting published cutover criteria:

- Transition `k1` to `REVOKED` or a non-verifying state.
- Invalidate/refresh key-state caches across all nodes, gateways, and regions.
- Verify **all requests signed with k1 are rejected**, even with a mathematically valid HMAC.
- Retain secret-free audit logs and destroy/erase secrets per retention and security policies.

### Phase E — Wrap-Up and Contingencies

- Confirm zero legacy signers remain and zero verifiers accept k1.
- Verify backup/stale-cache recovery mechanisms **cannot resurrect k1** and cause a bypass.
- Drill key compromise, KMS outages, multi-region split-brain, emergency revocation, and slow client rollouts.
- Schedule the next rotation using empirical lead-time/cutover metrics.

### Timeline Example

```text
T0      : k1 ACTIVE, k2 PREPARED; verifiers sync metadata
T1      : k2 ACTIVE; clients begin signing with k2
T1...T2 : k1 VERIFY_ONLY + k2 ACTIVE; bounded overlap
T2      : k1 REVOKED; only k2 verifies
T3      : audit completed, archival/destruction per policy
```

Milestones T0–T3 must reflect **latency, clock drift, queues/backlogs, client deployment cadence, and API sensitivity**. Longer overlap is not inherently safer: **every extra minute k1 stays verifiable extends the window where the old secret remains usable**.

## 5. Key ID and Canonical Request: Signing the Key ID Itself Is Mandatory

It is not enough for the verifier to read `keyid=k2`, fetch the secret, and compare HMAC while **omitting the key ID from the canonical message**. Including Key ID binds key identity context and avoids version/tenant/audience confusion.

The `hmac-key-rotation-v1` contract uses an illustrative endpoint:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-2026-001
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="<unix-seconds>", nonce="<22-char-base64url>", sig="<43-char-base64url>"

{"orderId":"O-42","amountMinor":120000}
```

Each `<...>` is a placeholder.

Canonical text for this version:

```text
hmac-key-rotation-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
idempotency-key:order-2026-001
environment:production
audience:orders-api
auth-scheme:hmac-v1
client:partner-17
keyid:k2
ts:<unix-seconds>
nonce:<22-char-base64url>
body-sha256:<base64url-sha256-raw-body>
```

**Byte-level rules:**

- **Fixed** line order, joined by **LF (0x0A)**, **no trailing LF**.
- Encode canonical text as **UTF-8 without BOM**.
- `environment` and `audience` are configured on the client and established from **trusted server context**, never letting the client assert arbitrary values to choose authority.
- `client`, **`keyid`**, `ts`, and `nonce` are **parsed and validated values from `Authorization`**, not raw header text; ID values are **case-sensitive**.
- `auth-scheme:hmac-v1` pins the authentication scheme version, rejecting `alg=none` or input-chosen algorithms.
- `body-sha256` is computed over the **exact raw request body bytes** from the received HTTP request, never parsed JSON re-serialized.
- `Idempotency-Key` is signed because the backend relies on it for retry/business deduplication.
- `sig` **is excluded from the canonical request** because it is the HMAC tag being computed.

Then:

```text
tagBytes = HMAC-SHA256(secretBytesForKeyId, UTF8(canonicalText))
sigText  = Base64URL_NoPadding(tagBytes) // 32 bytes -> 43 chars
```

**If an attacker swaps `keyid="k1"` to `keyid="k2"` while keeping the old `sig`:** the verifier picks **secret k2** and inserts **`keyid:k2`** into the canonical string; the expected tag will no longer match the old tag barring infeasible cryptographic forgery. Never build a "try all keys" path accepting whichever secret happens to match.

### Key ID Is Not an Access Role

An ID like `admin-key-2027` does not prove the bearer is an admin. Only the **principal and permissions** of the HMAC-verified key record may be used during authorization. Never authorize based on an `"admin"` substring in key ID, and never allow callers to inject `X-Principal` headers.

## 6. Authorization Parser and Key Lookup Must Be Strict

The illustrative profile uses exactly five auth-params in fixed order:

```text
Authorization: HMAC-V1 client="<clientId>", keyid="<keyId>", ts="<epochSeconds>", nonce="<nonceB64Url>", sig="<macB64Url>"
```

| Field | Requirement |
|---|---|
| `Authorization` header | **Exact single occurrence** from ingress; never merge two headers into an ambiguous string |
| `HMAC-V1` | Scheme name **case-insensitive**, canonicalized to `hmac-v1` |
| Parameter names | `client`, `keyid`, `ts`, `nonce`, `sig` **case-insensitive** |
| Order/quotes/commas | Fixed per profile; no escaped quotes or extra params |
| Client ID / Key ID | ASCII `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`, values **case-sensitive** |
| Timestamp | Decimal Unix epoch seconds without leading zeros, 1–12 digits |
| Nonce | 16 CSPRNG bytes, unpadded Base64URL **22 chars**, canonical re-encode |
| Signature | Full 32-byte HMAC-SHA256, unpadded Base64URL **43 chars**, canonical re-encode |
| Algorithm | Server mandates HMAC-SHA256; rejects arbitrary `alg` |
| Key reference | `(serverEnv, serverAudience, clientId, keyId)` |
| Key state | Permitted to `VERIFY` at **server time** and not REVOKED |

Under general HTTP authentication rules, **scheme and auth-param names are case-insensitive**. This profile **tightens** serialization to eliminate ambiguity; it does not claim other spacing or ordering is invalid across all of HTTP. If a server needs a more flexible parser, define an explicit grammar and duplicate detection rather than calling `split(",")` naively.

### Reject These Inputs

```http
Authorization: HMAC-V1 client="partner-17", keyid="k1", keyid="k2", ts="...", nonce="...", sig="..."
Authorization: HMAC-V1 client="partner-17", keyid="k1", KEYID="k2", ts="...", nonce="...", sig="..."
Authorization: HMAC-V1 client="partner-17", keyid="", ts="...", nonce="...", sig="..."
Authorization: HMAC-V1 client="partner-17", keyid="k1", alg="none", ts="...", nonce="...", sig="..."
```

The `...` ellipses merely illustrate invalid inputs. Reject duplicate `keyid` even when parameter names differ in casing. If the verifier takes the first key ID while the canonical builder takes the last, verification is no longer bound to the exact secret identity.

### Exact-Scope Lookup, No Broad Scanning

**Right:**

```text
candidate = keyStore.find(
    environment = "production",       // from server
    audience    = "orders-api",        // from trusted endpoint
    clientId    = auth.clientId,       // untrusted lookup input
    keyId       = auth.keyId           // untrusted lookup input
)
if missing / revoked / expired: reject
expected = HMAC(candidate.secret, canonicalFromActualRequest)
accept only if expectedTag == suppliedTag
```

**Wrong:** using `keyId` as a global map key without an owner; trying another client's secret on miss; falling back to k1 on signature mismatch; or treating a well-formed ID as an authenticated principal.

Protect the key directory against **enumeration and DoS**: enforce ID grammar/length bounds, request rate limits, lookup budgets, and public errors that never disclose key existence. Never use client key IDs in file paths, concatenated SQL strings, or logs containing raw secrets.

## 7. HMAC Verification and Key State Must Be Independent Gates

A mathematically valid signature is insufficient to admit a request if the key record has been revoked.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant V as HMAC Verifier
    participant K as Key Directory / KMS
    participant N as Shared Nonce Store
    participant B as Backend
    C->>C: Select ACTIVE keyId and secret
    C->>C: Canonical request includes keyid + timestamp + nonce
    C->>G: HTTPS request + Authorization HMAC-V1
    G->>G: HTTP parse, duplicate header/target/body checks
    G->>V: Trusted request snapshot
    V->>V: Parse keyid/nonce/sig, validate timestamp window
    V->>K: find(env,audience,clientId,keyId)
    K-->>V: Key record + state + verifyUntil + principal
    V->>V: Verify key eligible to verify on server clock
    V->>V: HMAC(secret, server canonical bytes)
    V->>V: MessageDigest.isEqual(expectedTag, receivedTag)
    alt Bad key / revoked / expired / MAC mismatch
        V-->>G: Reject authentication; do not claim nonce
        G-->>C: Authentication failure
    else Valid key and MAC
        V->>N: Atomic claim(env,audience,client,nonce,TTL)
        alt Duplicate nonce or store error
            V-->>G: Reject replay / fail closed
            G-->>C: Error
        else Fresh nonce
            N-->>V: Claimed
            V->>B: Authenticated principal + verified request
            B->>B: Resource authorization + idempotency
            B-->>G: Business outcome
            G-->>C: Response
        end
    end
```

**The verifier reads `keyid` to locate the key**, yet **never equates "key found" with "caller authenticated."** Only after key status policy passes, expected MAC matches **the actual received request**, and the nonce is claimed is an authenticated principal created.

### Verify-Only Is Not a Signing-Time Provenance Algorithm

The server cannot tell solely from `ts="..."` whether a signature using secret k1 was computed **before cutover** or **after cutover**. Anyone holding k1 can sign a current timestamp inside the window. `VERIFY_ONLY` is an **operational policy restricting authorized signers while accepting old keys briefly**, not a cryptographic proof that every k1 signature originated in the past.

Consequently, enforcing `verifyUntil` **on the server clock** is essential. If k1 is suspected of compromise, **immediate revocation** takes priority over sparing lagging clients disruption.

## 8. Timestamp, Nonce, Key ID, and Idempotency When Switching Versions

### Request Timestamp and Nonce Are Still Signed Normally

Assume a `±300 second` timestamp window. Whether using k1 or k2, the verifier must still verify:

- Timestamp in **Unix epoch seconds**, HMAC-signed and within the policy window on the server clock.
- Nonce signed, valid 16 CSPRNG bytes → 22 Base64URL characters.
- HMAC-SHA256 computed with **the secret matching the declared key ID** after exact-scope lookup.
- Nonce claimed in a **shared atomic store** after valid MAC and before side effects.

### Do Not Partition the Nonce Namespace by Key ID

If the nonce store keys on:

```text
(environment, audience, authenticatedClientId, keyId, nonce)
```

then the same client gets **two nonce namespaces** while k1 and k2 overlap. If policy requires *at most one use per nonce for a client/audience* regardless of key version, splitting by key ID weakens that goal.

A better scope:

```text
(environment, audience, authenticatedClientId, nonce)
```

Note that someone lacking the secret still cannot swap `keyid` and produce a valid re-signature; namespace separation matters for clients holding both k1/k2 or compromised keys. Design scope around **the entity being protected**, not merely what is convenient to concatenate into a Redis key.

### TTL Covers the Time Window, Not Key Overlap

With validity window `now-W ≤ t ≤ now+W`, a timestamp t can be accepted from `t-W` to `t+W`: spanning up to **`2W`**.

With a fixed TTL from claim time:

```text
nonce TTL >= 2 * W + safetyMargin

With W = 300 s, lab margin = 5 s:
nonce TTL >= 605 s
```

Key k1/k2 overlap duration is **independent** of nonce TTL; never set nonce TTL to 10 minutes just because the overlap happens to be 10 minutes. Account for clock drift, replication, failover, and retention policy requirements.

### Retrying the Same Logical Operation Across k1 → k2

Suppose a client sends an order creation with k1, times out, and re-signs with k2:

```text
Logical operation:
  Idempotency-Key = order-2026-001
  raw business body = same bytes

Attempt A:
  keyid=k1, timestamp=T1, nonce=N1, sig=HMAC(k1, canonicalA)

Attempt B:
  keyid=k2, timestamp=T2, nonce=N2, sig=HMAC(k2, canonicalB)
```

Both attempts can **authenticate independently** using the respective valid keys at those times. Attempt B passes the replay gate because N2 is fresh. The backend still requires an **idempotency ledger** scoped by authenticated principal/tenant/operation and the stable key—**never splitting the idempotency namespace by key ID** for the same logical operation.

**Nonce vs. Idempotency-Key:** nonce is **fresh on every re-signed attempt**, whereas Idempotency-Key **stays unchanged when retrying the same intent**. Rotating HMAC keys does not turn one order intent into two permitted orders.

## 9. Java 17+: Key ID Rotation with Signer, Parser, and Verifier

The example below demonstrates **two key records for the same client with distinct secrets**:

- `k1` is used to **sign requests pre-cutover**; post-cutover the verifier record is `VERIFY_ONLY` until `verifyUntil`.
- `k2` is `ACTIVE`, allowed both for signing new requests and for verifier validation.
- The verifier selects **one unique candidate** via `KeyRef(environment, audience, clientId, keyId)`.
- `keyid` **is HMAC-signed**, tags are compared with `MessageDigest.isEqual`, and nonces are claimed **after MAC**.
- `REVOKED` state or passing `verifyUntil` causes rejection even when the sender holds the secret and computes a valid tag.

This is a **standalone JDK demo**. `KeyDirectory` and `NonceStore` are interfaces meant for secret manager/KMS and Redis/SQL implementations respectively. The in-memory structures in `main` are illustrative only and **unsuitable for multi-replica production**.

### 9.1. Self-Contained Java Code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacKeyIdRotationV1 {
    private static final String CONTRACT = "hmac-key-rotation-v1";
    private static final String ENVIRONMENT = "production";
    private static final String AUDIENCE = "orders-api";
    private static final String PUBLIC_HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String CONTENT_TYPE = "application/json";
    private static final long CLOCK_WINDOW_SECONDS = 300;
    private static final long NONCE_TTL_SECONDS = 605;
    private static final long MAX_EPOCH_SECONDS = 253402300799L;
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern TS =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-V1) (?i:client)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:keyid)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:ts)=\"([1-9][0-9]{0,11})\", " +
            "(?i:nonce)=\"([A-Za-z0-9_-]{22})\", " +
            "(?i:sig)=\"([A-Za-z0-9_-]{43})\"");
    private static final Pattern IDEMPOTENCY =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,79}");

    private HmacKeyIdRotationV1() {}

    public enum KeyState { PREPARED, ACTIVE, VERIFY_ONLY, REVOKED }

    // Immutable identity: new secret -> new KeyRef.
    public record KeyRef(
            String environment, String audience,
            String clientId, String keyId) {}

    public record KeyRecord(
            KeyRef ref, String principal, KeyState state,
            Instant notBefore, Instant verifyUntil,
            byte[] secret) {

        public KeyRecord {
            if (secret == null || secret.length < 32) {
                throw new IllegalArgumentException("Bad key material");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }

        public boolean mayVerify(Instant now) {
            return (state == KeyState.ACTIVE ||
                    state == KeyState.VERIFY_ONLY)
                    && !now.isBefore(notBefore)
                    && now.isBefore(verifyUntil);
        }

        public boolean maySign(Instant now) {
            // Signer allows ONLY ACTIVE keys to create new requests.
            return state == KeyState.ACTIVE
                    && !now.isBefore(notBefore)
                    && now.isBefore(verifyUntil);
        }
    }

    public record Claims(
            String clientId, String keyId,
            String timestamp, String nonce) {}

    public record Parsed(Claims claims, byte[] tag) {}

    // From trusted HTTP adapter; clone raw body for immutability.
    public record Request(
            String method, String rawTarget, String publicAuthority,
            String contentType, String idempotencyKey, byte[] rawBody) {

        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing raw body");
            }
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public interface KeyDirectory {
        Optional<KeyRecord> find(KeyRef ref);
    }

    public interface NonceStore {
        // Atomic and shared across all verifiers serving the same scope.
        boolean claim(String environment, String audience,
                      String authenticatedClientId, String nonce,
                      long ttlSeconds);
    }

    public static String newNonce(SecureRandom rng) {
        byte[] nonce = new byte[16];
        rng.nextBytes(nonce);
        return B64.encodeToString(nonce);
    }

    private static byte[] decodeCanonical(
            String text, Pattern grammar, int length) {
        if (text == null || !grammar.matcher(text).matches()) {
            throw new IllegalArgumentException("Bad auth encoding format");
        }
        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Bad Base64URL");
        }
        if (decoded.length != length ||
                !B64.encodeToString(decoded).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return decoded;
    }

    private static long parseTimestamp(String text) {
        if (text == null || !TS.matcher(text).matches()) {
            throw new IllegalArgumentException("Bad timestamp format");
        }
        long t = Long.parseLong(text);
        if (t > MAX_EPOCH_SECONDS) {
            throw new IllegalArgumentException("Timestamp out of range");
        }
        return t;
    }

    private static void validateClaims(Claims c) {
        if (c == null || c.clientId() == null ||
                !ID.matcher(c.clientId()).matches() ||
                c.keyId() == null ||
                !ID.matcher(c.keyId()).matches()) {
            throw new IllegalArgumentException("Bad key identity");
        }
        parseTimestamp(c.timestamp());
        decodeCanonical(c.nonce(), NONCE, 16);
    }

    // Parser receives single Authorization value already checked by ingress.
    public static Parsed parseAuthorization(String header) {
        if (header == null || header.length() > 512) {
            throw new IllegalArgumentException("Bad Authorization header");
        }
        Matcher m = AUTH.matcher(header);
        if (!m.matches()) {
            throw new IllegalArgumentException("Bad auth-param syntax");
        }
        Claims c = new Claims(
                m.group(1), m.group(2), m.group(3), m.group(4));
        validateClaims(c);
        return new Parsed(c, decodeCanonical(m.group(5), SIGNATURE, 32));
    }

    // Client and verifier share the same contract. Server rebuilds from
    // ACTUALLY RECEIVED method/target/authority/headers/body.
    public static byte[] canonicalBytes(Request r, Claims c)
            throws GeneralSecurityException {
        validateClaims(c);
        if (r == null ||
                !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !PUBLIC_HOST.equals(r.publicAuthority()) ||
                !CONTENT_TYPE.equals(r.contentType()) ||
                r.idempotencyKey() == null ||
                !IDEMPOTENCY.matcher(r.idempotencyKey()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > 16384) {
            throw new IllegalArgumentException("Bad signed request");
        }

        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        String canonical = String.join("\n",
                CONTRACT,
                "POST",
                TARGET,
                "host:" + r.publicAuthority(),
                "content-type:" + r.contentType(),
                "idempotency-key:" + r.idempotencyKey(),
                "environment:" + ENVIRONMENT,
                "audience:" + AUDIENCE,
                "auth-scheme:hmac-v1",
                "client:" + c.clientId(),
                "keyid:" + c.keyId(),
                "ts:" + c.timestamp(),
                "nonce:" + c.nonce(),
                "body-sha256:" + B64.encodeToString(bodyHash));

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeTag(
            byte[] secret, Request request, Claims claims)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes(request, claims));
    }

    // Client-side signer: disallow VERIFY_ONLY or REVOKED for new signing.
    public static String signAuthorization(
            KeyRecord signingKey, Request request,
            Claims claims, Clock clock)
            throws GeneralSecurityException {
        if (signingKey == null ||
                !signingKey.maySign(clock.instant()) ||
                !ENVIRONMENT.equals(signingKey.ref().environment()) ||
                !AUDIENCE.equals(signingKey.ref().audience()) ||
                !signingKey.ref().clientId().equals(claims.clientId()) ||
                !signingKey.ref().keyId().equals(claims.keyId())) {
            throw new IllegalArgumentException("Signing key not ACTIVE");
        }

        long t = parseTimestamp(claims.timestamp());
        long now = clock.instant().getEpochSecond();
        if (now < 0 || now > MAX_EPOCH_SECONDS ||
                t - now < -CLOCK_WINDOW_SECONDS ||
                t - now > CLOCK_WINDOW_SECONDS) {
            throw new IllegalArgumentException("Bad signing timestamp");
        }

        String sig = B64.encodeToString(
                computeTag(signingKey.secret(), request, claims));
        return "HMAC-V1 client=\"" + claims.clientId() +
                "\", keyid=\"" + claims.keyId() +
                "\", ts=\"" + claims.timestamp() +
                "\", nonce=\"" + claims.nonce() +
                "\", sig=\"" + sig + "\"";
    }

    public static Optional<String> authenticate(
            Request incoming, String header,
            Clock serverClock, KeyDirectory keys, NonceStore nonces)
            throws GeneralSecurityException {
        final Parsed auth;
        try {
            auth = parseAuthorization(header);
            canonicalBytes(incoming, auth.claims());
        } catch (IllegalArgumentException malformed) {
            return Optional.empty();
        }

        long t = parseTimestamp(auth.claims().timestamp());
        long nowSeconds = serverClock.instant().getEpochSecond();
        if (nowSeconds < 0 || nowSeconds > MAX_EPOCH_SECONDS ||
                t - nowSeconds < -CLOCK_WINDOW_SECONDS ||
                t - nowSeconds > CLOCK_WINDOW_SECONDS) {
            return Optional.empty();
        }

        KeyRef ref = new KeyRef(
                ENVIRONMENT, AUDIENCE,
                auth.claims().clientId(), auth.claims().keyId());
        Optional<KeyRecord> candidate = keys.find(ref);
        if (candidate.isEmpty()) return Optional.empty();

        KeyRecord key = candidate.get();
        if (!ref.equals(key.ref()) ||
                key.principal() == null ||
                !key.mayVerify(serverClock.instant())) {
            return Optional.empty();
        }

        byte[] expected = computeTag(
                key.secret(), incoming, auth.claims());
        if (!MessageDigest.isEqual(expected, auth.tag())) {
            return Optional.empty();
        }

        // Key ID is NOT in nonce scope: unified across rotation.
        final boolean claimed;
        try {
            claimed = nonces.claim(
                    ENVIRONMENT, AUDIENCE, key.ref().clientId(),
                    auth.claims().nonce(), NONCE_TTL_SECONDS);
        } catch (RuntimeException storeUnavailable) {
            return Optional.empty(); // Fail closed.
        }
        if (!claimed) return Optional.empty();

        // Principal authenticated; backend must still authorize.
        return Optional.of(key.principal());
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        Instant cutover = Instant.parse("2026-11-28T00:00:00Z");
        Clock before = Clock.fixed(
                cutover.minusSeconds(60), ZoneOffset.UTC);
        Clock atCutover = Clock.fixed(cutover, ZoneOffset.UTC);
        Clock afterRetire = Clock.fixed(
                cutover.plusSeconds(601), ZoneOffset.UTC);

        SecureRandom random = new SecureRandom();
        byte[] oldSecret = new byte[32];
        byte[] newSecret = new byte[32];
        random.nextBytes(oldSecret);
        random.nextBytes(newSecret); // Two DIFFERENT secrets.

        KeyRef oldRef = new KeyRef(
                ENVIRONMENT, AUDIENCE, "partner-17", "k1");
        KeyRef newRef = new KeyRef(
                ENVIRONMENT, AUDIENCE, "partner-17", "k2");
        Instant start = cutover.minusSeconds(86400);
        Instant oldHardVerifyUntil = cutover.plusSeconds(600);
        Instant newVerifyUntil = cutover.plusSeconds(86400);

        // Before cutover, client may still sign with k1.
        KeyRecord oldSigning = new KeyRecord(
                oldRef, "svc:partner-17", KeyState.ACTIVE,
                start, oldHardVerifyUntil, oldSecret);

        Request order = new Request(
                "POST", TARGET, PUBLIC_HOST, CONTENT_TYPE,
                "order-2026-001",
                "{\"orderId\":\"O-42\",\"amountMinor\":120000}"
                        .getBytes(StandardCharsets.UTF_8));

        Claims oldClaims = new Claims(
                "partner-17", "k1",
                Long.toString(before.instant().getEpochSecond()),
                newNonce(random));
        String oldHeader = signAuthorization(
                oldSigning, order, oldClaims, before);

        // Post-cutover, same ID/secret transitions to VERIFY_ONLY;
        // k2 is ACTIVE. Never swap secret behind keyId k1.
        KeyRecord oldVerifyOnly = new KeyRecord(
                oldRef, "svc:partner-17", KeyState.VERIFY_ONLY,
                start, oldHardVerifyUntil, oldSecret);
        KeyRecord newActive = new KeyRecord(
                newRef, "svc:partner-17", KeyState.ACTIVE,
                cutover.minusSeconds(3600),
                newVerifyUntil, newSecret);

        Map<KeyRef, KeyRecord> records =
                Map.of(oldRef, oldVerifyOnly, newRef, newActive);
        KeyDirectory keys = ref -> Optional.ofNullable(records.get(ref));

        // Single-JVM test fixture: lacks TTL/durable/shared state.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        NonceStore nonces = (env, aud, client, nonce, ttl) ->
                seen.add(env + "|" + aud + "|" + client + "|" + nonce);

        // Request signed with k1 pre-cutover still verifies temporarily.
        if (!"svc:partner-17".equals(authenticate(
                order, oldHeader, atCutover, keys, nonces)
                .orElse(null))) {
            throw new AssertionError("Old in-flight signature rejected");
        }

        // Yet signer transitioned k1 to VERIFY_ONLY so cannot sign new.
        try {
            signAuthorization(oldVerifyOnly, order, oldClaims, atCutover);
            throw new AssertionError("VERIFY_ONLY key signed request");
        } catch (IllegalArgumentException expected) {
            // PASS.
        }

        // New requests must sign with k2 and still produce the same principal.
        Claims newClaims = new Claims(
                "partner-17", "k2",
                Long.toString(atCutover.instant().getEpochSecond()),
                newNonce(random));
        String newHeader = signAuthorization(
                newActive, order, newClaims, atCutover);
        if (!"svc:partner-17".equals(authenticate(
                order, newHeader, atCutover, keys, nonces)
                .orElse(null))) {
            throw new AssertionError("New signing key rejected");
        }

        // Use an UNCLAIMED nonce to test keyId/HMAC binding separately.
        Claims changedKeySource = new Claims(
                "partner-17", "k1",
                Long.toString(before.instant().getEpochSecond()),
                newNonce(random));
        String freshOldHeader = signAuthorization(
                oldSigning, order, changedKeySource, before);

        // Swap keyid in Authorization while keeping old tag: reject HMAC.
        String relabeled = freshOldHeader.replace(
                "keyid=\"k1\"", "keyid=\"k2\"");
        if (authenticate(order, relabeled, atCutover,
                keys, nonces).isPresent()) {
            throw new AssertionError("Changed keyId accepted");
        }

        // Replay of exact old request blocked by nonce store.
        if (authenticate(order, oldHeader, atCutover,
                keys, nonces).isPresent()) {
            throw new AssertionError("Replay accepted");
        }

        // Reuse k1 request's nonce yet compute NEW HMAC with k2:
        // must reject because anti-replay namespace ignores keyId.
        Claims reusedNonceAcrossKeys = new Claims(
                "partner-17", "k2",
                Long.toString(atCutover.instant().getEpochSecond()),
                oldClaims.nonce());
        String reusedNonceHeader = signAuthorization(
                newActive, order, reusedNonceAcrossKeys, atCutover);
        if (authenticate(order, reusedNonceHeader, atCutover,
                keys, nonces).isPresent()) {
            throw new AssertionError("Nonce reused across keys accepted");
        }

        // Deliberately craft a new signature with oldSecret to prove:
        // past hard verifyUntil, k1 must not verify despite valid HMAC.
        Claims lateClaims = new Claims(
                "partner-17", "k1",
                Long.toString(afterRetire.instant().getEpochSecond()),
                newNonce(random));
        KeyRecord hypotheticalOldSigner = new KeyRecord(
                oldRef, "svc:partner-17", KeyState.ACTIVE,
                start, afterRetire.instant().plusSeconds(60),
                oldSecret);
        String oldLateHeader = signAuthorization(
                hypotheticalOldSigner, order, lateClaims, afterRetire);
        if (authenticate(order, oldLateHeader, afterRetire,
                keys, nonces).isPresent()) {
            throw new AssertionError("Expired old key accepted");
        }

        // REVOKED key must be rejected immediately, even before deadline.
        KeyRecord revokedOld = new KeyRecord(
                oldRef, "svc:partner-17", KeyState.REVOKED,
                start, oldHardVerifyUntil, oldSecret);
        KeyDirectory afterRevoke = ref ->
                Optional.ofNullable(
                        Map.of(oldRef, revokedOld, newRef, newActive)
                                .get(ref));
        // freshOldHeader has valid HMAC and UNCLAIMED nonce:
        // key state REVOKED alone must cause rejection.
        if (authenticate(order, freshOldHeader, atCutover,
                afterRevoke, nonces).isPresent()) {
            throw new AssertionError("Revoked key accepted");
        }

        System.out.println("Key ID rotation HMAC: PASS");
    }
}
```

### 9.2. How to Read the Example

- `KeyRef` combines **environment, audience, clientId, keyId**; keys k1 and k2 are **two separate records**. Never look up by `"k2"` alone.
- `KeyRecord` holds raw secret bytes, state, and clock-based verification bounds. `maySign` permits only `ACTIVE`; `mayVerify` permits `ACTIVE` or `VERIFY_ONLY` while **never** exceeding `verifyUntil`.
- `signAuthorization` signs the exact `client/keyid/ts/nonce` packaged into Authorization; the client never alters them after computing the tag.
- `parseAuthorization` full-matches grammar, enforces length limits, and verifies canonical Base64URL; it returns one exact key ID rather than guessing across multiple keys.
- `authenticate` rebuilds canonical bytes from `Request` produced by a trusted HTTP adapter, looks up the exact key record, compares the full 32-byte tag with `MessageDigest.isEqual`, and only then claims the nonce.
- `main` creates k1 **ACTIVE before cutover**, k1 **VERIFY_ONLY after cutover** with **the same secret**, and k2 **ACTIVE** with a different secret. It verifies in-flight acceptance of the old key, client cutover to k2, and rejection of key ID tampering, replay, expiry, and revocation.
- `KeyDirectory` and `NonceStore` are interfaces only. `Map.of`/`ConcurrentHashMap.newKeySet()` in `main` **have no KMS/TTL/persistence and are not shared across replicas**, serving solely to teach the logical order.

**Important limitation:** the code does not parse HTTP/1.1 or HTTP/2 framing; before constructing `Request`, the adapter must reject **duplicate `Authorization`**, ambiguous `Host`/`:authority`, method overrides, out-of-contract URI/query strings, disallowed content encodings, and oversized headers/bodies. Constants `ENVIRONMENT`/`AUDIENCE` in the demo represent **trusted server configuration**, not untrusted claims. Multi-environment/multi-service applications must pass them from a protected context.

## 10. Dangerous Rotation Mistakes Outside the Java Example

### 10.1. Swapping Secrets Under the Same Key ID

Suppose k1 pointed to secret A in an old cache, while the key directory just updated k1 → secret B:

```text
Verifier A (stale cache): KeyRef(..., k1) -> secret A
Verifier B (fresh)      : KeyRef(..., k1) -> secret B
Client                  : keyid=k1, secret B
```

Result: **requests succeed or fail inconsistently depending on which replica handles them**. In some setups, someone holding secret A can keep signing against the stale node. This is why a new secret must receive a **new key ID** instead of overwriting a key value.

### 10.2. Trying All Secrets Sequentially

When `keyid` is missing or HMAC fails, a "helpful" verifier tries k1, k2, k3 until a tag matches. This breaks the **key ID → secret** binding, increases DoS cost, ruins auditing, and risks accepting keys from the wrong scope.

**Right:** look up **one exact record** via `KeyRef`, check lifecycle, and compare MAC using that record's exact secret. If missing → reject. Never fall back to an old key just to "save a request."

### 10.3. Omitting Key ID from Signing

If the HMAC message omits `keyid`, an attacker can change the key ID while keeping the old signature. Even though k1/k2 secrets usually differ so expected tags mismatch, omitting key ID still breaks identity/rotation context binding and can enable **key confusion** when secrets are reused or keys are aliased. **Sign key ID explicitly.**

### 10.4. Setting Indefinite Overlap

Keeping a key in `VERIFY_ONLY` **indefinitely** extends the lifetime of the old secret. During suspected compromise, verify-only does not ensure "only old requests pass," because anyone holding the secret can sign new requests with current timestamps. Enforce hard deadlines and emergency revocation.

### 10.5. Mixing Environment and Audience

If the same secret is shared between `staging` and `production`, or two services use similar canonical schemas without binding audience, signatures can be replayed across contexts. Enforce **key separation per environment/purpose** and domain separation in canonical strings; the server **must never let clients pick audience via headers**.

## 11. Proxies/Gateways and Multiple Replicas During Rotation

```mermaid
flowchart LR
    C1["Legacy client<br/>signs with k1"] --> G["Public Gateway<br/>HTTP/TLS trust boundary"]
    C2["Updated client<br/>signs with k2"] --> G
    G --> V1["Verifier A<br/>k1 VERIFY_ONLY; k2 ACTIVE"]
    G --> V2["Verifier B<br/>same key registry state"]
    V1 --> K["Key Directory/KMS<br/>scoped keys + lifecycle"]
    V2 --> K
    V1 --> N["Shared Nonce Store<br/>atomic claim"]
    V2 --> N
    V1 --> B["Backend authorization"]
    V2 --> B
```

Rotation is reliable only when **verifiers observe consistent state and key material per policy**. Scenarios to control:

| Infrastructure point | Common mistake | Mitigation |
|---|---|---|
| Gateway strips `Authorization` | Drops key ID and signature | Configure HMAC routes to preserve credentials or verify at edge |
| `Bearer` filter runs first | Misreads scheme; unsafe fallback | Endpoint-specific authentication scheme allowlist |
| Two Authorization headers | Parsers pick different first/last values | Reject duplicates at ingress |
| Host rewrite | Client signs public Host, verifier sees internal Host | Use trusted public authority context or verify before rewrite |
| Path/query rewrite | Canonical target differs from backend-processed resource | Bind request-target at trust boundary; reject ambiguity |
| Body reserialization | Body SHA-256 differs when JSON whitespace/order changes | Hash exact raw body bytes |
| Client-sent `X-Forwarded-Host` | Spoofs audience | Strip/overwrite at trusted proxy |
| Verifier A caches k1 ACTIVE, B caches k1 REVOKED | Old key still verifies on A | Key state invalidation, hard TTL, fail-closed policy |
| Verifier A lacks k2 yet | Client cuts over and hits A, failing requests | Roll out verifiers before client cutover |
| Region failover restores old backup | Revives revoked key state or secret | Versioned/tombstoned revocation state, recovery policy |
| Nonce store split by region or key ID | Inconsistent replay gate | Shared consistent nonce scope |
| Caller sets internal `X-Authenticated-Client` | Bypasses verifier | Trusted gateway creates all internal identities; protect hops |

### Do Not Use Stale Caches to Bypass Policy

When the key directory/KMS is unreachable, never keep honoring an expired k1 merely because a cache once marked it `ACTIVE`. Enforce **short-lived cache TTLs, invalidation, revocation propagation, and hard `verifyUntil`**, and sensitive endpoints should **fail closed when trustworthy key state cannot be confirmed**.

An HSM/KMS model may keep key material non-exportable from hardware; the Java example uses raw secrets to make JCA clear. In production, invoking KMS/HSM sign/verify APIs depends on platform capabilities, yet **the logic `key ID → immutable key record → allowed operation` remains identical**.

## 12. Rollback and Emergency Revocation

### Rollback When Client Cutover to k2 Fails

A rollout can run into bugs: the client SDK mis-builds the canonical string with k2, an old proxy drops Authorization, or a region lacks the new key record yet.

How to respond:

1. **Diagnose root cause** from filtered telemetry: format, key not found, state reject, MAC mismatch, duplicate nonce, or authorization failure.
2. If k1 **is not revoked** and overlap policy permits, you may **temporarily steer authorized signers** back to k1 under an approved operational decision. Each attempt must still generate a new timestamp, nonce, and tag.
3. **Never auto-fallback** inside the verifier or SDK based on an ambiguous 401; downgrades can be exploited by attackers or keep rotation permanently stuck.
4. If k1 **was REVOKED due to compromise**, **never restore it** to roll back. Fix k2 or issue a new k3.
5. Document blast radius, update deadlines, and sync key state across all verifiers.

### Emergency Rotation on Secret Compromise

If k1 is suspected stolen:

- **Mark k1 REVOKED** as fast as policy allows, **with zero overlap wait**.
- Force verifiers to reject k1 even when signature, timestamp, and nonce are valid.
- Invalidate caches and check offline replicas or partitioned regions; block routing to un-updated nodes.
- Issue k2/k3 with an independent secret and distribute via a secure channel.
- Audit requests using k1 during the suspected exposure window and reconcile side effects and permissions.
- Rotate any other shared keys if secret reuse is possible.
- Never treat the nonce store or constant-time HMAC comparison as a cure for **key compromise**.

**Trade-off:** revocation can disrupt legitimate in-flight requests. During secret compromise, accepting disruption may be necessary to stop an attacker from forging new signatures.

## 13. Authentication, Authorization, and Data Post-Rotation

Requests verified with k1 or k2 of the same client can produce **the same principal** `svc:partner-17`. Yet **access rights** are still decided by the backend per action/resource/tenant, never by using a "newer key."

| Stage | Security question | Verdict |
|---|---|---|
| Parse Authorization | Are clientId/keyId/nonce/sig well-formed? | Unauthenticated |
| Key lookup | Found a record in the right scope? | Unauthenticated |
| Key lifecycle | Record eligible to verify at server time? | Allowed to attempt verification |
| HMAC compare | Full 32-byte tag matches canonical request? | Proves possession of right secret |
| Replay claim | Nonce unused and timestamp valid? | Passes replay gate |
| Principal mapping | Which service account owns this key record? | Authenticated principal |
| Authorization | Is principal allowed to create/update this tenant's order? | Business allow or deny |
| Idempotency | Has a retry of this logical operation already committed? | Prevents duplicate side effects |

Never grant higher privileges just because a new key is named `k2-admin`. During key replacement, ensure **ownership metadata and principal permissions** do not accidentally alter tenants or roles out of policy; key rotation replaces credential material and **must never escalate privileges**.

### Separate Key Rotation from Account Migration

If you simultaneously move a customer from principal A to principal B, that is an **identity/authorization migration** requiring its own plan. Assigning the same secret/key ID to a new owner without explicit authorization policy could cause requests to authenticate under **a different identity** post-rotation.

## 14. Monitoring and Auditing the Key ID Lifecycle

A real runbook relies on **metrics** to decide when to transition `VERIFY_ONLY → REVOKED`.

| Signal | Meaning | Recommended action |
|---|---|---|
| `hmac_verified_total{key_id=k1}` | Traffic still verifying with old key | Identify un-migrated clients/regions |
| `hmac_verified_total{key_id=k2}` | New key adoption | Track upward trend |
| `key_not_found` | Key ID unprovisioned or wrong scope | Check rollout ordering and key ref |
| `key_state_rejected` | Requests with PREPARED/REVOKED/expired keys | Investigate stale clients or compromise |
| `hmac_mismatch` | Wrong secret, canonical drift, request tampering | Debug byte-level fixture (never log secrets) |
| `nonce_replay_rejected` | Replay attempt or un-re-signed retry | Inspect SDK and shared nonce store |
| `key_rotation_deadline_remaining` | Overlap nearing expiry | Proactively notify clients still using k1 |
| `key_registry_cache_age` | Key state staleness | Tighten revocation propagation monitoring |
| `authorized_denied` | HMAC passes yet lacks permissions | Do not confuse with key rotation errors |
| `idempotency_duplicate` | Business operation retry | Do not treat as HMAC failure if nonce is fresh |

**Protect telemetry:** key ID is not a secret, yet combining client ID, key ID, timestamp, and endpoint can leak partner layouts and rotation schedules. Bound high-cardinality labels, restrict log read access, and never write raw secrets, raw tags, Authorization headers, or sensitive bodies to logs.

### Log States Instead of Secret Contents

Example filtered internal log:

```text
event=auth_failed
category=key_state_rejected
environment=production
audience=orders-api
client_ref_hash=...
key_ref_hash=...
request_trace_id=...
```

You do not need raw secrets, canonical requests containing PII, or full HTTP Authorization headers in logs to investigate revocation states.

## 15. Test Matrix for Key ID Rotation

| Case | Action | Expectation |
|---|---|---|
| k1 ACTIVE | Client signs with k1 pre-cutover | Verify passes if HMAC/nonce valid |
| k2 PREPARED | Client sends signature using k2 before activation | State rejected |
| k2 ACTIVE | Client signs new request with k2 | Verify passes |
| k1 VERIFY_ONLY | Valid request signed with k1, inside window and before verifyUntil | Verifies temporarily |
| k1 VERIFY_ONLY as signer | Client SDK receives verify-only record | Disallowed from creating new signatures |
| k1 past verifyUntil | Tag valid with k1 secret, current timestamp | **Hard reject** per server time |
| k1 REVOKED | Valid tag and fresh nonce | Rejected before nonce claim |
| New key ID, old secret | Renamed `keyid` only without new material | Must not count as safe rotation |
| New secret under old key ID | Two verifiers hold differing caches | Test catches mismatch; disallow overwriting key identity |
| Missing key ID | Authorization lacks `keyid` | Parser rejects |
| Duplicate `keyid` | Two auth-params with same name | Reject |
| `keyid` and `KEYID` | Case-insensitive duplicate | Reject |
| Case-altered key ID value | `k2` → `K2` | Distinct ID; lookup fails / MAC mismatch |
| Swapped key ID post-sign | k1→k2 while keeping old tag | HMAC mismatch |
| Wrong client scope | k2 belongs to partner A, request claims B | Reject key lookup/ownership |
| Wrong environment | Sandbox key used in production | Reject; no cross-environment lookup |
| Wrong audience | Orders key used for Refunds | Reject; no cross-service acceptance |
| Non-existent key | Unknown key ID | Reject, no fallback |
| Try-all-secrets fallback | k2 wrong yet k1 tag matches | Test catches forbidden verifier behavior |
| Malformed HMAC signature | Padded/noncanonical Base64URL, tag shorter than 32 bytes | Parser rejects |
| Tampered body | Keep Authorization, alter JSON amount | MAC mismatch |
| Rewritten URI/query | Gateway/handler sees target differing from signed one | Reject or MAC mismatch |
| Public vs. internal Host mismatch | Verifier reads wrong authority | Ingress must provide trusted public Host |
| Duplicate Authorization | Two headers with same name | Ingress rejects |
| Stale key cache post-revoke | One node still verifies k1 | E2E fails; trigger invalidation/route quarantine |
| Skewed multi-region cutover | Region A has k2, region B lacks it | Roll out verifiers before signers; test detects skew |
| Expired clock | Timestamp outside ±W | Reject despite active key |
| Duplicate nonce | Replay exact signed request | Reject replay after MAC |
| Nonce across k1→k2 switch | Same client/audience reuses nonce with new signature | Reject per keyId-free nonce namespace |
| Retry with different key, same Idempotency-Key | k1 then k2 request for same order | Must not create duplicate business operation |
| Rollback while k1 eligible | Policy temporarily returns signer to k1 | Controlled, re-signed; no auto-fallback |
| Rollback when k1 compromised/revoked | Attempt to revive k1 | Disallowed |
| Valid HMAC, wrong tenant | Principal A signs action on B | Authn passes; authz denies |
| Secret compromised | Attacker can sign fresh nonces/timestamps | Revoke key; nonce length cannot cure key compromise |

**Testing must include:** unit tests for parser/canonical builder/HMAC; integration tests for `KeyDirectory`, cache invalidation, and shared nonce store; E2E tests across HTTP client, proxy/gateway, verifier, and backend; chaos tests for KMS outages, mid-traffic revocations, and failover/stale caches. A unit test with `Map.of(k1,k2)` does not prove the entire fleet has updated state.

### Timeline Test Matrix

```text
T0: k1 ACTIVE, k2 PREPARED
    sign(k1) PASS, verify(k1) PASS
    verify(k2) REJECT before activation

T1: k1 VERIFY_ONLY, k2 ACTIVE
    sign(k1) REJECT per signer policy
    verify(k1-old-inflight) PASS within deadline
    sign(k2) PASS, verify(k2) PASS

T2: k1 REVOKED, k2 ACTIVE
    verify(k1) REJECT even with valid HMAC tag
    sign(k2) PASS, verify(k2) PASS

T3: key directory unavailable / stale state
    Never bypass revocation; fail closed per threat model
```

**Test both signer and verifier.** A verifier accepting k1 during `VERIFY_ONLY` may be expected, yet a client continuing to **sign new requests** with k1 due to a stale cache must be spotted in metrics and stopped by the deadline.

## 16. Hands-On Exercise: Rotating HMAC Keys for Orders API

An `orders-api` serves `partner-17` and `partner-42`, each with separate keys per `production`/`sandbox`. Clients sign `POST /v1/orders` over HTTPS. The system runs three verifier replicas behind an API gateway, a short-lived key-directory cache, a shared nonce store, and a `±300s` timestamp window. Old key `k1` is being replaced by `k2`.

**Requirements:**

1. **Design `KeyRef`:** `(environment, audience, clientId, keyId)`, specifying ID grammar, uniqueness, immutable secret binding, owner, and key lifecycle fields.
2. **Create new secret:** provision 32 random bytes or an appropriate KMS/HSM key handle and a new key ID; never send secrets in Authorization.
3. **Publish HMAC contract:** method, raw URI, trusted Host, signed headers, environment/audience, client/key ID, timestamp/nonce, SHA-256 of raw body, LF/UTF-8.
4. **Implement Java signer:** permit only `ACTIVE` keys to sign; switch keyId and secret atomically, generate fresh nonce/timestamp, and build Authorization with 32-byte HMAC-SHA256.
5. **Implement Java verifier:** parse single header, look up exact `KeyRef`, check `PREPARED`/`ACTIVE`/`VERIFY_ONLY`/`REVOKED` and `verifyUntil`, recompute MAC from incoming request, and compare with `MessageDigest.isEqual`.
6. **Anti-replay:** scope nonce namespace by client/audience/environment—not by keyId; atomic claim post-MAC with TTL covering the timestamp window.
7. **Cutover runbook:** provision k2 on verifiers → activate → cut clients over to signing with k2 → keep k1 verify-only briefly → revoke k1; track k1/k2 counts per replica.
8. **Rollback and compromise:** separate safe rollback while k1 remains eligible from emergency revocation when k1 leaks; disallow automatic fallback to k1 once revoked.
9. **Multi-replica:** simulate one replica missing k2 and one caching `k1 ACTIVE` post-revocation; define route quarantine, cache invalidation, and fail-closed controls.
10. **Proxy/gateway:** test duplicate Authorization/keyid, Host rewrites, path/query normalization, JSON body reserialization, and HTTP/2 authority mismatches.
11. **Idempotency:** retry an order with k2 after a k1 request times out; keep Idempotency-Key stable while updating nonce/tag per attempt; prove no duplicate order is created.
12. **Authorization:** authenticated client `partner-17` using k2 must be denied updating `partner-42`'s tenant resources even when HMAC and nonce succeed.

**Completion criteria:** the system demonstrates **immutable key ID → exact-scope lookup → key ID signed in canonical bytes → state and hard `verifyUntil` checks → HMAC compare → nonce claim → authenticated principal → authorization/idempotency**. Cutover never tricks the verifier into using the wrong secret, and revocation is never bypassed via stale caches or fallbacks.

---

## Takeaway

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, **Key ID rotation** is the workflow of **issuing a new secret under a new key ID**, deploying acceptance of the new key before clients use it, **cutting new signing over to k2**, keeping k1 **`VERIFY_ONLY` with an explicit deadline** if needed, and then **REVOKING k1**. `keyId` is **untrusted lookup metadata** until HMAC matches; it must be **signed inside the canonical request** and looked up by **environment/audience/client**, never falling back to trying every secret or reusing the same key ID for a new secret. Safe rotation also requires **cross-key-version anti-replay nonces, proper TTLs, synchronized caching/revocation across replicas, a key-compromise runbook, and resource-level authorization**.
