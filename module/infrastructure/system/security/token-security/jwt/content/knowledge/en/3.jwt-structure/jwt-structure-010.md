# JWT Does Not Protect Payload Confidentiality with Base64url Alone

A JSON Web Token (JWT) can often be seen as three strings separated by dots. The payload looks like transformed data, but in a typical JWS-based JWT, the content is only **representation-encoded using Base64url**. Anyone holding the token can decode this part and read the claims without a secret key. Base64url makes data suitable for text-based transport environments; it **is not cryptographic encryption and does not provide confidentiality**.

This lesson belongs to the **JWT Structure** chapter of the **Security – JSON Web Token (JWT)** module. It explains how Base64url appears in JWT structure, distinguishes encoding from encryption, points out which data is readable in JWS/JWE, and shows how to design safe payloads for applications, APIs, and distributed systems across any platform.

## 1. Why Does a JWT Payload Look Encrypted?

A JWS Compact Serialization typically takes the form:

~~~text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
~~~

For example, a token may look like a long string of letters, digits, hyphens, underscores, and dots. Visually, the header and payload no longer resemble the original JSON. That easily leads newcomers to mistakenly think the data has been encrypted to remain secret.

In reality, Base64url is **encoding**. It translates bytes into a character set safe for URLs or headers. A recipient only needs to apply the reverse transformation, with no key required:

~~~text
JSON / UTF-8 data
        |
        v
   Base64url encode
        |
        v
Transmittable character string
        |
        v
   Base64url decode
        |
        v
Original JSON / UTF-8 data
~~~

Simple example:

~~~text
Base64url("JWT") = "SldU"
Base64url decode("SldU") = "JWT"
~~~

This is a public reversible transformation. Anyone holding the string `SldU` can decode it back into `JWT`. No secret is protected in this example.

## 2. What Does Base64url Do?

Base64 is a way to represent binary data as text characters. Base64url is a variant suited for URLs and certain protocols:

- Uses a hyphen in place of the plus sign.
- Uses an underscore in place of the forward slash.
- Typically omits trailing padding characters in the JOSE Base64url representation.

These adjustments make the string more convenient inside URLs, cookies, or HTTP headers. They **do not change the security nature** of Base64: any recipient can still recover the original data without a key.

### 2.1. Encoding Is Not Encryption

| Characteristic | Base64url encoding | Encryption |
| --- | --- | --- |
| Purpose | Represent bytes as transport-friendly character strings | Keep content confidential from parties without the key |
| Requires a secret key? | No | Requires a key or corresponding cryptographic mechanism |
| Can data be recovered? | Yes, anyone can decode | Only a party with the matching decryption key can recover plaintext |
| Prevents others from reading content? | No | Yes, when algorithm and key management are secure |
| Example | Base64url of JWS header/payload | AES-GCM in JWE |

Several other concepts must also not be confused:

- **Encoding:** changes data representation; publicly reversible.
- **Hashing:** produces a digest; not used to recover data and does not inherently authenticate source without a key.
- **Signing/MAC:** protects integrity and authenticates source under the corresponding key model; does not inherently hide content.
- **Encryption:** transforms plaintext into ciphertext using a keyed mechanism to protect confidentiality.

## 3. Reading a JWS Payload Without a Key

### 3.1. Example of a JWS Compact

Suppose an issuer issues a JWT with the following initial JSON header and payload.

Header:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-key-2026-01"
}
~~~

Payload:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://billing-api.example.org",
  "scope": "invoice:read",
  "exp": 2000000000
}
~~~

In a typical JWS Compact, the header is serialized as UTF-8 JSON and Base64url-encoded; the payload is likewise serialized and Base64url-encoded. Three parts are joined by two dots:

~~~text
encoded_header.encoded_payload.signature
~~~

Anyone holding the token can:

1. Split the string by dots.
2. Take the first part and Base64url-decode it to read the protected header.
3. Take the second part and Base64url-decode it to read the payload claims.
4. Read `iss`, `sub`, `aud`, `scope`, and `exp` without needing a private key or public key.

The third part is the signature. The recipient needs the appropriate public key to **verify the signature**, but does not need that key to read the payload.

### 3.2. Where Does the Signature Sit in Protection?

In a typical JWS Compact, the signature is computed over the signing input per JWS rules, essentially:

~~~text
ASCII(
    BASE64URL(protected-header)
    + "."
    + BASE64URL(payload)
)
~~~

The issuer uses the signing key to create the signature; the resource server verifies using the appropriate key. If someone modifies the payload from `invoice:read` to `invoice:write` without being able to create a new valid signature, verification must fail.

This protects **the integrity of the signed data**. It does not hide the data because the payload itself is represented as a public Base64url string.

### 3.3. Successful Decoding Does Not Mean the Token Is Valid

Decoding the payload only reads the data. It does not prove:

- The token was issued by a trusted issuer.
- The signature or MAC is valid.
- The token is intended for the API receiving the request.
- The token is not expired or revoked.
- The subject is authorized to access the resource.
- The bearer presenting the token is actually the subject recorded in `sub`.

Do not use claims read from an unverified payload to grant permissions, identify users, or execute sensitive actions. Verify the token per the proper profile first, and only then use claims.

## 4. Why Can Exposing the Payload Be Dangerous?

If a JWS is sent to a browser, mobile app, gateway, or intermediate service, any party obtaining the token can read its claims. Even with a very strong signature and a private key stored in an HSM, a JWS payload is still not hidden.

### 4.1. Types of Data Commonly Placed in Payloads by Mistake

| Data | Why caution is needed? | Recommended handling |
| --- | --- | --- |
| Email, phone number, real name | Can leak personal information and facilitate identity correlation | Include only if the API truly needs it; consider internal IDs or controlled lookups |
| Address, location information | Can expose habits or sensitive locations | Do not put in token if unnecessary for access decisions |
| Health or financial data | High data-breach impact | Keep at resource server; return only via authorized APIs |
| Profile/order records | Readable by anyone holding the token | Use reference IDs and check permissions on the resource |
| Permissions, roles, tenant | Can reveal organizational structure and policies | Include only necessary permissions; remember tokens can leak and claims can go stale |
| API key, password, refresh token | Credentials or secrets directly abusable | Never embed in JWT payloads |
| Private key, HMAC secret, encryption key | Cryptographic material whose leak collapses trust boundaries | Never put in tokens, logs, frontend, or payloads |

A claim that seems non-sensitive in isolation can become sensitive when combined. For example, a stable subject, tenant, role, and issuance timestamp can help third parties correlate activity across multiple services.

### 4.2. Tokens Often Traverse Many Places

~~~mermaid
flowchart LR
    I["Issuer"] -->|"Issues JWS"| B["Browser / Mobile"]
    B -->|"Authorization header"| G["Gateway"]
    G --> A["Resource API"]
    A --> L["Logs / tracing / telemetry"]
    B --> X["Extensions / client-side code"]
~~~

Each component can see the entire token string and decode the payload if it has access. Common leakage points:

- JavaScript running in browsers, extensions, or debugging tools.
- Reverse proxy, API gateway, backend, and APM logs.
- Request/response captures, traces, error reports, or support tickets.
- Clipboards, screenshots, URLs, browser history, or shared documents.
- Repositories, configuration files, build artifacts, and data backups.

TLS protects transport between endpoints but does not stop endpoints from logging tokens or malicious code from reading tokens once received by the application.

### 4.3. Do Not Put Tokens in URLs

Do not pass access tokens in query strings or paths. URLs can appear in:

- Browser history and bookmarks.
- Proxy, web server, and analytics logs.
- The `Referer` header in certain navigation flows depending on policy.
- Copied or shared links.

Use the `Authorization: Bearer ...` header per protocol or a properly designed session cookie. Headers must also be redacted from logs and observability systems.

## 5. JWE Is the JOSE Mechanism Used to Encrypt Content

If the requirement is that parties without the decryption key must not read claims, JWS does not meet that requirement. In the JOSE family, **JWE (JSON Web Encryption)** provides content encryption.

### 5.1. JWE Compact Structure

JWE Compact Serialization typically has five parts:

~~~text
BASE64URL(protected-header)
.
BASE64URL(encrypted-key)
.
BASE64URL(iv)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication-tag)
~~~

Components and their meanings:

| Component | Role | Readable? |
| --- | --- | --- |
| Protected header | Contains key management algorithm, encryption algorithm, and protected metadata | Can be decoded and read |
| Encrypted key | Content key wrapped/encrypted per `alg` | Cannot recover content key without appropriate key/mechanism |
| IV / nonce | Initialization parameter for encryption algorithm | Typically public for decryption |
| Ciphertext | Encrypted JWT content | Cannot read plaintext without the key |
| Authentication tag | Authentication value of authenticated encryption mode | Used to verify integrity |

**The protected header is still not secret.** For instance, an observer can see the token uses `RSA-OAEP-256` for key management and `A256GCM` for content encryption. Do not place secrets into the header.

### 5.2. `alg` and `enc` Serve Different Roles

- **alg** specifies the key management or key agreement algorithm for the content-encryption key (CEK).
- **enc** specifies the content encryption algorithm using the CEK.

Example header:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT"
}
~~~

This illustrates a nested JWE configuration; algorithms and headers must follow the profile supported by the parties. `RSA-OAEP-256` relates to protecting the content key; `A256GCM` encrypts the payload and authenticates ciphertext/AAD.

### 5.3. Does JWE Hide All Information?

JWE protects plaintext inside ciphertext, but does not hide all metadata:

- The protected header and certain parameters needed for decryption remain visible.
- Token size can hint at data size.
- Timing of token transmission, source/destination addresses, and usage frequency remain observable at other layers.
- Recipients granted the decryption key can read the content.
- If a token is decrypted and then logged or forwarded in plaintext, data can still be exposed.

Therefore, JWE is a token-layer data protection mechanism; it does not replace authorization, TLS, endpoint protection, or logging hygiene policies.

## 6. When Both Confidentiality and Issuer Authentication Are Needed

JWE with AEAD can protect confidentiality and ciphertext integrity, yet issuer authentication capability depends on key setup and protocol design. If anyone can create a valid JWE addressed to the recipient, successful decryption does not prove the content came from a specific issuer.

A usable structure is a **Nested JWT**: sign the JWT first with JWS, then encrypt the JWS into a JWE.

~~~mermaid
flowchart TD
    A["Claims"] --> B["Create JWS with issuer signing key"]
    B --> C["Encrypt JWS into JWE for recipient"]
    C --> D["Transmit JWE"]
    D --> E["Recipient decrypts and authenticates JWE"]
    E --> F["Extract inner JWS"]
    F --> G["Verify JWS signature with trusted issuer key"]
    G --> H["Check issuer, audience, expiration, and permissions"]
~~~

With a signed-then-encrypted nested JWT:

1. The issuer creates a JWS containing claims and signs it with its private key.
2. The issuer encrypts the entire JWS into a JWE addressed to the recipient.
3. The recipient verifies/decrypts the JWE per configured algorithms and keys.
4. The recipient verifies the inner JWS signature using a key bound to a trusted issuer.
5. Only then does it check claims like `iss`, `aud`, `exp`, token type, and permissions.

The JWE header can use `cty: JWT` to indicate the content is a nested JWT per JOSE rules. Never skip inner JWS verification merely because outer JWE decryption succeeded.

If only issuer authentication is needed without hiding claims, JWS may suffice. If confidentiality is needed without independent issuer authentication, JWE may fit the trust model. If both are needed, use a standardized structure and verify each layer properly.

## 7. Principles for Designing Safe JWT Payloads

### 7.1. Include Only Claims Needed for Access Decisions

Payloads should be small and contain only data required by the resource server to make decisions during the token's validity window. Example:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://billing-api.example.org",
  "scope": "invoice:read",
  "exp": 2000000000
}
~~~

The token does not need to carry the full user profile, address, payment details, or invoice contents. The API can use subject/ID to look up data after verifying permissions.

### 7.2. Use Reference Identifiers Instead of Full Data

Instead of embedding:

~~~json
{
  "customer": {
    "name": "Nguyen Van A",
    "email": "customer@example.org",
    "phone": "+84-900-000-000",
    "address": "..."
  }
}
~~~

carry only a subject or reference identifier:

~~~json
{
  "sub": "customer-42",
  "aud": "https://customer-api.example.org",
  "scope": "profile:read"
}
~~~

The resource server looks up the profile and enforces current permissions. This reduces exposed data if the token is copied, while avoiding stale claims after profiles change.

### 7.3. Do Not Assume Signed Claims Are Always Current

Claims reflect information at issuance time. For example:

- `role=admin` may no longer hold after privileges are revoked.
- `tenant_id` may no longer be accessible.
- `email` may have changed.
- `scope` may be broader than current policy.

A signature protects integrity; it does not auto-update claims. For sensitive or frequently changing permissions, look up current state/policy or use short token TTLs and appropriate revocation mechanisms.

### 7.4. Do Not Put Secrets in the Protected Header

JWS/JWE headers can also be decoded. Fields like `alg`, `enc`, `kid`, `typ`, and `cty` are processing metadata. Never put passwords, API keys, secrets, personal data, or private keys in headers.

### 7.5. Limit Token Visibility and Storage

- Redact `Authorization`, cookies, and token fields in access logs, error logs, traces, and telemetry.
- Do not paste raw tokens into tickets, chats, screenshots, or reports.
- Do not put tokens in URLs or navigation parameters.
- Restrict log read access and set appropriate retention periods.
- Do not send tokens to third parties via analytics or unnecessary scripts.
- Audit whether tokens are saved in browser storage, clipboards, crash dumps, or backups.

## 8. How to Audit Whether a Token Leaks Data

During design review, no private key is needed to inspect a JWS payload. You can perform an audit on a test token containing no production data:

1. Identify the token format and dot-separated part count.
2. If it is a typical JWS Compact, Base64url-decode the protected header and payload.
3. List all claims and metadata capable of identifying users, tenants, permissions, or business data.
4. Check for credentials, secrets, or unnecessary data.
5. Inspect whether logs, traces, and observability tools store raw tokens.
6. If it is JWE, verify which recipients and intermediaries hold decryption rights; do not assume the protected header is secret.
7. Cross-check against authorization requirements and data retention policies.

Do not use someone else's production token to test decoding or share it. Decoding requires no key, yet the token remains a usable credential for calling APIs.

### 8.1. Pseudocode Illustrating JWS Inspection

~~~text
function inspect_jws_compact(token):
    parts = split(token, ".")
    if length(parts) != 3:
        reject_as_not_standard_jws_compact

    header_bytes = base64url_decode(parts[0])
    payload_bytes = base64url_decode(parts[1])

    header = parse_json(header_bytes)
    claims = parse_json(payload_bytes)

    return {
        "header": header,
        "claims": claims,
        "signature_present": parts[2] is not empty
    }
~~~

This function only **inspects the contents** of a typical JWS Compact structure. It does not verify the signature, does not check issuer/audience/expiration, and must never be used to grant access. A three-part token can still be forged or rejected by the system.

## 9. Common Scenarios

### Scenario A — Thinking Base64url Is Encryption

A development team puts emails, tenants, and user permissions in the payload and assumes nobody can read them because the token looks like a random string. A user copies the token and decodes the payload with a Base64url tool.

**Lesson:** Base64url is public encoding. Anyone holding the token can read a JWS payload.

### Scenario B — Strong Signature, Yet Data Still Leaked

An issuer signs a JWT with RS256 and protects the private key well. The token is sent to the browser and stored in `localStorage`. XSS reads the token and decodes the payload.

**Lesson:** protecting the signing key does not create confidentiality. Minimize claims, protect token storage, and use JWE when encryption is genuinely needed.

### Scenario C — Putting an API Key in a Claim

A service embeds a third-party provider's API key in the payload for downstream services to use conveniently. Any component receiving the token can decode it and extract the API key.

**Lesson:** never put secrets in JWTs. Use a secret manager/KMS and grant secret access directly to workloads that need it.

### Scenario D — Using JWE While Exposing the Header

A system encrypts payloads with JWE and assumes the entire token reveals nothing. An observer still reads the protected header, algorithm, key ID, ciphertext size, and external metadata.

**Lesson:** JWE hides plaintext, not all metadata. Never put secrets in headers and assess inference risks from size/timing.

### Scenario E — Decrypting JWE and Skipping the Inner Signature

An API receives a nested JWT, decrypts the JWE successfully, and uses claims immediately without verifying the inner JWS. An arbitrary party could construct a valid JWE for the recipient without being a trusted issuer.

**Lesson:** decryption does not replace issuer authentication. Verify the inner JWS against the issuer's key when required by structure.

### Scenario F — Token Leaked via Logs

An API gateway logs full request headers. Someone with log read access copies a bearer token, decodes the payload, and calls the API while the token remains valid.

**Lesson:** payloads are readable and the token is still a credential. Redact headers, restrict log access, revoke leaked tokens, and fix the leak source.

## 10. Decision Table: JWS, JWE, or Data Lookup?

| Need | Suitable approach | Notes |
| --- | --- | --- |
| API needs to verify issuer and claims, payload has no secrets | Appropriately signed JWS | Payload remains readable; check issuer, audience, expiration, and permissions |
| Multiple APIs need independent verification | Asymmetric-signature JWS and trusted JWKS | Manage private keys, public keys, caching, and rotation |
| Only need integrity authentication among secret-sharing group | MAC-based JWS under appropriate trust model | Every party holding the secret can generate MACs |
| Only authorized recipient may read payload | JWE with appropriate algorithm and recipient key | Protected header and other metadata may still be visible |
| Need both issuer authentication and confidentiality | JWS nested inside JWE per suitable profile | Verify both outer JWE and inner JWS layers |
| Payload contains frequently changing profile data | Carry only ID/reference and look up via API | API must enforce permissions on looked-up data |
| Self-contained claims not required | Opaque token or session | Reduces claim exposure and supports centralized revocation |

Do not adopt JWE merely because payloads can be decoded. First ask whether that data needs to be in the token at all. Removing unnecessary claims is often simpler than adding an encryption layer and managing decryption keys across multiple components.

## 11. Checklist Before Issuing JWTs

### Payload Content

- [ ] Payload contains only claims needed for access decisions.
- [ ] No passwords, API keys, private keys, HMAC secrets, or encryption keys.
- [ ] No unnecessary personal/financial/health data.
- [ ] User linkability risks across subject, tenant, and metadata assessed.
- [ ] Do not assume JWS payloads are confidential.

### Protection Mechanisms

- [ ] Clearly distinguish Base64url encoding, signatures/MACs, and encryption.
- [ ] JWS is verified with trusted keys and allowed algorithms.
- [ ] JWE is used only when confidentiality is required and recipients are well-defined.
- [ ] If using nested JWT, fully verify each layer in the proper order.
- [ ] Do not place secrets in protected headers.

### Storage, Transport, and Observability

- [ ] Use TLS for connections.
- [ ] Do not transmit tokens in URLs.
- [ ] Redact `Authorization` headers, cookies, and tokens from logs/traces.
- [ ] Restrict read permissions for logs, tickets, and telemetry systems.
- [ ] Assess XSS, browser storage, extensions, clipboards, and devices.
- [ ] Have incident procedures when tokens or keys are exposed.

## 12. Self-Check

| Question | Answer |
| --- | --- |
| Can a JWS payload be decoded without a key? | **Yes.** Base64url is public encoding. |
| Does Base64url protect the confidentiality of claims? | **No.** It only changes data representation. |
| Does an RS256 signature hide the payload? | **No.** It protects integrity and signing source, not confidentiality. |
| Can someone holding a JWS read `sub`, `aud`, and `scope`? | **Yes.** If those claims are in a typical JWS payload. |
| Is a JWE Protected Header kept secret? | **Not by default.** The header is integrity-protected but still readable. |
| Does successful JWE decryption prove a specific issuer issued the token? | **Not in every model.** Inner JWS signature verification or another source mechanism may be needed. |
| Does TLS stop browsers or logs from reading JWS payloads? | **No.** Endpoints and observability systems can still see the token. |
| Should API keys be placed in claims for downstream services to use? | **No.** Secrets must be managed separately and provisioned only to workloads needing them. |
| If the payload needs no confidentiality, is JWE mandatory? | **No.** JWS may suffice if the requirement is integrity/source authentication and claims are non-sensitive. |

## 13. Takeaways

- Base64url is **encoding**, not encryption. Anyone holding a typical JWS can decode the header and payload.
- A JWS signature protects integrity and key-based source authenticity, but does not conceal claims.
- Do not put secrets or unnecessary sensitive data into payloads or protected headers.
- JWE encrypts payloads for appropriate recipients; the protected header and some metadata remain readable.
- When both confidentiality and issuer authentication are needed, consider nesting JWS inside JWE and verifying each layer properly.
- TLS protects transit; storage, endpoints, logs, traces, and devices still need separate protection.
- Prefer minimal payloads and look up sensitive data via authorized APIs.

### Standards and References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 4648 – The Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
