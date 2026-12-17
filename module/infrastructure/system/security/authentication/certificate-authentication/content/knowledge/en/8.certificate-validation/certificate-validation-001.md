# Receiving and Parsing Certificates from Untrusted Sources

A system may receive digital certificates from external servers, new devices, users, partners, or an unverified repository. Certificates are often treated as public data, but that does not mean their contents are trustworthy or can be processed arbitrarily. A certificate file may be corrupted, intentionally crafted to exploit parser bugs, contain an incorrect identity, or reference insecure network resources.

A secure workflow must clearly separate the stages: data ingestion, format detection, decoding, structural parsing, content inspection, cryptographic verification, and finally deciding whether to trust the certificate. **Successful parsing only means the data can be read according to the expected structure; it does not prove the certificate is valid or trustworthy.**

This lesson presents how to receive and parse X.509 certificates from untrusted sources in a general manner, independent of programming language and platform.

## 1. Why Must Input Certificates Be Treated as Untrusted Data?

An X.509 certificate contains fields provided by the issuer or determined by the certificate issuance process. When receiving a certificate from an external source, the system does not yet know:

- Whether the data is in a valid X.509 certificate format.
- Whether lengths, data types, nested fields, and extensions are valid.
- Whether the subject name, SAN, or organization information accurately reflects the real identity.
- Whether the certificate was issued by a CA that the system trusts.
- Whether the certificate is still within its validity period and has not been revoked.
- Whether the algorithms, keys, and intended usage meet policy requirements.
- Whether addresses in extensions lead to safe resources if the system accesses them.

Even when a certificate is obtained from a server using TLS, input data handling should not be skipped. The server may be misconfigured, compromised, or send malformed data. Even a managed device can malfunction or send unexpected data.

Certificates usually do not contain private keys, but they may contain identifying information such as personal names, organizations, domain names, email addresses, or device identifiers. This information can still be privacy-sensitive and must be processed, logged, and stored according to appropriate policies.

## 2. Distinguishing Ingestion, Parsing, and Trust Verification

Three stages are commonly confused:

| Stage | Question | Outcome |
|---|---|---|
| Ingestion and decoding | Where does the data come from and in what format is it represented? | An identified byte stream or input structure |
| Structural parsing | Does the data form a syntactically valid X.509 certificate structure? | Fields and extensions read according to structure |
| Verification and trust evaluation | Do the signature, path, identity, validity period, status, and policy meet requirements? | The certificate is accepted or rejected for a specific purpose |

For example, a certificate may be decoded and parsed successfully, yet:

- The issuer's signature cannot be verified.
- The path does not terminate at an accepted trust anchor.
- The SAN does not match the hostname to connect to.
- The certificate is expired or revoked.
- Extended Key Usage does not permit the intended usage.

Conversely, the fact that a certificate was sent over an encrypted connection does not mean that certificate is automatically trustworthy. The transport channel and the identity described in the certificate are two separate objects that must be evaluated independently.

## 3. Data Ingestion and Format Detection

X.509 certificates are commonly exchanged in DER or PEM format:

- **DER (Distinguished Encoding Rules):** binary representation of an ASN.1 structure. X.509 certificates are encoded according to DER.
- **PEM (Privacy-Enhanced Mail):** text format wrapping Base64-encoded DER data with delimiter lines, typically labeled `BEGIN CERTIFICATE` and `END CERTIFICATE`.

Example PEM format:

~~~text
-----BEGIN CERTIFICATE-----
... Base64 data ...
-----END CERTIFICATE-----
~~~

This illustration is not a real certificate. When processing real data, the system must clearly define whether the expected input is a single DER certificate, a single PEM block, or a collection of multiple PEM blocks.

### Input Controls at the Ingestion Boundary

Before decoding or parsing:

1. Identify the source, ingestion channel, sender, and purpose for receiving the certificate.
2. Limit the input size and the number of certificates in a single request.
3. Specify allowed formats; do not guess the format solely from the filename extension.
4. Reject truncated data, out-of-bounds data, or data with unsupported outer structures.
5. Do not pass certificate data into generic object deserializers that can instantiate objects or execute arbitrary content.
6. Retain raw data in an isolated area if needed for investigation, with appropriate access controls and retention periods.

If accepting PEM, process only the exact certificate block type required by the workflow. A PEM file can contain multiple blocks with different labels, such as certificates, private keys, or other data types. Do not treat every PEM block as a certificate, and never accidentally import or log a private key block in a workflow intended only for public certificates.

### A Single File Can Contain Multiple Certificates

A PEM file may contain multiple certificates, such as an end-entity certificate and intermediate CA certificates. The order in the file should not be treated as proof of a trust path. Parse each certificate individually, keep each structure separate, and let the path-building step determine the appropriate issuer relationships.

If the workflow only accepts a single certificate, reject or explicitly handle cases with multiple blocks instead of silently picking the first block. If the workflow accepts a set of certificates, limit the count and total size.

## 4. Safely Parsing DER and ASN.1 Structures

X.509 uses ASN.1 to describe data structures. DER specifies how to encode these structures into bytes. The parser must read tags, lengths, data types, and nested structures strictly according to the rules.

An X.509 certificate has the general structure:

~~~text
Certificate
    |
    +-- tbsCertificate
    |      +-- version
    |      +-- serialNumber
    |      +-- signature
    |      +-- issuer
    |      +-- validity
    |      +-- subject
    |      +-- subjectPublicKeyInfo
    |      +-- extensions (if present)
    |
    +-- signatureAlgorithm
    |
    +-- signatureValue
~~~

This is the data structure to be parsed, not a conclusion about trustworthiness. Fields inside may be syntactically valid yet contain values incompatible with the system's expected identity or policy.

### Basic Structural Checks

- **Tags and data types:** fields must have ASN.1 types matching the definition.
- **Lengths:** length values must fall within the available data, not exceed bounds, and not cause overflow during calculation.
- **Nested structures:** depth and element counts must be bounded to prevent excessive resource consumption.
- **Canonical DER:** fields must conform to DER representation rules, avoiding non-standard or ambiguous encodings.
- **Required fields:** the structure must contain mandatory components according to the certificate version and profile.
- **Non-repeatable fields:** structures and extensions must obey cardinality/occurrence rules.
- **Algorithm parameters:** identifiers and parameters must be interpreted according to the corresponding algorithm definition.
- **Trailing data:** do not silently ignore bytes following the certificate structure if the protocol or input format does not allow them.

A good parser must reject malformed structures in a controlled manner. It should not try to "fix" input data and continue as if the original certificate were valid. If compatibility formats must be supported, clearly define the scope and policy rather than relaxing the parser indefinitely.

### Resource Limits

Intentionally crafted data can cause a parser to consume excessive memory or CPU time. Limits should be set on:

- Maximum file or message size.
- Number of certificates accepted at one time.
- ASN.1 structure nesting depth.
- Number and size of extensions.
- Size of strings, names, and data values.
- Processing time or resource budget per request.

Limits must match realistic certificate profiles. Too low may reject valid certificates; too high may enable denial-of-service attacks.

## 5. Using a Proven X.509 Parser

Writing a custom ASN.1 decoder or X.509 parser in a production system significantly increases risk. A small bug in handling lengths, data types, algorithm parameters, or extensions can lead to misread data, memory errors, or inconsistent behavior across components.

Prefer cryptographic and X.509 libraries that are actively maintained, widely used, receive security updates, and have clear documentation on how invalid inputs are handled.

When selecting and operating a library:

- Use a supported version and apply security patches.
- Enable strict standards-compliant parsing modes and appropriate configurations.
- Do not ignore parse errors or downgrade errors to warnings and continue.
- Test behavior when encountering unsupported fields, malformed extensions, or non-standard data.
- Do not allow the library to automatically access the network when only data parsing is needed.
- Enforce size and time limits at the ingestion layer outside the library.
- Separate library version and parsing configuration from trust-decision policy.

Do not use a library's "parse succeeded" message as the sole conclusion. The application must still perform checks for identity, path, validity period, purpose, and status according to business requirements.

## 6. Parsing Key Certificate Fields

After the structure is parsed, the system can read fields to support verification and display. Every field remains data coming from an untrusted certificate.

| Field | Content to Read | Handling Notes |
|---|---|---|
| Version | Certificate structure version | Determines which fields and extensions are permitted |
| Serial Number | Identifier number assigned by issuer | Do not use serial alone as proof of trust |
| Signature Algorithm | Signature algorithm declared by issuer | Check identifier and parameters against policy |
| Issuer | Declared issuer identity | Does not yet prove the issuer is actually trusted |
| Validity | Not Before and Not After | Interpret times and time zones accurately |
| Subject | Declared subject identity | May contain unverified names or misleading data |
| Subject Public Key Info | Subject's algorithm and public key | Evaluate key type and parameters |
| Extensions | SAN, Key Usage, EKU, Basic Constraints, SKI, AKI, and other fields | Process according to type, critical flag, and policy |
| Signature Value | Signature over TBSCertificate | Requires appropriate issuer key to verify |

### Subject and Issuer

Subject describes the entity the certificate represents; Issuer describes the organization or CA declared as the issuing party. These names can be represented using multiple attribute types and orderings.

Do not compare names by extracting a display string and checking with simple text comparison. Use name comparison rules appropriate for X.509 and the context. When displaying to users, maintain a safe representation and avoid treating a display string as a verified identifier.

### Validity

Validity contains the start and end times of validity. When parsing, confirm that time values are well-formed, representable, and not truncated. The subsequent verification step compares against the current time according to policy and handles clock skew.

Merely being able to read Not After does not mean the certificate is still valid. The system must check both Not Before, Not After, and revocation status.

### Subject Public Key Info

SPKI contains the algorithm identifier and the subject's public key. When parsing, verify that the structure, key type, parameters, and size fall within supported limits. A key may be structurally well-formed yet too weak or disallowed under current policy.

A public key is not a private key. Workflows that only ingest certificates should not attempt to look up, extract, or export private keys from certificate data.

## 7. Parsing Extensions Cautiously

X.509 extensions add information about identity, intended usage, CA constraints, and other references. An extension typically has:

- An OID identifying the extension type.
- A critical flag indicating whether the extension must be understood to accept the certificate.
- An extension value encoded in an OCTET STRING; the inner content usually has its own ASN.1 structure according to the extension definition.

Some common extensions:

| Extension | Role | Notes |
|---|---|---|
| Subject Alternative Name (SAN) | Contains DNS names, IP addresses, emails, or other identifiers | Data must be normalized and matched by name type |
| Key Usage | Restricts types of key operations | Do not infer permissions solely from subject name |
| Extended Key Usage (EKU) | Specifies broader intended usage | Must match the authentication context |
| Basic Constraints | Determines whether the certificate represents a CA and path limits | Critical when evaluating intermediate CAs |
| Subject Key Identifier (SKI) | Identifies the subject's public key | An identifier, not proof of trust |
| Authority Key Identifier (AKI) | Assists in identifying the issuer's key | Does not replace signature verification |
| Authority Information Access (AIA) | May contain access info for issuer or status services | URIs inside are untrusted data |
| CRL Distribution Points | May contain locations to fetch revocation info | Do not automatically access arbitrary URIs |

### Critical and Non-Critical Extensions

The critical flag affects processing decisions. If an extension is marked critical and the verifying party does not understand or cannot process it according to standard, the certificate must be rejected for the corresponding verification purpose. Ignoring a critical extension can cause the system to bypass an important constraint.

Non-critical extensions do not necessarily have to be used by every application, but they still must be parsed safely if the application reads or displays them. Do not assume non-critical extension values are trustworthy or harmless.

If an extension is structurally malformed, appears duplicated against rules, or has a value that cannot be interpreted per its definition, reject according to policy. Do not silently ignore the error and proceed as if the certificate lacked that extension.

## 8. Handling SAN and Unsafe Text Data

SAN can contain multiple types of identifiers. A certificate may contain DNS names, IP addresses, email addresses, or other name forms. The system must read the exact type and match according to the rules for each type.

Common mistakes:

- Treating every SAN value as a DNS name.
- Comparing domain names without proper normalization rules.
- Displaying control characters or confusing Unicode strings.
- Using subject/SAN strings as file paths, command arguments, or queries without validation.
- Logging full identities even when unnecessary.

When displaying certificate data:

- Encode output according to the UI context so special characters cannot become executable content.
- Display the name type alongside the value to avoid confusing DNS with email or URI.
- Have a clear representation for Unicode names and the normalized form used during matching.
- Never directly concatenate certificate values into commands, queries, or paths.
- Limit display length and allow viewing details based on appropriate permissions.

A certificate may contain syntactically valid names that do not belong to the entity the application needs to authenticate. The identity-matching step must compare against an expected name or identifier from an independent source, never using the value inside the certificate itself as the baseline for comparison.

## 9. Do Not Automatically Access URLs in Certificates

Some extensions such as AIA and CRL Distribution Points may contain URIs referencing issuer services or locations publishing revocation information. Those URIs are supplied by the certificate issuer and must be treated as untrusted data.

If a system automatically accesses every URI in a certificate, it can become an unintended network pivot point. A malicious certificate could embed internal addresses, loopback addresses, link-local addresses, or unauthorized servers. Automatically fetching resources can cause SSRF risks, internal network access, or resource exhaustion.

If fetching AIA or CRL is required:

1. Only enable fetching when the verification workflow truly requires it.
2. Apply a dedicated outbound policy for the verification service.
3. Restrict protocols, destinations, redirects, response sizes, and timeouts.
4. Block access to internal address ranges or destinations disallowed by policy.
5. Do not send user or service credentials to URIs extracted from certificates.
6. Validate received data with an appropriate parser before use.
7. Record the fetch source and outcome without letting the URI dictate out-of-scope network behavior.

Do not fetch URIs just to "see what the certificate says." Structural parsing can be performed offline; network access is a separate, controlled decision.

## 10. Parsing a Certificate Is Not Building a Trust Path

After parsing, the system can read Issuer, Subject, AKI, SKI, and the signature. This information assists path building, but does not prove the path is valid.

A path verification step needs to:

- Find matching issuer certificates based on name information and key identifiers.
- Verify the signature of each certificate using the corresponding issuer public key.
- Check Basic Constraints and the issuing authority of intermediate CAs.
- Check path length limits, Name Constraints, and Certificate Policies if applicable.
- Check validity periods and revocation status of certificates in the path according to policy.
- Terminate at an independently configured and accepted trust anchor.

Do not trust a certificate merely because it is self-signed, because subject and issuer are identical, or because AKI matches another certificate's SKI. The path must be evaluated as a complete chain of evidence and policy.

## 11. Verifying Signatures and Algorithms After Parsing

Once the structure is parsed, the signature verification step checks the signature over TBSCertificate using the appropriate issuer's public key. Distinguish between:

- Issuer signature on the certificate: protects certificate contents signed by the issuer.
- Subject's signature or proof in the authentication protocol: proves the connecting party controls the corresponding private key.

A certificate signature may verify mathematically yet still confer no trust if the issuer key does not belong to an accepted path. Additionally, the signature algorithm and parameters must satisfy policy; a valid signature using a weak or disallowed algorithm may still be rejected.

Do not implement custom cryptographic algorithms or manually interpret signature parameters when maintained standard libraries exist. Use proven verification mechanisms and enforce a consistent algorithm policy.

## 12. Common Mistakes When Receiving and Parsing Certificates

| Anti-pattern | Risk | Remediation |
|---|---|---|
| Trusting a certificate because it came from a TLS server | The transport channel does not prove the identity in the input certificate | Verify the certificate according to purpose and a separate trust store |
| Treating successful parse as a trustworthy certificate | Skips signature, identity, validity period, and revocation | Separate parsing from validation and trust decisions |
| Parsing ASN.1 with unverified custom code | Length bugs, overflows, recursion, or misinterpretation | Use a maintained X.509 library and enforce resource limits |
| No limits on size or certificate count | Denial-of-service attacks | Limit input size, count, depth, and processing time |
| Accepting non-canonical DER and silently normalizing | Can create differing interpretations across components | Use strict parsing mode and reject invalid data |
| Picking the first PEM block without checking labels | May read the wrong data type or skip needed certificates | Only accept block types and counts per contract |
| Treating certificate order in a file as a trust chain | Picks wrong issuer or skips required checks | Build path according to PKI rules |
| Directly displaying names or extensions | Special characters can cause UI or log spoofing | Escape by context and limit output |
| Automatically fetching all URIs in AIA/CDP | SSRF and unintended network access | Isolate network fetching into a controlled function |
| Ignoring unknown critical extensions | Bypasses mandatory constraints | Reject if a critical extension cannot be processed |
| Logging full raw data | Increases exposure risk and makes logs hard to manage | Log fingerprint, serial, source, and necessary errors |
| Continuing after a parse error | Undefined data may enter the trust step | Halt the workflow and record the error clearly |

## 13. Sample End-to-End Processing Workflow

A reference workflow can be organized as follows:

~~~text
Receive data from external source
             |
             v
Check source, size, count
             |
             v
Detect allowed PEM or DER
             |
             v
Decode and parse ASN.1/X.509
             |
       +-----+------+
       |            |
     Error       Success
       |            |
       v            v
Reject and log    Read required fields
safely            and extensions
                    |
                    v
              Check syntax, limits,
              and critical flags
                    |
                    v
              Build path and verify
              signatures
                    |
                    v
              Check identity, validity,
              revocation, purpose, and policy
                    |
              +-----+------+
              |            |
            Reject       Accept
              |            |
              v            v
          Log reason    Use certificate
          and result    for intended purpose
~~~

Steps in the diagram may be performed by different components, but the boundary between parsing and trust decision must remain clear. If any step fails, the system must stop or transition to a defined error-handling state; never automatically bypass checks to continue.

## 14. Information to Retain and Safe Logging Practices

For investigation and lifecycle management, the system can store certificate metadata:

| Information | Purpose |
|---|---|
| Certificate fingerprint | Uniquely identify a certificate instance |
| Serial and Issuer | Assist reconciliation with the CA and revocation status |
| Required Subject and SAN | Identify the declared identity |
| Validity period | Track validity start and end dates |
| Algorithm and key type | Evaluate against cryptographic policy |
| Ingestion source | Know where the certificate came from and in what context |
| Parse and validation results | Distinguish structural errors from trust errors |
| Rejection reason | Support troubleshooting and auditing |

There is no need to log the full certificate content in every log entry. If retaining raw copies for investigation is necessary, store them in a repository with appropriate access controls, retention periods, and integrity checks. Never log private keys, authentication secrets, or unrelated data.

Rejection reasons should be specific enough to support operations, such as "hostname mismatch," "invalid issuer signature," or "unsupported critical extension." Avoid logging sensitive information or unbounded input data inside error messages.

## 15. Checklist for Receiving Certificates from Untrusted Sources

- [ ] Identify source, purpose, and allowed input formats.
- [ ] Limit size, certificate count, nesting depth, and parsing time.
- [ ] Decode only PEM block types or DER accepted by the workflow.
- [ ] Never treat private key blocks or other data types as certificates.
- [ ] Use a maintained X.509 parser configured strictly.
- [ ] Verify ASN.1 structure, lengths, data types, and canonical DER.
- [ ] Reject truncated, malformed data, or trailing bytes outside the contract.
- [ ] Read Subject, Issuer, Validity, SPKI, and extensions according to exact types.
- [ ] Handle critical extensions as required; do not ignore unknown extensions.
- [ ] Escape name and extension data when displaying or logging.
- [ ] Do not automatically access AIA/CDP URIs without a dedicated network policy.
- [ ] Separate parse results from signature verification and trust decisions.
- [ ] Build a path to an accepted trust anchor.
- [ ] Verify identity, validity period, revocation status, algorithms, and intended usage.
- [ ] Safely record source, fingerprint, outcome, and rejection reason.

Receiving and parsing certificates from untrusted sources is the first step of verification, not confirmation of trust. A robust workflow bounds input data, parses according to standards using a maintained component, treats all fields and extensions as untrusted data, and only then proceeds to verify signatures, path, identity, and policy. This layered separation prevents a structurally readable certificate from being mistaken for an authenticated certificate.
