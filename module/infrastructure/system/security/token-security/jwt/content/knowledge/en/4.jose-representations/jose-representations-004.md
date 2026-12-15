# JWE Compact Serialization and JWE JSON Serialization

## 1. JWE and Its Two Serializations

**JSON Web Encryption (JWE)** is the JOSE standard used to represent encrypted content whose integrity is protected via *authenticated encryption*. JWE is defined in [RFC 7516](https://www.rfc-editor.org/rfc/rfc7516). The plaintext content can be any byte sequence: text, JSON, binary data, or another JWT.

JWE provides two serialization forms:

- **JWE Compact Serialization:** represents a JWE as a compact string safe for text/URL transmission environments. This form supports only **a single recipient**.
- **JWE JSON Serialization:** represents a JWE as a JSON object. This form supports one recipient or multiple recipients able to decrypt **a single shared encrypted content**.

Both representations share the same cryptographic foundation. The primary differences lie in the data structure and support for multiple recipients, headers, and Additional Authenticated Data (AAD).

Within the scope of **Security - JSON Web Token (JWT)**, remember that JWTs per [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519) are serialized using **JWS Compact Serialization** or **JWE Compact Serialization**. JWE JSON Serialization is a general JWE representation, not a JWT Compact format. Even if a JWE JSON's plaintext is a JWT, the outer object still uses JWE JSON Serialization.

## 2. JWE Compact Serialization: Five-Part Structure

JWE Compact is represented as five base64url segments separated by four dots:

```text
BASE64URL(UTF8(Protected Header))
    .
BASE64URL(Encrypted Key)
    .
BASE64URL(Initialization Vector)
    .
BASE64URL(Ciphertext)
    .
BASE64URL(Authentication Tag)
```

In transmission, all five segments lie on a single line:

```text
protected.encrypted_key.iv.ciphertext.tag
```

| Part | Name | Meaning |
| --- | --- | --- |
| 1 | **Protected Header** | JSON describing key management algorithm, content encryption algorithm, and related JOSE parameters; UTF-8 encoded then base64url encoded |
| 2 | **Encrypted Key** | CEK encrypted/wrapped for the recipient; may be an empty string if the algorithm uses direct key mode or direct key agreement |
| 3 | **IV** | Initialization Vector/nonce input for the content encryption algorithm; may be empty if the algorithm uses no IV |
| 4 | **Ciphertext** | The encrypted content |
| 5 | **Authentication Tag** | Authentication value used to verify the integrity of the ciphertext and AAD; may be empty if the algorithm specifies no tag |

The parts are base64url-encoded to represent byte sequences in a text string. Base64url **is not confidential encryption**; confidentiality comes from the JWE algorithms and keys.

Shape example (placeholders, not a decryptable token):

```text
BASE64URL_HEADER.BASE64URL_ENCRYPTED_KEY.BASE64URL_IV.BASE64URL_CIPHERTEXT.BASE64URL_TAG
```

JWE Compact has no separate fields for a shared unprotected header, per-recipient unprotected header, or JWE AAD. The entire JOSE Header in Compact form is the Protected Header and is included in the authenticated data of the encryption operation.

## 3. JWE JSON Serialization: General Structure

JWE JSON Serialization uses a JSON object to carry JWE components. Unlike Compact, the header can be split into three regions:

| Region | JSON Field | Scope | Integrity-Protected by AEAD? |
| --- | --- | --- | --- |
| **Protected Header** | **protected** | Shared across all recipients | Yes |
| **Shared Unprotected Header** | **unprotected** | Shared across all recipients | No |
| **Per-Recipient Unprotected Header** | **header** | Applies only to one recipient | No |

In General Serialization, **header** resides inside each element of the **recipients** array. In Flattened Serialization, the fields for a single recipient are promoted to the top level.

### 3.1. General JWE JSON Serialization

General Serialization is designed for cases that may involve multiple recipients. Overview structure:

```json
{
  "protected": "<base64url-protected-header>",
  "unprotected": {
    "jku": "https://keys.example/recipient-set"
  },
  "recipients": [
    {
      "header": {
        "alg": "RSA-OAEP-256",
        "kid": "recipient-A"
      },
      "encrypted_key": "<encrypted-cek-for-A>"
    },
    {
      "header": {
        "alg": "ECDH-ES+A256KW",
        "kid": "recipient-B"
      },
      "encrypted_key": "<encrypted-cek-for-B>"
    }
  ],
  "aad": "<base64url-additional-authenticated-data>",
  "iv": "<base64url-iv>",
  "ciphertext": "<base64url-ciphertext>",
  "tag": "<base64url-authentication-tag>"
}
```

The example illustrates only structure and field placement; keys, ciphertext, IV, tag, and headers must be generated through a proper cryptographic process. Specifically, values in **unprotected** and **header** are directly visible JSON, not integrity-protected regions.

Key points:

- **protected** contains parameters requiring integrity protection.
- **unprotected** contains shared parameters without integrity protection.
- **recipients** is an array with **one element per recipient**.
- **header** inside each element describes parameters specific to that recipient.
- **encrypted_key** is the CEK encrypted/wrapped for the corresponding recipient; if the algorithm produces no encrypted key, the byte value is empty and the field may be omitted per standard rules.
- **iv**, **ciphertext**, and **tag** are shared across all recipients.
- **aad** is additional data that is authenticated but not encrypted; this field exists only in JWE JSON Serialization.

Some components appear only when non-empty. For example, **protected** is omitted if there is no Protected Header; **iv** or **tag** may be omitted if the corresponding algorithm produces empty byte values. **ciphertext** and the **recipients** array remain core structural components of General Serialization.

### 3.2. Flattened JWE JSON Serialization

Flattened Serialization is optimized for **a single recipient**. It removes the **recipients** array and moves the recipient's **header** and **encrypted_key** fields to the top level:

```json
{
  "protected": "<base64url-protected-header>",
  "unprotected": {
    "jku": "https://keys.example/recipient-set"
  },
  "header": {
    "alg": "RSA-OAEP-256",
    "kid": "recipient-A"
  },
  "encrypted_key": "<encrypted-cek>",
  "aad": "<base64url-additional-authenticated-data>",
  "iv": "<base64url-iv>",
  "ciphertext": "<base64url-ciphertext>",
  "tag": "<base64url-authentication-tag>"
}
```

Flattened must not contain a **recipients** field. Apart from that structural difference, cryptographic processing matches General Serialization with one recipient.

### 3.3. Comparing the Two JSON Forms

| Criterion | General | Flattened |
| --- | --- | --- |
| Recipient structure | **recipients** array | Single recipient at top level |
| Number of recipients | One or more | One |
| **header** and **encrypted_key** | Inside each **recipients** element | At top level |
| **protected**, **unprotected** | Top level | Top level |
| **iv**, **ciphertext**, **tag** | Shared | Used for the single recipient |
| **aad** | Optional | Optional |
| Purpose | Distribute the same encrypted content to multiple recipients | JSON exchange with a single recipient |

```mermaid
flowchart TB
    P["Single plaintext"] --> E["Encrypt content once"]
    E --> C["Shared Ciphertext + IV + Tag"]
    E --> K["CEK"]
    K --> R1["Encrypt/wrap CEK for recipient A"]
    K --> R2["Encrypt/wrap CEK for recipient B"]
    K --> RN["... recipient N"]
    C --> G["General JWE JSON"]
    R1 --> G
    R2 --> G
    RN --> G
```

## 4. Distinguishing JWE Cryptographic Components

JWE separates **key management** from **content encryption**. This is the most important point when reading a JWE JOSE Header.

### 4.1. alg: Managing or Establishing the CEK

**alg** (*Algorithm*) specifies the algorithm used to determine the Content Encryption Key (CEK). Depending on the algorithm, this operation can be:

- **Key encryption:** encrypting the CEK for the recipient using a public key, e.g., **RSA-OAEP-256**.
- **Key wrapping:** wrapping the CEK using a symmetric key, e.g., **A256KW**.
- **Direct key agreement:** two parties perform agreement to derive the CEK, e.g., **ECDH-ES**.
- **Key agreement with key wrapping:** agreeing on a key and using it to wrap the CEK, e.g., **ECDH-ES+A256KW**.
- **Direct encryption:** using a pre-shared symmetric key directly as the CEK, e.g., **dir**.

With **dir**, no encrypted CEK is transmitted to the recipient; the Encrypted Key value is empty bytes. Some direct key agreement modes also have an empty Encrypted Key.

### 4.2. enc: Encrypting the Plaintext

**enc** (*Encryption Algorithm*) specifies the content encryption algorithm that uses the CEK to produce the ciphertext and Authentication Tag. Examples:

- **A128GCM**, **A192GCM**, **A256GCM**: AES-GCM with the respective key sizes.
- **A128CBC-HS256**, **A256CBC-HS512**: AES-CBC combined with HMAC to provide authenticated encryption per the structure specified in JWA.

**enc** must be supported and understood by the recipient. In a General JWE with multiple recipients, **all recipients share the same enc and parameters governing plaintext processing**, because ciphertext, IV, and tag are shared.

### 4.3. CEK, IV, Ciphertext, and Authentication Tag

| Component | Role |
| --- | --- |
| **CEK** (*Content Encryption Key*) | Symmetric key used to encrypt the plaintext with the **enc** algorithm |
| **IV** (*Initialization Vector*) | Input value for the content encryption algorithm; must satisfy size and property requirements of the algorithm |
| **Ciphertext** | Output bytes after encrypting the plaintext |
| **Authentication Tag** | Authentication value enabling detection of tampering with ciphertext and AAD |
| **Encrypted Key** | CEK encrypted/wrapped per **alg**, or empty in certain modes |
| **AAD** (*Additional Authenticated Data*) | Data authenticated alongside the ciphertext but not encrypted |

JWE uses authenticated encryption. During decryption, if the Authentication Tag is invalid, the recipient must reject and must not release partial plaintext to the application.

## 5. Protected Header, Unprotected Header, and Merging Rules

In JWE JSON Serialization, the effective JOSE Header is formed by merging parameters present in:

1. Protected Header (**protected**).
2. Shared Unprotected Header (**unprotected**).
3. Per-Recipient Unprotected Header (**header** of the recipient being processed).

These three regions have different levels of protection:

- **Protected Header:** included in the AAD of the authenticated encryption algorithm; shared across all recipients.
- **Shared Unprotected Header:** shared across recipients, but not integrity-protected.
- **Per-Recipient Unprotected Header:** specific to one recipient and not integrity-protected.

Parameter names across the three regions of the same JOSE Header **must be disjoint**. If **kid** or **alg** appears simultaneously in two regions, the structure is invalid and must be rejected rather than choosing one value.

Example:

```json
{
  "protected": "<base64url-of-{enc:A256GCM}>",
  "unprotected": {
    "typ": "application/example"
  },
  "recipients": [
    {
      "header": {
        "alg": "RSA-OAEP-256",
        "kid": "recipient-A"
      },
      "encrypted_key": "<encrypted-cek>"
    }
  ],
  "iv": "<iv>",
  "ciphertext": "<ciphertext>",
  "tag": "<tag>"
}
```

The example places **enc** in the Protected Header to integrity-protect the content encryption choice; **alg** and **kid** are placed in the per-recipient header. Parameters in unprotected regions are not authenticated by the tag, so applications must not treat them as trusted evidence. If a parameter requires integrity protection, place it in the Protected Header when structure and parameter rules allow.

Common headers:

| Parameter | Meaning | Notes |
| --- | --- | --- |
| **alg** | CEK management/establishment algorithm | Must be in the allowed algorithm policy and compatible with the key |
| **enc** | Content encryption algorithm | Must be understood; identical across all recipients of a JWE |
| **kid** | Recipient key identifier hint | Used for lookup in trusted key sets, not proof of trust |
| **typ** | Outer JWE object type | Helps distinguish message types per protocol |
| **cty** | Plaintext content type | May use **JWT** when plaintext is a nested JWT |
| **zip** | Plaintext compression algorithm prior to encryption | If used, must reside in Protected Header and be understood by recipient |
| **crit** | List of extension parameters that must be understood | Unsupported critical parameter requires rejection |

## 6. Additional Authenticated Data (AAD)

**AAD** is data integrity-checked by the authenticated encryption algorithm without being encrypted. The recipient needs the exact AAD value to verify the Authentication Tag.

In JWE Compact, the default AAD is:

```text
ASCII(BASE64URL(UTF8(Protected Header)))
```

Compact has no separate **aad** field. If an application needs to include additional data beyond standard headers, it may consider placing that data inside a protected Header Parameter under an appropriate protocol.

In JWE JSON Serialization, the **aad** field can contain base64url-encoded additional data. When this field is present, the actual AAD passed to the algorithm is:

```text
ASCII(
    BASE64URL(UTF8(Protected Header))
    + "."
    + BASE64URL(JWE AAD)
)
```

If there is no Protected Header, the first part is an empty string per RFC 7516 rules. If the **aad** field is absent, the actual AAD is simply the ASCII bytes of the encoded protected header value.

For example, an application can include a protocol version code, record identifier, or exchange context in AAD to bind the ciphertext to that context. AAD is **not confidential**; it is only authenticated. Sender and recipient must agree on the exact AAD bytes, otherwise tag verification will fail.

## 7. JWE Creation Flow

High-level JWE creation process:

1. Determine the plaintext byte sequence to be protected.
2. Choose a supported **enc** and appropriate key policy.
3. Choose **alg** for each recipient. Generate a random CEK of the appropriate length or establish the CEK via direct/key agreement mode.
4. For each recipient, encrypt/wrap the CEK or perform key agreement per **alg**, producing the corresponding Encrypted Key. If the algorithm uses the CEK directly, the Encrypted Key is empty.
5. Generate an IV satisfying the size and requirements of **enc**.
6. Construct the Protected Header, unprotected regions, and AAD per the chosen serialization.
7. Compute the actual AAD per JWE rules.
8. Encrypt the plaintext with CEK, IV, and AAD using **enc**, producing ciphertext and tag.
9. Base64url-encode the byte values as specified and assemble the Compact or JSON Serialization.

In multi-recipient General JSON Serialization, key management is performed per recipient, while the plaintext is encrypted **once**. All recipients share the ciphertext, IV, tag, and Protected Header; each recipient has its own Encrypted Key. **enc** and parameters governing plaintext processing must be identical across all recipients.

```mermaid
flowchart TD
    P["Plaintext"] --> CEK["Generate or establish CEK"]
    CEK --> ENC["Encrypt plaintext with enc<br/>using IV and AAD"]
    ENC --> CT["Ciphertext + Authentication Tag"]
    CEK --> K1["Key management for recipient A<br/>per alg A"]
    CEK --> K2["Key management for recipient B<br/>per alg B"]
    K1 --> EK1["Encrypted Key A"]
    K2 --> EK2["Encrypted Key B"]
    CT --> OUT["JWE JSON General"]
    EK1 --> OUT
    EK2 --> OUT
```

## 8. JWE Decryption and Verification Flow

The recipient must not treat obtaining the CEK or partial decryption as sufficient. Structure, algorithms, keys, and the Authentication Tag must all be verified:

1. Parse the JWE according to the serialization permitted by the protocol: Compact, General JSON, or Flattened JSON.
2. Validate structure, base64url, JSON, and fields; for JSON, merge Protected Header, Shared Unprotected Header, and Per-Recipient Unprotected Header while rejecting duplicate parameter names.
3. Identify **alg** and **enc**, verifying that both are on the allowlist and compatible with the key/recipient.
4. Select the recipient and decryption key from trusted configuration. **kid** only assists lookup and does not decide the trusted key source.
5. Decrypt the Encrypted Key or perform key agreement/direct mode to determine the CEK.
6. Recompute the exact AAD from the Protected Header and **aad** field (if present).
7. Decrypt the ciphertext with CEK, IV, AAD, and tag. Release plaintext only when the tag verifies successfully.
8. If **zip** is present, decompress only after tag verification succeeds.
9. If the plaintext is a JWT, continue processing the JWT in the proper format and validate issuer, audience, expiration, token type, and application rules.

For multi-recipient JWEs, the application defines which recipients must succeed in decrypting. However, a JWE is valid when **at least one recipient** completes decryption and authentication successfully. A recipient lacking the proper key cannot derive plaintext solely from an Encrypted Key intended for another recipient.

```mermaid
flowchart TD
    A["Receive JWE"] --> B["Parse per serialization"]
    B --> C{"Compact / General / Flattened?"}
    C --> D["Merge headers and check<br/>no duplicate parameter names"]
    D --> E["Validate alg, enc, crit,<br/>and allowlist policy"]
    E --> F["Select recipient and trusted key"]
    F --> G["Recover CEK"]
    G --> H["Recompute AAD"]
    H --> I["Decrypt and verify tag"]
    I --> J{"Tag valid?"}
    J -->|No| R["Reject, do not release plaintext"]
    J -->|Yes| K["Decompress if declared"]
    K --> L["Return plaintext to processing layer"]
```

## 9. Practical Comparison: JWE Compact vs. JWE JSON

| Criterion | JWE Compact | JWE JSON |
| --- | --- | --- |
| Form | Single five-segment string | JSON object |
| Recipients | Exactly one recipient | One or more recipients |
| Header | Single Protected Header | Can split protected, shared unprotected, and per-recipient unprotected |
| Encrypted Key | Single value | One value per recipient |
| IV/ciphertext/tag | Single set | One set shared across recipients |
| Dedicated AAD | No separate field | Optional **aad** field |
| Compactness | Compact, suited for token transport | Verbose, JSON structured |
| URL-safe | Base64url Compact format | Not optimized for URLs |
| JWT per RFC 7519 | Usable as encrypted JWT | Not a JWT serialization defined by RFC 7519 |

**Choose Compact** when you need one recipient, a compact token string, and do not require JSON Serialization's extra headers/AAD.

**Choose JSON General** when you need to send the same encrypted plaintext to multiple recipients or explicitly represent per-recipient metadata.

**Choose JSON Flattened** when there is only one recipient, but the protocol requires a JSON object or needs JWE JSON-specific header/AAD fields.

The application must specify allowed serializations and supported features directly in its protocol. Do not accept every format automatically simply because all of them are JWE.

## 10. Relationship with JWT and Nested JWT

JWE can encrypt a JWT Claims Set or another JWT. However, distinguish **inner content** from **outer serialization**:

- If the plaintext is a JSON JWT Claims Set, JWE protects that content; the recipient must know the protocol expects a Claims Set plaintext.
- If the plaintext is a JWS Compact JWT, the outer JWE forms a **Nested JWT** following the sign-first, encrypt-second model.
- If a JWE JSON Serialization carries a JWT plaintext, the outer object remains a JWE JSON Serialization; it does not become an RFC 7519 Compact JWT.

Example Nested JWT flow:

```text
JWT Claims Set
    -> sign with JWS Compact
    -> JWS Compact becomes plaintext of JWE
    -> encrypt with JWE Compact for recipient
    -> outer Nested JWT has 5 segments
```

On the outer JWE, **cty: JWT** can indicate that the protected content is a nested JWT. The recipient must decrypt and verify the inner JWS layer before trusting the claims. **Successful JWE decryption does not independently authenticate the issuer identity of the inner JWS.**

JWE provides confidentiality and integrity of encrypted content, but does not by itself prove who created the JWE. Any party holding the recipient's public encryption key can generate a JWE that the recipient can decrypt. If issuer origin authentication is required, a JWS signature or another origin-authentication mechanism is needed.

## 11. Security and Operational Pitfalls to Avoid

### 11.1. Confusing alg with enc

**alg** determines how the CEK is created/established; **enc** determines how the plaintext is encrypted. Confusing the two roles can lead to misconfigured keys or incompatible decryption.

**Remediation:** enforce separate allowlists for **alg** and **enc**, and bind each key to its exact algorithm/purpose.

### 11.2. Trusting Shared Unprotected or Per-Recipient Unprotected Headers

These two regions are not protected by the Authentication Tag. Data there can be altered without causing ciphertext authentication to fail.

**Remediation:** use unprotected regions only for non-sensitive metadata; place parameters requiring protection in the Protected Header when permitted by the spec. Never use untrusted **kid**, URL, or metadata values to dynamically expand the trusted key set.

### 11.3. Failing to bind algorithms to keys

If a key is tried with multiple incompatible algorithms outside policy, an attacker can exploit processing differences or decryption errors.

**Remediation:** use algorithm allowlists, bind keys to a narrow set of algorithms, and reject JWEs using disallowed algorithms even if technically decryptable.

### 11.4. Leaking information through decryption errors

Differences in error messages, status codes, or processing time across Encrypted Key, padding, CEK, and Authentication Tag failures can create a chosen-ciphertext oracle.

**Remediation:** return uniform rejection errors externally, avoid releasing plaintext before tag validation, and follow algorithm-appropriate timing/oracle countermeasures.

### 11.5. Insecure CEK/IV generation

CEK and IV are critical cryptographic inputs. Weak randomness, reusing an IV in violation of algorithm requirements, or poor key management can break both confidentiality and integrity.

**Remediation:** generate CEKs/IVs with a cryptographic random source; adhere to **enc** nonce rules (especially for AES-GCM); protect CEKs, key-encryption keys, and private keys throughout their lifecycle.

### 11.6. Assuming multiple recipients get separate ciphertexts

In General JWE JSON Serialization, ciphertext, IV, and tag are shared; each recipient has its own key-management info to recover the same CEK. Any recipient able to recover the CEK can read the same plaintext.

**Remediation:** include only authorized recipients in the list; recognize that adding recipients expands who can read the content. If each recipient needs different content, create a separate JWE per content.

### 11.7. Confusing encryption with replay protection

JWE does not prevent a valid token from being copied and re-sent. Encrypted content can still be replayed within its validity window unless the application enforces controls.

**Remediation:** combine expiration checks, audience checks, message identifiers, and protocol-appropriate anti-replay mechanisms. Never treat a valid tag as proof of message freshness.

### 11.8. Compressing sensitive data without evaluation

**zip** can compress plaintext prior to encryption. Compressing secret data alongside adversary-controlled data risks length-based leakage; compressed data can also consume excessive resources on decompression.

**Remediation:** enable compression only when truly needed, protect **zip** in the Protected Header, enforce decompressed size limits, and evaluate side-channel risks in context.

## 12. Design and Verification Checklist

- [ ] Protocol explicitly specifies whether only Compact, General JSON, or Flattened JSON is accepted.
- [ ] **alg** and **enc** are on the allowed algorithms list and compatible with the key.
- [ ] With multiple recipients, all recipients share the same **enc** and content encryption parameters.
- [ ] Protected Header, Shared Unprotected Header, and Per-Recipient Unprotected Header share no duplicate parameter names.
- [ ] Security decisions do not rely on unprotected headers.
- [ ] Key sources and recipients are determined from trusted configuration; **kid** only assists lookup.
- [ ] CEK and IV are generated/established properly per algorithm; keys are protected with clear lifecycles.
- [ ] AAD is reconstructed accurately; both sides agree on exact AAD bytes.
- [ ] Plaintext is never released before Authentication Tag validation succeeds.
- [ ] Error handling creates no decryption oracle; size, recipient count, and processing resources are bounded.
- [ ] If plaintext is a JWT, validate structure, inner signature (if present), issuer, audience, timestamps, and intended usage.
- [ ] Anti-replay controls are present if required by business logic.

## 13. Self-Check Questions

**Question 1.** How many segments does JWE Compact have, and how many recipients does it support?

**Answer:** Five segments separated by four dots, supporting only a single recipient.

**Question 2.** How does General JWE JSON differ from Flattened?

**Answer:** General contains a **recipients** array with one element per recipient. Flattened drops that array and places a single recipient's **header** and **encrypted_key** at the top level.

**Question 3.** In General JWE JSON, do recipients have different ciphertexts?

**Answer:** No. Recipients share the Protected Header, IV, ciphertext, and tag; each recipient has its own Encrypted Key/key-management info.

**Question 4.** What are the roles of **alg** and **enc**?

**Answer:** **alg** specifies the algorithm for managing or establishing the CEK; **enc** specifies the algorithm for encrypting the plaintext with the CEK.

**Question 5.** Is AAD encrypted?

**Answer:** No. AAD is integrity-protected but not encrypted; altering AAD causes tag verification to fail.

**Question 6.** Does successful JWE decryption prove the issuer signed the content?

**Answer:** No. JWE protects encrypted content, not issuer identity. A JWS signature or other origin-authentication mechanism is required if needed.

**Question 7.** Why must plaintext never be released before verifying the Authentication Tag?

**Answer:** Because unauthenticated content may have been modified by an attacker; releasing plaintext before tag validation can leak data or create a decryption oracle.

## 14. Normative References

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): defines JWE Compact, General JSON, Flattened JSON, AAD, encryption/decryption workflows, and security considerations.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): defines key management algorithms and content encryption algorithms.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key and key set representation.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): specifies JWT Claims Set and JWT representation using Compact Serialization.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): guidance on secure JWT usage, algorithm control, and token context.

**Takeaway:** JWE Compact is a five-segment string for a single recipient. JWE JSON Serialization is a JSON object capable of supporting multiple recipients; General uses a **recipients** array, while Flattened places fields at the top level. All recipients in the same JWE JSON share the ciphertext, IV, tag, and content encryption algorithm; CEK management is handled individually per recipient. Always verify the Authentication Tag before using plaintext.
