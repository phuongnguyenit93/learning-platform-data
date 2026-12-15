# When Does a JWT Payload Need Confidentiality Protection?

## 1. Why Does This Question Matter?

A JWT (JSON Web Token) is commonly used to carry **claims** — information such as subject identifier, issuer, audience, expiration time, and granted permissions. However, **a signed JWT is not the same as an encrypted JWT**.

A JWT in JWS Compact Serialization typically consists of three parts:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

The first two parts are only **encoded in Base64url**, so anyone holding the token can decode the representation to read the header and payload. A digital signature helps the recipient detect unauthorized content modification and verify the signing source when using a trusted key; a signature **does not hide the claims**.

For example, the payload below can be read from a JWS without knowing the signing key:

```json
{
  "iss": "https://identity.example",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "email": "person@example.net",
  "exp": 1893456000
}
```

Suppose this token is sent over HTTPS; an external network observer generally cannot read the token while TLS still protects the connection. However, after the token reaches the application, API gateway, logging system, monitoring service, or any party to which the token is forwarded, those parties can still read the JWS payload if they possess the token string. **TLS protects data in transit over the connection; JWE protects token content against parties that do not hold the decryption key**, even after the token has left the initial TLS connection.

Within the topic *JWE Encryption* under general JWT security, the question to answer is: **Which claims actually need to be in the token, who can potentially see the token, and should those parties be allowed to read the claims?**

## 2. Distinguishing Integrity, Confidentiality, and Token Usability

| Mechanism | Primary Protection | Does Not Solve by Itself |
| --- | --- | --- |
| **JWS** (Signed JWT) | Integrity, signing source authentication based on a trusted key | Anyone holding the token can still read the payload; a stolen token can still be reused |
| **JWE** (Encrypted JWT) | Confidentiality of plaintext and integrity of ciphertext when using appropriate authenticated encryption | Does not by itself prove the issuer's identity the way a JWS signature does; does not prevent reuse of a stolen token |
| **TLS/HTTPS** | Secures data in transit between TLS termination points | Does not protect the payload after TLS is terminated, when the token is stored, or when it is forwarded |
| **Claim minimization / reference token** | Reduces the amount of data that could be exposed if the token is viewed or stored | Does not replace authorization, expiration, audience, and session management checks |

The two Compact Serialization forms also have different structures:

```text
JWS:  protected-header.payload.signature           (3 parts)
JWE:  protected-header.encrypted-key.iv.ciphertext.tag (5 parts)
```

You should not rely **solely** on the number of parts to decide whether a token is trustworthy: the processor must enforce the allowed token type, algorithms, keys, policies, and required validation steps.

> **Key takeaway:** A bearer-style access token is sensitive information that must be protected from theft **regardless of whether the payload is confidential**. Encrypting the payload with JWE addresses the risk of *claim content exposure*; it does not render a stolen bearer token useless.

## 3. When Should JWE Be Considered for a JWT Payload?

### 3.1. The payload contains information the token holder must not read

If a token must carry personal, financial, confidential business data, or sensitive authorization details, you must evaluate the consequences when that data appears in logs, request copies, analytics tools, client-side memory, or intermediaries.

For example, an intermediary whose sole job is to forward the token to the final processing service. If the intermediary is not permitted to read transaction claims, yet can access the token string, JWE allows **encrypting the content specifically for the recipient that holds the decryption key**.

However, before choosing JWE, you must ask: *Is it truly necessary to put this data in the JWT?* If only a reference identifier is needed to look up the data over a controlled channel, that approach usually reduces risk and key management burden.

### 3.2. The token traverses multiple components with different trust levels

A token may pass through client applications, API gateways, event queues, intermediate services, or partner infrastructure. Every place it passes through is a point where a JWS can be read if the token is logged or forwarded.

When intermediaries **need to forward the token without needing to know all the claims**, and there is a clear final recipient, JWE helps restrict who can decrypt the payload. This is only meaningful if the decryption key actually remains within the scope of the authorized recipient.

### 3.3. Protecting content beyond the TLS boundary

TLS may terminate at a load balancer or gateway before traffic is processed further. In addition, systems may store tokens in event logs or diagnostic snapshots. In flows where **claim confidentiality must be maintained past the TLS termination point**, object-level encryption with JWE can add a layer of protection.

JWE does not absolve the responsibility to restrict logging: a system holding the decryption key can still read the claims and accidentally log them. Controls are still needed at post-decryption points.

### 3.4. Contractual, architectural, or data classification requirements

A system may stipulate that claims of a certain classification level may only be read by the target service, or that an integration partner may only receive a limited subset of information. When claims cannot be omitted and trust boundaries require content confidentiality, JWE can be an appropriate technical measure. The decision must still be based on the threat model, key management capability, and actual data protection rules; **not every JWT should use JWE by default**.

## 4. Cases Where Payload Encryption Is Usually Unnecessary

| Scenario | Typically Reasonable Approach | Reason |
| --- | --- | --- |
| Access token only has required `iss`, `sub`, `aud`, `exp`, `scope`; the client and recipients are permitted to know those claims | **JWS + HTTPS**, minimal claims, strict validation | Primary goal is verifying issuer source and permissions; encrypting the payload adds no clear confidentiality value |
| Want to prevent others from modifying `role` or `scope` | **JWS and signature verification** | This is an integrity problem, not a confidentiality problem |
| Want to prevent an attacker who steals a bearer token from calling the API | **HTTPS, secure storage, short lifetime, sender-constraining mechanisms when appropriate** | A JWE ciphertext string can still be replayed as-is by a thief |
| Want less personal information appearing on the client | **Remove unnecessary claims; use reference identifiers and authorized lookups** | Not distributing data is usually better than distributing encrypted data |
| Recipient needs to read all claims, the path is controlled, and there is no confidentiality requirement beyond TLS | **JWS + HTTPS** may suffice | JWE adds processing overhead, size, and key management complexity |

In particular, **do not put passwords, private keys, API keys, refresh tokens of another system, or long-lived secrets into a JWT** simply on the grounds that "it will be encrypted with JWE." Such data should be kept in a secrets store or appropriate management service; the risks of decryption key exposure and post-decryption leakage still exist.

## 5. Decision Process: Minimize Data First, Encrypt Only When Truly Needed

```mermaid
flowchart TD
    A[List planned claims] --> B{Are all claims needed in the token?}
    B -- No --> C[Remove redundant claims or use a reference token]
    B -- Yes --> D{Is there a party holding the token that must not read claims?}
    C --> D
    D -- No --> E[Evaluate JWS + TLS + storage controls]
    D -- Yes --> F{Is there an authorized recipient and manageable keys?}
    F -- No --> G[Redesign data flow and trust boundaries]
    F -- Yes --> H[Consider JWE, add signature if issuer auth is needed]
    E --> I[Test for token leakage and claim validation]
    G --> I
    H --> I
```

This process can be carried out using four concrete questions:

1. **Data:** Exactly which claims does the token contain? What is the impact if each claim is exposed?
2. **Observers:** Who can obtain the token at the client, gateway, logs, backups, and intermediate services? Who actually needs to read the payload?
3. **Alternatives:** Can the information be omitted, replaced with a non-sensitive identifier, replaced with a reference token (opaque token), or queried on demand?
4. **Operations:** Can the issuer encrypt for the right recipient, distribute/rotate keys, and protect data after decryption?

Only after answering these questions should you choose the appropriate JWT format.

## 6. Practical Scenarios

### Scenario A — Internal API with minimal claims

The token contains `sub`, `iss`, `aud`, `exp`, `scope` for the orders-reading API to check permissions. The claims contain no confidential business data, and all parties authorized to handle the token are permitted to know them.

**Choice:** JWS over HTTPS is usually sufficient, provided the API verifies the signature, `iss`, `aud`, expiration, and permissions. There is no need to choose JWE just because the token is a JWT.

### Scenario B — User identity containing personal information

The development team plans to put address, phone number, date of birth, and transaction history into the access token so the application avoids calling a lookup API.

**Preferred choice:** Do not put that information into the token if it is not directly needed for access decisions. Keep it in an access-controlled data service. If there is a clear requirement to pass certain claims via JWT and the token holder/intermediary must not read them, evaluate JWE for the designated recipient. JWE does not eliminate the responsibility to protect data where it is decrypted.

### Scenario C — Gateway only forwards confidential claims

The issuing service grants a token for the payment service. The gateway needs to route the request but does not need to inspect the transaction details contained in the payload.

**Choice:** JWE encrypted for the payment service can be used. Without the decryption key, the gateway cannot read the plaintext. If the gateway also needs to check permissions based on claims inside the JWE, the design must provide another trustworthy way to check permissions; you cannot simultaneously require the gateway to lack the key and read encrypted claims.

### Scenario D — Token copied from logs

An attacker obtains the bearer token string from system logs. If the token is a JWE, the attacker may not be able to read the claims, yet **can still send the token as-is to the API** if the API accepts that bearer token and it is still valid.

**Choice:** Prevent token logging, restrict log access, protect tokens at rest/in transit, limit lifetimes, and use anti-replay mechanisms or sender-constrained tokens where appropriate. JWE only adds content confidentiality; it does not replace these measures.

## 7. If Choosing JWE, What Needs to Be Designed?

### 7.1. Separating the two roles: signing and encryption

In JOSE, a JWE header typically specifies:

- `alg`: key management or key agreement algorithm used to protect the content encryption key, such as `RSA-OAEP-256` or `ECDH-ES`.
- `enc`: content encryption algorithm, such as `A256GCM`.
- `kid`: key identifier hint for the recipient to select the right key; **not by itself proof of a trusted key**.
- `cty`: may be `JWT` when the plaintext is a nested JWT inside.

Example of a **protected header** for a JWE wrapping a JWS:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-key-01",
  "cty": "JWT"
}
```

**The JWE header remains visible** in Compact Serialization; only the encrypted content is hidden. Therefore, do not place secrets in the header, including extension fields.

### 7.2. When both trusted issuer source and confidentiality are needed: sign then encrypt

If the recipient must authenticate who issued the JWT **and** needs to hide claims from intermediaries, a common pattern is a **nested JWT: create a JWS first, then wrap the JWS inside a JWE**.

```text
Claims
  │
  ├─ Sign with issuer's key ──────────> JWS
  │                                      │
  │                         Encrypt for recipient
  │                                      ▼
  └────────────────────────────────────> JWE
                                         │
                    Recipient decrypts JWE
                                         ▼
                               Verify JWS signature
                                         ▼
                           Validate claims and authorize
```

Language-agnostic pseudocode example (function names are illustrative only, not the API of a specific library):

```text
claims = {
    iss: "https://identity.example",
    sub: "user-42",
    aud: "billing-api",
    exp: unixNow() + 300,
    scope: "invoice:read"
}

signedJwt = JWS.sign(
    claims,
    issuerSigningPrivateKey,
    allowedAlgorithm = "ES256"
)

encryptedJwt = JWE.encrypt(
    plaintext = signedJwt,
    recipientPublicKey = billingServiceEncryptionPublicKey,
    keyManagementAlgorithm = "RSA-OAEP-256",
    contentEncryptionAlgorithm = "A256GCM",
    contentType = "JWT"
)

// At the receiving service:
signedJwt = JWE.decryptAndAuthenticate(
    encryptedJwt,
    recipientDecryptionPrivateKey,
    acceptedKeyManagementAlgorithms = ["RSA-OAEP-256"],
    acceptedContentEncryptionAlgorithms = ["A256GCM"]
)

claims = JWS.verifySignature(
    signedJwt,
    trustedIssuerVerificationPublicKey,
    acceptedSigningAlgorithms = ["ES256"]
)

validateIssuerAudienceTimeAndPermissions(claims)
```

JWE verifies ciphertext integrity, but that **is not automatically equivalent** to authenticating the issuer's identity via a JWS signature. If the application requires origin authentication, an appropriate authentication mechanism must be applied, such as an issuer signature. Successful decryption also does not replace validating `iss`, `aud`, `exp`, `nbf` (if present), or authorization conditions.

### 7.3. Key management and decryption points

Before issuing JWE, clearly determine:

1. **Who is the recipient authorized to decrypt?** Only they should hold the decryption key; do not broadly distribute private keys or symmetric keys to all intermediate services.
2. **Where do keys come from?** Use trusted key management infrastructure, separate signing keys from decryption keys, and support key rotation and revocation in case of incident.
3. **Which algorithms are accepted?** Configure an allowlist of permitted algorithms on both issuer and recipient; do not let an arbitrary token header dictate the trust mechanism or key retrieval source.
4. **How is plaintext handled after decryption?** Avoid logging confidential claims, restrict which components can access them, and protect memory/storage according to sensitivity.
5. **Do processing layers understand the exact token type?** The recipient must distinguish and properly validate JWS/JWE and nested tokens; do not accept content that has not passed all mandatory steps.

JWE is typically longer than JWS, so you also need to evaluate size limits for cookies, HTTP headers, gateways, and transport systems. Do not implement custom cryptographic algorithms or manually stitch operations together to replace a maintained and securely configured JOSE library.

## 8. Common Misconceptions and Overlooked Risks

| Claim | Accurate Assessment |
| --- | --- |
| "JWS payload is Base64url-encoded so it is already confidential." | False. It can be decoded to view the content without a key. |
| "With HTTPS, JWE is always useless." | False. HTTPS protects the connection, whereas JWE can keep claims confidential from intermediaries or token storage locations not permitted to decrypt. |
| "Whenever there is personal data, JWE must be used." | Insufficient. First check whether that data really needs to be in the JWT, who receives it, and the specific protection scope. |
| "JWE encryption also proves the issuer issued the token." | Not automatically. If origin authentication is required, origin verification must be designed, e.g., nested JWS inside JWE. |
| "A stolen JWE token cannot be reused." | False. An attacker can attempt to replay the exact JWE string as a bearer token. |
| "All JWT data is confidential." | False. The protected header and external characteristics such as token size remain observable; plaintext is revealed at the valid recipient. |

Additionally, exercise caution when compressing content containing secrets before encryption. If an attacker can influence part of the plaintext and observe output size, length variations can create an information leakage channel. Do not enable JWE compression solely to shorten tokens without analyzing this risk.

## 9. Checklist Before Deciding to Protect a Payload with JWE

- [ ] Listed all claims and removed those unnecessary for the token's purpose.
- [ ] Evaluated the impact if each claim were read by the client, intermediaries, or anyone with log access.
- [ ] Clearly identified which party needs to read plaintext and which only needs to transport the token.
- [ ] Considered reference tokens, access-controlled data queries, or separating information flows.
- [ ] If using JWE, selected algorithms and keys from an allowlist, and identified the recipient authorized to decrypt.
- [ ] If issuer verification is needed, put an appropriate origin authentication mechanism in place, such as a verified JWS inside the JWE.
- [ ] After decryption, verified the signature (if applicable), `iss`, `aud`, expiration, token type, and permissions in context.
- [ ] Controlled logging, storage, lifecycle, token size, and the risk of stolen token reuse.

**Conclusion:** Use JWE when a JWT payload **genuinely needs to exist in the token** yet **must remain confidential from certain parties that can access the token string**. For minimal claims that do not require hiding, JWS combined with TLS and thorough validation checks is usually more appropriate. Every decision must start from data protection needs and the system's trust boundaries.

### Standard References for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
