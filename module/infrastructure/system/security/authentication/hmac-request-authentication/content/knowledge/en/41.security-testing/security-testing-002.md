# Fuzzing the Query Parser — Testing Query Robustness and Consistency in HMAC Authentication

## 1. Why Is the Query Parser an Attack Surface?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client and server use a **shared secret** to generate and verify HMAC signatures for HTTP requests. A signing contract typically includes the HTTP method, URI (path and query), selected headers, timestamp/nonce, and body digest. The query portion is especially sensitive: many different character sequences can represent the same parameter set, or **be interpreted as different parameter sets by different processing layers**.

For example, the following requests can traverse the gateway, framework, and business code in different ways:

~~~http
GET /v1/orders?user=alice&role=viewer HTTP/1.1
GET /v1/orders?role=viewer&user=alice HTTP/1.1
GET /v1/orders?role=viewer&role=admin HTTP/1.1
GET /v1/orders?redirect=%252Fadmin HTTP/1.1
GET /v1/orders?search=hello+world HTTP/1.1
~~~

If the HMAC verification layer signs one version of the query while the controller uses another version, an attacker may find a request that **authenticates successfully yet carries a different business meaning from the signed data**. Layers may inadvertently decode `%xx` twice, turn `+` into a space, drop duplicate parameters, choose the first/last value, or treat `;` as a delimiter.

**Fuzzing the query parser** is the technique of automatically feeding the query parser a wide range of valid, anomalous, and malformed inputs to uncover crashes, inconsistent handling, resource exhaustion, and discrepancies between interpretations. In an HMAC context, the security focus is: **an accepted request must have a single parameter meaning, consistent with the canonical request protected by HMAC**.

This lesson belongs to the **Security testing** chapter. After studying it, learners will be able to:

- Clearly define a query parsing/canonicalization contract, including rejection conditions.
- Build a corpus and a fuzz harness that are reproducible via a fixed seed.
- Write property/invariant tests for canonicalization stability, resource bounds, and duplicate keys.
- Test consistency across the HTTP gateway, Spring/Spring Security, HMAC verifier, and business handler.
- Distinguish HMAC authentication, timestamp/nonce replay protection, and post-authentication authorization.

## 2. Threat Model: What Does the Attacker Control?

Assume an attacker can send HTTP requests with an arbitrary request-target to a public endpoint. The attacker **does not know the shared secret** of other clients, but can try unusually encoded queries or replay a previously validly signed request. In a system with a legitimate but abused client, the attacker might even obtain a validly signed request for a query of their choosing. Therefore, parser bugs matter even when the HMAC uses a sound cryptographic algorithm.

| Input group | Example | Bugs to look for |
|---|---|---|
| Parameter order | `b=2&a=1` / `a=1&b=2` | Inconsistent canonicalization |
| Duplicate keys | `role=user&role=admin` | HTTP parameter pollution; first-wins/last-wins |
| Duplicate after decoding | `role=user&%72ole=admin` | Bypassing duplicate checks performed before decoding |
| Percent-encoding | `x=%2F`, `x=%2f`, `x=%252F` | Wrong number of decodes; signature mismatch |
| Plus and space | `q=a+b`, `q=a%20b`, `q=a%2Bb` | Confusing URI query with form encoding |
| Delimiters | `a=1;b=2`, `x=%26y%3D2` | One layer treats `;`/`&`/`=` as a delimiter differently from another |
| Malformed strings | `x=%`, `x=%G0`, `x=%C0%AF` | Unhandled exceptions, invalid UTF-8 |
| Control characters | `x=%00`, `x=%0D%0Aadmin` | Header/log injection, divergent handling |
| Empty/missing | `x=`, `x`, `&x=1` | Ambiguous contract for empty parameters |
| Large inputs | 5,000 characters, thousands of `a=b` pairs | CPU/memory amplification, DoS |
| Unicode | `q=%C3%A9`, `q=e%CC%81` | Inconsistent Unicode normalization |
| Gateway rewrite | reorders query, decodes before forwarding | Verifier and handler observe different data |

The goal of fuzzing is not merely "no 500 errors." A parser that returns 200 for every input while silently dropping parameters or rewriting queries in multiple ways can still create HMAC and authorization vulnerabilities.

## 3. Locking Down the Query Contract Before Fuzzing

**There is no single canonical query algorithm valid for every API.** Each system must agree on a contract version across the client, verifier, gateway, and handler. The example below adopts a **strict, fail-closed** policy for illustration; adapt it to your real API before applying it.

| Example rule | Policy |
|---|---|
| Parser input | `rawQuery`, without a leading `?`; `null`/empty string indicates no parameters |
| Wire encoding | Accepts only raw ASCII unreserved characters, `+` in values, or `%HH` escape sequences |
| Delimiters | `&` between pairs; `=` required between key and value; `k=` is valid, `k` is invalid |
| Keys | After decoding, must match `[A-Za-z0-9_.~-]+` and be at most 128 bytes |
| Values | May be empty, valid UTF-8, at most 1,024 bytes after decoding |
| Plus sign `+` | **Literal plus**, not a space; canonicalized as `%2B` |
| Percent-encoding | Decoded **exactly once**; `%2f` and `%2F` both become `%2F` |
| Control characters | Reject bytes `0x00–0x1F` and `0x7F` after decoding |
| Duplicate keys | Reject after decoding, including `a` and `%61` |
| Unicode normalization | Preserve code points; **do not** implicitly apply NFC/NFD |
| Sorting | Sort keys after canonical encoding; because keys are unique, there is no tie-breaking order |
| Limits | Raw query at most 4,096 ASCII characters, at most 64 pairs, canonical output at most 4,096 characters |

In this example, the parser preserves meaningful values while sorting **unique keys**. For applications where parameter order is significant, the contract must preserve order or reject unsupported forms; never sort arbitrarily.

Typical cases:

| Input query | Canonical query or outcome |
|---|---|
| `b=2&a=1` | `a=1&b=2` |
| `x=%7e` | `x=~` |
| `q=hello+world` | `q=hello%2Bworld` |
| `q=hello%20world` | `q=hello%20world` |
| `x=%2f` | `x=%2F` |
| `x=%252F` | `x=%252F` (not decoded a second time) |
| `q=%C3%A9` | `q=%C3%A9` (valid UTF-8) |
| `x=` | `x=` (empty value is valid) |
| `x` | **REJECT**: missing equals sign |
| `a=1&%61=2` | **REJECT**: duplicate key `a` after decoding |
| `role=user&role=admin` | **REJECT**: duplicate parameter |
| `x=%C0%AF` | **REJECT**: invalid UTF-8 |
| `x=%0D%0A` | **REJECT**: control character |
| `x=é` | **REJECT**: non-ASCII characters must be percent-encoded |

Some systems intentionally use repeated keys to represent arrays. In that case, you must specify exactly how they are signed **and how the handler consumes all values**. The duplicate-rejection policy in the example eliminates the risk of the verifier inspecting two values while the controller reads only the first or last.

### Boundaries with Path, Body, and Other Headers

`rawQuery` is only **one part** of the canonical request. The HTTP method, path, signed host/headers, body digest, timestamp, and nonce each have their own rules. Do not let the query parser resolve `..` in the path, strip slashes, or alter body bytes. An example agreed signing string might look like:

~~~text
<UPPERCASE_HTTP_METHOD>
<CANONICAL_PATH>
<CANONICAL_QUERY>
<TIMESTAMP_SECONDS>
<NONCE>
<LOWERCASE_HEX_SHA256_OF_BODY>
~~~

Lines are joined with LF bytes and UTF-8 encoded; HMAC-SHA256 is computed over the **exact signing string bytes**. This example illustrates the boundary; a real format should be versioned with independent test vectors shared between client and server.

## 4. A Java 17 Parser for Building the Fuzz Oracle

The following reference code enforces size limits before allocating temporary structures, byte-decodes percent escapes, strictly validates UTF-8, checks duplicates **after** decoding, and then emits the canonical query. Any contract violation throws `BadQueryException`, allowing the HTTP adapter to map it to an appropriate client error rather than a 500.

**`QueryCanonicalizer.java`**

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.StringJoiner;

public final class QueryCanonicalizer {
    public static final int MAX_QUERY_CHARS = 4096;
    public static final int MAX_PAIRS = 64;
    private static final String HEX = "0123456789ABCDEF";

    private QueryCanonicalizer() {}

    public static final class BadQueryException extends IllegalArgumentException {
        public BadQueryException(String reason) {
            super(reason);
        }
    }

    private record Pair(String key, String value) {}

    public static String canonicalize(String rawQuery) {
        if (rawQuery == null || rawQuery.isEmpty()) {
            return "";
        }
        if (rawQuery.length() > MAX_QUERY_CHARS) {
            throw new BadQueryException("query_too_long");
        }

        String[] items = rawQuery.split("&", -1);
        if (items.length > MAX_PAIRS) {
            throw new BadQueryException("too_many_parameters");
        }

        Set<String> seenKeys = new HashSet<>();
        List<Pair> pairs = new ArrayList<>(items.length);

        for (String item : items) {
            int separator = item.indexOf('=');
            if (separator <= 0) {
                // Disallow key-only, empty key, and empty segments (&&, trailing &).
                throw new BadQueryException("expected_key_equals_value");
            }

            String decodedKey = decode(item.substring(0, separator), 128);
            String decodedValue = decode(item.substring(separator + 1), 1024);

            // Policy: keys allow only unreserved ASCII; values may be UTF-8.
            if (!decodedKey.matches("[A-Za-z0-9_.~-]+")) {
                throw new BadQueryException("invalid_parameter_key");
            }
            if (!seenKeys.add(decodedKey)) {
                throw new BadQueryException("duplicate_parameter_key");
            }

            pairs.add(new Pair(encode(decodedKey), encode(decodedValue)));
        }

        // Unique keys: permuting pair order does not alter canonical query.
        pairs.sort(Comparator.comparing(Pair::key));
        StringJoiner result = new StringJoiner("&");
        for (Pair pair : pairs) {
            result.add(pair.key() + "=" + pair.value());
        }

        String canonical = result.toString();
        if (canonical.length() > MAX_QUERY_CHARS) {
            throw new BadQueryException("canonical_query_too_long");
        }
        return canonical;
    }

    private static String decode(String part, int maxBytes) {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        for (int i = 0; i < part.length();) {
            char c = part.charAt(i);
            if (c == '%') {
                if (i + 2 >= part.length()) {
                    throw new BadQueryException("invalid_percent_escape");
                }
                int hi = hexValue(part.charAt(i + 1));
                int lo = hexValue(part.charAt(i + 2));
                if (hi < 0 || lo < 0) {
                    throw new BadQueryException("invalid_percent_escape");
                }
                bytes.write((hi << 4) | lo);
                i += 3;
            } else if (c < 128 && (isUnreserved(c) || c == '+')) {
                // Keep '+' as literal plus; do not use form-url-decoder.
                bytes.write(c);
                i++;
            } else {
                // Includes raw non-ASCII, ';', '#', '?', space, raw '='.
                throw new BadQueryException("disallowed_raw_character");
            }

            if (bytes.size() > maxBytes) {
                throw new BadQueryException("component_too_long");
            }
        }

        byte[] decoded = bytes.toByteArray();
        for (byte b : decoded) {
            int unsigned = b & 0xFF;
            if (unsigned < 0x20 || unsigned == 0x7F) {
                throw new BadQueryException("disallowed_control_character");
            }
        }

        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(decoded))
                    .toString();
        } catch (CharacterCodingException ex) {
            throw new BadQueryException("invalid_utf8");
        }
    }

    private static int hexValue(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        return -1;
    }

    private static boolean isUnreserved(int c) {
        return (c >= 'a' && c <= 'z')
                || (c >= 'A' && c <= 'Z')
                || (c >= '0' && c <= '9')
                || c == '-' || c == '.' || c == '_' || c == '~';
    }

    private static String encode(String value) {
        StringBuilder result = new StringBuilder();
        for (byte b : value.getBytes(StandardCharsets.UTF_8)) {
            int unsigned = b & 0xFF;
            if (isUnreserved(unsigned)) {
                result.append((char) unsigned);
            } else {
                result.append('%')
                        .append(HEX.charAt(unsigned >>> 4))
                        .append(HEX.charAt(unsigned & 0x0F));
            }
        }
        return result.toString();
    }
}
~~~

Given `b=2&a=1`, the parser produces `a=1&b=2`. Given `a=1&%61=2`, both `a` and `%61` decode to `a`, so it is rejected. Given `x=%252F`, decoding once yields the literal characters `%2F`, which re-encodes back to `%252F`: the data is not silently turned into a slash.

**Limitations of this sample:** This is an illustrative policy for an API that accepts unique keys; use this parser only when the framework, routing, and business code layers share the same interpretation. Java `String` here represents the raw ASCII query properly extracted from the request target. A system may need byte-level handling directly if the HTTP stack transforms the request-target before the application sees it.

## 5. Invariants to Fuzz

Effective fuzzing needs a clear oracle: tests must know what conditions **always hold**, rather than merely checking for no crashes.

**Invariant A — totality and safety:** every input ends in one of two outcomes: a valid canonical query or a controlled `BadQueryException`. No `NullPointerException`, `ArrayIndexOutOfBoundsException`, decoding failure leaking as an HTTP 500, or unbounded resource consumption.

**Invariant B — idempotence:** for any accepted query, canonicalizing the result again does not alter the data:

\[
C(C(q)) = C(q)
\]

**Invariant C — pair ordering:** if the set of **unique** keys is unchanged, any permutation of parameter pairs produces the same canonical query under the example policy:

\[
C(a=1\ \&\ b=2) = C(b=2\ \&\ a=1)
\]

**Invariant D — no ambiguity:** parameters duplicated after percent-decoding are rejected, including `a=1&a=2` and `a=1&%61=2`. Changing `+` to `%20` must produce a different canonical output; changing `%2f` to `%2F` must produce the same canonical output.

**Invariant E — bounds:** the parser rejects sizes exceeding the published thresholds and never returns output larger than the canonical limit. Check raw length, decoded component length, and pair count.

**Invariant F — binding to HMAC:** any **differing** business-meaningful change must change the canonical bytes or be rejected. Only variants considered equivalent by the contract (e.g., permuting unique-key pairs, hex escape casing) may share a signature. In this check, verify the signature with a real HMAC; do not conclude safety merely because two strings have different lengths.

**Invariant G — replay protection and authorization:** the parser must not extend timestamps, alter nonces, or skip signature verification. After a valid HMAC, the endpoint must still verify that the principal is authorized for the requested resource.

## 6. JUnit 5: Fixed Corpus and Reproducible Fuzzing

To get started without adding a fuzzing library, you can use JUnit 5 with a fixed corpus and a random loop driven by a **fixed seed**. Concrete cases act as regression tests, while randomization generates variants automatically. These tests run using the existing Java test framework; this lesson does not require running Gradle yourself in STEP 4.

**`QueryCanonicalizerTest.java`**

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

import org.junit.jupiter.api.Test;

class QueryCanonicalizerTest {
    @Test
    void sortsUniqueKeysAndNormalizesPercentEncoding() {
        assertEquals("a=~&b=%2B",
                QueryCanonicalizer.canonicalize("b=+&a=%7e"));
        assertEquals("path=%2F",
                QueryCanonicalizer.canonicalize("path=%2f"));
        assertEquals("path=%252F",
                QueryCanonicalizer.canonicalize("path=%252F"));
        assertEquals("q=%C3%A9",
                QueryCanonicalizer.canonicalize("q=%c3%a9"));
        assertEquals("x=", QueryCanonicalizer.canonicalize("x="));
        assertEquals("", QueryCanonicalizer.canonicalize(""));
    }

    @Test
    void plusAndSpaceHaveDifferentMeanings() {
        assertEquals("q=a%2Bb", QueryCanonicalizer.canonicalize("q=a+b"));
        assertEquals("q=a%20b", QueryCanonicalizer.canonicalize("q=a%20b"));
    }

    @Test
    void rejectsDuplicateKeysBeforeTheyReachBusinessCode() {
        for (String invalid : List.of(
                "role=user&role=admin",
                "a=1&%61=2",
                "x=1&x=1")) {
            assertThrows(QueryCanonicalizer.BadQueryException.class,
                    () -> QueryCanonicalizer.canonicalize(invalid), invalid);
        }
    }

    @Test
    void rejectsMalformedAndAmbiguousInputs() {
        for (String invalid : List.of(
                "a", "=x", "a=1&", "a=1&&b=2",
                "a=%", "a=%G0", "a=%C0%AF", "a=%FF",
                "a=%00", "a=%0D%0Aadmin", "a=bad value",
                "a=1;b=2", "a=1#fragment", "a=1=2",
                "a=é")) {
            assertThrows(QueryCanonicalizer.BadQueryException.class,
                    () -> QueryCanonicalizer.canonicalize(invalid), invalid);
        }
    }

    @Test
    void rejectsOversizedRequests() {
        assertThrows(QueryCanonicalizer.BadQueryException.class,
                () -> QueryCanonicalizer.canonicalize(
                        "x=" + "a".repeat(4096)));

        List<String> tooManyPairs = new ArrayList<>();
        for (int i = 0; i < 65; i++) {
            tooManyPairs.add("k" + i + "=x");
        }
        assertThrows(QueryCanonicalizer.BadQueryException.class,
                () -> QueryCanonicalizer.canonicalize(
                        String.join("&", tooManyPairs)));
    }

    @Test
    void fuzzValidUniquePairsAcrossPermutations() {
        Random random = new Random(0x5EEDL);
        String[] values = {"", "1", "%7e", "hello+world", "%E2%82%AC", "%252F"};

        for (int iteration = 0; iteration < 2_000; iteration++) {
            List<String> pairs = new ArrayList<>();
            int count = 1 + random.nextInt(12);
            for (int i = 0; i < count; i++) {
                pairs.add("k" + i + "="
                        + values[random.nextInt(values.length)]);
            }

            String expected = QueryCanonicalizer.canonicalize(
                    String.join("&", pairs));
            Collections.shuffle(pairs, random);
            String permuted = String.join("&", pairs);

            assertEquals(expected, QueryCanonicalizer.canonicalize(permuted),
                    "iteration=" + iteration + ", raw=" + permuted);
            assertEquals(expected, QueryCanonicalizer.canonicalize(expected),
                    "canonical must be idempotent");
        }
    }

    @Test
    void fuzzArbitraryAsciiWithoutUnexpectedCrashes() {
        Random random = new Random(0xBADC0DEL);
        String alphabet = "abAB09-_.~+%=&;#?[] \r\n";

        for (int iteration = 0; iteration < 20_000; iteration++) {
            int length = random.nextInt(128);
            StringBuilder raw = new StringBuilder(length);
            for (int i = 0; i < length; i++) {
                raw.append(alphabet.charAt(random.nextInt(alphabet.length())));
            }

            try {
                String canonical = QueryCanonicalizer.canonicalize(raw.toString());
                assertTrue(canonical.length()
                        <= QueryCanonicalizer.MAX_QUERY_CHARS);
                assertEquals(canonical, QueryCanonicalizer.canonicalize(canonical),
                        "iteration=" + iteration);
            } catch (QueryCanonicalizer.BadQueryException expected) {
                // Input rejected per contract.
                // Any other exception type must fail the test.
            }
        }
    }
}
~~~

**Why two fuzz loops?** A raw random character generator mostly produces invalid inputs. If you simply catch exceptions and ignore them, tests can pass green even though most valid-data code paths were never exercised. The `fuzzValidUniquePairsAcrossPermutations` loop intentionally generates valid data to test meaningful transformations; `fuzzArbitraryAsciiWithoutUnexpectedCrashes` hunts parser bugs on chaotic inputs.

In CI, record the seed, iteration count, and minimal failing input. When an input triggers a bug, promote it to the fixed regression suite before extending the fuzz duration. Do not write tokens, shared secrets, or sensitive bodies into fuzz artifacts.

## 7. Using a Fuzzing Engine to Dig Deeper into the Parser

For systems requiring continuous fuzzing, you can use a Java coverage-guided fuzzing engine such as **Jazzer**. Configure the illustrative target below according to the documentation for your engine version. The engine mutates input bytes to explore `%HH` branches, malformed UTF-8, duplicate keys, and length limits.

**`QueryParserFuzzTarget.java`**

~~~java
import java.nio.charset.StandardCharsets;

public final class QueryParserFuzzTarget {
    private QueryParserFuzzTarget() {}

    // Entry point accepting byte[] per Jazzer convention.
    public static void fuzzerTestOneInput(byte[] input) {
        String raw = new String(input, StandardCharsets.ISO_8859_1);
        try {
            String canonical = QueryCanonicalizer.canonicalize(raw);
            String secondPass = QueryCanonicalizer.canonicalize(canonical);
            if (!canonical.equals(secondPass)) {
                throw new AssertionError("Non-idempotent canonical query: " + raw);
            }
        } catch (QueryCanonicalizer.BadQueryException expected) {
            // Rejection is the normal outcome for a strict parser.
        }
    }
}
~~~

You can seed a corpus with strings such as `a=1`, `b=2&a=1`, `a=%2f`, `a=%252f`, `a=%C3%A9`, `a=+`, `a=1&%61=2`, `a=%`, `a=%FF`, `a=%00`, and `a=1&&b=2`. Add a token dictionary including `%`, `&`, `=`, `+`, `;`, `#`, `%25`, `%2F`, `%20`, `%00`, and the 4,096/4,097-character boundary.

The engine reports a crash when the target throws an unexpected exception or fails an assertion. Coverage data and failures must be triaged: a parser bug can be a security bug if an HMAC request is wrongly accepted, or a stability/performance issue. CPU/memory limits and timeouts should be monitored separately; a short property test does not prove the parser resists every form of DoS.

## 8. End-to-End Testing: Parser ↔ HMAC ↔ Gateway ↔ Controller

Unit fuzzing alone only verifies the internal parser. For HMAC request authentication, you must also verify that **the signed data, the verified data, and the data the handler acts upon** share the same semantics. A system can have a flawless parser in the verifier yet still be insecure if Spring MVC or the gateway parses under different rules.

~~~mermaid
flowchart LR
    A["HTTP client<br/>raw request-target"] --> B["Proxy / gateway"]
    B --> C["HMAC verifier<br/>canonical request"]
    C --> D["Timestamp + nonce<br/>replay protection"]
    D --> E["Controller<br/>query parameter binding"]
    E --> F["Authorization<br/>business action"]
~~~

For each fuzz input, capture controlled observations from both ends: canonical bytes or a hash of canonical bytes at the verifier, the parameter list seen by the handler (in test environments only), the authenticated principal, and the HTTP status. Compare against the chosen contract. Cases rejected by the verifier must stop before reaching the controller.

Core scenarios:

1. **Same semantics, different spelling.** Sign `b=2&a=1` and send `a=1&b=2`. If the policy sorts unique keys, both share canonical bytes. The gateway/handler must see the same parameter set. If the framework preserves order for business decisions, the canonical policy must change.
2. **Different semantics, reusing the signature.** Sign `role=user`, then send `role=admin` with the old signature. Must be rejected as `signature_invalid`. If `role=user&role=admin` is signed, duplicates must be rejected before executing business logic.
3. **Duplicate after decoding.** Send `role=user&%72ole=admin`. The verifier's parser must reject immediately; do not allow the controller to pick `role=admin` while the verifier only saw `role=user`.
4. **Plus/space differential.** Sign `q=a+b`. If the gateway converts `+` to a space before the verifier or controller, results can diverge. Depending on the contract, reject the request or configure the gateway to preserve semantics, then verify with a test.
5. **Double decoding.** `file=%252Fadmin` must differ from `file=%2Fadmin`. If the service decodes a second time, the business value could turn into `/admin` even though the HMAC signed a different value.
6. **Percent-encoding case.** `x=%2f` and `x=%2F` should canonicalize identically, but only if every layer agrees.
7. **Expired request or replayed nonce.** Even with a valid query and valid HMAC, a request with an out-of-window timestamp or reused nonce must be rejected; fuzzing must not bypass replay protection.
8. **Key rotation.** Sign with an old key still permitted for verification during rotation, then fuzz the query. No key may allow bypassing parser errors or timestamp policies.
9. **Authorization.** A request with a valid HMAC may still lack permission to call the endpoint, access a `tenantId`, or update an order. Tests ensure authorization results cannot be bypassed via duplicate parameters, unusual encoding, or rewrites.

### Specific Checkpoints in Spring

- Ensure the verifier and controller read from query data with unified semantics. Do not verify over the raw query one way while letting `@RequestParam` or `MultiValueMap` parse differently without testing.
- Test HTTP server and proxy behavior on `;`, percent-encoded delimiters, multi-value queries, invalid characters, and request-targets rejected before entering the filter. Those rejections must still be recorded as deliberate security test outcomes.
- Ensure the verifier runs before endpoint authorization, checks timestamp/nonce per contract and verifies the signature, and never passes a rejected request to the business handler.
- If the gateway rewrites queries or normalizes URLs, compare the actual input **before the gateway**, the payload delivered to the verifier, and the values bound by the handler. Never assume layers preserve bytes or parameter ordering automatically.
- Avoid logging entire queries containing PII, tokens, or signatures; use error codes, correlation IDs, and safe hashes in test diagnostics.

## 9. Completion Criteria and Defect Classification

| Finding | Practical classification | Remediation |
|---|---|---|
| Malformed query throws an unhandled exception | Robustness / availability | Catch parse errors, return API-defined 4xx |
| Duplicate key makes HMAC and controller disagree | **Security correctness** | Align parsers or reject duplicates |
| Signed string changes across gateway rewrites | Compatibility / security boundary | Finalize canonical target and proxy contract |
| Oversized input spikes CPU/memory | Availability / DoS | Cap length, pair count, decoded size |
| Query changes semantics yet old signature still accepted | **Authentication bypass candidate** | Audit canonicalization, trace pipeline, fix immediately |
| Valid HMAC yet principal accesses unauthorized resource | **Authorization issue** | Enforce access control by principal, resource, tenant |
| Timestamp/nonce skipped when parser throws/falls back | Replay protection failure | Fail closed; do not proceed after errors |
| Minimized failing fuzz corpus case | Regression finding | Add minimal test with seed, input, and expected result |

Practical checklist when completing the exercise:

- [ ] Formal query contract and positive/negative vectors aligned with that contract.
- [ ] Fuzz both valid and invalid inputs; reproducible seeds; minimized failing inputs saved.
- [ ] Test duplicates after decoding, Unicode/UTF-8, percent-encoding, `+`, `&`, `=`, `;`, and length limits.
- [ ] Test stability `C(C(q)) = C(q)` and canonicalization consistency.
- [ ] Any query altering semantics is rejected or yields different canonical bytes/HMAC.
- [ ] Gateway, security filter, and controller handle queries consistently.
- [ ] Timestamp, nonce, key rotation, canonical body/headers, and authorization remain intact under parser errors.

**Extended exercise:** Add a property test using a generator that produces only queries with unique keys and diverse UTF-8 values; then deliberately feed `a=1&%61=2` into the end-to-end harness through the gateway. Verify the request is rejected **before the handler**, regardless of signature value or query order. Next, sign two requests `x=%2F` and `x=%252F`, proving they represent two distinct values under the contract and cannot share an HMAC signature.
