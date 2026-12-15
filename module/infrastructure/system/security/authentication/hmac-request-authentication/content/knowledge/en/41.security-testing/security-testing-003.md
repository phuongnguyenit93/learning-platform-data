# Fuzzing Canonicalization in HTTP Request HMAC Authentication

## 1. Context: One HTTP Request, Two Interpretations Is a Vulnerability

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client signs an HTTP request using **HMAC** with a shared secret and a **canonical request** defined by a contract. The canonical request may include the method, URI/query, selected headers, and a hash of the body. The server reconstructs the exact same byte sequence to verify the signature; it then checks the timestamp/nonce against replay, key status during rotation, and client permissions.

A test that merely "sends a well-formed request, MAC matches, returns `200`" is not enough to establish security. HTTP allows many ways to represent the same field or parse a byte stream:

- `/orders/%2F` and `/orders//` may be processed differently by different components.
- `?role=viewer&role=admin` may take the first value, the last value, or keep both.
- Header name `X-Key-Id` is case-insensitive, but the **key ID value** is not automatically lowercased.
- Duplicate headers, OWS, body encoding, or proxy rewrites can cause signer and verifier to see two different requests.
- HTTP/1.1, HTTP/2, and HTTP/3 have different rules for framing and connection-specific fields.

If the verifier accepts the signature for **one interpretation** while the router or controller processes the request under **another interpretation**, the HMAC no longer protects the action the client intended to sign. This is a class of **canonicalization ambiguity / differential parsing** bugs, which can lead to signature bypass, wrong-object access, or cross-tenant access when poorly designed.

The **Security testing** chapter introduces **Fuzzing canonicalization**: using automatically generated inputs, controlled mutations, property-based testing, and differential testing to uncover inconsistencies instead of relying on a few handwritten requests.

After this lesson, learners will be able to:

- Define oracles and **security invariants** for an HMAC canonical request.
- Build targeted corpora and generators for URI, query, header, body, Unicode, and proxy transformations.
- Distinguish **contract-permitted transformations** from mutations that must invalidate the MAC or cause rejection.
- Write property-based tests in Java/JUnit/jqwik and HTTP tests via MockMvc and WebTestClient.
- Triangulate bugs across client signer, gateway, HMAC verifier, and business handler.
- Design budgeted fuzzing with reproducibility via seeds/shrinking and regression testing without storing production secrets.

## 2. Fuzzing Does Not Mean Throwing Random Strings at an API

**Fuzzing** supplies many structured inputs or mutations derived from valid samples to uncover crashes, exceptions, timeouts, memory exhaustion, or contract violations. **Property-based testing** generates diverse inputs and checks invariants rather than single expected values. **Differential testing** sends the same inputs across multiple implementations or paths to surface meaningful discrepancies.

For HMAC, three approaches are typically combined:

| Testing approach | Input | Required oracle |
| --- | --- | --- |
| Mutation fuzzing | Build a valid request and mutate one component | Know whether that component is inside the signed scope |
| Structure-aware fuzzing | Generate URI/query/header/body from a grammar | Validate or reject according to contract |
| Property-based testing | Generate variants via constrained generators | Invariants: determinism, canonical equivalence, signature integrity |
| Differential testing | Same request through SDK signer, backend verifier, gateway | Both sides produce identical canonical bytes **if the request is permitted to be equivalent** |
| Stateful fuzzing | Sequences of multiple requests with changing nonce/key state | No replay, no revoked key accepted, no unauthorized side effects |

Fuzzing must never use HTTP requests capable of mutating real production data. Use an isolated test environment, test secrets, fake/staging tenants, non-destructive endpoints, rate/size limits, and observe side effects.

## 3. Before Fuzzing: Lock Down the Signing Contract

A fuzzer needs a **reference contract**; it cannot guess on its own whether two "similar-looking" URIs are equivalent. Consider a **hypothetical HMAC-V1** application contract:

```text
CanonicalRequest = UTF8(joinWithLF(
  "HMAC-V1",
  UPPERCASE_METHOD,
  RAW_PATH_AND_QUERY,
  "x-key-id:" + KEY_ID,
  "x-nonce:" + NONCE,
  "x-timestamp:" + TIMESTAMP,
  "content-type:" + CONTENT_TYPE,
  "x-content-sha256:" + LOWERCASE_HEX_SHA256_RAW_BODY
))
```

Example v1 rules:

1. Use a single **LF `0x0A`** between lines, no trailing LF, entire text UTF-8 encoded.
2. Method is governed by the contract; signing `POST` differs from signing `PUT`.
3. `RAW_PATH_AND_QUERY` is the request-target at the **declared trust point**. Do not automatically decode percent-encoding, sort queries, collapse `/` characters, or normalize Unicode.
4. Required headers: `X-Key-Id`, `X-Nonce`, `X-Timestamp`, `Content-Type`, `X-Content-SHA256`, and `X-Signature`, each with exactly one value. `X-Signature` is the output and must **not** be included in its own input.
5. Signed header names are represented in lowercase; values follow strict syntax without CR/LF; policy is server-configured.
6. `X-Content-SHA256` must match the SHA-256 of the protected body bytes. HMAC protects the digest header too; hashing the body alone does not prove identity.
7. `X-Timestamp`/`X-Nonce` are included in the MAC and must be checked for time window / uniqueness; key ID maps to a valid active key version.

This **is not a universal HMAC standard**. In another API, authority, header list, query normalization, or body representation might be signed differently. The fuzz oracle must follow the contract **published by the application itself**, and must record the contract version when creating regression vectors.

### 3.1. Diagram of Comparison Points

```mermaid
flowchart LR
    C["Test input / corpus"] --> S["Client SDK signer"]
    S --> G["Gateway / reverse proxy"]
    G --> V["Backend HMAC verifier"]
    V --> A["Router + controller"]
    C -. "independent golden vectors" .-> S
    C -. "expected invariants" .-> V
    C -. "expected resource/authority" .-> A
    G -. "raw/semantic boundary observations" .-> C
```

If the SDK and verifier share **the same buggy canonicalizer library**, an integration test can still pass green. That is why you need **independent golden vectors**, as well as checks that the business handler actually processes the protected method/path/tenant/body.

## 4. Four Mandatory Groups of Security Invariants

### 4.1. Determinism

For the same input and contract version, canonicalization produces the exact same bytes:

```text
canonicalize(R, v1) == canonicalize(R, v1)
```

It must not depend on `HashMap` iteration order, default locale, machine timezone, wall-clock time, or nondeterministic iteration order.

### 4.2. Conditional Equivalence

If the contract specifies that header names are **case-insensitive**, changing only the casing of the **name** `X-Key-Id` to `x-key-id` (without changing the value or creating a duplicate) must not change the canonical bytes. If the contract permits a specific OWS rule, apply that exact rule.

**Do not** infer that reordering query parameters, decoding `%2F`, changing JSON body whitespace, or applying Unicode NFC/NFD are equivalent unless the contract explicitly defines them as such.

### 4.3. Integrity Separation

Modifying **a required signed field** — method, protected URI, key ID, timestamp, nonce, signed header value, or body digest — without **recomputing the signature** must cause the request to be rejected. Modifying an unsigned observability header such as a request ID may leave the MAC unchanged if the contract excludes it from the signed scope, but such values must **never** be used for authentication/authorization decisions.

For a mutation that alters canonical bytes, standard HMAC has an extremely small collision probability, but tests should not claim absolute mathematical impossibility over arbitrary byte sequences; they verify practical vectors and conditions for the chosen MAC algorithm/length.

### 4.4. Reject Ambiguity

A malformed or ambiguous request must be rejected by policy rather than picking the "most likely valid" interpretation:

- Two `X-Key-Id`, `X-Nonce`, or `X-Timestamp` headers with identical or conflicting values.
- Duplicate query keys affecting routing/tenant not specified by the contract.
- Invalid percent-encoding, invalid UTF-8, CR/LF in headers.
- Divergent URI normalization between gateway and backend.
- Conflicting framing / `Content-Length` / `Transfer-Encoding` on the real HTTP path.

**Rejecting ambiguous requests** is generally safer than trying multiple canonical variants and accepting whichever yields a matching MAC. Every "fallback normalization" expands the set of authenticated messages and complicates auditing.

## 5. URI and Query Fuzz Matrix

| Group | Variants to generate | Oracle to observe |
| --- | --- | --- |
| Path case | `/Orders` vs `/orders` | Distinguish if routing/contract is case-sensitive |
| Slash | `/orders/x`, `/orders//x`, `/orders/x/` | Preserve verbatim or reject; do not collapse ambiguously |
| Dot segments | `/a/./b`, `/a/x/../b` | Gateway and backend do not route differently from signed bytes |
| Encoded slash | `%2F`, `%2f`, literal `/` | No inconsistent decoding across layers |
| Encoded dot | `%2e`, `%2E`, `.` | Check path traversal / canonical mismatch per contract |
| Invalid percent | `%`, `%G0`, incomplete hex percent escapes | Reject or handle per specified HTTP stack; do not guess |
| Query order | `?a=1&b=2` vs `?b=2&a=1` | Preserve if signing raw query; sort only if contract specifies |
| Duplicate query | `?tenant=a&tenant=b` | Reject or handle identically across signer/router/verifier |
| Empty vs absent | `?x=`, `?x`, no `x` | Do not conflate when contract disallows |
| Plus vs space | `x=a+b` vs `x=a%20b` | Distinguish form encoding from raw query |
| Fragment | `#part` on client URL | Fragments are not sent in the HTTP request-target; never use for auth data |
| Unicode | NFC vs NFD, multi-byte chars, emoji | Use defined bytes; if normalized, require a versioned rule |
| IPv6/authority | Host/`:authority`, default/custom port | If authority is signed, define trusted source and syntax |
| Absolute-form | Request-target when traversing a proxy | Accept only HTTP forms supported by endpoint/gateway |

### 5.1. Example of Dangerous "Same Semantics" Analysis

```text
Client signs: POST /api/orders?tenant=alice&tenant=bob
Gateway routes using: first tenant -> alice
Backend handler reads: last tenant -> bob
```

If HMAC only protects a representation normalized differently from the representation processed by the handler, tenant data can escape what the signer intended. The fuzzer must verify **both the MAC outcome and the final tenant/resource**. Not every duplicate query is dangerous; danger arises when components follow **different rules** and the value affects permissions or business logic.

### 5.2. Fuzzing Size Limits

Generate paths/queries near the limits: very long strings, many parameters, empty key names, consecutive `&` or `=`. Tests must enforce **timeouts, byte limits, field count limits, and quotas**; if an input is rejected with `400`/`414`/`431` or the contract-specified status, that can be a correct outcome. Crashes, uncontrolled allocations, or misprocessed requests are bugs to investigate.

## 6. Header Fuzz Matrix

| Group | Variants | Expected result |
| --- | --- | --- |
| Different name case | `X-Key-Id`, `x-key-id`, `X-KEY-ID` | Same HTTP field name, canonical lowercase |
| Key ID value case change | `key-v2` vs `KEY-V2` | Follow opaque key ID policy; do not auto-lowercase |
| Leading/trailing OWS | SP/HTAB around field value | Normalize strictly per contract or reject |
| Interior whitespace | Multiple spaces in `Content-Type` / custom signed header | Do not silently normalize against contract |
| Duplicate | Two `X-Timestamp` or `X-Signature` headers | Reject because HMAC fields are single-valued |
| Comma join | `X-Key-Id: a,b` | Reject if contract allows only one ID |
| Empty/blank | `X-Nonce:` or all spaces | Reject; do not invent a default nonce |
| Mixed encoding | Non-ASCII in key ID/nonce, control bytes | Reject per charset/HTTP parser |
| Timestamp syntax | Epoch vs ISO-8601, millis vs seconds, different timezones | Accept only the published format |
| Content digest | Uppercase/lowercase hex, 63/64/65 chars | Accept only contract-defined encoding/length |
| Signature | Invalid Base64, base64url instead of standard base64, short MAC | Reject if unsupported |
| Missing signed header | `Content-Type`/`X-Key-Id`/`X-Nonce` removed | Fail closed |
| Added unsigned header | `X-Request-Id`/`traceparent` | MAC unchanged if not used for security decisions |
| Hop-by-hop | `Connection`, `Transfer-Encoding`, `TE` | Do not sign transport framing; test proxy stripping |

HTTP header names are **case-insensitive**. However, `getFirst("X-Key-Id")` in Spring is insufficient to check single-valued headers if multiple values exist. In Servlet, read `getHeaders(...)`; in WebFlux, read the list via `HttpHeaders.get(...)`. Even those checks do not replace edge fuzzing: a proxy/container may already **merge** duplicate fields or reject the request before it reaches the application.

In HTTP/1.1, `Connection: X-Signature` can cause an intermediary to strip `X-Signature` on the next hop. An HMAC-protected backend must reject for missing signature, never bypass the filter. An organization-controlled gateway should immediately reject client attempts to list security headers as connection options.

## 7. Body, Digest, and Encoding Fuzz Matrix

A body is bytes, not an "equivalent JSON object," unless the signing contract specifies a dedicated JSON canonicalization rule.

```json
{"orderId":"O-17","amount":125000}
```

```json
{
  "amount": 125000,
  "orderId": "O-17"
}
```

These two JSON payloads may be parsed identically, yet their **raw bytes** differ. If HMAC signs the SHA-256 of the raw body, a signature for the first body must not automatically validate the second.

Variants to test:

1. Empty body vs missing body vs JSON `null` vs `{}`.
2. Changing only whitespace, CRLF/LF newlines, field order, or Unicode escapes.
3. Multi-byte UTF-8, invalid UTF-8, BOM, `Content-Type` charset present/absent.
4. Duplicate JSON property names such as `{"role":"user","role":"admin"}`; parser/validator must apply a consistent policy, especially on privilege fields.
5. Body hash header unchanged while body bytes change; or digest header changes while MAC does not.
6. Compressed body with `Content-Encoding: gzip` decompressed by the gateway; define whether **bytes before or after transformation** are signed.
7. HTTP/1.1 chunked transfer and HTTP/2 DATA frames carrying the same content bytes. Do not sign `Transfer-Encoding` as end-to-end application metadata.
8. Multipart uploads, boundaries, filenames, or streaming bodies if supported by the API; require a dedicated signing contract and size limits.
9. Bodies near/above parser/cache limits; verifier must not consume unbounded memory.

If a Spring MVC filter reads the body to verify the hash, the controller's `@RequestBody` must read the exact verified bytes. In WebFlux, manage `Flux<DataBuffer>`, cap total bytes, release buffers on error, and replay via `ServerHttpRequestDecorator` if downstream needs the body.

**Critical security property:** the data actually processed by the business handler must be the **exact data verified by the verifier**, not a re-decoded representation with different content unprotected by the contract.

## 8. Fuzzing Across Gateways/Proxies and HTTP Versions

```mermaid
flowchart LR
    C["Fuzzer + client signer"] -->|"HTTP/1.1, HTTP/2"| G["Gateway / TLS termination"]
    G -->|"rewrite + forwarding"| P["Reverse proxy"]
    P -->|"Servlet or WebFlux"| V["HMAC verifier"]
    V --> A["Authorization + handler"]
    O["Oracle/trace in test env"] -. "compare request semantics" .-> G
    O -. "compare canonical bytes" .-> V
    O -. "compare actual action" .-> A
```

### 8.1. Choosing the Right Trust Boundary

- If HMAC is **verified at the gateway before rewrite**, fuzz against the external request; the backend must trust internal identity assertions only over a protected channel.
- If HMAC is **verified at the backend after rewrite**, the contract must specify which request-target/headers are signed and from what trusted source the backend obtains them. Never trust client-supplied `X-Original-URI` or `X-Forwarded-*`.
- Never try multiple paths/hosts or canonical request variants until a MAC matches, unless those are published, distinct, policy-controlled contract versions.

### 8.2. H1 → H2/H3 Protocol Translation

HTTP/2 and HTTP/3 do not use HTTP/1.1 connection-specific fields; `TE` has only a narrow exception for `trailers`. A conforming gateway may alter framing and header name casing. As long as the contract signs stable body bytes and signed header semantics, verification must still succeed.

Fuzz tests must distinguish:

- **Allowed transformations:** lowercasing header names; changing framing; adding unsigned tracing metadata.
- **Disallowed transformations:** altering `X-Nonce`, `X-Timestamp`, `X-Key-Id`, signed `Content-Type`, or body bytes while the verifier still accepts the same signature.
- **Inputs that must be rejected:** ambiguous duplicate HMAC credentials, malformed framing, invalid HTTP syntax, hop-by-hop headers declaring signature headers.

In particular, request smuggling / framing ambiguity tests must run only in an **authorized test environment**, with rate limits and secret-free loggers; these test HTTP parser boundaries, not a reason to weaken HMAC.

## 9. Designing the Corpus and Mutation Plan

An effective fuzzer typically starts from a **valid corpus**, then applies targeted mutations:

| Seed | Sample data | Mutations applied |
| --- | --- | --- |
| Empty-body GET | `GET /orders/O-17` | Slashes, path case, duplicate query |
| Short JSON POST | `POST /orders` + a JSON object | Whitespace, key order, flip one body byte |
| Unicode path/query | URL with percent-encoded UTF-8 | NFC/NFD, percent hex case, malformed percent |
| Valid HMAC headers | Valid key, timestamp, nonce, digest, MAC | Duplicates, casing, OWS, missing header |
| Multi-tenant request | Known tenant/resource | Alter tenant/query/header inside and outside signed scope |
| Gateway contract | External rewritten path | Query reorder, Host/authority, forwarded headers |
| Key rotation | v1/v2 active/retiring/revoked | State changes across requests |
| Replay sequence | Two HTTP attempts with fixed nonce | Resend same signature, alter request ID, concurrency |

Each test record should record:

```text
contractVersion
seed / iteration / mutationType
HTTP protocol + gateway route
raw request-target (or byte fixture)
header entries in received order, including duplicates
body fixture bytes or test file reference
expected canonical bytes / expected outcome
expected application route + authorized principal/tenant
observed status, audit event, side effect
```

**Never store production shared secrets** or reusable real signatures in the corpus. Tests use dummy secrets, dummy tenants, and controlled clocks/nonce stores; regression files must be reviewed before committing to a repository because fuzzing can surface sensitive data in logs/CI artifacts.

## 10. A Simple, Strict Java Reference Canonicalizer

To write property tests, you need a canonicalization component **independent of the HTTP container**. The Java code below is a **condensed teaching example** taking a structured parsed request and a fixed signed-header policy. It is not a production HTTP parser and does not handle percent-encoding, gateway trust, or a nonce store.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class StrictHmacV1Canonicalizer {
    public record Header(String name, String value) {}

    public record RequestParts(
            String method,
            String rawTarget,
            List<Header> headers,
            byte[] body) {
        public RequestParts {
            headers = List.copyOf(headers);
            body = body.clone();
        }
        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    private static final List<String> SIGNED_NAMES = List.of(
            "content-type", "x-key-id", "x-nonce", "x-timestamp");
    private static final Set<String> ALLOWED_METHODS =
            Set.of("GET", "POST");
    private static final Pattern TOKEN =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    private StrictHmacV1Canonicalizer() {}

    private static String uniqueValue(
            List<Header> headers, String name) {
        List<String> values = new ArrayList<>();
        for (Header header : headers) {
            if (header.name().equalsIgnoreCase(name)) {
                values.add(header.value());
            }
        }
        if (values.size() != 1) {
            throw new IllegalArgumentException(
                    "Missing or duplicate signed header");
        }
        String value = values.get(0);
        if (value == null || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0
                || !value.equals(value.strip()) || value.isBlank()) {
            throw new IllegalArgumentException("Invalid signed header");
        }
        return value;
    }

    public static byte[] canonicalBytes(RequestParts request) {
        if (!ALLOWED_METHODS.contains(request.method())) {
            throw new IllegalArgumentException("Unsupported method");
        }
        String target = request.rawTarget();
        if (target == null || !target.startsWith("/")
                || target.indexOf('\r') >= 0
                || target.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid raw target");
        }

        List<String> lines = new ArrayList<>();
        lines.add("HMAC-V1");
        lines.add(request.method());
        lines.add(target);
        for (String name : SIGNED_NAMES) {
            String value = uniqueValue(request.headers(), name);
            if ((name.equals("x-key-id") || name.equals("x-nonce"))
                    && !TOKEN.matcher(value).matches()) {
                throw new IllegalArgumentException("Invalid identifier");
            }
            if (name.equals("content-type")
                    && !value.equals("application/json")) {
                throw new IllegalArgumentException("Unexpected media type");
            }
            lines.add(name + ":" + value);
        }
        byte[] bodyDigest;
        try {
            bodyDigest = MessageDigest.getInstance("SHA-256")
                    .digest(request.body());
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                    "SHA-256 provider unavailable", ex);
        }
        lines.add("x-body-sha256:" + HexFormat.of().formatHex(bodyDigest));
        return String.join("\n", lines)
                .getBytes(StandardCharsets.UTF_8);
    }
}
```

In this example, `RequestParts.headers` preserves **multiple occurrences and order** so duplicates can be detected; do not put headers directly into a `Map<String,String>`, as that discards ambiguity information before testing.

The `canonicalBytes` method intentionally **does not** decode or normalize the raw target. A parser/gateway must validate the raw-target format per its own contract before passing it here; ambiguous path inputs are handled at the boundary rather than "fixed" inside the canonicalizer. Other signed headers, version headers, timestamp syntax, and body digest headers can be added per the production contract. Do not treat this condensed example as a complete verifier.

**Note on ordering:** `SIGNED_NAMES` is declared in a fixed order; the output does not depend on the wire order of **unique valid headers** in the request. If an application chooses to sign wire header order, the oracle must be adjusted to match that contract.

## 11. Property-Based Tests with jqwik

The **jqwik** library integrates with the JUnit Platform, providing generators, properties, seeds, and shrinking. The example below tests several invariants on the simplified canonicalizer. This is an illustrative example; a real project needs the jqwik dependency and proper test runner configuration.

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.AlphaChars;
import net.jqwik.api.constraints.StringLength;

class CanonicalizationProperties {
    private static final byte[] BODY =
            "{\"orderId\":\"O-17\"}".getBytes(StandardCharsets.UTF_8);

    private static StrictHmacV1Canonicalizer.RequestParts request(
            String nonce) {
        return new StrictHmacV1Canonicalizer.RequestParts(
                "POST",
                "/integrations/orders?source=partner",
                List.of(
                    new StrictHmacV1Canonicalizer.Header(
                            "Content-Type", "application/json"),
                    new StrictHmacV1Canonicalizer.Header(
                            "X-Key-Id", "fulfillment-v2"),
                    new StrictHmacV1Canonicalizer.Header(
                            "X-Nonce", nonce),
                    new StrictHmacV1Canonicalizer.Header(
                            "X-Timestamp", "2026-11-28T03:15:00Z")),
                BODY);
    }

    @Property(tries = 500)
    void sameInputHasSameCanonicalBytes(
            @ForAll @AlphaChars @StringLength(min = 1, max = 32)
                    String nonce) {
        var input = request(nonce);
        assertArrayEquals(
                StrictHmacV1Canonicalizer.canonicalBytes(input),
                StrictHmacV1Canonicalizer.canonicalBytes(input));
    }

    @Property(tries = 500)
    void changingOnlyHeaderNameCaseIsEquivalent(
            @ForAll @AlphaChars @StringLength(min = 1, max = 32)
                    String nonce) {
        var original = request(nonce);
        List<StrictHmacV1Canonicalizer.Header> changed = List.of(
                new StrictHmacV1Canonicalizer.Header(
                        "content-type", "application/json"),
                new StrictHmacV1Canonicalizer.Header(
                        "x-key-id", "fulfillment-v2"),
                new StrictHmacV1Canonicalizer.Header(
                        "x-nonce", nonce),
                new StrictHmacV1Canonicalizer.Header(
                        "x-timestamp", "2026-11-28T03:15:00Z"));
        var mutated = new StrictHmacV1Canonicalizer.RequestParts(
                "POST", original.rawTarget(), changed, original.body());
        assertArrayEquals(
                StrictHmacV1Canonicalizer.canonicalBytes(original),
                StrictHmacV1Canonicalizer.canonicalBytes(mutated));
    }

    @Property(tries = 500)
    void duplicateKeyIdIsRejected(
            @ForAll @AlphaChars @StringLength(min = 1, max = 32)
                    String nonce) {
        var original = request(nonce);
        var headers = new ArrayList<>(original.headers());
        headers.add(new StrictHmacV1Canonicalizer.Header(
                "x-KEY-id", "attacker-key"));
        var duplicated = new StrictHmacV1Canonicalizer.RequestParts(
                original.method(), original.rawTarget(),
                headers, original.body());
        assertThrows(IllegalArgumentException.class, () ->
                StrictHmacV1Canonicalizer.canonicalBytes(duplicated));
    }

    @Property(tries = 500)
    void changingSignedNonceChangesCanonicalBytes(
            @ForAll @AlphaChars @StringLength(min = 1, max = 32)
                    String nonce) {
        var original = request(nonce);
        var changed = request(nonce + "-other");
        assertFalse(Arrays.equals(
                StrictHmacV1Canonicalizer.canonicalBytes(original),
                StrictHmacV1Canonicalizer.canonicalBytes(changed)));
    }
}
```

The `@AlphaChars` and `@StringLength` constraints here restrict the domain so samples are **always valid** under the canonicalizer's regex, ensuring the test actually measures the invariant instead of rejecting most inputs at the parser. Invalid-mutation tests use separate generators with Unicode characters, percent-encoding, duplicate fields, missing values, CR/LF, and large body sizes.

**Note:** the test on `nonce + "-other"` does not check nonce entropy or replay; it only verifies that changing the signed nonce alters the canonical bytes. Timestamps and key status must be tested in the HMAC authentication provider.

### 11.1. Testing Signed vs Unsigned Headers

If the contract does not sign `X-Request-Id`, adding or modifying **only** that header must not change canonical bytes, yet it must also **never** become a principal, tenant, or authority.

```java
@Property(tries = 200)
void unsignedRequestIdDoesNotChangeMacInput(
        @ForAll @AlphaChars @StringLength(min = 1, max = 24)
                String externalRequestId) {
    var original = request("valid-nonce");
    var headers = new ArrayList<>(original.headers());
    headers.add(new StrictHmacV1Canonicalizer.Header(
            "X-Request-Id", externalRequestId));

    var withCorrelation = new StrictHmacV1Canonicalizer.RequestParts(
            original.method(), original.rawTarget(), headers, original.body());
    assertArrayEquals(
            StrictHmacV1Canonicalizer.canonicalBytes(original),
            StrictHmacV1Canonicalizer.canonicalBytes(withCorrelation));
}
```

This is an example of a **metamorphic property**: we know the expected relationship between the original and mutated inputs even without a hardcoded expected MAC for every generated sample.

## 12. Testing Cryptographic Integrity Alongside Transformations

A correct canonicalizer is not enough. You must prove the old signature is **not** accepted by the verifier when signed fields change.

A simple test helper (with a dummy test secret):

```java
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

static byte[] hmacSha256(byte[] testKey, byte[] canonicalBytes)
        throws Exception {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(testKey, "HmacSHA256"));
    return mac.doFinal(canonicalBytes);
}

static boolean verifies(
        byte[] testKey, byte[] canonicalBytes, byte[] receivedMac)
        throws Exception {
    if (receivedMac.length != 32) return false;
    return MessageDigest.isEqual(
            hmacSha256(testKey, canonicalBytes), receivedMac);
}
```

Example verifying a single-byte body change:

```java
@Test
void modifiedBodyDoesNotVerifyWithOldSignature() throws Exception {
    var signedRequest = request("nonce-test-0001");
    byte[] testKey = "NOT-A-PRODUCTION-SECRET"
            .getBytes(StandardCharsets.UTF_8);
    byte[] signature = hmacSha256(
            testKey,
            StrictHmacV1Canonicalizer.canonicalBytes(signedRequest));

    byte[] modifiedBody = signedRequest.body();
    modifiedBody[0] ^= 0x01; // flip one byte after signing
    var mutated = new StrictHmacV1Canonicalizer.RequestParts(
            signedRequest.method(), signedRequest.rawTarget(),
            signedRequest.headers(), modifiedBody);

    assertFalse(verifies(
            testKey,
            StrictHmacV1Canonicalizer.canonicalBytes(mutated),
            signature));
}
```

These snippets are illustrative test fragments placed in the same fixture with imports/JUnit, excluding clock, registry, key rotation, and nonce store. For full HMAC-SHA-256, the output is 32 bytes before Base64/hex encoding. A production verifier must strictly decode the signature, verify the active key version, handle provider failures as infrastructure errors, and never create an authenticated principal on MAC mismatch.

There should be at least one **independent golden vector** for HMAC-SHA-256 (e.g., standard algorithm test vectors) plus dedicated HTTP vectors for signer/verifier. If all tests call the same canonicalize function on both sides, shared bugs can go unnoticed.

## 13. Differential Testing: Signer, Verifier, and HTTP Parser

Some bugs surface only when two stacks process inputs differently:

- A Java HTTP client serializes URIs differently from how Java Servlet returns `getRequestURI()` / `getQueryString()`.
- An SDK in another language has different Unicode/percent-encoding rules.
- The gateway rewrites path/authority or merges duplicate headers.
- Servlet and WebFlux parse multi-valued headers via different APIs.
- The controller reads decoded path variables while the HMAC verifier signs the raw request-target.

Differential testing steps:

1. **Generate request semantics** and contract version, recording seed/iteration.
2. **SDK signer** outputs canonical bytes, HMAC, and the expected HTTP request.
3. **Test gateway** receives the real request and observes the trusted representation at the verification point (in test environments only).
4. **Backend verifier** emits canonical bytes to a secure **test hook** to compare against the signer / golden vector; never enable dumping canonical bytes containing PII in production.
5. **Test-only business handler** records the operation, route template, and tenant/resource processed to prove it matches the signed scope.
6. Compare outcomes: **exact bytes and exact action** for permitted transformations; explicit rejection with reason for ambiguous inputs or out-of-contract mutations.

If the client sends `/public/orders` while the backend receives `/internal/orders` after rewrite, do not automatically declare the test failed. Define whether the contract signs the **external path** with verification at the gateway, or uses a protected mechanism to convey the external target to the backend. Only then do you have a valid oracle.

## 14. Integration Testing with Spring MVC and MockMvc

`MockMvc` is well-suited for testing Spring Security filters/AuthenticationProviders, HTTP status, principals, and side effects, but **does not fully simulate reverse proxies or HTTP/2 framing**.

Conceptual example with a validly signed request via a test helper, then mutating the signed URI/query or header:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class CanonicalizationMvcSecurityTest {
    @Autowired MockMvc mockMvc;
    @Autowired OrderCommandService orderService; // Spy/test double

    @Test
    void tamperedSignedQueryIsRejected() throws Exception {
        byte[] body = "{\"orderId\":\"O-17\"}"
                .getBytes(StandardCharsets.UTF_8);
        String originalTarget = "/integrations/orders?source=partner";
        String changedTarget = "/integrations/orders?source=attacker";
        String timestamp = "2026-11-28T03:15:00Z";
        String nonce = "unique-nonce-0001";

        // Signer uses test key and exact v1 canonical contract.
        String signature = testSigner.sign(
                "POST", originalTarget, timestamp, nonce, body);

        mockMvc.perform(post(changedTarget)
                .header("X-Key-Id", "fulfillment-v2")
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signature)
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isUnauthorized());

        // Also assert via spy/repository: no new order created.
    }
}
```

Types like `OrderCommandService`, `testSigner`, test keys, routing, and headers belong to the **application's fixture**, not Spring out of the box. If the contract requires `X-Hmac-Version` or `X-Content-SHA256`, tests must supply **all** of those headers; otherwise, `401` only proves missing credentials, not that a tampered query was detected.

To avoid false positives, include a **positive control** sending `originalTarget` with a valid signature, a timestamp aligned to `Clock.fixed`, a fresh nonce, and a client with `ORDER_CREATE`, then assert the request authenticates and the handler actually runs. Negative tests must use independent nonces or a reset nonce store; otherwise `401` may come from replay. Never use `@WithMockUser` as a substitute for HMAC authentication.

### 14.1. Observing Proper Error Semantics

| Outcome | Typical HTTP status | Key assertions |
| --- | --- | --- |
| Signature mismatch or tampered credential | `401 Unauthorized` | No authenticated principal, no side effects |
| Malformed/missing header per HMAC credential contract | `401` or parser `400` per error layer | Reject per contract, no fallback |
| Invalid HTTP request syntax/framing | `400` / gateway or container error | Does not enter controller |
| Body exceeds limit | `413 Content Too Large` | No unbounded memory allocation |
| Valid HMAC but lacking authority | `403 Forbidden` | Authn succeeds, authz denies |
| Key/nonce store unavailable | Appropriate server error, typically `503` | Fail closed; do not accept request |

For HMAC-only endpoints, `401` should include `WWW-Authenticate` matching the published scheme; do not emit a `Bearer` challenge if the application does not support Bearer. Public responses should not state whether "the key ID exists" or "the secret is right," nor expose the server-side MAC.

## 15. Integration Testing with Spring WebFlux and WebTestClient

In WebFlux, the converter/filter verifies the request within the reactive chain and propagates `Authentication` via `ReactiveSecurityContextHolder`. `WebTestClient` tests can send diverse header and body variants while verifying client/tenant/authority on positive cases.

Example of a duplicate HMAC header case:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class CanonicalizationWebFluxSecurityTest {
    @Autowired WebTestClient webTestClient;

    @Test
    void duplicateKeyIdsMustFailClosed() {
        webTestClient.post()
            .uri("/integrations/orders")
            .header("X-Key-Id", "fulfillment-v2", "reporting-v1")
            .header("X-Timestamp", "2026-11-28T03:15:00Z")
            .header("X-Nonce", "unique-nonce-0002")
            .header("X-Signature", "invalid-test-signature")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"orderId\":\"O-17\"}")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

This is only a **parser-negative fixture**. To prove the duplicate header was the cause, you need instrumentation/a spy confirming the parser rejected **before the MAC step**, or use a signature that would be **valid if there were only one key ID** and then append the second header. Otherwise, a test returning `401` due to a placeholder signature can pass falsely.

HTTP clients may merge multiple values onto one line or split them across multiple lines. To test wire-level differences of duplicate fields, run integration tests against a real server or E2E through a gateway with controlled HTTP tools.

In WebFlux HMAC, cap `Flux<DataBuffer>`, manage body release/replay, and never call `block()` or manual `subscribe()` inside a `WebFilter`. An improperly composed publisher can allow the controller to execute before verification finishes; tests must assert **no side effects** when the signature fails.

## 16. Stateful Fuzzing: Replay, Key Rotation, and Authorization

Canonicalization fuzzing must connect to the remaining security constraints without mixing failure causes to the point where tests lose diagnostic value.

### 16.1. Timestamp and Nonce

Generate valid timestamps using an injected `Clock` and unique nonces per test when testing canonicalization alone. Then build a **separate freshness test group**:

- Valid MAC, timestamp older than allowed skew → `401`.
- Valid MAC, future timestamp beyond allowed skew → `401`.
- Same signed request sent twice with identical nonce → at most one attempt succeeds.
- Multiple instances racing to claim a nonce → atomic store prevents concurrent acceptance of replay requests.
- Invalid MAC with a colliding nonce → must not trigger side effects or bypass signature checks; avoid "burning" a client's nonce with a request lacking a valid MAC.

The nonce store must perform an atomic `insert-if-absent` operation with a TTL covering the configured window. `X-Request-Id` and `traceparent` cannot replace a nonce store.

### 16.2. Key Rotation and Key Confusion

Create a test key set:

```text
partner-reporting:
  reporting-v1: retiring
  reporting-v2: active

partner-fulfillment:
  fulfillment-v1: active
```

Cases:

- Sign with key v2, declare `X-Key-Id: v1` without re-signing → must reject.
- Key v1 still valid during overlap → accept only when both ID and MAC match v1.
- After revocation effective time, new request using v1 → reject even if MAC is computed correctly with the old secret.
- Key registry temporarily unavailable → **fail closed**, do not fall back to an uncontrolled secret cache.
- Regardless of key version, principal/tenant must come from the registry after a valid MAC; a self-declared key ID must never escalate privileges.

### 16.3. Authentication vs Authorization

Fuzzers can find two very different classes of bugs:

```text
Request A:
  signature tampered -> Authentication FAIL -> 401

Request B:
  valid MAC from client B, but target belongs to tenant A
  -> Authentication OK -> Authorization DENIED -> 403/404
```

Do not treat every `403` as a canonicalization error or every `401` as an authorization error. For signed tenant/resource data, verify that client B **cannot** alter the signed tenant to access tenant A's data. For unsigned headers added by a gateway, trust them only across a protected trust boundary and re-check them in backend policy.

## 17. Accurate Oracles: Do Not Rely Solely on HTTP Status

A fuzz case might "pass" because the proxy returned `400` before the verifier, or because the timestamp expired. To accurately evaluate canonicalization security, collect observations across layers:

| Layer | Useful observations | Limitations |
| --- | --- | --- |
| Client SDK | Canonical bytes and signature in test fixture | Might share the same bug as backend |
| Gateway | Request-target/headers/body semantics at ingress and egress in test env | Must not log sensitive production data |
| Parser/Canonicalizer | Accept/reject and canonical bytes in test hook | Does not prove MAC/key lifecycle |
| HMAC verifier | Outcome, internal reason code, key version looked up | Do not emit key/secret into public logs |
| Replay layer | Nonce claim success/failure | Does not replace MAC validity |
| Spring Security | Authenticated principal and authorities, or absence thereof | Must confirm the HMAC chain actually ran |
| Business service | Actual endpoint/tenant/resource processed, side effects | Must use isolated fixture data |

Key point: an **invalid** input may legitimately be rejected at the gateway/container without reaching the HMAC verifier; that is still safe provided no side effects occur. However, tests **targeting the verifier specifically** must prove the verifier branch ran rather than looking only at external status codes.

For permitted transformations, assert simultaneously that canonical bytes match, the signature verifies, the principal is right, and the handler processes the intended target. For ambiguous inputs, assert rejection, no business invocation, and no identity assigned from self-asserted headers.

## 18. Shrinking, Seeds, and Creating Regression Tests

When a fuzzer discovers a bug in a request with 50 headers and a 500 KiB body, the next step is not just archiving a huge failure log. **Shrinking** finds a smaller input that still reproduces the bug.

Example initial finding:

```text
POST /api//orders/%2e%2e/other?tenant=A&tenant=B&x=... 
X-Key-Id: key-v2
x-key-id: key-v1
X-Timestamp: ...
X-Nonce: ...
Body: very long JSON
```

After shrinking, it might reduce to:

```text
GET /orders?tenant=A&tenant=B
```

**Keep a minimized case only if it still reproduces **the exact same security bug**.** If the original triggered duplicate signed header ambiguity while the minimized form only leaves a contract-valid duplicate query, they are no longer the same bug.

A minimal report should include:

- Contract version, seed, run/iteration number, and mutation operator.
- Shrunk input as raw bytes/hex when encoding issues are involved.
- Expected semantics, observed canonical bytes hash / test-only bytes, status, and handler outcome.
- Whether it traversed the gateway; HTTP protocol version and route.
- Commit/build versions of signer, gateway, verifier, JDK, and HTTP stack.
- Behavior of nonce/key registry at test time.
- "Reproducible" status and a concrete regression test.

If the framework supports **seed replay**, store the seed in CI/test metadata. A seed does not replace a regression test with the minimized input; both are needed to prevent bugs from returning.

## 19. CI Strategy, Budgets, and Safe Metrics

You do not need to run millions of fuzz cases on every pull request:

| Tier | When to run | Scope |
| --- | --- | --- |
| Unit property tests | Every commit/PR | 100–1,000 variants/constrained generators; fast execution |
| Golden vectors | Every PR and on contract changes | Exact bytes, independent signer/verifier |
| Integration fuzz | Nightly or release candidate | Parser/Spring Security/body replay, multiple clients/nonces |
| Gateway E2E matrix | On gateway/protocol changes or nightly | H1/H2/H3 if supported by infra, rewrites, forwarded headers |
| Stateful/stress fuzz | Scheduled in staging | Concurrent nonces, key revocation, load/body limits |

These numbers are **illustrative budgets** and should be tuned based on runtime, complexity, and bug-finding effectiveness. CI requires timeouts, rate limits, body-size caps, isolated test tenants/keys, log redaction, and zero access to production secrets.

Useful metrics: corpus seed count, cases/s, unique failures, shrink success, crash/hang rate, contract regressions, and processing duration. Avoid placing raw path/query, nonces, signatures, key IDs, or request IDs in **Prometheus labels** due to cardinality and information leakage risk; use reason enums, route templates, and test suite identifiers.

Do not treat green tests as proof that no vulnerabilities exist. Fuzzing expands coverage, but does not replace threat modeling, code review, cryptographic test vectors, and authorization testing.

## 20. Comprehensive Security Fuzz Case Matrix

| # | Mutation/sequence | Security expectation |
| --- | --- | --- |
| 1 | Change casing of `X-Key-Id` name, keep single value | Same canonical bytes if contract lowercases field names |
| 2 | Change key ID value after signing | `401`; do not switch to another key's principal |
| 3 | Two `X-Key-Id` headers with same/different case | Reject single-valued ambiguity |
| 4 | Sign raw `?a=1&b=2` then change to `?b=2&a=1` | Reject if contract signs raw query |
| 5 | Duplicate query `tenant=A&tenant=B` | Per contract: reject or handle consistently end-to-end |
| 6 | `%2F`, `%2f`, literal slash | No routing/canonicalization contradiction |
| 7 | Invalid percent escape | Rejected by HTTP/parser; no crash |
| 8 | Unicode NFC/NFD in path/query | Bytes/normalization match contract |
| 9 | Path dot segments and encoded dots | No route/tenant authorization bypass |
| 10 | Signed `Content-Type` header altered | Invalid MAC; `401` |
| 11 | Add unsigned `X-Request-Id` | Does not alter MAC, does not escalate privileges |
| 12 | JSON body whitespace/order altered after signing | Invalid MAC if raw body digest is signed |
| 13 | Empty body vs `{}` or `null` | Different digest, representations not conflated |
| 14 | Change `X-Content-SHA256` keeping signature | Does not authenticate |
| 15 | Malformed/missing/empty HMAC header | Fail closed per parser/auth contract |
| 16 | HTTP/1.1 `Connection: X-Signature` | Gateway rejects or backend sees missing signature → `401` |
| 17 | HTTP/1.1 chunked → HTTP/2 DATA with same content bytes | Signature remains valid if framing is unsigned |
| 18 | Gateway rewrites signed URI | Verify at proper trust boundary or reject |
| 19 | Proxy transforms body bytes | Digest mismatch or handled per transform contract |
| 20 | Retry exact signed request/nonce | At most one attempt succeeds |
| 21 | Alter timestamp keeping signature | `401`; timestamp must be signed |
| 22 | Key v1 revoked even with valid MAC | `401` after revocation takes effect |
| 23 | Registry/nonce store outage | Appropriate server error; fail closed |
| 24 | Valid HMAC but missing `ORDER_CREATE` | `403`, no side effects |
| 25 | Client B signs validly, accesses tenant A | `403`/`404` per policy |
| 26 | Two requests race to claim same nonce | At most one request accepted |
| 27 | Body/header exceeds limit | Controlled rejection, no OOM/unbounded timeouts |
| 28 | Duplicate headers merged by proxy | Reject or contract-compliant semantics, no key confusion |

## 21. Step-by-Step Practical Exercise

Build a mock API:

- `GET /integrations/orders/{id}` requires `ORDER_READ`.
- `POST /integrations/orders` requires `ORDER_CREATE`.
- `reporting-client` belongs to `tenant-a` with `ORDER_READ` and two keys in rotation overlap.
- `fulfillment-client` belongs to `tenant-b` with `ORDER_READ` and `ORDER_CREATE`.

Steps:

1. **Define the HMAC-V1 contract** specifying raw path/query, signed headers, body SHA-256, timestamp, nonce, key ID, encoding, and exact newlines; write an independent positive golden vector.
2. **Build a test canonicalizer** accepting `RequestParts` with method, rawTarget, list of header occurrences, and body bytes; do not use a `Map` that discards duplicates.
3. **Write properties:** determinism; case-insensitive header names; mutating signed inputs changes canonical bytes; duplicate signed headers are rejected; unsigned request ID does not change MAC.
4. **Build generators/corpus** for percent-encoding, query duplicates, Unicode, JSON formatting, header OWS/control characters, and bounded body sizes.
5. **Write real MAC tests** with a test key, strict signature decoding, and `MessageDigest.isEqual`; alter exactly one signed field without re-signing and assert failure.
6. **Integrate Spring Security** using `MockMvc` or `WebTestClient`, a fixed `Clock`, and an isolated nonce store; test positive before negative to avoid false `401`s.
7. **Verify side effects/authorization:** invalid MAC creates no `Authentication`; valid MAC lacking permission or targeting another tenant receives `403/404`.
8. **Run differential E2E tests** through the gateway: sign external request-target or verify before rewrite per contract, checking H1↔H2 if infrastructure supports it.
9. **Test stateful cases:** nonce replay, concurrent requests, key rotation and revocation, dependency unavailability.
10. **Shrink failing inputs** and save regression tests with seed, raw bytes/hex, contract version, and expected/actual outcomes; never store real secrets.

### Self-Check Questions

**1. Can we claim `?a=1&b=2` and `?b=2&a=1` are equivalent in every API?** No. A contract signing raw queries distinguishes order; normalize only when both sides define explicit rules, including for duplicate keys.

**2. Should header names in different cases produce different MACs?** No, if the contract normalizes field names to lowercase; header values must still follow their own policy.

**3. Why can a bad-signature test produce a "false green"?** The request might be rejected due to an expired timestamp, duplicate nonce, missing header, or misconfigured route; you need a positive control and layer-appropriate instrumentation.

**4. Should raw-body fuzzing consider JSON semantic equivalence?** Yes, to catch mismatches between the business parser and HMAC verifier, but if the contract protects raw bytes, two semantically equivalent JSON payloads should still produce different signatures and be rejected accordingly.

**5. Can a trace ID replace a nonce for replay protection?** No. Trace IDs are for correlation; a nonce is signed and must be atomically claimed within a time window.

**6. If gateway path rewriting causes a MAC mismatch, should we try every path until one matches?** No. Establish the trust boundary / canonical contract or verify before rewriting; do not introduce ambiguous fallbacks.

**7. How do `401` and `403` differ in fuzz tests?** `401` typically reflects invalid authentication; `403` reflects authenticated identity lacking authorization. Always verify the principal and side effects.

**8. Why shrink failing inputs and save seeds?** To reproduce bugs from randomized inputs, reduce them to analyzable cases, and preserve regressions in CI.

**9. Can a fuzzer guarantee there are no canonicalization vulnerabilities left?** No. It improves discrepancy detection, but you still need protocol specifications, reviews, test vectors, and threat-model evaluation.

## 22. Key Takeaways

**Fuzzing canonicalization is not about throwing as many weird requests as possible; it is about verifying one security contract across diverse HTTP representations.** Start with golden vectors and sound invariants, generate variations across URI/query/header/body, compare canonical bytes between signer and verifier, and confirm that the handler processes the exact request protected by HMAC.

A secure system must remain **invariant under permitted transformations, reject ambiguity, and detect any modification to signed data**. Fuzz testing must run through the gateway/proxy, exercise Spring Security, enforce nonce anti-replay, reject revoked keys, and separate `401` from `403`. Every failure must be shrunk, reproduced, and added to the regression suite; never relax the canonical contract or skip signature checks just to make fuzz tests pass.
