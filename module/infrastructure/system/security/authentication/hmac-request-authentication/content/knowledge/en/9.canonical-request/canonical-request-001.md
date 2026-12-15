# What Is a Canonical Request? Normalizing an HTTP Request for HMAC Signing

> **Chapter:** Canonical request  
> **Topic:** What a canonical request is  
> **Context:** HTTP request authentication systems using HMAC and a shared secret. The sender and verifier must produce the exact same byte representation of the method, URI, headers, and/or body under a **signing contract**. This lesson focuses on the canonical request concept, why canonicalization is needed, the rules that must be agreed upon, and how to avoid mismatches across the client, server, and proxy/gateway.

## 1. Brief Definition

A **canonical request** is a **canonical, structured, and deterministic representation** of the HTTP request components that both parties have agreed to protect with a signature.

Instead of signing an arbitrary string like `POST /orders` or the full text representation printed by an HTTP library, the client constructs a byte sequence according to explicit rules. The server **reconstructs that exact byte sequence from the request actually received at the verification boundary**, then computes the HMAC to compare against the signature sent by the client.

```text
HTTP request
    |
    v
Select protected fields
(method, authority, path, query, headers, body digest, ...)
    |
    v
Normalize according to the signing contract (canonicalization)
    |
    v
Canonical request bytes
    |
    v
String-to-sign bytes (optionally adding version / domain separator)
    |
    v
HMAC-SHA256(shared secret, string-to-sign bytes)
    |
    v
Signature tag -> encode -> transmit in HTTP
```

For example, a custom contract may specify:

```text
canonicalRequest =
    METHOD + "\n" +
    CANONICAL_AUTHORITY + "\n" +
    CANONICAL_PATH + "\n" +
    CANONICAL_QUERY + "\n" +
    CANONICAL_SIGNED_HEADERS + "\n" +
    SIGNED_HEADER_NAMES + "\n" +
    LOWERCASE_HEX_SHA256_RAW_BODY
```

**There is no single canonical request format for all HMAC systems.** The format above is illustrative only. If implementing a specific standard such as HTTP Message Signatures (RFC 9421), you must follow **that standard's own signature base and covered components rules**, rather than applying a different format and calling it compatible.

The canonical request is not the signature itself; it is the **pre-signing input**. It usually contains public request data rather than the shared secret.

## 2. Why Not Sign the "Visible" HTTP String Directly?

The same application-level HTTP request can have multiple representations on the wire:

- A header name may be `Content-Type` or `content-type`.
- Query parameters may appear in different orders: `?a=1&b=2` versus `?b=2&a=1`.
- A byte in a URI may be represented as a literal character or via percent-encoding under valid rules.
- A proxy may rewrite the host, strip a path prefix, translate HTTP/1.1 to HTTP/2, or add `X-Forwarded-*`.
- JSON may or may not have whitespace, newlines, or different property ordering.
- A header may be repeated or folded differently across frameworks.
- The request body may be transmitted using chunking or HTTP/2 frames; **framing** bytes are not the application content to be signed.

If each side calls `request.toString()` or serializes an HTTP structure in its own way for signing, even with the **same secret and HMAC-SHA256**, the HMAC can differ simply because the **signing input bytes differ**.

However, canonicalization is **not** "erasing every difference" or "sorting everything is always safe." If the verification layer treats two requests as identical while the backend executes them with two different meanings, an attacker can exploit that very normalization.

### Two Requirements for Canonicalization Design

1. **Deterministic:** the same request according to the semantics defined by the contract must produce the **exact same signing byte sequence** on both client and server.
2. **Unambiguous:** two requests with **different security or business meanings** must not accidentally collapse into the same signing byte sequence. Ambiguous fields should be rejected, or normalized only when all downstream components interpret them identically.

For example, if the verifier reads the first parameter of `?role=user&role=admin` while the backend takes the last parameter, the two layers do not interpret the request the same way. A safe, verifiable solution is to **reject duplicate query keys** if the business logic does not need them.

## 3. Differences Between Canonical Request, String-to-Sign, and HMAC Tag

| Term | What is it? | Requires the secret? |
| --- | --- | --- |
| **HTTP request** | Method, target, headers, and body transmitted from the client, possibly through a proxy. | No. |
| **Canonical request** | Canonical representation of the contract-selected components and exact concatenation rules. | No. |
| **String-to-sign** | Final data passed into HMAC, typically containing a version/domain separator and the canonical request. | No. |
| **Shared secret** | Symmetric key of a credential, kept confidential and managed per client. | It is the secret itself. |
| **HMAC tag/signature** | Output of `HMAC(secret, stringToSignBytes)`. | **Yes**: requires access to the secret to compute the tag. |
| **Signature transport** | How key ID, version, timestamp, nonce, and tag are sent over HTTP. | Does not send the secret. |
| **Body digest** | For example, SHA-256 over raw body bytes, included in the canonical request to bind the payload. | No, but the digest must be inside the HMAC-protected data. |

```mermaid
flowchart LR
    A["HTTP method, URI, headers, raw body"] --> B["Canonicalization"]
    A --> C["SHA-256(raw body bytes)"]
    C --> B
    B --> D["Canonical request"]
    D --> E["String-to-sign with version"]
    K["Shared secret by keyId"] --> F["HMAC-SHA256"]
    E --> F
    F --> T["32-byte tag"]
    T --> H["Base64URL, X-Signature"]
```

**Important:** The SHA-256 of the body **does not authenticate the client by itself**, because anyone who has the body can recompute the digest. It only binds a payload fingerprint into the data signed by HMAC. HMAC also does not encrypt the request and does not prevent replay on its own; the system still requires TLS, timestamp/nonce checks, and authorization enforcement.

## 4. Which HTTP Request Components Should Be Included in the Canonical Request?

The answer must derive from **data that affects routing, identity, permissions, and business logic**, not a generic header list copied across every API.

| Component | Common protection approach | What can happen if omitted |
| --- | --- | --- |
| **HTTP method** | Use the exact method according to defined rules. | A signature for `GET` could be reused with `POST` if the server does not bind the method. |
| **Authority / host** | Sign canonical authority if it determines domain/service/tenant. | The request could be routed to a different virtual host or tenant. |
| **Path** | Canonical path following clear URI/route rules. | The endpoint/resource could be changed while the tag is still accepted. |
| **Query** | Canonical query covering names, values, and business-affecting parameters. | `orderId`, `amount`, or routing parameters could be altered outside the signed portion. |
| **Signed headers** | Required header set, canonical names/values, and signed header name list. | `Content-Type` or impactful metadata could be altered while HMAC still passes. |
| **Body** | Hash **raw body bytes** and include the digest in the canonical request, or sign the body directly. | Payload could be modified without changing the tag. |
| **Key ID** | Bound inside the signed data; also looked up in a trusted registry. | Risk of credential confusion if mapping/verification is weakly designed. |
| **Timestamp** | Sign the value with an exact unit and grammar. | An attacker could alter the timestamp to evade the freshness window. |
| **Nonce** | Sign the nonce and enforce single use. | An attacker could replace the nonce to replay an old request. |
| **Protocol version** | Embedded in string-to-sign or signed metadata per the contract. | Risk of signing contract confusion or downgrade. |

Some fields **should generally not be placed directly** in the canonical request: the output **signature** header itself, or hop-by-hop headers easily modified by proxies such as `Connection` and `Transfer-Encoding`. However, specific choices depend on the contract and verification point.

**Selection principle:** if changing a field can alter the **action, target object, tenant, permissions, or body parsing**, that field must be cryptographically bound **or** explicitly fixed/protected by another trust layer.

## 5. Example of a Structurally Complete Canonical Request

Suppose a merchant calls a payment API:

```http
POST /v1/payments?orderId=42&currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-42-k2
X-Timestamp: 1795800000
X-Nonce: e701c6b8d1e34fdd9915a477c1a59302
X-Signature: v1=<BASE64URL_HMAC_TAG>

{"amount":100000}
```

This is an **illustrative request**, with a fixed timestamp/nonce for teaching purposes; do not reuse them in real transactions. `<BASE64URL_HMAC_TAG>` is not a precomputed tag.

### Illustrative Signing Contract `HMAC-SHA256/v1`

So that client and server produce the same result, this example specifies:

1. Method is converted to ASCII uppercase; **only the list of methods supported by the API is accepted**.
2. Authority uses the canonical form `api.example.test` configured for the API; for multi-host/port routing, the contract must define how authority is represented.
3. Path is `/v1/payments` and query is normalized by **parameter name and value**: `currency=VND&orderId=42`. The example uses simple ASCII only; percent-encoded characters require stricter rules covered in a later section.
4. Required signed headers are `content-type`, `x-key-id`, `x-nonce`, `x-timestamp`, ordered **by the specified names**. Names are lowercase, values are normalized under a uniform rule, and duplicate header names are forbidden.
5. The final line is `lowercaseHex(SHA256(rawBodyBytes))`, computed over the exact bytes of the body `{"amount":100000}` with **no trailing newline**.
6. Lines are joined with **LF** (byte `0A`), not CRLF, with no trailing LF at the end of the string.
7. `stringToSign = "HMAC-SHA256/v1\n" + canonicalRequest`; the tag is `HMAC-SHA256(secretBytes, UTF8(stringToSign))`.
8. The `X-Signature` header only carries the result `v1=Base64URLNoPadding(tagBytes)` and **is not included in the canonical request** under this contract.

After canonicalization, the canonical request has the following **structure**:

```text
POST
api.example.test
/v1/payments
currency=VND&orderId=42
content-type:application/json
x-key-id:merchant-42-k2
x-nonce:e701c6b8d1e34fdd9915a477c1a59302
x-timestamp:1795800000
content-type;x-key-id;x-nonce;x-timestamp
<SHA256_RAW_BODY_HEX_64_CHAR>
```

The line `<SHA256_RAW_BODY_HEX_64_CHAR>` is a **placeholder** and must be replaced with the actual hex digest computed from the raw body before signing; never sign the literal placeholder. In the example, **query parameters were reordered** compared to the original request per the `v1` policy. This is safe only when the backend and verifier treat both orderings as equivalent and there are no duplicate or ordering-sensitive semantics.

Then:

```text
canonicalBytes = UTF8(canonicalRequest)
stringToSignBytes = UTF8("HMAC-SHA256/v1\n" + canonicalRequest)
tag = HMAC-SHA256(sharedSecretBytes, stringToSignBytes)
X-Signature = "v1=" + BASE64URL_NO_PADDING(tag)
```

**Size:** HMAC-SHA256 produces a 32-byte tag; when encoded with unpadded Base64URL it is 43 characters long. Base64URL is a **transport encoding**, not security encryption, and does not replace the shared secret.

## 6. Canonicalizing Each Component: Exact Down to the Byte

### 6.1. Method

Sign only **supported HTTP methods** using the agreed representation, such as `POST`, `GET`, `DELETE`. The signing contract uses uppercase for specified methods; do not arbitrarily treat custom methods as equivalent after case folding unless the system proves it safe.

**Verification check:** substituting the signature from `GET /v1/orders/42` into `DELETE /v1/orders/42` must cause a tag mismatch when the method is in the signing input.

### 6.2. Authority / Host

`Host` in HTTP/1.1 and `:authority` in HTTP/2/HTTP/3 can both represent authority. The contract must specify:

- Whether host/authority is signed, and why.
- Rules for lowercasing DNS names; how internationalized domain names are handled if supported.
- Whether default ports are stripped and non-default ports are preserved.
- How IPv6 addresses are represented in square brackets.
- Which data is trusted when a reverse proxy rewrites `Host` or sends `X-Forwarded-Host`.

If a service is multi-tenant based on hostname, **omitting host from the signed portion is usually dangerous**. If authority is statically configured outside the request, the verifier must ensure routing cannot be altered by an attacker-supplied header.

### 6.3. Path and Percent-Encoding

Two request targets can look nearly identical yet be interpreted differently by a router:

| Representation | Question to answer |
| --- | --- |
| `/a/b` vs `/a%2Fb` | Is an encoded slash decoded into a `/` segment separator? |
| `/a/../b` vs `/b` | Are dot segments collapsed before or after verification? |
| `/products/%41` vs `/products/A` | Are unreserved characters normalized to the same representation? |
| `/%2f` vs `/%2F` | Are hex digits in percent-encoding normalized to uppercase? |
| `/café` vs equivalent UTF-8 percent-encoded string | Does the protocol allow literal Unicode or only URI-encoded ASCII? |

There is no "decode everything then sign" rule that is safe for all systems. Encoded slashes and dot segments can **alter routing** or bypass checks when the verifier and backend follow different rules.

**Approach:** define precisely how `raw path` or `normalized path` is chosen; where possible, **reject ambiguous paths** instead of trying to sanitize them yourself. Always test against the actual router/framework and gateway used in production.

### 6.4. Query String

For order-insensitive parameters, you can specify sorting by the **bytes of encoded names and values**, but only do so if the application also treats different orderings as equivalent.

Important edge cases:

| Case | Risk if left undefined |
| --- | --- |
| `?a=1&b=2` vs `?b=2&a=1` | Client and server choose different orderings. |
| `?item=1&item=2` | Duplicate keys may be parsed as first, last, or a list. |
| `?flag` vs `?flag=` | Is a parameter without `=` treated as an empty value? |
| `?name=a+b` vs `?name=a%20b` | Depending on context, `+` can mean a literal plus or a space. |
| `?path=%2Fadmin` vs `?path=/admin` | Does percent-decoding alter the parameter's semantics? |
| `?a=%61` vs `?a=a` | Are encoded unreserved characters normalized? |
| `?x=1&x=2` behind a proxy | An intermediary hop may merge or reorder parameters. |

**Sorting the query is not always right.** APIs with repeated parameter names where order matters must **preserve order per the contract** or define a multi-value representation understood consistently by both verifier and backend. For APIs that do not need duplicate keys, **rejecting duplicates** is usually safer and simpler.

A dangerous bug occurs when the verifier signs the query after a parser picks the first value, while the service executes the last value. In that case, a signature can be valid for **a different message than what the business logic executes**.

### 6.5. Headers

In HTTP, **header names are case-insensitive**. However, **values**, whitespace, commas, and occurrence counts can carry meaning.

The signing contract should specify:

1. **Signed headers list:** which fields are required, e.g., `content-type`, `x-key-id`, `x-timestamp`, `x-nonce`.
2. **Canonical names:** lowercase and deterministic sort order.
3. **Canonical values:** how leading/trailing spaces, horizontal tabs, and consecutive spaces are handled; never alter meaningful content inside quoted strings.
4. **Duplicate headers:** are single or multiple values allowed? Single-valued security headers should be **rejected when duplicated**, rather than letting the verifier pick one value while the backend picks another.
5. **Control characters:** reject CR/LF in header values and any representation that risks header injection or canonical collisions.
6. **Proxy-added headers:** do they affect business logic or security? If so, verify their origin and signing rules rather than trusting external `X-Forwarded-*` headers.

**Example:**

```text
Client sends:         Content-Type: application/json
Name in signed part:  content-type
Canonical line:       content-type:application/json
```

If an attacker adds a second `Content-Type: text/plain`, the verifier must not simply sign the first value while the backend uses the second. **Ambiguous input must be rejected** under the illustrative contract.

**Do not include the output signature header in the signed input** unless the protocol defines an outer wrapping mechanism: `X-Signature` is the output of HMAC. Metadata `x-key-id`, `x-timestamp`, and `x-nonce` can and usually should be bound in the signing input.

### 6.6. Body and Body Digest

There are two main options:

- Directly sign the **raw body bytes** defined by the protocol.
- Include `SHA-256(rawBodyBytes)` in the canonical request and sign the canonical request with HMAC.

The second approach keeps the canonical request length bounded even for large bodies. However, a **standalone body hash does not authenticate anything**, because any party can compute SHA-256 over a new body.

For example, two semantically identical JSON payloads can have different raw bytes:

```json
{"a":1,"b":2}
```

and:

```json
{"b":2,"a":1}
```

When signing raw body bytes, the two digests differ. **Do not parse and re-serialize JSON before hashing**, unless a full JSON canonicalization rule has been agreed upon. An empty body must also be specified: SHA-256 of an empty byte array is:

```text
e3b0c44298fc1c149afbf4c8996fb924
27ae41e4649b934ca495991b7852b855
```

The two lines above are only for displaying a 64-character hex digest; **when signing, join them into a single line**.

**Byte observation point:** an HTTP body may be chunked, compressed/decompressed, or transformed by a gateway. The contract must specify **where message content bytes are signed** (for example, after stripping transfer framing, before `Content-Encoding` decoding) and ensure both sides use that exact byte sequence. Do not assume every framework returns the exact pre-proxy byte copy.

## 7. Java 17+: Building a Canonical Request from Normalized Components

This example focuses on **assembling bytes strictly according to the signing contract**, without claiming to handle all HTTP URI and header parsing. The caller is required to provide **validated/canonicalized authority, path, query, and signed headers** conforming to `v1` rules.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalRequestDemo {
    private CanonicalRequestDemo() {}

    // Assumes strings are already normalized and validated at the HTTP layer:
    // - method: ASCII uppercase from allowlist
    // - authority: valid canonical host/port
    // - path/query: canonical URI per v1, rejecting ambiguity
    // - signedHeaders: sorted/validated "name:value" lines
    // - signedHeaderNames: name list matching signedHeaders
    public static String canonicalRequest(
            String method,
            String authority,
            String path,
            String query,
            String signedHeaders,
            String signedHeaderNames,
            byte[] rawBody) throws GeneralSecurityException {

        Objects.requireNonNull(method);
        Objects.requireNonNull(authority);
        Objects.requireNonNull(path);
        Objects.requireNonNull(query);
        Objects.requireNonNull(signedHeaders);
        Objects.requireNonNull(signedHeaderNames);
        Objects.requireNonNull(rawBody);

        // Demo: prevent newline injection into single-line fields.
        for (String value : new String[] {
                method, authority, path, query, signedHeaderNames }) {
            if (value.indexOf('\r') >= 0 || value.indexOf('\n') >= 0) {
                throw new IllegalArgumentException("Unexpected CR/LF");
            }
        }
        // signedHeaders intentionally contains multiple LF-delimited lines; the HTTP
        // layer must validate each name/value, duplicates, control chars, and order first.

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(rawBody);
        String bodyHash = HexFormat.of().formatHex(digest);

        // No trailing LF at the end of the canonical string.
        return String.join("\n",
                method,
                authority,
                path,
                query,
                signedHeaders,
                signedHeaderNames,
                bodyHash);
    }

    public static byte[] hmacSha256(
            byte[] secret, String canonicalRequest)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        String stringToSign = "HMAC-SHA256/v1\n" + canonicalRequest;
        return mac.doFinal(
                stringToSign.getBytes(StandardCharsets.UTF_8));
    }
}
```

**Scope note:** the `canonicalRequest` method above **only concatenates already-canonicalized components**; it does not validate the semantics of path/query, authority, signed headers list, key ID, timestamp, or nonce. In production, **never take client-supplied strings directly and pass them in as normalized data**; the canonicalizer must read the request at the verification boundary, validate/normalize per contract, and reject ambiguous fields.

### Usage Example

```java
byte[] body = "{\"amount\":100000}"
        .getBytes(StandardCharsets.UTF_8);

String headers = String.join("\n",
        "content-type:application/json",
        "x-key-id:merchant-42-k2",
        "x-nonce:e701c6b8d1e34fdd9915a477c1a59302",
        "x-timestamp:1795800000");

String canonical = CanonicalRequestDemo.canonicalRequest(
        "POST",
        "api.example.test",
        "/v1/payments",
        "currency=VND&orderId=42",
        headers,
        "content-type;x-key-id;x-nonce;x-timestamp",
        body
);

// secretBytes is the key retrieved from the secret store for the corresponding key ID.
// Never log actual secrets or tags in production.
byte[] signature = CanonicalRequestDemo.hmacSha256(
        secretBytes, canonical);
```

In this snippet, `secretBytes` is an illustrative variable that must be provisioned **with the right credential** before calling; never extract the secret from the request. The goal is to show the **boundary between the canonicalizer and JCA `Mac`**: JCA only sees byte arrays, not HTTP URLs or headers.

The server must construct `canonical` from the received request, look up `secretBytes` via the registry, and compare the decoded tag using `MessageDigest.isEqual(expected, supplied)` after validating encoding and length. Only when the signature is valid should it proceed to atomically claim the nonce and check authorization for the principal.

## 8. Canonical Requests Through Proxies and API Gateways

A request can change between the client and the verifier:

```mermaid
flowchart LR
    C["Client: signs canonical request"] --> G["Load balancer / gateway"]
    G --> S["HMAC verifier"]
    S --> N["Nonce store"]
    S --> A["Authorization"]
    A --> B["Business service"]
    R["Credential registry + secret store"] --> S
```

Suppose:

```text
Client signs:     POST https://api.example.test/public/v1/payments
Gateway rewrites: POST http://payments.internal/v1/payments
Server sees:      path=/v1/payments, host=payments.internal
```

If the client signs `/public/v1/payments` and `api.example.test`, while the verifier uses `/v1/payments` and `payments.internal`, the HMAC will fail **even with the same secret and body**.

There are two common architectures:

| Architecture | Verification point | Security conditions |
| --- | --- | --- |
| **Gateway verification** | Before rewriting signed HTTP parts, or at a point with trusted original data. | Gateway strips client-supplied principal headers, verifies HMAC, and forwards identity over an authenticated internal channel; backend cannot be bypassed. |
| **Service verification** | Behind the gateway. | Gateway preserves signed data or forwards the original representation over a trusted channel per contract; verifier never relies on attacker-injected `X-Forwarded-*`. |

Not every rewrite causes an error: a contract can intentionally sign a **normalized logical request target** instead of the raw target, **provided** the verifier and business layer interpret the exact same signed content. Never fix a mismatch by removing path, host, or query from the signature when they determine tenant or access rights.

**Required testing:** send valid and invalid signature cases over HTTP/1.1 and HTTP/2 if supported; through the actual ingress and load balancer to the exact verifier; verify path prefixes, query percent-encoding, host/authority, duplicate headers, body encoding, and metadata forwarding.

## 9. How Canonical Requests Relate to Replay, Key Rotation, and Authorization

Canonicalization **only determines the bytes protected by HMAC**. Other security layers must fulfill their own responsibilities.

### 9.1. Timestamp and Nonce Must Be Bound

If the server only signs method, path, and body while leaving `X-Timestamp` and `X-Nonce` outside, an attacker can modify them in a captured request without changing the HMAC.

A sound verification flow:

1. Validate request syntax and required fields, enforce length limits, and reject ambiguous input.
2. Look up `X-Key-Id` in the registry to retrieve the matching secret, principal, status, version, and environment.
3. Verify the timestamp is within the allowed window, e.g., `abs(serverNow - signedTimestamp) <= 300` seconds.
4. Canonicalize the request, **including timestamp and nonce** per contract; compute HMAC and compare tags.
5. Only after a valid signature, **atomically claim `(keyId, nonce)`** in a replay store shared across all instances.
6. If the nonce is duplicated or the store errors on a sensitive endpoint, **fail closed** according to policy.
7. Bind the authenticated principal from the verified credential and **check authorization** on the resource/tenant.

The nonce TTL must cover the **entire duration** for which the timestamp can remain valid. With a symmetric ±300-second window, a future-dated timestamp can remain valid from `T-300` to `T+300`; a 300-second TTL measured from earliest receipt may not be enough.

### 9.2. Key Rotation Must Not Ambiguate Versions

When a client rotates from credential `merchant-42-k1` to `merchant-42-k2`, the server needs to know **which key** created the signature:

- Key ID must map to secret, principal, status, expiration, and environment in a trusted registry.
- During a normal overlap period, the verifier may accept both k1 and k2 if both are valid; after revocation, k1 must be rejected.
- Key ID is **bound in the canonical request** per contract; signing version is bound in `stringToSign`.
- Rotating keys **does not require** changing the canonicalization format; `v1` is the protocol version, whereas `k2` is the credential version.
- When a secret is suspected compromised, revoke/rotate and investigate; canonicalization does not protect against someone who already holds the secret.

### 9.3. Authentication Is Not Authorization

A request with a valid HMAC for credential `merchant-42` only proves to the server **authorization to use merchant-42's secret for the signed bytes**. It does not mean merchant-42 is allowed to modify merchant-99's transactions.

After authentication, the application must check access control policies on the endpoint, tenant, resource, and action. Never treat `merchantId` in the query or body as the **principal** merely because it appears in the canonical request; the principal must come from the verified credential.

## 10. Common Canonical Request Design Mistakes

| Mistake | Why is it wrong or dangerous? | How to fix |
| --- | --- | --- |
| Signing `request.toString()` | Each framework/proxy represents HTTP differently. | Define a byte-level canonical format independent of arbitrary serialization. |
| Signing only the body, omitting method/path/query | Action or target resource can be swapped while tag still passes. | Sign every field affecting business logic and security boundaries. |
| Putting `X-Signature` itself in custom scheme signing input | Creates circular dependency between input and tag. | Sign required metadata, not the output tag of the same computation. |
| Sorting query while backend processes duplicate keys by order | Requests with different meanings can collapse into one canonical string. | Reject duplicates or define consistent end-to-end handling. |
| Decoding the entire path before signing | Can turn encoded slashes/dot segments into a different route. | Canonicalize aligned with router and contract; reject ambiguous representations. |
| `SHA256(JsonObject.toString())` | Bytes differ from actual body and change across serializations. | Hash raw bytes at the defined verification point. |
| Not defining UTF-8 and LF/CRLF | Both sides produce different bytes. | Specify encoding, separators, and trailing newline behavior explicitly. |
| Duplicate headers where verifier picks only the first value | Business layer may use a different value. | Reject duplicate security-relevant headers; align parsers. |
| Using client-supplied `X-Forwarded-Host` | Attacker can alter the signed authority source. | Trust only values stripped and reset by a trusted proxy. |
| Signing timestamp/nonce with wrong unit or omitting from HMAC | Can fail verification or allow replay metadata tampering. | Contract specifies epoch seconds, grammar, nonce, and signed headers. |
| Changing contract version without binding version in signing input | Risk of cross-protocol confusion or downgrade. | Domain separation and version binding; server-side policy. |
| Skipping verification behind a gateway on signature mismatch | Breaks authentication. | Fix signing/verification point, preserve bytes, fail closed. |
| Calling `Mac.reset()` instead of rebuilding request/switching key | Reset only manages `Mac` state, not canonicalization or credentials. | Construct proper `bytesToSign` and call `Mac.init(selectedKey)`. |
| Granting access to all resources because HMAC is valid | Confuses authentication with authorization. | Enforce separate authorization on the authenticated principal and target resource. |

## 11. Canonical Request Test Suite

Prepare **one valid request**, clients A/B with distinct secrets, a shared credential registry and nonce store, routing through a production-like ingress path. For signature checks, keep the secret constant and vary **one property** at a time.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | Same canonical fields, same body bytes, same key. | Canonical bytes and HMAC tag match on both sides. |
| 2 | Change method `POST` to `GET`, keep old tag. | Signature mismatch. |
| 3 | Change path or business-impacting order ID, keep old tag. | Signature mismatch when path/query are in signed data. |
| 4 | Swap two order-insensitive query parameters. | Same canonical query **only if** contract and backend treat them as equivalent. |
| 5 | Add duplicate query key `orderId` or `role`. | Reject ambiguous request per illustrative contract. |
| 6 | Send path with `%2F`, dot segments, or non-canonical percent-encoding. | Reject or canonicalize consistently with contract/router; never sign differently from backend execution. |
| 7 | Change `Content-Type` within signed headers. | HMAC mismatch. |
| 8 | Send two different `X-Key-Id` or two `X-Timestamp` headers. | Reject duplicate headers; do not pick arbitrarily. |
| 9 | Change case of header **names**. | Same canonical names if headers are valid and values unchanged. |
| 10 | Change header value/OWS outside contract normalization rules. | Reject or tag changes; prevent parser mismatch. |
| 11 | Flip one byte in raw body, keep old tag. | Body SHA-256 changes; HMAC mismatch. |
| 12 | Two semantically identical JSONs with different bytes (field order/whitespace). | Digests differ if signing raw bytes; do not re-serialize. |
| 13 | Empty body, SHA-256 digest of empty bytes. | Digest equals `e3b0...b855`; do not substitute empty string if contract requires digest. |
| 14 | Change `X-Timestamp` or `X-Nonce` without re-signing. | Signature mismatch. |
| 15 | Replay signed request with the same nonce. | Rejected as replay even though tag is still valid. |
| 16 | Sign with secret B while sending key ID A. | Authentication fails; never assign principal A. |
| 17 | Use revoked/expired key. | Rejected by credential status even if HMAC matches old key. |
| 18 | Proxy rewrites host/path prefix/query before verifier. | Contract defines trusted original data; mismatches must be safely rejected. |
| 19 | HTTP/1.1 to HTTP/2 translation, changing header name case. | Equivalent verification if contract normalizes properly and data is preserved. |
| 20 | Backend callable directly bypassing HMAC gateway. | Blocked by network/internal auth; do not trust self-asserted principal. |
| 21 | Nonce store unavailable for sensitive operation. | Fail closed per policy; do not bypass replay control. |
| 22 | Client A has valid signature but accesses resource B. | Authentication may succeed; authorization denies. |

### How to Investigate a Signature Mismatch

Use a fixture **containing no production keys** and compare layer by layer:

```text
[1] Signing contract/version
[2] Credential key bytes or key reference
[3] Method bytes
[4] Canonical authority/host
[5] Raw path and canonical path
[6] Raw query and canonical query
[7] Signed headers list and values
[8] Raw body bytes and SHA-256 digest
[9] Canonical request bytes: line order, LF separators, trailing newline
[10] String-to-sign bytes and version prefix
[11] HMAC tag bytes (before encoding)
[12] Base64URL/hex transport format
```

If Java's HMAC-SHA256 test vectors all pass yet HTTP signatures differ, suspect **differing signing bytes or secrets** first rather than assuming the JCA provider algorithm is broken.

**Never log shared secrets, full signatures, canonical requests containing sensitive data, or raw bodies in production** just for debugging. Use correlation IDs, reason codes, non-sensitive diagnostic hashes, and harmless fixtures in test environments.

## 12. Self-Check Questions

**Question 1.** Is the canonical request itself the HMAC signature?

*Answer:* No. The canonical request consists of the normalized input bytes. HMAC uses the shared secret and `bytesToSign` derived from the canonical request to compute the tag.

**Question 2.** Why shouldn't you always sort all query parameters?

*Answer:* Because some APIs use duplicate keys or order-sensitive queries. Improper sorting can cause the verifier to sign something different from what the backend executes. Sort only with a matching contract and aligned parser; otherwise preserve or reject ambiguous forms.

**Question 3.** Must two JSON objects with identical logical content have the same body hash?

*Answer:* No. When signing raw body bytes, property order, whitespace, and newlines all affect SHA-256. An explicit byte policy is required.

**Question 4.** If a gateway changes `Host` and path, why does HMAC fail?

*Answer:* Because the client and verifier may construct different canonical requests. You must align the verification point or pass original request values across a trusted boundary; never arbitrarily drop protected fields from the contract.

**Question 5.** Must timestamp and nonce be signed?

*Answer:* Yes, if the system relies on them for replay protection. If not bound into HMAC, an attacker can alter metadata without changing the tag.

**Question 6.** Does a valid HMAC request imply permission to modify another tenant's resources?

*Answer:* No. Authentication verifies possession/use of the secret for the signed data; authorization must still check the principal's permissions on the resource.

**Question 7.** Why should key ID appear in the signing input while the registry still binds key ID to a principal?

*Answer:* The signing input binds credential selection to the signed content; the trusted registry determines which secret and which principal are actually authenticated. A self-declared key ID is not proof of identity.

**Question 8.** Is it safe to sign a JSON object directly after the server parses and re-serializes it?

*Answer:* Only if both sides follow a complete, consistent canonical JSON specification and the application processes the exact signed semantics. For typical HTTP HMAC, hashing raw body bytes at a defined boundary is easier to control.

---

## References

- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): semantics of HTTP methods, fields, and content.
- [RFC 3986 – Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): percent-encoding, path, query, and URI normalization.
- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard defining signature base and covered components for HTTP.
- [RFC 9530 – Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): HTTP content digest representation fields.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): byte-level HMAC with JCA.
- [Oracle Java SE 17 – `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): raw body hashing and byte tag comparison.

**Takeaway:** A canonical request is a **contract over the byte representation of an authenticated request**, not merely stripping spaces or sorting query strings. Both parties must select and normalize the **same security- and business-relevant data**—from method, authority, URI, and signed headers to body digest—rejecting ambiguous representations where verifier and backend might disagree. HMAC protects those bytes with a shared secret, while timestamp/nonce, key rotation, gateway trust boundaries, and authorization remain distinct protective layers that must not be skipped.
