# Designing an authorization scheme for HMAC request authentication

## 1. Why design an authorization scheme instead of adding ad-hoc signatures?

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module studies how to **authenticate HTTP requests using HMAC** based on a shared secret and a canonical request, including method, URI, signed headers, or raw body digest. A secure system must also verify signatures server-side, prevent replay with timestamp/nonce, manage key rotation, handle proxies/gateways, and **distinguish authentication from authorization**.

The topic **“Designing an authorization scheme”**, in the **“Authorization header”** chapter, poses a very specific question: *Under what rules does the client transmit the key identifier, timestamp, nonce, and HMAC signature via the `Authorization` header so that the server can parse, verify, and upgrade the protocol?*

An ad-hoc system without a contract might produce requests like the following:

```http
Authorization: abc123
Authorization: HMAC <some-random-parameters>
X-Signature: ...
X-Key-Id: ...
X-Algorithm: SHA-1
```

These approaches are ambiguous: what is `abc123`, which encoding, which scheme name, are timestamp/nonce required, which headers are signed, is HMAC computed from the raw URI or decoded URI, is the client allowed to change the algorithm, and how does the server handle duplicate `Authorization` headers? If every SDK and gateway interprets it differently, **signature mismatch**, **parser differential**, or **authentication bypass** can easily occur.

HTTP already has a framework for carrying credentials: the `Authorization` header consists of an **authentication scheme** and credential data according to that scheme. We can define a custom scheme, such as `HMACv1`, with exact parameter syntax, semantics, and HMAC rules.

Example of the target format in this lesson:

```http
POST /v1/tenants/t-42/payments?mode=instant HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: HMACv1 keyid="merchant-42:k3", timestamp="1767268800", nonce="7d46b2dd65d618a32ba74de99da88d80", signedheaders="content-type", signature="<padded-base64-hmac-sha256>"

{"amountMinor":125000,"currency":"VND"}
```

The snippet above is **illustrative**; `signature` is a placeholder and the timestamp corresponds to a historical fixture point in time, so it cannot be sent as-is for HMAC verification in production. This lesson explains how to turn this idea into a **complete wire contract**, with Java 17+ code and tests.

> **Core distinction:** The header named `Authorization` primarily **carries credentials for authentication**. The fact that a client sends `Authorization: HMACv1 ...` and the server verifies it successfully **does not mean the client has been authorized** to read/write the resource. Permissions are determined separately based on the authenticated principal, action, and actual resource.

### Learning objectives

After this lesson, you can:

1. Distinguish HTTP **auth-scheme**, `Authorization`, `WWW-Authenticate`, `Proxy-Authorization`, and the application's authorization decision.
2. Design the scheme name, required auth-param set, encoding syntax, and how to handle duplicate/missing/unknown parameters.
3. Bind the `HMACv1` scheme to a server-controlled **canonical version, HMAC algorithm, key policy, audience, and signed headers**.
4. Define which parts of `Authorization` are **included in canonical bytes**, avoiding signing `signature` itself which causes a circular dependency.
5. Write Java 17+ for an auth-param parser, canonical builder, client signer, and assemble a verifier without bypassing security controls.
6. Handle HTTP 401/403/407, challenges, malformed credential errors, multiple schemes, and key rotation.
7. Test requests through proxies, HTTP/2 gateways, TLS termination, duplicate headers, timestamp/nonce/replay, and authorization.

## 2. HTTP authentication framework: four concepts often loosely called “authorization”

HTTP uses the term **authentication scheme** to classify how credentials are sent in `Authorization`. Familiar examples:

```http
Authorization: Basic <base64-user-colon-password>
Authorization: Bearer <access-token>
Authorization: HMACv1 keyid="merchant-42:k3", timestamp="...", nonce="...", signedheaders="content-type", signature="..."
```

These schemes **differ in mechanism**:

- **Basic** transmits a username/password pair via an encoding; Base64 **does not encrypt secrets**.
- **Bearer** uses a possession token: anyone who has the token and meets policy can present it; it does not by default have an HMAC binding the HTTP request/body.
- **HMACv1** in this lesson requires the client **to compute a separate MAC per HTTP request**, from a shared secret and canonical bytes; the shared secret is not sent.

The name `HMACv1` itself is just a **scheme label** for the verifier to select the parser/contract. It does not make HMAC stronger or automatically stop replay. Strength comes from the right HMAC algorithm, sufficient secret entropy, consistent signed fields, freshness, nonce state, and access control.

### 2.1 The Authorization header and authorization decision are not the same

| Component | Role | What is it not yet sufficient to prove? |
| --- | --- | --- |
| `Authorization: HMACv1 ...` | Carries credentials and request signing parameters | Does not yet prove the MAC is valid, the key is still active, or permissions exist. |
| `keyid` | Lets the server look up the right key metadata/secret | Only a **client-claimed** identifier, not yet a principal. |
| `signature` | Encoded HMAC tag sent over HTTP | Not valid until the server independently computes the expected MAC. |
| `timestamp` and `nonce` | Provide anti-replay data, included in the HMAC | Timestamp does not self-prove correct time; nonce does not self-prove unused. |
| **Authenticated principal** | Identity bound to key metadata **after verification** | Does not prove permissions across all tenants/resources. |
| **Authorization policy** | Decides whether the principal can perform the action on the resource | Does not replace HMAC authentication and anti-replay. |

For example, merchant `merchant-42` uses a valid HMAC to call `POST /v1/tenants/t-99/payments`. The signature may be completely valid because the merchant knows the secret. However, if the merchant is only allowed to access `t-42`, the backend **must return an authorization error**. The fact that the path is signed does not turn the path into a **grant**.

### 2.2 HTTP headers and status codes to know

| HTTP component | Purpose |
| --- | --- |
| `Authorization` (request) | Client credentials intended for the origin server or system acting as the verifier. |
| `WWW-Authenticate` (response) | Server issues a challenge for the supported scheme, typically used with `401 Unauthorized`. |
| `401 Unauthorized` | Despite the word “Unauthorized” in its historical name, actually used for **missing or invalid credentials**. A `401` response under the HTTP authentication framework needs an appropriate challenge. |
| `403 Forbidden` | Server understands the request but refuses to fulfill it, typically due to **insufficient permissions** after authentication. |
| `Proxy-Authenticate` and `Proxy-Authorization` | Authentication between the client and an **HTTP proxy** per the HTTP framework, not default origin-server HMAC credentials. |
| `407 Proxy Authentication Required` | Proxy requires proxy authentication; do not confuse with `401` from the API origin. |

Example general challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMACv1 realm="payments-api"
Cache-Control: no-store
Content-Type: application/problem+json

{"type":"authentication_required","detail":"Valid request authentication is required"}
```

`realm` is only a server-defined protection scope label and **does not** contain the shared secret, existing key IDs, expected signature, salt, or user identity. HMAC schemes usually require out-of-band contract/provisioning documentation beyond the challenge; do not put secrets or canonical content into `WWW-Authenticate`.

**Note:** Not every error needs to return details distinguishing `unknown_key`, `revoked_key`, `bad_mac`, or `nonce_replayed` to the client. Returning a generic authentication error and recording internal telemetry helps limit key enumeration; however, dependency failures such as vault/nonce store unavailable may require a 503 response under a **fail-closed** policy.

## 3. Threat model and requirements for an HMAC Authorization scheme

Scheme design should start from the capabilities of senders and intermediaries.

### 3.1 Actors and attack surface

```mermaid
flowchart LR
    C[Client holding shared secret] -->|HTTPS + Authorization HMACv1| G[Ingress/API gateway]
    A[Attacker can send HTTP and replay bytes] -->|Forged or captured request| G
    G -->|Raw request or protected context| V[HMAC verifier]
    V --> K[Key registry/secret provider]
    V --> N[Timestamp + nonce store]
    V --> I[Authenticated principal]
    I --> P[Authorization policy]
    P --> B[Business service / resource]
```

An attacker can:

- Send a crafted `Authorization` header with a random key ID, fake signature, unknown parameters, duplicate params, or a very long string;
- Send two `Authorization` headers with different casing or a header with a comma-joined list of values that the framework automatically merges;
- Alter the method, URL, query, body, `Content-Type`, or an **unsigned** auth parameter;
- Copy a signed request verbatim and **replay** it within the time window;
- Act through a proxy/gateway to cause rewriting of raw URI/query, HTTP/2 `:path`, or headers;
- Try to use a valid key in a **different audience/tenant**;
- Try to force the verifier to support a weak scheme/algorithm/canonical version;
- Read logs/APM if `Authorization` is accidentally leaked externally.

A **legitimate** client might also intentionally sign a request to a resource outside its granted permissions. Therefore, an authorization layer must follow authentication. If the shared secret is leaked, an attacker can **sign new requests**, not just replay old ones: key revocation and auditing are required.

### 3.2 Non-negotiable requirements

1. **One clearly identified scheme:** use `HMACv1`; do not infer the algorithm or version from an arbitrary client-declared string.
2. **Exactly one `Authorization` header:** reject duplicates at ingress before the framework loses occurrence information.
3. **Strict grammar, bounded input:** the parser bounds length, ASCII/control characters, auth-param names/values; rejects duplicate, unknown, or missing required params.
4. **Metadata governs the key:** key ID is only a selector; secret, principal, audience, algorithm, canonical version, and key status come from a trusted registry.
5. **Independent canonical byte contract:** method, raw URI, signed header values, Authorization params, and body are included as **exact bytes**.
6. **Do not sign the entire raw `Authorization` header:** the `signature` field is the HMAC output so it would cause a circular dependency; sign **the necessary auth params** as canonical lines.
7. **MAC bytes compared in timing-safe manner:** Base64-decode, require full 32-byte HMAC-SHA256, compare with `MessageDigest.isEqual`.
8. **Anti-replay:** timestamp is signed, nonce is signed and atomically reserved in a shared store; clock health/TTL are correct.
9. **No credential leakage:** HTTPS, log redaction, secret management, proper HTTP response cache policy.
10. **Authentication does not grant authorization:** authorization reads the actual resource post-routing and checks the principal/current policy.

## 4. Choosing the wire format: `Authorization: HMACv1 ...`

The HTTP authentication framework has the conceptual form:

```abnf
Authorization = credentials
credentials   = auth-scheme [ SP ( token68 / #auth-param ) ]
```

In this lesson, the `HMACv1` scheme uses an **auth-param list** (`name=value`, quoted values) rather than a single `token68`. This is a **custom scheme defined for teaching**, not a public standard that arbitrary servers must understand.

### 4.1 Proposed wire format

```http
Authorization: HMACv1 keyid="merchant-42:k3", timestamp="1767268800", nonce="7d46b2dd65d618a32ba74de99da88d80", signedheaders="content-type", signature="<base64-padded-tag>"
```

Components:

| Auth-param | Required? | Contract format | Meaning |
| --- | --- | --- | --- |
| `keyid` | Yes | `[A-Za-z0-9._:-]{1,100}` | Exact lookup for key metadata; **not** the secret. |
| `timestamp` | Yes | `(0|[1-9][0-9]{0,11})` | Unix epoch **seconds**, not milliseconds. |
| `nonce` | Yes | `[0-9a-f]{32}` | 16 random bytes, lowercase hex-encoded; fresh per attempt. |
| `signedheaders` | Yes | Exactly `content-type` in AUTHZ-V1 | Declares the server-pinned set of signed HTTP headers. |
| `signature` | Yes | Standard padded Base64 of **32-byte** HMAC-SHA256 | Final HMAC tag; **do not include this raw value in canonical**. |

This contract uses **lowercase** auth-param names when the client serializes. HTTP auth-param names and auth-scheme are handled **ASCII case-insensitively**; the server normalizes names for checking, but **does not lowercase values** (key IDs can be case-sensitive). The order of auth-params carries no cryptographic meaning; the parser may accept a different order if each param is unique and properly formatted. The canonical request uses a **fixed order** per version, **not** the wire appearance order.

### 4.2 Why use quoted-string for values?

For example, a Base64 signature can contain `+`, `/`, and `=` padding. Placing them inside double quotes makes it easy for the scheme to define an unambiguous transport representation. However, **quoted-string has its own escaping rules**; one must not carelessly `split(",")` or `split("=")` for arbitrary header forms.

AUTHZ-V1 intentionally requires:

- Each value lies within a pair of `"..."`.
- Only characters belonging to **each parameter's allowlist** are accepted after parsing.
- No commas, quotes, backslashes, CRLF, control characters, or extended UTF-8 in AUTHZ-V1 values.
- The parser can reject `quoted-pair` with backslashes even if broader HTTP grammar permits it; that is a **scheme version constraint**.
- Commas are allowed to separate **auth-params outside quoted strings**, with controlled optional SP/HTAB.
- Extra, duplicate, empty parameters, or token68 without key-value are rejected.

Do not confuse HTTP auth-param with **HTTP Structured Fields**: `Authorization` here belongs to the HTTP authentication framework and scheme-defined grammar; do not blindly apply a Structured Fields parser library and assume equivalent results.

### 4.3 Do not let the client declare the algorithm or canonical version

Do not add:

```http
Authorization: HMACv1 keyid="merchant-42:k3", algorithm="HmacSHA1", canonical="legacy-v0", ...
```

If the client controls the algorithm/version, an attacker can attempt a downgrade path or find a legacy canonicalizer that skips critical body/headers. In this lesson, `HMACv1` maps to **the AUTHZ-V1 contract** and **HmacSHA256**; server-side key metadata must match both. To change the mechanism, design `HMACv2` with clear golden vectors, migration policy, and key pinning.

**There is no “default secret”** if a key ID does not exist. Do not iterate through multiple keys to see which one passes verification. One key ID corresponds to **exactly one key record** with its principal/audience and verification state.

### 4.4 Encodings to avoid

| Approach | Problem |
| --- | --- |
| `Authorization: HMAC <base64(secret:signature)>` | Risks **sending the secret** over the wire; Base64 does not encrypt. |
| `Authorization: HMACv1 a=b,c=d` with naive split parser | Breaks easily on quoted values/escaping or duplicate params. |
| `Authorization: HMACv1 <keyid>:<signature>` | Needs complex escaping/delimiter contract, lacks timestamp/nonce. |
| `Authorization: Bearer <hmac-tag>` | Mixes two authentication semantics; an HMAC tag is not naturally a standalone bearer token. |
| `X-HMAC-Signature` without scheme/key policy binding | Hard to version, easy to confuse when gateway/Bearer middleware runs alongside. |
| Two occurrences of `Authorization` | One layer picks first, another picks last → parser differential. |
| Keeping `signature` in the canonical header itself | Circular dependency, impossible to compute consistently. |

## 5. Handling multiple schemes, multiple headers, and challenges

An API may accept `Bearer` for users and `HMACv1` for partners, but should decide **by endpoint/trust policy**, not “try everything until authentication succeeds”.

### 5.1 Scheme selection is a security decision

Example policy:

```text
POST /v1/tenants/{tenant}/payments
  required authentication scheme: HMACv1
  version: AUTHZ-V1
  key metadata audience: payments-api/prod

GET /v1/me
  required authentication scheme: Bearer
  token issuer/audience/scopes: server-side policy
```

If a client sends a Bearer token to an endpoint requiring HMAC, the server **rejects** it per route policy. Do not automatically downgrade `Bearer → Basic → legacy HMAC`, and do not treat an alternative header like `X-API-Key` as sufficient to bypass body signing.

### 5.2 Duplicate headers and comma coalescing

HTTP field names are ASCII case-insensitive. Reject:

```http
Authorization: HMACv1 keyid="merchant-42:k3", ...
authorization: Bearer abcdef
```

An HTTP adapter that returns only a single `String` or auto-merges headers may have already lost vital information. The ingress layer should obtain the **number of Authorization occurrences**, require **exactly one**, and forbid spoofed comma-joined credentials. In this lesson's example, valid commas are only **auth-param delimiters inside a single credential**, not a concatenation of two `Authorization` credentials.

Do not rely on `getFirst()` without checking for duplicates. If the framework/gateway cannot observe multiple occurrences, place the check at the **earliest trusted HTTP parser** and pass a validated representation to the verifier.

### 5.3 401, 403, and 407 should not be mixed up

```text
Missing/wrong scheme header:
  401 + WWW-Authenticate: HMACv1 realm="payments-api"

Bad MAC, invalid key, timestamp/nonce replay:
  authentication error per policy, typically 401 + generic challenge

HMAC/time/nonce pass but principal lacks tenant permission:
  403 or 404 depending on resource-disclosure policy

Proxy needs credentials for client to use proxy:
  407 + Proxy-Authenticate; DO NOT replace origin-server HMAC scheme
```

A 401 response **must not** include the expected MAC, raw canonical request containing sensitive data, list of key IDs, or messages like “key revoked at ...”. Detailed classifications can be logged in protected internal telemetry. `WWW-Authenticate` may include multiple challenges if the server genuinely supports multiple schemes, though sensitive endpoints should limit ambiguity/downgrade.

## 6. AUTHZ-V1 contract: which bytes are signed?

This is the complete sample contract used for this lesson; the canonical name is `HMAC-REQUEST/AUTHZ-V1` and the wire scheme is `HMACv1`. **The two labels have different meanings:** the wire scheme selects the parser; the canonical version separates signature domains and pins order/delimiters.

### 6.1 Component-by-component rules

| Attribute | AUTHZ-V1 rule |
| --- | --- |
| Method | `POST` matching the actual method sent, no method override. |
| Raw target | Origin-form `/v1/tenants/t-42/payments?mode=instant`; **must not** carry scheme/host/fragment. |
| URI/query canonicalization | Preserve raw path/query percent-encoding and order; validate/reject ambiguous paths/duplicate security-sensitive query params. |
| Audience | `payments-api/prod` **taken from server config and key metadata**, do not trust client-claimed `Host` or `X-Forwarded-Host`. |
| Signed HTTP headers | Exactly `content-type` in AUTHZ-V1; singleton header, canonical value `application/json`. |
| Authorization auth params | `keyid`, `timestamp`, `nonce`, `signedheaders` each have canonical lines; `signature` **does not**. |
| Body | Raw application bytes after HTTP framing, before any content transform; sample **rejects Content-Encoding**. |
| Body size | Actual byte count `bodyBytes.length`, ASCII decimal. |
| Body digest | SHA-256(raw body bytes), 64 lowercase hex. |
| HMAC | `HmacSHA256`, **32-byte** raw tag; JCA `Mac`. |
| Signature text | Standard padded Base64, exactly 44 ASCII characters, strict decode/re-encode. |
| Timestamp | Canonical ASCII Unix epoch seconds, signed, illustrative [-300s,+30s] window policy. |
| Nonce | 128-bit CSPRNG, 32 lowercase hex, signed, atomically reserved per principal+audience. |
| Canonical bytes | UTF-8, **12 lines** joined by LF `0x0A`, **no trailing LF**. |

**Do not sign the entire raw `Authorization` header text.** Auth-param names/ordering/OWS are transport syntax that can vary; the verifier parses out **validated values**, then places them into fixed canonical lines. Valid case-insensitive schemes still map to the same canonical version if key policy permits.

### 6.2 Canonical request: exactly 12 lines

```text
HMAC-REQUEST/AUTHZ-V1
HMAC-SHA256
POST
/v1/tenants/t-42/payments?mode=instant
audience:payments-api/prod
content-type:application/json
auth-keyid:merchant-42:k3
auth-timestamp:1767268800
auth-nonce:7d46b2dd65d618a32ba74de99da88d80
auth-signedheaders:content-type
body-size:<actual-body-byte-count>
body-sha256:<sha256-hex-of-actual-body>
```

The `body-size`/`body-sha256` lines above are only a **template**; before signing, placeholders must be replaced with values **computed from the frozen raw body bytes**. Do not add line numbers, leading/trailing spaces, CR characters, BOM, or a trailing newline. The `auth-...` line names are fixed by version; they do not depend on how auth-param names were capitalized on the wire.

### 6.3 Why not sign `signature`?

If the raw `Authorization` header including `signature=S` were placed into canonical itself, we would need:

```text
S = HMAC(secret, canonical(..., S, ...))
```

This is a **self-referential** relation not found in normal HMAC request signing contracts. Instead:

```text
1) Freeze method, raw URI, Content-Type, body, keyid, timestamp, nonce.
2) Canonicalize into exactly 12 lines (WITHOUT signature).
3) HMAC-SHA256(secret, canonicalBytes) -> raw 32-byte tag.
4) Padded Base64 -> signature text.
5) Put signature text into Authorization header.
6) Server parses header, independently canonicalizes actual received request, and compares tag.
```

On the other hand, **key ID and timestamp/nonce still must be signed**. If only method/URI/body were signed while leaving timestamp or nonce outside the MAC, an attacker could alter those values to evade replay policy.

### 6.4 When a service needs to sign additional headers

Suppose an API uses `X-Tenant-Id`, `Idempotency-Key`, `X-Target-Account`, or a header altering method/behavior:

- If they affect **resource, tenant, side effect, or outcome**, they must be protected under the canonical contract or equivalently forbidden/safely controlled.
- The AUTHZ-V1 contract **does not** allow such business headers in the payment example; the tenant lies in the signed **raw target**, yet **authorization by principal is still mandatory**.
- When adding new headers, release a **new version** with an updated signed header manifest and golden vectors.
- Do not let the client choose `signedheaders="content-type"` to drop a mandatory header; the server must **pin the manifest** by version/key.

**Specifically:** An `Idempotency-Key` header must not be used to return cached business results if it is not signed/bound. If an API supports safe payment retries, upgrade to a contract with a signed idempotency key or a fully designed server-side mechanism.

## 7. Walking step-by-step through an HMACv1 request

### 7.1 Request snapshot

The client intends to send:

```http
POST /v1/tenants/t-42/payments?mode=instant HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: HMACv1 keyid="merchant-42:k3", timestamp="1767268800", nonce="7d46b2dd65d618a32ba74de99da88d80", signedheaders="content-type", signature="<computed-padded-base64>"

{"amountMinor":125000,"currency":"VND"}
```

The client needs to serialize the body **once**, obtaining the exact UTF-8 bytes to be sent. Do not hash a Java `Map`/object and then let the HTTP library re-serialize it with different whitespace/order.

### 7.2 Preparing the body digest

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

byte[] body = "{\"amountMinor\":125000,\"currency\":\"VND\"}"
        .getBytes(StandardCharsets.UTF_8);

int bodySize = body.length;
String digest = HexFormat.of().formatHex(
        MessageDigest.getInstance("SHA-256").digest(body));
```

`bodySize` counts **bytes**, not Java `String.length()`. A body with Vietnamese text or emoji will have a byte count different from the number of Java UTF-16 code units; binary bodies still hash raw bytes.

### 7.3 Canonical without raw Authorization header

After computing the digest, the canonical request:

```text
HMAC-REQUEST/AUTHZ-V1
HMAC-SHA256
POST
/v1/tenants/t-42/payments?mode=instant
audience:payments-api/prod
content-type:application/json
auth-keyid:merchant-42:k3
auth-timestamp:1767268800
auth-nonce:7d46b2dd65d618a32ba74de99da88d80
auth-signedheaders:content-type
body-size:<replace-with-body.length>
body-sha256:<replace-with-body-sha256-hex>
```

The two placeholders are merely annotations. Do not use this literal string for signing. In actual code:

```text
canonicalText  = String.join("\n", exactly12Lines)
canonicalBytes = canonicalText.getBytes(UTF_8)
macBytes       = HMAC_SHA256(secretBytes, canonicalBytes)
signatureText  = Base64.getEncoder().encodeToString(macBytes)
```

### 7.4 Server verifies independently

1. Ingress confirms **exactly one** Authorization header and valid body size/framing.
2. Parser accepts `HMACv1` and the exact five auth params; rejects duplicates, unknowns, malformed syntax.
3. Server looks up `keyid` **exact** to retrieve key metadata/secret, version `AUTHZ-V1`, algorithm `HmacSHA256`, audience `payments-api/prod`, key status, and principal.
4. Server takes the **actually received** HTTP method, **raw target**, `Content-Type`, and raw body. Builds the exact 12 canonical lines using its own rules, without trusting canonical text from the client.
5. Strict-decodes `signature` into exactly 32 bytes; computes expected HMAC and compares using `MessageDigest.isEqual`.
6. Checks the time window against a trusted clock, key status not revoked, and reserves the nonce via an atomic store.
7. Only then creates the authenticated principal and checks **authorization on the actual tenant/resource**.

**Do not try** multiple canonical formats, multiple secrets, or drop the body hash to make a request pass when gateway/encoding errors occur. Any contract change requires explicit versioning.

## 8. Java 17+: strict parser for HMACv1 auth-params

The following code writes a parser **scoped to AUTHZ-V1**, not intended to replace a general HTTP grammar library. It:

- Accepts **one** header value; the caller must have already rejected duplicate `Authorization` occurrences.
- Accepts scheme and **parameter names ASCII case-insensitively**.
- Parses `name="value"` with comma separators and optional SP/HTAB, **without** doing a naive `split(",")`.
- Rejects quotes/backslashes/control/newlines/extended Unicode and duplicate/unknown/missing params.
- Validates values against allowlists and requires signature to be exactly 44 standard padded Base64 characters.
- Does not conclude the HMAC is valid: this is only the **syntax parser**.

### 8.1 `HmacAuthorizationV1`

```java
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class HmacAuthorizationV1 {
    private HmacAuthorizationV1() {}

    public record Credentials(
            String keyId,
            String timestamp,
            String nonce,
            String signedHeaders,
            String signature) {}

    private static final Set<String> REQUIRED =
            Set.of("keyid", "timestamp", "nonce",
                   "signedheaders", "signature");

    public static Credentials parse(String input) {
        if (input == null || input.isEmpty() || input.length() > 1024) {
            throw new IllegalArgumentException("Bad Authorization size");
        }
        // AUTHZ-V1 intentionally accepts only non-control ASCII.
        for (int k = 0; k < input.length(); k++) {
            char c = input.charAt(k);
            if (c == '\r' || c == '\n' || c < 0x20 || c > 0x7e) {
                if (c != '\t') {
                    throw new IllegalArgumentException(
                            "Invalid Authorization character");
                }
            }
        }

        int pos = 0;
        // Scheme HMACv1: ASCII token, matched case-insensitively.
        while (pos < input.length()
                && (asciiAlphaNum(input.charAt(pos))
                    || input.charAt(pos) == '-')) pos++;

        if (!"HMACv1".equalsIgnoreCase(input.substring(0, pos))) {
            throw new IllegalArgumentException("Wrong authentication scheme");
        }
        if (pos == input.length() || input.charAt(pos) != ' ') {
            throw new IllegalArgumentException("Missing scheme separator");
        }

        pos = skipOws(input, pos);
        Map<String, String> params = new HashMap<>();
        while (pos < input.length()) {
            int nameStart = pos;
            if (!asciiLetter(input.charAt(pos))) {
                throw new IllegalArgumentException("Missing auth-param name");
            }
            pos++;
            while (pos < input.length()
                    && (asciiAlphaNum(input.charAt(pos))
                        || input.charAt(pos) == '-')) pos++;

            String name = input.substring(nameStart, pos)
                    .toLowerCase(Locale.ROOT);
            if (!REQUIRED.contains(name) || params.containsKey(name)) {
                throw new IllegalArgumentException(
                        "Unknown/duplicate auth-param");
            }

            pos = skipOws(input, pos);
            if (pos >= input.length() || input.charAt(pos++) != '=') {
                throw new IllegalArgumentException("Missing equals");
            }
            pos = skipOws(input, pos);
            if (pos >= input.length() || input.charAt(pos++) != '"') {
                throw new IllegalArgumentException("Expected quoted value");
            }

            int valueStart = pos;
            while (pos < input.length() && input.charAt(pos) != '"') {
                char ch = input.charAt(pos++);
                // Contract values cannot contain commas/escaping/OWS.
                if (ch < 0x21 || ch > 0x7e
                        || ch == '\\' || ch == ',') {
                    throw new IllegalArgumentException("Bad value character");
                }
            }
            if (pos >= input.length()) {
                throw new IllegalArgumentException("Unclosed quoted value");
            }
            String value = input.substring(valueStart, pos++);
            params.put(name, value);

            pos = skipOws(input, pos);
            if (pos == input.length()) break;
            if (input.charAt(pos++) != ',') {
                throw new IllegalArgumentException("Expected comma");
            }
            pos = skipOws(input, pos);
            if (pos == input.length()) {
                throw new IllegalArgumentException("Trailing comma");
            }
        }

        if (!params.keySet().equals(REQUIRED)) {
            throw new IllegalArgumentException("Missing auth-param");
        }

        String key = params.get("keyid");
        String time = params.get("timestamp");
        String nonce = params.get("nonce");
        String signed = params.get("signedheaders");
        String sig = params.get("signature");

        if (!key.matches("[A-Za-z0-9._:-]{1,100}")
                || !time.matches("(0|[1-9][0-9]{0,11})")
                || !nonce.matches("[0-9a-f]{32}")
                || !"content-type".equals(signed)
                || !sig.matches("[A-Za-z0-9+/]{43}=")) {
            throw new IllegalArgumentException("Invalid auth-param format");
        }

        return new Credentials(key, time, nonce, signed, sig);
    }

    private static int skipOws(String value, int pos) {
        while (pos < value.length()
                && (value.charAt(pos) == ' '
                    || value.charAt(pos) == '\t')) pos++;
        return pos;
    }

    private static boolean asciiLetter(char ch) {
        return ch >= 'A' && ch <= 'Z' || ch >= 'a' && ch <= 'z';
    }

    private static boolean asciiAlphaNum(char ch) {
        return asciiLetter(ch) || ch >= '0' && ch <= '9';
    }
}
```

**Parser limitations and operating conditions:**

- This parser **does not** accept every form of `quoted-string` that general HTTP authentication grammar might permit; it intentionally uses a **safe subset** of AUTHZ-V1. When upgrading versions, update and test separately rather than silently “parsing more broadly”.
- Scheme `HMACv1` and param names are matched ASCII case-insensitively; values remain **case-sensitive**. `merchant-42:k3` and `Merchant-42:k3` are **two key IDs** if the registry defines them so.
- Tabs are accepted only in **OWS** regions, not inside quoted-string values.
- The signature regex checks length and alphabet, but the parser **does not yet verify canonical padding bits**. The verification step still needs Base64 decode + re-encode to accept only one representation.
- The parser is called **after** checking the number of Authorization header occurrences; it does not auto-fix or merge duplicate headers.
- Control characters, obs-fold/CRLF, escaped quotes, commas inside values, unknown params, and trailing commas are all rejected instead of guessed.
- Strict parsing is **preprocessing on untrusted input**. Do not use `Credentials.keyId()` as a business principal and do not log the full `input`.

### 8.2 Testing the parser with sample inputs

```java
String good =
    "HMACv1 keyid=\"merchant-42:k3\", "
  + "timestamp=\"1767268800\", "
  + "nonce=\"7d46b2dd65d618a32ba74de99da88d80\", "
  + "signedheaders=\"content-type\", "
  + "signature=\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"";

HmacAuthorizationV1.Credentials c =
        HmacAuthorizationV1.parse(good);

if (!c.keyId().equals("merchant-42:k3")
        || !c.signedHeaders().equals("content-type")
        || c.signature().length() != 44) {
    throw new AssertionError("Parser contract mismatch");
}

// Intentionally missing nonce => IllegalArgumentException.
String bad =
    "HMACv1 keyid=\"merchant-42:k3\", "
  + "timestamp=\"1767268800\", signedheaders=\"content-type\", "
  + "signature=\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"";
```

The string `good` contains a **well-formatted dummy signature**, not a valid HMAC. Passing `parse` proves syntax only; when using a real secret, if this signature does not match the expected MAC, the verifier **must reject**.

## 9. Java 17+: canonical builder and HMACv1 client signer

To test accurately “which bytes are signed”, we separate:

- `AuthzCanonicalV1.build(...)`: server/client can share the contract **descriptively**, while implementations need independent testing.
- `AuthzRequestSignerV1.sign(...)`: the client prepares the snapshot and builds the `Authorization` value.

The code below is a Java 17-compatible academic sample. It fixes the endpoint and restricts the raw URI; production requires an HTTP adapter capable of obtaining the exact **raw request target at the trust boundary** and preventing parser differentials.

### 9.1 `AuthzCanonicalV1`: 12 UTF-8/LF lines

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Objects;

public final class AuthzCanonicalV1 {
    public static final String AUDIENCE = "payments-api/prod";
    public static final String SIGNED_HEADERS = "content-type";

    private AuthzCanonicalV1() {}

    public static byte[] build(
            String method,
            String rawTarget,
            String contentType,
            String keyId,
            String timestamp,
            String nonce,
            byte[] bodyBytes) {

        Objects.requireNonNull(bodyBytes, "bodyBytes");
        if (!"POST".equals(method)
                || !"application/json".equals(contentType)
                || keyId == null
                || !keyId.matches("[A-Za-z0-9._:-]{1,100}")
                || timestamp == null
                || !timestamp.matches("(0|[1-9][0-9]{0,11})")
                || nonce == null
                || !nonce.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Invalid signed input");
        }

        validateTarget(rawTarget);

        final String digest;
        try {
            digest = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(bodyBytes));
        } catch (GeneralSecurityException unavailable) {
            throw new IllegalStateException(
                    "SHA-256 not available", unavailable);
        }

        String canonicalText = String.join("\n",
                "HMAC-REQUEST/AUTHZ-V1",
                "HMAC-SHA256",
                method,
                rawTarget,
                "audience:" + AUDIENCE,
                "content-type:" + contentType,
                "auth-keyid:" + keyId,
                "auth-timestamp:" + timestamp,
                "auth-nonce:" + nonce,
                "auth-signedheaders:" + SIGNED_HEADERS,
                "body-size:" + bodyBytes.length,
                "body-sha256:" + digest);

        return canonicalText.getBytes(StandardCharsets.UTF_8);
    }

    private static void validateTarget(String rawTarget) {
        if (rawTarget == null
                || rawTarget.length() > 4096
                || !rawTarget.startsWith("/")
                || rawTarget.startsWith("//")
                || rawTarget.chars().anyMatch(ch ->
                       ch < 0x21 || ch > 0x7e
                       || ch == '#' || ch == '\\')) {
            throw new IllegalArgumentException("Bad raw target");
        }
        // URI parser is only used to check syntax and raw representation.
        // Do not use getPath()/getQuery() to produce signed data.
        URI parsed = URI.create(rawTarget);
        if (parsed.isAbsolute()
                || parsed.isOpaque()
                || parsed.getRawAuthority() != null
                || parsed.getRawFragment() != null
                || parsed.getRawPath() == null) {
            throw new IllegalArgumentException(
                    "Not an origin-form request target");
        }
        String reconstructed = parsed.getRawPath()
                + (parsed.getRawQuery() == null
                        ? "" : "?" + parsed.getRawQuery());
        if (!rawTarget.equals(reconstructed)) {
            throw new IllegalArgumentException("Target was rewritten");
        }
    }
}
```

**Points to remember:**

- `getRawPath()`/`getRawQuery()` are used solely to **cross-check the received raw input**, never replaced by `getPath()`/`getQuery()` which can decode.
- `URI.create` alone does not prove a path is safe for the router/authorizer. Production must check duplicate query keys if security-sensitive, abnormal percent-encoding, dot segments, encoded slashes, double decoding, and gateway boundaries.
- `body-size` is computed from `bodyBytes.length`, not from a string or client-declared `Content-Length`.
- Domain/audience is pinned: a production verifier must match key metadata and endpoint, never substituting an untrusted `Host`.
- `String.join("\n", ...)` produces **exactly 12 lines**; no CRLF or trailing LF.
- `Content-Type` is fixed to `application/json`; to allow charset parameters or other media types, specify the rule in a new version rather than adding it after signing.

### 9.2 `AuthzRequestSignerV1`: signing and formatting credentials

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class AuthzRequestSignerV1 {
    private static final SecureRandom RNG = new SecureRandom();

    private AuthzRequestSignerV1() {}

    public record SignedRequest(
            String rawTarget,
            byte[] bodyBytes,
            String authorizationValue) {

        public SignedRequest {
            bodyBytes = Objects.requireNonNull(bodyBytes).clone();
            Objects.requireNonNull(rawTarget);
            Objects.requireNonNull(authorizationValue);
        }

        @Override
        public byte[] bodyBytes() {
            return bodyBytes.clone();
        }
    }

    public static SignedRequest sign(
            String rawTarget,
            byte[] sourceBody,
            String keyId,
            SecretKey sharedSecret,
            Clock clientClock) {

        Objects.requireNonNull(sourceBody);
        Objects.requireNonNull(sharedSecret);
        Objects.requireNonNull(clientClock);

        byte[] body = sourceBody.clone();
        byte[] randomNonce = new byte[16];
        RNG.nextBytes(randomNonce);

        String nonce = HexFormat.of().formatHex(randomNonce);
        String timestamp = Long.toString(
                clientClock.instant().getEpochSecond());

        byte[] canonical = AuthzCanonicalV1.build(
                "POST", rawTarget, "application/json",
                keyId, timestamp, nonce, body);

        final String base64;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(sharedSecret);
            byte[] macBytes = mac.doFinal(canonical);
            base64 = Base64.getEncoder().encodeToString(macBytes);
        } catch (GeneralSecurityException cryptoError) {
            throw new IllegalStateException(
                    "Unable to compute HMAC", cryptoError);
        }

        String authorization =
                "HMACv1 keyid=\"" + keyId
              + "\", timestamp=\"" + timestamp
              + "\", nonce=\"" + nonce
              + "\", signedheaders=\"content-type\""
              + ", signature=\"" + base64 + "\"";

        return new SignedRequest(rawTarget, body, authorization);
    }
}
```

This is a **signer for a specific endpoint/contract**, not an all-purpose HMAC signer. The method clones the body so the hashed bytes are the exact bytes sent. `SecretKey` must come from the client's secure store, and profile metadata must match `keyId`, `HmacSHA256`, `AUTHZ-V1`, and audience. Do not hardcode production secrets in source or log `authorizationValue`.

### 9.3 Sending a signed snapshot with Java `HttpClient`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;

byte[] body = "{\"amountMinor\":125000,\"currency\":\"VND\"}"
        .getBytes(StandardCharsets.UTF_8);

AuthzRequestSignerV1.SignedRequest signed =
        AuthzRequestSignerV1.sign(
                "/v1/tenants/t-42/payments?mode=instant",
                body,
                "merchant-42:k3",
                sharedSecret, // SecretKey provisioned via secure config
                Clock.systemUTC());

HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.test"
                + signed.rawTarget()))
        .timeout(Duration.ofSeconds(15))
        .header("Content-Type", "application/json")
        .header("Authorization", signed.authorizationValue())
        .POST(HttpRequest.BodyPublishers.ofByteArray(
                signed.bodyBytes()))
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

**Java 17:** `HttpClient` is not `AutoCloseable` in the Java 17 API, so do not put it in `try-with-resources`. Reuse the client instance according to the application lifecycle. The code demonstrates one request only; callers must handle `IOException`, `InterruptedException`, backoff, and retry per policy.

When retrying due to a timeout, consider that **the server may have already finished processing**. Signing a new attempt with a new timestamp/nonce can still trigger a second side effect; payments require a separate **signed/safely bound idempotency contract**. Do not reuse nonces by default and do not turn every retry into a new transaction.

### 9.4 Checking byte representation at HTTP ingress

`URI.create` or `HttpClient` may alter URL representation; an API gateway may also rewrite paths, queries, and headers. Therefore, test that the **raw target received at the HMAC verification point** is `/v1/tenants/t-42/payments?mode=instant`, the body bytes match, and `Content-Type` has not changed.

`Host`/HTTP/2 `:authority` can differ due to gateway/TLS termination. AUTHZ-V1 does not sign raw Host because the audience is pinned by metadata, yet the gateway must still validate authority and not route a verified request to another service. If a system needs to sign authority, it must have a dedicated canonicalization contract for scheme/host/port/HTTP2.

## 10. Java 17+: server verifies the tag without trusting client input

Parser and canonical builder **do not replace** the verifier component. The server must also select the proper secret/key metadata, and check HMAC, timestamp, nonce, and permissions.

### 10.1 Strict Base64 and constant-time comparison

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class AuthzMacVerifierV1 {
    private AuthzMacVerifierV1() {}

    public static boolean verify(
            SecretKey trustedSecret,
            byte[] canonicalBytes,
            String signatureText) {

        if (trustedSecret == null || canonicalBytes == null
                || signatureText == null
                || !signatureText.matches("[A-Za-z0-9+/]{43}=")) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(signatureText);
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                        .equals(signatureText)) {
            Arrays.fill(supplied, (byte) 0);
            return false;
        }

        final byte[] expected;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(trustedSecret);
            expected = mac.doFinal(canonicalBytes);
        } catch (GeneralSecurityException failure) {
            Arrays.fill(supplied, (byte) 0);
            // Crypto provider failure is an infrastructure error, DO NOT bypass auth.
            throw new IllegalStateException("HMAC unavailable", failure);
        }

        try {
            // expected full HMAC-SHA256 tag comes first, fixed 32 bytes.
            return expected.length == 32
                    && MessageDigest.isEqual(expected, supplied);
        } finally {
            Arrays.fill(expected, (byte) 0);
            Arrays.fill(supplied, (byte) 0);
        }
    }
}
```

This class verifies the **full HMAC tag**, rejecting arbitrary truncation. `MessageDigest.isEqual` is preferable to `String.equals` or an early-exit loop on the first differing byte. `String.equals` is used in the re-encoding snippet only to check the **attacker-sent public Base64 format** against itself, not to compare the secret expected MAC.

**Zeroization caveat:** Clearing temporary MAC arrays is best effort; the JVM/JCA provider may retain copies. Do not claim all secrets are wiped from process memory; production may require HSM/KMS MAC verification or runtime hardening.

### 10.2 Overall server pipeline (pseudocode)

```java
// PSEUDOCODE: these services belong to the application, not the JDK.
ValidatedHttpRequest req = ingress.readStrictly(http);

// Must check occurrence count before losing information.
// Authorization must appear EXACTLY once.
String authValue = req.onlyAuthorizationHeader();
HmacAuthorizationV1.Credentials cred =
        HmacAuthorizationV1.parse(authValue);

// Use keyId ONLY as a selector; DO NOT create principal yet.
KeyMetadata key = keyRegistry.lookupExact(cred.keyId());
if (key == null
        || !key.canVerifyNow()
        || !"AUTHZ-V1".equals(key.canonicalVersion())
        || !"HmacSHA256".equals(key.algorithm())
        || !"payments-api/prod".equals(key.audience())) {
    rejectAuthenticationGeneric();
    return;
}

// Header manifest is pinned by canonical version.
if (!"content-type".equals(cred.signedHeaders())) {
    rejectAuthenticationGeneric();
    return;
}

byte[] canonical = AuthzCanonicalV1.build(
        req.method(),
        req.rawOriginFormTarget(),
        req.onlyContentType(),
        cred.keyId(),
        cred.timestamp(),
        cred.nonce(),
        req.rawBodyBytes());

SecretKey secret = secretProvider.loadByTrustedRef(
        key.secretReference());  // DO NOT concatenate path from cred.keyId()

if (!AuthzMacVerifierV1.verify(
        secret, canonical, cred.signature())) {
    rejectAuthenticationGeneric();
    return;
}

// Verify-time freshness + clock health + recheck key status.
if (!clockHealth.isHealthy()
        || !timestampPolicy.accepts(cred.timestamp(), clock.instant())
        || !keyRegistry.stillCurrentAndVerifiable(key)) {
    rejectAuthenticationOrUnavailable();
    return;
}

// Reserve nonce for anti-replay ONLY after HMAC/time pass.
// Atomic store shared across replicas, outage => fail-closed.
NonceResult result = nonceStore.reserve(
        key.principalId(), key.audience(),
        cred.nonce(), nonceTtlSeconds);
if (result != NonceResult.INSERTED) {
    rejectReplayOrUnavailable(result);
    return;
}

AuthenticatedPrincipal principal =
        identity.fromVerifiedKeyMetadata(key);

if (!authorization.canCreatePayment(
        principal, req.actualTenant(), req.actualResource())) {
    rejectForbidden();
    return;
}

// AUTHZ-V1 contract does not sign client-provided Idempotency-Key.
// Do not use unsigned headers to decide effects/results.
paymentsService.processVerifiedPayment(principal, req);
```

A real application must also handle resource limits, streaming bodies, key cache/revocation, and idempotency. In the pseudocode, `req.rawBodyBytes()` is an ingress-controlled body snapshot; for large uploads, use a streaming digest and safe spooling to avoid OOM and TOCTOU, and never execute controller side effects before HMAC verification.

### 10.3 Error codes and infrastructure failures

| Scenario | Behavior |
| --- | --- |
| Missing header, wrong scheme, malformed/duplicate auth-param | Reject authentication, do not create principal. |
| Non-existent key ID or wrong audience/version | Reject, do not search fallback secrets. |
| Secret store timeout / unable to check key status | **Fail-closed**, may return 503 separately per policy. |
| Wrong full HMAC tag | Reject authentication; do not reserve nonce. |
| Timestamp too old / too far in future | Reject authentication, even if MAC matches. |
| Nonce already reserved | Reject replay; do not treat valid HMAC as runnable. |
| Nonce store error / unknown result | **Fail-closed**; do not fall back to local cache in multi-replica setups. |
| HMAC/nonce pass but principal lacks permissions | Reject authorization (403/404 per policy). |
| Side effect needs retry/idempotency | Enable only when signed/bound by a proper idempotency contract. |

## 11. Most common parser and canonicalization pitfalls

### 11.1 Inputs that are “valid HTTP” but invalid for the scheme

An HTTP stack may accept a broader quoted-string than the contract, including escaping, commas, OWS, or non-ASCII characters. **That does not mean the HMAC application must accept all those representations**. AUTHZ-V1 requires an independently verifiable subset. Rejecting unknown/duplicate params is better than guessing how to normalize.

Examples:

```http
Authorization: HMACv1 keyid="merchant-42:k3", keyid="attacker:k1", ...
Authorization: HMACv1 keyid="merchant-42:k3", signature="x", signature="y", ...
Authorization: HMACv1 keyid="merchant-42:k3", timestamp="001767268800", ...
Authorization: HMACv1 keyid="merchant-42:k3", nonce="UPPERCASE-HEX", ...
Authorization: HMACv1 keyid="merchant-42:k3", signature="a,b", ...
Authorization: HMACv1 keyid="merchant-42:k3", unknown="x", ...
```

All must be rejected under the contract rather than taking the “first/last value” or trying to repair the input. With HTTP/2, header names are always lowercase on the wire, yet **auth-param names inside the header value** must still be parsed per the auth scheme and duplicates detected after name normalization.

### 11.2 Do not sign the raw Authorization header

The following changes **should not** affect HMAC if the parser accepts them and produces the same canonical params:

```text
HMACv1 keyid="merchant-42:k3", timestamp="...", nonce="...", ...
hmacv1 Nonce="...", KeyId="merchant-42:k3", TimeStamp="...", ...
```

These two lines merely illustrate that scheme/param names are case-insensitive and param order does not matter; they are not complete valid headers because of the `...` placeholders. Actual HMAC must still depend on the **values** of nonce/keyId/timestamp and canonical bytes. Do not lowercase raw values or arbitrarily collapse whitespace when canonicalizing.

If you want clients to serialize in a fixed order for debugging/interop, you can specify that **clients SHOULD emit** the order `keyid, timestamp, nonce, signedheaders, signature`, while the server parses per the published grammar. The **signed** part only takes normalized values according to the version.

### 11.3 URI and body differ after the gateway

```text
Client signs:
  POST /v1/tenants/t-42/payments?ref=a%2Fb

Gateway rewrites:
  POST /v1/tenants/t-42/payments?ref=a/b
```

In a raw-target contract, `%2F` and `/` are two different byte representations. If the verifier behind the gateway only sees the altered target, the MAC mismatches. **Do not use a decoded path or try multiple canonical versions** to “rescue” the signature.

Likewise, bodies `{"a":1}` and `{"a":1}\n` have different raw bytes. If the SDK hashes body A but the HTTP publisher sends B, the signature mismatches; do not use JSON semantic equality to accept a request with a different body hash.

### 11.4 Request smuggling / duplicate headers are pre-HMAC errors

If ingress accepts inconsistent framing (`Content-Length`/`Transfer-Encoding` ambiguity), two layers may disagree on which body was signed. If `Content-Type` is sent twice, one layer signs the first while downstream parses the last. **HTTP parser/framing/header occurrences** must be validated before building the canonical request. HMAC cannot fix a mismatch at the trust boundary.

## 12. Timestamp, nonce, and TTL for the HMACv1 scheme

### 12.1 Why must timestamp/nonce in Authorization be signed?

Suppose a request is successfully signed, but the signature only covers method/path/body. An attacker with a copy of the request could change `timestamp` to “current time” and `nonce` to a new string if they are not in canonical. Then the replay store can no longer distinguish them properly.

AUTHZ-V1 binds:

```text
auth-keyid:<key ID>
auth-timestamp:<Unix epoch seconds>
auth-nonce:<32 lowercase hex chars>
auth-signedheaders:content-type
```

Changing any of these values without recomputing a fresh MAC with the corresponding secret fails HMAC. However, a legitimate client **holding the secret** can still sign a new request with a fresh nonce; that is why separate authorization and business idempotency are needed.

### 12.2 Sample freshness window

With `maxPastAge=300s` and `maxFutureAllowance=30s`, the server accepts:

```text
serverNow - 300 <= signedTimestamp <= serverNow + 30
```

Both bounds are inclusive per this lesson's contract. Time is represented in **epoch seconds**, not milliseconds; the server checks against a **Clock** with time sync/health, never taking current time from a client header or adding a client-supplied offset.

If the verifier checks the timestamp **after reading the full body** (verify-time policy), a long upload can cause the timestamp to expire between ingress and EOF. Use timeouts/body quotas and reasonable streaming/spooling rather than endlessly widening the window.

### 12.3 Nonce scope and TTL

The contract chooses the replay domain:

```text
(authenticatedPrincipalId, audience, nonce)
```

Do not use raw `keyid` to partition the nonce namespace during key rotation if you want to block the same nonce across a principal's keys; do not use an unverified tenant claim to build the scope.

If the server clock has a maximum error of ±5 seconds and a safety margin of 20 seconds:

```text
minimumNonceTtl
  >= maxPastAge + maxFutureAllowance
     + 2 * maxServerClockError + safetyMargin

  >= 300 + 30 + 2*5 + 20 = 360 seconds
```

This is a **conservative model based on assumptions**, not a proof for every store design. The nonce store must retain reservations against premature loss from eviction, failover, or asynchronous replication. If clock health fails or the store is unavailable, **fail-closed**.

Example Redis atomic reservation:

```redis
SET hmac:nonce:v1:<domain-hash> 1 NX EX 360
```

`NX` creates the nonce record only if it does not yet exist; `EX` sets the TTL in the same operation. A duplicate result differs from a timeout/unknown outcome; when Redis does not return a definite result, **do not let the request through**. Never do separate `GET` then `SET`, and never fall back to per-replica in-memory storage.

### 12.4 Retries must not bypass anti-replay

Retrying the **exact same HMACv1 Authorization header** with the same timestamp/nonce/signature may be rejected by the replay guard—even if the first request committed and the client lost the response. Retrying **re-signed with a new nonce/timestamp** may pass HMAC yet risks executing the same payment intent twice.

If an endpoint needs safe retries, implement a signed `Idempotency-Key` in a **new version** or an equivalent server-side mechanism with a durable record/fingerprint/unique constraint and authorization before returning cached results. Do not treat nonce itself as an idempotency key.

## 13. Key rotation, versioning, and scheme compatibility

### 13.1 Scheme version differs from key version

Example metadata records:

```text
keyId = merchant-42:k3
  secret = secretRef:v3
  status = VERIFY_ONLY
  algorithm = HmacSHA256
  canonicalVersion = AUTHZ-V1
  audience = payments-api/prod
  principal = merchant-42

keyId = merchant-42:k4
  secret = secretRef:v4
  status = ACTIVE
  algorithm = HmacSHA256
  canonicalVersion = AUTHZ-V1
  audience = payments-api/prod
  principal = merchant-42
```

Changing from k3 to k4 is **key rotation**: swapping the secret/key ID while potentially keeping the `HMACv1` scheme and `AUTHZ-V1` canonical format. The server looks up **exactly one key by keyid**, without trying k3 then k4 to see which tag matches. During migration, the old key may be verify-only until expiry; once REVOKED, it must be rejected even if the old MAC is valid.

### 13.2 When are HMACv2 / AUTHZ-V2 needed?

A new canonical/wire contract version is required when changing:

- Auth-param syntax, names, or semantics;
- The signed headers list (e.g., adding `Idempotency-Key`, tenant header, or HTTP authority);
- Raw query signing → query normalization/sorting;
- SHA-256 body hash → SHA-512 or schema-based payload signing;
- HMAC algorithm/tag encoding/length;
- Timestamp, nonce, audience handling, or byte delimiters;
- How the canonical format is selected/pinned by scheme.

**Anti-downgrade:** The server binds each key ID to its allowed algorithm/version/audience. Do not let clients pass `version=legacy` or send `HMACv0` and have the verifier silently fall back “for compatibility” when key policy only allows v1/v2. If supporting two versions simultaneously, define an **endpoint/key-level allowlist**, test migration, and set clear revocation rules.

### 13.3 How should a scheme be documented/published?

In internal/partner documentation, include:

- Scheme name, syntax/ABNF or parser contract;
- Required/optional auth params list, character sets, encodings, casing rules;
- HMAC algorithm, tag length, Base64 variant, canonical version/line order;
- Key provisioning/rotation/revocation/audience;
- Timestamp/nonce uniqueness and replay store assumptions;
- Rules for 401 challenges, errors, 403, rate limits;
- Golden test vectors, e.g., from **two independent implementations**;
- HTTP/2/proxy compatibility, TLS, logging/caching/privacy, and version migration.

If building a scheme for wide use outside an internal system, check for **name collisions with existing schemes**, HTTP authentication framework compatibility requirements, and appropriate registration/standardization processes. **`HMACv1` in this lesson is a sample name**, not claimed to be globally standardized/registered.

## 14. Proxy/gateway, TLS, and logging: a scheme is more than syntax

### 14.1 Protecting credentials in transit

Although `Authorization` carries a **MAC** rather than the shared secret, an exposed signed header **can be replayed** while the timestamp remains valid if the nonce has not been consumed or the replay store fails. Therefore:

- Enforce properly configured HTTPS/TLS and client-side CA/certificate management;
- Restrict redirects, especially cross-origin redirects; do not forward Authorization to foreign hosts;
- Never put Authorization in URLs/queries, unfiltered full request logs, exception reports, or APM;
- For personal/sensitive responses, configure `Cache-Control: no-store`/`private` per policy so shared caches do not leak authenticated data;
- Manage shared secret storage on client and server, limiting lifetimes/backups/dumps;
- Key IDs are not secrets yet can still be sensitive identifying metadata; avoid unbounded metric label cardinality.

### 14.2 Gateway verifies before or after rewrite

There are two common architectures:

```text
A) Verify at gateway BEFORE path/body transform:
   client -> gateway(HMAC verify + replay) ->
   authenticated context over trusted channel ->
   backend(authorization + business)

B) Verify at backend:
   client -> gateway preserves raw signed data or passes
   original target with integrity/provenance protection ->
   backend(HMAC verify + replay + authorization)
```

In approach A, the gateway must strip/overwrite Internet-supplied identity headers such as `X-Verified-Principal`/`X-Tenant-Id`, and the backend trusts only an **authenticated internal channel**. The backend must still check the **actual resource** being acted upon, not blindly trust that the gateway verified a raw request whose route differed post-rewrite.

In approach B, the proxy must preserve/guarantee provenance of the signed raw target/headers/body. Never take a client-claimed `X-Original-URI` as source-of-truth. HTTP/2 translating `:path`/`:authority` to HTTP/1.1 can alter representation; run integration golden vectors along the real path.

### 14.3 Headers that alter semantics

AUTHZ-V1 signs only `Content-Type` among HTTP headers, while the operation/authority are also bound via method, raw target, audience, and body digest. If the application uses other headers to determine tenant, actor, idempotency, or method override, **do not silently trust those headers** after the MAC passes.

Dangerous examples:

```http
Authorization: HMACv1 ...
X-Tenant-Id: t-99
X-HTTP-Method-Override: DELETE
Idempotency-Key: other-person-operation
Content-Encoding: gzip
```

In the sample contract, reject unsupported fields or upgrade the protocol to sign/bind them properly. However, **even when `X-Tenant-Id` is signed**, the principal is still not authorized to access that tenant merely by signing the request: authorization must check current grants.

## 15. Testing against the contract, not just signature pass

A solid `HMACv1` SDK and verifier require tests across four layers:

1. **Wire parser tests**: scheme/param syntax, duplicates, unknowns, OWS, quoted values, length limits.
2. **Canonical/HMAC golden vectors**: raw request bytes, 12-line canonical, digest/HMAC raw tag/Base64, independently verified.
3. **Security pipeline**: key metadata, clock, nonce, rotation, authorization, 401/403, and fail-closed.
4. **Full-path integration**: HTTP/1.1/HTTP/2, gateway/proxy rewrites, TLS, redirects, concurrent replay, and business side effects.

### 15.1 HMAC Authorization scheme test matrix

| Case | Scenario | Expected result |
| --- | --- | --- |
| A01 | `Authorization: HMACv1` with all 5 auth params, valid MAC, ACTIVE key. | Parse/verify pass, proceeds to freshness and replay guard. |
| A02 | Scheme `hmacv1` or `HMACV1`. | Parses as the same scheme ASCII case-insensitively; policy still selects AUTHZ-V1. |
| A03 | `KeyId`/`TimeStamp`/`Nonce` names with different casing. | Normalized to param names; **values** preserved as-is. |
| A04 | Auth params reordered on the wire. | 12-line canonical unchanged if values are unchanged. |
| A05 | Missing `signature` or `nonce`. | Parser rejects missing param. |
| A06 | Sending `keyid` twice with different casing. | Rejects duplicate, no first/last-wins. |
| A07 | Adding `algorithm="HmacSHA1"`. | Rejects unknown param; no downgrade. |
| A08 | Sending `signature` without double quotes. | Rejects because AUTHZ-V1 requires quoted values. |
| A09 | Value contains escaped quote/backslash/comma. | Rejects per this version's grammar subset. |
| A10 | Header contains CRLF/obs-fold/injection. | Rejects at ingress/parser; creates no auth context. |
| A11 | Header longer than 1024 characters. | Rejects early without allocating large decode buffers. |
| A12 | Two `Authorization` HTTP field occurrences with different casing. | Rejects at ingress; does not merge credentials. |
| A13 | `Authorization: Bearer ...` on an endpoint requiring HMACv1. | Rejects per endpoint policy; no fallback. |
| A14 | `Proxy-Authorization` without origin `Authorization`. | Not treated as API HMAC credentials. |
| A15 | Missing credentials → `401` with `WWW-Authenticate: HMACv1 ...` challenge. | Proper authentication semantics, leaks no secret/key existence. |
| A16 | Valid HMAC but principal lacks tenant permissions. | Authorization rejects `403`/`404` per policy. |
| A17 | Unregistered key ID. | Generic authentication rejection, no default secret used. |
| A18 | Key REVOKED, MAC computed accurately with old secret. | Rejects per current key status. |
| A19 | Key VERIFY_ONLY not yet expired. | May verify if migration policy allows. |
| A20 | Key has canonical version other than AUTHZ-V1. | Rejects, does not try multiple versions. |
| A21 | Key metadata has different service audience. | Rejects cross-service misuse. |
| A22 | Raw method `POST` executed by proxy/middleware as `DELETE`. | Rejects method override or binds exact action. |
| A23 | URI `%2F` decoded to `/` by gateway. | Canonical mismatch/reject, no silent normalization. |
| A24 | Query parameter order changed across proxy. | Raw-target HMAC mismatch. |
| A25 | Duplicate security-sensitive query keys interpreted differently by two layers. | Rejects ambiguity; never uses wrong principal/resource. |
| A26 | `Content-Type` other than `application/json` or duplicated. | Rejects per signed-header policy. |
| A27 | Body has different JSON newline/whitespace after signing. | Digest/HMAC mismatch despite semantic JSON similarity. |
| A28 | Empty raw body (if endpoint policy permits). | Body-size 0 and accurate SHA-256 empty-vector. |
| A29 | Client sends Base64URL or hex tag instead of padded Base64. | Rejects signature transport. |
| A30 | Base64 has noncanonical padding bits that decode to same bytes. | Re-encode check rejects. |
| A31 | HMAC-SHA256 truncated to 16-byte tag. | Rejects, does not permit arbitrary truncation. |
| A32 | Modifying nonce in Authorization while keeping old MAC. | MAC fails because auth-nonce is signed. |
| A33 | Modifying timestamp in Authorization while keeping old MAC. | MAC fails because auth-timestamp is signed. |
| A34 | Modifying key ID while keeping signature. | Key policy/MAC mismatch; does not pick fallback key. |
| A35 | Timestamp offset -300s with [-300,+30] window. | Passes past boundary if MAC and clock healthy. |
| A36 | Timestamp offset -301s. | Rejects too old. |
| A37 | Timestamp offset +30s. | Passes future boundary. |
| A38 | Timestamp offset +31s. | Rejects too far in future. |
| A39 | Same signed request sent a second time. | Atomic nonce store rejects replay. |
| A40 | Two replicas reserve same nonce concurrently. | Only one reservation succeeds in a consistent store. |
| A41 | Redis timeout/unknown outcome. | Fail-closed, never bypasses replay. |
| A42 | Nonce TTL 300 seconds with 300+30 window. | Test catches insufficient TTL; fix config. |
| A43 | Rotate key k3→k4, principal/audience unchanged. | Key ID picks right secret, nonce namespace scoped by principal. |
| A44 | Stale key status cache after revocation. | Revalidate/invalidate, do not accept beyond revocation SLO. |
| A45 | Java client sends through HTTP/2 gateway then backend verifies. | Canonical bytes match, no errors from rewrites. |
| A46 | Gateway trusts `X-Verified-Principal` header from client. | Test strips/blocks header; identity only via trusted context. |
| A47 | Client redirects to another host. | Does not resend original origin's HMAC Authorization. |
| A48 | `Idempotency-Key` header affects payment without being signed. | Do not use; requires new version/equivalent protection channel. |
| A49 | Retry new attempt with fresh nonce, same payment intent. | Authentication may pass; separate business idempotency prevents double effect. |
| A50 | Java/Go/Node golden vector on same request. | 12-line canonical, raw HMAC bytes, and Base64 consistent. |

### 15.2 What must a golden vector contain?

```text
scheme               = HMACv1
canonicalVersion     = AUTHZ-V1
algorithm            = HmacSHA256
audience             = payments-api/prod
keyId                = merchant-42:k3
testSecretBytes      = exact_test_only_bytes
method               = POST
rawTarget            = /v1/tenants/t-42/payments?mode=instant
contentType          = application/json
timestamp            = 1767268800
nonce                = 7d46b2dd65d618a32ba74de99da88d80
signedHeaders        = content-type
rawBodyBytes         = UTF8(exact_json_without_final_newline)
bodySize             = actual_byte_count
bodySha256Hex        = actual_lowercase_sha256_hex
canonicalBytes       = exactly_12_lines_UTF8_LF_no_final_LF
expectedMacBytes     = HMAC_SHA256(testSecretBytes, canonicalBytes)
expectedSignature    = padded_base64_of_exact_32_bytes
expectedAuthorization= scheme + five_params_as_quoted_values
```

This describes the **fixture structure**, not a specifically computed MAC vector: placeholders must be replaced with real values in the test suite. **Avoid circular testing** where the client calls the signer and the verifier uses the exact same canonical builder function: both sides could **share the same contract bug**. Independent golden vectors and integration tests through real HTTP ingress are required.

### 15.3 Parser tests do not imply valid HMAC

Example:

```text
parse("HMACv1 keyid=..., timestamp=..., nonce=..., ...")
   -> Syntax-valid Credentials.

verifyHmac(Credentials, rawRequest, trustedKey)
   -> Cryptographic MAC pass/fail.

checkClockAndReserveNonce(Credentials, principal)
   -> Freshness/replay pass/fail.

authorize(principal, action, resource)
   -> Permission pass/fail.
```

A passing parser unit test does not prove the key exists, the secret is right, the nonce is unused, or the principal has permissions. If a component contract returns boolean `true` too early right after parsing, that is an authentication design flaw.

## 16. Practical scenario: upgrading from ad-hoc X-Signature to Authorization HMACv1

**Context:** An API previously used two headers:

```http
X-Partner-Key: merchant-42
X-Signature: <hex-hmac>
```

The client signed method + decoded path + JSON string. The backend looked up the secret by concatenating a filename from `X-Partner-Key`, allowed the algorithm declared by `X-Algorithm`, and returned `200` when the signature matched, without storing nonces. Moving to an API gateway, the team wants to add an `HMACv1` scheme in `Authorization` while still falling back to verifying the legacy headers if `Authorization` is missing or wrong. The gateway also rewrites `%2F` to slash and forwards an `X-Verified-Tenant` header from the client to the backend. Later, a customer with a valid key attempts to access payments for tenant `t-99`.

**Issues:**

1. **Unsafe scheme fallback:** If an endpoint already requires `HMACv1`, do not let clients fall back to the legacy `X-Signature` path skipping timestamp/nonce/body hash. Migration requires explicit endpoint/key-level policy, a deadline, and anti-downgrade tests.
2. **Unsafe key reference from input:** Do not concatenate raw key ID into filesystem/vault paths. The server registry must do an exact lookup returning a trusted secretRef, principal/audience/algorithm/version/status.
3. **Client-determined algorithm:** Accepting `X-Algorithm: SHA1` or legacy formats not pinned by server policy opens downgrade paths. Pin `HmacSHA256` and `AUTHZ-V1` per key.
4. **No nonce → replay:** A used signed request can be replayed without an atomic nonce store. The new scheme must sign timestamp/nonce and enforce freshness/replay in a shared store.
5. **Canonical mismatch behind gateway:** Signing a decoded path at the client while the backend sees a rewritten path creates parser differentials. Standardize the raw origin-form canonical contract, verification point, and route/resource context.
6. **Ambiguous signature transport:** Hex and Base64 are two different encodings. AUTHZ-V1 picks standard padded Base64 of 32-byte HMAC-SHA256; the server accepts only one format and does not guess by length.
7. **Duplicate Authorization and param parsing:** Reject duplicate headers/params, unknown schemes, and malformed quoted-strings; do not naively `split(",")` and pick the last parameter.
8. **Spoofed forwarded identity:** The gateway must strip/overwrite `X-Verified-Tenant` from the Internet. The backend accepts verified identity only from a trusted channel, yet must still authorize against the **actual tenant/resource**.
9. **HMAC does not replace authorization:** `merchant-42` can produce a valid MAC for tenant `t-99`'s path because it knows the secret. Without a grant on `t-99`, the backend must deny.
10. **Retry side effects:** Duplicate nonces are rejected; a fresh nonce alone does not protect business logic from double payment. If a client-supplied `Idempotency-Key` is needed, put it into a new signed contract with durable idempotency state.
11. **Storage/logging:** `Authorization` contains a MAC that could be replayed; use TLS, redaction, cache control, and avoid printing secrets/Authorization/full canonicals containing PII.
12. **Migration testing:** Legacy/new clients, key rotation, revoked keys, proxy rewrites, HTTP/2, clock skew, Redis failover, unauthorized tenants, and cached results must all be tested on the real path.

### Self-check questions

1. How does the `Authorization` header differ from an **authorization policy decision**?
2. What is the role of the `HMACv1` authentication scheme? Does a scheme name by itself prove strong HMAC?
3. When are `401`, `403`, and `407` used? What information does `WWW-Authenticate` carry?
4. Do `Authorization: Basic`, `Bearer`, and `HMACv1` share the same security model?
5. Why should a parser not blindly use `split(",")` for auth-params?
6. Auth-param names are case-insensitive, but how should key IDs/values handle casing?
7. Why is it necessary to reject duplicate `Authorization` headers right at ingress?
8. How many required auth params are in AUTHZ-V1, and what are they?
9. Why must `signature` not be included raw in canonical bytes, whereas `keyid`, `timestamp`, and `nonce` must be signed?
10. Why does the canonical request use a version line and an audience from server metadata?
11. How many bytes is a full HMAC-SHA256 tag, and how many characters is its padded Base64?
12. Why is `MessageDigest.isEqual` better suited than `String.equals` for comparing HMAC tags?
13. If a proxy turns `%2F` into a slash, may we also try decoded-path canonicalization to make it pass?
14. At what gateway step can HTTP/2 `:path` and the origin-form raw target diverge?
15. Why can different auth-param ordering on the wire be accepted while keeping the canonical identical?
16. When rotating keys k3→k4, is it strictly necessary to change the `HMACv1` scheme?
17. If a key is REVOKED, does a timestamp prior to revocation legitimize the key?
18. With freshness [-300,+30], is a 300-second nonce TTL sufficient? Why?
19. Why must a client with a valid HMAC still be authorized on the actual tenant/resource?
20. If an API adds `Idempotency-Key`, why must the contract change or server-side binding be enforced?
21. Name four distinct types of testing needed beyond parser unit tests.
22. Should a 401 challenge disclose the expected HMAC or key status?

**Takeaway:** **Designing an authorization scheme** for HMAC means designing a **complete HTTP credentials protocol**, not just picking a header name. `Authorization: HMACv1` requires strict auth-param grammar, key ID solely as a selector, and timestamp/nonce/signed-header manifest plus body digest entering a **versioned canonical HMAC**, while `signature` is the **output**, never signing itself. The verifier must parse a single header, look up the exact secret/algorithm/audience from server metadata, rebuild canonical bytes from the actual request, compare the full MAC in a timing-safe manner, enforce clock/nonce anti-replay, and manage rotation. Proxies/gateways must preserve the same resource semantics; finally, **passing authentication is still not passing authorization** on the resource executed by the backend.
