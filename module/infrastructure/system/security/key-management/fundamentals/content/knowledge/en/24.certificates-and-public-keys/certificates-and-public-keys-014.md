# Certificate and Private Key Lifecycle

Within the **Certificates and Public Keys** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson covers the lifecycle of digital certificates and private keys from creation through retirement and destruction. A certificate and its private key are closely related yet are not the same asset: a certificate is public data signed by a CA to bind an identity to a public key; a private key is a secret enabling the subject to perform signing, decryption, or authentication operations. Secure management requires tracking both, along with copies, access permissions, and dependent data.

## 1. Two Assets with Coupled Lifecycles

A **certificate** is a CA-signed data structure containing a public key, subject details, issuer, validity period, serial number, usage purposes, and other constraints. A certificate enables other parties to verify which identity a public key belongs to and whether a trusted CA attested it.

A **private key** is the secret part of an asymmetric key pair. The subject uses it to generate digital signatures or perform decryption operations depending on the algorithm and design. The private key must be protected from unauthorized access, copying, and use. The public key can be published; the private key must never be sent to the CA with a CSR and must not be distributed as part of a certificate.

| Component | Nature | Role |
|---|---|---|
| Private key | Secret, strictly controlled | Signs, decrypts, or proves key possession per protocol |
| Public key | Can be published | Verifies signatures or participates in key exchange per algorithm |
| Certificate | Public, CA-signed | Binds public key to identity and restricts usage |
| Certificate chain | Certificates linked by issuer relationship | Enables building a verification path to a trust anchor |
| Trust store | List of trust anchors or trusted configured certificates | Defines trust points an application uses to verify chains |

A private key may exist before a certificate is issued and may continue existing after the certificate expires. Conversely, a certificate can be copied and distributed widely without exposing the private key. Therefore, certificate status cannot be used as a substitute for private key status.

## 2. Overall Lifecycle

The lifecycle typically consists of the following stages:

1. **Planning:** define identity, usage purpose, algorithm, validity period, and policy.
2. **Key generation:** generate the key pair using a secure randomness source and inside an appropriate environment.
3. **Enrollment:** create a CSR, verify identity, and request the CA to issue a certificate.
4. **Issuance:** the CA issues the certificate after verifying the request and enforcing policy.
5. **Provisioning:** bind the certificate to the private key and distribute it to the right service or device.
6. **Active use:** use the private key per granted permissions while validating certificates and chains.
7. **Monitoring:** track expiration, status, storage locations, access permissions, and indicators of key exposure.
8. **Renewal or rotation:** renew the certificate and decide whether to keep the existing key pair or generate a new key pair.
9. **Retirement, revocation, or archival:** stop issuance, revoke the certificate when needed, and retain assets necessary for historical verification or decryption.
10. **Destruction:** destroy the private key and copies when no valid need remains.

Not all key types go through identical stages. TLS server keys, code signing keys, document signing keys, and decryption keys have different purposes and retention requirements. Policies must classify keys before defining backup, rotation, and destruction rules.

## 3. Planning: Defining Purpose and Policy

Before generating a key pair, the certificate owner must determine:

- The identity or service the certificate represents.
- Subject and Subject Alternative Name (SAN), including DNS names, IPs, or URI SANs if applicable.
- Purpose: TLS server, TLS client, code signing, document signing, email, or decryption.
- Algorithm, key length, or elliptic curve approved by policy.
- Where to generate and store the private key: software, HSM, TPM, smart card, or dedicated device.
- Whether the private key is allowed to be exported or must be non-exportable.
- Certificate lifetime, key cryptoperiod, and when renewal begins.
- Who may request, approve, use, back up, recover, and destroy.
- Which data or signatures will depend on the key over the long term.

Do not use a single key pair for multiple different purposes if policy or the threat model calls for separation. For instance, signing keys and decryption keys have different permissions and retention needs. Separating purposes limits the impact when a key is exposed or needs destruction.

## 4. Secure Private Key Generation

Private keys must be generated with a Cryptographically Secure Pseudorandom Number Generator (CSPRNG) and approved algorithms. Do not manually create keys from timestamps, predictable strings, user data, or ordinary random generators.

Common storage options:

| Environment | Characteristics | When Suitable |
|---|---|---|
| Software keystore | Key protected by OS permissions and store encryption mechanisms | Applications with matching risk level and strong host controls |
| HSM | Key can be generated and used inside the device; supports policies and hardware controls | CA keys, critical digital signing, or workloads with high protection needs |
| TPM | Key bound to hardware and device state per platform capabilities | Device identity, boot, or local workloads |
| Smart card/token | Key held in user device; operations may require PIN or confirmation | Personal signing and user authentication |
| Cloud KMS/HSM | Managed service for key creation, storage, usage, and policies | Cloud systems needing centralized control and auditing |

Prefer generating private keys directly inside an HSM or key-protection device when non-exportability must be guaranteed. If export is required, use platform-supported wrapping or backup mechanisms, encrypted with an independent protection key, limiting who may unwrap copies.

Private keys must never be placed in source code, container images, public config files, tickets, chats, or logs. File read permissions and permissions to invoke sign/decrypt operations must be evaluated separately: an application may be allowed to ask an HSM to sign without being allowed to extract the private key.

## 5. Enrollment: CSR and Identity Verification

A Certificate Signing Request (CSR) typically contains the public key, subject, SAN, and other requested details. The CSR is signed with the corresponding private key to prove the requester holds the private key. A CSR does not contain the private key.

Enrollment workflow:

1. Generate the key pair in an approved environment.
2. Create the CSR from the public key and identity details to be certified.
3. Submit the CSR via the CA's portal or API.
4. Verify domain control, organization, device, or requester identity.
5. CA checks policy, profile, algorithm, and constraints.
6. CA approves or rejects the request and logs the decision.

For public TLS certificates, the CA may require DNS or HTTP challenges to verify domain control. For internal PKIs, the workflow may require a ticket, owner approval, or confirmation from a PKI administrator.

Requesters must not self-assign identities beyond their authorized scope. The CA must enforce an appropriate profile to avoid issuing certificates with excessive SANs, EKUs, or usage privileges.

## 6. Issuance: Issuing and Checking Certificates

After verification, the CA creates a new certificate and signs it with the CA private key. The certificate typically includes serial number, issuer, subject, public key, validity period, Key Usage, Extended Key Usage (EKU), Basic Constraints, and the CA signature.

Before deploying, the owner must check:

- Subject and SAN match the service or entity.
- Public key in the certificate matches the generated private key.
- Issuer and chain lead to an accepted trust anchor.
- Not Before and Not After align with the plan.
- Key Usage and EKU fit the intended purpose.
- Algorithm, key length, and certificate policy meet requirements.
- Serial number and fingerprint are recorded in inventory.

A successfully issued certificate does not mean it has been deployed properly. If the certificate does not match the private key, the application cannot perform required operations. If the chain is missing intermediates or clients do not trust the CA, connections may fail.

## 7. Provisioning and Distribution

Provisioning is the process of delivering the certificate, chain, and reference to the private key into the right service, device, or user. Ensure the certificate is bound to the exact key handle or private key, right environment, and right endpoint.

Principles:

- Distribute public certificates and chains over authenticated channels.
- Do not send the private key along with the certificate to parties that only need to verify.
- If moving a private key is necessary, use an approved export/wrapping mechanism and transmit over a secure channel.
- Restrict read and usage access on the private key by service identity.
- Control write access to keystores, secret volumes, and TLS configurations.
- Deploy with versioning, integrity checks, and rollback capability.
- For clusters, verify all nodes and regions use the right certificate/private key pair.

With mTLS, each party may need its own certificate and private key. Each party's trust store holds trust anchors to verify peer certificates. Do not confuse the trust store with where the workload's own private key is stored.

## 8. Active Use: Using Private Keys and Certificates

Private keys should only be used for approved purposes. Applications can invoke signing or decryption operations via HSM/KMS without reading raw key material. Each critical usage must tie to a principal, key ID, operation, and audit record.

Examples:

| Purpose | Private Key Usage | Certificate Role |
|---|---|---|
| TLS server authentication | Signs handshake data per negotiated protocol and cipher suite | Provides server identity and public key to clients |
| TLS client authentication | Proves client identity in mTLS | Enables server to verify client certificate and chain |
| Code signing | Signs hash of artifact or software package | Binds public key to publisher and signing policy |
| Document signing | Signs document data or hash per signature standard | Provides signer identity and verification details |
| Decryption | Performs decryption operation per algorithm | Provides public key and related identity; depending on system, certificate may support key exchange |

In TLS 1.3, the certificate private key is typically used to sign handshake authentication. Session data encryption keys are established from a key exchange mechanism, usually ephemeral Diffie-Hellman; do not describe a certificate's private key as directly encrypting all TLS traffic.

During active use, applications must validate chains, peer hostnames or identities, validity periods, purposes, and revocation status per policy. A certificate with a valid signature does not automatically grant business permissions to the subject; authorization remains a separate application decision.

## 9. Monitoring and Inventory Management

A lifecycle management system must know where certificates and private keys reside, who is accountable, and what their current status is.

Inventory should record:

- Certificate ID, serial number, fingerprint, issuer, and chain.
- Subject, SAN, Key Usage, EKU, and certificate policy.
- Not Before, Not After, and renewal status.
- Public key algorithm, key size/curve, and fingerprint.
- Key ID or HSM object reference corresponding to the private key.
- Storage location, environment, endpoint, application owner, and technical owner.
- Key generation time, cryptoperiod, last rotation timestamp, and export status.
- Usage permissions, backup/escrow, dependent data references, and destruction status.

Monitor both certificates in inventory and certificates actually presented by endpoints. Discrepancies can indicate incomplete rollouts, un-updated legacy nodes, or a device still using an expired certificate.

Configure alerts before certificates expire and monitor for anomalous private key usage. Alerts must link to an owner and remediation procedure rather than just generating generic messages in a monitoring system.

## 10. Renewal and Key Rotation

Certificate renewal is issuing a new certificate to replace or succeed an existing certificate. Key rotation is replacing the key pair or switching to a new key version. The two actions can happen together but are not synonymous.

| Case | Certificate | Private Key |
|---|---|---|
| Renewal keeping key pair | New certificate issued for current public key | Continues using old private key |
| Renewal with rekey | New certificate bound to new public key | Generates and deploys new private key |
| Reissue | CA re-issues certificate due to change or error | May keep or replace key depending on cause |
| Compromise response | Old certificate must be revoked per policy | Generates new key and isolates/destroys exposed key after investigation handling |

A rotation workflow should include:

1. Generate a new key pair securely.
2. Create a CSR and request the CA to issue a new certificate.
3. Verify public key, SAN, EKU, validity, and chain.
4. Distribute the new certificate along with the new private key reference.
5. Roll out in stages and test from real clients.
6. Confirm all endpoints are using the new key pair.
7. Retire or revoke the old certificate depending on circumstances.
8. Handle the old private key according to decryption, verification, and retention needs.

If certificate pinning, offline devices, or fingerprint-pinned partners exist, coordinate updates prior to switching. Do not delete the old key pair before confirming all dependent systems have migrated to the new version or have a valid retention plan.

## 11. Expiration, Revocation, and Key States

The following states must be distinguished:

| Event | Impact on Certificate | Impact on Private Key |
|---|---|---|
| Expiration | Certificate passes validity; verifiers typically reject per policy | Private key still exists and can still perform operations |
| Revocation | CA publishes that certificate is no longer trusted early | Does not automatically delete or zeroize the private key |
| Disable key | Depending on platform, operations using the private key are blocked | Key material usually remains and can be re-enabled |
| Key compromise | Certificate must be evaluated for revocation/distrust | Private key must be isolated, replaced, and handled per incident response |
| Destruction | Public certificate may still be kept for historical auditing | Private key and all recoverable copies are eliminated |

Certificate expiration does not destroy the private key. Revocation also does not delete key material. If a private key is exposed, merely issuing a new certificate while reusing the old public key does not fix the risk. You must generate a new key pair and handle the old certificate.

Revocation status may be distributed via CRL, OCSP, or platform mechanisms. Clients must have appropriate checking policies; not all applications handle revocation identically. For a compromised root CA, trust stores or distrust policies must be updated; merely revoking leaf certificates may not suffice.

## 12. Private Key Backup and Archival

Not every private key should be backed up. The decision depends on purpose:

- **TLS server authentication keys:** can usually generate a new key pair on replacement; backup must weigh recovery benefit against the risk of multiplying private key copies.
- **Code signing keys:** backups may be needed for continuity, yet must be strictly controlled since forged signatures could be created.
- **Document signing keys:** distinguish retaining signature verification evidence from retaining private keys to create new signatures.
- **Decryption keys:** may require long-term retention to decrypt data encrypted in the past; premature destruction causes data loss.
- **CA private keys:** have vast impact scope and require dedicated backup, HSM, dual control, and disaster recovery plans.

If private key backup is permitted:

1. Create copies only through approved mechanisms.
2. Encrypt or wrap with an independent backup key.
3. Store in separated fault domains and privilege domains.
4. Enforce dual control or M-of-N where required.
5. Record inventory, owner, location, version, and retention period.
6. Test recoverability periodically in a controlled environment.
7. Destroy backups when no longer needed, while handling backup wrapping keys per dependencies.

Archival does not mean continuing to allow general private key usage. Keys kept to decrypt legacy data must have a decrypt-only policy, restricted access, and auditing. Retired signing keys should not normally retain permission to create new signatures.

For historical signature verification, organizations typically need to keep public certificates, certificate chains, revocation status at the relevant time, timestamps, and verification evidence. Verifying signatures does not require retaining the signer's private key.

## 13. Handling a Compromised Private Key

When a private key is suspected of exposure, treat it as a security incident. The goal is to stop further use, determine scope, and establish a new cryptographic identity.

1. Isolate potentially compromised hosts, tokens, HSM partitions, or accounts.
2. Block signing/decryption operations or key usage permissions on an emergency basis.
3. Determine timestamp, source, copies, and actors that may have accessed the private key.
4. Locate dependent certificates, services, artifacts, data, or signatures.
5. Generate a new key pair in a trusted environment.
6. Request the CA to issue a new certificate and deploy it to all endpoints.
7. Revoke the old certificate and update CRL/OCSP or trust policies per workflow.
8. Assess encrypted data, created signatures, and impersonation risk during the exposure window.
9. Preserve forensic evidence per authorization; do not continue spreading the private key.
10. Destroy key material and compromised copies after completing approved investigative/retention requirements.

For signing keys, an attacker could create forged signatures while controlling the private key. For decryption keys, an attacker could read captured ciphertexts if they possess the required data. Rotating the key cannot make previously decrypted or copied data secret again.

## 14. Destruction: Destroying Private Keys Properly

Private keys must be destroyed when valid need ends, retention expires, or following replacement/incident response per policy. Destruction must cover all recoverable copies:

- Key objects in KMS/HSM or protective devices.
- Keystore files, exports, and copies on servers.
- Backups, replicas, escrow, and offline copies.
- Caches, swap/temp memory, crash dumps, and processes that may hold key material.
- Wrapped copies or backup protection keys capable of unwrapping the private key.

For HSMs, use appropriately scoped object deletion or zeroization per vendor instructions. Do not zeroize the entire device or security domain if the requirement concerns only one key object. For KMS, distinguish disabling, pending deletion, and completed destruction; a pending deletion request does not prove key material has been destroyed.

For software private keys, ordinary file deletion does not guarantee data disappears from snapshots, journals, SSDs, or backups. Use platform sanitization mechanisms and handle all copies per policy.

Before destruction, confirm dependent data has been migrated or is no longer needed, no legal hold applies, and no historical decryption requirement remains. After destruction, retain evidence including key ID, version, approver, executor, timestamp, copy scope, and verification outcome; do not store the private key in the evidence.

## 15. Certificate and Private Key Lifecycles by Use Case

| Type | Certificate Lifecycle | Private Key Lifecycle |
|---|---|---|
| TLS server | Issue, deploy, monitor expiry, renew/revoke | Generate, protect, use to authenticate handshakes, rotate, and destroy |
| mTLS workload | Auto-issue per workload identity, usually short-lived, continuous renewal | Generate and rotate with workload; restrict export and revoke when workload decommissions |
| Code signing | Issue per publisher, check policy, renew or revoke as needed | Hold in HSM/token, control signing approvals, very limited backups, destroy when no longer needed |
| Document signing | Certificate binds signer, may require timestamps and long-term evidence | Control signing rights; keep private key only while valid signing need exists |
| Decryption | Certificate may assist public key distribution and identity | May need to archive private key to decrypt old data per retention |
| CA | CA certificate defines issuer and trust chain | CA private key has huge scope; requires HSM, ceremony, special backup and destruction |

In particular, CA private keys must not be managed like ordinary leaf private keys. Compromise of a CA key can undermine trust in many issued certificates. Creation, backup, rotation, revocation, and destruction of CA keys require dedicated PKI workflows, multi-party separation of duties, and trust anchor replacement plans.

## 16. Example: TLS Certificate Lifecycle of an API

An enterprise API uses a certificate with SAN api.example.com. The private key is generated in an HSM and is non-exportable.

1. The owner confirms domain, TLS server purpose, and certificate lifetime.
2. The HSM generates a key pair; the public key is used to build a CSR.
3. The CA verifies domain control and issues the certificate.
4. Operations checks SAN, EKU, validity, chain, and verifies the public key matches the HSM key handle.
5. The certificate and intermediate chain are deployed onto the load balancer; the private key remains inside the HSM.
6. Monitoring tracks expiry and live endpoints.
7. Prior to expiration, the system generates a new key pair in the HSM, requests a new certificate, and rolls it out in stages.
8. Once all nodes serve the new certificate, the old certificate is retired; if compromised, it is revoked.
9. The old private key is destroyed per policy after confirming no valid need remains.
10. Inventory and audit logs record old/new key IDs, certificate serial, approvers, and outcomes.

This example shows how a certificate can be distributed across many endpoints while the private key never needs to leave the HSM. Upon rekeying, both the certificate and the key reference must be updated synchronously.

## 17. Lifecycle Management Checklist

- [ ] Defined owner, identity, purpose, and policy for the certificate/key pair.
- [ ] Private key generated using CSPRNG and an approved algorithm.
- [ ] Appropriate storage environment selected; export permissions restricted.
- [ ] CSR contains only public key and request info, not the private key.
- [ ] CA verified identity and issued per the right profile.
- [ ] Certificate matches private key, and SAN, EKU, validity, and chain are valid.
- [ ] Certificate and key reference deployed to the right endpoints.
- [ ] Private key usage permissions and auditing are controlled.
- [ ] Inventory and expiry/rotation alerts are kept up to date.
- [ ] Renewal/rekey tested across all relevant endpoints and clients.
- [ ] Runbooks exist for revocation and compromise response.
- [ ] Backup/archival have clear rationale, permissions, wrapping, and retention.
- [ ] Old private keys are retained or destroyed based on purpose, not merely certificate status.
- [ ] Destruction covers backups, replicas, escrow, and all recoverable copies.

Certificate and private key lifecycles must be managed as two coupled asset streams. The certificate attests identity and public key; the private key provides the capability to perform cryptographic operations. Renewing a certificate does not automatically replace the private key, certificate expiration or revocation does not automatically destroy the private key, and destroying the private key does not erase previously issued public certificates. When an organization tracks purpose, permissions, versions, dependencies, retention, and evidence across every stage, systems maintain trustworthy authentication, reduce key exposure windows, and end lifecycles safely.
