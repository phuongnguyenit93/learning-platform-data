# The Three Parts of a JWS Compact JWT: Header, Payload, and Signature

## 1. What Is a JWS Compact JWT?

In **Security - JSON Web Token (JWT)**, a JWT can be represented using **JWS Compact Serialization**: a string consisting of **three parts**, separated by two dots, commonly used to transfer identity information and access permissions between systems.

~~~text
<protected-header>.<payload>.<signature>
        (1)          (2)        (3)
~~~

The general formula for a typical JWT whose payload is JSON:

~~~text
headerPart    = BASE64URL(UTF8(JSON(header)))
payloadPart   = BASE64URL(UTF8(JSON(claims)))
signingInput  = ASCII(headerPart + "." + payloadPart)
signaturePart = BASE64URL(SIGN_OR_MAC(signingInput, key, algorithm))

token = headerPart + "." + payloadPart + "." + signaturePart
~~~

**JWT** (JSON Web Token) is a format carrying *claims*; **JWS** (JSON Web Signature) defines how to protect the integrity and authenticate the issuing source of content using a digital signature or a message authentication code (MAC). When a JWT uses JWS Compact, the result has three parts as shown above. A JWT can also use **JWE** (JSON Web Encryption) for encryption, and the JWE Compact form typically has **five parts**. Therefore, the rule "a JWT has three parts" only holds within the scope of **JWS Compact JWT** currently being studied.

**Core takeaway:** the header and payload parts are only **representation-encoded** using Base64url, not kept secret. Anyone holding the token string can decode those two parts to read them. The signature is used to detect unauthorized tampering and verify with an appropriate key; it **does not encrypt** the payload and does not prevent others from viewing or copying the token.

## 2. Overview of the Three-Part Structure

| Part | Content after decoding | Role | Readable with only the token? |
| --- | --- | --- | --- |
| **Header** (part 1) | JSON describing how the JWS is protected, notably the algorithm | Tells the verifier the information needed to choose how to verify | Yes |
| **Payload** (part 2) | For a typical JWT: JSON containing claims | Carries assertions and identity/authorization context | Yes |
| **Signature** (part 3) | Digital signature or MAC bytes, after Base64url decoding | Binds the header and payload to the key used for signing | Cannot deduce the key or secret content simply by decoding |

~~~mermaid
flowchart LR
    A["Header JSON"] --> B["Base64url"]
    C["Payload JSON / Claims"] --> D["Base64url"]
    B --> E["header.payload"]
    D --> E
    E --> F["Sign / MAC with trusted key"]
    F --> G["Base64url(signature)"]
    E --> H["header.payload.signature"]
    G --> H
~~~

The dot is a **separator character**; it is not inside the Base64url string of each part. The decoder needs to validate structure, data types, size limits, and format before using the data. A string that "looks like a JWT" does not prove it is valid.

### How Does Base64url Differ from Standard Base64?

Base64url uses a character set safer for transmission over URLs and text-based protocols:

- Replaces **+** with **-**, replaces **/** with **_**.
- In JWS Compact, **omits trailing = padding characters**.
- The first two parts are JSON text bytes converted to a Base64url string; the third part is **signature/MAC bytes** converted to Base64url.

**Base64url decoding only reads the data representation; it is in no way token verification.** Verification must use an algorithm and a trusted key.

## 3. Part 1 — Header: Describing the Protection Mechanism

A common protected header:

~~~json
{
  "alg": "HS256",
  "typ": "JWT"
}
~~~

Parameters with important meanings:

| Parameter | Role | Key points to remember |
| --- | --- | --- |
| **alg** | JWS protection algorithm, such as HS256, RS256, ES256, or EdDSA | Information in the token is supplied by the sender; the receiving system must check it against algorithms **configured as allowed** |
| **typ** | Object type hint, typically JWT | May be absent; useful for distinguishing token types when the protocol specifies, but does not replace the verification step |
| **kid** | Key identifier, helping locate the corresponding key when multiple keys exist or during key rotation | Only a **key selection hint**; must not be used as an arbitrary path, query, or key source specified by the token |
| **cty** | Indicates the nested inner content type when using nested structures | Not needed in simple JWT cases |

The JWS header also has other parameters and extension mechanisms such as **crit**. If an unsupported or unknown critical header parameter is encountered, the token must be rejected per JWS rules.

The header must not be treated as trusted configuration. For example, an attacker can change the **alg** value in a self-crafted string; the verifier must enforce the **application's** algorithm and key-type policy, rather than automatically accepting the algorithm requested by the token.

## 4. Part 2 — Payload: The Set of Claims

A *claim* is an assertion about a subject or token context. The payload of a typical JWT is a **JWT Claims Set** in JSON format. Example:

~~~json
{
  "iss": "https://issuer.example",
  "sub": "user-123",
  "aud": "orders-api",
  "iat": 1700000000,
  "nbf": 1700000000,
  "exp": 1700000600,
  "scope": "orders:read"
}
~~~

In the example, **exp** is 600 seconds after **iat**, meaning about 10 minutes. The numbers are example timestamps, not current validity times.

Common claims:

| Claim | Meaning | Verification notes |
| --- | --- | --- |
| **iss** (*issuer*) | Token issuing entity | Must match an issuer trusted by the system |
| **sub** (*subject*) | The subject being described, typically a user or service ID | Not inherently a username or email address; must be interpreted according to the issuer's convention |
| **aud** (*audience*) | Target recipient/application the token is intended for | Can be a string or an array of strings; the receiving service must verify that it belongs to the allowed audience |
| **exp** (*expiration time*) | Time after which the token is no longer accepted | Uses **NumericDate** format: seconds since the Unix epoch, not milliseconds |
| **nbf** (*not before*) | Earliest time the token is accepted | Needs comparison with current time, optionally allowing a small clock skew tolerance |
| **iat** (*issued at*) | Issuance time | Helps evaluate token age; **does not replace exp** |
| **jti** (*JWT ID*) | Unique identifier of the token | Can assist with replay detection or revocation when corresponding state storage exists |
| **scope**, **role** | Permissions or application-defined information | Not proof of access rights until the token is verified and checked against policy |

Claims such as **iss**, **sub**, **aud**, **exp**, **nbf**, **iat**, and **jti** are registered in the JWT specification; application claims such as **scope** are defined by the system. The JWT specification **does not require every token to contain all of these claims**. Each application needs to define which claims are mandatory, their data types, and which values are valid.

The payload can also contain sensitive data if the creator designs it improperly. Because JWS does not encrypt, **do not put passwords, API secrets, sensitive personal information, or data you do not want exposed** into the payload. Making authorization decisions solely from a **role** or **scope** field before verifying the signature and validity conditions is a security flaw.

## 5. Part 3 — Signature: Protecting Integrity and Issuing Source

The signature is generated from **the exact two encoded parts** preceding it, including the dot in between:

~~~text
signingInput = ASCII(BASE64URL(header) + "." + BASE64URL(payload))
~~~

With **HS256**, the protection operation uses HMAC-SHA-256 and a shared secret key:

~~~text
macBytes     = HMAC-SHA-256(secretKey, signingInput)
signature    = BASE64URL(macBytes)
compactJws   = headerPart + "." + payloadPart + "." + signature
~~~

With asymmetric digital signature algorithms, such as **RS256**, **ES256**, or **EdDSA**, the issuer **signs with a private key**, and the recipient **verifies with the corresponding public key**. The signature computation differs from HMAC, but the three-part structure and the principle of signing over **signingInput** remain the same.

| Example algorithm | Protection type | Key used to create | Key used to verify |
| --- | --- | --- | --- |
| **HS256** | MAC with HMAC-SHA-256 | Shared secret key | Same secret key |
| **RS256** | RSA digital signature with SHA-256 | Private key | Public key |
| **ES256** | ECDSA digital signature with P-256 and SHA-256 | Private key | Public key |
| **EdDSA** | Edwards-curve digital signature (key-dependent) | Private key | Public key |

Do not say that every signature is "decrypted with the public key": **signature verification** is a cryptographic operation, and HS256 does not even use a public/private key pair.

If the payload is changed from **orders:read** to **orders:write**, the `payloadPart` string changes accordingly, causing `signingInput` to change. The old signature will no longer verify with the correct key. Similarly, changing the header also alters the protected data.

However, **a valid signature does not automatically mean access is permitted**: the token may be expired, intended for a different application, revoked, or carry insufficient permissions for the requested action. The signature also does not prove that the sender presenting the token is the subject named in the token; a stolen token can be replayed if appropriate countermeasures are absent.

## 6. Example of Splitting and Reading the Three Parts

Consider the first two parts of an illustrative JWT:

~~~text
Header:
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9

Payload:
eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ

Signature:
<base64url-cua-chu-ky-thuc-te>
~~~

The string above is a **structural illustration**; because the signature is a placeholder, it is **not a valid JWT for verification**. Decoding the first and middle parts yields:

~~~json
{
  "alg": "HS256",
  "typ": "JWT"
}
~~~

~~~json
{
  "sub": "1234567890",
  "name": "John Doe",
  "iat": 1516239022
}
~~~

This example shows that anyone holding the token can see **sub**, **name**, and **iat** without possessing the key. If you only paste the first two parts into a JWT decoder tool, the tool can display the JSON, but **cannot confirm the signature** without a trusted key and the corresponding validation rules.

When verifying, you must use **the exact received `headerPart` and `payloadPart` strings** to reconstruct `signingInput`. Do not parse the JSON and arbitrarily reorder properties, add whitespace, or re-serialize before verifying; equivalent JSON meanings can produce different byte sequences and lead to a different signature.

## 7. Flow for Creating and Verifying a JWS Compact JWT

### On Issuance

1. Determine the issuer, target audience, lifetime, and minimum required claims according to policy.
2. Create the header with an algorithm allowed by the system; select a key of the right type and purpose.
3. Convert the header and payload into UTF-8 bytes, then Base64url-encode without padding.
4. Join the two parts with a dot, and sign or generate a MAC over the exact **signingInput**.
5. Base64url-encode the signature/MAC bytes and assemble the three-part string.

### On Receipt and Use

~~~mermaid
flowchart TD
    A["Receive token string"] --> B{"Valid 3-part format and within input limits?"}
    B -- "No" --> X["Reject"]
    B -- "Yes" --> C["Read protected header, select key from trusted source"]
    C --> D{"Algorithm, key type, and header allowed?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Verify signature/MAC on exact original 2 parts?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Claims valid: iss, aud, exp, nbf, and app requirements?"}
    F -- "No" --> X
    F -- "Yes" --> G["Evaluate access permissions and additional controls"]
~~~

At the step of reading the header to select a key, the data is **still untrusted**. The validator needs an allowlist of permitted algorithms, keys bound to a trusted issuer, and strict error-handling rules. Do not arbitrarily use paths, URLs, or embedded/suggested keys from the header as a trusted source.

After cryptographic verification, the system still needs to check the claims required by the context, such as:

- **iss** is a trusted issuer and the verification key genuinely belongs to that issuer.
- **aud** contains the exact service handling the request; do not accept a token issued for another service.
- **exp** has not passed and **nbf** has reached its effective time; allow a small clock skew if defined by policy.
- Required claims are present with valid data types; **scope/role** actually permits the requested operation.
- When revocation, replay, or login session controls are needed, apply additional controls such as session state, revocation lists, or holder-of-key token binding if supported by the system.

**Note on `alg = none`:** JWS/JWT has the concept of an unsecured token without signature protection; in that case the signature part can be empty. Most bearer-token authentication flows must **reject** this form, unless a specialized protocol explicitly permits it with alternative protections. Never treat two dot separators or the **typ: JWT** field as proof of authenticity.

## 8. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "The payload cannot be read because it is encoded." | Base64url does not encrypt secrets; it can be decoded without a key. |
| "Having all three parts means the token is trustworthy." | Must verify signature/MAC, algorithm, key, claims, and application policy. |
| "Modifying role in the payload grants privileges." | Changing the payload invalidates the old signature; a compliant receiver must reject it. |
| "The signature protects the token from theft." | The signature protects integrity and signing source; copying/replaying the token is a separate risk. |
| "A signed token is valid forever." | Expiration, audience, issuer, revocation, and permissions must be checked by context. |
| "The alg field in the header solely dictates the verification algorithm." | Only accept configured algorithms; require the matching key type to prevent algorithm confusion. |
| "JWTs always have three parts." | JWS Compact JWTs have three parts; JWE Compact JWTs typically have five parts. |

## 9. Practical Scenario

An identity service issues a JWS Compact JWT for a customer to access an orders API. The header contains an allowed signing algorithm and may include **kid** for key selection. The payload contains the identity service's **iss**, the customer's **sub**, **aud** set to the orders API, **exp**, and the **orders:read** permission.

Upon receiving a request to view orders, the API verifies the signature using a trusted key; it checks **iss**, **aud**, **exp**, and read permission before returning data belonging to the customer. If the user manually changes **orders:read** to **orders:write** in the payload without the signing key, the signature will no longer be valid. If a different API receives this token without being included in **aud**, that API must reject it even if the signature is valid.

During deployment, use a secure transport connection when transmitting JWTs, avoid logging raw tokens, use a reasonably short lifetime, and protect signing keys. Those controls complement the three-part structure and cannot replace JWS verification.

## 10. Knowledge Self-Check

1. Why can someone without the signing key still read **sub** or **scope** from a JWS Compact JWT?
2. How does changing one character in `payloadPart` affect `signingInput` and the signature?
3. What is the difference between **HS256** MAC and **RS256** digital signature regarding the verification key?
4. Why can a token with a valid signature still be rejected due to **aud**, **exp**, or **scope**?
5. When **kid** and **alg** are present in the header, why can the receiver not blindly trust these values?

**Key takeaway:** A JWS Compact JWT is structured as **header.payload.signature**. The header describes the protection mechanism; the payload carries readable claims; the signature/MAC binds the first two parts to a key. A secure system must **perform cryptographic verification and apply full token usage policies** before trusting and using claims.

### Standard References for Further Reading

- RFC 7515 — JSON Web Signature (JWS): Compact Serialization format and signing/verification procedures.
- RFC 7519 — JSON Web Token (JWT): JWT Claims Set, registered claims, and JWT representation.
- RFC 7518 — JSON Web Algorithms (JWA): common signing/MAC algorithms.
- RFC 8725 — JSON Web Token Best Current Practices: secure verification principles, mitigating algorithm confusion and token context issues.
