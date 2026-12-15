# Known signature test: testing HMAC with a fixed expected signature

## 1. Problem statement and objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client sends an HTTP request with an **HMAC signature using a shared secret**. The server builds a **canonical request** according to a contract consisting of the HTTP method, URI/query, signed headers, and/or body digest, and then computes the HMAC itself to verify the signature. The authentication pipeline must also protect against replay using timestamp/nonce, accept the right key version during rotation, handle modifications across proxies/gateways, and finally separate **authentication** from **authorization**.

The hardest bugs to catch are usually not caused by a completely wrong HMAC algorithm, but by the client and server both believing they are signing "the same request" while differing by **a single byte**: whitespace, newline characters, percent encoding, query order, header name casing, or raw JSON body. A test that only checks "client A signs and server A verifies" can pass even when **both sides implement the signing contract incorrectly**.

A **Known signature test** (also called a *known-answer test*, KAT) addresses this weakness: with a **fixed key, input data, and algorithm**, the test compares the actual result against a **pre-established expected signature**, without recomputing the expected value using the very function under test.

This lesson belongs to the **Testing HMAC** chapter and focuses on the **Known signature test**. By the end of this lesson, learners can:

1. Distinguish pure HMAC test vectors from canonical HTTP request test vectors.
2. Use published HMAC-SHA256 results to verify key/byte/algorithm usage.
3. Construct an independent HTTP vector with method, URI, headers, body, SHA-256 digest, canonical bytes, and a fixed expected HMAC.
4. Write Java/JUnit 5 unit tests, rejection tests when **changing a single byte**, cross-language tests, and tests behind a proxy.
5. Separate signature failures from freshness, nonce replay, key rotation, and authorization failures so tests do not depend on wall-clock time.
6. Avoid "false-green tests" when expected values are computed by the code under test, when the request body is re-serialized, or when 401/403 responses are not classified properly.

> All keys in this lesson are **public test keys, not for production use**. Real system HMAC keys and signatures must not be logged, committed to test fixtures, or placed into public testing tools.

## 2. What must a known-answer test fix?

### 2.1. A vector is a byte-level contract

For HMAC, the output is determined by:

\[
\operatorname{HMAC}_{SHA256}(K,M)
\]

where `K` is the **key byte array** and `M` is the **message byte array**. HMAC-SHA256 produces 32 bytes (commonly represented as 64 hex characters or 44 padded Base64 characters). Changing a single byte of `K` or `M` typically results in a completely different signature.

A valuable test vector must explicitly specify:

| Component | Example | Why it must be fixed |
| --- | --- | --- |
| Algorithm | `HmacSHA256` | Avoids confusing a SHA-256 digest with HMAC-SHA256 |
| Key | UTF-8 or hex-encoded bytes | Text `"0b"` differs from byte `0x0b` |
| Message/canonical request | UTF-8 byte array with exact newline rules | Semantically equivalent JSON can still differ in bytes |
| Output encoding | Lowercase hex, no `0x` prefix | Prevents string comparison mismatches due to representation |
| Expected MAC | Constant independent of the code under test | Prevents bugs on both sides from canceling each other out |
| Signing protocol version | `HMAC-V1` | Helps detect contract changes during refactoring |

A complete test passes through two layers:

```mermaid
flowchart TD
    A["Independent vector: key bytes + message bytes"] --> B["HMAC-SHA256 implementation"]
    B --> C{"MAC matches fixed expected?"}
    C -- "No" --> D["Wrong algorithm, key, encoding, or MAC formatting"]
    C -- "Yes" --> E["HTTP vector: method + URI + header + body"]
    E --> F["Canonical request builder"]
    F --> G{"Canonical bytes match expected fixture?"}
    G -- "No" --> H["Wrong canonicalization"]
    G -- "Yes" --> I["HMAC-SHA256 over canonical bytes"]
    I --> J{"Signature matches expected fixture?"}
    J -- "No" --> K["Wrong key/signature encoding or integration"]
    J -- "Yes" --> L["Test verifier, timestamp, nonce, key, and authorization"]
```

**Do not confuse:**

- `SHA256(body)` is an ordinary digest of the body; it is **not** an HMAC signature.
- `HMAC_SHA256(key, canonicalRequest)` is the MAC that authenticates the message.
- The hex string `"6162"` is 4 ASCII bytes when used directly as UTF-8, whereas it is the hex representation of 2 bytes `0x61 0x62`.
- HMAC does not prevent replay on its own: a valid signature replayed later can still verify as matching if timestamp/nonce checks are missing.

### 2.2. Which test layers need independent expected values?

| Test layer | Input | Oracle (reference result) | Types of bugs detected |
| --- | --- | --- | --- |
| HMAC primitive | Standard key bytes + message bytes | Known MAC from an independent vector suite | Wrong `Mac`, key bytes, output encoding |
| Canonical builder | Defined method/path/query/header/body | Fixed canonical bytes | Wrong sorting, normalization, whitespace, newline, digest |
| Request signer | HTTP fixture + test key | Fixed known signature | Wrong integration of canonical + HMAC |
| HMAC verifier | HTTP request with signing headers | Accept/reject according to fixture | Mismatch, error handling, constant-time comparison |
| Security pipeline | Signed HTTP request + test policy | HTTP status, principal, authority | Filter order, 401/403, request body, proxy |
| Replay/key lifecycle | Frozen clock, nonce store, key registry | Specified outcome by state | Timestamp, nonce, rotation, revoked key |

A passing HMAC unit test **does not yet** prove that the servlet filter, reactive WebFilter, key rotation, or authorization is correct. Each layer must be tested and then integrated together.

## 3. Independent known HMAC-SHA256 vectors: RFC 4231

To test the HMAC primitive before introducing HTTP, you can use the **RFC 4231 HMAC-SHA-256 test vectors**. They are especially useful because the expected values are published and do not depend on the project's Java functions.

### 3.1. Test case 1: key is byte 0x0b repeated 20 times

```text
Algorithm : HMAC-SHA-256
Key bytes : 0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b
Data ASCII: Hi There
Data UTF-8: 4869205468657265
MAC hex   : b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

Here `0b` represents **a single byte in hex**, not the character string `"0b"`. Data is the 8 ASCII/UTF-8 bytes of `Hi There`, without a trailing newline.

### 3.2. Test case 2: key and message in ASCII

```text
Algorithm : HMAC-SHA-256
Key ASCII : Jefe
Data ASCII: what do ya want for nothing?
MAC hex   : 5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843
```

The two vectors above are used to **cross-check the algorithm**. If test case 1 fails while test case 2 passes, check hex key parsing and encoding. If both fail, review the algorithm, input variables, or output formatting.

### 3.3. JUnit 5 test verifying the primitive without self-computing expected values

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacSha256KnownAnswerTest {
    private static byte[] sign(byte[] key, byte[] data)
        throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(data);
    }

    @Test
    void rfc4231Case1() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        byte[] message =
            "Hi There".getBytes(StandardCharsets.UTF_8);

        String actual = HexFormat.of().formatHex(sign(key, message));
        assertEquals(
            "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7",
            actual
        );
    }

    @Test
    void rfc4231Case2() throws Exception {
        byte[] key = "Jefe".getBytes(StandardCharsets.US_ASCII);
        byte[] message = "what do ya want for nothing?"
            .getBytes(StandardCharsets.US_ASCII);

        String actual = HexFormat.of().formatHex(sign(key, message));
        assertEquals(
            "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843",
            actual
        );
    }
}
```

With Java 17+, `HexFormat` converts bytes to hex explicitly. Do not use `new String(macBytes)` to obtain the signature; a MAC is binary data that may contain bytes invalid under the chosen charset.

## 4. HTTP HMAC-V1 vector: complete contract with a fixed signature

Once the primitive is verified, the next step is testing **canonicalization**. Below is a vector **defined by this lesson**, not a mandatory canonical HTTP format for HTTP or RFC 4231. Implementers may use a different contract, but it must be fixed and versioned before testing.

### 4.1. Immutable input set

| Field | Value |
| --- | --- |
| Signature algorithm | HMAC-SHA256 |
| Body digest algorithm | SHA-256 |
| Key ID | `test-key-01` |
| Shared secret | UTF-8 text `test-only-hmac-shared-secret-v1` |
| Method | `POST` |
| Raw target | `/internal/orders?include=items&tenant=t1` |
| `Content-Type` | `application/json` |
| Timestamp | `2026-11-28T00:00:00Z` |
| Nonce | `nonce-test-0001` |
| Signature representation | Lowercase hex, exactly 64 characters |
| Text encoding | UTF-8, without BOM |
| Delimiter between canonical fields | `LF`, single byte `0A` |
| Trailing newline of canonical request | **None** |

Exact body (no extra whitespace, no `\n` appended after `}`):

```json
{"orderId":"ORD-1001","amount":100}
```

**Crucial:** This is the exact 35-byte UTF-8 JSON text in the vector; do not pretty-print the JSON, add spaces, reorder the two fields, or change `100` to `100.0` and expect the raw body digest to remain identical. When editing documentation, code blocks visually wrap onto lines, but **the body fixture contains no trailing newline**.

SHA-256 value of the **raw body bytes** above:

```text
7a12265ea4b81c4f9080c7a907150a32ca93083163b6874ef81232160dcb9b4f
```

### 4.2. Definition of the lesson's HMAC-V1 canonical request

Exactly 8 lines in order:

1. The literal string `HMAC-V1`.
2. Uppercase HTTP method `POST`.
3. **Raw path + raw query**, preserving `?` and the exact query order/encoding from the fixture.
4. `content-type:application/json`.
5. `x-hmac-key-id:test-key-01`.
6. `x-hmac-nonce:nonce-test-0001`.
7. `x-hmac-timestamp:2026-11-28T00:00:00Z`.
8. Body SHA-256 in lowercase hex as above.

Headers on lines 4–7 have **lowercase** names, sorted in the specified order, and **no whitespace before/after the colon** in the canonical representation. `X-Hmac-Signature` is not part of the signed portion because it is itself the MAC output.

Exact canonical text:

```text
HMAC-V1
POST
/internal/orders?include=items&tenant=t1
content-type:application/json
x-hmac-key-id:test-key-01
x-hmac-nonce:nonce-test-0001
x-hmac-timestamp:2026-11-28T00:00:00Z
7a12265ea4b81c4f9080c7a907150a32ca93083163b6874ef81232160dcb9b4f
```

When joining the eight lines with exactly **seven LF characters**, with no trailing newline:

```text
CANONICAL_UTF8_BYTE_LENGTH = 241
SIGNATURE_HEX = 2cac17232b35ea94a2ccab57f954dc4ddbe816f9dc5fc11ea71f45edee56f21f
```

That signature is computed with **HMAC-SHA256**, using the UTF-8 bytes of `test-only-hmac-shared-secret-v1` as the key and the **241-byte** canonical request as the message. The digest and signature values have been computed independently of the Java code in the following sections; expected values must be kept as constants in the tests.

### 4.3. Wire HTTP fixture and display limitations

A corresponding request:

```http
POST /internal/orders?include=items&tenant=t1 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Hmac-Key-Id: test-key-01
X-Hmac-Timestamp: 2026-11-28T00:00:00Z
X-Hmac-Nonce: nonce-test-0001
X-Hmac-Signature: 2cac17232b35ea94a2ccab57f954dc4ddbe816f9dc5fc11ea71f45edee56f21f

{"orderId":"ORD-1001","amount":100}
```

In this contract, **`Host` is not signed**, though the server still needs separate trust/routing/tenant policies if the host affects the target or access permissions. `X-Content-SHA256` does not appear on the sample wire request because the digest is **computed from the raw body** and placed directly on the last line of the canonical request; if a real protocol uses a header carrying the digest, signing and comparing that header must be explicitly specified.

The timestamp here is fixed test data and **cannot be used as a production request** once the freshness window has expired. When testing through an HTTP verifier, inject an appropriate fixed clock or generate another fixture with a newly precomputed timestamp/signature.

## 5. Java tests for the HTTP vector, separating canonical bytes and MAC

### 5.1. A self-contained test fixture

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class KnownHttpSignatureTest {
    static final String SECRET = "test-only-hmac-shared-secret-v1";
    static final String RAW_BODY =
        "{\"orderId\":\"ORD-1001\",\"amount\":100}";
    static final String BODY_SHA256_HEX =
        "7a12265ea4b81c4f9080c7a907150a32ca93083163b6874ef81232160dcb9b4f";
    static final String EXPECTED_HMAC_HEX =
        "2cac17232b35ea94a2ccab57f954dc4ddbe816f9dc5fc11ea71f45edee56f21f";

    static final String EXPECTED_CANONICAL = String.join("\n",
        "HMAC-V1",
        "POST",
        "/internal/orders?include=items&tenant=t1",
        "content-type:application/json",
        "x-hmac-key-id:test-key-01",
        "x-hmac-nonce:nonce-test-0001",
        "x-hmac-timestamp:2026-11-28T00:00:00Z",
        BODY_SHA256_HEX
    );

    static byte[] hmacSha256(byte[] key, byte[] message)
        throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(message);
    }

    @Test
    void bodyDigestMatchesIndependentFixture() throws Exception {
        byte[] rawBody = RAW_BODY.getBytes(StandardCharsets.UTF_8);
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(rawBody);

        assertEquals(BODY_SHA256_HEX,
            HexFormat.of().formatHex(digest));
    }

    @Test
    void canonicalBytesAndSignatureMatchKnownVector()
        throws Exception {
        // In production, use canonicalRequestBuilder to build this string.
        // In tests, EXPECTED_CANONICAL is immutable fixture data.
        byte[] canonical =
            EXPECTED_CANONICAL.getBytes(StandardCharsets.UTF_8);

        assertEquals(241, canonical.length);
        assertEquals((byte) 'H', canonical[0]);
        assertEquals((byte) 'f', canonical[canonical.length - 1]);

        byte[] actual = hmacSha256(
            SECRET.getBytes(StandardCharsets.UTF_8),
            canonical
        );
        assertEquals(EXPECTED_HMAC_HEX,
            HexFormat.of().formatHex(actual));
    }
}
```

The snippet above provides an **independent expected signature**, but to test the project's actual canonical builder, replace the `canonical` construction with the output of the **real `canonicalRequestBuilder`**, then:

```java
byte[] actualCanonical = canonicalRequestBuilder
    .build(method, rawPathAndQuery, signedHeaders, rawBody);

assertArrayEquals(
    EXPECTED_CANONICAL.getBytes(StandardCharsets.UTF_8),
    actualCanonical
);
assertEquals(
    EXPECTED_HMAC_HEX,
    HexFormat.of().formatHex(hmacSha256(
        SECRET.getBytes(StandardCharsets.UTF_8),
        actualCanonical
    ))
);
```

This snippet is **pseudocode at the integration boundary**: `canonicalRequestBuilder`, `method`, `rawPathAndQuery`, and `signedHeaders` are project-defined APIs/test data, not built-in Spring Security APIs. The goal is to verify the **bytes first**, and then verify the signature; if you only compare the final signature, it is very difficult to tell whether a bug lies in canonicalization or in MAC computation.

### 5.2. Do not "compute expected" inside the test itself

Wrong:

```java
// No independent oracle: both sides are computed by the same function.
byte[] actual = mySigner.sign(key, message);
byte[] expected = mySigner.sign(key, message);
assertArrayEquals(expected, actual);
```

This snippet always passes if the function returns the same result twice, even when **both calls are wrong** regarding newlines, digest, or text encoding.

Better:

```java
// Expected is reference data verified beforehand.
assertEquals(
    "2cac17232b35ea94a2ccab57f954dc4ddbe816f9dc5fc11ea71f45edee56f21f",
    HexFormat.of().formatHex(mySigner.sign(testKey, canonicalBytes))
);
```

For these tests, `testKey` and `canonicalBytes` must come from the fixture published in section 4, without generating the expected value using the signer under test.

## 6. Negative tests: changing one byte must be rejected

Known signature tests are strongest when combining **positive** and **negative cases**. Positive tests prove valid inputs yield the expected result; negative tests prove the verifier does not accept modified requests.

| Change | Why the expected value must differ / be rejected |
| --- | --- |
| `POST` → `PUT` | Method is in the canonical request |
| `/internal/orders` → `/internal/orders/` | Path has different bytes |
| Reordering `include=items&tenant=t1` to `tenant=t1&include=items` | This vector signs the **raw query in order**, without auto-sorting |
| `include=items` → `include=Items` | Query changed |
| Body `amount:100` → `amount:101` | Raw body digest differs |
| Adding a space to JSON | Raw body bytes differ even though JSON may be equivalent |
| `Content-Type: application/json` → `application/json; charset=UTF-8` | Signed header value differs under this contract |
| Timestamp shifted by one second, signature kept | Timestamp is part of canonical |
| Nonce changed by one character, signature kept | Nonce is part of canonical |
| Key ID changed, signature kept | Canonical/secret selection no longer matches |
| Missing signature / invalid hex char / length != 64 chars | Invalid format or MAC |
| Client-declared body digest valid, but body changed | Verifier must check the digest computed from the actually received body |
| Duplicate HMAC header with two different values | Ambiguous request: must reject per single-value contract |

### 6.1. Example verifier test comparing against a fixed signature

A helper in the **test layer** to demonstrate MAC properties:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import static org.junit.jupiter.api.Assertions.*;

static boolean matchesExpected(
    byte[] testKey, byte[] canonicalBytes, String signatureHex
) throws Exception {
    // The illustrative protocol accepts only 64 lowercase hex characters.
    if (signatureHex == null ||
        !signatureHex.matches("[0-9a-f]{64}")) {
        return false;
    }
    byte[] supplied = HexFormat.of().parseHex(signatureHex);
    byte[] computed = hmacSha256(testKey, canonicalBytes);
    return MessageDigest.isEqual(computed, supplied);
}

@Test
void modifyingSignedMethodDoesNotMatchKnownSignature() throws Exception {
    byte[] key = SECRET.getBytes(StandardCharsets.UTF_8);
    byte[] original =
        EXPECTED_CANONICAL.getBytes(StandardCharsets.UTF_8);
    byte[] modified =
        EXPECTED_CANONICAL.replace("\nPOST\n", "\nPUT\n")
            .getBytes(StandardCharsets.UTF_8);

    assertTrue(matchesExpected(key, original, EXPECTED_HMAC_HEX));
    assertFalse(matchesExpected(key, modified, EXPECTED_HMAC_HEX));
}
```

The methods/constants in the example reside in the same fixture class from section 5; the snippet above is an **addition** to that test class. `MessageDigest.isEqual` helps avoid byte-by-byte comparisons that short-circuit at the first differing position in application code. This does not replace timing checks across the entire pipeline, parser, or key registry lookup operations.

In integration tests, do not only call `matchesExpected`. Send the modified HTTP request to the **real verifier**, verify the request is rejected, the controller is not invoked, and no `Authentication` is constructed. If a test modifies the body and **recomputes the signature with the right secret**, that is a new valid request and may be accepted; a negative test must intentionally **keep the old signature** or use the wrong key.

### 6.2. Do not change a byte in an unsigned part and conclude the verifier is broken

If the protocol does not sign `X-Request-Id`, changing that header's value while keeping the signature **may still yield a matching MAC** — this is not an HMAC bug. You must determine the threat model: any header affecting identity, tenant, authorization, routing, or body semantics must be signed or controlled by another trust boundary.

A negative test is only meaningful when **the modified field is part of the canonical request under the contract**, or when an independent validation rule requires rejection.

## 7. Separate valid signatures from timestamp and nonce

The known-answer vector in section 4 contains a fixed timestamp `2026-11-28T00:00:00Z`. If an integration test runs many days later, a production verifier with a 5-minute freshness window will return 401 **even though the signature is exact**.

### 7.1. Use a frozen Clock

Suppose the contract allows a timestamp skew of at most 300 seconds relative to the server clock. In Java:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock frozenClock = Clock.fixed(
    Instant.parse("2026-11-28T00:00:30Z"),
    ZoneOffset.UTC
);
```

When injecting this clock into the freshness validator, the vector's timestamp is 30 seconds away from server time and **within the window**. When testing expiry:

- Clock at `2026-11-28T00:00:30Z` → fresh.
- Clock at `2026-11-28T00:05:01Z` → timestamp older than 300 seconds, rejected per the illustrative policy.
- Clock at `2026-11-27T23:54:59Z` → timestamp too far in the future, rejected if the policy bounds both directions.

Do not use `Instant.now()`/`Thread.sleep(...)` in known-answer fixtures: tests will depend on CI runner time, timezone, or environment clock skew.

### 7.2. The nonce store must be fresh for every positive test

In a verifier run:

1. First use of nonce `nonce-test-0001` with a valid client/key scope → can authenticate.
2. Resending the **same** signed request → must be blocked as replay per the contract.
3. To repeat an independent **positive** test, reset/isolate the test nonce store or create a fixture with a different nonce and its **corresponding independently computed expected signature**.

Do not reset the production nonce store just to run a smoke test. For multi-instance systems, use a nonce store with an **atomic check-and-record** operation so two concurrent requests with the same nonce cannot both be accepted.

### 7.3. Ensure failure causes are properly classified

| Scenario | HMAC MAC comparison | Freshness/replay | Outcome per illustrative contract |
| --- | --- | --- | --- |
| Valid vector request, valid Clock, unused nonce | PASS | PASS | Authenticated |
| Valid vector request, Clock too far | PASS | FAIL timestamp | 401 |
| Valid vector request, nonce already used | PASS | FAIL nonce | 401 |
| Modified body, old signature | FAIL | Must not be treated as success | 401 |
| Key not accepted | No need to proceed | Must not be treated as success | 401 |
| Key registry/nonce store unreachable | Cannot reliably conclude | Incomplete | Fail closed; 5xx error per policy |
| Valid HMAC, client lacks authority | PASS | PASS | 403 when authorization denies |

A valid HMAC signature does not replace permission checks. Authorities come from server-side registry/policy, not from client-declared `X-Role` or body fields.

## 8. Testing key rotation without losing determinism

With shared-secret HMAC, clients usually send `X-Hmac-Key-Id` so the verifier selects the key version. During rotation:

- `STAGED`: new key not yet accepted per policy.
- `ACTIVE`: key currently allowed to sign requests.
- `RETIRING`: old key may be accepted during a defined overlap period.
- `REVOKED`: key is revoked and must not be accepted even if the signature matches.

A solid known-answer test suite needs two kinds of fixtures:

**Signature fixture:** Each key version has fixed secret bytes and a **fixed** expected MAC for the same canonical request or corresponding request version. The expected MAC is vetted against reference data, not recomputed in assertions.

**State fixture:** A mocked key registry supplies key status/owner/scope, effective time, and revision for each test case. Changing key state **does not alter the HMAC primitive**, but changes whether the verifier **accepts** that MAC.

| Test | MAC with test key | Key state | Expectation |
| --- | --- | --- | --- |
| Old key ACTIVE, valid MAC | PASS | ACTIVE | Authenticated if freshness/replay pass |
| New key STAGED, valid MAC | PASS | STAGED | Reject authentication |
| New key ACTIVE, valid MAC | PASS | ACTIVE | Authenticated |
| Old key RETIRING, before `acceptUntil` | PASS | RETIRING | May be accepted per policy |
| Old key RETIRING, after `acceptUntil` | PASS | Expired RETIRING | Reject authentication |
| Old key REVOKED, valid MAC | PASS | REVOKED | Reject authentication |
| New key ID, but signed with old secret | FAIL with selected key | ACTIVE on new key | Reject authentication |
| Registry error when fetching key | Cannot conclude | Unknown | Fail closed |

Do not let the verifier use the old secret when the key ID points to the new key just to "help clients through migration." If the system requires key fallback, it must be an **explicitly versioned contract**, bounding candidate keys, acceptance window, and protections against timing/key enumeration — never try all secrets unboundedly until a MAC matches.

## 9. HTTP testing across Spring MVC, WebFlux, and gateway

### 9.1. Testing from signer to verifier

Do not stop at `Mac.doFinal(...)`. With Spring MVC:

- Issue an HTTP request via `MockMvc` through the **real `SecurityFilterChain`**.
- Send the exact method/path/query/header/body bytes used to create the fixture.
- Assert the status, principal, and whether the controller was invoked or not.
- If the filter reads the body to hash it, verify the controller's `@RequestBody` still receives the exact body (bounded request wrapper that replays properly).
- Avoid using `@WithMockUser` to "prove" HMAC: it can bypass signature verification.

Contract-level test code example:

```java
@Test
void knownSignatureIsAcceptedByHttpFilter() throws Exception {
    // Test app injects frozenClock and a clean nonceStore.
    mockMvc.perform(post("/internal/orders")
            .queryParam("include", "items")
            .queryParam("tenant", "t1")
            .contentType("application/json")
            .header("X-Hmac-Key-Id", "test-key-01")
            .header("X-Hmac-Timestamp", "2026-11-28T00:00:00Z")
            .header("X-Hmac-Nonce", "nonce-test-0001")
            .header("X-Hmac-Signature", EXPECTED_HMAC_HEX)
            .content(RAW_BODY.getBytes(StandardCharsets.UTF_8)))
        .andExpect(status().isCreated());
}
```

This is a fragment inside a test class that has `MockMvc`, `RAW_BODY`, `EXPECTED_HMAC_HEX`, a mock endpoint returning `201 Created`, and a test registry with matching key/authorities. **Ensure the raw query built by the mock request is literally `/internal/orders?include=items&tenant=t1`**; test framework APIs and servlet containers may canonicalize or query-encode differently. Do not conclude HMAC is broken solely because the framework builds a request different from the fixture.

With Spring WebFlux, use `WebTestClient` and a real `SecurityWebFilterChain` to verify the reactive `Flux<DataBuffer>` body is read by the verifier and re-provided to the handler with identical bytes. Do not call `block()` inside a `WebFilter`, do not create a separate subscription via `subscribe()` before authentication, and do not use ThreadLocal-style `SecurityContextHolder` instead of `ReactiveSecurityContextHolder`.

### 9.2. Cross-language signers and server

An HMAC protocol implemented in Java on the server may have Python, Go, JavaScript, or Kotlin clients. All must produce **the exact same signature** for the **same input vector**. Example workflow:

1. Store the key fixture, body bytes, method, raw target, signed headers, canonical bytes, and expected hex in a reviewed test suite.
2. Each SDK independently canonicalizes and signs the fixture, without importing or invoking the server's Java implementation.
3. All SDKs assert the fixed expected hex `2cac...f21f`.
4. The server receives requests produced by those SDKs, comparing canonical representations and HMAC results.
5. Add Unicode, percent encoding, duplicate queries, duplicate headers, and binary payloads to catch differences across languages.

A signature that passes on HTTP/1.1 but fails over HTTP/2 may be caused by header casing/pseudo-headers and how the proxy constructs `Host`. The test suite must evaluate the **canonicalization contract**, not wire header-block bytes that HTTP intermediaries are allowed to transform.

### 9.3. How can a gateway/proxy alter expected values?

| Situation | Risk to known signature | How to test |
| --- | --- | --- |
| Gateway rewrites `/public/orders` → `/internal/orders` | Backend sees a different raw path than the client signed | Specify signing external vs. internal target; use trusted metadata or verify at the edge |
| Proxy reorders query/percent encoding | Raw URI bytes differ | Verify query canonicalization version and raw path/query inputs |
| HTTP/2 lowercases header names | Field names change casing | Normalize names per contract, do not sign wire casing |
| `Content-Type` header gets `charset` appended | Signed header value changes | Preserve value or normalize per published rules |
| Duplicate security headers merged | Key ID/nonce/signature may be interpreted differently | Edge rejects ambiguity, backend rejects non-contract multi-values |
| Gateway decompresses/re-serializes JSON | Raw body digest no longer matches | Verify before transformation or intentionally revise the signing protocol |
| Proxy trusts client-supplied `X-Forwarded-*` | Canonical authority/tenant may be spoofed | Strip/rewrite at trusted edge; backend only trusts controlled proxies |
| Some instances use an old key revision | Signature valid for new key, yet one node rejects | Track key rotation and policy revision per node |

Do not fix a failing test by changing expected values to whatever the backend happens to "see" every time a gateway changes. First decide **which representation belongs to the signing contract**. If a change is needed, create a **new vector with a new version**, document the migration, and regression-test old vectors while they remain supported.

## 10. Minimum negative vector set for CI

A strong test suite does not consist of just two happy-path cases. At minimum:

| Group | Test case | Expected result |
| --- | --- | --- |
| Primitive | RFC 4231 case 1, case 2 | Expected MAC matches 100% |
| Canonical | 241-byte HMAC-V1 vector | Bytes and digest match fixture |
| Positive HTTP | Matching method/URI/headers/body/signature; frozen clock | Authenticated, authorities per registry |
| Method | POST → PUT, old signature | Authentication reject |
| Path | Trailing slash added or encoding changed | Reject per raw target contract |
| Query | Query order swapped, `%20`/`+` changed | Per contract, do not silently normalize away from fixture |
| Header | Content-Type/nonce/timestamp modified | Reject when keeping old signature |
| Header ambiguity | Duplicate `X-Hmac-Key-Id`/`X-Hmac-Signature` | Reject before picking an arbitrary value |
| Body | 1 whitespace added, JSON field order changed | Reject if raw body is signed |
| Body buffer | Filter already read body, controller needs `@RequestBody` | Controller still sees all bytes when authenticated |
| Signature | 1 char wrong, missing, non-hex, wrong length | Reject; do not log signature/secret |
| Key | Missing/unknown/revoked/rotating | Accept/reject per lifecycle policy |
| Time | Clock before/after window | Reject; do not rely on CI wall clock |
| Nonce | Same nonce re-sent to one instance | Only first attempt may succeed |
| Distributed replay | Two requests with same nonce across two instances | Accepted at most once via atomic store |
| Authorization | Valid signature, lacking authority | 403, not an HMAC error |
| Gateway | URI rewrite, header normalization, body transform | Outcome aligns with canonicalization contract |
| Logs/metrics | Key/secret/nonce/signature sentinels | Not leaked in logs/metric labels |

In security testing, **never assert only the status code in isolation**. For example, 401 could come from a bad HMAC signature, an expired timestamp, a nonce replay, or a mis-mapped key lookup outage. There should be an internal **server-controlled** reason code, safe trace/test hooks, and an assertion that the controller does not run when authn fails.

## 11. Mistakes that cause "false-green" known signature tests

### 11.1. Expected is computed by the signer under test

When actual and expected come from the same function, the test cannot detect shared bugs. Use independent RFC vectors or MACs computed by an independent implementation and review the constants.

### 11.2. Asserting only the MAC, not canonical bytes

A developer might change query sorting or header normalization rules, accidentally altering the signed message. If both client and server update their code together, a "sign then verify" test still passes, while other clients break. Use byte-for-byte canonical fixtures and versioning.

### 11.3. Using default charset, Unicode normalization, or OS line endings

`String.getBytes()` without an explicit charset and joining with `System.lineSeparator()` easily causes results to differ across environments. For this lesson's HMAC-V1: **UTF-8**, separator **LF `0A`**, **no** trailing newline. Do not implicitly apply NFC/NFD Unicode normalization unless specified by the protocol.

### 11.4. Parsing JSON and re-serializing it to hash the body

Two JSON payloads can be data-equivalent yet differ in raw bytes. If the contract signs raw bytes, the verifier must hash the **actually received request body**; when reading before the controller, preserve the bytes downstream with size limits and proper buffer release.

### 11.5. Checking only a prefix or characters of the hex MAC

Do not compare only the first 8 characters or use `equals` inside a custom early-exit loop. Parse the signature under strict formatting rules, verify it is exactly 32 bytes, compute the HMAC, and compare with `MessageDigest.isEqual` or an appropriate constant-time primitive. Never return the expected signature in errors or logs.

### 11.6. Test fails due to expired timestamp but is labeled signature mismatch

Fixed vectors carry a 2026 timestamp; when run at another time, a 401 may stem from freshness. Freeze the clock or decouple primitive tests from freshness integration tests; use an isolated nonce store per positive test.

### 11.7. Testing only single-instance nonces

A local replay store may block the second request on the same instance yet **fail to block a replayed request routed to another instance**. Concurrent and distributed tests must verify atomic check-and-record scoped to client/key.

### 11.8. Confusing authentication with authorization

A valid HMAC signature may yield a successful Authentication yet still lack `ORDER_CREATE`. Tests must demand **403 Forbidden**, rather than concluding the signature was invalid. Authorities are granted from server registries/policies, not from a client-sent role header.

### 11.9. Sharing test keys with real environments

The `SECRET` constant in the fixture is **public**. Do not reuse it in staging/production, do not push real keys into source code/test snapshots, and do not print secrets into CI logs/artifacts.

## 12. Organizing fixtures and vector update workflow

To reduce duplication between the Java server and SDKs, a team can manage fixtures under a shared schema. An **illustrative** example that can be stored in project test resources at an authorized implementation step:

```yaml
testCaseId: http-hmac-v1-001
algorithm: HmacSHA256
key:
  encoding: utf8
  value: test-only-hmac-shared-secret-v1
request:
  method: POST
  rawTarget: /internal/orders?include=items&tenant=t1
  contentType: application/json
  keyId: test-key-01
  nonce: nonce-test-0001
  timestamp: '2026-11-28T00:00:00Z'
  bodyUtf8: '{"orderId":"ORD-1001","amount":100}'
canonical:
  version: HMAC-V1
  byteLength: 241
  lineEnding: LF
  trailingNewline: false
expected:
  sha256BodyHex: 7a12265ea4b81c4f9080c7a907150a32ca93083163b6874ef81232160dcb9b4f
  hmacHex: 2cac17232b35ea94a2ccab57f954dc4ddbe816f9dc5fc11ea71f45edee56f21f
```

The YAML format does not replace storing **expected canonical bytes**: the loader must construct them in the exact line order specified by the contract and assert a byte length of 241, or the fixture can additionally store the reviewed canonical byte sequence/base64. YAML metadata alone may not distinguish whitespace/line endings if file formatters rewrite the file.

The workflow for contract changes should be:

1. Clearly define why the change is needed (e.g., adding a signed header, changing query sorting).
2. Increment `canonicalization_version` or an equivalent negotiation mechanism; avoid silently altering HMAC-V1 already used by clients.
3. Generate expected canonical bytes and signatures using **an independent source**, reviewed alongside the fixed test key.
4. Run the vectors on Java, JavaScript, and Go clients as well as the server verifier.
5. Test proxies/gateways and requests with large bodies or varying charsets if supported by the API.
6. Keep running previous-version vectors during the backwards-compatibility window; verify retirement timing per policy.
7. Maintain a reviewed history of fixture updates; never update expected values from new actual output just to make CI green.

## 13. Known signature test implementation checklist

1. **Choose independent expected values:** Start with RFC 4231 HMAC-SHA256 vectors to verify JCA primitives.
2. **Fix byte representations:** Explicitly specify UTF-8, key bytes, LF, raw path/query, signed headers, body SHA-256, and no trailing newline.
3. **Assert canonical bytes before MAC:** Take the real builder's output and compare byte-for-byte against the reviewed fixture.
4. **Assert HMAC with a fixed literal:** For this lesson's HMAC-V1, the expected value is `2cac17232b35ea94a2ccab57f954dc4ddbe816f9dc5fc11ea71f45edee56f21f`.
5. **Test single-byte mutations:** Alter method, URI, signed header, raw body, timestamp, nonce, and signature; keep the original signature when testing rejection.
6. **Freeze time and isolate nonces:** Use `Clock.fixed`, a fresh nonce store, or a different nonce fixture with a newly computed expected MAC.
7. **Test key lifecycle:** STAGED/ACTIVE/RETIRING/REVOKED and key ID mapping, without bypassing rotation policy.
8. **Test the real filter chain:** Spring MVC `MockMvc` or WebFlux `WebTestClient`, controller executes only after authentication; body remains readable.
9. **Check 401/403 semantics properly:** Authentication failure ≠ authorization denial.
10. **Test multi-language clients and gateways:** HTTP/1.1/HTTP/2, header normalization, query encoding, URI rewrite, and body transformation.
11. **Protect production secrets:** Use only public test secrets, never log raw requests with credentials, and restrict fixtures and CI artifacts.
12. **Version the vector suite:** Never alter expected values to match actual outputs without reviewing the signing contract change.

**Key takeaway:** A **known signature test** is only trustworthy when **message bytes, key bytes, and expected MAC** are fixed from an independent source. Verify the HMAC primitive with standard vectors, verify canonical HTTP bytes with a separate fixture, and then verify the verifier inside `SecurityFilterChain` alongside timestamp, nonce, key rotation, and access control. That way, tests catch single-byte discrepancies between client, server, and proxy — the exact class of bugs that "self-sign and self-verify" tests routinely miss.
