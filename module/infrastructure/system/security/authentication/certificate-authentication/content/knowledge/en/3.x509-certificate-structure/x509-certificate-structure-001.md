# Version, Serial Number, Subject, Issuer, and Validity Fields

An X.509 digital certificate is a standard data structure used to bind a public key to a subject and the attributes described in the certificate. A certificate is typically signed by a Certificate Authority (CA) so that the recipient can verify that the certificate contents have not been altered since issuance and were signed with the key corresponding to the issuer's public key.

To read and evaluate a certificate, you need to understand the fields describing the version, serial number, signature, Subject, Issuer, Validity, and public key. These fields have distinct structures and meanings. They do not automatically prove a trusted identity; the verifier must also check the signature, certification path, intended usage, validity period, revocation status, and trust policy.

The content below explains X.509 at the standards and conceptual level, independent of any programming language, operating system, or deployment platform.

## 1. What Is an X.509 Certificate Used For?

In public-key cryptography, each entity can possess a mathematically related key pair:

- **Private key:** protected by the owner and used for permitted operations, such as digital signing or executing a cryptographic protocol.
- **Public key:** can be distributed to other parties to verify signatures or participate in an appropriate cryptographic mechanism.

Upon receiving a public key, the recipient needs to know which subject the key belongs to, who issued it, and what purposes it is permitted to serve. An X.509 certificate provides a standard structure to describe that binding.

In the PKI (Public Key Infrastructure) model, a CA verifies information according to an issuance policy and then signs the certificate with its own private key. The verifier uses the CA's public key, through a certification path to a configured trust anchor, to validate the certificate.

An X.509 certificate:

- Contains a public key and information describing the subject.
- Contains information about the issuing authority, validity period, and usage attributes.
- Bears the digital signature of the issuer.
- Can be exchanged publicly; it does not contain the corresponding private key.
- Does not itself encrypt data and does not itself guarantee that the subject is always trustworthy in every context.

Certificates are commonly used in server authentication, device authentication, user authentication, document signing, software signing, and many other PKI systems. Specific usage depends on the system's purpose and policy.

## 2. Overall Structure of an X.509 Certificate

An X.509 version 3 (X.509 v3) certificate has the following high-level ASN.1 structure:

```
Certificate ::= SEQUENCE {
    tbsCertificate       TBSCertificate,
    signatureAlgorithm   AlgorithmIdentifier,
    signatureValue       BIT STRING
}

TBSCertificate ::= SEQUENCE {
    version              [0] EXPLICIT Version DEFAULT v1,
    serialNumber         CertificateSerialNumber,
    signature            AlgorithmIdentifier,
    issuer               Name,
    validity             Validity,
    subject              Name,
    subjectPublicKeyInfo SubjectPublicKeyInfo,
    issuerUniqueID       [1] IMPLICIT UniqueIdentifier OPTIONAL,
    subjectUniqueID      [2] IMPLICIT UniqueIdentifier OPTIONAL,
    extensions           [3] EXPLICIT Extensions OPTIONAL
}
```

This is a simplified representation of the ASN.1 structure for readability. Exact tags, data types, and encoding rules are specified in the X.509 standard and the corresponding Internet certificate profile.

The structure can be divided into three major parts:

1. **TBSCertificate:** the certificate content to be signed ("to be signed certificate"). This part contains most of the information about the subject, issuer, validity period, public key, and extensions.
2. **signatureAlgorithm:** the algorithm and parameters used to generate the signature over `TBSCertificate`.
3. **signatureValue:** the digital signature value produced by the issuer.

Conceptual diagram:

`Certificate`
`├── TBSCertificate`
`│   ├── Version`
`│   ├── Serial Number`
`│   ├── Signature Algorithm (inside the signed content)`
`│   ├── Issuer`
`│   ├── Validity`
`│   ├── Subject`
`│   ├── Subject Public Key Info`
`│   └── Extensions (if present)`
`├── Signature Algorithm (outer)`
`└── Signature Value`

The signature is generated over the DER representation of `TBSCertificate`. DER is a deterministic ASN.1 encoding rule that ensures signing and verifying parties operate on the exact same byte sequence. If any field in `TBSCertificate` is modified, the signature will generally fail verification.

## 3. Version Field: Certificate Structure Version

The `version` field indicates which version of the X.509 structure the certificate conforms to. This is the version of the certificate format, not a software version, key version, or organizational policy version.

X.509 defines three primary versions:

| Version | Encoded ASN.1 Value | Characteristics |
|---|---:|---|
| v1 | 0 | Basic fields such as serial number, Issuer, Validity, Subject, and public key |
| v2 | 1 | Adds support for unique identifiers for Issuer and Subject |
| v3 | 2 | Adds the extensions mechanism, enabling flexible description of certificate purposes and constraints |

In ASN.1, the `Version` field has a default value of v1. Therefore, when a certificate is v1, this field may be omitted from explicit encoding. When reading a dump or analysis tool output, understand how the tool displays it: some tools still print `Version: 1 (0x0)` even though the default field was not encoded as a separate element.

### Why Is v3 Prevalent?

Modern certificates typically need to describe more information than just a subject name and a public key. For example:

- Whether the certificate represents a CA allowed to sign other certificates.
- Whether the key is used for digital signatures, key encipherment, or server authentication.
- DNS names, IP addresses, or additional identifiers of the subject.
- How to locate revocation information and issuing CA information.
- Constraints on names, policies, or certification paths.

This information is expressed through v3 extensions. A v1 or v2 certificate does not have the `extensions` field defined in the v3 structure. You should not conclude that v3 is automatically more secure in every case; the value of the version lies in its ability to express attributes and whether participating parties properly check and enforce policies.

## 4. Serial Number Field: Certificate Serial Number

`serialNumber` is an identifier assigned to the certificate by the issuing CA. According to the certificate profile, the serial number must be unique within the scope of certificates issued by the same CA. It is not a globally unique sequence number for every certificate in the world.

The serial number helps the CA and relying parties reference a specific certificate, especially in operations such as:

- Looking up certificate information.
- Publishing Certificate Revocation Lists (CRLs).
- Checking certificate status via OCSP.
- Logging and incident investigation.
- Managing certificate issuance, replacement, and revocation.

The serial number is represented as a positive integer inside the certificate. When displayed, tools may present it in decimal or hexadecimal format. Two different display formats do not mean two different serial numbers; convert values properly before comparing.

Illustrative example:

```
Serial Number: 04:7A:21:9C:10:EF
```

This is an illustrative value only and does not represent a real certificate. When recording a serial number in a system, store the issuing CA context as well. The same serial number value under two different CAs does not necessarily refer to the same certificate.

The serial number is not a secret and is not standalone proof that a certificate is trustworthy. Knowing a serial number only helps identify which certificate to look up; the signature and certification path must still be verified.

## 5. Signature Algorithm Field: Signing Algorithm

The certificate structure contains signature algorithm information in two places:

- `signature` inside `TBSCertificate`: describes the algorithm the CA intends to use to sign the certificate content.
- `signatureAlgorithm` in the outer `Certificate` layer: describes the algorithm used for the actual signature.

These two fields must be consistent according to the rules of the certificate profile. If the algorithms or parameters do not match, certificate processing may be rejected.

An `AlgorithmIdentifier` typically consists of:

- **OID (Object Identifier):** identifies the cryptographic algorithm or mechanism.
- **Parameters:** accompanying parameters if required by the algorithm; how parameters are encoded depends on the OID and standard.

For example, a certificate may use a signature scheme based on RSA or ECDSA. Verification requires correctly understanding the OID, parameters, and signature format according to the corresponding standard. Do not infer the algorithm solely from key size or file name.

The signature algorithm field describes how to verify the certificate's own signature. It is not necessarily the algorithm used for the subject's public key. For example, a CA can sign a certificate using one algorithm while the certified public key belongs to a different algorithm.

## 6. Issuer Field: Issuing Authority

`issuer` describes the identifying name of the CA or entity that issued the certificate. This field is typically represented as a Distinguished Name (DN) structure consisting of naming attributes.

A DN may contain components such as:

| Attribute | Common Name | Meaning |
|---|---|---|
| Country | C | Country or country code |
| Organization | O | Organization name |
| Organizational Unit | OU | Organizational unit or department |
| Common Name | CN | Common name used in the DN |
| State or Province | ST | State or province |
| Locality | L | Locality or city |

Illustrative example:

```
Issuer:
  C  = VN
  O  = Example Trust Services
  OU = Issuing CA
  CN = Example Issuing CA 01
```

The name above is fictitious data used to illustrate how to read a DN. Attributes may appear in different orders and representations depending on the display format; do not rely solely on plain text strings to conclude that two DNs are definitely identical or different.

### What Does Issuer Mean During Verification?

`Issuer` indicates who the certificate claims issued it. The verifier must locate the corresponding CA certificate and verify the signature on the certificate under evaluation using that CA's public key. Afterward, the verifier must continue building and validating the certification path up to an accepted trust anchor.

Merely reading a CA name in the `Issuer` field does not prove that the CA is trusted. An attacker can create a self-signed certificate with an `Issuer` name that mimics a legitimate CA. Trust must be established through signatures, certification paths, and trust anchor configuration, not solely by display names.

In many cases, a child certificate's `Issuer` field must match the `Subject` of the CA certificate that signed it. However, name comparison is only one part of path building; signature validation, CA constraints, validity period, and relevant policies must also be checked.

## 7. Validity Field: Validity Period

`validity` defines the time interval during which the certificate is considered temporally valid. This field consists of two timestamps:

- **notBefore:** the time at which validity begins.
- **notAfter:** the time at which validity ends.

Illustrative example:

```
Validity:
  Not Before: 2026-01-01 00:00:00 UTC
  Not After : 2027-01-01 00:00:00 UTC
```

This is a hypothetical time range. When checking a certificate at a given point in time, the verifier must compare the evaluation time against both boundaries. If the evaluation time falls outside the validity interval, the certificate fails the time-validity check under standard policy.

Time values in X.509 certificates are encoded using an appropriate ASN.1 type, commonly `UTCTime` or `GeneralizedTime`. Rules for selecting the time type and representation are defined by the standard. Display tools usually format them into human-readable dates and times, but the raw data must still be parsed according to standard encoding rules.

### Key Considerations About Validity

- **Clock synchronization:** verification systems need a reliable clock. Clock skew can cause a valid certificate to be treated as not yet valid or already expired.
- **Time zone:** certificate timestamps are typically expressed in UTC. Do not interpret them as local time while ignoring the time zone.
- **Expiration:** an expired certificate no longer satisfies normal validity checks, even though its cryptographic signature may still verify mathematically.
- **Certificate replacement:** organizations must plan renewals prior to expiration to avoid service disruption.
- **Historical signing time:** when verifying long-lived document signatures, evaluating a certificate at signing time may require trusted timestamps and dedicated evidence-retention policies. Do not assume that merely having a signing date written inside a document makes the certificate valid as of that date.

Validity is a necessary condition in verification, not the sole condition. A certificate within its validity window may still be revoked, have a name mismatch, or lack permission for the intended purpose.

## 8. Subject Field: Entity Described by the Certificate

`subject` describes the identity or entity that the certificate represents. Depending on the certificate type, the subject may be an individual, organization, server, device, service, or another entity.

`Subject` is typically represented as a Distinguished Name. Illustrative example:

```
Subject:
  C  = VN
  O  = Example Services
  OU = Infrastructure
  CN = service.example.invalid
```

In this example, `Subject` contains an organization name, organizational unit, and Common Name. However, you should not assume that `CN` is always the hostname to verify. For modern server certificates, DNS names or IP addresses are usually placed in Subject Alternative Name (SAN), an X.509 v3 extension. Name verification must follow protocol rules and identifier types, especially SAN.

`Subject` states to whom or what entity the certificate was issued according to the declared content and issuance process. It does not by itself prove that the subject controls the private key, nor does it independently confirm real-world identity. Evidence of that binding depends on the CA's vetting procedures, key protection, and certificate verification by the recipient.

### Empty Subject and Subject Alternative Name

Some certificates have an empty Subject DN and place the identity in SAN. In the Internet certificate profile, this case requires SAN to be present and marked critical according to applicable rules. Therefore, when reading a certificate, do not conclude that it lacks an identity merely because the Subject DN is empty; inspect the extensions and corresponding verification policy.

## 9. Distinguishing Subject and Issuer

`Subject` and `Issuer` are two fields frequently confused when first reading certificates.

| Field | Question Answered | Example |
|---|---|---|
| Subject | Whose key and identity does this certificate describe? | Server, device, user, or CA |
| Issuer | Who issued and signed this certificate? | CA or certificate-issuing entity |

For an end-entity server certificate:

- `Subject` describes the server or service identity.
- `Issuer` describes the CA that signed that certificate.

For an intermediate CA certificate:

- `Subject` describes the intermediate CA itself.
- `Issuer` describes the superior CA that signed the intermediate certificate.

For a self-signed root CA certificate:

- `Subject` and `Issuer` are typically identical.
- The signature can be verified using the public key contained in the certificate itself.
- However, the certificate becomes a trust anchor only when trusted and configured by the verifier through an appropriate administrative channel.

Having identical `Subject` and `Issuer` names does not automatically prove a certificate is a trusted root. Nor can you conclude a certificate is a CA merely by inspecting its name; you must check `Basic Constraints` and related attributes.

## 10. SubjectPublicKeyInfo: The Certified Public Key

`subjectPublicKeyInfo` contains the public key algorithm and the Subject's public key data. This is the critical element connecting the certificate to the key pair owned by the subject.

Its general structure consists of:

- **algorithm:** an `AlgorithmIdentifier` describing the key type and associated parameters.
- **subjectPublicKey:** the public key data encoded according to the algorithm's format.

For example, the public key may belong to RSA or an elliptic-curve system. A certificate does not contain the private key. The private key must be stored and protected separately by the subject or a key management system.

Distinguish between the two algorithm types that commonly appear:

- The algorithm in `SubjectPublicKeyInfo` indicates the subject's public key type.
- The certificate's signature algorithm indicates the mechanism the CA used to sign the certificate.

These two algorithms may differ. When verifying a signature produced by the subject, the protocol uses the key and algorithm appropriate for that purpose; when verifying the certificate itself, the recipient uses the Issuer's public key.

## 11. X.509 v3 Extensions

Extensions allow a certificate to describe additional attributes and constraints. Each extension has an OID identifier, a `critical` flag, and an encoded data value.

An extension has the general structure:

```
Extension ::= SEQUENCE {
    extnID      OBJECT IDENTIFIER,
    critical    BOOLEAN DEFAULT FALSE,
    extnValue   OCTET STRING
}
```

The `critical` flag has important semantics. If a verifier encounters an extension marked critical that it does not understand or cannot process according to the standard, it must reject the certificate. For a non-critical extension that the verifier does not understand, processing may ignore it according to applicable rules. This prevents a system from silently accepting an important security constraint that it does not know how to enforce.

Some common extensions:

| Extension | Role |
|---|---|
| Basic Constraints | Determines whether the certificate represents a CA; may limit subordinate CA depth |
| Key Usage | Restricts permitted key usages such as digital signature, key encipherment, or key cert sign |
| Extended Key Usage (EKU) | Specifies extended purposes such as server authentication or client authentication |
| Subject Alternative Name (SAN) | Contains additional identifiers such as DNS names, IP addresses, emails, or URIs |
| Subject Key Identifier (SKI) | Identifies the public key within the certificate |
| Authority Key Identifier (AKI) | Aids in identifying the issuing CA's key |
| CRL Distribution Points | Provides location or mechanism information to retrieve CRLs |
| Authority Information Access (AIA) | May indicate where to fetch the issuing CA certificate or OCSP service |
| Name Constraints | Restricts the namespace for which an intermediate CA is permitted to issue certificates |
| Certificate Policies | Describes applicable certificate policies or policy OIDs |

Extensions do not replace basic fields. For instance, SAN supplements `Subject` with identifiers; `Key Usage` and `EKU` restrict key usage; `Basic Constraints` helps determine CA status. The verifier must evaluate basic fields and extensions together.

## 12. Reading a Certificate Summary

A certificate analysis tool can render fields in text form. The example below is a hypothetical summary for reading practice, not a real certificate:

```
Certificate:
  Version: 3
  Serial Number: 12:34:56:78:9A:BC
  Signature Algorithm: sha256WithRSAEncryption

  Issuer:
    C  = VN
    O  = Example Trust
    CN = Example Issuing CA

  Validity:
    Not Before: 2026-01-01 00:00:00 UTC
    Not After : 2027-01-01 00:00:00 UTC

  Subject:
    O   = Example Service
    CN  = api.example.invalid

  Subject Public Key Info:
    Public Key Algorithm: RSA
    Public-Key Size: 2048 bits

  X509v3 extensions:
    Basic Constraints: critical, CA:FALSE
    Key Usage: Digital Signature
    Extended Key Usage: TLS Web Server Authentication
    Subject Alternative Name:
      DNS: api.example.invalid
```

You can read the summary in order:

1. **Version 3:** the certificate can use extensions.
2. **Serial Number:** certificate identifier within the issuing CA's scope.
3. **Signature Algorithm:** algorithm used by the CA to sign the certificate.
4. **Issuer:** the CA declared as the issuer.
5. **Validity:** time interval during which the certificate is permitted to be valid.
6. **Subject:** the identity described in the certificate.
7. **Subject Public Key Info:** the subject's public key algorithm and public key.
8. **Extensions:** constraints and usage purposes, including non-CA status and DNS identifier.

Even if the summary looks reasonable, you cannot yet conclude the certificate is acceptable. You must verify the signature, CA chain, expected name, evaluation time, revocation status, algorithms, and recipient policy.

## 13. PEM, DER, and Certificate Contents

X.509 defines the data structure; DER and PEM are two common ways to store or exchange certificates.

- **DER (Distinguished Encoding Rules):** deterministic ASN.1 binary representation. These are the bytes used during signing and verification of the certificate structure.
- **PEM:** text format wrapping Base64-encoded DER data, typically framed with labels such as `BEGIN CERTIFICATE` and `END CERTIFICATE`.

A PEM certificate typically takes the form:

```
-----BEGIN CERTIFICATE-----
(base64-encoded DER certificate data)
-----END CERTIFICATE-----
```

The Base64 block is merely a representation of binary data for convenient storage and transport over text-based systems. It does not encrypt secrets and does not create a signature. Anyone with the PEM file can Base64-decode it to obtain the public certificate.

A file with a `.pem` extension does not necessarily contain only one certificate; it may contain multiple PEM blocks or other data. Inspect the actual labels and contents rather than relying on the file extension. A DER certificate and a PEM certificate can represent the exact same certificate, even though the file bytes differ due to encoding.

## 14. Step-by-Step Field Verification Process Before Trusting a Certificate

When receiving a certificate, inspect it in a systematic order:

1. **Parse the format:** confirm the data can be decoded into a valid X.509 certificate structure.
2. **Read Version and Extensions:** identify the version, present extensions, and capability to handle critical extensions.
3. **Record Serial Number:** identify the serial number along with the Issuer for lookup, auditing, or revocation checks.
4. **Check Issuer and path:** locate the issuing CA, verify the certificate signature, and build a path to a trust anchor.
5. **Check Validity:** compare `notBefore`/`notAfter` against the evaluation time using a trusted clock.
6. **Check Subject and SAN:** match identifiers against the entity expected by the application.
7. **Check the public key:** determine whether the algorithm, parameters, and key size satisfy policy.
8. **Check Key Usage, EKU, and Basic Constraints:** confirm the certificate is permitted for the current purpose and has an appropriate CA role.
9. **Check revocation status:** use CRL, OCSP, or an organization-defined policy.
10. **Evaluate policy:** review algorithms, purpose, trust source, validity period, version, and business requirements.

No single field is sufficient to decide certificate acceptance. For example, a certificate with a valid time window but the wrong hostname must still be rejected in server authentication. A certificate with matching Subject and Issuer names but an invalid signature is also untrustworthy. A certificate with a valid signature but an unrecognized critical extension must not be silently accepted.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Version 3 is the third version of the software | It is the version of the X.509 certificate structure |
| Serial Number is globally unique | It needs to be unique within the issuing CA's scope |
| Issuer is the owner of the public key | Issuer is the party that issued/signed the certificate; Subject is the entity described |
| Subject is always the hostname in CN | Modern hostnames are typically verified via SAN under applicable rules |
| An unexpired certificate is definitely trustworthy | Signature, chain, name, purpose, and revocation must still be checked |
| A valid certificate signature means the CA is trusted | A path to an accepted trust anchor is required |
| A certificate contains both the public key and the private key | A certificate contains only the public key; the private key is protected separately |
| PEM is a form of secret encryption | PEM is usually just labeled Base64 of DER data |
| Identical Subject and Issuer is always a trusted root | It may just be a self-signed certificate; trust depends on trust anchor configuration |
| Extensions are minor metadata that can be ignored | An unprocessable critical extension may require rejecting the certificate |

## 16. Practice Scenarios

**Scenario 1: Identical serial numbers**

Two certificates from two different CAs have the same Serial Number value. Can we conclude they are the same certificate?

No. Serial numbers are managed within the issuing CA's scope. You must inspect the Issuer and verify the certificate contents to identify the exact object.

**Scenario 2: Certificate within validity period but wrong name**

A server certificate has not expired and has a valid CA signature, but SAN does not contain the hostname the user is accessing. Should it be accepted?

No, if the goal is to authenticate that specific server. A valid time period and valid signature do not replace identity verification.

**Scenario 3: Empty Subject**

A certificate has an empty Subject DN, but SAN contains the required identifier. Can we conclude the certificate has no subject?

You cannot conclude this solely from the Subject DN. Check SAN and the rules applicable to an empty Subject, including criticality requirements in the relevant certificate profile.

**Scenario 4: Issuer has the same name as a trusted CA**

A certificate lists the name of a well-known CA as its Issuer, but the signature fails verification against that CA's public key. Can the certificate be trusted?

No. The `Issuer` name is only a declared field. Both the signature and certification path must be verified.

**Scenario 5: v3 certificate has an unfamiliar critical extension**

A verifier encounters a critical extension that it does not support. Can it ignore it and proceed?

No. Under extension processing rules, if a critical extension cannot be recognized and enforced, the certificate must be rejected.

## 17. Memory Aid Workflow When Reading a Certificate

When reading an X.509 certificate, you can use five guiding questions:

1. **What structure is this?** Identify the Version, ASN.1 format, and DER/PEM representation.
2. **What does the certificate identify?** Read Subject, SAN, and SubjectPublicKeyInfo to learn the entity and public key.
3. **Who issued it?** Read Issuer, Serial Number, and signature algorithm; then verify the CA path.
4. **When and for what is it used?** Read Validity, Key Usage, EKU, Basic Constraints, and other extensions.
5. **Does it qualify for trust?** Check signature, trust anchor, identity, validity period, revocation, algorithms, and policy.

The Version, Serial Number, Subject, Issuer, and Validity fields form the foundation for identifying and interpreting a certificate. However, a certificate only has security value when parties correctly understand its structure, verify signatures, and apply full trust policies. Being able to read certificate contents is the first step; the acceptance decision must be based on the entire path and authentication context.
