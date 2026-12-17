# Key Usage and Extended Key Usage

In an X.509 digital certificate, a public key can participate in many cryptographic operations, yet not every operation is appropriate for every certificate. Two extensions—**Key Usage (KU)** and **Extended Key Usage (EKU)**—describe the purposes for which the certified key is intended to be used. They help verifiers restrict how the certificate is used according to roles and trust policies.

The two extensions answer related but distinct questions:

- **Key Usage:** what types of cryptographic operations the key is permitted to perform, such as signature verification, key encipherment, key agreement, or certificate signing.
- **Extended Key Usage:** which purposes or roles the certificate is intended to serve, such as server authentication, client authentication, code signing, or email protection.

These are properties of the certificate and key usage policy, independent of programming language or deployment platform. A certificate with a valid trust chain can still be rejected if KU or EKU does not permit the requested purpose.

## 1. Key Usage: Restricting Key Operation Types

Key Usage is an X.509 v3 extension containing a set of bits. Each bit represents a permitted usage of the certified public key. When this extension is present, the verifier must match the operation being performed against the set bits.

| Bit / Standard Name | Meaning | Example Purposes |
| --- | --- | --- |
| `digitalSignature` | Use the key for digital signature verification, other than certificate or CRL signing specified separately | Protocol authentication signatures, content or message signing |
| `nonRepudiation` (`contentCommitment`) | Use the key for purposes tied to content commitment or signature evidence | Document signatures in workflows requiring retention of signing evidence |
| `keyEncipherment` | Use the key to encrypt or transport another cryptographic key | Session key transport with RSA in legacy configurations |
| `dataEncipherment` | Use the key to directly encrypt user data, rather than only encrypting keys | Direct public-key data encryption, uncommon in modern certificate profiles |
| `keyAgreement` | Use the key in a key agreement mechanism | Establishing session keys via mechanisms such as Diffie–Hellman or ECDH |
| `keyCertSign` | Use the key to verify signatures on certificates | Key of a CA issuing certificates to other subjects |
| `cRLSign` | Use the key to verify signatures on Certificate Revocation Lists (CRLs) | Key of a CRL issuer |
| `encipherOnly` | When using key agreement, restricts the key to an enciphering role | Only meaningful alongside `keyAgreement` |
| `decipherOnly` | When using key agreement, restricts the key to a deciphering role | Only meaningful alongside `keyAgreement` |

`nonRepudiation` is the legacy name for the bit now referred to as `contentCommitment`. Setting this bit does not automatically establish legal effect or prove that the signer cannot deny an action; that significance also depends on identity vetting, key protection, evidence retention, timestamps, and applicable regulations.

`encipherOnly` and `decipherOnly` must only be used when `keyAgreement` is also set. They are not independent options for every key type. The bits set must align with the mathematical capabilities of the key, the algorithm, and the protocol in use.

### Example Reading Key Usage

Suppose a certificate has the following KU:

```text
Key Usage (critical):
  Digital Signature
```

This indicates the key is restricted to digital signature purposes under the KU extension. You cannot infer that the key is also permitted for key transport via `keyEncipherment`, key agreement via `keyAgreement`, or signing CA certificates via `keyCertSign`.

A CA certificate typically requires `keyCertSign` so the CA's key can be used to verify signatures on subordinate certificates. If the CA also signs CRLs, its KU typically includes `cRLSign`. Having an issuing organization name or sitting at the root of a chain does not replace the requirement to verify the appropriate constraints.

## 2. Extended Key Usage: Restricting Certificate Purpose

Extended Key Usage is an X.509 v3 extension containing one or more Object Identifiers (OIDs). Each OID represents an application-level or role-level usage purpose. EKU complements KU: KU describes types of key operations, while EKU describes the context in which the certificate is intended to be used.

Some common OIDs:

| Purpose | Common Name | OID |
| --- | --- | --- |
| TLS server authentication | `serverAuth` | `1.3.6.1.5.5.7.3.1` |
| TLS client authentication | `clientAuth` | `1.3.6.1.5.5.7.3.2` |
| Code or software signing | `codeSigning` | `1.3.6.1.5.5.7.3.3` |
| Email protection | `emailProtection` | `1.3.6.1.5.5.7.3.4` |
| Timestamping | `timeStamping` | `1.3.6.1.5.5.7.3.8` |
| OCSP response signing | `OCSPSigning` | `1.3.6.1.5.5.7.3.9` |
| Any EKU purpose | `anyExtendedKeyUsage` | `2.5.29.37.0` |

For example, EKU `serverAuth` indicates the certificate is intended for server authentication in a TLS context. EKU `clientAuth` is for client authentication roles. These two OIDs are not interchangeable: a certificate with only `serverAuth` is not automatically accepted as a client certificate under a policy requiring `clientAuth`.

`anyExtendedKeyUsage` indicates a general extended purpose within the EKU model. However, the presence of this OID does not compel every application to accept the certificate for every task. Certificate profiles, trust policies, or application-specific rules can still restrict usage.

### Example Reading Extended Key Usage

```text
Extended Key Usage:
  TLS Web Server Authentication
```

When a service is required to perform server authentication, this EKU fits that role if all remaining checks pass. It does not independently prove that the hostname matches, that the certificate is unexpired, that the trust chain is valid, or that the connecting party actually possesses the private key.

## 3. When Both Key Usage and Extended Key Usage Appear

If both KU and EKU are present, the verifier must enforce both. The certificate is suitable only when the required cryptographic operation is permitted by KU **and** the application purpose is permitted by EKU, while all other certificate and policy checks pass as well.

Examples:

| Scenario | Key Usage | Extended Key Usage | Assessment |
| --- | --- | --- | --- |
| TLS server authentication using handshake signatures | `digitalSignature` | `serverAuth` | Suitable if other checks pass |
| TLS client authentication with signature proof | `digitalSignature` | `clientAuth` | Suitable if other checks pass |
| Software signing | `digitalSignature` | `codeSigning` | Suitable if code trust policy permits |
| Using a `serverAuth`-only certificate for a client role | May have `digitalSignature` | `serverAuth` | Unsuitable for the required `clientAuth` purpose |
| Using a `digitalSignature`-only certificate for key transport | Lacks `keyEncipherment` | EKU may not restrict purpose | Unsuitable for key transport requiring `keyEncipherment` |

In some TLS configurations, a server certificate uses `digitalSignature` because the key signs handshake data; legacy RSA key-transport mechanisms may require `keyEncipherment`. Modern key exchange mechanisms and the negotiated cipher suite determine which operation is required. Do not copy a KU combination from a legacy setup to every new setup without examining the actual protocol.

KU and EKU do not replace validating the certificate chain, validity period, identity, revocation status, algorithm policy, or proof of private key control. They are additional constraints during certificate validation and acceptance.

## 4. Absent Extensions and Criticality

An important point when reading certificates is distinguishing an absent extension from an extension that is present yet does not permit the required purpose.

- If KU is absent, the certificate carries no KU restriction from that extension. Certificate profiles or application policies may still require specific restrictions.
- If EKU is absent, the certificate carries no EKU restriction list from that extension. This does not mean every application must accept the certificate for every purpose.
- If an extension is present without containing the required bit or OID, do not treat it as an absent extension; the corresponding purpose is not permitted by that extension.
- If an extension is marked critical, the verifier must understand and process it; a verifier that does not support a critical extension must not silently ignore it and accept the certificate.

Under the common RFC 5280 X.509 profile, Key Usage is recommended to be marked critical, whereas Extended Key Usage is recommended to be marked non-critical. Criticality does not alter the meaning of the bits or OIDs; it governs how a verifier handles an extension it does not understand. The policy of the specific certificate profile must still be reviewed.

## 5. Examples by Certificate Usage Role

### Server Authentication Certificates

A server certificate may carry EKU `serverAuth`. KU typically allows `digitalSignature` when the key is used to sign handshake data. In legacy RSA key-transport mechanisms, KU may need `keyEncipherment`. The connecting party must also verify the expected server hostname, trust chain, validity period, and proof of private key possession.

### Client Authentication Certificates

A client certificate in mutual authentication may carry EKU `clientAuth` and KU `digitalSignature` to prove control of the private key. After authentication, the system still needs to map the certificate identity to a principal and apply separate authorization policies.

### CA Certificates

A CA certificate used to verify signatures on subordinate certificates must have KU `keyCertSign` when the KU extension is used. If the CA issues CRLs, KU `cRLSign` permits using that key to verify CRL signatures. Other constraints such as Basic Constraints, path limits, and certificate chain policies must also be checked.

### Code Signing and Timestamping Certificates

Code signing certificates typically carry EKU `codeSigning` and a KU appropriate for signature operations. Timestamping services use EKU `timeStamping` to restrict the certificate to signing timestamp responses. OCSP response signing certificates may carry EKU `OCSPSigning`. Each purpose must be verified against the service's specific profile and policy.

## 6. KU and EKU Verification Workflow

When evaluating a certificate, you can follow this sequence:

1. Identify the certificate's actual role: server, client, CA, code signing, email protection, or timestamping service.
2. Identify the cryptographic operation required in that protocol or workflow.
3. Read KU and confirm the bit corresponding to the operation is permitted, if the extension is present.
4. Read EKU and confirm the OID corresponding to the purpose is permitted, if the extension is present.
5. Check criticality and ensure the verifier understands every critical extension.
6. Continue validating the trust chain, validity period, identity, revocation status, algorithms, Basic Constraints, and related policies.
7. Accept the certificate only when all required conditions for the requested role pass.

This workflow helps prevent two opposite errors: accepting a certificate solely because the CA signature is valid, or rejecting a certificate simply because a purpose name is displayed differently from a familiar label without checking the OID and applicable profile.

## 7. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| KU and EKU are two names for the same field | KU describes key operation types; EKU describes application purposes or certificate roles. |
| Having `digitalSignature` means the certificate works for every kind of signature | EKU, policies, identity, and other conditions can still restrict usage. |
| Having EKU `serverAuth` allows the key to encrypt or perform key agreement | EKU does not replace KU; check the KU bit appropriate for the operation. |
| Having `keyEncipherment` allows the certificate to serve as a TLS server | Must check EKU `serverAuth` and other server authentication conditions. |
| A certificate without EKU is definitely rejected | Acceptance depends on the certificate profile and policy; lacking EKU does not automatically mean rejection or unrestricted permission. |
| `anyExtendedKeyUsage` always overrides every policy | Applications and trust profiles can still enforce their own restrictions. |
| A CA certificate only needs `keyCertSign` | Must also check Basic Constraints, trust chain, path limits, and related policies. |

## 8. Recommended Test Cases

| Case | Expected Result |
| --- | --- |
| KU has `digitalSignature`, EKU has `serverAuth`, other conditions pass | Acceptable for server authentication using signatures |
| EKU has only `serverAuth`, verifier requires `clientAuth` | Reject for client purpose |
| EKU matches but KU disallows the required cryptographic operation | Reject usage for that operation |
| KU matches but EKU disallows the requested role | Reject for that application purpose |
| CA certificate lacks `keyCertSign` when KU is enforced | Do not use that key to verify subordinate certificate signatures |
| CRL certificate lacks `cRLSign` when KU is enforced | Do not use that key to verify CRL signatures |
| Critical extension unrecognized by the verifier | Do not silently ignore; reject certificate processing |
| KU or EKU extension absent | Evaluate under applicable profile and policy; do not infer unrestricted permissions |
| Certificate has `anyExtendedKeyUsage` but application policy restricts purpose | Enforce the application policy restriction |

Tests should vary one condition at a time to isolate why a certificate is accepted or rejected. For example, keep the trust chain and validity constant while changing EKU to test purpose independently; then keep EKU constant and vary KU to test key operation types. This helps separate certificate configuration errors from chain validation errors or application-layer policy errors.

## Key Takeaways

- **Key Usage** restricts the types of cryptographic operations the key is permitted to perform.
- **Extended Key Usage** restricts the application purposes or certificate roles using OIDs.
- When both extensions are present, both KU and EKU must align with the requested purpose.
- `serverAuth`, `clientAuth`, `codeSigning`, `emailProtection`, `timeStamping`, and `OCSPSigning` are common EKUs.
- CA certificates may require `keyCertSign` and `cRLSign` depending on role; Basic Constraints and chain policies must still be checked.
- An absent extension does not automatically permit all purposes; always apply the relevant profile and trust policy.
