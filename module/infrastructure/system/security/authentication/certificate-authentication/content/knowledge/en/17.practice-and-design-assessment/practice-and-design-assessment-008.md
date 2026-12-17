# Reading CSRs, Certificates, and CA Chains with OpenSSL

In certificate-based authentication workflows, operators often need to inspect a Certificate Signing Request (CSR), an issued CA certificate, and the accompanying certificate chain. Reading the fields properly identifies the requested identity, public key, intended usage, validity period, issuer, and CA constraints. Verifying the chain determines whether a leaf certificate can be trusted under a specific trust anchor and policy.

OpenSSL provides command-line tools to decode CSR structures, X.509 certificates, and CA bundles, and to verify signatures, certificate paths, purposes, and hostnames. Distinguish inspection commands from verification commands: reading Subject or Issuer does not prove a certificate is valid; seeing a CA chain in a file does not prove that chain is trusted.

This lesson belongs to module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chapter `Practice and Design Assessment`. The content focuses on reading CSRs, certificates, and CA chains with OpenSSL in PKI/TLS operations, following general security principles independent of programming language and deployment platform.

After this lesson, learners can:

- Distinguish CSRs, leaf certificates, intermediate CA certificates, and trust anchors.
- Recognize PEM, DER, and common bundle formats.
- Read Subject, SAN, public key, signature, validity, Key Usage, and EKU.
- Verify CSR signatures and compare the public key in a CSR against the issued certificate.
- Read CA details, Basic Constraints, Name Constraints, SKI, and AKI.
- Use `openssl verify` to verify path, hostname, and certificate purpose.
- Interpret common errors without arbitrarily widening trust stores.
- Capture inspection results safely without exposing private keys or authentication secrets.

## 1. Distinguishing CSRs, Certificates, and CA Chains

Files in a PKI workflow serve different roles:

| Artifact | Primary Contents | Role |
|---|---|---|
| CSR (Certificate Signing Request) | Requested Subject, public key, attributes/extensions, signature by CSR creator | Submit request for CA issuance consideration |
| Leaf certificate (end-entity) | Identity, public key, issuer, validity, extensions, and CA signature | Represents a user, device, workload, or server |
| Intermediate CA certificate | CA identity, public key, issuance privileges, and higher CA signature | Links leaf certificate to higher-level CAs |
| Root CA certificate | Root CA's certificate, typically self-signed | May be configured as a trust anchor |
| CRL or OCSP response | Certificate revocation status | Indicates whether certificate remains acceptable or has been revoked |
| CA bundle | One or more CA certificates packaged in a single file | Supplies certificates needed for path building or configuration |

A CSR is not yet a certificate and has not been validated by a CA. The signature in a CSR proves the creator can use the private key matching the embedded public key. It does not by itself prove the requester is authorized to represent the DNS name, organization, user, or workload listed in Subject/SAN.

A leaf certificate is issued by the CA after the CA applies identity verification workflows and profiles. The CA may accept, strip, or modify extensions requested in the CSR. Therefore, inspect the issued certificate itself—never infer final contents solely from the CSR.

A CA chain is a verification path from the leaf certificate through intermediate CAs to a trust anchor configured by the verifier. Having a root certificate in the same directory or same bundle does not automatically make that root trusted. Trust anchors must be distributed and accepted via an independent governance process.

## 2. Preparing the OpenSSL Environment and Identifying Formats

Commands in this lesson use the OpenSSL CLI. They can run in any shell with OpenSSL installed; OpenSSL command syntax is consistent across supported platforms, while file paths and comparison utilities may vary by shell.

Check version:

~~~bash
openssl version -a
~~~

The output identifies the version, build configuration, and config directory used by the command. When two machines yield different verification outcomes, compare OpenSSL versions, providers, trust stores, configurations, and system time.

### PEM and DER

PEM is a Base64-encoded text representation with header/footer markers, e.g.:

~~~text
-----BEGIN CERTIFICATE-----
...
-----END CERTIFICATE-----
~~~

PEM CSRs typically carry `BEGIN CERTIFICATE REQUEST` or `BEGIN NEW CERTIFICATE REQUEST` markers. DER is a binary format without text markers. File extensions like `.pem`, `.crt`, `.cer`, or `.der` are insufficient to guarantee content format; confirm the actual format or test reading with the right parameters.

For a PEM CSR:

~~~bash
openssl req -in service.csr.pem -noout -text
~~~

For a DER CSR:

~~~bash
openssl req -inform DER -in service.csr.der -noout -text
~~~

For a PEM certificate:

~~~bash
openssl x509 -in service.crt.pem -noout -text
~~~

For a DER certificate:

~~~bash
openssl x509 -inform DER -in service.crt.der -noout -text
~~~

If OpenSSL reports it cannot read a file, check the format, object type, and encoding before concluding the data is corrupt. `openssl req` reads CSRs; `openssl x509` reads X.509 certificates. Using the wrong subcommand produces parse errors unrelated to cryptographic validity.

### Inspecting Multi-Certificate Bundles

A PEM file can concatenate multiple certificates sequentially. Standard `openssl x509` reads only the first certificate; it does not prove all remaining certificates in the bundle are valid.

To list Subjects and Issuers of certificates in a PEM bundle:

~~~bash
openssl crl2pkcs7 -nocrl -certfile intermediates.pem | openssl pkcs7 -print_certs -noout
~~~

If the input is a PEM or DER PKCS#7 container, extract its certificates with:

~~~bash
openssl pkcs7 -in chain.p7b -print_certs -out chain.pem
openssl pkcs7 -inform DER -in chain.der -print_certs -out chain.pem
~~~

PKCS#7 is a certificate container; it does not define trust anchors. After extraction, verify each certificate and path against an approved trust store.

## 3. Reading a CSR with `openssl req`

A CSR typically contains:

- Requested Subject.
- Public key and key type.
- Requested extensions or attributes, e.g., SAN.
- CSR signature algorithm.
- Signature created by the corresponding private key.

Command to inspect a CSR:

~~~bash
openssl req -in service.csr.pem -noout -text
~~~

Fields to inspect:

| Field | Meaning | Question to Check |
|---|---|---|
| Subject | Identity requested in the CSR | Does it match the organization, unit, or naming convention? |
| Public Key Algorithm | Public key type | Is it within algorithm policy? |
| Public-Key | Key parameters or size | Does it satisfy the current profile? |
| Attributes | Attributes attached to request | Are there unnecessary details or requests? |
| Requested Extensions | Extensions proposed for CA inclusion | Do SAN, Key Usage, EKU match the request? |
| Signature Algorithm | Algorithm used to sign CSR | Is it accepted? |
| Signature | CSR signature | Does it verify? |

### Verifying the CSR Signature

Use:

~~~bash
openssl req -in service.csr.pem -noout -verify
~~~

When the signature is valid, OpenSSL typically prints `Certificate request self-signature verify OK`. If invalid, check whether the file is corrupted, modified, misformatted, or signed with a non-matching key.

This result only verifies the CSR signature. It does not verify that Subject or SAN is accurate, does not verify control over DNS names, and does not prove the CA approved the request. The CA must still execute identity verification and issuance policies.

### Reading Requested SANs

If a CSR requests Subject Alternative Names, `Requested Extensions` displays identifier types such as DNS or URI. For example:

~~~text
Requested Extensions:
    X509v3 Subject Alternative Name:
        DNS:api.example.test, DNS:api-internal.example.test
~~~

Cross-check values against the request record and authoritative verification sources. Never issue certificates for every name simply because it appears in the CSR. A requester could place names outside their control inside the CSR.

### Inspecting the Public Key in a CSR

Export the public key to a file:

~~~bash
openssl req -in service.csr.pem -pubkey -noout -out csr-public.pem
~~~

Inspect public key details:

~~~bash
openssl pkey -pubin -in csr-public.pem -text -noout
~~~

Verify key type, parameters, and size against the applicable profile. You do not need—and should not ask for—the private key to inspect a CSR.

## 4. Comparing Public Keys Between CSR and Issued Certificate

After CA issuance, confirm the certificate contains the exact public key requested or approved. This step catches wrong files, mismatched requests, or swapped certificates.

Extract public key from CSR:

~~~bash
openssl req -in service.csr.pem -pubkey -noout -out csr-public.pem
~~~

Extract public key from certificate:

~~~bash
openssl x509 -in service.crt.pem -pubkey -noout -out cert-public.pem
~~~

Normalize public keys to DER and compute SHA-256 digests:

~~~bash
openssl pkey -pubin -in csr-public.pem -outform DER | openssl dgst -sha256
openssl pkey -pubin -in cert-public.pem -outform DER | openssl dgst -sha256
~~~

Both digests must be identical if the certificate was issued for the CSR's public key. If they differ, halt deployment and investigate the link between CSR, request record, and certificate.

Matching public keys do not prove the certificate was issued with the right identity or purpose. You must still verify SAN, issuer, validity, extensions, chain, and revocation status.

## 5. Reading X.509 Certificates with `openssl x509`

Full display command:

~~~bash
openssl x509 -in service.crt.pem -noout -text
~~~

This decodes the certificate structure so operators can read its fields. It does not automatically verify the trust chain or hostname.

Quickly view key fields:

~~~bash
openssl x509 -in service.crt.pem -noout -subject -issuer -serial -dates -fingerprint -sha256
~~~

| Field | Meaning | How to Evaluate |
|---|---|---|
| Version | X.509 structure version | Check certificate matches expected profile |
| Serial Number | Serial assigned by issuer | Use to identify and query status |
| Signature Algorithm | CA signing algorithm used at issuance | Compare against algorithm policy |
| Issuer | Direct issuing CA | Match against expected path and issuer |
| Validity | notBefore and notAfter | Check validity against trustworthy time |
| Subject | Subject name | Check against profile; never assume unique identifier |
| Subject Public Key Info | Algorithm and public key | Verify key type, parameters, and strength |
| Extensions | SAN, KU, EKU, constraints, policies... | Evaluate per purpose and policy |
| Fingerprint | Digest of entire certificate | Use to cross-check exact artifact and audit |

### Subject and Issuer

Subject describes the entity represented by the certificate. Issuer describes the CA that signed and issued it. For an intermediate CA certificate, the child CA's Subject typically corresponds to the Issuer in certificates it issues. However, comparing Subject/Issuer names alone does not verify signatures or issuance authority; you must verify the path.

### Serial Number and Fingerprint

A serial number is meaningful within an issuer's scope and is used to look up certificates, CRLs, or status. A fingerprint uniquely identifies a specific certificate artifact by digest. Both values are valuable in auditing, investigations, and verifying deployments.

The fingerprint changes when a certificate is reissued, even if identity and public key stay unchanged. Never use a fingerprint as a long-term principal if the goal is maintaining identity across renewals.

### Validity Period

A certificate carries its validity window in `notBefore` and `notAfter`. Quick check:

~~~bash
openssl x509 -in service.crt.pem -noout -dates
~~~

Check whether a certificate expires within the next 30 days:

~~~bash
openssl x509 -in service.crt.pem -noout -checkend 2592000
~~~

`-checkend` returns different exit codes depending on the result; check exit status in automated workflows. This command focuses only on expiration time and does not replace verifying the full path, `notBefore`, or revocation status.

## 6. Reading SAN, Key Usage, and Extended Key Usage

Extensions typically govern what a certificate may be used for and which identifiers it represents.

### Subject Alternative Name (SAN)

SAN can hold multiple GeneralName types:

- DNS name for servers or services.
- IP address for endpoints identified by IP.
- URI for workloads or profile-defined identifiers.
- Email address in certain profiles.
- Other identifier types per PKI conventions.

Clients authenticating servers must match the target name against the corresponding SAN type. For hostnames, check DNS SAN; for IP addresses, check IP SAN. Never arbitrarily match strings across different identifier types.

### Key Usage

Key Usage restricts cryptographic operations the key is allowed to perform. Common bits include:

| Bit | General Meaning |
|---|---|
| digitalSignature | Create digital signatures |
| keyEncipherment | Key encryption in profile-permitted mechanisms |
| keyAgreement | Key agreement |
| keyCertSign | Sign CA certificates |
| cRLSign | Sign CRLs |
| contentCommitment | Specialized signing purposes |

Do not infer that having `digitalSignature` permits a certificate for every protocol or signature type. Cross-check both profile and intended usage.

### Extended Key Usage (EKU)

EKU restricts application-level purposes, for example:

| EKU | Purpose |
|---|---|
| serverAuth | TLS server authentication |
| clientAuth | TLS client authentication |
| codeSigning | Code signing |
| emailProtection | Email protection |
| timeStamping | Time-stamping services |
| OCSPSigning | Sign OCSP responses |

A certificate with only `clientAuth` is not implicitly suitable as a `serverAuth` certificate. When both Key Usage and EKU are present, intended usage must satisfy both sets of constraints.

### Inspecting Extensions

Use `-text` to view all extensions:

~~~bash
openssl x509 -in service.crt.pem -noout -text
~~~

Pay attention to:
- Basic Constraints: whether the certificate is a CA.
- Name Constraints: namespaces the CA is authorized to certify.
- Key Usage and EKU: intended purposes.
- Certificate Policies: profile or issuance policy.
- Subject Key Identifier (SKI): identifier of the certificate's key.
- Authority Key Identifier (AKI): identifier linking to the issuer's key.
- Critical extensions: verifiers must understand and process critical extensions per standard.

Never treat an extension's mere presence as sufficient proof. Confirm whether the profile mandates specific values and whether the CA had authority to assert them.

## 7. Reading CA Certificates and CA Bundles

CA certificates require careful inspection because they govern issuance authority along the path.

Inspect a CA certificate:

~~~bash
openssl x509 -in intermediate-ca.pem -noout -text
~~~

Key fields:

- Subject and Issuer to understand the CA's position in the path.
- Basic Constraints with `CA:TRUE` confirming CA status.
- Path Length Constraint if present to bound subordinate CA tiers.
- Key Usage typically requiring `keyCertSign`; if signing CRLs, possibly `cRLSign`.
- Name Constraints restricting namespaces.
- SKI and AKI assisting path building.
- Validity period and signature algorithm.

A certificate whose name contains "Root CA" or "Intermediate CA" does not prove CA authority. Check Basic Constraints, Key Usage, path, and trust policy.

### Root CA and Trust Anchors

Root certificates are typically self-signed, but self-verification of a signature does not make a root automatically trustworthy. Verifiers must obtain root CAs via approved administrative channels and configure them as trust anchors.

Never extract a root certificate from an unknown bundle and add it directly to a trust store. Altering trust anchors alters trust domains and must be governed.

### Intermediate CA

Intermediate CAs link leaf certificates to higher-level CAs. Servers typically send the leaf certificate and required intermediates; roots normally do not need to be sent because clients hold their own trust anchors.

In OpenSSL checks, files containing intermediates are passed via `-untrusted`. Intermediates assist path building, but never become trust anchors simply by appearing in that file.

### Listing a CA Bundle

For a PEM bundle containing multiple certificates:

~~~bash
openssl crl2pkcs7 -nocrl -certfile ca-bundle.pem | openssl pkcs7 -print_certs -noout
~~~

Compare Subject and Issuer to see how certificates may link. Afterward, still verify signatures and paths. Bundle ordering or filenames never prove issuance relationships.

## 8. Verifying Paths with `openssl verify`

This is a key step to test whether a leaf certificate builds a path to the designated trust anchor.

Assume you have:
- `server.crt.pem`: server certificate.
- `intermediates.pem`: one or more intermediate CAs.
- `root-ca.pem`: root CA approved as trust anchor.

Verification command:

~~~bash
openssl verify -verbose -show_chain -CAfile root-ca.pem -untrusted intermediates.pem -purpose sslserver -verify_hostname api.example.test server.crt.pem
~~~

Parameter meanings:

| Parameter | Role |
|---|---|
| verify | Execute certificate verification |
| verbose | Print additional diagnostic output |
| show_chain | Display constructed path if supported by version |
| CAfile | Supply trust anchor or designated trusted certificates |
| untrusted | Supply intermediates for path building |
| purpose sslserver | Check suitability for server authentication |
| verify_hostname | Check expected DNS name |
| server.crt.pem | Leaf certificate to verify |

A passing result typically looks like:

~~~text
server.crt.pem: OK
~~~

If your OpenSSL version lacks `-show_chain`, omit that flag while keeping verification intact. Never remove `-verify_hostname` or `-purpose` just to force the command to return OK.

### Verifying Client Certificates

For mTLS client certificates:

~~~bash
openssl verify -verbose -CAfile root-ca.pem -untrusted intermediates.pem -purpose sslclient client.crt.pem
~~~

This checks path and client purpose. Mapping the client certificate to a user or workload remains a separate application step; `openssl verify` does not determine internal principals or access rights.

### Verifying IP Hostnames

If an endpoint is identified by IP address, use `-verify_ip` instead of `-verify_hostname`:

~~~bash
openssl verify -CAfile root-ca.pem -untrusted intermediates.pem -purpose sslserver -verify_ip 192.0.2.10 server.crt.pem
~~~

The certificate must contain a matching IP SAN. A DNS SAN holding an IP-like string is not equivalent to an IP SAN.

## 9. Understanding Paths and the Role of Each Certificate

Example path:

~~~text
Server certificate
       |
       | signed by
       v
Intermediate CA 2
       |
       | signed by
       v
Intermediate CA 1
       |
       | signed by
       v
Root CA (configured trust anchor)
~~~

Every certificate in the path must satisfy applicable conditions:

- Child certificate signature verifies using the matching issuer's public key.
- Intermediate CA certificates hold issuance authority per Basic Constraints and Key Usage.
- Name Constraints and path length are respected.
- Validity and revocation status meet policy.
- Algorithms and keys meet policy.
- Path terminates at a trust anchor accepted by the verifier.

### Issuer and Subject

In a normal path, a child's Issuer relates to the signing CA's Subject. However, matching names do not prove identical keys or CAs. Check AKI/SKI, signatures, and run path verification.

### Cross-Signed CAs

An intermediate CA may have multiple certificates signed by different higher-level CAs. Consequently, multiple candidate paths can exist. OpenSSL may choose a path depending on the trust store and supplied certificates.

Use `-show_chain` when available to see the constructed path. If a path terminates at an unintended trust anchor, adjust trust sources and intermediate certificates per approved policy. Never add broader CAs just to force verification to pass.

### Root Absent from Server-Sent Chain

It is normal for a server not to send the root. Clients must hold trust anchors independently. If an intermediate is missing, clients may fail to build a path; supply the right intermediate rather than sending the root.

## 10. Checking CRLs and Revocation Status

Inspect a CRL:

~~~bash
openssl crl -in issuer.crl.pem -noout -text
~~~

Check:
- CRL Issuer.
- This Update and Next Update.
- CRL signature.
- Revoked serial numbers.
- Revocation reasons if present.
- Whether the CRL matches the issuing CA of the certificate being checked.

You can instruct OpenSSL to check CRLs during verification:

~~~bash
openssl verify -crl_check -CRLfile issuer.crl.pem -CAfile root-ca.pem -untrusted intermediates.pem server.crt.pem
~~~

This command requires a CRL matching the checked certificate's issuer. For multi-tier paths, CRL policy and data must cover involved CAs; `-crl_check_all` requires CRLs for every certificate in the path. Never enable CRL checks without supplying accurate, fresh CRL sources.

The OpenSSL CLI alone does not cover every operational requirement for OCSP or status policies. If the system uses OCSP, verify responder, response signature, CertID, validity, and `unknown` handling under dedicated policy. Never treat responder errors or `unknown` status as `good`.

## 11. Interpreting Common OpenSSL Errors

| Message or Symptom | Possible Cause | Inspection Direction |
|---|---|---|
| unable to get local issuer certificate | Missing intermediate or matching trust anchor | Check issuer, intermediate file, and CAfile |
| unable to verify the first certificate | Could not build path from leaf | Check chain, intermediates, and trust anchor |
| self-signed certificate in certificate chain | Path contains untrusted self-signed CA or wrong chain config | Verify approved root and CAfile |
| certificate has expired | A certificate in the path expired | Check notAfter and clock |
| certificate is not yet valid | notBefore in future or wrong clock | Compare system time and certificate |
| hostname mismatch | SAN mismatches requested hostname | Check target name and issue/select right cert |
| unsuitable certificate purpose | EKU or profile mismatch | Check purpose, KU, and EKU |
| certificate signature failure | Signature fails or mismatched cert/issuer | Check chain, files, and issuer public key |
| invalid CA certificate | CA certificate violates CA constraints | Check Basic Constraints, Key Usage, and path |
| path length constraint exceeded | Path exceeds subordinate CA depth limit | Check pathlen and PKI structure |
| name constraint violation | Name in cert falls outside CA's allowed namespace | Check Name Constraints and issuance profile |
| certificate revoked | Revocation status confirms revocation | Stop accepting and handle reissuance per workflow |
| unable to get certificate CRL | Missing or unreadable required CRL | Check CRL issuer, format, and configuration |

Messages vary by OpenSSL version and verification context. Use full output, error depth, involved certificates, and command flags to diagnose. Never fix by dumping all CAs into trust stores or skipping checks.

### Reading Depth in Chain Errors

Depth typically indicates certificate position during path building, with the leaf at depth 0 and higher CAs at subsequent depths. An error at depth 0 may relate directly to the leaf; errors at higher depths may involve intermediate CAs or trust anchors. Cross-check issuers and the actual chain rather than relying solely on depth numbers.

## 12. Workflow for Auditing a Certificate Issuance Package

Suppose you receive three files: a CSR from the requester, a CA-issued certificate, and a CA bundle. Proceed in order:

1. **Confirm right files and formats.** Determine PEM/DER for CSR and cert, and what certificates the bundle holds.
2. **Read the CSR.** Check Subject, public key, SAN, and requested extensions.
3. **Verify CSR signature.** Use `openssl req -verify`; if it fails, stop issuance until resolved.
4. **Cross-check request.** Confirm name, namespace, subject type, and purpose are approved.
5. **Read issued certificate.** Check Subject, Issuer, SAN, serial, validity, public key, KU, EKU, and policy.
6. **Compare public keys.** Compare public key digests between CSR and certificate.
7. **Read CA bundle.** List Subject/Issuer; identify intermediates and root from trusted sources.
8. **Verify chain.** Use the approved trust anchor and exact intermediates.
9. **Verify purpose and hostname.** Use `-purpose` with `-verify_hostname` or `-verify_ip` by role.
10. **Check status.** Inspect CRL/OCSP and validity per policy.
11. **Record results.** Save commands, OpenSSL version, fingerprint, timestamp, trust source, and conclusion.
12. **Approve deployment.** Deploy only when identity, purpose, chain, and status pass.

Flow:

~~~text
CSR
 |-- read Subject / SAN / public key
 |-- verify CSR signature
 |-- check request authority
 |
 v
CA-issued certificate
 |-- read extensions / validity / issuer
 |-- match public key against CSR
 |
 v
CA bundle and trust anchor
 |-- identify intermediates/root
 |-- verify chain + purpose + hostname
 |
 v
Check status and policy
 |
 v
Conclusion: accept / reject / require more evidence
~~~

## 13. Practical Scenarios

### Scenario A: CSR Has Right SAN but Certificate Lacks SAN

The CSR requests `api.example.test`, yet the CA-issued certificate lacks that SAN. Reading the CSR shows the original request, while reading the certificate reveals the different actual result.

Conclusion: never use a CSR to assert the issued certificate carries that SAN. Check the CA profile, request record, and final certificate; ask the CA to reissue properly if an omission is confirmed.

### Scenario B: Valid CSR Signature but Unauthorized Name

`openssl req -verify` succeeds, yet the CSR requests a hostname outside the requester's administrative control.

Conclusion: the signature only proves possession of the private key. The CA must verify name control and identity per policy prior to issuance.

### Scenario C: Chain Missing Intermediate

The leaf certificate's Issuer matches an intermediate CA, yet verify reports unable to get local issuer certificate.

Conclusion: check whether the intermediate was supplied in `-untrusted` or in server config. Never add arbitrary leaves or intermediates to the trust store as a substitute for path building.

### Scenario D: Valid Chain but Wrong Hostname

`openssl verify` passes if checking only trust without hostname requirements. When `-verify_hostname api.example.test` is added, the command fails.

Conclusion: signature and chain alone cannot authenticate an endpoint. Target identity must be verified; fix the hostname or issue a certificate with matching SAN.

### Scenario E: Right Chain but Wrong EKU

The certificate was issued by a trusted CA, yet EKU contains only `clientAuth` while the system expects `serverAuth`.

Conclusion: verifying with `-purpose sslserver` catches the purpose mismatch. Request issuance under the right profile; never drop purpose verification.

### Scenario F: Root Certificate Present in Bundle but Unapproved

A bundle from an unverified source contains a self-signed root. The root's signature self-verifies, yet the organization has not approved it as a trust anchor.

Conclusion: do not use an unverified bundle as a trusted CAfile. Obtain trust anchors from verified governance sources and verify chains against them.

## 14. Checklist for Reviewing CSR, Certificate, and CA Chain

Before accepting an artifact package, answer:

1. Is the file a CSR, X.509 certificate, CA bundle, or PKCS#7 container?
2. Is the actual encoding PEM or DER?
3. Does the CSR carry Subject and SAN matching the request record?
4. Does the CSR signature verify?
5. Is the requester authorized to represent the identifiers in the CSR?
6. Does the public key in the certificate match the public key in the CSR?
7. Do Issuer and serial number match issuance records?
8. Are `notBefore`/`notAfter` valid under trustworthy time?
9. Does SAN match the required hostname or identifier?
10. Do Key Usage and EKU match the intended purpose?
11. Do intermediate CAs have proper Basic Constraints, Key Usage, and constraints?
12. Is the root used an approved trust anchor?
13. Does the chain build to that trust anchor?
14. Are Name Constraints and path length respected?
15. Is revocation status checked per policy?
16. Are OpenSSL version and trust config documented?
17. Are results archived safely using fingerprints and secure logs?
18. Did you avoid exporting private keys or logging secrets?

## 15. Practical Testing

Use the following matrix to evaluate reading and verification skills:

| Test Case | Input or Change | Expected Result |
|---|---|---|
| Valid PEM CSR | CSR with valid signature | `req -verify` succeeds |
| Tampered CSR | Modify CSR contents keeping old signature | Signature verification fails |
| DER CSR | Binary CSR read with `-inform DER` | Parses properly when format is truly DER |
| CSR requesting unauthorized name | Unverified SAN ownership | Signature may verify, yet request is rejected by CA |
| PEM Certificate | Valid X.509 PEM file | `x509 -text` displays fields |
| DER Certificate | Valid X.509 DER file | Reads cleanly with `-inform DER` |
| Matching public key | Certificate issued for CSR key | Public key digests match |
| Mismatched public key | Certificate belongs to another CSR | Digests differ; halt deployment and investigate |
| Right SAN | DNS SAN matches target name | Hostname verification succeeds if other checks pass |
| Wrong SAN | DNS SAN mismatches | `-verify_hostname` fails |
| Right IP SAN | Matching `iPAddress` SAN present | `-verify_ip` succeeds if chain and policy pass |
| Wrong EKU | Client cert used for server | Purpose verification rejects |
| Missing intermediate | Required intermediate CA omitted | Chain verification fails |
| Untrusted root | Root absent from approved trust source | Verification fails |
| Name Constraints violated | Leaf falls outside allowed namespace | Path verification fails |
| Expired certificate | notAfter in the past | Verification fails |
| Revoked certificate | Valid CRL lists serial | Revocation check rejects |
| Stale CRL | CRL past Next Update | Not treated as fresh status; handled per policy |
| Multi-cert bundle | File containing multiple PEM certificates | Enumerates and identifies each certificate |
| Cross-signed CA | Multiple candidate paths exist | Verifies path to selected trust anchor |
| Wrong file type | Using `x509` to read a CSR | Parse fails; use right subcommand |
| Different OpenSSL versions | An option unsupported | Record version and use compatible flags while keeping mandatory checks |

Test records must specify input files, certificate fingerprints, OpenSSL version, executed commands, used trust anchor, and outcomes. Never store private keys or authentication secrets in reports.

## Conclusion

OpenSSL helps inspect and verify CSRs, X.509 certificates, and CA bundles, yet each command answers a distinct question. `openssl req` reads CSRs and verifies request signatures; `openssl x509` decodes certificate fields; `openssl crl2pkcs7` and `openssl pkcs7` list or extract certificates from bundles; `openssl verify` validates path, purpose, and identity per supplied flags.

A proper workflow verifies the CSR signature, validates requested identities and extensions, inspects the issued certificate, matches public keys, identifies intermediates and trust anchors, and verifies the chain with the right hostname or purpose. Reading Subject/Issuer or seeing a root in a bundle does not establish trust. Trust anchors must come from approved sources, revocation status must be evaluated per policy, and all operations must avoid exposing private keys.
