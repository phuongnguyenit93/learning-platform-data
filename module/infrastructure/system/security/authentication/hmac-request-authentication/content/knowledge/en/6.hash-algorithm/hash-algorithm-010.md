# Testing Algorithms in HMAC Request Authentication

> **Chapter:** Hash algorithm  
> **Topic:** Testing algorithms  
> **Context:** System authenticating HTTP requests using HMAC with a shared secret and a canonical request containing method, URI, headers, or body per a signing contract. This guide covers testing hash/HMAC algorithms at the byte level and at application boundaries, including key rotation, timestamp/nonce replay protection, proxies/gateways, and separating authentication from authorization.

## 1. Why Test the Algorithm?

In HMAC-based HTTP authentication, the sender computes a signature over a canonical message, and the receiver recomputes it using the corresponding shared secret:

\[
T = \operatorname{HMAC\text{-}SHA256}(K,\operatorname{Canonical}(R)).
\]

Here `K` is the secret key, `R` is the request, and `T` is the authentication tag. In a typical setup, `HMAC-SHA-256` yields a **32-byte tag**. The tag may be encoded in unpadded Base64URL for HTTP transport (32 bytes become **43 characters**). The receiver must compare **decoded tag bytes**.

A verification failure can originate from different layers:

- **Wrong algorithm**: using plain `SHA-256` instead of `HmacSHA256`, choosing a wrong algorithm name, or getting the wrong provider.
- **Wrong input bytes**: sender signs raw body while receiver hashes re-serialized JSON; proxy alters URI or headers.
- **Wrong key**: key ID points to the wrong secret, uses a stale key version, or pulls a secret from the wrong environment config.
- **Wrong comparison**: accepting non-contract truncated tags, lenient Base64 decoding, or unsafe comparison.
- **Missing auth steps**: checking MAC only without verifying timestamp, nonce, key status, or audience.
- **Missing authorization**: valid MAC yet the sender lacks permission on the target resource.

Therefore, **algorithm testing** requires more than checking "client signs and server verifies." If sender and receiver share the same bug, a closed-loop test still passes. This lesson uses independent **known-answer tests**, invariant checks, boundary tests, cross-provider checks, and end-to-end tests.

### Expected Outcomes

1. Distinguish **unkeyed hash** (SHA-256) from **keyed MAC** (HMAC-SHA-256) and know the right tests for each.
2. Verify JCA output against standard test vectors rather than only comparing two internal helper calls.
3. Write negative test cases for byte, secret, algorithm, encoding, provider, and tag-format mismatches.
4. Design fixed canonical request fixtures catching field ordering, separator, URI, and body digest bugs.
5. Identify what is verified by the algorithm vs. the security pipeline: timestamp/nonce, key rotation, gateway, authorization.
6. Structure reliable CI test suites and avoid "false green tests."

## 2. Clearly Scope What Is Under Test

Hash and HMAC often appear side by side in an HTTP signing contract, yet they are **not identical**:

| Component | Input | Typical output | Properties tested |
|---|---|---|---|
| `SHA-256` | Raw HTTP body bytes | 32-byte digest | Same bytes → same digest; matches standard vectors; changing a byte alters digest with overwhelming probability |
| `HMAC-SHA-256` | Secret + canonical request bytes | 32-byte tag | Matches independent vectors; sensitive to key/message; safe comparison; reproducible across providers |
| `Base64URL` | 32-byte tag | 43-char unpadded string | Encode/decode round-trip and canonical form enforcement |
| `Canonicalization` | Method, target, signed headers, body digest, metadata | Deterministic UTF-8 bytes | Exact fields, order, LF, encoding, edge-case handling |
| `Key lookup` | Client ID, key ID, audience | Secret and status | No cross-principal/key/version mix-ups |
| `Replay protection` | Signed timestamp/nonce | Accept/reject by time and nonce store | Time window; atomic nonce write; multi-node consistency |
| `Authorization` | Principal + action + resource | Allow/deny | Secret holder still requires business permissions |

Avoid cramming everything into one test: SHA-256 bugs, HMAC bugs, canonicalization bugs, and authorization bugs look similar at the HTTP level yet require completely different fixes.

### 2.1. Algorithm Selection Comes from Contract, Not Client Whim

For example, signing contract version `hmac-v1` mandates **full 32-byte HMAC-SHA-256** with JCA algorithm name:

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
~~~

`MessageDigest.getInstance("SHA-256")` is used strictly for the **body digest**:

~~~java
byte[] digest = MessageDigest.getInstance("SHA-256").digest(rawBody);
~~~

These two APIs accept different inputs. Never write `SHA256(secret + message)` as a "custom HMAC variant," and never accept caller-supplied algorithms in headers unless governed by an explicit server-approved version policy.

## 3. Test Layers and Corresponding Evidence

| Layer | What must be proven? | Oracle (expected source) |
|---|---|---|
| **Known-answer test (KAT)** | JCA computes HMAC-SHA-256 accurately | Independently published tags in RFC 4231 |
| **Hash vector** | SHA-256 body digest is not confused with HMAC | SHA-256 of known test strings |
| **API/lifecycle** | `Mac.init/update/doFinal/reset` used in proper order and state | JCA contract and chunked-input equivalence tests |
| **Encoding** | UTF-8, Base64URL/hex yield exact bytes and lengths | Byte fixtures → hardcoded representations |
| **Canonical request** | Signing string matches field order, raw URI/body, delimiters | Golden fixtures authored independently of production code |
| **Negative/tamper** | Modifying any security-critical field fails verification | Fixed request fixture and original tag |
| **Cross-provider/cross-language** | Java client and Java/non-Java server match outputs | Shared fixtures across independent implementations |
| **Authentication pipeline** | Valid signature still enforces key status, timestamp, nonce | Controllable test clock and nonce store |
| **Gateway/integration** | HTTP request at verify boundary matches signing contract bytes | Requests routed through real proxy path and test metrics |
| **Authorization/business** | Authenticated principal only acts within granted scope | Access policies and resource ownership rules |

A single **`sender.sign(request)` followed by `receiver.verify(request, signature)` test** is necessary, yet **insufficient**. If sender and receiver both get canonical field order wrong, the test still passes. Independent vectors/fixtures and real-boundary tests are essential.

## 4. Known-Answer Tests Using RFC 4231

A known-answer test supplies a **known key and message**, runs the cryptographic library, and compares against an independently published tag. RFC 4231 defines vectors for HMAC-SHA-224/256/384/512.

For **HMAC-SHA-256**, include at least these two vectors:

| Test case | Key | Data | Expected tag (hex, 32 bytes) |
|---|---|---|---|
| RFC 4231 case 1 | 20 bytes of `0x0b` | ASCII `Hi There` | `b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7` |
| RFC 4231 case 2 | ASCII `Jefe` | ASCII `what do ya want for nothing?` | `5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843` |

Test vector keys are chosen to **test algorithm correctness**, not as high-entropy production keys. A key like `Jefe` is far too weak for real shared secrets.

### 4.1. Parameters to Record When Testing JCA

- **Algorithm ID**: `HmacSHA256` (do not confuse with `SHA-256`).
- **Actual provider** after key initialization; varies by runtime.
- **MAC length**: 32 bytes for full HMAC-SHA-256.
- **Byte encoding**: ASCII test strings compatible with UTF-8.
- **Fixed test key bytes** and **test message bytes**, never platform default charset.
- **Expected raw tag** compared byte-for-byte (decoded from hex vector).

In Java 17+, `HexFormat` parses and formats hex directly; `MessageDigest.isEqual` compares tag bytes once length is checked. On tag mismatch, the test must **FAIL**. Never print production secrets or sensitive data to logs.

### 4.2. Standalone SHA-256 Checks

Two convenient SHA-256 vectors:

~~~text
SHA-256("")   =
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855

SHA-256("abc") =
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
~~~

An empty body is a **0-byte array**, not a string containing quotes or a `0x00` byte. When a request has an empty body, its SHA-256 digest is still 32 bytes and 64 hex characters matching the vector above.

## 5. Self-Contained Java 17 Test Program

The example below uses **only JDK 17+**, requiring no JUnit or Gradle. It hardcodes expected HMACs from RFC 4231 and additionally exercises streaming, reset, key/message mutations, SHA-256, Base64URL, and canonical text. Hardcoded key values are **for testing only**.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacAlgorithmSelfTest {
    private static final String ALG = "HmacSHA256";
    private static final HexFormat HEX = HexFormat.of();

    public static void main(String[] args) throws GeneralSecurityException {
        knownAnswerCase1();
        knownAnswerCase2();
        sha256Vectors();
        streamingAndReset();
        mutationAndEncoding();
        canonicalFixture();
        System.out.println("ALL PASS (6 groups)");
    }

    private static byte[] hmac(byte[] key, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALG);
        mac.init(new SecretKeySpec(key, ALG));
        require(mac.getMacLength() == 32, "MAC length");
        return mac.doFinal(message);
    }

    private static void knownAnswerCase1() throws GeneralSecurityException {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        byte[] message = utf8("Hi There");
        byte[] expected = HEX.parseHex(
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7");
        equal(expected, hmac(key, message), "RFC 4231 case 1");
        System.out.println("PASS RFC 4231 case 1");
    }

    private static void knownAnswerCase2() throws GeneralSecurityException {
        byte[] key = utf8("Jefe");
        byte[] message = utf8("what do ya want for nothing?");
        byte[] expected = HEX.parseHex(
                "5bdcc146bf60754e6a042426089575c75"
              + "a003f089d2739839dec58b964ec3843");
        equal(expected, hmac(key, message), "RFC 4231 case 2");
        System.out.println("PASS RFC 4231 case 2");
    }

    private static void sha256Vectors() throws GeneralSecurityException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        equal(HEX.parseHex(
                "e3b0c44298fc1c149afbf4c8996fb924"
              + "27ae41e4649b934ca495991b7852b855"),
              digest.digest(new byte[0]), "SHA-256 empty body");
        equal(HEX.parseHex(
                "ba7816bf8f01cfea414140de5dae2223"
              + "b00361a396177a9cb410ff61f20015ad"),
              digest.digest(utf8("abc")), "SHA-256 abc");
        System.out.println("PASS SHA-256 body vectors");
    }

    private static void streamingAndReset()
            throws GeneralSecurityException {
        byte[] key = utf8("Jefe");
        byte[] a = utf8("what do ya want ");
        byte[] b = utf8("for nothing?");
        byte[] all = utf8("what do ya want for nothing?");
        byte[] expected = hmac(key, all);

        Mac mac = Mac.getInstance(ALG);
        mac.init(new SecretKeySpec(key, ALG));
        mac.update(a);
        mac.update(b);
        equal(expected, mac.doFinal(), "chunked MAC");

        // doFinal resets the engine back to initialized state with the same key.
        equal(expected, mac.doFinal(all), "reuse after doFinal");

        // reset discards accumulated input while keeping the initialized key.
        mac.update(utf8("discard this"));
        mac.reset();
        equal(expected, mac.doFinal(all), "reset discards partial data");
        System.out.println("PASS update/doFinal/reset");
    }

    private static void mutationAndEncoding()
            throws GeneralSecurityException {
        byte[] key = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] message = utf8("POST\n/v1/payments");
        byte[] tag = hmac(key, message);
        require(tag.length == 32, "full tag length");

        String encoded = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(tag);
        require(encoded.length() == 43, "base64url tag length");
        equal(tag, Base64.getUrlDecoder().decode(encoded),
                "base64url round-trip");

        byte[] changedMessage = utf8("PUT\n/v1/payments");
        require(!MessageDigest.isEqual(tag, hmac(key, changedMessage)),
                "message tampering must change tag");

        byte[] changedKey = key.clone();
        changedKey[0] ^= 0x01;
        require(!MessageDigest.isEqual(tag, hmac(changedKey, message)),
                "key change must change tag");
        System.out.println("PASS tag size/encoding/mutation");
    }

    private static void canonicalFixture()
            throws GeneralSecurityException {
        String bodyHash = HEX.formatHex(
                MessageDigest.getInstance("SHA-256")
                  .digest(new byte[0]));
        String actual = String.join("\n",
                "hmac-v1",
                "POST",
                "/v1/payments?currency=VND",
                "application/json",
                "merchant-17",
                "key-test-1",
                "1795824000",
                "b75sZVQmhTBcfnX-bNbGqw",
                bodyHash);
        // Independently authored golden literal to avoid false greens when
        // signer and verifier share a buggy helper.
        String golden =
                "hmac-v1\n"
              + "POST\n"
              + "/v1/payments?currency=VND\n"
              + "application/json\n"
              + "merchant-17\n"
              + "key-test-1\n"
              + "1795824000\n"
              + "b75sZVQmhTBcfnX-bNbGqw\n"
              + "e3b0c44298fc1c149afbf4c8996fb924"
              + "27ae41e4649b934ca495991b7852b855";
        require(golden.equals(actual), "canonical fixture");
        require(!actual.endsWith("\n"), "no final LF");
        System.out.println("PASS canonical fixture");
    }

    private static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private static void equal(byte[] expected, byte[] actual,
                              String label) {
        require(MessageDigest.isEqual(expected, actual), label);
    }

    private static void require(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError("FAIL " + label);
        }
    }
}
~~~

Save as `HmacAlgorithmSelfTest.java` and run (learner environment):

~~~bash
javac HmacAlgorithmSelfTest.java
java HmacAlgorithmSelfTest
~~~

Expected output:

~~~text
PASS RFC 4231 case 1
PASS RFC 4231 case 2
PASS SHA-256 body vectors
PASS update/doFinal/reset
PASS tag size/encoding/mutation
PASS canonical fixture
ALL PASS (6 groups)
~~~

The program throws `AssertionError` if any check fails. Validating against independent algorithm vectors avoids "false green tests" that compute expected values using the same function under test. `canonicalFixture` here is an **illustrative structural fixture**; production systems also need independently authored golden vectors for complete HTTP requests between client and server.

**Sample scope:** this code runs no HTTP server, performs no key ID lookup, and has no nonce store. Those layers require dedicated tests; `ALL PASS` **does not mean** a production API is secure.

## 6. Testing Provider Selection and JCA Lifecycle

In Java, HMAC-SHA-256 is typically named `HmacSHA256` in `javax.crypto.Mac`. Inspect the provider after key initialization:

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(testKey, "HmacSHA256"));

System.out.println(mac.getAlgorithm());
System.out.println(mac.getProvider().getName());
System.out.println(mac.getMacLength());
~~~

| Test case | Expected |
|---|---|
| `Mac.getInstance("HmacSHA256")` on supporting runtime | Engine returned for initialization |
| Missing or unsupported algorithm/provider | `NoSuchAlgorithmException`/`NoSuchProviderException` per overload |
| `doFinal` before `init` | `IllegalStateException` |
| Key rejected by provider | `InvalidKeyException` during `init` |
| `update(a), update(b), doFinal()` | Matches `doFinal(a || b)` |
| Calling `doFinal` again with same data afterward | Same result, as engine resets to post-init state |
| `reset` after partial updates | Discards fed message data; **retains the key** |
| Same vector across two supporting providers/key types | Identical tag; provider names may differ |
| Two concurrent clients/threads | No cross-request key or data contamination |

**Never share a static `Mac` across concurrent requests**: `Mac` is stateful and not guaranteed thread-safe. Creating and initializing a `Mac` per calculation is easiest to verify; any thread-local or pooling scheme requires strict lifecycle management.

Do not hard-require a provider named `SunJCE` across every environment. HSM/PKCS#11 or policy-governed runtimes use different providers. If provider pinning is mandated, verify availability and `SecretKey` compatibility at startup.

### 6.1. Cross-Provider and Cross-Language Testing

1. Fix **raw key bytes, canonical bytes, algorithm, and output encoding**.
2. Compute the tag with Java provider A; recompute with Java provider B or an implementation in another language.
3. Compare **raw tag bytes**. On mismatch, check input bytes, key encoding, algorithm, and output encoding before suspecting library bugs.
4. Record runtime/provider versions and anchor tests to public reference vectors.

Cross-provider tests are especially valuable when Java clients, third-party payment gateways, and multi-language backends share an HTTP signing contract.

## 7. Golden Fixtures for Canonical Requests

In HTTP HMAC, **the right algorithm with wrong canonicalization still yields wrong MACs**. The signing contract must specify signed components, ordering, charset, URI/header normalization, body rules, delimiters, and tag encoding.

An illustrative application contract `hmac-v1`:

| Line | Data | Rule |
|---|---|---|
| 1 | Version `hmac-v1` | Literal |
| 2 | Method | HTTP token, e.g., `POST` |
| 3 | Raw target | Unmodified encoded path + query, e.g., `/v1/payments?currency=VND` |
| 4 | Content-Type | Trimmed at both ends, lowercased with `Locale.ROOT`, empty string if absent |
| 5 | Client ID | `X-Client-Id` matching format specification |
| 6 | Key ID | `X-Key-Id` |
| 7 | Timestamp | `X-Timestamp`, canonical decimal Unix seconds |
| 8 | Nonce | `X-Nonce`, unpadded Base64URL of 16–32 CSPRNG bytes |
| 9 | Body digest | SHA-256 of **raw body bytes**, lowercase hex |

Lines are joined by **LF** (`\n`), no trailing LF, and embedded CR/LF in fields is forbidden. Canonical text uses **UTF-8**; the wire tag is unpadded `Base64URL` of 32-byte HMAC-SHA-256. `X-Signature` is excluded from the string to sign in this illustrative contract.

**Golden fixtures must test exact bytes**, not post-parse values:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: key-test-1
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-hmac-tag>

~~~

With an **empty body**, the canonical text is:

~~~text
hmac-v1
POST
/v1/payments?currency=VND
application/json
merchant-17
key-test-1
1795824000
b75sZVQmhTBcfnX-bNbGqw
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

There is no trailing LF. In the example, `<base64url-hmac-tag>` is a placeholder; real programs or tests use the tag computed from a **test secret** and exact canonical bytes. Computing expected values using the same canonicalization helper is insufficient; maintain independently authored input fixtures and expected canonical text.

### 7.1. Key Canonicalization Tests

| Variant | What to verify |
|---|---|
| Query `a=1&b=2` vs. `b=2&a=1` | When signing raw target, canonical strings must be **byte-distinct** |
| Encoded slash `%2F` vs. `/` | Do not silently decode or re-encode unless mandated by contract |
| Raw body `{"a":1,"b":2}` vs. `{"b":2,"a":1}` | Use **raw bytes**, never JSON semantic equality |
| Empty body vs. whitespace-only body | SHA-256 digests must differ |
| Content-Type casing | Normalize strictly per contract rules |
| Duplicate signed headers | Reject ambiguity; never merge or pick first silently |
| Missing header | Missing required fields must fail; Content-Type may map to empty string if allowed by contract |
| Decimal timestamp with leading zero | Reject if contract mandates canonical form |
| Nonce with Base64 padding or invalid chars | Reject format; never silently sanitize input |
| LF vs. CRLF, trailing LF | Canonical bytes must match contract **byte-for-byte** |

**Golden fixture** tests should also pinpoint where normalization occurs in the HTTP pipeline. At the verification point, the framework may already have decoded URIs or parsed bodies; document "which data is signed" and never reconstruct from deserialized DTOs when the contract signs raw bytes.

## 8. Testing Signature Comparison and Malformed Inputs

A MAC verifier must validate **length and encoding** before comparing tags:

~~~java
import java.security.MessageDigest;
import java.util.Base64;

// "expected" is the 32-byte raw HMAC recomputed with the right secret.
// "signatureHeader" is the signature supplied by the HTTP client.
boolean matches(byte[] expected, String signatureHeader) {
    if (expected == null || expected.length != 32
            || signatureHeader == null || signatureHeader.length() != 43) {
        return false;
    }
    final byte[] received;
    try {
        received = Base64.getUrlDecoder().decode(signatureHeader);
    } catch (IllegalArgumentException e) {
        return false;
    }
    if (received.length != 32
            || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(received).equals(signatureHeader)) {
        return false;
    }
    return MessageDigest.isEqual(expected, received);
}
~~~

Note this is an **illustrative method snippet**, not a standalone Java file. Here `String.equals` checks only **canonical Base64URL encoding**; `MessageDigest.isEqual` compares **tag bytes**. Bound input length before decoding and never log the expected tag.

### 8.1. "Modify One Signed Component" Test Cases

Starting from a valid signed request, alter **just one** component while keeping the original tag:

| Modification | Expected outcome |
|---|---|
| `POST` to `GET` | Fails signature |
| `/v1/payments` to `/v1/refunds` | Fails signature |
| Add, drop, or reorder signed query param | Fails signature under raw-target contract |
| Change `amount` in body | Fails signature |
| Alter body bytes while keeping JSON semantically equal | Fails when signing raw body |
| Change `X-Client-Id` | Key lookup fails or MAC fails |
| Change `X-Key-Id` | Key lookup fails or MAC fails |
| Change `X-Timestamp` or `X-Nonce` | MAC fails; plus time/nonce rules |
| Truncate tag by one byte or add Base64URL padding | Format validation rejects |
| Same tag bytes re-encoded as standard Base64 | Rejected if contract mandates canonical Base64URL |

**Intentional exception:** if the contract normalizes `Content-Type` by trimming and lowercasing, changing only casing or leading/trailing whitespace yields **the same canonical string**. That is expected behavior, not a test bug; distinguish normalized fields from raw-byte fields.

### 8.2. Negative Tests Must Not Become Brute-Force Attacks

Use **dedicated test secrets** and a finite set of test cases to verify wrong keys/algorithms. Never hammer production with key guesses or measure live API timings to "prove" HMAC strength. Algorithm testing relies on RFC vectors, key generation controls, and verifier design—not live brute forcing as a security metric.

## 9. Key Rotation and Algorithms: Testing by Key Status

A mathematically valid HMAC **does not guarantee** request acceptance. The server looks up `(clientId, keyId, audience)` to retrieve the secret and status:

| Key status | Meaning | Expected test outcome |
|---|---|---|
| `ACTIVE` | Current key authorized for verification | Valid signature, timestamp, and nonce establish principal |
| `VERIFY_ONLY` | Legacy key inside brief overlap window | Verifies before deadline; rejected after deadline |
| `REVOKED` | Revoked key | Rejected even when HMAC matches |
| Key ID not owned by client | Record belongs to another principal/audience | Rejected; never try another client's secret |
| Unknown key ID | No matching record | Rejected; never fall back to a default secret |

Run boundary tests **before**, **at**, and **after** key expiration using an injected mock clock to avoid flaky tests. If the receiver pins algorithms per key record or version, reject unapproved switches. Upon secret compromise, revocation must take effect immediately without waiting for normal overlap expiry.

Every verification using a specific key must call `Mac.init` with **that session/request's key**; `mac.reset()` **does not** switch keys. If pooling `Mac` instances, explicitly test that tenant A's key is never used to verify tenant B.

## 10. Timestamp, Nonce, and Idempotency: Testing Beyond the Algorithm

HMAC **does not prevent replay**. An attacker holding a captured valid request/tag can replay it verbatim if the receiver checks only the MAC.

Illustrative policy:

~~~text
now - 300 <= signedTimestamp <= now + 300
verify HMAC-SHA-256 over exact canonical bytes
reserve nonce after MAC passes under key (clientId, keyId, nonce)
atomic insert-if-absent with TTL covering full valid timestamp window
~~~

For a ±300-second window, a **600-second** TTL from initial receipt is an illustrative choice covering the entire timeframe a timestamp can stay valid. Production systems must also account for clock skew, queue delays, and time sources.

| Test case | Expected outcome |
|---|---|
| Timestamp equals `now`, valid MAC, fresh nonce | Acceptable |
| Timestamp earlier than `now - 300` | Reject |
| Timestamp later than `now + 300` | Reject |
| Timestamp exactly on `now ± 300` boundary | Matches contract's `≤` inequality |
| Replay same MAC, timestamp, nonce | Second request rejected |
| Two requests with same nonce arrive concurrently at two nodes | At most one reservation succeeds |
| Nonce store failure or unreachable | **Fail closed**; never skip replay check |
| Invalid MAC with nonce matching a valid request | Must not occupy the nonce before MAC passes |
| Valid retry with fresh timestamp/nonce | Re-authenticates, yet needs **idempotency** to stop duplicate transactions |

Never use long `Thread.sleep` calls to wait out expiration. Inject a `Clock` or controllable time source, paired with an atomic mock nonce store in unit tests and real Redis/shared store in integration tests. An in-memory store in unit tests **does not prove** multi-node safety.

## 11. Testing Proxies/Gateways and HTTP Compatibility

JCA HMAC computations can be completely right while receivers still reject because infrastructure modified the request:

| Infrastructure component | Test scenario | Risk / what to prove |
|---|---|---|
| API gateway rewrite | `/external/v1` → `/v1` | Verification point uses exact target sender signed, or contract normalizes cleanly |
| Path normalization | `%2F` vs. `/`, `%20`, `+` character | No silent incorrect decode/re-encode |
| Query parsing | Reordering, duplicate query keys, empty query | Raw query preserved or deterministically canonicalized |
| Header transformation | Duplicate headers, casing, whitespace, injected `Content-Type` | Signed headers stay consistent and unambiguous |
| Body transformation | Gzip/ungzip, UTF-8, JSON re-serialization | Raw body hash operates on identical bytes per contract |
| HTTP/2 → HTTP/1.1 | Mapping `:path`, authority, framing | No loss of signed fields |
| Multi-node | Replay across two instances | Centralized atomic nonce store |
| Trusted proxy metadata | Client spoofs `X-Original-URI` | Proxy strips/overwrites external headers |

Route integration tests through the **exact WAF/API gateway/reverse proxy/service configuration** used in production. You can inspect raw targets, body digests, and signed header sets using non-sensitive test payloads at boundaries. Never log raw production secrets, expected HMACs, or PII bodies.

Typical architectural choices are **verify at the edge before rewrites** or **pass trusted original metadata from an authorized proxy** under a formal contract. Never "fix" HMAC failures by disabling signature checks.

### 11.1. A Diagnostic Test Scenario

Sender signs:

~~~text
POST /public/v1/payments?b=2&a=1
~~~

Gateway strips prefix and sorts query; backend sees:

~~~text
POST /v1/payments?a=1&b=2
~~~

Under a **raw request target** signing contract, the two canonical strings differ. In integration testing:

1. Record the **expected raw target** at the sender using a fixture.
2. Route the test through the gateway and record the **actual target used by the verifier**.
3. Confirm HMAC fails for the right reason; do not mask the bug with overly permissive normalization.
4. Move verification to the edge or pass a trusted original target, then re-run the test.

This discrepancy is an **HTTP normalization** issue, not evidence of a bug in HMAC-SHA-256 or `Mac.getInstance`.

## 12. Separating Authentication, Authorization, and Business Tests

A request with a valid HMAC proves the sender knows the shared secret for the corresponding key record. After authentication, the principal enters authorization:

~~~text
authentication:
  principal = merchant-17
  keyId = key-2026-11
  hmac = valid
  timestamp = valid
  nonce = new

authorization:
  action = payments:create
  resource = order-123
  resourceOwner = merchant-42
  decision = DENY
~~~

Here **the HMAC algorithm test must pass** while **authorization must deny**, because principal `merchant-17` lacks permission to create a payment on `merchant-42`'s resource. If tests only check "valid signature implies API succeeds" without cross-tenant cases, they miss a severe vulnerability even with perfect cryptography.

Conversely, when a signature is tampered with, the request must be rejected **before** creating an authenticated principal or running business logic. Internal logs/metrics should distinguish `invalid_signature`, `stale_timestamp`, `replayed_nonce`, and `permission_denied`, while external responses avoid leaking secret/key metadata.

## 13. Organizing the Test Suite in Projects and CI

To aid diagnosis, organize tests into clear groups:

~~~text
Crypto KAT:
  SHA-256 vectors
  HMAC-SHA-256 RFC 4231 cases
  provider + tag length

Canonical contract:
  golden byte fixtures
  URI/header/body transformations
  charset/encoding and separators

Verifier:
  correct and incorrect keys
  signature decode and comparison
  key ID/audience/rotation

Replay and authorization:
  boundary timestamps
  atomic nonce contention
  tenant/action/resource policies

Integration:
  HTTP/1.1 and HTTP/2
  reverse proxy/gateway route
  multiple verifier nodes
~~~

**Rules to avoid false green tests:**

1. **Expectations must be independent** of the code under test: use RFC vectors, manually authored canonical fixtures, or a trusted second implementation.
2. **Assert exact output bytes**, not merely length, HTTP status, or absence of exceptions.
3. **Fix test timestamps/nonces** and use an injected clock to test boundaries accurately.
4. **Never use production secrets**; use fixed test keys for vectors and CSPRNG keys for provisioning tests.
5. **Do not claim CSPRNG strength from a few statistical samples**; review entropy sources and provisioning flows.
6. **Avoid hardcoding provider assumptions** unless production pins a provider—in which case explicitly test that configuration.
7. **Never log raw secrets or expected production tags** on test failure; for public vector tests, logging test label and provider suffices.
8. **Re-run on dependency/JDK/gateway upgrades**: runtime/provider or proxy changes raise the value of cross-provider and canonical integration tests.

### 13.1. Completion Checklist

| Group | Acceptance criteria |
|---|---|
| Algorithm | HMAC-SHA-256 matches RFC 4231; SHA-256 body matches vectors |
| Byte handling | UTF-8 keys/canonical text, raw body digest, valid Base64URL/hex formatting |
| Lifecycle | `init` before `doFinal`; no shared stateful `Mac`; `reset` preserves key |
| Tampering | Altering method, target, signed headers, body, timestamp, or nonce invalidates signature |
| Key management | Scoped client/key/audience lookup; rotation and revocation enforced |
| Replay | Duplicate nonces blocked; clock boundaries handled; multi-node concurrency tested |
| Gateway | Canonical bytes match at verification point across real deployment path |
| Authorization | Valid-key principal without permissions is denied |

## 14. Applied Exercises

**Exercise 1 — Hash vs. HMAC:** Someone writes `MessageDigest.getInstance("SHA-256").digest(secret || body)` and calls it an HMAC signature. Point out the design flaw and name the right API to use.

**Exercise 2 — False green test:** Both sender and receiver concatenate canonical fields as `method, bodyHash, path` when the contract specifies `method, path, bodyHash`. Why does their self-contained sign–verify unit test pass? What golden fixture would you add?

**Exercise 3 — Negative tests:** Starting from a valid signature on a JSON body request, design six tampering tests, including one changing body whitespace without altering JSON semantics.

**Exercise 4 — Providers:** Two JDKs report different provider names yet produce identical RFC 4231 tags. What does that indicate? If an HSM rejects `SecretKeySpec`, which test separates a key-type error from an algorithm error?

**Exercise 5 — Replay race:** Two copies of a request sharing the same nonce hit two verifier nodes nearly simultaneously. What nonce write operation is required, and why can "GET then SET" fail?

**Exercise 6 — Valid HMAC yet rejected:** A request is validly signed with a `REVOKED` key or targets another tenant's resource. In each case, which pipeline step must reject it, and why is it not a `Mac.getInstance` failure?

## 15. Key Takeaways

**Testing algorithms** in HMAC request authentication must prove both **cryptographic correctness** and **protocol byte accuracy**. Start with independent test vectors for SHA-256 and HMAC-SHA-256, verifying `Mac.getInstance/init/doFinal`, tag length, encoding, and provider. Next, pin canonical requests with golden fixtures, tamper-test method/URI/headers/body, verify key rotation and replay protection, run integration tests across proxies/gateways, and confirm independent authorization. **A valid MAC is only one link in deciding whether to allow an HTTP request.**

**References:**

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): definition of HMAC.
- [RFC 4231 — Identifiers and Test Vectors for HMAC-SHA-224/256/384/512](https://www.rfc-editor.org/rfc/rfc4231): independent HMAC test vectors.
- [FIPS 180-4 — Secure Hash Standard](https://csrc.nist.gov/pubs/fips/180-4/upd1/final): SHA-2 family and SHA-256 specification.
- [Java SE 17 — javax.crypto.Mac API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): `getInstance`, `init`, `update`, `doFinal`, `reset`, and `getMacLength`.
- [Java SE 17 — MessageDigest API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): hashing, `digest`, and `isEqual`.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference standard for signing HTTP components. The `hmac-v1` contract in this lesson is an **illustrative application example**, not implicitly compliant with RFC 9421.
