# Fuzzing the Header Parser — Testing the Robustness and Consistency of the HMAC Header Parser

## 1. What Does Fuzzing the Header Parser Test?

In **HMAC request authentication**, the client signs a *canonical request* according to an agreed contract, typically consisting of the HTTP method, URI, selected headers, and optionally the body or a digest of the body. The server must read the headers, locate the right key, verify the timestamp/nonce, reconstruct the canonical request, and compare the HMAC.

**Fuzzing the header parser** is the technique of feeding the header parser a wide variety of anomalous, systematically mutated, or pseudo-randomly generated inputs to verify that the application:

- Does not crash, hang, consume excessive resources, or return internal errors when encountering malformed headers.
- Does not conflate different header representations into the same credential in a way that violates the signing contract.
- Does not successfully authenticate a request simply because the proxy, HTTP library, and application parser interpret headers differently.
- Does not ignore duplicates, control characters, out-of-bounds values, or malformed `keyId`, timestamp, nonce, and signature values.
- Does not execute business logic, grant permissions, or trigger side effects for a request that cannot be authenticated.

Fuzzing does not replace testing valid/invalid signatures, replay, key rotation, or authorization. It targets the **boundary where untrusted HTTP data is converted into structures used for HMAC authentication**. The testing covered here belongs to the *Security testing* chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module.

> A `401` or `400` response alone does not prove the parser works correctly. You must know that the request was rejected by the **right layer** (HTTP parser, HMAC header parser, timestamp check, signature verification, or replay check) and confirm that no side effects occurred. Likewise, a case-variant of a header name must sometimes be accepted because HTTP field names are case-insensitive.

## 2. Defining the Parser Contract Before Fuzzing

There is no single HMAC header syntax universal to every system. For each API, you must first specify the list of headers, how values are selected, canonicalization, duplicate handling, and resource limits. This lesson uses the following **illustrative test contract**; when applying it, replace it with your system's actual contract.

| Header | Meaning in this lesson | Illustrative rule |
| --- | --- | --- |
| `X-Key-Id` | Selects shared secret / key version | Single value; 1–64 ASCII alphanumeric / `.` / `_` / `-` characters |
| `X-Timestamp` | Time the request was signed | Positive integer epoch **seconds** written in ASCII digits, unsigned; must fall within the time window at verification |
| `X-Nonce` | Unique anti-replay value | Single value of 8–64 ASCII alphanumeric / `.` / `_` / `-` characters |
| `X-Signature` | HMAC signature | Exactly 64 **lowercase** hex characters of HMAC-SHA256; no prefix or whitespace |
| Field names | HTTP field name | Matched **case-insensitively** |
| Occurrence count | The four fields above | Each field appears exactly once; duplicates under any casing are rejected |
| Whitespace in values | Credential values | No implicit trimming/normalization; reject if spelling differs from specification |
| Body | Component of canonical request if required by signing contract | Use the exact body bytes at the agreed signing boundary |

These bounds are **deliberate test fixtures**, not universal standards imposed on every API. For example, a system using Base64 signatures, millisecond timestamps, or multiple key IDs will have a different test suite. A syntactically valid timestamp still requires time-window verification; a syntactically valid nonce still requires a replay store lookup; a syntactically valid key ID still requires key mapping. **Parsing, authentication, and authorization are three distinct steps.**

### Boundaries to Place Under Test

```mermaid
flowchart LR
    A["Client / untrusted HTTP source"] --> B["Gateway / reverse proxy"]
    B --> C["HTTP protocol parser"]
    C --> D["HMAC header parser"]
    D --> E["Key selection, timestamp, nonce"]
    E --> F["Build canonical request"]
    F --> G["Compare HMAC"]
    G --> H["SecurityContext / principal"]
    H --> I["Authorize then invoke business logic"]
```

You must fuzz both the **application-layer header value parser** and the realistic path through the gateway. Values containing invalid raw bytes may be rejected by the HTTP server before ever being converted into a Java `String`; in that case, unit-level and HTTP-level tests should have different expectations while both guaranteeing *no authentication bypass*.

## 3. Categorizing Fuzz Inputs and Expected Oracles

An *oracle* is the criterion that tells you which result is correct. You should not assume every mutation must return an error: some mutations remain equivalent under HTTP semantics and the signing contract.

| Data group | Input mutation variants | Expected oracle |
| --- | --- | --- |
| Missing field | Missing `X-Signature`, missing nonce | Reject authentication, no principal |
| Duplicate | Two `X-Key-Id` headers; `X-Nonce` and `x-nOnCe` | Reject per the **exactly one per field** contract |
| **Name** case change | `X-Key-Id` → `x-kEy-iD` | Equivalent outcome to the original name if the value is unchanged |
| Value whitespace | Leading/trailing spaces, TAB, empty string | Reject per the illustrative contract; avoid implicit trimming |
| Control characters | NUL, CR, LF, DEL, strings with CRLF line folding (*obs-fold*) | Rejected by HTTP stack or parser; no 5xx, no header injection |
| Unicode values | Accented characters, zero-width space, ASCII lookalikes | Reject in credentials restricted to ASCII |
| Oversized header | `keyId`, nonce, or signature thousands of characters long | Reject within configured limits; no unbounded memory/CPU growth |
| Too many headers | Repeated fields, exceeding field count limit | Controlled rejection by HTTP stack or application |
| Malformed timestamp | `-1`, `+1`, `1.0`, `1e9`, `0x10`, spaces | Rejected by parser; do not leniently parse into out-of-contract values |
| Timestamp overflow | More digits than `long` capacity | Reject; do not let `NumberFormatException` leak as a 500 |
| Syntactically valid but stale/future timestamp | `1700000000` if outside the time window | Parser may accept; timestamp layer must reject |
| Malformed signature | Odd-length hex, length other than 64, non-`0-9a-f` chars, Base64 when hex is required | Rejected by parser |
| Modified signed header | Change one meaningful byte in a signed value while keeping the old signature | HMAC mismatch, unless the contract intentionally normalizes those two representations |
| Unknown headers | Add valid `X-Trace-Id` not in the signing contract | May be accepted; do not automatically treat as an error |
| Gateway discrepancies | Duplicates comma-joined, whitespace altered, HTTP/2 → HTTP/1.1 | Consistent parsing/canonicalization policy; no request bypass |

An example that must not be conflated:

```http
X-Key-Id: client-a
x-key-id: client-b
```

These two lines share the **same field name under HTTP**, so duplicates must be detected even when casing differs. If a proxy joins them into `client-a, client-b`, the application layer must handle them according to the system's duplicate policy; never arbitrarily pick the first or last element.

Similarly, `X-Signature: abc...` and `X-Signature: ABC...` are not inherently equivalent: header values are case-sensitive unless the signature format and contract define a specific normalization rule.

## 4. Splitting Fuzzing into Four Layers

### 4.1. Per-Field Syntax Fuzzing

Create a **valid sample request** with a timestamp inside the time window, a fresh nonce, an active key, and a signature computed over the exact canonical request. Then mutate **one field** per test case to make root-cause analysis straightforward:

1. **Structured mutations:** drop a field, add a duplicate, rename a field, substitute invalid characters, inject TAB/CRLF/NUL into values.
2. **Length boundaries:** length `0`, `1`, `min-1`, `min`, `max`, `max+1`, and very large values.
3. **Numeric formats:** zero, leading zeros, overflow, plus/minus signs, decimals/exponents, non-ASCII digits.
4. **Encoding:** Unicode, combining marks, percent-encoded text, strings resembling Base64/hex that do not conform.
5. **Signed field variants:** keep the old signature while changing signed components; verify there is no path that skips the HMAC step.

For each variant, classify the outcome clearly: syntax error → parser rejects; valid syntax but bad timestamp/nonce/signature → authentication layer rejects; variant allowed by contract → outcome may match the baseline.

### 4.2. Fuzzing Along the HTTP Processing Pipeline

At the network/server boundary, test duplicate headers, name case mixing, header values containing commas, control bytes, oversized headers, HTTP/1.1, and HTTP/2. Some client libraries refuse to construct invalid requests; you can use a dedicated HTTP test harness in a **test environment you control** to send raw bytes. Do not try to pass CRLF into Java API arguments that already validate and strip them: in that case you are testing the client library instead of the server.

Acceptable outcomes include HTTP 400 or 431 at the protocol layer and 400/401 at the HMAC layer depending on the contract. **Unacceptable** outcomes include 500, hung connections, parser crashes, a principal created from an ambiguous credential, or invocation of the business handler.

### 4.3. Differential Fuzzing Across Components

The same corpus should be sent through the paths that production actually supports:

- Directly to the application in the test environment.
- Through a reverse proxy / API gateway with production-like configuration.
- Across the HTTP versions and protocol forwarding mechanisms actually deployed.

Compare the **header structure seen by the verifier** and the rejection reason on each path. Accept only intentional differences at the protocol boundary; never let the gateway and service disagree on key ID, signature, or canonical headers. For example, if the proxy merges duplicates into one comma-separated field while the app picks the first segment, there is an ambiguous-processing risk.

### 4.4. Property-Based and Mutation-Based Fuzzing

Generate data with a fixed seed for reproducibility. Prioritize these invariants:

- **Safety:** no input causes unexpected 5xx responses, uncaught exceptions, timeouts, or authentication side effects.
- **Parser uniqueness:** each credential parses to at most one interpretation; duplicates never make the outcome order-dependent.
- **Field-name case equivalence:** changing only the casing of **header names** does not change the outcome.
- **Signature integrity:** for signed components, if the canonical value changes meaningfully without updating the signature, the request must not authenticate.
- **Replay safety:** malformed inputs cannot cause authentication to succeed or hijack another credential. Test replay separately with a fresh nonce per sent request.
- **Bounded resources:** excessive/oversized headers are bounded before causing unbounded memory, CPU, or log pressure.

You cannot conclude that "every request with altered data must be rejected." Changing header name casing is a valid variant, and adding a header outside the signing contract can be a harmless operation.

## 5. JUnit 5 Example: Fuzzing an HMAC Parser with a Strict Grammar

The following example **is self-contained and runnable with Java 17 and JUnit 5**, but `parse()` is a **minimal reference parser for illustration**, inspecting only an already-decoded header list; it does not replace a production HTTP parser, verifier, key lookup, or replay store. When integrating into a project, redirect the assertions to the real HMAC parser via an application adapter.

The illustrative contract sets limits of 64 total fields and 4096 characters per value. These are **test fixture** limits; a real environment must define limits at the server/gateway.

```java
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Random;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertTrue;

class HmacHeaderParserFuzzTest {
    record Header(String name, String value) {}
    record Parsed(String keyId, long timestamp, String nonce, String signature) {}

    private static final Set<String> REQUIRED = Set.of(
            "x-key-id", "x-timestamp", "x-nonce", "x-signature");

    // Sample ASCII grammar; avoids backtracking regex on long strings.
    private static boolean token(String value, int min, int max) {
        if (value == null || value.length() < min || value.length() > max) {
            return false;
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (!(c >= 'A' && c <= 'Z')
                    && !(c >= 'a' && c <= 'z')
                    && !(c >= '0' && c <= '9')
                    && c != '.' && c != '_' && c != '-') {
                return false;
            }
        }
        return true;
    }

    private static boolean headerName(String value) {
        if (value == null || value.isEmpty() || value.length() > 128) {
            return false;
        }
        // RFC HTTP field-name uses token (tchar), not limited to X-* names.
        String extra = "!#$%&'*+-.^_`|~";
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (!(c >= 'A' && c <= 'Z')
                    && !(c >= 'a' && c <= 'z')
                    && !(c >= '0' && c <= '9')
                    && extra.indexOf(c) < 0) {
                return false;
            }
        }
        return true;
    }

    private static boolean hasControl(String value) {
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c < 0x20 || c == 0x7f) {
                return true; // includes CR, LF, TAB, NUL, and DEL
            }
        }
        return false;
    }

    private static boolean signatureHex(String signature) {
        if (signature == null || signature.length() != 64) {
            return false;
        }
        for (int i = 0; i < signature.length(); i++) {
            char c = signature.charAt(i);
            if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) {
                return false;
            }
        }
        return true;
    }

    private static Optional<Parsed> parse(List<Header> headers) {
        if (headers == null || headers.size() > 64) {
            return Optional.empty();
        }
        Map<String, String> seen = new HashMap<>();

        for (Header header : headers) {
            if (header == null || !headerName(header.name())
                    || header.value() == null || header.value().length() > 4096
                    || hasControl(header.value())) {
                return Optional.empty();
            }
            String name = header.name().toLowerCase(Locale.ROOT);
            if (REQUIRED.contains(name)
                    && seen.putIfAbsent(name, header.value()) != null) {
                return Optional.empty(); // duplicate, including case variants
            }
        }

        String keyId = seen.get("x-key-id");
        String timestamp = seen.get("x-timestamp");
        String nonce = seen.get("x-nonce");
        String signature = seen.get("x-signature");

        if (!token(keyId, 1, 64) || !token(nonce, 8, 64)
                || !signatureHex(signature) || timestamp == null
                || timestamp.isEmpty() || timestamp.length() > 19) {
            return Optional.empty();
        }
        for (int i = 0; i < timestamp.length(); i++) {
            char c = timestamp.charAt(i);
            if (c < '0' || c > '9') {
                return Optional.empty();
            }
        }

        try {
            long seconds = Long.parseLong(timestamp);
            if (seconds <= 0) {
                return Optional.empty();
            }
            return Optional.of(new Parsed(keyId, seconds, nonce, signature));
        } catch (NumberFormatException overflow) {
            return Optional.empty();
        }
    }

    private static List<Header> validHeaders() {
        return List.of(
                new Header("X-Key-Id", "client-test"),
                new Header("X-Timestamp", "1700000000"),
                new Header("X-Nonce", "nonce-12345678"),
                new Header("X-Signature", "a".repeat(64))
        );
    }

    private static List<Header> replaceValue(String target, String value) {
        List<Header> updated = new ArrayList<>();
        for (Header field : validHeaders()) {
            updated.add(new Header(field.name(),
                    field.name().equalsIgnoreCase(target) ? value : field.value()));
        }
        return updated;
    }

    @Test
    void validAndCaseInsensitiveFieldNames() {
        assertTrue(parse(validHeaders()).isPresent());
        List<Header> renamed = List.of(
                new Header("x-kEy-iD", "client-test"),
                new Header("X-TIMESTAMP", "1700000000"),
                new Header("x-nONCE", "nonce-12345678"),
                new Header("x-signature", "a".repeat(64))
        );
        assertTrue(parse(renamed).isPresent());
    }

    @Test
    void rejectDuplicateAndMalformedValues() {
        List<Header> duplicates = new ArrayList<>(validHeaders());
        duplicates.add(new Header("x-kEy-iD", "other-client"));
        assertTrue(parse(duplicates).isEmpty());

        assertTrue(parse(replaceValue("X-Key-Id", " client-test")).isEmpty());
        assertTrue(parse(replaceValue("X-Nonce", "nonce-123\r\nX-Key-Id: other")).isEmpty());
        assertTrue(parse(replaceValue("X-Nonce", "nónce-12345678")).isEmpty());
        assertTrue(parse(replaceValue("X-Timestamp", "+1700000000")).isEmpty());
        assertTrue(parse(replaceValue("X-Timestamp", "9223372036854775808")).isEmpty());
        assertTrue(parse(replaceValue("X-Signature", "a".repeat(63))).isEmpty());
        assertTrue(parse(replaceValue("X-Signature", "G".repeat(64))).isEmpty());
    }

    @Test
    void seededControlCharacterFuzzNeverParsesAsCredential() {
        Random random = new Random(0x5EED); // fixed seed for CI
        for (int i = 0; i < 5000; i++) {
            char control = (char) random.nextInt(32);
            String mutatedNonce = "nonce-12345678" + control
                    + "a".repeat(random.nextInt(32));
            List<Header> mutated = replaceValue("X-Nonce", mutatedNonce);

            Optional<Parsed> result = assertDoesNotThrow(() -> parse(mutated));
            assertTrue(result.isEmpty(), "iteration=" + i);
        }
    }
}
```

What these tests actually prove: under the illustrative grammar, the parser accepts valid inputs, handles field names case-insensitively, rejects duplicates/malformed values, and never lets control characters pass. Because all checks run on the **reference parser**, they **do not prove** real requests are protected. For production use, replace the `parse(...)` calls with an adapter invoking the real header parser and add end-to-end verification.

A parser may accept `X-Signature` as a syntactically valid hex string while the HMAC is still wrong. You must never treat `parse(...).isPresent()` as successful authentication. After parsing, you must perform secret lookup, timestamp/nonce checks, canonical request construction, signature decoding, and low-content-dependence HMAC comparison before building an authenticated principal.

## 6. Integration Testing Through Spring Security and the Gateway

In a Spring MVC application you can use `MockMvc`, and in Spring WebFlux you can use `WebTestClient` to test the security filter entry path. However, these clients often normalize or reject invalid headers before sending; for a corpus containing raw CR/LF, test against an HTTP server/gateway suitable for the test environment.

Design an integration test case as follows:

```text
given:
  valid method/URI/body per the HMAC signing contract
  keyId = active test key
  timestamp = current time within the acceptance window
  nonce = fresh and not yet in the replay store
  validSignature = HMAC(secret, canonicalRequest)

positive control:
  send complete valid headers and body
  assert authentication succeeds and principal is correct

negative test:
  create another request with a fresh nonce, signed properly before mutation
  mutate 1 header from the corpus (e.g., add a duplicate X-Key-Id)
  send through the same filter chain and production-like gateway

then:
  reject at protocol parser / HMAC header parser / authentication per policy
  no authenticated principal
  protected handler not called and no side effects
  no uncaught exception or HTTP 500
  reason in test hook matches the mutation type
```

If the mutation only **changes header names to different casing**, keep all values/signatures intact and expect authentication equivalent to the baseline. If the mutation **changes a signed header value**, keep the signature computed for the old value; if the grammar remains valid, the HMAC step must reject due to mismatch. If you change the timestamp to an expired value, the test measures time-window validation separately, not HMAC mismatch.

### Preventing False Positives When Replay Protection Is Enabled

Do not send the negative case with **the same nonce already used by the positive case**: the nonce may already be marked used, causing the server to reject due to replay before reaching the parser/signature step. To compare positive and negative requests, create two requests with distinct nonces, signing each before mutating. Observe the rejection reason code in a test hook or redacted metric to ensure the expected rejection branch was triggered.

### Proxy/Gateway Path Considerations

Some reverse proxies merge multiple same-named fields into a comma-separated string, some preserve a list of values, and some reject the entire request. These behaviors must be decided in the contract and tested over a production-like path. If the application no longer receives the original duplicate structure, ambiguity must be blocked at the point closest to the client that still has full data rather than guessing in the application parser.

## 7. Corpus, Mutation Strategy, and Reproducibility

A useful fuzzing suite should combine:

1. **Golden corpus:** valid requests, min/max values, timestamp boundaries, and syntactically valid signatures.
2. **Invalid corpus:** missing fields, duplicates, invalid value syntax, CRLF, Unicode, overflows, and oversized values.
3. **Mutation operators:** insert/delete a character, permute, repeat fields, flip casing, alter encoding type, inject control characters, spike lengths.
4. **Seeded random generation:** use a fixed seed in CI; when a failure is found, save the **minimized input**, seed, and reproduction steps as a regression test.
5. **Boundary runs:** a short run for pull requests and a heavier run in periodic test environments; never send fuzz traffic to production systems or real secrets.

Key point: distinguish **wire input bytes** from the `String` values the HTTP library passes to the application. If you only fuzz `Map<String, String>`, many duplicate and proxy–framework parsing issues will be missed.

For out-of-bounds inputs, predefine hard caps such as total header count, per-field length, total header bytes, and parse timeout. Limits should be consistent between gateway and application so one layer does not accept inputs another cannot process. Also control **log amplification**: very long payloads or ones containing Unicode or control characters must not be logged verbatim.

## 8. Observing and Evaluating Results

| Indicator | Meaning |
| --- | --- |
| Corpus processing rate | Mutation groups actually traverse the intended boundary |
| Parse outcomes by error type | Distinguish malformed, duplicate, over-limit, bad timestamp, signature mismatch |
| Unexpected `5xx` responses | Must be 0 for fuzz inputs valid with respect to the test harness |
| Processing time / CPU / memory | Monitor growth with long headers or many fields; ensure bounds |
| Authentication bypass | No malformed request is assigned a principal |
| Business side effects | No data writes, message emissions, or business execution when auth fails |
| Direct–gateway differences | Differences must be explainable and must not alter security decisions |
| Reproducibility | Failing cases can be reproduced given the same seed, corpus, and config |

In practice, rejection reasons should appear in **internal telemetry** under generic codes such as `MALFORMED_AUTH_HEADER`, `DUPLICATE_AUTH_HEADER`, or `INVALID_SIGNATURE`; public HTTP responses need not reveal whether a key ID exists, secrets, or canonical request contents. Do not put complete signatures, tokens, sensitive nonces, or bodies containing personal data into logs.

## 9. Common Mistakes When Writing Fuzz Tests

**Fuzzing only HTTP status codes.** Seeing 400/401 and concluding the system is safe misses hidden crashes, log explosions, side effects, or wrong validation order. Add assertions at authentication and business boundaries.

**Fuzzing without a valid baseline.** If every request is rejected due to a wrong key ID or clock drift, the fuzzer never exercises the intended parser branches. Run a positive control through the security filter.

**Mixing multiple mutations in one test.** A request that is simultaneously duplicated, expired, and signature-malformed causes errors to mask each other. Test each mutation independently first before combining them to hunt edge cases.

**Treating every change as an attack.** HTTP field names are case-insensitive, so casing changes alone are an equivalence transformation. Conversely, treating key ID/nonce/signature **values** case-insensitively without justification risks selecting the wrong key or breaking canonicalization.

**Assuming the parser sees raw HTTP.** The web server may reject CRLF or join fields beforehand. Parser unit tests and network tests measure different boundaries; both are needed.

**Using a hand-written parser as the sole source of truth.** The oracle is the published signing contract and the real authentication pipeline. The reference parser in the example only clarifies the fuzzing mechanism; when testing a product, run against the real parser.

## 10. Exercise and Completion Criteria

**Exercise:** Extend the JUnit 5 class in Section 5 with mutations for a 4,097-character value, a timestamp with a leading zero, an uppercase hex signature, and duplicate headers with identical values. For each case, explain why the illustrative contract accepts or rejects it. Then port the corpus to a Spring Security integration test, run it both directly and through a gateway, and record any security-relevant differences. Finally, construct a case where the parser accepts the input but the verifier rejects the bad HMAC, proving these two steps are independent.

A header parser fuzz suite meets the standard when it includes a **valid golden request**, a corpus covering missing/duplicate/whitespace/control characters/encoding/length/overflow, retains seeds and failing inputs for reproduction, proves there are no bypasses or side effects, and aligns across the parser, gateway, and canonical request rules. This is the foundational defense ensuring HMAC request verification uses the right credential and exact signed bytes, prevents replay with timestamp/nonce, and proceeds to **authorization** only after authentication succeeds.
