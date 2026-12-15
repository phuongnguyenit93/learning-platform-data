# Acceptance Scope of Representations Under Each Application's Contract

## 1. Why Must Accepted JOSE Representations Be Explicitly Specified?

**JOSE (JSON Object Signing and Encryption)** is a suite of specifications for representing and protecting data using signatures, MACs, or encryption. It includes JWS (JSON Web Signature), JWE (JSON Web Encryption), JWK (JSON Web Key), and JWA (JSON Web Algorithms). JWT (JSON Web Token) is a claims format typically protected by JWS or JWE.

A string resembling a JWT is not enough to determine that an application should accept it. JOSE standards define many representations and protection mechanisms. Each application needs a **token contract** that specifies exactly:

- Which token type the application accepts: JWS-signed JWT, JWE-encrypted JWT, nested JWT, or another JOSE object type.
- Which serialization forms are permitted.
- Which algorithms, key types, issuers, and audiences are trusted.
- Which headers are allowed, which are required, and which extensions are supported.
- Which claims are mandatory, along with their data types and value domains.
- The workflow for verification, decryption, expiration checks, and authorization.

Without a defined contract, components may interpret the same message differently. This causes interoperability failures, misverification, or vulnerabilities from accepting a representation the application was never designed to handle.

**Principle:** choose an explicit token profile for each receiving endpoint. The processor must accept only formats allowed by that profile.

## 2. JOSE Serialization and JWT Are Not the Same Concept

JOSE defines how JWS and JWE are serialized. Common forms include:

| Object | Compact Form | JSON Serialization Form |
| --- | --- | --- |
| **JWS** | JWS Compact Serialization: three parts | JWS JSON Serialization: Flattened or General |
| **JWE** | JWE Compact Serialization: five parts | JWE JSON Serialization: Flattened or General |

JOSE JSON Serialization supports features such as multiple signatures, multiple recipients, or metadata split across JSON fields. Compact form represents components as a single dot-delimited string.

However, **JWT per RFC 7519 is represented using JWS Compact Serialization or JWE Compact Serialization**. A JWS JSON Serialization or JWE JSON Serialization may be a valid JOSE object, but that does not make it the Compact JWT representation specified by RFC 7519. If an application intends to accept JSON Serialization, its contract must clearly state which JOSE object it handles and which extended profile applies; it must never silently treat every JOSE JSON object as a JWT.

### JWS Compact

~~~text
protectedHeader.payload.signature
~~~

The three segments are protected header, payload, and signature/MAC respectively. In a standard JWT, the payload is a JWT Claims Set represented as UTF-8 JSON and then Base64url-encoded.

### JWE Compact

~~~text
protectedHeader.encryptedKey.iv.ciphertext.authenticationTag
~~~

The five segments are protected header, encrypted key, IV, ciphertext, and authentication tag respectively. Certain key management algorithms permit an empty encrypted key segment; parsers must preserve empty segments structurally.

## 3. JWS JSON Serialization: Flattened and General

JWS JSON Serialization represents a JWS as a JSON object. It has two main forms.

### Flattened JSON Serialization

Flattened form represents a single signature:

~~~json
{
  "payload": "eyJzdWIiOiJjdXN0b21lci00MiJ9",
  "protected": "eyJhbGciOiJSUzI1NiJ9",
  "signature": "base64url-signature"
}
~~~

Common fields:

- **payload:** payload represented per JWS rules.
- **protected:** Base64url-encoded protected header.
- **header:** unprotected header, if present.
- **signature:** Base64url signature.

### General JSON Serialization

General form supports one or more signatures in a **signatures** array:

~~~json
{
  "payload": "eyJzdWIiOiJjdXN0b21lci00MiJ9",
  "signatures": [
    {
      "protected": "eyJhbGciOiJSUzI1NiJ9",
      "signature": "signature-by-key-a"
    },
    {
      "protected": "eyJhbGciOiJFUzI1NiJ9",
      "signature": "signature-by-key-b"
    }
  ]
}
~~~

A generic JWS application may require policies on signature count, mandatory signatures, per-signature algorithms, and result combination. For example, a profile may require all signatures to be valid or require only one signature from an authorized issuer group. Never pick an arbitrary interpretation when the contract does not specify one.

**Note:** JWS JSON Serialization is a valid JOSE form, but not one of the two Compact forms designated by RFC 7519 to represent a JWT. Standard JWT endpoints should reject this JSON form unless the contract explicitly specifies a different JOSE protocol.

## 4. JWE JSON Serialization: Flattened and General

JWE JSON Serialization also has two forms.

### Flattened JSON Serialization

Flattened form represents a single recipient:

~~~json
{
  "protected": "eyJhbGciOiJSU0EtT0FFUC0yNTYiLCJlbmMiOiJBMjU2R0NNIn0",
  "encrypted_key": "base64url-encrypted-key",
  "iv": "base64url-iv",
  "ciphertext": "base64url-ciphertext",
  "tag": "base64url-authentication-tag"
}
~~~

Additional fields such as **unprotected**, **header**, and **aad** may be present depending on the JWE JSON Serialization variant.

### General JSON Serialization

General form supports multiple recipients via a **recipients** array:

~~~json
{
  "protected": "base64url-protected-header",
  "iv": "base64url-iv",
  "ciphertext": "base64url-ciphertext",
  "tag": "base64url-authentication-tag",
  "recipients": [
    {
      "encrypted_key": "encrypted-key-for-recipient-a",
      "header": {"kid": "recipient-a"}
    },
    {
      "encrypted_key": "encrypted-key-for-recipient-b",
      "header": {"kid": "recipient-b"}
    }
  ]
}
~~~

JWE JSON Serialization can represent protected headers, unprotected headers, and recipient metadata. A generic JWE application must explicitly specify authorized recipients, decryptable keys, permitted algorithms, and trusted metadata.

Like JWS, JSON Serialization is a valid JOSE representation but not an RFC 7519 Compact JWT form. A JWT endpoint must not automatically switch back and forth between JWE Compact and JWE JSON Serialization if the contract allows only one form.

## 5. What Should an Application Contract Specify?

A solid token contract must describe enough detail so that issuer and receiver share the exact same interpretation. Contracts can be organized into the following components:

| Contract Component | Question to Answer | Example Specification |
| --- | --- | --- |
| **Token purpose** | What is the token used for? | Access token for orders API |
| **Token format** | JWS or JWE? Compact or JSON Serialization? | JWT using JWS Compact |
| **Header profile** | Which headers are required/allowed? | Profile-specific typ, allowlisted alg, kid key lookup |
| **Algorithm policy** | Which algorithms and key types are accepted? | Only RS256 with matching RSA public key |
| **Key trust** | Where do keys come from and which issuer do they bind to? | Preconfigured JWKS URL per issuer |
| **Claims schema** | Which claims are required and what are their types? | iss, sub, aud, exp |
| **Validation policy** | How are timestamps, audience, and issuer checked? | aud must contain the API identifier |
| **Extension policy** | Are crit, b64, zip, or any extensions permitted? | Reject undeclared extensions |
| **Nesting policy** | Are nested JWTs accepted? | Reject nested JWTs at this endpoint |
| **Failure policy** | How are malformed tokens or verification failures handled? | Reject the entire authenticated request |

### Example Contract for an API

Suppose an orders API accepts only access tokens signed by the identity service:

~~~text
Token purpose: Access token for orders API
Representation: JWT using JWS Compact Serialization
Required protection: Signed JWS
Allowed algorithm: RS256
Key source: Configured issuer JWKS
Required claims: iss, sub, aud, exp
Audience: orders-api
Optional claims: iat, jti, scope
Nested JWT: Not accepted
JWS JSON Serialization: Not accepted
JWE: Not accepted
Unsecured JWT (alg=none): Not accepted
Unknown critical extensions: Rejected
~~~

This is an illustrative profile. Another application might choose JWE Compact or another profile, but it must specify explicitly rather than accepting every parseable form.

## 6. Do Not Infer Token Type Solely from External Shape

A parser can inspect the segment count to recognize a string formatted like a three-part JWS Compact or five-part JWE Compact. However, segment count is only an **initial structural check**, never the sole basis for deciding a token is acceptable.

An application should know upfront which token type an endpoint expects:

- Access token endpoints might accept only profile-conformant JWS Compact.
- Endpoints receiving confidential messages might accept only JWE Compact.
- Endpoints handling nested JWTs must define protection order and how each layer is verified.
- Endpoints handling generic JOSE objects must explicitly declare JSON Serialization and its policy.

Never automatically try multiple parsers/algorithms until one succeeds. Doing so can lead to algorithm confusion, token substitution, or inconsistencies across system components.

## 7. Headers and Extensions Also Belong to the Contract

The Protected Header is not a free-form area for the sender to instruct the recipient to execute arbitrary algorithms. The contract must define accepted parameters.

| Header parameter | Role | How to Specify in Contract |
| --- | --- | --- |
| **alg** | JWS protection or JWE key management algorithm | Specific allowlist, bound to appropriate key types |
| **enc** | JWE content encryption algorithm | Accept only configured algorithms |
| **typ** | Object-type hint | Used to distinguish token profiles when needed |
| **cty** | Inner content type, commonly used with nested JWTs | Accept only values matching the nesting profile |
| **kid** | Key selection hint | Look up strictly within trusted key set |
| **crit** | Declares extension parameters that must be understood | Reject if any element is unsupported |
| **b64** | Extension controlling Base64url encoding of JWS payload | Reject for standard JWT profiles; JWT does not use unencoded payload option |
| **zip** | Plaintext compression before JWE encryption | Allow only if profile supports and risk-assessed |

### Unknown critical parameters

If the protected header contains **crit**, every listed parameter must be understood and processed by the recipient per its specification. Unknown critical parameters must never be ignored. If unsupported, reject the token.

### Unencoded JWS payload

RFC 7797 defines the **b64** extension to represent non-Base64url JWS payloads in certain cases. This is an extension for JWS; **JWT must not use the unencoded payload option**. RFC 7519 JWT endpoints must reject this form. Do not enable support merely because the underlying JOSE library can handle the extension.

## 8. Nested JWTs Must Be Explicitly Specified

A JWT can contain another JWT, such as signing first and then encrypting:

~~~text
JWT Claims Set
      |
      v
JWS Compact (signed)
      |
      v
JWE Compact (encrypts JWS)
      |
      v
Recipient decrypts JWE
      |
      v
Verify inner JWS
      |
      v
Validate claims
~~~

In a nested JWT profile, the outer header commonly uses **cty: "JWT"** to indicate the inner content is a JWT. The contract must specify:

- Whether the outer layer is JWS or JWE.
- Whether the inner layer is JWS or JWE.
- Order of signing and encryption.
- Trusted issuers and keys at each layer.
- Which audience and claims are checked at which layer.
- Whether there is a nesting depth limit.

If an endpoint does not require nested JWTs, reject them rather than automatically decrypting/parsing multiple layers. When both content confidentiality and issuer authentication are needed, sign-then-encrypt is typically appropriate; the recipient decrypts the outer layer and then verifies the inner signature.

## 9. Accepting a Representation Does Not Mean Accepting Any Algorithm

Two tokens can use the same Compact form while differing in algorithm, key, or profile. Accepting a serialization does not mean accepting every algorithm proposed by the header.

For example, an endpoint allowing only JWS Compact and RS256 must still reject:

- Tokens declaring HS256.
- Tokens using keys not belonging to a trusted issuer.
- Tokens whose kid is not found in the valid key set.
- Tokens using alg: none.
- Tokens with unsupported critical extensions.
- Tokens whose claims fail schema or audience checks.

Conversely, a JWS with a valid signature packaged as JWS JSON Serialization may still be rejected by an endpoint if the contract accepts only JWT Compact. **Validity under a JOSE specification does not automatically mean acceptance by every application.**

## 10. Contract-Driven Representation Verification Flow

~~~mermaid
flowchart TD
    A["Receive token or JOSE object"] --> B["Determine endpoint profile"]
    B --> C{"Serialization permitted?"}
    C -- "No" --> X["Reject"]
    C -- "Yes" --> D["Check structure and size limits"]
    D --> E["Match headers and extensions against allowlist"]
    E --> F{"Algorithm, key, and token type match?"}
    F -- "No" --> X
    F -- "Yes" --> G["Verify JWS or authenticated-decrypt JWE"]
    G --> H{"Cryptographic protection valid?"}
    H -- "No" --> X
    H -- "Yes" --> I["Process nesting if profile allows"]
    I --> J["Validate claims, issuer, audience, and timestamps"]
    J --> K{"Claims satisfy contract?"}
    K -- "No" --> X
    K -- "Yes" --> L["Apply authorization"]
~~~

The flow should proceed in order:

1. **Select profile per endpoint:** determine which token type and representation the endpoint expects.
2. **Validate serialization:** correct segment count and Compact format, or correct JOSE JSON schema if the endpoint is designed for JSON Serialization.
3. **Validate headers:** accept only declared parameters, extensions, and algorithms.
4. **Select key:** retrieve key from trusted source bound to the issuer and proper usage purpose.
5. **Verify/decrypt:** verify JWS or authenticated-decrypt JWE; do not use claims before completion.
6. **Handle nesting:** execute only if permitted by the contract, in the specified order and depth limits.
7. **Validate claims:** verify issuer, audience, timestamps, data types, and mandatory claims.
8. **Authorize:** check permissions for the specific action and resource.

## 11. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Accepting all JOSE forms because the parser can read them | Expands accepted token scope beyond application design | Accept only serializations declared by the profile |
| Confusing JWS JSON Serialization with JWT Compact | Endpoint may mishandle object types | Distinguish JOSE objects from JWT representations |
| Automatically trying JWS, then JWE, then JSON Serialization | Creates multiple processing paths and confusion risks | Select profile from endpoint/trusted configuration |
| Accepting algorithms from the header | Can lead to algorithm confusion | Allowlist algorithms and key types |
| Ignoring unsupported crit | Skips mandatory extension handling | Reject unknown critical parameters |
| Enabling b64:false for JWT | Accepts payload format incompatible with JWT profile | Reject unencoded payload option |
| Allowing unbounded nesting | Parser may mishandle layers or exhaust resources | Specify nesting and enforce depth limits |
| Treating a valid signature as sufficient | Skips issuer, audience, time, and permission checks | Validate completely after verification |
| Sharing one profile across all token types | Access tokens, ID tokens, or other tokens get substituted | Separate profiles by token type and endpoint |

## 12. Token Contract Design Checklist

Before implementing a JWT/JOSE-receiving endpoint, answer:

- Does the endpoint accept JWT or generic JOSE objects?
- Is the token JWS, JWE, or nested JWT?
- Does it accept only Compact Serialization, or also JOSE JSON Serialization?
- If JSON Serialization is supported, Flattened or General? Are multiple signatures/recipients supported?
- Which headers are mandatory, and which are optional?
- Which algorithms and key types are allowed?
- Where are keys sourced from and which issuers are they bound to?
- Which extensions are supported? How are crit, b64, and zip handled?
- Is alg: none allowed? For standard bearer access tokens, the answer should be no.
- Which claims are mandatory, what are their data types, and what is the null policy?
- How are issuer, audience, expiration, and token type verified?
- Is nesting permitted, and up to what depth?
- How will malformed tokens or verification failures be rejected?

**Takeaway:** JOSE provides multiple serializations and protection mechanisms, but each application should accept only the scope defined by its contract. JWT per RFC 7519 uses JWS Compact or JWE Compact. JWS/JWE JSON Serialization are distinct JOSE forms requiring a separate profile if an application intends to process them. The contract must specify token purpose, serialization, headers, algorithms, keys, extensions, nesting, claims, and verification workflow before the application uses any data.

### Normative References

- **RFC 7515 — JSON Web Signature (JWS):** Compact, Flattened, and General JSON Serialization.
- **RFC 7516 — JSON Web Encryption (JWE):** Compact, Flattened, and General JSON Serialization.
- **RFC 7519 — JSON Web Token (JWT):** JWT representation via JWS Compact or JWE Compact, claims, and nested JWT.
- **RFC 7797 — JSON Web Signature (JWS) Unencoded Payload Option:** b64 extension and restrictions for JWT.
- **RFC 8725 — JSON Web Token Best Current Practices:** validating algorithms, issuers, audiences, token types, and safe nesting.
