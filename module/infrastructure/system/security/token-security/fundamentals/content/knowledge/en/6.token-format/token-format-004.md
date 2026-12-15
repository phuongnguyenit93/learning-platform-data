# Base64url is not confidential encryption

In the **Token format** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, a fundamental rule to master is: **Base64url merely transforms how data is represented into a character string convenient for transport; it does not keep data secret, prevent tampering, or authenticate the sender.**

In particular, many access tokens and ID tokens in JWT form look like an unreadable string of characters and dots. This causes beginners to assume the contents are securely encrypted. In reality, **the payload of a typical JWS-format JWT can be read without any key**. For an API to trust a token, it must verify the signature and security constraints; to protect content confidentiality, actual **encryption** and proper key management are required.

This lesson connects Base64url to JWTs, opaque tokens, access tokens, refresh tokens, and OAuth 2.0/OpenID Connect (OIDC), while clearly distinguishing **readable data**, **verified issuing origin**, and **authorization to use the token**.

## 1. What problem does Base64url solve?

Systems exchanging data often need to place **arbitrary bytes** into an environment that prefers or restricts characters, such as URLs, JSON fields, HTTP headers, or part of a token structure.

**Base64** is an *encoding* scheme: it groups bits from input data and re-represents them using ASCII characters. **Base64url** is the Base64 variant defined in RFC 4648 using a character alphabet better suited for URLs and filenames.

| Criterion | Standard Base64 | Base64url |
|---|---|---|
| Character set | `A-Z`, `a-z`, `0-9`, `+`, `/` | `A-Z`, `a-z`, `0-9`, `-`, `_` |
| 62nd and 63rd characters | `+` and `/` | `-` and `_` |
| Padding | Often uses `=` | Optional or omitted depending on protocol rules |
| Purpose | Represent binary data as text characters | Represent the same data in URL-safe contexts |
| Confidentiality protection | **No** | **No** |
| Anti-tampering | **No** | **No** |

Base64url **is not URL encoding** (percent-encoding). For example, `%20` represents a space in a URL; Base64url transforms an entire byte sequence using a 64-character alphabet.

Base64url-encoded data can always be restored using a **public decoder**, requiring no password, public key, or secret key.

### Simplest example

UTF-8 string:

~~~text
Original data:        hello
UTF-8 bytes (hex):    68 65 6C 6C 6F
Base64url:            aGVsbG8

Decode "aGVsbG8" -> bytes 68 65 6C 6C 6F -> "hello"
~~~

Anyone seeing the string `aGVsbG8` can decode it to `hello`. No secret key is involved.

Another example clarifying the character difference:

~~~text
Original bytes (hex): FB FF FF
Standard Base64:      +///
Base64url:            -___
~~~

Both strings represent **the exact same three bytes**. Replacing `+` with `-` and `/` with `_` makes URL contexts convenient; it adds zero secrecy.

## 2. How does Base64url transform data?

One byte has 8 bits. Base64 splits data into **6-bit** groups, mapping each group to a character in a 64-character table. Three input bytes (24 bits) form four 6-bit groups.

~~~mermaid
flowchart LR
    A["Original byte sequence"] --> B["Concatenate bits in order"]
    B --> C["Split into 6-bit groups"]
    C --> D["Map via Base64url alphabet"]
    D --> E["Base64url string"]
    E --> F["Decoder reverses mapping"]
    F --> G["Recover original bytes"]
~~~

If there are not enough bits to fill the last group, the algorithm applies zero-bit padding rules and, in many representations, **`=` padding** characters. When a protocol permits omitting padding, the decoder can still deduce the original byte count from the valid string length and encoding structure.

For `n` input bytes, padded Base64 length is normally `4 × ceil(n / 3)` characters. Data actually becomes **larger**—by roughly one-third—rather than compressed. Omitting padding only trims 0–2 trailing characters without altering the underlying data.

Points to remember about padding:

- **Base64url** defines the alphabet and encoding rules; whether `=` appears depends on the governing standard.
- In standard **JWS/JWT Compact Serialization**, each part is Base64url-encoded **without padding**.
- Decoders should follow the exact syntax and limits of the specific protocol. Do not automatically "fix" malformed strings just to force decoding.

The characters used are merely display formatting. Because decoding is reversible, **changing how data looks does not make it secret**.

## 3. How do encoding, encryption, hashing, and signing differ?

These four terms are frequently confused, yet solve completely different problems.

| Technique | Question it answers | Needs a secret key? | Recovers original data? | Security property it provides by itself |
|---|---|---|---|---|
| **Encoding** (Base64url) | How to represent bytes using convenient characters? | No | Yes, anyone can decode | Provides no confidentiality, integrity, or authentication |
| **Encryption** | How to prevent parties without the key from reading content? | Yes, matching key | Yes, with decryption key | Confidentiality; integrity/authentication depends on scheme—prefer authenticated encryption |
| **Cryptographic hash** | How to produce a one-way digest to detect changes in the right context? | No for plain hash; HMAC uses a key | Practically irreversible for secure hash functions | Does not authenticate data origin by itself; unkeyed hashes can be recomputed |
| **Digital signature / MAC** | How to detect tampering and verify a party holding a valid key? | Yes, private signing key or HMAC key | Signature/MAC is not a payload recovery mechanism | Integrity and key-holder authentication, **does not hide content** |

Examples:

- `Base64url("hello") = "aGVsbG8"`: anyone can decode it.
- Authenticated encryption like AES-GCM: parties lacking the decryption key cannot read plaintext and cannot modify ciphertext undetected when used properly.
- SHA-256: produces a one-way digest; **a publicly posted digest does not prove who created the data**, because anyone can compute SHA-256 over fabricated data.
- JWS uses a digital signature or MAC with a designated algorithm: the verifier can detect payload tampering when using the right key and an allowed algorithm.

A system can **encrypt, sign/authenticate, and then Base64url-encode** data for easy transport. These layers can coexist, yet their functions cannot substitute for one another.

## 4. Why are JWTs full of strange characters yet still readable?

**JWT (JSON Web Token)** is a claims format. In the common case of a **JWT protected by JWS**, Compact Serialization has three segments:

~~~text
BASE64URL(UTF8(header)).
BASE64URL(payload).
BASE64URL(signature_bytes)
~~~

Illustrative structure:

~~~mermaid
flowchart TD
    T["JWS Compact Token: header.payload.signature"] --> H["Part 1: Protected header"]
    T --> P["Part 2: Payload / claims"]
    T --> S["Part 3: Signature"]
    H --> HD["Base64url decode -> JSON header"]
    P --> PD["Base64url decode -> JSON claims"]
    S --> SD["Signature/MAC bytes"]
    HD --> V["Verify using trusted config and keys"]
    PD --> V
    SD --> V
    V --> A["Only on PASS evaluate iss, aud, exp, scope, and policy"]
~~~

The first two segments of a typical JWS JWT are **readable after decoding**. The signature segment is Base64url-encoded for convenient transport; **the signature is the integrity/authentication mechanism under the right key**, not Base64url itself.

Illustrative header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "key-2026-11"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000600
}
~~~

These are **two JSON objects illustrating content**, not a real signed JWT. Claims `sub`, `scope`, and `aud` are readable by anyone viewing the JWS token. Therefore, **never embed passwords, refresh tokens, detailed medical/financial data, or unnecessary secrets in a readable payload**.

With JWS, the `alg` header states the algorithm used, and `kid` helps locate a key in a configured trusted key set. Never let client-supplied header fields control the algorithm or key-fetching source unchecked.

> A token with three dot-separated parts is not necessarily a valid JWT. Even if the first two parts decode to JSON, that is still not proof the token was issued by a trusted Authorization Server.

### Can someone change `scope` and re-encode?

Someone can craft **a new string** by replacing the payload and Base64url-encoding it again. For example, modifying:

~~~text
Original payload:  "scope": "orders:read"
Modified payload:  "scope": "orders:write"
~~~

If the JWT had a valid JWS signature, changing the payload causes the signature to **no longer match**. A Resource Server verifying signatures properly must reject it. However, if the backend only Base64url-decodes and trusts `scope`, the attacker can escalate privileges by altering claims.

What matters is not whether an attacker can read the payload, but **whether the API verifies the signature and policy before trusting the payload**.

## 5. JWS and JWE: signing differs from encryption

A JWT can be represented using **JWS** (JSON Web Signature) or **JWE** (JSON Web Encryption), depending on design and profile.

| Property | Standard JWS JWT | JWE Compact JWT |
|---|---|---|
| Common segment count | 3 | 5 |
| Segments | Protected header, payload, signature | Protected header, encrypted key, IV, ciphertext, authentication tag |
| Can payload be directly Base64url-decoded into claims? | Usually **yes**, though untrusted prior to signature verification | **No**: claims reside inside ciphertext requiring decryption |
| Payload confidentiality | No | Yes, with proper encryption and key management |
| Integrity/authentication | JWS signature/MAC and appropriate verification key | Authenticated encryption protects content; trusting issuer identity still depends on keys, profile, and validation |
| Can it replace checking `iss`, `aud`, `exp`, `scope`? | No | No |

JWE Compact takes the form:

~~~text
BASE64URL(protected_header).
BASE64URL(encrypted_key).
BASE64URL(initialization_vector).
BASE64URL(ciphertext).
BASE64URL(authentication_tag)
~~~

The JWE protected header remains readable; **the ciphertext cannot be decoded by plain Base64url**. Obtaining claims requires the decryption key along with standard-compliant algorithms and authentication checks.

**Do not conclude "five parts are always more secure than three parts".** JWE security depends on the cryptographic scheme, keys, algorithms, profile, and post-decryption claim validation. A successfully decrypted JWE with the wrong issuer/audience or insufficient permissions must still be rejected. If both issuer origin proof and payload confidentiality are needed, nested signing and encryption can be applied per the appropriate profile.

In practice, many systems use **JWS-signed JWT access tokens** because Resource Servers need fast verification while sensitive data stays inside backend systems. Not every OAuth token needs JWE.

## 6. Java example: Base64url encoding and decoding

Java includes `java.util.Base64` since Java 8. The code below clearly demonstrates **reversibility**, involving no cryptography whatsoever:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class Base64UrlDemo {
    public static void main(String[] args) {
        String original = "hello";
        byte[] raw = original.getBytes(StandardCharsets.UTF_8);

        String encoded = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(raw);

        byte[] decodedBytes = Base64.getUrlDecoder().decode(encoded);
        String decoded = new String(
                decodedBytes, StandardCharsets.UTF_8
        );

        System.out.println("Encoded: " + encoded);
        System.out.println("Decoded: " + decoded);

        byte[] binary = {
            (byte) 0xFB, (byte) 0xFF, (byte) 0xFF
        };

        System.out.println(
            "Base64: " + Base64.getEncoder().encodeToString(binary)
        );
        System.out.println(
            "Base64url: " + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(binary)
        );
    }
}
~~~

Expected output:

~~~text
Encoded: aGVsbG8
Decoded: hello
Base64: +///
Base64url: -___
~~~

`getUrlEncoder()` and `getUrlDecoder()` only understand bytes and encoding; they **know nothing about issuer, audience, signature, scope, expiration, or resource permissions**.

### Decoding a JWT payload to inspect its structure

During development or learning, you can split a **JWS Compact** into three segments and decode the middle one:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class JwtPayloadInspector {
    // ONLY FOR STRUCTURAL INSPECTION IN A LEARNING ENVIRONMENT.
    // NEVER return this result to authentication or authorization logic.
    static String decodeUntrustedPayload(String compactJws) {
        String[] parts = compactJws.split("\\.", -1);

        if (parts.length != 3) {
            throw new IllegalArgumentException(
                "Expected three JWS Compact segments"
            );
        }

        byte[] payloadBytes = Base64.getUrlDecoder()
                .decode(parts[1]);

        return new String(payloadBytes, StandardCharsets.UTF_8);
    }
}
~~~

**Do not use this code to accept tokens.** It verifies no signature and does not guarantee the second segment contains JSON, the right token type, or a valid issuing source. Also never write tokens or private-data payloads to production logs.

For a five-segment JWE Compact token, `decode(parts[1])` only returns the encrypted key bytes or corresponding representation—**it does not give you the original JSON claims**.

## 7. From "decode" to "verify": the security-critical difference

Suppose the orders API receives a request:

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

Initially, the API may parse syntax to recognize format. **Yet successful parsing/decoding creates zero trust.** For JWS-signed JWT access tokens, the system must use a maintained security library to:

1. **Restrict trusted issuers** and explicitly configure where public keys/JWKS are retrieved. Never accept arbitrary key URLs from the token to download keys.
2. **Allow only approved signing algorithms** per configuration/profile. Reject `alg: none` and prevent symmetric/asymmetric key confusion.
3. **Verify the signature** over the exact JWS bytes. Never trust `payload` until origin and integrity are confirmed.
4. **Verify token type** per profile, especially preventing ID tokens from substituting for access tokens.
5. **Verify `iss`, `aud`, `exp`, `nbf`** and required time/claim constraints. Audience must target the receiving API.
6. **Check granted `scope`/roles/permissions** per contract, then enforce **permissions on the specific resource** such as order owner or tenant.
7. **Check revocation status or sender constraints if required**, such as denylist, server session, DPoP/mTLS, or introspection.
8. **Reject when checks fail**, never proceeding with authorization based on an unverified payload.

Pseudocode following "verify before authorize":

~~~text
function getOrder(request, orderId):
    bearer = extractAccessToken(request)

    verified = verifyAccessTokenWithTrustedConfiguration(
        bearer,
        issuer = "https://auth.example.test",
        audience = "https://orders-api.example.test",
        allowedSignatureAlgorithms = ["RS256"],
        trustedKeySet = configuredIssuerJWKS
    )

    if verified is invalid or tokenExpired(verified):
        return 401

    if "orders:read" not in verified.scopes:
        return 403

    order = database.getOrder(orderId)

    if order is missing:
        return 404

    if not mayReadOrder(
        subject = verified.subject,
        client = verified.clientId,
        order = order
    ):
        return 403

    return 200, order
~~~

This is **pseudocode**, not a real security API from a Java library. It demonstrates clearly: permissions are evaluated against **verified claims**, alongside checking access to the specific order. A token with `orders:read` does not permit reading all orders.

### Common anti-pattern

~~~text
payload = Base64UrlDecode(token.middleSegment)
claims = parseJson(payload)

if claims["scope"] contains "admin":
    allowAdminAction()    // CRITICAL BUG
~~~

The token sender can fabricate a middle segment containing `admin`. If the API skips signature verification, treating `scope` as authoritative is a direct authorization vulnerability.

Similarly, never extract `sub` from an unverified ID token to establish a login session. In OIDC, the client must verify the ID token against issuer, audience/client ID, signature, `exp`, `nonce` when used, and related constraints.

## 8. Base64url and token types in OAuth 2.0/OIDC

**What a token is used for** is one question; **how a token is represented** is another.

| Token | Purpose | Always Base64url/JWT? | What must be verified |
|---|---|---|---|
| **Access token** | Client presents to Resource Server to call APIs | No. Can be JWT/JWS, JWE, or opaque by design | API verifies token, audience, scope, timestamps, status, and per-resource permissions |
| **Refresh token** | Client sends to token endpoint to obtain new access tokens | No. Often an opaque secret string; AS may use another format | AS verifies client, grant, expiration, rotation, revocation, and binding if present |
| **ID token (OIDC)** | Client receives info about user authentication event | Per OIDC, typically signed JWT; some profiles allow other protection configs | Client checks signature/issuer/audience/nonce/timestamps per OIDC |
| **Opaque token** | Token format with no claims for API to self-read | Do not infer from string appearance | API requires introspection or trusted state source |

Example opaque access token:

~~~text
2Gj6mQ1nxN7vAq3eK5Lf...    (illustrative string only)
~~~

Even though this string looks like Base64url, **you cannot deduce claims by decoding it**. The string may simply be a random handle pointing to an AS-side token record. Proper verification is introspection or a state-lookup contract designed by the Resource Server and AS.

A JWT access token with a valid signature might already be **revoked** by policy. Base64url reveals nothing about that state; revoking before `exp` requires state mechanisms, denylists, short-lived tokens, or appropriate signals.

## 9. Does payload readability make a token "insecure"?

You cannot jump to that conclusion. In JWS, **confidentiality** is not the design goal; the goal is **integrity and key-based authenticity**. What matters is whether the token contains data that should not be exposed, how it is transmitted and stored, and whether the recipient performs full verification.

For example, an orders API access token containing:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "exp": 1800000600
}
~~~

Anyone obtaining the JWS JWT can decode it to see the subject and scope. That is why **you must not treat a JWT payload as a secret vault**. Still, that person cannot arbitrarily alter `scope` and produce a valid RS256 signature without the matching signing key and a flawed verifier.

Distinguish two types of risk:

- **Reading contents:** anyone seeing the token can view unencrypted claims; this risks information disclosure if private data is placed inside a JWS.
- **Reusing the bearer token:** anyone holding a copy of **the entire access token** can replay it to the API while it remains accepted. A JWS signature prevents payload tampering, yet **does not prevent replay on its own**.

Therefore, even with a strong JWT signature, **the bearer token string itself remains sensitive access credential material**. Protect the entire token string against leakage, not just secrets inside it.

## 10. Protecting tokens in transit and at rest

| Threat | Why Base64url does not help | Practical mitigation |
|---|---|---|
| Token exposed over unencrypted HTTP | Encoding is trivially reversible | Use HTTPS/TLS; verify certificates and endpoints |
| Token placed in URL query | Can end up in logs, browser history, referrers, analytics | Send access tokens in `Authorization: Bearer` when appropriate; never put tokens in URLs |
| JWT carries email, excessive PII | JWS payload is readable after Base64url decoding | Minimize claims; keep private data server-side; consider JWE when genuine confidentiality is needed |
| Token stored in `localStorage` | XSS can read tokens via JavaScript | Prefer BFF/backend sessions when suitable; shorten browser storage lifetime and defend against XSS |
| Token appears in logs | Log readers see the intact token string | Mask/redact credentials, restrict transport locations, store securely |
| Refresh token copied | Attacker can mint new access tokens | Secure secret storage, rotation/reuse detection, or sender-constrained tokens |
| Access token replayed | Signature still validates on the copy | Minimal scope, short TTL, DPoP/mTLS where supported, revocation/state checks as needed |
| Broken authorization at API | Successful decoding does not prove object ownership | Verify signature/claims plus ACL, tenant, and data ownership per request |

Example valid access token transmission:

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer <ACCESS_TOKEN>
~~~

Even over HTTPS, token validation at the Resource Server remains essential: **transport encryption protects data in transit; JWT verification protects claim origin; API authorization protects resources**. These are three distinct tasks.

A web application using a BFF can retain tokens on the backend while the browser holds a session cookie configured with `Secure`, `HttpOnly`, and appropriate `SameSite`. This architecture reduces direct JavaScript access to tokens, yet still requires XSS, CSRF, session fixation, and per-operation authorization defenses.

## 11. Real-world bug analysis

A development team builds an API accepting JWT access tokens issued by `auth.example.test`. In legacy code, middleware merely uses a decoder to read the payload, check `exp` and `role`, and allow the API call. A tester creates JSON with `"role":"admin"`, Base64url-encodes the payload, and sends a self-crafted JWT.

**Why did the vulnerability occur?** Because the server treated sender-supplied data as trustworthy without verifying the signature. Anyone can perform the same encoding.

**Principled remediation:**

1. Use a trusted JWT verification library, configure the exact issuer, and obtain keys from the trusted AS's JWKS.
2. Allow only appropriate algorithms and verify the signature before consuming claims; reject tokens with wrong `iss`, `aud`, or expired timestamps.
3. Enforce the proper access token profile and scopes; do not accept client ID tokens as substitutes.
4. Check endpoint scopes/roles and permissions on concrete resources; never rely on `role` alone to expose all data.
5. Control logging, TLS, storage, and token lifetimes; if immediate JWT revocation is required, add state checks instead of expecting anything from Base64url.

### Quick assessment table

| Scenario | Conclusion |
|---|---|
| JWS JWT payload decoded via Base64url into JSON | **Unauthenticated**; merely readable data |
| Recipient alters `orders:read` to `orders:write` and re-encodes | A new string is produced, yet **the old signature is no longer valid** |
| API only checks `exp` from decoded JSON | **Wrong**: sender can fabricate `exp` |
| Validly signed JWS JWT with `aud` for another API | **Reject**: wrong intended recipient |
| Verified JWS JWT whose `sub` lacks permission for order 123 | **Reject**: missing resource authorization |
| Intact JWS JWT stolen | Can be replayed while valid if bearer-based without adequate prevention |
| Five-segment JWE | Ciphertext cannot be decoded into claims by Base64url alone; requires valid decryption |
| An opaque token that looks like Base64url | Do not infer claims; API follows trusted introspection/lookup |

## 12. Knowledge self-check exercises

**Exercise 1 — Data recovery.** Why is the string `aGVsbG8` not considered secret? Because anyone familiar with Base64url can decode it to `hello` without any key.

**Exercise 2 — Evaluating claims.** A JWT contains `scope: "files:read"`, but you have only decoded the payload. May it access the file-reading API? **No.** You must verify signature/issuer/audience/timestamps/profile, and then verify permissions on the specific file.

**Exercise 3 — Comparing JWS/JWE.** Seeing a three-part JWS JWT typically means the payload is readable. A five-part JWE JWT contains ciphertext requiring a key to decrypt. Yet **both** still require claim and policy validation after their respective cryptographic checks.

**Exercise 4 — Avoiding token confusion.** Can an ID token already verified by the client be used as an API access token? **No.** In OIDC, the ID token is primarily for the client; the Resource Server needs a valid access token targeting the API.

**Exercise 5 — Post-revocation permissions.** A JWS JWT's `exp` has not arrived, yet the user logged out. Can Base64url tell whether the token was revoked? **No.** The API needs a state/denylist mechanism or must wait for expiration per design.

## 13. Checklist when encountering Base64url/JWT strings

1. **Identify the true goal:** Base64url encoding represents bytes; it neither hides secrets nor authenticates principals.
2. **Never equate decode with verify:** reading an unverified payload is for inspection only, never for authorization decisions.
3. **Distinguish JWS and JWE:** standard JWS has three parts with a readable payload; JWE Compact has five parts with ciphertext needing decryption.
4. **Keep secrets out of JWS payloads:** retain only required claims and minimize sensitive data.
5. **Verify tokens with a trusted library:** check algorithm, signature/key, issuer, audience, token type, timestamps, and policy.
6. **Enforce authorization at the Resource Server:** scope alone does not grant access to every object or tenant.
7. **Separate tokens by purpose:** access tokens for APIs, refresh tokens for the AS, ID tokens for OIDC clients; opaque tokens look up state per contract.
8. **Protect the bearer token itself:** TLS, secure storage, no URLs/logs, appropriate TTL, revocation, and replay mitigation when needed.
9. **Never infer security from string appearance:** long, strange-looking, or dot-separated strings do not mean encrypted or valid.
10. **Apply specs in context:** Base64url, JOSE/JWS/JWE, JWT, and OAuth each impose distinct requirements.

**Key takeaway:** Base64url is publicly reversible and serves solely for **data representation**. **JWS signatures** verify integrity and signing origin under a trusted key; **JWE encryption** protects content confidentiality when implemented properly; **OAuth/OIDC and the Resource Server** determine whether a token serves the right purpose, is unexpired, and carries sufficient scope and access rights. No Base64url decoding step can ever replace those checks.

### References

- [RFC 4648 — Base Data Encodings](https://www.rfc-editor.org/rfc/rfc4648), especially Section 5: the Base64url alphabet.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure and signature verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE structure, ciphertext, and content protection.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and format.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): avoiding token confusion, algorithm flaws, and verification bugs.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): requirements for JWT access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token transmission and theft risks.
