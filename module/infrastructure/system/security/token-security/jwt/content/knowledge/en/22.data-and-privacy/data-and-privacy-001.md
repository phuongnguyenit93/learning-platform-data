# Signed JWT Payloads Are Still Readable by Token Holders

## 1. A JWT Signature Does Not Mean Encryption

A common misconception when working with JSON Web Tokens (JWT) is that a signed payload can only be read by the issuer or a party holding the key. For JWTs represented using a **standard JSON Web Signature (JWS)**, this is incorrect: the header and payload are encoded with Base64url and then signed to protect integrity and authenticate the issuing source. Base64url is a reversible encoding transformation, not cryptographic encryption.

Therefore, anyone who obtains a JWS compact JWT can split its parts and Base64url-decode the header and payload without needing the signing key. The signature enables the recipient to detect content tampering and verify the token against a trusted key; the signature does not conceal claims.

Distinguish these three properties:

- **Confidentiality:** unauthorized parties cannot read the content.
- **Integrity:** modifications to the content can be detected.
- **Authenticity:** the recipient can verify that the content was created by a party holding the appropriate key.

JWS provides key-based integrity protection and authenticity verification. It does not by itself provide confidentiality for the payload. To protect JWT content from unauthorized readers, an encryption mechanism such as JSON Web Encryption (JWE) is required, or sensitive data must be kept out of the token altogether.

**Anyone who holds a signed-only JWT can read its claims even without the signing key.** Therefore, all data placed in the payload must be treated as potentially exposed if the token is retrieved from storage or transit.

This article falls within the general **Security - JSON Web Token (JWT)** scope, focusing on payload readability, claims privacy, and ways to reduce data leakage, independent of programming language or framework.

## 2. JWS Compact Structure and Base64url

### 2.1. Three Parts of JWS Compact

A JWT signed using JWS Compact Serialization typically has three parts separated by periods:

~~~text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
~~~

Illustrative example:

~~~text
eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9
.
eyJzdWIiOiJhY2NvdW50LTQyIiwiZW1haWwiOiJhbGV4QGV4YW1wbGUub3JnIn0
.
<signature-bytes-encoded-as-base64url>
~~~

Where:

1. **Protected header:** metadata protected by the signature, such as the algorithm, token type, and key identifier.
2. **Payload:** the Claims Set containing the token's data.
3. **Signature:** the signature/MAC value used to verify integrity with a key.

The header and payload are Base64url-encoded to create a transport-safe representation. Recipients can reverse this encoding without a key.

### 2.2. Base64url Is Not Encryption

Base64url only converts bytes into characters from a URL-safe alphabet. It uses no secret key, does not make the content confidential, and does not prevent others from recovering the data.

JSON example:

~~~json
{
  "sub": "account-42",
  "email": "alex@example.org",
  "role": "admin"
}
~~~

After Base64url encoding, the content may look harder to read, yet it can still be decoded directly back to the original JSON. Base64url, string reversal, compression, or claim renaming must not be used as data confidentiality controls.

### 2.3. Is a Key Needed to Read the Payload?

| Operation | Secret/Private Key Required? |
| --- | --- |
| Split the three JWS compact parts | No |
| Base64url-decode the header | No |
| Base64url-decode the payload | No |
| Verify an HMAC signature | Requires the HMAC secret |
| Verify an asymmetric signature | Requires the trusted public key |
| Create a new HMAC signature | Requires the HMAC secret |
| Create a new asymmetric signature | Requires the private key |

The ability to read the payload is completely separate from the ability to create or verify a signature. Without the signing key, claims can still be read; without the verification key, one cannot conclude whether the token is valid.

## 3. Example: How Are Sensitive Claims Exposed?

Suppose a system issues a JWT with the following payload:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "email": "alex@example.org",
  "name": "Alex Nguyen",
  "tenant_id": "enterprise-17",
  "roles": ["admin", "billing-manager"],
  "scope": "orders:read payments:write",
  "exp": 1893456900
}
~~~

Anyone holding the token can read:

- The subject identifier.
- The email address and display name.
- The tenant the account belongs to.
- Roles and permission scopes.
- The intended API recipient of the token.
- The expiration timestamp.

Neither the HMAC secret, private key, nor public key is needed to read these fields. If the token ends up in logs, support tickets, URLs, analytics tools, or error reports, anyone with read access to those systems can see the claims.

### 3.1. Claims Can Reveal More Than Expected

Sensitive information is not limited to passwords or payment card numbers. Claims can disclose:

| Data Category | Examples | Privacy Risk |
| --- | --- | --- |
| Identifiers | Subject ID, employee ID, customer ID | Cross-system activity correlation |
| Contact details | Email, phone number | Personal data exposure, spam, or phishing |
| Organization | Tenant, department, group | Disclosure of internal structure |
| Permissions | Role, permission, scope | Disclosure of capabilities and access areas |
| Authentication | Login time, MFA method, authentication level | Disclosure of habits and security posture |
| Business context | Account tier, subscription, transaction context | Disclosure of customer relationships or business activity |
| Device/location | Device identifier, IP, location claim | Behavioral tracking or correlation |

Even when an individual claim is not considered secret on its own, combining multiple claims can produce a far more sensitive profile. Evaluate the entire set of claims and data linkability, not just individual fields.

### 3.2. An Opaque Subject ID Does Not Mean Anonymity

A value like account-42 may not directly reveal a user's name, yet it remains a stable identifier. If multiple services observe this same value, they can correlate activities belonging to the same subject.

OIDC supports pairwise subject identifiers to reduce linkability across clients/sectors. Even so, a pairwise identifier remains an identifier that can be correlated within its scope; it does not automatically turn data into absolute anonymity.

## 4. What Does a Signature Protect and What Does It Not Protect?

### 4.1. Signatures Protect Integrity

If an attacker modifies the payload, for example changing:

~~~json
{
  "role": "user"
}
~~~

to:

~~~json
{
  "role": "admin"
}
~~~

the original JWS signature no longer matches the new signing input. A properly implemented verifier will reject the tampered token.

This is the benefit of a signature: it prevents anyone without the appropriate key from arbitrarily altering claims while retaining a valid signature.

### 4.2. Signatures Do Not Conceal Content

A holder of the token can read the payload, yet cannot modify the payload and produce a valid signature without the signing key. These two capabilities are distinct:

| Capability of Someone Who Only Obtains a Signed JWT | Possible? |
| --- | --- |
| Read the header and payload | Yes |
| View subject, scope, role, or email | Yes, if those claims are in the payload |
| Alter a claim while keeping a valid signature | No, if the algorithm and key are properly verified |
| Generate a valid new signature | No, without the signing key |
| Verify an asymmetric signature with the public key | Possible, if holding the trusted public key |

Do not confuse "cannot modify the token" with "cannot read the token." These are two independent security properties.

### 4.3. Neither HMAC Nor Asymmetric Signatures Conceal the Payload

HS256, HS384, HS512, and asymmetric signature algorithms such as RS256, PS256, or ES256 differ in how signatures are generated and verified. However, in JWS compact format, the header and payload remain Base64url-encoded and readable.

Switching from HMAC to asymmetric signatures can improve verification key distribution and reduce the number of places holding signing secrets. It does not provide confidentiality for claims.

## 5. Distinguishing JWS, JWE, and Nested JWT

JWT is a format for representing claims. Claims can be protected using JWS, JWE, or a nested structure according to the system's contract.

| Type | Primary Purpose | Is Content Directly Readable? |
| --- | --- | --- |
| JWS signed JWT | Integrity and origin authenticity | Yes; header and payload are Base64url-encoded |
| JWE encrypted JWT | Payload confidentiality for parties with the decryption key | Plaintext cannot be read without proper decryption |
| Nested JWT (signed then encrypted) | Combines authenticity/integrity and confidentiality | Outer layer conceals the signed JWT; recipient decrypts then verifies the inner signature |

### 5.1. JWS: Signed but Not Encrypted

JWS compact has three parts:

~~~text
protected-header.payload.signature
~~~

The payload can be read directly after Base64url decoding. The signature enables tamper detection and key-based token verification.

### 5.2. JWE: Encrypting the Content

JWE Compact Serialization has five parts:

~~~text
protected-header.encrypted-key.iv.ciphertext.authentication-tag
~~~

The components are:

1. Protected header: key management algorithm and content encryption algorithm information.
2. Encrypted key: the content encryption key protected by the key management algorithm; may be empty in certain direct modes.
3. Initialization vector (IV): initialization parameter per the encryption algorithm.
4. Ciphertext: the encrypted content.
5. Authentication tag: integrity authentication value for the encryption process per the selected algorithm.

Anyone holding only a JWE without the proper decryption key cannot read the plaintext by cryptographic design. However, some metadata remains visible; for instance, the protected header can reveal the algorithm, key identifier, or content type. Ciphertext size and certain traffic characteristics may also leak side-channel information.

JWE does not mean all related data is confidential from every party. Recipients authorized to decrypt can still read the content; the system still needs to protect decryption keys, endpoints, and data after decryption.

### 5.3. Nested JWT: Sign Then Encrypt

If the recipient needs both integrity/origin authenticity and confidentiality, the system can use a nested JWT: create the JWS first, then encrypt the entire JWS with JWE.

~~~mermaid
flowchart TD
    A["Claims Set"] --> B["Create and sign JWS"]
    B --> C["JWS compact"]
    C --> D["Encrypt JWS with JWE"]
    D --> E["Send JWE to recipient"]
    E --> F["Recipient decrypts JWE"]
    F --> G["Obtain inner JWS"]
    G --> H["Verify JWS signature"]
    H --> I["Validate issuer, audience, timestamps, and claims"]
~~~

The verification sequence must follow the exact profile and contract. Decrypting the outer layer does not replace verifying the inner signature if the structure is designed to provide both properties.

### 5.4. JWE Alone Does Not Prove Issuer Identity

JWE protects content using authenticated encryption under the encryption key. However, **encrypting for a recipient does not automatically prove who created the content**. For example, when any party can use the recipient's public encryption key to construct a JWE addressed to that recipient, successful decryption does not prove the plaintext came from a trusted issuer.

If the system requires both content confidentiality and issuer authenticity, use a signed structure inside the encryption layer (nested signed-then-encrypted JWT) or a JOSE profile that explicitly specifies origin verification. The recipient must decrypt and then verify the signature and claims for the proper issuer, audience, timestamps, and token type.

### 5.5. When Is JWE Needed?

Consider JWE when:

- Claims contain data that must remain confidential from intermediaries that can observe the token.
- The token must traverse components that are not permitted to read its content.
- There is a contractual requirement for content confidentiality between issuer and recipient.
- Parties can securely manage, distribute, rotate, and revoke decryption keys.

Do not add JWE just to make tokens look harder to read. Encryption increases key management and operational overhead; it does not replace minimizing data in tokens or protecting tokens from unauthorized use.

## 6. Data Minimization Principle for JWT

The best measure is usually **not putting unnecessary data into the payload in the first place**. Every additional claim increases the amount of data that could be exposed and can make the token larger.

### 6.1. Include Only Claims the Recipient Truly Needs

Before adding a claim, ask:

1. Does the resource server or client genuinely need this value?
2. Can the data be retrieved from an authenticated API when needed instead of embedding it in the token?
3. Does the claim disclose personal information, organizational details, or internal privileges?
4. Does the value change frequently enough to make the token quickly stale?
5. Can an opaque identifier or narrower scope be used instead?
6. Can the claim be removed after a design change without breaking the contract?

For example, instead of embedding a full profile:

~~~json
{
  "sub": "account-42",
  "name": "Alex Nguyen",
  "email": "alex@example.org",
  "phone_number": "+84...",
  "address": "...",
  "date_of_birth": "...",
  "roles": ["admin", "billing-manager"]
}
~~~

keep only the subject and minimal permissions needed for the API:

~~~json
{
  "sub": "account-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456900
}
~~~

This is a conceptual example; actual tokens must still satisfy the required claims of the profile in use.

### 6.2. Use References Instead of Large or Sensitive Data

If an API needs extensive business data, the token can carry a minimal subject/resource reference. The resource server uses that identifier to query data from an access-controlled system.

Avoid embedding:

- Full personal profiles.
- Home addresses or unnecessary contact details.
- Health, financial, or sensitive identifier data.
- Passwords, API keys, client secrets, or cryptographic keys.
- Overly granular internal permission lists if the API does not need them.
- Large or frequently changing data.

A reference does not protect the target data on its own. The API querying the reference must still verify the subject's permissions and enforce resource access controls.

### 6.3. Be Careful with Permission Claims

Claims like role, group, and permission can reveal organizational structure. Beyond privacy concerns, they can become stale when permissions change while the token remains valid.

Issue only the permissions needed for a specific audience, limit token lifetime, and maintain a strategy for handling revocation/permission changes. Do not include a user's full role list in every token if the API only needs a narrow scope.

## 7. Reducing Token and Payload Leakage Across Systems

Even when a payload contains no personal data, an access token itself is often a bearer credential. Anyone who obtains the token can attempt to use it within its remaining validity window and scope. Therefore, both claims content and the token value must be protected.

### 7.1. Do Not Put Tokens in URLs

Avoid transmitting tokens in URL query strings or fragments:

~~~text
https://api.example.org/orders?access_token=<token>
~~~

URLs can appear in:

- Browser history and bookmarks.
- Web server, reverse proxy, and CDN access logs.
- Analytics and telemetry.
- Referer headers in certain navigation flows.
- Screenshots, bug reports, or support content.

For bearer tokens, prefer the Authorization header per the agreed mechanism. If using session cookies, configure secure cookie attributes and appropriate CSRF protection.

### 7.2. Redact Authorization and Cookies in Logs

Do not log verbatim:

- Authorization headers.
- Cookie and Set-Cookie headers.
- JWT access tokens, ID tokens, or refresh tokens.
- JWE ciphertext when storing it serves no clear purpose.

If correlation or investigation is required:

- Log a separate request ID.
- Log the issuer, token type, and verification outcome at the necessary level.
- Optionally log an HMAC-derived fingerprint of the token using a dedicated logging key, if permitted by the threat model and retention policy.
- Do not use raw tokens as log correlation IDs.
- Restrict log access permissions and retention duration.

Do not log the entire payload just for debugging. If you need to know whether a claim exists, log minimal status rather than sensitive values.

### 7.3. Browser-Side Protection

If an application puts a JWT in a browser environment, evaluate where it is stored and what code can read it:

| Storage/Transport Location | Primary Risk |
| --- | --- |
| Local storage | Same-origin scripts can read it; XSS can steal the token |
| Session storage | Same-origin scripts can read it; tab-scoped lifetime does not eliminate XSS |
| IndexedDB | Accessible by same-origin scripts |
| JavaScript memory | Reduces persistent storage, but active XSS can still access or use the token |
| Non-HttpOnly cookie | Scripts can read the cookie |
| HttpOnly cookie | Scripts cannot directly read the cookie, but XSS can still send requests on the user's behalf |

No browser-side storage turns a signed JWT into secret data against scripts permitted to execute in that origin. To keep access/refresh tokens out of the browser, consider a BFF with opaque session cookies; the BFF still requires CSRF, XSS, and session protections.

### 7.4. Protection Across TLS and Termination Points

HTTPS/TLS protects data in transit between TLS termination endpoints. It does not conceal a JWT:

- In the browser before sending.
- At the BFF or API after TLS termination.
- In logs or traces if the application writes the token.
- In memory or dumps while a process is handling it.
- At reverse proxies, gateways, or service meshes that decrypt TLS.

Restrict read access at each TLS termination point and do not assume TLS automatically protects tokens from logging or internal access.

### 7.5. Caches, Backups, and Observability Tools

Payloads and tokens may be stored outside the primary business path:

- HTTP caches or CDNs.
- APM traces and distributed tracing.
- Error monitoring and crash dumps.
- Database snapshots and backups.
- Message queues or dead-letter queues.
- Support tickets and file attachments.
- Browser logs or client-side telemetry.

Do not place credentials in public caches. For responses containing sensitive data, set appropriate cache-control headers; review copies in backups, logs, and observability systems under retention and data deletion policies.

## 8. Audience, Lifetime, and Scope Restrictions

Data minimization should be paired with usage boundaries:

- **Narrow audience:** the token is intended only for the resource server that needs to receive it.
- **Minimal scope:** grant only the permissions required for the task.
- **Appropriate lifetime:** reduce the window during which a leaked token can be used.
- **Sender constraint:** consider DPoP or mutual TLS when binding a token to the key holder is required.
- **Revocation:** maintain mechanisms to handle compromised tokens or permission changes before expiration.
- **No cross-purpose token reuse:** ID tokens, access tokens, and refresh tokens serve distinct roles.

These controls primarily limit token usability; they do not make a JWS payload confidential. A token with a narrow audience can still be read by anyone who obtains it.

## 9. When Payload Confidentiality Is Required: Using JWE Correctly

### 9.1. Choose the Right Recipient

JWE encrypts plaintext for a recipient holding the appropriate decryption key. Before deploying, determine:

- Who is permitted to decrypt?
- How are public keys or content-management keys distributed?
- Who is authorized to hold private/decryption keys?
- How are keys rotated, revoked, and handled upon compromise?
- How many recipients need to read the content?
- Which intermediaries are only permitted to forward ciphertext?

Do not encrypt under a key shared among many unnecessary components. The more places capable of decrypting, the broader the potential data exposure.

### 9.2. Algorithms and Configuration

JWE has two algorithm layers:

- **Key management algorithm (alg):** how the Content Encryption Key (CEK) is derived, shared, or protected.
- **Content encryption algorithm (enc):** the algorithm that encrypts the content using the CEK.

The verifier/decryptor must use an algorithm allowlist configured per profile and reject unsupported or disallowed algorithms. Do not let the token-supplied protected header dynamically expand algorithm policy.

Algorithms must be selected based on the JOSE profile, vetted libraries, and interoperability requirements across parties. Never design custom encryption algorithms or reuse nonces/IVs contrary to algorithm rules.

### 9.3. Encryption Does Not Replace Data Minimization

JWE reduces plaintext readability for parties without the decryption key, but:

- Valid recipients can still read every claim inside.
- A compromised decryption key exposes the corresponding tokens.
- The token remains a usable credential if stolen and accepted by the system.
- Header metadata and ciphertext size remain observable.
- Post-decryption data can still be logged or stored improperly.

Therefore, data minimization, narrow audiences, appropriate lifetimes, token protection, and key management remain necessary.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| A signed JWT has a secret payload | Signed-only JWS only protects integrity/authenticity; the payload can be decoded |
| Base64url is encryption | Base64url is a reversible encoding |
| Without the signing key, a JWT cannot be read | No key is required to decode JWS headers/payloads |
| HS512 hides the payload better than HS256 | MAC size does not create confidentiality |
| Switching from HMAC to RSA/ECDSA keeps claims secret | Signature algorithms do not encrypt payloads |
| HTTPS protects JWTs everywhere | TLS protects transit, not payloads at endpoints/logs |
| Claims without real names are harmless | Stable subject IDs can still correlate activities |
| exp makes tokens disappear from logs automatically | exp only limits acceptance time; it does not delete copies |
| JWE keeps all metadata secret | Protected headers and certain traffic traits can still be exposed |
| Only encryption is needed, no need to minimize claims | Decrypting recipients still see the full plaintext |
| HttpOnly prevents all XSS impact | Scripts can still issue authenticated requests even without reading cookies |
| Tokens in internal logs are harmless | Logs, traces, backups, and tickets all require access controls |

## 11. Checklist for Protecting Data in JWTs

### Claims Design

- [ ] Issue only claims the recipient genuinely needs.
- [ ] Do not put passwords, secrets, keys, or secret authentication data into payloads.
- [ ] Assess privacy risks when combining subject, tenant, role, and profile claims.
- [ ] Use appropriate identifiers; consider pairwise subjects when cross-client linkability must be reduced.
- [ ] Do not embed large profiles or frequently changing data.
- [ ] Use references and access-controlled lookups where appropriate.

### Choosing JWS/JWE

- [ ] Understand clearly that JWS signs without encrypting the payload.
- [ ] Use JWE only when confidentiality is required and recipients are clearly defined.
- [ ] If both signature and encryption are needed, use a nested JWT structure per an agreed profile.
- [ ] Maintain an algorithm allowlist and separate signing/decryption key management.
- [ ] Do not assume JWE hides all metadata or prevents token replay/use.

### Transport and Storage

- [ ] Use HTTPS/TLS.
- [ ] Do not put tokens in URLs, query strings, or fragments.
- [ ] Redact Authorization, Cookie, and Set-Cookie in logs.
- [ ] Do not send tokens or sensitive payloads to analytics, APM, or error reporting.
- [ ] Control caches, backups, queues, and crash dumps.
- [ ] Protect tokens in browsers; consider a BFF when keeping access/refresh tokens server-side.

### Usage Limits and Operations

- [ ] Audience and scope are restricted according to need.
- [ ] Token lifetime matches risk posture.
- [ ] Processes exist for revoking and handling compromised tokens.
- [ ] Key management and key rotation are in place.
- [ ] Resource servers verify signature, issuer, audience, timestamps, and permissions.
- [ ] Processes exist to handle data access/deletion requests in logs and backups per policy.

## 12. Conclusion

The payload of a JWT signed with standard JWS remains readable by anyone holding the token. Base64url is only an encoding; signatures protect integrity and origin authenticity, not confidentiality. Therefore, sensitive data or unnecessary claims should not be placed in signed JWTs under the assumption that users cannot read them.

When payload confidentiality is needed against unauthorized readers, JWE or nested JWTs can combine encryption with signatures under an appropriate profile. However, recipients can still read the plaintext, certain metadata can still be exposed, and decryption keys must be managed securely.

Effective defense starts with data minimization, narrow audience/scope, appropriate lifetimes, protecting tokens in transit and across all storage points, and redacting logs and telemetry. **Do not put secrets into a JWS payload just because the JWT is signed.**

## Standard References for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWTs can be protected using JWS or JWE.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure, signing input, and signatures.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JOSE content encryption and JWE Compact Serialization.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): signing, key management, and content encryption algorithms.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT security practices, token type validation, and claims handling.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token claims and pairwise subject identifiers.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding logging credentials and sensitive data.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): protecting tokens and APIs.
