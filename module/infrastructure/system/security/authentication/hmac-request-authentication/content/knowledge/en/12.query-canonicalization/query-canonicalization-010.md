# Testing Canonical Queries

## 1. Why Is Testing Canonical Queries Part of HMAC Security?

In HTTP request authentication using **HMAC and a shared secret**, the client constructs a **canonical request** from the HTTP method, URI, headers, and/or body according to a signing contract. The client then computes the HMAC; the server reconstructs the canonical request and verifies the signature using the corresponding key. For query strings, the following representations can produce different bytes:

```text
?a=1&b=2
?b=2&a=1
?q=a%20b
?q=a+b
?path=a%2Fb
?path=a/b
```

If the sender and verifier **do not share exact rules** on parameter ordering, delimiters, percent-encoding, UTF-8, and repeated keys, HMAC verification can fail even on valid requests. More dangerously, if **the verifier's interpretation of the query differs from the router or business layer's interpretation**, a valid signature can protect data that **does not match the resource or action executed by the server**.

This lesson belongs to the **Query canonicalization** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The module designs HTTP authentication using HMAC over a canonical request, covering signature verification, timestamp/nonce replay protection, key rotation management, proxy/gateway testing, and separating authentication from authorization. The focus of this lesson is not merely describing a canonicalization algorithm, but **building a testing strategy that proves multiple implementations yield identical signed bytes and expose no ambiguous query interpretations**.

After this lesson, learners will be able to:

- Write test vectors containing **raw query → canonical query → canonical request bytes → expected HMAC**.
- Test **ordering**, **percent triplets**, `+` signs, UTF-8 Unicode, empty values, and **duplicate keys**.
- Separate **canonicalizer correctness tests** from **HMAC verification tests**, anti-replay, and authorization.
- Apply **metamorphic/property-based tests**, mutation tests, and fuzzing.
- Test across HTTP clients, reverse proxies/API gateways, and Java web frameworks.
- Diagnose byte-by-byte mismatches without exposing shared secrets in production.

## 2. An Explicit Normalization Contract Must Preceded Writing Tests

There is no **single universal canonical query algorithm** automatically applicable to every HMAC API. Some systems sign the **raw query string** verbatim as transmitted over HTTP; others parse name/value pairs, normalize, and sort. Those choices produce different outputs.

For reproducible testing, this lesson selects the **`HMAC-SHA256-V1`** contract using a **normalize-and-sort** strategy with the explicit rules below. This is **this lesson's illustrative contract**, not a mandatory HTTP signing standard.

| Property | V1 rule |
| --- | --- |
| Input | **Raw query** without `?`, taken from the public request target |
| Absent query | `null` or empty string canonicalizes to `""` |
| Parameter pairs | Split raw query by `&`, **preserving** empty elements to detect errors |
| `=` sign | Each element must contain `=`; the first `=` splits name and value |
| Name | Must be non-empty after decoding |
| Value | May be empty, e.g., `a=` |
| Characters in raw components | Accept only ASCII **unreserved** (`A-Z a-z 0-9 - . _ ~`) or percent triplet `%HH` |
| Percent-encoding | Decode **once**; input hex is case-insensitive; output encoder uses **uppercase hex** |
| Bytes and Unicode | Byte sequence after percent-decoding must be **valid UTF-8**; decoder reports errors instead of substituting bad characters |
| Control characters | Reject decoded control characters, including `NUL`, `CR`, and `LF` |
| Spaces | Represented as `%20`, never `+` |
| Literal plus sign | Represented as `%2B`; raw `+` is invalid in V1 |
| Ordering | Sort **encoded name**, then **encoded value**, in ascending ASCII byte order |
| Duplicate keys | **Reject** names that collide **after normalization**, including `x` and `%78` |
| Empty segments | Reject `a=1&&b=2` or trailing `&` |
| Illustrative limits | Raw query at most 8,192 characters; at most 64 pairs |
| Canonical output | `name=value` joined by `&`, without `?` |

**Why choose the duplicate-key rejection policy?** Frameworks may pick the first value, the last value, or the full list for `merchantId=m-42&merchantId=m-99`. If the canonicalizer sorts while the application uses position to resolve the merchant, **two different raw requests can share the same signature while causing different business effects**. A contract forbidding duplicates prevents this class of conflict. APIs genuinely needing multi-value queries must design **another version** permitting duplicates under agreed semantics, ordering, and authorization policy.

### 2.1. Three Concepts to Distinguish

1. **Raw query**: the escaped character sequence in the request target, e.g., `z=%7e&path=a%2fb`.
2. **Canonical query**: the standard V1 representation, e.g., `path=a%2Fb&z=~`.
3. **Parsed business parameters**: the data the application uses to look up a merchant, run a search, or enforce authorization; trustworthy only when parser and validator match the signing contract.

Normalization can map multiple raw strings to **the exact same** canonical string. That is safe only if every layer shares **identical query semantics**. An additional defensive option is requiring **wire queries to already be canonical**, i.e., rejecting requests when `rawQuery != canonicalQuery`. Under this strict policy, the sender must normalize and transmit **the exact canonical query**, and the verifier checks canonicality before authenticating.

## 3. Query-Level Test Vectors: Inputs and Expected Outputs

Before signing HMAC, test the canonicalization function **independently**. The table below lists input/output pairs based on contract V1:

| Raw query | Expected canonical query | Reason |
| --- | --- | --- |
| `b=2&a=1` | `a=1&b=2` | Sorted by name |
| `a=1&b=2` | `a=1&b=2` | Already canonical |
| `z=%7e&x=%41` | `x=A&z=~` | Decode unreserved and re-encode canonically |
| `path=a%2fb` | `path=a%2Fb` | Uppercase hex |
| `q=caf%c3%a9` | `q=caf%C3%A9` | Valid UTF-8, uppercase hex |
| `q=a%20b` | `q=a%20b` | Space must be `%20` |
| `q=a%2bb` | `q=a%2Bb` | Literal `+` must be escaped |
| `q=a%26b%3Dc` | `q=a%26b%3Dc` | `&`, `=` inside value, not separators |
| `a=` | `a=` | Empty value valid |
| `null` or `""` | `""` | No parameter pairs |
| `X=1&x=2` | `X=1&x=2` | Parameter names are case-sensitive |
| `x=%252F` | `x=%252F` | Decoded once and re-encoded |
| `x=%2F` | `x=%2F` | Differs from `%252F` |
| `q=e%CC%81` | `q=e%CC%81` | No automatic Unicode NFC normalization |
| `q=%C3%A9` | `q=%C3%A9` | Different code-point sequence from previous row |

**Encoding note:** `q=e%CC%81` consists of `e` plus a **combining acute accent**, whereas `q=%C3%A9` is the precomposed character `é`. They may render identically on screen yet are distinct Unicode strings. Contract V1 performs no Unicode normalization, so it does **not** require their canonical outputs to match.

### 3.1. Rejected-Input Test Set

| Raw query | Must be rejected because |
| --- | --- |
| `a=1&a=2` | Duplicate name |
| `a=1&%61=2` | Duplicate name **after normalization** |
| `merchantId=m-42&merchantId=m-99` | Duplicate business-critical parameter |
| `flag` | Missing `=` |
| `=value` | Empty name |
| `a=1&&b=2` | Empty query element |
| `a=1&` | Trailing `&` creates empty element |
| `x=%` or `x=%2` | Truncated percent triplet |
| `x=%GG` | Invalid hex |
| `x=%FF` or `x=%C3` | Invalid UTF-8 byte sequence |
| `x=%ED%A0%80` | UTF-8 encodes invalid surrogate |
| `x=%00` or `x=%0D%0A` | Control characters after decode |
| `q=a+b` | Raw `+` outside V1 profile |
| `q=a/b` | Slash is reserved; must be encoded inside components |
| `q=a%20b#part` | Fragment does not belong in HTTP request-target raw query |
| `?a=1` | Function accepts **raw query without `?`**, so `?` is invalid |

**Important point:** rejecting at **the canonicalizer level** does not imply such URIs violate general URI syntax. These are restrictions chosen for **signing protocol V1**. Do not misrepresent an internal rule as a requirement of HTTP or RFC 3986 as a whole.

## 4. Independent HMAC Test Vector: From Raw Query to Signature

After testing individual query pairs, we need a **complete vector** to verify that client and server assemble the canonical query in the exact right position, encoding, and algorithm.

Raw query used as **canonicalizer test input**:

```text
z=%7e&merchantId=m-42&tag=b&space=x%20y&path=a%2fb&plus=%2b
```

Expected canonical query:

```text
merchantId=m-42&path=a%2Fb&plus=%2B&space=x%20y&tag=b&z=~
```

In an **actual HTTP request**, a sender in strict mode should transmit the **canonical query** on the request-target line:

```http
GET /v1/search?merchantId=m-42&path=a%2Fb&plus=%2B&space=x%20y&tag=b&z=~ HTTP/1.1
Host: api.example.test
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>
```

Test request-signature contract:

| Field | Value |
| --- | --- |
| Algorithm | HMAC-SHA-256, **full 32-byte tag** |
| Version | `HMAC-SHA256-V1` |
| Method | `GET` |
| Raw public path | `/v1/search` |
| Canonical query | Sorted/encoded string above |
| Signed headers | `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce` |
| Body | Exactly 0 bytes, SHA-256 of empty input |
| Canonical encoding | UTF-8, **9 lines joined by LF**, no trailing LF |
| Signature encoding | Standard padded Base64 |
| Test secret | 32 ASCII bytes `0123456789abcdef0123456789abcdef` |

Exact canonical request:

```text
HMAC-SHA256-V1
GET
/v1/search
merchantId=m-42&path=a%2Fb&plus=%2B&space=x%20y&tag=b&z=~
x-client-id:client-42
x-key-id:key-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

The entire canonical request above is **249 UTF-8 bytes**. With the test secret stated:

```text
HMAC-SHA256 tag (hex, 32 bytes):
18c8acde8dec86f091902585c9cfcc9c4068c54f0c1c0065c36192cca6f8e81e

X-Signature (Base64):
GMis3o3shvCRkCWFyc/MnEBoxU8MHABlw2GSzKb46B4=
```

These **secret, timestamp, and nonce** values are strictly a vector for cross-SDK verification. Never use public secrets, all-`A` nonces, or static timestamps in production. Production must use high-entropy secrets in a secret manager, current Unix timestamps, and unpredictable fresh nonces per signature.

**Purpose of the vector:** if sender and server do not produce **the exact same canonical query, exact 249 bytes, and exact signature**, you can pinpoint the divergence in canonicalization, request assembly, encoding, or HMAC.

## 5. Java 17: A Testable Reference Canonicalizer

The example below is a **reference implementation of contract V1**. It:

- Parses the raw query by `&` and the first `=`.
- Accepts only raw components containing unreserved ASCII or `%HH`.
- Percent-decodes into bytes, decodes UTF-8 **strictly**, and rejects control characters.
- Percent-encodes back per unreserved + **uppercase hex**.
- **Rejects duplicate parameter names after normalization**.
- Sorts encoded names and values, returning the canonical string.
- Enforces illustrative bounds on query length and parameter count to avoid unbounded input processing.

```java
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

public final class CanonicalQueryV1 {
    private static final char[] HEX =
            "0123456789ABCDEF".toCharArray();
    private static final int MAX_RAW_CHARS = 8192;
    private static final int MAX_PAIRS = 64;

    private record Pair(String name, String value) {}

    private CanonicalQueryV1() {}

    public static String canonicalize(String rawQuery) {
        // Contract V1 treats absent query and empty query identically.
        if (rawQuery == null || rawQuery.isEmpty()) {
            return "";
        }
        if (rawQuery.length() > MAX_RAW_CHARS) {
            throw new IllegalArgumentException("Query is too long");
        }

        String[] parts = rawQuery.split("&", -1);
        if (parts.length > MAX_PAIRS) {
            throw new IllegalArgumentException("Too many parameters");
        }

        List<Pair> pairs = new ArrayList<>(parts.length);
        Set<String> usedNames = new HashSet<>();
        for (String part : parts) {
            // Require "name=value"; value may be empty.
            int eq = part.indexOf('=');
            if (eq <= 0) {
                throw new IllegalArgumentException(
                        "Expected non-empty name=value");
            }

            String name = normalizeComponent(part.substring(0, eq));
            String value = normalizeComponent(part.substring(eq + 1));
            if (name.isEmpty() || !usedNames.add(name)) {
                throw new IllegalArgumentException(
                        "Empty or duplicate parameter name");
            }
            pairs.add(new Pair(name, value));
        }

        // After normalization, name/value are pure ASCII, so String.compareTo
        // matches ASCII byte order.
        pairs.sort(Comparator.comparing(Pair::name)
                .thenComparing(Pair::value));

        StringJoiner result = new StringJoiner("&");
        for (Pair pair : pairs) {
            result.add(pair.name() + "=" + pair.value());
        }
        return result.toString();
    }

    private static String normalizeComponent(String raw) {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (c == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException(
                            "Incomplete percent triplet");
                }
                int high = hexValue(raw.charAt(i + 1));
                int low = hexValue(raw.charAt(i + 2));
                if (high < 0 || low < 0) {
                    throw new IllegalArgumentException(
                            "Invalid percent triplet");
                }
                bytes.write((high << 4) | low);
                i += 2;
            } else if (isUnreserved(c)) {
                bytes.write((int) c);
            } else {
                throw new IllegalArgumentException(
                        "Noncanonical raw query character");
            }
        }

        final String decoded;
        try {
            decoded = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes.toByteArray()))
                    .toString();
        } catch (CharacterCodingException invalidUtf8) {
            throw new IllegalArgumentException(
                    "Invalid UTF-8 in query", invalidUtf8);
        }

        // Forbid NUL, CR, LF, and other Unicode control characters.
        if (decoded.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException(
                    "Control character in query");
        }

        byte[] normalized = decoded.getBytes(StandardCharsets.UTF_8);
        StringBuilder result = new StringBuilder(normalized.length * 3);

        for (byte b : normalized) {
            int value = b & 0xff;
            if (isUnreserved(value)) {
                result.append((char) value);
            } else {
                result.append('%')
                      .append(HEX[value >>> 4])
                      .append(HEX[value & 0x0f]);
            }
        }
        return result.toString();
    }

    private static boolean isUnreserved(int value) {
        return (value >= 'A' && value <= 'Z')
                || (value >= 'a' && value <= 'z')
                || (value >= '0' && value <= '9')
                || value == '-' || value == '.'
                || value == '_' || value == '~';
    }

    private static int hexValue(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        return -1;
    }
}
```

**Scope note:** this class receives a **raw query already provided by the HTTP stack**; it does not prove the request target on the wire was preserved through a gateway. It is not an HTTP parser and does not implement key management, HMAC verification, or anti-replay. The `8192`/`64` limits are illustrative parameters that should align with gateway/server URI limits, load models, and endpoint policies.

### 5.1. Verifying Wire Queries Are Already Canonical

If an API requires query bytes on the wire **to already equal the canonical string**, add this check:

```java
String rawQuery = requestUri.getRawQuery();
String canonical = CanonicalQueryV1.canonicalize(rawQuery);

String actualRaw = rawQuery == null ? "" : rawQuery;
if (!actualRaw.equals(canonical)) {
    throw new IllegalArgumentException("Noncanonical query on wire");
}
```

This snippet assumes `requestUri` holds the **actual received public request target**. In Java Servlets or Spring, verify which container API exposes the raw query and whether a proxy altered it beforehand.

Strict mode prevents cases where the verifier normalizes two raw URLs to the same MAC while downstream layers handle them differently. Even so, it **does not automatically solve** authorization or routing discrepancies; the application must still parse the query per policy when selecting resources.

## 6. Unit Tests for Canonical Query Output

With JUnit 5, organize tests into clear groups: **positive vectors**, **normalization equivalence**, **negative inputs**, and **resource limits**. Each test must compare against **an independently declared expected canonical string**, rather than comparing two calls to the same implementation.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CanonicalQueryV1Test {

    @Test
    void sortsNamesAndNormalizesPercentEncoding() {
        assertEquals("a=1&b=2",
                CanonicalQueryV1.canonicalize("b=2&a=1"));

        assertEquals("path=a%2Fb&z=~",
                CanonicalQueryV1.canonicalize("z=%7e&path=a%2fb"));
    }

    @Test
    void encodesUnicodeAndReservedCharacters() {
        assertEquals("q=caf%C3%A9",
                CanonicalQueryV1.canonicalize("q=caf%c3%a9"));

        assertEquals("q=a%26b%3Dc",
                CanonicalQueryV1.canonicalize("q=a%26b%3Dc"));

        assertEquals("q=a%2Bb",
                CanonicalQueryV1.canonicalize("q=a%2bb"));
    }

    @Test
    void preservesEmptyValueButNotMissingEquals() {
        assertEquals("a=", CanonicalQueryV1.canonicalize("a="));
        assertEquals("", CanonicalQueryV1.canonicalize(null));
        assertEquals("", CanonicalQueryV1.canonicalize(""));

        assertThrows(IllegalArgumentException.class,
                () -> CanonicalQueryV1.canonicalize("flag"));
        assertThrows(IllegalArgumentException.class,
                () -> CanonicalQueryV1.canonicalize("=value"));
    }

    @Test
    void rejectsDuplicateNamesEvenAfterDecoding() {
        assertThrows(IllegalArgumentException.class,
                () -> CanonicalQueryV1.canonicalize("a=1&a=2"));
        assertThrows(IllegalArgumentException.class,
                () -> CanonicalQueryV1.canonicalize("a=1&%61=2"));
    }

    @Test
    void rejectsInvalidEncodingAndAmbiguousSeparators() {
        String[] invalid = {
                "x=%", "x=%2", "x=%GG", "x=%FF", "x=%C3",
                "x=%ED%A0%80", "x=%00", "x=%0D%0A",
                "a=1&&b=2", "a=1&", "q=a+b", "q=a/b"
        };
        for (String query : invalid) {
            assertThrows(IllegalArgumentException.class,
                    () -> CanonicalQueryV1.canonicalize(query),
                    "Should reject: " + query);
        }
    }

    @Test
    void distinguishesSingleAndDoubleEncoding() {
        assertEquals("x=%2F",
                CanonicalQueryV1.canonicalize("x=%2F"));
        assertEquals("x=%252F",
                CanonicalQueryV1.canonicalize("x=%252F"));
        assertNotEquals(CanonicalQueryV1.canonicalize("x=%2F"),
                CanonicalQueryV1.canonicalize("x=%252F"));
    }
}
```

The tests above are **JUnit 5 examples**; the project needs the appropriate JUnit dependencies to run them. No QA/refactor pass or Gradle execution has been performed in this document.

### 6.1. Testing Length and Pair-Count Limits

Oversized input is also a security case, because canonicalization can execute **before** HMAC verification. Fuzzing or malicious traffic might attempt to force the server to allocate and sort huge payloads:

```java
@Test
void boundsInputBeforeHeavyParsing() {
    assertThrows(IllegalArgumentException.class,
            () -> CanonicalQueryV1.canonicalize(
                    "a=" + "x".repeat(8192)));

    StringBuilder many = new StringBuilder();
    for (int i = 0; i < 65; i++) {
        if (i > 0) many.append('&');
        many.append('k').append(i).append("=v");
    }
    assertThrows(IllegalArgumentException.class,
            () -> CanonicalQueryV1.canonicalize(many.toString()));
}
```

In production, enforce bounds on total request-target length, header sizes, body sizes, and concurrency at the HTTP server/API gateway rather than relying solely on the canonicalize function.

## 7. Property-Based and Metamorphic Tests

**Example-based tests** cover only anticipated cases. For canonical queries, **invariants** uncover bugs in unexpected combinations.

### 7.1. Idempotence

For any valid input:

```text
C(q) = canonicalize(q)
C(C(q)) == C(q)
```

If canonicalizing a canonical output alters it again, the algorithm **does not produce a stable canonical form**. This is a very strong property for query generators.

### 7.2. Permutation Invariance Across Distinct Parameter Names

In V1, when names are unique and values are unchanged:

```text
C("b=2&a=1&c=3") == C("c=3&b=2&a=1")
```

This property **does not apply** to protocols signing the raw query in original order. Therefore, bind properties to **the exact contract version**; applying a property to the wrong contract can trick learners into "fixing" a correct implementation.

### 7.3. Normalizing Equivalent Representations

```text
C("x=%7e") == C("x=~")
C("x=%2f") == C("x=%2F")
C("q=caf%c3%a9") == C("q=caf%C3%A9")
```

Never equate `%2F` and `%252F`, because decoding once yields two different values. Nor should visually identical Unicode forms be equated when V1 performs no Unicode normalization.

### 7.4. Distinguishability When a Value Genuinely Changes

```text
C("amount=100") != C("amount=101")
C("path=a%2Fb") != C("path=a%252Fb")
```

If two semantically distinct values normalize to the same string, revisit the algorithm or **reject the ambiguous input form**. Never assert "every distinct input must yield a distinct canonical string," because canonicalization **intentionally** collapses equivalent raw representations.

### 7.5. A Seeded Randomized Test

Simple unit test illustration without adding a property-based library:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class CanonicalQueryPropertyTest {
    @Test
    void orderDoesNotMatterForUniqueNames() {
        Random random = new Random(20261128L);
        for (int iteration = 0; iteration < 1000; iteration++) {
            List<String> parts = new ArrayList<>();
            for (int k = 0; k < 10; k++) {
                parts.add("k" + k + "=" + random.nextInt(100000));
            }

            String expected = CanonicalQueryV1.canonicalize(
                    String.join("&", parts));

            Collections.shuffle(parts, random);
            String actual = CanonicalQueryV1.canonicalize(
                    String.join("&", parts));

            assertEquals(expected, actual);
            assertEquals(actual,
                    CanonicalQueryV1.canonicalize(actual));
        }
    }
}
```

As systems grow, a Java property-based library can generate values containing percent-encoded delimiters, valid Unicode, and invalid inputs, shrinking failing cases automatically. **Fixed seeds** guarantee reproducibility; they complement rather than replace fixed vectors, since property tests can miss unmodeled branches.

## 8. Mutation Tests: Modifying One Component After Signing

A canonicalizer producing the right string does not prove **the full HTTP authentication system** is secure. HMAC must sign the exact string the server **actually uses** when processing the request.

Hold a valid secret, signature, timestamp, and nonce fixed; mutate parts of the signed request:

| Mutation | V1 canonical query | Expected HMAC |
| --- | --- | --- |
| Permute order of distinct parameter names | Identical | **May share signature** when server accepts normalize-and-sort |
| Change `%2F` to `%2f` | Identical | **May share signature** due to uppercase canonicalization |
| Change `%7E` to `~` | Identical | **May share signature** due to unreserved normalization |
| Change `amount=100` to `amount=101` | Different | Old signature **fails** |
| Change `a%2Fb` to `a%252Fb` | Different | Old signature **fails** |
| Add a new parameter | Different | Old signature **fails** |
| Remove a signed parameter | Different | Old signature **fails** |
| Add a duplicate name | Invalid | **Rejected before accepting request** |
| Inject malformed UTF-8 | Invalid | **Rejected** |
| Change method `GET` to `POST` | Query may stay same | Old signature **fails** when method is signed |
| Change public path | Query may stay same | Old signature **fails** when path is signed |
| Change signed nonce | Query unchanged | Old signature **fails** |
| Change signed body bytes | Query unchanged | Body hash/HMAC **fails** |

When **strict canonical-on-wire mode** is enabled, variants like `%2f` or reordered raw parameters are also **rejected as non-canonical on the wire**, even though the standalone canonicalizer produces the same string. Clearly document whether **a test evaluates the normalization library or HTTP gateway policy** to avoid conflicting expectations.

### 8.1. Do Not Judge Security Merely by Counting HMAC "Fails"

A system allowing `b=2&a=1` and `a=1&b=2` to share a signature can be **correct** under a normalize-and-sort contract. Real security criteria are:

- Representations treated as equivalent **share identical downstream interpretation**.
- Semantically different or ambiguous representations **have different canonical bytes** or are rejected.
- Method, URI, critical headers, and body are all bound per **the signing contract**.
- No post-verification decoding or routing step alters the resource checked by authorization.

## 9. Testing Semantic Consistency with the Application's Query Parser

**This testing layer is very easily overlooked.** An HMAC verifier might canonicalize accurately while the application reads the query through a different API.

Example:

```http
GET /v1/payments?merchantId=m-42&merchantId=m-99 HTTP/1.1
```

If the verifier sorts and drops duplicates while the controller picks the last `merchantId`, an attacker can create **a conflict between protected data and business data**. Contract V1 chooses to **reject duplicate names**, even when disguised via percent-encoding:

```text
merchantId=m-42&merchantId=m-99
merchantId=m-42&%6DerchantId=m-99
%6DerchantId=m-42&merchantId=m-99
```

Test at least these cases:

1. **Parser and verifier see the exact same name/value set** after decoding; no parameters are dropped.
2. **Duplicate decoded names are rejected** on every V1 endpoint.
3. Query parameters used for **routing, tenant, or merchant** must be validated against the authenticated principal.
4. **`+` signs** are not read as plus by one side and space by the other.
5. **Encoded `&` and `=`** are not decoded prematurely and mis-split.
6. **Parameter name casing** is respected: `merchantId` and `MerchantId` are two distinct names under V1. If the business layer treats them as one, add matching reject/normalize policies.
7. **Missing `=` and empty values** are not collapsed into the same value by a framework if the contract distinguishes them.
8. **Unicode normalization** is not silently added by one layer when another lacks that rule.

**Strong safeguard:** share the same parser/query-validation contract between the authentication layer and business layer, or reject requests if the normalized query cannot map one-to-one onto processed business data.

## 10. Cross-Language Compatibility and Golden Fixtures

Clients may be written in Java, Go, JavaScript, Python, or other languages; the backend verifier may run Java/Spring. Standard URL libraries often **differ** on query sorting, default encoders, duplicate keys, `+` signs, and percent-encoding.

A golden fixture should contain:

```json
{
  "contract": "HMAC-SHA256-V1",
  "method": "GET",
  "publicPath": "/v1/search",
  "rawQueryInput": "z=%7e&merchantId=m-42&tag=b&space=x%20y&path=a%2fb&plus=%2b",
  "canonicalQuery": "merchantId=m-42&path=a%2Fb&plus=%2B&space=x%20y&tag=b&z=~",
  "canonicalRequestUtf8ByteLength": 249,
  "tagHex": "18c8acde8dec86f091902585c9cfcc9c4068c54f0c1c0065c36192cca6f8e81e",
  "signatureBase64": "GMis3o3shvCRkCWFyc/MnEBoxU8MHABlw2GSzKb46B4="
}
```

This public fixture uses **the test key from Section 4** and contains no production data or real secrets.

Alongside the JSON fixture, the test suite should store **canonical request bytes in hex or Base64** and compare byte-by-byte. You can add `SHA-256(canonicalRequestBytes)` as an auxiliary checksum to avoid long diffs; yet when tests fail, inspecting actual bytes in a safe environment pinpoints the exact divergence.

**Cross-language testing rule:** **do not** have Java, Go, and JavaScript invoke a single shared implementation to verify each other. Each implementation must independently generate outputs from **independent fixture inputs** and compare against **vetted expected canonical bytes**. If implementations only "sign and verify themselves," a shared encoding bug on both sender and verifier goes undetected.

### 10.1. Why Not Use `URLEncoder` Arbitrarily?

In Java, `java.net.URLEncoder` targets `application/x-www-form-urlencoded`, where spaces become `+`. Contract V1 requires `%20`:

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String form = URLEncoder.encode("a b", StandardCharsets.UTF_8);
// "a+b" -- NOT a canonical query value under V1.
```

In Java, `URI.getRawQuery()` differs from `URI.getQuery()`; pre-decoded APIs can lose essential `%2B` or `%26` distinctions. Tests must inspect **the actual transmitted raw request target**, not merely a framework-parsed `Map` object.

## 11. End-to-End Testing Across Proxies, Load Balancers, and Gateways

Canonical queries are a cross-layer contract. Unit tests may pass while requests fail through a proxy:

```mermaid
sequenceDiagram
    participant C as Sender
    participant G as API gateway
    participant V as HMAC verifier
    participant A as Application
    C->>C: Canonicalize query, sign HMAC
    C->>G: GET /v1/search?canonicalQuery + signature
    Note over G: May rewrite, sort, decode, or merge params
    G->>V: Request target after proxy
    V->>V: Re-canonicalize + verify HMAC
    alt Invalid HMAC
        V-->>C: Reject authentication
    else Valid HMAC
        V->>A: Principal + validated query
        A->>A: Check permissions then process
    end
```

Tests across multiple boundaries must answer:

- What is the **exact request-target** the client sends? Does the HTTP client re-encode `%`?
- Does the gateway convert **`%2F` to `/`**, `%7E` to `~`, `%20` to `+`, or reorder queries?
- Does the reverse proxy drop **duplicate query parameters**, modify empty parameters, or lose name/value pairs?
- Does the backend verifier receive the **raw query** or a parsed/decoded string? Can caller-supplied `X-Original-URI` metadata be trusted? **No**, unless set exclusively by a trusted gateway over a protected channel.
- Do the authorization layer and controller consume **the exact same authenticated parameters**, or read from another source?
- Does the gateway enforce URL/query size limits before the canonicalizer allocates memory?

### 11.1. Two Verification Placement Options

**A. Verifier at the gateway before rewrites.** The gateway reads the public request target, verifies HMAC, and forwards a trusted principal over an internal channel; the backend ignores internet-supplied principal headers. This lets the verifier compare the raw query against what the client signed before alterations occur.

**B. Verifier at the backend.** The gateway must preserve the original public target or pass tamper-resistant trusted metadata. The backend must never reconstruct a raw query by arbitrarily joining a query parameter map after gateway parsing/normalization.

Both options must test **the exact route the backend executes**. A matching signature is insufficient if the router decodes encoded delimiters/dot segments a second time and resolves a different resource than authorization checked.

### 11.2. Testing Proxies in Normalize vs. Strict Modes

| Scenario | Normalize-and-sort | Strict canonical-on-wire |
| --- | --- | --- |
| Gateway reorders two differently named params | Canonicalizer can yield identical signature | Rejected if post-gateway raw query is non-canonical |
| Gateway changes `%2f` to `%2F` | Canonicalizer can yield identical signature | Non-canonical variant rejected at ingress |
| Gateway double-decodes `%252F` | May alter decoded value | **Must reject/fix gateway**; never force-accept |
| Gateway drops a duplicate | Must not accept; original was already invalid | Reject duplicates before information is lost |
| Gateway alters body while query unchanged | Body hash changes if signed | HMAC must detect tampered body |
| Gateway alters method/path | Canonical request changes | HMAC must reject unless explicit contract and matching verification point exist |

In either mode, **never try multiple decoders/canonicalizers in sequence until HMAC matches**. That creates ambiguous fallback paths and can accidentally accept a request interpreted differently across layers.

## 12. From Canonical Query to Complete HMAC Verification

A correct canonical query is necessary, **not the entirety of authentication**. For the `GET /v1/search` example:

```mermaid
flowchart TD
    A[HTTP request] --> B[Check path/query/header limits]
    B --> C[Parse + canonicalize query per V1]
    C --> D{Valid query matching wire policy?}
    D -- No --> X[Reject]
    D -- Yes --> E[Check timestamp within window]
    E --> F[Look up secret by clientId/keyId]
    F --> G[Build canonical request: method path query signed headers body hash]
    G --> H[HMAC-SHA256 + compare tag bytes]
    H --> I{Valid tag?}
    I -- No --> X
    I -- Yes --> J[Accept nonce via atomic insert-if-absent]
    J --> K{Fresh nonce?}
    K -- No --> X
    K -- Yes --> L[Authorization on exact resource]
    L --> M[Idempotency and business logic]
```

Mandatory constraints:

- **Timestamp and nonce must be signed**, otherwise an adversary can swap them on an old signed request.
- Nonces must be verified in a **sufficiently consistent shared store** across API instances, only after valid HMAC; TTL must cover the full timestamp acceptance window.
- **Key rotation:** `clientId` and `keyId` are initially only lookup hints; the verifier must use the exact active secret and bind the key ID into the signature.
- **Fixed tag length:** full HMAC-SHA-256 produces a 32-byte tag; standard Base64 is 44 characters. The server never lets the client choose how many bytes to compare.
- **Authorization:** HMAC proves the client holds the secret and signed data was unaltered; it **does not grant access** to a specific merchant, tenant, or file.
- **Idempotency:** for side-effecting POST/PUT operations, retries with fresh nonces can repeat actions; require a stable contract-protected idempotency key.

### 12.1. Never Resolve Queries from Unsigned Headers

If an endpoint resolves a resource from another header like `X-Merchant-Id`, even with a canonical query, an attacker can alter the **unsigned** header. The full contract must protect **every field affecting request meaning** or derive such values from the authenticated principal/trusted server-side configuration.

## 13. Diagnosing Failures and Safe Observability

When tests fail, classify the cause instead of merely logging "401 HMAC failed":

| Failure category | Test symptom | Investigation path |
| --- | --- | --- |
| Query parser | Missing `=`, empty segment, duplicate | Parser split, strict validation, framework duplicate handling |
| Percent-encoding | Bad `%`, `%2f`/`%2F`, or `+` | Component encoding, form decoder, hex normalization |
| Unicode | Malformed UTF-8 or differing normalization | Strict charset decoder, code points, NFC/NFD |
| Sorting | Output differs on reordered parameters | Key/value sorting, post-encode ASCII ordering |
| Canonical bytes | Different HMAC despite identical query | LF/CRLF, method/path, canonical headers, body hash |
| Secret/key | Key ID mismatches secret | Resolver, rotation, revocation, secret access |
| Anti-replay | Valid signature yet request blocked | Timestamp window, used nonce, replay store |
| Authorization | Authentication passes yet HTTP 403 | Client scopes/merchant/resource |
| Gateway | Fails only through proxy | Raw request target before/after rewrite, duplicate query |
| Performance | Large query input spikes CPU/RAM | URL/param limits, parse cost, rate limiting |

In **sandbox/test**, you may save canonical bytes in hex to diff exact mismatch offsets. In **production**, avoid logging full URLs containing sensitive data, secrets, full HMAC tags, or replayable timestamp/nonce tuples. Log **request IDs, error codes, contract versions, processing stage, and non-sensitive fingerprints** per security policy.

**Input errors** such as malformed queries should be rejected prior to authorization and business processing. Error responses to clients must not leak secrets or HMAC oracle details; avoid over-exposing granular cryptographic failure reasons publicly.

## 14. Layered Testing Plan

A CI-ready plan:

| Layer | Objective | Critical cases |
| --- | --- | --- |
| **Unit canonicalizer** | Raw input to canonical output | Sorting, percent hex, UTF-8, empty, duplicate, invalid |
| **Golden vectors** | Byte compatibility across SDK/verifier | Canonical query, 249 bytes, Base64 HMAC |
| **Property-based** | Invariants over broad inputs | Idempotence, permutation invariance, normalization |
| **Fuzz negative** | Guard against ambiguity and overload | Truncated `%`, invalid UTF-8, encoded controls, oversized queries |
| **Request-signature tests** | HMAC protects query alongside method/path/headers/body | Tamper name/value, key ID, timestamp, nonce |
| **Framework integration** | Servlet/Spring/JAX-RS reads exact raw target | Duplicate queries, `+`, percent escapes, empty queries |
| **Proxy/gateway E2E** | Contract holds over wire | Rewrites, decoding, reordering, HTTP/2→HTTP/1.1 |
| **Replay/rotation/authz** | Block replays, revoked keys, unauthorized access | Atomic nonce, key expiry, merchant isolation |
| **Load/regression** | Enforce limits and keep latency stable | URL length, pair count, concurrency, rate limits |

Run fast **unit/golden** suites on every canonicalizer change; run **proxy E2E** when upgrading gateways, frameworks, HTTP clients, or routing rules; run **security regression** when updating authentication, key resolvers, and business authorization. For every canonicalization algorithm change, bump or manage **the signing contract version** to avoid silently breaking older clients.

### 14.1. Acceptance Criteria

An implementation is technically sound when:

1. Golden fixtures show **exact canonical query and signature matches** across implementations.
2. All malformed inputs per V1 **are rejected**, never silently "auto-repaired."
3. Valid inputs satisfy chosen idempotence and permutation properties.
4. No path through the gateway alters the target resource/merchant while HMAC/authorization interprets something else.
5. Any non-equivalent change to signed components invalidates the old HMAC.
6. Replays, revoked keys, and insufficient permissions **are blocked**, regardless of query validity.
7. Resource limits apply before costly parsing/allocation/sorting steps.

Meeting these criteria **does not prove absolute security**; threat modeling, implementation reviews, and operational monitoring remain necessary.

## 15. Hands-On Exercise: Building a Test Suite for a Payment API

An API accepts:

```http
POST /v1/payments?merchantId=m-42&currency=VND HTTP/1.1
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: <unix-seconds>
X-Nonce: <fresh-nonce>
X-Signature: <base64-hmac>
```

The signing contract uses the same canonical query V1, HMAC-SHA-256, and raw body byte hashing.

**Tasks:**

1. Write at least 10 **positive/negative unit tests** for queries, covering ordering, percent-encoding, Unicode, duplicates, and missing `=`.
2. Build a golden fixture: raw query, canonical query, canonical request bytes, and expected HMAC using a dummy test secret.
3. Prove `currency=VND&merchantId=m-42` and `merchantId=m-42&currency=VND` yield the same canonical query; decide whether to enable strict canonical-on-wire mode.
4. Test `merchantId=m-42&%6DerchantId=m-99`. Why is checking duplicates **before** percent-decoding insufficient?
5. Test `note=a%26b%3Dc`. If a parser decodes before splitting `&`, what can happen?
6. Write property tests for **idempotence** and **permutation invariance**.
7. Send requests through a gateway that might convert `%2F` to `/` or reorder queries; record the first point of divergence.
8. Change `amount` in the JSON body while keeping query and signature intact; how must the verifier react?
9. Send a request with a valid HMAC but a previously used nonce; which layer blocks it?
10. Send a valid query for `merchantId=m-99` when the client is authorized only for `m-42`; is a valid HMAC enough to allow it?
11. Rotate from `key-demo-01` to `key-demo-02`; does the expected canonical query change? How does the signature change?
12. When a test reports an invalid signature, which layers do you inspect before concluding the bug is in the HMAC algorithm?

**Answer hints:** (1) Use the Section 3 table; (2) compare exact bytes, not only tag strings; (3) same canonical output, though strict wire mode can reject non-canonical variants; (4) `%6D` decodes to `m`, colliding on name; (5) `%26` becomes `&` inside the value, causing mis-splitting into fake parameters; (6) `C(C(q))=C(q)` and permutation invariance for distinct names; (7) check sender→gateway→verifier, raw target, and routing; (8) body hash/HMAC fails; (9) atomic replay store; (10) no, authorization must deny; (11) query unchanged, HMAC changes per secret/key ID; (12) canonical query, method/path/header/body bytes, keyId/secret, tag encoding, and gateway before suspecting JCA `Mac`.

## 16. Summary

**Testing canonical queries does not stop at comparing two query strings.** It must prove that the sender, gateway, verifier, and business layer **interpret the request identically**. First lock down a **versioned canonicalization contract**, then test outputs with golden vectors, malformed cases, property-based tests, mutation tests, and end-to-end runs over real infrastructure.

In illustrative V1, queries are percent-decoded once using strict UTF-8, encoded per unreserved and uppercase `%HH`, sorted by name and value, and **duplicate parameter names are rejected** to prevent ambiguous interpretation. HMAC further protects method, URI, headers, and body per contract; timestamp/nonce prevent replays, key rotation manages secrets, and **authorization** protects rights on the actual resource processed. Testing **signed bytes, query semantics, and authorization policy** together makes HMAC reliable in real-world systems.
