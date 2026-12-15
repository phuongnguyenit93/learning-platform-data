# Writing Contract Tests for HTTP HMAC Request Authentication

## 1. Hands-on Project Goals

The **Writing contract tests** exercise belongs to the **Hands-On Project** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. Learners build a **contract test** suite spanning the signing client, gateway/proxy, HMAC-verifying server, and business handler. The goal is not merely proving an HTTP call returns 2xx, but confirming that **all components interpret the exact same request under a single byte-level contract**, while every invalid variant is rejected.

HMAC uses a **shared secret** to authenticate the signed fields of an HTTP request. In this project, the canonical request includes HTTP method, canonical URI path/query, content type, timestamp, nonce, and SHA-256 digest of the body. Verification uses `keyId` to look up the secret, algorithm policy, and credential status, adding a freshness window and nonce store to prevent replay. **Authorization** by principal/resource occurs separately after authentication.

Upon completing this lesson, learners should deliver:

- A **`hmac-v1` signing contract** specifying exact signed bytes and ambiguous input handling.
- An independent **golden vector suite** shared between client and server, with positive and negative vectors.
- Java 17 **test signer** code independent of the server's canonicalizer implementation.
- **JUnit 5 offline tests** verifying byte-level serialization and equivalent vs. non-equivalent variants.
- **HTTP black-box contract tests** run through the staging gateway and verifier, covering body/query tampering, expired timestamps, replays, and disallowed algorithms.
- Test scenarios for key rotation, revocation, proxy rewrites, atomic nonces, authorization, and test reporting.
- A **Definition of Done checklist** for accepting implementations without relying on isolated 200/204 responses.

> **Scope:** This article is a **project brief with a reference solution on test design**. APIs, endpoints, headers, status policies, and durations below are sample contracts for learners to deploy in authorized test/staging environments. Never use real keys, execute real financial transactions, or put secrets or full signatures in logs/tickets. This step authors documentation only—no builds, tests, or Content QA are executed here.

## 2. How Do Contract Tests Differ from Unit Tests?

A unit test calling `HmacSigner.sign()` followed by the same `HmacSigner.verify()` can stay green even when the real client and server implement **the exact same bug**, or when a gateway rewrites queries in production. Contract tests verify **boundaries between components**, ideally using independent fixtures compared against values locked down in the contract.

| Test Type | What Is Tested | Limitations |
|---|---|---|
| Canonicalizer unit test | One parse/sort/encode query function | Does not prove clients in other languages match |
| HMAC unit test | Cryptographic MAC output on a fixed message | Does not prove the message includes method/path/query/body |
| **Offline contract test** | Byte serialization and golden vectors all parties must obey | Misses gateway, nonce store, and authorization errors |
| **HTTP black-box contract test** | Real signed requests crossing gateway, verifier, and handler | Requires sandbox credentials, fixture endpoints, and observability |
| Multi-instance integration test | Atomic nonces, policy propagation, clock/region behavior | Does not replace load or security testing |
| Security regression | Body/query/header tampering, downgrades, replay, privilege escalation | Must distinguish rejection causes to avoid false positives |

A strong contract test suite uses two kinds of oracles:

1. **Byte oracle:** canonical requests and HMAC tags must match **independently constructed** golden vectors, never solely the production function.
2. **Behavior oracle:** given a signed request, the server must **accept or reject at the right layer and for the right reason**, even across gateways and multiple verifiers.

### 2.1. Who Owns the Contract?

Client, API security, and gateway owners must jointly review a single versioned document. Any change to path/query normalization, signed headers, body digests, algorithms, timestamp units, or nonce scopes can constitute a **breaking protocol change**. Never alter v1 behavior ad hoc to "let a buggy client pass" without regression tests and a versioning plan.

## 3. Test Architecture and Prerequisites

~~~mermaid
flowchart LR
    C["Client test signer<br/>Java 17"] --> G["Staging Gateway<br/>HTTP edge"]
    G --> V["HMAC Verifier<br/>policy + canonical bytes"]
    V --> N["Nonce Store<br/>atomic shared TTL"]
    V --> K["Credential Store<br/>keyId + secret + status"]
    V --> A["Authorization<br/>principal/resource"]
    A --> H["Fixture Handler<br/>no side effects"]
    T["Test Runner JUnit 5"] --> C
    T --> O["Contract report<br/>requestId + reason"]
    G --> O
    V --> O
    H --> O
~~~

### 3.1. Required Sandbox

| Component | Requirement | Reason |
|---|---|---|
| Client fixture | `sandbox-client` with **test-only** `keyId` and secret | Protects real credentials |
| HMAC verifier | Accepts `hmac-v1`/`HMAC-SHA256` for test keys | Policy binding observable over HTTP |
| Clock | Server uses UTC + NTP; unit tests support `Clock.fixed(...)` | Boundary testing without `sleep` |
| Nonce store | Shared across instances, atomic claims | Cross-node replay testing |
| Allowed route | `POST /contract-test/orders`, valid HMAC + permission returns **204** | Positive oracle without side effects |
| Forbidden route | `POST /contract-test/forbidden`, valid HMAC returns **403** | Tests authN/authZ separation |
| Authentication error | In sample contract, authN failure returns **401** | Consistent oracle for negative tests |
| Auditing | Request ID, internal reason, policy/gateway version | Root-cause analysis without exposing secrets |
| Gateway | Matches production path/query/header/body rewrites | Surfaces integration mismatches |

These two routes are **illustrative fixtures** to provision in the test environment; they are not built-in Spring Security endpoints. If your real project maps errors differently, update the test contract and assertions accordingly—**never blindly force 401/403 onto every framework**.

### 3.2. Organizing the Submission

A hands-on project structure might look like:

~~~text
hmac-contract-tests/
  src/test/java/example/contract/
    ContractV1.java              # independent signer/canonicalizer
    ContractV1OfflineTest.java   # golden + property/negative tests
    HmacWireContractIT.java      # black-box HTTP tests
  fixtures/
    golden-v1.json               # raw bytes, canonical hex, expected HMAC
    invalid-v1.json              # malformed/ambiguous cases
  README-test-contract.md        # environment, setup, run, expected status
  reports/
    # CI results omitting secrets and full signatures
~~~

This structure outlines the learner's **deliverable**; this Knowledge article does not require creating files outside the assigned Markdown file.

## 4. Specification of the `hmac-v1` Signing Contract

### 4.1. Eleven-Line Canonical Request

Let `C(req)` be the following 11-line string, joined by **LF (0x0A) bytes**, UTF-8 encoded, **with no trailing LF**:

~~~text
HMAC-HTTP-REQUEST
hmac-v1
HMAC-SHA256
<KEY_ID>
<METHOD>
<CANONICAL_PATH>
<CANONICAL_QUERY>
<CONTENT_TYPE>
<TIMESTAMP_SECONDS>
<NONCE>
<BODY_SHA256_LOWER_HEX>
~~~

When no query exists, the `CANONICAL_QUERY` line is **empty yet still occupies one line**; the string contains two consecutive LF bytes there. Never call `trim()` on the entire canonical string, as that strips valid empty values. The domain separator `HMAC-HTTP-REQUEST` isolates HTTP signatures from other messages using the same key type.

\[
\operatorname{bodyHash}=\operatorname{lowerHex}(\operatorname{SHA256}(\text{exactBodyBytes}))
\]

\[
\operatorname{signature}=\operatorname{lowerHex}(\operatorname{HMAC\text{-}SHA256}
(K,\operatorname{UTF8}(C(req))))
\]

The signature is **64 lowercase hex characters**, representing the full 32-byte HMAC-SHA256 tag. The server must compute `bodyHash` directly from the received body bytes and use it in the canonical string, **never** merely comparing against a client-claimed hash.

### 4.2. Field-by-Field Rules

| Field | Sample Contract | On Violation |
|---|---|---|
| Version | Exact `hmac-v1`; always signed | Reject unsupported version |
| Algorithm | Exact `HMAC-SHA256`; granted by server and credential policy | Reject unknown/downgrade |
| KeyId | `[A-Za-z0-9_-]{1,64}`, resolves secret and principal from store | Reject unknown, inactive, or malformed |
| Method | One of `GET, POST, PUT, PATCH, DELETE`; uppercase | Reject non-contract method |
| Path | `/` or ASCII unreserved segments, no percent-escapes, empty, or dot segments | Reject ambiguity |
| Query | Strictly parsed, unique keys post-decode, sorted, re-percent-encoded | Reject duplicates/invalid UTF-8/escapes |
| Content-Type | Literal `application/json` for this fixture | Reject out-of-contract media types |
| Timestamp | Unix epoch **UTC seconds** without leading zeros | Reject malformed or out-of-window |
| Nonce | `[A-Za-z0-9_-]{16,128}`, random and unique per credential | Reject malformed/replay |
| Body hash | SHA-256 of exact body bytes, including empty bodies | Invalid MAC if body altered |
| Signature | Full tag, lowercase hex, compared byte-wise mitigating timing leaks | Reject invalid MAC |

In the example, `MAX_AGE=300s`, `FUTURE_SKEW=60s`, with both bounds **inclusive**:

~~~text
now - 300s <= timestamp <= now + 60s
~~~

Timestamp alone only blocks overly old or far-future requests. A shared atomic nonce store across verifiers must claim nonces with a TTL sized so the same nonce cannot be accepted twice within the relevant window. Key rotation, revocation, and authorization still require dedicated tests.

### 4.3. Strict Canonical Query

Raw queries allow only ASCII unreserved characters, `+` (treated as a **literal plus**, not space), `%HH` escapes, `&` between pairs, and a single `=` separating key and value. Percent-decode **exactly once**, decode UTF-8 strictly, rejecting control bytes; decoded keys may contain only ASCII unreserved characters and **must not repeat**, including `a` and `%61`. Values may be valid UTF-8. Re-encode non-unreserved bytes as uppercase `%HH`; sort pairs by encoded key and join with `&`.

| Input | Canonical or Expected |
|---|---|
| `b=2&a=1` | `a=1&b=2` |
| `q=hello+world` | `q=hello%2Bworld` |
| `q=hello%20world` | `q=hello%20world` |
| `x=%2f` | `x=%2F` |
| `x=%252F` | `x=%252F`, **distinct from** `%2F` |
| `text=%C3%A9` | `text=%C3%A9` |
| `x=` | `x=` valid |
| `a=1&%61=2` | Reject duplicate after decode |
| `a=1&a=2` | Reject duplicate |
| `x=%G0`, `x=%C0%AF` | Reject malformed encoding |
| `x`, `=1`, `x=1&`, `a=1;b=2` | Reject syntax |
| `q=a b`, raw Unicode in query | Reject out-of-contract raw character |

Example bounds: max raw/canonical query 4096 chars, max 64 pairs, max decoded key 128 bytes, max decoded value 1024 bytes; max path 1024 chars; max body **1 MiB**. These bounds are part of the contract; never alter them silently on a single server node.

### 4.4. Body, Headers, and Gateway

The body is signed via SHA-256 of the **exact bytes verified by the verifier and consumed by the handler**. Never hash a re-serialized JSON DTO because whitespace, property order, escaping, and numeric formatting can differ; never omit the body digest just because the body is empty. The SHA-256 of an empty body serves as a handy golden vector:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

Content type is bound into the signed string. If a real API relies on `Host`, authority, tenant headers, or media-type parameters for routing or content interpretation, you must **add them to the signing contract or an equivalent trust boundary**. This sample does not protect arbitrary headers automatically.

Before constructing canonical bytes, the HTTP adapter must reject duplicate signed headers, values containing CR/LF, disallowed methods, and paths/queries altered outside the contract. In HTTP/2, `:path` and `:authority` differ syntactically from HTTP/1.1 start-lines; both sides must agree on canonical fields **by protocol semantics** rather than assuming identical raw HTTP start-lines.

## 5. Test Plan and Oracles

### 5.1. Contract Matrix

| Code | Scenario | Oracle |
|---|---|---|
| CT-01 | Valid request with valid HMAC and active key | 204 on allowed fixture |
| CT-02 | Reorder unique query keys keeping canonically equivalent signature | 204 |
| CT-03 | Modify `amount` in body post-signing, before first send | 401 due to invalid MAC |
| CT-04 | Modify `currency` in raw query keeping old signature | 401 due to invalid MAC |
| CT-05 | `+` vs. `%20` in query | Distinct canonical forms, cannot share HMAC |
| CT-06 | `%2f` vs. `%2F` | Identical canonical form |
| CT-07 | Duplicate query keys after decode | Rejected before business handler |
| CT-08 | Malformed percent/UTF-8 and anomalous path | Rejected cleanly, no unhandled 500 |
| CT-09 | Timestamp just past `MAX_AGE`, **validly re-signed** | 401, freshness rejection |
| CT-10 | Timestamp past `FUTURE_SKEW`, validly re-signed | 401 |
| CT-11 | Same nonce/HMAC sent twice | First 204, second 401 |
| CT-12 | Two requests with same nonce hit two verifiers concurrently | At most one 204 |
| CT-13 | Disallowed algorithm or key policy mismatch | 401 |
| CT-14 | Revoked key, valid HMAC with fresh timestamp/nonce | 401 |
| CT-15 | Valid HMAC yet client lacks permission on resource | 403 |
| CT-16 | Gateway rewrites signed query/body/header characters | Rejected or preserves canonical bytes per contract |
| CT-17 | Nonce store unable to claim | Fail closed; zero side effects |
| CT-18 | Body/query/header exceeds limits | Bounded rejection, no exhaustion |

Distinguish **wire status codes** from **internal reasons**. In this example contract, 401 denotes authentication failure, 403 denotes authorization failure, and 204 denotes an allowed fixture. Another implementation might return 400 for malformed requests or 503 for nonce store outages; if so, codify that in the test contract rather than collapsing every error into 401 arbitrarily.

### 5.2. Avoiding Three Critical False Positives

1. **Replay masking missing body binding:** If you send an accepted original request, then mutate the body and resend it, the already-used nonce can reject the request even if the HMAC **does not cover the body**. CT-03 must sign the original, mutate the body **before the first send** with a fresh nonce.
2. **Signature mismatch masking freshness:** If you edit the timestamp header of a signed request while keeping the old signature, `401` comes from invalid MAC rather than expired timestamp. CT-09/10 must **re-sign for the test timestamp**.
3. **Timestamp/signature masking key revocation:** To prove key revocation, requests must be validly signed with the old secret, using a valid timestamp and fresh nonce. An expired request does not prove revocation propagated across verifiers.

### 5.3. Separating Golden Vectors from HTTP Tests

Offline tests should run on every commit without live networks or wall clocks. HTTP contract tests run against provisioned sandboxes and stable gateway policies. In CI, if staging URL/credentials are missing, **fail the integration job loudly**; never silently skip all tests and report compatibility passed.

## 6. Java 17: Independent Contract-Compliant Test Signer

This reference code belongs **in the test project**, importing zero server canonicalization libraries. It builds the exact 11 signed lines, parses queries strictly, hashes exact body bytes with SHA-256, and signs with HMAC-SHA256. Having client and server implement the contract independently surfaces compatibility bugs; a strong test still needs golden vectors computed and verified by a second independent source.

**`ContractV1.java`**

~~~java
package example.contract;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.StringJoiner;
import java.util.TreeMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ContractV1 {
    private ContractV1() {}

    public static final int MAX_BODY_BYTES = 1_048_576;
    public static final int MAX_QUERY_CHARS = 4_096;
    public static final int MAX_QUERY_PAIRS = 64;
    private static final String HEX = "0123456789ABCDEF";
    private static final Set<String> METHODS =
            Set.of("GET", "POST", "PUT", "PATCH", "DELETE");

    public record Input(
            String keyId, String method, String path, String rawQuery,
            String contentType, String timestamp, String nonce, byte[] body) {

        public Input {
            body = Objects.requireNonNull(body, "body").clone();
        }

        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    public static byte[] canonicalBytes(Input input) {
        Objects.requireNonNull(input, "input");
        token(input.keyId(), "[A-Za-z0-9_-]{1,64}", "keyId");
        token(input.nonce(), "[A-Za-z0-9_-]{16,128}", "nonce");

        if (input.method() == null || !METHODS.contains(input.method())) {
            throw new IllegalArgumentException("invalid_method");
        }
        validPath(input.path());

        if (!"application/json".equals(input.contentType())) {
            throw new IllegalArgumentException("invalid_content_type");
        }
        String timestamp = input.timestamp();
        if (timestamp == null
                || !timestamp.matches("0|[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("invalid_timestamp");
        }
        try {
            Long.parseLong(timestamp);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("invalid_timestamp", ex);
        }

        byte[] body = input.body();
        if (body.length > MAX_BODY_BYTES) {
            throw new IllegalArgumentException("body_too_large");
        }

        String canonicalQuery = canonicalQuery(input.rawQuery());
        String bodyHash = sha256Hex(body);

        String canonical = String.join("\n",
                "HMAC-HTTP-REQUEST",
                "hmac-v1",
                "HMAC-SHA256",
                input.keyId(),
                input.method(),
                input.path(),
                canonicalQuery,
                input.contentType(),
                timestamp,
                input.nonce(),
                bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static String sign(byte[] secret, Input input) {
        Objects.requireNonNull(secret, "secret");
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return HexFormat.of().formatHex(mac.doFinal(canonicalBytes(input)));
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC-SHA256 unavailable", ex);
        }
    }

    public static String sha256Hex(byte[] body) {
        try {
            return HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(body));
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    private static void validPath(String path) {
        if (path == null || path.length() > 1_024
                || !path.matches(
                    "/(?:[A-Za-z0-9._~-]+(?:/[A-Za-z0-9._~-]+)*)?")) {
            throw new IllegalArgumentException("invalid_path");
        }
        for (String segment : path.split("/", -1)) {
            if (segment.equals(".") || segment.equals("..")) {
                throw new IllegalArgumentException("dot_segment");
            }
        }
    }

    private static void token(String value, String regex, String name) {
        if (value == null || !value.matches(regex)) {
            throw new IllegalArgumentException("invalid_" + name);
        }
    }

    public static String canonicalQuery(String rawQuery) {
        if (rawQuery == null || rawQuery.isEmpty()) {
            return "";
        }
        if (rawQuery.length() > MAX_QUERY_CHARS) {
            throw new IllegalArgumentException("query_too_long");
        }

        String[] pairs = rawQuery.split("&", -1);
        if (pairs.length > MAX_QUERY_PAIRS) {
            throw new IllegalArgumentException("too_many_pairs");
        }

        Set<String> seenKeys = new HashSet<>();
        Map<String, String> encoded = new TreeMap<>();

        for (String pair : pairs) {
            int separator = pair.indexOf('=');
            if (separator <= 0) {
                throw new IllegalArgumentException("invalid_pair");
            }

            String key = decode(pair.substring(0, separator), 128);
            String value = decode(pair.substring(separator + 1), 1_024);
            if (!key.matches("[A-Za-z0-9_.~-]+")) {
                throw new IllegalArgumentException("invalid_key");
            }
            if (!seenKeys.add(key)) {
                throw new IllegalArgumentException("duplicate_key");
            }

            encoded.put(encode(key), encode(value));
        }

        StringJoiner joiner = new StringJoiner("&");
        for (var entry : encoded.entrySet()) {
            joiner.add(entry.getKey() + "=" + entry.getValue());
        }
        String canonical = joiner.toString();
        if (canonical.length() > MAX_QUERY_CHARS) {
            throw new IllegalArgumentException("canonical_query_too_long");
        }
        return canonical;
    }

    private static String decode(String raw, int maxBytes) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();

        for (int i = 0; i < raw.length();) {
            char ch = raw.charAt(i);
            if (ch == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException("bad_percent");
                }
                int hi = fromHex(raw.charAt(i + 1));
                int lo = fromHex(raw.charAt(i + 2));
                if (hi < 0 || lo < 0) {
                    throw new IllegalArgumentException("bad_percent");
                }
                out.write((hi << 4) | lo);
                i += 3;
            } else if (ch < 128 && (unreserved(ch) || ch == '+')) {
                // URI query: literal '+' is NOT a space.
                out.write(ch);
                i++;
            } else {
                throw new IllegalArgumentException("invalid_raw_character");
            }
            if (out.size() > maxBytes) {
                throw new IllegalArgumentException("component_too_long");
            }
        }

        byte[] bytes = out.toByteArray();
        for (byte b : bytes) {
            int u = b & 0xFF;
            if (u < 0x20 || u == 0x7F) {
                throw new IllegalArgumentException("control_byte");
            }
        }

        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes)).toString();
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException("invalid_utf8", ex);
        }
    }

    private static String encode(String decoded) {
        StringBuilder out = new StringBuilder();
        for (byte b : decoded.getBytes(StandardCharsets.UTF_8)) {
            int u = b & 0xFF;
            if (unreserved(u)) {
                out.append((char) u);
            } else {
                out.append('%')
                        .append(HEX.charAt(u >>> 4))
                        .append(HEX.charAt(u & 0x0F));
            }
        }
        return out.toString();
    }

    private static boolean unreserved(int c) {
        return (c >= 'A' && c <= 'Z')
                || (c >= 'a' && c <= 'z')
                || (c >= '0' && c <= '9')
                || c == '-' || c == '.' || c == '_' || c == '~';
    }

    private static int fromHex(char ch) {
        if (ch >= '0' && ch <= '9') return ch - '0';
        if (ch >= 'a' && ch <= 'f') return ch - 'a' + 10;
        if (ch >= 'A' && ch <= 'F') return ch - 'A' + 10;
        return -1;
    }
}
~~~

### 6.1. Limitations of the Reference Signer

- `ContractV1` is a **test fixture**, not an HTTP adapter. It **does not** read raw HTTP start-lines, check for duplicate signed headers, or verify the gateway preserved the raw request-target.
- `sign(...)` uses a test secret; the server still must look up the active credential and check allowlists, freshness, atomic nonces, and principal resolution.
- The body is cloned inside `Input` to prevent mutating the byte array post-construction. Real adapters/handlers must still guarantee they process the **exact verified bytes**.
- The query parser intentionally rejects certain HTTP-valid URLs, such as repeated keys or Unicode paths, because this sample contract omits them. Never relax the test parser for a single client without versioning the contract.
- Generating both signature and expected signature in Java alone does not prove cross-platform compatibility; add golden vectors produced **independently of this production/test signer**.

## 7. JUnit 5 Offline Contract Tests

These tests require no server, Redis, or internet. They pin the **structure and semantics of canonical bytes**, construct positive/negative variants, and property-test query sorting. They run on every pull request once placed in a Java 17 project with JUnit Jupiter.

**`ContractV1OfflineTest.java`**

~~~java
package example.contract;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class ContractV1OfflineTest {
    // Fixture ONLY; never use as a production secret.
    private static final byte[] TEST_SECRET =
            "contract-test-fixture-secret-not-production"
                    .getBytes(StandardCharsets.UTF_8);

    private static ContractV1.Input fixture(String query, String body) {
        return new ContractV1.Input(
                "sandbox-key-1",
                "POST",
                "/contract-test/orders",
                query,
                "application/json",
                "1795834800",
                "nonce-contract-000001",
                body.getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void exactElevenLinesIncludingEmptyBodyDigest() {
        String canonical = new String(
                ContractV1.canonicalBytes(fixture("b=2&a=1", "")),
                StandardCharsets.UTF_8);
        String[] lines = canonical.split("\n", -1);

        assertEquals(11, lines.length);
        assertEquals("HMAC-HTTP-REQUEST", lines[0]);
        assertEquals("hmac-v1", lines[1]);
        assertEquals("HMAC-SHA256", lines[2]);
        assertEquals("sandbox-key-1", lines[3]);
        assertEquals("POST", lines[4]);
        assertEquals("/contract-test/orders", lines[5]);
        assertEquals("a=1&b=2", lines[6]);
        assertEquals("application/json", lines[7]);
        assertEquals("1795834800", lines[8]);
        assertEquals("nonce-contract-000001", lines[9]);
        assertEquals(
                "e3b0c44298fc1c149afbf4c8996fb924"
                + "27ae41e4649b934ca495991b7852b855",
                lines[10]);
        assertFalse(canonical.endsWith("\n"));
    }

    @Test
    void noQueryRetainsItsEmptyLine() {
        String canonical = new String(
                ContractV1.canonicalBytes(fixture(null, "")),
                StandardCharsets.UTF_8);
        String[] lines = canonical.split("\n", -1);

        assertEquals(11, lines.length);
        assertEquals("", lines[6]);
        assertEquals("application/json", lines[7]);
    }

    @Test
    void reversedUniqueParametersHaveSameCanonicalBytes() {
        assertArrayEquals(
                ContractV1.canonicalBytes(fixture("b=2&a=1", "x")),
                ContractV1.canonicalBytes(fixture("a=1&b=2", "x")));
    }

    @Test
    void plusAndSpaceDifferWhileHexCaseDoesNot() {
        assertEquals("q=a%2Bb",
                ContractV1.canonicalQuery("q=a+b"));
        assertEquals("q=a%20b",
                ContractV1.canonicalQuery("q=a%20b"));
        assertNotEquals(
                ContractV1.canonicalQuery("q=a+b"),
                ContractV1.canonicalQuery("q=a%20b"));
        assertEquals(
                ContractV1.canonicalQuery("x=%2f"),
                ContractV1.canonicalQuery("x=%2F"));
    }

    @Test
    void decodingMustHappenExactlyOnce() {
        assertEquals("x=%252F",
                ContractV1.canonicalQuery("x=%252F"));
        assertEquals("x=%2F",
                ContractV1.canonicalQuery("x=%2F"));
    }

    @Test
    void duplicateKeysAfterDecodeAreRejected() {
        for (String raw : List.of(
                "role=user&role=admin",
                "a=1&%61=2")) {
            assertThrows(IllegalArgumentException.class,
                    () -> ContractV1.canonicalQuery(raw), raw);
        }
    }

    @Test
    void malformedInputsAreRejected() {
        for (String raw : List.of(
                "a", "=1", "a=1&", "a=1&&b=2",
                "x=%", "x=%G0", "x=%C0%AF", "x=%FF",
                "x=%00", "x=%0D%0A", "x=a b",
                "x=1;admin=true", "x=a=b", "q=é")) {
            assertThrows(IllegalArgumentException.class,
                    () -> ContractV1.canonicalQuery(raw), raw);
        }
    }

    @Test
    void tamperedBodyCannotReuseSignedTag() {
        String original = ContractV1.sign(TEST_SECRET,
                fixture("currency=VND", "{\"amount\":100000}"));
        String tampered = ContractV1.sign(TEST_SECRET,
                fixture("currency=VND", "{\"amount\":900000}"));

        assertNotEquals(original, tampered);
        assertEquals(64, original.length());
    }

    @Test
    void tamperedQueryCannotReuseSignedTag() {
        assertNotEquals(
                ContractV1.sign(TEST_SECRET,
                        fixture("currency=VND", "{\"amount\":100000}")),
                ContractV1.sign(TEST_SECRET,
                        fixture("currency=USD", "{\"amount\":100000}")));
    }

    @Test
    void rejectsInvalidPathAndOversizeBody() {
        for (String path : List.of(
                "/a/../admin", "//admin", "/orders/",
                "/orders/%2F", "/a?b=1")) {
            var bad = new ContractV1.Input(
                    "sandbox-key-1", "POST", path, "",
                    "application/json", "1795834800",
                    "nonce-contract-000001", new byte[0]);
            assertThrows(IllegalArgumentException.class,
                    () -> ContractV1.canonicalBytes(bad), path);
        }

        var tooLarge = new ContractV1.Input(
                "sandbox-key-1", "POST", "/contract-test/orders", "",
                "application/json", "1795834800",
                "nonce-contract-000001",
                new byte[ContractV1.MAX_BODY_BYTES + 1]);
        assertThrows(IllegalArgumentException.class,
                () -> ContractV1.canonicalBytes(tooLarge));
    }

    @Test
    void queryPermutationsRemainEquivalentWithFixedSeed() {
        Random random = new Random(0x5EEDL);
        String[] values = {"", "1", "%7e", "%2F", "+", "%C3%A9"};

        for (int iteration = 0; iteration < 1_000; iteration++) {
            List<String> pairs = new ArrayList<>();
            int count = 1 + random.nextInt(12);
            for (int i = 0; i < count; i++) {
                pairs.add("k" + i + "="
                        + values[random.nextInt(values.length)]);
            }

            String canonical = ContractV1.canonicalQuery(
                    String.join("&", pairs));
            Collections.shuffle(pairs, random);
            String permuted = String.join("&", pairs);
            assertEquals(canonical,
                    ContractV1.canonicalQuery(permuted),
                    "iteration=" + iteration);
            assertEquals(canonical,
                    ContractV1.canonicalQuery(canonical),
                    "idempotence failed");
        }
    }
}
~~~

### 7.1. Adding Truly Independent Golden Vectors

`exactElevenLinesIncludingEmptyBodyDigest` pins structure, yet the test signer could still share an HMAC bug with a server copying the same logic. Therefore, maintain **a vector set verified separately by both client and server teams**. Each vector should record:

~~~json
{
  "contract": "hmac-v1",
  "description": "POST with two sorted unique query parameters",
  "method": "POST",
  "path": "/contract-test/orders",
  "rawQuery": "orderId=o-123&currency=VND",
  "canonicalQuery": "currency=VND&orderId=o-123",
  "contentType": "application/json",
  "timestamp": "1795834800",
  "nonce": "nonce-contract-000001",
  "bodyUtf8": "{\"amount\":100000}",
  "canonicalUtf8Lines": 11,
  "canonicalHex": "<populate-from-independent-reference>",
  "expectedHmacHex": "<populate-from-independent-reference>"
}
~~~

This is an **illustrative schema**; placeholders must not be treated as runnable expected values. In final submissions, replace them with canonical byte hex and expected HMAC computed from a **test-only dummy secret**, document the independent generation method, and use `assertArrayEquals` on canonical bytes and `assertEquals` on HMAC. Without approved independent vectors, mark **BLOCKED: MISSING_GOLDEN_VECTOR** rather than claiming the contract is verified.

## 8. JUnit 5 HTTP Black-Box Contract Tests Through the Gateway

At this tier, tests **never import the server's verifier or security filter**. They sign requests with `ContractV1` inside the test project and transmit real HTTP requests through the staging gateway. The server must implement the contract independently and expose non-mutating fixture endpoints.

### 8.1. Environment Variables and Fixture Routes

~~~text
HMAC_CONTRACT_BASE_URL=https://staging-api.example.test
HMAC_CONTRACT_KEY_ID=sandbox-key-1
HMAC_CONTRACT_KEY_HEX=<hex-of-test-only-secret>
~~~

These values are placeholders. In CI, retrieve them from a secure secret store; **never commit real secrets into Markdown, source code, logs, pipeline reports, or terminal history**. Provision `sandbox-key-1` with `hmac-v1/HMAC-SHA256`, authorized for `POST /contract-test/orders` (returning **204**) yet unauthorized for `POST /contract-test/forbidden` (returning **403** when authN passes). AuthN failures return **401** per the sample contract. If a real API maps statuses differently, align the **contract first** rather than editing assertions just to go green.

### 8.2. Java 17 HTTP Test Harness

**`HmacWireContractIT.java`**

~~~java
package example.contract;

import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class HmacWireContractIT {
    private static final HttpClient HTTP = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5)).build();

    private static String env(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing test config: " + name);
        }
        return value;
    }

    private static String baseUrl() {
        String base = env("HMAC_CONTRACT_BASE_URL");
        return base.endsWith("/")
                ? base.substring(0, base.length() - 1) : base;
    }

    private static byte[] secret() {
        return HexFormat.of().parseHex(env("HMAC_CONTRACT_KEY_HEX"));
    }

    private static String keyId() {
        return env("HMAC_CONTRACT_KEY_ID");
    }

    private static String nonce() {
        return UUID.randomUUID().toString().replace("-", "");
    }

    private static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private static HttpRequest signedRequest(
            String path, String wireQuery, String signedQuery,
            byte[] signedBody, byte[] sentBody, long timestamp,
            String nonce, String wireAlgorithm) {
        var fixture = new ContractV1.Input(
                keyId(), "POST", path, signedQuery,
                "application/json", Long.toString(timestamp),
                nonce, signedBody);
        String signature = ContractV1.sign(secret(), fixture);
        String uri = baseUrl() + path
                + (wireQuery == null ? "" : "?" + wireQuery);

        return HttpRequest.newBuilder(URI.create(uri))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("X-HMAC-Version", "hmac-v1")
                .header("X-HMAC-Key-Id", keyId())
                .header("X-HMAC-Algorithm", wireAlgorithm)
                .header("X-HMAC-Timestamp", Long.toString(timestamp))
                .header("X-HMAC-Nonce", nonce)
                .header("X-HMAC-Signature", signature)
                .POST(HttpRequest.BodyPublishers.ofByteArray(sentBody))
                .build();
    }

    private static HttpRequest orders(
            String wireQuery, String signedQuery,
            byte[] signedBody, byte[] sentBody,
            long timestamp, String nonce, String wireAlgorithm) {
        return signedRequest("/contract-test/orders",
                wireQuery, signedQuery, signedBody, sentBody,
                timestamp, nonce, wireAlgorithm);
    }

    private static int status(HttpRequest request) throws Exception {
        return HTTP.send(
                request, HttpResponse.BodyHandlers.discarding())
                .statusCode();
    }

    @Test
    void validHmacThroughGateway() throws Exception {
        byte[] body = utf8("{\"amount\":100000}");
        long now = Instant.now().getEpochSecond();
        assertEquals(204, status(orders(
                "currency=VND&orderId=o-123",
                "currency=VND&orderId=o-123",
                body, body, now, nonce(), "HMAC-SHA256")));
    }

    @Test
    void reorderedQueryCanBeEquivalent() throws Exception {
        byte[] body = utf8("{\"amount\":100000}");
        long now = Instant.now().getEpochSecond();
        assertEquals(204, status(orders(
                "orderId=o-123&currency=VND",
                "currency=VND&orderId=o-123",
                body, body, now, nonce(), "HMAC-SHA256")));
    }

    @Test
    void changedBodyBeforeFirstSendIsRejected() throws Exception {
        byte[] original = utf8("{\"amount\":100000}");
        byte[] tampered = utf8("{\"amount\":900000}");
        long now = Instant.now().getEpochSecond();

        assertEquals(401, status(orders(
                "currency=VND&orderId=o-123",
                "currency=VND&orderId=o-123",
                original, tampered, now, nonce(), "HMAC-SHA256")));
    }

    @Test
    void changedQueryWithOldSignatureIsRejected() throws Exception {
        byte[] body = utf8("{\"amount\":100000}");
        long now = Instant.now().getEpochSecond();

        assertEquals(401, status(orders(
                "currency=USD&orderId=o-123",
                "currency=VND&orderId=o-123",
                body, body, now, nonce(), "HMAC-SHA256")));
    }

    @Test
    void expiredTimestampWithValidHmacIsRejected() throws Exception {
        byte[] body = utf8("{\"amount\":100000}");
        long expired = Instant.now().minusSeconds(360).getEpochSecond();

        // Signature is computed FOR the expired timestamp.
        assertEquals(401, status(orders(
                "currency=VND&orderId=o-123",
                "currency=VND&orderId=o-123",
                body, body, expired, nonce(), "HMAC-SHA256")));
    }

    @Test
    void sameRequestIsRejectedOnSecondAttempt() throws Exception {
        byte[] body = utf8("{\"amount\":100000}");
        HttpRequest request = orders(
                "currency=VND&orderId=o-123",
                "currency=VND&orderId=o-123",
                body, body, Instant.now().getEpochSecond(),
                nonce(), "HMAC-SHA256");

        assertEquals(204, status(request));
        assertEquals(401, status(request));
    }

    @Test
    void unknownAlgorithmIsNotAllowed() throws Exception {
        byte[] body = utf8("{\"amount\":100000}");
        assertEquals(401, status(orders(
                "currency=VND&orderId=o-123",
                "currency=VND&orderId=o-123",
                body, body, Instant.now().getEpochSecond(),
                nonce(), "none")));
    }

    @Test
    void validHmacWithoutPermissionIsForbidden() throws Exception {
        byte[] body = utf8("{\"probe\":true}");
        assertEquals(403, status(signedRequest(
                "/contract-test/forbidden", null, null,
                body, body, Instant.now().getEpochSecond(),
                nonce(), "HMAC-SHA256")));
    }

    @Test
    void concurrentDuplicateNonceIsAcceptedOnlyOnce()
            throws Exception {
        byte[] body = utf8("{\"amount\":100000}");
        HttpRequest request = orders(
                "currency=VND&orderId=o-123",
                "currency=VND&orderId=o-123",
                body, body, Instant.now().getEpochSecond(),
                nonce(), "HMAC-SHA256");

        CompletableFuture<Integer> first = HTTP.sendAsync(
                request, HttpResponse.BodyHandlers.discarding())
                .thenApply(HttpResponse::statusCode);
        CompletableFuture<Integer> second = HTTP.sendAsync(
                request, HttpResponse.BodyHandlers.discarding())
                .thenApply(HttpResponse::statusCode);
        CompletableFuture.allOf(first, second).join();

        List<Integer> results = List.of(first.join(), second.join());
        assertEquals(1L, results.stream()
                .filter(code -> code == 204).count());
        assertEquals(1L, results.stream()
                .filter(code -> code == 401).count());
    }
}
~~~

### 8.3. What This HTTP Test Code Does **Not** Yet Prove

**This code uses the live clock** to produce valid timestamps. Before running, CI runners and verifiers must share UTC/NTP sync; unit tests for boundaries should inject `Clock.fixed(...)` into the server rather than calling `Thread.sleep` hoping to hit exact `now - 300`.

**The concurrency test** fires only two concurrent requests. Both might hit the same instance and **do not prove** nonce store atomicity across regions. Staging infrastructure needs routing/tracing across two independent verifiers, multiple runs, and nonce-store inspection.

**Java `HttpClient`** validates URI/header syntax and therefore cannot emit every malformed request-target or duplicate header you must test. Bad percent-escapes, newline injections, and header coalescing require a harness able to send raw wire bytes to an authorized gateway/test proxy while capturing the actual bytes on the wire. Never treat an untestable input as a "passing" test.

**Authorization tests must carry a valid signature for the forbidden path.** Signing the allowed path and altering it to the forbidden path yields a `401` HMAC error, proving nothing about authorization. That is why `validHmacWithoutPermissionIsForbidden` signs the forbidden path directly.

**Never log HMAC secrets or full signatures.** When debugging, record request ID, contract version, build/gateway version, internal reason, and canonical hash on non-sensitive fixtures.

## 9. Advanced Staging Contract Scenarios

The black-box HTTP tests in Section 8 cover the primary paths. Production readiness also requires testing policies, recovery, and post-gateway payload handling. Use **approved admin test fixtures and fault injection** for these scenarios—never modify production credentials, traffic, or services directly.

### 9.1. Key Rotation and Revocation

Test sequence:

1. Provision two sandbox credentials for the same client: `key-old` and `key-new`, each with a **distinct secret** and registered algorithm.
2. Within the planned, approved overlap window, sign two requests with **separate** timestamps and nonces. Verify both succeed on the allowed route.
3. Transition `key-old` to `REVOKED` via the test admin API (never share key fixtures with production).
4. **Sign a brand-new request using the old secret**, current timestamp, and unused nonce. Expect a **credential** rejection rather than timestamp/replay failure.
5. Sign a new request with `key-new`; confirm it still succeeds with unchanged resource/tenant permissions.
6. Repeat across all gateways, verifiers, and regions; measure delay between control-plane revocation and data-plane rejection.
7. If stale caches appear, flag a **revocation propagation** defect rather than "fixing" it by rolling back the revoked key.

If a key is compromised, do not maintain a planned rotation overlap: isolate the client, revoke the exposed secret immediately, and issue fresh credentials over a trusted channel.

### 9.2. Algorithm and Version Downgrade

Send requests with validly signed or intentionally conflicting metadata:

| Scenario | Expectation |
|---|---|
| `key-old` provisioned only for `HMAC-SHA256`, wire says `HMAC-SHA512` | Reject per-key policy |
| Wire algorithm `none`, `HMAC-SHA1`, alias, or whitespace-padded value | Reject via global allowlist/syntax |
| `X-HMAC-Version: hmac-v0` while credential allows only `hmac-v1` | Reject |
| Client sends `hmac-v2` yet HMAC used v1 format | Reject; no silent fallback |
| Try every algorithm/canonical format against the same secret until tag matches | **Must never exist** in the verifier |
| Revoked key with valid HMAC under old format | Reject credential |

Version and algorithm must be **bound in canonical bytes** and cross-checked against credential metadata. Supporting two algorithms in the global allowlist does not allow a client to pick either arbitrarily for a given key.

### 9.3. Gateway Normalization and Parser Differentials

Send the same fixture set down two paths: **direct-to-verifier in staging** and **via staging gateway**. Record canonical digests at the client, gateway (if applicable), and verifier alongside the actual values received by the business handler.

| Variant | What to Measure |
|---|---|
| Reordering unique query keys | HMAC stays valid if canonical equivalence is permitted by contract |
| Query `a=1&%61=2` | Rejected even if framework selects first/last |
| `q=hello+world` vs. `q=hello%20world` | Different meanings and MACs per contract |
| `%2F` vs. `%252F` | Decoded exactly once |
| `Content-Type` header normalized or altered | Bound to the effective representation consumed by handler |
| HTTP/1.1 ↔ HTTP/2, forwarded headers | Routing, authority, and signed metadata agree |
| Body gzip-decompressed or JSON re-serialized | Never process a representation differing from signed bytes |
| URL path normalization `/a/../admin`, encoded slashes | Rejected per path policy; no route confusion |

If a request carries a valid HMAC yet the handler observes a semantically different body or query than the verifier, that is a **security correctness bug** even if all basic MAC tests pass. Real APIs performing tenant routing via `Host` must sign authority or enforce a proven trust boundary; this sample contract does not protect `Host` automatically.

### 9.4. Nonce Store Failures, Retries, and Idempotency

- **Atomic concurrency:** two requests sharing `keyId+nonce` with valid HMACs and timestamps must succeed at most once, even across distinct nodes.
- **Dependency outage:** inject timeouts into the nonce store. The verifier must **fail closed**; never fall back to per-pod in-memory caches or run side effects.
- **TTL:** nonces must persist across the full freshness window plus clock-drift margin; TTLs must never expire early while timestamps stay valid, opening a replay hole.
- **Retries:** replaying the identical request with the same nonce may be rejected. Safe business retries require an `Idempotency-Key` and transaction result store bound to principal and request; **never** turn nonces into reusable tokens.
- **Replay across rotation:** nonce scope comes from verified credential/client policy; never let renaming `keyId` while reusing secrets or vague scoping create a bypass.

An illustrative Redis atomic claim command:

~~~text
SET hmac:nonce:<verified-credential-scope>:<nonce-digest> 1 NX EX 600
~~~

The 600-second TTL is only an example. Actual values depend on request age limits, future skew, clock drift, and multi-region synchronization. The command must execute in a shared state domain; splitting `GET` then `SET` into two calls is a race-condition anti-pattern.

## 10. Designing Reproducible CI Tests

### 10.1. Separating Two Execution Tiers

**Tier A — Offline, run on every PR:** Compile Java 17, JUnit Jupiter; run `ContractV1OfflineTest`, golden byte vectors, malformed/duplicate query tests, and fixed-seed property tests. Requires zero network access and zero secrets outside safe published test fixtures.

**Tier B — Integration, run against provisioned sandbox:** Execute `HmacWireContractIT` through the gateway using CI secrets, a limited-scope fixture client, and non-mutating fixture routes. In Maven, `*IT` classes typically run under **Failsafe** when configured for `integration-test`/`verify`; in Gradle, configure a dedicated `integrationTest` source set/task. Never assume standard unit-test commands pick up `*IT` automatically.

Illustrative commands for a **properly configured project** (not executed during this writing step):

~~~bash
# Maven: offline JUnit tests per Surefire config
mvn -Dtest=ContractV1OfflineTest test

# Maven: integration if Failsafe is configured for *IT
mvn verify

# Gradle equivalent if project defines an integrationTest task
./gradlew test integrationTest
~~~

If `HMAC_CONTRACT_BASE_URL`, `HMAC_CONTRACT_KEY_ID`, or `HMAC_CONTRACT_KEY_HEX` is unset, staging tests must **fail fast** with a clear configuration error. Never mark the entire integration suite `@Disabled` or silently skip it and report CI green.

### 10.2. Test Data, State Isolation, and Avoiding Flakiness

- Generate a **fresh nonce per case**; reuse the exact request and nonce intentionally only when testing replay.
- Use non-sensitive test data; never reuse production secrets; never log HMAC signatures or production canonical payloads.
- Distinguish **fixed-clock unit tests** from **live-clock integration tests**. In HTTP tests, choose timestamps safely inside boundaries so network jitter doesn't cause false failures.
- Never target real transaction-creating endpoints; sandbox handlers can return `204` without persisting anything, or reset fixtures keyed by test run ID.
- Isolate sandbox clients per pipeline if parallel runs share nonce/credential stores, preventing one job from revoking a credential mid-run for another.
- Verify environment preconditions before running: policy version, gateway build, sandbox key status, clock sync, and nonce store health.
- Save seeds/minimized failing inputs for fuzz tests, failure request IDs, and test correlation IDs—never secrets or full signatures.
- Run concurrency/fault tests in dedicated resource-controlled jobs; a single `204`/`401` on one pod never proves multi-region atomicity.

### 10.3. Sample Contract Test Report

~~~text
Contract suite: HMAC Request Authentication v1
Environment: staging
Change/build: <build-id>
Client fixture: sandbox-client
Gateway build: <gateway-build-id>
Verifier build: <verifier-build-id>
Credential policy version: <policy-version>
Nonce cluster: <test-cluster-alias>
Clock basis: UTC / NTP verified
Offline vectors: <passed>/<total>
HTTP black-box cases: <passed>/<total>
Multi-instance replay probes: <passed>/<total>
Revocation propagation: <measured-and-verified>
Authorization negative tests: <passed>/<total>
Open differences: <issue-ids>
Final decision: PASS / FAIL / BLOCKED
Evidence location: <restricted-test-report-reference>
~~~

Each test case should capture **ID, input category, expected behavior, actual behavior, internal reason (if available), request ID, verifier instance, gateway version**, and triage status. Avoid recording sensitive bodies, shared secrets, or full signatures in reports.

## 11. Definition of Done and Evaluation Rubric

A project is technically complete when all of the following are verified:

- [ ] Contract `hmac-v1` fully specifies **11 canonical lines**, UTF-8/LF, empty queries, exact HMAC tag encoding, and version/key/algorithm binding.
- [ ] **Independently computed** golden vectors include both canonical byte hex and expected HMAC tags from a test key.
- [ ] Offline JUnit tests cover valid/invalid inputs, post-decode duplicates, percent-encoding, Unicode, and resource bounds.
- [ ] HTTP black-box tests use a **signer decoupled from the server**, running live through a gateway of known build.
- [ ] Mutating body/query **before first send with a fresh nonce** fails due to invalid MAC, never conflated with replay.
- [ ] Expired/future timestamps are **validly re-signed** and rejected on freshness; boundary checks use fixed clocks.
- [ ] Concurrent replay tested across at least two verifiers sharing an atomic store; outages fail closed.
- [ ] Unknown/revoked credentials, algorithm mismatches, version downgrades, and key rotation are verified independently.
- [ ] Valid HMAC lacking principal permissions fails at **authorization**, never as a signature error.
- [ ] Gateway and handler interpret signed path/query/headers/body identically.
- [ ] Test suite separates offline/integration tiers, produces evidence, and contains zero production secrets.
- [ ] All discrepancies are tracked as issues/regression tests with owners and fixes.

Reference rubric (100 points total):

| Section | Points |
|---|---:|
| Clear canonical format spec, body/header/query policies | 20 |
| Independent golden vectors and comprehensive offline tests | 20 |
| Real HTTP black-box contract tests through gateway | 20 |
| Negative tests free from replay/signature/timestamp masking | 15 |
| Key rotation, atomic nonce, algorithm policy, and authZ | 15 |
| CI reproducibility, reporting/evidence, secret protection | 10 |

**Unacceptable:** a test suite that merely invokes a signer and verifier sharing the same implementation, or tests only `2xx` on a single happy-path request.

## 12. Extension Exercises and Review Questions

1. **Alternative parser:** Add a second client written in a language other than Java. Both clients must emit **identical canonical bytes** across a golden vector suite covering `%2f`, `%252F`, `+`, empty bodies, and UTF-8.
2. **Intentional fault injection:** Create a test verifier that omits the body digest from the canonical request. Run CT-03 to prove the test detects the amount mutation; if the test stays green, analyze how nonce/timestamp or fixture construction masked the bug.
3. **Proxy rewrite:** Configure the staging gateway to reorder queries and alter one signed header. Prove which variants remain contract-equivalent and which must be rejected.
4. **Key compromise:** Revoke the old key and sign a fresh request with the old secret. Measure propagation across all instances and inspect logs/traces without printing secrets.
5. **Policy evolution:** Design `hmac-v2` changing header canonicalization or allowing repeated query keys; build independent test vectors, per-key versioning, and a no-fallback v1 retirement plan.
6. **Authorization:** With a valid HMAC, attempt to access another tenant's resource. Explain why a valid signature cannot replace `PermissionEvaluator`, ACLs, or service-layer authorization policies.

**Conclusion:** Contract testing for HMAC is not simply "sign a string and see if the server returns 200". A trustworthy suite locks down the **byte-level canonical format**, pairs independent signers and verifiers, exercises both tampering and malformed requests, verifies freshness/nonce/credential lifecycles, measures consistency across proxies/gateways, and proves **authentication is never conflated with authorization**.
