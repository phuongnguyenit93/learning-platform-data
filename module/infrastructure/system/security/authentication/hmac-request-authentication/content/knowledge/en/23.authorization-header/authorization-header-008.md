# Header parsing

## 1. Where does header parsing fit in HMAC HTTP request authentication?

A backend-to-backend API can place its signature in a dedicated header like `X-Signature`, or package authentication data into the **`Authorization` header**. In the latter case, the server needs to **precisely parse the field value syntax** to extract the scheme, client ID, key ID, and signature before performing HMAC verification.

An example request:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01", Signature="<base64-hmac>"
Content-Type: application/json
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

This is merely **illustrative syntax of an application-defined HMAC scheme**, not a default HTTP HMAC scheme or a universal `Authorization` standard across all APIs. Timestamp and nonce in the example are fixed fixtures and must not be used to sign production requests.

The **“Header parsing”** topic belongs to the **Authorization header** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The module covers HMAC HTTP request authentication using a shared secret and canonical request containing method, URI, signed headers, or body; signature verification, anti-replay via timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing authentication from authorization.

After this lesson, learners can:

- Correctly interpret **`Authorization`, auth-scheme, credentials, auth-params** in HTTP semantics.
- Distinguish an **HTTP header parser** from a **custom HMAC scheme parser**.
- Design an explicit grammar, bound sizes, and detect duplicate, missing, or ambiguously represented headers/parameters.
- Validate Base64 signatures for **exact variant, padding, canonical encoding, and tag length**.
- Understand that **client ID/key ID before HMAC are only lookup hints**, not an authenticated principal.
- Write a Java 17 HMAC parser and verifier with **timestamp, nonce, replay store, and authorization boundary**.
- Evaluate behavior when proxies/gateways/HTTP/2 alter header representations.
- Write a test suite spanning format negative cases, golden vectors, tampering, fuzzing, and integration.

**General principle:** **parseable ≠ authenticated ≠ authorized to perform business actions**. Parsing merely interprets input under a contract; HMAC verifies the sender holds the matching secret, nonce blocks replay, and authorization decides resource permissions.

## 2. `Authorization` semantics in HTTP

HTTP defines the `Authorization` field to carry user-agent **credentials** for a resource on an origin server. Its general structure takes the form:

```text
Authorization: <auth-scheme> <credentials>
```

Here **auth-scheme** is the authentication mechanism name (case-insensitive per HTTP), while **credentials** syntax depends on the scheme. Two common syntax families are **`token68`** and **`auth-param` lists**; never assume every scheme uses the same parser.

Examples of different schemes:

```http
Authorization: Basic dXNlcjpwYXNz
Authorization: Bearer eyJhbGciOi...
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01", Signature="..."
```

- **Basic** carries credentials under its own rules; not HMAC.
- **Bearer** carries a bearer token; does not prove the client HMAC-signed a canonical request.
- **`HMAC-SHA256-AUTH-V1`** in this lesson is a custom scheme with two required parameters `Credential` and `Signature`.

Avoid loosely calling every `Authorization` header value a “bearer token”; likewise never blindly run `Base64.getDecoder` on **the entire header**.

### 2.1. Distinguishing `Authorization` from `Proxy-Authorization`

- `Authorization`: authentication info intended for the **origin server** or a gateway acting for the origin under a trusted design.
- `Proxy-Authorization`: authentication info intended for a **proxy** when the proxy demands credentials.
- `WWW-Authenticate`: origin sends a **challenge**, typically paired with a `401 Unauthorized` response.
- `Proxy-Authenticate`: proxy sends a challenge, typically paired with `407 Proxy Authentication Required`.

Never use `Proxy-Authorization` as a fallback substitute for application `Authorization`. A proxy may consume `Proxy-Authorization` itself; the two fields have **different protection targets**.

### 2.2. Header names, scheme names, and values do not share the same casing rules

HTTP header names are **case-insensitive**:

```http
Authorization: ...
authorization: ...
AUTHORIZATION: ...
```

All three are **the same field name**, not three independent credentials.

**Auth-scheme** names are also case-insensitive per HTTP. **Auth-param** names are likewise treated case-insensitively. Yet **values** such as client ID, key ID, and Base64 signature are typically **case-sensitive** per application contract.

For example, `client-42` and `CLIENT-42` must not be merged into the same client if identifiers in the product's secret store are case-sensitive. Lowercasing the entire header before parsing **corrupts signature encoding** and can pick the wrong secret.

## 3. Auth-scheme, token68, and auth-param syntax

Concepts in HTTP authentication to distinguish:

| Component | Illustrative form | Role |
| --- | --- | --- |
| Field name | `Authorization` | Designates where credentials are sent |
| Auth-scheme | `HMAC-SHA256-AUTH-V1` | Selects authentication protocol via allowlist |
| Token68 | `dXNlcjpwYXNz` | Compact credentials form for token68 schemes |
| Auth-param | `Credential="client-42/key-demo-01"` | Named parameter with value |
| Quoted-string | `"client-42/key-demo-01"` | Form enclosed in double quotes |
| Separator | `,` | Separates auth-params in this profile |
| Optional whitespace | `SP`, `HTAB` where grammar permits | Never permits newlines, CRLF, or arbitrary whitespace |

**Important:** a scheme chooses **its own grammar**. A `Basic` parser cannot parse `HMAC-SHA256-AUTH-V1`, and casually substituting a `Bearer` scheme for an `HMAC` scheme creates **authentication confusion**.

In HTTP authentication RFCs, `token68` permits a specific alphabet of letters, digits, and characters such as `-`, `.`, `_`, `~`, `+`, `/`, plus trailing `=` padding. That is **not** the syntax of an auth-param list. For this lesson's `HMAC-SHA256-AUTH-V1` scheme, we **do not use token68**, using **two fixed-order auth-params** instead.

### 3.1. Quoted-string is a grammatical construct, not just “split by comma”

Under HTTP syntax, parameters can hold quoted-string values. Commas inside a quoted string do not carry the same meaning as commas separating auth-params.

Example in another scheme with free-form values:

```http
Authorization: Example Token="a,b", Version="1"
```

Calling `value.split(",")` splits erroneously at the comma **inside the string**. A generic parser must understand quoted-strings, escapes, and the specific grammar.

**For this lesson's HMAC profile**, we intentionally **narrow the grammar**: client ID/key ID use only the alphabet `[A-Za-z0-9._-]`, signature uses padded Basic Base64, and commas or escaped quotes inside values are forbidden. Hence it can be parsed with a strict full pattern — yet **never advertise that pattern as a generic parser for all `Authorization` schemes**.

## 4. Illustrative contract: `HMAC-SHA256-AUTH-V1`

To enable independent testing across parties, pick **one fixed format**:

```http
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01", Signature="uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y="
```

Properties of the V1 profile:

| Rule | Value |
| --- | --- |
| Field name | `Authorization`, **exactly one field value** |
| Scheme | `HMAC-SHA256-AUTH-V1` |
| Scheme case | Accepts differing casing, internally normalized to V1 literal |
| Required parameters | Exactly **`Credential`** then **`Signature`** |
| Param name case | Case-insensitive |
| Credential | `"<clientId>/<keyId>"`; single separating slash |
| `clientId`, `keyId` | Each part 1–80 chars `[A-Za-z0-9._-]`, **case-sensitive** |
| Signature | `"<Basic padded Base64 full HMAC-SHA-256>"` |
| Signature bytes | Exactly **32 bytes** |
| Signature text | Exactly **44 chars**, one trailing `=`; canonical Base64 |
| Whitespace | At least one ASCII space after scheme; SP/HTAB around comma per pattern |
| Param order | **Fixed**: Credential first, Signature second |
| Unknown/duplicate params | **Reject** |
| Backslash escape in values | **Reject** per narrowed profile |
| CR/LF, control chars | **Reject** |
| Oversized header value | **Reject** before decode/key lookup |

**These rules are an application profile, not a universal requirement of all HTTP schemes.** A general HTTP parser might accept many other valid representations; an application may choose a **concrete subset** and reject the rest to avoid ambiguity.

### 4.1. Why use `Credential="client/key"`?

It supplies two pieces of data to **select a candidate secret**:

- `clientId`: customer/partner identifier per registration record.
- `keyId`: permitted secret version, supporting key rotation.

**Before comparing HMAC, both values are untrusted**. They are not by themselves an authenticated principal. The key resolver uses them only to locate a key that is **active and belongs to that client**; the principal is confirmed **after** the signature matches.

### 4.2. Why not let the client choose the algorithm via a parameter?

Reject headers such as:

```http
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01", Algorithm="HmacMD5", TagLength="1", Signature="..."
```

The V1 scheme **pins HmacSHA256 and a full 32-byte tag**. Letting requests select algorithm/tag length enables downgrades or overly short MAC acceptance. To change the mechanism, publish a **protocol version** and explicit server-side allowlist rather than sequentially trying weaker algorithms/formats until one matches.

## 5. Two-layer header parsing: HTTP field extraction and scheme parsing

A sound design separates the **HTTP layer** from the **HMAC layer**.

```mermaid
flowchart TD
    A[Raw incoming HTTP message] --> B[HTTP server/gateway parses field names]
    B --> C{Exactly one Authorization field?}
    C -- No --> X[Reject]
    C -- Yes --> D[Check length limits, control chars]
    D --> E[Parse auth-scheme and auth-params per V1]
    E --> F{Valid V1 syntax?}
    F -- No --> X
    F -- Yes --> G[Decode canonical 32-byte Base64 signature]
    G --> H[Look up candidate key by credential]
    H --> I[Build canonical request and expected HMAC]
    I --> J{MessageDigest.isEqual?}
    J -- No --> X
    J -- Yes --> K[Check timestamp/nonce replay]
    K --> L[Establish authenticated principal]
    L --> M[Authorization and business logic]
```

The **HTTP extraction layer** must ensure:

- Field name `Authorization` is matched **case-insensitively**.
- The header has **exactly one value**; never merge a non-list field into a CSV string.
- No CRLF injection, ambiguous header folding, or exceeded field size limits.
- Other signed headers (`X-Timestamp`, `X-Nonce`, `Content-Type`) also have cardinality/values verified per contract.
- Request body and original public method/path/query are obtainable as the **exact bytes/representation to sign**.

The **scheme parsing layer** operates solely on **one field value already checked and edge-OWS-normalized by the HTTP adapter**, extracting `Credential` and `Signature` per V1 grammar.

### 5.1. Do not rely on a single `getHeader(...)` call to assume “only one header”

Many HTTP frameworks return only the **first value**, **last value**, or **concatenated values** on `getHeader("Authorization")`. If a proxy and the application pick two different values, verification can protect one identity while downstream reads another.

Adapter pseudocode:

```text
values = rawHttpHeaders.allValuesIgnoreCase("Authorization")

if values.count != 1:
    reject BAD_AUTHORIZATION_HEADER

value = values.single
if value is ambiguous, folded, contains CR/LF,
   exceeds field-value size limit:
    reject BAD_AUTHORIZATION_HEADER

parsed = AuthorizationHeaderV1.parse(value)
if parsed absent:
    reject BAD_AUTHORIZATION_HEADER
```

If the framework **already lost duplicate information** before application code runs, enforce this earlier at the **gateway/HTTP server**, rather than hoping the HMAC parser can detect what it can no longer observe.

## 6. Duplicate headers, header smuggling, and improper value merging

These inputs must **be rejected** in a single-Authorization-field profile:

```http
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01", Signature="..."
authorization: Bearer attacker-token
```

```http
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01", Signature="..."
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-99/key-evil-01", Signature="..."
```

```http
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01", Signature="...", Signature="..."
```

Never write logic like:

```java
// WRONG: hides duplicate headers or extra credentials.
String chosen = request.getHeaders("Authorization")
        .iterator().next();

String signature = chosen.substring(
        chosen.lastIndexOf("Signature=") + 10);
```

An attacker can exploit differences between proxies, WAFs, HMAC filters, and backend routers in parsing duplicate fields, commas, and whitespace. One layer may verify `client-42`'s signature while another processes `client-99`.

**Safe policy:** reject ambiguity at ingress, **avoid implicit “first wins” or “last wins”**, and prevent the backend from re-parsing credentials with a different parser than the verifier.

### 6.1. Header CRLF and obsolete line folding

Strings containing `\r`, `\n`, or control characters can enable HTTP header injection or parser differentials. Modern HTTP forbids applications from arbitrarily using legacy line folding to span multiple logical fields.

Java string showing a spoofed payload:

```java
String bad = "HMAC-SHA256-AUTH-V1 Credential=\"client-42/key-demo-01\", "
           + "Signature=\"abc\"\r\nX-Client-Id: victim";
```

HTTP servers/gateways should **reject dangerous input before the application parser**; the scheme parser should still perform defense-in-depth checks if control chars slip through. Never “repair” with `replace("\r", "").replace("\n", "")` and proceed to verify.

### 6.2. Header size limits and processing cost

An attacker can send a multi-megabyte `Authorization`, thousands of commas, or tens of thousands of quoted segments. If the parser repeatedly allocates/copies strings or runs backtracking-prone regexes, the API can suffer DoS **before authentication**.

Limits should be applied at multiple layers: total header count, total HTTP header size, `Authorization`-specific length, body size, and rate limits. For example, the V1 profile caps header value length at **300 characters** after the HTTP adapter supplies it; this number is solely an illustrative application choice.

## 7. OWS, whitespace, and casing: what gets canonicalized?

In HTTP, header names and auth-scheme names are case-insensitive. Yet **only specific positions** in the grammar allow whitespace.

Profile V1 accepts:

```http
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01", Signature="uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y="
authorization: hmac-sha256-auth-v1 credential="client-42/key-demo-01",signature="uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y="
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01" ,	 Signature="uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y="
```

These three lines are **three independent examples**, **not three headers sent in the same request**. The tab in the third example illustrates HTAB after the comma; if an application wants to eliminate HTAB completely, state so in the profile and update the parser accordingly.

Profile V1 **rejects**:

```http
Authorization:HMAC-SHA256-AUTH-V1Credential="client-42/key-demo-01",Signature="..."
Authorization: HMAC-SHA256-AUTH-V1 Credential = "client-42/key-demo-01", Signature="..."
Authorization: HMAC-SHA256-AUTH-V1 Signature="...", Credential="client-42/key-demo-01"
```

This is a **narrowed profile decision**, not a claim that all ordering/whitespace variants above violate general HTTP.

### 7.1. Should the canonical request sign the raw Authorization string?

Including raw `Authorization` **together with the signature** in the canonical request creates a loop:

```text
signature = HMAC(secret, canonicalIncluding(signature))
```

The right design is signing **the semantic fields of credentials**, **excluding the output signature itself**:

```text
canonical fields include:
  protocol version
  method, raw path, raw query
  content-type
  credential clientId/keyId
  x-timestamp, x-nonce
  SHA-256(raw body bytes)

exclude:
  Signature=... (MAC output)
```

When accepting valid scheme/param casing or OWS variants, the canonical request is built from **parsed values and a fixed version literal**, never taking raw header text and mutating whitespace ad hoc.

### 7.2. Never lowercase `Signature`, `clientId`, or `keyId`

Equivalence of `Authorization` and `authorization` **does not permit** changing:

```text
Signature="uLv7VGLVu/VI..."
       to
signature="ulv7vglvu/vi..."
```

Base64 is case-sensitive; changing a single character creates a different tag. Client ID/key ID can also be case-sensitive. Only scheme names/parameter names are handled case-insensitively.

## 8. Base64 signature: strict decode alone is not enough

`HmacSHA256` produces a **32-byte raw tag**. In profile V1, the header carries the tag encoded as **padded Basic Base64**.

For 32 bytes:

```text
raw HMAC tag = 32 bytes
Base64 Basic padded = 44 ASCII chars
43 data chars + 1 trailing '='
```

Lesson test vector example:

```text
uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y=
```

A safe parser should:

1. Bound header text length and check grammar **before decoding**.
2. Check signature is exactly **44 Basic Base64 characters** with trailing `=`.
3. Decode with `Base64.getDecoder()`; **never** use `getMimeDecoder()` which skips arbitrary characters/line breaks.
4. Require the decoded tag to be **exactly 32 bytes**.
5. Re-encode with `Base64.getEncoder()` and compare text to input to ensure **canonical padding, alphabet, and pad bits**.
6. Compare **raw tag** to expected HMAC using `MessageDigest.isEqual` once HMAC is computed.

Never use `String.equals` between **expected Base64 MAC text** and input as the cryptographic check; it lacks an early-exit-resistant contract. Conversely, `re-encodedPublicText.equals(originalText)` during **format validation** does not compare secret HMACs; it eliminates ambiguous encodings.

### 8.1. Variants to reject

| Signature input | Reason |
| --- | --- |
| 43 chars, **missing `=`** | V1 requires padded Base64 |
| 44 chars containing `-` or `_` | V1 requires Basic alphabet, not Base64URL |
| Contains newline | Out of format value and injection risk |
| Contains `=` in the middle | Misplaced padding |
| Decodes to 16 bytes | Truncated tag not allowed in V1 |
| Decodes to 33 bytes | Wrong MAC length |
| Noncanonical pad bits | Decode/re-encode equality fails |
| Leading/trailing or internal spaces | Violates profile grammar |
| Value has escaped quotation | Profile rejects escaped quotes/backslashes |
| Using one valid HMAC char then padding | Fewer than 32 bytes, must reject |

**Never** compare `Arrays.copyOf(expected, supplied.length)` with the supplied tag: an attacker could control how many MAC bytes get verified. Full V1 HMAC-SHA-256 requires comparing all **256 bits**, never accepting arbitrary 0/1/16 bytes.

## 9. Golden HMAC vector for the `Authorization` scheme

Because this lesson's V1 profile puts `Credential` **inside Authorization**, we define a canonical request **different from** profiles using separate `X-Client-Id`/`X-Key-Id` headers. Never mix test vectors across versions.

Sample request:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01", Signature="uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y="
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

Body **exactly 51 UTF-8 bytes**, no trailing LF:

```text
{"orderId":"O-42","amount":250000,"currency":"VND"}
```

Lowercase hex SHA-256 of body:

```text
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

Canonical request consists of **exact 9 lines**, joined by LF (`\n`), no trailing LF:

```text
HMAC-SHA256-AUTH-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
credential:client-42/key-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

Canonical bytes: **235 bytes** in UTF-8. Test secret consists of exactly 32 ASCII bytes:

```text
0123456789abcdef0123456789abcdef
```

HMAC-SHA-256 output:

```text
Raw tag hex:
b8bbfb5462d5bbf548db486b300e1d2a3dea3a6cd7fd1e6c6b4e2b28482fefb6

Base64 Basic padded:
uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y=
```

Change **only the credential client ID** to `client-43` while keeping all other bytes and the same test secret:

```text
credential:client-43/key-demo-01

Expected Base64 in test:
4Rwe6V2O5k9ULiDklEoyFkbSCZDsB894VGnZDFYEKBo=
```

**Both signature values are independently computed vectors.** If changing the credential in `Authorization` still allows the old signature to pass, either the credential was not bound into the canonical request or the verifier has a key-selection bug.

**For testing only:** public secret, fixed timestamp, and all-`A` nonce (16 zero bytes) are unsuitable for production. Vectors verify determinism, not real-time clock freshness; unit tests should use `Clock.fixed`.

## 10. Java 17: strict parser for `Authorization` profile V1

The parser below **accepts only a controlled auth-param representation** of the V1 scheme. It **does not** replace an HTTP parser, nor attempt to support standard schemes like Basic/Bearer.

```java
import java.util.Base64;
import java.util.Objects;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class AuthorizationHeaderV1 {
    private static final int MAX_VALUE_CHARS = 300;

    // Scheme/param names matched case-insensitively per HTTP.
    // Credential and Base64 signature preserve value casing.
    private static final Pattern FORM = Pattern.compile(
            "HMAC-SHA256-AUTH-V1 +Credential=\""
          + "([A-Za-z0-9._-]{1,80})/([A-Za-z0-9._-]{1,80})"
          + "\"[ \\t]*,[ \\t]*Signature=\"([A-Za-z0-9+/]{43}=)\"",
            Pattern.CASE_INSENSITIVE);

    private AuthorizationHeaderV1() {}

    public record Parsed(
            String clientId, String keyId, byte[] rawSignature) {
        public Parsed {
            Objects.requireNonNull(clientId, "clientId");
            Objects.requireNonNull(keyId, "keyId");
            Objects.requireNonNull(rawSignature, "rawSignature");
            if (rawSignature.length != 32) {
                throw new IllegalArgumentException(
                        "Expected full SHA-256 MAC");
            }
            rawSignature = rawSignature.clone();
        }

        @Override
        public byte[] rawSignature() {
            return rawSignature.clone();
        }
    }

    public static Optional<Parsed> parse(String value) {
        if (value == null || value.length() > MAX_VALUE_CHARS
                || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0) {
            return Optional.empty();
        }

        Matcher matcher = FORM.matcher(value);
        // matches(): entire input must satisfy grammar, not
        // merely match a substring.
        if (!matcher.matches()) {
            return Optional.empty();
        }

        String clientId = matcher.group(1);
        String keyId = matcher.group(2);
        String b64 = matcher.group(3);

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(b64);
        } catch (IllegalArgumentException badBase64) {
            return Optional.empty();
        }

        if (supplied.length != 32) {
            return Optional.empty();
        }

        // Strings that decode yet are noncanonical must be rejected.
        if (!Base64.getEncoder().encodeToString(supplied)
                .equals(b64)) {
            return Optional.empty();
        }

        return Optional.of(new Parsed(clientId, keyId, supplied));
    }
}
```

### 10.1. Points reviewers must watch

- `FORM.matcher(value).matches()` enforces **the entire value** matches. Using `find()` could accidentally accept unvalidated prefixes/suffixes.
- `Pattern.CASE_INSENSITIVE` applies only to **grammar character matching**, never altering captured group contents. `clientId` and `keyId` stay untouched for exact key lookup.
- Double quotes are handled by a pattern **rejecting escapes**, because client/key use a safe alphabet. Generic HTTP quoted-strings can be more flexible; this is a published narrowed profile.
- The pattern allows SP after scheme and SP/HTAB around comma; it **forbids** arbitrary whitespace around `=`.
- Check value length **before regex/decoding** to bound processing cost on untrusted input.
- Returned data is the **raw 32-byte signature** for the verifier to compare with HMAC; identity is not yet authenticated.
- The record defensively copies the array so callers cannot mutate signature bytes post-parse.
- Rejects token68, unknown params, duplicate params, missing quotes, missing signature, or truncated tags.

### 10.2. Can the parser check for duplicate `Authorization`?

**No**, because `parse(String value)` takes only **one String**. Rejecting multiple same-named fields is the responsibility of the **HTTP adapter/gateway before calling the parser**. An internal parser taking a single String cannot recover values already dropped or merged by the HTTP framework.

### 10.3. Does the parser verify the right secret?

**No**. `parse` returns only `clientId`, `keyId`, and `rawSignature`. It receives no secret, knows nothing of key active/inactive state, has no body or canonical request, and checks no timestamp/nonce. Never write:

```java
var auth = AuthorizationHeaderV1.parse(header);

if (auth.isPresent()) {
    authorizePayment(); // WRONG: parseable is not authenticated.
}
```

## 11. Java 17: canonical request from parsed credential

The example below **locks down the endpoint** `POST /v1/payments?merchantId=m-42` and `Content-Type: application/json` to keep focus on header parsing. Multi-route APIs require a general canonicalization contract for method, public raw URI, query, selected headers, and raw body bytes.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Objects;

public final class AuthorizationCanonicalV1 {
    private AuthorizationCanonicalV1() {}

    public record RequestParts(
            String method,
            String publicRawPath,
            String rawQuery,
            String contentType,
            String timestampSeconds,
            String nonce,
            byte[] rawBody) {
        public RequestParts {
            Objects.requireNonNull(rawBody, "rawBody");
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public static byte[] canonicalBytes(
            RequestParts request,
            AuthorizationHeaderV1.Parsed credential)
            throws GeneralSecurityException {

        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(credential, "credential");

        if (!"POST".equals(request.method())
                || !"/v1/payments".equals(request.publicRawPath())
                || !"merchantId=m-42".equals(request.rawQuery())
                || !"application/json".equals(request.contentType())) {
            throw new IllegalArgumentException(
                    "Request differs from V1 endpoint contract");
        }

        String bodyDigest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.rawBody()));

        String canonical = String.join("\n",
                "HMAC-SHA256-AUTH-V1",
                request.method(),
                request.publicRawPath(),
                request.rawQuery(),
                "content-type:" + request.contentType(),
                "credential:" + credential.clientId()
                        + "/" + credential.keyId(),
                "x-timestamp:" + request.timestampSeconds(),
                "x-nonce:" + request.nonce(),
                bodyDigest);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }
}
```

**Why include the `credential:...` line?** Because client ID and key ID come from the Authorization header, not two separate `X-Client-Id`/`X-Key-Id` headers. Feeding the identifier into HMAC input protects **identity/key-selection metadata** from post-signing modification. The version literal `HMAC-SHA256-AUTH-V1` simultaneously binds this profile's scheme/algorithm.

**Why exclude `Signature=...` from canonical?** Because signature is **the output to be verified**; putting it into HMAC input creates a self-referential loop.

## 12. Java 17: verifier with parsing, HMAC, timestamp, and nonce

The interfaces below describe infrastructure requirements, **without implementing Redis, a database, or a secret manager**.

```java
import java.util.Objects;

public final class AuthVerificationContractsV1 {
    private AuthVerificationContractsV1() {}

    public record ActiveKey(
            String authenticatedPrincipal, byte[] secret) {
        public ActiveKey {
            Objects.requireNonNull(authenticatedPrincipal);
            Objects.requireNonNull(secret);
            if (authenticatedPrincipal.isBlank()
                    || secret.length == 0) {
                throw new IllegalArgumentException(
                        "Invalid key resolver result");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    @FunctionalInterface
    public interface KeyResolver {
        // Return only active key belonging to exact client/key ID.
        ActiveKey resolveActive(
                String clientId, String keyId);
    }

    @FunctionalInterface
    public interface ReplayStore {
        // Atomic insert-if-absent across all verifier nodes.
        // Throw on store error; must NEVER return true.
        boolean reserveOnce(
                String authenticatedPrincipal,
                String nonce, long ttlSeconds);
    }
}
```

Verifier:

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AuthorizationHmacVerifierV1 {
    private static final long MAX_PAST = 300L;
    private static final long MAX_FUTURE = 60L;
    private static final long REPLAY_MARGIN = 60L;

    private AuthorizationHmacVerifierV1() {}

    public static Optional<String> verifyAndReserve(
            String authorizationValue,
            AuthorizationCanonicalV1.RequestParts request,
            Clock serverClock,
            AuthVerificationContractsV1.KeyResolver keys,
            AuthVerificationContractsV1.ReplayStore replay)
            throws GeneralSecurityException {

        var parsedOpt = AuthorizationHeaderV1.parse(
                authorizationValue);
        if (parsedOpt.isEmpty()) return Optional.empty();
        var parsed = parsedOpt.get();

        // Validate timestamp syntax before parsing long.
        String text = request.timestampSeconds();
        if (text == null
                || !text.matches("0|[1-9][0-9]{0,11}")) {
            return Optional.empty();
        }
        long timestamp = Long.parseLong(text);
        long now = Instant.now(serverClock).getEpochSecond();

        final long minTime;
        final long maxTime;
        try {
            minTime = Math.subtractExact(now, MAX_PAST);
            maxTime = Math.addExact(now, MAX_FUTURE);
        } catch (ArithmeticException badClock) {
            return Optional.empty();
        }
        if (timestamp < minTime || timestamp > maxTime) {
            return Optional.empty();
        }

        // Nonce = 16 raw bytes, unpadded Base64URL:
        String nonce = request.nonce();
        if (nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return Optional.empty();
        }
        final byte[] nonceBytes;
        try {
            nonceBytes = Base64.getUrlDecoder().decode(nonce);
        } catch (IllegalArgumentException badNonce) {
            return Optional.empty();
        }
        if (nonceBytes.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(nonceBytes).equals(nonce)) {
            return Optional.empty();
        }

        // Canonical bytes must come from actual received request.
        final byte[] canonical;
        try {
            canonical = AuthorizationCanonicalV1.canonicalBytes(
                    request, parsed);
        } catch (IllegalArgumentException invalidRequest) {
            return Optional.empty();
        }

        // Before HMAC, clientId/keyId are ONLY lookup hints.
        var active = keys.resolveActive(
                parsed.clientId(), parsed.keyId());
        if (active == null) return Optional.empty();

        // Full 32-byte HMAC-SHA-256, no tag truncation.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(
                active.secret(), "HmacSHA256"));
        byte[] expected = mac.doFinal(canonical);

        if (!MessageDigest.isEqual(
                expected, parsed.rawSignature())) {
            return Optional.empty();
        }

        // Only after valid HMAC, record nonce by principal.
        // TTL = remaining acceptance window + margin.
        final long ttl;
        try {
            long expiry = Math.addExact(timestamp, MAX_PAST);
            ttl = Math.max(1L, Math.addExact(
                    Math.subtractExact(expiry, now),
                    REPLAY_MARGIN));
        } catch (ArithmeticException badTime) {
            return Optional.empty();
        }

        if (!replay.reserveOnce(
                active.authenticatedPrincipal(), nonce, ttl)) {
            return Optional.empty();
        }

        // This is the authenticated principal, NOT YET authorized.
        return Optional.of(active.authenticatedPrincipal());
    }
}
```

### 12.1. Guarantees and limitations

- `AuthorizationHeaderV1.parse` checks **syntax** and decodes the signature. It does not prove the key is active.
- `KeyResolver` determines the secret for the **exact client ID/key ID** and verifies it is **not revoked**. Identifiers supplied by the header pre-HMAC are solely lookup inputs.
- `Mac` is instantiated locally per call, avoiding shared mutable state across requests or secrets.
- `MessageDigest.isEqual` compares raw 32-byte MACs; never compare Base64 Strings against secret-dependent text.
- `AuthorizationCanonicalV1` signs method, raw target, Content-Type, credential, timestamp, nonce, and body bytes hash. It never checks HMAC only on a caller-declared header.
- `ReplayStore` must be an **atomic insert-if-absent**, not separate `exists` then `put`.
- When the replay store times out or loses connectivity, **never catch the exception and let the request pass**.
- The illustrative TTL relies on a **300-second past / 60-second future** window plus a 60-second margin. Verify accuracy against actual cluster clock skew.
- `verifyAndReserve` returns the authenticated principal; it **does not grant permissions** on merchants or resources.
- The adapter must reject duplicate/malformed HTTP headers **before calling this method**; the example here performs no wire-level HTTP parsing.

### 12.2. When the parser succeeds yet the verifier fails

Example:

```text
Header parser:
  scheme = HMAC-SHA256-AUTH-V1
  clientId = client-42
  keyId = key-demo-01
  suppliedTag = 32 bytes
  -> PARSE SUCCESS

Verifier:
  key-demo-01 is revoked
  or body altered post-signing
  or timestamp expired
  or nonce already reserved
  -> AUTHENTICATION FAILS / request rejected
```

Successful parsing proves only that **the field value fits the grammar**; it does not prove the sender has the secret or permissions.

## 13. Java 17 + JUnit 5: parser and golden signature tests

The examples below are **documentation exercises** and do not run Gradle/JUnit in STEP 4. When integrating into a project, add the JUnit 5 dependency and a real HTTP adapter.

### 13.1. Testing standard header parsing and scheme/param casing variants

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Base64;
import org.junit.jupiter.api.Test;

class AuthorizationHeaderV1Test {
    static final String VECTOR =
            "uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y=";

    static final String AUTH =
            "HMAC-SHA256-AUTH-V1 "
          + "Credential=\"client-42/key-demo-01\", "
          + "Signature=\"" + VECTOR + "\"";

    @Test
    void parsesCanonicalHeader() {
        var parsed = AuthorizationHeaderV1.parse(AUTH)
                .orElseThrow();

        assertEquals("client-42", parsed.clientId());
        assertEquals("key-demo-01", parsed.keyId());
        assertArrayEquals(
                Base64.getDecoder().decode(VECTOR),
                parsed.rawSignature());
        assertEquals(32, parsed.rawSignature().length);
    }

    @Test
    void acceptsCaseInsensitiveSchemeAndParamNames() {
        String value =
                "hmac-sha256-auth-v1 "
              + "credential=\"client-42/key-demo-01\","
              + "signature=\"" + VECTOR + "\"";

        var parsed = AuthorizationHeaderV1.parse(value)
                .orElseThrow();

        assertEquals("client-42", parsed.clientId());
        assertEquals("key-demo-01", parsed.keyId());
    }

    @Test
    void preservesCaseSensitiveCredentialValues() {
        String value =
                "HMAC-SHA256-AUTH-V1 "
              + "Credential=\"CLIENT-42/Key-Demo-01\", "
              + "Signature=\"" + VECTOR + "\"";

        var parsed = AuthorizationHeaderV1.parse(value)
                .orElseThrow();

        assertEquals("CLIENT-42", parsed.clientId());
        assertEquals("Key-Demo-01", parsed.keyId());
    }
}
```

The `preservesCaseSensitiveCredentialValues` test **does not** prove the signature is valid for another client. It only confirms the parser does not auto-lowercase identity parts; the verifier uses this identity to pick the candidate secret and compute HMAC.

### 13.2. Negative tests for grammar, quoting, and encoding

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class AuthorizationHeaderV1NegativeTest {
    static final String SIG =
            "uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y=";

    @Test
    void rejectsMalformedHeaders() {
        String[] bad = {
            null,
            "",
            "Basic dXNlcjpwYXNz",
            "Bearer abc.def",
            "HMAC-SHA256-AUTH-V1",
            "HMAC-SHA256-AUTH-V1 Credential=\"x/y\"",
            "HMAC-SHA256-AUTH-V1 Credential=\"/key\", "
                + "Signature=\"" + SIG + "\"",
            "HMAC-SHA256-AUTH-V1 Credential=\"x/\", "
                + "Signature=\"" + SIG + "\"",
            "HMAC-SHA256-AUTH-V1 Credential=x/y, "
                + "Signature=\"" + SIG + "\"",
            "HMAC-SHA256-AUTH-V1 Signature=\"" + SIG
                + "\", Credential=\"x/y\"",
            "HMAC-SHA256-AUTH-V1 Credential=\"x/y\", "
                + "Signature=\"" + SIG + "\", Extra=1",
            "HMAC-SHA256-AUTH-V1 Credential=\"x/y\", "
                + "Signature=\"" + SIG + "\", Signature=\"" + SIG + "\"",
            "HMAC-SHA256-AUTH-V1 Credential=\"x/y\", "
                + "Signature=\"short\"",
            "HMAC-SHA256-AUTH-V1 Credential=\"x/y\", "
                + "Signature=\"" + SIG.substring(0, 43) + "\"",
            "HMAC-SHA256-AUTH-V1 Credential=\"x/y\", "
                + "Signature=\"" + SIG + "\"\r\nX-Admin: 1"
        };

        for (String header : bad) {
            assertTrue(AuthorizationHeaderV1.parse(header).isEmpty(),
                    "Should reject: " + header);
        }
    }

    @Test
    void rejectsExcessivelyLongValue() {
        String tooLong = "A".repeat(5000);
        assertTrue(AuthorizationHeaderV1.parse(tooLong).isEmpty());
    }
}
```

### 13.3. Golden HMAC and credential-binding test

We use the **exact independently computed canonical bytes** from section 9:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class AuthorizationHmacVectorTest {
    @Test
    void matchesCanonicalAndTagGoldenVector() throws Exception {
        String authorization =
                "HMAC-SHA256-AUTH-V1 "
              + "Credential=\"client-42/key-demo-01\", "
              + "Signature=\"uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y=\"";

        var parsed = AuthorizationHeaderV1.parse(
                authorization).orElseThrow();

        byte[] body = (
                "{\"orderId\":\"O-42\",\"amount\":250000,"
              + "\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        var parts = new AuthorizationCanonicalV1.RequestParts(
                "POST", "/v1/payments", "merchantId=m-42",
                "application/json", "1795856400",
                "AAAAAAAAAAAAAAAAAAAAAA", body);

        byte[] canonical = AuthorizationCanonicalV1
                .canonicalBytes(parts, parsed);

        assertEquals(51, body.length);
        assertEquals(235, canonical.length);
        assertEquals(9, new String(canonical, StandardCharsets.UTF_8)
                .split("\n", -1).length);

        byte[] secret = (
                "0123456789abcdef0123456789abcdef"
        ).getBytes(StandardCharsets.US_ASCII);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] expected = mac.doFinal(canonical);

        assertEquals(
                "b8bbfb5462d5bbf548db486b300e1d2a3dea3a6cd7fd1e6c6b4e2b28482fefb6",
                HexFormat.of().formatHex(expected));
        assertEquals(
                "uLv7VGLVu/VI20hrMA4dKj3qOmzX/R5sa04rKEgv77Y=",
                Base64.getEncoder().encodeToString(expected));

        assertTrue(MessageDigest.isEqual(
                expected, parsed.rawSignature()));
    }
}
```

**Limitations of the golden test:** it confirms bytes, encoding, and HMAC. It does not prove real-time freshness, replay store guarantees, or merchant permissions. For verifier unit tests, inject `Clock.fixed(Instant.ofEpochSecond(1795856400L), ZoneOffset.UTC)` and use a fake atomic nonce store; for integration tests, use real infrastructure.

## 14. Tests that must run through the HTTP adapter/gateway

A test calling only `AuthorizationHeaderV1.parse(String)` **never sees multiple header lines**. Therefore these scenarios need integration tests on a real HTTP stack.

| Scenario | Expectation |
| --- | --- |
| `Authorization` appears twice with same value | Reject, never auto-“dedupe” |
| `Authorization` and `authorization` both appear | Reject because same HTTP field name |
| Both Basic and HMAC schemes on two lines | Reject, never pick scheme arbitrarily |
| Header merged by HTTP library with commas | Reject if failing V1 grammar |
| Header sent over HTTP/2 (lowercase name) | Recognize field name properly |
| Header value contains CRLF/control chars | HTTP server/gateway rejects |
| Header exceeds total size limit | Request rejected before MAC/DB |
| Gateway strips `Authorization` | Verifier rejects, never lets anonymous request proceed |
| Gateway alters `Credential` | HMAC fails to match or key lookup fails |
| Proxy rewrites public raw URI | HMAC must catch canonical mismatch |
| Proxy changes `Content-Type` or body bytes | HMAC fails if those components are signed |
| Gateway verifies then backend re-verifies against same nonce store | Design to prevent accidental double-reserve |
| Redirect to another origin | HTTP client must not leak credentials to untrusted origins |
| Client `Authorization` + `Proxy-Authorization` | Both fields handled per their roles |
| CORS preflight OPTIONS | Handled per CORS policy, not treated as a signed business POST |

### 14.1. HTTP/2 does not change Authorization principles

In HTTP/2, field names are typically represented in **lowercase**. The application parser must not require exact literal `Authorization` capitalization on the wire. Yet `clientId`/`keyId`/`Signature` **values** retain case-sensitive semantics per profile.

When a gateway translates HTTP/2 to HTTP/1.1 or vice versa, check whether other signed request components (method, public path/query, headers, body bytes) remain preserved under the canonical contract.

### 14.2. Proxies must never fabricate signatures “to help clients”

If middleware edits `Authorization` or appends an unprotected `X-Authenticated-Client` header, downstream can trust a spoofed identity source.

Two common patterns:

1. **Verify at the gateway** before rewrites; the gateway forwards the authenticated principal over a trusted internal channel, stripping any Internet-client-sent identity headers.
2. **Verify at the backend**, preserving original method/URI/body/signed headers via a metadata channel protected from client spoofing.

Never use client-sent `X-Original-URI` or `X-Forwarded-Authorization` as a trusted data source without a clear trust boundary.

## 15. Key rotation: a well-parsed credential is still not an active key

From `Credential="client-42/key-demo-01"`, the parser merely splits two strings. The key resolver must enforce:

- `key-demo-01` belongs to **client-42**, not another client.
- Secret is permitted for use at server verification time.
- Key is not revoked and lies within the published rotation period.
- Key's scheme and algorithm match `HMAC-SHA256-AUTH-V1`.
- Never fall back to a revoked secret merely because a key ID was not found.
- One key ID must not collide ambiguously across principals if the resolver lacks additional scoping.

Example:

```text
Client client-42:
  key-demo-01: REVOKED
  key-demo-02: ACTIVE

Authorization:
  Credential="client-42/key-demo-01", Signature="..."

Result:
  Parser: succeeds on format.
  Key resolver: rejects revoked key.
  No business operation executed.
```

When a client rotates keys, it must generate a fresh signature from the new secret and update the credential. **Nonce replay scope** usually tracks the authenticated principal rather than key ID so nonces cannot be reused during rotation; the **idempotency key** for the same business intent should also stay stable by principal/operation even as keys rotate.

### 15.1. Do not derive the principal from parse results before authentication

This code is wrong:

```java
var parsed = AuthorizationHeaderV1.parse(value);

if (parsed.isPresent()) {
    securityContext.setPrincipal(
            parsed.get().clientId()); // WRONG: HMAC not checked yet.
}
```

Instead: select a **candidate** secret, compute and compare HMAC, check timestamp/nonce, and only then set the **authenticated principal** from the key resolver and enforce authorization.

## 16. Timestamp, nonce, and replay after header parsing

A syntactically valid Authorization header can contain a **valid HMAC for an already-spent request**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant P as Authorization parser
    participant V as HMAC verifier
    participant R as Replay store
    participant B as Business handler
    C->>P: Authorization + X-Timestamp T1 + X-Nonce N1
    P->>V: clientId/keyId, rawSignature
    V->>V: HMAC matches; timestamp fresh
    V->>R: reserveOnce(principal, N1, ttl)
    R-->>V: Insert succeeded
    V->>B: Proceed to authorization/operation
    Note over C,V: Client/attacker replays exact request
    C->>P: Same Authorization, T1, N1
    P->>V: Parse still succeeds
    V->>V: HMAC still matches
    V->>R: reserveOnce(principal, N1, ttl)
    R-->>V: Already exists -> replay
    V-->>C: Reject
```

**Timestamp** bounds accepted requests to a window such as `serverNow-300 <= signedTimestamp <= serverNow+60`. Signed **nonce** stored via atomic insert-if-absent blocks replays within that window.

### 16.1. Why must nonce reservation happen after HMAC verification?

If the parser extracts `clientId` and `nonce` and records the nonce before checking HMAC, an attacker without the secret can send spoofed requests to occupy a nonce, causing denial-of-service. Therefore:

```text
parse/validate format
-> resolve candidate secret
-> compute and compare HMAC
-> authenticated principal
-> reserve nonce atomically
-> authorize
-> business/idempotency
```

A time-window precheck can run before HMAC to drop expired inputs, yet **no nonce may be recorded and no business logic run** based on an unauthenticated request.

### 16.2. Replay TTL cannot equal only the past window

If requests are accepted with timestamps **60 seconds in the future**, and a maximum past age of **300 seconds**, a request can remain valid for **360 seconds** from first reservation when arriving at the future boundary. A 300-second TTL can **expire before the timestamp window closes**; compute retention based on remaining validity + clock/consistency margin.

Example with `serverNow=1000` and `signedTimestamp=1060`:

```text
last accepted server time = 1060 + 300 = 1360
remaining from now=1000 = 360 seconds
with 60 seconds margin -> example TTL = 420 seconds
```

If the replay store times out, evicts keys early, or loses records on failover, old requests could be re-accepted. Sensitive systems must **fail closed**, monitor capacity, and maintain appropriate consistency/durability.

## 17. Parsing Authorization does not equate to business authorization

The word “Authorization” in the HTTP header name easily misleads people into thinking a valid field grants permission for every operation. **That is false.**

Three layers are needed:

| Layer | Input | Conclusion |
| --- | --- | --- |
| **Header parsing** | `Authorization` field | Has a **format-valid** scheme/credential/signature |
| **Authentication** | Secret + canonical bytes + HMAC + freshness/replay | Which principal the request is authenticated as |
| **Authorization** | Authenticated principal + resource + scope/tenant | Whether the principal is allowed to perform the specific operation |

Example: client-42 has a valid secret and sends a POST for `merchantId=m-99`:

```http
POST /v1/payments?merchantId=m-99 HTTP/1.1
Authorization: HMAC-SHA256-AUTH-V1 Credential="client-42/key-demo-01", Signature="<valid-signature-for-this-request>"
```

Even if the client generates a valid signature on that request, business authorization must check whether **client-42 has permission for m-99**. A valid signature **never grants access** to another tenant.

If the API supports `Idempotency-Key`, check permissions **before returning a cached response**; otherwise a caller guessing another user's key could retrieve unauthorized business results.

### 17.1. HTTP status codes

- `401 Unauthorized` is typically used when **valid credentials are missing**; under HTTP authentication, an origin server's 401 response requires an appropriate `WWW-Authenticate` challenge.
- `403 Forbidden` is typically used when the server understands the request and refuses **access permission**.
- `400 Bad Request` can suit malformed requests/headers per the API contract.
- `429`, `503` may be used for rate limits or unavailable verifier/store infrastructure, per product policy.

Never choose status codes purely from parser exception names. Establish a consistent **error contract** leaking neither client/key existence, secret status, nor expected HMAC contents. For proprietary auth schemes, if sending a `WWW-Authenticate` challenge, define the scheme/realm and corresponding client behavior.

## 18. Comprehensive testing: grammar, security, and proxy integration

### 18.1. Header parsing test matrix

| ID | Input | Expectation |
| --- | --- | --- |
| H01 | Standard V1 HMAC header, proper quotes | Parses successfully |
| H02 | Lowercase scheme | Parses successfully |
| H03 | Lowercase param names | Parses successfully |
| H04 | Credential values with altered casing | Preserves value, never auto-normalizes |
| H05 | Missing scheme or missing space | Rejects |
| H06 | Another scheme such as Bearer or Basic | Rejects per this profile |
| H07 | Auth header missing Credential | Rejects |
| H08 | Auth header missing Signature | Rejects |
| H09 | Swapped order of the two params | Rejects per profile |
| H10 | Duplicate Credential/Signature param | Rejects |
| H11 | Added unknown param | Rejects |
| H12 | Unquoted credential or signature | Rejects |
| H13 | Credential without slash | Rejects |
| H14 | Credential with two slashes, path traversal, quotes | Rejects |
| H15 | Empty or >80-char client/key ID | Rejects |
| H16 | Signature missing `=`, extra `=` | Rejects |
| H17 | Base64URL in Basic profile | Rejects |
| H18 | Noncanonical Base64 pad bits in signature | Rejects |
| H19 | Decodes to under/over 32-byte tag | Rejects |
| H20 | Value contains CR, LF, NUL, or control chars | Rejects |
| H21 | Value exceeds 300 chars | Rejects before decode |
| H22 | Extra prefix/suffix after Signature | Rejects via `matches()` |
| H23 | Quoted-string escaped quote/backslash | Rejects per profile |
| H24 | Comma inside quoted credential | Rejects per profile |
| H25 | Two `Authorization` headers | Rejects at ingress |
| H26 | `Authorization` + `authorization` | Rejects at ingress |
| H27 | Field merged by proxy | Rejects non-conforming grammar |
| H28 | Lowercase HTTP/2 header name | Recognizes field name properly |
| H29 | Proxy uses `Proxy-Authorization` instead | Disallows fallback for origin auth |
| H30 | Cross-origin redirect carrying credentials | HTTP client must protect; test no leaks |

### 18.2. Parser-related HMAC/replay/authz test matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| S01 | Golden HMAC vector `client-42`, right secret | MAC matches |
| S02 | Credential altered to `client-43` keeping old signature | MAC mismatches or resolver rejects |
| S03 | Wrong/revoked key ID | Rejects |
| S04 | Body altered post-signing | HMAC fails |
| S05 | Public raw URI altered post-signing | HMAC fails |
| S06 | Timestamp altered keeping signature | HMAC fails |
| S07 | Timestamp outside window | Rejects |
| S08 | Nonce altered keeping signature | HMAC fails |
| S09 | Verbatim request replay within window | Atomic nonce store rejects |
| S10 | Concurrent replay across 2 instances | At most one reservation succeeds |
| S11 | Replay store error/timeout | Fails closed |
| S12 | Nonce TTL expires before timestamp | Security test catches bug |
| S13 | Key rotation between two secrets | Only active key accepted |
| S14 | Valid HMAC yet principal lacks permission | Authorization rejects |
| S15 | Fresh HMAC/nonce, old Idempotency-Key | Valid retry; business avoids duplication |
| S16 | Gateway verifies then backend re-reserves | Catches double-reserve design flaw |
| S17 | Duplicate header at ingress yet string parser sees one | E2E must catch before parse |
| S18 | CORS preflight OPTIONS without business HMAC | Handled separately per CORS policy |

### 18.3. Property/fuzz testing the grammar

A fuzzer can generate:

- Mixed casing for scheme/param names.
- Multiple commas, quotes, backslashes, `=` signs, Unicode, or control characters.
- Very long strings, space/HTAB variants, and Unicode lookalike whitespace characters.
- IDs with multiple slashes, `:`, `@`, `%`, and path fragments.
- Base64 with bad padding, noncanonical pad bits, URL/MIME variants.
- Inputs near the 300-char boundary; missing/null; unexpected suffixes/prefixes.

On all malformed inputs, the parser must **fail safely without abnormal CPU/memory spikes or falling through to success**. Tests should compare results independently across the HTTP adapter, gateway, and V1 parser, rather than testing only a regex in unit tests.

## 19. Common review bugs when implementing Authorization parsing

| Anti-pattern | Risk | Mitigation |
| --- | --- | --- |
| `header.startsWith("HMAC")` | Accepts unknown/deceptive prefixes | Parse **entire** scheme literal |
| `String.split(",")` for generic auth-params | Fails when commas sit inside quoted-strings | Use grammar parser or strict profile |
| Unbounded `String.split(" ")` | Mishandles OWS | Grammar fixes whitespace count/type |
| `header.trim().replace(...)` before verify | Loosens format / arbitrarily mutates signed values | Normalize solely per published contract |
| `toLowerCase()` on whole header | Breaks Base64 and credential casing | Match only scheme/param names case-insensitively |
| `getHeader("Authorization")` trusting one value | Duplicate headers may be ignored | Inspect multiple values at ingress |
| Picking first/last value on duplicate | Proxy/backend parser differential | Reject ambiguity |
| Handling Basic/Bearer and HMAC in same helper | Wrong scheme fallback, auth confusion | Allowlist per endpoint/version |
| Base64-decoding entire header | Scheme/params are not one Base64 blob | Parse grammar then decode `Signature` |
| Accepting Basic/URL/MIME Base64 interchangeably | Multiple encodings, easy client/server drift | One canonical variant |
| Letting client pick HMAC tag length | Insufficient bits verified | Fixed full 32-byte length |
| Comparing expected Base64 String with `equals` | MAC comparison lacks timing-aware contract | Compare raw bytes via `MessageDigest.isEqual` |
| Authenticating principal right after parse | Attacker picks fake client ID | Authenticate only after HMAC matches |
| Checking old secrets indefinitely on bad key ID | Breaks key revocation/downgrade defenses | Key resolver enforces strict policy |
| Recording nonce before HMAC | Spoofed requests can preempt nonces | HMAC first, atomic reserve second |
| Omitting credential identity from signing | Enables substitution/ambiguity | Bind client/key into canonical string |
| Signing entire `Authorization` including Signature | Circular dependency | Exclude Signature, sign semantic credential fields |
| Trusting client-set `X-Original-URI` | Verifies wrong request target | Explicit trust boundary across gateway |
| Malformed header falling back to anonymous handler | Bypasses authentication | Fail closed on HMAC-required endpoints |
| Skipping authorization after HMAC | Principal accesses wrong tenant/scope | Check permissions on actual resource |

### 19.1. Logging and error messages

Never log the entire `Authorization` header or full signature/canonical requests containing sensitive info in production. A still-valid signed request can be copied; secrets must never enter logs.

Controlled internal metrics/error codes may be recorded:

- `auth_header_missing`, `auth_header_duplicated`, `auth_scheme_unsupported`.
- `credential_parse_failed`, `signature_base64_invalid`, `bad_mac`.
- `timestamp_expired`, `replay_rejected`, `key_revoked`.
- `key_resolver_error`, `nonce_store_error`, `authorization_denied`.

Avoid returning details that help attackers distinguish valid/invalid secrets or key existence. Rate limiting and request size limits are still needed ahead of the parser.

## 20. Hands-on exercise: designing a parser for an HMAC API

Suppose a partner API requires:

```http
Authorization: HMAC-SHA256-AUTH-V1 Credential="partner-7/k-2026", Signature="<44-char-base64-basic-padded>"
X-Timestamp: <unix-seconds>
X-Nonce: <22-char-base64url-unpadded>
```

Along with requirements: full HMAC-SHA-256, canonical request including method/public raw path/query/Content-Type/credential/timestamp/nonce/SHA-256(body), 300s past and 60s future window, single-use nonce.

**Questions:**

1. How does the `Authorization` header differ from `Proxy-Authorization` in authentication target?
2. When the scheme is `Basic` or `Bearer`, how must `HMAC-SHA256-AUTH-V1`'s parser handle it?
3. Why are field names and scheme names case-insensitive while `Signature` values must preserve casing?
4. Why can't `split(",")` serve as a generic auth-param parser?
5. When a profile allows only `Credential` and `Signature`, what should happen with unknown/duplicate params?
6. Should you `trim()` and strip escaped quotes to try parsing out-of-contract input?
7. A request contains both `Authorization` and `authorization`: why must the first value not simply be chosen?
8. In Java, which method enforces a regex parses the **entire** header?
9. How many bytes is a full HMAC-SHA-256 signature, and how many characters in padded Basic Base64?
10. Why does succeeding at Base64 decoding not yet prove canonical formatting?
11. Why must `expectedBase64.equals(suppliedBase64)` not decide MAC validity?
12. Can client ID/key ID extracted from `Credential` be treated as an authenticated principal right after parsing?
13. If an attacker changes `Credential="client-42/key-demo-01"` to `Credential="client-43/key-demo-01"` without re-signing, what must happen to the expected MAC?
14. Why must `Signature` not enter the canonical message used to compute that signature?
15. For a request with an expired timestamp yet valid HMAC, may the server run business logic?
16. If a request with a valid HMAC is replayed within the 300-second window, which step blocks it?
17. An HTTP/2 gateway lowercases `authorization`: should the verifier reject it for casing?
18. If a proxy rewrites the public URI before backend verification, is a valid Authorization parser enough for the request to succeed?
19. When a key ID is revoked yet the signature format is valid, how does the server decide?
20. For an authenticated request, client-42 lacks permission to pay merchant-99: which layer must deny?

**Hints:** (1) origin vs proxy; (2) reject unsupported schemes per endpoint; (3) field/scheme names matched case-insensitively, values case-sensitive; (4) commas can sit inside quoted-strings; (5) reject per profile; (6) never loosen contract; (7) duplicate of one HTTP field name; (8) `Matcher.matches()`; (9) 32 bytes, 44 chars; (10) pad bits/variant/missing padding; (11) use `MessageDigest.isEqual` on raw tags; (12) not yet; (13) canonical credential differs so HMAC differs or resolver rejects; (14) self-reference; (15) no; (16) signed nonce + atomic replay store; (17) no; (18) no, canonical method/path/query/body must match; (19) reject per key policy; (20) authorization.

## 21. Summary

**Header parsing is the step of reading untrusted data, not an authentication outcome.** For HTTP `Authorization`, first recognize the field case-insensitively, enforce **exactly one value**, bound size, and block header injection/duplicate ambiguity. Then the scheme-specific parser parses **auth-scheme and credentials/auth-params** under an **explicit grammar**, never guessing Basic/Bearer/HMAC from a few leading characters.

In this lesson's **`HMAC-SHA256-AUTH-V1`** profile, the parser extracts `clientId`, `keyId`, and the full **32-byte HMAC tag** from a canonical padded Basic Base64 string. The verifier uses the identity as a **lookup hint**, constructs the canonical request from received method, public URI, signed headers, timestamp/nonce, and body bytes, computes HMAC, and compares using **`MessageDigest.isEqual`**. Only after a valid MAC does it establish the authenticated principal and record the nonce atomically.

A syntactically valid header **does not** prove the key is active, the request is fresh, the nonce is unused, or the client is authorized. Real security demands **HMAC + consistent canonicalization + anti-replay timestamp/nonce + key rotation + proxy/gateway trust boundaries + authorization**. That is why both **unit tests for parser/golden vectors** and **integration tests with HTTP stacks, duplicate headers, concurrency, and gateways** are needed, rather than testing only a single regex.
