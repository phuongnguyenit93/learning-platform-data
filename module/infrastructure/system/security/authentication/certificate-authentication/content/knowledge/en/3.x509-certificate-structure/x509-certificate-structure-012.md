# Comparing Public Key Algorithms and the Algorithm Used by the CA to Sign Certificates

An X.509 certificate contains at least two algorithm specifications with distinct roles: the algorithm bound to the subject's public key and the algorithm used by the Certificate Authority (CA) to sign the certificate. These two items are frequently confused because both appear as `AlgorithmIdentifier` structures, yet they answer two different questions.

The algorithm in `SubjectPublicKeyInfo` describes the type of public key owned by the subject and how to interpret that key. The algorithm in the certificate's `signatureAlgorithm` field describes how the CA generated the signature protecting the certificate contents. When validating that signature, the verifier uses the issuing authority's public key from the corresponding CA certificate, not the public key of the subject being certified.

This lesson belongs to the `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION` module, `X.509 Certificate Structure` chapter. It covers general cryptographic and PKI principles, independent of programming language or deployment platform.

After this lesson, learners can:

- Distinguish the subject's public key algorithm from the algorithm the CA used to sign the certificate.
- Locate both algorithm fields within the X.509 certificate structure.
- Explain how to select the right public key to verify a certificate signature within a trust chain.
- Recognize common algorithm families and the parameters that must be checked.
- Evaluate algorithm policies and construct test cases for certificates, signatures, and trust paths.

## 1. Two Distinct Questions Within One Certificate

Consider a certificate issued by a CA to a service. The certificate may hold an ECDSA public key for the service, while the CA used an RSA key to sign the certificate. This is a valid configuration as long as the algorithms, parameters, and applicable policies are all approved.

Two roles must be separated:

| Information | Question Answered | What Is It Used For? |
|---|---|---|
| Subject's public key algorithm | What type of key is the public key in the certificate, and how must it be interpreted? | Determines how the subject's key is used in protocols or permitted purposes. |
| Certificate signing algorithm | Which algorithm did the CA use to create the signature protecting the certificate? | Determines how to verify the certificate signature using the issuing CA's public key. |

Example:

- The subject owns an EC key pair and publishes its public key inside the certificate.
- The CA owns an RSA key pair and uses its RSA private key to sign the subject's certificate.
- The verifier takes the RSA public key from the CA certificate to verify the certificate signature.
- When the subject needs to prove possession of its own key in a protocol, the peer uses the subject's EC public key per that protocol.

The CA using RSA does not turn the subject's key into RSA. Likewise, the subject using EC does not require the CA to use EC to sign the certificate. The two key pairs belong to different entities and serve different purposes.

## 2. Positions in the X.509 Structure

An X.509 certificate has the high-level structure:

```text
Certificate ::= SEQUENCE {
    tbsCertificate       TBSCertificate,
    signatureAlgorithm   AlgorithmIdentifier,
    signatureValue       BIT STRING
}

TBSCertificate ::= SEQUENCE {
    ...
    subjectPublicKeyInfo SubjectPublicKeyInfo,
    ...
    signature            AlgorithmIdentifier,
    ...
}

SubjectPublicKeyInfo ::= SEQUENCE {
    algorithm            AlgorithmIdentifier,
    subjectPublicKey     BIT STRING
}
```

Three locations merit attention:

1. `TBSCertificate.subjectPublicKeyInfo.algorithm` identifies the algorithm and parameters associated with the subject's public key.
2. `TBSCertificate.signature` describes the signature algorithm intended to sign the `TBSCertificate` portion.
3. `Certificate.signatureAlgorithm` describes the actual signature algorithm used to generate the outer `signatureValue`.

Under X.509/PKIX rules, the two fields describing the certificate signature algorithm—`TBSCertificate.signature` and `Certificate.signatureAlgorithm`—must contain the exact same `AlgorithmIdentifier`. They are not two independent algorithms. The verifier must verify this consistency according to standard rules, including how parameters are compared.

`signatureValue` is a `BIT STRING` containing the signature over the encoded `TBSCertificate` under certificate encoding rules. During verification, the verifier extracts the exact signature algorithm and the issuing CA's public key to validate that signature.

## 3. AlgorithmIdentifier and Algorithm Parameters

`AlgorithmIdentifier` is an ASN.1 structure used to identify an algorithm by OID and optionally carry accompanying parameters:

```text
AlgorithmIdentifier ::= SEQUENCE {
    algorithm   OBJECT IDENTIFIER,
    parameters  ANY DEFINED BY algorithm OPTIONAL
}
```

- `algorithm`: OID identifying the algorithm or cryptographic suite.
- `parameters`: parameter data defined by that algorithm. This field may be mandatory, optional, or required to be absent per the OID's rules.

You cannot merely read an algorithm name and ignore parameters. Two `AlgorithmIdentifier` values sharing the same OID yet having invalid or differing parameters can carry different semantics. Validators must apply the exact encoding and comparison rules defined for each algorithm.

Examples of parameter differences:

| Algorithm | Typical Information in AlgorithmIdentifier |
|---|---|
| RSA with `rsaEncryption` public key | OID identifies RSA; the X.509/PKIX profile specifies parameter representation, typically `NULL` in SPKI per RFC 3279. |
| ECDSA with a specific hash function | OID identifies the ECDSA and hash suite; parameters are typically required to be absent per the relevant specification. |
| RSASSA-PSS | Parameters can specify hash function, MGF, MGF hash function, salt length, and trailer field. |
| Ed25519 | OID identifies the algorithm; `AlgorithmIdentifier` parameters must be absent per the standard specification. |

The examples above show that sharing a key family does not make all signing methods identical. RSA can be used with different signature schemes, such as PKCS #1 v1.5 or RSASSA-PSS. With PSS, parameters are a vital part of verification. If signer and verifier interpret parameters differently, signature verification may fail or the algorithm may violate policy.

Distinguish the displayed algorithm name from the actual identifier structure inside the certificate. A tool may print a label like `sha256WithRSAEncryption`, while the underlying encoded data consists of an OID and ASN.1 parameters. When investigating certificates, inspect both the OID and how parameters are encoded.

## 4. The Subject's Public Key Algorithm

The subject's public key resides in `SubjectPublicKeyInfo`. This structure explains how to interpret the `BIT STRING` containing the key and its associated parameters. Common key families include:

| Key Family | High-Level Characteristics | Considerations |
|---|---|---|
| RSA | Key based on integer factorization; public key contains modulus and public exponent. | Modulus length, exponent, algorithm profile, and intended usage. |
| Elliptic Curve (EC) | Key tied to an elliptic curve and a public point on that curve. | Curve, domain parameters, key size, and system support. |
| EdDSA, e.g., Ed25519 | Signatures based on Edwards curves with distinct formats and algorithm rules. | Standard support, parameter rules, and usage policy. |

The public key algorithm does not by itself grant all key usage permissions. Extensions such as Key Usage and Extended Key Usage can restrict roles permitted by the certificate. For instance, a key capable of signing must still be checked to confirm the certificate permits the requested signing or authentication purpose.

Also distinguish a public key from a digital signature. A public key is data published by the certificate; a digital signature is the output of a cryptographic operation using a private key. The subject's public key is typically used to verify proof generated by the subject, whereas the CA signature on the certificate is verified using the issuing CA's public key.

## 5. The Algorithm Used by the CA to Sign the Certificate

The certificate signature algorithm is specified by the outer `signatureAlgorithm` field and the corresponding field inside `TBSCertificate`. It describes how the CA created the signature over the certificate content.

Examples of common signing algorithm groups:

- RSA combined with a hash function, such as SHA-256 with RSA under a standardized scheme.
- RSASSA-PSS with explicitly defined parameters.
- ECDSA combined with a hash function.
- Ed25519 per the corresponding algorithm specification.

When verifying a signature, the verifier must:

1. Identify the certificate under inspection and the issuing authority's certificate along the trust path.
2. Read the `AlgorithmIdentifier` of the certificate signature to verify.
3. Obtain the issuing CA's public key from the corresponding CA certificate.
4. Check whether the algorithm and parameters are permitted by policy.
5. Verify the signature over the exact `TBSCertificate` data.
6. Continue validating path conditions such as validity period, Basic Constraints, Key Usage, Name Constraints, and certificate policies.

The public key used for verification must be compatible with the signature algorithm. For example, an ECDSA signature must be verified using an appropriate EC key; an RSA signature must be verified using an appropriate RSA key and matching scheme/parameters. Never take the subject's public key from the certificate under inspection to verify the CA signature on that very certificate, except in the special case of a self-signed certificate where the goal is specifically verifying the self-signature. Even when a self-signature verifies, that does not automatically turn the certificate into a trust anchor.

## 6. Comparing Algorithms Across Each Link of a Certificate Chain

A certificate chain typically consists of an end-entity subject certificate, one or more intermediate CAs, and a trust anchor. Each certificate in the path may be signed by the key of the issuing authority immediately above it.

Example:

```text
Trust Anchor (Root CA)
  Public key: RSA
        |
        | signs Intermediate CA certificate with RSA-PSS
        v
Intermediate CA
  Public key: EC
        |
        | signs Service certificate with ECDSA
        v
Service Certificate
  Public key: Ed25519
```

In this example:

- The Intermediate CA certificate carries the Intermediate CA's EC public key, while that certificate's signature was created by the Root CA using RSA-PSS.
- The Service certificate carries the service's Ed25519 public key, while that certificate's signature was created by the Intermediate CA using ECDSA.
- When verifying the Service certificate, use the Intermediate CA's EC public key to verify the ECDSA signature.
- When verifying the Intermediate CA certificate, use the Root CA's RSA public key to verify the RSA-PSS signature.
- The service's Ed25519 key is used in the service's own authentication or signing mechanisms per its granted purpose.

Therefore, do not inspect a single certificate in isolation and assume the entire path is secure. Every link must be verified with the corresponding issuer's key, that link's signature algorithm, and the policy governing the entire path.

For a trust anchor, systems typically rely on local trust configuration. The self-signature of a root certificate may be checked for data consistency, yet root trust stems from the trust anchor being configured and accepted per policy. Never infer trust solely because a self-signed certificate verifies.

## 7. Algorithm Selection and Acceptance Policies

Just because an algorithm can be decoded or verified does not mean it complies with current security policy. Verifiers must evaluate the subject's key, the algorithm used by the CA to sign the certificate, and all associated parameters.

Factors typically evaluated include:

**Algorithm type.** Accept only algorithms and schemes on an approved security profile. Disallow deprecated algorithms or those no longer meeting security requirements.

**Key strength.** RSA key sizes, EC curves, and other parameters must meet organizational security baselines and applicable standards. Do not apply a single number across all key families; consult current guidance.

**Hash function.** For signature algorithms paired with a hash function, the hash must belong to an approved allowlist. Using a strong key with a weak hash can still render a signature insecure.

**Signature parameters.** For RSASSA-PSS, check hash, MGF, salt length, and other parameters per profile. For EC, check the curve and key/signature representations. For EdDSA, adhere to the algorithm's parameter rules.

**Intended usage.** Key Usage, EKU, and certificate policies must align with the role. A key algorithm capable of signing does not automatically allow a certificate to be used across every authentication context.

**Compatibility and lifecycle.** Systems must support algorithm transitions, renewals, and certificate replacements. When retiring legacy algorithms, define clearly how existing valid certificates, dependent CA chains, and unupgraded clients are handled.

Policies should be enforced consistently across every certificate validation point. If one component accepts a weak algorithm while another rejects it, the system can yield inconsistent authentication outcomes.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| The algorithm in `SubjectPublicKeyInfo` is the algorithm the CA used to sign the certificate. | These are two distinct `AlgorithmIdentifier` structures describing two different roles. |
| The subject's public key is used to verify the CA signature. | Use the corresponding issuer's public key; only in self-signed cases can the certificate's own key be used. |
| If the CA uses RSA, the subject must also use RSA. | The subject's key and the CA's key may belong to different algorithm families. |
| Comparing algorithm names alone is sufficient. | Check the OID, parameters, encoding rules, and policy. |
| A signature verifying successfully means the certificate is trusted. | Must also verify the path, trust anchor, validity period, identity, usage, revocation status, and policy. |
| A valid self-signed root certificate is automatically trusted. | Trust anchors must be accepted via configuration and trust policy. |
| Key Usage and EKU select cryptographic algorithms. | They restrict key/certificate usage purposes; algorithm acceptance is governed by policy and profile. |

A dangerous implementation bug is using the public key of the certificate under inspection to verify the CA signature, conflating the subject's key with the issuer's key. Another mistake is checking only the outer `signatureAlgorithm` field without verifying consistency with `TBSCertificate.signature`.

## 9. Testing Algorithm Matching

Testing should verify that the system properly separates both algorithm types and uses the right key at each step.

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Subject key and CA signature in different families | Subject uses EC, CA signs with RSA | Accept if both algorithms and policies are valid |
| Subject key and CA signature in same family | Subject uses RSA, CA signs with RSA | Accept if keys, scheme, and parameters are valid |
| Verify with correct issuer key | Use the issuing CA's public key | Signature verifies if contents are unmodified |
| Verify with subject key | Attempt to use key in end-entity certificate's `SubjectPublicKeyInfo` | Fails to verify CA signature in normal scenarios |
| Wrong issuer key | Substitute another CA's public key | Reject signature |
| Disallowed signature algorithm | Certificate uses a policy-prohibited algorithm | Reject path |
| Mismatched PSS parameters | Incorrect hash, MGF, or salt length | Verification fails or rejected per profile |
| Invalid EC parameters | Unaccepted curve or key parameters | Reject |
| Unsupported OID | Algorithm not implemented or disallowed by policy | Reject per validation policy |
| Inconsistent `AlgorithmIdentifier` | `TBSCertificate.signature` mismatches outer field | Reject non-compliant certificate |
| Tampered signature | Modify `signatureValue` or signed data | Verification fails |
| Weak algorithm at intermediate CA | One link in path uses a disallowed algorithm | Reject entire path |
| Unconfigured trust anchor | Root self-signature verifies, but root is outside trust store | Reject path |

Test varied key and signature combinations across the entire path, not solely on the leaf certificate. Specifically, include test cases where the subject's key and the issuer's signing algorithm belong to different families to catch implementations wrongly assuming both algorithms must match.

Beyond accept/reject results, verify observability and operational behavior:

- Logs distinguish subject key algorithm errors, signature algorithm errors, and path validation errors.
- Private keys or secret material are never written to logs.
- Error messages do not leak sensitive information to unauthorized parties.
- Algorithm policy is enforced consistently across all authenticating services.
- Policy changes or legacy algorithm deprecation are tested against realistic certificate chains.

## 10. Certificate Evaluation Workflow

When receiving a certificate, apply the following evaluation sequence:

1. Parse the X.509 structure and identify `SubjectPublicKeyInfo`, `TBSCertificate.signature`, `Certificate.signatureAlgorithm`, and `signatureValue`.
2. Decode the OID and parameters of the subject's public key algorithm.
3. Decode the OID and parameters of the certificate signature algorithm; confirm the inner and outer signature fields are consistent.
4. Build the trust path to identify the matching issuer.
5. Extract the public key from the issuer certificate and verify the signature of the certificate under inspection.
6. Apply algorithm policy to keys, hash functions, schemes, and parameters.
7. Check remaining conditions such as validity period, identity, Key Usage, EKU, Basic Constraints, Name Constraints, and revocation status.
8. Accept only when the entire path and application policy meet all requirements.

Actual workflows may execute certain steps in a different order, yet must never skip separating the subject's key from the issuer's key. Every certificate in the path must be verified in its proper context.

## Conclusion

An X.509 certificate specifies the subject's public key algorithm in `SubjectPublicKeyInfo`, while specifying the algorithm the CA used to sign the certificate in `signature` and `signatureAlgorithm`. Both algorithm specifications serve distinct purposes and do not have to share the same family. The certificate signature is verified using the corresponding issuer's public key, whereas the subject's key is used for purposes permitted by the certificate and protocol.

Evaluating a certificate accurately requires checking OIDs, parameters, `AlgorithmIdentifier` consistency, algorithm strength, and the entire trust path. A valid signature is only one part of the decision; the system must also verify identity, intended usage, validity period, revocation status, and policy.
