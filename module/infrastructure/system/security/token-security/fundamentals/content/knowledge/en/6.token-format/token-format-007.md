# Token encoding and charset

## 1. Why is encoding part of token security?

A **security token** may be an access token, refresh token, ID token, or session token. It may be a structured JWT, or an opaque string whose contents the client does not understand. Regardless of format, a token ultimately passes through multiple layers: in-memory data, character strings, HTTP headers, JSON responses, and sometimes forms or cookies. At every layer, **encoding** defines how bytes are represented as characters; **charset** defines how characters map to and from bytes.

A single encoding flaw can cause an API to receive **a different value** from the token the authorization server issued. Worse, trying to "fix" tokens with ad-hoc transformations—such as turning `+` into a space, stripping `=`, normalizing Unicode, or URL-decoding multiple times—can introduce verification and logging vulnerabilities.

Examples:

- A client receives a token containing `+` and interpolates it directly into a form body; the form decoder interprets `+` as a **space**.
- A client takes a JWT, Base64url-decodes it to read JSON, and then re-serializes the JSON differently before verifying the signature; **the signed bytes are no longer intact**.
- An API receives a token in the `Authorization` header yet applies percent-decoding as if handling a URL; the token string gets altered outside protocol rules.
- A browser puts a token into a query string; server logs, browser history, or intermediaries may persist **the entire secret**.

The **Token encoding and charset** lesson belongs to the **Token format** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. Within the security token lifecycle and OAuth 2.0/OIDC context, the objective is to **represent tokens accurately and preserve the exact credential value**, while understanding why encoding **never replaces** signatures, confidentiality encryption, or checking issuer, audience, scope, expiration, or revocation.

## 2. Foundations: characters, bytes, charset, and encoding

Separate four distinct concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Character** | Textual unit perceived by humans or Unicode element | Letters `é`, `đ`, `A` |
| **Unicode code point** | Numeric value representing a character | `é` is `U+00E9` |
| **Charset / character encoding** | Rules mapping character strings to bytes and back | UTF-8 encodes `é` as two bytes `C3 A9` |
| **Binary-to-text encoding** | Representing arbitrary bytes with a restricted character set | Base64url encodes `C3 A9` as `w6k` (unpadded) |

Example text string `é`:

```text
Unicode character:     é
Code point:            U+00E9
UTF-8 bytes:           C3 A9
Unpadded Base64url:    w6k
```

Decoding in reverse:

```text
"w6k" --Base64url decode--> [0xC3, 0xA9] --UTF-8 decode--> "é"
```

**Two kinds of "decode" solve two different problems.** Base64url decodes *an ASCII character string into bytes*; UTF-8 decodes *bytes into Unicode text*. Not every token holds readable UTF-8 text. An opaque token may simply be **random bytes represented as a string**, containing no JSON or Unicode at all.

### 2.1. How do ASCII and UTF-8 relate?

Basic ASCII uses byte values `0x00–0x7F`. UTF-8 preserves identical single-byte encodings for characters in that range, and uses one to four bytes for all other Unicode code points.

Examples:

| Text | UTF-8 in hex | Notes |
| --- | --- | --- |
| `A` | `41` | One ASCII/UTF-8 byte |
| `é` | `C3 A9` | Two UTF-8 bytes |
| `Đ` | `C4 90` | Two UTF-8 bytes |
| Space | `20` | Not the same as `+` in raw bytes |

In modern web protocols, **UTF-8 is the appropriate default when converting text to bytes**, unless the active specification dictates a different representation. Once a token is already an ASCII string with defined syntax, there is no reason to re-encode it through an arbitrary charset.

### 2.2. Encoding is not encryption

Frequently confused mechanisms:

| Mechanism | Purpose | Hides secrets? |
| --- | --- | --- |
| UTF-8 | Convert Unicode text into bytes | No |
| Base64 / Base64url | Convert bytes into transport-safe character strings | No |
| Percent-encoding | Represent bytes inside URL/form components | No |
| Digital signature / MAC | Prove integrity and key-bound origin | Does not hide payload |
| Encryption | Protect contents from parties lacking the decryption key | Yes, with proper algorithms and key management |

**Never treat Base64url as security encryption for tokens.** Anyone holding a typical signed JWT can decode its header/payload if it is an unencrypted signed JWT. Access tokens must still be protected as sensitive credentials even when they look like "unreadable strings".

## 3. Token representation layers

A token passes through distinct layers. Know which rules apply at each layer:

```mermaid
flowchart LR
    A["Raw data: JSON / random bytes"] --> B["Bytes per token format"]
    B --> C["Token string: Base64url, opaque handle..."]
    C --> D["Transport location: Authorization, JSON, form, cookie"]
    D --> E["Resource server receives token string"]
    E --> F["Verify token per profile, issuer, aud, exp, scope"]
```

- **Token format:** JWT, opaque, or another issuer-defined structure.
- **Text encoding:** UTF-8 when converting JSON text and Unicode strings to bytes.
- **Binary-to-text encoding:** Base64url or another encoding when the protocol needs byte data in textual form.
- **Transport encoding:** HTTP fields, JSON strings, `application/x-www-form-urlencoded`, or cookies each carry distinct rules.
- **Token validation:** signatures/state and claims are verified through real trust mechanisms; never inferred merely from encoding.

A token does not become trustworthy just because it has three dot-separated segments or parses cleanly as JSON.

## 4. Base64 vs. Base64url: where do they differ?

**Base64** turns every three bytes into four characters using an alphabet of Latin letters, digits, `+`, `/`, and `=` padding when needed. **Base64url** per RFC 4648 replaces `+` with `-` and `/` with `_` to fit URLs and text transport contexts more cleanly.

| Property | Standard Base64 | Base64url |
| --- | --- | --- |
| 62nd character | `+` | `-` |
| 63rd character | `/` | `_` |
| Padding | May use `=` | May use `=` per general rules; **compact JOSE/JWT typically omits padding** |
| Usage | Many binary/string formats | JWT/JWS/JWE, PKCE, URL-safe identifiers |
| Security level | Encoding, not encryption | Encoding, not encryption |

Example of three bytes `0xFB 0xFF 0xFF`:

```text
Hex bytes:             FB FF FF
Standard Base64:       +///
Base64url:             -___
```

In JSON Web Signature (JWS) and JSON Web Encryption (JWE), Base64url is normally applied **without trailing `=` signs**. Do not assume every Base64url value across all protocols shares the same padding rule.

### 4.1. Why is padding omitted in JWT?

Unpadded Base64url still lets decoders determine the exact original byte count from a valid string length. In JOSE, padding is stripped by serialization rules; thus compact JWT strings normally **contain no `=`** in any segment.

For valid standard Base64url lengths:

- Length mod `4` == `0`: no `=` needed when decoding.
- Remainder `2`: `==` may be appended if a decoder library requires padding.
- Remainder `3`: `=` may be appended if a decoder library requires padding.
- Remainder `1`: **invalid** for properly encoded Base64url.

A JWT decoder should enforce the JOSE profile, size caps, and input syntax; never silently "repair" malformed segments by filtering stray characters or guessing padding.

### 4.2. Base64url does not increase entropy

If the raw token is **32 cryptographically random bytes**, it contains 256 ideal bits of entropy before encoding and retains that exact entropy after becoming a ~43-character Base64url string. If the raw token is simply Base64url-encoded `user-123`, attackers can still guess it effortlessly.

String length and "looking random" do not prove guess resistance. Always use a cryptographically secure random number generator (CSPRNG) and sound token policies.

## 5. Compact JWT: which bytes are signed, which parts are readable?

A typical **JWS Compact Serialization** JWT has three parts:

```text
BASE64URL(UTF8(header JSON)).BASE64URL(UTF8(payload JSON)).BASE64URL(signature bytes)
```

Structural template:

```text
<encoded-header>.<encoded-payload>.<encoded-signature>
```

Where:

- **Header JSON** specifies the algorithm and processing metadata, e.g., `alg`, `typ`, `kid`.
- **Payload JSON** holds claims such as `iss`, `sub`, `aud`, `exp`, `scope`.
- **Signature** is generated and verified according to the algorithm, key, and **exact JWS signing input**.

The **JWS signing input** for standard compact JWS is:

```text
ASCII(BASE64URL(UTF8(protected header)) || "." || BASE64URL(payload bytes))
```

JWT claims sets are normally represented as UTF-8 JSON, though JWS in general can sign arbitrary byte payloads. Signatures are **not** computed by parsing JSON and arbitrarily re-serializing it at the resource server.

### 5.1. Why shouldn't you re-serialize JSON before verifying?

These two JSON strings convey identical application data:

```json
{"sub":"user-123","scope":"orders:read"}
```

```json
{
  "scope": "orders:read",
  "sub": "user-123"
}
```

Yet **key order, whitespace, and UTF-8 bytes differ**. Because JWS signs a concrete byte representation, regenerating JSON can alter the signing input and break signature verification.

Proper workflow for a vetted validator:

1. Accept the intact compact JWT string and check syntax, size, and profile.
2. Determine algorithms and key sets **configured as trusted**; never let the token dictate policy.
3. Verify the signature over the signing input per JOSE rules.
4. After verification, parse claims per profile and verify issuer, audience, timestamps, token type, scope, and permissions.

You may **decode a JWT for inspection during debugging**, but never use decoded claims as verified data before verification completes. Never fetch keys from an arbitrary `jku` header URL or treat `kid` as unrestricted key selection.

### 5.2. JWS, JWE, and segment counts

| Common compact form | Segments | Purpose |
| --- | --- | --- |
| **JWS Compact** | 3, separated by `.` | Signed/MAC'd content, integrity verification |
| **JWE Compact** | 5, separated by `.` | JWE-encrypted content, protects confidentiality when handled properly |
| **Opaque token** | No fixed segment count | Reference value or issuer-specific secret string |

Never write logic assuming "containing two dots definitely means a valid JWT". A JWT-shaped string can still fail signature checks, be malformed, have the wrong token type, be expired, target another audience, or come from an untrusted source.

**JWE differs from Base64url:** JWE performs cryptographic encryption and authentication; Base64url merely encodes the resulting bytes. JWS does not make payloads confidential.

### 5.3. Unicode in claims

JSON can contain Unicode characters. The string `"Đà Nẵng"` can be serialized directly as UTF-8 bytes or using JSON `\uXXXX` escapes. Those representations differ in bytes even though applications display them identically.

Therefore:

- Signatures must be verified against **the original token bytes**.
- After verification, applications must parse claims with a profile-compliant JSON library handling escapes and Unicode properly.
- Security identifiers like `iss`, `aud`, `scope`, and `sub` must match according to **protocol/issuer rules**, never by arbitrary lowercasing, stripping accents, or ad-hoc Unicode normalization.
- Reject loose decoders that replace invalid UTF-8 bytes with replacement characters and continue authenticating.

## 6. Opaque tokens: strings without a public structure

An **opaque access token** can be generated from random data and represented in HTTP-friendly characters:

```text
Raw data (example): 32 CSPRNG bytes
            ↓ unpadded Base64url
Opaque token: unpredictable ASCII string
            ↓
Authorization: Bearer <opaque_token>
```

The resource server must not assume an opaque token carries `header.payload.signature` or attempt to decode `exp` and `scope` directly. State, audience, client, subject, and permission metadata are managed by an authoritative server and exposed via introspection or secure lookup.

Key observations:

- **Opaque** describes the contract that clients/resource servers do not self-interpret contents; it does not require tokens to always be 32 bytes or Base64url.
- Not every opaque token is a standalone random string; issuers may use proprietary formats provided contracts and security hold.
- The issued string must be **preserved verbatim** when transmitted, matched, or looked up.
- When storing hashed tokens for lookup/revocation, design around entropy, token scope, matching behavior, and secret management; never log raw tokens.

### 6.1. Generating an opaque token safely in Java

The example below illustrates generating **a URL-safe random value**; it is not a full access token issuance system:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class RandomTokenExample {
    private static final SecureRandom RNG = new SecureRandom();

    public static String createOpaqueHandle() {
        byte[] bytes = new byte[32]; // 256 bits from CSPRNG
        RNG.nextBytes(bytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
```

The output is normally **43 ASCII characters**. In production, the authorization server must also bind the handle to scopes, audience, subject/client, lifetime, revocation capability, and proper storage policies. Never generate tokens using `Math.random()`, timestamps, incrementing IDs, or Base64url of `userId`.

When secrets must be compared directly, evaluate timing side channels and use constant-time comparisons; never apply "fuzzy" matching or normalize token strings.

## 7. Bearer in the HTTP Authorization header

The standard way to present an access token to a resource server is:

```http
GET /orders HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token>
```

For HTTP Bearer per RFC 6750, token syntax uses **`b64token`**:

```text
b64token = 1*( ALPHA / DIGIT / "-" / "." / "_" / "~" / "+" / "/" ) *"="
```

This has two consequences:

1. Bearer syntax **permits more characters** than unpadded Base64url. Never assume every Bearer token must be JWT or unpadded Base64url.
2. Permitted header syntax **does not prove a token is valid**. The resource server must still check issuer, audience, status, lifetime, permissions, and the token's profile.

### 7.1. Do not apply URL decoding to Authorization

If a client sends:

```http
Authorization: Bearer abc%2Edef
```

`%2E` is literal text in the header value—**it does not represent a dot `.`** as in URL percent-encoding. Validate syntax per the Bearer header rules; do not decode `%2E` into `.` to salvage a token.

Similarly:

- Do not turn `+` into a space when parsing Bearer headers.
- Do not strip trailing `=` if it is part of a valid token issued by the issuer.
- Never lowercase tokens or arbitrarily `trim()` **inside** the credential.
- Never concatenate tokens across duplicate headers/fields outside protocol-permitted logic.
- Bound input length and reject newlines/control characters to prevent parsing errors, log injection, or header injection.

The HTTP authentication scheme `Bearer` is parsed per HTTP rules; **the token string itself** must stay intact, is typically case-sensitive, and carries no natural-language meaning.

### 7.2. Charset in Content-Type does not "re-encode" Authorization

Header:

```http
Content-Type: application/json; charset=utf-8
Authorization: Bearer <access_token>
```

`charset=utf-8` describes how **the body content** is encoded when the media type uses that parameter; it never instructs the resource server to re-decode the Bearer credential through UTF-8, Latin-1, or any arbitrary charset.

Do not send raw Unicode characters inside a Bearer token value unless explicitly defined and allowed by a profile. In practice, compact JWTs and most opaque tokens use **protocol-safe ASCII**.

## 8. Percent-encoding and form encoding in OAuth 2.0

URL **percent-encoding** represents a byte as `%HH`, where `HH` are two hex digits. When placing Unicode text into URLs or forms, applications typically encode text as **UTF-8 bytes** first, then percent-encode bytes not allowed verbatim in that component.

Example:

```text
Text:             é
UTF-8 bytes:      C3 A9
Percent-encoded:  %C3%A9
```

### 8.1. `application/x-www-form-urlencoded` forms have special rules

OAuth token endpoints typically receive:

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<form_encoded_refresh_token>
```

Under form encoding:

- Spaces are encoded as `+`.
- A **literal plus** inside data must be encoded as `%2B`.
- `&` separates parameter pairs, so data containing `&` must encode as `%26`.
- `=` separates names and values, so `=` inside data must be properly encoded.
- Always use a **form parameter** encoder rather than manual string concatenation.

Example:

```text
Original state value:  a+b&c
Form-encoded value:    a%2Bb%26c
Body:                  state=a%2Bb%26c
Decoded exactly once:  a+b&c
```

Or:

```text
Space-delimited scope: orders:read reports:export
Form-encoded:          orders%3Aread+reports%3Aexport
```

If a token contains `+` and a client sends raw `refresh_token=a+b`, the form decoder reads it as `a b`. This **corrupts the credential value**, not merely its display.

### 8.2. Authorization code, state, and redirect URI

In OAuth 2.0/OIDC, values like `code`, `state`, `nonce`, `redirect_uri`, and `scope` traverse different locations depending on the flow. Distinguish carefully:

- **Authorization request/redirect URL:** encode per the specific URL/query component and profile.
- **Token request body:** form-encode per `application/x-www-form-urlencoded` when required by protocol.
- **JSON token response:** parse JSON; never form-decode a token value after the JSON parser already returned the string.
- **Authorization header to API:** present the token per `Authorization` syntax, without percent-encoding it like a query parameter.

Never percent-decode values twice; never run `decodeURIComponent` over the whole query string before splitting `&`/`=`, which turns encoded data characters into parameter delimiters.

### 8.3. Do not confuse Java URLEncoder with general URL encoding

In Java:

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String scope = "orders:read reports:export";
String encoded = URLEncoder.encode(scope, StandardCharsets.UTF_8);
// "orders%3Aread+reports%3Aexport"
```

`URLEncoder` implements **HTML form encoding** per `application/x-www-form-urlencoded`. It is **not** a general encoder for whole URLs, path segments, or URI templates. For URIs, use a builder that encodes **each component properly** to avoid wrongly encoding `/`, `?`, `#`, or double-decoding.

The snippet uses modern Java APIs supporting a `Charset` overload; older runtimes offer a charset-name overload with checked exception handling. Never hand-roll percent-encoders via naive string replacements.

## 9. Tokens in JSON responses and cookies

### 9.1. Authorization server JSON response

A token issuance response may look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque_or_jwt_access_token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

The access token string resides inside a **JSON string**. The JSON parser already unescapes JSON escapes. After parsing, keep **the exact string value**; do not base64-decode it to "normalize" it, and do not URL-decode it unless specified by protocol.

**Modern JSON interchange uses UTF-8** per RFC 8259. Generators should omit BOMs and avoid ad-hoc encodings that cause clients to read replacement characters. Related media types and protocols carry specific rules; prefer standards-compliant JSON/OAuth libraries.

`token_type` describes how the access token is used (e.g., `Bearer` or `DPoP`). It **does not** indicate whether the access token is a JWT or opaque, or which decoder to apply to extract claims.

### 9.2. Cookies and session tokens

Browsers can carry a session ID in a cookie, particularly when the backend retains OAuth tokens server-side:

```http
Set-Cookie: session=<url_safe_session_id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Cookies have strict rules on allowed characters and delimiters—for example, `;` separates cookie attributes. Consequently, session values should normally be high-entropy URL-safe/cookie-safe ASCII strings.

Never assume:

- Cookies inherently defend against CSRF.
- `HttpOnly` encrypts secrets: it only prevents JavaScript from reading the cookie via standard browser APIs.
- Arbitrary raw Unicode or JSON strings work safely as cookie values without proper encoding rules.
- Deleting a cookie client-side revokes all copied tokens or server sessions.

Session cookies still require appropriate `Secure`, `HttpOnly`, `SameSite` flags, CSRF defenses, TTLs, rotation, and session revocation tailored to the application model.

### 9.3. Avoid access tokens in URLs

RFC 6750 mentions Bearer transmission methods beyond the Authorization header, yet placing access tokens in query parameters is **high-risk and discouraged**.

URLs get recorded in many places: reverse proxies, access logs, browser history, monitoring services, screenshots, or analytics systems. **Percent-encoding never makes a token-bearing URL confidential.** Prefer the `Authorization` header per API contract over HTTPS/TLS.

## 10. Unicode normalization, exact comparison, and untrusted input

### 10.1. Visually identical strings can differ in bytes

Unicode can represent the same visual glyph using different code point sequences. For example, `é` can be:

```text
Precomposed form:       U+00E9               -> UTF-8 C3 A9
Decomposed form:        U+0065 U+0301        -> UTF-8 65 CC 81
Rendered to reader:     é (may look identical)
```

For **opaque token values**, two byte-different strings must be treated as **different** unless the issuer protocol specifies otherwise. Never call NFC/NFD Unicode normalization before matching them.

For security claims:

- `iss` and `aud` must match per trusted JWT/profile rules, typically **exact, case-sensitive string comparison**.
- `scope` is a set of scope tokens whose semantics are agreed by authorization server and resource server; never use locale-specific lowercasing or "accent stripping" to grant permissions.
- `sub` is an identifier scoped to the issuer; never infer usernames or emails from string appearance.
- Display names may require normalization for UI/search; that is **completely separate** from token verification.

### 10.2. Never silently repair malformed input

Risky handling patterns:

| Mistake | Consequence |
| --- | --- |
| Calling `trim()` blindly on credentials | Can strip real value bytes/characters or mask syntax errors |
| Lowercasing entire tokens | Alters signatures and secret values |
| Turning `+` into space outside form decoding | Corrupts tokens containing plus signs |
| Percent-decoding the `Authorization` header | Mutates strings under rules meant only for URLs/forms |
| Loose Base64 decoding that skips invalid chars | Accepts multiple invalid representations of a single value |
| Parsing JWT and re-serializing before verify | Alters signing input and introduces parser differentials |
| Applying Unicode normalization to compare audience/scope | Breaks identifier matching and authorization constraints |
| Allowing duplicate JSON keys with inconsistent resolution | Different layers interpret `aud`, `alg`, or claims differently |

Use strict parsers and token verification libraries with **clear policies on syntax, length, duplicate keys, encoding, and algorithm allowlists**. Never try to "heal" malformed tokens via arbitrary string fixes.

### 10.3. When to use constant-time comparison?

For secrets or MACs compared directly by the server, consider **constant-time comparison** by design to reduce timing leaks. However, JWT verification libraries handle signature checks internally; you cannot replace cryptographic verification with `String.equals` on strings.

For high-entropy opaque tokens, many systems **look up token handles/hashes** in a controlled store rather than comparing values sequentially. Concrete designs must account for token type, entropy, revocation capability, brute-force resistance, and log sensitivity.

## 11. Connection to PKCE, DPoP, and other tokens

### 11.1. PKCE code verifier and challenge

OAuth 2.0 PKCE uses a structured `code_verifier`, and under method `S256`:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
```

The Base64url output is **unpadded** per RFC 7636. Do not hash a **Base64url-decoded** verifier, and do not use standard Base64 leaving `=` at the end of the challenge.

Note: **UTF-8 and ASCII coincide on valid ASCII characters**, yet the PKCE formula explicitly specifies `ASCII(code_verifier)`; `code_verifier` uses a restricted character alphabet per spec. Do not feed arbitrary Unicode characters hoping both sides normalize identically.

### 11.2. DPoP proof

DPoP (RFC 9449) uses a JWT proof signed with the client's private key. Values like `ath` (access token hash) and `jkt` (JWK thumbprint) follow specific Base64url rules per profile. For instance, `ath` at the resource server is the unpadded Base64url of SHA-256 over **the exact presented access token string** per DPoP rules.

If client and server apply out-of-protocol percent-decoding or alter the token before hashing `ath`, proof verification fails. Sender-constrained tokens also require verifying key binding, `htm`, `htu`, timestamps, nonces, and anti-replay.

### 11.3. Refresh tokens and session tokens

Refresh tokens can be opaque and must be guarded as high-sensitivity credentials regardless of whether they contain `.` or `=`. When sending a refresh token in `application/x-www-form-urlencoded`, **form-encode the parameter exactly once**. Never send a refresh token as a Bearer token to business APIs.

Session tokens in cookies likewise require characters safe for their transport location, though encoding choices **do not determine** CSRF defenses, TTLs, or session revocation.

## 12. End-to-end scenario: why is a "correct" token rejected?

Suppose an AS issues an opaque refresh token containing a plus sign (illustrative only):

```text
refresh_token = "ab+C/De=="
```

This is strictly an illustrative string, **not a sufficiently strong random token**. The client sends:

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=ab+C/De==
```

The form decoder converts `+` into a space. The AS receives `"ab C/De=="`, finds no matching credential, and returns `invalid_grant`.

The right fix is letting a form-encoding library encode parameter values:

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=ab%2BC%2FDe%3D%3D
```

After **form-decoding exactly once**, the AS recovers `"ab+C/De=="`. **The AS must still verify** that the token is active, bound to the right client, unexpired/unrevoked, and compliant with refresh rotation policy. Proper encoding merely preserves the credential; it grants no extra permissions.

Another scenario: the Orders API receives a JWT access token with valid `iss` and `aud`, yet a client **Base64url-decoded and re-serialized/re-encoded the payload** without being the issuer. The API must reject it when the signature fails, even though the JSON claims "look identical".

## 13. Encoding and charset test matrix

Use **test tokens** with explicit test issuers, audiences, and lifetimes. Never embed production tokens in test reports.

| Test case | Expected result | Property being tested |
| --- | --- | --- |
| Valid compact JWT in `Authorization: Bearer` | Passes syntax stage; proceeds to verify token/claims | Preserves token string intact |
| Lowercasing JWT before sending | **Reject** if token was mutated | Tokens are exact character sequences |
| Replacing `-` with `+` in a JWT segment | **Reject** per JOSE profile | Do not mix Base64url alphabet |
| Arbitrarily appending `=` padding to compact JWT | **Reject** when violating syntax/signature profile | Do not alter JOSE representation |
| Opaque token with `+` form-encoded as `%2B` | AS recovers exact original token | Distinguishes plus sign from space |
| Opaque token with `+` sent raw in a form | Credential mutated/mismatched; reject | Form decoder converts `+` to space |
| `Authorization: Bearer ab%2Ecd` | Never becomes `ab.cd` | Header is not a URL |
| Token containing control/newline characters | **Reject** | Prevent header/log injection |
| JWS payload re-serialized as JSON before verify | Reject mismatched signature | Verify original signing input bytes |
| Validly signed JWT with wrong `aud` | **Reject** | Correct encoding does not grant access |
| Validly signed and audience-matched JWT lacking scope | **Reject action** | Authorization is independent of format |
| Opaque token that "looks like a JWT" | Never infer token type from dots alone | Token type comes from issuer profile |
| DPoP proof whose `ath` was hashed over an altered token | **Reject** | Proof must bind to the exact presented token |
| Claim containing precomposed vs. decomposed Unicode | Apply profile's exact matching rules | Never auto-normalize sensitive identifiers |
| Passing access token in query string "for easy debugging" | Prohibit this pattern on protected APIs | Prevent token leaks into URLs and logs |

A strong test suite also covers **response headers, log masking, token length caps, malformed JSON/JWT errors, nested percent-encoding, casing variations, and visually confusable Unicode characters**. The goal is consistency across authorization server, client, API gateway, and backend.

## 14. Design checklist

1. **Identify token format:** Is it JWT JWS/JWE or opaque? Which component actually understands and verifies it?
2. **Byte representation:** If text, which charset does the protocol mandate? If binary bytes, is Base64url or another standard encoding required?
3. **Preserve verbatim:** Between token response and API request, does any step decode, trim, lowercase, normalize, or double-encode?
4. **Match transport location:** Are Bearer headers, JSON bodies, URL queries, forms, and cookies handled by their respective proper encoders?
5. **JWT:** Is the signature verified over the **original segments** per profile before trusting claims?
6. **Audience/scope:** Is encoding validity separated from checking issuer, audience, expiration, permissions, and revocation state?
7. **Storage:** Can the token land in URLs, consoles, access logs, analytics, crash reports, or clipboards?
8. **PoP:** For DPoP/mTLS, do hashes and thumbprints use exact RFC-defined bytes/strings and check key binding?
9. **Unicode:** Are claims/identifiers matched per contract rather than normalized based on visual appearance?
10. **Testing:** Are failure cases covered for `+`, `=`, `%`, UTF-8, padding, malformed tokens, and response/log auditing?

**Takeaway:** Token encoding solves **how bytes are transformed and transported**, whereas token security solves **who may issue, present, and accept a token**. Base64url, UTF-8, and percent-encoding are only representation rules; they grant neither confidentiality nor authenticity. True security requires both **preserving exact protocol bytes/strings** and **verifying tokens, claims, audience, scope, permissions, lifecycle, and anti-leak/replay defenses**.

## Reference standards for further study

- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** Base64/Base64url, alphabets, and padding.
- **RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format:** JSON and UTF-8 interoperability.
- **RFC 7515 — JSON Web Signature (JWS):** signing input, Base64url, and JWS Compact Serialization.
- **RFC 7516 — JSON Web Encryption (JWE):** five compact components and JWE encryption.
- **RFC 7519 — JSON Web Token (JWT):** JWT Claims Set, `iss`, `aud`, and token structure.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer` and `b64token` syntax.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token endpoint requests/responses and form encoding.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** `code_verifier`, `code_challenge`, S256.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP proof JWT and `ath`.
- **RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax:** percent-encoding and URI components.
