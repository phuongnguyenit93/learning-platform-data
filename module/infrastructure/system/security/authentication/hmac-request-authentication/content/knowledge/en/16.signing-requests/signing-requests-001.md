# Creating a Canonical Request to Sign an HTTP Request with HMAC

## 1. What is a canonical request, and why must the client create it before signing?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, a client is provisioned with a **shared secret** to prove its ability to send requests on behalf of a registered principal. The client uses HMAC to compute a **message authentication code (MAC)** from agreed-upon data. The server reconstructs the same data, computes the HMAC with the server-side secret, and compares the result. This is **authentication**; resource access permissions are still checked separately by **authorization**.

The hard part of this process is not just calling `Mac.getInstance("HmacSHA256")`. An HTTP request consists of many components that can be represented in different ways: header names can be uppercase or lowercase; URIs have percent-encoding; JSON has multiple ways of line breaking and key ordering; gateways can alter HTTP framing. HMAC always takes **bytes** and does not inherently understand that two requests "look equivalent."

A **canonical request** is a byte sequence with a **protocol-version-invariant** layout that accurately represents the parts of the request included in the signature.

```mermaid
flowchart TD
    A[Client prepares method, URI, headers, body] --> B[Finalize the exact request bytes to send]
    B --> C[Canonicalize each component per SIGN-V1]
    C --> D[Canonical request bytes - UTF-8/LF]
    D --> E[HMAC-SHA256 with shared secret]
    E --> F[Base64 signature in HTTP header]
    F --> G[Server independently canonicalizes received request]
    G --> H{Compute and compare HMAC bytes}
    H -- Mismatch --> X[Reject]
    H -- Match --> I[Check timestamp + nonce + key status]
    I --> J[Authenticated principal]
    J --> K[Authorization by action/tenant/resource]
```

Examples of what HMAC protects:

- `POST` instead of `GET`;
- `/v1/orders?mode=fast&ref=a%2Fb` instead of a different path/query;
- `Content-Type: application/json`, key ID, timestamp, and nonce;
- **SHA-256 of the exact body bytes sent**, not a JSON object re-serialized by the server;
- a fixed API **audience** to prevent reusing the signature on another service.

If the client builds the canonical request from body A while the HTTP adapter sends body B (differing only in whitespace), the HMAC will not match. If the client signs `/v1/a%2Fb` while a proxy turns it into `/v1/a/b`, the server may compute a different signature or misinterpret the resource. If the client omits a tenant-controlling header from the signature while the backend uses it to select a resource, a valid HMAC may fail to protect the full meaning of the request.

> **Principle:** *Creating a canonical request* means defining **exactly which bytes and semantics are signed**, then freezing them before computing the MAC and sending the HTTP request. **Never take a canonical string sent by the client as trusted data for server verification**; the server must reconstruct it from the actual request.

The lesson **"Creating a Canonical Request"** belongs to the **"Signing Requests"** chapter and focuses on the **client signer** perspective, while always cross-checking with the responsibilities of the server verifier, proxy/gateway, timestamp/nonce replay protection, key rotation, and authorization.

### After this lesson, you will be able to

1. Choose and document a **canonical contract version** clear enough for two independent implementations.
2. Prepare a request with consistent **method, raw URI/query, signed headers, and body bytes**.
3. Compute the **body digest**, join canonical lines as UTF-8/LF bytes, **without appending a trailing newline**.
4. Generate a timestamp/nonce in the proper format, include them in the signed data, and use the secret matching the key ID.
5. Use Java 17+ to compute HMAC-SHA256 and construct the signature header for an HTTP request.
6. Test golden vectors, gateway-induced mismatches, key rotation, and parser differentials.
7. Explain why a valid signature does not automatically mean the request is fresh, non-replayed, or authorized.

## 2. Distinguishing four layers: business request, canonical text, MAC bytes, and signature text

Treat the entire signing operation as **four stages with clear interfaces**:

| Stage | Input / output | Common confusion |
| --- | --- | --- |
| **Business request** | Method, raw request target, header values, raw body bytes | A `Map`/JSON object is not yet the final HTTP bytes; the SDK may re-encode it. |
| **Canonicalization** | Frozen request → **canonical bytes** | Not arbitrary string concatenation; every field, order, charset, and delimiter must be specified. |
| **MAC computation** | `HMAC(secretBytes, canonicalBytes)` → **raw MAC bytes** | Do not use SHA-256(body) instead of HMAC; do not put the secret into HTTP. |
| **Signature transport** | Raw MAC → standard Base64 / Base64URL / hex per contract | Base64 is an *encoding*, not a cryptographic algorithm. |

For example, with an HMAC-SHA256 **full tag**, the MAC is **32 bytes**. If the protocol uses standard Base64 with padding, the signature text is **44 characters**. Switching to an HMAC-SHA512 full tag yields a 64-byte MAC and an 88-character padded standard Base64 string; this does not automatically change the canonicalization rules.

### 2.1 Canonicalization requires determinism

A good canonicalizer has these properties:

- **Deterministic:** the same set of **valid byte inputs** and version always yields the exact same byte array.
- **Specified:** any normalization (if present) is explicitly defined, not dependent on framework defaults.
- **Reject ambiguity:** inputs with two different security interpretations are rejected or governed by a single rule.
- **Versioned:** when changing how bytes are interpreted, create a new contract rather than silently modifying an old version.
- **Reproducible:** a Java client and a Go/Node/Python verifier can use **golden vectors** to verify byte-for-byte parity.

You do not need to try to "normalize everything" to build a canonical request. A contract that signs the **raw request target** and **raw body hash** can stay simple, provided the gateway preserves the signed data and the router/authorizer interprets it consistently. The more ad-hoc normalization you add, the easier it is to introduce parser differentials.

### 2.2 Parts not automatically protected by HMAC

A request may contain `User-Agent`, `Accept`, tracing headers, `Host`, cookies, or custom headers not listed in the contract. Unsigned fields **must not be used by default to decide the principal, permissions, or action**.

If the backend uses `X-Tenant-Id`, `X-HTTP-Method-Override`, `Content-Encoding`, or `Idempotency-Key` in ways that alter execution, you must consider:

- Adding them to the **signed header list and version**, or
- Enforcing them via an independent **server-side policy**, or
- **Rejecting** headers not supported by the contract.

HMAC does not automatically protect anything outside the signed input.

## 3. Defining a complete contract: SIGN-V1

This lesson uses a teaching contract named **`HMAC-REQUEST/SIGN-V1`**. This is **not a universal HMAC standard** and must not be mixed directly with the canonical format of a third-party service (such as AWS Signature V4 or HTTP Message Signatures). The contract models an order-creation endpoint.

### 3.1 SIGN-V1 design decisions

| Attribute | Finalized rule |
| --- | --- |
| Sample endpoint | `POST /v1/orders` with query; the API accepts only the actual `POST` method. |
| Request target | **Raw origin-form**: path starting with `/` and raw query in original order, preserving percent-encoding; no scheme, authority, or fragment. |
| Version / domain | Exact first line `HMAC-REQUEST/SIGN-V1`. |
| Algorithm | `HmacSHA256` in Java; display name in canonical text is `HMAC-SHA256`. |
| Audience | `orders-api/prod`, taken from provisioned client configuration and server metadata; never taken arbitrarily from a public `Host`. |
| Signed headers | Exactly 4 names: `content-type`, `x-hmac-key-id`, `x-hmac-nonce`, `x-hmac-timestamp`. |
| Name and order | Lowercase ASCII names; sorted in ascending ASCII lexicographical order. |
| Header values | Singleton, trim leading/trailing SP/HTAB **when allowed by the contract**; the demo accepts only `application/json` and deterministic ASCII formats. |
| Signed header manifest | `content-type;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp`, present in the canonical text and in a declared header that must match exactly. |
| Key ID | Single `X-HMAC-Key-Id` header; server metadata pins secret/algorithm/version/audience/principal. |
| Timestamp | `X-HMAC-Timestamp` is Unix epoch **seconds**, in canonical decimal form. |
| Nonce | `X-HMAC-Nonce` is 16 cryptographically random bytes encoded as 32 lowercase hex characters. |
| Body | Exact **raw body bytes** sent after HTTP framing, before any body transform; the demo forbids `Content-Encoding`. |
| Body size | Actual **byte** count of the body, ASCII decimal, computed from the exact signed body bytes. |
| Body digest | SHA-256(raw body bytes), **64 lowercase hex characters**. |
| Canonical encoding | UTF-8; lines joined with **LF (`0x0A`)**; **no** trailing LF; no spaces around `:`. |
| Signature text | HMAC-SHA256 full 32-byte tag → **standard Base64 with padding**, 44 characters; placed in `X-HMAC-Signature`. |

**Additional constraint:** the sample endpoint rejects `X-Tenant-Id`, `X-HTTP-Method-Override`, `X-HMAC-Algorithm`, `Content-Encoding`, or a business-affecting `Idempotency-Key` that is unsigned. If the API needs those fields, **bump the version** or design an equivalent control and update the golden vectors.

Choosing a **raw target** means any query variant with different ordering or escaping produces different canonical bytes. This requires ingress to have a strict enough URL parser and prevents different resource interpretations between the verifier and the backend.

### 3.2 Canonical layout: exactly 12 lines

Exact format:

```text
1. HMAC-REQUEST/SIGN-V1
2. HMAC-SHA256
3. <UPPERCASE_METHOD>
4. <RAW_ORIGIN_FORM_PATH_AND_QUERY>
5. audience:<SERVER_CONFIGURED_AUDIENCE>
6. content-type:<CANONICAL_CONTENT_TYPE>
7. x-hmac-key-id:<KEY_ID>
8. x-hmac-nonce:<NONCE>
9. x-hmac-timestamp:<EPOCH_SECONDS>
10. signed-headers:content-type;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
11. body-size:<ACTUAL_BYTE_COUNT>
12. body-sha256:<LOWERCASE_SHA256_HEX>
```

The numbers `1.`–`12.` in the code block are **for explanatory indexing only** and are **not** present in the actual canonical bytes. The `<...>` tokens are placeholders and must not remain when signing.

Why include the `signed-headers:...` line when each header value is already listed? The manifest binds the **set of names and their order** into the HMAC bytes, helping control header omissions or additions across versions. For SIGN-V1, the server enforces a **fixed** manifest and accepts only that exact manifest. The `X-HMAC-Signed-Headers` header sent by the client is a **declaration for server cross-checking**, **not** a mechanism allowing the client to choose an arbitrary header set.

### 3.3 Invariants that must hold

- `method` in the canonical request must be the **HTTP method actually sent**; middleware must not alter the action after the verification point.
- `rawTarget` in the canonical request must be the **exact target received by the verifier** or a trusted original representation preserved across the gateway.
- `body-size` and `body-sha256` must derive from the **same body bytes** that were sent and read by the server.
- `x-hmac-key-id` points to the record holding the corresponding secret and does not allow the client to arbitrarily pick an algorithm or version.
- `x-hmac-timestamp` and `x-hmac-nonce` must be inside the HMAC bytes so they cannot be altered to bypass replay policy.
- `audience` must match the **actual service receiving the request**; a request with the same secret must not be usable against another API unless policy allows it.

## 4. Step-by-step example: creating a canonical request for an order

Suppose the client intends to send:

```http
POST /v1/orders?mode=fast&ref=a%2Fb HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: partner-17:v1
X-HMAC-Nonce: 39e219abdf954bf0bfeadfc14986ba02
X-HMAC-Timestamp: 1795838400
X-HMAC-Signed-Headers: content-type;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
X-HMAC-Signature: <base64-signature>

{"orderId":"o-7","amountMinor":125000}
```

Note: This illustrative example **does not contain a precomputed HMAC tag**. The timestamp will need to be replaced with the current epoch seconds in a real run, and the nonce must be freshly generated. The body is defined as the **exact** UTF-8 bytes of:

```json
{"orderId":"o-7","amountMinor":125000}
```

Do not automatically include a trailing newline in the body. Code blocks are for display only; do not treat an editor's trailing newline as a request byte if the actual body does not have one.

### Step 1 — Prepare body bytes once

```java
import java.nio.charset.StandardCharsets;

byte[] bodyBytes =
        "{\"orderId\":\"o-7\",\"amountMinor\":125000}"
            .getBytes(StandardCharsets.UTF_8);
```

If using a JSON serializer, serialize **before** computing the digest, then use the **exact resulting `byte[]`** to send. Never build the canonical request from a JSON object and let `HttpClient` serialize it **a second time**.

### Step 2 — Lock the raw request target

```text
/v1/orders?mode=fast&ref=a%2Fb
```

Do not automatically:

- Convert `a%2Fb` into `a/b`;
- Re-sort the query into `ref=a%2Fb&mode=fast`;
- Change `%2F` to `%2f`;
- Replace `+` with a space or `%20`;
- Use a decoded path from a router instead of the raw target sent by the client.

Those transformations may have a purpose in **a different canonical version**, but they do not belong to SIGN-V1.

### Step 3 — Lock signed header values

Lines to sign in ASCII order of **header names**:

```text
content-type:application/json
x-hmac-key-id:partner-17:v1
x-hmac-nonce:39e219abdf954bf0bfeadfc14986ba02
x-hmac-timestamp:1795838400
```

Header order on the wire does not affect signing because the canonicalizer enforces a fixed order. Conversely, header **values** are security-critical: changing a single character in the nonce or timestamp changes the canonical bytes.

### Step 4 — Compute size and digest on raw body bytes

```text
bodySize    = bodyBytes.length              // in BYTES, not characters
bodyHashHex = lowercaseHex(SHA256(bodyBytes))
```

The contract signs the **hash** rather than embedding the raw body text directly into the canonical request. This is especially useful for binary or large bodies.

Independent check digest of the ASCII string `abc`:

```text
SHA256(ASCII("abc")) =
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

The digest of the **JSON body** in the request must be computed in code; do not use the `abc` digest or a placeholder as the body digest.

### Step 5 — Assemble canonical text without line numbers

For the sample request, the actual canonical request has the structure:

```text
HMAC-REQUEST/SIGN-V1
HMAC-SHA256
POST
/v1/orders?mode=fast&ref=a%2Fb
audience:orders-api/prod
content-type:application/json
x-hmac-key-id:partner-17:v1
x-hmac-nonce:39e219abdf954bf0bfeadfc14986ba02
x-hmac-timestamp:1795838400
signed-headers:content-type;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
body-size:<decimal-length-of-actual-json-bytes>
body-sha256:<lowercase-hex-sha256-of-actual-json-bytes>
```

This is a **template**: the `body-size` and `body-sha256` lines still contain placeholders and are not the final canonical bytes. Before signing, the client must replace them with the result of `bodyBytes.length` and the SHA-256 of the **exact `byte[]` created**.

### Step 6 — Encode accurately and compute the MAC

```text
canonicalText  = String.join("\n", twelveLines)  // no trailing newline
canonicalBytes = UTF8(canonicalText)
macBytes       = HMAC_SHA256(secretBytes, canonicalBytes)
signatureText  = Base64StandardPadded(macBytes)
```

`canonicalBytes` must be the UTF-8 bytes of the canonical text. The signature header carries `signatureText`, and the server decodes it back to 32 bytes to compare the MAC. **Do not include `X-HMAC-Signature` in the canonical request itself**, as that would create a circular dependency.

## 5. Preparing the client request: "freeze before signing"

A common mistake is building the canonical request from unfrozen variables:

```text
Correct:
  serialize body once
  -> freeze raw target, header values, timestamp, nonce
  -> compute body digest and canonicalBytes
  -> HMAC + Base64
  -> send the EXACT signed snapshot

Wrong:
  sign from JSON object / query map
  -> SDK re-serializes and re-encodes when sending
  -> actual body/URI/headers differ from signed data
```

### 5.1 Immutable snapshot

The client should have a `PreparedRequest`/`SignedRequest` object holding a **cloned `byte[]` body**, raw request target, signed header values, canonical bytes, and signature. Each retry needs to regenerate **timestamp/nonce** according to policy rather than mutating a header right before `send()`.

Things that **must be frozen before HMAC**:

| Field | Data source | Common mistake |
| --- | --- | --- |
| Method | HTTP method to be sent | SDK or middleware turns POST into GET; method override. |
| Raw target | Percent-encoded path/query per contract | Router/URI builder changes escaping or sorts query. |
| Body | Byte array/snapshot sent by BodyPublisher | JSON serializer runs again, changing whitespace/charset. |
| Content-Type | Actual header value sent | Automatically appending `charset=utf-8` after signing. |
| Key ID | Provisioned client key profile | Using the secret of a different key than the ID in the header. |
| Timestamp | Epoch seconds captured at signing time | Confusing milliseconds, wrong UTC offset, or request queued too long. |
| Nonce | Per-request random bytes | Reusing on retry or sharing a nonce across threads. |
| Audience | Target service / key metadata configuration | Sending a request to another environment while still using a prod signature. |
| Canonical version | Fixed value per key/protocol | Client changes version without updating canonical rules. |

### 5.2 Retries must be designed upfront

If a request fails on the network **after the server has processed it**, the client does not know whether the server executed the side effect. An **identical** retry with the same timestamp/nonce may be rejected by the nonce store (which is correct for anti-replay). A **re-signed** retry with a new nonce/timestamp may pass authentication, but risks creating a duplicate payment or order.

Therefore:

1. Every attempt is signed with a **valid timestamp/nonce**.
2. For operations with side effects, use a stable **idempotency key** for the same business intent, bound to the principal, operation, and body.
3. If `Idempotency-Key` affects the outcome, **it must be signed in the canonical version** or bound by an equivalently designed server-side mechanism. Sample SIGN-V1 **does not support** a client-supplied idempotency header, so production must upgrade the contract before using it.
4. Do not turn a nonce into an idempotency key; the two mechanisms serve different goals.

## 6. Method and URI: choosing the exact bytes at the signing point

### 6.1 Method: sign the actual action

HTTP methods are case-sensitive at the token level; in this sample only uppercase `POST` is accepted. Do not treat `post` and `POST` as equivalent unless specified by the protocol. If an API allows `X-HTTP-Method-Override`, it must clarify which method is routed and sign/bind it. SIGN-V1 **rejects** overrides to avoid signing POST while executing DELETE.

### 6.2 Raw origin-form differs from full URL and decoded path

Example:

```text
Full URL:
https://api.example.test/v1/orders?mode=fast&ref=a%2Fb

Raw origin-form request target:
 /v1/orders?mode=fast&ref=a%2Fb

Decoded query value (not used as SIGN-V1 canonical target):
 ref = "a/b"
```

Sign the raw target **without** `https://api.example.test`, unless the protocol has a separate line signing scheme/authority. Audience already binds the destination via server-side metadata. Fragments `#...` are not sent in normal HTTP request targets and must not be included in the signed bytes.

In Java, `URI.getRawPath()`/`getRawQuery()` differ from `getPath()`/`getQuery()`: the former preserves percent-encoding; the latter may decode it. However, `URI` only parses a string **already received by the application**; it does not recover the raw request target if a proxy or framework rewrote it beforehand.

### 6.3 Query strings are not a harmless Map

| Raw query | Difference to protect |
| --- | --- |
| `x=1&y=2` | This order differs from `y=2&x=1` under raw signing. |
| `tag=one&tag=two` | Duplicate key; parsers may use first-wins, last-wins, or multimap. |
| `name=a+b` | `+` in a URI query is not automatically a space as in form decoding. |
| `name=a%20b` | Raw bytes differ from `name=a+b`. |
| `ref=a%2Fb` | Raw `%2F` differs from a literal `/`. |
| `x` and `x=` | Absence of `=` differs from an explicit empty value. |
| `/orders` and `/orders?` | Absent query differs from an empty query when signing the raw target. |

If the verifier layer uses one query parsing style while the business layer or authorizer extracts the tenant using another, HMAC may still succeed while a different resource is executed. A defensive option is to **reject duplicate security-sensitive query keys**, dangerous dot segments or encoded slashes per endpoint policy, double decoding, and ambiguous URIs. If the API must support them, define the behavior precisely and test across the gateway, router, and authorization layer.

### 6.4 Proxy/gateway testing is mandatory

An API gateway can:

- Merge or reorder query parameters;
- Decode `%2F` into a slash in the path;
- Replace an HTTP/2 `:path` with a normalized HTTP/1.1 request target;
- Rewrite an `/api` path prefix before the backend;
- Generate `X-Original-URI` or `X-Forwarded-Host` headers that can be spoofed if not stripped or overwritten.

**Pick a clear verification point.** If verifying before rewrites at the gateway, the gateway must pass the authenticated identity and resource context to the backend over a trusted channel, and the backend must still check permissions on the **actual resource**. If verifying at the backend, the gateway must preserve the raw target/signed data or pass the original data over a protected channel. Never treat an Internet-supplied `X-Original-URI` header as a trusted source.

## 7. Signed headers: binding names, values, and the manifest

SIGN-V1 locks four mandatory signed headers:

```text
content-type
x-hmac-key-id
x-hmac-nonce
x-hmac-timestamp
```

### 7.1 Canonicalizing names

- HTTP header names are **ASCII case-insensitive**; the canonicalizer uses lowercase.
- Sort names in **ascending ASCII order**, not by order of appearance.
- Use a single representation when joining: `name:value`, **with no space** after the colon `:`.
- The manifest joins names with `;` exactly, with no extra spaces or trailing delimiter.
- Reject duplicate security headers, even with different casing: two `X-HMAC-Timestamp` headers must never let client or server pick "the first" or "the last."

### 7.2 Canonicalizing values field by field

This lesson uses the rule **trim leading and trailing ASCII OWS (SP/HTAB)** and validates fixed field formats. Do not blindly lowercase header values: `Idempotency-Key: AbC` and `abc` may be two different tokens.

| Header | Sample format | Reason |
| --- | --- | --- |
| `Content-Type` | Exactly `application/json` after OWS trim | Consistent interpretation of the raw JSON body. |
| `X-HMAC-Key-Id` | Non-empty ASCII key ID, e.g., `partner-17:v1` | Look up server-side secret/algorithm/version metadata. |
| `X-HMAC-Nonce` | 32 lowercase hex characters | Fresh and signed nonce; blocks nonce tampering. |
| `X-HMAC-Timestamp` | Canonical decimal epoch seconds string | Timestamp cannot be altered while preserving the MAC. |
| `X-HMAC-Signed-Headers` | Fixed manifest string | Cross-checked against server contract, not an arbitrary client header list. |
| `X-HMAC-Signature` | 44-character standard Base64 | Final HMAC value, **not signed itself**. |

Do not automatically collapse internal whitespace inside values, re-parse header lists by commas, or accept obs-fold/CRLF. You need an HTTP adapter capable of detecting **header occurrences**, not just a `Map<String,String>` that has already dropped duplicates.

### 7.3 Why not sign Host or Content-Length by default?

`Host` / HTTP/2 `:authority` can be modified by a gateway; SIGN-V1 uses metadata-backed **audience** instead of signing a free-form authority. If real host/port protection is needed, define a dedicated authority canonicalization contract.

`Content-Length` and `Transfer-Encoding` relate to framing; proxies can switch between content-length, HTTP/1.1 chunked, and HTTP/2 DATA frames. The contract signs a **self-computed `body-size`** and the raw application body hash instead of framing bytes, though HTTP ingress must still reject conflicting framing, request smuggling, or incomplete bodies.

## 8. Raw body, body digest, and the body-size line

### 8.1 Do not use character count instead of byte count

With a Vietnamese UTF-8 body:

```java
byte[] bytes = "{\"message\":\"Xin chào\"}"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);
int byteCount = bytes.length; // byte count, can be > String char length
```

The HMAC contract needs the **actual bytes sent**. `String.length()` counts Java UTF-16 code units, not UTF-8 bytes. Similarly, `Content-Length` is a framing value managed by the HTTP layer; the client signer should take `bodyBytes.length` from the snapshot, and the server should count the actual received bytes.

### 8.2 Hash raw bytes once, do not re-serialize

```text
Client:
  JSON serializer -> bodyBytes
  bodySha256      = SHA256(bodyBytes)
  sendBody        = SAME bodyBytes

Server:
  rawBodyBytes    = bytes after HTTP framing, before transforms
  bodySha256      = SHA256(rawBodyBytes)
  canonical       = independently reconstructed
```

If the body is empty (zero bytes), the SHA-256 hex must be:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

The digest **must not be omitted** just because an endpoint uses an empty body. Whether an absent/zero-length body is allowed is an endpoint rule and cannot be inferred from the hash alone.

### 8.3 Streaming must compute the digest and preserve exact bytes

For large files, `MessageDigest.update(chunk)` can compute SHA-256 incrementally without loading the entire body into RAM. However, if the **signature is placed in a header** and depends on the **full-body** hash, the client must know the complete digest **before sending the headers**. Usually you need to:

- Read the data source once to hash it, then reopen the **exact same snapshot** to send;
- Or spool the source into a secure area, hash concurrently, and then send from the frozen spool;
- Or use a **different signed streaming/chunk protocol** that explicitly specifies ordering, chaining, and per-chunk auth.

Do not assume you can stream a non-rewindable `InputStream`, sending the body while computing a signature at the end to place **in a leading request header**. If the body changes between the hash pass and the send pass, the MAC no longer protects the transmitted bytes.

On the server side, you can hash as the body arrives, **spool in isolation**, and verify the full-request HMAC after EOF. Never let a controller trigger side effects or expose objects from unverified data. Enforce quotas, timeouts, backpressure, cleanup, and TOCTOU protections so downstream consumes the **exact hashed bytes**.

### 8.4 Content-Encoding and multipart

SIGN-V1 **forbids the Content-Encoding header** to avoid scenarios where the client signs gzip bytes while the server hashes decompressed content, or vice versa. HTTP/1.1 chunk framing and HTTP/2 DATA frames are not the application body bytes being hashed.

When signing raw `multipart/form-data` bytes, the boundary, line endings, and per-part headers are all part of the body bytes. The same file with a different boundary yields a different digest. A new version is needed if you want to sign per-part semantics rather than raw bytes.

## 9. Java 17+: a self-contained signer for SIGN-V1

This section uses Java 17/JCA to:

1. Accept a `POST` request snapshot with a raw origin-form target and UTF-8 body.
2. Validate the formats of key ID, timestamp, nonce, and raw target.
3. Compute SHA-256(body), assemble the **12 canonical lines**, and encode as UTF-8.
4. Compute HMAC-SHA256 using the configured secret.
5. Return the **same `byte[]` body** and headers for the HTTP client to send.

This code is a **client signer only**. It does **not** replace a server verifier, nonce store, or authorization. In production, key configuration should come from a secret manager or equivalent secure mechanism.

### 9.1 The `SigningRequestV1` class

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SigningRequestV1 {
    public static final String AUDIENCE = "orders-api/prod";
    public static final String MANIFEST =
            "content-type;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp";

    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    private SigningRequestV1() {}

    // Defensive copy ensures the byte[] snapshot cannot be mutated by the caller
    // after the HMAC has been computed.
    public record SignedRequest(
            String method,
            String rawTarget,
            byte[] bodyBytes,
            byte[] canonicalBytes,
            Map<String, String> headers) {

        public SignedRequest {
            bodyBytes = bodyBytes.clone();
            canonicalBytes = canonicalBytes.clone();
            headers = Map.copyOf(headers);
        }

        @Override
        public byte[] bodyBytes() {
            return bodyBytes.clone();
        }

        @Override
        public byte[] canonicalBytes() {
            return canonicalBytes.clone();
        }
    }

    public static String freshNonce() {
        byte[] bytes = new byte[16];
        SECURE_RANDOM.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes); // 32 lowercase hex
    }

    public static String timestampNow(Clock clock) {
        Objects.requireNonNull(clock, "clock");
        return Long.toString(clock.instant().getEpochSecond());
    }

    private static void validateTarget(String target) {
        if (target == null || target.length() > 4096
                || !target.startsWith("/") || target.startsWith("//")
                || target.chars().anyMatch(c ->
                        c < 0x21 || c > 0x7e || c == '#'
                        || c == '\\')) {
            throw new IllegalArgumentException("Invalid raw request target");
        }

        // URI is used only to validate syntax and preserve raw target;
        // do not use getPath() or normalize() for signing.
        URI parsed = URI.create(target);
        if (parsed.isAbsolute() || parsed.isOpaque()
                || parsed.getRawAuthority() != null
                || parsed.getRawFragment() != null
                || parsed.getRawPath() == null) {
            throw new IllegalArgumentException("Not origin-form target");
        }

        String reconstructed = parsed.getRawPath()
                + (parsed.getRawQuery() == null
                    ? "" : "?" + parsed.getRawQuery());

        if (!target.equals(reconstructed)) {
            throw new IllegalArgumentException("Target changed by parser");
        }
    }

    public static SignedRequest sign(
            String rawTarget,
            byte[] originalBody,
            String keyId,
            byte[] secretBytes,
            String epochSeconds,
            String nonce) {

        Objects.requireNonNull(originalBody, "body");
        Objects.requireNonNull(secretBytes, "secretBytes");
        validateTarget(rawTarget);

        if (keyId == null
                || !keyId.matches("[A-Za-z0-9._:-]{1,100}")
                || epochSeconds == null
                || !epochSeconds.matches("(0|[1-9][0-9]{0,11})")
                || nonce == null
                || !nonce.matches("[0-9a-f]{32}")
                || secretBytes.length < 32) {
            throw new IllegalArgumentException("Invalid signing inputs");
        }

        // Client is provisioned a secret >= 32 bytes per SIGN-V1 policy.
        // In production, retrieve and hold the secret from secure configuration.
        byte[] body = originalBody.clone();

        final String bodyDigest;
        try {
            bodyDigest = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(body));
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }

        String canonicalText = String.join("\n",
                "HMAC-REQUEST/SIGN-V1",
                "HMAC-SHA256",
                "POST",
                rawTarget,
                "audience:" + AUDIENCE,
                "content-type:application/json",
                "x-hmac-key-id:" + keyId,
                "x-hmac-nonce:" + nonce,
                "x-hmac-timestamp:" + epochSeconds,
                "signed-headers:" + MANIFEST,
                "body-size:" + body.length,
                "body-sha256:" + bodyDigest);

        byte[] canonical = canonicalText.getBytes(StandardCharsets.UTF_8);

        final byte[] macBytes;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
            macBytes = mac.doFinal(canonical);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC signing failed", ex);
        }

        String signature = Base64.getEncoder().encodeToString(macBytes);

        Map<String, String> headers = Map.of(
                "Content-Type", "application/json",
                "X-HMAC-Key-Id", keyId,
                "X-HMAC-Nonce", nonce,
                "X-HMAC-Timestamp", epochSeconds,
                "X-HMAC-Signed-Headers", MANIFEST,
                "X-HMAC-Signature", signature);

        return new SignedRequest(
                "POST", rawTarget, body, canonical, headers);
    }
}
```

**Important points in the code:**

- `SecureRandom` generates each nonce; do not use `Random`, clocks, or predictable counters instead of a cryptographic randomness source.
- `timestampNow(clock)` uses **epoch seconds**. Every production verifier must check server time and never assume the client has a perfect clock.
- `URI.create` validates syntax and reconstructs the raw path/query of the received input; it does **not** prove the proxy will forward that exact target or that the router/authorizer understands the same resource. Separate parser/security policies are needed for duplicate queries, encoded slashes, dot segments, and route semantics.
- The `body-size` line uses `body.length`, not the JSON string length or a self-declared `Content-Length` value.
- `String.join("\n",...)` appends no trailing LF, guaranteeing **12 lines**.
- `SecretKeySpec` is initialized from configured secret bytes. The `>= 32 bytes` policy here is a **key-provisioning requirement of the example**, not a mandatory rule for all HMAC vectors (RFC test vectors can use shorter keys).
- `Map.of` does not guarantee iteration order, **which is fine** because HTTP header order on the wire is not used to build the canonical request. All names/values are controlled, with one occurrence per field. A real HTTP adapter must still avoid adding duplicates.
- `SignedRequest` clones byte arrays on storage and retrieval to prevent callers from mutating the body or canonical bytes after signing.
- The Base64 output is the transport string; **do not** use `new String(macBytes, UTF_8)` instead of Base64.

**Limitations:** the sample has no secret lifecycle/zeroization management, memory hardening, rate limiting, nonce store, key status, or HTTP ingress logic. For a production client, keys should have pinned `algorithm, canonicalVersion, audience` metadata, and neither secrets nor full signatures should be logged.

### 9.2 Using signer output with Java `HttpClient`

Example of a caller with securely provisioned `secretBytes` and `keyId`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Clock;

byte[] body = "{\"orderId\":\"o-7\",\"amountMinor\":125000}"
        .getBytes(StandardCharsets.UTF_8);

SigningRequestV1.SignedRequest signed =
        SigningRequestV1.sign(
                "/v1/orders?mode=fast&ref=a%2Fb",
                body,
                "partner-17:v1",
                secretBytes, // secure config, DO NOT hardcode
                SigningRequestV1.timestampNow(Clock.systemUTC()),
                SigningRequestV1.freshNonce());

URI endpoint =
        URI.create("https://api.example.test" + signed.rawTarget());

HttpRequest.Builder builder = HttpRequest.newBuilder(endpoint)
        .POST(HttpRequest.BodyPublishers.ofByteArray(signed.bodyBytes()));

signed.headers().forEach(builder::header);
HttpRequest httpRequest = builder.build();

HttpClient client = HttpClient.newHttpClient();
HttpResponse<String> response = client.send(
        httpRequest, HttpResponse.BodyHandlers.ofString());
System.out.println(response.statusCode());
```

**Java 17 note:** `HttpClient` does not yet implement `AutoCloseable` for direct `try-with-resources` usage. In real applications, create/reuse an `HttpClient` across the application lifecycle and handle `InterruptedException`/`IOException`, timeouts, and redirects/retries per policy. If a redirect changes the method, host, path, or body, sign a **new** request for the allowed destination; do not reuse the original signature.

**Mandatory integration check:** Java `HttpClient`, API gateways, or load balancers may represent URLs, headers, or framing differently from the source snapshot. Confirm that the raw target, body bytes, and signed values actually arriving at the verification point **match the byte contract**, especially for URIs with percent-encoding, duplicate queries, and HTTP/2 translation.

## 10. Inspecting and self-checking canonical bytes before signing

In a **test** environment (containing no production secrets), you can inspect the canonical text and UTF-8 bytes:

```java
String canonicalText = new String(
        signed.canonicalBytes(), StandardCharsets.UTF_8);

String[] lines = canonicalText.split("\n", -1);
if (lines.length != 12) {
    throw new AssertionError("Expected exactly 12 canonical lines");
}
if (!"HMAC-REQUEST/SIGN-V1".equals(lines[0])) {
    throw new AssertionError("Wrong canonical version");
}
if (!"HMAC-SHA256".equals(lines[1])) {
    throw new AssertionError("Wrong algorithm label");
}
if (!"POST".equals(lines[2])) {
    throw new AssertionError("Method mismatch");
}
if (!"/v1/orders?mode=fast&ref=a%2Fb".equals(lines[3])) {
    throw new AssertionError("Raw request target changed");
}
if (!lines[9].equals(
        "signed-headers:" + SigningRequestV1.MANIFEST)) {
    throw new AssertionError("Manifest changed");
}
if (!lines[10].equals("body-size:" + signed.bodyBytes().length)) {
    throw new AssertionError("Byte count mismatch");
}
if (!lines[11].matches("body-sha256:[0-9a-f]{64}")) {
    throw new AssertionError("Digest format mismatch");
}
if (canonicalText.endsWith("\n") || canonicalText.contains("\r")) {
    throw new AssertionError("Unexpected canonical newline format");
}
```

### 10.1 Inspecting hex to spot invisible byte bugs

Sometimes two strings look identical yet differ in bytes:

```text
LF newline:      0A
CRLF newline:    0D 0A
ASCII space:     20
Horizontal tab:  09
Colon:           3A
Percent sign:    25
Slash:           2F
```

In test fixtures, you can print the hex **of canonical bytes using a dummy secret** to catch CRLF, a UTF-8 BOM, trailing spaces, or a missing `?`. Never log the entire production canonical request if it contains personal data, access tokens, or sensitive metadata; log only the request ID, error category, and permitted information.

### 10.2 Why golden vectors must be independent

A test where "the client calls the signer and the server calls the exact same signer" can suffer from the same bug on both sides, allowing round-trips to pass. A good golden vector must publish:

- **Exact** method, raw request target, and raw body bytes;
- Signed headers and canonical header values;
- Timestamp, nonce, key ID, audience, and canonical version;
- **Specific canonical lines**, UTF-8 bytes, and LF separators;
- Body byte count and SHA-256 hex;
- **Test-only** secret, HMAC algorithm, expected **raw MAC bytes**, and Base64 signature;
- Every **rejected** case caused by duplicate/header/query ambiguity.

Tests should include a Java implementation and at least one independent implementation such as Go, Node, or Python, especially for raw URI/query handling and header normalization.

## 11. How does the server re-verify?

The topic of this lesson is **client-side canonical request creation**, yet we must understand the server model to avoid producing a signature that is "valid on the client but unverifiable."

```mermaid
flowchart TD
    A[Receive request] --> B[Validate HTTP framing, size, duplicate headers]
    B --> C[Look up key ID and server metadata]
    C --> D[Select SIGN-V1 from key policy]
    D --> E[Reconstruct canonical from method/raw target/headers/body]
    E --> F[Decode Base64 signature, verify 32 bytes]
    F --> G[Compute expected HMAC-SHA256 tag]
    G --> H{Compare MAC bytes?}
    H -- No --> X[Reject]
    H -- Yes --> I[Clock, timestamp, key validity]
    I --> J{Atomic nonce reserve succeeded?}
    J -- No --> X
    J -- Yes --> K[Create principal]
    K --> L{Authorization for resource?}
    L -- No --> Y[403/404 per policy]
    L -- Yes --> M[Business idempotency, execute]
```

A verifier needs to:

1. **Bound and parse** the request at the trust boundary; do not let duplicate headers or ambiguous URIs slip through.
2. Use `keyId` to look up the **server-side record**, obtaining the secret, `HmacSHA256` algorithm, `SIGN-V1` canonical version, audience, key status, and principal.
3. **Compare the client-declared manifest against the server-mandated manifest.** Clients must not drop signed headers to sign a shorter canonical request.
4. Extract raw method/target/body and signed headers from the **actual request**, build all 12 lines, and encode as UTF-8/LF.
5. Strictly decode `X-HMAC-Signature` into exactly **32 MAC bytes**, verifying standard Base64 with padding.
6. Compute the expected MAC with the secret for that key ID and compare using a timing-leak-mitigating primitive such as `MessageDigest.isEqual(expected, received)`.
7. Check the timestamp against a trusted clock, verify current key status, and reserve the nonce atomically.
8. Only after authentication succeeds, establish the principal and enforce **authorization** against the actual action/tenant/resource.

### 11.1 Never accept a client-sent canonical string instead of server work

An API may require the client to send additional headers containing the canonical version or signed header list, but those are **inputs to be verified**, not a guarantee that the actual request was properly signed. If the server only checks:

```text
HMAC(secret, clientProvidedCanonicalString)
```

and then executes an HTTP method, URI, or body outside that string without cross-checking, an attacker can submit a different actual request alongside a canonical string with a valid MAC. The server must build the canonical string itself or strictly verify correspondence between the signed string and the **request to be executed**. The most provable approach is for the server to reconstruct it from validated actual data.

### 11.2 A valid HMAC does not automatically prevent replay

A signed request with a valid MAC can be replayed verbatim within the time window. The **signed** timestamp bounds staleness; the **signed** nonce enables duplicate detection. The server needs:

```redis
SET hmac:nonce:partner-17:v1:39e219abdf954bf0bfeadfc14986ba02 1 NX EX 630
```

`NX` reserves the nonce only once; `EX` sets an atomic TTL. With a symmetric ±300-second timestamp window, a timestamp at the future edge can remain valid for up to **600 seconds** from its earliest acceptance; a 630-second TTL is only an illustrative buffer example and must be tuned for clock skew and latency. If the nonce store is unavailable, **fail closed**. Do not perform separate `GET` then `SET` calls because of race conditions across multiple replicas.

### 11.3 Authentication is not authorization

A client holding `partner-17`'s secret can easily **sign a new request** targeting `/v1/tenants/t-99/orders`. If the principal is only authorized for `tenant=t-42`, HMAC may pass and the nonce may be fresh, yet **authorization must deny it**. The backend must verify the exact tenant/resource used by the controller or database, never treating a client-signed path or header as proof of permission.

## 12. Key rotation, versioning, and audience separation

Each client-side signing profile should include **key ID + secret + canonical format version + HMAC algorithm + audience**. Never let the client choose the algorithm from an arbitrary header:

```text
Profile A
  keyId             = partner-17:v1
  secretRef         = managed-secret:v1
  canonicalVersion  = SIGN-V1
  algorithm         = HmacSHA256
  audience          = orders-api/prod
  status            = ACTIVE

Profile B (during rotation)
  keyId             = partner-17:v2
  secretRef         = managed-secret:v2
  canonicalVersion  = SIGN-V1
  algorithm         = HmacSHA256
  audience          = orders-api/prod
  status            = ACTIVE
```

**Rotating the secret alone** does not necessarily require changing the canonical format. The client can keep SIGN-V1 and HMAC-SHA256, changing only the key ID and secret per the profile. The server can allow verify-only access for the old key during a migration window and then revoke it.

Conversely, if you want to:

- Replace raw query with sorted/percent-normalized query;
- Add `Idempotency-Key` or `X-Target-Account` to signed headers;
- Mandate signing host/authority or bind the environment differently;
- Change the body digest to SHA-512;
- Change the charset, newline, line order, or delimiters;

then you must publish a **new canonical format version**, exact documentation, golden vectors, and server policy. Do not try to make old clients pass by trying `SIGN-V1` and then attempting every normalization style until the MAC matches.

**Anti-downgrade:** The server binds each key ID to an allowed canonical version and algorithm. A key migrated to a new version must not be allowed to fall back to an older version via a self-declared header. Once a key is revoked, an "old but in-window" timestamp does not restore its verification validity.

### 12.1 Audience and cross-service replay

If `orders-api/prod` and `billing-api/prod` share a secret and canonical bytes do not distinguish the target, a signed request could be replayed to the other service if methods/paths overlap and policy is loose. A line `audience:orders-api/prod` from server/client metadata provides domain separation; even better, **isolate secrets per service and environment**.

Do not simply use a self-declared `Host`/`X-Forwarded-Host` as a trusted audience, because gateways can rewrite it and clients can spoof it. Audience should be enforced at the trust boundary and cross-checked against key metadata.

## 13. Common mistakes when creating a canonical request

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `bodyString.length()` as size | UTF-8 Unicode has more bytes, causing signature mismatch or wrong semantics. | Use `bodyBytes.length` from the sent snapshot. |
| Hashing JSON first then letting SDK re-serialize | Whitespace/order/escaping changes break the body digest. | Serialize once; sign and send the exact same bytes. |
| Using decoded `URI.getPath()` | `%2F` turns into a slash; raw target mismatch. | Use and validate raw origin-form target. |
| Sorting query unconditionally | Raw query changed outside SIGN-V1. | Preserve raw bytes/order or publish a canonical-query version. |
| Using `URLDecoder` for query path/signing | `+` becomes space per form encoding. | Parse URI per context/contract; never apply implicit form decoding. |
| Reading header names from an unsorted `HashMap` | Unstable canonical ordering. | Lowercase names, fixed manifest, ASCII sort order. |
| Signing only the name manifest without values | Header values can change without altering the MAC. | Include full canonical header lines in HMAC. |
| Letting client pick a subset of signed headers | Drops protection on critical fields and re-signs. | Server pins the manifest policy per key/version. |
| Lowercasing all header values | Token/idempotency or body semantics may change. | Canonicalize values per field contract. |
| Using `new String(macBytes, UTF_8)` | Arbitrary bytes get corrupted when interpreted as text. | Encode full tag with Base64 per contract. |
| Signing with v1 secret while sending v2 key ID | Verifier uses a different key → MAC mismatch. | Signing profile pairs key ID with secret/version/algorithm. |
| Using epoch milliseconds instead of seconds | Timestamp falls outside the window. | Document units explicitly, validate regex/range, and test boundaries. |
| Reusing nonce across retries | Replay detection rejects the repeated request. | Fresh nonce per attempt; separate business idempotency. |
| Trusting `X-Original-URI` from the Internet | Attacker can supply a URI different from the routed request. | Strip/overwrite at the gateway; use trusted ingress data. |
| Treating valid HMAC as authorization | Valid client can sign requests targeting resources outside its grant. | Authorize by principal, action, and actual resource. |
| One-pass body streaming with signature header before digest | Full body hash is unknown when sending headers; easy to send mismatched signature. | Pre-hash/replay snapshot, spool, or use a chunk-signing protocol. |

## 14. Test matrix for canonical request creation

Use **test secrets**, `Clock.fixed` when testing timestamps, stable body snapshots, and URL/header fixtures with exact preserved raw bytes. Test **canonical bytes before HMAC**, followed by end-to-end integration across client → proxy/gateway → verifier → nonce store → authorization.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| S01 | `POST /v1/orders?mode=fast&ref=a%2Fb`, headers/body valid per SIGN-V1. | Exactly 12 lines; UTF-8/LF, no trailing LF. |
| S02 | HTTP headers arrive in different order or uppercase names. | Canonical header lines retain exact order and lowercase names. |
| S03 | `X-HMAC-Nonce` altered by one character after signing. | MAC verification fails. |
| S04 | `X-HMAC-Timestamp` altered by one second after signing. | MAC verification fails. |
| S05 | Header manifest omits `x-hmac-nonce`. | Rejected per server policy; subset not accepted. |
| S06 | Two `X-HMAC-Timestamp` headers with different casing in request. | Duplicate rejected; no first/last-wins. |
| S07 | Content-Type changed to `application/json; charset=utf-8` after signing. | Rejected/mismatch since SIGN-V1 allows only the exact value. |
| S08 | Semantically identical JSON body with different whitespace. | SHA-256(raw body) differs → MAC differs. |
| S09 | Body contains UTF-8 Vietnamese text, emoji, or `0x00`. | Byte count and digest computed by bytes, not String length. |
| S10 | Empty body. | 0-byte SHA-256 digest matches vector; checked against endpoint policy. |
| S11 | Single body byte modified after signing. | Digest differs → MAC fails; no side effects. |
| S12 | `body-size` computed in characters instead of bytes. | Golden vector catches canonical mismatch. |
| S13 | Client signs body bytes A; HTTP sender sends bytes B. | Integration fails or detects and fixes snapshot. |
| S14 | Raw target `?x=1&y=2` swapped to `?y=2&x=1`. | MAC differs under raw-target contract. |
| S15 | `%2F` changed to `/` or `%2f` in URI. | Raw bytes differ; rejected or MAC fails. |
| S16 | Query has duplicate `tenant=t-42&tenant=t-99`. | Parser/route policy rejects ambiguity; verifier and authorizer do not pick differently. |
| S17 | `name=a+b` vs `name=a%20b`. | Two distinct raw targets; no implicit form decoding. |
| S18 | HTTP/2 `:path` rewritten by gateway to HTTP/1.1. | Verify from raw target source per contract or reject mismatch. |
| S19 | Proxy alters raw body via gzip transform. | SIGN-V1 forbids Content-Encoding; reject rather than hashing both representations. |
| S20 | Body stream split into different chunk sizes. | SHA-256 of full application body stays identical for identical bytes. |
| S21 | Signature header is hex instead of Base64. | Reject format since full HMAC-SHA256 requires 44-char padded Base64. |
| S22 | Base64 signature syntactically valid but MAC differs by 1 byte. | Decoding passes, HMAC fails on byte comparison. |
| S23 | Client sends `HmacSHA1` requesting a weak algorithm. | Rejected; server key metadata enforces HmacSHA256. |
| S24 | Key ID changed while still using old secret. | MAC fails or key/version policy rejects. |
| S25 | Revoked key even though MAC computed with old secret is valid. | Authentication fails per current key status. |
| S26 | Timestamp `now−301s` with 300s max age. | Rejected outside time window despite valid HMAC. |
| S27 | Timestamp `now+31s` with 30s future allowance. | Rejected too far in the future despite valid HMAC. |
| S28 | Identical signed request re-sent within window. | Atomic nonce reserve detects replay. |
| S29 | Two replicas receive the same nonce concurrently. | At most one `SET NX EX` reserve succeeds. |
| S30 | Nonce store fails or verifier clock untrusted. | Fail-closed; no business execution. |
| S31 | Valid client signs request targeting another tenant. | Authentication may pass; authorization denies. |
| S32 | Retry with fresh timestamp/nonce and same business intent. | Business idempotency prevents duplicate side effects. |
| S33 | Key rotated v1 → v2, canonical version stays SIGN-V1. | Client uses matching secret per key ID; verifier selects only allowed keys. |
| S34 | Client with key v2 tries to request a weaker canonical version. | Downgrade rejected; no multi-version fallback. |
| S35 | Same fixture across Java/Go/Node/Python. | Identical canonical bytes, raw HMAC tag, and exact Base64. |
| S36 | Gateway receives client-supplied `X-Verified-Principal`. | Gateway strips/overwrites it; backend ignores spoofed identity. |
| S37 | Spooled body modified after hashing, before business logic. | Immutable snapshot/TOCTOU protection; never processes different bytes. |
| S38 | 100 MiB body with signature header depending on full-body SHA-256. | Client pre-hashes/spools before sending headers; no OOM. |

### 14.1 What should a golden vector assert?

A useful golden vector contains more than just the signature result:

```text
fixtureVersion     = SIGN-V1
method             = POST
rawTarget          = /v1/orders?mode=fast&ref=a%2Fb
audience           = orders-api/prod
signedHeaderNames  = content-type;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
bodyBytes          = UTF8("{\"orderId\":\"o-7\",\"amountMinor\":125000}")
bodyByteCount      = actual_length_from_bytes
bodyHashHex        = lowercase_hex_sha256_of_body
canonicalBytes     = exact_12_lines_UTF8_LF_no_final_LF
keyId              = partner-17:v1
secretBytes        = TEST_ONLY_BYTES
algorithm          = HmacSHA256
rawMacBytes        = expected_32_bytes
signatureText      = expected_padded_base64
```

Placeholders like `actual_length...` and `expected...` describe the vector structure, **not precomputed results**. When implementing a real test suite, generate and verify concrete values from an independent source, store them with the fixture, and ensure both client and server compare byte-for-byte rather than merely checking that a "round-trip seems to run."

## 15. Case study: signature valid on client but fails behind gateway

**Scenario:** A team builds a Java client to sign `POST /v1/orders?mode=fast&ref=a%2Fb`. They:

- Use `Map<String,Object>` to build the JSON body, hash it once, then pass the raw Map to the HTTP library to serialize again.
- Use `URI.getPath()` for signing, turning raw `%2F` into `/`.
- Record timestamp using `System.currentTimeMillis()` while the server expects epoch seconds.
- Send `X-HMAC-Signed-Headers: content-type;x-hmac-key-id`, omitting nonce and timestamp.
- When HMAC fails, the server tries an additional canonical version that "omits the body hash" to make verification pass.
- After verifying under that weak fallback, the backend uses an unsigned `X-Tenant-Id` to select the tenant.

**Analysis:**

1. **Body snapshot mismatch:** two Map serializations can produce different body bytes. Serialize once to `byte[]`, compute the digest from those bytes, and pass the exact bytes to `BodyPublishers.ofByteArray`.
2. **Wrong raw target:** `URI.getPath()` decoded `%2F`. SIGN-V1 signs the validated raw origin-form target; never substitute the decoded path.
3. **Wrong timestamp unit:** milliseconds differ from seconds by a factor of 1,000. The client must use epoch seconds from `Clock.instant().getEpochSecond()`; the server must validate format and time window.
4. **Truncated signed header list:** the server must pin a manifest including key ID, nonce, timestamp, and content-type; never allow the client to pick a subset.
5. **Dangerous fallback:** trying a version "without signing the body hash" allows requests with tampered bodies to be accepted. The server selects one version and algorithm from key metadata; bugs must be diagnosed by comparing golden bytes, not by downgrading policy.
6. **Authorization flaw:** a client holding a valid secret can send `X-Tenant-Id: t-99`. An unsigned header is even worse, yet **even if signed**, the backend must verify that the principal is authorized to access the actual tenant.
7. **Replay protection:** timestamp and nonce must be signed, and the server must rely on a trusted clock plus an atomic nonce store. Retrying a payment request with a new nonce still requires business idempotency.
8. **Testing:** build golden vectors for body bytes, raw target, signed headers, and the 12 canonical lines; verify the actual HTTP request at ingress and the actual resource handled by the backend, not just the `sign()` method.

### Self-check questions

1. How does a canonical request differ from a raw HTTP request and from a raw HMAC tag?
2. Why must you serialize the body before signing, and then send that exact same byte array?
3. Why does `SHA256(body)` not replace `HMAC(secret, canonicalRequest)`?
4. How many canonical lines does SIGN-V1 have, what delimiter does it use, and does it have a trailing newline?
5. How does `URI.getRawPath()` differ from `URI.getPath()` when a path contains `%2F`?
6. If a proxy reorders query parameters, does the signature remain valid under a raw-target contract?
7. Why must timestamp and nonce be included in **both signed headers and canonical bytes**?
8. Is a client-sent HMAC key ID enough to establish a principal immediately?
9. Why must the server pin the mandatory header list instead of using a client-declared subset?
10. Should an unsigned `Idempotency-Key` header be used to return the result of a previous transaction?
11. When key rotation only replaces the secret, is it always necessary to change SIGN-V1?
12. For a large body where a header signature depends on the full-body digest, how can a client handle streaming signing?
13. Why can signing `Host` across a gateway be harder than binding an audience?
14. Why does a valid HMAC not prove the client has permission to read or write the resource in the URI?
15. Which tests demonstrate that the verifier, gateway, router, and authorizer all interpret **the same request**?

**Key takeaway:** **Creating a canonical request** turns a chosen, validated HTTP snapshot into an **exact versioned byte sequence**. Freeze method, raw URI, signed headers, and body; compute `body-size` and SHA-256(raw body); assemble the 12 UTF-8/LF lines; and only then compute HMAC and Base64. On the server side, independently reconstruct the canonical request from the real request using the secret, algorithm, and version pinned to the key ID; enforce timestamp/nonce replay protection; protect data across proxies/gateways; and apply **authorization based on principal + actual resource**. A strong HMAC signature cannot fix discrepancies in how a request is interpreted.
