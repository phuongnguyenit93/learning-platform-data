# Reading the Authorization Header

## 1. Why Is Reading the Authorization Header a Critical Security Step in a Custom Authentication Filter?

When a client calls an API using **HMAC with a shared secret**, the request typically carries an **authentication directive**: which credential the client is using, which signing contract version, which timestamp/nonce, and the final HMAC value. A familiar place to carry this information is the HTTP **`Authorization` header**.

Learning example:

```http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Idempotency-Key: pay-903
Authorization: HMAC version="1", clientId="merchant-42", keyId="key-2026-b", timestamp="1790000020", nonce="QEFCQ0RFRkdISUpLTE1OTw", signature="BIDLsx2PdbdEYe4oQWGE95T1PDrFhPsKSYNLOS5PJUo"

{"paymentId":"p-903","amount":125000,"currency":"VND"}
```

For this request to become a **verified principal**, the server cannot merely call `request.getHeader("Authorization")` and split the string on commas. It must identify **exactly one header**, parse it according to a **versioned authentication contract**, bind the `clientId/keyId` selectors into the HMAC input, select the right shared secret, verify the **raw HMAC bytes**, check time/nonce, and only then place the identity into Spring Security's `SecurityContext`.

Mistakes during **header reading** can cause:

- Confusing **HMAC, Basic, and Bearer** when an API supports multiple authentication schemes.
- **Header smuggling/ambiguity** when multiple `Authorization` fields exist and gateway vs. application pick different values.
- Selecting the wrong key ID/client ID due to ambiguous parsing, commas inside quoted strings, or differing whitespace.
- Failing to sign `version/clientId/keyId`, allowing an attacker to influence credential selection.
- Returning authentication success based on a syntactically valid header instead of verifying the MAC.
- Setting `SecurityContext` prematurely, bypassing anti-replay or skipping resource authorization.
- Leaking raw signatures, access key IDs, or sensitive details when logging the full `Authorization` header.

The lesson **Reading the Authorization Header** belongs to the **Custom authentication filter** chapter in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module's scope is HTTP request authentication with an HMAC shared secret and canonical method/URI/headers/body, anti-replay via timestamp/nonce, key rotation management, proxy/gateway testing, and separating authentication from authorization. Accordingly, header reading connects to the **entire HTTP HMAC pipeline**, while keeping the focus on **API contract, parsing, and Spring Security integration points**.

You should be able to:

- Distinguish the **`Authorization`** field name from the **authentication scheme** inside the field's value.
- Know why `getHeader()` is insufficient to protect against duplicated headers.
- Read and validate an HMAC authorization value using a **strict grammar**; never use `split(",")`, `contains("HMAC")`, or out-of-contract tolerant parsers.
- Design a canonical request that **signs version, clientId, keyId, timestamp, nonce**, and body semantics while **never signing the output signature itself**.
- Build a Java 17 parser/filter using Spring Security Servlet/`OncePerRequestFilter` that grants a principal only after the verifier returns success.
- Handle **401 vs. 403 vs. 503**, other schemes, proxy rewrites, nonces, and key rotation.
- Verify with independent golden SHA-256/HMAC-SHA256 bytes, negative cases, and integration tests.

**Core principle:** A header carries only an **untrusted claim**. The parser clarifies syntax, the HMAC verifier verifies the claim, anti-replay restricts it to single use, and authorization decides which actions are allowed.

## 2. `Authorization` in HTTP: Field Name, Scheme, and Credentials

### 2.1. Do Not Equate Header Name with Authentication Method

Examples sharing the same **header name** yet having **different semantics**:

```http
Authorization: Basic dXNlcjpwYXNz
Authorization: Bearer eyJhbGciOi...
Authorization: HMAC version="1", clientId="merchant-42", keyId="key-2026-b", timestamp="1790000020", nonce="QEFCQ0RFRkdISUpLTE1OTw", signature="BIDLsx2PdbdEYe4oQWGE95T1PDrFhPsKSYNLOS5PJUo"
```

In the HTTP authentication framework, the **auth-scheme** (such as `Basic`, `Bearer`) specifies how credentials are interpreted. Scheme names are **case-insensitive**, whereas parameter formats and value casing depend on the **scheme's contract**. The HMAC scheme in this lesson is a **custom learning protocol**, **not** a universal standard syntax automatically supported by every gateway or Spring Security.

Never do this:

```java
// WRONG: merely checking for substring "HMAC" in any header value.
if (authorization.contains("HMAC")) {
    securityContext.setAuthenticated(true);
}
```

Nor should you share one parser across Bearer/JWT and HMAC and guess what `signature` means. An HMAC-only endpoint must **reject unsupported schemes**; if multiple mechanisms exist, configure **explicit SecurityFilterChain/request matchers** with no silent downgrade from Bearer to HMAC or vice versa.

### 2.2. An `Authorization` Field Is Not Automatically Trusted

```text
HTTP request
  ├─ Method + raw URI + body            (client/proxy input)
  ├─ Authorization: HMAC ...            (client input)
  │    ├─ version       (untrusted)
  │    ├─ clientId      (untrusted selector)
  │    ├─ keyId         (untrusted selector)
  │    ├─ timestamp     (untrusted, later signed)
  │    ├─ nonce         (untrusted, later signed)
  │    └─ signature     (untrusted tag to compare)
  └─ X-Idempotency-Key                   (business identifier to sign)

Parser → Credentials(untrusted)
Lookup → Secret and owner from trusted store
MAC + time + atomic nonce → VerifiedPrincipal
Authorization → permit/deny resource action
```

In particular, `clientId` and `keyId` are **not proof** of identity. They help the server look up the right credential, while the verified owner must come from the **trusted credential record** after MAC and freshness pass.

### 2.3. Header Names Are Case-Insensitive; Values Follow Their Contract

Equivalent HTTP header names:

```http
Authorization: HMAC ...
authorization: HMAC ...
AUTHORIZATION: HMAC ...
```

The server must read the `Authorization` field **case-insensitively**, conforming to HTTP/1.1 and HTTP/2/3. However, never arbitrarily lowercase the entire value:

```text
HMAC vs hmac            : scheme names case-insensitive
clientId vs clientid    : parameter names per V1 grammar
merchant-42 vs Merchant-42 : client ID case-sensitive per V1
key-2026-b vs KEY-2026-B : KeyId case-sensitive per V1
Base64url tag             : case-sensitive bytes/text
```

If a proxy alters the casing of `clientId`/`keyId` or the Base64url signature, the server may select the wrong key or see a MAC mismatch. Valid lowercasing of **header names** does not imply lowercasing **header values** is valid.

### 2.4. The Header Is Operationally Sensitive Input

An `Authorization` header can contain a Bearer token or MAC signature; in this HMAC scheme it **does not carry the raw shared secret**, yet raw tags and metadata are sensitive for logging, troubleshooting, traffic correlation, or replay within the freshness window. **Never log the full Authorization header**, never echo it back to the client in errors, never add it as a metric label, and never write it into access logs, trace baggage, or exception `toString()`.

If a client sends the raw secret instead of a signature inside `Authorization`, that is a **different and dangerous protocol design**; this lesson's HMAC header carries only selectors/nonce/timestamp/tag, never the secret.

## 3. Threat Model When Reading `Authorization`

### 3.1. Duplicated Headers: `getHeader()` Can Pick One Value

Malicious request:

```http
Authorization: HMAC version="1", clientId="merchant-42", keyId="key-2026-a", timestamp="1790000020", nonce="QEFCQ0RFRkdISUpLTE1OTw", signature="6fkOmJSyLX1T-nTZn51okmf5AM-ihQ7uX8V-vCATqWY"
authorization: Bearer attacker-controlled-value
```

A gateway might pick the **first value**, a backend might pick the **last value**, or a reverse proxy might coalesce them into one comma-separated field. Result: gateway and backend may **authenticate different credentials for the same request**.

In Servlet, `request.getHeader("Authorization")` normally returns **one** value when multiple occurrences exist; it does not enforce that the field appears **exactly once**. Using `request.getHeaders("Authorization")` to inspect the number of **still-visible** values is an important step.

**Mandatory limitation:** if a proxy/gateway **already merged, dropped, or normalized** duplicated headers before the Servlet receives the request, the application cannot recover the original occurrence count. Thus **ingress must reject duplicates prior to coalescing**; the filter then re-checks visible values and strict grammar, creating defense in depth.

### 3.2. Never Split on Commas Generically

Custom Authorization schemes may use comma-separated auth parameters. However, **HTTP quoted strings** can contain commas or escapes in protocol variants that allow them:

```http
Authorization: Something name="alpha,beta", token="..."
```

Code like:

```java
// WRONG for a generic Authorization auth-param parser.
String[] parts = rawAuthorization.split(",");
```

does not understand quoted strings/escaping, cannot distinguish multiple credentials, and tends to handle duplicate parameters by **overwriting a Map**. The safe approach for this lesson is **defining a very narrow V1 grammar**: fixed parameter order, six double-quoted ASCII fields, **no commas/quotes/escapes allowed in values**, fixed separators. An anchored regular expression can parse **this exact narrow contract**, yet must **not** be claimed as a general parser for all HTTP auth-params.

If a production product needs arbitrary parameter order, BWS/OWS, and full quoted-pairs, write or use a **reviewed state-machine parser**, reject duplicates/unknown params, and test the grammar independently. **Never silently loosen the grammar** with `trim()`, `split(",")`, or picking the "first valid parameter."

### 3.3. CRLF, obs-fold, Unicode, and Whitespace

Inputs that must be rejected under the lab contract:

- Header values containing `\r` or `\n`, including header injection attempts; HTTP servers/gateways should block at parse layer.
- Tabs, unusual repeated spaces, OWS in positions not defined by the grammar, or unquoted parameters.
- Unicode confusables, zero-width spaces, or full-width punctuation in IDs/parameter names.
- Failing to distinguish `clientId` from `clientid` when the contract fixes exact spelling.
- Duplicate/unknown parameters; never allow an attacker to send `keyId="A", keyId="B"` and pick one.
- Overly long values causing regex CPU/heap stress or bloating logs/metrics.
- Non-canonical Base64url or values containing `=` padding or `+`, `/` characters under V1's no-padding policy.

**Layer distinction:** a servlet container may strip leading/trailing OWS from header values per HTTP parsing rules; the parser validates only the **post-container** representation, so document allowed ingress normalizations and test raw-wire behavior directly when defending against ambiguity.

### 3.4. Never Fix Protocol Bugs with "Tolerant" Parsing

A system might be tempted to accept all of these simultaneously:

```http
Authorization: HMAC keyId=abc,signature=xyz
Authorization: HMAC keyId="abc", signature="xyz"
Authorization: hmac Signature="xyz", KeyId="abc"
```

If all are accepted without explicit versioning/grammar, signers and verifiers across languages/gateways easily diverge. **An exact, versioned, testable contract** is far better than "guessing" what the client sent. When migration is needed, use designed protocol versions and capability negotiation—never try old and new parsers sequentially when HMAC fails.

## 4. The Lesson's `Authorization: HMAC ...` Contract

### 4.1. Intentionally Strict V1 Grammar

This lesson defines **`HTTP-HMAC-AUTHZ-HDR-V1`** (an illustrative protocol). **One** valid `Authorization` header has the **exact** structure:

```text
HMAC version="1", clientId="<id>", keyId="<id>", timestamp="<epochSeconds>", nonce="<base64url22>", signature="<base64url43>"
```

Example:

```http
Authorization: HMAC version="1", clientId="merchant-42", keyId="key-2026-b", timestamp="1790000020", nonce="QEFCQ0RFRkdISUpLTE1OTw", signature="BIDLsx2PdbdEYe4oQWGE95T1PDrFhPsKSYNLOS5PJUo"
```

Interpretation:

| Parameter | Syntax | Trust / Meaning |
| --- | --- | --- |
| `version` | Literal `"1"` | Selects canonicalization contract, **MAC-bound** |
| `clientId` | ASCII `[A-Za-z0-9._-]{1,64}` | Untrusted selector; owner must be verified |
| `keyId` | ASCII `[A-Za-z0-9._-]{1,64}` | Untrusted credential version selector |
| `timestamp` | Canonical positive epoch seconds, ≤19 digits fitting signed long | Signed, compared against trusted server clock |
| `nonce` | 16 raw bytes → **22-char** Base64url, no padding | Signed, used for atomic anti-replay |
| `signature` | 32 raw HMAC-SHA256 bytes → **43-char** Base64url, no padding | HMAC output; **never put tag into signed input** |

**Lexical rules of V1:** **exactly one ASCII SP** between scheme and `version`; separators are `", "`; parameter names and order are **fixed** as shown; every value is enclosed in ASCII `"` quotes and contains no quotes, escapes, or commas. The `HMAC` scheme token is **case-insensitive**, while parameter names and values are **case-sensitive** per contract. No extension parameters exist in V1.

This protocol is **stricter than general HTTP auth-params** to eliminate ambiguity in the lab and enable reproducible golden vectors. A non-conforming client must receive an authentication error; the server never "fixes" the header for the client.

### 4.2. What Does the Canonical Input Sign?

In `HTTP-HMAC-AUTHZ-HDR-V1`, the signer signs the fields **parsed from Authorization**:

```text
auth-version:1
client-id:merchant-42
key-id:key-2026-b
timestamp:1790000020
nonce:QEFCQ0RFRkdISUpLTE1OTw
```

Together with method, path/query, trusted external authority, Content-Type, `X-Idempotency-Key`, and exact body SHA-256.

**Never sign the raw `Authorization` header including signature**, because that creates a circular dependency: computing the signature would require already knowing the signature. Instead, take **the MAC-bound parameters** as canonical components, compute the tag, and place the tag into the `signature` parameter.

If another protocol chooses to sign the raw Authorization header **excluding signature**, byte slicing, quotes, whitespace, and ordering must be specified with extreme precision and defended against parser disagreement. This lesson uses parsed canonical fields to shrink the confusion surface.

### 4.3. HTTP Request Contract Outside Authorization

```http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Idempotency-Key: pay-903
Authorization: HMAC version="1", clientId="merchant-42", keyId="key-2026-b", timestamp="1790000020", nonce="QEFCQ0RFRkdISUpLTE1OTw", signature="BIDLsx2PdbdEYe4oQWGE95T1PDrFhPsKSYNLOS5PJUo"

{"paymentId":"p-903","amount":125000,"currency":"VND"}
```

V1 assumptions:

1. Only route `POST /v1/payments?currency=VND`, UTF-8 JSON, fixed external authority `api.example.test`. This is **fixture-specific**; production needs contracts for all routes/methods.
2. `Authorization`, `Content-Type`, and `X-Idempotency-Key` are **singleton fields**; reject duplicates at ingress before coalescing.
3. `X-Idempotency-Key` is MAC-bound as an exact ASCII value; never automatically change it when a client retries with a new key.
4. Canonical request has **13 lines** joined by UTF-8 LF `0x0A`, **no trailing LF**; canonical field names are lowercase.
5. Body SHA-256 hash is computed on **exact body bytes**, never re-parsing/re-serializing JSON. The HTTP adapter must pass identical bytes to the verifier and business handler.
6. Trusted authority is determined by ingress/trusted routing, never trusting caller-set `X-Forwarded-Host`.
7. Server looks up one credential by environment/clientId/keyId, checks owner/status/algorithm/validity, MAC, freshness, and nonce; **never try-all secrets**.
8. Verified principal is issued only after all checks pass; scope/action/resource `authorization` remains a separate step.

### 4.4. Processing Flow Sequence

```mermaid
flowchart TD
    A["Public HTTP request"] --> B{"Ingress: duplicate Authorization, framing, limits?"}
    B -- "Invalid" --> X["Reject - no business side effects"]
    B -- "Valid" --> C["Servlet getHeaders Authorization: exactly one visible value"]
    C --> D{"Strict HMAC V1 grammar + canonical Base64url?"}
    D -- "Invalid" --> X
    D -- "Valid" --> E["Credential selectors (UNTRUSTED)"]
    E --> F["Lookup exact client+key in trusted environment"]
    F --> G{"Key owner/state/algorithm valid?"}
    G -- "No" --> Y["Generic auth failure"]
    G -- "Yes" --> H["Canonical HMAC of method/URI/headers/body"]
    H --> I{"Raw HMAC constant-time comparison?"}
    I -- "No" --> Y
    I -- "Yes" --> J["Signed timestamp freshness + shared atomic nonce claim"]
    J --> K{"Accepted once?"}
    K -- "No" --> Y
    K -- "Yes" --> L["VerifiedPrincipal -> Spring SecurityContext"]
    L --> M{"Authorization scope/resource?"}
    M -- "No" --> Z["403/404 by policy, no effect"]
    M -- "Yes" --> N["Tenant-scoped idempotency + business transaction"]
```

## 5. Reading the Header Properly in Servlet/Spring Security

### 5.1. `getHeader()` vs. `getHeaders()`

```java
// Insufficient to conclude Authorization appeared exactly once:
String value = request.getHeader("Authorization");

// Better: inspect all values visible at the Servlet boundary.
Enumeration<String> values =
    request.getHeaders("Authorization");
```

If `Enumeration` is empty: protected endpoint lacks credentials → **authentication fails**. If more than one value exists: **reject**; never pick first/last. If one value exists yet looks coalesced or violates V1 grammar: **reject**.

`request.getHeaderNames()` can be used for stats/debugging field names, yet cannot recover raw duplicate occurrences already merged by a proxy/container. Blocking ambiguity **must start at trusted HTTP ingress**.

### 5.2. Never Use `substring(5)` Without Checking Scheme and Spacing

Wrong code:

```java
String raw = request.getHeader("Authorization");
String credentials = raw.substring(5).trim();
// "Basic", "Bearer", empty, or malformed will be misinterpreted.
```

A proper parser validates the **entire** header value, scheme, and grammar; never slice strings by fixed offset before verifying shape. Calling `trim()`, `replaceAll("\\s+", " ")`, or `toLowerCase()` across the **whole header** before parsing can alter client/key IDs or MAC text.

V1 chooses **strict parsing**; if the header is malformed, return a consistent failure. Never return an empty object and let the filter call `chain.doFilter()` so the request continues as anonymous on an HMAC-required endpoint.

### 5.3. Error Semantics and `WWW-Authenticate`

| Situation | Handling at Authentication Boundary | Notes |
| --- | --- | --- |
| Missing Authorization on HMAC-required route | `401 Unauthorized` | May include challenge for custom scheme |
| Basic/Bearer scheme on HMAC-only route | `401` / reject per policy | No fallback to another scheme |
| Duplicate/malformed Authorization | Reject (typically `401` or `400` per API contract) | Do not disclose credential/owner details |
| Unknown ClientId/KeyId, revoked key, bad HMAC | generic `401` | Avoid username/key enumeration |
| Stale/future timestamp or replayed nonce | generic `401` | Keep internal error classification/rate limits |
| Credential/nonce/KMS store unavailable | `503 Service Unavailable` or explicit failure policy, **fail-closed** | Never let through during outage |
| Valid HMAC/nonce, missing permission/resource scope | `403 Forbidden` or `404` per policy | This is **authorization**, not bad signature |
| Retry with same idempotency key but different business intent | Conflict, typically `409` | Only after authentication/authorization |

You may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="api"
Cache-Control: no-store
```

This is an **illustrative challenge for the custom scheme**, leaking no secret, expected nonce, or HMAC result. If an organization does not use this `HMAC` challenge, document the API contract for clients; never send a Bearer challenge on an HMAC-only endpoint.

### 5.4. Safe Logging When Diagnostics Are Needed

**Never log:**

```text
request.getHeader("Authorization")    // full credential fields/tag
raw shared secret or secretRef decrypt response
full X-Signature or HMAC tag
body containing payment/card/bank details
byte[] canonical request containing sensitive data
```

**May log with access control:** request/trace ID, parse error code, supported scheme, masked key version ID, verified client ID **post-HMAC**, credential lookup latency, nonce replay count, and internal auth failure reason. Pre-auth claimed client/key IDs must be validated, rate-limited, and cardinality-capped—never used as unbounded metric labels.

## 6. Independent Golden SHA-256/HMAC-SHA256 Vectors

### 6.1. Exact Body and Canonical Request

Exact UTF-8 JSON body fixture (no trailing LF):

```json
{"paymentId":"p-903","amount":125000,"currency":"VND"}
```

- Body length: **54 bytes**.
- `SHA-256(body)` lowercase hex: `6c4c3379ec4ee31ee77e54f53acff7099c2e5203ecb6c3eea8e5c3a04523a4ee`.
- Test nonce is 16 bytes `40..4f`, Base64url no-padding encoded `QEFCQ0RFRkdISUpLTE1OTw`.
- Test timestamp `1790000020` used with fixed clock `1790000000` (20 seconds ahead within 30s future tolerance).
- Canonical request consists of **13 lines / 304 UTF-8 bytes** for both key A and B.

Canonical request for key B:

```text
HTTP-HMAC-AUTHZ-HDR-V1
POST
/v1/payments
currency=VND
authority:api.example.test
content-type:application/json
auth-version:1
client-id:merchant-42
key-id:key-2026-b
timestamp:1790000020
nonce:QEFCQ0RFRkdISUpLTE1OTw
idempotency-key:pay-903
6c4c3379ec4ee31ee77e54f53acff7099c2e5203ecb6c3eea8e5c3a04523a4ee
```

To build input A, replace only the line `key-id:key-2026-b` with `key-id:key-2026-a`. Do not re-normalize path/query/body.

### 6.2. Two Key Sets and Expected Tags

Test secrets are **public test data**, never to be used as production credentials:

```text
Key A ID = key-2026-a
Key A 32-byte secret hex (00..1f):
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Key B ID = key-2026-b
Key B 32-byte secret hex (20..3f):
202122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f
```

| Golden vector | Canonical bytes | Raw HMAC-SHA256 hex | Base64url no-padding (43 chars) |
| --- | --- | --- | --- |
| **A**: `key-2026-a` + secret A | 304 | `e9f90e9894b22d7d53fa74d99f9d689267f900cfa2850eee5fc57ebc2013a966` | `6fkOmJSyLX1T-nTZn51okmf5AM-ihQ7uX8V-vCATqWY` |
| **B**: `key-2026-b` + secret B | 304 | `0480cbb31d8f75b74461ee28416184f794f53c3ac584fb0a49834b392e4f254a` | `BIDLsx2PdbdEYe4oQWGE95T1PDrFhPsKSYNLOS5PJUo` |

These values were computed **independently** of the Java implementation in later sections. Golden vectors prevent common-mode bugs where both signer and verifier make the same mistake (e.g., **omitting key ID from canonical input**) while `sign() == verify()` still accidentally passes.

**Never use fixture timestamps/nonces in real requests.** Every attempt needs a fresh CSPRNG nonce, valid timestamp, and fresh HMAC. A replay store will reject a second request using the same nonce within the same verified client namespace, even when both keys A and B remain accepted during overlap. To test both vectors purely cryptographically, skip nonce claiming or use isolated stores **in tests only**.

### 6.3. Why Can a Correctly Parsed Header Still Fail HMAC?

Consider three cases:

```text
1. Authorization has grammatically valid clientId/keyId,
   but body amount was altered after signing
   -> MAC mismatch.

2. Authorization has grammatically valid version/keyId,
   but client signed with secret A while claiming KeyId B
   -> looks up exact B, MAC mismatch; NEVER tries A.

3. Authorization has a valid HMAC tag for key B,
   but timestamp is stale or nonce is already claimed
   -> authentication rejected; never reaches business logic.
```

Therefore the parser must **not** return a successful `Authentication`. It returns only **unauthenticated parsed credentials**.

## 7. Java 17: `HmacAuthorizationHeaderV1` Reading Exactly One Header

### 7.1. Choosing a Strict Parser Over a Generic Parser

This class is a **parser for the exact narrow grammar in Section 4**, not a general library for all HTTP `Authorization` headers. It uses `Matcher.matches()` with start/end anchors and **six fixed-order named parameters**. The scheme token is accepted case-insensitively; all values preserve casing. Strings with leading/trailing whitespace, duplicate parameters, missing quotes, extra fields, or unsupported versions are rejected.

`getHeaders("Authorization")` inspects values **still visible to the servlet**. If a proxy already coalesced/dropped a duplicate before the Servlet, raw-wire HTTP ingress must catch it.

### 7.2. Class `HmacAuthorizationHeaderV1.java`

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Base64;
import java.util.Enumeration;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.security.authentication.BadCredentialsException;

public final class HmacAuthorizationHeaderV1 {
    private static final int MAX_HEADER_CHARS = 768;

    // V1 CONTRACT:
    // - Scheme HMAC case-insensitive.
    // - Exactly one ASCII SP after scheme.
    // - Six quoted parameters in this exact order.
    // - Exactly ", " between pairs.
    // - No comma, quote, backslash or whitespace in values.
    // - Exact parameter names, case-sensitive.
    //
    // Not an RFC-general auth-param parser!
    private static final Pattern HEADER_V1 = Pattern.compile(
        "\\A(?i:HMAC) version=\"1\", "
      + "clientId=\"([A-Za-z0-9._-]{1,64})\", "
      + "keyId=\"([A-Za-z0-9._-]{1,64})\", "
      + "timestamp=\"([1-9][0-9]{0,18})\", "
      + "nonce=\"([A-Za-z0-9_-]{22})\", "
      + "signature=\"([A-Za-z0-9_-]{43})\"\\z"
    );

    // PARSED credentials are not an authenticated principal.
    public record Credentials(
        String version,
        String clientId,
        String keyId,
        String signedTimestamp,
        String nonceB64url,
        String signatureB64url
    ) {}

    private HmacAuthorizationHeaderV1() {}

    public static Credentials parseExactlyOne(
            HttpServletRequest request) {
        Enumeration<String> values =
            request.getHeaders("Authorization");

        if (values == null || !values.hasMoreElements()) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials");
        }

        String headerValue = values.nextElement();
        if (values.hasMoreElements()) {
            // NEVER select first/last among duplicate fields.
            throw new BadCredentialsException(
                "Invalid HMAC credentials");
        }
        return parseHeaderValue(headerValue);
    }

    public static Credentials parseHeaderValue(
            String authorizationValue) {
        if (authorizationValue == null
                || authorizationValue.length() > MAX_HEADER_CHARS
                || authorizationValue.indexOf('\r') >= 0
                || authorizationValue.indexOf('\n') >= 0) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials");
        }

        Matcher match = HEADER_V1.matcher(
            authorizationValue);
        if (!match.matches()) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials");
        }

        String timestamp = match.group(3);
        try {
            // Reject values outside signed long range, even
            // if they pass the 19-digit lexical grammar.
            Long.parseLong(timestamp);
        } catch (NumberFormatException overflow) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials", overflow);
        }

        String nonce = match.group(4);
        String tag = match.group(5);
        strictBase64url(nonce, 22, 16);
        strictBase64url(tag, 43, 32);

        return new Credentials(
            "1",
            match.group(1), // clientId
            match.group(2), // keyId
            timestamp,
            nonce,
            tag
        );
    }

    public static byte[] strictBase64url(
            String encoded,
            int expectedTextLength,
            int expectedBytes) {
        if (encoded == null
                || encoded.length() != expectedTextLength
                || !encoded.matches("[A-Za-z0-9_-]+")) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials");
        }

        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException badBase64) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials", badBase64);
        }

        // Enforce no padding, correct pad bits and unique
        // canonical representation, not merely decodability.
        String canonical = Base64.getUrlEncoder()
            .withoutPadding().encodeToString(decoded);
        if (decoded.length != expectedBytes
                || !canonical.equals(encoded)) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials");
        }

        return decoded;
    }
}
```

### 7.3. What Security Purpose Does Each Part of the Parser Serve?

| Component | Security Purpose |
| --- | --- |
| `getHeaders` and checking `hasMoreElements` | Never pick one among multiple visible Authorization values |
| `MAX_HEADER_CHARS` | Bounds memory/regex work and avoids logging huge inputs |
| `\\A...\\z` and `matches()` | Entire value must match contract; rejects trailing garbage |
| `(?i:HMAC)` | Scheme token is case-insensitive **without lowercasing values** |
| Fixed parameter order/names | Eliminates ambiguous first/last/unknown param/escaping |
| `Long.parseLong` after lexical pattern | Rejects timestamp overflow |
| Strict Base64url regex + re-encode | Rejects padding, standard alphabet, and noncanonical pad bits |
| `BadCredentialsException` | Parse failure is an authentication failure; grants no principal |

**Never use parsed credentials to build `SecurityContext` directly.** Having `clientId="merchant-42"` and `keyId="key-2026-b"` does not prove the sender knows the corresponding secret.

### 7.4. Inputs That Must Be Rejected

```http
Authorization: Bearer abc
Authorization: Basic Zm9vOmJhcg==
Authorization: HMAC clientId="merchant-42", keyId="key-2026-b"
Authorization: HMAC version="2", clientId="merchant-42", keyId="key-2026-b", timestamp="1790000020", nonce="QEFCQ0RFRkdISUpLTE1OTw", signature="BIDLsx2PdbdEYe4oQWGE95T1PDrFhPsKSYNLOS5PJUo"
Authorization: HMAC version="1", keyId="key-2026-b", clientId="merchant-42", timestamp="1790000020", nonce="QEFCQ0RFRkdISUpLTE1OTw", signature="BIDLsx2PdbdEYe4oQWGE95T1PDrFhPsKSYNLOS5PJUo"
Authorization: HMAC version="1", clientId="merchant-42", keyId="key-2026-b", keyId="evil", timestamp="1790000020", nonce="QEFCQ0RFRkdISUpLTE1OTw", signature="BIDLsx2PdbdEYe4oQWGE95T1PDrFhPsKSYNLOS5PJUo"
```

None of these match V1 grammar. Do not add a `catch` block that falls back to a Bearer or legacy HMAC parser without a version policy. If the application must support multiple schemes concurrently, use **separate route-specific SecurityFilterChains and AuthenticationProviders** under an approved migration contract.

## 8. Java 17: Building the Canonical Request from Parsed Credentials

### 8.1. Why Can't You Read the Raw Body Twice?

HMAC may sign the body digest. Servlet request bodies are typically a **one-shot input stream**: reading to compute SHA-256 first and then calling the controller can leave the controller with an empty body. Spring's `ContentCachingRequestWrapper` caches **only as the stream is consumed**; wrapping alone does not pre-read or guarantee body replay if a filter read ahead of the chain.

In production, pick one of these reviewed strategies:

- A bounded body-buffering request wrapper reading up to the policy size limit and **replaying the same bytes** downstream, including Servlet reader/input stream/async semantics.
- Verifying HMAC at trusted ingress with access to exact raw body bytes, then forwarding an **authenticated internal assertion** and unmodified body.
- Streaming hash/body verification fitting the architecture, ensuring no side effects run before authentication completes.

**Never** call unbounded `request.getInputStream().readAllBytes()` in a filter (DoS) and hope the controller can still read the body. The example class below accepts **exactBodyBytes already reliably provided**; building a wrapper handling all Servlet modes belongs to the integration layer.

### 8.2. Class `HmacSignedPartsV1.java`

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class HmacSignedPartsV1 {
    public record Parts(
        String method,
        String rawPath,
        String rawQuery,
        String trustedExternalAuthority,
        String contentType,
        String idempotencyKey,
        byte[] exactBodyBytes
    ) {
        public Parts {
            if (exactBodyBytes == null) {
                throw new IllegalArgumentException(
                    "Missing exact body bytes");
            }
            exactBodyBytes = exactBodyBytes.clone();
        }
        @Override
        public byte[] exactBodyBytes() {
            return exactBodyBytes.clone();
        }
    }

    private HmacSignedPartsV1() {}

    public static byte[] canonicalBytes(
            Parts parts,
            HmacAuthorizationHeaderV1.Credentials auth)
            throws GeneralSecurityException {
        if (parts == null || auth == null
                || !"1".equals(auth.version())
                || !"POST".equals(parts.method())
                || !"/v1/payments".equals(parts.rawPath())
                || !"currency=VND".equals(parts.rawQuery())
                || !"api.example.test".equals(
                    parts.trustedExternalAuthority())
                || !"application/json".equals(parts.contentType())
                || parts.idempotencyKey() == null
                || !parts.idempotencyKey().matches(
                    "[A-Za-z0-9._-]{1,64}")
                || parts.exactBodyBytes().length > 65_536) {
            throw new IllegalArgumentException(
                "Unsupported route or malformed signed parts");
        }

        String bodySha = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(parts.exactBodyBytes()));

        String canonical = String.join("\n",
            "HTTP-HMAC-AUTHZ-HDR-V1",
            parts.method(),
            parts.rawPath(),
            parts.rawQuery(),
            "authority:" + parts.trustedExternalAuthority(),
            "content-type:" + parts.contentType(),
            "auth-version:" + auth.version(),
            "client-id:" + auth.clientId(),
            "key-id:" + auth.keyId(),
            "timestamp:" + auth.signedTimestamp(),
            "nonce:" + auth.nonceB64url(),
            "idempotency-key:" + parts.idempotencyKey(),
            bodySha
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }
}
```

### 8.3. Assumptions That Must Be Explicit in the Integration Adapter

`Parts.rawPath` is named "raw" in the lab, yet in Servlet `getRequestURI()` and `getQueryString()` pass through the HTTP server/proxy and may carry encodings or representations already altered before inspection. You cannot assume **every** Servlet container and gateway preserves original wire bytes intact.

A production contract must pick a clear signed URI representation and reject ambiguous percent-encoding, semantically conflicting duplicate query parameters, path normalization issues, and untrusted `Host/:authority`. If a proxy rewrites path/body, **verify before transformation** or pass the signed original representation across a **trusted channel**. Never use caller-controlled `X-Original-URI` as a substitute for the raw request.

`Parts.contentType`/`Parts.idempotencyKey` must come from singleton headers validated before coalescing. `X-Idempotency-Key` sits outside Authorization yet **is signed**, so a retry with a new KeyId/nonce preserves the same business intent. Never pick an idempotency key from untrusted duplicated headers.

### 8.4. Risk of Naive String Concatenation with Newlines

V1 enforces fixed ASCII grammar for parsed `clientId`/`keyId`/`nonce`/`timestamp`, fixed route/authority/content-type, and an idempotency key regex disallowing LF. Without prior validation, allowing a newline inside a signed field:

```text
client-id:merchant-42
key-id:key-A
```

lets an attacker inject a **fake canonical line** that signer and verifier interpret differently. That is why field values are grammar-checked and LF-delimited under an explicit contract rather than relying on `trim()` or unconstrained string concatenation.

## 9. Java 17: Selecting One Credential and Verifying HMAC/Freshness/Replay

### 9.1. Design Decisions

`HmacAuthnEngineV1` uses parsed credentials **strictly as selectors**. Trusted records bind `ownerClientId`, `keyId`, algorithm, state, not-before/expiry, and secret. The verifier must never try all keys upon MAC mismatch. Keys A/B may both verify during an **overlap with a deadline**, yet `REVOKED`/`PREPARED` must never be accepted.

After MAC and freshness checks, the **nonce claim must be atomic and shared** across all replicas. The replay namespace uses `(environment,verifiedClientId,rawNonce)` without `KeyId`, so key rotation does not reset replay state. On nonce store timeout or unknown write outcome, the service **fails closed**.

### 9.2. Class `HmacAuthnEngineV1.java`

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacAuthnEngineV1 {
    private static final long PAST_SECONDS = 300L;
    private static final long FUTURE_SECONDS = 30L;
    private static final long NONCE_MARGIN_SECONDS = 60L;

    public enum KeyState {
        PREPARED, ACTIVE, VERIFY_ONLY, REVOKED
    }

    public record Credential(
        String ownerClientId,
        String keyId,
        String algorithm,
        KeyState state,
        long notBefore,
        long expiresAt,
        byte[] rawSecret
    ) {
        public Credential {
            if (rawSecret == null) {
                throw new IllegalArgumentException(
                    "Missing key material");
            }
            rawSecret = rawSecret.clone();
        }
        @Override
        public byte[] rawSecret() {
            return rawSecret.clone();
        }
        @Override
        public String toString() {
            return "Credential[redacted]";
        }
    }

    public record VerifiedCaller(
        String environment, String clientId, String keyId
    ) {}

    public interface CredentialStore {
        // ClientId/KeyId are UNTRUSTED lookup selectors.
        // Trusted environment comes from route/server policy.
        Optional<Credential> find(
            String environment,
            String claimedClientId,
            String claimedKeyId);
    }

    public interface NonceStore {
        // Shared atomic insert-if-absent, with expiry.
        // Outage/unknown outcome MUST NOT return success.
        boolean claim(
            String environment, String verifiedClientId,
            byte[] rawNonce, long expiresAtEpochSeconds);
    }

    private HmacAuthnEngineV1() {}

    private static byte[] mac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException(
                "Weak or missing HMAC secret");
        }
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(data);
    }

    // Lab helper. Production client obtains a provisioned
    // key and generates fresh nonce/timestamp per attempt.
    public static String signForTest(
            HmacSignedPartsV1.Parts parts,
            HmacAuthorizationHeaderV1.Credentials auth,
            byte[] testSecret) throws GeneralSecurityException {
        byte[] tag = mac(
            testSecret, HmacSignedPartsV1.canonicalBytes(parts, auth));
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(tag);
    }

    public static Optional<VerifiedCaller> verify(
            HmacSignedPartsV1.Parts parts,
            HmacAuthorizationHeaderV1.Credentials auth,
            String trustedEnvironment,
            long trustedServerEpochSeconds,
            CredentialStore credentials,
            NonceStore nonces) throws GeneralSecurityException {
        // Strict parser has validated syntactic fields.
        byte[] canonical =
            HmacSignedPartsV1.canonicalBytes(parts, auth);
        byte[] supplied =
            HmacAuthorizationHeaderV1.strictBase64url(
                auth.signatureB64url(), 43, 32);

        Optional<Credential> selected = credentials.find(
            trustedEnvironment, auth.clientId(), auth.keyId());
        if (selected.isEmpty()) return Optional.empty();

        Credential record = selected.get();
        long now = trustedServerEpochSeconds;

        boolean mayVerify =
            record.state() == KeyState.ACTIVE
            || record.state() == KeyState.VERIFY_ONLY;

        if (!mayVerify
                || !auth.clientId().equals(record.ownerClientId())
                || !auth.keyId().equals(record.keyId())
                || !"HmacSHA256".equals(record.algorithm())
                || now < record.notBefore()
                || now >= record.expiresAt()) {
            return Optional.empty();
        }

        byte[] expected = mac(record.rawSecret(), canonical);
        if (!MessageDigest.isEqual(expected, supplied)) {
            return Optional.empty();
        }

        long signedTs = Long.parseLong(auth.signedTimestamp());
        final long earliest, latest, expiry;
        try {
            earliest = Math.subtractExact(now, PAST_SECONDS);
            latest = Math.addExact(now, FUTURE_SECONDS);
            expiry = Math.addExact(
                signedTs, PAST_SECONDS + NONCE_MARGIN_SECONDS);
        } catch (ArithmeticException overflow) {
            throw new IllegalStateException(
                "Unsafe time arithmetic", overflow);
        }

        if (signedTs < earliest || signedTs > latest) {
            return Optional.empty();
        }

        byte[] nonce =
            HmacAuthorizationHeaderV1.strictBase64url(
                auth.nonceB64url(), 22, 16);
        if (!nonces.claim(
                trustedEnvironment,
                record.ownerClientId(), nonce, expiry)) {
            return Optional.empty();
        }

        return Optional.of(new VerifiedCaller(
            trustedEnvironment,
            record.ownerClientId(),
            record.keyId()));
    }
}
```

### 9.3. A Valid HMAC Does Not Mean the Request Is Authorized

The result `VerifiedCaller(clientId="merchant-42",keyId="key-2026-b")` only confirms the client proved possession of a currently trusted credential. The business layer must still check **scope**, **operation**, **resource owner/tenant**, amount limits, and current policy.

For example, a validly signed request attempting to pay from an account not owned by `merchant-42` must receive **403/404 per authorization policy**. Never treat `keyId` as a role, and never infer permissions from a self-declared `role=admin` header.

### 9.4. Why Must Nonce/Key Rotation Not Depend Solely on KeyId?

If the verifier used replay key `(clientId,keyId,nonce)`, a client could send nonce N with key A, then re-sign the same nonce N with key B during the overlap window; the store would treat it as a fresh nonce. To enforce single use per verified client, the lesson's policy uses:

```text
(environment, verifiedClientId, rawNonceBytes)
```

With window `serverNow−300 ≤ signedTs ≤ serverNow+30`, nonce TTL must extend past `signedTs+300` plus a safety margin to avoid boundary races. For example `expiry=signedTs+300+60`; if a request arrives at the +30s future edge, the TTL from claim time can be up to **390 seconds**.

**Never** use `request.getHeader("Authorization")` as the replay-store key. It includes the signature and all parameters, allowing a changed signature/KeyId to reset the namespace while storing excessive sensitive data.

## 10. Spring Security Servlet: `OncePerRequestFilter` Grants Principal Only After Verification

### 10.1. Filter Placement and Fail-Closed Principle

A **custom authentication filter** typically extends Spring Framework's `OncePerRequestFilter` and is registered **inside an appropriate `SecurityFilterChain`**. Filter duties:

1. Receive requests matching an HMAC-protected route.
2. Parse **one** `Authorization` header with `HmacAuthorizationHeaderV1`.
3. Pass parsed credentials and signed request parts to the authentication service.
4. If the engine verifies HMAC/credential/time/nonce successfully, construct an `Authentication` containing the **verified principal** and attach it to a new `SecurityContext`.
5. Call `filterChain.doFilter` **exclusively on the success branch**.
6. On failure, return an appropriate 401/503 response, **never calling downstream business code**, and never leaking secrets/tags.
7. Clear the context in `finally` to prevent state leakage on the request thread.

**Important:** `OncePerRequestFilter` prevents unintentional repeated runs within a single request dispatch via an internal marker, yet does not solve duplicate `Authorization` headers, replay protection, async/error dispatch semantics, or transaction idempotency. Those belong to other layers.

### 10.2. Class `HmacAuthenticationFilterV1.java`

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacAuthenticationFilterV1
        extends OncePerRequestFilter {
    public interface RouteAuthenticator {
        // Must verify credential ownership, HMAC, freshness,
        // atomic nonce claim BEFORE returning VerifiedCaller.
        HmacAuthnEngineV1.VerifiedCaller authenticate(
            HttpServletRequest request,
            HmacAuthorizationHeaderV1.Credentials untrusted);
    }

    private final RouteAuthenticator authenticator;

    public HmacAuthenticationFilterV1(
            RouteAuthenticator authenticator) {
        if (authenticator == null) {
            throw new IllegalArgumentException(
                "RouteAuthenticator required");
        }
        this.authenticator = authenticator;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        // HMAC-only stateless chain must not inherit authn
        // from a separate HTTP Basic/session/Bearer mechanism.
        SecurityContextHolder.clearContext();

        final HmacAuthnEngineV1.VerifiedCaller verified;
        try {
            var parsed =
                HmacAuthorizationHeaderV1.parseExactlyOne(request);
            verified = authenticator.authenticate(
                request, parsed);
        } catch (AuthenticationServiceException unavailable) {
            // KMS / credential / replay store unavailable.
            // Never continue without authentication.
            SecurityContextHolder.clearContext();
            response.setHeader("Cache-Control", "no-store");
            response.sendError(
                HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                "Authentication temporarily unavailable");
            return;
        } catch (AuthenticationException invalidCredential) {
            SecurityContextHolder.clearContext();
            response.setHeader("Cache-Control", "no-store");
            response.setHeader(
                "WWW-Authenticate", "HMAC realm=\"api\"");
            response.sendError(
                HttpServletResponse.SC_UNAUTHORIZED,
                "Invalid authentication credentials");
            return;
        }

        if (verified == null) {
            // Defensive guard: adapter must not return null
            // to indicate "anonymous but go ahead".
            SecurityContextHolder.clearContext();
            response.setHeader("Cache-Control", "no-store");
            response.sendError(
                HttpServletResponse.SC_UNAUTHORIZED,
                "Invalid authentication credentials");
            return;
        }

        // HMAC + replay checks completed. No roles from
        // Authorization header are trusted.
        Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                verified, null, List.of());

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            // Only success reaches protected controller.
            chain.doFilter(request, response);
        } finally {
            // Stateless request; never leak context to
            // another request on the same server thread.
            SecurityContextHolder.clearContext();
        }
    }
}
```

In the example, `List.of()` sets an empty authority list so **no roles are granted from the Authorization header**. A real system using `hasAuthority(...)` must load permissions from a **trusted authorization policy** and ensure permission changes take effect; never default to `ROLE_ADMIN` or infer roles from `KeyId`. Alternatively, controllers/services can read the verified principal and invoke a policy engine per operation/resource.

### 10.3. Why Must the Filter Not Populate `SecurityContext` Directly from the Parser?

Anti-pattern:

```java
// WRONG: syntax valid != cryptographically authenticated.
var parsed = HmacAuthorizationHeaderV1.parseExactlyOne(request);
var auth = UsernamePasswordAuthenticationToken.authenticated(
    parsed.clientId(), null, List.of());
SecurityContextHolder.getContext().setAuthentication(auth);
chain.doFilter(request, response);
```

Anyone knowing the header grammar could claim `clientId=merchant-42` without holding the secret. You **must** verify the MAC with the owner's secret, key status, timestamp, and atomic nonce before constructing an authenticated token.

### 10.4. Exception Ordering and Auth Infrastructure Availability

`AuthenticationServiceException` is a subtype of `AuthenticationException`, so the code catches **service unavailable before** generic authentication failures. The adapter should map credential store/KMS/nonce store errors to `AuthenticationServiceException` so the filter returns **503** instead of letting traffic through. Unknown clients, bad MACs, expired/revoked keys, and replays use `BadCredentialsException` or an equivalent authentication failure and receive a **generic 401**.

Never catch `Exception` and call `chain.doFilter` in `finally`. That creates **fail-open** behavior whenever the database, cache, or secret manager fails. The system may choose 500 or 503 per operational policy, yet must never let an unauthenticated request reach a business handler.

### 10.5. Filter Runs Only Within the Protected API Scope

Spring Security does not "automatically understand" `HMAC` just from seeing a class name. You must wire the filter into an **HMAC-only `SecurityFilterChain`** for the right endpoints. If the filter is registered as a global Servlet `Filter` **and** added to a Security chain, it can run twice, causing duplicate parsing/nonce claims or wrong-scope handling. The example below **instantiates the filter with `new` inside the chain**, rather than marking it `@Component`/global servlet bean.

## 11. Wiring the Request-Body Reader, Verifier, and `SecurityFilterChain`

### 11.1. Adapter Connecting Servlet to the Verification Core

Define a `SignedPartsReader` boundary: the application must ensure it **reads/captures the body within bounds with downstream replay capability**, validates singleton signed headers/authority, and does not trust caller-supplied forwarded headers.

```java
import jakarta.servlet.http.HttpServletRequest;
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.util.Optional;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;

public final class HmacRouteAuthAdapterV1
        implements HmacAuthenticationFilterV1.RouteAuthenticator {

    public interface SignedPartsReader {
        // Must return validated semantic signed fields AND
        // exact body bytes from a trusted replayable body wrapper.
        HmacSignedPartsV1.Parts readTrustedParts(
            HttpServletRequest request);
    }

    private final SignedPartsReader reader;
    private final HmacAuthnEngineV1.CredentialStore credentials;
    private final HmacAuthnEngineV1.NonceStore nonces;
    private final Clock trustedClock;
    private final String trustedEnvironment;

    public HmacRouteAuthAdapterV1(
            SignedPartsReader reader,
            HmacAuthnEngineV1.CredentialStore credentials,
            HmacAuthnEngineV1.NonceStore nonces,
            Clock trustedClock,
            String trustedEnvironment) {
        this.reader = reader;
        this.credentials = credentials;
        this.nonces = nonces;
        this.trustedClock = trustedClock;
        this.trustedEnvironment = trustedEnvironment;
    }

    @Override
    public HmacAuthnEngineV1.VerifiedCaller authenticate(
            HttpServletRequest request,
            HmacAuthorizationHeaderV1.Credentials untrusted) {
        try {
            HmacSignedPartsV1.Parts parts =
                reader.readTrustedParts(request);

            Optional<HmacAuthnEngineV1.VerifiedCaller> result =
                HmacAuthnEngineV1.verify(
                    parts, untrusted, trustedEnvironment,
                    trustedClock.instant().getEpochSecond(),
                    credentials, nonces);

            return result.orElseThrow(() ->
                new BadCredentialsException(
                    "Invalid HMAC credentials"));
        } catch (GeneralSecurityException cryptoFailure) {
            // Crypto provider unavailable/misconfigured.
            throw new AuthenticationServiceException(
                "HMAC verification unavailable", cryptoFailure);
        } catch (IllegalArgumentException malformedRequest) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials", malformedRequest);
        }

        // CredentialStore/NonceStore adapters must throw
        // AuthenticationServiceException on I/O/timeouts.
        // Do NOT silently convert store errors to "allowed".
    }
}
```

If `CredentialStore` or `NonceStore` encounters network/IAM/DB failures, the corresponding adapters must **throw `AuthenticationServiceException`** or an unhandled failure. Even an unexpected unchecked runtime exception results in an error response rather than authenticated success, remaining fail-closed; production should classify operational errors deliberately.

### 11.2. How Might a `SignedPartsReader` Obtain the Body?

Minimum requirements:

- Raw body snapshot is produced by **trusted middleware** ahead of the verifier, read with a **size limit** (e.g., 64 KiB policy in this fixture), with downstream replay via a Servlet-compatible wrapper.
- Read `Content-Type` and `X-Idempotency-Key` with singleton validation; reject duplicate/malformed headers before coalescing.
- Use `request.getMethod()`, `request.getRequestURI()`, and `request.getQueryString()` only after defining proper routing/canonicalization at the proxy boundary.
- External authority must come from **trusted reverse proxy/service configuration**, never a client-sent `X-Forwarded-Host`.
- Body bytes passed into `HmacSignedPartsV1.Parts` must be the **exact bytes processed by the controller**. Never parse JSON and re-serialize it to compute the hash.

Illustrating interface-to-request mapping:

```java
// PSEUDOCODE: not a complete drop-in body wrapper.
HmacSignedPartsV1.Parts readTrustedParts(
        HttpServletRequest request) {
    byte[] body = trustedBodyBuffer.exactBytes(request);
    String contentType =
        singletonHeader(request, "Content-Type");
    String idem =
        singletonHeader(request, "X-Idempotency-Key");

    return new HmacSignedPartsV1.Parts(
        request.getMethod(),
        trustedCanonicalUri.rawPath(request),
        trustedCanonicalUri.rawQuery(request),
        "api.example.test", // configured trusted external authority
        contentType,
        idem,
        body);
}
```

This is intentionally **pseudocode** because `trustedBodyBuffer`, `singletonHeader`, and `trustedCanonicalUri` depend on the servlet container and proxy. Do not turn these placeholders into production code without handling body replay, duplicate headers, request smuggling, async/error dispatches, size limits, and trusted authority.

**Note on `ContentCachingRequestWrapper`:** Spring's wrapper only caches bytes as the request body is read, and does not automatically provide a re-readable `InputStream` like a byte-array replay wrapper when a filter reads ahead of the controller. The design needs explicit buffering/replay at a trusted boundary; never let the "verified" body differ from the "executed" body.

### 11.3. Spring Security 6 / Spring Boot 3 Config (Servlet Stack)

Example wiring an **HMAC-only chain** for `/v1/payments`. Assumes the application supplies `CredentialStore`, `NonceStore`, and `SignedPartsReader` fulfilling the contracts above.

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
public class HmacSecurityConfigV1 {

    @Bean
    @Order(1)
    SecurityFilterChain hmacApiChain(
            HttpSecurity http,
            HmacRouteAuthAdapterV1.SignedPartsReader reader,
            HmacAuthnEngineV1.CredentialStore credentialStore,
            HmacAuthnEngineV1.NonceStore nonceStore,
            Clock trustedClock) throws Exception {

        var authenticator = new HmacRouteAuthAdapterV1(
            reader, credentialStore, nonceStore,
            trustedClock, "prod");

        // new inside chain: avoid auto-registering the filter
        // as a global Servlet Filter Bean/@Component.
        var filter = new HmacAuthenticationFilterV1(
            authenticator);

        http.securityMatcher("/v1/payments")
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated())
            .addFilterBefore(
                filter, UsernamePasswordAuthenticationFilter.class);

        return http.build();
    }
}
```

**Explaining the SecurityFilterChain:**

- `securityMatcher("/v1/payments")` restricts the chain to the example path. Method `POST` is checked by `HmacSignedPartsV1`; production should declare explicit method/path policies, including OPTIONS/CORS if browser clients are supported.
- Never silently accept Basic/Bearer/form login on an HMAC-only route. When an application has multiple chains, configure **ordered matchers with no ambiguous overlap** and a catch-all policy that **never leaves other endpoints unprotected**.
- Stateless means no session holds credentials; an authenticated `SecurityContext` is set solely for the verified request. Cookie/session endpoints have their own CSRF threat model: **never disable CSRF application-wide** because of this stateless sample.
- `addFilterBefore(..., UsernamePasswordAuthenticationFilter.class)` illustrates ordering ahead of common authentication mechanisms; verify the **actual order** in the Spring Security chain when the app also has CORS, custom filters, exception handling, other authn, and async dispatches.
- Never register the filter once via `@Component` and again via `addFilterBefore`. If forced to expose a filter bean, consider `FilterRegistrationBean#setEnabled(false)` to prevent Servlet auto-registration outside `springSecurityFilterChain`.
- The example does not instantiate `CredentialStore`/`NonceStore`/`SignedPartsReader` beans. These are **integration contracts** that must be backed by real adapters and tested in an environment with gateway/DB/Redis/KMS; this is not a "copy-and-run" production sample.

### 11.4. CORS Preflight, Async, and Dispatch Types

Browser `OPTIONS` preflights typically **carry no HMAC Authorization**; if a real application supports browser clients, configure trusted CORS handling in the right position and permit preflight per policy. Never blanket-bypass all `OPTIONS`/`HEAD` requests and let a proxy translate methods onto business routes.

`OncePerRequestFilter` has hooks to govern async/error dispatches, yet that does not automatically guarantee **SecurityContext propagation** to async threads or single execution across every distributed condition. If using async request processing, test error/async dispatches, trusted principal propagation, and verify nonces are not claimed twice.

### 11.5. Can Spring MVC `HandlerInterceptor` Replace a Filter?

`HandlerInterceptor` can read headers, yet normally executes **after most of the Spring Security filter chain**. Establishing an authenticated principal inside an interceptor happens after route security decisions may have already run, creating a broken trust boundary. **HMAC authentication belongs inside SecurityFilterChain or an equivalent standard authentication mechanism**, never just an interceptor setting `request.setAttribute("clientId",...)`.

Interceptors remain useful for tracing, idempotency middleware, or business metrics **after** authentication is verified; they do not replace the HMAC verifier.

## 12. Java 17: Testing Parser and HMAC Core with Golden Vectors

### 12.1. Tests Must Use an Independent Oracle

If a unit test calls `sign()` and feeds the output into `verify()` from the **same implementation**, both functions could **both omit KeyId** or both hash re-serialized JSON and still pass. Golden vectors in Section 6 are computed from **exact canonical bytes** and independent SHA-256/HMAC-SHA256, acting as an external oracle.

Exercises must prove:

1. Parser accepts **one** valid V1 HMAC value; scheme casing does not change semantics.
2. Parser rejects duplicate headers, Bearer/Basic, v2, wrong order, extra/duplicate params, CRLF, Base64url padding, and timestamp overflow.
3. Exact canonical string is **13 lines / 304 bytes** for keys A and B.
4. HMAC tags A/B match **expected independent values**, not merely round-trip tests.
5. A/B verify under their respective keys during overlap; once A is revoked, A's HMAC remains mathematically valid yet authentication fails.
6. Re-signing with key B using **the same nonce** after A cannot bypass the replay store shared per verified client.
7. Invalid HMAC/bad timestamp must not claim the nonce first; zero downstream business effects.
8. Header/client/key/body modified after signing cannot authenticate.

### 12.2. Class `HmacAuthorizationChecksV1.java`

Placed in a project's **test source set** with Spring Security and `spring-test`. `MockHttpServletRequest` verifies values still visible at the Servlet API; testing **raw duplicate field lines upstream of proxies** still requires dedicated HTTP wire/integration tests.

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.authentication.BadCredentialsException;

public final class HmacAuthorizationChecksV1 {
    private static final long NOW = 1790000000L;
    private static final String NONCE =
        "QEFCQ0RFRkdISUpLTE1OTw";
    private static final String TAG_A =
        "6fkOmJSyLX1T-nTZn51okmf5AM-ihQ7uX8V-vCATqWY";
    private static final String TAG_B =
        "BIDLsx2PdbdEYe4oQWGE95T1PDrFhPsKSYNLOS5PJUo";

    private static final String HEADER_A =
        "HMAC version=\"1\", clientId=\"merchant-42\", "
      + "keyId=\"key-2026-a\", timestamp=\"1790000020\", "
      + "nonce=\"" + NONCE + "\", "
      + "signature=\"" + TAG_A + "\"";

    private static final String HEADER_B =
        "HMAC version=\"1\", clientId=\"merchant-42\", "
      + "keyId=\"key-2026-b\", timestamp=\"1790000020\", "
      + "nonce=\"" + NONCE + "\", "
      + "signature=\"" + TAG_B + "\"";

    private static byte[] keyA() {
        return HexFormat.of().parseHex(
            "000102030405060708090a0b0c0d0e0f"
          + "101112131415161718191a1b1c1d1e1f");
    }

    private static byte[] keyB() {
        return HexFormat.of().parseHex(
            "202122232425262728292a2b2c2d2e2f"
          + "303132333435363738393a3b3c3d3e3f");
    }

    private static HmacSignedPartsV1.Parts parts() {
        return new HmacSignedPartsV1.Parts(
            "POST", "/v1/payments", "currency=VND",
            "api.example.test", "application/json",
            "pay-903",
            "{\"paymentId\":\"p-903\",\"amount\":125000,"
          + "\"currency\":\"VND\"}"
                .getBytes(StandardCharsets.UTF_8));
    }

    private static HmacAuthnEngineV1.CredentialStore credentials(
            HmacAuthnEngineV1.KeyState oldKeyState) {
        return (env, claimedClient, claimedKeyId) -> {
            if (!"test".equals(env)
                    || !"merchant-42".equals(claimedClient)) {
                return Optional.empty();
            }
            if ("key-2026-a".equals(claimedKeyId)) {
                return Optional.of(new HmacAuthnEngineV1.Credential(
                    "merchant-42", "key-2026-a",
                    "HmacSHA256", oldKeyState,
                    1789990000L, 1790100000L, keyA()));
            }
            if ("key-2026-b".equals(claimedKeyId)) {
                return Optional.of(new HmacAuthnEngineV1.Credential(
                    "merchant-42", "key-2026-b",
                    "HmacSHA256", HmacAuthnEngineV1.KeyState.ACTIVE,
                    1789990000L, 1790100000L, keyB()));
            }
            return Optional.empty();
        };
    }

    private static HmacAuthnEngineV1.NonceStore
            freshNonceStore() {
        record ReplayKey(
            String environment, String verifiedClient,
            String nonceB64url) {}

        Set<ReplayKey> claimed =
            ConcurrentHashMap.newKeySet();
        return (env, client, rawNonce, expiresAt) -> {
            if (expiresAt <= NOW) {
                throw new IllegalStateException(
                    "Bad nonce expiry");
            }
            String encoded = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(rawNonce);
            return claimed.add(new ReplayKey(env, client, encoded));
        };
    }

    @FunctionalInterface
    private interface ParserAction {
        void run();
    }

    private static void expectInvalid(ParserAction action) {
        try {
            action.run();
            throw new AssertionError(
                "Invalid Authorization accepted");
        } catch (BadCredentialsException expected) {
            // Correct reject, not an assertion failure.
        }
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        var authA =
            HmacAuthorizationHeaderV1.parseHeaderValue(HEADER_A);
        var authB =
            HmacAuthorizationHeaderV1.parseHeaderValue(HEADER_B);
        var lowerScheme =
            HmacAuthorizationHeaderV1.parseHeaderValue(
                "hmac" + HEADER_B.substring(4));

        check(authB.equals(lowerScheme),
            "Scheme casing changed parsed semantics");
        check("merchant-42".equals(authB.clientId()),
            "Wrong parsed client ID");
        check("key-2026-b".equals(authB.keyId()),
            "Wrong parsed key ID");

        MockHttpServletRequest one =
            new MockHttpServletRequest("POST", "/v1/payments");
        one.addHeader("Authorization", HEADER_B);
        check(authB.equals(
            HmacAuthorizationHeaderV1.parseExactlyOne(one)),
            "Single header must parse");

        MockHttpServletRequest twice =
            new MockHttpServletRequest("POST", "/v1/payments");
        twice.addHeader("Authorization", HEADER_B);
        twice.addHeader("Authorization", HEADER_A);
        expectInvalid(() ->
            HmacAuthorizationHeaderV1.parseExactlyOne(twice));

        MockHttpServletRequest missing =
            new MockHttpServletRequest("POST", "/v1/payments");
        expectInvalid(() ->
            HmacAuthorizationHeaderV1.parseExactlyOne(missing));

        expectInvalid(() ->
            HmacAuthorizationHeaderV1.parseHeaderValue(
                "Bearer something"));
        expectInvalid(() ->
            HmacAuthorizationHeaderV1.parseHeaderValue(
                HEADER_B.replace("version=\"1\"",
                    "version=\"2\"")));
        expectInvalid(() ->
            HmacAuthorizationHeaderV1.parseHeaderValue(
                HEADER_B.replace(", keyId=", ", unknown=\"x\", keyId=")));
        expectInvalid(() ->
            HmacAuthorizationHeaderV1.parseHeaderValue(
                HEADER_B.replace("clientId=", "clientid=")));
        expectInvalid(() ->
            HmacAuthorizationHeaderV1.parseHeaderValue(
                HEADER_B + "\r\nInjected: true"));
        expectInvalid(() ->
            HmacAuthorizationHeaderV1.parseHeaderValue(
                HEADER_B.replace(
                    "signature=\"" + TAG_B + "\"",
                    "signature=\"" + TAG_B + "=\"")));

        var requestParts = parts();
        check(HmacSignedPartsV1.canonicalBytes(
            requestParts, authA).length == 304,
            "Canonical A length changed");
        check(HmacSignedPartsV1.canonicalBytes(
            requestParts, authB).length == 304,
            "Canonical B length changed");

        check(TAG_A.equals(HmacAuthnEngineV1.signForTest(
            requestParts, authA, keyA())), "A golden HMAC mismatch");
        check(TAG_B.equals(HmacAuthnEngineV1.signForTest(
            requestParts, authB, keyB())), "B golden HMAC mismatch");

        var duringRotation = credentials(
            HmacAuthnEngineV1.KeyState.VERIFY_ONLY);

        // Isolated stores only for independent positive tests.
        check(HmacAuthnEngineV1.verify(
            requestParts, authA, "test", NOW,
            duringRotation, freshNonceStore()).isPresent(),
            "A verify-only should be accepted during overlap");

        check(HmacAuthnEngineV1.verify(
            requestParts, authB, "test", NOW,
            duringRotation, freshNonceStore()).isPresent(),
            "B active should be accepted");

        // Cross-KeyId: same verified client and nonce N
        // must not be accepted twice on one shared store.
        var sharedReplay = freshNonceStore();
        check(HmacAuthnEngineV1.verify(
            requestParts, authA, "test", NOW,
            duringRotation, sharedReplay).isPresent(),
            "A first nonce claim");
        check(HmacAuthnEngineV1.verify(
            requestParts, authB, "test", NOW,
            duringRotation, sharedReplay).isEmpty(),
            "Key rotation must not reset replay state");

        var afterRevoke = credentials(
            HmacAuthnEngineV1.KeyState.REVOKED);
        check(HmacAuthnEngineV1.verify(
            requestParts, authA, "test", NOW,
            afterRevoke, freshNonceStore()).isEmpty(),
            "Revoked A still accepted");
        check(HmacAuthnEngineV1.verify(
            requestParts, authB, "test", NOW,
            afterRevoke, freshNonceStore()).isPresent(),
            "Active B unexpectedly denied");

        // Selector tampering cannot reuse a MAC from another key.
        var wrongTagForB =
            new HmacAuthorizationHeaderV1.Credentials(
                "1", "merchant-42", "key-2026-b",
                "1790000020", NONCE, TAG_A);
        check(HmacAuthnEngineV1.verify(
            requestParts, wrongTagForB, "test", NOW,
            afterRevoke, freshNonceStore()).isEmpty(),
            "A signature must not prove key B");

        AtomicInteger nonceClaims = new AtomicInteger();
        HmacAuthnEngineV1.NonceStore spy =
            (env, client, nonce, expiry) -> {
                nonceClaims.incrementAndGet();
                return true;
            };
        var badMac = new HmacAuthorizationHeaderV1.Credentials(
            "1", "merchant-42", "key-2026-b",
            "1790000020", NONCE,
            "A" + TAG_B.substring(1));
        check(HmacAuthnEngineV1.verify(
            requestParts, badMac, "test", NOW,
            afterRevoke, spy).isEmpty(), "Tampered MAC passed");
        check(nonceClaims.get() == 0,
            "Bad MAC poisoned nonce state");

        // Old timestamp correctly re-signed -> MAC valid,
        // time invalid; no nonce claim.
        var oldTimestamp = new HmacAuthorizationHeaderV1.Credentials(
            "1", "merchant-42", "key-2026-b",
            "1789999000", NONCE, TAG_B);
        String oldTag = HmacAuthnEngineV1.signForTest(
            requestParts, oldTimestamp, keyB());
        var oldSigned = new HmacAuthorizationHeaderV1.Credentials(
            "1", "merchant-42", "key-2026-b",
            "1789999000", NONCE, oldTag);
        check(HmacAuthnEngineV1.verify(
            requestParts, oldSigned, "test", NOW,
            afterRevoke, spy).isEmpty(), "Old timestamp passed");
        check(nonceClaims.get() == 0,
            "Expired request poisoned nonce state");

        // Same nonce concurrently: only one accepted
        // IN THIS JVM TEST STORE (not a distributed guarantee).
        var concurrentReplay = freshNonceStore();
        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> calls = new ArrayList<>();
        try {
            for (int i = 0; i < 32; i++) {
                calls.add(pool.submit(() -> {
                    start.await();
                    return HmacAuthnEngineV1.verify(
                        requestParts, authB, "test", NOW,
                        afterRevoke, concurrentReplay).isPresent();
                }));
            }
            start.countDown();
            int successes = 0;
            for (Future<Boolean> call : calls) {
                if (call.get()) successes++;
            }
            check(successes == 1,
                "Expected exactly one nonce winner");
        } finally {
            pool.shutdownNow();
        }

        System.out.println(
            "Strict parser, golden HMAC, rotation, replay OK");
    }
}
```

### 12.3. What Has NOT Been Proven by the Test Above?

- `MockHttpServletRequest` only simulates the Servlet view; it does not test **proxies coalescing/dropping duplicated wire headers** or HTTP request smuggling.
- `ConcurrentHashMap.newKeySet()` in `freshNonceStore()` is atomic only within **one JVM**, has no TTL cleanup, and provides no replay protection across multiple replicas or regions.
- Golden MAC proves canonical bytes and HMAC inputs, not **trusted body capture** in production.
- A fake `CredentialStore` record does not prove KMS, IAM, secret provisioning, revocation cache propagation, or key-compromise incident response.
- `VerifiedCaller` does not prove the caller is allowed to transfer funds from a given account. Authorization and business side-effect tests must run at the controller/repository level.
- Parser tests do not substitute for Spring Security integration tests covering filter ordering, context clearing, 401/503 responses, async dispatches, CORS, and other schemes.

A strong test suite must **run integration tests through a real HTTP ingress** with malformed/duplicate requests and verify downstream **business invocation count equals 0** on every authentication failure.

## 13. Pipeline When Multiple Filters and Gateways Coexist

### 13.1. Filter Order Can Turn an Authn Bug into an Authz Bug

A system may have these filters:

```text
Trusted reverse proxy / TLS
  -> Request size + HTTP framing/duplicate-header guard
  -> CORS / routing policy (if applicable)
  -> Spring Security FilterChainProxy
      -> SecurityContext management
      -> Custom HMAC authentication filter
      -> AnonymousAuthenticationFilter (if unauthenticated)
      -> AuthorizationFilter
  -> Controller
  -> Transactional business authorization + idempotency
```

This is a **conceptual ordering model**, not a claim about Spring Security's exact default filter order across every version/configuration. Inspect the actual runtime chain using diagnostics and integration tests. If the custom HMAC filter runs **after** the authorization decision while expecting to establish a principal, authorization may decide without the right identity. If it runs **after an HTTP ingress validator** and the container already coalesced headers, duplicate evidence may be lost.

### 13.2. Why Not Have the HMAC Filter "Log In Only If the Header Is Present"?

Filter code like:

```java
if (request.getHeader("Authorization") == null) {
    chain.doFilter(request, response);
    return;
}
```

may make sense **within a mixed chain with an explicit policy** where the final endpoint requires authentication enforced by `AuthorizationFilter`, yet it is **unsuitable for an HMAC-only endpoint if an alternate credential/session could later be accepted**. This lesson selects an HMAC-only chain: **missing Authorization = 401** with no silent fallback path.

If an application intentionally allows both Bearer and HMAC on the same resource, design an **authentication manager/resolver** that cleanly separates scheme, principal mapping, accepted audiences, and downgrade risks—never hack `if (raw.startsWith("Bearer")) continue` and let outcomes depend on filter ordering.

### 13.3. HMAC Authentication Differs from API Authorization

After the HMAC verifier returns a principal, the service still checks:

```text
VerifiedCaller(environment=prod, clientId=merchant-42)
Operation=payments:create
Resource=account-42
Amount=125000
Tenant scope=merchant-42 / authorized account list
Current permission policy=allows?
```

An `Authentication` with `isAuthenticated() == true` does not mean `merchant-42` may initiate a payment from `merchant-73`'s account. Spring Security can enforce method/route authorities, yet **object-level authorization** must verify resource ownership in the service/DB; multi-tenant data requires tenant predicates, composite FKs/RLS per policy, and TOCTOU prevention.

### 13.4. Reading Authorization Differs from Using an Idempotency Key

`Authorization` carries fields to **authenticate** one attempt. `X-Idempotency-Key` identifies a **business intent** across retries. On retry after network timeout:

```text
Attempt 1:
  KeyId=key-2026-a
  Timestamp=T1
  Nonce=N1
  Signature=HMAC_A(canonical(T1,N1,keyA,...))
  X-Idempotency-Key=pay-903

Attempt 2:
  KeyId=key-2026-b
  Timestamp=T2
  Nonce=N2
  Signature=HMAC_B(canonical(T2,N2,keyB,...))
  X-Idempotency-Key=pay-903       // unchanged
```

The second request must pass HMAC/freshness/nonce for the **new attempt**, and then the idempotency store looks up `(verifiedClient, operation, idempotencyKey)` plus a stable intent fingerprint. **Never** scope idempotency by KeyId, nonce, signature, or raw header string, because rotation or retry would recreate the same payment.

Authentication failure must **never** return a cached payment response merely because the idempotency key matched. Active business authorization must be evaluated before returning stored results holding sensitive data.

### 13.5. Proxy/Gateway May Choose a Different Auth Header Than Servlet

A request carrying two Authorization lines might experience:

- Proxy rejects immediately (safe when contract forbids duplicates).
- Proxy joins into one comma-separated value (V1 parser rejects, if original value is preserved).
- Proxy drops one value and forwards the remaining one (Servlet **cannot tell** ingress originally saw two occurrences).
- API gateway chooses Bearer while backend chooses HMAC; two different principals.
- Reverse proxy strips Authorization entirely due to misconfiguration; backend sees missing header.
- Gateway alters Host/URI/body causing canonical MAC mismatch against client.
- Gateway holds a cached authentication assertion from a revoked key version.

To defend properly, deploy a **raw-wire duplicate guard at trusted ingress**, route-specific authentication scheme policies, a trusted external request representation, cross-layer negative tests, and key revocation propagation. Never infer from Servlet API alone that "there was surely only one header before the proxy."

### 13.6. When the Backend Trusts the Gateway Instead of Verifying Itself

If the gateway performs HMAC verification:

```text
Client -- HMAC Authorization --> trusted gateway
Gateway: parse, credential lookup, MAC, timestamp, atomic nonce
Gateway -- authenticated internal identity assertion --> backend
Backend: validate gateway identity/assertion, authorize resource
```

The backend **must not** trust a plain `X-Verified-Client` header that a public client could forge. The gateway must strip forged headers, emit assertions over an authenticated/mTLS channel or signed internal mechanism with audience/timestamp/request binding, and block direct backend access. **Never claim the nonce twice** if the gateway already claimed it and the backend trusts the assertion; if the backend verifies directly, unify replay ownership.

The backend filter must enforce the trust contract **consistently**, never arbitrarily trusting Bearer, HMAC, or forwarded identity based on whichever header looks valid.

## 14. Test Matrix for `Authorization` in a Custom HMAC Filter

A test should record **raw wire request if applicable, Servlet-visible header values, parsed credentials, selected credential record, canonical bytes, MAC result, nonce claim count, SecurityContext result, and business side effects**. Simply testing that `parseHeaderValue("...")` returns the right ClientId does not prove the application is secure.

### 14.1. Header Syntax and Duplicate Handling

| Test | Input or Mutation | Expected Result |
| --- | --- | --- |
| H01 | Missing `Authorization` on HMAC-only route | `401`, business does not run |
| H02 | One valid V1 header | Parser returns 6 fields, **not yet** authenticated |
| H03 | Two valid HMAC Authorization values | Reject; do not pick first/last |
| H04 | `Authorization` and `authorization` in raw HTTP | Raw ingress rejects case-insensitive duplicate |
| H05 | Proxy coalesces two Authorization fields | Strict grammar rejects resultant ambiguous value |
| H06 | `Authorization: Bearer ...` | Rejected in HMAC-only chain |
| H07 | `Authorization: Basic ...` | Rejected; never decoded as HMAC |
| H08 | `hmac` / `HMAC` scheme casing | Parsed with identical V1 semantics |
| H09 | `clientId` changed to `clientid` | Reject parameter name violating grammar |
| H10 | Swapping `keyId` and `clientId` order | Reject V1 fixed order |
| H11 | Missing `timestamp` or `signature` | Reject |
| H12 | Adding `role="admin"`/unknown param | Reject, grant no permission |
| H13 | Duplicate `keyId` inside same header value | Reject |
| H14 | Quoted string containing `\"`/backslash escape | Reject per V1 grammar |
| H15 | Quoted value containing comma | Reject, no `split(",")` |
| H16 | Using TAB instead of ASCII SP after scheme/separator | Reject per V1 |
| H17 | Double SP or missing space between params | Reject |
| H18 | Leading/trailing whitespace in value post-Servlet parse | Reject if still present; ingress normalization separate |
| H19 | CRLF/header injection inside Authorization value | HTTP ingress/strict parser rejects |
| H20 | Unicode confusables/zero-width ID | Reject ASCII grammar |
| H21 | Header longer than `MAX_HEADER_CHARS` | Reject before regex and do not log raw input |
| H22 | 19-digit timestamp overflowing `long` | Reject on parse |
| H23 | Nonce violating Base64url alphabet/length/pad bits | Reject before MAC/claim |
| H24 | Signature with `=` padding, `+`/`/`, or non-43 chars | Reject strict Base64url no-pad |

### 14.2. HMAC, Credential Selection, and Replay

| Test | Fixture / Mutation | Expected Result |
| --- | --- | --- |
| C01 | JSON fixture exact bytes | Body length **54**, SHA-256 `6c4c3379...23a4ee` |
| C02 | Canonical key B | **13 lines, 304 UTF-8 bytes**, LF/no final LF |
| C03 | Key A `00..1f` | HMAC Base64url `6fkOmJSyLX1T-nTZn51okmf5AM-ihQ7uX8V-vCATqWY` |
| C04 | Key B `20..3f` | HMAC Base64url `BIDLsx2PdbdEYe4oQWGE95T1PDrFhPsKSYNLOS5PJUo` |
| C05 | Signer/verifier omits `client-id` from canonical input | Golden test fails |
| C06 | Omitting `key-id` or `auth-version` from input | Golden test fails |
| C07 | Changing ClientId after signing, keeping tag B | MAC mismatch or owner rejection |
| C08 | Changing KeyId B→A, keeping tag B | Reject; never try secret B after A |
| C09 | Changing amount/body byte after signing | Reject, zero business side effects |
| C10 | Changing method/path/query/authority | Reject or MAC mismatch |
| C11 | Changing `X-Idempotency-Key` | MAC mismatch |
| C12 | Credential owner differs from claimed ClientId | Reject without issuing principal |
| C13 | Credential algorithm other than `HmacSHA256` | Reject, no algorithm fallback |
| C14 | Credential `PREPARED` | Reject even with valid HMAC |
| C15 | Credential `REVOKED` | Reject even with valid HMAC |
| C16 | Credential `VERIFY_ONLY` within approved overlap | Can verify until deadline; disallowed if compromised |
| C17 | `notBefore` in future or `expiresAt` in past | Reject against trusted now |
| C18 | Bad HMAC with unclaimed nonce | Claim count **0** |
| C19 | Valid HMAC with stale/future signed timestamp | Reject, claim count **0** |
| C20 | Replaying signed nonce N under same verified client | Atomic claim duplicate, reject |
| C21 | Key A→B while reusing nonce N | Reject because replay namespace excludes KeyId |
| C22 | Credential/nonce store outage or unknown outcome | Fail-closed; never use fallback/default secret |

### 14.3. Filter, SecurityContext, and Status Responses

| Test | Setup | Expected Result |
| --- | --- | --- |
| F01 | Missing header to HMAC-only endpoint | Response `401`, no `chain.doFilter` |
| F02 | Parser throws `BadCredentialsException` | Generic `401`, no raw header in response |
| F03 | Unknown client / invalid MAC | Generic `401`, anti-enumeration |
| F04 | Credential store throws `AuthenticationServiceException` | `503`, fail-closed |
| F05 | Nonce store timeout or unknown result | `503`/outage policy, **never 200** |
| F06 | Valid HMAC/time/nonce | Produces `Authentication.isAuthenticated() == true` |
| F07 | Parsed ClientId before MAC verification | No SecurityContext created |
| F08 | Valid HMAC but business authz denied | `403/404` per policy, **no business effect** |
| F09 | `SecurityContextHolder` after request/failure | No principal leaked to next request |
| F10 | Filter registered as global servlet bean and in Security chain | Test catches double invocation |
| F11 | Non-HMAC endpoint on another chain | Not wrongly blocked by custom filter |
| F12 | HMAC endpoint missed by route matcher | Security integration test fails |
| F13 | HMAC endpoint carrying old Basic/Bearer session | No silent auth downgrade |
| F14 | HMAC verifier returns `null` | Never treat anonymous as success |
| F15 | Exception in controller post-authn | SecurityContext cleared in `finally` |
| F16 | Browser `OPTIONS` CORS preflight per policy | CORS handled explicitly, no blanket auth bypass |
| F17 | Servlet async/error redispatch | No double nonce claim or context leak |
| F18 | Filter order vs. AuthorizationFilter | HMAC principal present ahead of authz decision |
| F19 | Valid HMAC with empty authorities | Does not automatically acquire admin role |
| F20 | Authenticated principal whose business scope was revoked | Authorization denies even with valid MAC |
| F21 | `WWW-Authenticate` on `401` | Challenge matches HMAC contract, leaks no key |
| F22 | `Cache-Control: no-store` and sanitized logs | Never cache/expose auth error body |

### 14.4. HTTP Proxy/Gateway, Data Safety, and Distributed State

| Test | Environment / Incident | Expected Result |
| --- | --- | --- |
| I01 | HTTP/1.1 → HTTP/2 lowercase **header names** | Canonical semantics preserved |
| I02 | Proxy lowercases `clientId/keyId/signature` values | Lookup/MAC rejects; never auto-corrected |
| I03 | Duplicate Authorization split at edge, merged at backend | Edge rejects; no first/last parser disagreement |
| I04 | Gateway strips Authorization | HMAC-only backend rejects, no fall-through |
| I05 | Raw URI/query percent encoding rewritten | MAC verifies at right boundary or rejects |
| I06 | Proxy rewrites external Host to internal DNS | Trusted signed external authority remains consistent |
| I07 | Proxy rewrites JSON body | Body digest mismatches or verify ahead of transform |
| I08 | Filter reads body, then controller sees empty | Integration test fails; replayable bounded wrapper needed |
| I09 | Body larger than 64 KiB per V1 | Rejected before unbounded buffering |
| I10 | Two gateways each holding a local nonce map | Integration test catches double replay acceptance |
| I11 | Shared atomic nonce store across replicas | One request/nonce, at most one winner |
| I12 | Key revocation in region A, stale cache at edge B | Negative canary fails if B still accepts old key |
| I13 | Idempotency store keyed by `KeyId` | Regression catches double payment after rotation |
| I14 | Payment retry using new key/time/nonce, same idem | Zero duplicate side effects |
| I15 | Invalid HMAC yet idem cache holds response | Never return cached sensitive result pre-authn |
| I16 | Backend trusts caller-sent `X-Verified-Client` | Negative test catches principal spoofing |
| I17 | Public direct backend route bypassing gateway | Blocked or backend performs equivalent verification |
| I18 | Gateway and backend both claim same nonce | Test enforces single replay owner |
| I19 | KMS/secret manager outage | No fallbacks, no plaintext logs |
| I20 | Multi-tenant colliding `clientId/keyId` across tenants | Credential lookup/owner mapping never confuses tenants |
| I21 | DR restores old secret while losing nonce/idempotency | Fail-closed/reconcile before business logic |
| I22 | Full Authorization in access logs/traces | Redaction/security test fails |

**90 numbered test cases total**: H01–H24 (24), C01–C22 (22), F01–F22 (22), I01–I22 (22). These cases represent **test design**, not an implication that all have been executed. Section 12's code covers only a subset; gateway/Servlet raw wire, body wrappers, SecurityFilterChain, DB/Redis/KMS, and business authorization require dedicated integration environments.

### 14.5. Property-Based Tests and Metamorphic Invariants

Beyond concrete fixtures, fuzz with short/bounded request values:

- For any Authorization value **not matching full V1 grammar**, the parser must never return `Credentials`.
- For any duplicated Authorization header occurrences at raw ingress, the HTTP route must reject before calling the HMAC verifier.
- For any scheme change from HMAC to Basic/Bearer, the HMAC-only chain must not authenticate the client.
- For any post-signing change to `clientId/keyId/version/timestamp/nonce` keeping the same tag, MAC verification must fail (barring negligible MAC collision probability).
- For any credential record whose owner mismatches the claimed client or whose state is revoked, no verified principal may be created even if the tag is mathematically valid.
- For any nonce N already claimed in a verified client namespace, changing KeyId must not allow claiming N a second time within the window.
- For any invalid MAC/time, nonce store claim count must be 0 and business invocation count must be 0.
- For any storage outage/unknown claim outcome, the filter must not invoke the protected controller.
- For any business authorization denial, HMAC success must produce **zero** side effects.
- For any signed request body bytes, the bytes processed by the business controller must be **those exact bytes**, not another representation after parsing or proxy transformation.
- For any request thread/async context reuse, no authenticated principal from a prior request may leak into a subsequent request.
- For any idempotent client retry after key rotation, the stable business scope/fingerprint remains unchanged while nonce/time/HMAC are updated.

A parser test using only Java `String` cannot prove raw-wire HTTP duplicate/header-smuggling safety. Test each layer independently alongside final business outcomes.

## 15. Common Error Scenarios and Solutions

### A. "Take Authorization and Slice Off the First Five Characters"

The filter calls `request.getHeader("Authorization").substring(5)` to get credentials without checking the scheme.

**Analysis:** On Bearer, Basic, or empty headers, slicing yields wrong substrings or exceptions; attackers may trigger fallbacks or 500s. Use a **strict scheme + full grammar parser** and a route-specific HMAC-only chain. Missing/malformed headers return authentication failures and never reach downstream.

### B. "Two Authorization Headers Arrive, Yet getHeader Picks One"

A client sends `Authorization: HMAC ...` and `authorization: Bearer ...`; gateway and backend read different values.

**Analysis:** `getHeader()` cannot prove uniqueness. Use `getHeaders()` at Servlet level to reject multiple visible values, paired with an **ingress raw-wire duplicate guard** ahead of coalescing. Once a proxy drops or merges fields destructively, the information cannot be recovered downstream.

### C. "Splitting on Commas and Putting Params into a HashMap"

A parser receives `Authorization: HMAC clientId="a,b", keyId="x", ...` and calls `map.put(key,value)`.

**Analysis:** Generic quoted strings allow commas/escapes; naive splitting lacks a state machine, and a Map overwrites duplicate params. In this lesson's V1, **forbid commas/escapes in values** and enforce fixed-order grammar; if a generic HTTP parser is needed, implement a proper state machine and reject duplicates/unknowns.

### D. "Header Claims keyId=B While Using Secret A; Server Tries A Next"

A client SDK is rolling out key B yet still signs with A. The verifier looks up B, gets a MAC mismatch, and tries every secret to help the client.

**Analysis:** This is **key confusion/downgrade**; once key A is revoked, the fallback path may let an attacker keep signing. KeyId is signed and exact lookup resolves strictly one credential; mismatch returns `401`. Fix provisioning/signing SDKs instead of trying other secrets.

### E. "Parser Returns clientId, So We Mark Authenticated"

The custom filter constructs `UsernamePasswordAuthenticationToken.authenticated(parsed.clientId(),...)` as soon as regex header parsing succeeds.

**Analysis:** Any attacker knowing the text format can claim any client ID. The parser has not checked HMAC yet. Wait for MAC, owner/state, timestamp, and atomic nonce claim, then construct `VerifiedPrincipal` from the **trusted record**.

### F. "Lowercasing All of Authorization for Easy Comparison"

The code calls `toLowerCase()` on the header value to support HMAC/hmac.

**Analysis:** Only the **scheme token** is case-insensitive; `clientId`, `keyId`, nonce, and Base64url signature are case-sensitive. Lowercasing the whole value corrupts signed input/credential selectors and can pick the wrong client. Use `(?i:HMAC)` solely on the scheme.

### G. "Unable to Read JSON Body After the HMAC Filter Runs"

The filter calls `getInputStream().readAllBytes()` to hash the body, leaving the controller with an empty stream.

**Analysis:** The Servlet body is one-shot. Use a bounded capture/replay request wrapper or verify at trusted ingress; `ContentCachingRequestWrapper` does not turn an already-consumed stream into a replayable one. Never read unboundedly or hash a different body than the verified one.

### H. "Header Parses Cleanly, Yet Amount Is Altered at the Proxy"

Gateway/client signs original JSON, then the proxy re-serializes JSON, and the backend computes SHA-256 on the new bytes.

**Analysis:** An HMAC mismatch is safer than accepting; however, if the gateway verifies ahead of proxy transformation while the backend executes altered bytes, an integrity gap exists. Align on one authentication boundary, signed request representation, and downstream body integrity/identity assertion per contract.

### I. "HMAC Verified, So Why Did the API Return 403?"

Client uses key B validly and passes MAC/time/nonce, yet attempts `payments:create` on an account belonging to another merchant.

**Analysis:** `401` is authentication failure; `403/404` can be authorization/resource policy denial. HMAC only authenticates a principal holding a shared secret; it grants no authority over arbitrary accounts. Never "fix" this by assigning `ROLE_ADMIN` to every authenticated token.

### J. "Credential Store Failed; Skip HMAC to Maintain Availability"

The verifier hits a KMS timeout, so the filter calls `chain.doFilter` to avoid dropping requests.

**Analysis:** This is **fail-open**. Keep protected business routes closed, return `503`/controlled failure, and alert. Never fall back to hardcoded secrets or trust the `clientId` header when the store lacks a record.

### K. "Key A Expired/Revoked, Yet Cache Still Accepts It"

Key A is revoked in the secret manager, yet the gateway holds a long-lived `ACTIVE` cache entry.

**Analysis:** The HMAC remains mathematically valid, yet the credential is no longer permitted to verify. Revocation must propagate/invalidate caches with bounded staleness/SLAs and negative canary tests across regions; never treat a DB update alone as complete revocation.

### L. "Rotating Keys Makes Old Nonces Valid Again"

A client signs a request using key A with nonce N, then signs with key B keeping N; the Redis replay key includes `keyId`.

**Analysis:** The same principal reused N across two key namespaces. Under a per-client policy, the replay key `(environment,verifiedClient,rawNonce)` omits KeyId. Valid retries require a **fresh nonce** and fresh HMAC, keeping the original idempotency key.

### M. "Idempotency Key Present, So Skip MAC Check on Retry"

The first payment committed; a retry carries `X-Idempotency-Key: pay-903`, so the server returns the cached result before checking HMAC.

**Analysis:** An attacker guessing an idempotency key could retrieve cached data. Every attempt must pass current authentication and authorization before looking up or returning idempotency results scoped by verified principal+operation+key. Key rotation must not create a new idempotency namespace for the same intent.

### N. "Gateway Verified HMAC, Backend Trusts External X-Verified-Client"

An external client sends `X-Verified-Client: admin`; the backend trusts it thinking the gateway set it.

**Analysis:** The gateway must strip self-declared headers and emit an **authenticated internal assertion** across a trusted channel; the backend must have no direct public route and never trust unverified strings. Gateway HMAC success does not replace business resource authorization.

### O. "Spring Security Filter Runs Twice"

The filter class carries `@Component`, so Boot auto-registers it as a Servlet Filter, while config also calls `addFilterBefore` in SecurityFilterChain.

**Analysis:** Filtering twice can make the second run reject the nonce or execute under the wrong route/order. The example instantiates `new HmacAuthenticationFilterV1(adapter)` strictly inside the Security chain; if using a bean, explicitly disable Servlet auto-registration and integration-test `filter invocation count`.

### P. "Parsed HMAC in HandlerInterceptor, So No Filter Needed"

An interceptor calls `request.setAttribute("clientId",...)` after Spring Security already evaluated authorization logic.

**Analysis:** `SecurityContext` is not yet populated when policy decisions occur. Place authentication in the Spring Security filter/manager in the right order. Interceptors belong to tracing/business instrumentation, not promoting untrusted tenant/client IDs into verified identities.

### Q. "Browser Users Send OPTIONS; Custom Filter Returns 401"

Browser CORS preflight lacks HMAC Authorization; the route matcher/filter rejects all requests, blocking browser POSTs.

**Analysis:** Configure CORS at trusted ingress/Security chain to permit preflight **matching origin/method/header policy** ahead of authentication when browser clients are genuinely supported. Never let all `OPTIONS`/`HEAD` bypass authentication for protected business operations, and never enable `Access-Control-Allow-Origin: *` arbitrarily on sensitive endpoints.

### R. "Logging Raw Authorization to Debug Signatures"

On HMAC mismatch, the filter logs raw Authorization, secret, canonical body, and exception details.

**Analysis:** Sensitive data and replayable requests leak into logs, traces, and third-party vendor platforms. Log sanitized reason codes, verified principal (once authenticated), trace ID, and cardinality-bounded metrics; restrict log access. **Never** log raw secrets, full signatures, or full bodies.

## 16. Checklist for Implementing Authorization Header Handling in a Custom Authentication Filter

### 16.1. Header Syntax and Parser

- [ ] Clearly define the supported `Authorization` scheme, e.g. this lesson's HMAC V1, **never** confusing it with Basic/Bearer/JWT.
- [ ] Document exact grammar, parameter order/spelling, quoting/escaping, ASCII spacing, casing, length limits, and extension policy.
- [ ] Only the scheme token is case-insensitive; ClientId/KeyId/nonce/signature values follow a case-sensitive contract.
- [ ] Ingress rejects duplicated Authorization **before coalescing**; filter also rejects multiple servlet-visible values via `getHeaders()`.
- [ ] Never use `getHeader()` to infer uniqueness; never use `split(",")` or store params in a Map that overwrites duplicates.
- [ ] Reject Basic/Bearer or malformed/unknown HMAC versions on HMAC-only routes; never silently fall back to an older auth scheme.
- [ ] Regex/parser uses full-value anchors, size limit, ASCII grammar, and rejects CRLF/obs-fold/Unicode confusables.
- [ ] Strict Base64url no-padding: nonce 16 raw bytes/22 chars; signature 32 raw bytes/43 chars with canonical re-encoding check.
- [ ] Timestamp is canonical epoch seconds fitting signed `long`, with no overflow and never using client time as a trusted clock.
- [ ] Header carries signature/tag and metadata, **never raw shared secrets**; never log full Authorization.

### 16.2. Canonical HMAC, Lookup, and Anti-Replay

- [ ] Parsed `version/clientId/keyId/timestamp/nonce` are **signed**, never treated as verified merely because parsing succeeded.
- [ ] Signature output is **never fed back into HMAC input**, avoiding circularity.
- [ ] Signed method/path/query/external authority/Content-Type/idempotency key/body digest are consistently defined per protocol version.
- [ ] Golden fixture body is **54 bytes**, SHA-256 `6c4c3379ec4ee31ee77e54f53acff7099c2e5203ecb6c3eea8e5c3a04523a4ee`.
- [ ] Golden A/B are both **13 lines, 304 UTF-8 bytes**, and full HMAC-SHA256/Base64url tags match independent oracle.
- [ ] Body is captured with a **size bound**, used for MAC computation, and passed to the controller as **exact bytes**, never from an exhausted input stream.
- [ ] Never assume `ContentCachingRequestWrapper` allows re-reading the body after a filter reads ahead; deploy an explicit replayable strategy.
- [ ] Trusted external authority/URI is obtained at a secure ingress boundary, never blindly trusting public `X-Forwarded-Host`/`X-Original-URI`.
- [ ] Credential lookup scopes by environment/client/key (and tenant if needed), checking owner/state/algorithm/notBefore/expiry from a trusted store.
- [ ] Bad MAC **never** tries other keys, a global secret, or a weaker algorithm.
- [ ] Raw 32-byte HMAC tags are compared with `MessageDigest.isEqual` after strict decoding—no truncated tags or plain text comparison.
- [ ] Signed timestamp is validated prior to atomic nonce claim; nonce store is shared across replicas/regions.
- [ ] Replay key is scoped by verified principal, not reset simply because key ID changes during rotation.
- [ ] Nonce TTL covers past tolerance, future skew, and safety margin; unavailable store or unknown claim outcome fails closed.
- [ ] Revoked credentials cannot authenticate via stale caches or backup restores; run multi-gateway negative canaries.

### 16.3. Spring Security and Authorization

- [ ] Authentication lives in Spring Security `SecurityFilterChain`, not only in a HandlerInterceptor.
- [ ] `OncePerRequestFilter` assigns SecurityContext only after **all** credential/HMAC/freshness/nonce checks pass.
- [ ] Filter never calls `chain.doFilter` on authentication failure or infrastructure outage.
- [ ] `SecurityContextHolder` creates a fresh context and clears it in `finally`, preventing leaks across requests/threads.
- [ ] Generic `401` for missing/malformed/bad MAC/revoked/replay; `503` for KMS/store unavailable; `403/404` for authorization denial.
- [ ] `WWW-Authenticate` challenge matches HMAC contract if used; responses never expose secrets or known-key state.
- [ ] Never grant roles/scopes from `clientId`/`keyId`/`role` headers; use trusted authorization policies.
- [ ] Stateless/session/CSRF policies apply strictly to HMAC-only routes; never blanket-disable CSRF for cookie-backed routes.
- [ ] CORS preflight/`OPTIONS` and async/error dispatches have clear policies; never bypass protected business methods.
- [ ] Filter is registered **exactly once** in ordered chains; avoid `@Component` Servlet auto-registration + duplicate `addFilterBefore`.
- [ ] APIs outside the HMAC chain matcher have other security chains/policies so no endpoint slips unprotected.
- [ ] Valid HMAC is insufficient to pay from another owner's resource: enforce principal/action/resource authorization in the business layer.
- [ ] Idempotency runs post-authn/authz; retries for the same business intent retain idempotency key while updating nonce/timestamp/HMAC.
- [ ] Payment provider/DB side effects rely on transactions, unique business references, and reconciliation—never expecting nonces alone to guarantee exactly-once.

### 16.4. Gateway, Testing, and Observability

- [ ] Header names across HTTP/1.1/2/3 are handled case-insensitively while preserving value semantics.
- [ ] Reverse proxies do not strip/merge/pick first Authorization and silently alter downstream principals.
- [ ] Gateway→backend verified identity travels via authenticated internal assertions, never public `X-Verified-Client`.
- [ ] Direct backend access is blocked or performs equivalent authentication.
- [ ] Key rotation/revocation, nonce state, idempotency, and authorization preserve consistency across failover/DR.
- [ ] Raw-wire tests cover duplicate Authorization, quoted params, Host/`:authority`, URI normalization, body rewrites, and header injection.
- [ ] Unit tests prove strict parsing, golden A/B, wrong KeyId/ClientId, stale timestamps, replays, and that bad MAC never claims nonces.
- [ ] Spring integration tests prove `401/403/503`, context cleanup, chain order, filter count, CORS/async, and **zero unauthorized business side effects**.
- [ ] Logs/traces contain no raw shared secrets, full signatures, full Authorization headers, or sensitive bodies; metric labels have bounded cardinality.
- [ ] Incident runbooks exist for leaked HMAC secrets, KMS downtime, gateway misrouting, and lost nonce state.
- [ ] Release gates require **valid parse ≠ authenticated** and **authenticated ≠ authorized**.

## 17. Comprehensive Practice Exercises

### 17.1. Changing Only Scheme Casing

A valid V1 header has `HMAC` changed to `hmac`, keeping all parameters and the tag unchanged.

**Answer:** The parser still accepts it because the scheme is case-insensitive; the golden HMAC does not change because canonical input uses **parsed fields** and the V1 domain prefix rather than scheme casing. Lowercasing `clientId`/`keyId` or the Base64url tag, however, alters the case-sensitive contract and breaks credential lookup/MAC matching.

### 17.2. Reverse Proxy Dropped a Duplicated Authorization

A public request carries two Authorization lines; the proxy forwards only the first, so the backend's `getHeaders()` sees exactly one.

**Answer:** The Servlet filter cannot know an occurrence was stripped by the proxy; **raw-wire duplicate rejection must be enforced at ingress**. The application's strict parser is defense in depth, not a replacement for gateway validation.

### 17.3. Rotating Key A→B While Reusing Nonce

A client sent `nonce=N` with key A and succeeded. Switching to key B, the client re-signs with B and N; the new HMAC is completely valid.

**Answer:** Because the replay store is scoped by verified client, the second attempt is rejected. Valid retries need a fresh nonce and fresh HMAC; for the same payment intent, the **idempotency key remains unchanged**.

### 17.4. Valid HMAC Targeting Another Owner's Account

`merchant-42` sends valid MAC/time/nonce, yet the body specifies `merchant-73`'s account.

**Answer:** The filter may authenticate `merchant-42`, yet business authorization must reject with zero side effects. `isAuthenticated()` does not prove permission on the resource.

### 17.5. HMAC Store Timeout

The secret manager/KMS or shared nonce store loses connectivity during verification.

**Answer:** The filter must fail closed, return `503`/controlled service error, and never call the controller. Never use cached default secrets, hardcoded keys, or trust the `ClientId` header.

### 17.6. Filter Reads Request Body Before Controller

The filter calls `request.getInputStream().readAllBytes()` to hash, leaving the controller with an empty body.

**Answer:** Never read the body unboundedly or consume a one-shot stream without a replay strategy. Use a bounded, Servlet-compatible replayable wrapper or verify at trusted ingress; test that the controller receives the **exact signed bytes**.

### 17.7. Client Adds `X-Role: admin`

With a valid HMAC header, the client sends an unsigned `X-Role: admin` header and the backend grants admin access.

**Answer:** This is an authorization bug. Regardless of whether `X-Role` is signed, self-declared roles **grant no permissions**; enforce trusted policy/delegation.

### 17.8. Self-Assessment Criteria

Learners should be able to explain why `getHeader()` does not verify uniqueness, why scheme casing differs from parameter value casing, why strict V1 grammar is required, when the parser returns `Credentials` without `Authentication`, and why the hashed body must match the executed body. Technically, learners reproduce the exact **13-line/304-byte** canonical input and both golden HMAC tags, then demonstrate that invalid Authorization, failed MAC, replay, or store outage all **never reach business logic**.

**Conclusion:** *Reading the authorization header* in a custom HMAC filter is a **security boundary**, not simple string splitting. The server must read exactly one field, distinguish the auth scheme, and parse against a bounded versioned grammar; `clientId/keyId/timestamp/nonce` must be bound to the canonical request. Only once the verifier selects the right shared secret and verifies **raw HMAC, freshness, and atomic nonce claim** may Spring Security create a verified principal. Gateways/proxies, body streams, and filter ordering must be tested together; **authorization, resource ownership, and idempotency remain independent steps** after authentication.
