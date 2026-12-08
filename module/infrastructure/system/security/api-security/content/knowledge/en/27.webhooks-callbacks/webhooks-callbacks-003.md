# Canonicalizing Requests Before Verification

A webhook provider sends an HTTP request to your endpoint along with a signature. The server must reconstruct the exact data that was signed before verifying the signature. If the provider signs the raw body but the server parses JSON and re-serializes it, the two sides may produce different bytes even though the JSON looks identical. If a proxy rewrites the path, middleware decompresses the body, or application code normalizes queries/headers using the wrong rules, signature verification may fail; worse yet, two components could interpret the same request in two different ways.

A **canonical request** is a deterministic, unambiguous representation of a request so that the signer and verifier produce the exact same signing input. For webhooks, canonicalization must strictly follow the provider's signature protocol. There is no single universal way to normalize JSON, URLs, or HTTP headers across all providers.

In API Security, constructing the canonical request is a critical step before verifying an HMAC or HTTP message signature. The server must know precisely which components are signed, which bytes are used, how ordering/encoding/whitespace are handled, and which middleware the request passed through. Only after the signature passes verification should the payload be parsed into business data and trigger side effects.

After completing this lesson, readers will be able to:

- Explain what a canonical request is and why two semantically equivalent JSON payloads can yield different signatures.
- Distinguish raw request bytes, parsed objects, and canonical signing inputs.
- Correctly identify the method, path, query, headers, timestamp, and body signed by a provider.
- Avoid bugs caused by proxy rewrites, URL normalization, duplicate headers, and content encoding.
- Compute and verify HMACs using constant-time comparison in the provider's exact format.
- Understand how HTTP Message Signatures (RFC 9421) construct a signature base.
- Combine signature verification with timestamp checks, replay protection, and idempotent event processing.
- Write byte-level test vectors and negative tests for canonicalization mismatches.

## 1. Why create a canonical request?

Digital signatures and HMACs are not computed over an abstract concept of "a JSON object." They are computed over a defined byte sequence or signature base. If the two sides construct different inputs even for seemingly equivalent payloads, the signatures will not match.

For example, the following two JSON payloads generally represent the same data:

```json
{"event":"payment.succeeded","amount":125000,"currency":"VND"}
```

```json
{
  "currency": "VND",
  "amount": 125000,
  "event": "payment.succeeded"
}
```

However, the bytes of the two bodies differ in property order, whitespace, and newlines. If the provider signs the transmitted body bytes, the server must verify those exact bytes. Parsing JSON and re-serializing it can alter:

- Property ordering.
- Whitespace, newlines, and escape characters.
- Number formatting such as `1`, `1.0`, or `1e0`.
- Unicode literals versus `\u` escapes.
- Duplicate key handling.
- Forward slashes `/`, decimal representations, or serializer-specific conventions.

Canonicalization solves this via a shared rule followed by both signer and verifier. For some webhooks, the rule is simple: the signature is computed over the timestamp concatenated with raw body bytes. For other protocols, the signing input may include the method, path, query, selected headers, and a body digest.

### 1.1. Three forms of data to distinguish

| Form | Description | Where it is used |
|---|---|---|
| Raw request representation | Body bytes and HTTP components such as method, target, and headers as received by the server | Source from which signed data is extracted |
| Parsed request/object | JSON deserialized into an object or map | Business processing after verification |
| Canonical signing input | Byte sequence or formatted string constructed according to signature rules | Input to the HMAC or signature algorithm |

Do not confuse the canonical signing input with parsed JSON. Do not assume a canonical request is always `method + path + body`; the actual formula depends on the provider or signature standard in use.

## 2. Provider rules are the source of truth

Before writing code, read the provider's signature documentation and clarify:

1. Algorithm: HMAC-SHA256, RSA/ECDSA, HTTP Message Signatures, or a custom mechanism?
2. Key: shared secret, public key, key ID, or certificate?
3. Signed components: raw body, timestamp, method, path, query, host, content digest, or specific headers?
4. Component order and delimiters?
5. Encoding: UTF-8, ASCII, Base64, hex, Base64URL, or Structured Fields?
6. Is there any URL, header, or JSON normalization? If so, what are the exact rules?
7. Where are timestamp/nonce/event ID located and how are they verified?
8. How are key rotation and multiple signature versions supported?

Different providers may use different formulas:

```text
Provider A:
  HMAC-SHA256(secret, timestamp + "." + raw_body)

Provider B:
  HMAC-SHA256(secret, raw_body)

Provider C:
  Signature over a canonical HTTP request containing
  method, path, selected headers and content digest
```

These are illustrative examples, not universal formulas for all providers. Do not pick an arbitrary formula and expect signatures to verify. If provider documentation omits body representation or canonicalization details, clarify via official test vectors or an SDK/reference implementation.

## 3. Raw body must remain untouched

For webhooks that sign the raw body, capture the exact body bytes before a JSON parser, object mapper, or middleware mutates the content.

Do not do this:

```java
// Incorrect for protocols signing the raw body: deserialize then re-serialize.
PaymentEvent event = objectMapper.readValue(requestBody, PaymentEvent.class);
String json = objectMapper.writeValueAsString(event);
byte[] signingInput = json.getBytes(StandardCharsets.UTF_8);
verifySignature(signingInput, signature);
```

This code can change property order, whitespace, number formatting, or escape sequences. The signature must be checked over the exact byte representation the provider signed, not a fresh serialization.

Safe execution order:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Enforce size limit and read raw body bytes]
    B --> C[Extract signature/timestamp/key id]
    C --> D[Build canonical signing input per provider]
    D --> E{Signature valid?}
    E -->|No| F[Reject, no business processing]
    E -->|Yes| G[Check timestamp/replay]
    G --> H[Parse payload and validate event envelope]
    H --> I[Deduplicate event ID atomically]
    I --> J[Validate business rules and process idempotently]
```

The relative order of timestamp and signature checks may vary by protocol, but the payload must not trigger side effects prior to verification. Syntax checks on headers, body size bounds, and preliminary timestamp range checks can precede HMAC; trust decisions must only be made after verification.

### 3.1. UTF-8 and byte conversion

Even if a provider specifies a UTF-8 text body, verify which bytes they sign. An HTTP JSON body arrives as a byte sequence; when verifying the raw body, use the exact byte array received by the server. Do not decode to a `String` and re-encode unless the protocol requires it. When constructing text parts of the signing input such as a timestamp, encode with the exact charset specified by the provider and concatenate bytes in the exact order.

Never rely on the JVM default charset. Explicitly use `StandardCharsets.UTF_8` or the charset defined in the protocol specification. Never apply Unicode NFC/NFD normalization unless the signer does the same.

### 3.2. Content-Encoding and transfer framing

HTTP servers normally strip transfer framing such as chunk boundaries before the application reads the body. For `Content-Encoding: gzip`, middleware may decompress the payload before the controller receives it. Depending on its specification, a provider may sign either the compressed entity bytes prior to decompression or the decompressed representation.

Verify the exact byte representation that was signed. Do not arbitrarily decompress or recompress prior to verification. If the provider signs compressed bytes, capture the compressed representation; if the provider signs the body after a defined decoding step, configure middleware to reproduce that exact step. Never infer this simply from seeing decompressed JSON in the controller.

## 4. How to canonicalize individual HTTP components

When a signature covers multiple request components, each component requires explicit rules. Below are common pitfalls; the actual rules must always follow the chosen protocol.

### 4.1. HTTP method

The method is signed in some protocols. Use the exact method specified by the protocol. Never lowercase the method or normalize aliases implicitly. HTTP method tokens are case-sensitive under HTTP semantics; standard methods are typically uppercase such as `POST`.

If a proxy rewrites the method or the application receives a method-override header, identify which method the signer signed. Do not use the overridden method if the provider signed the method on the wire.

### 4.2. Path and request target

Paths can be altered by reverse proxies, API gateways, or framework routing. The following forms are not byte-identical:

```text
/v1/events/a%2Fb
/v1/events/a/b
/v1/events/%61
/v1/events/a
```

Do not decode and re-encode paths, collapse slashes, resolve dot segments, or change hex case in percent-encoding unless required by the protocol. `%2F` can carry a different meaning than `/`; improper decoding can change the identified resource.

Determine whether the provider signs the raw request-target, a path normalized to a specific standard, or a path constructed from the base URL. If a proxy rewrites prefixes, such as `/webhooks/provider` to `/internal/events`, the verifier must use the exact path the signer used. Never assume the internal post-rewrite path was the one signed.

### 4.3. Query string

Query strings have several pitfalls that cause canonicalization mismatches:

- Differing parameter order.
- Repeated parameters such as `tag=a&tag=b`.
- Parameters with no value versus empty value: `flag` and `flag=`.
- `+` versus `%20` encoding.
- Uppercase versus lowercase percent-encoding.
- `&`, `=`, Unicode, and reserved characters.

Do not sort, decode, or deduplicate query parameters unless specified by the protocol. If the protocol requires sorting, know whether sorting operates on raw bytes or decoded names/values, how duplicates are handled, and whether encoding happens before or after sorting.

### 4.4. Headers

HTTP header names are case-insensitive, while value normalization, whitespace, and multiple fields with the same name depend on the signature protocol. Clarify:

- Which headers are included in the signing input.
- Whether header names are lowercased.
- Whether leading/trailing whitespace is trimmed.
- Which delimiter joins multiple values.
- Whether duplicate headers are preserved separately, combined, or rejected.
- Whether headers can be added, stripped, or modified by proxies.

Do not blindly call `getHeader()` if the container merges duplicate headers differently from the signer. For critical headers like timestamp, signature, or key ID, reject duplicate/ambiguous cases if the provider protocol requires a single value.

### 4.5. Host, port, and forwarded headers

Some protocols sign `host`, `:authority`, or the full URL. Reverse proxies may replace the internal host; `X-Forwarded-Host` and `Forwarded` may be added by proxies. Do not trust forwarded headers from external clients unless the proxy strips and overwrites them.

Only use forwarded metadata from explicitly trusted proxies with an allowlisted proxy configuration. If the provider signs the public host while the application only sees an internal host, preserve the original host reliably or verify at the edge where the original request target is intact.

### 4.6. Timestamp, nonce, and content digest

Timestamps are commonly signed to bound replays. Use the exact unit and format: Unix seconds, milliseconds, HTTP-date, or ISO 8601 string. Never parse and reformat into a different timezone or precision if the protocol expects the original bytes.

If the protocol signs a digest, confirm the hash algorithm, encoding, and header carrying the digest. Compute the digest over the exact specified byte representation. A digest does not encrypt content; it simply binds the content into the signature.

## 5. Canonical input format must be unambiguous

In custom HMAC protocols, components are often joined with a delimiter. If the delimiter can appear within the data, two different requests can yield the same concatenated string or obscure field boundaries.

Example of ambiguous concatenation:

```text
ab + c  -> abc
a + bc  -> abc
```

When designing an organization's own protocol, use an unambiguous format such as:

- Length-prefixing each component.
- Strict escaping of delimiters.
- Structured Fields or another standardized canonical format.
- Including the canonicalization version in the signing input.

Illustrative length-prefix example:

```text
v1\n
method:4:POST
path:12:/v1/webhooks
timestamp:10:1730000000
body-sha256:64:<lowercase-hex-digest>
```

This is an internal design illustration, not a specific provider's format. Never change a format already used by a provider. When designing a new protocol, publish byte-level documentation, test vectors, and versioning to prevent divergent signer/verifier implementations.

## 6. HMAC example signing timestamp and raw body

Suppose provider documentation specifies:

```text
signing_input = ASCII(timestamp) + "." + raw_body_bytes
expected_signature = HMAC-SHA256(secret, signing_input)
header = Base64(expected_signature)
```

The server must read the timestamp from the exact header, preserve the raw body, and compute HMAC over the identical byte sequence. Java example:

```java
static byte[] buildSigningInput(String timestamp, byte[] rawBody) {
    byte[] prefix = (timestamp + ".").getBytes(StandardCharsets.US_ASCII);
    byte[] input = Arrays.copyOf(prefix, prefix.length + rawBody.length);
    System.arraycopy(rawBody, 0, input, prefix.length, rawBody.length);
    return input;
}

static byte[] hmacSha256(byte[] secret, byte[] signingInput)
        throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(secret, "HmacSHA256"));
    return mac.doFinal(signingInput);
}

static boolean verifyBase64Signature(
        byte[] expected,
        String suppliedBase64) {
    final byte[] supplied;
    try {
        supplied = Base64.getDecoder().decode(suppliedBase64);
    } catch (IllegalArgumentException ex) {
        return false;
    }

    return supplied.length == expected.length
            && MessageDigest.isEqual(expected, supplied);
}
```

This example applies only to the assumed format above. A provider may use hex, Base64URL, a `sha256=` prefix, multiple signatures, or a different formula. Parse the header per the provider's grammar, bound input lengths, and reject invalid formats. Never compare signatures with `String.equals()` or a custom loop that exits early; use constant-time comparison from a cryptographic library after format/length validation.

HMAC verifies that the sender holds the shared secret and the content has not changed relative to the signing input. HMAC does not encrypt the body, does not prevent replays on its own, and does not prove the event is valid at the business layer.

## 7. HTTP Message Signatures and canonical signature base

If a system uses HTTP Message Signatures (RFC 9421), do not invent a custom format for joining method, path, and headers. The standard defines how to select covered components, construct the signature base, and represent signature parameters using Structured Fields.

A signature may cover components such as:

- `@method` — the HTTP method.
- `@target-uri` or appropriate derived components — the target URI.
- Selected headers such as `content-digest`, `content-type`, or `host`/`:authority` depending on context.
- Signature parameters such as `created`, `expires`, `nonce`, `keyid`, and `alg` per profile.

The verifier must reconstruct the signature base strictly per RFC and the exact list of covered components declared by the signature, then verify with the appropriate key and algorithm. Never skip mandatory components or inject a header not covered by the signer. Verify the key ID, allowed algorithms, and validity period; never accept an algorithm chosen by the request if it is outside policy.

`Content-Digest` (RFC 9530) can bind message content; the signature must cover the digest header to protect the digest from tampering. Compute the digest over the exact message content bytes per the standard. A valid digest alone does not authenticate the sender.

## 8. Reverse proxies and middleware can mutate requests

Webhooks typically traverse CDNs, WAFs, API gateways, ingress controllers, and frameworks before reaching a controller. Each layer can:

- Rewrite the path or host.
- Decompress `Content-Encoding`.
- Normalize or merge headers.
- Alter the query string or encoding.
- Inject `Forwarded`/`X-Forwarded-*`.
- Buffer or forward the body differently.

Identify the source of truth for each signed component. You can verify at the edge before rewrites, or configure proxies to preserve the original request target and pass metadata over a protected trust channel. Never accept an "original URL" header from an external client as trusted data.

If proxies and applications see different requests, test across the full production-like path. Controller unit tests will not catch path rewrites or duplicate headers introduced by a proxy.

### 8.1. Only trust forwarded headers from trusted proxies

Never use `X-Forwarded-Host`, `X-Forwarded-Proto`, or `Forwarded` to build the signing input if requests can arrive directly from the Internet with client-supplied headers. Trusted proxies must strip client-sent headers and overwrite them with their own values; the application must accept them only from authenticated hops.

If the signer signs the public host while the app receives an internal host, trusted proxy configuration and header handling must be consistent. Never fall back dynamically between `Host` and `X-Forwarded-Host` per request because an attacker could steer the path to create different canonical inputs.

## 9. Reading raw bodies in Spring Boot

A controller can accept `byte[]` to preserve the body bytes as provided by the HTTP message converter:

```java
@RestController
class ProviderWebhookController {
    private final WebhookVerifier verifier;
    private final ObjectMapper objectMapper;
    private final WebhookInbox inbox;

    @PostMapping(
            path = "/webhooks/provider",
            consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Void> receive(
            @RequestHeader("X-Provider-Timestamp") String timestamp,
            @RequestHeader("X-Provider-Signature") String signature,
            @RequestBody byte[] rawBody) throws IOException {

        verifier.verify(timestamp, signature, rawBody);

        ProviderEvent event = objectMapper.readValue(rawBody, ProviderEvent.class);
        inbox.acceptVerifiedEvent(event);
        return ResponseEntity.accepted().build();
    }
}
```

`WebhookVerifier` must parse headers, check the timestamp, construct the signing input per provider documentation, and verify the signature before `ObjectMapper` parses the business payload. `WebhookInbox` must store/deduplicate the event atomically. This snippet illustrates ordering; verify that actual converters and filters do not decompress or alter the body before it reaches the controller.

For large bodies or when stream control is required, read raw bytes through a size-bounded filter/wrapper. Never consume the input stream once in a filter and leave an empty stream for the controller; if caching the body is needed, use a safe, bounded wrapper and avoid retaining sensitive bodies longer than necessary.

### 9.1. Enforce size limits before computing HMAC

Never read an unbounded body merely to verify a signature. Enforce limits at the gateway/proxy and application layers; reject oversized bodies before allocating excessive memory or CPU. Limits must also match the provider and event types. Never log the full body when signature verification fails.

## 10. Verifying signature, timestamp, and replay in order

A typical webhook workflow includes:

1. Identify the endpoint/provider and the key set configured for that endpoint.
2. Check request size, content type, and header syntax.
3. Parse timestamp/key ID in the exact expected format; do not trust values merely because parsing succeeded.
4. Construct the canonical signing input from the identified request components.
5. Compute the signature using an allowed key and algorithm.
6. Perform a constant-time comparison with the supplied signature.
7. Verify the timestamp lies within the acceptance window; if the protocol signs the timestamp, it is already protected by the signature.
8. Parse the payload after verification and validate the event envelope enough to extract the event ID.
9. Persist an atomic deduplication record keyed by event ID/nonce.
10. Validate business invariants and process idempotently or enqueue into a protected queue.

The exact ordering may depend on the protocol, but no business side effects may occur prior to signature verification. If the event ID must be read prior to verification to select a key, treat it strictly as untrusted data and perform no actions based on it.

### 10.1. Timestamps do not replace event deduplication

A timestamp limits the period during which a request is accepted, yet the same request can be replayed multiple times within that window. A provider may also retry a valid event if it fails to receive a response.

Use the event ID or nonce specified by the protocol, store it with a unique constraint, and process atomically. If the same event ID has already been processed, return an idempotent response per contract without repeating side effects. If a duplicate event ID arrives with a different payload digest, record an anomaly and handle per policy; never silently treat it as a valid retry.

### 10.2. Key rotation and key IDs

If the provider sends `keyid`, use it solely to select a key from the configured key set for that specific provider/endpoint. Never use a key ID to fetch an arbitrary URL or secret reference. During rotation, both current and previous keys may be allowed within a controlled overlap window; audit which key successfully verified and retire the old key on schedule.

## 11. Common canonicalization mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Parse JSON then re-serialize | Body bytes change, signature mismatch or inconsistent signing logic | Verify raw body bytes per provider |
| Rely on default charset | Signing input bytes differ across environments | Explicitly use the defined charset |
| Arbitrarily sort query parameters | Alters order or semantics of duplicate parameters | Only sort if required by spec, using the exact algorithm |
| Decode/re-encode paths | `%2F`, Unicode, or reserved characters change | Use the exact request target representation |
| Use post-rewrite proxy path | Signer and verifier sign two different paths | Verify at edge or preserve trusted original target |
| Trust client `X-Forwarded-*` headers | Attacker controls host/proto/path in signing input | Trust only authenticated proxies that overwrite headers |
| Merge duplicate headers arbitrarily | Ambiguous canonical input | Reject duplicates or handle strictly per spec |
| Decompress body before verification | Body bytes differ from signed representation | Verify exact pre- or post-decode bytes per spec |
| Compare signatures with `equals` | Improper timing behavior | Use constant-time comparison |
| Skip timestamp/event ID checks | Valid requests can be replayed | Timestamp window and atomic deduplication |
| Use unrestricted keys from request | Key substitution or arbitrary secret access | Key ID maps strictly to a trusted key registry |
| Process business logic before verification | Forged payloads cause side effects | Verify before parsing/using/dispatching |

## 12. Testing canonical requests with test vectors

Canonicalization must be tested at the byte level, not just by comparing parsed JSON objects. Each provider integration should keep test vectors containing raw request components, expected canonical inputs, test keys, and expected signatures. Use only mock secrets in tests.

### 12.1. Positive tests

- Exact raw body and valid signature.
- Valid timestamp within the allowed window.
- Key ID maps to an active key.
- Headers with varying letter casing per HTTP rules still canonicalize correctly if required by the protocol.
- Queries/paths with percent-encoding match the test vector.
- Rotation: signature valid under old key during permitted overlap window.

### 12.2. Negative tests

| Change | Expected result |
|---|---|
| Modify one byte in body | Invalid signature |
| Add whitespace/newline to raw-signed body | Invalid signature because body bytes changed |
| Modify timestamp | Invalid signature or timestamp out of window |
| Modify signed method/path/query | Invalid signature |
| Modify signed header | Invalid signature |
| Duplicate signature/timestamp header | Rejected per provider header rules |
| Malformed Base64/hex or invalid length | Safely rejected |
| Unknown key ID | Rejected; never attempts arbitrary key loading |
| Token/signature from a different provider | Rejected due to key scope mismatch |
| Replay same event ID | No repeated side effect |
| Oversized body | Rejected before excessive resource consumption |
| Proxy path/host rewrite | Test verifies canonical input stays accurate or request is rejected |
| Different Gzip/Content-Encoding | Handles exact signed representation; never guesses |

### 12.3. Byte-level testing in Java

Test vectors can be pinned as byte literals or fixture files and asserted as exact byte arrays:

```java
assertThat(buildSigningInput("1730000000", rawBodyFixture))
        .containsExactly(expectedSigningInputFixture);

assertThat(hmacSha256(testSecret, expectedSigningInputFixture))
        .containsExactly(expectedSignatureFixture);
```

Do not simply assert that two JSON objects are equal after parsing. Tests must catch differences in whitespace, newlines, Unicode, encoding, query order, duplicate parameters, and header normalization whenever those components belong to the signing input.

### 12.4. Integration tests through a proxy

Route requests through the same type of gateway/ingress used in production to verify:

- Whether original host/path are preserved or rewritten.
- How duplicate headers are handled.
- Whether the body is decompressed, transcoded, or altered.
- Whether direct requests bypassing the proxy are rejected.
- Whether spoofed forwarded headers from the Internet are stripped by the proxy.

Verifier unit tests alone cannot prove the real HTTP path preserves the signed representation.

## 13. Logs, errors, and sensitive data

When a signature fails, log enough context for investigation without recording secrets or full payloads. Useful fields:

- Provider ID and endpoint ID.
- Selected key ID, never key material.
- Request/correlation ID.
- Signature algorithm and canonicalization version.
- Categorized reason such as malformed header, unknown key, timestamp expired, or signature mismatch.
- Body size and content type.
- Replay/deduplication outcome.

Never log shared secrets, private keys, raw signatures if policy considers them sensitive, tokens, or payloads containing personal data. Recording a body digest to correlate events may be appropriate if suitable, though digests can allow offline guessing for low-entropy payloads; protect them as sensitive metadata.

Responses to the provider should follow the retry contract. For example, an invalid signature usually returns an authentication error without processing; an accepted valid event returns `2xx` so the provider stops retrying; a transient internal failure returns a retryable error. Never return stack traces or canonical input/secret details to the sender.

## 14. Pre-release webhook verifier checklist

- [ ] Correct provider protocol and signature version identified.
- [ ] Byte-level documentation exists for signed components, delimiters, encoding, and ordering.
- [ ] Raw body is preserved until verification; never parsed/re-serialized beforehand.
- [ ] Content-Encoding and transfer handling match the representation signed by the provider.
- [ ] Method/path/query/header/host are canonicalized strictly per spec.
- [ ] Duplicate headers, whitespace, percent-encoding, and forwarded headers have clear rules.
- [ ] Proxy rewrites are handled at a point with reliable original request data.
- [ ] HMAC/signatures use allowlisted algorithms and keys; constant-time comparison is used.
- [ ] Key IDs are looked up only in a trusted registry; rotation/revocation are supported.
- [ ] Timestamp window and event ID/nonce replay protection are enforced.
- [ ] No business side effects occur prior to successful verification.
- [ ] Payload size, parser depth, and content type are bounded.
- [ ] Byte-level test vectors, negative tests, and proxy integration tests exist.
- [ ] Logs/traces contain no secrets, tokens, or sensitive payloads.
- [ ] Retry/idempotency contract is clearly defined for duplicates and transient failures.

## Conclusion

A canonical request is a byte-level representation or signature base constructed strictly per protocol rules so that the signer and verifier check the exact same request. For webhooks signing the raw body, preserve the body bytes and never re-serialize JSON; for signatures covering method, path, query, or headers, normalize each component strictly per spec while accounting for proxies and middleware. Only parse and run business logic after successful verification, while enforcing timestamp, replay, and idempotency checks. Byte-level test vectors and integration tests across the full HTTP path uncover mismatches that testing parsed JSON objects alone will miss.
