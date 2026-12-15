# Certificate Chain

A certificate chain is a path of multiple X.509 digital certificates linked together by the signatures of Certificate Authorities (CAs). This path allows a recipient to verify whether the public key in an end-entity certificate has been attested by a CA that the recipient trusts.

Within the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, certificate chains connect cryptographic key management to PKI and digital signatures. The CA private key used to sign certificates must be protected throughout its lifecycle; public certificates carry public keys and identifying information to the systems that perform verification. Understanding certificate chains helps distinguish a valid signature from an identity that is actually trusted.

## 1. What Problem Does a Certificate Chain Solve?

A digital certificate typically binds an identity to a public key. For instance, a server certificate may confirm that a public key is used for the domain `shop.example.com`. The CA issues the certificate by signing the certificate data with the CA's private key. The recipient uses the CA's corresponding public key to verify the signature.

In practice, end devices are not pre-configured with the public keys of every CA that might issue certificates for every service. Instead, systems use a hierarchy:

- **Root CA** is the trust anchor installed and managed by the operating system, browser, or application.
- **Intermediate CA** is certified by a higher-level CA and used to issue certificates to lower-level CAs or end entities.
- **End-entity certificate** (also called a leaf certificate) is issued to a server, user, device, or service. This certificate usually holds the public key directly used by the application.

Example of a common path:

```mermaid
flowchart TD
    R[Root CA\nTrust anchor] -->|signs certificate| I[Intermediate CA]
    I -->|signs certificate| L[Leaf certificate\nshop.example.com]
    L --> A[Application verifies identity\nshop.example.com]
```

The application starts at the server certificate, verifies the Intermediate CA's signature, continues verifying the Intermediate CA certificate using the Root CA's public key, and checks whether that Root CA is in its configured set of trust anchors. The trust anchor set is distributed through a trusted administrative channel; a root certificate being self-signed does not automatically make it trustworthy.

A certificate chain solves the problem of **building a trust path**. It does not by itself prove that the server is operating securely, that the private key has not been exposed, or that application content is trustworthy. Those require separate controls.

## 2. Role of Each Certificate Type

| Component | Role | Protection and Usage |
|---|---|---|
| Root CA | Trust anchor at the start of the path | Private key is typically kept offline or in an HSM with very restricted access; root certificate is deployed via a governed trust store |
| Intermediate CA | Issues certificates beneath the root or a higher-level intermediate | Private key must be protected by an appropriate HSM/KMS, with signing authorization and logging; can be revoked or replaced without replacing the root in all cases |
| Leaf certificate | Binds a public key to a specific server, user, or device | Corresponding private key is held by the using subject; certificate is installed on the service and renewed before expiration |

Root CAs do not normally sign server certificates in bulk directly. Using intermediate CAs limits the scope of use for each signing key, separates environments or operational units, and allows replacing an intermediate CA if an incident occurs. In return, each intermediate tier adds another link that must be verified.

## 3. How Certificates Link Together

Suppose there are three certificates:

1. `root-ca.pem`: the Root CA certificate installed in the trust store.
2. `intermediate-ca.pem`: the Intermediate CA certificate issued by the Root CA.
3. `server.pem`: the server certificate issued by the Intermediate CA.

The `server.pem` certificate contains the server's public key and the Intermediate CA's signature over the certificate data. The `intermediate-ca.pem` certificate contains the Intermediate CA's public key and the Root CA's signature. During verification, the system uses the public key in the parent certificate to verify the signature on the subordinate certificate.

The `Issuer` and `Subject` fields help locate candidate issuers. `Authority Key Identifier` (AKI) and `Subject Key Identifier` (SKI) can assist in matching the right issuing key and issued key. However, an issuer name matching a subject name or matching AKI/SKI is **not sufficient** to prove a valid path. The verifier must still verify the signature and certificate constraints.

Every certificate in the path must be checked according to its role. An Intermediate CA must be permitted to act as a CA; a leaf certificate cannot turn itself into a CA simply by having a valid signature.

## 4. Important X.509 Fields When Verifying a Chain

| Field or Extension | Meaning During Verification |
|---|---|
| `Subject` | Entity described by the certificate; for server TLS, DNS names must be checked in SAN |
| `Issuer` | CA declared as the issuer of the certificate |
| `Subject Public Key Info` | Algorithm and public key bound to the subject by the certificate |
| `Validity` (`Not Before`, `Not After`) | Time window during which the certificate is valid |
| `Basic Constraints` | Indicates whether the certificate is a CA (`CA:TRUE`) and may set `pathLenConstraint` |
| `Key Usage` | Restricts key usage purposes, such as `keyCertSign` for certificate signing keys |
| `Extended Key Usage` (EKU) | Restricts higher-level purposes, such as `serverAuth` or `clientAuth` |
| `Subject Alternative Name` (SAN) | Contains DNS names, IP addresses, or other identifiers to match against the connection target |
| `Authority Key Identifier` / `Subject Key Identifier` | Assists in identifying issuer and subject keys when building the path |
| `Name Constraints` | Restricts the namespaces an intermediate CA is permitted to issue certificates for |
| `Certificate Policies` | Expresses certificate policies that may be enforced by the verifier |
| `CRL Distribution Points` / `Authority Information Access` | May provide CRL locations, OCSP responders, or issuer certificate info |

For intermediate CAs, `Basic Constraints` must permit CA usage and `Key Usage` must permit certificate signing. `pathLenConstraint`, if present, limits the number of non-self-issued intermediate CAs allowed beneath that CA in the path. Extensions flagged `critical` that the verifier does not understand must cause the certificate to be rejected under X.509 rules.

For TLS server certificates, systems typically verify that the SAN contains the target hostname and that EKU permits `serverAuth`. Names in `Common Name` should not be used as a substitute for SAN checking in modern implementations.

## 5. Verification Workflow for a Certificate Chain

A certificate verifier needs to perform the following logical steps. Implementation details may vary across operating systems, TLS libraries, and application policies.

1. **Receive the leaf certificate and intermediate certificates.** The end-entity certificate is the starting point. Intermediate certificates may be sent by the server or retrieved from configured sources.
2. **Locate the matching issuer for each certificate.** Use issuer/subject details and key identifiers to find the parent certificate capable of signing the current certificate.
3. **Verify signatures.** Use the issuer's public key to verify the signature on the subordinate certificate. If the signature fails or cannot be verified, that path is invalid.
4. **Continue to a trust anchor.** Repeat finding issuers and checking signatures until the path terminates at a trust anchor trusted by the verifier.
5. **Check validity periods.** Certificates in the path must be valid at the verification time according to applicable policy.
6. **Check CA constraints and intended usage.** Verify `Basic Constraints`, `Key Usage`, EKU, path length, name constraints, and required policies.
7. **Check target identity.** For TLS, the hostname or IP requested by the application must match the leaf certificate's SAN.
8. **Enforce algorithm policy.** Reject signature algorithms, key sizes, or cryptographic parameters no longer permitted by policy.
9. **Check revocation status when required by policy.** CRL or OCSP may be used; behavior when status cannot be queried must be explicitly defined.

Verification results are meaningful only within a specific context: which trust store was used, at what time, for what purpose, and under which policy. The same chain might be accepted on one device and rejected on another if their trust stores or policies differ.

### Signature Verification vs. Identity Verification

A valid signature indicates that the certificate data was signed by the private key corresponding to the issuer's public key. To conclude that the certificate represents the intended server, the application must also check the path to a trust anchor, validity, usage purpose, and the name in SAN. A "certificate signature is valid" message should not be treated as a complete conclusion that a connection is secure.

## 6. Certificate Chains in TLS

When establishing an HTTPS connection, the server sends the leaf certificate and typically includes the intermediate certificates needed for the client to build the path. The order usually starts with the leaf certificate, followed by the intermediate that issued the leaf, and then higher-level intermediates. The root certificate is normally omitted because the client must already hold an independent trust anchor in its trust store.

```mermaid
sequenceDiagram
    participant C as TLS client
    participant S as TLS server
    C->>S: ClientHello
    S-->>C: ServerHello and EncryptedExtensions
    S-->>C: Certificate: leaf + intermediate(s)
    C->>C: Build and validate path to trust anchor
    C->>C: Verify SAN, validity, purpose, and policy
    S-->>C: Prove private key possession per TLS handshake
    C->>S: Complete handshake if verification succeeds
```

The certificate contains the public key along with identifying details and the issuer's signature; the server's private key is never sent over the network. In TLS 1.3, the server proves possession of the private key via a signature in the `CertificateVerify` message. Chain verification validates the binding between identity and public key; the proof-of-possession step confirms the connecting peer has authority to use the corresponding private key.

If the server omits an intermediate certificate, some clients may locate the issuer via AIA information or configured sources, but this behavior is inconsistent and may fail in network-restricted environments. Therefore, servers should send all required intermediates. Servers generally do not need to send the root certificate because sending a root does not make the client automatically trust it.

## 7. Trust Stores, Root Certificates, and Cross-Signing

A trust store is the collection of trust anchors accepted by a system. It may be managed by the operating system, browser, Java runtime, device, or application. An application may use its own trust store, so a certificate working in a browser does not guarantee it will work in a Java service or container.

A root certificate is typically self-signed, but its trusted status comes from being installed and governed in a trust store. If a user manually adds an untrusted root to a trust store, they have altered the system's trust boundary. Do not import root certificates from unverified sources or bypass warnings merely to make a connection succeed.

**Cross-signing** occurs when a CA or CA public key is certified through multiple different issuer certificates—for instance, an intermediate having certificates signed by two different roots. This can produce multiple structurally valid paths. The path builder selects a path based on available certificates, trust anchors, and local policy. A path may succeed on a system holding root A while failing on a system trusting only root B if the appropriate cross-signed certificates are missing.

Therefore, when troubleshooting chain errors, inspect the actual trust store of the process, the intermediates sent, the path chosen by the library, and the runtime's policies. Adding a root to a trust store is a significant security change, not a default troubleshooting step.

## 8. Certificate Revocation and Key Incidents

A certificate may need to be revoked prior to its expiration date if its private key is exposed, the CA misissued the certificate, the subject is no longer authorized to use the certificate, or another security event occurs. Two common mechanisms are:

- **CRL (Certificate Revocation List):** the CA publishes a list of revoked certificates. Clients download and inspect the list per policy.
- **OCSP (Online Certificate Status Protocol):** clients query an OCSP service for the status of a specific certificate. OCSP stapling allows the server to attach a signed OCSP response to reduce direct client queries.

Not all applications check revocation the same way. Some environments may allow connections to proceed when CRL/OCSP cannot be queried (soft fail); others may reject (hard fail). Policies must balance availability against required assurance and should be tested under network failure conditions.

Revoking a leaf certificate does not automatically replace the private key. If a private key is exposed, remediation typically requires generating a new key pair, requesting the CA to issue a new certificate, deploying the new certificate, and revoking the old certificate. If an intermediate CA key is compromised, the blast radius is much larger: issued certificates must be evaluated, the intermediate revoked or replaced, dependent chains updated, and trust stores updated if necessary.

## 9. Relating Certificate Chains to KMS and HSM

Certificate chains depend on CA signing keys. Therefore, managing CA private keys is a vital part of cryptographic key management:

- Keep Root CA private keys in tightly controlled environments; many organizations only bring root keys into use during approved signing ceremonies.
- Use HSMs or appropriately controlled key management services to restrict exporting CA private keys and execute signing operations within a protected boundary.
- Separate CA administration, certificate request approval, and infrastructure operation roles; enforce multi-person controls for high-impact operations.
- Log key generation, activation, signing usage, backup, recovery, rotation, access revocation, and key destruction. Logs must contain sufficient detail for investigation without containing private keys or sensitive secrets.
- Plan for cryptoperiods, certificate renewals, and key replacement. Renewing a certificate with the same key pair does not mitigate risk if the private key was exposed.
- Maintain CA key backups and recovery procedures per policy. Losing a root or intermediate key can disrupt issuance and chain operations; recovery must be controlled and audited.

KMS/HSM protects private key operations; it does not replace client-side certificate chain validation. Conversely, a valid chain does not prove the private key is stored securely. These two layers of control complement each other.

## 10. Practical Inspection of Certificate Chains with OpenSSL

The commands below demonstrate inspecting certificates and verifying paths. Three files are needed: `server.pem`, `intermediate-ca.pem`, and `root-ca.pem`. Use certificates from a test environment or a source you are authorized to inspect.

View key details of a leaf certificate:

```bash
openssl x509 -in server.pem -noout \
  -subject -issuer -serial -dates \
  -ext subjectAltName,basicConstraints,keyUsage,extendedKeyUsage
```

Verify a leaf certificate using a supplied root trust anchor and intermediate:

```bash
openssl verify -show_chain \
  -purpose sslserver \
  -verify_hostname shop.example.com \
  -CAfile root-ca.pem \
  -untrusted intermediate-ca.pem \
  server.pem
```

If the chain is valid and the specified conditions are met, OpenSSL returns `server.pem: OK` and may display the constructed path. If it fails, read the error code to identify missing issuers, signature mismatches, expiration, wrong purpose, or hostname mismatch. Results depend on the OpenSSL version, configuration, and verification options.

You can view the chain a TLS server sends during connection:

```bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -showcerts
```

`-showcerts` displays the certificates sent by the server; merely displaying certificates does not confirm the chain passed verification. You must inspect the verification result, trust store, and hostname as well. When testing in real environments, do not pass private keys into commands or share files containing private keys.

## 11. Common Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| `unable to get local issuer certificate` | Missing intermediate or unable to locate matching issuer | Check the chain sent by the server and the issuer of each certificate |
| `self-signed certificate in certificate chain` | Path ends at a root not trusted by the trust store, or CA misconfiguration | Verify root origin and the trust store of the exact process |
| `certificate has expired` or `not yet valid` | Incorrect system clock or certificate outside validity window | Check system clock and `Not Before`/`Not After` |
| Hostname mismatch | SAN does not contain the target hostname or IP | Inspect SAN and actual target name; request certificate issuance with the right name |
| CA certificate invalid | Intermediate lacks `CA:TRUE`, `keyCertSign`, or violates path length/constraints | Check Basic Constraints, Key Usage, and related extensions |
| Unsupported certificate purpose | EKU or Key Usage does not match the application | Check `serverAuth`, `clientAuth`, and verification purpose |
| Certificate revoked | Certificate has been revoked by the CA | Check CRL/OCSP and certificate/key replacement procedures if needed |
| Chain works in browser but fails in app | The two environments use different trust stores, libraries, or policies | Verify trust store configuration and runtime of the failing application |

## 12. Design and Operations Checklist

- [ ] Clearly define trust anchors and trust store distribution sources.
- [ ] Structure Root CA, Intermediate CA, and leaf certificates by usage scope.
- [ ] Protect CA private keys with HSM/KMS, least-privilege access, and approval controls.
- [ ] Verify the signature of every link and confirm the path terminates at an accepted trust anchor.
- [ ] Check validity, Basic Constraints, Key Usage, EKU, SAN, name constraints, and algorithm policies.
- [ ] Configure servers to send the leaf certificate along with required intermediates in the proper order.
- [ ] Define CRL/OCSP policies and behavior when revocation status cannot be queried.
- [ ] Monitor certificate expirations, key rotation schedules, revocation events, and trust store changes.
- [ ] Rehearse incident response for leaf key, intermediate CA key, and root CA key compromises.

A certificate chain establishes a trusted path only when all signatures, constraints, intended purposes, and trust anchors satisfy verification policies. Secure PKI operations therefore require combining application-side certificate validation with infrastructure-side protection, auditing, and lifecycle management of CA private keys.
