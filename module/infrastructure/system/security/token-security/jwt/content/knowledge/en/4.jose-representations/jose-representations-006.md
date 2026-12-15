# Multiple Signatures or Multiple Recipients in JSON Representations

## 1. Two Different Problems in JOSE

In **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)**, JOSE's JSON representations allow a message to have multiple signatures or multiple recipients. These two capabilities solve two different security problems:

- **Multiple signatures in JWS JSON General Serialization:** multiple keys/signers jointly authenticate the integrity and origin of **a single shared payload**. Each signature is created and verified independently.
- **Multiple recipients in JWE JSON General Serialization:** multiple recipients are granted the ability to decrypt **a single shared ciphertext**. The content is encrypted once; key-management metadata is generated individually so each recipient can recover the Content Encryption Key (CEK).

Therefore, do not confuse them:

| Question | Multi-Signature JWS | Multi-Recipient JWE |
| --- | --- | --- |
| Who participates? | Signers or message attestors | Recipients authorized to read the content |
| JSON structure | `signatures` array | `recipients` array |
| Shared part | Payload | Protected Header, IV, ciphertext, tag, and AAD |
| Per-member part | Protected/unprotected header and signature | Recipient header and Encrypted Key |
| Repeated operation | Sign/verify each signature individually | Manage key/recover CEK per recipient |
| Automatically creates a threshold policy? | No | No |

These are capabilities of **General JSON Serialization**. JWS Flattened represents only one signature; JWE Flattened represents only one recipient. Compact forms also have only one signature or one recipient respectively.

## 2. JWS General: Multiple Signatures on the Same Payload

### 2.1. The signatures Structure

JWS JSON General Serialization contains a shared `payload` and a `signatures` array. Each element of the array is a separate signature/MAC:

```json
{
  "payload": "<payload-base64url>",
  "signatures": [
    {
      "protected": "<protected-header-A-base64url>",
      "header": {
        "kid": "signer-A"
      },
      "signature": "<signature-A-base64url>"
    },
    {
      "protected": "<protected-header-B-base64url>",
      "header": {
        "kid": "signer-B"
      },
      "signature": "<signature-B-base64url>"
    }
  ]
}
```

The values in angle brackets are placeholders only, not verifiable signatures or tokens.

Meaning:

- `payload` is the shared data authenticated by all signatures.
- `signatures` is an array containing one or more signatures.
- `protected` is the signature's own protected header, UTF-8 encoded then base64url encoded.
- `header` is the signature's own unprotected header, if present.
- `signature` is the corresponding digital signature or MAC output.

Each signature can use a different algorithm and key. For example, party A may use RSA-PSS with SHA-256 (`PS256`), while party B uses ECDSA P-256 with SHA-256 (`ES256`). The recipient must verify each signature using the exact algorithm and key permitted by trust policy.

**The payload appears only once.** General Serialization does not create separate payload copies per signer, nor does it make a later signature sign an earlier signature. Each signature independently binds to the shared payload and its own protected header.

### 2.2. Per-Signature Signing Input

In standard JWS, let:

- `protected_i`: the base64url string of the protected header in the *i*-th signature.
- `payload`: the shared base64url string of the payload.

The signing input of the *i*-th signature is:

```text
signingInput_i = ASCII(protected_i + "." + payload)
signature_i = SIGN_OR_MAC(alg_i, key_i, signingInput_i)
```

Because protected headers can differ, **the signing inputs of the signatures are not necessarily identical**, even though the payload is the same. The verifier must use the exact protected segment and payload segment received, without parsing JSON and re-serializing before verification.

A signature's unprotected header is not included in the signing input. If `kid` is placed in this region, it is only a lookup hint; the final key must still come from a trusted source and must be compatible with an accepted algorithm.

### 2.3. Each Signature Can Have Its Own Algorithm Policy

Example of two protected headers:

```json
{
  "alg": "PS256",
  "typ": "application/example"
}
```

```json
{
  "alg": "ES256",
  "typ": "application/example"
}
```

The two headers can belong to two different signatures over the same payload. Allowing multiple algorithms does not mean the recipient may accept any `alg` value supplied by the message. Every algorithm must be in the context's allowlist, the key must match the key type, and policy must clearly specify which signatures are recognized.

In a security profile, `alg` should be placed in the protected header to bind the algorithm to the signature. Even when `alg` is in the protected header, the recipient must still check the allowlist; a valid signature does not grant permission to use a weak or disallowed algorithm.

## 3. Multi-Signature Acceptance Policies

JWS General Serialization merely **carries** multiple signatures. It does not define their business semantics. The application must determine which signatures must be valid and what conditions lead to accepting the payload.

### 3.1. Common Policy Types

| Policy | Acceptance Condition | Example |
| --- | --- | --- |
| **Single trusted signature** | At least one valid signature from a party/key in an authorized set | Confirmation from one of several authorized service providers |
| **All signatures required** | Every required signer has a valid signature | Both creator and approver must sign |
| **Specific group of signatures** | A designated set of signer identities must appear and be valid | Legal representative and internal control |
| **N-of-M threshold** | At least N distinct signers in a group of M are verified | Requires 2 of 3 board members |

These policies are application logic layered atop JWS verification results. The `signatures` array by itself cannot express "requires 2 of 3 signatures", nor does it identify which `kid` belongs to an authorized party.

### 3.2. Why Multiple Signatures Do Not Automatically Create Threshold Signatures

Suppose a message has three valid signatures. JWS reports that the three corresponding checks succeeded under the selected keys/algorithms. JWS does not know:

- Whether the three keys belong to three distinct individuals.
- Whether one individual owns multiple keys.
- Whether any specific signature is mandatory under an approval workflow.
- Whether 2/3, 3/3, or just one signature is required.
- Whether a signature has been revoked or a signer no longer has approval authority.

To implement an N-of-M policy, the system must map verified keys to trusted identities/roles, deduplicate signers so one person is not counted twice, check authorization status, and apply the threshold rule separately. This is an **application-layer approval rule**, not a threshold cryptography feature of JWS.

### 3.3. Ordering and Duplicate Signatures

Do not use array index position in `signatures` to infer signer hierarchy or trust level. If business logic has an approval sequence, that order must be bound within signed data or another trusted workflow.

Similarly, do not count two entries with the same `kid` or the same key as two independent signers. Signer identity must be derived from the verified key and identity/authorization management sources.

## 4. Multi-Signature JWS Creation and Verification Flow

### 4.1. Creator

1. Prepare a single payload and serialize it into bytes.
2. Determine the list of signers/keys and algorithm policy.
3. For each signer, create an individual protected header containing `alg` and required protected parameters.
4. Base64url-encode the protected header and payload.
5. Construct a separate signing input for each signature.
6. Sign/MAC with the corresponding key and create an entry in the `signatures` array.
7. Combine the entries with the shared payload into JWS General JSON.

### 4.2. Recipient

1. Parse JSON strictly; check structure, cap the signature count, and reject duplicate JSON member names.
2. Extract the shared payload segment and preserve its original representation.
3. For each signature, decode its protected header, check for duplicate parameter names between protected/unprotected headers, and process `crit`.
4. Verify `alg` is on the allowlist and compatible with the key.
5. Select the key from the trusted key set for the issuer/partner and `kid` (if present).
6. Construct the signing input from that signature's protected segment and the shared payload segment.
7. Verify the signature/MAC and record the result along with the authenticated identity/key.
8. Apply policy: all, one permitted signature, mandatory group, or N-of-M.
9. Accept the payload only after the policy is satisfied.

```mermaid
flowchart TD
    A["Receive JWS General JSON"] --> B["Parse and validate structure"]
    B --> C["Read shared payload"]
    C --> D["Iterate over signatures[] entries"]
    D --> E["Read protected header of signature i"]
    E --> F["Check alg, crit, and trusted key"]
    F --> G["Construct signingInput_i"]
    G --> H{"Signature i valid?"}
    H -->|Yes| I["Record valid signer/key"]
    H -->|No| J["Record failure"]
    I --> K{"More signatures?"}
    J --> K
    K -->|Yes| D
    K -->|No| L["Apply signature policy"]
    L --> M{"Policy satisfied?"}
    M -->|No| N["Reject payload"]
    M -->|Yes| O["Accept payload"]
```

Illustrative pseudocode:

```text
function verifyMultiSignatureJws(jws, policy, trustedKeys):
    require isStrictJsonObject(jws)
    rejectDuplicateJsonMemberNames(jws)
    require isBase64UrlString(jws.payload)
    require isNonEmptyArray(jws.signatures)
    require length(jws.signatures) <= policy.maxSignatures

    results = []

    for entry in jws.signatures:
        protectedSegment = entry.protected or ""
        protected = parseProtectedHeader(protectedSegment)
        unprotected = entry.header or {}

        require noDuplicateNames(protected, unprotected)
        require criticalParametersAreSupported(protected)
        require protected.alg in policy.allowedAlgorithms

        key = selectKeyFromTrustedSource(
            trustedKeys,
            policy.expectedIssuer,
            protected.kid or unprotected.kid,
            protected.alg
        )
        require key exists and isCompatible(key, protected.alg)

        signingInput = ASCII(protectedSegment + "." + jws.payload)
        signature = base64urlDecodeStrict(entry.signature)
        valid = verifySignatureOrMac(
            protected.alg, key, signingInput, signature
        )

        results.append({
            "valid": valid,
            "principal": trustedPrincipalFor(key),
            "keyId": trustedKeyIdFor(key)
        })

    require policy.acceptanceRule(results)
    return base64urlDecodeStrict(jws.payload)
```

This is high-level pseudocode. Key lookup from an unprotected `kid` must serve only as a hint; the resolved key must belong to a configured trusted source. `acceptanceRule` must verify distinct identities, roles, authorization status, and specific signature conditions, rather than merely counting entries with `valid = true`.

## 5. JWE General: Multiple Recipients Decrypting the Same Content

### 5.1. The recipients Structure

JWE JSON General Serialization has one shared encrypted dataset and a `recipients` array. Each recipient has its own entry to recover the CEK:

```json
{
  "protected": "<protected-header-base64url>",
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
  "iv": "<shared-iv>",
  "ciphertext": "<shared-ciphertext>",
  "tag": "<shared-authentication-tag>"
}
```

This is an illustrative structure; placeholder values cannot be decrypted. In the example, the shared Protected Header may contain `enc`, such as `A256GCM`. Each recipient has a key management algorithm (`alg`) and `kid` matching its key.

Components:

- `protected`: shared integrity-protected header for the entire JWE.
- `recipients`: list of recipients authorized to recover the CEK.
- `header`: parameters specific to the recipient under consideration.
- `encrypted_key`: CEK encrypted/wrapped for that recipient; if the algorithm uses no Encrypted Key, the value is an empty string per JWE JSON rules.
- `iv`, `ciphertext`, `tag`: a single set shared across all recipients.
- `aad`: additional data that is authenticated but not encrypted, if present.

### 5.2. Encrypt Content Once, Manage CEK Per Recipient

Multi-recipient JWE **does not create a separate ciphertext for each recipient**. The sender generates or establishes a single CEK to encrypt the plaintext once. That CEK is then distributed to each recipient using its respective key management algorithm:

1. Prepare the plaintext and CEK.
2. Select a shared `enc`, such as `A256GCM`.
3. Encrypt the plaintext with CEK, IV, and AAD, obtaining ciphertext and tag.
4. For each recipient, use its key and `alg` to encrypt/wrap the same CEK or establish CEK recovery per the algorithm's rules.
5. Place each key management output into the corresponding recipient's `encrypted_key`.
6. Package the single ciphertext/IV/tag set together with all recipient entries in General JSON.

```mermaid
flowchart TD
    P["Plaintext"] --> CEK["Shared CEK"]
    CEK --> ENC["Encrypt content once<br/>with enc + IV + AAD"]
    ENC --> DATA["Ciphertext + IV + Tag"]
    CEK --> A["Key management per alg A"]
    CEK --> B["Key management per alg B"]
    CEK --> C["Key management per alg C"]
    A --> EA["Encrypted Key A"]
    B --> EB["Encrypted Key B"]
    C --> EC["Encrypted Key C"]
    DATA --> JWE["JWE General JSON"]
    EA --> JWE
    EB --> JWE
    EC --> JWE
```

`alg` values can differ among recipients, but the content encryption algorithm `enc` and content encryption inputs are shared. Algorithm configuration must ensure every recipient can recover **the same CEK**. For example, a direct key-agreement mode that derives a separate pairwise CEK per key pair cannot arbitrarily be used as if distributing a single shared CEK; an appropriate key-management mode, such as agreeing on a KEK and wrapping the CEK, must be chosen when multiple recipients are needed.

### 5.3. One Recipient Decrypting Suffices

Multi-recipient JWE means: **each listed recipient can independently recover the CEK and decrypt the same content**, provided it holds the appropriate key. A recipient only needs to process one recipient entry it has access to; not all recipients need to participate together.

Consequently:

- Adding a recipient expands who can read the plaintext.
- Recipient A does not need Recipient B's key or approval.
- JWE General is not a consensus or threshold-encryption mechanism.
- If multiple people must approve before content can be read, additional controls or an appropriate threshold cryptography/secret sharing solution must be designed; merely adding entries to `recipients` does not create an N-of-M condition.

## 6. Multi-Recipient JWE Creation and Decryption Flow

### 6.1. Sender

1. Determine the list of recipients authorized to receive the same content.
2. Select `enc` and generate CEK/IV per algorithm requirements.
3. Construct the shared Protected Header and AAD.
4. Encrypt the plaintext once to produce ciphertext and Authentication Tag.
5. For each recipient, select a policy-permitted `alg` compatible with its key; generate the corresponding `encrypted_key`.
6. Create a `recipients` entry for each recipient.
7. Verify headers contain no duplicate parameter names across Protected Header, Shared Unprotected Header, and Per-Recipient Header.
8. Output JWE General JSON.

### 6.2. Recipient

1. Parse the JSON object strictly and check that recipient count is within limits.
2. Identify one's own recipient entry from trusted configuration/identity; do not blindly try every key.
3. Merge Protected Header, Shared Unprotected Header, and the recipient's header; reject duplicate parameter names.
4. Validate `alg`, `enc`, `crit`, `kid`, and key policy.
5. Use the matching private/symmetric key to recover the CEK from `encrypted_key`, or perform key agreement per the algorithm.
6. Reconstruct AAD from the Protected Header and `aad` field (if present).
7. Decrypt the ciphertext and verify the Authentication Tag.
8. Only when the tag is valid, pass the plaintext to the processing layer.

If a recipient lacks the corresponding key or cannot recover the CEK, attempting that recipient fails; another valid recipient can still decrypt the same JWE. Never return partial plaintext before tag verification succeeds.

## 7. Comparing Multi-Signature JWS and Multi-Recipient JWE

| Property | Multi-Signature JWS General | Multi-Recipient JWE General |
| --- | --- | --- |
| Purpose | Collect multiple authentication proofs for the same payload | Grant decryption access for the same content to multiple parties |
| JSON array | `signatures` | `recipients` |
| Shared data | Payload | Protected Header, IV, ciphertext, tag, AAD |
| Per-member data | Protected/unprotected header and signature | Recipient header and encrypted_key |
| What does each member do? | Signs or verifies the payload | Recovers CEK and decrypts the payload |
| Can members use different algorithms? | Yes, per each signature's policy | `alg` can differ; `enc` remains shared |
| Protocol-level minimum condition | Each signature is checked individually | At least one valid recipient can decrypt and authenticate |
| Automatically creates a quorum? | No | No |
| Content confidentiality? | No; JWS payload is not encrypted | Yes; ciphertext is encrypted and authenticated |

A helpful mnemonic:

- **Multi-signature JWS:** "Who has attested to this message?"
- **Multi-recipient JWE:** "Who is able to read this message?"

## 8. Combining Signatures and Multiple Recipients

A JOSE workflow may require both origin authentication and confidentiality:

1. Content is signed with JWS so recipients can verify the signer(s).
2. The signed object is encrypted with JWE so only recipients provisioned to recover the CEK can read it.
3. If JWE General is used, the same ciphertext can be delivered to multiple recipients, each with its own mechanism to recover the CEK.

In the **Nested JWT** model per RFC 7519, the standard nested JWT structure uses an inner JWT in Compact form, e.g., a JWS Compact token placed as the plaintext of a JWE Compact token. If the inner JWS layer is replaced with General JWS JSON to carry multiple signatures, that becomes a general JOSE structure defined by application protocol, **no longer a standard RFC 7519 JWT Compact representation**.

For content requiring both multiple signatures and multiple recipients, a JOSE envelope consisting of JWS JSON General protected by JWE JSON General can be designed. The protocol must explicitly specify processing order, content type (`cty` if used), trusted keys/issuers, signature policy, and recipient policy. The recipient must decrypt the JWE, verify each JWS signature, and then apply the acceptance policy before using the payload.

**Encryption does not replace signatures.** Anyone holding the recipient's public encryption key can construct a JWE that the recipient can decrypt; if proving that content was issued by a specific issuer is required, a signature or an appropriate origin-authentication mechanism must be verified.

## 9. Risks and Controls

### 9.1. Counting entries instead of verifying identities

An attacker could add multiple signatures from the same key or untrusted keys. If an application merely counts entries in `signatures`, it may falsely satisfy approval requirements.

**Control:** map verified keys to trusted principals/roles; count distinct signers; check permissions and authorization status at acceptance time.

### 9.2. Accepting an arbitrary signature

A valid signature is not necessarily from an authorized party. Message-supplied `kid` or `alg` values do not independently establish identity.

**Control:** key sources must be tied to configured issuers/partners; algorithms must be allowlisted; policy must explicitly specify accepted signers/key groups.

### 9.3. Treating multiple recipients as requiring multiple people to open

In JWE General, a single recipient can independently recover the CEK and read the plaintext. Adding recipients does not create a quorum.

**Control:** list only parties actually permitted to read the content. If multi-party control is required, use separate approval mechanisms or threshold cryptography.

### 9.4. Exposing content via unintended recipients

Every additional recipient is another party able to read the same plaintext. Sending a JWE to a broader list than business rules require can leak data.

**Control:** validate the recipient list before creating the JWE; verify `kid`, certificates, and key sources; restrict CEK distribution rights.

### 9.5. Mixing incompatible algorithms or keys

A multi-recipient JWE shares a single CEK and `enc`; if key management configuration is incompatible, recipients may fail to recover the CEK or the system may mishandle decryption.

**Control:** validate each `alg` against its key and ensure the mode can distribute the same CEK to all recipients. Do not arbitrarily mix direct key agreement with CEK wrapping modes.

### 9.6. Trusting unprotected headers

Per-signature or per-recipient unprotected headers can be modified without breaking signature/tag verification. An unprotected `alg`, `kid`, or URL cannot unilaterally determine key policy.

**Control:** protect parameters that require protection when the structure permits; bind all key/algorithm selections to trusted configuration; reject duplicate header names and unsupported critical parameters.

### 9.7. Unbounded sizes and counts

Excessively large `signatures` or `recipients` arrays can inflate verification costs, key operations, memory allocation, and processing time.

**Control:** enforce limits on JSON size, payload size, signature count, recipient count, and total cryptographic work; reject malformed structures early.

### 9.8. Misunderstanding recipient revocation

Removing a recipient from a stored JWE prevents that recipient from decrypting **the modified JSON copy** only if they have not already saved the Encrypted Key/CEK. However, previously extracted plaintext or CEKs cannot be revoked. For new content, create a fresh JWE and manage keys/recipients with clear lifecycles.

**Control:** treat granting read access as irreversible for already-decrypted data; use versioned key encryption, lifetimes, and rotation procedures for subsequent messages.

## 10. Design Checklist

- [ ] Clearly distinguish whether the problem requires multiple authenticating signatures or multiple decrypting recipients.
- [ ] Use JWS General when multiple signatures over one payload are needed; use JWE General when multiple recipients for one ciphertext are needed.
- [ ] Do not use Flattened or Compact if the protocol requires multi-member arrays.
- [ ] For JWS, verify each signature over its exact protected header and original payload.
- [ ] Map verified keys to identities/authorizations; do not double-count signers.
- [ ] Explicitly define all / subset / N-of-M signature policies.
- [ ] For JWE, generate one CEK and encrypt content once; manage the CEK individually per recipient.
- [ ] Ensure every recipient can recover the same CEK and shares the same `enc`.
- [ ] Include only parties authorized to read the content in `recipients`.
- [ ] Do not treat multiple recipients as requiring multiple parties to jointly approve or decrypt.
- [ ] Validate protected/unprotected headers, duplicate parameter names, `crit`, algorithm allowlists, and key sources.
- [ ] Accept the payload only after required signatures or the Authentication Tag have been verified.
- [ ] Cap signature count, recipient count, payload size, and processing resources.
- [ ] Explicitly determine whether the structure is an RFC 7519 JWT or a general JOSE envelope.

## 11. Self-Check Questions

**Question 1.** In JWS General Serialization, do the signatures share the same payload?

**Answer:** Yes. The payload appears once and is shared; each signature has its own protected header, signing input, and signature value.

**Question 2.** Does JWS General automatically guarantee that all signatures must be valid?

**Answer:** No. The application must specify which signatures are mandatory and what conditions govern payload acceptance.

**Question 3.** Do three valid signatures automatically equal three distinct approvers?

**Answer:** No. Verified keys must be mapped to unique identities and roles/authorizations must be checked; one person could hold multiple keys.

**Question 4.** In JWE General, is the ciphertext encrypted separately for each recipient?

**Answer:** No. Plaintext is encrypted once; ciphertext, IV, and tag are shared. Encrypted Keys / CEK management info are generated individually for each recipient.

**Question 5.** Can one recipient decrypt a JWE General object without the other recipients?

**Answer:** Yes. Any recipient provisioned with the ability to recover the CEK can independently decrypt and authenticate the same content.

**Question 6.** Can JWE General use different `alg` values for different recipients?

**Answer:** Yes, because each recipient can use its own CEK management method; however, `enc` and the content encryption data remain shared, and each configuration must support the same CEK.

**Question 7.** Does adding multiple recipients create an N-of-M decryption threshold?

**Answer:** No. Only one recipient able to recover the CEK is needed. Threshold control requires a separate mechanism.

**Question 8.** Can JWS General JSON be used in place of JWT Compact in a protocol requiring RFC 7519 JWT?

**Answer:** No. JWS General JSON is a general JWS representation; RFC 7519 JWTs use JWS Compact or JWE Compact.

## 12. Normative References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS General/Flattened JSON Serialization, `signatures` array, signing input, and verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE General/Flattened JSON Serialization, `recipients` array, CEK, Encrypted Key, and AAD.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and JWK Set.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): signature/MAC, key management, and content encryption algorithms.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Claims Set, Compact Serialization, and Nested JWT.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security practices for algorithms, keys, token types, and verification context.

**Takeaway:** JWS General uses `signatures[]` so multiple keys can authenticate the same payload; JWE General uses `recipients[]` so multiple parties can recover the same CEK and read the same ciphertext. Both signature policy and recipient lists must be controlled by the application. Multiple signatures do not automatically create a quorum; multiple recipients do not require all of them to participate in decryption.
