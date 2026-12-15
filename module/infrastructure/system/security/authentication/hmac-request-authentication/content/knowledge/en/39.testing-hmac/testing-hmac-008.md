# Changed body test — Testing HMAC detection of HTTP request body modifications

## 1. Objective and place in Testing HMAC

In **HMAC request authentication**, the client and server share a secret. The client creates a signature over a **canonical request** agreed upon by both sides, which may include the HTTP method, URI, selected headers, and the request body content. The server reconstructs the exact canonical request, computes the HMAC, and compares signatures to authenticate the request and verify the integrity of all signed components.

A **Changed body test** verifies the case where a client signs an original body, yet the server receives a **body with different bytes** while all other signed components and the signature remain unchanged. When the signing contract covers the body, verification must fail.

After this lesson, learners can:

- Construct a test pair: the original body with a valid signature, and a modified body still carrying the old signature.
- Distinguish **byte-level** changes from **data-semantic** changes to determine the right outcome under the canonicalization contract.
- Write unit tests checking HMAC on the received body and integration tests proving the request is rejected **before any side effects occur**.
- Isolate signature errors from timestamp, nonce, key rotation, proxy/gateway, and other authentication/authorization steps.

> HMAC protects only the bytes or fields included in the canonical request. If a signing specification excludes the body, altering the body will not invalidate the signature; in that case, revise the signing contract or test objective rather than using this test to claim HMAC protects the body.

## 2. Illustrative signing contract: signing the body digest

To keep outcomes deterministic, this lesson uses an **illustrative** contract, without assuming every HMAC system looks identical.

| Component | Convention in this lesson |
| --- | --- |
| Algorithm | `HmacSHA256` with shared secret as a byte array |
| Signed body | The body byte sequence consumed by the verifier as input, after HTTP transfer framing; never parse and re-serialize JSON |
| Body digest | `SHA-256(bodyBytes)`, formatted as lowercase hex |
| Canonical request | Five lines: `METHOD`, `PATH`, `TIMESTAMP`, `NONCE`, `BODY_SHA256_HEX` |
| Separator | LF character (`\n`) between lines, no trailing LF |
| Signature | `HMAC-SHA256(secret, UTF-8(canonicalRequest))` |
| Illustrative headers | `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature` |
| Signature wire format | Lowercase hex of all 32 HMAC bytes |

Example original body (`B0`):

```json
{"amount":100,"currency":"VND","destination":"A"}
```

The client uses these inputs to compute the signature:

```text
METHOD          = POST
PATH            = /v1/payments
TIMESTAMP       = 1700000000
NONCE           = example-nonce-01
BODY_SHA256_HEX = lowercase-hex(SHA-256(UTF-8(B0)))

canonicalRequest =
POST\n/v1/payments\n1700000000\nexample-nonce-01\n<BODY_SHA256_HEX>
```

The timestamp above is strictly structural; **live HTTP integration tests must use a current timestamp** inside the server's acceptance window. If your API includes query strings, `Content-Type` headers, Base64 hashes, or another canonical URI format, treat **your API's exact contract** as the source of truth and update both signer and tests accordingly.

Flow for a modified-body case:

```mermaid
flowchart LR
    A["Client: B0"] --> B["SHA-256(B0)"]
    B --> C["Canonical request"]
    C --> D["HMAC with shared secret"]
    D --> E["Send B0 signature"]
    F["Body altered to B1"] --> G["Server: SHA-256(B1)"]
    G --> H["Canonical request from B1"]
    H --> I["Server computes HMAC"]
    E --> J{"Compare signatures"}
    I --> J
    J -->|Mismatch| K["Reject authentication"]
```

Suppose a component changes the body to (`B1`) while forwarding the signature computed from `B0`:

```json
{"amount":900,"currency":"VND","destination":"A"}
```

Whenever `B0 != B1` byte-for-byte, `SHA-256(B0)` differs from `SHA-256(B1)` with overwhelming probability. Thus the canonical-request HMAC also changes and the old signature cannot verify the new body. This is an **integrity check**, not a business rule declaring 900 invalid: if a legitimate client intentionally signs `B1` with the right secret, the signature for `B1` must still be accepted.

## 3. Designing interference-free tests

A proper changed body test simultaneously controls the signed data, the actually transmitted data, and auxiliary protections.

1. Materialize `bodyOriginal` as a fixed **byte array** (e.g., UTF-8), rather than holding only unserialized Java/JSON objects.
2. Supply valid method, path, timestamp, nonce, and key ID; construct the exact canonical request from `bodyOriginal` and compute `signatureOriginal`.
3. **Positive control:** send `bodyOriginal` with its matching signature, expecting authentication to pass; the endpoint might return a non-2xx business code if the payload is invalid, so pick a valid payload.
4. **Negative case:** construct an independent request with a valid timestamp and an **unused nonce**; sign `bodyOriginal` with that request's nonce, then **change only the transmitted body bytes** to `bodyChanged`; keep the signature and all other signed fields of that negative request unchanged.
5. Expect the server to reject at signature verification (typically `401 Unauthorized` per API contract). Confirm the business handler was never called, no database writes occurred, no messages were emitted, and no funds were debited.
6. **Additional control:** sign `bodyChanged` itself with a valid key and fresh nonce and confirm signature verification passes; this separates HMAC checks from endpoint validation.

Do not send both the positive and negative requests **with the same nonce** to a system with anti-replay enabled. After the positive request, that nonce may already be recorded; the negative request would then be blocked for replay, making the test pass even if the verifier never inspects the body. Unit tests calling the verify function directly may reuse a fixed nonce because they bypass the replay store; integration tests must use a distinct nonce per request.

Also never do the following:

```text
Wrong: modify body B0 -> B1 -> compute signature for B1 -> send B1 + new signature
```

That is a freshly signed valid request, not a body-tampering test. The essence of the negative case is **sign `B0`, send `B1`, do not re-sign `B1`**.

## 4. JUnit 5 unit tests: sign original body, verify against modified body

The code below is self-contained for canonicalization and HMAC under the illustrative contract above. Requires Java 17+ (for `HexFormat`) and JUnit 5. The shared secret in tests is dummy data and must never be used as a production key.

```java
import org.junit.jupiter.api.Test;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ChangedBodyTest {
    private static final byte[] TEST_KEY =
            "test-only-shared-secret-do-not-deploy"
                    .getBytes(StandardCharsets.UTF_8);

    private static final String METHOD = "POST";
    private static final String PATH = "/v1/payments";
    private static final String TIMESTAMP = "1700000000";
    private static final String NONCE = "unit-test-nonce";

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] sign(byte[] body) throws GeneralSecurityException {
        byte[] bodyDigest = MessageDigest.getInstance("SHA-256").digest(body);
        String canonical = METHOD + "\n"
                + PATH + "\n"
                + TIMESTAMP + "\n"
                + NONCE + "\n"
                + HexFormat.of().formatHex(bodyDigest);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(TEST_KEY, "HmacSHA256"));
        return mac.doFinal(utf8(canonical));
    }

    private static boolean verify(byte[] receivedBody, byte[] providedSignature)
            throws GeneralSecurityException {
        byte[] expected = sign(receivedBody);
        return MessageDigest.isEqual(expected, providedSignature);
    }

    @Test
    void originalBodyPassesButChangedAmountFails()
            throws GeneralSecurityException {
        byte[] original = utf8(
                "{\"amount\":100,\"currency\":\"VND\",\"destination\":\"A\"}");
        byte[] changed = utf8(
                "{\"amount\":900,\"currency\":\"VND\",\"destination\":\"A\"}");

        byte[] signatureOfOriginal = sign(original);

        assertTrue(verify(original, signatureOfOriginal));
        assertFalse(verify(changed, signatureOfOriginal));
    }

    @Test
    void evenFormattingChangesFailForRawByteSigning()
            throws GeneralSecurityException {
        byte[] original = utf8("{\"amount\":100,\"currency\":\"VND\"}");
        byte[] signatureOfOriginal = sign(original);

        byte[][] changedBodies = {
                utf8("{ \"amount\":100,\"currency\":\"VND\"}"),
                utf8("{\"currency\":\"VND\",\"amount\":100}"),
                utf8("{\"amount\":100,\"currency\":\"VND\",\"extra\":true}"),
                utf8("{\"amount\":100}")
        };

        for (byte[] changed : changedBodies) {
            assertFalse(verify(changed, signatureOfOriginal));
        }
    }

    @Test
    void legitimatelyResignedChangedBodyPasses()
            throws GeneralSecurityException {
        byte[] changed = utf8(
                "{\"amount\":900,\"currency\":\"VND\",\"destination\":\"A\"}");

        assertTrue(verify(changed, sign(changed)));
    }
}
```

**Intentional scope limit of the unit test:** `sign()` and `verify()` invoke the same canonical builder, so this test proves the mathematical property of the illustrative contract, **not** that the real application captures exact body bytes, reads the body at the right moment, or selects keys via key ID properly. Add integration tests running through the service's actual HTTP stack.

In production, the verifier must also decode signatures strictly per format, select the right secret by key ID/tenant, validate timestamp and nonce, and compare HMACs with minimal content-dependent timing leakage via `MessageDigest.isEqual` or an equivalent constant-time comparison. Never write shared secrets, canonical requests containing sensitive data, or full signatures to logs.

## 5. HTTP integration tests: verifying the actually received payload

An integration suite should route through the same filters, interceptors, and gateways traversed by production requests. Do not merely invoke business services directly or rely exclusively on signing unit tests.

Suppose `POST /v1/payments` uses these illustrative headers:

```http
POST /v1/payments HTTP/1.1
Content-Type: application/json; charset=utf-8
X-Key-Id: client-test
X-Timestamp: <current-time>
X-Nonce: <fresh-nonce>
X-Signature: <hex-hmac-computed-over-B0>

{"amount":900,"currency":"VND","destination":"A"}
```

In this request, the **actually transmitted body is `B1`**, whereas `X-Signature` must be computed from `B0`. Values inside angle brackets `<...>` are fixture placeholders, not literal wire bytes. The signature must be generated in test code using the test key belonging to `client-test`.

This can be implemented with `MockMvc` (Spring MVC), `WebTestClient` (Spring WebFlux), or an HTTP client passing through a gateway. Assertion structure:

```text
given:
    B0 = bytes('{"amount":100,"currency":"VND","destination":"A"}')
    B1 = bytes('{"amount":900,"currency":"VND","destination":"A"}')
    ts = currentAcceptedTimestamp()
    nonce = freshNonce()
    signature = sign(method="POST", path="/v1/payments",
                     timestamp=ts, nonce=nonce, body=B0)

when:
    POST /v1/payments
    headers: keyId=client-test, timestamp=ts,
             nonce=nonce, signature=signature
    raw body: B1

then:
    authentication rejected according to API contract (typically 401)
    payment handler invocation count = 0
    payment/database event count = 0
    outbound message count = 0
```

Ensure the HTTP test client **does not re-serialize the body after signing**. When using Spring clients, construct `byte[]` directly from the fixture and send exact bytes using byte-capable body publishers. Methods like `bodyValue(object)` may serialize, alter whitespace, reorder fields, or change encoding, unintentionally introducing extra mutations. For tests through a proxy, record body digests at reception and verification points (in the test environment only, without logging sensitive bodies) to confirm you mutated only the intended part.

If the endpoint has anti-replay or validation checks running before HMAC, observe the **rejection cause** via a test hook, reason-coded metric, or verifier mock rather than relying solely on HTTP status. A `401` due to duplicate nonce, expired timestamp, or unknown key ID does not prove body protection.

## 6. Matrix of Changed body variants

For the **raw body bytes** signing contract in section 2, sign `B0` and vary exactly one aspect per test. Every case must supply valid headers and a fresh nonce for that request.

| Test case | Modification after signing `B0` | Expectation |
| --- | --- | --- |
| Positive control | No body modification | Valid signature |
| Modified value | `"amount":100` → `"amount":900` | Signature mismatch |
| Added field | Insert `"admin":true` or any field | Signature mismatch |
| Removed field | Remove `"destination"` | Signature mismatch |
| Whitespace change | Add spaces/newlines in JSON | Signature mismatch when signing raw bytes |
| JSON key reordering | Swap `amount` and `currency` | Signature mismatch when signing raw bytes |
| Unicode byte change | Substitute a different UTF-8 byte representation of visually similar characters | Signature mismatch |
| Empty body | Sign non-empty body, send empty byte array | Signature mismatch |
| Single-byte flip | Flip one byte in a binary payload | Signature mismatch |
| Re-signed control | Send `B1` with a **fresh signature computed for B1** | Valid signature; business validation is separate |

**Note on JSON canonicalization:** Some systems specify signing canonicalized JSON where whitespace and key order do not change the canonical JSON. In that design, two payloads differing in raw bytes yet yielding the **exact same canonical JSON** are accepted intentionally. Tests must follow the published canonicalization standard rather than assuming every whitespace difference is an attack to reject. In the raw-bytes signing case covered here, all such changes cause an HMAC mismatch.

**Note on headers and URI:** Modifying `Content-Type`, path, or query when those values are absent from the canonical request will not necessarily be caught by HMAC. Protecting those components must be specified in the signing contract; they belong to separate test suites from changed body.

## 7. Real-world bugs that break tests or miss body tampering

### 7.1. Signing parsed body vs. verifying re-serialized body

The client signs UTF-8 raw bytes, yet the server parses JSON into an object and re-serializes it with different key ordering and whitespace. This can cause **false rejection of valid requests**: legitimate requests fail even without tampering. Conversely, if the server normalizes data in an unspecified manner, unexpected byte changes might slip through.

**Fix:** explicitly define raw-byte signing vs. canonical JSON; for raw bytes, compute the digest from the exact received bytes before object deserialization; for canonical JSON, both sides must follow an identical specification defining numbers, Unicode, object keys, nulls, and data types.

### 7.2. Filter reads at the wrong time or consumes the body

In Spring MVC, the `HttpServletRequest` body is typically a single-read stream. A wrapper that caches content **only after the stream is read** may return an empty array if the filter reads the cache prematurely. In Spring WebFlux, `DataBuffer`-based bodies must also be read, retained/forwarded, and released properly.

**Fix:** ensure the verifier hashes the exact body delivered to the application, and downstream handlers still receive the full valid body intact. Test both that tampered bodies are blocked and that valid bodies arrive at the controller byte-for-byte intact.

### 7.3. Proxy/gateway, compression, and transfer encoding

Proxies may decompress, alter content encoding, or normalize payloads. HTTP chunking/transfer framing can also make bytes on the wire differ from bytes read by the app after HTTP stack decoding.

**Fix:** define the **body-byte measurement point** in the signing contract (e.g., entity body after transfer decoding, prior to JSON parsing), handle `Content-Encoding` consistently, and test through the real gateway path. Do not infer HMAC failure solely because a packet capture shows different framing bytes.

### 7.4. Replay, timestamp, and key lookup masking the real failure

If the timestamp is expired, the nonce was reused, or the key ID is invalid, the server may reject before computing HMAC. A negative test receiving `401` for one of those reasons is a **false pass** for body integrity verification.

**Fix:** use a valid timestamp, fresh nonce, active test key, and test-visible confirmation of the `SIGNATURE_MISMATCH` branch (such as secret-free rejection-reason metrics or a verifier spy). Never reuse a nonce across requests routed through the replay store.

### 7.5. Checking only HTTP status

An authentication filter might detect an invalid signature while the controller still executes prior to writing the error response due to wrong filter ordering, async execution, or premature side effects.

**Fix:** beyond checking status codes, assert zero payment records, zero command handler calls, zero published events, and zero unintended mutations. This is especially critical on transfer, payment, or privilege-changing endpoints.

## 8. Completion criteria and practice exercise

A Changed body test is valid when it includes:

- A **positive control** authenticating `B0` successfully, confirming key, timestamp, nonce, and canonical request are aligned.
- A **negative request** genuinely transmitting `B1` with the signature generated from `B0`, without re-signing after modifying the body.
- Evidence the verifier hashes the actually received body and rejects for **signature mismatch** per contract.
- Assertions confirming **zero side effects** when authentication fails.
- A control confirming validly signed `B1` passes HMAC, separating integrity from business validation.
- Stable test behavior when run alongside real replay stores, proxies/gateways, encodings, and key rotation mechanisms.

**Practice exercise:** Extend the JUnit test to cover a payload containing Vietnamese characters, an empty body, and a binary payload. Next, write an integration test through the service's Spring Security filter or WebFlux `WebFilter`: intercept and flip one byte in the body **after signing**, verify the verifier returns a signature error, and check no business commands execute. Explain why changing JSON whitespace behaves differently under raw-bytes signing vs. canonical JSON signing.

**Takeaway:** Changed body tests verify the guarantee that "body bytes covered by the signing contract cannot be modified while keeping the old signature valid." Protecting an entire request also requires timestamp/nonce anti-replay, shared secret management and key rotation, consistent canonical method/URI/headers across proxies, and downstream authorization after authentication succeeds.
