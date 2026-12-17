# Hash Functions, Digital Signatures, and How Data Tampering Is Detected

When receiving a file, message, or update from another system, the recipient needs to answer two questions: is the data still intact as it was when created, and did the data actually come from a source they trust? Cryptographic hash functions and digital signatures are two foundational mechanisms for answering those questions. Digital certificates add information to bind a public key to an identity or an approved usage purpose under a trust policy.

These three concepts are related but serve different roles. A hash function produces a short fingerprint of data. A digital signature makes it possible to verify whether data was signed with the corresponding private key. A digital certificate helps the verifier know which identity a public key belongs to and whether it was attested by a trusted certification authority. Understanding this relationship accurately helps detect data modification, authenticate the sending source, and avoid confusing integrity, authenticity, and confidentiality.

This material presents general security principles, independent of any specific programming language or platform.

## 1. Distinguishing integrity, authenticity, and confidentiality

A piece of data may require one or more security properties. One should not apply a single mechanism and assume every property has been guaranteed.

| Property | Question to answer | Commonly used mechanisms |
|---|---|---|
| Integrity | Has the data been modified accidentally or without authorization? | Hash function compared against a trusted value; MAC or digital signature |
| Authenticity | Is the data or communicating party truly from the claimed source? | MAC, digital signature, digital certificate, and authentication procedures |
| Confidentiality | Can unauthorized parties read the content? | Encryption and key management |
| Freshness | Is the data the latest version or still within a valid timeframe? | Nonces, sequence numbers, timestamps, versions, and anti-replay policies |

For example, a downloaded file may have the exact contents matching a published hash value, but that alone does not prove who created the file. If an attacker replaces both the file and the hash value stored alongside it, the comparison can still succeed. To authenticate the source, the hash value must be protected by a trustworthy mechanism, such as the publisher's digital signature.

Similarly, a digital signature can confirm that a message was signed with the corresponding private key, but a signature does not hide the content. If confidentiality is needed, the system must add appropriate encryption. A signed message can also be an old message being replayed; to prevent replay, the signature must be bound to a session, timestamp, nonce, or sequence number according to business requirements.

## 2. Cryptographic hash functions create data fingerprints

A cryptographic hash function takes an input of arbitrary length and produces an output of fixed length, commonly called a hash, digest, or hash value.

It can be visualized as:

`Input data → Cryptographic hash function → Hash value`

For example, a text file, a software update, or a message can all be passed through the same hash function. Given the same algorithm and the exact same sequence of input bytes, the hash result will be identical. Changing just a single byte typically causes a drastic change in the output due to the avalanche effect.

A well-designed cryptographic hash function has the following characteristics:

- **Determinism:** the same input always yields the same output when using the same algorithm.
- **Fixed-length output:** the digest size does not grow with the size of the input data.
- **Preimage resistance:** given a digest, finding an input that produces that digest must be computationally infeasible.
- **Second-preimage resistance:** given a specific input, finding another input that produces the same digest must be computationally infeasible.
- **Collision resistance:** actively finding any two distinct inputs that produce the same digest must be computationally infeasible.
- **Avalanche effect:** a small change in input causes a large, unpredictable change in output.

Collisions still exist mathematically because there are infinitely many possible inputs but only finitely many hash values. The security requirement is not that "collisions never exist," but that finding a collision is not feasible at practical cost under expected operating conditions.

### Three resistance properties to distinguish

| Property | What does the attacker know? | Hard-to-achieve goal |
|---|---|---|
| Preimage resistance | A hash value | Find any data that produces that hash value |
| Second-preimage resistance | The original data and its hash value | Find different data that produces the same hash value |
| Collision resistance | The hash algorithm | Find any pair of distinct data items that produce the same hash value |

For an n-bit digest, a generic collision search has roughly (2^{n/2}) trials complexity due to the birthday paradox; generic preimage search has a different difficulty level. This is a theoretical estimate and does not replace a security evaluation of the specific algorithm and implementation.

### Choosing a hash algorithm

SHA-256 and SHA-384 belong to the SHA-2 family and are widely used for integrity verification and as components in many signature schemes. SHA-3 is another standardized hash algorithm family. Algorithm selection should follow security requirements, organizational standards, and system compatibility.

MD5 and SHA-1 are no longer suitable for purposes requiring strong collision resistance. A new system should not choose them simply because they are common in old examples or compute quickly.

Cryptographic hash functions also differ from checksums or error-detecting codes such as CRC. Checksums are useful for detecting accidental transmission errors, but they are not designed to resist an active attacker crafting replacement data with the same check value.

## 3. Why a standalone hash value does not authenticate the source

Suppose a publisher provides a file along with a line containing the file's SHA-256 value. The recipient recomputes the digest and compares it with the provided value. If the two values match, they can conclude that the received data matches the received digest.

But one must ask: where did that digest come from?

If both the file and the digest are downloaded from an unauthenticated source, an attacker can replace both. The recipient will compute the digest of the fake file and see that it matches the fake digest provided by the attacker. The comparison is arithmetically true yet establishes no trust in the origin.

There are three common ways to protect a hash value:

1. Obtain the digest over a channel that is already authenticated and integrity-protected.
2. Use a MAC (Message Authentication Code) with a secret key shared between authorized parties.
3. Include the digest or the data itself in a message digitally signed with the publisher's private key.

The third approach is especially useful when multiple recipients need to verify independently without sharing a secret key with the publisher. Recipients can use the public key to verify the signature.

## 4. Digital signatures confirm a message was signed with the corresponding private key

A digital signature is an asymmetric cryptographic mechanism. The signer uses a private key to generate a signature bound to the message. The recipient uses the corresponding public key to verify the signature.

General workflow:

1. **Prepare the message:** the signer determines the exact data to be signed.
2. **Generate the signature:** the signature algorithm uses the private key and the message to create a signature.
3. **Send the data:** the signer sends the message along with the signature, and may also send a digital certificate or certificate reference information.
4. **Verify the signature:** the recipient uses the corresponding public key, the received message, and the signature to check validity.
5. **Evaluate identity and policy:** the recipient verifies whether the public key belongs to the expected identity and is permitted for this purpose.

If the data changes after signing, signature verification must fail with overwhelming probability, assuming the algorithm and keys remain secure. If verification succeeds, it indicates that the signature matches the message and the public key used for checking.

Many signature schemes process the message through an internal hash function; some algorithms have their own specific processing. Therefore, you should not design your own "hash-then-sign" workflow by manually stitching operations together. Use proven signature algorithms and cryptographic libraries configured properly according to the deployment environment's standards.

### A digital signature is not encryption

| Digital signature | Encryption |
|---|---|
| Aims to authenticate signing origin and verify integrity | Aims to protect confidentiality |
| Signer uses private key to sign; recipient uses public key to verify | Keys and encryption process are chosen according to the system's key model |
| Content usually remains readable | Content is transformed so those without the appropriate key cannot read it |
| Does not by itself prevent replay of old messages | Does not automatically guarantee sender origin or message freshness |

A system may need both: signing to authenticate and detect modification, and encryption to protect content. Having a signature does not mean the data has been kept secret.

### Examples of signature algorithm families

RSA-PSS, ECDSA, and Ed25519 are examples of signature algorithms or schemes used in modern systems. They have different requirements for key formats, sizes, parameters, and interoperability. Selection should be based on applicable standards, platform support, and security lifecycle.

Do not arbitrarily reuse keys across incompatible purposes. Keys used for signing, key exchange, or device authentication must be separated according to policy and usage constraints. Also avoid implementing signature algorithms yourself, choosing weak parameters, or ignoring error returns from libraries.

## 5. Digital certificates bind a public key to an identity

A public key can be distributed to many people, but recipients need to know who that key belongs to. A digital certificate is a data structure signed by a Certificate Authority (CA) to bind a public key to an identity or attributes stated in the certificate.

In a PKI ecosystem, an X.509 certificate typically contains information such as:

- The subject and identifying names, commonly including names in Subject Alternative Name (SAN).
- The subject's public key.
- The issuer, serial number, and validity period.
- Key Usage and Extended Key Usage.
- Other constraints and extensions according to policy.
- The issuer's digital signature.

The CA uses its private key to sign the certificate. The verifier checks that signature using the CA's public key while also building a certification path from the end-entity certificate through intermediate CAs to a configured trust anchor.

A self-signed certificate can have a cryptographically valid signature from the very key inside the certificate, but that does not automatically make the certificate trusted. Trust in a root authority must come from a trustworthy distribution and governance process, such as a trust store managed by the operating system or organization.

### Certification chain

A typical certification chain can be visualized as follows:

`Server/device certificate → Intermediate CA → Trusted Root CA`

- The end-entity certificate contains the public key used for authentication or signing.
- An intermediate CA signs the end-entity certificate and may itself be signed by a higher-level CA.
- The root CA is the trust anchor that the verifier already possesses beforehand through a trusted administrative channel.

The signature on the certificate confirms that the certificate contents have not been modified since it was signed and that it was signed by the private key corresponding to the issuer's public key. It does not by itself prove that all information in the certificate is accurate in reality; that depends on identity verification procedures, issuance policies, and CA governance.

## 6. Verifying signatures and certificates in the proper order

When receiving a signed message, you should not merely check signature verification and conclude the entire transaction is trustworthy. You must check the key, identity, usage purpose, and certificate status.

A general process may include:

1. **Identify the signed data:** determine the exact bytes or data structure that the signature covers.
2. **Obtain the signer's certificate:** retrieve the certificate from the message or an appropriate distribution source.
3. **Build the certification chain:** verify signatures along the chain up to an accepted trust anchor.
4. **Check validity period:** verify that the evaluation time falls within the certificate's validity window, taking signing-time policies into account if applicable.
5. **Check identity:** compare the identity in the certificate against what the application expects, such as the server hostname in a server connection.
6. **Check usage purpose:** ensure Key Usage, Extended Key Usage, CA constraints, and certificate policies permit the current purpose.
7. **Check revocation:** apply revocation status checking policy using CRL, OCSP, or an organization-defined mechanism.
8. **Verify the signature over the data:** use the validated public key with the proper algorithm and parameters to verify the signature.
9. **Apply business policy:** check version, publishing source, data scope, and anti-replay requirements.

The order may vary in a specific protocol, but these checks must all be performed according to the system's security contract. A valid data signature cannot replace certificate checks; nor can a valid certificate chain replace verifying the signature over the data.

### Easily overlooked scenarios

| Scenario | Why it cannot yet be trusted |
|---|---|
| Expired certificate | The certificate is no longer within its authorized validity period |
| Mismatched name in certificate | The key may belong to a different identity |
| Revoked certificate | The key or certificate may have been compromised, misissued, or is no longer accepted |
| Wrong Key Usage or EKU | The certificate was not issued for the purpose currently being used |
| Chain does not reach a trust anchor | There is no configured trust basis to confirm the identity |
| Invalid data signature | The data may have been modified or the signature does not correspond to it |
| Unacceptable algorithm or parameters | The signature may use weak or out-of-policy configuration |
| Valid data that is too old | A signature does not by itself prove the freshness of the data |

Revocation checking may depend on external services or data. When CRL or OCSP is unreachable, the system needs a clear policy: reject, defer, or conditionally accept depending on risk level. Never silently treat "unable to check" as "the certificate is definitely not revoked."

## 7. Example: verifying a released software package

A publisher distributes a software package along with verification information. A good workflow can proceed as follows:

- The publisher builds the release package from a controlled build process.
- The release system computes the package digest and places the digest into a manifest.
- The publisher signs the manifest with a protected private key.
- The user downloads the package, the manifest, and the signature.
- The user verifies the manifest signature using the public key from the release signing certificate.
- The user checks the certificate chain, publisher identity, signing purpose, validity period, and revocation status according to policy.
- The user computes the digest of the downloaded package themselves and compares it with the digest in the verified manifest.
- The user additionally checks the version and release source to avoid installing an outdated or out-of-policy build.

In this model, the digest shows whether the downloaded package matches the value signed by the publisher. The signature protects the manifest and authenticates the use of the corresponding signing key. The certificate provides the binding between the public key and the publisher's identity under a trust chain.

If the file and digest are simply downloaded from the same unauthenticated server, the user has no trustworthy assurance about the publisher. If the manifest signature is valid but the package was modified, digest comparison will detect the discrepancy. If the signature is valid but the certificate belongs to an unauthorized publisher, the application must still reject it under policy.

## 8. Signing the exact data: bytes, format, and canonicalization

A digital signature is bound to specific data. Two pieces of content that look identical when displayed can still produce different byte sequences.

Some common causes:

- Different character encodings, such as UTF-8 versus another encoding.
- Different line endings, such as LF versus CRLF.
- Presence or absence of trailing spaces, newline characters, or a BOM byte.
- Different field ordering in a serialization format.
- Different representations of numbers, timestamps, Unicode, or null values.
- One party signing compressed data while the other verifies after decompression.

When signing a structured document, the parties must agree on the data representation prior to signing and verification. A standardized canonicalization format for that data type can be used. Do not arbitrarily strip whitespace, reorder fields, or normalize Unicode after receiving data; such actions can alter meaning or produce bytes different from the signed content.

For a release package, the simple approach is usually to sign the exact manifest or file according to defined byte rules. If you want to sign logical content rather than raw bytes, canonicalization rules must be specified, published, and applied identically on both sides.

## 9. Distinguishing hash functions, MACs, digital signatures, and encryption

These mechanisms often appear together but are not interchangeable.

| Mechanism | Is a secret key required? | What does the verifier need? | Primary purpose |
|---|---|---|---|
| Cryptographic hash function | No | Algorithm and a trusted digest | Create fingerprints; verify data matches a digest |
| MAC/HMAC | Yes, a shared secret key | The same secret key | Authentication and integrity between parties sharing the key |
| Digital signature | Signer uses a private key | The corresponding public key | Authenticate signing and verify integrity |
| Encryption | Has keys per the encryption model | The appropriate decryption key | Protect confidentiality |

HMAC is a MAC mechanism based on a hash function. Both creator and verifier hold the shared secret key. Any party holding that key can produce a valid MAC, so a MAC does not provide public verifiability like a digital signature.

Digital signatures are suitable when a publisher needs to sign once while many independent recipients verify using the public key. MACs are suitable when parties already have a secure channel to share a secret key and want to authenticate messages among parties within the same trust domain.

Unkeyed hash functions do not authenticate the creator. Encryption does not automatically guarantee data origin unless an authenticated encryption mode is used or it is combined with an appropriate authentication mechanism. Choose mechanisms based on the properties that need protection and the threat model.

## 10. Detecting tampering does not mean detecting every type of attack

Hash functions and digital signatures help detect certain types of modification, but the system must still consider other risks.

**Data modification:** a single modified byte in a file usually changes the digest; the signature over the data will also fail to verify.

**Replacing both data and digest:** if the digest is unprotected, an attacker can replace both. A trusted channel, MAC, or signature must be used.

**Replacing the public key:** if the recipient obtains a public key from an untrusted source, an attacker can supply their own key pair. Certificates and trust chains help verify the binding between a key and an identity.

**Replaying old data:** an old message can still carry a valid signature. Nonces, sequence numbers, timestamps, versions, or transaction state must be checked to confirm freshness.

**Algorithm downgrade:** an attacker may try to trick two parties into using a weak algorithm or an unacceptable configuration. Policies must specify allowed algorithms, parameters, and minimum versions.

**Private key compromise:** someone with a compromised private key can generate new signatures that appear valid. Keys must be protected, usage restricted, monitored, certificates revoked, and keys rotated when an incident occurs.

**Malicious publisher:** a valid signature only proves the data was signed with the corresponding key. It does not prove the software is safe, the business content is correct, or the signer made no mistakes.

Digital signatures also do not automatically guarantee non-repudiation in all legal circumstances. Attribution depends on who controls the key, how the signer was identified and authenticated, evidence retention, signing time, operational policies, and applicable laws and regulations.

## 11. Key management and certificate lifecycle

Signature security depends directly on protecting the private key. If a key is copied or used without authorization, strong algorithms cannot save the system.

A key management policy should define:

- **Key generation:** use a secure source of randomness and a key generation process appropriate to the algorithm.
- **Storage:** restrict exporting private keys; consider hardware security modules or controlled key management services where risk warrants.
- **Authorization:** allow only necessary identities or processes to perform signing operations.
- **Usage:** restrict purpose, data scope, frequency, or signing context if the system supports it.
- **Backup and recovery:** clearly define when backups are needed, who may restore them, and how copies are protected.
- **Rotation:** replace keys periodically or when risk, algorithms, or policies change.
- **Revocation and response:** maintain procedures for handling suspected key compromise, misissued certificates, or when an owner is no longer authorized.
- **Expiration:** plan certificate replacement before expiration to avoid service disruption.

Certificates have specific validity periods and intended uses. Trust should not be extended indefinitely just because an old signature still verifies mathematically. For documents requiring long-term verification, organizations may need to preserve trusted timestamps, certificate chains, revocation status information at the relevant time, and evidence of the applied policy.

## 12. Common design and operational mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Comparing a digest fetched from the same source as the file | An attacker can replace both | Protect the digest with a signature, MAC, or authenticated channel |
| Using MD5 or SHA-1 for collision resistance | Fails modern security requirements | Choose a hash function still recommended by standards |
| Treating a valid certificate signature as sufficient | May overlook name, purpose, expiration, or revocation | Perform full path and policy validation |
| Trusting any self-signed certificate | May accept keys created by an attacker | Trust only through a controlled trust-anchor distribution and confirmation process |
| Using the wrong key or wrong purpose | May verify the wrong identity or accept out-of-scope signatures | Check identity, Key Usage, EKU, and policy |
| Inconsistent data canonicalization | Signatures fail or parties interpret content differently | Precisely specify the representation of signed data |
| Not checking version or timestamp | May accept outdated validly signed data | Bind version, nonce, timestamp, or state |
| Leaving private keys where many people have access | Increases risk of forged signatures | Restrict permissions, protect key storage devices, and monitor |
| Ignoring revocation status | Continues trusting invalidated certificates | Apply CRL, OCSP, or an appropriate revocation policy |

## 13. Checklist when designing a data verification workflow

Before putting a verification workflow into production, check the following questions:

- What data is protected: the entire file, a manifest, a message, or a canonicalized data structure?
- Is the digest obtained from a trustworthy source?
- Are the hash function and signature algorithm on the organization's approved list?
- Through what certificate or trust mechanism is the public key bound to an identity?
- Does the certificate chain terminate at a configured trust anchor?
- Have the identifying name, validity period, Key Usage, EKU, and revocation status been verified?
- Is the signature verified over the exact bytes or data representation that was signed?
- Are version, timestamp, nonce, or sequence numbers checked to prevent replay?
- When certificate status cannot be checked, what policy does the system follow?
- How is the private key generated, stored, authorized, rotated, and revoked?
- Does the system log sufficient verification evidence to support auditing and incident investigation?

Not every application needs every step with the same level of strictness. Control levels must match risk, data type, transaction value, and compliance requirements. However, assumptions regarding trust sources, keys, algorithms, and signed data must be stated clearly, tested, and maintained throughout the system lifecycle.

## 14. Practice scenarios

**Scenario 1: Downloaded file has a mismatched digest**

A user downloads a file and recomputes its SHA-256. The result differs from the published digest. Can we conclude the file was tampered with?

Conclude cautiously: the two values do not match, so the file does not correspond to the published digest. Causes could include download corruption, a different version, a damaged file, or replacement. Verify the source of the digest and re-download from a trusted source before concluding an attack occurred.

**Scenario 2: Digest matches, but the download source is untrusted**

A file and its digest are downloaded from the same unauthenticated address. The two digests match. Is that enough to prove the file was created by the official publisher?

No. The comparison only shows that the file matches the received digest. If both could be replaced, a valid digital signature or an independent authenticated channel is required to establish trust in the source.

**Scenario 3: Signature is valid, but the certificate has the wrong name**

The signature on a message verifies successfully using the public key in the certificate. However, the identity name in the certificate is not the party the application expects. Should it be accepted?

No. A valid signature indicates the message matches the key used for verification. If the identity does not match, the application has not authenticated the right communicating party. It must reject or handle it according to the published authentication policy.

**Scenario 4: Signature on an older update is still valid**

An update package has a valid publisher signature, but its version is lower than the currently installed version. Should it be installed?

You cannot rely on the signature alone. The signature confirms the signing source and package integrity, while deciding whether to accept a version requires an anti-downgrade policy. The system should check the version, release sequence number, or trusted update state.

**Scenario 5: Revocation checking service is unreachable**

A certificate has a valid certification chain, but the system cannot retrieve CRL or OCSP information. Can the certificate be assumed not revoked?

No such inference can be made. The system must apply a predefined policy for unknown status: reject, retry, or conditionally accept based on risk level and transaction type. An "unable to check" outcome must be distinguished from a "confirmed valid" outcome.

## 15. Decision-making workflow

When designing a mechanism to detect data tampering and authenticate sources, follow this sequence:

1. **Identify properties to protect:** whether you only need accidental error detection, integrity against attackers, source authentication, confidentiality, or freshness as well.
2. **Select appropriate mechanisms:** checksums for accidental errors; hash functions with a protected digest, MACs, or digital signatures for authenticated integrity; encryption when confidentiality is needed.
3. **Define trust anchors:** specify public keys, certificates, CAs, and how trust anchors are distributed.
4. **Define the authenticated data:** specify bytes, format, manifest, and canonicalization rules.
5. **Build the verification workflow:** check certificate chain, identity, purpose, validity, revocation, signature, and business policies.
6. **Handle freshness:** bind version, nonce, timestamp, or sequence number to prevent replay and downgrade.
7. **Manage keys:** protect, authorize, rotate, revoke, and retain evidence.
8. **Test both success and failure paths:** modified data, fake digests, expired certificates, wrong identities, invalid signatures, revoked keys, and unavailable status services.

Hash functions help identify data through a digest; digital signatures protect the relationship between data and a private key; digital certificates help verify which identity and purpose a public key is bound to along a trust chain. When properly combined with checks for validity, revocation, version, and key management, these mechanisms form the foundation for detecting data tampering and authenticating origins in secure systems.
