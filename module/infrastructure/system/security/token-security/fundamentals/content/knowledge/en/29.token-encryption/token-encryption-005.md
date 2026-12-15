# Recipient and Key Agreement

## 1. Why Must Token Encryption Know Exactly *Who* Can Decrypt?

In the **Token encryption** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, the lesson **Recipient and Key Agreement** explains how a **JSON Web Encryption (JWE)** uses a key management algorithm so only authorized recipients can recover the **Content Encryption Key (CEK)** and decrypt the token.

Suppose an Authorization Server (AS) issues a JWT access token carrying claims intended solely for **Orders API**. Due to confidentiality requirements, AS must encrypt the token with JWE:

~~~text
Authorization Server                 Orders API
      |                                 |
      |-- knows Orders' public key ---->|
      |                                 |-- holds matching private key
      |
      |-- JWE(ciphertext, key metadata, ...)
      |-------------------------------->|
      |                                 |-- key agreement / unwrap CEK
      |                                 |-- decrypt + authenticate ciphertext
      |                                 |-- validate claims/authorization
~~~

JWE does not automatically know "Orders API" merely from a name string in the header. The sender must select the **recipient's key** from a trusted source following routing/token audience policy; the recipient must **hold the right private key or secret** and validate ciphertext plus all claims after decryption.

Suppose there are two APIs:

~~~text
Orders API:  recipient key R_orders
Billing API: recipient key R_billing

AS encrypts CEK for R_orders.

Orders API:
    holds private R_orders -> unwraps CEK -> reads claims.

Billing API:
    holds only private R_billing -> cannot unwrap CEK.
~~~

This limits who can **read encrypted contents** based on recipient keys. However, **being able to decrypt does not mean being permitted to process the request**: Orders API must still check `iss`, `aud`, `exp`, token type, scope, subject, and permissions on each order.

> **Principle:** *Recipient determines who can unlock the encryption layer; token audience and business authorization determine which API and resources the token may access.*

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **recipient**, **sender/originator**, **key agreement**, **key transport**, **key wrapping**, **content encryption**, and **authentication**.
2. Read JWE Compact/JSON Serialization structures and understand `alg`, `enc`, `kid`, `epk`, `apu`, `apv`, `encrypted_key`, `iv`, `ciphertext`, and `tag`.
3. Describe ECDH-ES: sender combines an ephemeral private key with recipient's static public key, recipient combines static private with ephemeral public; both derive a shared secret and run **Concat KDF**.
4. Distinguish `ECDH-ES` **direct agreement** from `ECDH-ES+A256KW` **agreement + wrapping**.
5. Explain when a JWE has **one** or **multiple recipients**, and why JSON General Serialization fits multiple recipients while Compact supports only one.
6. Compare ECDH-ES against `RSA-OAEP-256`, `dir`/shared symmetric secrets, and other CEK management algorithms.
7. Design recipient-key registries, key rotation, KMS/HSM, public-key provenance protection, and disallowed-algorithm enforcement.
8. Distinguish **content confidentiality** from **issuer origin authentication** in JWT/OIDC/OAuth 2.0; never mistake JWE for a JWS signature.
9. Test Java/JWE configurations and failure modes: invalid curves, wrong recipients, stale keys, cross-tenant access, or decryption oracles.

## 2. Roles and Key Layers in JWE

### 2.1. Who Is the Originator, Who Is the Recipient?

- **Originator/sender:** the party creating the JWE message, e.g., AS issuing an encrypted JWT for Orders API.
- **Recipient:** the party intended to decrypt the message, e.g., Orders API or a Relying Party (RP) receiving an encrypted OIDC ID token.
- **Recipient public key:** public key registered/distributed by the recipient over a trusted channel for the sender's use.
- **Recipient private key:** secret accessible only to the recipient or the recipient's KMS/HSM.
- **CEK:** symmetric key used for the content encryption algorithm `enc`.
- **Key Management Algorithm (`alg`):** mechanism that establishes, agrees upon, transports, or wraps the CEK so the right recipient can unlock it.
- **Content Encryption Algorithm (`enc`):** algorithm that encrypts content and verifies integrity, e.g., `A256GCM`.

### 2.2. Two Independent Steps: Managing the CEK and Encrypting Claims

~~~text
                      KEY MANAGEMENT (alg)
               +--------------------------------+
Recipient key ->| Agreement / wrap / transport   |-> CEK for recipient
               +--------------------------------+
                                                  |
                                                  v
                      CONTENT ENCRYPTION (enc)
               +--------------------------------+
Claims bytes ->| AEAD Encrypt with CEK           |-> ciphertext + tag
               +--------------------------------+
~~~

Example JWE header:

~~~json
{
  "alg": "ECDH-ES+A256KW",
  "enc": "A256GCM",
  "kid": "orders-enc-2026-11"
}
~~~

- `ECDH-ES+A256KW`: ECDH establishes a key-wrapping key; AES Key Wrap wraps the CEK.
- `A256GCM`: uses the 256-bit CEK to encrypt and authenticate the **content**.
- `kid`: hints key selection within a **trusted recipient key set**; not proof of a trusted sender.

**Do not equate `alg` with `enc`.** Changing `A256GCM` does not switch from ECDH to RSA; changing `ECDH-ES+A256KW` does not make AES-GCM stronger by itself.

### 2.3. Key Agreement Differs from Key Transport

| Mechanism | JOSE Example | How the CEK Is Handled |
|---|---|---|
| **Direct key agreement** | `ECDH-ES` | Sender/recipient derive the **CEK** from ECDH + KDF |
| **Agreement + key wrapping** | `ECDH-ES+A256KW` | Both parties derive a **KEK**; random CEK is wrapped with the KEK |
| **Key encryption / transport** | `RSA-OAEP-256` | Sender generates CEK then encrypts CEK using recipient's RSA public key |
| **Symmetric key wrap** | `A256KW` | CEK is wrapped with a securely distributed shared symmetric KEK |
| **Direct shared symmetric** | `dir` | Pre-shared secret acts directly as CEK per algorithm rules |

A token **cannot be decrypted** merely because the receiver recognizes `alg`/`enc`; they need the right key material and must process all parameters correctly.

### 2.4. A Recipient Can Be a *Service*, Not Necessarily a User

In token security, recipients are usually:

- A **Resource Server** needing to read encrypted JWT access tokens.
- An **OIDC client/Relying Party** needing to read encrypted ID tokens per registration.
- A **BFF** holding the private decryption key while the browser holds only an HTTP session cookie.
- A **Gateway** explicitly authorized by architecture to decrypt.
- A **workload/service account** with an HSM key to handle confidential claims.

Do not assume end users hold private keys to open JWEs, and never ship private decryption keys into an SPA/browser merely to decrypt tokens on the frontend when architecture requires server-side confidentiality.

## 3. What Does a JWE Look Like?

### 3.1. JWE Compact Serialization Has Five Components

~~~text
BASE64URL(protected header)
    .
BASE64URL(encrypted key)
    .
BASE64URL(iv)
    .
BASE64URL(ciphertext)
    .
BASE64URL(authentication tag)
~~~

**Shape example**, not a real token:

~~~text
<PROTECTED_HEADER_B64>.<ENCRYPTED_KEY_B64>.<IV_B64>.<CIPHERTEXT_B64>.<TAG_B64>
~~~

The second segment **can be empty** in direct key agreement `ECDH-ES` or `dir`, because no wrapped CEK is transported in that field.

**One JWE Compact does not support multiple recipients.** JWE General JSON Serialization provides a `recipients` array to express multiple recipient-specific encrypted keys (RFC 7516, Sections 7.1–7.2).

### 3.2. JWE Compact and JWS Compact Are Easily Confused

~~~text
JWS Compact:  header.payload.signature
                3 segments

JWE Compact:  protected.encrypted_key.iv.ciphertext.tag
                5 segments
~~~

Counting segments **is only a format hint**, not proof that a token is valid or issued by the right AS. The decrypted JWT may require verifying an **inner JWS** if the profile uses nested JWTs.

### 3.3. The Protected Header Holds Parameters Needed for Processing

Example header for a recipient with a P-256 EC key:

~~~json
{
  "alg": "ECDH-ES+A256KW",
  "enc": "A256GCM",
  "kid": "orders-key-v4",
  "epk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<EPHEMERAL_PUBLIC_X>",
    "y": "<EPHEMERAL_PUBLIC_Y>"
  }
}
~~~

The header is JSON before being Base64url-encoded into the protected header. `epk` is **public**, and **must not** hold an ephemeral private key such as field `d`; `kid` helps the recipient find the right private key in the registry.

Do not misrecord `epk` as "the sender's long-term public key": it is an **ephemeral public key generated for this key agreement operation**, normally changing on every encryption.

### 3.4. `encrypted_key` and `ciphertext` Are Different

With `ECDH-ES+A256KW`:

~~~text
encrypted_key = Wrap(KEK, CEK)
ciphertext    = Encrypt_A256GCM(CEK, plaintext)
tag           = Authentication tag of A256GCM
~~~

With direct `ECDH-ES`:

~~~text
CEK           = ConcatKDF(ECDH shared secret, info for enc)
encrypted_key = empty
ciphertext    = Encrypt_A256GCM(CEK, plaintext)
~~~

Do not use the AES-GCM authentication tag to "prove AS is the sender": the tag proves integrity under the CEK, whereas **who is allowed to create messages and who issued the token** are independent sender-authentication and token-claims checks.

## 4. Recipient Is Not `aud`: Two Distinct Security Boundaries

Suppose Orders API holds private key `R_orders_private`, and Billing API holds `R_billing_private`.

**Recipient binding:**

~~~text
JWE is encrypted for R_orders_public.
Only a party controlling R_orders_private can unlock the CEK layer
(assuming key material is uncompromised and algorithms are used properly).
~~~

**Audience binding:**

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": ["https://orders.example.com"],
  "scope": "orders:read",
  "exp": 1893495600
}
~~~

`aud` is the claim naming the intended recipient/resource audience **in token semantics**. The public key used for JWE is the **cryptographic decryption recipient**. A party may be able to decrypt yet **not be a valid audience** for the contents.

### 4.1. Right and Wrong Cases

| Scenario | Can Unlock CEK? | Should Accept Access Token? |
|---|---|---|
| Orders holds private R_orders, `aud=Orders` | Possibly | Only if signature/claims/permissions are also valid |
| Orders holds private R_orders, `aud=Billing` | Possibly | **No**: wrong audience |
| Billing holds only R_billing, JWE encrypted for Orders | Normally no | No |
| Gateway holds both R_orders and R_billing | Can unlock both | Must enforce audience and downstream security boundary |
| Attacker compromises R_orders_private | Can unlock Orders JWEs | Does not gain permission to sign valid tokens or access resources directly |

Designing a **shared decryption key** for both Orders and Billing lets both services read each other's tokens. If isolation is a security requirement, **separate recipient keys** rather than relying solely on `aud` inside tokens.

### 4.2. Never Treat `kid` as Authorization

`kid=orders-key-v4` is merely a **key identifier** parsed from the JOSE header. The recipient must still:

1. Map `kid` **within a known key registry matching the right tenant/issuer/context**.
2. Check allowed `alg`, `enc`, curve, key use, and key lifecycle status.
3. Never let a caller try private keys of other tenants to test decryption.
4. Return results only to authorized services/users after validating the token.

`kid` in an unverified token **must never be used to fetch arbitrary JWK URLs or access every private key in KMS**.

## 5. ECDH-ES: Two Parties Agree on a Shared Secret Without Sending Private Keys

**ECDH-ES (Elliptic Curve Diffie–Hellman Ephemeral Static)** is a key agreement mechanism defined in **RFC 7518, Section 4.6** and extended to curves like X25519 by **RFC 8037**.

### 5.1. Which Keys Are Used?

The **Recipient** (Orders API) holds a *static* keypair:

~~~text
R_private:  long-term private key, protected at Orders/KMS/HSM.
R_public:   registered public key, known to AS for encryption.
~~~

The **Sender** (AS) generates a fresh *ephemeral* keypair for **each key agreement operation**:

~~~text
E_private:  ephemeral private key, used only transiently during encryption.
E_public:   ephemeral public key, placed in JWE header `epk`.
~~~

Conceptual math:

~~~text
AS:
    shared secret Z = ECDH(E_private, R_public)

Orders API:
    shared secret Z = ECDH(R_private, E_public)

Mathematically:
    both parties obtain the same Z when keys/curve/parameters match.
~~~

Neither party sends its private key over the network. `epk` is **public** and travels inside the JWE.

### 5.2. ECDH-ES Flow Diagram

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant K as Trusted recipient registry
    participant RS as Orders API
    AS->>K: Fetch R_public for right audience/recipient
    K-->>AS: R_public + keyId + policy
    AS->>AS: Generate fresh E_private/E_public
    AS->>AS: Z = ECDH(E_private, R_public)
    AS->>AS: CEK or KEK = ConcatKDF(Z, JOSE parameters)
    AS->>AS: Encrypt content with CEK
    AS-->>RS: JWE with protected header, epk, ciphertext, tag
    RS->>RS: Lookup trusted private R_private
    RS->>RS: Z = ECDH(R_private, E_public)
    RS->>RS: Derive CEK or KEK, decrypt + verify tag
    RS->>RS: Verify signed issuer/token claims + policy
~~~

**ECDH yields a shared secret, not direct payload encryption.** The CEK/KEK must be derived via **Concat KDF**, then used with the agreed JWE algorithm.

### 5.3. Concat KDF: Never Use Raw ECDH Z Directly

Per RFC 7518, ECDH-ES in JOSE uses **Concat KDF with SHA-256**. The KDF takes the shared secret Z and context fields including:

- **AlgorithmID:** the `enc` name in direct mode; the `alg` name in key wrapping mode.
- **PartyUInfo:** originator metadata from `apu` (if present).
- **PartyVInfo:** recipient metadata from `apv` (if present).
- **SuppPubInfo:** length in bits of the key to derive.
- **SuppPrivInfo:** typically empty in the relevant JOSE profile.

Conceptual form:

~~~text
Derived key = ConcatKDF_SHA256(
    Z,
    AlgorithmID,
    PartyUInfo,
    PartyVInfo,
    keyLengthBits
)
~~~

The snippet above **is not copy-paste implementation code**; RFC 7518 specifies exact length prefixing and byte encoding. Replacing `ConcatKDF` with `SHA256(Z)` or a generic HKDF lacking proper JOSE context breaks interoperability and key separation.

**Use a vetted JOSE library**, never hand-rolling Concat KDF/ECDH in application code just because the output "looks like 32 bytes."

### 5.4. What Does the Ephemeral Key Achieve?

The AS generates a **fresh E_private/E_public** for every key agreement operation, avoiding reuse of a static sender key in ECDH-ES and complying with RFC 7518.

This **does not mean JWE ECDH-ES provides full forward secrecy**. If one day the **recipient static private key R_private is compromised**, an attacker holding old JWEs with `epk` can recompute the shared secret Z and decrypt captured ciphertexts under those conditions.

~~~text
Old JWE contains E_public in epk.
Later R_private is compromised.
Attacker computes ECDH(R_private, E_public) -> Z.
Attacker derives CEK/KEK from public JOSE params.
=> Confidentiality of previously stored JWEs can be broken.
~~~

Hence protecting the recipient private key, limiting ciphertext storage, rotation/re-encryption, and short data lifetimes remain essential. Never promise "ephemeral sender keys keep all historical JWEs confidential if the recipient key leaks."

### 5.5. Direct ECDH Does Not Authenticate the Sender

The recipient holds R_public, and that public key **may be distributed to many authorized senders**. Anyone holding R_public can generate an ephemeral key, compute the matching ECDH shared secret, and build a **decryptable JWE** for Orders API.

That proves **recipient decryptability**, not "AS issued the JWT":

~~~text
Attacker knows Orders API public key.
Attacker crafts JWE containing {"sub":"admin"}.
Orders API decrypts it and AEAD tag passes.

If Orders API trusts claims immediately: DANGEROUS.
~~~

To authenticate the issuer, place a **signed JWT (JWS) inside the encrypted JWE** and verify its JWS signature, or use an independent mechanism mandated by a trusted profile. **JWE encryption/authentication tags do not replace token-issuance signature verification.**

## 6. Direct `ECDH-ES` Agreement: CEK Derived Directly

With:

~~~json
{
  "alg": "ECDH-ES",
  "enc": "A256GCM",
  "kid": "orders-enc-v4",
  "epk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<EPHEMERAL_X>",
    "y": "<EPHEMERAL_Y>"
  }
}
~~~

the Concat KDF output is a **256-bit CEK** because `enc=A256GCM` requires a matching CEK. The sender does not generate a separate CEK and wrap it; instead:

~~~text
Z = ECDH(E_private, R_public)

CEK = ConcatKDF(Z,
                AlgorithmID="A256GCM",
                keyLength=256 bits,
                PartyUInfo/PartyVInfo)

IV = fresh IV matching A256GCM
ciphertext, tag = AEAD_Encrypt(CEK, IV, plaintext, AAD)

JWE encrypted_key = empty
~~~

### 6.1. Why Is the Second Segment Empty?

JWE Compact:

~~~text
protected-header..iv.ciphertext.tag
                  ^^
               empty encrypted_key
~~~

No CEK appears wrapped by a KEK; both parties **independently derive** the same CEK from ECDH/KDF.

**Do not confuse an empty string with an empty CEK.** The actual derived CEK has the length required by the algorithm, while the serialized `encrypted_key` segment is empty per direct key agreement mode.

### 6.2. Conditions That Must Hold

1. Recipient holds the private key matching `kid`/permitted key material.
2. `epk` is valid, on the right curve, is a public key, and passes validation.
3. Recipient computes ECDH and Concat KDF per the RFC.
4. `enc` matches the CEK length.
5. `iv`, protected header/AAD, and tag are verified.
6. Plaintext after decryption must still pass **issuer/claim validation** if it is a token.

### 6.3. Use Cases

Direct `ECDH-ES` fits **a single recipient** per profile/library support without extra key wrapping. Yet when you want **one ciphertext shared across multiple recipients**, direct agreement is awkward because the derived CEK depends on each recipient. In that case, **agreement + key wrapping** with a shared CEK is normally chosen.

## 7. `ECDH-ES+A256KW`: Agree on KEK, Wrap CEK

In this mode, AS generates a **random CEK** to encrypt content, while ECDH + Concat KDF derives a recipient-specific **Key Encryption Key (KEK)** to wrap the CEK.

~~~json
{
  "alg": "ECDH-ES+A256KW",
  "enc": "A256GCM",
  "kid": "orders-enc-v4",
  "epk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<EPHEMERAL_X>",
    "y": "<EPHEMERAL_Y>"
  }
}
~~~

### 7.1. Sender Sequence

~~~text
1. Generate random CEK, length = 256 bits for A256GCM.
2. Generate fresh ephemeral EC keypair E.
3. Z = ECDH(E_private, R_public).
4. KEK = ConcatKDF(Z,
                   AlgorithmID="ECDH-ES+A256KW",
                   keyLength=256 bits,
                   PartyUInfo/PartyVInfo).
5. encrypted_key = AES-KW-Wrap(KEK, CEK).
6. ciphertext, tag = A256GCM_Encrypt(CEK, plaintext, AAD, IV).
7. Serialize JWE with `epk`, encrypted_key, iv, ciphertext, tag.
~~~

### 7.2. Recipient Sequence

~~~text
1. Parse + validate JWE structure, allowed alg/enc/header.
2. Select right private R_private from trusted recipient registry.
3. Verify E_public/epk matches curve and public-key validity.
4. Z = ECDH(R_private, E_public).
5. KEK = same ConcatKDF with AlgorithmID, apu, apv, key length.
6. CEK = AES-KW-Unwrap(KEK, encrypted_key).
7. plaintext = A256GCM_Decrypt(CEK, iv, ciphertext, AAD, tag).
8. Validate signed issuer, audience, expiry, scope, business policy.
~~~

### 7.3. Comparing Direct and Wrapping

| Property | `ECDH-ES` | `ECDH-ES+A256KW` |
|---|---|---|
| KDF output | CEK directly | 256-bit KEK |
| AlgorithmID in KDF | `enc` (e.g., `A256GCM`) | `alg` (`ECDH-ES+A256KW`) |
| Sender generates independent random CEK? | No, CEK is derived | Yes |
| `encrypted_key` field | Empty | AES-KW wrapped CEK |
| Fits multi-recipient with shared ciphertext? | Not a natural fit | Better fit when each recipient has wrapped CEK |
| Requires ECDH recipient key? | Yes | Yes |
| Requires separate sender identity check? | Yes | Yes |

**`A256KW` in `alg` is AES Key Wrap for the CEK, not `A256GCM` for plaintext encryption.** The two algorithms have distinct purposes.

### 7.4. Why Does This Approach Fit Multiple Recipients?

The sender can:

~~~text
Generate CEK C (once)                --> Encrypt plaintext (once)
             |
             +--> Wrap C for Orders with KEK_Orders
             |
             +--> Wrap C for Billing with KEK_Billing
             |
             +--> Wrap C for Audit with KEK_Audit
~~~

JWE General JSON Serialization carries **one ciphertext/tag** and multiple recipient-specific wrapped CEKs. Each recipient unwraps the **shared CEK C** using its own private key.

This means **every recipient given the CEK reads the exact same plaintext**, rather than each recipient seeing only a subset of claims.

## 8. `epk`, `apu`, `apv`, `kid`, and Headers to Understand Properly

### 8.1. `epk` Holds the Ephemeral Public Key

A JWE using ECDH-ES **must** include `epk`, and the receiver must understand/process that parameter per RFC 7518.

~~~json
{
  "epk": {
    "kty": "OKP",
    "crv": "X25519",
    "x": "<EPHEMERAL_PUBLIC_X25519_BASE64URL>"
  }
}
~~~

With `crv=X25519`, this is an **OKP** JWK per RFC 8037, not `kty=EC`, and has no P-256 `x/y` coordinate pair.

**Never send** an ephemeral private key or recipient private key inside `epk`; if the header contains `d` or private-key parameters, the validator must reject per profile.

### 8.2. `apu`: Agreement PartyUInfo

`apu` is optional base64url-encoded metadata about the originator in the key derivation context:

~~~json
{
  "apu": "c2VuZGVyLUE"
}
~~~

This is Base64url of the example "sender-A," **not a sender signature**. An attacker crafting a JWE can put any `apu` value they choose, so never treat `apu` as proof of **sender authentication** or token-issuing authority.

### 8.3. `apv`: Agreement PartyVInfo

`apv` is optional base64url-encoded metadata about the recipient; if present, both sides must process it identically in the KDF:

~~~json
{
  "apv": "b3JkZXJzLWFwaQ"
}
~~~

This example decodes to "orders-api." It is **KDF context**, not a substitute for recipient key selection or the JWT `aud` claim.

### 8.4. Never Turn `apu`/`apv` into Authorization

| Value | Used To | Must Never Be Inferred |
|---|---|---|
| `epk` | Ephemeral public key so recipient computes ECDH | Sender is authenticated |
| `apu` | KDF PartyUInfo | AS definitely issued the token |
| `apv` | KDF PartyVInfo | Token is permitted at that audience |
| `kid` | Find candidate recipient key in trusted set | Caller has access to that private key |
| `alg` | How CEK is created/transported/wrapped | Plaintext is safe if `enc` is wrong |
| `enc` | Content encryption algorithm | Any recipient key has permission to open |

If a client sends `apv=admin`, that does not grant an admin role. If it sends a `kid` of another tenant, the key resolver must block cross-tenant access before trying private keys.

### 8.5. Protected vs Unprotected JOSE Headers

In **JWE JSON Serialization**, headers can comprise:

- **Protected header:** bound by the JWE authentication tag.
- **Shared unprotected header:** shared across recipients without integrity protection.
- **Per-recipient unprotected header:** specific to a recipient without integrity protection.

Header parameter names across all three locations must be **disjoint** per RFC 7516. For parameters impacting security decisions, prefer placing them in the **protected header when the profile allows**, while noting that per-recipient headers in General JSON commonly supply per-recipient key/algorithm selection.

**Never allow unprotected headers to override security policy**, or treat a `kid` in an unprotected header as proof the sender is authorized to issue tokens.

## 9. One or Multiple Recipients in JWE JSON Serialization?

JWE defines three important serializations:

| Representation | Recipient Count | Characteristics |
|---|---:|---|
| **Compact JWE** | One | Five dot-separated segments; convenient in HTTP/token fields |
| **Flattened JSON JWE** | One | JSON object with `header` and `encrypted_key` at top level |
| **General JSON JWE** | One or more | `recipients` array, each entry with its own header and encrypted key |

**General JSON** does not mean each recipient reads a different plaintext slice. All authorized recipients unlock **the same CEK and the same ciphertext**. This is a decisive factor when sending tokens with personal info or privileges.

### 9.1. Diagram: Encrypt Once, Wrap CEK Multiple Times

~~~mermaid
flowchart TD
    P[Plaintext token / claims] --> E[A256GCM encrypt with CEK C]
    C[Randomly generated CEK C] --> E
    C --> W1[ECDH + KEK Orders, AES-KW wrap C]
    C --> W2[ECDH + KEK Billing, AES-KW wrap C]
    C --> W3[ECDH + KEK Audit, AES-KW wrap C]
    E --> S[Shared IV + ciphertext + tag]
    W1 --> J[JWE General JSON]
    W2 --> J
    W3 --> J
    S --> J
~~~

This works well when **all recipients genuinely are allowed to read the exact same content**. If Orders only needs `orders:read` and Billing may read only other fields, **create two separate payloads/tokens** instead of sending one ciphertext holding all data to both and hoping each ignores what it shouldn't access.

### 9.2. Shape of a Multi-Recipient JWE General JSON

~~~json
{
  "protected": "<BASE64URL_OF_PROTECTED_HEADER_ENC_A256GCM>",
  "recipients": [
    {
      "header": {
        "alg": "ECDH-ES+A256KW",
        "kid": "orders-enc-v4",
        "epk": {
          "kty": "EC",
          "crv": "P-256",
          "x": "<EPK_ORDERS_X>",
          "y": "<EPK_ORDERS_Y>"
        }
      },
      "encrypted_key": "<WRAPPED_CEK_FOR_ORDERS>"
    },
    {
      "header": {
        "alg": "ECDH-ES+A256KW",
        "kid": "billing-enc-v9",
        "epk": {
          "kty": "EC",
          "crv": "P-256",
          "x": "<EPK_BILLING_X>",
          "y": "<EPK_BILLING_Y>"
        }
      },
      "encrypted_key": "<WRAPPED_CEK_FOR_BILLING>"
    }
  ],
  "iv": "<BASE64URL_IV>",
  "ciphertext": "<BASE64URL_SHARED_CIPHERTEXT>",
  "tag": "<BASE64URL_AUTHENTICATION_TAG>"
}
~~~

**This is an illustrative structure, not a decryptable JWE**: `protected`, keys, IV, wrapped CEKs, ciphertext, and tag are placeholders. In real implementations, `protected` is the Base64url of a valid protected header carrying `enc=A256GCM`; JOSE Header union rules, duplicate parameter checks, and AAD processing must be handled by the library.

Note: `header` inside each recipient is a **Per-Recipient Unprotected Header** in RFC 7516, not integrity-protected like the protected header. Never base critical authorization decisions solely on that header. Tampering typically causes key agreement/AEAD verification to fail, yet that still does not turn the header into an assertion of sender identity.

### 9.3. Using an Ephemeral Public Key per Recipient

For ECDH-ES, a fresh ephemeral keypair is required for each key agreement operation. When wrapping the CEK for Orders and Billing, the sender can generate a **separate ephemeral keypair for each agreement** and supply the corresponding `epk` in each per-recipient header.

~~~text
Orders:
    E_orders_private + R_orders_public -> Z_orders -> KEK_orders.

Billing:
    E_billing_private + R_billing_public -> Z_billing -> KEK_billing.

CEK C:
    same CEK wrapped independently by both KEKs.
~~~

Do not carelessly reuse ephemeral private keys to "optimize performance"; follow library and standard requirements.

### 9.4. Recipient Mismatch and the No-Key-Mixing Rule

If Orders holds only `R_orders_private`, attempting to unwrap `encrypted_key` meant for Billing must fail. An implementation must never try **every tenant's private key** to see which decrypts if doing so crosses access boundaries.

Recommendations:

1. Determine **expected issuer, tenant, and recipient service** from trusted request context.
2. Select the **allowed recipient key set** from that context.
3. Use `kid` as a key hint **within that allowed set**, never letting the token choose the key set.
4. Cap the number of recipients/keys tried; prevent DoS when payloads list thousands of recipient entries.
5. Never reveal key existence or details like "tenant B's key decrypted cleanly" to unauthenticated callers.

### 9.5. Does Multi-Recipient "Broadcast" an Access Token?

Cryptographically, multiple recipients can read the same plaintext. Yet **OAuth resource audiences** may differ:

~~~text
One JWE plaintext:
    aud = Orders

Recipients:
    Orders, Billing
~~~

Billing can decrypt if it has a wrapped CEK, **yet must reject** because `aud` excludes Billing. Making a token valid for multiple resource servers requires **explicit AS-issued audience/scope/token profiles**, plus assessing token replay/confused-deputy risks. Never add Billing as a recipient to quietly expand permissions.

### 9.6. Adding a Recipient After JWE Issuance

At the data level, adding a recipient requires holding the CEK or privileged re-wrapping capability. **Anyone holding the CEK can unlock the plaintext and potentially add new recipient entries** per profile; thus CEK access equates to granting content access.

Never let a service holding a private key unilaterally add unapproved recipients. If sharing scope must expand, use a **new authorization decision, audit trail, and trusted re-encryption/rewrapping workflow**.

## 10. Sender Authentication: JWE Does Not Replace JWS

### 10.1. Anyone Can Encrypt to a Public Recipient Key

If Orders API publishes `R_orders_public`, any party obtaining that public key can craft a JWE for Orders to open. This is very convenient because **senders need no private key**, yet it also means:

~~~text
Valid JWE AEAD tag
    => ciphertext was not modified under the matching CEK.

JWE decrypts successfully
    => recipient can unlock the contents.

JWE decrypts successfully
    != token validly issued by AS.
~~~

Even with `ECDH-ES+A256KW`, key agreement using an **ephemeral sender key** does not authenticate a long-term sender. `apu` is merely KDF context, not a signature.

### 10.2. Sign Then Encrypt for JWTs Requiring Origin Protection

A commonly used pattern for **nested JWTs**:

~~~text
AS:
    JWT Claims
        |
        v
    JWS = Sign(AS_private_signing_key, claims)
        |
        v
    JWE = Encrypt(Recipient_public_key, JWS)
        |
        v
    Recipient
        |
        v
    Decrypt JWE
        |
        v
    Verify inner JWS signature + issuer + aud + exp + scope
        |
        v
    Business authorization
~~~

For nested JWTs, the outer JWE typically uses header `cty: "JWT"` per profile to denote the payload is another JWT. The system must still verify the **inner signed token** and issuer key from an independent trust source.

### 10.3. Why Does Order Matter?

**Sign then encrypt** enables:

- The receiver opens ciphertext, knowing claims were not altered thanks to AEAD.
- The receiver checks JWS to authenticate that the issuer signed the claims.
- JWS contents are hidden from transit observers seeing only outer ciphertext.

However, if an application **decrypts and skips verifying JWS**, encryption only hides content without authenticating the issuer.

Other architectures/profiles may use external authentication mechanisms, yet must document trust boundaries clearly. Do not assume all JWEs contain an inner JWS; **JWE does not require nesting a JWS**, and the application profile governs the requirement.

### 10.4. Distinguishing JWE Integrity from OAuth Authorization

After decrypting, the API must still verify:

- `iss`: trusted configured Authorization Server.
- `aud`: resource/API allowed to accept the token.
- `exp`, `nbf`, `iat`: valid lifetime, leeway, and token lifetime policy.
- `typ`/token profile: exact access token, not an ID token or refresh token.
- `scope`/permissions: granted privileges.
- `sub`, `client_id`, actor/subject when using token exchange.
- Tenant, resource owner, action, and current business policies.
- Revocation/key trust when the token/grant/session has been revoked.

**Never let a successfully decrypted JWE turn directly into a trusted `Authentication` in Spring Security without verifying the exact token profile.**

### 10.5. Cases Where JWE Is Unnecessary

A system needing only proof that a token was not modified, **without hiding claims from the token holder**, can use signed JWT/JWS instead of JWE. Tokens remain sensitive as bearer credentials, yet **JWE encryption does not cure token leakage** and adds private decryption key distribution complexity.

If the AS wants claims completely unreadable to clients and the RS checks state online, **opaque tokens + introspection** are an alternative. Base the decision on threat model, latency, revocation needs, and data minimization rather than "JWE is always better than JWT."

## 11. Selecting Curves and Validating Public Keys in ECDH

### 11.1. P-256 and X25519 Use Different Key Representations

**P-256** in JWK typically looks like:

~~~json
{
  "kty": "EC",
  "crv": "P-256",
  "x": "<BASE64URL_X>",
  "y": "<BASE64URL_Y>"
}
~~~

**X25519** per RFC 8037:

~~~json
{
  "kty": "OKP",
  "crv": "X25519",
  "x": "<BASE64URL_32_BYTE_PUBLIC_KEY>"
}
~~~

Never use `kty=EC`, `y`, or `Ed25519` signing keys for ECDH/X25519. **Ed25519 is for signatures, X25519 is for key agreement**; key types/curves/purposes must never be swapped even though both belong to the CFRG family.

### 11.2. The Receiver Must Validate `epk`

Minimum controls per algorithm and library:

1. `epk` is present, parseable, and contains public key material only.
2. `kty`/`crv` is in the allowlist and matches the recipient's private key type.
3. EC point is valid on the approved curve; never accept arbitrary points.
4. For X25519, use an implementation that properly handles invalid/low-order public values and checks for meaningless shared secrets like all-zero per library/curve guidance.
5. Reject mismatched key lengths, coordinates, or parameter encodings.
6. Never downgrade from a strong curve to a legacy curve requested by an untrusted token.
7. Never allow key-validation errors to leak private key material or cryptographic oracle details.

**Never self-implement point validation, ECDH, or Concat KDF.** Use a JOSE/crypto provider with full curve support tested against malformed public key fixtures.

### 11.3. Curve Negotiation Must Be Preconfigured

Example receiver policy:

~~~yaml
# Illustrative application config, not a Spring default.
recipient:
  id: orders-api
  allowed_key_agreement_algorithms:
    - ECDH-ES+A256KW
  allowed_content_encryption_algorithms:
    - A256GCM
  allowed_recipient_curves:
    - P-256
    - X25519
  require_signed_nested_jwt: true
~~~

Enable only **curves genuinely supported by your JWE library, KMS/HSM, and platform**; never assume a Java `KeyAgreement` provider supports every JOSE curve and serialization.

### 11.4. Static Recipient Private Key Compromise

If `R_orders_private` leaks:

~~~text
Attacker can decrypt both previously recorded JWEs and new JWEs
encrypted for the same key, provided they hold the ciphertexts/epk.
~~~

Rotating to `R_orders_v5` **does not make older v4 ciphertexts confidential again**. You must:

- Revoke/block legacy private key privileges and assess exposed data.
- Update registry/JWKS with recipient public key v5.
- Switch senders to encrypt under key v5.
- Handle stored v4 ciphertexts (re-encrypt/rewrap if needed for active data/tokens).
- Audit other recipients sharing key material or compromised HSM roles.

Never call changing `kid` while keeping identical public/private key bytes a key rotation.

## 12. Comparing ECDH-ES with `RSA-OAEP-256`, `dir`, and AES-KW

### 12.1. RSA-OAEP: Key Transport, Not Key Agreement

With `alg=RSA-OAEP-256`, the sender generates a CEK and **encrypts the CEK** with the recipient's RSA public key; the recipient uses its RSA private key to recover the CEK:

~~~text
CEK = random content-encryption key
encrypted_key = RSA-OAEP-256-Encrypt(R_public, CEK)
ciphertext = A256GCM-Encrypt(CEK, plaintext)
~~~

Unlike ECDH:

- RSA-OAEP does not derive a shared secret Z from two Diffie–Hellman keypairs.
- JWE `encrypted_key` carries the RSA-encrypted CEK.
- OAEP parameters, key length, padding/oracle mitigations, and legacy `RSA1_5` restrictions must be reviewed.

**Do not choose `RSA1_5` for "easy compatibility"** when safer RSA-OAEP profiles exist; JWT/JWE libraries must block padding-oracle and downgrade paths.

### 12.2. `dir`: Using a Shared Symmetric CEK Directly

With `alg=dir`, sender and recipient already share a **shared symmetric key**, which serves directly as the CEK for `enc`:

~~~json
{
  "alg": "dir",
  "enc": "A256GCM"
}
~~~

There is no ECDH ephemeral key or RSA-encrypted CEK. Key distribution must have occurred over a separate trusted channel beforehand. `dir` can be simple within a single trust domain, yet a shared secret widens who can decrypt **and create valid ciphertexts**, complicating sender authentication.

### 12.3. Standalone `A256KW`

With `alg=A256KW`, sender and recipient use a **shared symmetric KEK** to wrap a random CEK. No ECDH agreement occurs in this operation:

~~~text
Pre-shared KEK K
Random CEK C
encrypted_key = AES-KeyWrap(K, C)
~~~

This differs from `ECDH-ES+A256KW`, where the KEK is **derived from ECDH + KDF for that agreement**, rather than a pre-shared static KEK.

### 12.4. Comparison Table

| `alg` | Sender Must Know | Recipient Must Hold | `encrypted_key` | Considerations |
|---|---|---|---|---|
| `ECDH-ES` | Recipient public key | Recipient private key | Empty | Direct agreement; single recipient |
| `ECDH-ES+A256KW` | Recipient public key | Recipient private key | Wrapped CEK | Useful for multiple recipients |
| `RSA-OAEP-256` | Recipient RSA public key | RSA private key | RSA-encrypted CEK | Key transport; proper OAEP needed |
| `A256KW` | Shared KEK | Shared KEK | Wrapped CEK | Pre-shared secret required |
| `dir` | Shared CEK | Shared CEK | Empty | Direct shared key; strict secret governance |

All must pair with an allowed `enc`, verify ciphertext/tag, and authenticate the issuer/token profile. **Never select algorithms unrestrictedly from token headers**; sender and recipient must rely on trusted security policies and capability negotiation.

## 13. Recipient-Key Registry: How Does AS Know Which Key to Encrypt For?

JWE is secure only if the sender retrieves the **exact public key of the real recipient**, not an attacker's public key substituted into a request.

### 13.1. A Trusted Configuration

~~~text
Trusted Recipient Registry
    recipientId: orders-api
    tenantId: tenant-a
    expectedAudience: https://orders.example.com
    publicKeyFingerprint: F_Orders_v4
    keyId: orders-enc-v4
    keyUse: enc
    algorithmAllowlist: ECDH-ES+A256KW
    curves: P-256
    lifecycleStatus: ACTIVE
    keyPublicationSource: trusted registration
~~~

AS draws attributes from registration/service policy, never from a self-declared HTTP query:

~~~text
POST /token?recipientPublicKey=<ATTACKER_PUBLIC_KEY>
~~~

If a token endpoint lets callers pass an arbitrary public key and AS encrypts sensitive claims to that key, the attacker simply uses the matching private key to read them. **Arbitrarily picking the recipient is data access authority**, not a cosmetic parameter.

### 13.2. Key Selection Steps

1. Authenticate client/grant per OAuth policy.
2. Determine the **resource audience** the token is authorized for.
3. Look up the matching trusted recipient registration.
4. Retrieve the **ACTIVE** public encryption key for the exact issuer/tenant/service.
5. Check key purpose (`enc`), algorithm, curve, fingerprint, validity, and compromise status.
6. Build JWE using a library matching the profile; record non-secret metadata.
7. On decryption, RS chooses the right private key from a **permitted set**, never scanning every key on the system.

A public key may be public, yet **its registration source** must remain trusted. Nothing stops an attacker from generating `P_attacker` and claiming it belongs to Orders API if the registry lacks controls.

### 13.3. Key Sources in OIDC and Internal Systems

Depending on profile/registration, public keys may come from:

- Client `jwks` or `jwks_uri` registered at the OpenID Provider/OAuth AS.
- A protected service registry with key fingerprints, owners, and change control.
- Recipient KMS/HSM public key exports with trusted attestation/metadata.
- An approved certificate/trust-bundle distribution channel.

Never assume **any JWKS endpoint** supplied by a caller is trusted. Bind the endpoint to the **exact recipient/client registration** and authenticate key updates. Nor is an issuer's JWKS for **verifying JWT signatures** automatically a key set for recipient **decryption**.

### 13.4. Key Ownership Must Be Explicit

Example:

| Key | Owner | Can Be Published? | Who May Use the Private Key? |
|---|---|---|---|
| AS signing K_sign | Authorization Server | Public verifying key only | AS/KMS signer |
| Orders encryption R_orders | Orders API | Public encryption key | Orders/KMS decryptor |
| Billing encryption R_billing | Billing API | Public encryption key | Billing/KMS decryptor |
| Shop OIDC RP encryption R_shop | Relying Party | Registered public encryption key | Shop RP backend |
| DPoP holder D1 | OAuth client/device | Public D1 may appear in proof | Client/device holding private D1 |

**Never use AS's signing private key as the decryption key for all RSs.** That expands blast radius and mixes key usage. A party allowed to **verify JWS** needs no private signing key; a party allowed to **decrypt JWE** needs the matching private recipient key.

## 14. Key Rotation and Multi-Version Recipient Keys

Successfully encrypting a token today does not mean tomorrow's recipient key is ready. **Rotation and disaster recovery** must coordinate sender, recipient, and live JWEs.

### 14.1. Planned Recipient Rotation

~~~text
Day 1:
    Orders R_v4 private key ACTIVE.
    AS encrypts new JWEs to R_v4 public.

Day 2:
    Orders generates R_v5; registers R_v5 public.
    AS verifies v5 then switches encryption to v5.
    Orders retains R_v4 private to decrypt unexpired v4 JWEs.

Day 3:
    Retention/token lifetime for v4 JWEs ends.
    Orders retires R_v4 per policy.
~~~

If the recipient deletes private R_v4 too early, unexpired JWEs encrypted for v4 **do not become decryptable by v5**. Key rotation must account for **ciphertext lifetime**, not only issuer token TTL.

### 14.2. Emergency Recipient Key Compromise

If `R_v4_private` leaks:

1. Stop issuing new JWEs for R_v4 and update the trusted recipient registry.
2. Provision R_v5 via KMS/HSM or a secure key-generation process.
3. Investigate which v4 JWEs were captured/possibly decrypted.
4. Decide handling for unexpired v4 JWEs: reject, issue fresh tokens, or re-encrypt per policy.
5. Never reuse the same private material under `kid=v5`.
6. Check whether a compromised service host/KMS role could also expose v5 before containment finishes.
7. Verify AS/RS/JWE caches do not keep picking key v4.

**Note:** removing R_v4 from the registry cannot erase recorded v4 ciphertexts or stop an attacker holding `R_v4_private` from decrypting them offline. The goal is stopping new exposure and containing fallout.

### 14.3. Encryption-Key Cache Differs from Signing-Key Cache

- **Sender key registry/cache**: used by AS to pick public recipient keys for new JWEs. If stale, AS may keep encrypting to compromised R_v4.
- **Recipient private key store**: used by RS to decrypt issued tokens. If private v4 remains, policy must decide whether v4 JWEs are accepted after an emergency.
- **Issuer signing public key cache**: used by RS to verify inner JWSs. A K1 signing compromise demands separate distrust, **independent of whether R_v4 can still decrypt**.

Signing and encryption lifecycles can rotate on different schedules; never use a single purpose-less `kid` namespace to resolve everything.

### 14.4. Can Old JWEs Be Recovered Using a New Private Key?

Normally **no**. If `R_v4_private` is permanently lost and a JWE was encrypted solely to `R_v4_public`:

~~~text
JWE v4 ciphertext + epk -> requires exact R_v4_private.
R_v5_private does not produce the same ECDH shared secret.
~~~

It cannot be decrypted merely because v5 belongs to the same `orders-api` service. If contents require long-term retention, design private-key backup/recovery or re-encrypt/rewrap while the old key remains usable.

### 14.5. KMS/HSM and Key Usage Permissions

When recipient private keys reside in HSM/KMS:

- Grant workloads exact **key agreement/decrypt capability** per algorithm/provider.
- Do not assume every KMS natively supports ECDH-ES/JWE; many providers support only specific operations.
- If KMS cannot perform ECDH with non-exportable recipient keys, consider alternatives: app-level keys inside a protected execution environment, `RSA-OAEP-256` if supported, or an authorized decryption service.
- Separate permissions across Sign/Decrypt/KeyAgreement, key publication, and key administration.
- Audit key usage and deny unexpected tenants/services/regions.

**Never export private keys from an HSM to PEM files for "library compatibility" without a security review**; doing so can undermine the key-protection model.

## 15. OAuth 2.0 and OIDC: Where JWE Recipients Truly Matter

### 15.1. Encrypted JWT Access Token for a Resource Server

Suppose AS wants internal claims such as security attributes, roles, or transaction details kept opaque to clients:

~~~text
AS:
    signed JWT access token
        -> encrypt as JWE for Orders API
        -> deliver to OAuth client as access token.

OAuth client:
    holds JWE string, typically lacks Orders private key.

Orders API:
    decrypt JWE
    verify inner signed JWT, issuer, aud, scope, exp...
~~~

This narrows who can read claims, yet **a client holding the token can still replay the bearer token** if RS requires only Bearer. JWE **does not turn a bearer token into a sender-constrained token**.

To mitigate token theft/replay, evaluate HTTPS, storage, short TTLs, `aud`, refresh rotation, DPoP/mTLS sender constraints, and revocation policies.

### 15.2. Encrypted ID Token for an OIDC Relying Party

An OP may support **ID token encryption** per client registration/profile:

~~~text
OP signs ID token with AS/OP signing key.
OP encrypts signed ID token to RP public encryption key.
RP backend holds private decryption key.
RP decrypts, verifies signature + OIDC claims.
~~~

If RP rotates to v5 while OP still holds v4, synchronize registration/rotation. **The JWE recipient of an ID token is the RP**, whereas `aud` inside the ID token is typically the **OIDC client ID** per profile, not an Orders API endpoint.

Never send an encrypted ID token as a Bearer access token to a Resource Server. Being the **right recipient** does not mean **right token type**.

### 15.3. Nested JWT and `cty`

Illustrative outer JWE header:

~~~json
{
  "alg": "ECDH-ES+A256KW",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "rp-enc-v5",
  "epk": {
    "kty": "OKP",
    "crv": "X25519",
    "x": "<EPHEMERAL_PUBLIC_X>"
  }
}
~~~

With nested JWTs, RP/RS must **decrypt the outer JWE and verify the inner JWS**. `cty="JWT"` is a content-type/profile hint, not proof of a valid signature.

### 15.4. Opaque Tokens and Introspection Are an Alternative

An opaque token can be a random reference:

~~~text
Client -> Resource Server: opaque T1
Resource Server -> AS introspection: T1
AS -> Resource Server: active, scope, aud, sub... (protected)
~~~

Here **there is no JWE recipient/key agreement** in the access token string when the token itself is opaque random. Introspection response confidentiality is protected by HTTPS and service authentication, with optional application-level encryption depending on design.

JWE fits when RS must decrypt self-contained tokens without querying AS per request. Opaque/introspection supports faster revocation visibility while requiring caching/availability and caller authentication design.

### 15.5. JWE Encryption Does Not Replace Consent, Audience, or Scope

When AS issues a token for Orders:

1. Verify the OAuth grant/client is permitted that audience/scope.
2. Choose Orders' key **because that audience was approved**, not because caller passed `kid=orders`.
3. Populate claims from the authorization decision.
4. Sign/encrypt per profile and deliver over the right channel.
5. RS decrypts, verifies issuer, `aud`, expiry, scope, and business authorization.

**If authorization policy fails before encryption, strong encryption cannot fix an overprivileged token.**

## 16. DPoP and mTLS: Key Agreement Recipient Differs from Sender Constraint

A common misconception in token security is "using public/private keys already prevents replay."

### 16.1. JWE Recipient Encryption

~~~text
Sender encrypts to R_orders_public.
Recipient uses R_orders_private to decrypt.

Goal: confidentiality of token plaintext against outsiders.
~~~

### 16.2. DPoP Sender Constraint

~~~text
OAuth client holds D_client_private.
Client creates DPoP proof for the HTTP request.
AS/RS validates proof, `htm`, `htu`, `jti`, `iat`,
`ath`, key thumbprint binding per RFC 9449.

Goal: mitigate replay if only the token string is stolen.
~~~

The DPoP private key belongs to the **client/holder**, not Orders API's recipient decryption key. DPoP proofs use **digital signatures**, not ECDH-ES Concat KDF.

### 16.3. mTLS Certificate-Bound Tokens

The client proves possession of the private key matching its certificate over mTLS, and access tokens can be bound to the certificate thumbprint per RFC 8705. This is also a **sender constraint**, separate from Orders API decrypting a JWE with its own private key.

### 16.4. They Can Be Combined, Yet Must Be Checked Separately

~~~text
Access token T1:
    JWE encrypted to Orders API (recipient confidentiality)
    inner JWS signed by AS (issuer authenticity)
    sender-constrained via DPoP/mTLS (client proof)
    aud=Orders (resource audience)
    scope=orders:read (delegated permissions)
    owner/tenant checks at Orders (business authorization)
~~~

Each layer solves a **different problem**. JWE does not replace DPoP; DPoP does not replace JWS issuer verification; a valid signature does not replace object-level permission checks.

## 17. Java + Nimbus JOSE + JWT: Encrypting for a P-256 Recipient

In Java, use a standard JOSE library to handle **ECDH-ES + Concat KDF + AES-KW + AES-GCM**. The examples below follow **Nimbus JOSE + JWT** API naming; verify actual dependency/version before integration.

### 17.1. Key Input Principles

The sender fetches only a **recipient public EC key** from a verified registry:

~~~java
// Key imports for the example:
import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEHeader;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.Payload;
import com.nimbusds.jose.crypto.ECDHEncrypter;
import com.nimbusds.jose.crypto.ECDHDecrypter;
import com.nimbusds.jose.jwk.ECKey;
~~~

A secure key repository should return the public `ECKey` for the exact recipient, e.g.:

~~~java
// Pseudocode: recipientKeys is application-implemented.
ECKey recipientPublic = recipientKeys.requireTrustedActivePublicECKey(
    "orders-api",
    "tenant-a",
    "orders-enc-v4",
    "ECDH-ES+A256KW",
    "P-256"
).toPublicJWK();
~~~

Never grab an arbitrary JWK JSON from an HTTP body or a token header path and treat it as Orders' public key. **Public keys need not be secret, yet the identity of the public key's owner must be authenticated.**

### 17.2. Building JWE from an Existing Signed JWT

~~~java
// Nimbus API example; signedJwtCompact must come from
// trusted AS issuance policy and be signed with AS private signing key.
String signedJwtCompact = signedTokenIssuer.issueValidatedAccessToken();

JWEHeader jweHeader = new JWEHeader.Builder(
        JWEAlgorithm.ECDH_ES_A256KW,
        EncryptionMethod.A256GCM)
    .keyID("orders-enc-v4")
    .contentType("JWT")
    .build();

JWEObject jwe = new JWEObject(
    jweHeader,
    new Payload(signedJwtCompact));

// Nimbus generates ephemeral key, runs ECDH, Concat KDF,
// AES Key Wrap, and A256GCM per compatible config.
jwe.encrypt(new ECDHEncrypter(
    recipientPublic.toECPublicKey()));

String compactJwe = jwe.serialize();
~~~

With ECDH-ES, the library creates and inserts the matching `epk` into the JOSE header during encryption. **Never inject an arbitrary client-supplied `epk`** and compute AES manually.

`signedTokenIssuer` and `recipientKeys` in the snippet are **illustrative application components**, not Nimbus or Spring APIs. The output `compactJwe` is a JWE token; **never log the raw token** because it may be a bearer credential.

### 17.3. Decrypt at Recipient, Then Verify Inner JWS

~~~java
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.crypto.ECDHDecrypter;
import com.nimbusds.jose.jwt.SignedJWT;
import com.nimbusds.jose.jwk.ECKey;

// recipientPrivate is the P-256 EC private JWK from Orders API's
// protected key store; never emit to logs.
ECKey recipientPrivate =
    protectedKeyStore.requireOwnPrivateECKey("orders-enc-v4");

JWEObject parsedJwe = JWEObject.parse(compactJwe);

// Enforce allowed alg/enc, keyId/purpose, size limits, and
// key lifecycle status BEFORE using the private key.
recipientPolicy.requireAllowedHeader(
    parsedJwe.getHeader(),
    "orders-api",
    "ECDH-ES+A256KW",
    "A256GCM");

parsedJwe.decrypt(new ECDHDecrypter(
    recipientPrivate.toECPrivateKey()));

String innerJws = parsedJwe.getPayload().toString();
SignedJWT signedJwt = SignedJWT.parse(innerJws);

// Mandatory: verify real signature against trusted AS issuer keys;
// then check typ, iss, aud, exp, nbf, scope, and
// business authorization. Application pseudocode.
VerifiedAccessToken access =
    issuerJwtVerifier.verifyAccessToken(signedJwt, "orders-api");
authorizationPolicy.requireCanReadOrder(access, orderId);
~~~

**Never merely call `SignedJWT.parse(...)` and trust claims:** parsing only reads structure; `issuerJwtVerifier` must **verify the inner JWS signature** and exact token profile. If an application accepts arbitrary plaintext instead of requiring a nested JWS, any attacker holding the recipient public key can encrypt arbitrary claims for the recipient to decrypt.

### 17.4. Direct ECDH-ES Changes Only `alg`, Yet Semantics Differ

~~~java
JWEHeader directHeader = new JWEHeader.Builder(
        JWEAlgorithm.ECDH_ES,
        EncryptionMethod.A256GCM)
    .keyID("orders-enc-v4")
    .contentType("JWT")
    .build();

JWEObject directJwe = new JWEObject(
    directHeader, new Payload(signedJwtCompact));

directJwe.encrypt(new ECDHEncrypter(
    recipientPublic.toECPublicKey()));

String directCompact = directJwe.serialize();
// Form: protected-header..iv.ciphertext.tag
~~~

In direct mode, the library derives the **CEK directly** via ECDH/KDF and `encrypted_key` is empty. Do not assume identical CEK/KEK semantics with `ECDH-ES+A256KW` just because both use ECDH.

### 17.5. Risks of Copying Examples Directly into Production

The illustrative code **omits**:

- Real trusted issuer/recipient registries, key discovery, and automated rotation.
- JWT issuance grant/client/consent checks.
- JWE payload size limits, format validation, timeouts, and decompression-bomb defenses.
- Key lifetime status, fail-closed policies, and KMS/HSM access controls.
- Token revocation, `jti`/security epochs, and replay/sender constraints.
- Error handling that avoids key-mismatch disclosure or oracles.
- Log redaction and in-memory private key lifecycle management.

Do not treat this as a complete Spring Boot application. It illustrates **the sender-public / recipient-private boundary and post-decryption issuer verification**.

## 18. Java + Nimbus: X25519 Is Not P-256 `ECKey`

X25519 is represented as an `OctetKeyPair` in Nimbus:

~~~java
import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEHeader;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.Payload;
import com.nimbusds.jose.crypto.X25519Encrypter;
import com.nimbusds.jose.crypto.X25519Decrypter;
import com.nimbusds.jose.jwk.OctetKeyPair;

// Pseudocode registry guaranteeing key type/crv/recipient:
OctetKeyPair recipientXPublic =
    trustedKeyRegistry.getRecipientX25519Public("orders-api")
        .toPublicJWK();

JWEObject jwe = new JWEObject(
    new JWEHeader.Builder(
        JWEAlgorithm.ECDH_ES_A256KW,
        EncryptionMethod.A256GCM)
        .keyID("orders-x25519-v2")
        .contentType("JWT")
        .build(),
    new Payload(signedJwtCompact));

jwe.encrypt(new X25519Encrypter(recipientXPublic));
String token = jwe.serialize();

// On Orders side, recipientXPrivate is protected:
OctetKeyPair recipientXPrivate =
    protectedKeyStore.getOwnX25519Key("orders-x25519-v2");

JWEObject received = JWEObject.parse(token);
recipientPolicy.requireAllowedHeader(received.getHeader());
received.decrypt(new X25519Decrypter(recipientXPrivate));

String nestedJwt = received.getPayload().toString();
issuerJwtVerifier.verifySignedAccessToken(nestedJwt);
~~~

`X25519Encrypter` and `X25519Decrypter` are JOSE-layer encryption helpers; `trustedKeyRegistry`, `protectedKeyStore`, `recipientPolicy`, and `issuerJwtVerifier` are application pseudocode abstractions.

Never convert an X25519 `OctetKeyPair` into an `ECKey P-256`, and never assign `crv=Ed25519` for ECDH. Check library/JDK/crypto provider support, curves, and KMS capabilities in your deployment environment.

## 19. Java/Spring Security: Integrating JWE into the Authentication Pipeline

Spring Security OAuth2 Resource Server commonly configures **signed JWTs** (JWS) or **opaque token introspection**. Do not assume a basic configuration like:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

automatically **decrypts JWE**, picks recipient keys, and verifies **nested JWS**. You must **integrate a decoder/authentication provider** tailored to your actual JWE profile.

### 19.1. Steps of a JWE-Aware Token Pipeline

~~~mermaid
flowchart TD
    A[HTTP Authorization: Bearer JWE] --> B[Size / syntax / token type limits]
    B --> C[Trusted recipient key registry + header alg/enc checks]
    C --> D[Decrypt JWE with authorized recipient private key]
    D --> E[Require inner signed JWT for this profile]
    E --> F[Verify JWS signature using trusted issuer keys]
    F --> G[Validate iss, aud, exp, nbf, typ, scope, client/subject]
    G --> H[Revocation / grant-security state per policy]
    H --> I[Action + resource + tenant authorization]
    I --> J[Accept request]
    C --> X[Reject]
    D --> X
    E --> X
    F --> X
    G --> X
    H --> X
    I --> X
~~~

Processing order of checks may be tuned by an implementation, yet **never omit** any required check. Claims from unauthenticated outer JWEs/headers must never become a verified `Authentication`.

### 19.2. Pseudocode for a Strict-Policy Decoder

~~~java
// Pseudocode Spring Security adapter, not a built-in library class.
public Authentication authenticateJweBearer(
        String bearerToken,
        TrustedRequestContext request) {

    tokenLimits.requireBoundedSize(bearerToken);

    ParsedJwe jwe = jweParser.parseStrict(bearerToken);
    RecipientRegistration recipient =
        recipientRegistry.requireForResource(request.resourceId());

    recipientPolicy.requireAllowed(
        recipient,
        jwe.header().alg(),
        jwe.header().enc(),
        jwe.header().kid(),
        jwe.header().epk());

    String nestedSignedJwt =
        jweDecryptionService.decrypt(
            jwe,
            recipient.authorizedPrivateKeyReference());

    VerifiedJwt verified =
        issuerVerifier.verifySignedJwt(
            nestedSignedJwt, request.expectedIssuer());

    tokenValidator.requireAccessTokenProfile(
        verified,
        request.expectedAudience());

    revocationPolicy.requireActiveGrant(verified);
    return principalFactory.fromVerifiedJwt(verified);
}
~~~

`ParsedJwe`, `RecipientRegistration`, `VerifiedJwt`, `jweDecryptionService`, and helpers are **pseudocode**; Spring Security does not ship those exact types. Production implementations must handle validation errors, timeouts, key recovery, and response mapping per application contract.

### 19.3. Never Use JWE Headers to Determine the Issuer

Wrong:

~~~java
// WRONG: unverified JWT/JWE selects the trust root.
String issuer = unverifiedJwe.getHeader().getCustomParam("iss");
KeySet keys = download(issuer + "/jwks");
return trustEverythingDecryptedWith(keys);
~~~

Right direction: **issuer and expected audience** come from trusted AS/resource registration config, or a verified discovery policy; after decryption, the inner JWS is checked against that matching trust root.

### 19.4. Key Disclosure and Logging

When decryption fails, never log:

~~~text
recipient private key bytes
ephemeral private key bytes
raw JWE access token
unwrapped CEK or KEK
plaintext claims containing sensitive data
KMS decrypt response
~~~

You may log classified metadata such as `recipientKeyFingerprint`, `alg`, `enc`, reason category, service/region, and trace ID. While headers remain unverified, tag them as **untrusted metadata** in audits to prevent injection.

### 19.5. Multi-Part/Multi-Recipient JWE and HTTP Bearer

Do not assume JWE General JSON Serialization can be placed verbatim into every `Authorization: Bearer` flow; OAuth bearer credentials and clients/apps enforce specific token formats/transports. Many deployments use **Compact JWE** for single-recipient access tokens.

If multi-recipient JSON JWE is needed, design **transport, token size, media type, JSON parsing, and library support** explicitly. Never concatenate a multi-line JSON object into a header or silently change serialization without client/RS compatibility.

## 20. Threat Model: Mistakes That Break Recipient Confidentiality

A JWE with a valid AEAD tag can still fail in design regarding **recipient selection, issuer authentication, key lifecycle, or resource authorization**.

| Flaw / Attack | What Happens | Mitigation |
|---|---|---|
| **AS reads recipient public key from self-declared request** | Attacker supplies own key to receive sensitive tokens | Trusted recipient registration and policy |
| **Recipient public key swapped in registry/JWKS** | Sender encrypts contents for attacker | Signed/trusted key publication, auditing, fingerprints |
| **`kid` treated as KMS access authority** | Caller tries another tenant's private key | Bind expected recipient/tenant before lookup |
| **JWE decrypted and claims trusted immediately** | Attacker with public key crafts fake plaintext | Verify inner JWS/issuer or trusted sender auth profile |
| **Confuse `aud` and JWE recipient** | API decrypts token meant for another audience | Explicit `aud` checks after decryption |
| **JWE used as bearer while assuming replay is impossible** | Stolen token string remains usable | DPoP/mTLS sender constraint and token lifecycle |
| **Raw ECDH Z used as AES key** | Violates KDF/protocol; potentially weak/broken | JOSE Concat KDF implementation |
| **Ephemeral key reused against profile** | Key agreement context/reuse violates spec | Fresh ephemeral key per operation |
| **`epk` contains private `d`** | Ephemeral key leak or missing parser validation | Public-only JWK validation, reject private params |
| **Public EC point unvalidated** | Invalid-curve/low-order key attacks | Crypto-provider validation, supported curves |
| **X25519 confused with Ed25519** | Wrong key type/operation | `OKP`/`crv`/purpose allowlist |
| **Allowing `alg=dir` fallback** | Bypasses recipient ECDH policy | Pin allowed `alg`/`enc` |
| **RSA padding oracle** | Granular decrypt errors leak info | Safe JOSE library, reject legacy insecure modes |
| **Unprotected header overrides policy** | Wrong recipient/algorithm chosen | JOSE union duplicate checks and trusted policy |
| **Multi-recipient includes unauthorized tenant** | That tenant unlocks entire plaintext | Enforce recipient authorization before encryption |
| **Multi-recipient shares ciphertext across differing `aud`** | One recipient reads a token it lacks authority to use | Split tokens or enforce strict audience policy |
| **Private recipient key reused cross-tenant** | Compromising one tenant exposes another's tokens | Per-tenant keys or strict isolation policy |
| **R_v4 leaked while sender still caches public v4** | New JWEs keep getting decrypted by attacker | Emergency key rotation + sender cache invalidation |
| **Recipient private key deleted prematurely** | Unexpired older JWEs fail to decrypt | Key retention/recovery aligned with ciphertext lifetime |
| **Static recipient key leaked 1 year later** | Stored historical JWEs become decryptable | Storage minimization, key protection, retention limits |
| **KMS Agreement role abused** | Attacker derives shared secrets even if key is non-exportable | IAM, HSM auditing, key-use restrictions |
| **Error body distinguishes valid/invalid key** | Decryption/key-existence oracle | Generic response, internal redacted audit |
| **Huge JWE/`zip` compressing malicious payload** | Memory/CPU DoS, decompression bomb | Size, depth, compression caps; disable if unneeded |
| **Header carries attacker `jku`/`x5u` URL** | SSRF or key-source confusion | Never trust arbitrary header key URLs |
| **Legacy JWKS `use=sig` key used for JWE** | Key purpose confusion | `use`/`key_ops`/alg/purpose validation |
| **`crit` ignored** | Bypasses critical extension/header semantics | Reject unsupported critical headers |
| **Private key embedded in container/browser bundle** | Anyone holding the artifact can decrypt | KMS/HSM/secure storage, avoid export |
| **Business ownership skipped** | Token decrypts + verifies cleanly yet accesses wrong tenant resource | Resource/action/tenant authorization |
| **Plaintext leaked via tracing/logging** | JWE does not protect decrypted tokens inside the system | Data minimization, redaction, memory controls |
| **CSRF/broken client auth when requesting JWE** | AS issues token to wrong/unauthorized client | OAuth grant/client auth/PKCE and policy |

### 20.1. Public Recipient Keys Are Not Secrets

An attacker holding `R_public` **cannot directly decrypt** JWEs sent to `R_private`. Yet the attacker can craft JWEs addressed to the recipient using **that public key**. Therefore:

- Confidentiality of legitimate contents relies on protecting the private key.
- Authenticity of contents relies on issuer signature or a separate trusted sender mechanism.
- Request authorization relies on verified claims and business policy.

Confusing these three layers causes many token-encryption defects.

### 20.2. Recipient Key Compromise Differs from Decryption Oracles

**Key compromise:** attacker holds `R_private` or KMS KeyAgreement/Decrypt access for the recipient.

**Oracle:** attacker lacks the private key, yet sends arbitrary JWEs to a service and exploits differing responses to infer info, detect key existence, or probe cryptographic validity.

Mitigations include:

- Never returning details like "found KID, good ECDH, bad AES tag" to callers.
- Using cryptographic libraries resilient to timing/padding oracles with controlled error handling.
- Capping request rates, payload sizes, recipient counts, and key attempts.
- Never reflecting plaintext/claims to unauthorized clients just because decryption succeeded.
- Writing redacted internal logs for support without leaking secrets.

### 20.3. Key Substitution in the Recipient Registry

~~~text
Initial registry:
    Orders -> R_orders_public.

Attacker replaces:
    Orders -> R_attacker_public.

AS issues JWE JWT with customer data:
    encrypts to R_attacker_public.

Attacker holds R_attacker_private:
    decrypts the entire token.
~~~

**AS following AES-GCM and ECDH specifications cannot save you if AS encrypted to the wrong recipient.** This is an identity/trust registration failure.

### 20.4. Multi-Recipient Widens Blast Radius

An encrypted token readable by both Orders and Audit means **compromising either recipient's private key** exposes the plaintext. When services belong to different organizations/tenants:

1. Evaluate whether a shared payload is truly necessary.
2. Minimize sensitive fields in plaintext and recipient count.
3. Issue separate per-audience/per-tenant tokens when privileges differ.
4. Restrict key exposure and decryption rights per service.
5. Plan expiration/retention, revocation, and incident response.

### 20.5. JWE Does Not Protect Tokens from Parties Authorized to Read Them

If Orders is permitted to decrypt, Orders sees plaintext and holds credentials in process memory. JWE does not hide claims **from the designated recipient**. If Orders itself is compromised, wire ciphertext protection is insufficient; host/KMS/service identity defenses and policy audits are still necessary.

## 21. End-to-End ECDH-ES, Recipient, and JWE Test Matrix

Tests passing solely because "JWE decrypts" are insufficient. You must prove **the right recipient decrypts, wrong recipients fail, the real issuer is authenticated, and claims are enforced**.

### 21.1. ECDH-ES and JWE Headers

| Test | Expected Result |
|---|---|
| `ECDH-ES` direct, P-256, A256GCM | Recipient derives CEK and decrypts properly |
| `ECDH-ES+A256KW`, P-256, A256GCM | Recipient derives KEK, unwraps CEK, and decrypts properly |
| `ECDH-ES+A256KW`, X25519 | JOSE library accepts `OKP`/`crv` cleanly and decrypts |
| JWE missing `epk` | Reject |
| `epk` contains private field `d` | Reject per public-only `epk` policy |
| `epk` has EC point on wrong curve | Reject |
| `epk` low-order/all-zero shared secret in X25519 | Reject per curve validation implementation |
| `alg` outside allowlist | Reject before touching private key |
| Wrong or unsupported `enc` | Reject |
| Header `alg=ECDH-ES` with non-empty `encrypted_key` | Reject inconsistency |
| Header `alg=ECDH-ES+A256KW` with corrupted encrypted key | Unwrap/decrypt fails |
| `kid` points to key of right type but wrong curve | Reject |
| Header duplicates parameter across protected/unprotected | Reject per JOSE rules |
| Unsupported `crit` header | Reject |
| Modified `apu` in JWE | KDF mismatch/AEAD fails; never use as sender auth |
| Modified `apv` in JWE | KDF mismatch/AEAD fails; never use as audience auth |
| A256GCM IV or tag modified | AEAD decryption fails |
| One byte of ciphertext modified | AEAD authentication fails |
| `zip` compression expands decompressed payload past limit | Reject via resource limits |
| Huge JWE body / overly deep JSON | Reject before expensive crypto |
| Direct JWE empty `encrypted_key` | Structurally valid; do not infer empty CEK |

### 21.2. Recipient Binding and Trust Sources

| Test | Expected Result |
|---|---|
| JWE for Orders with Orders private key | Decrypts when profile matches |
| JWE for Orders with Billing private key | Decryption fails |
| JWE carries tenant B `kid` on tenant A request | Never try tenant B private key |
| AS receives arbitrary public key in token request | Never use as recipient key without registration/authorization |
| Recipient JWKS swapped with attacker public key | Detect trust/publisher mismatch |
| Recipient key `use=sig` in encryption registry | Reject key purpose mismatch |
| Same public `kid`, different issuer key material | Never mix registries/issuers |
| Billing role accesses Orders KMS key | Access denied |
| Orders private key leaked into browser bundle | Security test fails |
| KMS decrypt/quorum role lacks permission | Fail closed; never fall back to another secret |
| Recipient v4 retired while JWE unexpired per policy | Documented behavior (decrypt grace or reject) |
| Recipient v4 compromised, new tokens encrypted to v4 | Test fails; AS must switch keys |
| R_v5 registered while sender still caches v4 | Test catches stale recipient key |

### 21.3. Multi-Recipient JWE JSON

| Test | Expected Result |
|---|---|
| One CEK wrapped for Orders and Billing | Both unlock same plaintext if authorized |
| Orders-only recipient entry | Billing cannot unwrap CEK |
| Delete one recipient entry from JSON | Remaining recipients process per profile; never alters authorization grant |
| Tamper one recipient's wrapped CEK | That recipient fails; CEK never leaks |
| Per-recipient `epk` altered | Key derivation/unwrap fails |
| Inconsistent `enc` across recipients in General JWE | Reject |
| Duplicate header names across shared and per-recipient | Reject |
| Header lists tens of thousands of recipients | Bounded parser/recipient count |
| User requests adding recipient outside approved list | Reject authorization |
| JWE decrypted by Billing yet inner `aud=Orders` | Billing rejects |
| JSON JWE sent over compact-string-only transport | Reject/explicit negotiation; no loose parsing |

### 21.4. JWT/OIDC/OAuth and Resource Authorization

| Test | Expected Result |
|---|---|
| Signed JWT JWE-encrypted for Orders | Decrypts, verifies JWS signature and valid claims |
| Unsigned plain JSON claims JWE-encrypted | RS rejects if profile requires nested JWS |
| Inner JWS signature invalid while outer AEAD tag valid | RS rejects |
| Inner JWS unknown `iss` | RS rejects |
| Inner JWT wrong `aud` | RS rejects |
| Inner JWT past `exp` | RS rejects |
| Inner ID token presented as access token | RS rejects token type/profile |
| Access token has `orders:read`, order belongs to other tenant | Reject per object policy |
| Refresh token sent as Bearer to Orders API | RS rejects wrong credential |
| Valid signed JWT whose grant was revoked | RS honors committed revocation state/TTL |
| Token copied and replayed from another client | Risk persists if bearer; check sender constraint when configured |
| DPoP proof uses key differing from token binding | Reject |
| AS signing key compromised | JWE decryption cannot save authenticity; issuer trust check must block |
| Recipient decryption key compromised | Investigate exposed old JWEs, rotate, and reissue per policy |

### 21.5. Automating Cross-Library Interoperability

Never test encryption/decryption solely within a single library instance:

1. Generate P-256/X25519 keypairs via **dedicated fixtures** aligned with provider support.
2. Produce test JWEs with library A and decrypt with library B sharing the same JOSE profile.
3. Verify `epk`, `apu`/`apv`, `alg`, `enc`, and `encrypted_key` length.
4. Test direct `ECDH-ES` and wrapping `ECDH-ES+A256KW` separately.
5. Test General JSON multi-recipient if both libraries support it.
6. Inject malformed JWE headers, invalid EC points, and corrupted AEAD tags.
7. Integrate nested signed JWT issuer validation with independent AS public signing keys.
8. Test token audiences, scopes, tenant/object ownership, and revocation.
9. Test encrypted token sizes against HTTP gateway, proxy, and header limits.
10. Verify logs/metrics contain no plaintext, recipient private keys, or raw bearer tokens.

**Never use production private keys or tokens in test vectors.** RFC 7516/7518/8037 publish test examples; pick controlled fixtures and verify compatibility across library versions.

## 22. Practical Reasoning Scenarios

### Scenario A — AS Picks Key from Client Query

A client requests an access token and supplies a `recipient_jwk` it generated itself, claiming it is Orders API's key. AS encrypts customer claims using that key.

**Question:** Does proper ECDH-ES make the token secure?

**Answer:** No. The attacker holds the matching private key and can open the token. AS must select recipients from **trusted client/resource registration** after authorization, never from self-declared keys.

### Scenario B — Recipient Key and Audience Diverge

Orders API decrypts a JWE, yet the plaintext JWT has `aud=https://billing.example.com`.

**Question:** Should Orders read the order because decryption succeeded?

**Answer:** No. Recipient decryption proves only the ability to unlock ciphertext. Orders API must reject wrong-`aud` tokens, even with a valid issuer signature.

### Scenario C — Attacker Crafts a Decryptable JWE

An attacker obtains Orders' public encryption key and self-encrypts JSON `{"role":"admin"}`. The AEAD tag passes.

**Question:** Did the AS issue this token?

**Answer:** No. A public key is public; attackers can encrypt to the recipient. If the profile expects a JWT, RS must validate the inner signed JWS from AS plus all claims/authorization.

### Scenario D — Direct ECDH Lacks `encrypted_key`

A JWE Compact contains `protected..iv.ciphertext.tag` — two consecutive dots after the protected header.

**Question:** Is the JWE definitely broken?

**Answer:** No. With direct `alg=ECDH-ES`, `encrypted_key` is represented as empty; the CEK is derived from ECDH/Concat KDF. With `ECDH-ES+A256KW`, a wrapped CEK must normally be present.

### Scenario E — Using `SHA256(Z)` Instead of Concat KDF

A developer computes ECDH to get 32 bytes and hashes them straight into an AES key, omitting AlgorithmID, PartyUInfo, and PartyVInfo.

**Question:** Is this standard-compatible JWE?

**Answer:** No. JOSE ECDH-ES mandates Concat KDF with parameters specified in RFC 7518. Use a JOSE library supporting ECDH-ES instead of inventing a custom KDF.

### Scenario F — `epk` Is Missing

Orders receives `alg=ECDH-ES+A256KW`, yet the header omits ephemeral public key `epk`.

**Question:** Should it try a default public key?

**Answer:** No. `epk` must be present and validated per profile. Picking an arbitrary fallback key breaks key agreement and opens key confusion.

### Scenario G — `epk` Contains Private `d`

A JWE header contains `epk.d`, carrying ephemeral private key bytes.

**Question:** Should the parser simply ignore that field?

**Answer:** No. `epk` must be a **public JWK**. Private fields in headers violate secrecy; reject per policy and never log raw headers holding secrets.

### Scenario H — Curve P-256 and X25519 Mixed

RS holds a P-256 private key while the JWE header declares `epk` as `kty=OKP, crv=X25519`.

**Question:** Can bytes be converted between the two curves?

**Answer:** No. Key agreement requires matching algorithm/curve/key type. Reject the mismatch; never coerce X25519 into P-256 or confuse with Ed25519 signing keys.

### Scenario I — `apu` Used as AS Identity

A JWE has an `apu` decoding to `trusted-issuer`, so the controller skips verifying the inner JWT signature.

**Question:** What is wrong?

**Answer:** `apu` is KDF context set by the JWE originator. It does not authenticate the sender. Verify the inner JWS/issuer or another trusted sender-authentication mechanism.

### Scenario J — `apv=orders-api` and `aud=billing-api`

A JWE has `apv=orders-api` and Orders' recipient key, yet the JWT inside says `aud=billing-api`.

**Question:** Does `apv` override audience?

**Answer:** No. `apv` is PartyVInfo for KDF, not a substitute for `aud` claims. Orders must reject wrong audiences.

### Scenario K — Static Recipient Private Key Compromised After One Year

An attacker archived JWEs issued last year with their `epk`; today they steal `R_orders_private`.

**Question:** Are old ciphertexts protected by the sender's ephemeral key?

**Answer:** Not guaranteed. Ephemeral-static ECDH does not provide forward secrecy against recipient static private key compromise: the attacker can recompute shared secrets from private R and stored `epk`.

### Scenario L — Changing `kid` While Reusing the Same Recipient Private Key

Orders changes `kid=orders-v4` to `orders-v5`, while the public key fingerprint stays identical.

**Question:** Has the encryption key truly rotated?

**Answer:** No. Cryptographic key material is unchanged; if `v4_private` leaked, the attacker can still decrypt JWEs encrypted for v5 under the same key material.

### Scenario M — Recipient Private v4 Deleted Too Early

AS switched encryption to v5, yet clients still hold unexpired v4 JWE access tokens.

**Question:** Will Orders definitely decrypt old tokens with `v5_private`?

**Answer:** No. Retain older key versions for as long as tokens/ciphertexts remain acceptable, or implement token reissuance/reauthorization.

### Scenario N — Multi-Recipient Adds Audit Against Policy

AS generates a JSON JWE with recipients Orders, Billing, and Audit; plaintext holds full customer PII that Audit is not allowed to read.

**Question:** Can we claim Audit receives only an `encrypted_key` and never sees plaintext, so it's safe?

**Answer:** No. If Audit holds its private recipient key, it unwraps the CEK and reads the **entire shared plaintext**. Never add recipients outside authorization policy.

### Scenario O — Multi-Recipient When Claims Target One Audience

Orders and Billing both open a JWE; the inner JWT has `aud=Orders`.

**Question:** May Billing execute a payment action?

**Answer:** No. Billing can read plaintext yet is not the intended audience. To authorize multiple APIs, AS must decide and express valid audiences/scopes; usually separate tokens are preferable.

### Scenario P — Service Saves CEK to Add Another Recipient Later

A service decrypts a JWE, retains the CEK, and re-wraps it for an external recipient.

**Question:** What is the issue?

**Answer:** Anyone holding the CEK can unlock contents and grant read access. Adding a recipient is a data-sharing/authorization decision, not a neutral technical operation.

### Scenario Q — `dir` Enabled as Fallback for ECDH

A JWE declares `alg=dir`; an application expecting ECDH-ES still decrypts using a global symmetric secret.

**Question:** Is that safe?

**Answer:** No if it violates recipient policy. Fallbacks can bypass key isolation or broaden trust. Accept only approved `alg`/`enc` pairs and matching keys.

### Scenario R — Calling RSA-OAEP "Key Agreement"

A developer says RSA-OAEP and ECDH-ES both "agree on Z between two parties."

**Question:** Accurate?

**Answer:** No. RSA-OAEP in JWE **encrypts the CEK** with the recipient's public key. ECDH-ES **computes shared secret Z** from both sides' keys and runs Concat KDF.

### Scenario S — Signer Compromised, Recipient Key Intact

AS's signing private key is compromised while `R_orders_private` stays inside the HSM. The attacker can sign forged JWSs and encrypt them to `R_orders_public`.

**Question:** Does JWE prevent forged tokens?

**Answer:** No. JWE hides plaintext yet cannot fix issuer signing trust. Orders must distrust the compromised signing key and audit issuance/key policy per incident response.

### Scenario T — Recipient Key Compromised, Signer Intact

`R_orders_private` leaks while AS's signing key remains protected. An attacker reads captured Orders JWEs.

**Question:** Can they sign new JWTs?

**Answer:** Not from the recipient private key alone. The primary breach is **JWE confidentiality**; rotate recipient keys, investigate data exposure, and do not confuse this with issuer signing compromise.

### Scenario U — `jku` in Header Points to Attacker Server

A JWT/JWE carries `jku=https://attacker.example/jwks.json`, and the app fetches keys from there to decrypt/verify.

**Question:** What is the risk?

**Answer:** Key-source confusion/SSRF. Never let untrusted JOSE headers select trust roots; use a trusted issuer/recipient registry and restrict network fetches.

### Scenario V — Java Spring Configured Only with `issuer-uri`

A developer configures Spring Security Resource Server with `jwt.issuer-uri` and sends a Compact JWE in the Authorization header.

**Question:** Will Spring automatically ECDH-decrypt and verify nested JWTs?

**Answer:** No. You must build/register a decoder/provider matching the encrypted token profile and recipient key, then verify the inner JWT. `issuer-uri` alone does not add JWE integration.

### Scenario W — Decryption Completes While Skipping Tag Check

A custom decryptor outputs plaintext before verifying the A256GCM tag.

**Question:** Consequence?

**Answer:** Can release tampered data or open oracle attacks. AEAD authentication must pass **before using plaintext**; never accept partial plaintext from crypto failures.

### Scenario X — JWE Lists 20,000 Recipients

An API receives a massive JSON JWE and tries thousands of private keys before returning 401.

**Question:** What attack is this?

**Answer:** Resource-exhaustion/DoS. Bound payload size, JSON depth, recipient count, key-trial count, and timeouts; select keys from trusted context prior to crypto.

### Scenario Y — ID Token Encrypted for RP Sent to API

An RP decrypts an ID token, and the frontend sends that ID token to call Orders API.

**Question:** Why must it be rejected?

**Answer:** An ID token is for **OIDC authentication** at the RP. It is not an OAuth access token for Orders; token type/audience must be checked independently of successful decryption.

### Scenario Z — Bearer JWE Stolen

An attacker steals a JWE access token without possessing the recipient private key. Orders API receives the Bearer JWE and decrypts it normally.

**Question:** Can the attacker use the token?

**Answer:** Potentially yes if the token is **bearer** and unexpired; the attacker needs no claim visibility to replay the credential. JWE confidentiality does not replace sender constraints, TLS, storage hygiene, and revocation.

## 23. Playbook: Recipient Encryption Key Compromised or Undecryptable

Key agreement incidents can be **confidentiality incidents** (recipient private key leaked), **availability incidents** (recipient key lost/KMS outage), or **trust-registration incidents** (sender picked a forged public key). Each demands different responses.

### 23.1. Step 1 — Diagnose the Exact State

| Signal | What to Distinguish |
|---|---|
| Orders returns decrypt errors after rollout | Wrong key version/curve/alg/JWKS cache, or private key unavailable? |
| `R_orders_private` found in CI artifact | How far did private material spread, and what copies exist? |
| KMS key non-exportable, yet role compromised | Did the attacker gain KMS KeyAgreement/Decrypt privileges? |
| Orders public key replaced in registry | Which tokens were encrypted by AS to the attacker's key? |
| AS starts encrypting v5 while RS holds only v4 | Rollout incompatibility, not necessarily a compromise |
| JWE decrypts yet inner JWS fails verify | Wrong issuer signing trust/forgery or corrupted token? |
| JWE A256GCM tag fails | Key/IV/AAD/ciphertext/tag mismatch or tampering; release no plaintext |

Never jump to "KMS was hacked" from a single AES-GCM tag failure; equally, never ignore signs of key compromise just because decryption still works intermittently.

### 23.2. Step 2 — Contain Credentials and Public Key Sources

If a **recipient private key leaks**:

1. Revoke/quarantine key roles or disable compromised decrypt/key-agreement capability.
2. Identify key fingerprint, shared issuers/tenants/recipients, and exposure window.
3. Generate a fresh recipient key v5 via a trusted process; never merely change `kid`.
4. Harden the public-key registration source and update legitimate AS/senders.
5. Stop encrypting new JWEs to compromised key v4.
6. Assess data inside issued v4 JWEs that an attacker could decrypt offline.
7. Audit concurrent token/session/grant reuse or access-token theft.

If only the **public recipient key was substituted**:

- Restore the trusted key registry and change approvals.
- Identify the timeframe when AS encrypted to the attacker's public key.
- Treat tokens/claims issued in that window as potentially exposed.
- Never think "reverting JWKS" prevents the attacker's private key from decrypting previously captured ciphertexts.

### 23.3. Step 3 — Recovery When Private Key Is Lost Without Compromise

~~~text
Recipient v4 private unavailable.
    |
    +--> KMS/HSM-native recovery/DR replica exists?
    |        -> Restore exact key v4 capability per policy.
    |
    +--> Cannot recover v4?
             -> Activate v5 public/private pair.
             -> AS encrypts new JWEs to v5.
             -> Old v4 JWEs cannot unlock without v4 private.
             -> May require OAuth clients to request fresh tokens,
                or restore from approved backup.
~~~

For short-lived access tokens, requiring **reauthorization/refresh and issuing fresh JWEs** can be viable. For long-lived stored ciphertexts without source data, losing the decryption key is severe and requires dedicated backup/recovery planning.

**Never give another service's private key to Orders** to work around an outage, as that breaks the authorization/isolation model.

### 23.4. Step 4 — Verify Issuer and Resource Authorization After Recovery

Controlled verification:

~~~text
JWE v5 valid + signed inner JWT valid:
    decrypt PASS, signature PASS, audience PASS.

JWE v4 when v4 compromised:
    reject per incident key policy.

JWE v5 malformed epk or tag:
    reject before using plaintext.

JWE v5 attacker inner JWS:
    decrypt may PASS, signature FAIL.

JWE v5 inner JWS aud Billing:
    decrypt may PASS, audience FAIL.

JWE v5 valid inner JWT, different tenant order:
    decrypt/signature PASS, authorization FAIL.
~~~

An `HTTP 200` on JWKS/registry or a single `KMS Decrypt PASS` is not enough to prove all API instances recovered safely.

### 23.5. Step 5 — Monitor Propagation and Key Usage

Useful metrics include:

~~~text
recipient_key_version_used_by_sender
recipient_key_version_supported_by_rs
last_recipient_registry_sync_age
jwe_decrypt_failures_by_alg_enc_key_version
jwe_wrong_recipient_rejections
jwe_inner_jws_invalid_signature
key_agreement_kms_calls_by_principal
key_rotation_and_revocation_lag
compromised_decryption_key_usage_attempts
cross_tenant_key_lookup_denials
~~~

Separate **confidentiality state** from **availability state**. An RS still decrypting v4 JWEs poses risk if v4 is compromised; conversely, rejecting v4 may be right under emergency policy and require checking UX/token reissuance.

### 23.6. Step 6 — Investigate Data Impact

For a compromised recipient private key, investigate:

- Claim data encrypted in JWEs for that key.
- Live access/ID tokens, replayed tokens, and granted scopes.
- Legacy JWEs in logs, browser history, storage, packet captures, or backups.
- Likelihood attackers archived ciphertexts and decrypted them after obtaining the key.
- Services/tenants reusing key material.
- Data downloaded or shared, plus regulatory notification duties.

**Rotation does not undo read plaintext.** Response must address affected data and users, not merely metadata.

## 24. Recipient and Key Agreement Design Checklist

### 24.1. Recipient and Issuance

1. **Identify intended recipient:** trusted registered RS, RP/BFF, or service.
2. **Select key by grant/audience:** never take arbitrary public keys from client requests.
3. **Separate boundaries:** JWE recipient never replaces `aud`, token type, scope, or resource/tenant rights.
4. **Key ownership:** sender needs public key only; recipient private key stays protected by exact service/HSM.
5. **Key purpose:** use `enc` keys for JWE and `sig` keys for JWS; never mix key types/issuers.

### 24.2. JOSE Algorithms and Headers

6. **Pin `alg`/`enc`:** allow only approved profiles; never fall back to `dir`/legacy RSA from token headers.
7. **Direct `ECDH-ES`:** Concat KDF derives CEK; `encrypted_key` is empty.
8. **`ECDH-ES+A256KW`:** Concat KDF derives KEK; AES Key Wrap wraps CEK; `encrypted_key` is populated.
9. **Fresh ephemeral keys:** each key agreement operation generates an ephemeral key per RFC.
10. **Public-only `epk`:** no private `d`; valid key type/curve.
11. **Curve validation:** proper P-256/OKP X25519 format, invalid/low-order public key checks, and provider checks.
12. **KDF parameters:** optional `apu`/`apv` handled properly as Base64url/context; never used as sender identity.
13. **Header integrity:** distinguish protected vs per-recipient unprotected headers; enforce duplicate JOSE name and `crit` rules.
14. **Algorithm confusion:** `alg`, `enc`, key type, and purpose align with receiver policy.

### 24.3. Multiple Recipients and Sender Trust

15. **Compact vs General JSON:** Compact supports one recipient; General JSON supports multiple recipients.
16. **Shared plaintext:** all recipients unlock the same content; never use to divide privilege levels.
17. **Recipient allowlist:** include only authorized keys/tenants/services.
18. **Key wrapping:** use a shared CEK with per-recipient wrapping per profile for multi-recipient.
19. **Issuer authentication:** successful decryption does not prove AS signed; verify nested JWS or sender auth per profile.
20. **Content type:** for nested JWTs, check `cty`/token profile and inner JWT signature.
21. **No arbitrary JWKS:** never fetch trust roots from token-declared `jku`/`x5u`.

### 24.4. Token Lifecycle and Operations

22. **Recipient key rotation:** retain private key versions needed to decrypt unexpired JWEs, or run controlled reissuance.
23. **Key compromise:** halt encryption to compromised keys, never reuse material under new `kid`, investigate exposed historical JWEs.
24. **Static-key exposure:** never claim ECDH-ES yields forward secrecy against compromised recipient static private keys.
25. **KMS/HSM:** evaluate KeyAgreement/Decrypt support, role permissions, auditing, and provider-specific recovery.
26. **Bearer replay:** apply DPoP/mTLS where needed, TTL, revocation/refresh rotation, and storage hygiene.
27. **JSON/HTTP size limits:** cap recipients, payload, decompression, and key-lookup attempts.
28. **Generic error responses:** never reveal key existence or crypto oracles to callers.
29. **Redaction:** never log raw JWE bearer tokens, plaintext, CEK/KEK, or private keys.
30. **Interoperability:** test P-256/X25519, direct/wrapping, wrong key/curve, nested JWS, audiences/tenants, and multiple providers.

### 24.5. Quick Key Management Selection for a Recipient

~~~mermaid
flowchart TD
    A[Need to encrypt token for recipient?] --> B{Does recipient use public-key cryptography?}
    B -- Yes --> C{Supported ECDH-ES in JOSE/KMS?}
    C -- Yes --> D{Single recipient or multiple recipients?}
    D -- One --> E[ECDH-ES or ECDH-ES+KW per profile]
    D -- Multiple --> F[General JWE + shared CEK, wrapped per recipient]
    C -- No --> G[RSA-OAEP-256 if profile/provider allows]
    B -- No --> H{Securely managed shared symmetric key?}
    H -- Yes --> I[dir or AES-KW per threat model]
    H -- No --> J[Design key provisioning / opaque token instead]
    E --> K[Verify issuer/signature + token claims + business policy]
    F --> K
    G --> K
    I --> K
    J --> K
~~~

No single algorithm fits every system: choice depends on **key infrastructure, recipient count, data sensitivity, interoperability, policy, and recovery plans**. What matters is that keys belong to the exact recipient, `alg` and `enc` are secure, and the receiver verifies issuer/authorization after decrypting.

### 24.6. One-Minute Quick Reference

~~~text
Recipient:
    Party holding the private key/secret to unlock JWE contents.

aud:
    Resource audience permitted by token; distinct from recipient key.

alg:
    How CEK is established/agreed/transported/wrapped.

enc:
    How plaintext is encrypted and authenticated with CEK.

ECDH-ES:
    Sender ephemeral private + Recipient static public -> Z.
    Recipient static private + Sender ephemeral public -> Z.
    Concat KDF -> CEK.

ECDH-ES+A256KW:
    Concat KDF -> KEK.
    AES Key Wrap(KEK, random CEK).

epk:
    Ephemeral PUBLIC key; must never contain private key.

apu/apv:
    KDF context; never proves sender/audience.

General JWE multi-recipient:
    One ciphertext, multiple wrapped CEKs, identical plaintext.

JWE decrypt PASS:
    Does NOT prove issuer or business permissions.

JWE bearer token:
    Still carries replay risk if stolen.
~~~

**Conclusion:** In JWE, the **recipient** is the party allowed to unlock the cryptographic layer; **key agreement** such as ECDH-ES lets sender and recipient derive a CEK or KEK without exchanging private keys. `ECDH-ES` derives the CEK directly; `ECDH-ES+A256KW` derives a KEK to wrap a random CEK, fitting multiple recipients sharing one ciphertext better. `epk`, `apu`, `apv`, and `kid` drive agreement/key lookup yet **never prove sender, audience, or access rights**. In OAuth 2.0/OIDC, JWE must sit properly inside the trust chain: sender chooses a registered public key, recipient guards its private key, decryption verifies AEAD, issuer/JWS is verified when required by profile, and `aud`, token type, scope, revocation, action, and resource checks follow. **Encrypting accurately for a recipient never replaces authentication and authorization.**

## References

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE Compact and General/Flattened JSON Serialization, protected/per-recipient headers, encrypted_key, IV, ciphertext, tag.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): Direct ECDH-ES, ECDH-ES+A128/192/256KW, Concat KDF, `epk`, `apu`, `apv`, RSA-OAEP, `dir`, AES-KW, and `enc`.
- [RFC 8037 — CFRG ECDH and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037): `OKP` keys, X25519/X448 for ECDH-ES, and EdDSA signatures.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): `kty`, `kid`, `use`, `key_ops`, public/private material, and JWK Set.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): sender/issuer signatures and protected headers.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, nested JWTs, `iss`, `aud`, `exp`, `cty`.
- [RFC 7638 — JWK Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): fingerprint identifying public key material.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm allowlists, issuer/audience validation, confusion attacks, and token types.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token JWT claims/profile and audience.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS, RS, client, grant, access/refresh tokens.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token theft, audience restriction, sender constraints, and refresh security.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens, client proofs, and replay.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens and OAuth client authentication.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque tokens, active state, and caching.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC ID token validation and encrypted ID token requirements.
- [OpenID Connect Dynamic Client Registration 1.0](https://openid.net/specs/openid-connect-registration-1_0.html): client registration, JWKS, and ID token encryption metadata.
- [Nimbus JOSE + JWT API — ECDHEncrypter](https://javadoc.io/doc/com.nimbusds/nimbus-jose-jwt/latest/com/nimbusds/jose/crypto/ECDHEncrypter.html): Java ECDH JWE sender support.
- [Nimbus JOSE + JWT API — ECDHDecrypter](https://javadoc.io/doc/com.nimbusds/nimbus-jose-jwt/latest/com/nimbusds/jose/crypto/ECDHDecrypter.html): Java ECDH JWE recipient support.
- [Nimbus JOSE + JWT API — X25519Encrypter](https://javadoc.io/doc/com.nimbusds/nimbus-jose-jwt/latest/com/nimbusds/jose/crypto/X25519Encrypter.html): X25519 JWE encryption.
- [Nimbus JOSE + JWT API — X25519Decrypter](https://javadoc.io/doc/com.nimbusds/nimbus-jose-jwt/latest/com/nimbusds/jose/crypto/X25519Decrypter.html): X25519 JWE decryption.
- [Spring Security Reference — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): issuer/public signing key validation; encrypted JWT apps require integrating a matching decoder.
- [OWASP JSON Web Token for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): JWT handling, key management, and token misuse.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): key distribution, lifecycle, key compromise, and key use separation.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): encryption, keys, AEAD, and secret storage.
