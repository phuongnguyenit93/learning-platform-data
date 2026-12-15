# Token Size When Encrypted

**Token size when encrypted** is the engineering problem of estimating and controlling the **length of a security token after packaging/encryption**, especially **JSON Web Encryption (JWE)** used to keep JWT claims or payloads confidential. A token of a few hundred bytes of JSON can expand into a string of thousands of characters due to **Base64url, JOSE headers, encrypted content keys, IVs/nonces, authentication tags, nested signatures, and key-selection metadata**.

This lesson belongs to the **Token encryption** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, connecting trust models and token lifecycles, JWT/opaque tokens, access/refresh/ID tokens, OAuth 2.0/OIDC authentication and authorization, claims, scope, audience, storage, revocation, and preventing token theft/replay.

**Principle:** encryption **is not a way to shrink token size**. JWE protects plaintext confidentiality and ciphertext integrity under suitable algorithms/keys; serialized tokens are usually **larger**, and still expose metadata and length. Optimization starts with **minimizing claims and choosing the right token/transport architecture**, not truncating IVs, tags, or signatures.

## 1. What Quantity Is "Token Size"?

| Measurement | Example | Key Point |
|---|---|---|
| **Plaintext bytes** | UTF-8 JSON claims: 1,024 bytes | Actual input to content encryption |
| **JWE Compact characters** | Token string 1,447 characters long | Base64url, header, IV, tag, dots |
| **HTTP header bytes** | `Authorization: Bearer <JWE>` | Adds header name, Bearer scheme, and HTTP framing |
| **Cookie bytes** | `__Host-session=<JWE>; ...` | Adds cookie name, attributes, and other cookies |
| **JSON response bytes** | `{"access_token":"..."}` | Adds field names, quotes, metadata, escaping |
| **URI bytes** | URL with token in query | Can grow via encoding; **never put bearer tokens in URLs** |
| **Wire bytes** | HTTP/2 HPACK, HTTP/3 QPACK, TLS | Does not remove logical header/RS parsing limits |

Java's `String.length()` measures **UTF-16 code units**, not UTF-8 bytes. JavaScript `text.length` also counts code units, whereas `new TextEncoder().encode(text).length` measures bytes. Because JWE Compact contains only ASCII Base64url characters and `.`, **one JWE Compact character equals one byte when encoded as UTF-8**, unlike JSON claims containing Unicode.

**Budget across token length, serialized HTTP fields, and each hop's limits**, not just the character count of the JSON input.

## 2. Encoding, Signing, and Encryption Differ

| Mechanism | Keeps Claims Secret? | What Does It Add to Size? | Purpose |
|---|---|---|---|
| **Base64url** | **No** | ~33% growth for large data | Represents bytes using URL-safe characters |
| **Signed JWS/JWT** | **No** | Header, signature, and 2 dots | Integrity, signer origin verification per trust model |
| **Encrypted JWE/JWT** | **Yes** from parties lacking key | Header, encrypted CEK, IV, tag, 4 dots | Confidentiality, ciphertext integrity |
| **Nested JWS → JWE** | **Yes** at outer layer | Overhead of **both JWS and JWE** | Hides claims and verifies issuer signature |
| **Opaque reference token** | No claims embedded directly | Usually short, per AS design | RS looks up state/claims by reference |

**A JWT is not encrypted by default.** Signed JWT/JWS Compact has **three segments** `header.payload.signature` and decodable claims. **JWE Compact has five segments**. Having the right segment count confirms only preliminary syntax, **not token validity**.

## 3. Five Components of JWE Compact

[RFC 7516](https://www.rfc-editor.org/rfc/rfc7516) defines the string:

~~~text
BASE64URL(UTF8(protected_header))
.
BASE64URL(encrypted_key)
.
BASE64URL(initialization_vector)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication_tag)
~~~

| Segment | Content Before Base64url | What Determines Its Length |
|---|---|---|
| **1 — Protected header** | `alg`, `enc`, `kid`, `epk`, `cty`... | UTF-8 serialized header JSON |
| **2 — Encrypted key** | Encrypted/wrapped Content Encryption Key (CEK) | Can be empty (`dir` or direct `ECDH-ES`) or large (RSA) |
| **3 — IV/nonce** | Content-encryption initialization vector | A256GCM typically 12 bytes |
| **4 — Ciphertext** | Encrypted plaintext (or compressed bytes if `zip`) | Uncompressed GCM: same byte length as plaintext |
| **5 — Authentication tag** | AEAD/MAC tag | A256GCM typically 16 bytes |

~~~mermaid
flowchart LR
    P["Claims JSON or inner JWS"] --> UTF["UTF-8 bytes"]
    UTF --> ENC["Encrypt with Content Encryption Key"]
    IV["IV / nonce"] --> ENC
    ENC --> CT["Ciphertext"]
    ENC --> TAG["Authentication tag"]
    HEAD["Protected JOSE header"] --> OUT["5 Base64url segments + 4 dots"]
    KEY["Encrypted CEK or empty"] --> OUT
    IV --> OUT
    CT --> OUT
    TAG --> OUT
~~~

**An empty segment #2 is valid** for `alg=dir` and direct `ECDH-ES`. For instance, `HEADER..IV.CIPHERTEXT.TAG` has **two consecutive dots**. Never omit that segment entirely, as JWE Compact always has **five positions**.

**Note:** JWE **JSON Serialization** uses a different structure and can carry multiple recipients. The five-part formula applies only to **Compact Serialization**.

## 4. How Unpadded Base64url Expands Size

For `n` bytes, unpadded Base64url per JOSE produces `B(n)` characters:

\[
B(n)=4\left\lfloor\frac{n}{3}\right\rfloor+
\begin{cases}
0,& n\bmod 3=0\\
2,& n\bmod 3=1\\
3,& n\bmod 3=2
\end{cases}
\]

This equals `ceil(4*n/3)` for non-negative integers `n`; **never use `4*ceil(n/3)`** (that counts padded Base64 characters).

| `n` bytes | `B(n)` chars | Application |
|---:|---:|---|
| 0 | 0 | Empty encrypted key segment |
| 1 | 2 | Drops `==` |
| 2 | 3 | Drops `=` |
| 3 | 4 | Full Base64 group |
| 12 | 16 | AES-GCM IV |
| 16 | 22 | AES-GCM Tag |
| 32 | 43 | Thumbprint / 32-byte value |
| 40 | 54 | AES-KW wrap of 32-byte CEK |
| 64 | 86 | Raw JOSE ECDSA P-256 signature |
| 256 | 342 | RSA-2048 encrypted CEK/signature |
| 1,024 | 1,366 | Large payload |

**Do not sum raw bytes of all five segments and Base64url once.** JWE encodes **each segment independently**; rounding differences make a single combined calculation inaccurate, especially for small payloads.

## 5. Total JWE Compact Length Formula

Let:

- `H` = protected header **UTF-8 bytes after JSON serialization**.
- `K` = encrypted CEK bytes, **0** for direct key management.
- `V` = IV bytes.
- `C` = ciphertext bytes.
- `T` = authentication-tag bytes.

Then:

\[
\boxed{L_{\mathrm{JWE}}=B(H)+B(K)+B(V)+B(C)+B(T)+4}
\]

`+4` accounts for the **four dots**. `H` and `K` must reflect the **actual algorithm, key size, and real header**. A JOSE library may add `kid`/`cty`/`epk`/`zip`, changing `H` even when claims stay constant.

For **uncompressed A256GCM**, the common JOSE profile uses **12-byte IV, 16-byte tag, and ciphertext length equal to plaintext bytes P**:

\[
L_{\mathrm{GCM}}=B(H)+B(K)+16+B(P)+22+4
\]

The constants `16`/`22` here are **Base64url character counts**, not raw IV/tag bytes. With `zip` or block ciphers using padding, **`C` no longer equals `P`**.

## 6. Exact Calculation: alg=dir, enc=A256GCM

Suppose a JWE uses direct key management `alg=dir` and A256GCM. The serializer produces a **compact whitespace-free** protected header:

~~~text
{"alg":"dir","enc":"A256GCM"}
~~~

This header is **29 UTF-8 bytes → 39 Base64url characters**. For `dir`, the encrypted-key segment is empty, so `K=0`. 12-byte IV → 16 chars; 16-byte tag → 22 chars.

For `P` plaintext bytes:

\[
L_{\mathrm{dir}}=39+0+16+B(P)+22+4
=\boxed{81+B(P)}
\]

**Example P = 1,024 bytes:**

| Component | Bytes Before Encoding | Characters After Base64url |
|---|---:|---:|
| Protected header | 29 | 39 |
| Encrypted CEK (`dir`) | 0 | 0 |
| IV | 12 | 16 |
| Ciphertext | 1,024 | 1,366 |
| Tag | 16 | 22 |
| Dots | — | 4 |
| **Total** | — | **1,447** |

This is the **exact result for these specific headers and parameters**, not the length of every A256GCM token.

**Security caveat:** `dir` requires a properly sized direct key (e.g., 256-bit for A256GCM) managed securely. IVs/nonces **must never be reused under the same key** in AES-GCM. Shaving a few hundred characters by sharing a key broadly can degrade the trust model between AS and Resource Servers.

## 7. Exact Calculation: RSA-OAEP-256 + A256GCM, RSA 2048-bit

JWE can encrypt a CEK for a recipient with an **RSA public key**, while AES-GCM encrypts the payload. `RSA-OAEP-256` **does not directly encrypt the entire token JSON**; it encrypts the CEK.

Assumed compact header:

~~~text
{"alg":"RSA-OAEP-256","enc":"A256GCM"}
~~~

Header **38 bytes → 51 Base64url chars**. With a **2048-bit** RSA modulus, the encrypted CEK is a **256-byte** RSA ciphertext → **342 chars**.

\[
L_{\mathrm{RSA2048}}=51+342+16+B(P)+22+4
=\boxed{435+B(P)}
\]

With plaintext `P=1,024` bytes, `B(P)=1,366`, so the total is **435 + 1,366 = 1,801 characters**.

| Segment | Characters |
|---|---:|
| Header | 51 |
| RSA-2048 encrypted CEK | 342 |
| IV | 16 |
| Ciphertext | 1,366 |
| Tag | 22 |
| 4 dots | 4 |
| **Total** | **1,801** |

RSA adds **354 characters** over the `dir` example, yet the two approaches **differ in key distribution and recipient privilege boundaries**. Do not choose `dir` solely for size when each RS needs its own decryption key.

## 8. Size Table for Uncompressed Payloads

Assuming the **exact two example headers** from Sections 6–7, A256GCM 12B IV/16B tag, RSA 2048-bit, no `kid`/`cty`/`zip`/nested JWS, and `P` UTF-8 bytes:

| Plaintext `P` (bytes) | `B(P)` | JWE `dir` (chars) | JWE RSA-2048 (chars) |
|---:|---:|---:|---:|
| 32 | 43 | 124 | 478 |
| 256 | 342 | 423 | 777 |
| 512 | 683 | 764 | 1,118 |
| 1,024 | 1,366 | 1,447 | 1,801 |
| 2,048 | 2,731 | 2,812 | 3,166 |
| 3,072 | 4,096 | 4,177 | 4,531 |
| 4,096 | 5,462 | 5,543 | 5,897 |

**For large payloads**, Base64url ciphertext dominates, approaching a 4/3 growth factor. **For small payloads**, header/encrypted key/IV/tag form a substantial share of overhead. The table does **not** prove which sizes will fit cookies/headers in every system.

## 9. Key-Management Algorithms and Encrypted CEK Overhead

| `alg` / Assumptions | Encrypted Key Segment | Other Costs to Account For |
|---|---|---|
| **`dir`** | Empty | Key sharing and IV uniqueness require review |
| **`RSA-OAEP-256`, RSA-2048** | 256B → 342 chars | `kid` and other headers |
| **`RSA-OAEP-256`, RSA-3072** | 384B → 512 chars | Larger, separate public/private-key policy |
| **`A256KW` + A256GCM** | Wraps 32B CEK → **40B = 54 chars** | Protecting the Key Encryption Key (KEK) |
| **`ECDH-ES` direct** | Empty | Public `epk` in header, optionally `apu`/`apv` |
| **`ECDH-ES+A256KW`** | 40B → 54 chars | `epk` header **and** wrapped key |
| **`A256GCMKW`** | Wrapped CEK plus key-wrap IV/tag | Key-wrap IV/tag typically live **inside the header** |
| **`PBES2-HS256+A128KW`** | Wrapped CEK and PBES2 parameters | `p2s`/`p2c` increase size; password/KDF policy |

**40-byte AES-KW** assumes a 32-byte CEK for `A256GCM`; other content-encryption algorithms use different CEK lengths. **Direct ECDH-ES** leaves `encrypted_key` empty, yet its protected header carries `epk`, so it is not automatically shorter than every RSA setup. Always measure the **entire serialized header**.

## 10. CBC-HMAC Does Not Use Ciphertext = Plaintext

JOSE supports content-encryption algorithms like `A128CBC-HS256` and `A256CBC-HS512`. With AES-CBC + PKCS#7 padding and a 16-byte block size:

\[
C_{\mathrm{CBC}}=16\left(\left\lfloor\frac{P}{16}\right\rfloor+1\right)
\]

**Even when P is a multiple of 16, one full padding block is added.**

| `enc` | IV | Authentication Tag | Ciphertext |
|---|---|---|---|
| **`A256GCM`** | 12B → 16 chars | 16B → 22 chars | `P` bytes if uncompressed |
| **`A128CBC-HS256`** | 16B → 22 chars | 16B → 22 chars | `16*(floor(P/16)+1)` bytes |
| **`A256CBC-HS512`** | 16B → 22 chars | 32B → 43 chars | `16*(floor(P/16)+1)` bytes |

For example, compact header `{"alg":"dir","enc":"A128CBC-HS256"}` is **35B → 47 chars**. With **1,024B** plaintext, CBC ciphertext is **1,040B → 1,387 chars**. Total:

\[
47+0+22+1387+22+4=\boxed{1482}
\]

Compared to **1,447** for `dir+A256GCM` on the same plaintext, CBC-HMAC adds **35 chars** in this example. **Never pick algorithms to save a few dozen characters**; rely on crypto policy and standard libraries rather than hand-assembling AES-CBC/HMAC, which risks padding-oracle and validation bugs.

## 11. Unicode, JSON Escaping, and Claims Make Byte Length Hard to Predict

Example claims containing Vietnamese text:

~~~json
{
  "sub": "u42",
  "aud": "orders-api",
  "name": "Nguyễn Ánh",
  "scope": "orders:read"
}
~~~

- ASCII typically takes **1 byte/char**; many accented Unicode characters take 2–3 UTF-8 bytes; emojis typically take 4 bytes.
- Serializers may emit raw Unicode or escape portions as `\uXXXX`; byte counts differ.
- Pretty-printed JSON adds whitespace/indentation; compact JSON is shorter.
- JSON field names/ordering, arrays, UUIDs, and resource/permission lists grow payload size.
- Java's `String.length()` counts UTF-16 code units, so never use it directly to infer JWE ciphertext length.

**Measure `json.getBytes(UTF_8).length` after real serialization**, not display character length. Never abbreviate **standard claim names** like `iss`, `aud`, `exp` if doing so violates JWT/OAuth/OIDC profiles.

## 12. Nested JWS→JWE: Adding Overhead from Both Layers

When both **claim confidentiality** and **issuer signature proof** are needed, you can sign the JWT into a JWS Compact and then encrypt **that entire JWS string** into a JWE:

~~~mermaid
flowchart LR
    CLAIMS["Claims JSON P bytes"] --> SIGN["JWS Compact: header.payload.signature"]
    SIGN --> ENC["JWE: encrypt entire JWS Compact"]
    ENC --> RS["Recipient decrypts"]
    RS --> VERIFY["Verify JWS signature then validate claims"]
~~~

JWS Compact has **three segments**, meaning:

\[
L_{\mathrm{JWS}}=B(JH)+B(P)+B(S)+2
\]

`JH` = JWS protected-header bytes, `P` = claims bytes, `S` = signature bytes. With RS256/RSA-2048 JWS, signature is 256B → 342 chars. Suppose compact header is:

~~~text
{"alg":"RS256","typ":"at+jwt"}
~~~

Header is **30B → 40 chars**. If claims `P=1,024B`:

\[
L_{\mathrm{JWS}}=40+1366+342+2=\boxed{1750}
\]

Outer JWE `dir+A256GCM` with compact header:

~~~text
{"alg":"dir","enc":"A256GCM","cty":"JWT"}
~~~

Header is **41B → 55 chars**, ciphertext plaintext is the **1,750-ASCII-byte JWS Compact → 2,334 Base64url chars**:

\[
L_{\mathrm{nested,dir}}=55+0+16+2334+22+4=\boxed{2431}
\]

Outer `RSA-OAEP-256+A256GCM` with header:

~~~text
{"alg":"RSA-OAEP-256","enc":"A256GCM","cty":"JWT","kid":"as-k-2026"}
~~~

Header is **68B → 91 chars**, encrypted CEK 342 chars, yielding:

\[
L_{\mathrm{nested,RSA}}=91+342+16+2334+22+4=\boxed{2809}
\]

| Representation of Same 1,024B Original Claims | Illustrative Size |
|---|---:|
| Raw claims JSON | 1,024 bytes |
| JWE `dir+A256GCM` (non-nested) | 1,447 chars |
| JWE RSA-OAEP-256/RSA-2048 (non-nested) | 1,801 chars |
| JWS RS256/RSA-2048 | 1,750 chars |
| **Nested JWS→JWE dir** | **2,431 chars** |
| **Nested JWS→JWE RSA-2048** | **2,809 chars** |

**Warning:** these numbers assume the **exact illustrative compact headers**, signature sizes, and no compression. With `kid`, `epk`, different key sizes, or different JSON escaping, recalculate.

**Not every JWE must nest a JWS.** Yet with RSA public-key JWE, **anyone holding the recipient public key can encrypt a JWE for that recipient**, so decrypt/tag success **does not prove AS is the issuer**. An inner signed JWS or well-designed trust mechanism protects issuer authenticity when needed.

## 13. Header Metadata Can Bloat JWE Size

A basic header `{"alg":"dir","enc":"A256GCM"}` is **29B**, yet production may add:

~~~json
{
  "alg": "dir",
  "enc": "A256GCM",
  "kid": "key-rotation-2026-11",
  "cty": "JWT",
  "typ": "JWT"
}
~~~

Fields impacting `H`:

- `kid` selects the key, is **not a secret**, and can grow long if key names or certificate paths are verbose.
- `cty` describes content, usually `JWT` in nested JWS→JWE.
- `typ` distinguishes token/object types at the right layer; never replaces token-purpose validation.
- `epk` (ECDH-ES) embeds an ephemeral public-key JWK (`kty`, `crv`, `x`, `y`), adding hundreds of characters.
- `apu`/`apv`, `p2s`/`p2c`, key-wrap `iv`/`tag`, and certificate references `x5c` all add size.
- `zip` adds compression metadata and alters ciphertext length after compression.

**Protected JWE headers are only Base64url-encoded, not encrypted.** Anyone seeing the JWE can read `alg`, `enc`, `kid`, and protected-header metadata. Never place emails, PII, access/refresh tokens, or other credentials in headers arbitrarily.

## 14. Compression `zip=DEF`: Sometimes Shrinks Size, Yet Raises Side-Channel Risk

JWE supports an optional `zip` protected header parameter; the standard value commonly seen is **`DEF`**. Compression occurs **before content encryption**, so:

~~~text
JSON claims or nested JWS
    |
    +-- (Optional) DEFLATE -> compressed bytes P'
    |
    +-- Content encryption -> ciphertext C=P' for GCM
    |
    +-- Base64url each segment -> JWE Compact
~~~

When payload compresses from `P` down to `P'` bytes:

\[
L_{\mathrm{zip+GCM}}=B(H_{\mathrm{zip}})+B(K)+16+B(P')+22+4
\]

**You cannot derive `P'` from `P` via a fixed ratio.** Repetitive JSON may compress heavily; ciphertext-like data, random values, or tiny plaintexts may **not shrink or may even grow**. Adding `zip` to the header also increases `H`.

### Compression Length Oracle Risk

An attacker may control part of plaintext compressed **alongside secrets** (tokens, session secrets, or PII), trigger many ciphertexts, and observe **length variations**. Even without reading ciphertext, length patterns can leak data via a compression side channel.

**Never enable `zip=DEF` by default just to squeeze a token into a cookie/header.** Threat-model attacker-controlled input, secret co-compression, observation volume, URL/header transport, and mitigations. Encryption **does not hide ciphertext length from external observers**.

## 15. JWE JSON Serialization and Multiple Recipients

**JWE General JSON Serialization** can hold multiple recipients so distinct receivers unlock the same ciphertext via separate encrypted CEKs:

~~~json
{
  "protected": "<BASE64URL_PROTECTED_HEADER>",
  "iv": "<BASE64URL_IV>",
  "ciphertext": "<BASE64URL_CIPHERTEXT>",
  "tag": "<BASE64URL_TAG>",
  "recipients": [
    {
      "header": { "kid": "rs-a" },
      "encrypted_key": "<BASE64URL_CEK_FOR_A>"
    },
    {
      "header": { "kid": "rs-b" },
      "encrypted_key": "<BASE64URL_CEK_FOR_B>"
    }
  ]
}
~~~

This is an **illustrative JSON structure**; placeholders are not real decryptable tokens.

| Component | Sizing Consequence |
|---|---|
| `protected` | Base64url of shared protected header |
| `unprotected` or recipient `header` | Plain JSON bytes in envelope |
| `iv`, `ciphertext`, `tag` | Shared across recipients |
| `recipients[]` | Each recipient adds a JSON object/header/encrypted key |
| JSON wrapper/whitespace | Field names, quotes, commas, brackets |
| Outer API JSON response | Potentially another serialization/escaping layer |

**Never use the five-segment JWE Compact formula for JWE JSON.** Serialize the actual envelope to UTF-8, measure byte length, and test realistic recipient counts. Sharing one ciphertext does not make multi-recipient overhead zero.

## 16. HTTP Authorization Header and Gateway Limits

Access tokens are typically sent to Resource Servers via:

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer <JWE_COMPACT_TOKEN>
Accept: application/json
~~~

Long tokens inflate header size. Along the path, each hop may enforce **its own** limit:

- Single header value or header field.
- Total header count and total header bytes.
- HTTP/2/HTTP/3 **decompressed header list size**.
- Upstream reverse proxy, API gateway, CDN, WAF, load balancer.
- Servlet container/Java framework, gRPC gateway, service mesh.

**No single 8 KB / 16 KB / 32 KB threshold applies across all infrastructure.** Exceeding limits may return **431 Request Header Fields Too Large**, 400, sometimes 413, drop connections, or return gateway-specific errors. Not every component reports 431.

### Do HPACK/QPACK Make JWE "Smaller"?

HTTP/2 HPACK and HTTP/3 QPACK compress parts of wire representation, yet:

- Proxies still process **logical header values** and often enforce limits post-decompression.
- The `Authorization` header carries a secret value and should avoid indexing/caching that leaks it.
- RS must still parse/decrypt **the full token**.
- Logging, memory, crypto, and framework costs still apply.

**Do not choose oversized JWEs hoping HTTP/2 will magically fix it.** Measure header budgets across the **entire path**: client → CDN → gateway → app.

## 17. The 4 KB Cookie Limit: A Reference Heuristic, Not a Global Guarantee

Some applications store sessions/tokens in cookies:

~~~http
Set-Cookie: __Host-session=<ENCRYPTED_SESSION>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Many browsers enforce limits around **4 KB per cookie**, yet exact thresholds, measurement rules, cookie counts, and eviction policies vary. Beyond the token itself, cookies include:

- Cookie name + `=` sign.
- Cookie attributes and domain/path scope.
- Other cookies sent together in the `Cookie` header.
- Other HTTP headers and proxy/web server limits.
- `SameSite`/`Secure`/`HttpOnly` requirements.

**A 4,000-character token is not guaranteed to fit a 4 KB cookie.** And browser storage succeeding does not mean gateways accept the aggregate `Cookie` header when dozens of cookies travel together.

For instance, uncompressed `dir+A256GCM` JWE with `P=3,072B` in the table above reaches **4,177 characters** **before cookie name/attributes**. That signals a need to change architecture or minimize claims.

### Usually Better Architecture

With **BFF/server-side sessions**, keep OAuth/JWE tokens in server-side storage and send only a **short opaque session identifier** in the cookie. Cookies should carry `Secure`, `HttpOnly`, and appropriate `SameSite`; cookie-authenticated apps still need CSRF protection. Never move refresh tokens into JavaScript-readable cookies simply because JWE hid the claims.

**Never split a JWE across multiple cookies** unless you have a secure protocol guaranteeing ordering, integrity, replay resistance, atomic reassembly, expiry, and cleanup. Cookie splitting typically complicates session management unnecessarily.

## 18. Long Tokens Are No Reason to Move Credentials to Query/Path/Fragment

Never turn an API into:

~~~text
GET /orders?access_token=<JWE_TOKEN>   # DO NOT DO THIS
~~~

Even if ciphertext is unreadable, **a JWE bearer token remains a copyable credential for replay** without sender binding. URLs leak into reverse proxy/CDN logs, browser history, analytics, caches, link sharing, or HTTP `Referer` (depending on policy), while fragments can be read by JavaScript/telemetry/history.

**Base64url being URL-safe means only that characters are syntactically safe in URLs**, not that placing credentials in URLs is secure.

Never move bearer tokens into HTTP GET queries or custom form bodies merely to bypass Authorization header limits. `RFC 6750` prefers bearer tokens in the Authorization header; alternative methods carry strict preconditions and extra transport/logging risks.

If header tokens grow too large: **minimize claims, use BFF/reference tokens, or revise the token profile**. Increase gateway limits only when threat model and product requirements genuinely warrant it, with safe headroom and rate limits.

## 19. Minimize Claims Before Encrypting

The most durable size reduction comes from dropping data **unneeded for security decisions at the recipient**.

| Claim/Data | Needed in Token? | How to Handle |
|---|---|---|
| `iss`, `aud`, `sub`, `exp`, `iat`, `jti` | Per JWT/token profile | Keep required fields; validate semantics |
| `scope` or `scp` | When AS/RS contract needs it | Include only granted scopes, not every permission |
| `tenant_id` | When RS needs tenant isolation | Use clear identifier, never serialize whole tenant object |
| Small set of roles/entitlements | Possibly, if profile fits | Avoid huge role/permission trees |
| Lists of thousands of object IDs | **Usually no** | RS checks object-level ACL via service/DB |
| Email/phone/address/PII | Restrict per data minimization | Fetch from profile server when truly needed |
| Avatar, UI preferences, locale, debug | Usually **not** for ATs | Serve via user profile endpoint |
| Full user object / serialized Java entity | **No** | PII leakage risk, bloated, and stale |
| Passwords / RTs / other secrets | **Absolutely not** | Never nest secret credentials in claims |

Never rename `exp` to `e` or `aud` to `a` to save a few bytes if it breaks standards. For APIs with highly dynamic permissions, consider **opaque reference tokens + introspection** or minimal JWTs with RS policy lookups.

### Large Claims Cause Operational Bugs Beyond Size

Tokens carrying large permission trees easily become **stale** when permissions change, slow down cryptographic operations, complicate revocation, and spread PII. **Scopes do not replace object-level authorization**: a user with `orders:read` still cannot read another tenant's orders.

## 20. Choosing Opaque, JWS, or JWE by Trust Model

| Criterion | Opaque Reference AT | JWS Access JWT | JWE Encrypted JWT |
|---|---|---|---|
| Claims visible inside token | Not directly embedded | Decodable | Requires decryption key |
| Size | Usually short, per AS | Header + payload + signature | 5 segments + crypto overhead |
| RS processing | Trusted introspection/lookup | Verify signature, issuer/aud/exp/scope | Decrypt, verify issuer/authenticity/claims; inner JWS if profiled |
| Revocation | AS state; cache introduces lag | Denylist/short TTL/AS state if needed | Same as JWT; encryption **does not auto-revoke** |
| Key management | AS/RS introspection credentials | Signing JWKS/public keys | Private decryption keys, key distribution, rotation |
| When suitable | Hide claims, centralized state lookup | Offline verification and trusted RSs | Must hide claims from holders/intermediaries |

**Encryption is not mandatory by default for access tokens.** In OAuth 2.0/OIDC, **signed JWT access tokens** suffice for many trust models when APIs may inspect claims; JWE is warranted only when recipient confidentiality is a real requirement. Opaque tokens shrink size and improve centralized revocation visibility while adding network/AS dependencies.

## 21. Successful Decryption Does Not Mean a Valid Issuer Issued the Token

JWE protects ciphertext integrity under the CEK, yet **who can craft a valid JWE** depends on key distribution:

- With **RSA public-key encryption**, **anyone holding the recipient public key** can encrypt data for that recipient. Decrypt/tag success **does not prove the Authorization Server issued the token**.
- With `alg=dir`, all parties holding **the same symmetric key** can craft ciphertexts; a key-holding recipient cannot distinguish senders solely from the GCM tag.
- An inner **JWS signed by the issuer** (sign-then-encrypt) lets the recipient verify origin after decrypting; otherwise the system must have a properly threat-modeled origin authentication mechanism.
- The recipient must still validate `iss`, `aud`, `exp`/`nbf`, token type/usage, scope, and object/tenant ACLs.

**Never hand-roll a JWT/JWE decryption parser** that Base64url-decodes and grants access. Maintained libraries must enforce `alg`/`enc` allowlists, key types, authenticated encryption/tags, nested JWS verification, and claims.

**Never trust remote key URLs from JOSE headers** like `jku`/`x5u` unless anchored in trusted metadata/key configuration, as they lead to SSRF or token forgery.

## 22. IV/Nonce Uniqueness, Tag Integrity, and Length Side Channels

**Never truncate IVs or authentication tags to make tokens shorter.**

### AES-GCM IV Uniqueness

- A256GCM in JOSE typically uses a 96-bit IV (12 bytes). **Never reuse an IV under the same CEK.**
- With `dir` and long-lived keys across nodes/regions, engineer proper nonce uniqueness; random 96-bit IVs carry collision budgets that matter at high issuance volumes.
- Never rely solely on timestamps or local counters that collide after crashes/restarts/backup restores.
- Never plug `jti` in as IV unless global cryptographic uniqueness and library/profile support are guaranteed.
- Even with fresh CEKs per JWE, use standard JOSE libraries and never treat tags/IVs as optional.

### Ciphertext Length Can Also Leak Information

Parties without the key can still observe **token length**, protected headers `alg`/`enc`/`kid`, issuance frequency, and request patterns. If payload length correlates with roles, account types, or secrets, length differences create a **length side channel**. With `zip`, the risk grows if an attacker controls part of plaintext compressed alongside secrets.

Reduce surface: stabilize payload shapes per policy, avoid co-compressing attacker input with secrets, rate-limit issuance, never log raw JWEs, and consider padding at an appropriate layer when required by the threat model. **Padding always increases size**; apply judiciously rather than universally.

## 23. Performance, Throughput, and Sizing Budgets

Oversized JWEs impact:

- **Network bandwidth** since tokens travel on every request.
- **Header parsing/buffers** at CDNs, gateways, servlet containers, and HTTP clients.
- **CPU** for AES-GCM encrypt/decrypt, RSA-OAEP/ECDH key management, and nested JWS signature verification.
- **Memory/GC** from string copies and buffers in Java or browsers.
- **Mobile/IoT** devices with constrained bandwidth, CPU/battery, and RAM.
- **Observability**: accidentally capturing Authorization/Cookie headers wastes storage and leaks bearer credentials.
- **Operational changes**: adding `kid`, claims, tenant fields, or increasing key sizes can push tokens past limits.

Define an **explicit budget** for token size and overall transport:

~~~text
JWE token target: <= 2000 ASCII chars (project-specific policy)
Authorization header value: "Bearer " + JWE
Other auth/trace/request headers: must measure in practice
Gateway/header-list limits: verified at every hop
Headroom: per SLO and config, no universal RFC threshold
~~~

This is an **illustrative budget**, not an RFC 7516 limit. If exceeded, prefer **trimming claims, switching to opaque/BFF, or revising token mechanics**; never drop signatures, truncate tags, or force unaudited compression.

## 24. Java 17: JWE Compact Size Estimator

The estimator calculates **theoretical character counts** from serialized header bytes, ciphertext length, and CEK/IV/tag. It **does not generate keys, encrypt, verify, or issue tokens**.

~~~java
import java.nio.charset.StandardCharsets;

public final class JweSizeEstimator {
    private JweSizeEstimator() {}

    private static final String DIR_GCM_HEADER =
            "{\"alg\":\"dir\",\"enc\":\"A256GCM\"}";
    private static final String RSA_GCM_HEADER =
            "{\"alg\":\"RSA-OAEP-256\",\"enc\":\"A256GCM\"}";
    private static final String NESTED_DIR_HEADER =
            "{\"alg\":\"dir\",\"enc\":\"A256GCM\",\"cty\":\"JWT\"}";
    private static final String JWS_RS256_HEADER =
            "{\"alg\":\"RS256\",\"typ\":\"at+jwt\"}";

    public static long base64urlLength(long byteCount) {
        if (byteCount < 0) {
            throw new IllegalArgumentException("Negative byte count");
        }
        long groups = Math.multiplyExact(byteCount / 3L, 4L);
        long tail = switch ((int) (byteCount % 3L)) {
            case 0 -> 0L;
            case 1 -> 2L;
            default -> 3L;
        };
        return Math.addExact(groups, tail);
    }

    public static long compactJwe(
            long headerBytes, long encryptedKeyBytes,
            long ivBytes, long ciphertextBytes, long tagBytes
    ) {
        long length = 4L; // Four separators
        for (long n : new long[] {
                headerBytes, encryptedKeyBytes,
                ivBytes, ciphertextBytes, tagBytes
        }) {
            length = Math.addExact(length, base64urlLength(n));
        }
        return length;
    }

    private static long utf8Bytes(String text) {
        return text.getBytes(StandardCharsets.UTF_8).length;
    }

    public static long dirGcm(String plaintext) {
        return compactJwe(
                utf8Bytes(DIR_GCM_HEADER), 0L,
                12L, utf8Bytes(plaintext), 16L
        );
    }

    public static long rsa2048Gcm(String plaintext) {
        return compactJwe(
                utf8Bytes(RSA_GCM_HEADER), 256L,
                12L, utf8Bytes(plaintext), 16L
        );
    }

    public static long nestedRs256DirGcm(long claimsJsonBytes) {
        long headerAndPayload = Math.addExact(
                base64urlLength(utf8Bytes(JWS_RS256_HEADER)),
                base64urlLength(claimsJsonBytes)
        );
        long innerJwsLength = Math.addExact(
                headerAndPayload,
                Math.addExact(base64urlLength(256L), 2L)
        );
        // JWS Compact contains ASCII characters only.
        return compactJwe(
                utf8Bytes(NESTED_DIR_HEADER), 0L,
                12L, innerJwsLength, 16L
        );
    }

    public static void main(String[] args) {
        // ASCII string: exactly 1024 UTF-8 bytes.
        String payload = "A".repeat(1024);

        System.out.println(dirGcm(payload));          // 1447
        System.out.println(rsa2048Gcm(payload));      // 1801
        System.out.println(nestedRs256DirGcm(1024L)); // 2431

        String unicode = "{\"name\":\"Nguyễn Ánh\"}";
        System.out.println("UTF-8 bytes: " + utf8Bytes(unicode));
        System.out.println("dir JWE chars: " + dirGcm(unicode));
    }
}
~~~

### What the Estimator Does Not Do

1. Headers assume **exact compact JSON strings** hardcoded at the top; real libraries may add `kid`/`cty`/metadata.
2. RSA encrypted-key size of 256B applies **only** to RSA-2048, not RSA-3072/ECDH/AES-KW.
3. A256GCM IV/tag and `C=P` assume **no compression** under the illustrative GCM profile.
4. Nested JWS assumes a **256B** RS256 RSA-2048 signature, known claims byte count, and 30B inner header.
5. `utf8Bytes` measures an input string; real apps must measure the **JSON serializer's output**, not display text.
6. `Math.addExact`/`Math.multiplyExact` guard estimator arithmetic overflow; real APIs must **enforce network payload/token length limits** before decryption.
7. Does not replace a JOSE library for key generation, encryption, tag verification, signature verification, or issuer/audience/expiry/scope validation.

**Actual JWE Compact length must be measured after JOSE library serialization.** The estimator suits checking assumptions, budgets, and regressions, not proving protocol security.

## 25. Size and Security Test Matrix

~~~mermaid
flowchart TD
    A["Generate production-like test claims"] --> B["Serialize JSON and measure UTF-8 bytes"]
    B --> C["JWS sign if needed"]
    C --> D["JWE encrypt via JOSE library in staging"]
    D --> E["Measure Compact length and all segments"]
    E --> F["Package into Authorization/Cookie/JSON"]
    F --> G["Test through real browser/CDN/gateway/backend"]
    G --> H{"Budgets and crypto/token-policy tests PASS?"}
    H -->|"Yes"| OK["Permit deployment per SLO"]
    H -->|"No"| FIX["Trim claims/change architecture or adjust policy"]
    FIX --> A
~~~

| Test | Input / Action | Expected Result |
|---|---|---|
| **T1 — Empty segment** | JWE `alg=dir` | Position #2 empty yet all 5 segments present |
| **T2 — B64 0 bytes** | `n=0` | `B(n)=0` |
| **T3 — B64 1 byte** | `n=1` | `B(n)=2` |
| **T4 — B64 2 bytes** | `n=2` | `B(n)=3` |
| **T5 — B64 3 bytes** | `n=3` | `B(n)=4` |
| **T6 — GCM IV** | 12B IV | 16 Base64url chars |
| **T7 — GCM tag** | 16B tag | 22 Base64url chars |
| **T8 — dir 1024B** | Header 29B, P=1024B | 1,447 JWE chars |
| **T9 — RSA 1024B** | Header 38B, RSA-2048 | 1,801 JWE chars |
| **T10 — RSA modulus** | Swap RSA-2048 for RSA-3072 | Encrypted CEK 256→384B |
| **T11 — AES-KW** | Wrap 32B CEK with `A256KW` | Encrypted CEK 40B → 54 chars |
| **T12 — CBC full block** | P=1,024B | Ciphertext 1,040B |
| **T13 — CBC non-block** | P=1,025B | Padded to exact block boundary |
| **T14 — JWS** | RS256 RSA-2048, P=1024B | JWS 1,750 chars per demo header |
| **T15 — Nested dir** | JWS T14, outer header 41B | JWE 2,431 chars |
| **T16 — Nested RSA** | JWS T14, outer header 68B | JWE 2,809 chars |
| **T17 — Unicode** | Claims with diacritics/emojis | Measure UTF-8 bytes, not JS/Java length |
| **T18 — JSON serialization** | Pretty vs compact/escaped | Size matches serialized bytes |
| **T19 — Added kid** | Increase `kid` length | Header Base64url and JWE size increase |
| **T20 — ECDH epk** | ECDH-ES public `epk` | Measure full protected header |
| **T21 — ZIP compression** | `zip=DEF` on repetitive JSON | May shrink yet requires security review |
| **T22 — Incompressible** | Random/short data | Size may grow |
| **T23 — JWE JSON** | General Serialization 2 recipients | Do not apply 5-part formula |
| **T24 — Cookie size** | JWE + name/attributes | Browser/gateway accepts or fails per policy |
| **T25 — Cookie aggregate** | Multiple cookies in same request | Total Cookie header under limit |
| **T26 — Authorization field** | Bearer JWE through gateway | No truncation or 431/400 errors |
| **T27 — Limit boundary** | Token near/past configured header limit | Measure failure codes, logging, and headroom |
| **T28 — Header compression** | HTTP/2/3 | Do not rely on wire compression to bypass limits |
| **T29 — URI misuse** | Place test bearer token in URL | Detect/block leaks via policy |
| **T30 — Inner signature** | JWE decrypts to badly signed JWS | RS rejects |
| **T31 — Wrong alg/enc** | JOSE header outside allowlist | RS rejects |
| **T32 — Tamper** | Flip one byte of ciphertext/tag | Tag/decrypt fails |
| **T33 — Audience** | Valid JWE with wrong `aud` | RS rejects |
| **T34 — Expiry** | Claims `exp` expired | RS rejects |
| **T35 — Token-purpose confusion** | Encrypted ID token sent as access token | API rejects |
| **T36 — Revocation** | Revoked JWT/JWE before `exp` | RS enforces revoke/introspection/denylist architecture |
| **T37 — Nonce reuse** | Deliberate duplicate IV in test | Block unsafe production key/nonce lifecycles |
| **T38 — Key rotation** | `kid` changes | Select right trusted key; no arbitrary URL fetch |
| **T39 — Compression side channel** | Attacker varies input beside secret | Review/block risky observations |
| **T40 — Log canary** | Synthetic JWE through gateway/APM/tracing | Zero leakage of token, key, Authorization/Cookie |
| **T41 — Byte boundaries** | P=0,1,2,3,15,16,17,1024,4096B | Estimator matches real JOSE output per profile |
| **T42 — Large entitlements** | Many roles/tenant/resource IDs | Trim claims or revise architecture |

**Run both size tests and security tests.** A token fitting inside 2 KB can still be insecure if the recipient accepts forged JWTs, wrong `aud`, missing `exp`, or ID tokens as API access tokens. Use **mocks/staging/canaries**, never putting production keys or bearer credentials into HAR/CI logs.

## 26. Common Misconceptions

**"Encryption makes tokens shorter."** False. Uncompressed A256GCM ciphertext matches plaintext byte length, plus Base64url, header, IV, tag, and encrypted CEK.

**"All 5 parts of a JWE are non-empty."** False. With `dir` or direct ECDH-ES, the encrypted key segment is empty.

**"JWTs always have 3 parts."** False. JWS Compact has 3; JWE Compact has 5; nested tokens add layers.

**"A256GCM turns 1 KB of data into 256 bytes."** False. 256 is the **key bit length**, not ciphertext byte length.

**"RSA-OAEP directly encrypts the entire JWT."** False. JWE encrypts the CEK with RSA and encrypts the payload with content encryption.

**"Base64url length = 4*ceil(n/3)."** False. That formula includes padding; JOSE strips `=`.

**"JWE size = Base64url(header+ciphertext)."** False. Five separate segments plus four dots.

**"The protected header is encrypted."** False. The protected header is **integrity-protected** yet `alg`/`kid` remain readable.

**"Enabling zip is always smaller and safer."** False. Size can increase and compression length side channels can arise.

**"One cookie always holds 4,096 token characters."** False. Names/attributes and browser/proxy/aggregate limits reduce available space.

**"HTTP/2 compresses headers so there is no header limit."** False. Logical headers and backend limits still apply.

**"JWE in URLs is safe because claims are encrypted."** False. For bearer credentials, attackers simply copy and replay the raw token.

**"Successful decryption means AS is the issuer."** False if public-key encryption lets anyone encrypt; verify origin appropriately.

**"Encrypted JWTs do not need revocation."** False. Encrypted JWTs still require TTL, audience, scope, and revocation/rotation policies like any token.

## 27. Implementation Checklist and References

1. **Choose the right token format**: opaque, JWS, JWE Compact/JSON, or nested JWS→JWE.
2. **Measure real serialized claims UTF-8 bytes**, never using Java/JS `length` for Unicode.
3. **Apply unpadded `B(n)` Base64url** independently to each segment.
4. **Count H, K, IV, ciphertext, tag, and four dots** for JWE Compact.
5. **Measure real headers**: `alg`/`enc`/`kid`/`epk`/`cty`/`zip`, not stripped-down templates.
6. **Use exact profile content-encryption rules**: GCM `C=P` uncompressed; CBC adds padding and differing tags.
7. **Calculate nested JWS first**, using the JWS Compact ASCII string as JWE plaintext.
8. **Pick RSA/dir/ECDH/AES-KW by trust model**, not token length alone.
9. **Never truncate IVs/tags, reuse nonces**, or use weak keys/passwords.
10. **Never equate JWE decrypt/tag success with issuer authentication**: verify signatures/trust and claims.
11. **Minimize claims**, dropping PII/debug/resource lists while keeping profile-required fields.
12. **Review `zip`** before enabling, especially with secrets + attacker-controlled plaintext.
13. **Set explicit budgets for Authorization headers, cookies, JSON responses, gateways, and browsers**.
14. **Test the entire proxy chain and HTTP versions**, not one generic header/cookie threshold.
15. **Never place bearer tokens in URLs** to evade limits.
16. **Prefer BFF + opaque session cookies** when browsers do not need to read OAuth tokens.
17. **Consider opaque AT/introspection** when JWE grows too large or self-contained claims are unnecessary.
18. **Use a maintained JOSE library**; never hand-roll cryptography or JWE parsers.
19. **Validate tokens post-decryption**: `iss`, `aud`, `exp`, `nbf`, type/purpose, scope, proof, and object ACLs.
20. **Design revocation separately** for JWT/JWE/opaque, accounting for cached introspection or offline JWTs.
21. **Measure actual tokens issued by your JOSE library** against estimator predictions at boundaries and with Unicode.
22. **Test key rotation, nested signatures, malformed/tampered JWE, and algorithm confusion**.
23. **Monitor p50/p95/p99 sizes**, 431/400/414 errors, and latency/CPU/memory without logging raw credentials.
24. **Lock budgets to SLOs and security policy**, never sacrificing cryptography to shave a few hundred characters.

**Conclusion:** JWE Compact size is governed by **five separate Base64url segments**: header, encrypted key, IV, ciphertext, and tag. For a **1,024-byte** plaintext, the worked examples yield **1,447 characters** for `dir+A256GCM` and **1,801 characters** for `RSA-OAEP-256+A256GCM` with RSA-2048; nested JWS→JWE grows to **2,431–2,809 characters** for those specific headers. The sound solution is **measuring exact serializer/JOSE output, minimizing claims, picking the right token architecture, and testing transport limits** — not shrinking IV/tag, dropping signatures, or putting tokens in URLs.

### Standards

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): Compact/JSON Serialization, protected header, encrypted key, IV, ciphertext, tag, and `zip`.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): `dir`, RSA-OAEP, ECDH-ES, AES-KW, A256GCM, and CBC-HMAC.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): 3-segment JWS Compact and signatures.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): encrypted/nested JWTs, claims.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and public-key parameters.
- [RFC 7520 — JOSE Examples](https://www.rfc-editor.org/rfc/rfc7520): JWE/JWS examples and interoperability verification.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm, token confusion, encryption, and compression considerations.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token typ, audience, issuer.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer Authorization header and URL token risks.
- [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque tokens and RS active state.
- [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token/grant revocation.
- [RFC 9700 — OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700): token theft/replay, sender binding, and refresh-token security.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookies, implementation limits.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): HTTP `431 Request Header Fields Too Large`.
- [NIST SP 800-38D — GCM/GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): AES-GCM IV uniqueness.
- [OWASP JWT for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): Java JWT/JWE deployment.
