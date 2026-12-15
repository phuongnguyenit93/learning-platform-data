# Testing Key Lookup

**Key lookup** is the step where the server uses a **key identifier (key ID)** from an HTTP request to locate the corresponding credential record and shared secret, then recomputes the **expected HMAC**. Testing this step goes far beyond proving "the ID exists in a map"; it must prove the verifier chooses **the right ID, right secret, right algorithm, right audience, right principal, and right key lifecycle**. A single fallback-key bug, stale cache, or ambiguous header can undermine the entire request-signing design.

This lesson belongs to the **Key identifier** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: HTTP request authentication with HMAC using a shared secret and a canonical request containing method, URI, signed headers, and/or body. It also situates key lookup within timestamp/nonce replay defense, key rotation, proxies/gateways, and separating authentication from authorization.

> **Principle:** Key ID is a **client-asserted selector**, not proof of authentication. Lookup must be **exact ID → one trusted credential record**; never trim/case-fold IDs, never pick a default key, and never try multiple secrets until a tag matches. Create an authenticated principal only after record policy, HMAC, and replay/freshness checks succeed.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. State the purpose of key ID and the trust boundary of the key registry.
2. Design an exact-match lookup contract, handling malformed key IDs and duplicate HTTP headers.
3. Test unknown, expired, not-yet-active, disabled, revoked, and retiring keys.
4. Test rotation overlap, secret pairing, audience, and algorithm policies.
5. Distinguish registry `MISSING` from `UNAVAILABLE`, and enforce fail-closed behavior.
6. Test stale/negative caches, invalidation, concurrent lookups, and multi-node propagation.
7. Write a Java 17 credential registry, HMAC verifier, and JUnit test cases.
8. Prove that key ID is included in the signed canonical request.
9. Test error disclosures, key enumeration/timing, and safe logging.
10. Distinguish principal authentication from the key record against resource authorization.

## 2. Key ID Is Not a Secret and Not a Permission

Illustrative request:

~~~http
POST /v1/orders/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1800000030
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <base64url-hmac-sha256-tag>

{"status":"confirmed"}
~~~

The trusted registry may hold:

~~~text
keyId:       partner-a-k3
principal:   partner-a-service
tenant:      tenant-A
audience:    orders-api
algorithm:   HmacSHA256
status:      ACTIVE
notBefore:   2026-01-01T00:00:00Z
notAfter:    2027-01-01T00:00:00Z
secretRef:   secret-manager/partner-a-k3
~~~

These are examples, not real credentials. Production secrets must be protected and absent from source code, logs, and responses.

| Attribute | Source | Meaning |
| --- | --- | --- |
| Key ID from request | Caller-asserted, unverified | Lookup selector |
| Shared secret | Trusted registry/secret manager | Computes expected HMAC |
| Algorithm | Server-side protocol/key policy | Independent of arbitrary client proposals |
| Principal ID | Credential record | Identity post-successful authentication |
| Tenant/audience/scope | Registry + policy | Restricts applicability domain |
| Key status/time validity | Registry lifecycle | ACTIVE/REVOKED/RETIRING, validity bounds |
| Signed timestamp/nonce | Request + HMAC binding | Freshness and replay defense |
| Authorization | Server resource policy | Authority to perform action |

**Knowing a key ID does not prove possession of the secret.** Key IDs are typically public or opaque identifiers, yet can reveal tenant/partner names if derived from real names; therefore logging and enumeration need policies.

### 2.1. Do Not Create a Principal Immediately When Lookup Finds a Record

Wrong:

~~~java
KeyRecord record = registry.lookup(keyId);
securityContext.setPrincipal(record.principalId()); // HMAC not verified yet!
~~~

Right order:

~~~text
validate HTTP and key ID grammar
  -> exact registry lookup
  -> validate key record/status/algorithm/audience
  -> rebuild canonical request from received HTTP bytes
  -> HMAC(expected) and compare full tag
  -> check timestamp freshness and atomic nonce admission
  -> trusted principal from key record
  -> authorize(action, resource, tenant)
~~~

Never record a nonce or issue a principal from a **request that has not passed MAC**, as attackers can spoof key IDs, pollute replay namespaces, or forge identities.

## 3. Exact-Match Lookup Contract

A clean interface:

~~~text
lookupExact(keyId) -> FOUND(exactly one record)
                   | MISSING
                   | UNAVAILABLE
~~~

**Do not** do:

~~~text
find first key by prefix
query records with LIKE
lowercase/trim/percent-decode ID before lookup
pick newest ACTIVE key for tenant when ID missing
try k1, k2, k3 secrets until one signature verifies
~~~

One key ID must pick **exactly one credential record and a deterministic secret/algorithm**. The registry needs a unique constraint on ID or equivalent guarantee. Never turn key rotation into a loop trying all secrets.

### 3.1. Key ID Grammar V1

~~~text
[A-Za-z0-9_-]{1,64}
~~~

- 1–64 ASCII characters.
- **Case-sensitive**: `Partner-A-k3` differs from `partner-a-k3`.
- Reject spaces/tabs, CR/LF, NUL, Unicode, slashes, colons, dots, percent signs.
- Never auto-`trim()`/`toLowerCase()` or apply Unicode normalization.
- No aliases, prefix matching, or fallbacks.
- Other production schemes may use another grammar, provided they publish a version and test it strictly.

### 3.2. Key ID Input Test Table

| Input | Expectation |
| --- | --- |
| `partner-a-k3` | Valid format |
| `PARTNER-A-K3` | Valid format, yet a **different ID** |
| ` partner-a-k3` | Reject |
| `partner-a-k3 ` | Reject |
| `partner.a.k3` | Reject |
| `partner/a/k3` | Reject |
| `partner%2Da-k3` | Reject; never percent-decode |
| Cyrillic homoglyph characters | Reject non-ASCII |
| CR/LF, NUL, TAB, DEL | Reject at HTTP boundary |
| Null or empty string | Reject |
| 65 characters | Reject |

HTTP **field names** are case-insensitive whereas **key ID values** under this protocol are case-sensitive. Never conflate the two rules.

### 3.3. Duplicate ID Headers

~~~http
X-Key-Id: partner-a-k2
x-key-id: partner-a-k3
~~~

These are two occurrences of the same field name. Edge HTTP parsers must **reject** rather than applying first-wins or last-wins; even when both values match, reject to prevent multiple representations of the same credential.

If key ID sits inside `Authorization`, require **exactly one Authorization field** with fixed grammar. If an application accepts both `Authorization` and `X-Key-Id`, enforce an explicit reconciliation policy—ideally choosing one authoritative source and rejecting conflicting sources.

### 3.4. Proxies Can Erase Evidence of Duplicates

`HttpServletRequest.getHeader("X-Key-Id")` typically returns only one value. `getHeaders` reads whatever the container still sees, **never recovering raw headers merged or dropped by a gateway**. Therefore duplicate tests must send raw HTTP requests to a real ingress/gateway, not just mock a Java controller.

## 4. Invariant Checklist to Prove

Key lookup is sound only when all of these properties hold together:

| Invariant | Verification test |
| --- | --- |
| Exactly one ID per request | Duplicates and case-variant header names rejected |
| Exact match | Case changes, prefixes, and suffixes never select the original record |
| One ID → one record | Duplicate rows blocked by unique constraint |
| No fallback | MISSING never tries default or tenant's newest key |
| Secret pairing | Tag computed with k2 rejected when request claims k3 |
| Server-selected algorithm | Caller asserting another algorithm never changes HMAC algorithm |
| Right audience | Orders key cannot call payments API |
| Lifecycle enforcement | REVOKED/DISABLED/PROVISIONED rejected |
| Temporal validity | `notBefore` inclusive, `notAfter` exclusive |
| RETIRING overlap | Verified only within policy-permitted window |
| Key ID bound to MAC | Swapping key ID while keeping old tag rejected |
| Principal trust | Principal taken from registry post-MAC only, never from caller role |
| Lookup outage | Request halted |
| No secret leakage | Logs/errors omit shared secrets and expected tags |
| Rotation consistency | Nodes do not keep honoring old keys out of policy |
| Replay integrity | Bad MAC never claims a nonce |
| Consistent HTTP semantics | Gateway and backend parse key ID identically |

### 4.1. Separating FOUND, MISSING, UNAVAILABLE

~~~text
FOUND(record):      exact ID exists
MISSING:            trusted lookup source confirms ID is absent
UNAVAILABLE:        cannot obtain a trustworthy result (timeout/partition/error)
INVALID_KEY_ID:     rejected by parser before lookup
~~~

A network timeout is **not** proof a key ID does not exist. Returning accurate internal outcomes aids operations, rate limiting, and incident triage. Public API responses can present generic authentication errors to curb key enumeration, yet must never swallow `UNAVAILABLE` just to inflate success rates.

### 4.2. Fail Closed When Registry and Secret Manager Fail

If the exact record exists yet the secret manager errors out, never use:

- A service-wide default secret.
- A cached old secret past its validity age if policy forbids it.
- The principal's newest secret.
- An empty key or a key derived from the key ID string.
- Another algorithm to "try for compatibility."

All of those break key ID binding and revocation guarantees. For sensitive APIs, lacking a trusted key record/secret means **unable to verify the request**, so reject.

### 4.3. Error Messages and Key-Existence Oracles

Responses should avoid leaking internals:

~~~text
Do NOT return to callers:
"Key partner-a-k3 exists but signature mismatched"
"Key partner-a-k3 expired at 08:13:02"
"Expected MAC bytes 0..7: ..."
"Trying fallback key k2"
~~~

A system can return a generic HTTP authentication failure, and per contract an appropriate temporary failure when internal dependencies are down. Internal metrics still need `AUTH_KEY_LOOKUP_MISSING`, `AUTH_KEY_REVOKED`, and `AUTH_KEY_LOOKUP_UNAVAILABLE`, with sensitive data **redacted**.

**Timing:** MISSING can reject fast while FOUND spends time on secret lookup and HMAC; that can become a **key-existence timing oracle**. `MessageDigest.isEqual` only curbs leaks during tag comparison, never making full key lookup constant-time. Assess threat model, probe volume, rate limits, key ID entropy, response policy, and controlled benchmarks—never assume a small-sample benchmark proves zero leak.

## 5. Key Lifecycle and Validity Intervals

A credential record may carry:

~~~text
keyId        = partner-a-k3
status       = ACTIVE / RETIRING / DISABLED / REVOKED
notBefore    = 2026-01-01T00:00:00Z
notAfter     = 2027-01-01T00:00:00Z
verifyUntil  = optional overlap cutoff for RETIRING
audience     = orders-api
algorithm    = HmacSHA256
secretRef    = secrets/partner-a-k3
principal    = partner-a-service
tenant       = tenant-A
~~~

### 5.1. Illustrative Status Policy

| Status | Verifiable? | Notes |
| --- | --- | --- |
| PROVISIONED | No | Key not yet activated |
| ACTIVE | Yes if audience/algorithm/time valid | Signature and anti-replay still mandatory |
| RETIRING | Yes only within policy-permitted overlap | Clients discouraged from signing new requests |
| REVOKED | No | Emergency or end of lifecycle |
| DISABLED | No | Temporarily suspended credential |

Never rely solely on the status string. An ACTIVE key past `notAfter` still fails; a RETIRING key past `verifyUntil` also fails.

### 5.2. Explicit Time Contract

\[
\text{validAt}(t) \iff \text{notBefore} \le t < \text{notAfter}
\]

- `notBefore` **inclusive**.
- `notAfter` **exclusive**.
- Use `Instant` and UTC; never local timezones.
- Reject empty or inverted intervals: `notAfter <= notBefore`.
- Also check `verifyUntil` for RETIRING.
- Never use client-signed timestamps by default to "rewind" key status into the past. Key policy is normally checked at **server admission time**, even if the client signed before revocation.

### 5.3. Key Rotation k2 → k3

~~~text
k2 -> secret-v2, RETIRING until time T
k3 -> secret-v3, ACTIVE from time T0
~~~

Key tests:

| Key ID on request | Secret producing tag | Expectation |
| --- | --- | --- |
| k2 | secret-v2 | Passes during overlap |
| k3 | secret-v3 | Passes when ACTIVE |
| k2 | secret-v3 | Reject |
| k3 | secret-v2 | Reject |
| Non-existent k9 | secret-v2 | Reject |
| REVOKED k2 | secret-v2 | Reject even with cryptographically valid tag |
| k3 before notBefore | secret-v3 | Reject |
| k2 after verifyUntil | secret-v2 | Reject |

**Never** try `secret-v2` after a request claims `k3`. If key ID were merely a label on a shared principal while secrets were looped over, enforcing revocation/rotation accurately becomes impossible and audits cannot tell "which key the request actually used."

### 5.4. Never Reuse an ID for a New Secret

A safe policy is **creating a new key ID for every key rotation**. Overwriting a secret behind an existing ID while caches still hold the old secret causes verifier nodes to diverge. If re-keying the same ID is strictly unavoidable, design an explicit protocol/version policy and tested atomic lifecycle transitions; otherwise avoid ID aliasing.

## 6. Testing That Key ID Is Signed in the Canonical Request

An illustrative canonical request:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders/42
dryRun=false
audience:orders-api
content-type:application/json
key-id:partner-a-k3
timestamp:1800000030
nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<actual-hex-digest-of-raw-body>
~~~

Client computes:

~~~text
canonicalBytes = UTF8(canonicalRequest)
signature = Base64URL_NoPadding(HMAC-SHA256(secretForK3, canonicalBytes))
~~~

The verifier **never trusts** a caller-provided canonical string; it reconstructs it from method, path/query, validated signed headers, raw body digest, and trusted HTTP-boundary metadata.

### 6.1. Metamorphic ID-Swapping Test

1. Build a valid request with key ID k3 and `secret-v3`.
2. Ensure key ID appears inside the canonical bytes.
3. Change request key ID to k2 while **keeping the exact tag**.
4. Verifier looks up exact k2 and computes expected HMAC using k2 and canonical ID k2.
5. Outcome **must reject**.

This test must fail if anyone "optimizes" the verifier by dropping key ID from the canonical request or trying all principal keys until a tag matches.

### 6.2. When Key ID Resides in `Authorization`

If a protocol uses:

~~~http
Authorization: HMAC-V1 k3.1800000030.6bfb21974a08417199273b09ca49a3ec.<signature>
~~~

the parser must extract **exactly one key ID**, validate its grammar, and bind that key ID inside canonical bytes. **Never** sign the full `Authorization` field containing the output tag into the input that generates the tag (circular dependency). Likewise, timestamp and nonce must be signed.

### 6.3. Algorithm and Audience Must Also Be Trusted Bindings

- Algorithm comes from the server-side key record/protocol version; never trust `X-Algorithm: none`.
- Audience sits in the canonical marker/signed metadata and is checked against route/key record.
- Never allow a secret to be reused across services lacking signed audience.
- If clients may select a list of signed headers, enforce **mandatory signed fields** server-side and reject downgrades.

### 6.4. Consistent Raw HTTP Identity Across Gateways

A proxy might strip path prefixes, translate HTTP/1.1↔HTTP/2, normalize URIs, or merge headers. If signer, verifier, and handler see different representations, a valid HMAC could protect semantics different from what the handler executes. E2E tests must validate the **signing boundary** and exact method/path/query/header/body parity between verifier and router.

## 7. Testing Negative Caching and Key Metadata Caches

Lookups are often cached to reduce DB/secret-manager latency. Caching is a performance optimization that can alter **security decisions** without explicit TTL and invalidation policies.

### 7.1. Cache Hits and Misses

Verify:

1. First uncached lookup for k3 → registry returns record k3.
2. Second cached lookup for k3 → returns **the exact same identity/status/algorithm/secret version** per policy.
3. Cache miss → fetches **one** exact record, never a tenant wildcard.
4. Never serve stale records when policy requires fresh status verification.
5. Never allow cache key collisions from normalizing or truncating key IDs.

### 7.2. Negative Caching

Caching `MISSING` reduces enumeration load, yet when key k4 is **newly provisioned**, a stale negative entry can reject valid requests:

~~~text
T1: lookup(k4) -> MISSING, cache negative
T2: create and activate k4 in registry
T3: verifier sees cached MISSING -> rejects until expiry/invalidation
~~~

This is primarily an **availability/consistency bug**, not directly unauthorized acceptance. Still, test bootstrap/rotation propagation and cache invalidation.

### 7.3. Stale ACTIVE Post-Revocation Is a Security Bug

~~~text
T1: node A caches k2 ACTIVE + secret-v2
T2: central registry REVOKES k2
T3: node A still sees cached ACTIVE
T4: attacker with stolen secret-v2 signs request
T5: node A accepts despite revocation
~~~

This is far more severe than stale negative caches: it admits disallowed credentials. Designs must declare a **maximum revocation propagation delay** and whether emergency revocations require immediate invalidation or fail-closed checks. No cache TTL alone guarantees "instant revocation" without a matching consistency/invalidation mechanism.

### 7.4. Key Caches and Clock Drift

Keys carry UTC `notAfter` bounds while nodes experience clock drift. A slow node can consider a key still valid after a fast node rejects it. Synchronize clocks, monitor offsets, test time boundaries, and define clear policies when skew exceeds thresholds.

### 7.5. Single-Flight and Concurrent Reloads

Many threads looking up k3 simultaneously upon cache expiry can trigger a thundering herd against the registry. Single-flight/request coalescing is a sensible optimization, provided tests verify:

- Every caller receives the **exact same** result/policy.
- Exceptions/timeouts never turn into fake FOUND results.
- Cache entries never carry a secret reference swapped from another credential.
- Concurrent refresh and revocation never let a stale load overwrite newer metadata.
- Secrets never leak into logs, metrics, or exception stack traces.

## 8. Distinguishing Authentication from Authorization

Key lookup returns a record with `principalId=partner-a-service`, `tenant=tenant-A`. After HMAC and replay pass, the server establishes that authenticated principal.

Yet if the request targets:

~~~http
DELETE /v1/tenants/tenant-B/orders/42 HTTP/1.1
X-Key-Id: partner-a-k3
X-Timestamp: 1800000030
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <valid-tag-with-k3-secret>
~~~

key lookup may return **FOUND**, MAC passes, timestamp is fresh, and nonce is new—yet **authorization must deny** because principal A lacks rights on tenant B.

Never treat caller-asserted `X-Tenant-Id` or `X-Role` as permission sources; HMAC-signing a request does not mean the server grants authority to fulfill the request's claim.

## 9. Java 17: Testable Credential Model and Registry

The following examples focus on the **key lookup contract**. In real systems, credential metadata and secrets often reside in separate stores, with secrets inside a KMS/HSM. For learning and unit tests, we use an immutable-ish credential record holding a copy of test secret bytes, using test secrets only.

### 9.1. `KeyStatus` and `KeyRecord`

~~~java
public enum KeyStatus {
    PROVISIONED, ACTIVE, RETIRING, DISABLED, REVOKED
}
~~~

~~~java
import java.time.Instant;
import java.util.Objects;

public record KeyRecord(
        String keyId,
        String principalId,
        String tenantId,
        String audience,
        String algorithm,
        KeyStatus status,
        Instant notBefore,
        Instant notAfter,
        Instant verifyUntil,
        byte[] secret) {

    public KeyRecord {
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(principalId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(audience);
        Objects.requireNonNull(algorithm);
        Objects.requireNonNull(status);
        Objects.requireNonNull(notBefore);
        Objects.requireNonNull(notAfter);
        Objects.requireNonNull(secret);

        if (!notBefore.isBefore(notAfter) || secret.length == 0) {
            throw new IllegalArgumentException("Invalid record");
        }

        // Prevent callers from mutating the secret array after creation.
        secret = secret.clone();
    }

    @Override
    public byte[] secret() {
        // Prevent callers from mutating the record's internal secret.
        return secret.clone();
    }
}
~~~

**Limitation:** a `record` holding secrets on the heap is fine for unit tests; production should minimize secret lifetimes, enforce access controls, and zeroize where feasible. Never invoke the auto-generated `toString()` of a secret-bearing record in logs; even though `byte[]` usually prints as an identity reference, never rely on that as a security boundary. Proactively redact metadata and sensitive data.

### 9.2. Registry Interface Separating `MISSING` and `UNAVAILABLE`

~~~java
import java.util.Optional;

public interface CredentialRegistry {
    /**
     * Exact lookup by one validated key ID.
     * Empty = a trustworthy lookup established that ID is absent.
     * Exception = registry cannot give a trustworthy result.
     */
    Optional<KeyRecord> findExact(String keyId)
            throws KeyLookupUnavailableException;
}
~~~

~~~java
public final class KeyLookupUnavailableException
        extends RuntimeException {

    public KeyLookupUnavailableException(String message) {
        super(message);
    }
}
~~~

Never return `Optional.empty()` to signal a timeout or partition. Controllers can map both failures to external responses per policy, yet their root causes and retry behaviors differ.

### 9.3. Strict Key ID Validation

~~~java
import java.util.regex.Pattern;

public final class KeyIdV1 {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private KeyIdV1() {}

    public static String validateExact(String raw) {
        if (raw == null || !ID.matcher(raw).matches()) {
            throw new IllegalArgumentException("Invalid key ID");
        }

        // Never normalize, trim, lowercase, or percent-decode.
        return raw;
    }
}
~~~

Java's `Pattern` requires `matches()`, never `find()`, to reject a valid string carrying a malicious suffix.

### 9.4. Key Validity and Audience Policy

~~~java
import java.time.Instant;
import java.util.Objects;

public final class KeyPolicyV1 {
    private KeyPolicyV1() {}

    public static boolean canVerify(
            KeyRecord key, String expectedAudience, Instant now) {

        Objects.requireNonNull(key);
        Objects.requireNonNull(expectedAudience);
        Objects.requireNonNull(now);

        if (!key.audience().equals(expectedAudience)
                || !"HmacSHA256".equals(key.algorithm())
                || now.isBefore(key.notBefore())
                || !now.isBefore(key.notAfter())) {
            return false;
        }

        return switch (key.status()) {
            case ACTIVE -> true;
            case RETIRING -> key.verifyUntil() != null
                    && now.isBefore(key.verifyUntil());
            case PROVISIONED, DISABLED, REVOKED -> false;
        };
    }
}
~~~

**What tests must catch:** an implementation checking only `status == ACTIVE` while forgetting `notAfter` will accept expired keys. One accepting `RETIRING` even when `verifyUntil == null` opens an unbounded overlap.

### 9.5. In-Memory Fake Registry, Strictly for Tests

~~~java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public final class FakeRegistry implements CredentialRegistry {
    private final Map<String, KeyRecord> records =
            new ConcurrentHashMap<>();
    private final AtomicInteger calls = new AtomicInteger();
    private volatile boolean unavailable;

    public void put(KeyRecord record) {
        records.put(record.keyId(), record);
    }

    public void remove(String id) {
        records.remove(id);
    }

    public void setUnavailable(boolean value) {
        unavailable = value;
    }

    public int calls() {
        return calls.get();
    }

    @Override
    public Optional<KeyRecord> findExact(String id) {
        calls.incrementAndGet();

        if (unavailable) {
            throw new KeyLookupUnavailableException(
                    "Registry unavailable");
        }
        return Optional.ofNullable(records.get(id));
    }
}
~~~

This fake intentionally does not auto-normalize key IDs. It **does not** prove cache consistency, KMS permissions, DB isolation, or multi-node behavior; those require dedicated integration and failure tests.

## 10. Java 17: Verifying HMAC Against the Exact Looked-Up Record

We want to distinguish:

- `INVALID_ID`: malformed ID, never queries registry.
- `UNKNOWN_KEY`: exact ID has no record.
- `KEY_NOT_ALLOWED`: record disallowed by policy/time/audience.
- `LOOKUP_UNAVAILABLE`: registry/KMS cannot return a trustworthy result.
- `MAC_MISMATCH`: HMAC under the exact record disagrees.
- `MAC_VALID`: tag matches expected canonical bytes **yet replay protection and authorization are not yet complete**.

### 10.1. Result Type That Grants No Permissions by Itself

~~~java
public enum VerifyOutcome {
    INVALID_ID,
    UNKNOWN_KEY,
    KEY_NOT_ALLOWED,
    LOOKUP_UNAVAILABLE,
    MAC_MISMATCH,
    MAC_VALID
}
~~~

**Never** return `principalId` in responses on `MAC_MISMATCH`, even though lookup located a record. Principal is established only after MAC passes and freshness/replay gates succeed.

### 10.2. Java 17 Verifier Helper

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class KeyLookupVerifierV1 {
    private final CredentialRegistry registry;
    private final Clock clock;

    public KeyLookupVerifierV1(
            CredentialRegistry registry, Clock clock) {
        this.registry = registry;
        this.clock = clock;
    }

    /**
     * PRECONDITION:
     * - trustedCanonicalBytes is reconstructed by the HTTP adapter/verifier.
     * - key ID is metadata covered inside canonical bytes.
     * - presentedTag was strictly Base64URL-decoded to full 32 bytes.
     * - no duplicated/ambiguous signed headers exist.
     *
     * This helper evaluates LOOKUP + HMAC only, without nonce/authz checks.
     */
    public VerifyOutcome verifyMac(
            String rawKeyId,
            byte[] trustedCanonicalBytes,
            byte[] presentedTag) {

        final String keyId;
        try {
            keyId = KeyIdV1.validateExact(rawKeyId);
        } catch (IllegalArgumentException badId) {
            return VerifyOutcome.INVALID_ID;
        }

        if (trustedCanonicalBytes == null
                || presentedTag == null
                || presentedTag.length != 32) {
            return VerifyOutcome.MAC_MISMATCH;
        }

        final Optional<KeyRecord> found;
        try {
            found = registry.findExact(keyId);
        } catch (KeyLookupUnavailableException unavailable) {
            return VerifyOutcome.LOOKUP_UNAVAILABLE;
        }

        if (found.isEmpty()) {
            return VerifyOutcome.UNKNOWN_KEY;
        }

        KeyRecord record = found.get();
        if (!record.keyId().equals(keyId)
                || !KeyPolicyV1.canVerify(
                        record, "orders-api", clock.instant())) {
            return VerifyOutcome.KEY_NOT_ALLOWED;
        }

        byte[] expected;
        try {
            Mac mac = Mac.getInstance(record.algorithm());
            mac.init(new SecretKeySpec(
                    record.secret(), record.algorithm()));
            expected = mac.doFinal(trustedCanonicalBytes);
        } catch (GeneralSecurityException cryptoFailure) {
            // Never accept a request when cryptography fails.
            return VerifyOutcome.LOOKUP_UNAVAILABLE;
        }

        return MessageDigest.isEqual(expected, presentedTag)
                ? VerifyOutcome.MAC_VALID
                : VerifyOutcome.MAC_MISMATCH;
    }
}
~~~

**Example boundary:** the method takes `trustedCanonicalBytes` as a **precondition**. In production, never accept a client-supplied canonical string as "trusted." The HTTP adapter must construct canonical bytes containing the **actually received key ID** and method/path/query/headers/body per contract. You can replace raw `byte[]` with a value type constructible only by a trusted canonicalizer to enforce this architecturally.

### 10.3. Never Compare String Signatures or MAC Prefixes

~~~java
// Do NOT use these comparisons for HMAC tags:
expectedHex.startsWith(presentedHex);
expectedHex.equals(presentedHex);
java.util.Arrays.equals(expectedTag, suppliedTag);
~~~

Decode the signature to 32 bytes and use `MessageDigest.isEqual`. Fast/slow key lookups do not automatically become constant-time, yet the comparator itself must never exit early based on the number of matching bytes.

### 10.4. Classify Crypto Failures More Explicitly in Production

In the helper, crypto exceptions map to a non-accepting outcome to demonstrate fail-closed behavior. Production should distinguish **`CRYPTO_UNAVAILABLE`/`CONFIG_ERROR`**, emit security telemetry, and handle exceptions explicitly; never let callers alter the algorithm, and never silently fall back to legacy algorithms.

### 10.5. Real Key Record and Secret Manager Layers Can Skew in Time

If the registry returns ACTIVE metadata while the secret manager returns a rotated/revoked secret, resolve a consistent protocol version/secret reference tied to the record. Never fetch "latest secret for principal" independently of the key ID. Tests must pair **ID, status, version, `secretRef`, and secret bytes** accurately.

## 11. Connecting to Freshness, Replay, and Principal

A request yielding `MAC_VALID` is still not ready for business processing:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Strict header parsing and key ID grammar]
    B --> C[Exact key registry lookup]
    C --> D[Key status, audience, algorithm, validity]
    D --> E[Server canonical bytes + expected HMAC]
    E --> F{Full MAC matches?}
    F -- No --> X[Reject authentication]
    F -- Yes --> G{Signed timestamp fresh?}
    G -- No --> X
    G -- Yes --> H[Atomic claim signed nonce]
    H --> I{Nonce new and store reliable?}
    I -- No --> X
    I -- Yes --> J[Principal from trusted key record]
    J --> K{Authorized action/resource/tenant?}
    K -- No --> Y[Reject authorization]
    K -- Yes --> L[Business handler with idempotency]
~~~

### 11.1. TTL Must Cover the Entire Freshness Window

Let `A` be max past age, `F` be future skew, and `M` be operational/clock margin. A conservative nonce TTL:

\[
\text{nonceTtl} \ge A + F + M
\]

For example, `A=300` seconds, `F=30` seconds, `M=30` seconds → 360 seconds. If a nonce is retained for only 300 seconds from first receipt while its signed timestamp sits near the future edge, the replay entry can expire before the request goes stale.

### 11.2. Claim Nonces Post-MAC

Once `verifyMac` returns `MAC_VALID`, the verifier validates the timestamp and claims the nonce using a shared atomic insert-if-absent store. If key lookup fails or HMAC mismatches, **never write the nonce** to the replay store. If registry or nonce store is unavailable, fail closed per security policy.

### 11.3. Never Mix Authentication with Authorization

After MAC/freshness/replay, the principal from record `partner-a-service` can be authenticated. Authorization must still verify whether that principal may modify the order/tenant in the URI. A client-asserted `X-Role: admin` is never proof the server granted that role, even if HMAC-signed.

## 12. JUnit 5: Testing Exact Lookup and Key-Secret Pairing

The following tests use Java 17, JUnit Jupiter, `FakeRegistry`, `KeyRecord`, and `KeyLookupVerifierV1` from the previous section. Place each `public class/record` in its matching Java file if running as a real project. This is an **educational test suite**, not code compiled/QA'd in STEP 4.

### 12.1. Test Data and HMAC Fixtures

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

public class KeyLookupVerifierV1Test {
    private static final Instant NOW =
            Instant.parse("2026-06-15T12:00:00Z");

    private static final Clock CLOCK =
            Clock.fixed(NOW, ZoneOffset.UTC);

    private static final byte[] SECRET_K2 =
            "test-only-secret-for-key-two".getBytes(
                    StandardCharsets.US_ASCII);

    private static final byte[] SECRET_K3 =
            "test-only-secret-for-key-three".getBytes(
                    StandardCharsets.US_ASCII);

    private FakeRegistry registry;
    private KeyLookupVerifierV1 verifier;

    @BeforeEach
    void setup() {
        registry = new FakeRegistry();
        verifier = new KeyLookupVerifierV1(registry, CLOCK);

        registry.put(record("partner-a-k2",
                SECRET_K2, KeyStatus.RETIRING));
        registry.put(record("partner-a-k3",
                SECRET_K3, KeyStatus.ACTIVE));
    }

    private static KeyRecord record(
            String id, byte[] secret, KeyStatus status) {
        return new KeyRecord(
                id,
                "partner-a-service",
                "tenant-A",
                "orders-api",
                "HmacSHA256",
                status,
                NOW.minusSeconds(86_400),
                NOW.plusSeconds(86_400),
                NOW.plusSeconds(3_600),
                secret);
    }

    private static byte[] canonical(String id) {
        // Test fixture created by simulated server-side builder.
        // Key ID MUST be included in signed bytes.
        String message = String.join("\n",
                "HMAC-REQUEST-V1",
                "POST",
                "/v1/orders/42",
                "",
                "audience:orders-api",
                "content-type:application/json",
                "key-id:" + id,
                "timestamp:1800000030",
                "nonce:6bfb21974a08417199273b09ca49a3ec",
                "body-sha256:"
                    + "3a6eb0790f39ac87c94f3856b2dd2c5d"
                    + "110e6811602261a9a923d3bb23adc8b7");
        return message.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] sign(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    @Test
    void exactIdAndMatchingSecretPass() throws Exception {
        byte[] message = canonical("partner-a-k3");
        byte[] tag = sign(SECRET_K3, message);

        assertEquals(VerifyOutcome.MAC_VALID,
                verifier.verifyMac("partner-a-k3", message, tag));
    }

    @Test
    void samePrincipalDoesNotAllowWrongSecret() throws Exception {
        byte[] message = canonical("partner-a-k3");
        byte[] tagSignedWithK2 = sign(SECRET_K2, message);

        assertEquals(VerifyOutcome.MAC_MISMATCH,
                verifier.verifyMac(
                        "partner-a-k3", message, tagSignedWithK2));
    }

    @Test
    void unknownIdDoesNotFallBackToK2() throws Exception {
        byte[] message = canonical("partner-a-k9");
        byte[] tagSignedWithK2 = sign(SECRET_K2, message);

        assertEquals(VerifyOutcome.UNKNOWN_KEY,
                verifier.verifyMac(
                        "partner-a-k9", message, tagSignedWithK2));
    }

    @Test
    void changingKeyIdWithoutResigningFails() throws Exception {
        byte[] canonicalK3 = canonical("partner-a-k3");
        byte[] oldTag = sign(SECRET_K3, canonicalK3);

        // Simulates server constructing bytes for the altered key ID.
        byte[] canonicalK2 = canonical("partner-a-k2");

        assertEquals(VerifyOutcome.MAC_MISMATCH,
                verifier.verifyMac(
                        "partner-a-k2", canonicalK2, oldTag));
    }

    @Test
    void caseVariantIsDifferentCredential() throws Exception {
        byte[] bytes = canonical("PARTNER-A-K3");
        byte[] tag = sign(SECRET_K3, bytes);

        assertEquals(VerifyOutcome.UNKNOWN_KEY,
                verifier.verifyMac("PARTNER-A-K3", bytes, tag));
    }

    @Test
    void invalidIdIsRejectedBeforeLookup() {
        byte[] any = canonical("partner-a-k3");
        byte[] tag = new byte[32];
        int before = registry.calls();

        assertEquals(VerifyOutcome.INVALID_ID,
                verifier.verifyMac(" partner-a-k3", any, tag));
        assertEquals(before, registry.calls());
    }

    @Test
    void registryOutageIsNotMissingKey() throws Exception {
        registry.setUnavailable(true);
        byte[] bytes = canonical("partner-a-k3");
        byte[] tag = sign(SECRET_K3, bytes);

        assertEquals(VerifyOutcome.LOOKUP_UNAVAILABLE,
                verifier.verifyMac("partner-a-k3", bytes, tag));
    }
}
~~~

**Significance:** `samePrincipalDoesNotAllowWrongSecret` proves more than that distinct secrets yield different tags; it guards the invariant "lookup k3 → use only secret k3," even when k2 and k3 share the same principal. `invalidIdIsRejectedBeforeLookup` proves malformed inputs trigger zero registry queries.

### 12.2. Note on Canonical Fixtures

`canonical(id)` in the test creates a fixed string containing the key ID. It is **not a complete canonical-request library**. Production must build canonical bytes from the parser/gateway-validated HTTP request, including method/path/query, signed headers, raw body digest, and metadata per contract. Separate tests must verify there is no gap between signed bytes and what the request handler executes.

### 12.3. Why Does the Unknown-Key Test Sign with Secret `k2`?

We want to catch a broken implementation like:

~~~text
lookup k9 -> missing
fallback to tenant's active key k2
HMAC(secret-k2, message-of-k9) -> match
accept
~~~

By crafting a tag **deliberately valid under the fallback secret**, the test proves the system still returns `UNKNOWN_KEY`. If the test only used a random invalid tag, a buggy fallback implementation whose tag mismatched anyway would pass silently without exposing the flaw.

## 13. JUnit 5: Verifying Key Lifecycle and Time Boundaries

The following tests target `KeyPolicyV1.canVerify`, isolating policy checks from HMAC to make the logic crystal clear:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import org.junit.jupiter.api.Test;

public class KeyPolicyV1Test {
    private static final Instant START =
            Instant.parse("2026-06-01T00:00:00Z");

    private static final Instant END =
            Instant.parse("2026-07-01T00:00:00Z");

    private static final byte[] TEST_SECRET =
            "test-secret".getBytes(StandardCharsets.US_ASCII);

    private static KeyRecord record(
            KeyStatus status, Instant retirementCutoff) {
        return new KeyRecord(
                "k3",
                "principal-A",
                "tenant-A",
                "orders-api",
                "HmacSHA256",
                status,
                START,
                END,
                retirementCutoff,
                TEST_SECRET);
    }

    @Test
    void startIsInclusiveAndEndIsExclusive() {
        KeyRecord active = record(KeyStatus.ACTIVE, null);

        assertFalse(KeyPolicyV1.canVerify(active,
                "orders-api", START.minusNanos(1)));
        assertTrue(KeyPolicyV1.canVerify(active,
                "orders-api", START));
        assertTrue(KeyPolicyV1.canVerify(active,
                "orders-api", END.minusNanos(1)));
        assertFalse(KeyPolicyV1.canVerify(active,
                "orders-api", END));
    }

    @Test
    void revokedDisabledProvisionedCannotVerify() {
        Instant now = START.plusSeconds(60);

        for (KeyStatus status : new KeyStatus[] {
                KeyStatus.REVOKED,
                KeyStatus.DISABLED,
                KeyStatus.PROVISIONED }) {
            assertFalse(KeyPolicyV1.canVerify(
                    record(status, null), "orders-api", now));
        }
    }

    @Test
    void retiringNeedsExplicitCutoff() {
        Instant cutoff = START.plusSeconds(900);
        KeyRecord retiring = record(KeyStatus.RETIRING, cutoff);

        assertTrue(KeyPolicyV1.canVerify(
                retiring, "orders-api", cutoff.minusNanos(1)));
        assertFalse(KeyPolicyV1.canVerify(
                retiring, "orders-api", cutoff));

        assertFalse(KeyPolicyV1.canVerify(
                record(KeyStatus.RETIRING, null),
                "orders-api", START.plusSeconds(1)));
    }

    @Test
    void wrongAudienceIsNotAuthorizedToVerify() {
        assertFalse(KeyPolicyV1.canVerify(
                record(KeyStatus.ACTIVE, null),
                "payments-api",
                START.plusSeconds(1)));
    }

    @Test
    void wrongAlgorithmRejectsEvenWithActiveStatus() {
        KeyRecord weak = new KeyRecord(
                "k3", "principal-A", "tenant-A",
                "orders-api", "HmacSHA1",
                KeyStatus.ACTIVE, START, END, null, TEST_SECRET);

        assertFalse(KeyPolicyV1.canVerify(
                weak, "orders-api", START.plusSeconds(1)));
    }

    @Test
    void invalidTimeIntervalIsRejectedWhenLoadingRecord() {
        assertThrows(IllegalArgumentException.class,
                () -> new KeyRecord(
                        "k3", "principal-A", "tenant-A",
                        "orders-api", "HmacSHA256",
                        KeyStatus.ACTIVE, END, START,
                        null, TEST_SECRET));
    }
}
~~~

### 13.1. Additional Cases to Cover

Beyond the tests above, verify:

- `verifyUntil` sits **after** `notAfter`: the key must still expire at `notAfter`.
- Transition ACTIVE → REVOKED while a request is awaiting secret lookup.
- Lookup status changes between check time and admission time.
- Key record metadata updated in cache while old secret lingers.
- `secretRef` for k3 mistakenly points to `secret-v2`.
- Wrong algorithm metadata version even when `keyId` matches.
- Clock skew across two nodes and boundary timestamps.
- RETIRING k2 allowed up to cutoff; past cutoff every node rejects.

### 13.2. Boundary Tests vs. HMAC Tests

In `KeyPolicyV1Test`, no HMAC is computed because we are testing the **policy path**. Integration tests must still prove that even with a valid tag computed from a revoked key's secret, the request **is rejected**. Testing only the policy helper misses middleware that forgets to invoke it.

## 14. Property-Based and Mutation Tests

Examples of valuable properties:

1. For any valid V1 key ID, `validateExact(id)` returns the exact **same string** without normalization.
2. For any key ID containing at least one character outside the grammar, the validator rejects.
3. Appending a suffix or prefix to a valid ID never matches the original ID.
4. Flipping the case of one alphabetic character produces a distinct ID that never hits the original record.
5. For any two distinct secrets k2/k3 chosen from test fixtures, a tag computed under one secret is never accepted under the other ID (barring theoretical collisions not expected in test inputs).
6. Mutating method/path/query/header/body in the signed canonical input changes the tag or violates the contract.
7. Swapping key ID while keeping the old tag fails.
8. A `MISSING` key ID fails **even when** the tag was computed with another existing secret in the registry.
9. A `REVOKED`/`EXPIRED` key never passes verification even with a valid tag.
10. Registry exceptions never turn into a default `FOUND` key.

### 14.1. Mutation Tests Catch Dangerous Code Changes

Imagine a refactor accidentally deleting the check:

~~~java
if (!record.keyId().equals(keyId)) {
    return KEY_NOT_ALLOWED;
}
~~~

A buggy fake registry returning **record k2 for lookup k3** must be rejected by tests. If tests only use a faithful map lookup, that mapping-integrity guard goes untested.

Similarly, if someone replaces:

~~~text
registry.findExact(k3)
~~~

with:

~~~text
registry.findLatestActiveForTenant(A)
~~~

the `samePrincipalDoesNotAllowWrongSecret`, `unknownIdDoesNotFallBackToK2`, and cross-rotation tests must fail.

### 14.2. Never Verify HMAC Using the Same Production Logic Under Test

Unit tests computing tags with `Mac.getInstance("HmacSHA256")` create inputs for the verifier, yet can miss bugs if a shared buggy canonicalizer is used by both signer and verifier tests. Include **known-answer test vectors** for the HMAC primitive (e.g., RFC 4231) and **independent canonical examples** validated against test fixtures and the versioned protocol.

Never hardcode real secrets or production key IDs in tests.

## 15. Integration Testing: Registry, Secret Manager, and Gateway

Unit tests against `FakeRegistry` prove semantics of a small component, not correctness of the full request pipeline. Add integration tests at boundaries where HTTP payloads or key states can shift.

### 15.1. Flow from HTTP Edge to Principal

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / HTTP parser
    participant V as HMAC verifier
    participant R as Key registry
    participant S as Secret manager
    participant N as Replay store
    participant A as Application

    C->>G: Signed request + key ID
    G->>V: Validated HTTP under signing contract
    V->>R: findExact(key ID)
    R-->>V: Record / Missing / Unavailable
    V->>S: resolve exact secret reference
    S-->>V: Trusted secret or failure
    V->>V: Canonical bytes + expected HMAC + compare
    V->>N: Atomic nonce admission after valid MAC
    N-->>V: New / Replay / Unavailable
    V->>A: Trusted principal and policy context
    A->>A: Authorize action/resource/tenant
~~~

Production may fetch a record holding secret bytes or invoke KMS/HSM HMAC directly. Either way, invariants stay identical: **key ID selects one exact version/secret**, status/audience/algorithm are enforced, and uncertain failures never create an authenticated principal.

### 15.2. Topologies to Test

| Topology | Key checks |
| --- | --- |
| Gateway verify + lookup | Gateway strips client-asserted identity headers, selects exact key ID |
| Backend verify + lookup | Proxy preserves exact signed semantics and key ID |
| Both gateway/backend verify | Both layers pick the same ID/version; no accidental double nonce claiming |
| Multi-node registry cache | Bounded rotation/revocation propagation |
| Multi-region registry | Regions never pick conflicting secrets/policies for the same ID outside guarantees |
| Endpoint supporting Basic/Bearer/HMAC | No out-of-policy fallback across schemes on HMAC endpoints |
| HTTP/1.1 and HTTP/2 | Consistent duplicate handling and case-insensitive header names |
| Reverse proxy path rewrite | Explicit signing boundary and canonical request alignment |

### 15.3. Duplicate Headers at Ingress

~~~http
X-Key-Id: partner-a-k2
x-key-id: partner-a-k3
~~~

Edge parsers must reject before selecting a secret. Once a proxy drops or merges two occurrences, Java backends cannot recover the raw request. Therefore send malformed raw HTTP requests into the **real ingress**, not just `MockHttpServletRequest`.

### 15.4. Spoofed Gateway Identity

If the gateway passes `X-Authenticated-Client` to the backend without stripping inbound headers of the same name from the Internet, the backend can grant false identities.

Tests ensure:

1. Client-supplied identity/proxy headers are stripped or rejected.
2. Gateway attaches the trusted principal only after key policy, HMAC, and replay checks pass.
3. Internal hops are protected (e.g., mTLS or integrity-protected assertions).
4. Backend blocks direct access bypassing the trust boundary.
5. Backend authorization never trusts caller `X-Role` or `X-Tenant-Id` as permissions.

## 16. Cache Invalidation, Propagation, and Concurrency

### 16.1. Revocation Propagation Across Nodes

~~~text
Node A caches k2 ACTIVE and secret-v2
Node B caches k2 ACTIVE and secret-v2
Central registry revokes k2 at T
Node A receives invalidation
Node B misses invalidation and keeps ACTIVE
Attacker with stolen secret-v2 signs request through B
~~~

Tests:

- Revoke k2 in the registry.
- Send requests signed with k2/`secret-v2` to every node.
- Evaluate against the system's **revocation consistency guarantee**.
- If immediate revocation is mandated, nodes uncertain of fresh state must fail closed or query a consistent authority.
- If a propagation deadline exists, test the exact deadline and alerting metrics.
- Never stop at "DB record is REVOKED"; assert the behavior of **actual verifier nodes**.

### 16.2. Cache Race: Stale Refresh Overwriting Newer Record

~~~text
T1: Thread A starts loading old k2 ACTIVE record
T2: Registry changes k2 to REVOKED
T3: Thread B installs REVOKED record in cache
T4: Thread A completes late and overwrites cache with ACTIVE
~~~

A non-version-aware cache can **resurrect a revoked credential**. Mitigations include monotonic record revisions, fencing stale cache loads, and invalidation protocols. Tests should use barriers/latches to drive deterministic interleavings rather than relying on lucky timing.

### 16.3. Burst on the Same Key ID

When 100 threads look up k3 concurrently on a cache miss:

- With single-flight, bound the number of registry fetches.
- All callers receive the exact same record version/status.
- Registry timeouts never become fake FOUND/default secrets.
- Exceptions are never cached permanently.
- Concurrent revocations and refreshes never allow stale ACTIVE to overwrite newer state.

Single-flight is a performance optimization; **correctness and policy consistency are security requirements**.

### 16.4. Negative Cache and Newly Provisioned Keys

~~~text
T1: lookup k4 -> MISSING; cache negative
T2: registry creates and activates k4
T3: client signs valid request with k4
T4: stale negative cache still rejects until invalidation/TTL
~~~

Usually an availability/rollout bug; test provisioning SLAs, negative TTLs, and invalidations. Never reuse the same key ID for another secret just to "bypass" a negative cache.

### 16.5. Secret Manager Outage

Record k3 is FOUND yet fetching the secret via `secretRef` fails:

- Never treat any tag as authenticated.
- Never use an out-of-policy old secret or k2's secret.
- Never expose `secretRef`/internal paths in public responses.
- Emit redacted `AUTH_SECRET_UNAVAILABLE` metric.
- Enforce bounded retries/circuit breakers per policy; prevent unbounded lookup storms.
- For sensitive endpoints, fail closed and claim no nonce.

### 16.6. Clock Skew and Key Validity

Every verifier uses a UTC clock for `notBefore/notAfter` and timestamp freshness. Fast and slow nodes can disagree near cutoffs. Monitor clock offsets, define acceptance policy, and test right before/at/after key validity boundaries; never use `LocalDateTime` or default system timezones to interpret `Instant`.

## 17. Key Lookup Test Matrix

| Group | Scenario | Expected outcome |
| --- | --- | --- |
| Parser | Well-formed Key ID | Exact lookup |
| Parser | Null/empty/65 chars | Reject before lookup |
| Parser | CR/LF/Unicode/whitespace | Reject at HTTP edge/validator |
| Parser | Case variant of ID | Distinct ID, never lowercased |
| HTTP | Duplicate `X-Key-Id` with differing case | Reject before lookup |
| HTTP | Two Authorization credentials | Reject ambiguity |
| HTTP | Proxy merges/drops key field | Edge enforces signing contract without guessing |
| Registry | Exact ID FOUND | Exactly one record |
| Registry | Unknown key | Reject, no fallback |
| Registry | ID sharing a prefix | Never matches another record |
| Registry | Registry returns record with different ID | Reject mapping integrity |
| Registry | Duplicate IDs in store | Unique constraint / storage invariant |
| Registry | Timeout/partition | UNAVAILABLE, fail closed |
| Secret | Secret manager unavailable | Never accept |
| Secret | k3 `secretRef` mispointed to `secret-v2` | Test catches wrong pairing |
| Secret | ID k3, HMAC computed with `secret-v2` | Reject MAC mismatch |
| Secret | ID k2, HMAC computed with `secret-v3` | Reject MAC mismatch |
| Secret | Unknown k9, tag from `secret-v2` | Reject unknown, no fallback |
| Algorithm | `HmacSHA1` key under SHA256-only V1 | Reject |
| Algorithm | Client sends `algorithm=none` | Never overrides server policy |
| Audience | Orders key sent to payments API | Reject |
| Status | PROVISIONED | Reject |
| Status | DISABLED | Reject |
| Status | REVOKED | Reject even with valid tag |
| Status | ACTIVE within window | Verifiable |
| Status | RETIRING within overlap | Verifiable if policy allows |
| Status | RETIRING past cutoff | Reject |
| Time | One tick before `notBefore` | Reject |
| Time | Exactly `notBefore` | Accepted at policy boundary |
| Time | Just before `notAfter` | Accepted at policy boundary |
| Time | Exactly `notAfter` | Reject |
| Time | Clock skew across nodes | Within policy and offset bounds |
| Rotation | k2/k3 overlap | Never cross-use secrets |
| Rotation | k2 just revoked | Never accepted past propagation guarantee |
| Cache | Negative k4 then provisioned | Invalidation/TTL meets SLA |
| Cache | Stale ACTIVE post-revocation | Never accepted out of policy |
| Cache | Slow refresh overwrites newer record | Detected / stale version fenced |
| Cache | 100 concurrent requests for same uncached key | Correctness and bounded load |
| Canonical | Swap key ID keeping old tag | Reject |
| Canonical | Signed path/body/header altered | MAC mismatch or contract rejection |
| Replay | Bad MAC, fresh nonce | Nonce not recorded |
| Replay | Valid MAC, duplicate nonce | Replay rejected |
| Replay | Shared replay store unavailable | Fail closed |
| Authorization | Tenant A key calls tenant B resource | Authorization denies |
| Logging | Secret manager/registry error | Never logs secret or expected tag |
| Errors | Unknown vs. revoked key | Leaks no details beyond policy |
| Timing | MISSING vs. FOUND latency | Controlled evaluation of key-existence oracle |
| Gateway | HTTP/1.1↔HTTP/2 | Identical key ID and signed semantics |
| Gateway | Forged identity header | Never creates principal from spoof |
| Distributed | Failover/replication | Meets published consistency/failure semantics |

### 17.1. Cross-Secret Tests Matter More Than "2 Happy Paths"

Two tests "k2 signs validly → pass" and "k3 signs validly → pass" **fail to catch fallback-secret bugs**. Add explicit cross-tests:

~~~text
id=k2, signature created with secret-v3 -> REJECT
id=k3, signature created with secret-v2 -> REJECT
id=k9, signature created with secret-v2 -> REJECT
~~~

A buggy implementation trying every ACTIVE secret passes happy paths yet fails all three negative tests.

### 17.2. Integration Tests Must Exercise Actual Policy

`KeyPolicyV1.canVerify` can be bug-free while HTTP middleware forgets to call it. Sign a request using a REVOKED key's secret, send it through the real endpoint, and assert the business handler **never executes**; repeat for expired keys and wrong audiences.

### 17.3. Test Through the Gateway Rather Than Only Mocking Containers

If ingress drops one `X-Key-Id` out of two occurrences, Java-level mocks never observe that the request had duplicates. Raw HTTP integration tests must verify the edge rejects ambiguity before downstream components lose the evidence.

## 18. Real-World Scenario: Request Accepted with a Revoked Key

A system runs 3 pods A/B/C, each caching key records for 10 minutes:

~~~text
T0: k2 ACTIVE, secret-v2
T1: credential k2 compromised; Security revokes k2 in registry
T2: pod A receives invalidation; pods B and C still cache ACTIVE
T3: attacker sends valid HMAC under k2 to pod B
T4: pod B accepts due to stale ACTIVE record
~~~

The HMAC primitive on pod B worked flawlessly. The bug is **key lookup policy consistency**.

### 18.1. Investigation

1. Inspect the current registry record, version, status, and revocation timestamp.
2. Check cache TTL/invalidation and revision on every verifier node.
3. Verify whether the signed request's key ID was strictly k2 or fell back to another ID.
4. Check whether the secret reference was aliased or reused.
5. Audit all requests accepted during the propagation window.
6. Review principal, audience, scope, and authorization outcomes.
7. Evaluate the incident against the **published revocation guarantee**, not merely the DB's final state.

### 18.2. Remediation

- Issue unique key IDs per rotation; never swap secrets behind the same ID.
- Enforce monotonic record versions and observable cache invalidation.
- For emergency revocations, prefer stronger consistency or fail closed when fresh policy cannot be confirmed.
- Cap stale-record tolerance per threat model; measure and alert when exceeded.
- Test the exact signed k2 request across **every verifier node** upon revocation.
- Enforce timestamp/nonce replay defense and business authorization, while **never treating them as substitutes for revocation**.

## 19. Common Implementation Mistakes

### 19.1. Case-Folding Key IDs

`Partner-A-k3` and `partner-a-k3` are distinct identifiers under V1. Auto-lowercasing introduces aliases unsupported by the signer/registry contract.

### 19.2. Trimming or Decoding Before Lookup

`" partner-a-k3 "`, `partner%2Da-k3`, and confusable Unicode must be rejected rather than normalized to a valid ID at one layer while another layer preserves the original.

### 19.3. Using Prefix Queries

`LIKE "partner-a%"` can pick the wrong record, especially while k1/k2/k3 coexist.

### 19.4. Falling Back to a Default Secret

Unknown IDs must be rejected. A shared fallback secret allows requests with forged IDs to be accepted.

### 19.5. Trying All Secrets of a Principal

"MAC matches some secret" fails to prove the **requested key ID** is valid and unrevoked. Key rotation must resolve secrets by exact ID.

### 19.6. Treating RETIRING as Indefinitely ACTIVE

RETIRING is verifiable only within an explicit overlap. Past `verifyUntil`, even valid tags must be rejected.

### 19.7. Trusting Client-Asserted Algorithms

`X-Algorithm: none` must never turn off HMAC. Key version and algorithm belong strictly to server contracts/key records.

### 19.8. Collapsing MISSING and UNAVAILABLE into Default FOUND

Timeouts or partitions are reliability errors, never reasons to issue temporary principals.

### 19.9. Caching ACTIVE Too Long After Revocation

Nodes holding stale ACTIVE records admit stolen secrets. Enforce clock consistency, invalidation/TTLs, and propagation tests.

### 19.10. Granting Principals Pre-HMAC

Knowing a key ID or finding a key record never proves the caller owns the secret.

### 19.11. Recording Nonces Pre-MAC

Attackers can poison the replay store using self-asserted key IDs and nonces. Claim nonces only after valid MAC and freshness.

### 19.12. Assuming Valid HMAC Grants Permissions

Principal A signing a request for tenant B must still be denied by authorization.

### 19.13. Logging Secrets to Diagnose Lookups

Never write raw HMAC secrets, still-valid signed requests, expected tags, or full credentials to logs.

## 20. Practice Exercises

### Exercise 1 — Strict ID Parser

Write tests for `KeyIdV1.validateExact`: valid IDs, null, empty, 64/65 chars, Unicode, CRLF, leading/trailing whitespace, dots, slashes, percent-encoding, and case variants.

### Exercise 2 — Zero Fallback

Create a `FakeRegistry` containing only k2. Send a request claiming k9 yet signed with `secret-v2`. Verify the outcome stays `UNKNOWN_KEY` without trying k2.

### Exercise 3 — Cross-Secret Rotation

Add k2 RETIRING and k3 ACTIVE during overlap. Build all 4 ID/secret combinations. Permit only the two matching pairs, and verify k2 rejects after cutoff.

### Exercise 4 — Lifecycle Boundaries

Use `Clock.fixed` to verify inclusive `notBefore`, exclusive `notAfter`, and exclusive RETIRING `verifyUntil`; test `REVOKED` status with a cryptographically valid signature.

### Exercise 5 — Cache Invalidation

Simulate stale ACTIVE on node B post-revocation. Write a test verifying behavior adheres to SLA (or strong-consistency/fail-closed guarantees).

### Exercise 6 — Lookup Errors

Have the fake registry throw `KeyLookupUnavailableException`. Verify the helper returns `LOOKUP_UNAVAILABLE` and callers create no principal and claim no nonce.

### Exercise 7 — Gateway Duplicate Headers

Send two `X-Key-Id` headers with differing case through ingress. Verify rejection occurs before the verifier selects a key; test both HTTP/1.1 and HTTP/2 if supported.

### Exercise 8 — Signed Key ID Binding

Sign a request with k3. Change key ID to k2 while keeping the signature and verify HMAC mismatch. Confirm key ID is present in actual canonical bytes.

### Exercise 9 — Authn vs. Authz

Tenant A's principal uses the right secret to sign an order update for tenant B. Verify MAC/nonce pass while authorization denies.

### Exercise 10 — Observability and Incident Review

Design metrics/structured logs distinguishing `INVALID_ID`, `MISSING`, `REVOKED`, `UNAVAILABLE`, `MAC_MISMATCH`, and policy denials without logging shared secrets, expected tags, or raw signed requests.

## 21. Key Lookup Testing Checklist

- [ ] Key ID is strictly parsed before lookup; no out-of-contract normalization, trimming, or percent-decoding.
- [ ] A request carries exactly one key ID/`Authorization` selector; duplicate HTTP fields rejected at ingress.
- [ ] Registry enforces exact unique key IDs; no prefix or case-insensitive aliases outside protocol.
- [ ] No default secret or fallback trying multiple secrets.
- [ ] Each key ID maps to exactly one version, `secretRef`, algorithm, principal, and audience.
- [ ] Secrets come from a trusted store and never appear in logs or source code.
- [ ] Key statuses ACTIVE/RETIRING/REVOKED/DISABLED/PROVISIONED are checked.
- [ ] `notBefore`/`notAfter`/`verifyUntil` have explicit inclusive/exclusive bounds tested via UTC `Clock`.
- [ ] RETIRING verifies only during overlap; revocations take effect per consistency guarantee.
- [ ] `MISSING` and `UNAVAILABLE` errors are separated internally and fail closed.
- [ ] Positive and negative cache TTLs, invalidation, and record versions are tested.
- [ ] Multi-node/region propagation, clock skew, and failover have tests.
- [ ] Algorithm/audience come from server-side policy, never unsigned client hints.
- [ ] Key ID, timestamp, nonce, and mandatory signed fields are HMAC-protected.
- [ ] Verifier uses canonical bytes built from the actual received request, never caller-supplied strings.
- [ ] Full HMAC tags are compared using an appropriate primitive like `MessageDigest.isEqual`.
- [ ] Invalid MAC creates no principal and claims no nonce.
- [ ] Freshness and shared atomic nonce replay store operate independently of key lookup.
- [ ] Authenticated principal comes from trusted record; authorization checks action/resource/tenant separately.
- [ ] Gateway and backend agree on signing boundary; client-supplied identity headers are distrusted.
- [ ] Negative tests include cross-key secrets, unknown keys signed with existing secrets, and valid MACs under revoked keys.
- [ ] External errors curb key enumeration and secret leakage; logs/metrics are redacted.
- [ ] Test coverage spans unit, fake/integration, concurrency, failure injection, and end-to-end gateway tests.

## 22. Self-Check Questions

1. **Is Key ID a password?** No; it is a caller-asserted selector.
2. **Is lookup `FOUND` enough to create a principal?** No; MAC and anti-replay must also verify.
3. **Why does exact matching matter?** Prevents selecting wrong credentials, secrets, and statuses.
4. **Is Key ID case-insensitive because HTTP header names are case-insensitive?** No; field names and key ID values obey separate contracts.
5. **Can unknown keys try other secrets?** No; reject exact lookup failures.
6. **How does `MISSING` differ from `UNAVAILABLE`?** `MISSING` confirms absence of a record; `UNAVAILABLE` cannot verify lookup state.
7. **Why must a valid tag under k2 be rejected under ID k3?** k3 must use k3's secret and policy, with no fallback.
8. **May a `REVOKED` key with a valid tag be accepted?** No; lifecycle policy blocks it.
9. **How should `notAfter` boundary be tested?** `notAfter` is exclusive in the illustrative contract.
10. **Can `RETIRING` verify forever?** No; require an explicit cutoff/overlap.
11. **Why is caching ACTIVE after revocation dangerous?** Stale nodes can admit stolen secrets out of policy.
12. **What bug can negative caching cause when provisioning a new key?** Temporary rejection of a valid key due to cached `MISSING`.
13. **Why sign key ID inside canonical bytes?** Prevents swapping the credential selector while keeping an old tag.
14. **Who picks the algorithm?** Server protocol/key record, never arbitrary client claims.
15. **May `UNAVAILABLE` lookup fail open?** Never on APIs requiring strict authentication.
16. **What is the risk of recording nonces before MAC?** Attackers can poison the replay store.
17. **Does a verified Key ID mean the principal has rights on another tenant?** No; authorization is separate.
18. **Does testing two valid keys catch secret fallbacks?** No; cross-secret and unknown-key negative tests are needed.
19. **Why test raw HTTP ingress?** Proxies can merge or drop duplicate headers before Java sees them.
20. **Can you infer end-to-end constant time from `MessageDigest.isEqual`?** No; lookup, cache, parsing, and response timings also matter.

## 23. References and Further Reading

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Shared-secret HMAC mechanics.
- **RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors.** Verifying HMAC primitives independently of registries.
- **RFC 9110 — HTTP Semantics.** Authentication fields, header semantics, and request targets.
- **RFC 9112 / RFC 9113 — HTTP/1.1 / HTTP/2.** Framing, duplicate/case header handling, gateway boundaries.
- **RFC 3986 — Uniform Resource Identifier Generic Syntax.** Canonical URI/path/query.
- **Java SE 17 — `javax.crypto.Mac`, `SecretKeySpec`, `MessageDigest.isEqual`, `Clock`, `Instant`.** Crypto/time APIs.
- **JUnit Jupiter (JUnit 5) — User Guide.** Parameterized tests, fixtures, assertions, and concurrency-related integration tests.
- **OWASP — API authentication, credential lifecycle, and security logging guidance.** Context on protecting identities, secrets, and error oracles.

**Conclusion:** **Testing key lookup must prove a client-asserted selector always leads to one exact trusted key record, right policy, and right shared secret—with no fallback, no silent ID normalization, and no principal granted pre-HMAC.** A strong test suite does not stop at two "happy paths"; it requires wrong-secret pairings, unknown IDs signed with existing secrets, valid MACs on revoked keys, stale-cache/rotation races, registry outages, and parser/gateway ambiguity tests. Combined with canonical requests, timestamp/nonce checks, key rotation, trusted principals, and separate authorization, key lookup becomes a trustworthy link in HTTP request authentication with HMAC.
