# Signed Header List in HMAC Request Authentication

## 1. The Signed Header List Is Part of the Security Contract

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the HTTP client and server share a secret to compute and verify an HMAC over a **canonical request**. The signing contract may cover the HTTP method, URI/query, a set of headers, and/or the hash of the raw body. The set of headers included in the HMAC must be clearly specified, because **a header appearing in a request does not mean it is protected by the signature**.

The **signed header list** is the list of HTTP header names that both parties agree to include **both canonicalized name and value** into the HMAC message. For example:

```text
content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
```

The string above is a **manifest of header names** sorted by rule, not the values of individual headers. To protect the content, the canonical request must also contain lines:

```text
content-type:application/json
idempotency-key:payment-intent-2026-00017
x-hmac-key-id:merchant-42:k3
x-hmac-nonce:9fc41749ac56ccfd4589b032779f6aee
x-hmac-timestamp:1795838400
```

A buggy implementation that signs only the `signed-headers:content-type;...` line while omitting the **values** above will fail to protect header content. Conversely, signing the values without locking down the **set of signed names** allows a client to omit an important header from the list and compute a fresh HMAC with its valid secret. Therefore, you must specify the **required header set, normalization algorithm, ordering, absence representation, and server policy**.

> **Core rule:** The client may declare the list of signed headers to aid cross-checking, yet **the server determines the required list per key/protocol/endpoint**. Never allow the client to drop security-significant headers merely because a signature over a shorter list verifies.

The **"Signed header list"** lesson belongs to the **"Header canonicalization"** chapter, focusing on selecting the list, encoding names, assembling values, handling duplicates/whitespace, preventing headers from being stripped from the signature, and integrating with the HMAC verifier. Related aspects such as timestamp/nonce, proxy/gateway, key rotation, and authorization are also placed in proper perspective to avoid confusion.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **received HTTP headers**, **signed header names**, **canonical header lines**, and the **signed-headers manifest**.
2. Select a required header set accounting for **key ID, timestamp, nonce, body interpretation, tenant, idempotency**, and business fields affecting permissions.
3. Build rules for **lowercasing header names, deterministic sorting, bounded OWS trimming, and preserving meaningful values**.
4. Reject duplicate security headers, header folding/CRLF, and parse differentials between gateway and backend.
5. Bind the signed header list to a **canonical format version** and server-side key policy; prevent bypasses by dropping headers from the manifest.
6. Implement in Java 17+ with HTTP inputs validated by an adapter and byte-for-byte test vectors.
7. Explain why **HMAC + signed headers** still require separate replay protection and authorization.

## 2. Distinguishing Four Layers of Header-Related Data

Sample HTTP request:

```http
POST /v1/tenants/t-42/payments?mode=online HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: payment-intent-2026-00017
X-HMAC-Key-Id: merchant-42:k3
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 9fc41749ac56ccfd4589b032779f6aee
X-HMAC-Signed-Headers: content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
X-HMAC-Signature: <base64-of-full-hmac-tag>
Accept: application/json
User-Agent: partner-sdk/2.3

{"amountMinor":125000,"currency":"VND"}
```

This is an **illustrative request**, without a precomputed signature. Every real request must use a fresh timestamp and nonce; `<...>` placeholders must never be sent verbatim as signatures.

| Layer | Example | Meaning |
| --- | --- | --- |
| **Actual HTTP headers** | `Content-Type`, `Accept`, `User-Agent`, `X-HMAC-Signature` ... | The set of fields on the wire, which may include fields unrelated to authentication. |
| **Signed header names** | `content-type`, `x-hmac-timestamp` ... | Only the names of fields required by contract to be signed, written in canonical form. |
| **Canonical header lines** | `content-type:application/json` | Names and **values** normalized per contract, fed into HMAC input. |
| **Signed-headers manifest** | `signed-headers:content-type;...` | A line committing that the HMAC covers the exact published set of names and order. |

In the example, `Accept` and `User-Agent` are two **unsigned** headers because the sample contract does not rely on them for security decisions. That is safe only if they genuinely do not affect the action, tenant/resource selection, or body interpretation. If `Accept` governs returning sensitive data representations or special privileges, review the policy: sign it additionally, constrain it server-side, or reject risky usage.

**There is no rule that "signing all headers is always safer"**. Proxies commonly add `Via`, `X-Request-ID`, `traceparent`, or change `Host`; a manifest covering "every present header" will easily break signatures across infrastructure. The right design is **signing the minimal yet complete set of all fields with security/business impact**, while explicitly defining which fields are forbidden or excluded from decisions.

### 2.1 Header Names Are Case-Insensitive; Header Values Have No Such Universal Rule

In HTTP, field names are case-insensitive:

```text
Content-Type
content-type
CONTENT-TYPE
```

They share the same header name at the HTTP level. Thus in this lesson's signed header list, names must be converted to **ASCII lowercase** before sorting and writing canonical lines:

```text
Content-Type: application/json
    -> content-type:application/json
```

**Do not automatically lowercase values.** For example, `X-Request-Token: AbC123` and `X-Request-Token: abc123` can be two distinct tokens. Certain fields have specific semantics (media types, tokens, dates, structured fields), yet each must follow a published rule **per field**, not blanket lowercasing.

### 2.2 Which Headers Belong in the List?

In the sample `SHL-V1` contract, there are **five required fields**:

| Canonical name | Why sign? | Illustrative policy |
| --- | --- | --- |
| `content-type` | Binds how the server interprets the signed raw body. | Requires one exact value `application/json`. |
| `idempotency-key` | Prevents swapping the idempotency key on retries of side-effecting operations. | Requires a valid client-generated ASCII string. |
| `x-hmac-key-id` | Binds the request to the key metadata ID the server uses to verify. | Single key ID, e.g., `merchant-42:k3`. |
| `x-hmac-nonce` | Prevents modifying the signed request's nonce to evade replay detection. | 32 lowercase hex characters (16 random bytes). |
| `x-hmac-timestamp` | Prevents altering the signed request's time to extend the validity window. | Unix epoch seconds, canonical decimal representation. |

Sorted in **ascending ASCII lexicographic order on lowercased names**:

```text
content-type
idempotency-key
x-hmac-key-id
x-hmac-nonce
x-hmac-timestamp
```

The manifest is joined by exact `;`, **with no spaces, no comma separation, and no trailing `;`**:

```text
content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
```

This is a custom contract for this lesson, not assumed to be the standard of AWS, HTTP Message Signatures, or any specific provider. When integrating with a service that has its own signature standard, use **that exact standard**, without mixing syntax from two protocols.

## 3. Choosing Which Fields to Sign: Required, Optional, and Forbidden

### 3.1 Security-Impacting Headers Must Be in the Contract

A practical criterion: **if someone lacking the secret could alter this header to make the request execute with a different meaning, that header must be signed or otherwise constrained/rejected**.

Examples:

- **`Content-Type`:** If the backend parses `application/json` differently from `application/x-www-form-urlencoded`, signing the body hash while omitting `Content-Type` can create alternate body interpretations.
- **`X-Tenant-Id` or `X-Account-Id`:** If the backend uses a header to pick tenant/account, it cannot remain unsigned. Better yet, **do not trust this header as authorization**: authorization checks the actual tenant against the authenticated principal.
- **`Idempotency-Key`:** If middleware uses this header to look up prior transaction results, altering an unsigned header can alter retry behavior.
- **`X-HTTP-Method-Override`:** If the server supports method overriding, bind or reject it; never sign `POST` while executing `DELETE` downstream of middleware.
- **`Content-Encoding`:** If the gateway or backend decompresses, lock down whether bytes are hashed pre- or post-transformation and handle related headers. The sample contract forbids compressed bodies for simplicity.
- **Headers carrying scope/actor/role:** Never merely sign and trust values as permissions. Scopes/roles must come from server-side policy or verified trusted assertions.

In the sample `SHL-V1`, `tenant` resides in the **signed raw URI path** (`/v1/tenants/t-42/...`). The API **rejects client-sent `X-Tenant-Id`** to switch tenants, and server policy binds the key to audience `payments-api/prod`. If a real system uses a tenant header, create a distinct signed list/version and enforce consistent authorization policies.

### 3.2 Unsigned Headers Do Not Mean "Trusted by Default"

| Category | Examples | Safe handling |
| --- | --- | --- |
| Required signed | `Content-Type`, `Idempotency-Key`, key ID, timestamp, nonce | Single-valued header, valid format, value inside HMAC. |
| Permitted but unsigned | `User-Agent`, `Accept`, or pure tracing **if not affecting security decisions** | Never use to determine principal, permissions, resource, or body interpretation. |
| Trusted gateway metadata | `X-Verified-Principal`, `X-Original-URI`, `X-Forwarded-*` | Trust only when gateway actively strips client headers and sets them over a trusted channel. |
| Forbidden in sample contract | `X-Tenant-Id`, `X-HTTP-Method-Override`, `X-HMAC-Algorithm`, `Content-Encoding` | Reject to avoid introducing unsigned/unassessed semantics. |
| Framing/hop-by-hop | `Content-Length`, `Transfer-Encoding`, `Connection`, `TE` | Handle properly at the HTTP layer; do not include arbitrarily in HMAC as proxies may change framing. |

If `Accept` is allowed unsigned, yet later the API uses its value to return more sensitive data at a different privilege level, **update the policy** and consider a new signing version. Never rely on an outdated allowlist when endpoint semantics have changed.

### 3.3 Required and Optional: Do Not Use Arbitrary "Absence" Markers

A simple approach is requiring **all five signed headers on every `SHL-V1` request**; if any field is missing → reject. Avoid code like:

```java
String value = request.getHeader("Idempotency-Key");
if (value == null) value = ""; // DANGEROUS if not defined by contract
```

In HTTP, **an absent header** and **a header present with an empty value** are two distinct states. If a protocol permits optional signed headers, it must specify when they may be absent, how absence is represented, and per-endpoint policy. For example, a new version might require a different signed list for GET vs. POST, yet **the server must know that template in advance**; never let clients choose an arbitrary subset.

For this lesson's sample, using a **fixed manifest** catches missing headers immediately, avoiding ambiguous `null → empty` logic.

## 4. Canonicalizing Header Names and Ordering

### 4.1 One Set of Names Must Have One Representation

`SHL-V1` algorithm for names:

1. Obtain header names from an HTTP adapter capable of recognizing **duplicate fields**, not merely a `Map<String,String>` that lost information.
2. Validate valid HTTP field name syntax; in the demo, restrict names to `A–Z, a–z, 0–9, -` to avoid unnecessary expansion.
3. Convert names to ASCII lowercase using `Locale.ROOT`.
4. Reject duplicates for all security-impacting headers, even if two names differ only in casing.
5. Look up the required header set from **server-side contract metadata**; verify all are present exactly once.
6. Sort names in ascending ASCII order; join with `;` to build the manifest and build canonical header lines in that exact order.

**Never sort by value**, wire arrival order, `HashMap` iteration order, or a client-selected arbitrary list. Once names are ASCII lowercase, sorting with Java `String.compareTo` on these sample names yields exact ASCII order.

### 4.2 Manifest in HTTP vs. Manifest in HMAC

The example includes the header:

```http
X-HMAC-Signed-Headers: content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
```

The server **does not use this header to decide which names must be signed**. It retrieves the expected manifest from `SHL-V1` and **matches** the header value against that manifest exactly. Consequently, a client sending a shortened list will be rejected **even if the client holds the secret and could compute another HMAC**.

To bind the list itself into the signature, the canonical request includes a line:

```text
signed-headers:content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
```

Thus:

- **Names and values** of the five headers reside in the canonical header lines.
- The **list of names** resides in the `signed-headers:...` line protected by HMAC.
- `X-HMAC-Signed-Headers` is a **declaration/cross-check field**: it must equal the manifest built by the server; it need not repeat itself inside the five-field list.
- `X-HMAC-Signature` is **not** inside the signed data to avoid a self-referential signature loop.

That **does not mean** the declaration header can be omitted or freely altered: the verifier must require it to appear exactly once and match policy exactly. If an on-wire manifest is unwanted, the protocol can omit this header and embed the version-fixed manifest into canonical bytes; that is a **different design** that must be published.

### 4.3 Why Must the List Itself Be Protected?

Suppose a client holding a valid secret sends:

```text
Content-Type: application/json
X-Tenant-Id: t-99
X-HMAC-Signed-Headers: content-type
```

If the server accepts "whichever fields the client declares, verify only those", the client can validly sign content covering only `Content-Type` while the endpoint executes on `X-Tenant-Id`. The MAC is cryptographically valid yet **fails to sufficiently bind request semantics**. Fix by:

- Server policy mandates the required signed header set (by version/key/endpoint).
- Reject control-meaning headers that are unsigned/disallowed.
- Authorization uses **server-side principal + actual resource**, never treating a signed header as proof of permission to choose a tenant.

**Signing sufficient fields is necessary, but does not replace authorization.**

## 5. Canonicalizing Header Values Without Changing Meaning

Header names are case-insensitive, while header values have their own syntax and semantics. In this lesson, we choose a **simple, conservative rule**:

- Take the header value of **one single field**; if duplicated, reject.
- Strip only **leading/trailing optional whitespace**: ASCII space (`0x20`) and horizontal tab (`0x09`), called OWS. **Do not** trim arbitrary Unicode characters.
- Do not change value casing.
- Do not collapse multiple consecutive internal spaces. To prevent parser disagreement in the demo, **reject internal tabs** and sign internal spaces between words verbatim.
- Reject CR, LF, NUL, control characters, and bytes outside the header-value ASCII set selected by the contract.
- Apply **per-header** syntax policy after normalization, e.g., `Content-Type` must equal `application/json`.

Examples:

| Header arriving at ingress | Canonical line per SHL-V1 | Notes |
| --- | --- | --- |
| `Content-Type: application/json` | `content-type:application/json` | Lowercase name, preserve value. |
| `CONTENT-TYPE:   application/json  ` | `content-type:application/json` | Strip only edge OWS per contract. |
| `Idempotency-Key: payment-001` | `idempotency-key:payment-001` | Preserve token case and hyphen. |
| `Idempotency-Key: Payment-001` | `idempotency-key:Payment-001` | **Differs** from `payment-001`, do not lowercase value. |
| `X-HMAC-Timestamp: 1795838400` | `x-hmac-timestamp:1795838400` | Do not convert to ISO datetime or milliseconds. |
| `X-HMAC-Nonce: abcd...` | `x-hmac-nonce:abcd...` | Nonce checked against fixed format. |
| `X-Custom: a  b` | If signed, preserve `a  b` | Do not collapse internal spaces without an explicit rule. |
| Two `Content-Type` differing in case | **Reject** | Same header name; cannot pick first/last arbitrarily. |

This trimming rule suits only the **illustrative contract**. A field carrying content with special whitespace significance (such as quoted strings or complex-grammar fields) needs a separately evaluated canonicalizer. Do not arbitrarily apply "strip, split, sort" to all values.

### 5.1 Duplicate Headers and Comma Joining

Dangerous example request:

```http
Content-Type: application/json
content-type: application/x-www-form-urlencoded
```

If the gateway takes the first field while the backend takes the last, the verifier might sign `application/json` while the controller parses the body as a form. A library might even merge them into `application/json, application/x-www-form-urlencoded`, which is not what the signer intended.

For **signed singleton headers** in SHL-V1, the rule is **exactly one occurrence**, rejecting all duplicates including case variants. Do not arbitrarily call `getHeader(name)` if the API returns only the first element and hides duplication.

Certain standard HTTP fields may be repeated/merged and carry list semantics; if they must be included in a signature, publish **field-specific** canonicalization rules covering ordering, commas, quoting, and non-combinable cases. Do not borrow this lesson's singleton rule for `Set-Cookie` or complex fields.

### 5.2 Header Folding, CRLF, and Ambiguous Whitespace

Legacy HTTP once used *obs-fold* (newline followed by whitespace) in some contexts. For signed security headers on new APIs, **obs-fold is unsupported**: adapters must reject or ensure the parser rejects it right at ingress, preventing cases where a gateway unfolds while a backend handles differently.

```text
X-HMAC-Nonce: abcdef...
    more-text
```

Do not turn this kind of value into a "plausible-looking" canonical string. **Reject ambiguous forms** to reduce risks of request smuggling, header injection, and signature mismatches.

### 5.3 Binary/Unicode Headers

For fields allowing non-ASCII values, Unicode or octet conversions can differ across libraries and HTTP versions. SHL-V1 **deliberately requires signed values to be printable ASCII** after trimming OWS, so golden vectors and HMAC computations do not depend on an implicit text codec.

If Unicode names or values are needed, consider specifying wire representations (such as a stable encoding form) and a **new canonical version**, rather than calling `getBytes(UTF_8)` on a `String` that a framework already decoded differently from raw bytes.

## 6. Headers That Should Not Be Arbitrarily Included in the Signed List

### 6.1 Hop-by-Hop and HTTP Framing

`Content-Length` and `Transfer-Encoding` are prime examples. An HTTP/1.1 proxy may change framing, while HTTP/2 has different framing rules. **Directly signing them** easily causes MAC mismatches despite identical application body content. A typical design should:

1. Consistently determine raw body bytes **at signing and verification points**.
2. Hash the actual body and include the digest in the canonical request.
3. Have HTTP ingress enforce framing validity; reject conflicting/smuggling framing per policy.
4. Never assume "just dropping Content-Length from HMAC is enough": ensure two layers do not interpret length/body differently.

Similarly, `Connection`, `Keep-Alive`, `TE`, `Trailer`, and hop-by-hop headers may be altered, added, or removed in transit. If security-impacting trailer fields are used, a dedicated **trailer signing protocol** is needed; never assume trailers are covered by the initial header manifest.

### 6.2 Host, `:authority`, and Forwarded Headers

`Host` is crucial for routing, yet proxies may rewrite it. HTTP/2 uses `:authority`; when translating to HTTP/1.1, servers/gateways may represent it differently. Two approaches exist:

- **Sign canonicalized authority**: requires rules for hostname/port, IDN, IPv6 literals, host case, default ports, and proxy trust boundaries.
- **Bind audience via key metadata**: put an `audience:payments-api/prod` line in the canonical request and verify the request targets the right service. This is the choice used in the SHL-V1 sample.

Never take `X-Forwarded-Host`, `X-Forwarded-Proto`, or `X-Original-URI` from the Internet and treat them as trusted original authority/URI. The gateway must **strip/overwrite** these fields at the trust boundary, and the backend must trust them only over a controlled channel.

### 6.3 Content-Type and Content-Encoding

If the contract signs `Content-Type: application/json`, the server must also parse the body under that exact rule. Changing to `application/json; charset=utf-8` does not implicitly yield the same canonical value: the sample specifies **exact** `application/json`. Another protocol might canonicalize media types/parameters, but must version and test that separately.

If a client sends `Content-Encoding: gzip` and the gateway decompresses before the backend, both sides may hash different body bytes. SHL-V1 forbids `Content-Encoding` to avoid ambiguity. Real systems supporting compression must specify whether **encoded or decoded body** is hashed, sign related fields as needed, and align verification points.

## 7. Complete Example: Signed Header List and SHL-V1 Canonical Request

Using the opening request, constrained to the payment `POST` endpoint and choosing HMAC-SHA256:

```http
POST /v1/tenants/t-42/payments?mode=online HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: payment-intent-2026-00017
X-HMAC-Key-Id: merchant-42:k3
X-HMAC-Nonce: 9fc41749ac56ccfd4589b032779f6aee
X-HMAC-Timestamp: 1795838400
X-HMAC-Signed-Headers: content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
X-HMAC-Signature: <base64-full-hmac-sha256>

{"amountMinor":125000,"currency":"VND"}
```

**SHL-V1 specifies**:

| Factor | Value/constraint |
| --- | --- |
| Canonical version | `HMAC-REQUEST/SHL-V1` as first line, no fallback options. |
| Algorithm | HMAC-SHA256, random secret with sufficient entropy; algorithm looked up from server-side key metadata. |
| Method and URI | `POST` and configured **raw origin-form request target**; adapter preserves or verifies at ingress pre-rewrite. |
| Audience | `payments-api/prod`, from server policy, not trusting client-declared Host. |
| Signed field lines | `Content-Type`, `Idempotency-Key`, `X-HMAC-Key-Id`, `X-HMAC-Nonce`, `X-HMAC-Timestamp`: **exactly one line per name**, lowercased and sorted, none missing/added. |
| Signed header values | Singleton headers, trim edge ASCII OWS, reject controls/obs-fold, validate per field. |
| Signed-headers manifest | `X-HMAC-Signed-Headers` header must have exact one value matching policy; manifest has its own line in HMAC. |
| Body digest | `SHA256(rawBodyBytes)`, **64 lowercase hex characters**. |
| Canonical bytes | UTF-8, **12 lines**, separated by LF `0x0A`, no trailing LF. |
| Signature transport | Single `X-HMAC-Signature` header, **standard padded Base64**, full 32-byte tag (44 chars). |
| Anti-replay | Epoch seconds timestamp + nonce inside signed portion; server checks time window and atomic nonce store. |
| Authorization | Principal from key metadata after authentication; policy checks action, tenant/resource, limits. |

The example's **12-line** canonical request:

```text
HMAC-REQUEST/SHL-V1
HMAC-SHA256
POST
/v1/tenants/t-42/payments?mode=online
audience:payments-api/prod
content-type:application/json
idempotency-key:payment-intent-2026-00017
x-hmac-key-id:merchant-42:k3
x-hmac-nonce:9fc41749ac56ccfd4589b032779f6aee
x-hmac-timestamp:1795838400
signed-headers:content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
body-sha256:<lowercase-hex-sha256-of-raw-body>
```

The `<...>` part on the body line must be replaced with the actual digest of the raw JSON bytes. If the body is an empty byte array, SHA-256 is `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`, **not an empty string**. The signature header is created **after** computing the MAC and therefore does not appear in the canonical request.

```text
canonicalBytes = UTF8(join_with_LF(12_lines_no_final_LF))
macBytes       = HMAC_SHA256(sharedSecretBytes, canonicalBytes)  // 32 bytes
signature      = Base64_Standard_Padded(macBytes)                // 44 chars
```

The server does not accept a signature merely because `X-HMAC-Signed-Headers` appears to list the right fields: it must **rebuild canonical bytes from the real request**, look up a key allowed to verify, compute the MAC, and compare bytes using a primitive that limits timing leaks.

### 7.1 Why Record in Two Places: Canonical Lines and Manifest?

If only the list `content-type;idempotency-key;...` were recorded without values, a client or proxy could alter `Idempotency-Key` without changing HMAC. If value lines were recorded without binding the header list to the version, an implementation could silently drop a header from the signed portion. **Both must be specified together**.

However, valid protocols exist that omit a separate text manifest and fix the layout within the version instead. What matters is not the `signed-headers` label, but that **the two sides cannot interpret the HMAC-protected field set differently**.

## 8. Java 17+: Building a Strict Signed Header List

The Java example below implements SHL-V1 rules concretely enough for unit tests. It assumes the HTTP adapter provides a **list of individual header occurrences**, preserving detection of case-different duplicates, rather than a `Map<String,String>` that might already have merged/overwritten entries.

**Scope:** Header + HMAC demonstration sample. It does not replace an HTTP parser against request smuggling, body length controls, gateway trust boundaries, key store, timestamp/nonce store, or authorization.

### 8.1 Selecting and Canonicalizing Headers

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

record HeaderOccurrence(String name, String value) {}

record ServerKeyPolicy(
        String keyId,
        String algorithm, // SHL-V1 only supports "HmacSHA256"
        String canonicalVersion,
        String audience,
        SecretKey secret) {}

final class SignedHeaderListV1 {
    private SignedHeaderListV1() {}

    private static final List<String> REQUIRED = List.of(
            "content-type",
            "idempotency-key",
            "x-hmac-key-id",
            "x-hmac-nonce",
            "x-hmac-timestamp");

    private static final String MANIFEST = String.join(";", REQUIRED);

    private static final Set<String> CONTROL = Set.of(
            "x-hmac-signed-headers", "x-hmac-signature");

    private static final Set<String> FORBIDDEN = Set.of(
            "content-encoding",
            "x-tenant-id",
            "x-http-method-override",
            "x-hmac-algorithm");

    static String manifest() {
        return MANIFEST;
    }

    static String trimAsciiOws(String input) {
        int left = 0;
        int right = input.length();
        while (left < right
                && (input.charAt(left) == ' '
                    || input.charAt(left) == '\t')) left++;
        while (right > left
                && (input.charAt(right - 1) == ' '
                    || input.charAt(right - 1) == '\t')) right--;
        return input.substring(left, right);
    }

    static Map<String, String> readHeaderValues(
            List<HeaderOccurrence> occurrences) {
        Objects.requireNonNull(occurrences);
        Map<String, String> values = new HashMap<>();

        for (HeaderOccurrence field : occurrences) {
            if (field == null || field.name() == null
                    || field.value() == null
                    || !field.name().matches("[A-Za-z0-9-]{1,80}")) {
                throw new IllegalArgumentException("Invalid header");
            }

            // HTTP names are case-insensitive; Locale.ROOT avoids locale bugs.
            String name = field.name().toLowerCase(Locale.ROOT);
            if (FORBIDDEN.contains(name)) {
                throw new IllegalArgumentException("Unsupported header");
            }

            boolean protectedName =
                    REQUIRED.contains(name) || CONTROL.contains(name);
            if (!protectedName) {
                // Only skip headers not affecting auth/semantics.
                // Adapter/endpoint policy must still check other fields.
                continue;
            }

            String value = trimAsciiOws(field.value());
            // SHL-V1 selects printable ASCII, rejecting CR/LF, obs-fold,
            // CTL, non-ASCII, and remaining interior tabs.
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                if (c < 0x20 || c > 0x7e) {
                    throw new IllegalArgumentException(
                            "Unsupported header value octet");
                }
            }

            // Put-if-absent detects duplicates even with different casing.
            if (values.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                        "Duplicate protected header");
            }
        }

        for (String required : REQUIRED) {
            if (!values.containsKey(required)) {
                throw new IllegalArgumentException(
                        "Missing signed header: " + required);
            }
        }
        if (!MANIFEST.equals(values.get("x-hmac-signed-headers"))) {
            throw new IllegalArgumentException(
                    "Signed header list violates server policy");
        }
        if (!values.containsKey("x-hmac-signature")) {
            throw new IllegalArgumentException("Missing signature header");
        }

        if (!"application/json".equals(values.get("content-type"))
                || !values.get("idempotency-key")
                        .matches("[A-Za-z0-9._:-]{8,128}")
                || !values.get("x-hmac-key-id")
                        .matches("[A-Za-z0-9._:-]{1,100}")
                || !values.get("x-hmac-nonce")
                        .matches("[0-9a-f]{32}")
                || !values.get("x-hmac-timestamp")
                        .matches("(0|[1-9][0-9]{0,11})")) {
            throw new IllegalArgumentException(
                    "Invalid signed field value");
        }
        return Map.copyOf(values);
    }

    static byte[] canonicalBytes(
            String method,
            String rawTarget,
            byte[] rawBody,
            Map<String, String> headers,
            ServerKeyPolicy key) {

        Objects.requireNonNull(rawBody);
        Objects.requireNonNull(headers);
        Objects.requireNonNull(key);

        if (!"HmacSHA256".equals(key.algorithm())
                || !"shl-v1".equals(key.canonicalVersion())
                || !"payments-api/prod".equals(key.audience())
                || !"POST".equals(method)
                || rawTarget == null || !rawTarget.startsWith("/")
                || rawTarget.length() > 4096
                || rawTarget.chars().anyMatch(c ->
                        c < 0x21 || c > 0x7e || c == '#')
                || !Objects.equals(
                        headers.get("x-hmac-key-id"), key.keyId())
                || !MANIFEST.equals(
                        headers.get("x-hmac-signed-headers"))) {
            throw new IllegalArgumentException(
                    "Contract, key or target mismatch");
        }

        final String bodyHex;
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(rawBody);
            bodyHex = HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                    "SHA-256 provider error", ex);
        }

        List<String> lines = new ArrayList<>();
        lines.add("HMAC-REQUEST/SHL-V1");
        lines.add("HMAC-SHA256");
        lines.add(method);
        lines.add(rawTarget);
        lines.add("audience:" + key.audience());
        for (String name : REQUIRED) {
            // REQUIRED order is already ASCII-sorted per contract.
            lines.add(name + ":" + headers.get(name));
        }
        lines.add("signed-headers:" + MANIFEST);
        lines.add("body-sha256:" + bodyHex);
        return String.join("\n", lines)
                .getBytes(StandardCharsets.UTF_8);
    }

    static boolean verifyFullBase64(
            byte[] canonicalBytes,
            ServerKeyPolicy key,
            String receivedSignature) {

        // Full HMAC-SHA256 tag: 32 bytes, 44-char padded Base64.
        if (receivedSignature == null
                || receivedSignature.length() != 44) return false;

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(receivedSignature);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                    .equals(receivedSignature)) {
            return false;
        }

        final byte[] expected;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(key.secret());
            expected = mac.doFinal(canonicalBytes);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                    "HMAC provider/key error", ex);
        }
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

### 8.2 Notes on the Illustrative Code

- `REQUIRED` is a **fixed list from server policy**, ASCII-sorted; it is never derived from client-sent `X-HMAC-Signed-Headers`. `MANIFEST` is both a value checked in HTTP and a line inside the canonical input.
- `readHeaderValues` preserves individual **occurrences** supplied by the adapter, detecting duplicates of signed or signature-control fields even across casing differences. If the HTTP framework already merged them before calling this function, **duplicates cannot be recovered by this snippet**.
- `trimAsciiOws` handles **leading/trailing** SP/HTAB per contract; post-trim validation rejects interior tabs, CR/LF, controls, and non-ASCII. **Do not arbitrarily trim values of other headers**.
- `FORBIDDEN` is a sample set blocking headers that can alter semantics while **unsigned**. In a real system, review additional headers affecting middleware, reverse proxies, frameworks, and endpoints; do not treat these four names as a complete security allowlist.
- `Map.copyOf` returns only the validated value model. Controllers and authorization must not **re-parse the same fields with a different rule**.
- `canonicalBytes` only performs basic target character checks. A dedicated **raw URI parser/route policy** is needed against encoded slashes, query duplicates, path traversal, and gateway/router/authorizer mismatches; the demo does not prove URL safety on its own.
- `verifyFullBase64` only verifies HMAC bytes. Timestamp, nonce, key status/revocation, audience, and authorization must be checked before executing business logic. Never log secrets.

### 8.3 Assembling the Verifier in Practice

```java
// Pseudocode; these interfaces belong to the application, not the JDK.
RawHttpRequest raw = adapter.readAndValidateFraming(httpRequest);

// Adapter must supply individual header occurrences, not losing duplicates.
Map<String, String> signedHeaders =
        SignedHeaderListV1.readHeaderValues(
                raw.ordinaryHeaderOccurrences());

// Key metadata is the source of truth for algorithm/version/audience/principal.
Instant now = clock.instant();
ServerKeyPolicy key = keyStore.findActiveForVerification(
        signedHeaders.get("x-hmac-key-id"), now);
if (key == null) {
    rejectUnauthenticated();
    return;
}

// Parser/route policy extracts exact raw origin-form target at verify point.
// Must guarantee action/resource executed matches signed URL.
String rawTarget = trustedTargetParser.parse(raw).original();
byte[] canonical = SignedHeaderListV1.canonicalBytes(
        raw.method(), rawTarget, raw.rawBody(), signedHeaders, key);

if (!SignedHeaderListV1.verifyFullBase64(
        canonical, key, signedHeaders.get("x-hmac-signature"))) {
    rejectUnauthenticated();
    return;
}

// Timestamp/nonce are already inside signed headers.
if (!timestampPolicy.accepts(
        signedHeaders.get("x-hmac-timestamp"), now)) {
    rejectUnauthenticated();
    return;
}

// Atomic reserve on nonce store shared across replicas.
// Catch infrastructure errors separately -> fail closed, do not treat as fresh nonce.
if (!nonceStore.reserve(
        key.keyId(), signedHeaders.get("x-hmac-nonce"),
        nonceTtlSeconds)) {
    rejectReplay();
    return;
}

// Only after authentication establish principal, then authorize per resource.
AuthenticatedPrincipal principal = identity.fromVerifiedKey(key);
if (!authorization.canCreatePayment(
        principal, raw.resourceTenant(), raw.resourceId())) {
    rejectForbidden();
    return;
}
executeWithIdempotency(
        principal, signedHeaders.get("idempotency-key"), raw);
```

Do not evaluate key `status` based solely on the client-signed timestamp; policy must check **current** status on the server. When the nonce store fails or the clock is untrusted, **do not let the request execute business logic**.

## 9. Versioning the Header List, Key Rotation, and Anti-Downgrade

The signed header list often evolves over time. Upgrade example:

- **SHL-V1:** signs `Content-Type`, `Idempotency-Key`, key ID, nonce, timestamp.
- **SHL-V2:** adds `X-Target-Account` because a new endpoint lets clients send payment destinations via header instead of path/body.

Adding a new field **changes canonical bytes and security conditions**, so never silently mutate SHL-V1 while in use. Create a new version with exact documentation, new golden vectors, and corresponding policy.

### 9.1 Key Rotation Differs from Manifest Changes

| Change | Needs signed header list version change? | Notes |
| --- | --- | --- |
| Rotate secret from `merchant-42:k3` to `k4` | Not necessarily | Keep SHL-V1 if signed fields and canonical rules are unchanged. |
| Add `X-Target-Account` as a new security field | **Should use SHL-V2** | Require signing the new field or change design not to accept it. |
| Change value trimming or header normalization | Yes, if signed bytes change | Immutable per version so legacy clients do not generate mismatched tags. |
| Switch HTTP/1.1 to HTTP/2 with unchanged canonical bytes | Not necessarily | Preserve header semantics and verify at a compatible trust boundary. |
| Switch HMAC-SHA256 to HMAC-SHA512 | Changes algorithm policy; may change protocol version | Full 64-byte tag / 88-char Base64, requires separate tests; no auto-fallback. |
| Add tracing metadata with no security impact | Not necessarily | Safe only if tracing does not determine resource/permissions/behavior. |

### 9.2 Never Try Multiple Signed Header Lists for One Key

Dangerous practice:

```text
try verify with: content-type;x-hmac-key-id;x-hmac-timestamp
if mismatch:    try content-type;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
if mismatch:    try without content-type
```

When a client uses an older key or a request is altered, such a **fallback** opens multiple security contracts simultaneously, some of which may omit critical fields. The server must look up `keyId` to pick **exactly one algorithm, one canonical version, one signed header policy, and one secret record**.

If running V1/V2 in parallel during migration:

1. Provision a **new key ID** for the new version, bound to `SHL-V2` and the new manifest.
2. Keep V1 keys in a time-bounded `VERIFY_ONLY` state for unmigrated clients.
3. Instruct clients to use the right headers for the new version; distribute compatible test vectors for Java/Go/Node/Python.
4. Monitor signature failures, duplicate headers, key usage, and gateway rewriting.
5. Revoke V1 keys/V1 manifest upon expiration; update gateway and all replicas in sync.
6. Reject clients using a V2 key that declare a V1 header list to bypass signing the new field.

**Note:** HMAC key rotation does not automatically revoke business permissions. A valid key only verifies the principal; authorization can revoke `payments:create` at any time.

## 10. Proxies/Gateways and Differences Between HTTP/1.1 and HTTP/2

Production systems typically follow this path:

```mermaid
flowchart LR
    A[Client signs request] --> B[CDN / API Gateway]
    B --> C[HMAC Verifier]
    C --> D[Router / Application]
    D --> E[Authorization]
    E --> F[Business + Storage]
```

Each layer can add, strip, change casing, merge, decode, or interpret headers differently. Hence the **verification point** and the **data-consumption point** must align.

| Issue | Potential failure mode | Handling approach |
| --- | --- | --- |
| Gateway lowercases header names | `Content-Type` becomes `content-type` | Normal if only name casing changed; canonicalizer lowercases upfront. |
| Proxy trims/merges whitespace | Pre-/post-OWS values differ | Use specified trim rule; reject content rewritten outside rules. |
| Duplicate fields merged into comma string | Verifier sees one fake value instead of two occurrences | Reject duplicates at earliest point, test adapter behavior; never trust a `Map` that discards info. |
| `X-HMAC-Nonce` header altered | Nonce no longer matches signed bytes | MAC mismatch; do not try to "fix" via fallback. |
| Gateway auto-adds `Idempotency-Key` | Required signed header not signed by client | Reject; client must generate and sign before sending. |
| `Host`/`:authority` rewritten | If Host is signed, MAC mismatch; if wrong authority used, request may switch audience | Contract pins audience or normalizes authority at proper trust boundary. |
| Proxy alters `Content-Encoding`/body | Client and backend body digests differ | Specify hash point and transforms; SHL-V1 forbids compression. |
| Header acts as bypass (`X-HTTP-Method-Override`) | Application executes action different from signed method | Reject unsupported header or sign/bind per version. |
| `X-Verified-Principal` sent from Internet | Backend may accept spoofed identity | Gateway must strip/overwrite and protect identity propagation channel. |
| HTTP/2 → HTTP/1.1 translation | Pseudo-headers, casing, framing, path/authority change | End-to-end tests across both protocols and ingress point. |

In HTTP/2, wire field names of **ordinary headers** are lowercase, yet you cannot assume values are already canonicalized per contract. HTTP pseudo-headers (`:method`, `:path`, `:authority`, `:scheme`) **are not ordinary HTTP header names** of the sample manifest. Method and raw target have **dedicated lines** in the canonical request; authority is bound via audience metadata. If you wish to sign pseudo-headers, a separate specification accounting for exact HTTP versions and gateway transforms is required.

### 10.1 Verify at the Gateway or Backend?

- **Gateway verification:** the gateway checks the signed list, HMAC, timestamp, and nonce before rewrites, then passes the principal over a trusted channel to the backend. The backend **must still enforce authorization** on the actual resource and ensure the permitted route is what executes.
- **Backend verification:** the gateway must preserve signed header values and raw method/target/body or protect original metadata per contract. Block external callers from reaching the backend directly to bypass the gateway.

**Never accept an ambiguous request and pick whichever interpretation "has a matching signature"**. HMAC verifier and business layer need to use the exact same validated version, especially for headers carrying routing, tenant, role, content type, or idempotency semantics.

## 11. Timestamp, Nonce, and Authorization Beyond Signed Headers

Signing `X-HMAC-Timestamp` and `X-HMAC-Nonce` serves two distinct purposes:

- Timestamp cannot be forged to a "fresh time" by someone lacking the secret while retaining an old valid signature.
- Nonce cannot be altered to another value to evade detection of an already-processed request.

However, **a valid HMAC does not mean the request was never sent before**. The server must:

1. Compare epoch seconds timestamp against a **trusted server clock** per contract window. E.g., ±300 seconds, though this is only an illustrative configuration.
2. Verify HMAC using the secret bound to key ID and **server-side** signed header list/version.
3. Reserve the nonce after valid MAC using an atomic operation in a shared store, e.g., `SET nonce-key 1 NX EX ttl`; reject duplicate nonces.
4. Set nonce TTL long enough to cover **the entire interval the timestamp remains valid**. With a symmetric ±300-second window, duration can reach **600 seconds** from earliest acceptance; add clock-skew and latency margins.
5. **Fail closed** when the clock is untrusted or nonce store fails; never skip anti-replay.
6. Create principal only when authentication passes; **authorization** proceeds to check scope, action, tenant/resource, ownership, and business rules.
7. For transfers/payments, use **business idempotency** alongside nonces: two new requests with different nonces yet the same intent can both be HMAC-authenticated.

For instance, client `merchant-42` can generate a valid HMAC-SHA256 signature for path `/v1/tenants/t-99/payments` if the secret is still its own. If the client lacks permission on tenant `t-99`, authorization must reject (**403** or **404** per policy), even though all five signed headers are valid and the nonce is fresh.

## 12. Signed Header List Test Matrix

Test across **three layers**: header parser/contract, golden canonical/HMAC bytes, and integration across gateway → verifier → router → authorization. Use non-sensitive test keys and a `Clock.fixed` so timestamps do not make tests flaky.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| H01 | All five signed headers present, manifest ordered properly, active key, valid MAC. | Header contract passes; proceed to timestamp/nonce/permission checks. |
| H02 | `Content-Type` sent as `content-type` or `CONTENT-TYPE`. | Same canonical name `content-type`, HMAC unchanged if value unchanged. |
| H03 | Permute wire order of the five headers. | Canonical order remains fixed per manifest; HMAC unchanged. |
| H04 | Add SP/HTAB at **both ends** of `Content-Type` per contract. | Value trimmed to `application/json`; canonical bytes unchanged. |
| H05 | Add tab inside a signed value. | Reject per SHL-V1 printable ASCII policy. |
| H06 | `Idempotency-Key` changes case `payment-001` → `Payment-001` after signing. | MAC mismatch because value is case-sensitive. |
| H07 | Two `Content-Type` headers differing in case appear. | Reject duplicate, do not pick first/last. |
| H08 | Two `X-HMAC-Timestamp` headers, or proxy merges with comma. | Reject ambiguity/format; do not pick an arbitrary timestamp. |
| H09 | Missing `x-hmac-nonce` header despite complete manifest. | Reject missing signed header. |
| H10 | Client declares manifest omitting `idempotency-key` and re-signs with valid secret. | Reject because manifest violates **server policy**. |
| H11 | Client orders names non-ASCII or adds trailing `;`. | Reject because manifest is non-canonical. |
| H12 | Client adds `accept` to manifest disallowed by SHL-V1. | Reject when key/version mandates exact fixed list. |
| H13 | Add `X-HMAC-Algorithm: HmacSHA1` for SHL-V1 key. | Reject forbidden header; do not downgrade algorithm. |
| H14 | Send `X-Tenant-Id: t-99` while signed path is `t-42`. | Reject per contract; do not pick tenant from unsigned header. |
| H15 | `Content-Type` changed from JSON to form after signing. | MAC mismatch or format rejection before body parsing. |
| H16 | Client sends `Content-Encoding: gzip` under forbidding contract. | Reject; prevent ambiguous body hash changes. |
| H17 | Pass `Content-Length` modified when gateway reframes request. | Omit framing from manifest; HTTP ingress still validates framing safely. |
| H18 | `X-HMAC-Signature` appears twice. | Reject duplicate control field before MAC verification. |
| H19 | `X-HMAC-Signed-Headers` altered after signing. | Manifest policy mismatch or MAC mismatch; reject altered subset. |
| H20 | Header value contains CRLF/obs-fold/NUL. | Reject before building canonical bytes. |
| H21 | Proxy changes signed header value outside normalization rules. | MAC mismatch, do not arbitrarily fall back/collapse. |
| H22 | HTTP/2 → HTTP/1.1, header name case changes, value preserved. | Identical canonical bytes; verify per contract. |
| H23 | Backend trusts client-sent `X-Verified-Principal`. | Blocked by gateway trust boundary, no authorization bypass. |
| H24 | Valid HMAC but raw URI path/query rewritten by gateway. | HMAC fails if target differs; or verify at ingress and protect routing semantics. |
| H25 | Timestamp too old/too far in future despite valid signed list and MAC. | Request rejected. |
| H26 | Replay same request/nonce on two replicas concurrently. | Only one atomic nonce reserve succeeds. |
| H27 | Nonce store fails or verifier clock loses reliability. | Fail closed, zero side effects. |
| H28 | Key revoked despite signed headers and MAC matching old secret. | Authentication fails per current key status. |
| H29 | Client has valid HMAC yet unauthorized to create payment for other tenant. | Authentication passes; authorization rejects. |
| H30 | Two valid requests with different nonces yet same idempotency key/intent. | Idempotency prevents duplicate side effects. |
| H31 | Java, Go, and Node/Python use the same header/body golden vector. | Identical manifest, canonical bytes, raw HMAC tag, and Base64. |
| H32 | SHL-V2 key intentionally signs `X-Target-Account` too, yet client declares SHL-V1. | Reject per version metadata; do not try both lists. |

### What Should a Golden Vector Contain?

A quality vector should contain:

- **Raw method/target** and raw body bytes; body hashing rule, including UTF-8 JSON/empty body.
- List of original **header occurrences**, casing, OWS, and all rejected headers.
- **Server-side expected signed header names**, ASCII order, and manifest string.
- **Canonical header lines**, exact lowercase names/values, line count/trailing LF rule.
- Canonical request bytes, test secret, HMAC algorithm, raw tag bytes, and expected Base64.
- Policy key/version/audience, timestamp/nonce, key state, and authorization outcome if running integration tests.

Do not just test "sign and verify with the same function", because client and server might share the same normalization bug. Cross-check **two independent implementations** and test live through the gateway/HTTP framework.

## 13. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Client decides which headers are signed | Can drop critical fields yet still build a valid MAC with its own secret. | Server pins manifest per key/version/endpoint, rejects subsets. |
| Signing only the name list, not values | Header values can be altered without affecting signature. | Put each canonical `name:value` into MAC and sign manifest. |
| Signing all present headers | Proxies/tracing adding/removing headers break MAC. | Pick fields needing protection, forbid unsigned security-meaningful fields. |
| Using merged `Map<String,String>` | Fails to catch duplicates, first/last-wins may diverge. | Inspect individual occurrences at ingress. |
| Lowercasing header values too | Corrupts tokens/idempotency keys, may alter resource semantics. | Lowercase only names; values follow dedicated policies. |
| Arbitrary Unicode trimming / collapsing internal spaces | Alters signed bytes or value meaning from client. | Edge SP/HTAB OWS rule; preserve or reject the rest. |
| Trusting client-sent `X-Forwarded-Host`/`X-Verified-Principal` | Spoofs destination/identity and bypasses trust boundary. | Gateway strips/overwrites, backend trusts only protected internal channel. |
| Omitting timestamp/nonce from signature | Replay-protection fields can be altered without invalidating MAC. | Require signing both and enforce window/nonce store. |
| Not binding key to algorithm/version | Client can pick weak/downgrade format or verifier falls back. | Server-side key policy: one key → one allowed contract. |
| Assuming valid HMAC equals valid authorization | Client holding secret signs requests targeting other tenants. | Authorize by principal, action, and actual resource. |

## 14. Practice Scenario: Dropping One Header Creates Risk

A payment API published SHL-V1, requiring signing `Idempotency-Key`, `Content-Type`, key ID, nonce, and timestamp. While optimizing an SDK, a developer changes the manifest to:

```text
content-type;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
```

The SDK still produces a valid HMAC if the server computes MAC over the **client-declared list**. Meanwhile, a proxy adds `X-HTTP-Method-Override: DELETE` and the backend allows this header to switch methods at the routing layer.

**Task:** Identify the flaws, fix the design, and propose tests.

**Analysis:**

1. **First flaw:** The server delegated control over the signed header set to the client. Consequently, HMAC fails to protect `Idempotency-Key`, allowing middleware to handle retries differently from signed intent. Pin the **exact SHL-V1 manifest** in server metadata and reject lists missing fields.
2. **Second flaw:** `X-HTTP-Method-Override` can cause the backend to execute `DELETE` while the canonical request signed method `POST`. SHL-V1 must forbid that header; if the API requires method override, create a new contract signing and controlling the executed method semantics.
3. **Reading headers properly:** The HTTP adapter must detect duplicate security headers without ambiguous merging/collapsing. Lowercase names, trim OWS per policy, preserve meaningful values.
4. **No bypass because "MAC is still valid":** Verify signatures per **server policy** and check actual method/URI/body. Signing sufficient fields does not replace authorization.
5. **Anti-replay and duplicate payment prevention:** Timestamp and nonce are signed, yet still require time window checking, atomic nonce reservation, and business idempotency.
6. **Critical tests:** send a manifest missing `idempotency-key`; send duplicated `Content-Type`/`X-HMAC-Nonce`; send `X-HTTP-Method-Override`; alter idempotency key after signing; route through HTTP/2 gateway and confirm zero unauthorized side effects.

### Self-Check Questions

1. How does the signed header list differ from canonical header lines?
2. Why are `Content-Type` and `content-type` the same name whereas `Payment-001` differs from `payment-001` in value?
3. If a client holds the secret, why must it not be allowed to shorten the signed header list?
4. Why should the manifest be included in HMAC bytes or immutably pinned to a canonical format version?
5. Why is `X-HMAC-Signature` excluded from the signed field list in the sample contract?
6. If `X-HMAC-Signed-Headers` does not appear inside the five required names, how is it protected?
7. Why is a duplicate `Content-Type` more dangerous than uppercase/lowercase header names?
8. When may OWS be trimmed? Why not collapse multiple internal spaces in values?
9. Why not mechanically sign `Content-Length` in systems with proxies/gateways?
10. If a server uses `X-Tenant-Id` to select a resource, how must the signed list and authorization checks adapt?
11. If a key is verify-only or revoked, is a valid signature enough to pass authentication?
12. When two fresh requests have different nonces yet the same payment intent, what does a signed `Idempotency-Key` achieve and what else is needed?
13. For HTTP/2 pseudo-headers `:authority`/`:path`, why not treat them as ordinary signed headers by default?
14. Which elements must appear in a golden vector to pinpoint discrepancies across Java, gateway, and backend?

**Remember:** The **signed header list** is an explicit commitment specifying **which header names and which values are protected by HMAC**. Use ASCII lowercase names, deterministic sorting, bounded value canonicalization, duplicate/obs-fold rejection, server-side manifest pinning per key/protocol, and **no fallback** to shortened lists. Signatures must still cover method, URI, and body per contract; timestamp/nonce prevent replay, key rotation manages secrets, proxies/gateways must preserve semantics, and **authorization always checks permissions on the real resource** after authentication.
