# Revoking, Retiring, and Destroying Certificates and Associated Keys

Digital certificates and cryptographic keys have distinct lifecycles. When a user leaves an organization, a device is lost, a workload terminates, or a private key is suspected of compromise, the organization must decide which certificates need to be revoked, which keys must be retired from active use, and which key material needs to be securely destroyed. These actions are related but not synonymous.

An X.509 certificate is a public document binding a public key to an identity and constraints attested by a CA. Revoking a certificate changes its trust status prior to expiration. A private key is the secret that enables creating signatures or performing cryptographic operations; retiring and destroying keys must be managed separately. Deleting a copy of a public certificate neither eliminates usability of the private key nor notifies verifiers that the certificate is no longer accepted.

This lesson belongs to module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chapter `Certificate Issuance and Lifecycle`. The content presents general PKI and key management security principles, independent of programming language and deployment platform.

After this lesson, learners can:

- Distinguish expiration, revocation, retirement, and destruction of certificates or keys.
- Identify scenarios requiring certificate revocation and choose appropriate revocation reasons.
- Explain how CRL, OCSP, and status-checking policies enable verifiers to recognize revoked certificates.
- Establish workflows to safely retire, rotate, and destroy private keys.
- Handle key compromise, lost devices, CA compromise, and workload termination.
- Assess impacts on encrypted data, previously created signatures, backups, and dependent systems.

## 1. Distinguishing Lifecycle Concepts

A certificate can expire over time, be revoked before its expiration date, or be replaced during rotation. The corresponding private key can continue to exist after the certificate is revoked. Therefore, workflows must clearly identify which artifact is being acted upon.

| Concept | Target artifact | Meaning | Primary impact |
|---|---|---|---|
| Expiration | Certificate | The `notAfter` timestamp has passed | Certificate is no longer valid by time; revocation status does not replace expiration checks. |
| Revocation | Certificate | CA or authorized entity declares the certificate no longer trusted prior to expiration | Verifiers must check status and reject per policy. |
| Retirement | Key, certificate, or identity | No longer used for new operations, yet may be retained under control for verification, decryption, or audit | Prevents new usage and transitions to replacement assets. |
| Key destruction | Private key and recoverable copies | Eliminates ability to use the key by securely erasing key material per storage medium | Cannot continue signing or decrypting with the destroyed key, unless unhandled copies remain. |
| Deleting a certificate copy | Public document | Removing a saved copy of the certificate from a system or repository | Does not revoke the certificate and does not destroy the private key. |
| Replacement (rekey/reissue) | Key pair and certificate | Generating a new key and issuing a new certificate per policy | Shifts operations to a new cryptographic identity. |

A revoked certificate may still exist in repositories, emails, backups, or audit systems. That does not mean it remains accepted. Conversely, deleting a certificate from one server does not inform other parties that the certificate has been revoked.

Nor does a private key vanish automatically when a certificate expires or is revoked. If a key must be eliminated due to compromise or because it is no longer permitted for use, a separate key management workflow must handle all related copies.

## 2. When Must a Certificate Be Revoked?

Revocation is used when a certificate no longer reliably represents the subject or no longer complies with policy, even though the validity period in the certificate has not ended. Decisions must be grounded in risk and evidence, and executed fast enough to limit continued use of the certificate.

Common scenarios:

### Private Key Compromise or Suspected Compromise

This is a critical reason. An unauthorized party may generate signatures or authenticate using that key. Certificates bound to the compromised key must be revoked, a new key must be generated, and dependent parties must move to the new certificate.

It is not necessary to prove unauthorized use has already occurred before initiating response. If credible grounds indicate the key may have been copied, the organization must assess and act under incident policy.

### Subject No Longer Eligible

For example, a user leaves the organization, changes job affiliation, loses enrollment rights, or is no longer permitted to use the certificate for the issued role. The organization must revoke or stop accepting the corresponding certificate, while updating accounts and access policies.

### Device Lost, Decommissioned, or Transferred Ownership

A device certificate must be revoked when the device leaves managed control or no longer meets trust conditions. If a device is lost, assess the possibility that the private key could be accessed, copied, or used through the device.

### Workload or Service Termination

When a workload is deleted, replaced, or migrated to a different identity, the old certificate should not continue to be accepted simply because it has not expired. Issuance for the old identity should be halted, related certificates revoked where appropriate, and access permissions updated.

### Misissued Certificate

If a certificate contains the wrong identity, key, intended usage, or attributes, the CA needs to revoke it and reissue after verification. A misissued certificate may be cryptographically validly signed yet still fail issuance policy.

### Compromised CA or CA Signing Key

If a CA's private key is exposed, certificates signed by that CA may no longer be trustworthy. The remediation scope can exceed a single certificate: evaluate the CA certificate, subordinate certificates, dependent end-entity certificates, and distributed trust anchors. This is a severe PKI incident requiring a dedicated response plan.

### Unacceptable Algorithm or Policy Change

A certificate may need to stop being accepted if its algorithm, key size, or intended usage no longer satisfies policy. Changes should be coordinated to avoid disrupting services, yet acceptance of a prohibited algorithm should not be prolonged merely because migration is unfinished.

## 3. Revocation Reasons and Impact Levels

A CRL can record a revocation reason per certificate. Standard reason codes help operators understand the cause and support auditing. Common reasons include:

| Reason | High-level meaning | Example scenario |
|---|---|---|
| `keyCompromise` | Subject's private key was compromised | Key was copied or device holding the key fell under unauthorized control |
| `CACompromise` | CA's private key was compromised | Attacker may be able to sign forged certificates |
| `affiliationChanged` | Subject's affiliation or unit changed | User transferred out of the unit that issued the certificate |
| `superseded` | Certificate was replaced | New certificate issued under a rekey workflow |
| `cessationOfOperation` | Subject or service ceased operating | Device or service was decommissioned |
| `certificateHold` | Temporary suspension of acceptance status | Investigation required before final revocation decision |
| `privilegeWithdrawn` | Associated privilege or eligibility withdrawn | Subject is no longer eligible for the certificate's purpose |

The revocation reason must reflect the actual event and certificate profile rules. Do not pick a code merely because it is convenient for the system. Some reasons carry special processing semantics; for example, `certificateHold` may be lifted in cases permitted by policy and CRL mechanisms, whereas revocation for key compromise is typically final.

Not all systems display every reason or process them identically. Operators must follow the applicable standard and CA policy.

## 4. How Verifiers Learn a Certificate Is Revoked

CA revocation of a certificate is effective only when verifiers obtain and enforce that status. Two common mechanisms are Certificate Revocation Lists (CRLs) and the Online Certificate Status Protocol (OCSP).

### Certificate Revocation List (CRL)

A CRL is a CA-signed list recording revoked certificates within the corresponding issuance scope. A CRL typically contains:

- Identifying details of the CRL-issuing CA.
- Issuance timestamp and expected timestamp of the next update.
- List of serial numbers of revoked certificates.
- Revocation timestamp and optionally revocation reason.
- Digital signature of the CA or an entity authorized to sign CRLs.

Verifiers download the CRL, check its signature and applicability scope, then match the serial number of the certificate under inspection. CRLs can be cached to reduce network queries, yet stale caches can delay recognition of new revocations.

CRLs fit when systems need batch status distribution or when many verification points can periodically fetch the list. Drawbacks include potentially large list sizes and the fact that new revocation information is not necessarily propagated instantaneously.

### Online Certificate Status Protocol (OCSP)

OCSP allows a verifier to query the status of a specific certificate from a responder. Responses typically indicate the certificate is in one of these states:

- `good`: the responder has no record of the certificate being revoked within the data and scope it manages. This status does not by itself prove the certificate is valid in every respect or was properly issued.
- `revoked`: the certificate has been revoked; the response may include timestamp and reason.
- `unknown`: the responder lacks sufficient information to determine the certificate's status.

OCSP responses must have their signature, responder identity, authorization scope, `thisUpdate`, `nextUpdate` (if present), and related rules verified. A signed response that is stale or from the wrong issuer must not be treated as current status.

OCSP can reduce the need to download full CRLs, yet depends on responder availability and response caching. Some systems use OCSP stapling so the server attaches the signed response, letting connecting peers check status without querying the responder on every session.

### Comparing CRL and OCSP

| Criterion | CRL | OCSP |
|---|---|---|
| Data | List of many revoked certificates | Status for a specific certificate |
| Retrieval | Download list from distribution point | Query responder or receive stapled response |
| Caching | Cache entire list per validity window | Cache response per validity window and policy |
| Size | Can be large when many certificates exist | Typically small per response |
| Freshness | Depends on CRL issuance and distribution cycle | Can query fresher status, depending on responder and cache |
| Network dependency | Needs fresh CRL per policy | Needs responder reachability if no valid response is cached |
| Operational risks | Stale CRL or failed download | Unavailable responder, stale response, or wrong scope |

CRL and OCSP do not replace checking certificate signatures, validity period, identity, Key Usage, EKU, or trust path. They are only one part of certificate status validation.

## 5. Policy When Revocation Status Cannot Be Checked

A critical issue is behavior when the verifier cannot fetch a CRL or reach an OCSP responder. The system must clearly define whether to reject or continue authentication in that situation.

**Fail-closed** means that if required status cannot be verified, the system denies or suspends the access decision. This reduces the risk of accepting a revoked certificate, though it can disrupt service if status infrastructure suffers an outage.

**Fail-open** means the system may continue accepting under certain conditions when status cannot be fetched. This increases availability but creates a window in which a revoked certificate could still be accepted.

No single option suits every system. Policy must reflect resource sensitivity, incident detection capability, certificate lifetime, cache reliability, and availability requirements. For privileged or high-risk systems, inability to check status may require denial. If a fallback mode exists, strictly bound its duration, scope, and permitted certificate types.

Questions to answer:

- How long is status considered sufficiently fresh?
- Are cached CRLs or OCSP responses accepted?
- When `nextUpdate` has passed or a response lacks validity timestamps, how is it handled?
- If the responder is unavailable, is there a fallback mechanism?
- Does policy differ among user, device, workload, and CA certificates?
- How does the system log skipped status checks and their reasons?

Revocation check errors should never be silently ignored. Fail-open vs. fail-closed decisions must be approved, tested, and documented policy.

## 6. Certificate Revocation Workflow

A revocation workflow needs to define who can request, who can approve, which CA executes, how status is distributed, and how dependent parties are notified.

General workflow:

```text
Detect event or receive request
              |
              v
Verify subject, certificate, and grounds
              |
              v
Assess impact scope and reason
              |
              v
Approve per policy
              |
              v
CA records revocation and updates CRL/OCSP
              |
              v
Distribute status to verification points
              |
              v
Switch services to replacement cert/key
              |
              v
Verify, audit, and close incident
```

Steps must be executed with controls:

1. **Identify the exact certificate.** Use issuer, serial number, fingerprint, and issuance records to avoid revoking the wrong certificate with the same name.
2. **Verify grounds.** Confirm the event such as compromised key, lost device, departed user, or misissued certificate.
3. **Determine scope.** Find services, devices, workloads, authentication systems, and dependent certificates.
4. **Approve.** Apply appropriate separation of duties, especially for CA certificates or privileged systems.
5. **Execute revocation.** The CA records the status and reason per authorized workflow.
6. **Update status.** Publish CRL or update OCSP and ensure verification points receive the update.
7. **Replace credentials.** Generate a new key and new certificate if the subject still needs to operate.
8. **Post-revocation verification.** Verify the old certificate is rejected at critical verification points.
9. **Retain evidence.** Log requester, approver, timestamp, reason, certificate, and updated systems.

Marking a certificate revoked at the CA should not be treated as the end of the workflow. If verification points use stale caches, status responses have not propagated, or policy skips status checks, the certificate may continue to be accepted for some time.

## 7. Retiring and Rotating Keys

Key retirement means preventing a key from being used for new operations. A key may need to be retained for a limited time to verify old signatures, decrypt encrypted data, or meet audit requirements. Retention decisions must be logged, access-restricted, and tied to a clear expiration date.

A key rotation workflow typically includes:

1. Identify the reason for rotation and scope of affected systems.
2. Generate a new key pair in an appropriate key management environment.
3. Verify control of the new key and enroll for a new certificate.
4. Issue the new certificate with appropriate identity, purpose, and validity period.
5. Distribute the new certificate to consuming parties.
6. Switch operations to the new key and verify new transactions or sessions use the right certificate.
7. Retire the old key per the defined schedule and policy.
8. Revoke the old certificate if needed, then destroy the old key once no valid need remains.

During transition, old and new certificates may coexist. The system needs to clearly distinguish each certificate's purpose and acceptance window. Do not delete the old key immediately if data still requires decryption or signatures require verification; nor keep the key indefinitely merely for lack of an archival plan.

### Signing and Encryption Keys Have Different Retention Needs

Old signing keys might be kept in a read-only archive to verify previously created signatures, yet must not be used to generate new signatures. Retaining private keys to verify signatures is usually unnecessary because verification uses the public key; in many cases, only the certificate, trust chain, timestamp, and revocation status evidence from signing time need to be preserved. If special legal or business rules apply, retaining private keys must be evaluated very carefully.

Encryption keys may be needed to decrypt data encrypted in the past. Destroying encryption keys prematurely can render data unrecoverable. Therefore, before destruction, identify data still dependent on the key, retention requirements, and feasibility of re-encrypting under a new key.

Do not apply a single blanket retention or destruction rule to every key type. Decisions must depend on cryptographic purpose and data retention requirements.

## 8. Destroying Private Keys Securely

Key destruction aims to eliminate future usability of the key. Deleting a file or removing a reference in a management UI does not necessarily destroy actual key material. Keys may remain in backups, memory copies, standby devices, snapshots, synchronization systems, or hardware devices.

Principles to apply:

**Identify all storage locations.** Inventory everywhere the key may exist: endpoints, keystores, HSMs, tokens, backups, recovery systems, standby environments, and authorized exports.

**Use destruction mechanisms suited to the storage medium.** For HSMs or key-protection hardware, use zeroization procedures or key destruction functions supported by the vendor and security policy. For software stores, understand deletion behavior, storage encryption, snapshots, and backups to determine whether the key remains recoverable.

**Handle backups and recovery.** Keys in backups must be purged per backup lifecycle or protected by mechanisms rendering them unrecoverable after expiration. Destruction must not be declared complete if recoverable copies remain unaddressed.

**Control access.** Only authorized people or roles may destroy keys. For CA keys or high-impact keys, apply multi-party approval and separation of duties.

**Verify and record.** Retain evidence of key identifier, scope of copies processed, destruction method, performer, approver, timestamp, and verification result. Never log private key values in records.

**Assess data consequences.** Before destroying an encryption key, determine which data will become undecryptable and whether re-encrypted copies or alternative archival workflows exist.

### Destroying Keys in Hardware and Software Systems

In hardware key-protection devices, destruction can be performed via zeroization commands, deleting key objects, or re-initializing devices under controlled procedures. Verify the operation applied to the right object and all backup copies.

In software keystores, account for in-memory copies, temporary files, snapshots, backups, and synchronization systems. Deleting a file does not necessarily overwrite physical data on modern storage media; handling depends on storage technology and encryption mechanisms. For data encrypted with dedicated keys, crypto-erasure may be an option when destroying the encryption key renders the data undecryptable and no recoverable copies of that key remain.

Crypto-erasure is effective only if the key used to encrypt the data is truly destroyed everywhere and no copy of that key survives in backups or other systems. If data is encrypted with a data encryption key (DEK) and the DEK is wrapped by a key encryption key (KEK), understand precisely which key layer is destroyed and the impact on recoverability.

## 9. Responding to Key Compromise

When private key compromise is suspected, the priority is preventing unauthorized usage and limiting blast radius. The workflow must be triggered based on severity rather than waiting for proof of fraudulent transactions.

Steps typically include:

1. **Isolate or restrict key usage.** Stop accepting new signing requests, restrict permission to invoke key services, or isolate relevant devices where appropriate.
2. **Determine scope.** Identify affected keys, certificates, subjects, CAs, systems, and dependent data.
3. **Revoke certificates.** Record the appropriate reason, update CRL/OCSP, and notify verification points.
4. **Generate replacement keys.** Create a new key in a controlled environment, verify, and issue a new certificate.
5. **Update dependent parties.** Move services, configurations, and partners to the new certificate; verify the old key is no longer used.
6. **Assess data and transactions.** Review signatures, authentication sessions, or data potentially affected during the suspected window.
7. **Destroy compromised keys when appropriate.** After preserving investigative evidence and addressing decryption/retention needs, destroy copies per policy.
8. **Review root cause.** Determine whether exposure stemmed from configuration, access control, device, backup workflow, or insider action; remediate the root cause.

When a private key is compromised, revoking the certificate without handling the key and its copies can leave risks of continued abuse. Conversely, destroying the key without revoking the certificate can leave parties accepting the certificate even though its actual status is no longer trustworthy. Both actions must be coordinated.

For a compromised CA key, evaluate the entire trust domain depending on that CA. It may be necessary to revoke the CA certificate, remove the trust anchor from trust stores, rotate the CA key, rebuild chains, and reissue end-entity certificates. Removing a trust anchor usually requires distributing updated trust configuration to verifiers; one cannot assume a CA's CRL automatically removes a locally installed trust anchor.

## 10. Managing Old Certificates and Historical Evidence

Revoked or expired certificates may still need to be retained for auditing, investigation, signature verification, or proving status at a past point in time. Certificates are public data, so keeping a copy usually does not pose the same risk as keeping a private key, yet integrity and provenance must still be protected.

For previously created digital signatures, later verification may require:

- The signer's certificate at signing time.
- The certificate chain and applicable trust anchor information.
- A trusted timestamp, if available.
- Revocation status evidence at or near signing time.
- The algorithm policy and verification rules in effect at that time.
- The signed data and integrity-checking details.

A certificate being revoked after the signing date does not automatically prove every earlier signature is invalid. Determine the key compromise time, revocation effective time, timestamp evidence, and signature evaluation policy. Without trusted timestamps or historical status data, drawing conclusions can be harder.

Do not retain private keys merely to verify historical signatures; normally, the public key is sufficient for verification. If a valid business reason requires keeping old encryption keys to decrypt data, manage them separately with strict access controls and clear retention limits.

## 11. Managing Dependencies and Coordinating Changes

A single certificate may be used by many services, devices, or partners. Abrupt revocation without mapping dependencies can disrupt systems. However, in a key compromise incident, containment speed may outweigh maintaining compatibility. Plans must balance risk levels and carry clear decisions.

Before revoking in a planned change, compile a list of:

- Subject and business owner.
- Serial number, issuer, fingerprint, and certificate validity period.
- Services actively using the certificate.
- Verification points needing revocation status.
- Related keystores, HSMs, backups, and standby copies.
- Partners or external systems needing updates.
- Encrypted data or historical signatures depending on the key.
- Approvers and change window.

In a planned change, the new certificate can be issued, distributed, and operationally verified before retiring the old certificate on schedule. In an emergency incident, immediate revocation may be needed, accepting temporary disruption while restoring service with a new key.

Acceptance of a compromised certificate should not be prolonged merely to avoid configuration changes. Instead, maintain rapid cutover mechanisms, an up-to-date dependency inventory, and rehearsed recovery workflows.

## 12. Testing Revocation, Retirement, and Key Destruction

Testing must verify certificate status, key usage, and data impacts. The following cases should be run in a test environment using non-production certificates and keys.

| Test case | Setup | Expected result |
|---|---|---|
| Expired certificate | Check time after `notAfter` | Rejected due to expiration |
| Revoked certificate | CRL or OCSP indicates `revoked` status | Rejected per policy |
| Fresh CRL | Publish CRL containing test certificate serial | Verification point receives and applies new status |
| Stale CRL | CRL is overdue or no longer sufficiently fresh | Handle per status policy; do not silently treat as fresh data |
| OCSP revoked | Responder returns `revoked` status with valid signature | Rejected |
| OCSP unknown | Responder has no record of the certificate | Apply defined policy; do not interpret `unknown` as `good` |
| Stale OCSP response | Response falls outside accepted validity window | Do not use as current status |
| Unavailable responder | Unable to query status | Execute fail-open/fail-closed per policy |
| Old key after rotation | Service has switched to new key | Old key is not used for new operations |
| Destroyed key | All managed copies processed | Unable to perform operations with the destroyed key |
| Backup holding old key | Test restore from backup | Workflow must prevent destroyed key from returning to active use |
| Revoked CA certificate | Chain depends on revoked test CA | Path is no longer accepted per policy |
| Removed trust anchor | Remove test trust anchor from configuration | Dependent chains are no longer trusted |
| Legacy encrypted data | Old encryption key proposed for destruction | Destroy only after verifying decryption and retention needs are resolved |
| Historical signature | Certificate revoked after timestamped signing time | Evaluate using historical evidence and policy, not current status alone |

Beyond allow or deny outcomes, verify:

- Revocation status propagates to all critical verification points.
- CRL/OCSP caches refresh or expire according to policy.
- The old certificate is rejected in new flows after revocation takes effect.
- The old key no longer holds signing or decryption permissions outside approved scope.
- Backups and standby copies do not accidentally restore a destroyed key.
- Services have moved to the new certificate and can mutually authenticate.
- Audit logs record sufficient actions without disclosing key material.
- Key destruction does not destroy data needing retention or approved recovery capabilities.

## 13. Operational Checklist

Before closing a revocation or key destruction workflow, verify:

1. Have the exact certificate, issuer, serial number, fingerprint, and subject been identified?
2. Do the revocation grounds and reason code match the event?
3. Who holds approval and execution authority?
4. Have CRL/OCSP been updated and have verification points received the status?
5. Has the policy for unreachable status checks been enforced?
6. Have dependent services switched to a new certificate or ceased operation?
7. Is the old private key still needed for decryption, investigation, or valid retention requirements?
8. Have all key locations and copies, including backups and standby devices, been identified?
9. Is the destruction mechanism suitable for the device or storage medium?
10. Has it been verified that the key cannot be recovered or reused?
11. Are certificates and historical evidence retained per policy?
12. Do audit records log performer, approver, timestamp, and outcome?
13. Is there a plan if an old key copy is discovered after destruction was declared?

## Conclusion

Certificate revocation, key retirement, and key destruction are distinct actions in PKI lifecycle management. Revocation makes a certificate unacceptable prior to its expiration date; CRL and OCSP enable verifiers to recognize that status. Key retirement prevents new operations while allowing controlled retention for legitimate needs. Key destruction must address copies, backups, and recovery mechanisms to eliminate future usability of the key.

Secure workflows must coordinate revocation, certificate replacement, key rotation, updating verification points, handling dependent data, and keeping audit records. When a key is compromised, act quickly to block unauthorized usage while assessing the entire blast radius. A certificate deleted from one machine is not necessarily revoked; a key deleted from a management UI is not necessarily destroyed. Declare completion only when trust status and all related key material have been handled according to policy.
