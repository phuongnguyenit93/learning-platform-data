# Subject Key Identifier and Authority Key Identifier

When a party receives a digital certificate, it must locate the correct issuing authority's certificate to verify the signature and build a trust path. Relying solely on comparing an `Issuer` name with another certificate's `Subject` name is sometimes insufficient: an organization may rotate keys, issue multiple certificates for the same key, or have cross-signed certificates. Two extensions—**Subject Key Identifier (SKI)** and **Authority Key Identifier (AKI)**—help link a certificate to the appropriate issuer key and certificate.

SKI identifies the public key residing in the certificate itself. AKI identifies the public key of the authority whose corresponding private key was used to sign that certificate. In the common case, the `keyIdentifier` value of AKI in a child certificate matches the SKI in the issuing CA's certificate. These identifiers assist in path discovery; they do not replace signature verification, identity checks, or trust decisions.

## 1. Why Are SKI and AKI Needed?

An X.509 certificate contains a Subject name, Issuer name, public key, validity period, signature, and multiple extensions. When building a certification path, the verifier must locate a parent certificate with the right public key to verify the current certificate's signature.

Relying on names alone can cause ambiguity:

- A CA may issue a new certificate after rotating keys while keeping the exact same `Subject` name.
- A single key may appear in multiple certificates, such as a self-signed certificate and a cross-signed certificate.
- A CA may hold multiple distinct certificates signed by different issuers.
- A certificate store may contain multiple candidates sharing the same `Subject` name matching the child certificate's `Issuer`.

SKI and AKI add key identifiers to make candidate selection more precise. Conceptually:

~~~text
Child certificate
    |
    +-- Issuer: issuing CA name
    +-- Authority Key Identifier: CA key identifier
                |
                | locate candidate
                v
CA certificate
    |
    +-- Subject: CA name
    +-- Subject Key Identifier: key identifier inside certificate
    +-- Public key: key used to verify child certificate signature
~~~

`Issuer` and `Subject` names establish the naming relationship. AKI and SKI help pinpoint the right issuing key or certificate. After finding a candidate, the verifier must still verify the signature and all path policies.

## 2. What Is Subject Key Identifier (SKI)?

Subject Key Identifier is an X.509 extension used to identify the subject's public key inside the certificate containing that extension. Its value is an octet-string identifier, typically derived from the public key data using a specified method.

The extension name is `subjectKeyIdentifier`. Conceptually, its value structure is:

~~~text
SubjectKeyIdentifier
    |
    +-- keyIdentifier
           An octet string identifying the subject's
           public key inside this certificate
~~~

SKI belongs to the **subject's public key**, not the issuer's key. For example, if a server certificate's SPKI contains key `K1`, then the SKI in that certificate identifies `K1`. If a CA issued this certificate, the CA's key resides in the separate CA certificate and has the CA's own SKI.

### How Is SKI Generated?

The SKI value is typically derived from the bit string of the public key in Subject Public Key Info. One common method is taking the SHA-1 hash of the `BIT STRING` representing the public key, excluding the tag, length, and unused-bits octet. The X.509 standard also describes a method for generating a truncated identifier from the trailing portion of the hash with bits set by convention.

Key points to understand:

- SKI is an identifier for linking certificates, not a secret.
- SKI is typically derived from the public key, not from the entire certificate.
- Two certificates containing the same public key usually have the same SKI if the same generation method is used.
- Do not assume all CAs use the same SKI generation method or infer the algorithm solely from the value length.

SKI is not a signature, does not prove private key possession, and does not establish trust on its own. It merely provides a reference to a public key.

### When Is SKI Used?

SKI is especially useful in certification path building. A CA certificate carries an SKI so subordinate certificates can reference that CA's key via AKI. SKI is also useful when a certificate store holds multiple certificates with the same Subject name but different public keys.

Under the common X.509 certificate profile based on RFC 5280, CA certificates must include SKI. For end-entity certificates, SKI is recommended to support key identification and path building.

## 3. What Is Authority Key Identifier (AKI)?

Authority Key Identifier is an X.509 extension used to identify the public key corresponding to the private key used to sign the certificate under inspection. In the typical case, the AKI in a child certificate contains a `keyIdentifier` matching the SKI in the issuing CA's certificate.

The extension name is `authorityKeyIdentifier`. AKI can contain three components:

| Component | Meaning |
|---|---|
| `keyIdentifier` | Identifier of the authority's key, typically matching the SKI in the issuer's certificate |
| `authorityCertIssuer` | Issuer name of the referenced authority certificate |
| `authorityCertSerialNumber` | Serial number of the referenced authority certificate |

Structurally, AKI can be represented as:

~~~text
AuthorityKeyIdentifier
    |
    +-- keyIdentifier (optional)
    |
    +-- authorityCertIssuer (optional)
    |
    +-- authorityCertSerialNumber (optional)
~~~

The `authorityCertIssuer` and `authorityCertSerialNumber` fields must appear together or both be absent. They help pinpoint the exact issuing CA certificate, particularly when one public key is contained in multiple distinct certificates.

AKI can contain only `keyIdentifier`, or it can also include the issuer and serial pair. In common certificate profiles, CAs typically include `keyIdentifier` in AKI to help recipients find the parent certificate.

Under RFC 5280 requirements, conforming CAs must include `keyIdentifier` in the AKI of certificates they issue to aid path building. An exception is a self-signed certificate that a CA uses to distribute its own public key; AKI may be omitted in that case. RFC 5280 also requires CA certificates to have SKI and recommends end-entity certificates include SKI. Thus, even though ASN.1 syntax marks some fields optional, certificate issuance policies may impose specific mandatory requirements.

### Why Does AKI Belong to the Authority?

The naming can be confusing: AKI resides inside the child certificate yet describes the key of the authority that signed that certificate. It does not identify the subject's public key in the child certificate.

For example:

- The service certificate has SKI = `SKI-SERVICE`.
- The issuing CA has a certificate with SKI = `SKI-CA`.
- The service certificate contains AKI `keyIdentifier` = `SKI-CA`.

The verifier can then use the service certificate's AKI to locate the CA certificate with the matching SKI.

## 4. Relationship Between SKI and AKI

In the common case, a child certificate's AKI points to the SKI of the CA certificate that signed it:

~~~text
Service certificate
    |
    +-- Subject: service.example
    +-- SPKI: service's public key
    +-- SKI: SKI-SERVICE
    +-- Issuer: Example Issuing CA
    +-- AKI: SKI-CA
             |
             | match key identifier
             v
CA certificate
    |
    +-- Subject: Example Issuing CA
    +-- SPKI: CA's public key
    +-- SKI: SKI-CA
    +-- Issuer: Example Root CA
    +-- AKI: SKI-ROOT
~~~

Each certificate can carry both SKI and AKI:

- SKI identifies the subject's own public key in the certificate.
- AKI identifies the key of the authority that signed the certificate.

Therefore, in an intermediate CA certificate, SKI enables subordinate certificates to reference that intermediate CA; AKI enables the intermediate certificate to reference the superior CA.

| Certificate | SKI Identifies | AKI Identifies |
|---|---|---|
| User or service certificate | User's or service's public key | Key of the CA that signed the certificate |
| Intermediate CA certificate | Intermediate CA's public key | Key of the superior CA that signed the intermediate certificate |
| Self-signed root certificate | Root CA's public key | May be absent or identify the root's own key depending on issuance practice |

For a self-signed root certificate, AKI may be omitted according to certificate profile rules. Root CAs are typically preconfigured trust anchors, so path building does not necessarily need an AKI to search for a parent issuer above it.

## 5. How AKI and SKI Are Used in Path Building

Suppose a verifier receives certificate `C` and needs to find the issuer certificate to verify its signature. The high-level process is:

1. Read the `Issuer` field of `C` to find candidate certificates with a matching `Subject`.
2. Read the AKI of `C`, if present.
3. Compare AKI `keyIdentifier` against the SKI of candidate certificates.
4. If AKI includes `authorityCertIssuer` and `authorityCertSerialNumber`, use both to disambiguate the referenced authority certificate.
5. Verify the signature of `C` using the public key inside the candidate issuer certificate.
6. Check whether the issuer certificate is eligible as an issuing CA, is valid, and lies within a valid trust path.
7. Repeat with the issuer certificate until the path terminates at an accepted trust anchor.

Candidate selection diagram:

~~~text
Receive certificate C
       |
       v
Read Issuer and AKI of C
       |
       v
Find certificates with matching Subject
       |
       v
Compare AKI with SKI
and issuer/serial info if present
       |
       v
Select matching candidate
       |
       v
Verify signature of C
       |
       v
Check CA constraints and policies
       |
       v
Continue building path
~~~

AKI/SKI matching is a signal for finding candidates, not a final verdict. A candidate with matching identifiers can still be invalid due to a bad signature, expiration, CA scope restrictions, or failure to reach a trusted anchor.

## 6. Scenario 1: CA Rotates Keys While Keeping the Same Name

A CA may replace its key pair on a rotation schedule or when an old key needs to be retired. The CA's `Subject` name may remain unchanged, while the new public key differs from the old one.

Suppose:

| CA Certificate | Subject | Public Key | SKI |
|---|---|---|---|
| Old CA | Example Issuing CA | K1 | ID-1 |
| New CA | Example Issuing CA | K2 | ID-2 |

A certificate signed by the private key corresponding to `K1` will carry an AKI pointing to `ID-1`. A newly issued certificate signed by the private key corresponding to `K2` will carry an AKI pointing to `ID-2`.

If only `Issuer` and `Subject` names were compared, both CA certificates would look like candidates. AKI/SKI distinguishes which key signed the certificate. The verifier must still verify the signature with the right public key and build the path to a trust anchor.

## 7. Scenario 2: Same Key Appearing in Multiple Certificates

A CA may have multiple certificates containing the exact same public key. For example, one key might be placed in a self-signed certificate and in a certificate cross-signed by another CA to support different trust environments.

When the same key is used, the certificates may share the same SKI. Matching `keyIdentifier` alone may not pinpoint the exact authority certificate to select. In this case, AKI's `authorityCertIssuer` and `authorityCertSerialNumber` pair can identify the specific authority certificate.

For example:

| Authority Certificate | Subject | Public Key | Issuer | Serial |
|---|---|---|---|---|
| Certificate A | Example CA | K-CA | Root A | 1001 |
| Certificate B | Example CA | K-CA | Root B | 2048 |

Both certificates share the same Subject and public key, and therefore may share the same SKI. However, they were signed by different roots and carry different serial numbers. An AKI carrying issuer and serial info helps path building select the exact authority certificate.

## 8. Scenario 3: Cross-Signed CA

Cross-signing occurs when the same CA or CA key receives a certificate signed by another CA to establish an additional trust path. This can help connect a new infrastructure to an already established trust environment.

For instance, an intermediate CA has public key `K-INT` and the same Subject identity, yet holds two certificates:

- The first certificate is signed by Root A.
- The second certificate is signed by Root B.

Both certificates may carry the same `K-INT` key and the same SKI, yet differ in issuer and signature. Child certificates signed by `K-INT` carry an AKI identifying that key; when multiple authority certificates share that key, `authorityCertIssuer` and `authorityCertSerialNumber` can distinguish the specific certificate. The verifier must also evaluate which path terminates at a trust anchor it trusts.

Cross-signing demonstrates that finding a certificate with a matching SKI is insufficient to conclude the right path was found. The same key can have multiple signature-valid certificates leading to different trust anchors and policies.

## 9. SKI and AKI Are Not Proof of Trust

These two extensions are public identifiers. They are not digital signatures and provide no cryptographic proof that a subject owns a private key.

| Statement | True or False? | Explanation |
|---|---|---|
| SKI identifies the subject's public key | True | It resides in the certificate and references the subject's key |
| AKI identifies the key of the authority that signed the certificate | True | It aids in finding the right issuer certificate |
| AKI `keyIdentifier` usually matches the issuer's SKI | True in common cases | Still check other AKI fields and specific chain structures |
| SKI is the CA's signature | False | The issuer's signature is in the separate certificate signature field |
| Matching AKI/SKI means the certificate is trusted | False | Signatures and the path to a trust anchor must still be verified |
| SKI proves the subject holds the private key | False | Requires a protocol proving key control |
| Two certificates with the same SKI are definitely the same certificate | False | The same key can appear in multiple certificates |

Never use SKI or AKI values as secrets, passwords, or authentication tokens. Knowing a key identifier grants no capability to perform private-key operations.

## 10. Common Mistakes When Handling SKI and AKI

| Mistake | Consequence | Mitigation |
|---|---|---|
| Confusing a child certificate's SKI with its AKI | Searching for the wrong issuer certificate | Remember SKI belongs to the subject, AKI to the authority |
| Comparing only `Issuer` and `Subject` | Picking the wrong certificate when names collide or keys rotate | Use AKI/SKI to assist candidate selection |
| Treating SKI as a fingerprint of the entire certificate | Misinterpreting cases where the same key appears in different certificates | Remember SKI identifies the key, not the entire certificate |
| Assuming AKI always contains only `keyIdentifier` | Missing fields that disambiguate authority certificates | Inspect `authorityCertIssuer` and `authorityCertSerialNumber` as well |
| Using AKI/SKI instead of signature verification | Accepting forged certificates or wrong paths | Always verify the signature with the appropriate issuer key |
| Treating AKI/SKI as a trust anchor | Trusting an unconfigured CA | Terminate paths only at accepted trust anchors |
| Assuming same SKI means the same CA certificate | Overlooking cross-signing or distinct CA certificates | Check issuer, serial, signature, and path |
| Failing to update certificate stores after CA key rotation | Unable to locate new issuer or continuing to pick old key | Manage distribution, renewal, and revocation across the lifecycle |

## 11. Checklist for Reading Both Extensions

When inspecting an X.509 certificate, answer in sequence:

- [ ] Does the certificate have a Subject Key Identifier?
- [ ] Which public key in SPKI does SKI identify?
- [ ] Does the certificate have an Authority Key Identifier?
- [ ] Does AKI `keyIdentifier` match the SKI of a candidate issuer certificate?
- [ ] If AKI has `authorityCertIssuer` and `authorityCertSerialNumber`, are both present and do they pinpoint the right authority certificate?
- [ ] Are there multiple certificates with the same Subject or SKI in the certificate store?
- [ ] Did the CA recently rotate keys, issue multiple certificates, or get cross-signed?
- [ ] Does the child certificate's signature verify using the candidate issuer's public key?
- [ ] Is the issuer certificate eligible as a CA, and does the path terminate at a trusted anchor?
- [ ] Do validity period, revocation, identity, and usage checks satisfy policy?

## 12. Conclusion

SKI identifies the subject's public key within a certificate; AKI identifies the key of the authority that signed that certificate. In typical certificate chains, the `keyIdentifier` of AKI in a child certificate matches the SKI of the issuing CA's certificate. When multiple certificates share the same name or key, `authorityCertIssuer` and `authorityCertSerialNumber` can pinpoint the exact authority certificate.

Both extensions make certification path building more accurate and efficient. They are search-assisting identifiers only. Verifiers must still check signatures, CA constraints, identity, validity periods, revocation status, and the path to a trust anchor before accepting a certificate.
