# Map of JWT, JOSE, Keys, Claims, and Application Profiles

## 1. Why Do We Need a Conceptual Map?

When learning JSON Web Token (JWT), we frequently encounter a barrage of terms: JSON, JOSE, JWS, JWE, JWK, JWKS, JWA, claims, header, issuer, audience, signing key, encryption key, access token, and ID token. These terms are closely related yet do not belong to the same layer. Treating them as different names for "JWT" makes it very easy to confuse **data format**, **cryptographic mechanisms**, **key representation**, and **token usage rules within a protocol**.

This article builds a layered map:

1. **JSON and Claims Set:** the data the JWT intends to carry.
2. **JOSE:** the suite of standards for protecting and representing data using signatures or encryption.
3. **JWS/JWE:** how token contents are protected.
4. **JWA:** names and rules for cryptographic algorithms.
5. **JWK/JWKS:** how a single key or a set of keys is represented.
6. **JWT Header and Claims:** metadata for processing the token and the assertions inside.
7. **Key lifecycle:** how keys are created, distributed, used, rotated, and distrusted.
8. **Application profiles:** specific rules when a JWT is used as a type of credential in OAuth 2.0, OpenID Connect, or a custom system.

**JWT is a format that carries claims; JOSE provides the cryptographic structures; keys and algorithms govern how protection is applied; application profiles govern how the token is used and verified in a specific context.**

This content falls under the general **Security - JSON Web Token (JWT)** scope, independent of programming languages and frameworks.

## 2. Overall Map

```mermaid
flowchart TD
    JSON["JSON Claims Set<br/>iss, sub, aud, exp, ..."]
    JWT["JWT<br/>Format carrying claims"]
    JOSE["JOSE<br/>Data protection standards suite"]
    JWS["JWS<br/>Signature / MAC"]
    JWE["JWE<br/>Encryption"]
    JWA["JWA<br/>Algorithm names and rules"]
    JWK["JWK / JWKS<br/>Single key / key set representation"]
    HDR["Protected Header<br/>alg, kid, typ, enc, ..."]
    PROF["Application Profiles<br/>OAuth JWT Access Token, OIDC ID Token, ..."]
    JSON --> JWT
    JWT --> JOSE
    JOSE --> JWS
    JOSE --> JWE
    JWS --> JWA
    JWE --> JWA
    JWS --> JWK
    JWE --> JWK
    JWT --> HDR
    JWA --> PROF
    JWK --> PROF
    HDR --> PROF
```

The diagram illustrates conceptual relationships, not a mandatory sequence that every token must pass through. A JWT can be protected by JWS or JWE; specific structures and algorithms are chosen according to the usage profile. Some applications also use nested JWTs to combine signing and encryption.

### 2.1. Quick Glossary

| Term | Full name | Role |
| --- | --- | --- |
| **JSON** | Object-based data representation format | Way to represent structured data |
| **JWT** | JSON Web Token | Token format carrying claims |
| **JOSE** | JSON Object Signing and Encryption | Group of standards for signing, encryption, and key representation |
| **JWS** | JSON Web Signature | Structure protecting integrity via signature or MAC |
| **JWE** | JSON Web Encryption | Structure encrypting content |
| **JWA** | JSON Web Algorithms | Registry of algorithm names and parameters used in JOSE |
| **JWK** | JSON Web Key | JSON representation of a single key |
| **JWKS** | JSON Web Key Set | Collection of JWKs |
| **Claims Set** | Set of claims | JSON object containing assertions inside a JWT |
| **Application profile** | Application profile | Rules specifying how a token is used and verified within a protocol |

## 3. Data Layer: JSON and JWT Claims Set

### 3.1. Claims Are Assertions

A *claim* is an assertion about a subject or context. Example:

```json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "iat": 1893456000,
  "exp": 1893456900,
  "scope": "orders:read"
}
```

This is an illustrative **JWT Claims Set** in JSON form, not yet a signed or encrypted token. It can be read as data, yet becomes trustworthy data only after the verifier performs the required cryptographic protection and context checks.

### 3.2. Three Groups of Claims

RFC 7519 distinguishes three main groups:

| Group | Characteristics | Examples |
| --- | --- | --- |
| **Registered Claim Names** | Claim names registered in the standard | `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti` |
| **Public Claim Names** | Publicly defined claim names; must avoid name collisions | URIs or names under a managed namespace |
| **Private Claim Names** | Claim names agreed upon privately by parties | `tenant_id`, `department`, `account_type` per application contract |

Registered does not mean every claim must appear in every JWT. Application profiles may designate certain claims as mandatory and impose stricter conditions.

### 3.3. Common Registered Claims

| Claim | Meaning | Type/points to remember |
| --- | --- | --- |
| `iss` | Issuer | String identifying the issuer; verifier must match against a trusted source |
| `sub` | Subject | String identifying the subject in the issuer's context |
| `aud` | Audience | String or array of strings identifying intended recipients |
| `exp` | Expiration Time | NumericDate; after expiration the token must not be accepted |
| `nbf` | Not Before | NumericDate; before this time the token is not yet valid |
| `iat` | Issued At | NumericDate; issuance time |
| `jti` | JWT ID | Token identifier string; can support identification or anti-replay when backed by extra state |

NumericDate is typically represented as seconds since the Unix epoch. Do not confuse it with arbitrary date strings or milliseconds. `jti` alone does not create a revocation mechanism or guarantee a token can be used only once.

### 3.4. Profile Claims Are Not Core JWT Claims

Application profiles can define additional claims. For example, OpenID Connect uses claims such as `nonce`, `auth_time`, `acr`, `amr`, and `azp` in their respective contexts. An access token profile may require `client_id`, `scope`, `jti`, or other claims per specification.

Never see a claim in a token and assume it has the exact same meaning across every protocol. **A claim's name and meaning must be read according to the applicable standard or application contract.**

## 4. JOSE Layer: Data Protection Mechanisms

JOSE is a group of standards comprising structures and rules for signing, encrypting, and representing keys. The commonly encountered core components are:

- JWS — JSON Web Signature.
- JWE — JSON Web Encryption.
- JWK — JSON Web Key.
- JWA — JSON Web Algorithms.

JWT uses JOSE structures to protect claims. However, **not every JWS or JWE is a JWT**: JWS can protect an arbitrary payload, and JWE can encrypt arbitrary data. A JWT is a type of token whose payload is a JWT Claims Set according to RFC 7519 rules.

### 4.1. JWS: Protecting Integrity with Signature or MAC

JWS represents content protected by a digital signature or message authentication code (MAC). The compact form typically has three parts:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

Where:

1. **Protected Header:** JOSE parameters protected alongside the signed content.
2. **Payload:** the data, which in the case of JWT is the Claims Set.
3. **Signature:** the signature or MAC computed over the JWS Signing Input per standard rules.

JWS enables the verifier to verify whether content was tampered with and whether it matches the verification key. With asymmetric signatures, the verifier can use the public key while only the issuer keeps the private key. With symmetric MACs, all parties holding the shared secret can produce valid MACs; thus MACs do not provide the same issuer-separation boundary as asymmetric signatures.

**JWS does not conceal the payload.** Base64url is not confidential encryption. Do not place passwords, secret keys, or unnecessary sensitive data inside a JWS JWT.

### 4.2. JWE: Protecting Content Confidentiality

JWE encrypts content according to the selected mechanism. The compact form has five parts:

```text
BASE64URL(protected-header).
BASE64URL(encrypted-key).
BASE64URL(initialization-vector).
BASE64URL(ciphertext).
BASE64URL(authentication-tag)
```

These components typically represent:

- Protected Header: key management algorithm and content encryption algorithm.
- Encrypted Key: content encryption key protected according to the key management method.
- Initialization Vector: initialization value of the encryption algorithm when required.
- Ciphertext: the encrypted content.
- Authentication Tag: authentication data of the authenticated encryption mechanism.

JWE protects the confidentiality and integrity of the ciphertext according to the selected algorithm. However, **successful decryption does not by itself prove the issuer's identity** in all models. If origin verification is needed, an appropriate origin authentication mechanism is required, such as a nested JWT with a JWS layer inside a JWE per supported design.

### 4.3. Signed JWT, Encrypted JWT, and Nested JWT

| Representation | Mechanism | Is content readable? | Primary property |
| --- | --- | --- | --- |
| JWS-formatted JWT | Signature/MAC | Payload usually readable | Integrity and origin by key |
| JWE-formatted JWT | Encryption | Readable only by parties capable of decryption | Content confidentiality and algorithm-level integrity protection |
| Nested JWT | Combines JOSE structures, e.g., sign then encrypt | Depends on protection layers | Can combine origin verification and content confidentiality |

A JWT can be represented as JWS or JWE; nested structures are also supported. Not every application needs encryption. Choose the mechanism based on security requirements and token profile, not solely on whether the payload contains identifying information.

## 5. JWA: Algorithm Names and Rules

JWA standardizes algorithm names and how they are used in JOSE. Several common algorithms can be grouped as follows:

| Group | Example names | Role |
| --- | --- | --- |
| HMAC | `HS256`, `HS384`, `HS512` | Create/verify MAC with a shared secret |
| RSA signature | `RS256`, `PS256` | Signature based on RSA keys |
| ECDSA | `ES256`, `ES384`, `ES512` | Signature based on elliptic curves |
| Edwards-curve signature | `EdDSA` | Signature based on EdDSA algorithm |
| Key management in JWE | `RSA-OAEP`, `ECDH-ES`, `A256KW`, `dir` | Manage or establish the content encryption key |
| Content encryption in JWE | `A128GCM`, `A256GCM`, `A128CBC-HS256` | Encrypt and protect JWE content |

The list above is illustrative only, not an exhaustive allowlist or recommendation for every system. Support and security strength of algorithms depend on profile, library, key sizes, and current security recommendations.

### 5.1. `alg` and `enc` Differ

- In JWS, `alg` specifies the signature or MAC algorithm.
- In JWE, `alg` specifies the key management algorithm; `enc` specifies the content encryption algorithm.

Therefore, a JWE header can contain both `alg` and `enc`. Do not interpret `alg` in JWE as if it were always a signature algorithm.

### 5.2. The Verifier Must Enforce Algorithm Policy

The header carried by a token is input data, not security policy. The verifier must:

- Allow only algorithms configured for the issuer and token type.
- Reject unprotected algorithms such as `none` for protected access decisions.
- Never switch between asymmetric signatures and symmetric MACs in ways that alter key semantics.
- Verify signatures using the right key type and trusted source.
- Reject tokens when the algorithm cannot be determined or verified per policy.

These recommendations are emphasized in [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725).

## 6. JWK and JWKS: Key Representation and Distribution

### 6.1. What Is a JWK?

JWK (JSON Web Key) is a way to represent a cryptographic key in JSON. Common attributes include:

| Attribute | Meaning |
| --- | --- |
| `kty` | Key type, e.g., `RSA`, `EC`, `OKP`, or `oct` |
| `use` | Intended key usage, e.g., `sig` or `enc` |
| `key_ops` | Permitted operations with the key |
| `alg` | Algorithm intended for use with the key |
| `kid` | Key identifier |
| `crv` | Curve name for certain key types |
| `n`, `e` | Public parameters of an RSA key |
| `x`, `y` | Public coordinates of an EC key |
| `d` | Private component in key types having this parameter |
| `k` | Symmetric key value |

Example of an RSA JWK **containing only public parameters**:

```json
{
  "kty": "RSA",
  "use": "sig",
  "alg": "RS256",
  "kid": "signing-key-2026-01",
  "n": "<base64url-modulus>",
  "e": "AQAB"
}
```

The values in the example are placeholders, not a usable key. A JWK containing private parameters or a symmetric secret key must be protected like a secret. **Never publish a JWK with private parameters or symmetric secrets in a public JWKS.**

### 6.2. What Is a JWKS?

JWKS (JSON Web Key Set) is a JSON object containing an array of JWKs, typically structured as:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "signing-key-2026-01",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
```

An issuer can publish its JWKS via a metadata endpoint trusted by verifiers. Verifiers fetch the key set, select the matching key, and verify tokens. A public JWKS typically contains public keys for signature verification; signing secrets must remain under the issuer's control.

### 6.3. `kid` Is Only a Key Selection Identifier

A JWT header might contain:

```json
{
  "alg": "RS256",
  "kid": "signing-key-2026-01",
  "typ": "JWT"
}
```

`kid` helps the verifier select a key from an already-trusted key set. It does not prove the key belongs to the issuer, does not prove the key is still valid, and does not allow the verifier to fetch keys from an arbitrary address. If no matching key is found, the verifier must handle it per policy, typically rejecting the token until safe verification is possible.

### 6.4. Key Metadata Does Not Replace Key Management

The `use`, `key_ops`, `alg`, and `kid` fields help describe how a key is used. Yet setting `use: "sig"` does not make a key trustworthy; the distribution source and key custody establish the trust relationship. The verifier must bind keys to the issuer through an authenticated channel/configuration.

## 7. JWT Header: Token Processing Metadata

The Protected Header contains JOSE parameters affecting how the token is processed. Several common fields:

| Header parameter | Meaning | Notes |
| --- | --- | --- |
| `alg` | JWS algorithm or JWE key management algorithm | Recipient must enforce an allowlist per policy |
| `enc` | JWE content encryption algorithm | Used only in JWE context |
| `kid` | Key identifier | Only a hint to pick a key in the trusted set |
| `typ` | Content/token type | Can assist distinguishing token profiles; must be checked per application rules |
| `cty` | Contained content type | Can indicate nested content, e.g., an inner JWT |
| `crit` | List of critical extension parameters | If a listed mandatory parameter is not understood, recipient must reject |
| `jku`, `x5u` | Reference to URL containing JWK/keys or certificates | Do not automatically fetch and trust URLs supplied by the token |
| `jwk`, `x5c` | Embedded key or certificate chain | Must still verify trust relationship; do not trust merely because embedded |

Not every header parameter is allowed in every profile. Application profiles may restrict the allowed set of headers or require a specific value.

### 7.1. Header Is Input Data, Even When Signed

A verifier typically must read the header prior to verification to know how to choose a key or algorithm. Yet at parse time, the header has not yet been proven trustworthy. Therefore:

- Use `kid` only to select a key within the configured key source.
- Do not fetch arbitrary `jku` or `x5u` URLs and trust their contents.
- Do not let the token decide an algorithm outside the allowlist.
- Explicitly handle extension parameters listed in `crit`.
- After verification, continue checking claims and token profile.

## 8. Key Lifecycle: From Creation to Distrusting

Securely signed or encrypted JWTs depend on key management. The process typically includes:

1. **Key generation:** choose key type and size suitable for the algorithm/profile.
2. **Key storage:** protect private keys or secrets using a secret store/HSM or equivalent mechanism; restrict access permissions.
3. **Publishing verification keys:** distribute public keys via metadata/JWKS or another trusted channel.
4. **Usage:** issuer signs tokens with an authorized key; verifiers verify with the corresponding key.
5. **Rotation:** add new key, update verifiers, switch signing to the new key, and keep the old key during the required transition window.
6. **Distrusting:** remove the old key when the needed window ends, or immediately during an incident.
7. **Incident response:** if a private key is compromised, stop signing with that key, notify verifiers, distrust the compromised key, and assess issued tokens.

```mermaid
flowchart LR
    A["Generate new key"] --> B["Store private key securely"]
    B --> C["Publish public key via trusted source"]
    C --> D["Verifier updates JWKS/cache"]
    D --> E["Issuer signs tokens with new key"]
    E --> F["Transition: verify old and new tokens"]
    F --> G["Stop trusting old key"]
    G --> H["Delete/destroy old key per policy"]
```

Do not delete an old key immediately when the issuer starts signing with a new key if valid tokens signed with the old key remain in circulation. Conversely, when an old key is compromised, incident response priority may require stopping trust immediately, even if that causes time-valid old tokens to be rejected.

### 8.1. Asymmetric Signatures vs. Symmetric MACs

| Characteristic | Asymmetric signature | Symmetric MAC |
| --- | --- | --- |
| Token-creating key | Issuer's private key | Shared secret |
| Verification key | Corresponding public key | Same secret |
| Who can verify? | Parties with trusted public key | Parties knowing the secret |
| Who can create valid tokens? | Party holding private key | Any party holding the secret |
| Issuer/verifier separation | Easier when there are many verifiers | Harder to separate duties because verifiers can also create MACs |

When there are many independent resource servers, asymmetric signatures typically let the issuer retain exclusive signing rights while verifiers need only the public key. With MACs, any verifier holding the secret can also generate valid MACs; trust boundaries must be weighed before choosing.

## 9. Application Profiles: Rules for Using JWT in Specific Protocols

Core JWT describes the claims format, but is not enough for an API to know every condition it must check. An **application profile** or protocol specification adds concrete rules: token type, required claims, audience, algorithms, headers, and verification steps.

### 9.1. OAuth 2.0 JWT Access Token Profile

[RFC 9068](https://www.rfc-editor.org/rfc/rfc9068) defines a JWT profile for access tokens in OAuth 2.0. This profile specifies how to represent an access token as a JWT and requires resource servers to check attributes according to the profile's rules.

Examples of concepts encountered:

- The access token is issued by the authorization server.
- The token has the intended resource server as its audience.
- Claims such as issuer, subject/client, time, and scope are processed per the profile.
- The resource server verifies the signature and mandatory constraints.
- The token is used as an access credential, not an ID token for the client.

Not every JWT access token automatically conforms to RFC 9068. One must verify the specific profile agreed upon by the issuer and resource server.

### 9.2. OpenID Connect ID Token

OpenID Connect Core 1.0 uses ID tokens to convey authentication information and claims about the user to the client. An ID token is represented as a JWT and has specific verification requirements, such as:

- Verifying the signature against trusted keys and algorithms.
- Matching `iss` and `aud` against the expected provider and client.
- Checking `exp`, `iat`, and time conditions.
- Checking `nonce` when the authentication request uses a nonce.
- Handling additional claims and rules per OIDC.

ID tokens and access tokens have different purposes. Resource servers must not by default accept ID tokens as access tokens simply because both can be JWTs.

### 9.3. An Organization's Internal Profile

An organization can define an internal token profile, but must clearly document:

- Allowed issuers and audiences.
- Token types and intended purposes.
- Required claims, data types, and meanings.
- Accepted algorithms and keys.
- Allowed header parameters.
- Lifetimes, leeway, and revocation policy.
- How to distinguish tokens from other JWT types.
- Rules for handling unsupported claims/headers.

Do not write merely "uses JWT" in integration documentation. Specify the **concrete JWT profile** so all parties interpret and verify it the same way.

## 10. How to Read a JWT Layer by Layer

When receiving a token, it can be analyzed in the following sequence:

| Layer | Question | Examples |
| --- | --- | --- |
| Form | Is the token a compact JWS or compact JWE? | Three parts or five parts |
| Header | Which algorithms and metadata are declared? | `alg`, `enc`, `kid`, `typ` |
| Key | Which key can verify/decrypt? Is the key source trustworthy? | JWK/JWKS, key lifecycle |
| Payload | Which claims are carried? | `iss`, `sub`, `aud`, `exp`, scope |
| JOSE | Is the content signed/MACed or encrypted? | JWS/JWE |
| Profile | Which token type/profile does it belong to? | JWT access token profile, OIDC ID token |
| Policy | Is the token accepted in this specific request? | Audience, time, permissions, status |

Note: reading the header and payload is only the parsing step. **Only after verifying cryptographic protection and applying the appropriate profile/policy can claims be used for security decisions.**

## 11. Misconceptions to Avoid

1. **JWT and JOSE are the same thing:** JWT is a claims format; JOSE is a suite of standards for protection and key representation.
2. **JWS is always a JWT:** JWS can protect any payload; JWT is just one kind of claims content.
3. **JWE proves the issuer:** being able to decrypt does not by itself prove the issuer; an origin authentication mechanism is needed per design.
4. **JWA is a key:** JWA defines algorithm names/rules; JWK represents keys.
5. **JWK and JWKS are the same thing:** JWK is a single key; JWKS is a set of keys.
6. **`kid` proves a key is trusted:** it is only a key-selection identifier/hint within an already-trusted source.
7. **`alg` is chosen by the token so the verifier must follow it:** the verifier enforces its own allowlist and policy.
8. **All registered claims are mandatory:** core JWT does not require every registered claim; an application profile may impose requirements.
9. **JWT access tokens and OIDC ID tokens are interchangeable:** the two types have different purposes, audiences, and verification rules.
10. **Having a signature is enough:** issuer, audience, time, token type, claims, and permissions must still be checked.

## 12. Checklist When Designing a JWT Profile

- [ ] Defined whether JWT is represented via JWS, JWE, or a nested structure?
- [ ] Defined the specific token type and application profile?
- [ ] Listed required claims, their data types, and meanings?
- [ ] Defined issuer, subject, audience, and lifetimes?
- [ ] Selected algorithms from an allowed policy with clear rationale?
- [ ] Distinguished signing keys, verification keys, encryption keys, and decryption keys?
- [ ] Established processes for key generation, storage, distribution, rotation, and revocation?
- [ ] Does the verifier ignore arbitrary key sources/URLs supplied by the token?
- [ ] Specified handling for missing `kid` and unsupported `crit` parameters?
- [ ] Specified checks for audience, token type, time, and permissions?
- [ ] Planned responses for leaked tokens, leaked keys, and early revocation?
- [ ] Avoided placing secrets or unnecessary sensitive data in the payload?

## 13. Conclusion

JWT sits within a multi-layered standards ecosystem. **Claims** describe assertions; **JWT** packages them; **JOSE** provides signing and encryption structures; **JWS/JWE** are protection mechanisms; **JWA** defines algorithms; **JWK/JWKS** represent and distribute keys; **application profiles** specify how tokens are used and verified in concrete contexts.

When designing or analyzing a JWT system, always ask: what data is carried, what mechanism protects it, which keys are trusted, which algorithms are allowed, and what does the application profile require? Proper layering prevents confusing parsing, cryptographic verification, and authorization decisions.

## Standards for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Claims Set and JWT format.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signature/MAC structures.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): encryption structures.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and JWKS.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT security practices.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token and verification rules.
