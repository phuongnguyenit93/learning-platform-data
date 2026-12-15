# Vendor Evaluation, Backups, and MFA Lifecycle Data Protection

## 1. Scope of Vendor Risk

An MFA system may develop its own verifier while relying on external IdPs, SMS gateways, push providers, key managers, cloud databases, monitoring systems, and support services. Outsourcing services does not completely transfer the responsibility of protecting identities and data to the vendor. This article guides security capability evaluation, contract design, and backup/restore testing for MFA lifecycle data.

Data may include: WebAuthn public keys/credential IDs, protected HOTP/TOTP secrets, registered devices, contact numbers, revocation state, transient challenges/OTPs, authentication history, recovery metadata, sessions, and audit logs. These data types differ in sensitivity; you must know who processes them, where they are stored, for what purpose, how long they are retained, and what happens when an account is deleted.

## 2. Building an Inventory and Data Classification

Map data flows from enrollment through authentication, factor changes, recovery, and deprovisioning. For each source and sink, record the owner, authorized actors, encryption method, encryption keys, retention rules, and end-of-lifecycle handling.

Example:

| Data | Role | Key Risk | Protection Approach |
| --- | --- | --- | --- |
| TOTP/HOTP shared secret | Code verification | Exposed secret enables OTP forgery | Appropriate encryption, restricted decrypt, rotate/revoke |
| WebAuthn public key/credential ID | Signature verification | Metadata exposure, binding to wrong user | Integrity, tenant binding, least privilege |
| Recovery code verifier | Recovery | Exposed code or weak verifier | Secure hashing/verification per design, one-time, rate limit |
| Phone number/email | Transport and contact | PII, SIM swap, spam | Minimization, masking, restricted access |
| Challenge state | Anti-replay/binding | Double use or stale state | Atomic updates, TTL, clear replication |
| Audit event | Investigation | PII exposure, log deletion/tampering | Structured logging, access control, retention, integrity |

Do not assume all data must be backed up verbatim: expired OTPs and transient challenges may not need restoration; conversely, revocation and consumed states are critical to prevent "resurrecting" access.

## 3. Vendor Evaluation Framework

Before integration, ask evidence-backed questions:

1. **Architecture:** which factors does the vendor handle? Verifier or only message transport? Can it grant access directly or only send callbacks?
2. **Access controls:** RBAC, MFA for vendor staff, privileged access, support action auditing, tenant isolation, and key governance.
3. **Data protection:** encryption in transit/at rest, KMS/HSM, key rotation, secret exposure prevention, storage/log locations, subprocessor rights, and data residency.
4. **API security:** authentication, webhook signing, replay protection, idempotency, rate limiting, fault isolation, timeout configuration, and fail-closed behavior.
5. **Lifecycle:** enrollment, rotation, revocation, backup, restore, export, deletion, offboarding, and auditability.
6. **Availability:** SLA/SLO, regional latency, DR, RTO/RPO, incident notification, escalation process, and ability to switch providers.
7. **Compliance and transparency:** certifications/assessment reports with clear scope and validity dates, audit rights, breach notification responsibilities, retention/deletion policies, and personal data protection.
8. **Exit strategy:** how to migrate data and restore access if discontinuing the service, avoiding single-platform lock-in.

Certification reports do not automatically prove your tenant is configured correctly; run real tests aligned with organizational use cases and policies.

## 4. Secure Backup Architecture

Backups must be encrypted, access-controlled, read-monitored, versioned, and tested for recoverability. Separate decryption keys from backup data, limit who holds access, protect copies in a separate region, and control deletion schedules. A backup containing TOTP seeds is a high-value attack target.

Define the **restoration set**: user-factor bindings, factor `ACTIVE`/`REVOKED` states, credential public keys, policy versions, recovery verifiers, audit logs, and necessary anti-replay markers. Do not restore expired `PENDING` challenges. Check clocks, TTLs, and issued tokens/sessions during restoration.

RPO cannot be evaluated solely as "how many minutes of data are lost": losing revocation records from the last 5 minutes could allow an attacker to use a revoked factor. Design journals or source-of-truth mechanisms so security decisions are not rolled back during failover or restore.

## 5. Data Recovery Testing

Create a dummy tenant with three groups: active factors, revoked factors, in-progress enrollment factors, and multiple sessions. Back up at T0, perform revoke/rotate at T1, then restore the snapshot in the lab at T2. Verify that final authentication decisions reflect safe policy and do not reactivate old credentials.

| ID | Case | Expected |
| --- | --- | --- |
| B01 | Restore valid public key store | User/tenant binding accurate, integrity intact |
| B02 | Restore snapshot taken before revocation | Revoked factor is not reactivated |
| B03 | Restore when challenge has expired | Old challenge is not accepted |
| B04 | Restore DB to another region | Signatures/keys and policy accurate, no secret leakage |
| B05 | Backup key revoked | Restore follows approval process, does not silently use old key |
| B06 | Delete user per policy | Copies/retention handled according to lifecycle |
| B07 | Export data for vendor migration | Relevant audit preserved, unnecessary secrets not exported |
| B08 | Vendor sends late webhook after failover | No double-grant and no wrong-user binding |

Evidence must include the restored data inventory, resulting states, audit events, backup access permissions, and assurance verification results, without storing plaintext secrets in reports.

## 6. Limiting Data Shared with SMS/Push Providers

Notification providers may only need a channel identifier and minimal content. Do not pass passwords, recovery codes, or TOTP secrets to providers. For SMS OTP, the code itself travels inside the sent message; therefore apply TTL/rate limits, protect transport paths, avoid logging content, minimize personal data, and do not use SMS for phishing-resistant assurance.

Push providers need the required push token or device identifier and must not independently determine MFA outcomes unless the architecture grants them that authority. Callbacks must be authenticated, bound to the challenge, have a TTL, and be idempotent.

Assess subcontractors and carrier route changes; a vendor reporting "delivered" does not mean the account owner received or verified it.

## 7. Permission and Encryption Key Management

Infrastructure administrators do not necessarily need permission to view secrets. Separate policy configuration, provider operations, audit viewing, key rotation, and exception granting. Apply least privilege, privileged access management, read/decrypt auditing, access expiration, and dual approval for broad-impact actions.

Test key rotation in advance: rotation sequence, old-key grace periods/active sessions, single-region loss, safe rollback, and identifying which key encrypted each copy. Do not expose plaintext by "dumping the DB to make backups easier."

## 8. Vendor Incidents and Exit Planning

Prepare plans for contract expiration, API changes, latency spikes, regional outages, vendor compromise, or service discontinuation. Before switching providers, verify:
- Which authenticators can be migrated without exporting secrets.
- Re-enrollment requirements if secrets cannot be transferred safely.
- Compatibility with WebAuthn RP IDs, issuers, subject mappings, and client trust.
- Ability to preserve revocation state, session validity, audit logs, and recovery state.
- Absence of legacy bypass paths after cutover.
- Data deletion procedures at the old provider with verifiable evidence.

Avoid relying on non-standard features lacking alternatives or clear documentation.

## 9. Evaluation Exercises

1. Build an evaluation table comparing two hypothetical MFA vendors: one strong in SMS/push availability, one strong in WebAuthn/SSO with good export support. Compare assurance, data protection, RTO/RPO, switching costs, and accessibility.
2. Design a snapshot/restore drill where a factor is revoked after backup; prove the factor is not resurrected.
3. Write data-minimization rules for data sent to providers and list log sinks to audit.
4. Simulate a two-hour vendor outage: decide fallback methods, escalation, and conditions under which MFA must not be disabled.
5. Propose an evidence package for tenant deletion or vendor replacement to prove policy-compliant deletion.

**PASS Gate:** complete data inventory, evidence-backed vendor risk evaluation, backup/restore does not weaken assurance, secrets have appropriate permission/key protection, and vendor replacement or loss has a plan to maintain authentication controls.
