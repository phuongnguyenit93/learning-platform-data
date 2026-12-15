# Goals of Canonicalization in HMAC Request Authentication

## Learning Objectives

In the **Canonical request** chapter, *canonicalization* is the process of representing HTTP request components under an **exact signing contract**, so that the client and server compute HMAC over the exact same byte sequence. If both sides understand the data identically yet produce different signing strings, valid requests will be rejected. More dangerously, if two requests with different security meanings normalize to the same string, one signature could be accepted for an unintended operation.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, where we design HTTP request authentication using a **shared secret**, signing the method, URI, headers, or body per contract, verifying signatures, preventing replay with timestamps/nonces, operating key rotation, testing across proxies/gateways, and separating **authentication** from **authorization**.

After this lesson, you will be able to:

- Explain why canonicalization is necessary, **which invariants it must guarantee**, and what it cannot guarantee.
- Distinguish **signing a raw representation** from **normalizing semantic values**, and evaluate ambiguity risks when normalizing URIs, queries, headers, and bodies.
- Design a canonical request contract specifying algorithm, version, field order, charset, delimiters, and hash/signature format.
- Identify trusted extraction points for method/URI/headers/body as requests traverse HTTP clients, proxies, gateways, and backends.
- Apply canonical-byte comparison testing in Java alongside HMAC verification, timestamp/nonce checks, key rotation, and authorization at the appropriate layers.

## 1. What Are Canonical Request and Canonicalization?

An HTTP request is represented differently across software layers. The same request may be described as an HTTP/1.1 request line, HTTP/2 pseudo-headers, an HTTP client's URI object, a framework-routed request, or gateway-rewritten data. These representations can differ in percent-encoding, query order, header whitespace, or body bytes.

**Canonicalization** in HMAC request auth is the **mapping rule** from selected request components to a uniform byte sequence:

```text
HTTP request and trusted context
        |
        v
[Select method, URI, headers, body bytes, clientId, keyId, timestamp, nonce...]
        |
        v
[Validate syntax, reject ambiguous data, apply canonicalization v1 rules]
        |
        v
canonicalRequestBytes
        |
        v
HMAC-SHA256(sharedSecret, canonicalRequestBytes)
        |
        v
signatureBytes -> Base64URL for transport
```

When the server receives a request, it **reconstructs** `canonicalRequestBytes` from the **actually received** request at the defined verification boundary, then verifies the HMAC using the registered key. The server never trusts a client-supplied `X-Canonical-Request` string as the source of truth instead of reading the actual HTTP request.

Two key points:

1. **Canonicalization does not create security by itself.** It only defines the bytes fed into HMAC. Integrity guarantees depend on HMAC, the shared secret, the set of signed fields, and how the server verifies them.
2. **Canonicalization does not necessarily map all semantically equivalent requests to a single string.** A contract may intentionally sign the *raw path/query*; two URI spellings treated as the same resource by a framework will produce two different signatures. This is valid if both parties agree and there is no ambiguous interpretation.

## 2. Five Core Goals of Canonicalization

### 2.1. Determinism

Given the same contract version and input fields, the output must always be **the exact same byte sequence**, independent of map iteration order, locale, time zone, default charset, host machine, or execution time.

For example, if the contract signs the body hash as unpadded Base64URL, the client must not arbitrarily switch to hex or standard Base64 with `=`. If the contract uses LF, `System.lineSeparator()` must not produce CRLF on another operating system.

```text
Same body bytes + same metadata + same contract v1
                   |
                   v
       Same canonicalRequestBytes
```

### 2.2. Agreement Between Signer and Verifier

Whatever the client signs, the server must verify that exact data. This is the most critical practical goal when implementing across multiple SDKs and frameworks.

For example:

- The client signs `POST`; the backend must verify `POST`, not a method overridden by middleware.
- The client signs `/v1/items?b=2&a=1`; the server must not reorder it into `/v1/items?a=1&b=2` if the contract requires raw query.
- The client signs a JSON body with specific whitespace; the server must hash the **exact signed body bytes**, rather than parsing into an object and re-serializing.
- The `Content-Type` header is normalized under an explicit rule, e.g., stripping only leading/trailing spaces/tabs, without lowercasing the entire value.

### 2.3. Unambiguous Security Binding

A crucial safety condition is that **two requests executed by the application as different security actions must not accidentally share the same signed representation**.

Example risk:

```text
Request A: GET /v1/items?role=viewer&role=admin
Request B: GET /v1/items?role=admin&role=viewer
```

If the gateway picks the **first parameter** while the backend picks the **last parameter**, the effective meaning of `role` can differ. Sorting the query or taking a single value while downstream layers still see the full query can result in verifying one request while executing another.

Therefore, for sensitive requests, **align the parser and duplicate-parameter policy**; when there is no valid need, reject duplicate query keys rather than guessing intent. Signing the raw query binds the received character sequence, yet **does not by itself resolve** differing interpretations between gateway and backend.

Similarly, when concatenating fields:

```text
method + path + bodyHash
```

without delimiters, lengths, or escaping, different tuples of data can concatenate to the same string. The contract needs **unambiguous separation rules** (such as one field per line while **forbidding CR/LF** inside fields), or structured length-prefixed/binary encoding.

### 2.4. Covering Decision-Affecting Data

Only components included in the canonical request are protected by HMAC. If a header, path, query, or body field influences **routing, permissions, tenant, target object, or business action**, it must be covered by the signature or determined by the server from an independent trusted source.

Fields commonly needing binding:

| Component | Risk if omitted from signing scope |
| --- | --- |
| Method | Switching `POST` to `DELETE` on the same target if the route supports it. |
| Raw path and query | Altering target object/resource, filter, tenant, or processing parameters. |
| Processing-significant headers, e.g., `Content-Type` | Changing body parsing, leading to different data interpretation. |
| Body or digest of body bytes | Altering amount, quantity, or business payload. |
| Client ID and key ID | Identity/credential confusion if not tightly bound to the registry. |
| Target audience/API | Replaying a signed request against another service or environment. |
| Timestamp and nonce | Enabling replay of a signed request. |
| Algorithm and contract version | Signing format confusion, wrong algorithm choice, or downgrade under permissive policy. |

**Do not mechanically sign "all headers."** Proxies commonly add or modify headers like `Via`, `Forwarded`, `User-Agent`, `Content-Length`, or hop-by-hop headers; signing unstable fields causes valid requests to be rejected. Define an **allowlist of signed headers**, and ensure all other headers are never used as proof of identity or permissions without another protection mechanism.

### 2.5. Testability, Operability, and Versioning

Canonicalization is a **communication contract**, not just a utility function. The contract must have:

- An immutable name/version such as `v1`; changing canonicalization rules requires compatibility review and typically a new `v2`.
- Shared test vectors: raw request, normalized fields, canonical bytes, body hash, and expected signature.
- Rejection policies for ambiguous fields, invalid characters, duplicate headers, malformed percent-encoding, and out-of-contract proxy mutations.
- Defined inspection points on the request path: which middleware runs before/after client signing, and which proxies/gateways sit before/after server verification.
- Explicit failure handling so the verifier never "tries alternative normalizations" until a signature happens to match.

## 3. Two Approaches to Building Canonicalization

### 3.1. Signing an Agreed Raw Representation

The contract can sign the method, **raw path/query**, and **hash of raw body bytes**. This minimizes content modification during signing.

Example:

```text
/v1/products?x=%2F&tag=a&tag=b
/v1/products?x=/&tag=a&tag=b
```

These two strings may be handled similarly by an HTTP component in some contexts, yet **a raw-target signing contract treats them as distinct**. A signature generated for the first string is not automatically valid for the second.

**Advantages:** easy to identify signed data; no need to align parsing and re-serialization of every query/JSON variant.

**Trade-offs:** client and server must access the raw representation **before rewriting/normalization**; a proxy modifying raw path/query can break signatures.

### 3.2. Structural/Semantic Normalization (*Parsed Representation*)

Some protocols parse the URI/query/headers or JSON and apply standard rules such as sorting, percent-encoding, Unicode normalization, or JSON canonicalization.

This approach allows multiple representations to map to the same signing string **if intended by the contract**. However, it is harder:

- Requires strictly defining the parser, duplicate query keys, valueless parameters, `+` signs, percent-encoding, Unicode characters, and route resolution.
- Requires proving that collapsed representations are **genuinely equivalent under processing semantics and authorization policies**.
- If signing JSON structurally, a cross-language canonical JSON specification must be defined; `Map.toString()` or each SDK's default serializer is insufficient.
- Proxies, gateways, and backends must interpret security fields identically, or verification must occur before mutation.

**Selection rule:** There is no single default strategy for every API. Without a strong reason for deep normalization, **signing the raw target and raw body hash under a strict contract** is usually easier to implement and verify; ambiguous fields that layers could interpret differently must still be rejected.

## 4. Decision Table per HTTP Component

| Component | Illustrative approach for contract `v1` | What must not be done arbitrarily |
| --- | --- | --- |
| HTTP method | Accept only uppercase tokens in the allowlist; sign exact received token. | Auto-converting `post` to `POST`, or signing method before middleware overrides it to execute another method. |
| Raw path | Starts with `/`; preserves slashes, percent-encoding, and trailing `/`. | Decoding `%2F` to `/`, collapsing dot-segments, or stripping slashes unless required by contract. |
| Raw query | Sign exact order and characters of query, including duplicates (if API allows). | Sorting query, merging keys, converting `+` to `%20`, or reordering repeated parameters. |
| Fragment | Not sent in an HTTP request-target to the origin server. | Assuming `#fragment` is received by the server and can be included in an HTTP signature. |
| `Content-Type` | Strip only leading/trailing ASCII space/tab; empty string if absent. | Adding `charset`, reordering parameters, or normalizing values outside the contract. |
| Body | SHA-256 over **exact payload bytes** at the signing/verification boundary. | Parsing and re-serializing JSON/XML, altering newlines, or decompressing outside the contract. |
| `Content-Length` / transfer framing | Not signed; let HTTP transport handle framing. | Treating chunk sizes/transfer encoding as body bytes to sign. |
| Host/audience | Sign stable API-defined audience; keys are bound to audience. | Trusting self-asserted `Host`/`X-Forwarded-Host` if a proxy can alter/spoof it. |
| Timestamp/nonce | Epoch seconds format and fixed random nonce; sign both. | Locale-based time zone conversion or accepting MAC-unprotected nonces/timestamps. |
| Client ID/key ID | Restricted format and sign both; look up pair in registry. | Treating self-declared IDs as authenticated identity or automatic permission. |

**Raw target** must be precisely defined. In this example, it is the path starting with `/` plus `?` and the raw query **if the question mark is present**, exactly as represented at the verification boundary. `/v1/items` and `/v1/items?` are treated as **two distinct strings**. The contract accepts only origin-form for API paths; absolute-form/authority-form/asterisk-form or targets containing fragments must be handled by a separate policy rather than silently converted.

HTTP/2 and HTTP/3 do not use an HTTP/1.1 request line. If a proxy translates protocols, it must preserve equivalent method and target per the **signed data rules**; pseudo-headers like `:method` and `:path` must map into the same contract without using a router-decoded path as the raw target.

### 4.1. Duplicate Headers and Whitespace

HTTP field names are generally **case-insensitive**, whereas **header values** follow field-specific rules. The example contract does not sign the case of `Content-Type`; it signs the **Content-Type value** after stripping leading/trailing spaces and tabs.

Requests like the following need explicit rejection rules:

```http
Content-Type: application/json
content-type: text/plain
```

If the gateway takes the first line while the framework takes the last line, the signature might verify for `application/json` while the application parses `text/plain`. The ingestion layer should **reject duplicate/ambiguous signed headers** before verification rather than arbitrarily comma-joining them. Control characters/CRLF and header length limits must also be enforced to prevent request smuggling or injection.

### 4.2. URI Encoding, Unicode, and Route Resolution

The strings `/v1/%61` and `/v1/a` may route to the same endpoint in some frameworks, yet a raw-path contract still treats them as two distinct requests. For security:

- Client and server must agree on **what constitutes the raw target**, never reconstructing it from a route template `/v1/{id}` or a decoded path.
- Do not allow invalid encodings or multiple decoding behaviors to be silently interpreted.
- Restrict or reject paths containing `..`, encoded slashes, backslashes, or unusual delimiters if multiple layers might handle them differently; exact policy depends on the route/API.
- Under raw-target signing, Unicode in URIs should be percent-encoded UTF-8 bytes per contract. Avoid applying Unicode normalization after signing.

The key check is that **the data the application executes must match the data bound by HMAC**; if `/users/alice` is signed yet an intermediary routes to `/users/bob`, even a valid signature at the gateway leaves the overall flow with a broken trust boundary.

## 5. A Concrete Canonical Request Contract

There is no single canonical request standard for all HMAC APIs. Below is an **illustrative contract** for learning and testing; never assume it is an external service's format unless that service publishes it.

Suppose a client calls a payment API:

```http
POST /v1/payments?tag=a&tag=b HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: NJS09IPyMtXBV4fF5saS0w
X-Content-SHA256: <base64url-sha256-of-body>
X-Signature: <base64url-hmac-sha256>

{"amount":120000,"currency":"VND"}
```

Contract `v1`:

1. The HMAC algorithm is **HMAC-SHA256** with the provisioned raw shared secret; in Java, use `Mac.getInstance("HmacSHA256")`. The final MAC is encoded as **unpadded Base64URL**, turning 32 bytes into 43 characters.
2. The canonical request has **11 fields on 11 lines**, joined by LF (`\n`) in UTF-8, with **no trailing LF**. Each field forbids CR/LF; format and length are restricted prior to signing/verifying.
3. `audience` is `payments-api-prod` configured on client/server and verified against the registry. `clientId` and `keyId` are declared in the request and both are signed; the server checks that the key ID belongs to that client.
4. Method is ASCII uppercase from the API allowlist; raw target is path + query **in the exact received representation**, containing no fragment or control characters.
5. `Content-Type` is normalized by trimming leading/trailing ASCII space/tab; absent header → empty string. Reject duplicate/ambiguous header copies.
6. `bodyHash` is **unpadded Base64URL of SHA-256 over the body bytes** after HTTP transfer framing, **before** parsing, re-serialization, transformation, or content decompression. The illustrative contract accepts only absent `Content-Encoding` or `identity`.
7. `timestamp` is Unix epoch in **seconds**, canonical ASCII decimal digits with no whitespace; `nonce` is unpadded Base64URL of **16 random bytes** generated by a CSPRNG, thus 22 characters.
8. `X-Signature` is excluded from the canonical request itself. `X-Content-SHA256`, if sent, must match the server-computed body hash.

Canonical request for the request above:

```text
HMAC-SHA256
v1
payments-api-prod
partner-a
key-2026-11
POST
/v1/payments?tag=a&tag=b
application/json
<base64url-sha256-of-body>
1795800000
NJS09IPyMtXBV4fF5saS0w
```

In this example, values inside `<...>` are placeholders only, **not real hashes or signatures**. This fixed timestamp is illustrative; in real requests, clients must generate the current timestamp.

As a formula:

```text
canonical = join(LF, [
  "HMAC-SHA256",
  "v1",
  audience,
  clientId,
  keyId,
  method,
  rawTarget,
  trimmedContentType,
  Base64URL_NoPadding(SHA256(exactBodyBytes)),
  timestampSeconds,
  nonce
])
signature = Base64URL_NoPadding(HMAC_SHA256(secretBytes, UTF8(canonical)))
```

**Why is LF a safe delimiter in this contract?** Because all text fields are rejected if they contain CR/LF, preventing extra lines from being injected to shift field positions. If an API must sign fields containing arbitrary bytes or newlines, use strictly defined escaping/length-prefixing or a binary structure instead of plain line joining.

### 5.1. Examples Where Changing One Character Changes the Signature

| Client signed | Server received | Consequence |
| --- | --- | --- |
| `POST` | `PUT` | Method line differs → HMAC fails. |
| `/v1/payments?tag=a&tag=b` | `/v1/payments?tag=b&tag=a` | Raw target line differs → HMAC fails. |
| `Content-Type: application/json` | `Content-Type: text/plain` | Signed header line differs → HMAC fails. |
| Body `{"amount":120000}` | `{"amount":120001}` | Body bytes/hash differ → HMAC fails. |
| `partner-a` | `partner-b` | Signed client ID differs → HMAC fails or credential lookup mismatches. |
| `payments-api-prod` | `payments-api-staging` | Audience differs → HMAC fails per contract. |
| Original timestamp/nonce | Modified timestamp/nonce | Canonical data differs → HMAC fails. |

Conversely, if only `User-Agent` changes and the contract does not sign it, the MAC may still validate. Therefore, never use an unsigned header to determine identity, permissions, resource, or business action.

## 6. Java Example: Producing Identical Canonical Bytes and Verifying HMAC

The following snippet uses Java 17+ and standard JDK APIs, focusing on **canonical request consistency**. It is a standalone program simulating two parties holding the same shared secret. In a real HTTP server, fields must be extracted from the actually received request and keys looked up in the registry by `(clientId, keyId)`.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalRequestDemo {
    private static final String AUDIENCE = "payments-api-prod";
    private static final Set<String> METHODS =
            Set.of("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER =
            Base64.getUrlDecoder();

    private CanonicalRequestDemo() {}

    record RequestData(
            String method, String rawTarget, String contentType,
            byte[] body, String clientId, String keyId,
            String timestamp, String nonce) {
        RequestData {
            body = Objects.requireNonNull(body, "body").clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    record SignedHeaders(String bodyHash, String signature) {}

    static String sha256Body(byte[] body) throws GeneralSecurityException {
        return B64.encodeToString(
                MessageDigest.getInstance("SHA-256").digest(body));
    }

    static String trimOws(String value) {
        if (value == null) return "";
        int from = 0;
        int to = value.length();
        while (from < to
                && (value.charAt(from) == ' ' || value.charAt(from) == '\t')) {
            from++;
        }
        while (to > from
                && (value.charAt(to - 1) == ' ' || value.charAt(to - 1) == '\t')) {
            to--;
        }
        return value.substring(from, to);
    }

    static String canonical(RequestData request, String bodyHash) {
        if (!METHODS.contains(request.method())) {
            throw new IllegalArgumentException("Unsupported HTTP method");
        }
        String rawTarget = request.rawTarget();
        // Sample contract accepts only ASCII origin-form path + query.
        if (rawTarget == null || !rawTarget.startsWith("/")
                || rawTarget.indexOf('#') >= 0
                || !rawTarget.chars().allMatch(c -> c >= 0x21 && c <= 0x7E)) {
            throw new IllegalArgumentException("Invalid raw request-target");
        }

        String[] fields = {
                "HMAC-SHA256", "v1", AUDIENCE,
                request.clientId(), request.keyId(),
                request.method(), rawTarget,
                trimOws(request.contentType()), bodyHash,
                request.timestamp(), request.nonce()
        };
        for (String field : fields) {
            if (field == null || field.indexOf('\r') >= 0
                    || field.indexOf('\n') >= 0) {
                throw new IllegalArgumentException("Invalid canonical field");
            }
        }
        if (!request.timestamp().matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Invalid timestamp");
        }
        if (request.nonce() == null
                || !request.nonce().matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException("Invalid nonce syntax");
        }
        return String.join("\n", fields); // No trailing LF.
    }

    static byte[] hmac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedHeaders sign(RequestData request, byte[] secret)
            throws GeneralSecurityException {
        String bodyHash = sha256Body(request.body());
        String signature = B64.encodeToString(
                hmac(secret, canonical(request, bodyHash)));
        return new SignedHeaders(bodyHash, signature);
    }

    static boolean verifyMac(RequestData received, SignedHeaders headers,
                             byte[] secret)
            throws GeneralSecurityException {
        if (headers == null || headers.bodyHash() == null
                || headers.signature() == null) {
            return false;
        }
        try {
            String actualBodyHash = sha256Body(received.body());
            if (!actualBodyHash.equals(headers.bodyHash())) {
                return false;
            }
            if (!headers.signature().matches("[A-Za-z0-9_-]{43}")) {
                return false;
            }
            byte[] supplied = B64_DECODER.decode(headers.signature());
            if (supplied.length != 32
                    || !B64.encodeToString(supplied)
                            .equals(headers.signature())) {
                return false;
            }
            byte[] expected = hmac(secret,
                    canonical(received, actualBodyHash));
            return MessageDigest.isEqual(expected, supplied);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] secret = new byte[32]; // Simulates provisioning only.
        SecureRandom random = new SecureRandom();
        random.nextBytes(secret);

        byte[] nonceBytes = new byte[16];
        random.nextBytes(nonceBytes);
        byte[] body =
                "{\"amount\":120000,\"currency\":\"VND\"}"
                        .getBytes(StandardCharsets.UTF_8);

        RequestData request = new RequestData(
                "POST", "/v1/payments?tag=a&tag=b",
                "application/json", body,
                "partner-a", "key-2026-11",
                Long.toString(Instant.now().getEpochSecond()),
                B64.encodeToString(nonceBytes));

        SignedHeaders signature = sign(request, secret);
        System.out.println("Original accepted: "
                + verifyMac(request, signature, secret));

        RequestData reorderedQuery = new RequestData(
                request.method(), "/v1/payments?tag=b&tag=a",
                request.contentType(), request.body(),
                request.clientId(), request.keyId(),
                request.timestamp(), request.nonce());
        System.out.println("Reordered query accepted: "
                + verifyMac(reorderedQuery, signature, secret));

        byte[] changedBody =
                "{\"currency\":\"VND\",\"amount\":120000}"
                        .getBytes(StandardCharsets.UTF_8);
        RequestData reserializedJson = new RequestData(
                request.method(), request.rawTarget(),
                request.contentType(), changedBody,
                request.clientId(), request.keyId(),
                request.timestamp(), request.nonce());
        System.out.println("Reserialized JSON accepted: "
                + verifyMac(reserializedJson, signature, secret));

        Arrays.fill(secret, (byte) 0);
    }
}
```

Expected output:

```text
Original accepted: true
Reordered query accepted: false
Reserialized JSON accepted: false
```

**Explanation:** the second request only swapped the order of two query parameters, yet because the contract signs the raw target, the canonical bytes differ. The third request kept nearly semantically equivalent JSON, yet the body bytes differ, so the body SHA-256 also differs. This is intentional when choosing **raw representation**.

**Demo limitations:** `verifyMac` checks the HMAC and body hash of a pre-constructed `RequestData`; it does **not** check duplicate headers, request length limits, timestamp window, nonce uniqueness, key/audience status in the registry, or authorization. In a real application, the server must extract method/raw target/body bytes at the trusted ingestion point and never trust a client-supplied struct or canonical string.

### 6.1. When to Use `MessageDigest` vs. `Mac`

```java
// Hash payload, unkeyed:
MessageDigest.getInstance("SHA-256").digest(bodyBytes);

// Sign canonical request with shared secret:
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
byte[] signature = mac.doFinal(canonicalRequestBytes);
```

The body SHA-256 is merely one **component** of the canonical request; it does not authenticate the sender on its own. Authentication proof lies in the HMAC computed from the **registered secret** and all selected fields, once verified successfully by the server.

## 7. Proxy/Gateway: Practical Boundaries of Canonicalization

Canonicalization often breaks at forwarding hops because the HTTP request is re-represented or transformed:

```mermaid
flowchart LR
    A["Client builds raw request, signs canonical v1"] --> B["CDN / WAF"]
    B --> C["API gateway: routing / rewrite"]
    C --> D["Backend framework"]
    D --> E["Business handler"]
    B -. "May alter headers/body" .-> X["Risk of byte mismatch"]
    C -. "May alter path/query" .-> X
    D -. "May parse/normalize" .-> X
```

Some examples:

| Where the change occurs | Before | After | Impact |
| --- | --- | --- | --- |
| Gateway path rewrite | `/public/v1/payments` | `/internal/payments` | Server constructs a different raw target than the client signed. |
| Reverse proxy path normalization | `/files/%2F` | `/files//` | Path bytes no longer match; may route differently. |
| Middleware sorting query | `?a=1&b=2` | `?b=2&a=1` | Raw query order changes. |
| JSON parser + serializer | `{"a":1,"b":2}` | `{"b":2,"a":1}` | Body hash differs even though objects may be equivalent. |
| Server adds Content-Type parameter | `application/json` | `application/json; charset=UTF-8` | Signed header differs. |
| Proxy decompresses body | Compressed bytes | Uncompressed bytes | Hashed body bytes change. |
| HTTP/1.1 → HTTP/2 | Request line | Pseudo-headers | Requires consistent method/path mapping; protocol framing is not part of the signature. |

There are two typical deployment models:

1. **Verify at the gateway before transformations.** The gateway extracts raw method/target/headers/body per contract, verifies HMAC and replay checks, and establishes an **authenticated client principal**. The backend trusts only the gateway-provided principal over an internal channel with identity/integrity protection; the edge must strip any internet-sent principal headers.
2. **Verify at the backend.** The gateway must preserve signed data or pass the original representation through a trusted, tamper-proof internal mechanism. The contract must state explicitly whether values are signed **before or after** each transformation.

Never treat headers like `X-Original-URI`, `X-Forwarded-Host`, or `X-Original-Method` from the internet as trusted unless the gateway strips and resets them under an authenticated internal policy.

**Even when the gateway has verified the signature**, backend authorization must still check the *actual action/resource/tenant being executed*. Never allow a request signed for route A to execute action B due to an uncontrolled rewrite or override.

### 7.1. Body Byte Extraction Boundary

For example, suppose the body uses HTTP/1.1 chunked transfer encoding. Chunk sizes and transfer framing are transport mechanisms; normally the HTTP framework returns **payload bytes after decoding transfer framing**. The sample contract signs that payload byte sequence, **before** content transformations such as `Content-Encoding: gzip` decompression or JSON parsing.

If a gateway decompresses or alters content before the backend sees the request, the system must choose a consistent verification point or specify a different contract. For the sample contract, the simplest rule is to **reject any Content-Encoding other than identity** and avoid transforming the body before verification.

## 8. Canonicalization Does Not Replace Authentication, Replay Protection, or Authorization

Simply constructing identical canonical strings does not prove identity. An HMAC request auth server needs a verification pipeline:

1. **Request limits:** size, syntax, duplicate headers, raw target, method, body encoding; reject ambiguous representations.
2. **Credential lookup:** use `(clientId, keyId)` from the request as a lookup hint, verifying client/key is active and permitted for the configured audience. These IDs remain untrusted until the MAC succeeds.
3. **Timestamp check:** e.g., within **±300 seconds** of the synchronized server clock; the timestamp must be included in the signed data.
4. **Build canonical from received request:** hash body, check body hash header, construct the published 11 lines, recompute HMAC using the corresponding raw secret, and compare **MAC bytes** with an appropriate mechanism such as `MessageDigest.isEqual`.
5. **Atomic nonce claim:** once MAC is valid, record the nonce once under `(audience, clientId, keyId, nonce)` in a store shared across all nodes using `put-if-absent`/Redis `SET ... NX EX`. Reject used nonces or fail closed when the nonce store is unavailable per security policy.
6. **Create authenticated principal** from the trusted client record; populate the security context only after authentication succeeds.
7. **Authorization:** check scope, tenant, resource, and actual action; a valid signature does not grant extra privileges.

With a ±300-second timestamp window, an early-accepted timestamp can remain valid for roughly 600 seconds. The nonce TTL must **at least cover the remaining replayable period**, e.g., 610 seconds from initial claim with a safety margin.

**Replay does not require altering the canonical request.** An attacker can replay the *exact* validly signed request. HMAC and canonicalization will still match; only the timestamp and nonce store reject the reuse.

**Idempotency is also not replay protection.** A POST request with a fresh nonce and valid signature yet identical business content to a previous request can still execute twice. If an API operation must not repeat, a separate idempotency key and business-result mechanism are required.

### 8.1. Key Rotation and Canonicalization Versioning Are Separate Concerns

- **Key rotation:** same client ID and same `v1` contract, while key ID and shared secret change. The server temporarily accepts old/new keys during a finite overlap window, then revokes the old key. The canonical request signs the key ID as well.
- **Contract migration:** changing canonicalization rules, e.g., from raw query to sorted query, or adding a signed header. Requires a **new version**, new test vectors, and an explicit verification policy; never probe both `v1` and `v2` for every key until one matches.
- **Algorithm migration:** switching from HMAC-SHA256 to another primitive requires separately designing the algorithm, key, MAC length, signature representation, and allowlist. Never let the client request an arbitrary algorithm that the server immediately trusts.

Rotating a key does not fix a mismatch caused by a gateway altering the URI/body. Similarly, changing the canonicalization contract does not revoke a compromised secret.

### 8.2. Authentication and Authorization

Suppose client `partner-a` holds a valid key and sends a signed request `POST /v1/payments?tenant=merchant-99`. If the registry only grants `payments:create` for `merchant-42`:

- **Authentication:** can succeed if HMAC, timestamp, nonce, credential, and audience are valid.
- **Authorization:** must deny access to `merchant-99`, typically returning `403 Forbidden`.

Canonicalization protects `tenant=merchant-99` from being tampered with while keeping the signature valid; it **does not prove the client is authorized** for that tenant. Permissions must come from server-side policy.

## 9. Testing Each Goal of Canonicalization

A good test suite compares **canonical bytes before HMAC** (using non-sensitive test data) before comparing the MAC. If you only observe a `401` error, you cannot tell whether the fault lies in the key, body hash, URI, or timestamp.

| Test | Input variation | Expectation under contract `v1` |
| --- | --- | --- |
| Determinism | Same request, run repeatedly on Java and other SDKs | Identical canonical UTF-8 bytes and MAC. |
| Method | `POST` → `PUT` | Canonical method line differs; old signature rejected. |
| Raw query order | `tag=a&tag=b` → `tag=b&tag=a` | Canonical differs; old MAC invalid. |
| Percent-encoding | `%2F` → `/` or `%20` → `+` | Canonical differs; do not auto-decode before signing. |
| Duplicate query keys | `?role=user&role=admin` | Reject per API policy when layers parse inconsistently; do not guess value precedence. |
| Header whitespace | `Content-Type:  application/json  ` | With leading/trailing OWS only, canonical equals `application/json` per contract. |
| Header semantic change | `application/json` → `text/plain` | Canonical differs; old HMAC rejected. |
| Duplicate header | Two `Content-Type` headers with different values | Rejected before building canonical. |
| JSON whitespace/key order | Body bytes change while JSON data stays nearly equivalent | SHA-256 differs; old MAC rejected. |
| Empty body | Zero body bytes | SHA-256 Base64URL is `47DEQpj8HBSa-_TImW-5JCeuQeRkm5NMpJWZG3hSuFU`. |
| LF/CRLF | Canonical uses `\r\n` instead of `\n` | Test catches byte mismatch; do not accept both. |
| Remove/add trailing LF | Sign extra newline after nonce | MAC differs; contract forbids trailing LF. |
| Client/key ID | Modify an identifier after signing | Rejected; IDs are signed fields and key lookup verifies the pair. |
| Audience | Replay prod request against staging | Rejected on audience mismatch. |
| Proxy rewrite | Gateway rewrites prefix or decompresses body | Must verify before mutation or preserve data per published trust boundary. |
| Replay | Resend exact request bytes with already-claimed nonce | MAC matches yet nonce layer rejects. |
| Key revoked | Sign with revoked key's secret | Rejected even though valid MAC can be computed. |
| Authorization | Valid MAC, unauthorized tenant | Authentication succeeds, authorization denies. |

Across multiple SDKs, publish **fixed test vectors**: version name, raw method/target, signed headers, body bytes (hex or Base64), canonical bytes (hex), body hash, nonce/timestamp, and expected HMAC signature. Never use production secrets in test vectors.

### 9.1. Common Error and Diagnosis Matrix

| Symptom | Possible cause | How to diagnose |
| --- | --- | --- |
| Same secret yet all signatures fail | One side uses UTF-8 bytes of the Base64 secret string instead of decoding raw bytes. | Compare length/bytes of the provisioned test key and HMAC test vector results. |
| Fails only on requests with complex queries | Query sorting, duplicate keys, `+`/`%20`, percent-encoding, or encoding errors. | Compare raw target byte-for-byte on client and verifier. |
| Fails only behind gateway | URI rewrite, added Content-Type, altered body/encoding. | Inspect canonical at trust boundary before/after mutation (mask sensitive data). |
| Fails only on Vietnamese/Unicode JSON | Non-fixed charset or re-serialization. | Compare UTF-8 bytes and body hash, not just logged objects. |
| MAC valid yet still receives `401` | Expired timestamp, reused nonce, or revoked key. | Check internal reason codes and registry/nonce state. |
| MAC valid yet receives `403` | Client lacks scope/tenant/action for resource. | Inspect authorization separately. |
| Same request sometimes passes, sometimes blocked | Unshared nonce store, node clock skew, or inconsistent middleware. | Check time sync, atomic claims, and load balancer paths. |

When debugging, **never log shared secrets**, full bodies, or canonical strings containing sensitive data into general telemetry. You may log the **hash of canonical bytes**, non-sensitive metadata fields, and error codes for diagnostics; if full byte inspection is needed, use dummy test vectors in a controlled test environment.

## 10. Hands-On Lab

Build a Java client and verifier for the `POST /v1/payments` endpoint, starting with contract `v1` from Section 5:

1. Generate a **32-byte random** shared secret with `SecureRandom` and provision it to client/server via your lab's secure mechanism. Use `Mac.getInstance("HmacSHA256")` and `SecretKeySpec` over the same raw key bytes.
2. Write a `CanonicalRequestBuilder` accepting method, raw target, Content-Type, body bytes, client ID, key ID, audience, timestamp, and nonce; validate formats and build **11 UTF-8/LF lines with no trailing LF**.
3. Create test vectors with UTF-8 JSON bodies, duplicate query keys, percent-encoding, and an empty body. Compare canonical bytes before computing HMAC, rather than checking only the HTTP status.
4. Try changing `%2F` to `/`, reordering query parameters, and re-serializing JSON; confirm the old hash/signature fails under the raw-representation contract.
5. Send a duplicate `Content-Type` header and a request with `..` in the path; define rejection policies so gateway and backend never disagree. Document the reasoning.
6. Place the app behind a gateway rewriting `/external/v1/payments` to `/v1/payments`, choose the **HMAC verification point**, and verify whether the backend can obtain the exact signed raw target.
7. Add a client registry, a new key ID, and key rotation, then revoke the old key. Verify credential validity independently of canonical-byte correctness.
8. Add an atomic timestamp/nonce store, replay an identical valid request, and confirm the replay is blocked. Test a client with a valid HMAC lacking tenant permissions and confirm authorization denies it.

**Self-assessment questions:**

- Must canonicalization convert two semantically equivalent URIs into a single string? Why or why not?
- If the client signs `a=1&b=2` and a proxy reorders it to `b=2&a=1`, should you change the contract or move the verification point?
- Why must duplicate `Content-Type` headers that different layers could interpret differently be rejected?
- How does signing JSON via a raw body hash differ from signing a canonicalized JSON object? When is a published canonical JSON method required?
- Why does a still-valid HMAC signature fail to stop someone from resending the exact request?
- Why does a valid signature for `merchant-99` not automatically grant access to that merchant's data?

## 11. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** HMAC construction and secret key fundamentals.
- **RFC 9110 — HTTP Semantics:** HTTP methods, URIs, headers, and processing semantics.
- **RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax:** URI structure, percent-encoding, and URI component types.
- **RFC 4648 — Base Encodings:** Base64URL encoding for body digests and signatures.
- **RFC 8785 — JSON Canonicalization Scheme (JCS):** an example canonical JSON standard when a contract chooses structural JSON signing, not applicable by default to raw-body HMAC.
- **Java SE API — `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`:** computing and verifying HMAC-SHA256 and hashes with JCA.

**The goal of canonicalization** is to get the client and server to **agree exactly on the signed bytes** and ensure the verified request is the request executed under policy. Only when the contract is explicit, transformations along the path are controlled, secrets are securely managed, and the server independently enforces replay protection and authorization does an HMAC signature meaningfully protect HTTP requests in practice.
