# Algorithm allowlist in HMAC HTTP request authentication

## 1. Context and objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client signs an HTTP request using **HMAC with a shared secret**, while the server verifies it over the exact same **canonical request**. The signed string is built from agreed-upon components such as HTTP method, URI, selected headers, timestamp, nonce, and body digest. Timestamp and nonce help limit replay; authorization still occurs separately after the client's identity is authenticated.

When a system must support multiple protocol versions, multiple client groups, or migrate from one HMAC algorithm to another, the question arises: **which algorithms does the server allow, under what policy, and who gets to decide?**

An **Algorithm allowlist** is a finite list of **algorithm identifiers explicitly permitted by the server** within an authentication context. Only algorithms on this list may be used to verify a signature. For HMAC request authentication, the allowlist must be paired with a per-credential/key policy; supporting an algorithm system-wide does not mean every client is free to choose that algorithm for any key.

After this lesson, learners can:

- Distinguish wire algorithm names from algorithm names used in the Java Cryptography Architecture (JCA).
- Design an explicit allowlist with **default-deny** handling.
- Prevent algorithm confusion and downgrade by **binding the algorithm to `keyId`/credential** and the signing contract version.
- Write a Java 17 verifier and JUnit 5 tests for valid algorithms, unknown algorithms, wrong versions, invalid signatures, and key rotation.
- Verify the impact of proxies/gateways, timestamps/nonces, logging, and authorization on algorithm policy.

> This lesson focuses on **HMAC signing algorithm control at the HTTP layer**. It does not assume all HMAC protocols use the same header names, canonicalization rules, or signature encoding. The header values below are an **illustrative contract** that both sides must agree upon before implementation.

## 2. Which algorithms should be allowed?

A sample allowlist for a modern system might look like:

| Protocol identifier | Java JCA name | Full HMAC tag length | Role |
|---|---|---:|---|
| `HMAC-SHA256` | `HmacSHA256` | 32 bytes | Default algorithm in this version |
| `HMAC-SHA512` | `HmacSHA512` | 64 bytes | Supported algorithm for registered credentials |
| `HMAC-SHA1` | `HmacSHA1` | 20 bytes | Disallowed in the example policy |
| `MD5`, `SHA-256`, `none` | Not a valid HMAC option under this contract | — | Reject |
| Unknown value, wrong casing, contains whitespace | Unmapped | — | Reject |

Do not assume that an HMAC using SHA-1 is automatically forgeable simply because SHA-1 has collision issues in plain hashes or digital signatures. **The reason to reject `HMAC-SHA1` here is a policy to reduce legacy algorithm reliance and simplify the protocol**, rather than claiming a specific attack breaks all uses of HMAC-SHA1.

Similarly, HMAC-SHA512 does not automatically make a system more secure if the secret is weak, the canonical request is flawed, tag comparison is unsafe, or the server skips replay protection. In many systems, **allowing only `HMAC-SHA256`** is the simplest and most sufficient policy. Add another algorithm only when there is a concrete compatibility requirement or migration roadmap.

### Two distinct layers of policy

1. **Global allowlist**: the set of algorithm identifiers understood by the implementation and accepted by policy, e.g., `{HMAC-SHA256, HMAC-SHA512}`.
2. **Credential policy**: for a specific `keyId`/client, the server stores the **single algorithm currently authorized** for that credential (e.g., `key-2026-b` uses only `HMAC-SHA512`).

Acceptance must satisfy both:

\[
\text{allowed}(request) =
\text{algorithm} \in \text{globalAllowlist}
\land
\text{algorithm} = \text{credential.allowedAlgorithm}
\]

At the same time, signature, timestamp, nonce, and permissions must be verified in their respective steps. For APIs requiring multiple algorithms for the same client, provision **multiple distinct credentials/keyIds**, each with a fixed policy, rather than letting the caller switch algorithms arbitrarily on the same shared secret.

## 3. Failure modes an allowlist must block

### 3.1. Accepting algorithm names directly from a header

Unsafe pattern:

~~~java
// DO NOT USE: untrusted header dictates the JCA algorithm.
String requestedAlgorithm = request.getHeader("X-HMAC-Algorithm");
Mac mac = Mac.getInstance(requestedAlgorithm);
mac.init(new SecretKeySpec(secret, requestedAlgorithm));
~~~

Here the caller controls the string passed directly into the crypto provider. Behavior can depend on provider-supported aliases/algorithm names, and application policy is bypassed. There should also be no fallback like `Mac.getInstance("HmacSHA256")` when the header is unknown: fallback lets both sides interpret things differently and makes misconfigured migrations hard to detect.

Instead, **explicitly map** the public identifier to a JCA name from a server-controlled record:

~~~java
Map<String, String> allowed = Map.of(
        "HMAC-SHA256", "HmacSHA256",
        "HMAC-SHA512", "HmacSHA512"
);

String jcaName = allowed.get(untrustedHeader);
if (jcaName == null) {
    throw new InvalidSignaturePolicyException();
}
// Only create Mac with jcaName after checking credential policy.
~~~

Do not accept `hmac-sha256`, `HMAC-SHA256 `, `sha256`, or provider aliases merely because they look equivalent. If a protocol wants to allow aliases, they must be **intentionally specified**, canonicalized uniformly, and signed as a concrete value.

### 3.2. Algorithm on allowlist but wrong for the credential

A system allowing both HMAC-SHA256 and HMAC-SHA512 can still fail securely only if it does not blindly obey the client's request:

~~~text
X-HMAC-Key-Id: key-256
X-HMAC-Algorithm: HMAC-SHA512
~~~

If `key-256` is only issued for `HMAC-SHA256`, the server must reject **at the credential policy step**. Never try every algorithm until a signature matches. Attempting to use the same key across all algorithms can prevent enforcement of migration policies and expand the test surface.

### 3.3. Downgrade during a transition period

Suppose the system wants a client to migrate from HMAC-SHA256 to HMAC-SHA512. If the verifier continues accepting both algorithms for the same `keyId`, the client or an attacker capable of sending signed requests could keep using the old algorithm indefinitely. A global allowlist **alone does not solve downgrade**; per-key policies, migration deadlines, and legacy credential revocation are required.

### 3.4. Algorithm detached from signed data

The headers `X-HMAC-Algorithm` and `X-HMAC-Key-Id` must be validated against policy; they should also appear in the **signed canonical request** to bind the signature to the protocol choice. If a system has multiple canonical request versions, include both the **version** and the algorithm identifier in the signed string or an equivalent specified binding mechanism. This prevents different code paths from processing the same request bytes under different rules.

### 3.5. Ambiguous headers across gateways

HTTP header names are case-insensitive, but **algorithm ID values in this example are case-sensitive**. Cases to reject or handle under a strict contract include:

~~~http
X-HMAC-Algorithm: HMAC-SHA256
X-HMAC-Algorithm: HMAC-SHA512
~~~

~~~http
X-HMAC-Algorithm: HMAC-SHA256, HMAC-SHA512
~~~

~~~http
X-HMAC-Algorithm: HMAC-SHA256 
~~~

A gateway may fold duplicate headers into a single line or alter whitespace. The application must inspect occurrence counts and exact syntax at a layer that can observe raw headers, or configure the gateway to **reject ambiguous cases before forwarding**. Never automatically take the last header, split on commas, or silently `trim()` and accept unless the contract explicitly permits it.

## 4. Illustrative protocol with an algorithm allowlist

Example usage:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Content-Type: application/json
X-HMAC-Version: hmac-v1
X-HMAC-Key-Id: client-a-k2
X-HMAC-Algorithm: HMAC-SHA256
X-HMAC-Timestamp: 1795834800
X-HMAC-Nonce: nce-20261128-0001
X-HMAC-Signature: <lowercase-hex-of-full-HMAC-tag>

{"amount":150000}
~~~

**Server-managed identifiers:**

- `hmac-v1`: fixed version of the canonical request contract.
- `client-a-k2`: credential identifier; the server looks up metadata including client/principal, secret, state, and assigned algorithm.
- `HMAC-SHA256`: algorithm registered for credential `client-a-k2`. The value taken from the request is used for **matching**, not to dictate policy.
- `X-HMAC-Signature`: lowercase hex of the **full-length HMAC tag**; 64 characters for HMAC-SHA256, 128 characters for HMAC-SHA512.

In this example, the canonical request is the UTF-8 encoding of the lines below, joined by LF (`\n`) bytes, with no trailing blank line:

~~~text
REQUEST-HMAC
hmac-v1
HMAC-SHA256
client-a-k2
POST
/v1/payments?currency=VND
1795834800
nce-20261128-0001
<lowercase-hex-SHA256-of-exact-body-bytes>
~~~

This is a lesson-specific contract. In production, paths/queries must have explicit canonicalization rules without confusing URL form decoding and URI percent decoding; method, version, keyId, algorithm, timestamp, and nonce must be syntactically validated before line joining to prevent control characters and ambiguity. The signature header **is not part of the signed data** because it is the output of the HMAC computation.

Verification flow:

~~~mermaid
flowchart TD
    A["Receive HTTP request"] --> B{"Valid headers/format,<br/>no duplicates?"}
    B -->|No| R["Reject authentication"]
    B -->|Yes| C{"Version supported?"}
    C -->|No| R
    C -->|Yes| D{"Algorithm ID in allowlist?"}
    D -->|No| R
    D -->|Yes| E["Look up credential by keyId"]
    E --> F{"Credential active and<br/>algorithm matches policy?"}
    F -->|No| R
    F -->|Yes| G{"Timestamp within window?"}
    G -->|No| R
    G -->|Yes| H["Build canonical bytes per version<br/>and compute HMAC using policy algorithm"]
    H --> I{"Full tag matches?"}
    I -->|No| R
    I -->|Yes| J{"Nonce unused<br/>and atomically claimed?"}
    J -->|No| R
    J -->|Yes| K["Authenticated principal"]
    K --> L["Check authorization<br/>on endpoint/resource"]
~~~

The order may vary to reduce information leakage or optimize performance, but you must ensure **never to register the nonce before valid verification** and never bypass any policy check. Public responses should be a uniform authentication error, even if internal tests record specific reasons.

## 5. Java 17 example: allowlist and per-key binding

The code below is an illustrative verifier. It assumes the HTTP layer has consistently converted the request-target into `pathAndCanonicalQuery`, eliminated duplicate headers, and verified there are no CR/LF characters in canonical fields. `NonceStore` requires an atomic/TTL implementation across multiple instances; tests can use a `HashSet`.

**`HmacAlgorithmAllowlist.java`**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacAlgorithmAllowlist {
    private HmacAlgorithmAllowlist() {}

    private static final String VERSION = "hmac-v1";
    private static final int MIN_SECRET_BYTES = 32; // Policy for random secrets.
    private static final int MAX_AGE_SECONDS = 300;
    private static final int FUTURE_SKEW_SECONDS = 60;

    private record AlgorithmSpec(String jcaName, int tagBytes) {}

    private static final Map<String, AlgorithmSpec> ALLOWLIST = Map.of(
            "HMAC-SHA256", new AlgorithmSpec("HmacSHA256", 32),
            "HMAC-SHA512", new AlgorithmSpec("HmacSHA512", 64));

    // Credential metadata provisioned out-of-band (onboarding/rotation).
    public record Credential(String algorithm, byte[] secret, boolean active) {
        public Credential {
            Objects.requireNonNull(algorithm);
            secret = Objects.requireNonNull(secret).clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    // body is cloned so data cannot mutate after creating Request.
    public record Request(
            String method,
            String pathAndCanonicalQuery,
            String version,
            String algorithm,
            String keyId,
            String timestampSeconds,
            String nonce,
            byte[] body,
            String signatureHex) {
        public Request {
            body = body == null ? null : body.clone();
        }

        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public enum Decision {
        ACCEPTED, MALFORMED, VERSION_NOT_ALLOWED, ALGORITHM_NOT_ALLOWED,
        CREDENTIAL_NOT_ALLOWED, TIMESTAMP_INVALID, SIGNATURE_INVALID,
        NONCE_REPLAY
    }

    @FunctionalInterface
    public interface NonceStore {
        // Production: atomic operation with TTL, shared across instances.
        boolean claimOnce(String keyId, String nonce, Instant expiresAt);
    }

    public static final class Verifier {
        private final Clock clock;
        private final Map<String, Credential> credentials;
        private final NonceStore nonceStore;

        public Verifier(
                Clock clock,
                Map<String, Credential> credentials,
                NonceStore nonceStore) {
            this.clock = Objects.requireNonNull(clock);
            this.credentials = Map.copyOf(credentials);
            this.nonceStore = Objects.requireNonNull(nonceStore);

            // Fail fast on misconfiguration rather than waiting for the first request.
            for (Credential credential : this.credentials.values()) {
                if (!ALLOWLIST.containsKey(credential.algorithm())
                        || credential.secret().length < MIN_SECRET_BYTES) {
                    throw new IllegalArgumentException(
                            "Invalid credential algorithm/secret policy");
                }
            }
        }

        public Decision verify(Request request) {
            if (request == null
                    || request.method() == null
                    || request.pathAndCanonicalQuery() == null
                    || request.version() == null
                    || request.algorithm() == null
                    || request.keyId() == null
                    || request.timestampSeconds() == null
                    || request.nonce() == null
                    || request.body() == null
                    || request.signatureHex() == null
                    || request.nonce().isBlank()) {
                return Decision.MALFORMED;
            }

            // Sample grammar: keyId/nonce contain only unambiguous ASCII tokens.
            if (!request.keyId().matches("[A-Za-z0-9_-]{1,64}")
                    || !request.nonce().matches("[A-Za-z0-9_-]{8,128}")) {
                return Decision.MALFORMED;
            }
            if (!VERSION.equals(request.version())) {
                return Decision.VERSION_NOT_ALLOWED;
            }

            // Never call Mac.getInstance(request.algorithm()).
            AlgorithmSpec spec = ALLOWLIST.get(request.algorithm());
            if (spec == null) {
                return Decision.ALGORITHM_NOT_ALLOWED;
            }

            Credential credential = credentials.get(request.keyId());
            if (credential == null
                    || !credential.active()
                    || !credential.algorithm().equals(request.algorithm())) {
                return Decision.CREDENTIAL_NOT_ALLOWED;
            }

            final Instant timestamp;
            try {
                String raw = request.timestampSeconds();
                if (!raw.matches("0|[1-9][0-9]*")) {
                    return Decision.TIMESTAMP_INVALID;
                }
                timestamp = Instant.ofEpochSecond(Long.parseLong(raw));
            } catch (NumberFormatException | DateTimeException ex) {
                return Decision.TIMESTAMP_INVALID;
            }

            Instant now = clock.instant();
            if (timestamp.isBefore(now.minusSeconds(MAX_AGE_SECONDS))
                    || timestamp.isAfter(now.plusSeconds(FUTURE_SKEW_SECONDS))) {
                return Decision.TIMESTAMP_INVALID;
            }

            byte[] supplied;
            try {
                String hex = request.signatureHex();
                // Example policy: lowercase hex, full-length tag.
                if (hex.length() != spec.tagBytes() * 2
                        || !hex.matches("[0-9a-f]+")) {
                    return Decision.SIGNATURE_INVALID;
                }
                supplied = HexFormat.of().parseHex(hex);
            } catch (IllegalArgumentException ex) {
                return Decision.SIGNATURE_INVALID;
            }

            byte[] expected = hmac(
                    spec.jcaName(), credential.secret(), canonicalBytes(request));
            if (!MessageDigest.isEqual(expected, supplied)) {
                return Decision.SIGNATURE_INVALID;
            }

            // Register nonce after HMAC and timestamp are valid.
            // +1 s covers the boundary second for second-granularity timestamps.
            Instant expiresAt = timestamp.plusSeconds(MAX_AGE_SECONDS + 1);
            return nonceStore.claimOnce(request.keyId(), request.nonce(), expiresAt)
                    ? Decision.ACCEPTED
                    : Decision.NONCE_REPLAY;
        }
    }

    // For test fixtures only; production clients have their own signer.
    public static String signForTest(Request request, byte[] secret) {
        AlgorithmSpec spec = ALLOWLIST.get(request.algorithm());
        if (spec == null) {
            throw new IllegalArgumentException("Unknown test algorithm");
        }
        return HexFormat.of().formatHex(
                hmac(spec.jcaName(), secret, canonicalBytes(request)));
    }

    private static byte[] canonicalBytes(Request r) {
        final byte[] digest;
        try {
            digest = MessageDigest.getInstance("SHA-256").digest(r.body());
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }

        String canonical = String.join("\n",
                "REQUEST-HMAC",
                r.version(),
                r.algorithm(),
                r.keyId(),
                r.method().toUpperCase(Locale.ROOT),
                r.pathAndCanonicalQuery(),
                r.timestampSeconds(),
                r.nonce(),
                HexFormat.of().formatHex(digest));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(String jcaName, byte[] secret, byte[] data) {
        try {
            Mac mac = Mac.getInstance(jcaName);
            mac.init(new SecretKeySpec(secret, jcaName));
            return mac.doFinal(data);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Required HMAC unavailable", ex);
        }
    }
}
~~~

### Explanation of protection points

- **Allowlist lives in server code/policy.** The header is only looked up via `ALLOWLIST.get(...)`; it is never passed directly to the JCA provider.
- **One algorithm per credential.** Even though the global allowlist contains two choices, a request is rejected if the algorithm differs from the `keyId` metadata. The constructor also validates policy at startup.
- **No implicit fallback.** Missing algorithm, wrong version, unmapped value, or missing credential all result in explicit rejection.
- **Bind metadata into the HMAC.** `version`, `algorithm`, and `keyId` are all in the canonical bytes alongside method, path/query, timestamp, nonce, and body digest.
- **Full tag and byte-level comparison.** The hex signature has the exact length required by the algorithm; `MessageDigest.isEqual` is used to compare decoded tags.
- **Replay guard comes after the signature.** Timestamp/nonce do not replace HMAC. `claimOnce` must be atomic and use keys scoped to the client/tenant in a real store; the demo only illustrates the interface.
- **Shared secrets need sufficient entropy.** A 32-byte length check does not prove a secret was generated randomly. Secrets must come from a CSPRNG/secret manager, not from guessable passwords, and must not appear in logs.

> **Intentional limitations:** `pathAndCanonicalQuery` must already be normalized by a trusted parser/canonicalizer according to the contract. This sample does not replace HTTP request parsing, duplicate header detection, credential storage/secret wiping, TLS, rate limiting, principal mapping, or authorization. For servers that might receive method/path/query containing control characters or CR/LF, reject immediately at the adapter before constructing the multiline signed string.

## 6. JUnit 5: testing the allowlist and downgrade protection

Tests must prove that **a valid signature with a registered algorithm is accepted**, and cases violating policy are rejected. The keys below are for unit tests only; never use fixed strings to generate production secrets.

**`HmacAlgorithmAllowlistTest.java`**

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

class HmacAlgorithmAllowlistTest {
    private static final Clock CLOCK = Clock.fixed(
            Instant.parse("2026-11-28T03:00:00Z"), ZoneOffset.UTC);

    private static final byte[] KEY_256 =
            "0123456789abcdef0123456789abcdef"
                    .getBytes(StandardCharsets.UTF_8);
    private static final byte[] KEY_512 =
            "abcdef0123456789abcdef0123456789"
                    .getBytes(StandardCharsets.UTF_8);

    private final Set<String> nonces = new HashSet<>();
    private final HmacAlgorithmAllowlist.Verifier verifier =
            new HmacAlgorithmAllowlist.Verifier(
                    CLOCK,
                    Map.of(
                            "key256", new HmacAlgorithmAllowlist.Credential(
                                    "HMAC-SHA256", KEY_256, true),
                            "key512", new HmacAlgorithmAllowlist.Credential(
                                    "HMAC-SHA512", KEY_512, true),
                            "revoked", new HmacAlgorithmAllowlist.Credential(
                                    "HMAC-SHA256", KEY_256, false)),
                    (keyId, nonce, expiresAt) ->
                            nonces.add(keyId + "|" + nonce));

    private static HmacAlgorithmAllowlist.Request signed(
            String keyId, String algorithm, byte[] secret, String nonce) {
        var unsigned = new HmacAlgorithmAllowlist.Request(
                "POST", "/v1/payments?currency=VND",
                "hmac-v1", algorithm, keyId,
                Long.toString(CLOCK.instant().getEpochSecond()),
                nonce, "{\"amount\":150000}"
                        .getBytes(StandardCharsets.UTF_8), "");
        return withSignature(unsigned,
                HmacAlgorithmAllowlist.signForTest(unsigned, secret));
    }

    private static HmacAlgorithmAllowlist.Request withSignature(
            HmacAlgorithmAllowlist.Request request, String signature) {
        return new HmacAlgorithmAllowlist.Request(
                request.method(), request.pathAndCanonicalQuery(),
                request.version(), request.algorithm(), request.keyId(),
                request.timestampSeconds(), request.nonce(), request.body(),
                signature);
    }

    private static HmacAlgorithmAllowlist.Request withAlgorithm(
            HmacAlgorithmAllowlist.Request request, String algorithm) {
        return new HmacAlgorithmAllowlist.Request(
                request.method(), request.pathAndCanonicalQuery(),
                request.version(), algorithm, request.keyId(),
                request.timestampSeconds(), request.nonce(), request.body(),
                request.signatureHex());
    }

    @Test
    void acceptsAlgorithmAssignedToEachCredential() {
        var req256 = signed("key256", "HMAC-SHA256", KEY_256, "nonce-000001");
        var req512 = signed("key512", "HMAC-SHA512", KEY_512, "nonce-000002");

        assertEquals(HmacAlgorithmAllowlist.Decision.ACCEPTED,
                verifier.verify(req256));
        assertEquals(HmacAlgorithmAllowlist.Decision.ACCEPTED,
                verifier.verify(req512));
    }

    @Test
    void unlistedAlgorithmIsRejectedWithoutTryingProviderAliases() {
        var original = signed("key256", "HMAC-SHA256", KEY_256, "nonce-000003");

        for (String attack : new String[]{
                "none", "HMAC-SHA1", "SHA-256", "HmacSHA256",
                "hmac-sha256", "HMAC-SHA256 ", "HMAC-SHA384"}) {
            assertEquals(HmacAlgorithmAllowlist.Decision.ALGORITHM_NOT_ALLOWED,
                    verifier.verify(withAlgorithm(original, attack)), attack);
        }
    }

    @Test
    void algorithmOnAllowlistButNotForKeyIsRejected() {
        var original = signed("key256", "HMAC-SHA256", KEY_256, "nonce-000004");
        var switched = withAlgorithm(original, "HMAC-SHA512");

        assertEquals(HmacAlgorithmAllowlist.Decision.CREDENTIAL_NOT_ALLOWED,
                verifier.verify(switched));
    }

    @Test
    void wrongSignatureLengthOrEncodingIsRejected() {
        var original = signed("key256", "HMAC-SHA256", KEY_256, "nonce-000005");

        assertEquals(HmacAlgorithmAllowlist.Decision.SIGNATURE_INVALID,
                verifier.verify(withSignature(original, "00")));
        assertEquals(HmacAlgorithmAllowlist.Decision.SIGNATURE_INVALID,
                verifier.verify(withSignature(original,
                        original.signatureHex().toUpperCase())));
    }

    @Test
    void versionChangeCannotReuseSignature() {
        var original = signed("key256", "HMAC-SHA256", KEY_256, "nonce-000006");
        var changed = new HmacAlgorithmAllowlist.Request(
                original.method(), original.pathAndCanonicalQuery(),
                "hmac-v0", original.algorithm(), original.keyId(),
                original.timestampSeconds(), original.nonce(), original.body(),
                original.signatureHex());

        assertEquals(HmacAlgorithmAllowlist.Decision.VERSION_NOT_ALLOWED,
                verifier.verify(changed));
    }

    @Test
    void rejectedCredentialsDoNotBecomeActiveBecauseAlgorithmIsAllowed() {
        var revoked = signed("revoked", "HMAC-SHA256", KEY_256, "nonce-000007");
        assertEquals(HmacAlgorithmAllowlist.Decision.CREDENTIAL_NOT_ALLOWED,
                verifier.verify(revoked));
    }

    @Test
    void expiredRequestIsRejectedEvenWhenAlgorithmAndMacAreValid() {
        var recent = signed("key256", "HMAC-SHA256", KEY_256, "nonce-000008");
        var oldUnsigned = new HmacAlgorithmAllowlist.Request(
                recent.method(), recent.pathAndCanonicalQuery(),
                recent.version(), recent.algorithm(), recent.keyId(),
                Long.toString(CLOCK.instant().minusSeconds(301).getEpochSecond()),
                recent.nonce(), recent.body(), "");
        var expired = withSignature(oldUnsigned,
                HmacAlgorithmAllowlist.signForTest(oldUnsigned, KEY_256));

        assertEquals(HmacAlgorithmAllowlist.Decision.TIMESTAMP_INVALID,
                verifier.verify(expired));
    }

    @Test
    void replayIsRejectedEvenWhenMacIsValid() {
        var request = signed("key256", "HMAC-SHA256", KEY_256, "nonce-000009");

        assertEquals(HmacAlgorithmAllowlist.Decision.ACCEPTED,
                verifier.verify(request));
        assertEquals(HmacAlgorithmAllowlist.Decision.NONCE_REPLAY,
                verifier.verify(request));
    }

    @Test
    void invalidCredentialPolicyFailsAtStartup() {
        assertThrows(IllegalArgumentException.class,
                () -> new HmacAlgorithmAllowlist.Verifier(
                        CLOCK,
                        Map.of("bad", new HmacAlgorithmAllowlist.Credential(
                                "HMAC-SHA1", KEY_256, true)),
                        (keyId, nonce, expiresAt) -> true));
    }
}
~~~

An important distinction between two negative tests:

- `unlistedAlgorithmIsRejectedWithoutTryingProviderAliases` verifies the **global allowlist**: any unapproved identifier is rejected immediately.
- `algorithmOnAllowlistButNotForKeyIsRejected` verifies the **credential policy**: HMAC-SHA512 is on the global allowlist yet remains invalid for `key256`.

The expired test creates a **valid signature for an old timestamp**; merely modifying the timestamp on an already-signed request while keeping the old signature would test signature mismatch instead of timestamp policy. The replay test proves that algorithm policy does not eliminate the need for a nonce store.

In a real system, add fixed test vectors generated independently by client and server; the `signForTest` helper and the verifier sharing the same canonicalization code can mask a shared bug unless cross-implementation interoperability tests exist.

## 7. Rotation and migration without creating downgrade paths

Algorithm agility is the ability to **change algorithms in a controlled manner** when security requirements, policies, or compatibility needs change. This includes adding, ceasing new issuance for, temporarily accepting, and eventually removing legacy algorithms.

Example migration roadmap from HMAC-SHA256 to HMAC-SHA512 for a client:

| Phase | Active credentials | Verifier policy | What to test |
|---|---|---|---|
| A. Current | `key-a` → HMAC-SHA256 | Only accept `key-a` with SHA256 | SHA512 request with `key-a` is rejected |
| B. Issue new key | `key-a` → SHA256, `key-b` → SHA512 | Each key has exactly one algorithm; both are within validity | Both client versions sign/verify properly with their respective keys |
| C. Migrate client | Client switches to `key-b` | HMAC-SHA256 only remains active for `key-a` during transition window | No fallback if `key-b` sends SHA256 |
| D. Revoke old key | `key-b` → SHA512 | `key-a` inactive/removed | Properly signed SHA256 request with `key-a` is still rejected |
| E. Clean policy (if system-wide) | No SHA256 credentials remain | May remove HMAC-SHA256 from allowlist | Regression tests confirm no endpoint accepts SHA256 anymore |

In phases B/C, **both algorithms can appear in the allowlist simultaneously**. This is not a flaw as long as each key has explicit metadata and old credentials have a finite deadline. The system should measure request counts by algorithm/key version, alert on clients that have not migrated, and revoke old keys only once migration is confirmed.

Do not build a mechanism to "try SHA256 then SHA512" if a client sends wrong information. Changing the canonical request version (e.g., adding signed headers, changing URI rules) must also be coordinated as a **protocol version migration**, because algorithm migration and canonicalization migration are two separate concerns.

**Secret management:** Do not reuse one secret across multiple new credentials when separate keys can be issued; generate random secrets with a CSPRNG, store them in an appropriate secret manager/KMS, control read access, and ensure key rotation does not break the nonce scope. Once a secret or algorithm is revoked, the server must never re-accept it just because a computed tag happens to match a previously valid secret.

## 8. Mandatory integration tests around the allowlist

### 8.1. Gateway and header reading

A gateway/API proxy may normalize or merge headers. Real requests must be run end-to-end across the whole path, not just unit tests using a `Map<String, String>` that has already lost duplicate information. Key tests:

1. Algorithm header missing, empty, duplicated across two lines, comma list `A,B`, value with whitespace or control characters → rejected per contract.
2. Header name casing changed (`x-hmac-algorithm`) → still recognized as the same header if not duplicated; **value** `HMAC-SHA256` must still match exactly.
3. Gateway rewrites path, query, signed headers, or body → verifier and client must compute identical canonical bytes; discrepancies must yield invalid signature rather than fallback.
4. Signed version/keyId/algorithm headers modified in transit → fail credential policy and/or MAC verification.
5. Gateway retry with the same nonce → coordinated with replay/idempotency policy; do not bypass `NonceStore` for retries.
6. API gateway/edge and service deployed with different allowlist versions → test deployment compatibility; never run a weaker policy at one link unnoticed.

### 8.2. Authentication, replay, and authorization

A request with a **valid algorithm** can still be rejected due to a revoked key, invalid signature, expired timestamp, reused nonce, or insufficient permissions for the operation. Proper classification prevents false positives in tests:

| Scenario | Responsible layer | Expected outcome |
|---|---|---|
| `HMAC-SHA1` in header | Algorithm policy | Reject before MAC verification |
| `HMAC-SHA512` + key issued only for SHA256 | Credential policy | Reject |
| SHA256 + right key + modified body | HMAC verification | Reject |
| SHA256 + valid signature + old timestamp | Freshness policy | Reject |
| SHA256 + valid signature + used nonce | Replay protection | Reject |
| SHA256 + all auth checks valid, accessing another tenant | Authorization | Deny per resource policy |

Do not confuse **authentication** (proving a request relates to a valid credential) with **authorization** (whether this client/principal is permitted to access the resource). The algorithm allowlist serves authentication policy only.

### 8.3. Logs, metrics, and error responses

In tests, internal reasons such as `unsupported_algorithm`, `algorithm_key_mismatch`, `unsupported_protocol_version`, `invalid_mac`, `expired_timestamp`, and `replayed_nonce` can be used to verify rejection at the right layer.

In public APIs, return a generic authentication error code (e.g., HTTP 401 per contract) to avoid leaking keyId existence, secrets, or client-specific policies. Useful metrics include request share by algorithm, rejections by policy category, clients still using legacy credentials, and discrepancies across gateways/instances. Logs must never record shared secrets, full canonical requests containing sensitive data, or full signatures.

## 9. Review checklist and hands-on exercise

When reviewing an HMAC mechanism with algorithm agility, verify:

- [ ] An **explicit** server-controlled, versioned list of algorithms exists.
- [ ] Header algorithm names are mapped through an allowlist; raw values are never passed to `Mac.getInstance`.
- [ ] Each credential/keyId has an assigned algorithm; callers cannot choose another algorithm even if it is on the global allowlist.
- [ ] Unknown, empty, duplicate, malformed, wrong-case, or whitespace-padded values are handled strictly per contract; no silent fallback.
- [ ] Version, algorithm, and keyId are bound into the canonical request or an equivalent binding mechanism.
- [ ] The HMAC tag is checked for exact length and compared byte-by-byte in a manner limiting timing leaks.
- [ ] Secrets have sufficient entropy, key rotation has a roadmap, old keys are revoked, and policy rejects legacy past the deadline.
- [ ] Timestamps, nonces, proxies/gateways, and canonical URI/headers/body are tested end-to-end.
- [ ] After authentication, authorization remains independent and checks principal/resource.
- [ ] Tests cover positive, negative, downgrade, algorithm/key mismatch, migration, and replay cases.

**Hands-on exercise:** Suppose an API currently supports only HMAC-SHA256 for `key-1`. Provision `key-2` authorized for HMAC-SHA512 and design tests for four requests: (a) `key-1` + SHA256 + valid tag; (b) `key-1` + SHA512 + tag computed validly using the old secret; (c) `key-2` + SHA512 + valid tag; (d) `key-2` + `HMAC-SHA1` or `none`. Expect only (a) and (c) to proceed past the algorithm/credential policy step; (b) and (d) are rejected regardless of whether the signature was generated with the caller-requested algorithm. Next, revoke `key-1` and confirm (a) is also rejected. Finally, rerun these scenarios through a gateway and ensure the outcomes do not change.
