# Credential Expiration in HMAC Request Authentication

## Learning Objectives

After this lesson, you will be able to:

- Explain **credential expiration** for shared secrets used to sign HTTP requests with HMAC: the key may still exist in memory, yet **the server is no longer permitted to verify requests with that key** past its validity deadline.
- Distinguish **credential/key expiry**, the **cutoff for signing new requests**, the **verify-only deadline**, **emergency revocation**, **request timestamp validity**, **nonce store TTL**, and **idempotency ledger retention**.
- Precisely define the time condition **`notBefore ≤ serverNow < verifyUntil`**, bounded by a hard `credentialExpiresAt`, using a trusted server **`Clock`** and explicit boundary rules.
- Understand why an expired credential cannot be "rescued" by sending an old timestamp, widening the clock-skew window, or accepting a mathematically valid signature.
- Design the `PREPARED → ACTIVE → VERIFY_ONLY → EXPIRED/REVOKED` lifecycle, safely rotate `keyId`/shared secret before the old credential expires, and separate signer policy from verifier policy.
- Write Java 17 code using `Instant`, `Clock`, `Mac.getInstance("HmacSHA256")`, `MessageDigest.isEqual`, scoped `KeyDirectory`, and `NonceStore`; test **immediately before, exactly at, and immediately after expiration**.
- Handle key state caching, multiple replicas/regions, KMS outages, secret injection, proxy/gateway rewrites, request retries, and key compromise under a **fail-closed** policy.
- Distinguish a credential valid for **authentication** from **authorization** permissions on resources, and explain why replay/idempotency must still be handled independently.

**Context:** This lesson belongs to the **Credential lifecycle** chapter, topic **Credential expiration**, of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module covers HTTP request authentication using **HMAC with a shared secret** and a **canonical request** including HTTP method, URI, and signed headers or body per signing contract; learners practice signature verification, replay prevention using timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing authentication from authorization.

> The scheme name `HMAC-V1`, the `client/keyid/ts/nonce/sig` fields, endpoints, and timestamps here are a **custom educational profile**, not a universal default standard for all HMAC APIs. Fixed timestamps in Java examples are for unit testing; production must obtain time from a managed server clock.

## 1. What Does "Expired Credential" Actually Mean?

In a **symmetric HTTP HMAC** model, a credential typically consists of a **shared secret** and metadata defining its scope of use:

```text
CredentialRecord
  environment          = production
  audience             = orders-api
  clientId             = partner-17
  keyId                = k1
  secret               = 32 bytes from CSPRNG (NOT displayed)
  principal            = svc:partner-17
  state                = ACTIVE | VERIFY_ONLY | REVOKED | ...
  notBefore            = 2026-11-01T00:00:00Z
  signUntil            = 2026-11-28T00:00:00Z
  verifyUntil          = 2026-11-28T00:01:30Z
  credentialExpiresAt  = 2026-11-28T00:01:30Z
```

These timestamps are **examples**, not universal values for all credentials. The secret may remain stored on the client machine, in KMS, or in server RAM **after** `credentialExpiresAt`; however, by policy, the verifier must reject it.

Thus, **expiration is an access-control decision based on metadata and the server clock**, rather than a cryptographic transformation that makes the secret "lose the ability to compute HMAC."

### A Valid Signature Does Not Mean the Credential Is Still Valid

Suppose an attacker still holds secret `k1` and signs a request:

```text
now = 2026-11-28T00:01:30Z
tag = HMAC-SHA256(secret-k1, canonical-request)
```

The tag may be **mathematically valid**, yet if `k1` expired at `00:01:30Z`, the verifier must **reject** even if timestamp/nonce and canonicalization are all valid. `Mac.doFinal` has no knowledge of `expiresAt`. **The application or KMS policy itself must enforce expiration.**

### Why Set Credential Expiration?

- **Limit exposure duration of old credentials:** leaked secrets or clients no longer authorized cannot be used indefinitely.
- **Enforce periodic rotation:** creates an opportunity to upgrade provisioning, audit owners, review key policies, and retire old secrets.
- **Bound temporary partner credentials:** an integration, test environment, or campaign has a finite duration.
- **Fine-grained lifecycle control:** stop signing new requests before completely stopping verification to reduce disruption to in-flight traffic.

Expiration **does not guarantee** a compromised credential cannot be abused **before** it expires. Compromise incidents must be handled via **early revocation**, never waiting for `expiresAt`.

## 2. Six Kinds of "Deadlines" Easily Confused

In HMAC authentication systems, the terms "TTL" or "expiry" can refer to **very different things**.

| Deadline Type | Applies To | Example | What It Does Not Replace |
|---|---|---|---|
| **Credential expiration** | A key record `(env,audience,clientId,keyId)` | `credentialExpiresAt` | Does not automatically verify MAC, replay, or permissions |
| **Signing cutoff** | Signer creating **new requests** | `signUntil` | Does not force someone holding the secret to stop computing MACs |
| **Verification deadline** | Verifier accepting signatures under a key ID | `verifyUntil` | Not the request timestamp |
| **Timestamp window** | A specific **HTTP request** | `now−300 ≤ t ≤ now+300` | Does not extend key lifetime |
| **Nonce TTL** | State of a claimed nonce | `≥ 2W + margin` | Does not manage credentials or business duplicates |
| **Idempotency retention** | A logical business operation | E.g., 24 hours per API contract | Does not prevent exact request replay |

When the key expires, the request is rejected **even if its timestamp is within the window**. When the request timestamp expires, the request is rejected **even if the key is still `ACTIVE`**. Both are independent conditions that must be satisfied simultaneously.

### Technical Basis

In the request profile:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-2026-001
Authorization: HMAC-V1 client="partner-17", keyid="k1", ts="<unix-seconds>", nonce="<22-char-base64url>", sig="<43-char-base64url>"

{"orderId":"O-42","amountMinor":120000}
```

`ts` is the **client-asserted time protected by HMAC**; `credentialExpiresAt` is **trusted metadata controlled by the server/provider**. Never replace server metadata with a client-supplied `expires` field.

## 3. Time Rules: Use `serverNow` and Strict Boundary Comparisons

Choose three instants (Java `Instant`):

- `notBefore`: earliest instant the key becomes valid;
- `verifyUntil`: cutoff instant for verifying requests with the key;
- `credentialExpiresAt`: **hard expiration** of the credential, never extendable by claims on the wire.

The server is permitted to verify at `serverNow` if:

\[
\mathrm{notBefore} \leq \mathrm{serverNow}
\quad\land\quad
\mathrm{serverNow} < \mathrm{verifyUntil}
\quad\land\quad
\mathrm{serverNow} < \mathrm{credentialExpiresAt}
\]

Additionally, `state` must allow verification and the key must not be revoked.

**The upper bound is exclusive:** at the exact instant `serverNow == credentialExpiresAt` or `serverNow == verifyUntil`, eligibility **ends**. This avoids ambiguous phrasing like "valid through the end of Nov 28" across timezones or timestamp precisions.

### Where to Get the Current Time?

**Correct in Java:**

```java
import java.time.Clock;
import java.time.Instant;

Clock serverClock = Clock.systemUTC(); // Production: managed OS clock.
Instant serverNow = serverClock.instant();
boolean inTime = !serverNow.isBefore(notBefore) &&
                 serverNow.isBefore(verifyUntil) &&
                 serverNow.isBefore(credentialExpiresAt);
```

Never use `LocalDateTime.now()` to compare against declared UTC instants, or format using the OS timezone and re-parse. `Instant` represents an **absolute point on the timeline**; `Clock` allows testing boundaries without `Thread.sleep`.

### Never Use the Client's Timestamp to Check Key Expiry

**Wrong:**

```java
// Wrong: t is client-supplied, even when signed with the expired secret itself.
boolean keyStillValid =
        requestTimestamp < credentialExpiresAtEpochSeconds;
```

Someone still holding secret `k1` can craft **a new request with an older `ts`** and recompute `HMAC(k1)`. If the verifier accepts based on "`ts` before `expiresAt`," especially with a wide clock window, a leaked key can keep being abused past its deadline.

**Correct:** key policy is evaluated against **trusted `serverNow`**. The signed timestamp serves only for request freshness, not as proof that a signature was issued while the key was still valid.

### Boundary Table at Expiration

Assume `verifyUntil = credentialExpiresAt = 2026-11-28T00:01:30Z`, key `VERIFY_ONLY`, unrevoked.

| `serverNow` | Valid HMAC? | Credential policy | Decision |
|---|---|---|---|
| `00:01:29.999Z` | Yes | Before deadline | May proceed to replay/authz checks |
| **`00:01:30.000Z`** | Yes | **At exact expiration** | **Reject** |
| `00:01:30.001Z` | Yes | Past deadline | **Reject** |
| `00:01:29Z` | No | Key still valid | Reject due to bad MAC |
| `00:01:29Z` | Yes, but key `REVOKED` | Disallowed state | **Reject** |

This table covers **key policy only**. Executing business logic still requires a valid timestamp, unused nonce, resource permissions, and idempotency policy.

## 4. Key Lifecycle: Expiration, Verify-Only, and Revocation Differ

Each secret version should be managed as an **immutable key-material record**. Example states:

| Key state | Used to sign **new requests**? | Accepted by verifier? | Additional conditions |
|---|---|---|---|
| `PREPARED` | No | No | Secret provisioned but not yet activated |
| `ACTIVE` | Yes | Yes | Within `[notBefore, signUntil)` for signing; before hard verify deadline |
| `VERIFY_ONLY` | No per signer policy | Yes | Before `verifyUntil` and `credentialExpiresAt` |
| `EXPIRED` (clock-derived or persisted) | No | No | `serverNow ≥ effective expiration` |
| `REVOKED` | No | No | Revoked at any time, highest precedence |

Diagram:

```mermaid
stateDiagram-v2
    [*] --> PREPARED: Provision immutable secret + keyId
    PREPARED --> ACTIVE: Activate / publish to verifiers
    ACTIVE --> VERIFY_ONLY: Client signing cutover
    VERIFY_ONLY --> EXPIRED: Hard deadline reached
    ACTIVE --> EXPIRED: Credential expiration reached
    PREPARED --> REVOKED: Cancel unsafe key
    ACTIVE --> REVOKED: Emergency compromise
    VERIFY_ONLY --> REVOKED: Emergency compromise
    EXPIRED --> [*]: Archive / destroy safely
    REVOKED --> [*]: Archive / destroy safely
```

**An important nuance:** `EXPIRED` can be **evaluated at verification time** rather than requiring a background job to flip state down to the millisecond. Even if a DB row still says `state=ACTIVE`, the server must reject if `serverNow ≥ credentialExpiresAt`.

### Using the Three Signing/Verification/Expiration Bounds

For an unrevoked key:

- **Signer:** signs only with an `ACTIVE` key when `notBefore ≤ signerNow < signUntil` and `signerNow < credentialExpiresAt`.
- **Verifier:** verifies `ACTIVE` or `VERIFY_ONLY` when `notBefore ≤ serverNow < verifyUntil` and `serverNow < credentialExpiresAt`.
- Valid configured policy should satisfy `notBefore < signUntil ≤ verifyUntil ≤ credentialExpiresAt` in this profile.

`signUntil` is a client/SDK signer policy. If an attacker holds a key in `VERIFY_ONLY`, they can still **compute fresh HMACs**: the server cannot distinguish a "MAC genuinely signed before cutover" from a "MAC newly generated with the old secret" without additional trusted evidence. Therefore, **`verify-only` must have a hard deadline**, never extending indefinitely.

### Key State and Key ID

When issuing a new secret, you must create a **new key ID**. Never swap out the 32 bytes under `keyid=k1` and call the credential "renewed": verifier A may hold the old secret while verifier B receives the new secret, causing requests to pass or fail depending on replica and making revocation unreliable.

## 5. Scope, Data Sources, and Credential Trust Boundaries

A key record should be identified by:

```text
KeyRef = (
  environment = "production",
  audience    = "orders-api",
  clientId    = "partner-17",
  keyId       = "k1"
)
```

| Field | Trusted Source | Notes |
|---|---|---|
| `environment` | Runtime/ingress/server config | Client cannot switch itself from sandbox to production |
| `audience` | Verified route/service policy | Never taken from untrusted `X-Forwarded-Host` |
| `clientId` | From header, only a **lookup claim** | Identity trusted only after HMAC matches the owner's key |
| `keyId` | From header, only a **lookup claim** | Never used to build arbitrary file/KMS paths |
| `principal` | Server-controlled key directory | Used for authorization after verification |
| `notBefore`/`signUntil`/`verifyUntil`/`expiresAt` | Credential issuer/key registry | Never read expirations from caller-controlled HTTP headers |
| `secret` | Provisioned secret manager/KMS/volume | Never hardcode, never include in HTTP requests/logs |

**Never** look up globally by `keyId` alone, never "try every secret until a tag matches," and never allow client A's key on audience B. Existence of a key record **does not itself prove** the caller is authenticated.

### Security Boundaries When a Key Expires

```mermaid
flowchart LR
    C["HTTP client<br/>keyId + timestamp + nonce + signature"] --> G["API Gateway<br/>parse & limits"]
    G --> V["HMAC Verifier<br/>server Clock"]
    P["Issuer / KMS / Secret Manager<br/>trusted lifecycle metadata"] --> K["Scoped Key Directory<br/>state + hard expiry + secret"]
    K --> V
    V --> N["Shared atomic nonce store"]
    V --> B["Authenticated principal<br/>authorization / idempotency"]
    U["Untrusted X-Expires-At / request timestamp"] -. "Does not extend key lifetime" .-> K
```

A secret lingering in JVM memory past expiry does not grant verification permission. Conversely, deleting a secret from one JVM while forgetting to update key state on another replica **does not enforce fleet-wide revocation/expiration**.

## 6. Credential Expiration Differs from Request Timestamp Freshness

Both checks use the **same server clock**, yet apply to two different artifacts.

### Freshness Check

Suppose a request carries signed timestamp `t` in Unix epoch seconds, the server reads `nowSec`, and window `W=300`:

\[
nowSec-W \leq t \leq nowSec+W
\]

In this example, **both time-window boundaries are inclusive**. The timestamp must be parsed strictly as ASCII decimal without auto-accepting milliseconds/ISO 8601, and must be HMAC-signed.

### Credential Check

The key has expiration `expiryInstant`:

\[
serverNowInstant < expiryInstant
\]

There is no "±300 seconds around expiry" merely because requests allow ±300s clock skew. These are **two separate policies**. To allow a verify-only grace period, you must publish a separate `verifyUntil`, announce the deadline, monitor overlap, and never exceed the defined `credentialExpiresAt`.

### Attack Example When Misusing Timestamp

```text
Server now        = 2026-11-28T00:01:31Z
k1 expiresAt      = 2026-11-28T00:01:30Z
Attacker owns k1 secret and sends:
  ts = 2026-11-28T00:01:29Z
  nonce = fresh value
  tag = HMAC(k1, canonicalRequestWithTs)

Request freshness = PASS (age 2 seconds)
HMAC mathematics   = PASS (attacker has k1)
Credential expiry  = FAIL (server now >= expiresAt)
Overall            = REJECT
```

If the verifier checks expiry against `ts`, an attacker can bypass the policy even though the credential's lifetime has ended. **Never treat an HMAC-signed timestamp as a trusted basis to exempt a key from expiration.**

### Server Clock Skew

Replicas must synchronize time via NTP/chrony or equivalent operational tooling and monitor drift. A replica lagging by 500 ms may still accept a key right at expiration while another replica rejects it. Policy must define **maximum allowed clock drift**, monitoring, readiness gating, or appropriate use of an authoritative time source. Never assume `Clock.systemUTC()` guarantees identical clocks across machines.

**Never use `Thread.sleep` to test expiration.** Use `Clock.fixed` with exact boundary instants to avoid flaky tests and host timezone dependencies.

## 7. Rotation Before Expiration: Zero-Downtime Timeline

An example for client `partner-17`:

```text
T0: k1 ACTIVE, k2 PREPARED
    Provision k2 to all verifiers

T1: k2 ACTIVE; client switches to signing with k2
    k1 moves to VERIFY_ONLY with a hard verifyUntil

T2: k1 credentialExpiresAt / verifyUntil
    all verifiers must REJECT k1 even with a valid signature

T3: k1 retired/archived/destroyed; k2 remains ACTIVE
```

`T1 < T2` accommodates in-flight requests and delayed client rollouts. However, **a finite overlap window** still allows an old credential to be abused if already compromised. Security policy must balance client upgrade agility, latency, queue duration, and exposure risk.

### Ordered Runbook

1. **Inventory:** list key owners, client SDKs, replicas/regions, deadlines, and traffic by key ID; never log secrets.
2. **Provision:** generate independent secret `k2`, assign a new key ID, store in secret manager/KMS; never alter bytes under `k1`.
3. **Roll out verifiers first:** all replicas know `k2` and the new key state before clients sign with `k2`.
4. **Activate:** transition `k2` from `PREPARED` to `ACTIVE`, run end-to-end client canary HMAC checks with `k2`.
5. **Cut over signer:** new clients and queue workers start using `keyid=k2`, generating fresh timestamp/nonce/HMAC; **preserve `Idempotency-Key`** when retrying the same logical operation.
6. **Finite overlap:** `k1` enters `VERIFY_ONLY`, verifying only until `verifyUntil`, never extending `credentialExpiresAt` indefinitely.
7. **Expire/revoke `k1`:** all verifiers reject `k1` at deadline; update/invalidate caches, failover regions, and KMS state.
8. **Audit:** purge stale references in CI, secret mounts, backups, and access grants per policy; verify zero `k1` requests continue to be accepted.

### Sign Cutoff Does Not Mean "Signed Before Cutoff Means Accepted Forever"

A request HMAC-signed before cutover that **arrives after hard key expiry** must be rejected under this policy. If business workflows require long-lived batch/queued operations, choose an architecture that **signs near send time** with a valid key or uses **a separate credential/token mechanism with its own lifetime**, rather than ignoring key expiry by trusting a client-asserted timestamp.

## 8. HMAC Signing Contract Binding Key ID and Timestamp

Profile `hmac-credential-expiry-v1` for `POST /v1/orders`:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-2026-001
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="<unix-seconds>", nonce="<22-char-base64url>", sig="<43-char-base64url>"

{"orderId":"O-42","amountMinor":120000}
```

Values in `<...>` are placeholders. Assume the body has the exact UTF-8 bytes shown, **with no trailing newline**.

Canonical text:

```text
hmac-credential-expiry-v1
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
body-sha256:<base64url-sha256-of-exact-raw-body>
```

**Byte-level contract:**

- Fixed line order, joined by **LF** (`0x0A`), **no trailing LF**.
- Encode canonical text as **UTF-8 without BOM**.
- Method/URI/Host/Content-Type/Idempotency-Key are taken from **the incoming request parsed per profile**, not merely from SDK-stored parameters.
- `environment` and `audience` are trusted configuration/scope values; the verifier **never** takes them from an untrusted `X-Environment` header to switch key namespaces.
- `client`, `keyid`, `ts`, `nonce` come from **a single parsed `Authorization` `HMAC-V1` header**. Signing `keyid` is mandatory to bind the key version.
- `body-sha256` is computed over the **exact raw body bytes**, never hashing re-serialized JSON.
- `sig` **is not in the canonical text**, since it is the tag being computed.

Computation:

```text
bodyDigest = SHA256(exactRawBodyBytes)
msgBytes   = UTF8(canonicalText)
tag        = HMAC-SHA256(secretForExactKeyRef, msgBytes)
sigText    = Base64URL_NoPadding(tag)  // 32 bytes -> 43 chars
```

**Credential expiration is not a field the client may sign to "self-extend."** Validity belongs to the server-side key record. A client-supplied `exp="<date>"` parameter, even when HMAC-signed with an expired key, **has no authority** to extend the credential.

## 9. Verifier Pipeline: Where Does the Expiry Gate Sit?

The pipeline must uphold these invariants:

```mermaid
flowchart TD
    A["Incoming HTTPS request"] --> B["Ingress HTTP parse/limits/duplicate headers"]
    B --> C["Parse HMAC-V1 client/keyId/ts/nonce/sig strict"]
    C --> D["Check signed timestamp format + server window"]
    D --> E["Lookup exact KeyRef env/audience/clientId/keyId"]
    E --> F["Snapshot server Clock and enforce state/notBefore/verifyUntil/expiry"]
    F --> G{"Credential mayVerify?"}
    G -- No --> H["Reject; do not claim nonce, do not create principal"]
    G -- Yes --> I["Rebuild canonical bytes from received request"]
    I --> J["HMAC-SHA256 and compare full 32-byte MAC tag"]
    J --> K{"MAC matches?"}
    K -- No --> H
    K -- Yes --> L["Atomic shared nonce claim + TTL"]
    L --> M{"Fresh nonce?"}
    M -- No or store error --> H
    M -- Yes --> N["Authenticated principal"]
    N --> O["Resource authorization + idempotency + transaction"]
```

Some systems pre-filter timestamps early to save load; that does not turn the timestamp into a principal. The invariants remain unchanged:

1. **Never** trust client/key ID before HMAC; use them solely as scoped candidate lookup hints.
2. **Never** verify with an expired or revoked credential even if the tag matches mathematically.
3. **Never** fall back to another key if the claimed key ID has expired.
4. **Never** claim the nonce when the HMAC fails; never execute side effects when nonce claiming fails.
5. **Never** skip authorization after the authentication/replay gates.

### Race Between Expiry and In-Flight Requests

If a credential expires between **starting verification** and **business commit**, an explicit policy is required:

- This lesson's profile **captures a single `serverNow` snapshot at the authentication decision point**, enforcing expiry there. A request verified **before** the deadline may proceed under transaction policy even if the clock crosses the deadline while the backend works.
- If an endpoint requires "strictly zero commits past deadline," it must **recheck permissions/key state at commit time**, or use an authorization lease/fencing model; sampling the clock at request entry is insufficient.
- **Instant fleet-wide revocation across all replicas** is even harder: propagation and active-request policies must be resolved. Never describe a cache with a multi-minute TTL as proof of instant revocation.

These are **architectural choices**, not properties inferable merely from a field named `credentialExpiresAt`.

## 10. Java 17: Key Expiry Model, Signer, and HMAC Verifier

This example fixes **endpoint, Host, and canonical version** to spotlight **credential expiration**. `KeyDirectory` and `NonceStore` are interfaces; an HTTP adapter must build `Request` from actually received bytes and reject **duplicate `Authorization` headers** before invoking the verifier.

**Primary security points:** a new secret must have a new key ID; the signer checks `signUntil`, and the verifier checks `verifyUntil` and `credentialExpiresAt` against the **server clock**, never using the client's timestamp to determine key state.

### 10.1. Self-Contained Java Code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CredentialExpirationHmacV1 {
    private static final String CONTRACT = "hmac-credential-expiry-v1";
    private static final String ENV = "production";
    private static final String AUD = "orders-api";
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String TYPE = "application/json";
    private static final long SKEW_SEC = 300L;
    private static final long NONCE_TTL_SEC = 605L;
    private static final long MAX_EPOCH = 253402300799L;
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern IDEM =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,79}");
    private static final Pattern TS =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    // Profile: exactly 5 quoted params, fixed order and spacing.
    // Scheme/param names case-insensitive; values case-sensitive.
    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-V1) (?i:client)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:keyid)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:ts)=\"([1-9][0-9]{0,11})\", " +
            "(?i:nonce)=\"([A-Za-z0-9_-]{22})\", " +
            "(?i:sig)=\"([A-Za-z0-9_-]{43})\"");

    private CredentialExpirationHmacV1() {}

    public enum State { PREPARED, ACTIVE, VERIFY_ONLY, REVOKED }

    public record KeyRef(
            String environment, String audience,
            String clientId, String keyId) {}

    public record KeyRecord(
            KeyRef ref,
            String principal,
            State state,
            Instant notBefore,
            Instant signUntil,
            Instant verifyUntil,
            Instant credentialExpiresAt,
            byte[] secret) {

        public KeyRecord {
            if (ref == null || principal == null ||
                    state == null || notBefore == null ||
                    signUntil == null || verifyUntil == null ||
                    credentialExpiresAt == null || secret == null ||
                    secret.length != 32 ||
                    !notBefore.isBefore(signUntil) ||
                    signUntil.isAfter(verifyUntil) ||
                    verifyUntil.isAfter(credentialExpiresAt)) {
                throw new IllegalArgumentException("Invalid key record");
            }
            secret = secret.clone(); // Do not retain caller-owned array.
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }

        // Signer policy; cannot force someone holding secret to stop signing.
        public boolean maySign(Instant now) {
            return state == State.ACTIVE &&
                    !now.isBefore(notBefore) &&
                    now.isBefore(signUntil) &&
                    now.isBefore(credentialExpiresAt);
        }

        // Verifier policy based on SERVER NOW, never request timestamp.
        public boolean mayVerify(Instant now) {
            return (state == State.ACTIVE ||
                    state == State.VERIFY_ONLY) &&
                    !now.isBefore(notBefore) &&
                    now.isBefore(verifyUntil) &&
                    now.isBefore(credentialExpiresAt);
        }
    }

    public record Claims(
            String clientId, String keyId, String timestamp,
            String nonce) {}

    public record Parsed(Claims claims, byte[] suppliedTag) {}

    public record Request(
            String method, String rawTarget, String publicHost,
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
        // Production: atomic insert-if-absent + TTL across ALL replicas.
        boolean claim(String env, String audience,
                      String authenticatedClient, String nonce,
                      long ttlSeconds);
    }

    public static String freshNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return B64.encodeToString(bytes);
    }

    private static byte[] decodeCanonical(
            String text, Pattern grammar, int expectedSize) {
        if (text == null || !grammar.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid Base64URL format");
        }
        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Invalid Base64URL");
        }
        if (decoded.length != expectedSize ||
                !B64.encodeToString(decoded).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return decoded;
    }

    private static long timestampSeconds(String text) {
        if (text == null || !TS.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid timestamp text");
        }
        long ts = Long.parseLong(text);
        if (ts > MAX_EPOCH) {
            throw new IllegalArgumentException("Timestamp out of range");
        }
        return ts;
    }

    private static void validateClaims(Claims c) {
        if (c == null || c.clientId() == null ||
                !ID.matcher(c.clientId()).matches() ||
                c.keyId() == null ||
                !ID.matcher(c.keyId()).matches()) {
            throw new IllegalArgumentException("Invalid key identity");
        }
        timestampSeconds(c.timestamp());
        decodeCanonical(c.nonce(), NONCE, 16);
    }

    private static void validateRequest(Request r) {
        if (r == null ||
                !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !HOST.equals(r.publicHost()) ||
                !TYPE.equals(r.contentType()) ||
                r.idempotencyKey() == null ||
                !IDEM.matcher(r.idempotencyKey()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > 16 * 1024) {
            throw new IllegalArgumentException("Invalid signed request");
        }
    }

    public static Parsed parseAuthorization(String value) {
        // HTTP adapter MUST reject duplicate Authorization first.
        if (value == null || value.length() > 512) {
            throw new IllegalArgumentException("Invalid Authorization");
        }
        Matcher m = AUTH.matcher(value);
        if (!m.matches()) {
            throw new IllegalArgumentException("Bad auth-param format");
        }
        Claims claims = new Claims(
                m.group(1), m.group(2), m.group(3), m.group(4));
        validateClaims(claims);
        byte[] tag = decodeCanonical(m.group(5), SIGNATURE, 32);
        return new Parsed(claims, tag);
    }

    public static byte[] canonical(Request r, Claims c)
            throws GeneralSecurityException {
        validateRequest(r);
        validateClaims(c);
        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        String text = String.join("\n",
                CONTRACT,
                "POST",
                TARGET,
                "host:" + r.publicHost(),
                "content-type:" + r.contentType(),
                "idempotency-key:" + r.idempotencyKey(),
                "environment:" + ENV,
                "audience:" + AUD,
                "auth-scheme:hmac-v1",
                "client:" + c.clientId(),
                "keyid:" + c.keyId(),
                "ts:" + c.timestamp(),
                "nonce:" + c.nonce(),
                "body-sha256:" + B64.encodeToString(bodyHash));
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, Request r, Claims c)
            throws GeneralSecurityException {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(canonical(r, c));
        } finally {
            // Clear temporary copy; does not promise zeroing all copies in JVM.
            Arrays.fill(secret, (byte) 0);
        }
    }

    private static boolean timeWindowAccepts(
            long signedSeconds, long nowSeconds) {
        if (nowSeconds < 0 || nowSeconds > MAX_EPOCH) {
            return false;
        }
        long delta = signedSeconds - nowSeconds;
        return delta >= -SKEW_SEC && delta <= SKEW_SEC;
    }

    // For tests/clients only; server never signs on behalf of production clients.
    public static String sign(
            KeyRecord key, Request request,
            Claims claims, Clock signerClock)
            throws GeneralSecurityException {
        if (key == null || claims == null ||
                !key.ref().clientId().equals(claims.clientId()) ||
                !key.ref().keyId().equals(claims.keyId()) ||
                !ENV.equals(key.ref().environment()) ||
                !AUD.equals(key.ref().audience()) ||
                !key.maySign(signerClock.instant()) ||
                !timeWindowAccepts(
                        timestampSeconds(claims.timestamp()),
                        signerClock.instant().getEpochSecond())) {
            throw new IllegalArgumentException("Cannot sign with this key");
        }
        String tag = B64.encodeToString(
                hmac(key.secret(), request, claims));
        return "HMAC-V1 client=\"" + claims.clientId() +
                "\", keyid=\"" + claims.keyId() +
                "\", ts=\"" + claims.timestamp() +
                "\", nonce=\"" + claims.nonce() +
                "\", sig=\"" + tag + "\"";
    }

    public static Optional<String> authenticate(
            Request incoming, String authorizationValue,
            Clock serverClock, KeyDirectory directory, NonceStore nonces)
            throws GeneralSecurityException {
        final Parsed parsed;
        try {
            parsed = parseAuthorization(authorizationValue);
            validateRequest(incoming);
        } catch (IllegalArgumentException badFormat) {
            return Optional.empty();
        }

        // SINGLE serverNow snapshot used for timestamp + credential policy.
        Instant now = serverClock.instant();
        long ts = timestampSeconds(parsed.claims().timestamp());
        if (!timeWindowAccepts(ts, now.getEpochSecond())) {
            return Optional.empty();
        }

        // KeyRef takes env/audience from server; reject client self-selection.
        KeyRef ref = new KeyRef(
                ENV, AUD,
                parsed.claims().clientId(),
                parsed.claims().keyId());
        Optional<KeyRecord> found = directory.find(ref);
        if (found.isEmpty()) return Optional.empty();

        KeyRecord key = found.get();
        if (!ref.equals(key.ref()) || key.principal() == null ||
                !key.mayVerify(now)) {
            return Optional.empty();
        }

        byte[] expected = hmac(key.secret(), incoming, parsed.claims());
        if (!MessageDigest.isEqual(expected, parsed.suppliedTag())) {
            return Optional.empty();
        }

        // Claim nonce ONLY when key is NOT expired and MAC matches.
        boolean fresh;
        try {
            fresh = nonces.claim(
                    ENV, AUD, key.ref().clientId(),
                    parsed.claims().nonce(), NONCE_TTL_SEC);
        } catch (RuntimeException unavailable) {
            return Optional.empty(); // Fail closed.
        }
        if (!fresh) return Optional.empty();
        return Optional.of(key.principal()); // Authn, not yet authz.
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        Instant cutover = Instant.parse("2026-11-28T00:00:00Z");
        Instant oldDeadline = cutover.plusSeconds(90);
        Clock beforeCutover = Clock.fixed(
                cutover.minusSeconds(1), ZoneOffset.UTC);
        Clock atCutover = Clock.fixed(cutover, ZoneOffset.UTC);
        Clock beforeExpiry = Clock.fixed(
                oldDeadline.minusMillis(1), ZoneOffset.UTC);
        Clock atExpiry = Clock.fixed(
                oldDeadline, ZoneOffset.UTC);

        SecureRandom random = new SecureRandom();
        byte[] oldBytes = new byte[32];
        byte[] newBytes = new byte[32];
        random.nextBytes(oldBytes);
        random.nextBytes(newBytes);

        KeyRef oldRef = new KeyRef(ENV, AUD, "partner-17", "k1");
        KeyRef newRef = new KeyRef(ENV, AUD, "partner-17", "k2");
        Instant activated = cutover.minusSeconds(86400);

        // Client k1 signing before cutover; server k1 VERIFY_ONLY after.
        KeyRecord oldSigner = new KeyRecord(
                oldRef, "svc:partner-17", State.ACTIVE,
                activated, cutover, oldDeadline, oldDeadline, oldBytes);
        KeyRecord oldVerifyOnly = new KeyRecord(
                oldRef, "svc:partner-17", State.VERIFY_ONLY,
                activated, cutover, oldDeadline, oldDeadline, oldBytes);
        KeyRecord current = new KeyRecord(
                newRef, "svc:partner-17", State.ACTIVE,
                cutover.minusSeconds(1),
                cutover.plusSeconds(3600),
                cutover.plusSeconds(5400),
                cutover.plusSeconds(5400), newBytes);
        Arrays.fill(oldBytes, (byte) 0);
        Arrays.fill(newBytes, (byte) 0);

        Map<KeyRef, KeyRecord> records =
                Map.of(oldRef, oldVerifyOnly, newRef, current);
        KeyDirectory keys = ref -> Optional.ofNullable(records.get(ref));

        // TEST ONLY: local, no TTL, not shared across replicas.
        Set<String> accepted = ConcurrentHashMap.newKeySet();
        NonceStore nonces = (env, audience, client, nonce, ttl) ->
                accepted.add(env + "|" + audience + "|" +
                             client + "|" + nonce);

        Request order = new Request(
                "POST", TARGET, HOST, TYPE, "order-2026-001",
                "{\"orderId\":\"O-42\",\"amountMinor\":120000}"
                        .getBytes(StandardCharsets.UTF_8));

        Claims oldClaims = new Claims(
                "partner-17", "k1",
                Long.toString(beforeCutover.instant().getEpochSecond()),
                freshNonce(random));
        String oldHeader = sign(
                oldSigner, order, oldClaims, beforeCutover);

        // k1 signature created before cutover still verifies during grace.
        if (!"svc:partner-17".equals(authenticate(
                order, oldHeader, atCutover, keys, nonces).orElse(null))) {
            throw new AssertionError("Valid old in-flight MAC rejected");
        }
        if (authenticate(order, oldHeader, atCutover,
                keys, nonces).isPresent()) {
            throw new AssertionError("Replay accepted");
        }

        // Signing cutoff: at exact cutover, k1 cannot sign new requests.
        if (oldSigner.maySign(cutover) ||
                oldVerifyOnly.maySign(cutover)) {
            throw new AssertionError("Old key signed after cutover");
        }

        // Another k1 request with unused nonce and valid tag.
        Claims oldUnclaimed = new Claims(
                "partner-17", "k1", oldClaims.timestamp(),
                freshNonce(random));
        String oldFreshHeader = sign(
                oldSigner, order, oldUnclaimed, beforeCutover);
        if (!"svc:partner-17".equals(authenticate(
                order, oldFreshHeader, beforeExpiry,
                keys, nonces).orElse(null))) {
            throw new AssertionError("Just-before-expiry rejected");
        }

        // Third k1 request with valid MAC, UNCLAIMED nonce:
        // at exact expiration it must be rejected by key policy,
        // even though timestamp is still within ±300 seconds.
        Claims expiryProbe = new Claims(
                "partner-17", "k1", oldClaims.timestamp(),
                freshNonce(random));
        String expiryHeader = sign(
                oldSigner, order, expiryProbe, beforeCutover);
        if (authenticate(order, expiryHeader, atExpiry,
                keys, nonces).isPresent()) {
            throw new AssertionError("Expired credential accepted");
        }

        // Switch to k2 for new HTTP attempt; same principal.
        Claims newClaims = new Claims(
                "partner-17", "k2",
                Long.toString(atCutover.instant().getEpochSecond()),
                freshNonce(random));
        String newHeader = sign(
                current, order, newClaims, atCutover);
        if (!"svc:partner-17".equals(authenticate(
                order, newHeader, atCutover, keys, nonces).orElse(null))) {
            throw new AssertionError("New credential rejected");
        }

        // keyid header modified after signing: never fallback across k1/k2.
        String changedId = expiryHeader.replace(
                "keyid=\"k1\"", "keyid=\"k2\"");
        if (authenticate(order, changedId, atCutover,
                keys, nonces).isPresent()) {
            throw new AssertionError("Changed keyId accepted");
        }

        // Revoked key: reject even before expiration.
        KeyRecord revokedOld = new KeyRecord(
                oldRef, "svc:partner-17", State.REVOKED,
                activated, cutover, oldDeadline, oldDeadline,
                oldVerifyOnly.secret());
        KeyDirectory afterRevoke = ref ->
                Optional.ofNullable(
                        Map.of(oldRef, revokedOld, newRef, current).get(ref));
        if (authenticate(order, expiryHeader, atCutover,
                afterRevoke, nonces).isPresent()) {
            throw new AssertionError("Revoked credential accepted");
        }

        // Freshness boundaries independent from credential policy.
        long t = atCutover.instant().getEpochSecond();
        if (!timeWindowAccepts(t - 300, t) ||
                !timeWindowAccepts(t + 300, t) ||
                timeWindowAccepts(t - 301, t) ||
                timeWindowAccepts(t + 301, t)) {
            throw new AssertionError("Bad timestamp boundaries");
        }

        System.out.println("Credential expiration checks: PASS");
    }
}
```

### 10.2. What the Code Demonstrates

- `KeyRef` distinguishes **environment/audience/clientId/keyId**, so there is no fallback to another client's secret.
- `KeyRecord` clones the 32-byte HMAC key and enforces `notBefore`, `signUntil`, `verifyUntil`, `credentialExpiresAt`, and `State`; a new key ID represents new material.
- `maySign` permits only `ACTIVE` within the signing window; `mayVerify` permits `ACTIVE` or `VERIFY_ONLY` **before the hard deadline**.
- `authenticate` uses **a single trusted `Clock.instant()` snapshot** to check freshness and key expiration, never using the client timestamp as the expiry clock.
- `parseAuthorization` accepts only one strict `HMAC-V1` serialization; Base64URL nonce decodes to exactly 16 bytes, tag to exactly 32 bytes, with canonical re-encoding.
- `canonical` signs `client`/`keyid`/`ts`/`nonce` alongside method/URI/Host/headers/body digest; `Mac.doFinal` computes the full HMAC-SHA256 tag.
- `MessageDigest.isEqual` compares tag bytes; **it does not enforce key expiry itself**, so policy checks must exist separately.
- `NonceStore.claim` runs **only after valid MAC and key state**. In `main`, the local `Set` is merely a test fixture: no TTL, durability, or multi-replica sharing.
- `main` tests **before cutover**, **at cutover**, **1 ms before expiry**, **at exact expiry**, **replay**, **modified key ID**, **`REVOKED`**, and `±300s` boundaries.
- `KeyDirectory` in production must integrate with the secret manager/KMS/revocation source of truth. `Map.of` is only a snapshot fixture that cannot reflect runtime state mutations.

### 10.3. Production Limitations That Must Be Addressed

The code does not parse raw HTTP framing, duplicate header occurrences, real client SDKs, distributed caches/key state, nonce store persistence, server authorization, or transaction/idempotency services. `Request` is a snapshot built by a **trusted HTTP adapter**; the adapter must reject ambiguous `Host`/`:authority`, duplicate `Authorization`, method overrides, URI rewrites, and body framing mismatches.

`KeyRecord.secret()` returns a clone to prevent mutating the internal array; `Arrays.fill` inside `hmac` only clears **the temporary copy**. The JVM/JCA/GC cannot be guaranteed to wipe all key copies from heap memory. Production key material must be provisioned via a secret manager/KMS, access-controlled, short-lived, and never logged.

**Test note:** `k1`'s `atExpiry` check occurs while `oldClaims.timestamp` is still inside the window, so rejection cannot be explained away as "stale request." `expiryProbe`'s nonce was not previously claimed, so the outcome cleanly isolates **key expired** from replay.

## 11. Expiry, Caching, and Multiple Replicas: The Most Dangerous Bugs Often Lie Outside HMAC

Even with exact key deadlines, if **replicas observe different metadata**, verification outcomes remain unreliable.

### 11.1. Stale Caches Resurrect Credentials

```text
T0: Key directory marks k1 REVOKED.
    Replica A refreshes cache -> REVOKED.
    Replica B has stale cache -> VERIFY_ONLY, with verifyUntil still far ahead.
T0+1s: Request signed with secret k1.
    A rejects.
    B may accept if there is no revocation barrier.
```

Application-enforced `credentialExpiresAt` hard deadlines prevent acceptance **past the fixed date**, yet **do not guarantee early revocation** if metadata is stale. When production requires fast revocation:

- Configure cache lifetimes, push invalidations/version checks, or read-through to the source under clear policy.
- Use **revocation tombstones/versions** so restarts/restores never revive old `k1` state.
- For sensitive clients/endpoints, **fail closed** when trustworthy key state is unknown.
- Quarantine replicas/regions unable to confirm fresh policy, rather than silently accepting `k1` because the cache still holds the secret.

### 11.2. Never Let New Keys Reach the Server After the Client

If a client starts signing with `k2` before every verifier has loaded the new key, requests will fail intermittently depending on which replica the load balancer picks. You need provisioning/activation barriers or canary rollouts guaranteeing **fleet readiness before signer cutover**.

### 11.3. Clock Skew and Expiration Checks

| Scenario | Risk | Mitigation |
|---|---|---|
| Replica A is 2 seconds behind B | A accepts credentials past real deadline | Clock sync, drift detection, block/quarantine drifting nodes |
| OS clock jumps backward | Newly expired key looks valid again | Clock health checks, fail closed when time source untrusted |
| OS clock jumps forward | Valid key rejected prematurely | Monitoring, supervised retry policies |
| Key state cached too long | Revoked key remains usable | Short TTLs/invalidation, central revocation source |
| Failover to old backup | `ACTIVE` state resurrected | Versioned/tombstoned metadata, restore reconciliation |
| `verifyUntil` exceeds `credentialExpiresAt` | Self-contradictory policy | Reject record at provisioning/load time |
| Kubernetes volume updates without JVM reload | App uses stale metadata/secret | Restart or immutable snapshot reload |
| Region split-brain | Two sides see different expiry/state | Strong revocation policy, stop serving if uncertain |

**One expiry check in code does not create global consistency.** Operational runbooks must ensure all nodes enforce the same policy, especially during suspected secret compromise.

## 12. Secret Injection and Credential Revocation

Shared secrets are injected into Java via a **trusted control plane**: mounted files/volumes, secret manager SDKs, agents, or KMS/HSM. Expiration is metadata **attached to a key version**, never a request-supplied field.

### Essential Rules

- **Never hardcode secrets** into source code, images, public configs, logs, or demos.
- **Never accept secrets** via `X-Secret` or let request `keyId` build arbitrary file paths/KMS resources.
- Key ID and secret material must be **immutable per version**; when rotating, issue `k2` with a new secret.
- If a JDK process still holds an expired key in RAM, it **must still reject**; retire/evict key material to minimize memory exposure and residue.
- When KMS/secret manager is unavailable, never fall back to a "dev default secret" to maintain availability.
- If KMS supports **non-exportable HMAC keys / remote `VerifyMac`**, that reduces plaintext exposure in the JVM; not all KMS services or providers support the right algorithms/latencies.
- Checking expiration only at startup and caching `mayVerify=true` forever allows keys to be accepted **past deadline**. Re-evaluate policy against **`serverNow` on every request**, or use an expiring lease with equivalent strict semantics.

### Separate Plaintext Keys from Lifecycle State

When secret `k1` still exists yet its state is `REVOKED`, the verifier **must not** compute the MAC and accept merely because the tag matches. When a key record's state cannot be read due to a provider outage, sensitive endpoints should **refuse signed requests** rather than "degrading checks."

Rotating before expiry is the operational goal; **credential expiration is a final backstop**, not a replacement for secret lifecycle management.

## 13. Nonce TTL and Retries When Credentials Expire

### Anti-Replay Nonces Remain Necessary

Even while a key is `ACTIVE`, an attacker can replay **the exact same request** with valid timestamp, nonce, and HMAC within the time window. The verifier must use a shared nonce store with **atomic insert-if-absent** after MAC verification and before side effects.

With a symmetric time window `±W`, timestamp `t` is accepted from `t-W` to `t+W`: a maximum lifetime of **`2W`**. If a nonce is claimed at the earliest instant and its TTL is only `W`, the record can expire while the signature is still valid.

```text
W = 300 seconds
nonce TTL (fixed, from claim time) >= 2*W + margin
lab example: 600 + 5 = 605 seconds
```

**Credential expiration may occur earlier than the nonce TTL**, yet never shorten nonce retention solely because a key is about to expire without careful analysis. The nonce store may still protect replays for requests verified under other keys or independent paths; TTL/scope design must stay consistent with the lifecycle.

### Retrying After `k1` Expires

Suppose a client submitted an order with `k1`, the server committed it, yet the response was lost. When the client retries after `credentialExpiresAt(k1)`:

- **Never** resend `k1` `Authorization` or use an old timestamp to beg for acceptance.
- The client can sign a new attempt with a provisioned **active `k2`**: fresh timestamp, fresh nonce, fresh HMAC signature; **preserve the business `Idempotency-Key`**.
- The nonce gate accepts `k2`'s attempt as fresh; the backend uses the idempotency ledger keyed by **authenticated principal/tenant/operation** to **avoid creating a duplicate order**.
- If the client **lacks a valid credential**, it must provision/rotate via a secure channel; never reopen `k1` for "convenient retries."

### Do Not Scope Nonce or Idempotency Namespaces by Key Version

Within the same client/audience, using `(clientId,keyId,nonce)` as the replay key creates two separate nonce spaces during rotation. When uniqueness across versions is desired, choose `(environment,audience,authenticatedClientId,nonce)`. Similarly, a logical operation's idempotency scope **must not change merely because the key ID changed**.

## 14. Proxies/Gateways and Response Rules for Expired Credentials

| Scenario | Risk | Defensive Behavior |
|---|---|---|
| Gateway strips `Authorization` | Verifier cannot extract `keyId`/`ts`/`nonce`/`tag` | Reject route or fix forwarding policy |
| Duplicate `Authorization` headers | Parsers disagree on first vs. last | Reject duplicates at ingress |
| Coalesced `keyid` auth-params | Selects a different secret than canonical data | Strict parser, reject ambiguity |
| Proxy rewrites public Host to internal Host | MAC mismatch, audience confusion | Trusted public authority / verify before rewrite |
| Path/query rewrite | Backend executes a different target than signed target | Canonicalize exact request-target per contract |
| JSON body re-serialized | Digest differs despite equivalent JSON | Hash exact raw bytes, preserve representation |
| Gateway injects `X-Expires-At` | Caller could confuse policy | Ignore; expiry comes only from key record |
| Gateway trusts Internet `X-Forwarded-Host` | Audience/key namespace spoofed | Strip/overwrite at trusted proxy |
| Auto-retry with expired `k1` | HMAC may match yet policy expired | Re-sign with valid key or reject |
| Redirect to another origin | `Authorization` leaked or signed for wrong destination | Never auto-forward credentials; pin destination |
| Verifier A has stale cache, B has fresh cache | `k1` passes/fails per node | Cache/state propagation and readiness barrier |
| Backend trusts caller's `X-Authenticated-Principal` | Bypasses HMAC/expiry | Trust identity only from trusted verifier over secure hop |

### Responding to the Caller

When a credential expires, the API can return a generic authentication error (e.g., `401 Unauthorized` with `WWW-Authenticate` matching the scheme). Some APIs publish a `credential_expired` code to help client rotation, though enumeration risks must be weighed: never reveal which key IDs exist or another client's secret state.

Example response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-V1 realm="orders-api"
Cache-Control: no-store
Content-Type: application/json

{"error":"authentication_failed"}
```

**Never** return raw secrets, expected MACs, key-store paths, KMS tokens, or full `Authorization` headers. `403 Forbidden` typically applies when an **authenticated** caller lacks permissions; an expired key is an **authentication** failure, not a resource authorization denial.

## 15. Credential Expiration Test Matrix

| Test | Action | Expected |
|---|---|---|
| Before `notBefore` | Key `ACTIVE` yet `serverNow` is prior to activation | Reject |
| At `notBefore` | Exact start instant of validity | Verifies if other policies pass |
| Just before `signUntil` | Signer uses `ACTIVE` key | Signing allowed |
| At `signUntil` | Signer uses `ACTIVE` key | New signing disallowed |
| `VERIFY_ONLY` before `verifyUntil` | Valid tag/key, `serverNow` before deadline | Verifies |
| Just before credential expiry | `serverNow=expiresAt−1ms`, valid tag | Verifies |
| **At credential expiry** | `serverNow=expiresAt`, valid tag | **Reject** |
| After expiry | `serverNow>expiresAt` | **Reject** |
| Expiry vs. signed timestamp | `ts<expiresAt` yet `serverNow≥expiresAt` | **Reject** |
| Stale timestamp | Key `ACTIVE` yet `t<now−W` | Reject request freshness |
| Future timestamp | Key `ACTIVE` yet `t>now+W` | Reject request freshness |
| Timestamp boundary | `t=now±W` | Passes time window per profile |
| Credential state `REVOKED` | Before expiry, valid tag | Reject immediately |
| Credential `PREPARED` | Secret provisioned, not activated | Reject |
| Unknown key ID | Exact `KeyRef` not found | Reject, no fallback |
| Key ID tampered | Change `keyid=k1` to `k2`, keep tag | HMAC mismatch |
| Cross-client key scope | A's `k2` claimed for B | Owner lookup rejects |
| Environment mismatch | Sandbox key in production | Reject |
| Audience mismatch | Orders key used for Refunds | Reject |
| Invalid expiry metadata | `verifyUntil>credentialExpiresAt` | Reject record at provision/load |
| Expired key still in RAM | Secret bytes remain in cache | Reject by time/state |
| Stale cache post-revoke | One replica still sees `VERIFY_ONLY` | E2E catches; invalidation/quarantine |
| Multi-region clock skew | Replicas A/B observe different expiry instants | Clock health / fail-closed policy |
| Secret manager outage | Key state undetermined | Never bypass verification |
| Nonce reuse | Replay same signed request while key valid | Atomic nonce claim rejects |
| Nonce store outage | Claim unconfirmed | Fail closed before side effects |
| Nonce TTL too short | Replay near end of timestamp window after eviction | Test catches and fixes TTL |
| Key rotation retry | `k1` attempt, `k2` attempt sharing `Idempotency-Key` | No duplicate business action |
| Gateway rewrites signed Host/path/body | Canonical bytes differ from client | Reject / MAC mismatch |
| Duplicate `Authorization` | Two headers or duplicate `keyid` params | Ingress/parser rejects |
| Authorization bypass | Caller sends internal principal header | Cannot bypass verifier |
| Valid HMAC, wrong tenant | Client A accesses B's resource | Authn passes, authorization denies |
| Concurrent requests at expiry | Burst around deadline | Explicit `now` snapshot policy; nothing passes past deadline on verifier time |
| Revoked mid-processing | Key revoked after authn before commit | Follows published active-request/commit policy, audited |

### Four-Layer Testing

1. **Unit:** `Clock.fixed`, `maySign`/`mayVerify`, timestamp parser, canonical builder, HMAC tag, boundaries `-1 ms` / exact / `+1 ms`.
2. **Integration:** key directory/KMS state, injection, cache expiry, nonce TTL/atomic claim, rotation, and revocation.
3. **E2E:** HTTP client → proxy/gateway → verifier → backend, verifying original Host/URI/headers/body, authz, and idempotency.
4. **Chaos:** clock skew, key directory outage, secret manager timeout, stale replica cache, region failover, backup restore, and cutover while in-flight requests are running.

**Note:** a passing JUnit test with `Clock.fixed` does not prove all production nodes share the same time and key state. Combine it with clock-health monitoring, cache invalidation, and routing checks at deployment.

## 16. Practical Exercise: HMAC Key Expiration for Orders API

An `orders-api` system runs behind an API gateway with three Java verifier replicas, a key directory/KMS, a shared nonce store, and a multi-tenant backend. Partner `partner-17` has key `k1` expiring at `2026-11-28T00:01:30Z`; key `k2` is staged as its replacement. The API accepts timestamps within `±300 seconds`.

**Tasks:**

1. **Design credential metadata:** `KeyRef(env,audience,clientId,keyId)`, principal, state, `notBefore`, `signUntil`, `verifyUntil`, `credentialExpiresAt`. Enforce exclusive upper bounds and validate `signUntil ≤ verifyUntil ≤ credentialExpiresAt`.
2. **Design the HMAC contract:** method, raw URI, trusted Host, signed headers, environment/audience, client/key ID, timestamp/nonce, SHA-256 of raw body, LF/UTF-8, and 43-char Base64URL signature.
3. **Write a Java signer:** sign only when the key is `ACTIVE` before `signUntil`; generate fresh timestamp/nonce near send time, using `Mac.getInstance("HmacSHA256")`.
4. **Write a Java verifier:** capture a single trusted `serverNow=Clock.instant()`, validate key state/hard expiry, verify full HMAC tag via `MessageDigest.isEqual`; never rely on `ts` to extend the credential.
5. **Boundary tests:** using `Clock.fixed`, test `notBefore−1ms`, `notBefore`, `signUntil−1ms`, `signUntil`, `expiresAt−1ms`, `expiresAt`, `expiresAt+1ms`. Ensure each test isolates the right policy without being masked by replay or stale timestamps.
6. **Rotation:** provision `k2` to verifiers first, cut over client signing to `k2`, move `k1` to finite verify-only, and revoke/expire `k1` at deadline.
7. **Replay:** 16-byte CSPRNG / 22-char Base64URL signed nonce; shared atomic nonce store with TTL covering the timestamp window, not partitioned by `keyId`.
8. **Retry/idempotency:** `k1` request committed an order yet lost its response; client re-signs with `k2` and a fresh nonce, **keeping `Idempotency-Key`**, and the backend creates no duplicate order.
9. **Cache/clock failure:** one replica lags in clock and one caches stale `k1`; design detection, quarantine, invalidation, or fail-closed handling before serving requests.
10. **Secret compromise:** revoke `k1` **early** upon leak detection; apply no grace window, and never restore `k1` from backup or rollback.
11. **Gateway tests:** duplicate `Authorization`, header rewrites, Host/`:authority` mismatch, body re-serialization, spoofed forwarded Host, request smuggling, and backend bypass.
12. **Authorization:** `k2` HMAC is valid and unexpired, yet principal `partner-17` tries to modify an order owned by `partner-42`; backend must deny by resource/tenant.

**Completion criteria:** prove the chain **scoped key lookup → server-clock expiry/state check → HMAC over canonical bytes → atomic nonce claim → authenticated principal → authorization/idempotency**; simultaneously demonstrate that **a signature produced by an expired secret can be mathematically valid yet rejected by the server**.

---

## Key Takeaways

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **Credential expiration** is a **server-controlled validity limit on the key record**, not a property proven by the HMAC tag or request timestamp. Compare expiry against **`serverNow` in UTC `Instant`**, enforcing `notBefore ≤ now < verifyUntil` and `now < credentialExpiresAt`; **at the exact expiry instant, reject**, even when HMAC, timestamp, and nonce are all valid. To rotate without downtime, provision a **new secret + key ID**, deploy to verifiers before signers, use a finite verify-only overlap, and expire/revoke the old key across **all replicas**. Finally, expiry never replaces **canonical request integrity, anti-replay nonces, idempotency, secure secret injection/rotation, proxy/gateway consistency, or resource authorization**.
