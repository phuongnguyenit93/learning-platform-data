# Subject Public Key and Issuer Signature

A digital certificate must answer two distinct questions: **which public key is bound to the subject?** and **who attests to that binding?** In an X.509 certificate, the Subject Public Key Info (SPKI) field contains the subject's public key along with algorithm information. The issuer's digital signature protects the signed portion of the certificate, enabling the recipient to verify that the contents have not been altered since the issuer signed them.

These two components work together to provide independently verifiable evidence. The subject's public key is used according to the purposes stated in the certificate; the issuer's signature is verified using the issuer's public key. A valid signature is an important step, but trust path validation, identity, validity period, intended usage, and certificate status must still be checked before acceptance.

## 1. Two Roles to Distinguish in a Certificate

Consider a certificate issued to a server, user, or device. At least two public key roles are involved:

- **Subject public key:** the key that the certificate binds to the identity in the `Subject` field and related attributes. The corresponding private key is controlled by the subject and must be protected.
- **Issuer public key:** the key located in the issuing authority's or superior CA's certificate. This key is used to verify the signature that the issuer placed on the certificate under evaluation.

Relationship example:

~~~text
Subject's certificate
    |
    +-- Subject
    |      Identity described by the certificate
    |
    +-- Subject Public Key Info
    |      Subject's public key
    |
    +-- Issuer
    |      Name of the issuing authority
    |
    +-- Signature Algorithm
    |      Algorithm used to sign the certificate
    |
    +-- Signature Value
           Signature created by the issuer

Issuer's certificate
    |
    +-- Subject Public Key Info
           Public key used to verify the
           signature on the subject certificate
~~~

Never confuse the subject's public key with the public key used to verify the issuer's signature. They belong to different roles, usually reside in different certificates, and serve different verification checks.

## 2. What Does Subject Public Key Info Contain?

In the X.509 structure, the `subjectPublicKeyInfo` (SPKI) field contains:

1. **algorithm:** an `AlgorithmIdentifier` structure specifying the public key algorithm type and related parameters, if any.
2. **subjectPublicKey:** a `BIT STRING` containing the public key representation according to that algorithm's rules.

Conceptually, the structure looks like this:

~~~text
SubjectPublicKeyInfo
    |
    +-- algorithm
    |      +-- algorithm identifier
    |      +-- algorithm parameters (if present)
    |
    +-- subjectPublicKey
           +-- BIT STRING containing key data
~~~

SPKI is not merely a raw sequence of public key bytes. The algorithm identifier tells the recipient how to interpret the data inside the `BIT STRING` and which cryptographic operations can be applied.

Conceptual examples:

| Key Type | Information Described by SPKI | Common Uses |
|---|---|---|
| RSA key | Public components of the RSA key and algorithm identifier | Signature verification or public-key operations permitted by policy |
| Elliptic-curve key | Curve and public point according to the specified encoding | Signature verification or key agreement under an appropriate algorithm |
| EdDSA key | Algorithm identifier and corresponding public key data | Signature verification under that algorithm |

These are examples of algorithm families, not an exhaustive list. The mere presence of a key type in SPKI does not mean all uses are allowed. The verifier must evaluate Key Usage, Extended Key Usage, cryptographic policy, and protocol context.

### Why Must Algorithm and Parameters Be Interpreted Accurately?

A recipient cannot arbitrarily choose how to decode the `BIT STRING`. It must interpret it according to the SPKI algorithm identifier and parameters. If the identifier or parameters are unsupported, invalid, or violate policy, the certificate must be rejected under system rules.

Some algorithms require explicit parameters; others require parameters to be absent or follow specific rules. Do not arbitrarily normalize, omit, or substitute parameters by guessing, as doing so can cause two parties to interpret the key differently or accept an invalid structure.

## 3. What Is the Subject's Public Key Used For?

The public key in SPKI is the key a verifier can use to check a cryptographic operation produced with the corresponding private key. Depending on the key type and the purposes permitted by the certificate, that operation may be:

- Verifying the subject's digital signature.
- Verifying proof of possession of the private key during an authentication protocol.
- Participating in a key establishment or key protection mechanism according to the designated protocol.

For example, in server authentication, the certificate may contain a public key bound to the server's hostname. During the connection session, the server must prove it controls the corresponding private key. The recipient uses the public key in SPKI to verify the proof generated by the server.

The critical point is that **having a certificate does not equate to proving control over the private key**. A certificate can be copied and sent to anyone because it is not secret data. An attacker can obtain a copy of a public certificate; without the private key, they still cannot produce valid proof in a properly designed protocol.

## 4. Which Part Does the Issuer Signature Protect?

An X.509 certificate has an outer structure consisting of three main parts:

~~~text
Certificate
    |
    +-- tbsCertificate
    |
    +-- signatureAlgorithm
    |
    +-- signatureValue
~~~

- **tbsCertificate** is the signed content of the certificate. Its name stands for "to be signed certificate".
- **signatureAlgorithm** specifies the signature algorithm used in the outer layer of the certificate.
- **signatureValue** contains the digital signature value produced by the issuer.

The `tbsCertificate` portion typically contains the version, serial number, inner declared signature algorithm, issuer, validity, subject, `subjectPublicKeyInfo`, and extensions. Because SPKI resides inside `tbsCertificate`, the issuer signature protects both the subject's public key and the attributes signed alongside it.

Conceptually, the signing process is:

~~~text
Issuer prepares tbsCertificate
             |
             v
Encode using DER
             |
             v
Compute signature using issuer's private key
             |
             v
Create Certificate containing:
  tbsCertificate
  signatureAlgorithm
  signatureValue
~~~

In X.509, the signed data is the DER representation of the `TBSCertificate` structure. DER (Distinguished Encoding Rules) ensures the same ASN.1 structure has one canonical byte representation. The verifier must validate the signature over the exact bytes encoded under this rule, not over displayed text or an arbitrary reconstruction.

If any signed field—such as subject, SPKI, validity period, or an extension—is modified, the corresponding DER data changes and the original signature will no longer verify against the issuer's public key.

### The Signature Does Not Encrypt the Certificate

The issuer signature provides integrity verification and origin attestation within a trust chain. It does not conceal the certificate contents. A recipient can read the subject, SPKI, issuer, validity, and public extensions without any secret key.

Nor does the signature by itself establish that the issuer is a trusted organization. The recipient must verify which issuer owns the public key used to check the signature and whether that issuer lies on a path terminating at an accepted trust anchor.

## 5. Which Key Does the Issuer Sign With and Which Key Does the Recipient Verify With?

The issuer creates the signature using the **issuer's private key**. The recipient verifies the signature using the **corresponding issuer's public key**, typically obtained from the issuer's certificate in the certification path.

~~~text
At issuance:

Issuer
  issuer's private key
          |
          v
  Sign tbsCertificate
          |
          v
  signatureValue

At verification:

Recipient
  issuer's public key
          |
          v
  Verify signature on tbsCertificate
          |
          v
  Signature valid or invalid
~~~

The subject's private key plays no part in the issuer signing the certificate. The subject's public key is included in the data signed by the issuer, while the signing of the certificate itself is performed by the issuer using the issuer's own private key.

This establishes a two-layer chain of evidence:

1. The issuer signature confirms that the issuer signed the content containing the subject's identity and public key.
2. A separate authentication protocol proves that the connecting party controls the private key corresponding to the subject's public key.

With only the first layer, the recipient knows the certificate was signed, but not whether the sender holds the private key. With only the second layer and no trusted identity binding, the recipient only knows the peer controls some key, not whom that key belongs to.

## 6. Signature Algorithm and Identifier Consistency

In the certificate structure, the signature algorithm appears in the `signature` field inside `tbsCertificate` and the `signatureAlgorithm` field in the outer `Certificate` layer. These identifiers must conform to standard rules and verification policy.

The recipient must check:

- Whether the signature algorithm is supported and permitted.
- Whether the algorithm parameters are valid and correctly interpreted.
- Whether the inner `signature` field in `tbsCertificate` and the outer `signatureAlgorithm` field are consistent as required by the format.
- Whether the signature verifies successfully over the exact DER-encoded `TBSCertificate` data.

The key algorithm identifier in SPKI and the issuer signature algorithm identifier are two separate pieces of information. For example, a subject may use one key type for authentication while the issuer uses a different key type to sign the certificate. Do not infer the certificate signing algorithm from the subject's key type.

### Common Mistakes When Interpreting Algorithms

| Mistake | Why It Is Wrong | How to Check |
|---|---|---|
| Assuming the SPKI algorithm is also the certificate signing algorithm | SPKI describes the subject's key; `signatureAlgorithm` describes how the issuer signed | Read and check the two identifiers separately |
| Ignoring algorithm parameters | Some algorithms require specific parameters or an absence rule | Validate against algorithm definitions and policy |
| Accepting weak algorithms because the signature verifies | A signature may be mathematically valid yet fail current security policy | Enforce an allowlist of approved algorithms and parameters |
| Verifying over arbitrarily transformed content | Input bytes no longer match the original DER `TBSCertificate` data | Use the exact parsed structure and canonical representation |

## 7. Why Is a Valid Signature Not Enough to Trust a Certificate?

Suppose a certificate's signature verifies successfully. That proves the signature matches the signed data when evaluated with the selected public key. Yet the recipient must still answer: does that public key actually belong to a trusted issuer?

The trust process must evaluate the entire path:

1. Identify the issuer of the certificate under inspection and locate a matching issuer certificate.
2. Verify the certificate signature using the issuer's public key.
3. Check whether the issuer certificate was issued by a valid superior CA.
4. Continue validating until the path terminates at a configured trust anchor.
5. Verify Basic Constraints, Key Usage, and issuance restrictions of intermediate CAs.
6. Verify validity period, revocation status, algorithms, identity, and intended usage of the end-entity certificate.

The `Issuer` field or `Authority Key Identifier` can help locate the matching parent certificate. They are path-building hints; by themselves they do not establish trust and do not replace signature verification.

A self-signed certificate may have a signature that verifies against its own public key. That only demonstrates internal signature consistency; it does not automatically make the certificate a trust anchor. Trust must come from an independent configuration or decision by the verifier.

## 8. Separating Certificate Signature Verification from Proof of Private Key Possession

These two checks often appear side by side, yet serve different purposes:

| Check | Verified Data | Key Used for Verification | What Is Proven |
|---|---|---|---|
| Certificate signature verification | DER-encoded `TBSCertificate` | Issuer's public key | Certificate contents were signed by the issuer and remain unaltered |
| Proof of subject key possession | Challenge or session-bound authentication data | Subject's public key in SPKI | The connecting party controls the corresponding private key |

Example in a TLS session:

- The server sends its certificate so the client can check the trust path, identity, and attributes.
- The server uses the subject's private key to generate a signature over handshake data according to the protocol.
- The client uses the subject's public key from SPKI to verify the handshake signature.

The signature on the certificate was created earlier by the CA; the signature on the handshake data is created by the server during the current session. Never confuse these two signatures, and never substitute the CA's signature for proof of possession of the server's private key.

## 9. Illustrative Scenario: Changing the Public Key in a Certificate

Suppose a CA issues a certificate to a service with SPKI containing public key `K1`. The CA signs the `TBSCertificate` data with the CA's private key. When the service connects, it proves control of the private key corresponding to `K1`.

If someone replaces `K1` with `K2` while keeping the old signature:

1. The `TBSCertificate` contents change.
2. The DER representation of `TBSCertificate` changes.
3. The old signature no longer matches the new data when verified with the CA's public key.
4. The verifier rejects the certificate because the signature is invalid.

If the service needs to change its key from `K1` to `K2`, the CA must issue a new certificate whose SPKI contains `K2` and re-sign the new `TBSCertificate`. The subject must also prove control of the private key corresponding to `K2` during authentication.

This scenario demonstrates how the issuer signature protects the binding between identity, public key, and signed attributes. It prevents an intermediary from silently swapping the public key inside a certificate while retaining the original signature.

## 10. Design and Operational Mistakes to Avoid

| Mistake | Consequence | Mitigation |
|---|---|---|
| Confusing the subject's public key with the issuer's public key | Verifying the wrong signature or using the wrong key in the protocol | Clearly distinguish key roles across certificates |
| Thinking SPKI contains only raw key bytes | Misinterpreting the key or algorithm | Inspect `AlgorithmIdentifier`, parameters, and `BIT STRING` |
| Thinking the issuer signature proves the subject holds the private key | Accepting someone who merely copied a public certificate | Require proof of private key possession in the protocol |
| Thinking a valid signature means the certificate is trusted | Accepting signatures from an untrusted CA | Build and validate the path to a trust anchor |
| Ignoring the signed `TBSCertificate` portion | Failing to detect altered certificate contents | Verify the signature over the exact DER data |
| Confusing the SPKI algorithm with the issuer signature algorithm | Applying the wrong policy or algorithm check | Evaluate both identifiers independently |
| Checking only the signature while skipping SAN or intended usage | Accepting a validly signed certificate for the wrong entity or role | Check identity and Key Usage / EKU |
| Trusting a self-signed certificate merely because its signature verifies | Creating an unverified trust point | Accept only when configured as a trust anchor via a trusted channel |
| Ignoring revocation and validity period | Continuing to accept a certificate that is no longer valid | Enforce validity and status checks per policy |

## 11. Checklist for Reading the Public Key and Issuer Signature

When reviewing an X.509 certificate, answer in sequence:

- [ ] What identity does `Subject` describe?
- [ ] Which algorithm identifier does SPKI contain?
- [ ] Are the algorithm parameters valid according to the corresponding rules?
- [ ] Which public key representation is contained in the `BIT STRING`?
- [ ] Which purposes do Key Usage and Extended Key Usage permit?
- [ ] Who is the `Issuer` of the certificate?
- [ ] Which algorithm is declared for the signature?
- [ ] Are the outer `signatureAlgorithm` and the inner signature identifier in `TBSCertificate` consistent?
- [ ] Does `signatureValue` verify successfully over the DER `TBSCertificate` using the issuer's public key?
- [ ] Do the issuer certificate and its path terminate at a trusted trust anchor?
- [ ] Do identity, validity period, revocation status, and other constraints satisfy policy?
- [ ] Does the party using the certificate prove control over the subject's private key in the current session?

The public key in SPKI states which key is bound to the subject; the issuer signature protects the certificate content carrying that binding. Only when the verifier checks the signature properly, trusts the issuer, and verifies that the subject currently controls the corresponding private key does the certificate provide a meaningful foundation for authentication.
