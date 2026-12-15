# Testing Canonical Headers

## 1. Why Do Canonical Headers Need a Dedicated Test Suite?

In HTTP request authentication using HMAC, the client computes a tag from a **shared secret** and a **canonical request**; the server reconstructs that exact input before verifying. If a critical header is omitted from signed data, or the two sides normalize names, values, and ordering differently, HMAC-SHA256 can still execute cleanly yet fail to protect the real operation.

For the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the **Testing canonical headers** lesson belongs to the *Header canonicalization* chapter. The goal is building **test evidence** for the HTTP signing contract: method, URI, signed headers, body digest, and anti-replay metadata are all validated at the proper client–gateway–service boundaries.

Overarching question:

> When HTTP headers change in transit, does the system know for certain when **canonical bytes must stay identical**, when they **must change**, and when the **request must be rejected before computing HMAC**?

Three categories of behavior must be distinguished:

1. **Contract equivalence:** changing `Content-Type` to `content-type`, reversing wire header order, or adding permitted edge OWS. Canonical bytes **must be identical**.
2. **Signed data modification:** altering `X-Client-Id`, key ID, timestamp, nonce, or content type. Canonical bytes **must differ**; the old signature must no longer be valid.
3. **Invalid input:** duplicate signed headers, values containing CR/LF, obs-fold, missing required headers, ambiguous encoding. The system **must reject**, never "normalize to let through".

These three test types complement each other. Running `sign(request)` then `verify(request, signature)` using the same implementation is **insufficient**: both can share the exact same normalization bug while tests pass.

### Target Outcomes

- Define a **versioned canonical-header contract** strictly binding names, values, order, whitespace, duplicate headers, and the signed name list.
- Write **golden test vectors** with canonical text/bytes, body hash, and expected HMAC tag; compare against an independent implementation.
- Write unit tests, metamorphic tests, integration tests across gateways/proxies, and negative tests against header spoofing.
- Measure behavior around timestamp/nonce, key rotation, authorization, and infrastructure failures without confusing them with header normalization bugs.
- Know which requirements must be verified at the **HTTP parser/ingress** rather than solely on a Java map that already discarded original data.

## 2. Identifying Boundaries and Assets to Protect

A typical API system:

```mermaid
flowchart LR
    C["Client<br/>canonicalize + HMAC"] -->|"HTTPS request"| G["Gateway / ingress<br/>parse raw field occurrences"]
    G --> V["HMAC verifier<br/>canonicalize again"]
    V --> A["Verified principal"]
    A --> S["Backend<br/>authorization + business logic"]
    P["Credential store<br/>client ID + key ID + secret/state"] --> V
    N["Shared nonce store<br/>atomic claim + TTL"] --> V
```

Critical testing boundaries:

| Boundary | Existing data | What must be verified |
| --- | --- | --- |
| Client → HTTP library | Header input before serialization | Name/value and encoding built per contract; signature computed over exact input to send |
| Network → ingress | HTTP field occurrences after trusted parser | Duplicate headers, bad names, obs-fold, and control chars detected/rejected |
| Ingress → verifier | Selected headers and normalized representation | No lost duplicates, no picking different values than handler |
| Verifier → credential store | Unverified `clientId` and `keyId` | Look up only credential matching owner/algorithm/state, principal not yet granted |
| Verifier → service | Authenticated principal | Distrust external `X-Verified-Client`; impossible to bypass gateway |
| Service → business logic | Scope, resource, action | Authorization operates independently of HMAC |

**Real-world threat:** HTTP parser, gateway, and backend can pick differently when there are multiple same-name fields, unusual whitespace, rewritten Host, or HTTP/1.1 → HTTP/2 translation. A test calling a normalizer solely on `Map<String,String>` skips the most exploitable piece of data: **one header name with multiple occurrences**.

Therefore, both **unit tests on occurrence lists** and **integration tests with real HTTP stacks/gateways** are needed. Negative tests must prove requests never reach business logic, not merely assert that a Java helper throws an exception.

## 3. Locking Down a Signing Contract for Clear Expected Output

For repeatable testing, this lesson defines the example contract **`HTTP-HMAC-HEADERTEST-V1`**. This is a lab-specific format, **not a generic canonical HTTP standard for every API**.

### 3.1. Signed Headers Set

Six required headers in **ascending ASCII lowercase** order:

```text
content-type
x-client-id
x-idempotency-key
x-key-id
x-nonce
x-timestamp
```

V1 rules:

1. Field names are **valid ASCII HTTP tokens** converted to lowercase using ASCII rules, not locale. `X-Client-Id` and `x-client-id` are treated as the same name.
2. Each signed field must have **exactly one occurrence**. Missing headers, case-differing duplicates, or exact duplicates are rejected.
3. Values are at most 1,024 characters long and contain only printable ASCII `0x20–0x7E` plus HTAB `0x09` in appropriate positions. **Reject CR, LF, other controls, DEL, non-ASCII** before trimming.
4. Trim **edge SP and HTAB** from values. Preserve internal SP; **reject internal HTAB** to reduce parser discrepancies.
5. Post-trim schema checks: `content-type` exact `application/json`; IDs are allowed tokens; nonce has 16–64 Base64url characters; timestamp is decimal Unix seconds without sign or zero-padding.
6. Sort headers **by the fixed name set**; wire occurrence order does not govern canonical order.
7. Signed name list is the fixed line: `content-type;x-client-id;x-idempotency-key;x-key-id;x-nonce;x-timestamp`. Clients cannot shorten the list to skip signing a sensitive field.
8. Header `X-Signature` carries the HMAC tag, **not appearing in signature input itself**. However, the adapter must verify the signature header appears once in unpadded Base64url format.
9. Headers **outside the signed set** may be ignored in canonicalization yet **must never alter identity, permission, or business decisions**. If a field like `X-Target-Account` affects behavior, add it to a contract version or protect via an equivalent mechanism.
10. Authority/`Host` is handled **separately** from ordinary header fields; never take an unverified `X-Forwarded-Host` at ingress to choose a tenant.

**Scope warning:** This rule set is intentionally stricter than general HTTP. HTTP permits complex values, obs-text, or multiple occurrences in other contexts. APIs needing those must write a **separate contract**; never apply comma-joining to every field and assume it is safe.

### 3.2. 13-Line Canonical Request

The baseline fixture uses an **empty** body to provide an exact deterministic SHA-256. This is a **cryptographic fixture**, not asserting a real order-creation endpoint should accept bodyless POSTs.

Logical request:

```http
POST /v1/orders?status=draft HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Idempotency-Key: order-101
X-Key-Id: key-2026-11
X-Nonce: A1b2C3d4E5f6G7h8
X-Timestamp: 1790000000
X-Signature: <tag-from-test-vector>
```

The **exact canonical text** has 13 lines, separated by LF (`0x0A`), UTF-8 encoded, **no trailing LF**:

```text
HTTP-HMAC-HEADERTEST-V1
POST
/v1/orders
status=draft
api.example.test
content-type:application/json
x-client-id:merchant-42
x-idempotency-key:order-101
x-key-id:key-2026-11
x-nonce:A1b2C3d4E5f6G7h8
x-timestamp:1790000000
content-type;x-client-id;x-idempotency-key;x-key-id;x-nonce;x-timestamp
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

| Position | Role |
| --- | --- |
| Line 1 | Contract version/domain separation |
| Lines 2–4 | HTTP method, raw path, raw query at verification point |
| Line 5 | Canonical external authority |
| Lines 6–11 | Six canonical signed-header lines |
| Line 12 | List of six signed header names, fixed order |
| Line 13 | Lowercase hex SHA-256 of exact body bytes |

An empty body has SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. Non-empty bodies must recompute the digest over the **exact bytes received after stripping HTTP transfer framing, before middleware transforms**.

### 3.3. Independent Golden Vector

Uses a **public test key**, never a production secret:

```text
HMAC algorithm: HmacSHA256
Test key bytes: 00 01 02 03 ... 1e 1f
Key hex:        000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f
Input encoding: UTF-8
Line delimiter: LF only (0x0A)
Trailing LF:    none
Canonical lines: 13
Canonical byte length: 357
HMAC tag hex:   e403e7090ec34e6896c584f5c7565dd291434addec29dbef7b1a8a07a16aa0e4
HMAC Base64url: 5APnCQ7DTmiWxYT1x1Zd0pFDSt3sKdvvexqKB6FqoOQ
Padding:        none
```

Digest and HMAC values were computed independently via an HMAC-SHA256 primitive from another implementation. With this fixture, **tests must compare the exact 357 UTF-8 bytes and expected tag**, not merely compare against a value regenerated by the class under test.

Timestamp `1790000000` and the nonce above are **fixture data**; golden tests verify only canonicalization and HMAC, **not** freshness. A real request passing authentication must also use a timestamp within the server's window, an unused nonce, and an `ACTIVE` credential.

## 4. Classifying Tests: Preserve, Change, or Reject

### 4.1. Metamorphic Tests: Changing Representation While Preserving Canonical Bytes

*Metamorphic testing* verifies relationships between inputs rather than just single outputs. For canonical headers, the key relation is:

```text
normalize(headers) == normalize(transform(headers))
```

**only when** `transform` belongs to the set of transformations the contract deems equivalent.

Examples of transformations that must preserve output:

- `X-CLIENT-ID` → `x-client-id` → `X-Client-Id`.
- Permuting appearance order of the six signed headers.
- Adding leading or trailing SP/HTAB within parser-permitted limits.
- Replacing `" \tapplication/json\t "` with `"application/json"`.
- Adding an unsigned header, **only if** it affects no sensitive behavior and adapter policy permits it.
- Translating HTTP/1.1 to HTTP/2, provided the adapter yields the same meaningful components per contract.

Note: some HTTP/2/3 implementations **disallow** header values with edge OWS. Unit tests of the normalizer can still define handling if data reaches the function, yet integration tests **must not force a protocol to accept what the protocol/parser rejects**.

### 4.2. Tampering Tests: Altering Signed Values

When changing security-meaningful bytes, canonical text must differ and the original HMAC signature must be rejected:

```text
x-client-id:merchant-42  -> x-client-id:merchant-73
x-key-id:key-2026-11     -> x-key-id:key-2027-01
x-nonce:A1b2C3d4E5f6G7h8 -> x-nonce:B1b2C3d4E5f6G7h8
x-timestamp:1790000000  -> x-timestamp:1790000001
content-type:application/json -> content-type:text/plain
```

A Content-Type other than `application/json` is also **rejected by policy/schema**; the system need not compute HMAC to detect it. When writing assertions, separate **validation rejections** from **signature mismatches**.

### 4.3. Rejection Tests: Ambiguous Input Must Fail Closed

Do not try to "fix" input:

```http
X-Client-Id: merchant-42
x-client-id: admin
```

This case must be rejected as a **duplicate after name normalization**. Similarly:

```text
value = "\r\nmerchant-42"
value = "merchant-42\r\nX-Role: admin"
value = "merchant\t42"       (internal HTAB, unsupported in v1)
value = "merchant-42\u00A0"  (non-ASCII NBSP)
```

*Validation must run before trimming.* Calling `String.trim()` first and accepting `"\r\nmerchant-42"` as `"merchant-42"` might let tests pass on "sanitized" data while masking CRLF injection. The v1 contract trims only **edge SP/HTAB** after eliminating other controls.

## 5. Java 17: Testable Reference Implementation

The code below implements the core of `HTTP-HMAC-HEADERTEST-V1` in Java 17. A real HTTP adapter must provide `List<Field>` preserving **each field occurrence** at the verification point. If proxy/framework already merged duplicates into a `Map<String,String>`, this helper cannot prove wire requests lacked duplicate headers.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalHeaderTestV1 {
    private static final String VERSION = "HTTP-HMAC-HEADERTEST-V1";
    private static final String MAC_ALGORITHM = "HmacSHA256";

    private static final List<String> SIGNED = List.of(
        "content-type",
        "x-client-id",
        "x-idempotency-key",
        "x-key-id",
        "x-nonce",
        "x-timestamp"
    );

    public record Field(String name, String value) {}

    public record Request(
        String method,
        String rawPath,
        String rawQuery,
        String authority,
        List<Field> fields,
        byte[] body
    ) {}

    private CanonicalHeaderTestV1() {}

    private static String asciiLowercaseName(String name) {
        if (name == null || name.isEmpty() || name.length() > 128) {
            throw new IllegalArgumentException("Invalid header name length");
        }
        StringBuilder result = new StringBuilder();
        String tokenSymbols = "!#$%&'*+-.^_`|~";
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            boolean upper = c >= 'A' && c <= 'Z';
            boolean lower = c >= 'a' && c <= 'z';
            boolean digit = c >= '0' && c <= '9';
            if (!upper && !lower && !digit
                    && tokenSymbols.indexOf(c) < 0) {
                throw new IllegalArgumentException("Invalid header name");
            }
            result.append(upper ? (char) (c + ('a' - 'A')) : c);
        }
        return result.toString();
    }

    // Forbid controls, CR/LF, DEL, non-ASCII before trimming OWS.
    private static String normalizeValue(String value) {
        if (value == null || value.length() > 1024) {
            throw new IllegalArgumentException("Invalid header value length");
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            boolean asciiVisible = c >= 0x20 && c <= 0x7E;
            if (!asciiVisible && c != '\t') {
                throw new IllegalArgumentException(
                    "Control or non-ASCII header value");
            }
        }
        int start = 0;
        int end = value.length();
        while (start < end && isOws(value.charAt(start))) start++;
        while (end > start && isOws(value.charAt(end - 1))) end--;
        for (int i = start; i < end; i++) {
            if (value.charAt(i) == '\t') {
                throw new IllegalArgumentException("Internal HTAB forbidden");
            }
        }
        return value.substring(start, end);
    }

    private static boolean isOws(char c) {
        return c == ' ' || c == '\t';
    }

    public static String canonicalHeaderBlock(List<Field> occurrences) {
        if (occurrences == null || occurrences.size() > 100) {
            throw new IllegalArgumentException("Invalid header list");
        }
        Map<String, String> values = new HashMap<>();
        for (Field field : occurrences) {
            if (field == null) {
                throw new IllegalArgumentException("Null field");
            }
            String name = asciiLowercaseName(field.name());
            if (!SIGNED.contains(name)) continue;
            String value = normalizeValue(field.value());
            if (values.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                    "Duplicate signed header: " + name);
            }
        }

        for (String name : SIGNED) {
            if (!values.containsKey(name)) {
                throw new IllegalArgumentException(
                    "Missing signed header: " + name);
            }
        }

        if (!"application/json".equals(values.get("content-type"))) {
            throw new IllegalArgumentException("Unsupported Content-Type");
        }
        for (String name : List.of(
                "x-client-id", "x-key-id", "x-idempotency-key")) {
            if (!values.get(name).matches("[A-Za-z0-9._-]{1,64}")) {
                throw new IllegalArgumentException("Invalid identifier");
            }
        }
        if (!values.get("x-nonce").matches("[A-Za-z0-9_-]{16,64}")) {
            throw new IllegalArgumentException("Invalid nonce");
        }

        String timestamp = values.get("x-timestamp");
        if (!timestamp.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Invalid timestamp");
        }
        try {
            Long.parseLong(timestamp);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    "Timestamp outside long range", ex);
        }

        List<String> lines = new ArrayList<>();
        for (String name : SIGNED) {
            lines.add(name + ":" + values.get(name));
        }
        return String.join("\n", lines);
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        if (r == null || r.body() == null
                || r.method() == null || r.rawPath() == null
                || r.authority() == null) {
            throw new IllegalArgumentException("Missing request fields");
        }

        // Lab: fixed method/route/authority to focus on headers.
        // Production adapter must control complete request-target.
        if (!"POST".equals(r.method())
                || !"/v1/orders".equals(r.rawPath())
                || !"status=draft".equals(r.rawQuery())
                || !"api.example.test".equals(r.authority())) {
            throw new IllegalArgumentException(
                    "Unexpected method/target/authority");
        }

        String headerBlock = canonicalHeaderBlock(r.fields());
        String bodySha256 = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(r.body())
        );

        String canonical = String.join("\n",
            VERSION,
            r.method(),
            r.rawPath(),
            r.rawQuery(),
            r.authority(),
            headerBlock,
            String.join(";", SIGNED),
            bodySha256
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] mac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Invalid test HMAC key");
        }
        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, MAC_ALGORITHM));
        return mac.doFinal(input);
    }

    public static String sign(Request r, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac(secret, canonicalBytes(r)));
    }

    public static boolean verify(
            Request r, byte[] secret, String signature)
            throws GeneralSecurityException {
        // HMAC-SHA256: 32 bytes => unpadded Base64url is 43 chars.
        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }
        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != 32) return false;
        String canonicalEncoding = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(supplied);
        if (!canonicalEncoding.equals(signature)) return false;
        byte[] expected = mac(secret, canonicalBytes(r));
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

### 5.1. Decisions Encoded in the Code

- **Header names:** `Content-Type`, `CONTENT-TYPE`, and `content-type` all become `content-type`, independent of language/locale.
- **Values:** reject control characters **before** trimming OWS; do not collapse internal SP. Identifier headers after trimming must match exact schemas.
- **Duplicates:** `putIfAbsent` rejects duplicates even with identical values and differently cased header names.
- **Ordering:** `SIGNED` fixes order; never relies on `HashMap` iteration order.
- **Full canonical request:** includes version, method, path, query, authority, six header lines, signed name list, and body digest — exact 13 lines of the fixture.
- **HMAC:** `Mac.getInstance("HmacSHA256")` with 32-byte key; uses `MessageDigest.isEqual` when comparing tags. Each request creates its own `Mac` instance to avoid sharing state across threads.
- **Limitations:** single test route/authority, does not handle key lookup, timestamp freshness, nonce store, authorization, header framing, or key rotation. Those layers must be tested separately.

In production, missing HMAC provider (`NoSuchAlgorithmException`) or uninitializable key (`InvalidKeyException`) is a **verification failure**: must fail closed, never skipping HMAC checks or switching algorithms automatically.

## 6. Java 17: Framework-Free Golden Tests and Metamorphic Assertions

The test suite below uses pure Java 17 so learners see assertion forms clearly. It needs no JUnit/Gradle; calling `main` is just a **lab-runnable code example**, not test results executed within this document.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class CanonicalHeaderTestV1Checks {
    private static final String GOLDEN_TAG =
        "5APnCQ7DTmiWxYT1x1Zd0pFDSt3sKdvvexqKB6FqoOQ";
    private static final String EXPECTED_BLOCK = String.join("\n",
        "content-type:application/json",
        "x-client-id:merchant-42",
        "x-idempotency-key:order-101",
        "x-key-id:key-2026-11",
        "x-nonce:A1b2C3d4E5f6G7h8",
        "x-timestamp:1790000000"
    );

    private static byte[] testKey() {
        byte[] key = new byte[32];
        for (int i = 0; i < key.length; i++) key[i] = (byte) i;
        return key;
    }

    private static List<CanonicalHeaderTestV1.Field> basicHeaders() {
        return List.of(
            new CanonicalHeaderTestV1.Field(
                "X-Timestamp", "1790000000"),
            new CanonicalHeaderTestV1.Field(
                "X-Nonce", "A1b2C3d4E5f6G7h8"),
            new CanonicalHeaderTestV1.Field(
                "X-Idempotency-Key", "order-101"),
            new CanonicalHeaderTestV1.Field(
                "X-Key-Id", "key-2026-11"),
            new CanonicalHeaderTestV1.Field(
                "X-Client-Id", "merchant-42"),
            new CanonicalHeaderTestV1.Field(
                "Content-Type", "application/json")
        );
    }

    private static CanonicalHeaderTestV1.Request request(
            List<CanonicalHeaderTestV1.Field> fields) {
        return new CanonicalHeaderTestV1.Request(
            "POST",
            "/v1/orders",
            "status=draft",
            "api.example.test",
            fields,
            new byte[0]
        );
    }

    private static void equal(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Expected:\n" + expected + "\nActual:\n" + actual);
        }
    }

    private static void reject(List<CanonicalHeaderTestV1.Field> fields) {
        try {
            CanonicalHeaderTestV1.canonicalHeaderBlock(fields);
            throw new AssertionError("Expected rejection");
        } catch (IllegalArgumentException expected) {
            // No canonical output for ambiguous input.
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        List<CanonicalHeaderTestV1.Field> base = basicHeaders();

        // Golden block: line-by-line comparison, independent of HMAC.
        equal(EXPECTED_BLOCK,
            CanonicalHeaderTestV1.canonicalHeaderBlock(base));

        CanonicalHeaderTestV1.Request r = request(base);
        byte[] canonical = CanonicalHeaderTestV1.canonicalBytes(r);
        if (canonical.length != 357) {
            throw new AssertionError("Canonical byte length mismatch");
        }
        equal(GOLDEN_TAG, CanonicalHeaderTestV1.sign(r, testKey()));
        if (!CanonicalHeaderTestV1.verify(r, testKey(), GOLDEN_TAG)) {
            throw new AssertionError("Golden tag must verify");
        }

        // Reversing header order does not alter canonicalization.
        List<CanonicalHeaderTestV1.Field> reversed =
            new ArrayList<>(base);
        Collections.reverse(reversed);
        equal(EXPECTED_BLOCK,
            CanonicalHeaderTestV1.canonicalHeaderBlock(reversed));
        equal(GOLDEN_TAG,
            CanonicalHeaderTestV1.sign(request(reversed), testKey()));

        // Uppercase names and add permitted edge OWS.
        List<CanonicalHeaderTestV1.Field> equivalent =
            new ArrayList<>();
        for (CanonicalHeaderTestV1.Field f : base) {
            equivalent.add(new CanonicalHeaderTestV1.Field(
                f.name().toUpperCase(java.util.Locale.ROOT),
                " \t" + f.value() + "\t "
            ));
        }
        equal(EXPECTED_BLOCK,
            CanonicalHeaderTestV1.canonicalHeaderBlock(equivalent));

        // Missing header, case-differing duplicate, CR/LF must not be fixed to pass.
        reject(base.subList(0, 5));

        List<CanonicalHeaderTestV1.Field> duplicated =
            new ArrayList<>(base);
        duplicated.add(new CanonicalHeaderTestV1.Field(
            "x-client-id", "admin"));
        reject(duplicated);

        List<CanonicalHeaderTestV1.Field> injected =
            new ArrayList<>(base);
        injected.set(4, new CanonicalHeaderTestV1.Field(
            "X-Client-Id", "\r\nmerchant-42"));
        reject(injected);

        // Alter one meaningful value while keeping old tag.
        List<CanonicalHeaderTestV1.Field> changed =
            new ArrayList<>(base);
        changed.set(4, new CanonicalHeaderTestV1.Field(
            "X-Client-Id", "merchant-73"));
        if (CanonicalHeaderTestV1.verify(
                request(changed), testKey(), GOLDEN_TAG)) {
            throw new AssertionError("Tampered client ID must fail");
        }

        System.out.println("Canonical header checks completed");
    }
}
```

### 6.1. How Can a Golden Test Fail?

- **Canonical length not 357:** usually due to missing/extra LF, added CR, omitted signed name list line, changed encoding, or altered fixture content.
- **Header block matches yet HMAC fails:** inspect key bytes `00..1f`, `HmacSHA256` algorithm, Base64url padding, and full canonical request, not just the header block alone.
- **Reordering changes HMAC:** the implementation may be iterating headers in wire or `HashMap` order instead of the fixed name set.
- **Changing name case changes HMAC:** the canonicalizer has not applied ASCII lowercase.
- **Header with CR/LF is still accepted:** code may be trimming before validating, or the HTTP adapter masked dangerous characters.
- **Only one side (client or server) passes:** print **canonical byte hex in a safe test environment** and compare at the first differing byte; never write production secrets or full sensitive requests to logs.

The `1790000000` value in the fixture serves golden testing only. If sent to a live API, server time might reject the request as expired — **that is not a failure of the canonical headers algorithm**.

## 7. Designing a Per-Rule Unit Test Matrix

Tests should be grouped by a single clear cause, changing **one property at a time**. When a test fails, report the exact category: normalization, validation, cryptographic comparison, or HTTP integration.

### 7.1. Header Names and Ordering

| Test | Transformation | Expected |
| --- | --- | --- |
| U01 | `Content-Type` → `content-type` | Canonical block unchanged |
| U02 | `X-CLIENT-ID` → `x-client-id` | Canonical block unchanged |
| U03 | Mix three capitalization styles | Output names always ASCII lowercase |
| U04 | Permute the six signed headers | Output follows exact fixed order |
| U05 | Repeat same field in different case | Reject duplicate |
| U06 | Repeat same field, identical value | Still reject duplicate |
| U07 | Omit one of the six signed fields | Reject, do not auto-fill default |
| U08 | Header name contains SP, `:`, or newline | HTTP parser/validator rejects |
| U09 | Header name outside signed list | Does not change tag, yet policy must block if business-impacting |
| U10 | Client sends signed header list omitting `x-client-id` | Reject; list fixed by contract |

### 7.2. Whitespace, Control Characters, and Value Formatting

| Test | Value transformation | Expected |
| --- | --- | --- |
| U11 | Add leading ASCII SP | Canonical value unchanged |
| U12 | Add trailing ASCII SP | Canonical value unchanged |
| U13 | Add edge HTAB | Canonical value unchanged when parser accepts |
| U14 | Mix SP/HTAB at both ends | Canonical value unchanged |
| U15 | `"merchant-42"` → `"merchant  -42"` | ID validation rejects; do not collapse |
| U16 | HTAB **inside** value | Reject in V1 |
| U17 | Leading or trailing CR/LF | Reject **before trimming** |
| U18 | `"merchant-42\r\nX-Role: admin"` | Reject; disallow header injection |
| U19 | NUL/DEL or obs-fold | Reject at parser/normalizer |
| U20 | NBSP U+00A0 or Unicode whitespace | Reject per ASCII-only V1 |
| U21 | Value is all OWS | Trims to empty; required field validation rejects |
| U22 | Value 1,025 characters long | Reject on size limit before HMAC |
| U23 | `application/json` → `text/plain` | Reject per Content-Type policy |
| U24 | `1790000000` → `01790000000` | Reject non-canonical timestamp |
| U25 | Timestamp overflows `long` | Reject without overflow or silent truncation |
| U26 | Nonce too short or has out-of-alphabet characters | Reject per nonce schema |

**Specifically for duplicates:** Unit tests are meaningful only if the input retains **individual header occurrences**. If the framework already merged fields before calling the helper, add integration tests at the gateway/parser; do not attempt to prove duplicate rejection using a map that holds only one value.

## 8. Testing HMAC and Request Modification Operations

### 8.1. Properties to Lock Down

Under an agreed contract:

```text
signedBytes = UTF8(CanonicalRequest(method, URI, headers, bodyDigest))
tag        = HMAC_SHA256(secret, signedBytes)
```

A test should verify **both**: canonical bytes first and HMAC result second. Comparing only `signature == signature` hides whether an error came from parser, canonicalizer, or key.

### 8.2. Signed-Field Modification Matrix

| Test | Scenario | Expected |
| --- | --- | --- |
| S01 | Golden fixture signature | HMAC matches fixed expected tag |
| S02 | Keep signature, alter `X-Client-Id` | Reject or HMAC mismatch, no principal granted |
| S03 | Keep signature, alter `X-Key-Id` | Reject credential or HMAC mismatch |
| S04 | Keep signature, alter `X-Idempotency-Key` | HMAC mismatch, business intent unchanged |
| S05 | Keep signature, alter `X-Timestamp` | HMAC mismatch |
| S06 | Keep signature, alter `X-Nonce` | HMAC mismatch |
| S07 | Keep signature, alter `Content-Type` | Schema rejection or mismatch |
| S08 | Keep signature, change HTTP method `POST` | Route/method rejection; do not execute request |
| S09 | Keep signature, change raw path or query | Route/input rejection or HMAC mismatch |
| S10 | Keep signature, change external authority | Allowlist rejection or HMAC mismatch |
| S11 | Keep signature, change one byte in body | Body SHA-256/HMAC changes |
| S12 | Base64url signature missing characters | Encoding/length rejection |
| S13 | Base64url adds `=` padding | Reject since V1 mandates no padding |
| S14 | Signature contains characters outside Base64url | Format rejection |
| S15 | Signature created with another client's secret | Reject, never assign wrong identity |
| S16 | Key marked `REVOKED` despite validly computed tag | Reject before granting principal |
| S17 | `HmacSHA256` provider unavailable | Fail closed, alert; never skip auth |

**Every "tampered" case need not reach HMAC comparison.** If a request violates policy and is blocked early, that can be the right behavior. What is mandatory is **never executing business logic**, never granting a false identity, and accurately classifying internal failure reasons.

## 9. Property-Based, Fuzzing, and Invariance Tests

Rather than writing only a handful of manual inputs, test properties of the canonicalizer:

### 9.1. Permutation Invariance

With six unique signed headers, there are `6! = 720` orderings. Generate all permutations or a fixed-seed random sample; all cases must yield the **exact same canonical bytes**.

A test loop requiring no special libraries:

```java
// Pseudocode for property test:
String golden = canonicalHeaderBlock(basicHeaders());

for (List<Field> order : allPermutations(basicHeaders())) {
    assertEquals(golden, canonicalHeaderBlock(order));
}
```

In real code, use a bounded permutation generator or JUnit property-based library if already in the project. No need to write 720 test cases by hand.

### 9.2. Name-Casing Invariance

Randomly generate uppercase/lowercase variants **only for field names**. As long as the name remains the same HTTP token, canonical output stays unchanged. Do not apply this relation to **values**, as `merchant-A` and `merchant-a` can be two distinct clients.

### 9.3. Permitted OWS Invariance

Add 0 to N SP/HTAB characters at **both ends** of values, then compare against golden canonical output. Concurrently generate **interior** HTAB or any control character and assert rejection.

### 9.4. No Line-Concatenation Collisions

Generate inputs containing `\r`, `\n`, colons, Unicode whitespace, and control characters in each signed field. Under V1, the ID/schema or normalizer must reject them. This prevents an attacker from injecting an additional canonical header line through a value.

Never claim HMAC has a "collision" simply because a string-joining helper produced the same text from two input structures. That is a **canonicalization collision / ambiguous serialization** and must be caught **before the cryptographic primitive**.

### 9.5. Determinism and Idempotence

For valid input under the same contract, canonicalization must be **deterministic**:

```text
canonicalize(request) == canonicalize(request)
```

every run, across any JVM/provider/locale. Never depend on `HashMap` iteration order, default charset, or current time **inside canonicalization**. Timestamp/nonce are already request data; the canonicalizer must not populate them with a fresh clock or random value.

The *idempotence* concept needs care here: this lesson's helper takes **HTTP header occurrences**, not canonical text, as input. Thus requiring `canonicalize(canonicalize(headers))` makes no sense when input types differ. Test determinism, preservation of valid transforms, and absence of ambiguous inputs rather than writing a type-mismatched check.

## 10. Integration Tests Across Gateways, Proxies, and Multiple HTTP Versions

Unit tests do not accurately model all ways an HTTP server parses requests. Add tests against the real stack: HTTP client → gateway → verifier → backend, on the deployed image/runtime.

```mermaid
sequenceDiagram
    participant C as Test client
    participant G as API Gateway
    participant V as HMAC verifier
    participant N as Nonce store
    participant B as Backend
    C->>G: HTTP request + signed headers
    G->>G: Parse/validate occurrences, method, URI
    G->>V: Raw/trusted components per contract
    V->>V: Canonical bytes + HMAC check
    alt Bad tag / ambiguous input
        V-->>C: Authn reject
    else Valid HMAC
        V->>N: Atomic claim (client ID, nonce)
        alt Nonce already used
            N-->>C: Replay reject
        else Fresh
            V->>B: Verified principal over trusted channel
            B->>B: Authorization + idempotency
            B-->>C: Business response
        end
    end
```

### 10.1. Cross-Hop Test Matrix

| Test | Transformation across layers | What to assert |
| --- | --- | --- |
| I01 | HTTP/1.1 mixed-case header names | Verifier produces lowercase canonical names |
| I02 | HTTP/2 converts all field names to lowercase | Equivalent canonical bytes when semantic fields match |
| I03 | Gateway reorders headers | Signature unchanged under fixed contract |
| I04 | Gateway trims valid edge OWS | Yields equivalent canonical value if wire request is valid |
| I05 | Gateway **merges duplicates** before verifier | Block at gateway/parser; do not let request pass merely because backend sees one field |
| I06 | Case-differing duplicate `X-Key-Id` | Reject at ingress |
| I07 | Legacy HTTP/1.1-style obs-fold/CRLF | Parser/gateway rejects; never unfold and trust |
| I08 | Gateway rewrites `Host` to internal host | Verify at ingress pre-rewrite or use trusted original authority |
| I09 | Proxy rewrites path/query | Canonical input must follow agreed signing point; never try multiple ways |
| I10 | Alter `Content-Type` before verify | Signature mismatch or policy rejection |
| I11 | Proxy decompresses/re-serializes body | Body digest changes; fix verification point or representation contract |
| I12 | Client injects `X-Verified-Client: admin` | Gateway strips external header; backend does not grant admin |
| I13 | Caller self-declares `X-Forwarded-Host` | Does not affect trusted canonical authority |
| I14 | Direct call to backend bypassing gateway | Must not bypass authentication boundary |
| I15 | Gateway and service both claim nonce | Design avoids double claiming; valid request is not falsely blocked |
| I16 | Two replicas receive same nonce concurrently | At most one atomic claim succeeds |
| I17 | Key `REVOKED` while one replica cache still shows `ACTIVE` | Test catches stale cache; revoked request rejected on all replicas |
| I18 | Different JDK/providers across deployments | HMAC outputs for same input/key match; readiness fails if primitive missing |
| I19 | Header has OWS forbidden by HTTP/2 stack | Parser rejects per protocol; do not blame canonicalizer |
| I20 | Client sends signature header twice | Reject before selecting a tag |

**Important observation:** not every raw socket-crafted request makes it past the parser into the application. This is **not a test failure** if the parser is properly rejecting per protocol. Tests must verify the status and rejection point, rather than forcing the backend to ingest dangerous input just for coverage.

### 10.2. Where to Obtain Raw Data to Rebuild Canonical Headers?

A framework might expose `getHeader(name)` returning a single value and hiding duplicates, or `getHeaders(name)` returning a list whose data was already processed by an intermediary. Tests must answer:

- At what trust boundary does the adapter see **all occurrences**?
- Is signed header data read **before or after** proxy rewrites?
- Does the backend use the **exact verified values** to decide routing, tenant, permissions, and business logic?
- Are client identity headers stripped before the gateway sends trusted metadata to the backend?
- Are there direct backend paths or unauthenticated internal hops?

If raw data was lost, duplicates cannot be "recovered" by re-parsing a string from a map. Adjust the **verifier placement** or **gateway policy**.

## 11. Replay, Rotation, Authorization: Related Tests That Do Not Replace Header QA

Canonical headers only determine the bytes to sign. A request with valid canonical headers and a valid HMAC tag can still be **replayed**, **signed with a revoked key**, or **unauthorized** to execute the business operation.

### 11.1. Timestamp and Nonce

A standard test sequence:

1. Send a request with valid HMAC, timestamp within window (e.g., ±300 seconds), and fresh nonce.
2. Confirm the verifier **verified HMAC before claiming the nonce**.
3. Replay the exact request to another instance; HMAC remains valid yet the second attempt must be rejected due to used nonce.
4. Send requests with the same client ID/nonce concurrently across two instances; at most one call may succeed in claiming.
5. Send valid HMAC with expired timestamp; rejected even when nonce is unused.
6. Simulate an unavailable nonce store; sensitive endpoints must **fail closed**, never skipping replay checks.

Nonces must be scoped to client/credential per policy and have a TTL covering the acceptance window, including clock skew. Never claim the nonce **before** checking the tag: an attacker lacking the secret could send fake requests to occupy the client's nonces.

### 11.2. Key Rotation and Revocation

`X-Key-Id` is placed inside signed headers, yet it is only an identifier. Tests must check that the verifier looks up the exact `(clientId,keyId)`, `HmacSHA256` scheme, environment, `ACTIVE/REVOKED` status, and matching secret.

- Scheduled rotation: new key activated; old key may be accepted for an **approved** transition window, never relying on "trying multiple secrets until one matches".
- Suspected compromise: once `REVOKED`, every verifier must reject even though HMAC tags computed with the old secret remain valid.
- Slow state-cache refresh: integration tests must catch when any replica still accepts a revoked key.
- Shared secret leaked to attacker: they can sign **new requests with fresh timestamps/nonces**. Replay stores cannot block this forgery; revoke credentials and investigate blast radius.

### 11.3. Authentication Is Not Authorization

`X-Client-Id: merchant-42` can be proven by HMAC as `merchant-42`'s credential, yet resource permissions must still be checked:

```text
Authentication:
  valid signed headers + valid HMAC + active key + fresh nonce
  -> VerifiedPrincipal(merchant-42)

Authorization:
  POST /v1/orders, owner=merchant-73
  -> does principal have permission and rights for this owner?
  -> 403 if unauthorized
```

Never take caller-declared `X-Role: admin`, `X-Owner`, or other headers as permission sources. A field outside the signed list **must never** silently dictate permissions. If a new header carries security meaning, update the signing contract and test vectors, or use an equivalently protected trust boundary.

## 12. What Should the Test Suite and CI Evaluate?

To save debugging time, organize tests into four tiers:

| Tier | Focus | When to run |
| --- | --- | --- |
| **Unit tests** | Name/value normalizers, sorting, duplicates, schema validation | Every source change |
| **Golden/interoperability tests** | **Fixed** canonical UTF-8 bytes + HMAC tag, run from independent client/server implementations | Every contract/SDK change |
| **Property-based/fuzz tests** | Permutations, random casing, OWS, control chars, duplicates, length limits | Scheduled CI and parser edits |
| **Integration/security tests** | Gateway/proxy, HTTP versions, tenant trust, replay store, revocation, authorization | Pre-release and infra upgrades |

### 12.1. What to Log When a Test Fails

In test environments with dummy data, logs should contain:

- Protocol version and test name, correlation ID, HTTP method, verification point.
- Lowercased signed header names, occurrence count before coalescing, **never leaking secrets or sensitive values**.
- Canonical byte length and index of first byte differing from expected.
- SHA-256 of canonical bytes or a non-secret test fingerprint; never print full production requests.
- Error category: `INVALID_HEADER_SYNTAX`, `DUPLICATE_SIGNED_HEADER`, `CANONICAL_MISMATCH`, `INVALID_SIGNATURE`, `REPLAY_DETECTED`, `KEY_REVOKED`, `AUTHORIZATION_DENIED`, or `CRYPTO_UNAVAILABLE`.

Never return stack traces, provider details, shared secrets, or exact canonical requests with secret data to external clients. Logging full real requests/tags also increases replay risk if logs are read by unauthorized parties.

### 12.2. Acceptance Criteria for a Contract Version

Before deploying a new canonicalization version:

1. **Byte-level** signing specification and standard test vectors with **independent** expected outputs exist.
2. Client SDK and verifier produce identical canonical bytes for all valid fixtures.
3. Equivalent transformations are tested, and security-relevant changes invalidate old HMACs.
4. Duplicates, CRLF, obs-fold, and malformed field names/values are properly rejected at parser/ingress.
5. Gateway and backend interpret the **exact same verified values**; no post-verifier method/URI/authority/header rewrites alter security meaning.
6. Timestamp/nonce, key rotation, revocation, and authorization each have dedicated integration tests.
7. When upgrading proxies, frameworks, JDK/providers, or changing routing, re-run the regression suite and verify golden vectors.

Never resolve a test mismatch by making the verifier try multiple trim styles, multiple header orders, or multiple algorithms. A single request could then have multiple accepted interpretations, increasing *signature confusion* risk.

## 13. Practice Scenarios with Answers

### A. Header Name Case Changes, Signature Suddenly Fails

The client signs `Content-Type: application/json`, yet the gateway changes the field name to `content-type`. The server builds canonical input from raw header names, causing HMAC to differ.

**Analysis:** The test contract requires ASCII-lowercasing field names before signing. Unit tests U01, U02 and integration test I02 should pinpoint the divergence. Fix the canonicalizer to be wire-case-independent; do not try to force the gateway to preserve old casing.

### B. Two `X-Client-Id` Headers, Yet Java Helper Sees Only One

An external request contains `X-Client-Id: merchant-42` and `x-client-id: admin`. The gateway merged/dropped one value before calling the verifier. Unit tests using a `Map<String,String>` still pass.

**Analysis:** Map-based unit tests lack visibility. Add integration tests at the **point before occurrences are lost**, enforce case-insensitive duplicate checks, and require gateway rejection. The backend trusts only the verifier-authenticated principal, never reading client ID from the raw request.

### C. `String.trim()` Cleans CRLF into a Valid Identity

A signed value receives `"\r\nmerchant-42"`; code calls `trim()` first and then regex-matches. Client or gateway can still craft a valid tag for `merchant-42`.

**Analysis:** Wrong validation order. CR/LF must be rejected before trimming, as they are outside permitted OWS and can enable header injection. Tests U17–U19 check rejection, never accepting "repairing data to make the signature match".

### D. Golden HMAC Matches, Yet Request Still Gets 401

A fixture uses fixed timestamp `1790000000` and a fixed nonce. Tests compute the exact expected HMAC tag, yet sending to the live API returns 401.

**Analysis:** Golden tests verify only **canonicalization and the HMAC primitive**. The API also requires a fresh timestamp, unused nonce, and active key. Separate fixed crypto tests from end-to-end authn tests using updated timestamps/nonces, signed over those new values with a real nonce store.

### E. New Header Unsigned Yet Affects Business Logic

The team adds `X-Billing-Account` to choose the billing account. The HMAC contract still signs only the old six headers. An attacker keeps the signature intact while swapping `X-Billing-Account`.

**Analysis:** This is a **missing protected field**, not an HMAC algorithm bug. Bind behavior-governing headers into a new protocol version or move them into signed data, with tampering tests. Authorization must still verify the verified principal is allowed to use that account.

### F. One Replica Accepts a Revoked Key

All canonical header tests pass. Client `merchant-42` uses old key `key-2026-11` after revocation: gateway A rejects while gateway B accepts.

**Analysis:** The issue lies in **credential state/caching**, not canonicalization. Integration test I17 and rotation tests must verify `REVOKED` state propagation across all verifiers; compromised secrets get no grace period merely for compatibility.

## 14. Final Lesson Checklist

- [ ] Required header set and canonical order are locked down per protocol version; fixed **signed names list line** included.
- [ ] Test **case-insensitive** header names and header-order invariance, without relying on wire order/`HashMap` iteration.
- [ ] Test edge OWS byte-for-byte; never collapse internal SP and reject internal HTAB if unsupported by contract.
- [ ] Validate **CR/LF/control/non-ASCII before trimming**; reject obs-fold and header injection.
- [ ] Detect case-insensitive duplicates **before HTTP framework/proxy coalescing**, including identical-value duplicates.
- [ ] Separate checks for missing headers, empty after trim, bad schemas, bad header names, and size limits.
- [ ] Golden vectors contain exact UTF-8 canonical bytes, body digest, test key, and independently computed Base64url HMAC.
- [ ] Write distinct assertions for **equivalence**, **tampering**, and **rejection**; never lump everything under "signature invalid".
- [ ] Property/fuzz test suite covers permutations, casing, OWS, controls, and ambiguous inputs, with bounds and reproducible seeds.
- [ ] Test across HTTP/1.1–HTTP/2/3, Host/authority, proxy rewrites, Content-Type/body transforms, and spoofed identity headers.
- [ ] Credential store binds client ID, key ID, algorithm, environment, state, and secret; test rotation/revocation on all replicas.
- [ ] Timestamp/nonce reside in signed data; claim nonce atomically only after valid HMAC and fail closed when nonce store fails.
- [ ] After successful authentication, enforce **authorization by principal, action, and resource**; test business idempotency separately.
- [ ] Never log secrets, sensitive bodies, or full signed requests; classify errors precisely enough for internal debugging.
- [ ] When changing the canonical contract, bump version and re-run golden/interoperability/integration tests; **never fall back across multiple canonical forms**.

**Conclusion:** Effective *canonical headers* testing does not stop at a passing HMAC comparison. It must prove at the byte level that **permitted transformations leave signature input unchanged, meaningful edits invalidate old signatures, and ambiguous inputs are rejected before granting a principal**. Paired with gateway/proxy, timestamp/nonce, key rotation, and authorization testing, the system can genuinely trust that HMAC protects the executed HTTP request.
