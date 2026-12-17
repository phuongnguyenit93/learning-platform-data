# Handling Ownership Changes, Locked Accounts, and Invalidated Identities

A digital certificate may remain within its validity period and carry a valid CA signature while the identity it represents has changed. A user may leave the organization, an account may be locked, a device may be transferred to someone else, a domain name may change owners, or a service may be handed over to a new operations team. If a system checks only the certificate without evaluating the subject's current status and authority to represent it, an old certificate can continue mapping to an account or workload that is no longer permitted.

Therefore, identity mapping must be managed alongside the lifecycle of users, devices, hosts, and services. When ownership or status changes, the organization must decide whether the old principal remains valid, whether the certificate requires revocation or replacement, whether active sessions must terminate, and which recovery workflows are permitted. This lesson presents general information security principles, independent of programming language and deployment platform.

After this lesson, you will be able to:

- Distinguish certificate status from current principal status.
- Handle user departures, locked accounts, or revoked usage rights.
- Evaluate ownership transfers of devices, domain names, hosts, and services.
- Prevent stale identities or reused attributes from mis-mapping to another principal.
- Coordinate principal disablement, certificate revocation, key rotation, and session termination.
- Design recovery, reactivation, and identity-change auditing workflows.

## 1. A Valid Certificate Does Not Guarantee Ongoing Access Rights

A certificate reflects information and issuance decisions at a point in time. After issuance, the subject's real-world status can change without the certificate automatically updating. Examples:

- An employee left the organization, yet their user certificate has not expired.
- An account was locked following a security alert, yet the certificate still carries a valid CA signature.
- A device was lost or transferred to someone else while the old certificate remains in its key store.
- A domain name was transferred, yet the old certificate still contains that domain's DNS SAN.
- A service was handed over to another team, yet the certificate still maps to the old team's principal or privileges.

Therefore, at least four aspects must be checked separately:

1. **Certificate status:** is it within validity, unrevoked, and compliant with intended usage?
2. **Principal status:** does the account, device, or workload still exist and is it permitted to authenticate?
3. **Ownership/representation authority:** does the requester or current subject still hold authority to use that identifier?
4. **Session status:** are sessions or credentials established prior to the status change still permitted to continue?

Only when all required checks pass should the system accept the principal for current operations.

## 2. Distinguishing Certificate Status from Principal Status

Certificates and principals have separate lifecycles, even though they are linked in mapping rules.

| Status | Example | Meaning for Authentication |
|---|---|---|
| Certificate valid, principal active | User still belongs to organization and certificate is unrevoked | May proceed if all other checks pass |
| Certificate valid, principal locked | Account is locked while certificate has not expired | Reject per principal policy; consider revoking certificate |
| Certificate revoked, principal active | Old key suspected compromised and being replaced | Reject old certificate; principal may use new certificate after verification |
| Certificate valid, ownership changed | Device or domain name transferred | Do not automatically keep old mapping; verify new owner and handle certificate |
| Principal deleted, certificate valid | Account or workload decommissioned | Reject; never auto-recreate principal from old certificate |
| Certificate expired, principal active | User still employed while certificate not yet renewed | Require issuance or renewal via workflow; never bypass expiration |

Do not use a single status like "active" to represent certificate, account, and ownership together. Each entity needs its own status and history, which authentication policy then combines.

## 3. When a User Leaves the Organization or Changes Roles

When a user leaves the organization, transfers units, or is no longer permitted access, the organization must update the principal and associated certificates. Locking an account in just one system may be insufficient if the same certificate remains accepted across multiple services or administrative domains.

### Offboarding Workflow

1. Receive offboarding event from HR management or an authoritative workflow.
2. Identify internal principal, certificates bound to the principal, and systems accepting them.
3. Disable or lock the principal at the policy-mandated timestamp.
4. Revoke still-valid certificates if the user no longer holds usage rights; update CRL/OCSP or corresponding status mechanisms.
5. Terminate or re-evaluate active sessions, tokens, and derived credentials.
6. Revoke access to organization-owned key stores, devices, or authentication media.
7. Retain evidence of event source, actor, timestamp, and outcome.

If a user changes roles while remaining within the organization, revoking all certificates is not always necessary. Evaluate purpose, identifiers, and privileges bound to the certificate. If the certificate strictly authenticates a stable identity, the principal can remain intact while authorization is updated. If the certificate embeds role attributes or representation rights that changed, reissue or revoke per policy.

### Temporarily Locked Accounts

Accounts may be locked due to repeated failed authentications, suspected takeover, or investigation requirements. During lockouts, systems must not keep accepting certificates merely because they are unexpired. Policy must specify:

- Whether lockout takes effect immediately or at a designated time.
- Whether certificates must be revoked or simply blocked via the principal temporarily.
- Whether authenticated sessions are terminated.
- How dependent systems receive lockout notifications.
- Who has authority to unlock and what evidence is required.

Account locking and certificate revocation serve different purposes. Locking a principal can block access within an application domain; revocation helps relying parties verify certificate status PKI-wide. Depending on incident severity, both may be necessary.

## 4. When Device Ownership Changes

Device certificates usually represent a registered asset or device. When a device is lost, sold, decommissioned, repaired, reprovisioned, or transferred to another user, determine whether device identity and user identity should remain intact.

### Transferring a Device to Another User

If a device is transferred internally, do not assume old certificates can keep being used unchanged. Workflow needs:

- Verify the transfer decision and new recipient.
- Check whether the device has been wiped, reconfigured, and re-registered per policy.
- Determine whether the certificate represents the device itself or was bound to the previous user.
- Revoke certificates tied to the previous user or no longer appropriate.
- Generate new keys/certificates if required by workflow, binding them to the current asset record.
- Remove or invalidate credentials and sessions of the previous user.

If a certificate represents a stable hardware identifier, the device principal may be kept after re-registration and verification. However, the new user's permissions must be established separately. Never allow the previous user's personal rights to follow the device automatically.

### Lost or Stolen Devices

When a device is lost, assume private keys stored on the device are at risk of access until proven otherwise. The organization should lock the device record, revoke associated certificates, invalidate sessions and derived credentials, and investigate data or systems that may have been accessed.

Simply removing a device from a management inventory does not guarantee other relying parties will stop trusting the certificate. Coordinate principal status, certificate revocation, and policy updates across consuming systems.

## 5. When a Domain Name or Service Changes Owners

DNS SANs, URI SANs, or service identifiers may be issued to an organization or workload. When control of a domain name, namespace, or service changes, old certificates can become false proof of representation authority.

### Domain Ownership Transfer

When a domain is transferred or DNS management authority changes:

1. Identify still-valid certificates containing DNS SANs under that domain.
2. Verify timestamp and scope of the authority transfer.
3. Revoke old certificates per policy and notify stakeholders.
4. Remove or update mappings from the domain name to the old principal.
5. Issue new certificates only after the new owner proves control and completes the issuance workflow.
6. Monitor status caches and active sessions to shrink the acceptance window for old certificates.

Do not treat DNS currently pointing to a new server as sufficient to automatically transfer a principal. Transferring requires ownership proof and independent governance decisions.

### Service Transferred to Another Team

When operational ownership of a service transfers, distinguish workload identity from the responsible person or team. If the service identifier remains intact, the workload principal can be maintained, yet owner, administrative rights, and personnel authorized to request certificate reissuance must be updated. If workload or trust scope changes, a new principal and certificate may be needed.

Never allow old service certificates to keep being used by the former team after handover. Review key access, service-call permissions, CA admin rights, and open sessions.

## 6. Identities No Longer Valid or Unverifiable

An identifier can become invalid even before certificate expiration. For instance, an email was reassigned to someone else, a DNS SAN no longer belongs to the organization, a URI SAN was removed from the namespace, or a device ID was reused.

Indicators requiring handling:

- Authoritative management source confirms the subject was deleted, locked, or left the organization.
- Identifier in the certificate is no longer under the subject's control.
- Mapping data conflicts or multiple principals match simultaneously.
- Current owner does not confirm the certificate or representation authority.
- Identifier has been reused for another subject.
- Source or integrity of the subject record cannot be verified.

In these cases, the system must not guess or pick the closest-matching principal. Reject mapping, lock the principal, or require re-verification through an authoritative workflow.

### Do Not Reuse Identifiers Immediately

If an email, DNS name, asset ID, or URI is reused, old mappings can cause the new subject to mistakenly receive the previous subject's identity or rights. Establish waiting-period rules, new ownership verification, old certificate revocation, and full updates of related records before allowing identifier reuse.

Stable internal identifiers should never be reissued to a different principal. If principals must be modified or merged, maintain explicit history and transition relationships to avoid losing traceability.

## 7. Order of Precedence on Status Conflicts

A certificate may be cryptographically valid while the principal is locked; or the principal stays active while the certificate is revoked. Policy must explicitly specify evaluation order and outcomes when statuses conflict.

A secure approach is:

1. Verify certificate, trust chain, identity, purpose, validity period, and revocation status.
2. Verify proof of private key possession in-session.
3. Map to exactly one principal per authoritative rules.
4. Check current principal status, ownership, and organizational relationship.
5. If any mandatory condition fails or cannot be determined, reject authentication or apply an approved exception workflow.
6. Apply authorization only after authentication completes.

Never allow a "good" status at one step to override an "invalid" status at another step. For example, a CRL not reporting revocation does not mean a locked account must be granted access. Likewise, an active principal does not make a revoked certificate valid.

## 8. Certificate Revocation and Terminating Active Sessions

Revoking a certificate does not necessarily terminate all previously established sessions automatically. A TLS session or application session may continue until expiration, closure, or re-check, depending on protocol and system design.

When a subject is locked or a certificate is revoked, determine:

- Must open connection sessions be closed immediately?
- Must post-authentication tokens or credentials be invalidated?
- Can session resumption mechanisms continue sessions based on stale status?
- Do services re-check principal status periodically or before sensitive actions?
- How quickly are identity mapping and account status caches refreshed?
- Can changes be pushed to all relying parties using that principal?

For sensitive systems, centralized session revocation mechanisms, short session lifetimes, principal re-checks before critical transactions, or forced re-authentication after status changes may be required. Never assume CRL/OCSP updates instantly close active sessions.

## 9. Incident Response Workflow on Identity Change or Invalidation

A response workflow may include these steps:

1. **Event intake:** receive notification from HR management, asset management, domain owner, service administrator, or incident detection systems.
2. **Authority verification:** verify the event source and who is authorized to request changes.
3. **Scope identification:** locate affected principals, certificates, issuers, serial numbers, keys, systems, and sessions.
4. **Risk assessment:** determine whether this is a routine change, temporary account lock, ownership transfer, or suspected key compromise incident.
5. **Access prevention:** lock principal, block mapping, or terminate sessions based on urgency.
6. **Certificate handling:** revoke, replace, or retain certificates per logged decision.
7. **Mapping update:** delete, disable, or transfer bindings per workflow; never auto-reassign old identifiers.
8. **Notification:** update relying parties and accountable operational teams.
9. **Post-change verification:** confirm old certificates are rejected, new principals map accurately, and permissions follow policy.
10. **Evidence retention:** record timestamp, decision maker, reason, action, outcome, and any exceptions.

For urgent incidents, access prevention may need to execute immediately while investigation continues. However, emergency decisions must be logged and post-audited by an independent authority.

## 10. Identity Recovery and Reactivation

Account lockouts or principal disablements are not always permanent. A user may be unlocked after investigation; a device may be recovered and inspected; a service may be restored to operation. Recovery requires verifying that the cause of disablement has been resolved.

### Recovery Conditions

- Request originates from an authorized person or team.
- Current identity and ownership are re-verified.
- Cause of lockout or revocation has been remediated.
- Private key remains safe; if compromise is suspected, a new key must be generated.
- Policy determines whether the old certificate may still be used or a new certificate must be issued.
- Relying parties, sessions, and caches have been updated appropriately.
- Approval and recovery records exist.

### Do Not Automatically Un-Revoke Certificates

A revoked certificate should generally not be "reactivated" merely by changing principal status. If a subject is permitted to resume operations, the standard workflow is re-verification and issuing a new certificate. Handling of certificate holds may differ by standard and policy, yet must be executed by an authorized CA with complete evidence retained.

## 11. Ownership Change Evidence and Auditing

Every change affecting identity mapping should have records sufficient to answer: who requested the change, on what basis, which principal was affected, which certificates were handled, and when the change took effect.

Records should include:

- Change event or request ID.
- Verification source: HR, asset, domain, service owner, or security incident.
- Old principal and new principal if applicable, along with related tenant/namespace.
- Affected certificates: issuer, serial number, fingerprint, SAN, and validity period.
- Decision to lock principal, revoke, replace, or retain certificates.
- Verifier, approver, and executor.
- Event timestamp, handling timestamp, and timestamp when relying parties updated.
- Session, token, and cache status after handling.
- Post-change verification results and any approved exceptions.

Never store private keys, passwords, or session secrets in records. Logs must be integrity-protected, read-restricted, and retained per policy. For emergency changes, records must document both the justification for acting prior to standard approval and post-audit results.

## 12. Comprehensive Example: Transferring a Device

An employee leaves the organization and their laptop is handed over to a new user. The laptop holds an unexpired device certificate, while the former user also held a personal certificate on the same device.

A sound workflow might be:

1. Verify the offboarding event and asset transfer decision.
2. Lock the former user's principal and handle that person's personal certificates.
3. Terminate the former user's sessions, tokens, and access privileges.
4. Put the device through inspection, wiping, and re-registration per policy.
5. Determine whether the old device certificate still represents the right asset and whether keys remain safe.
6. If needed, revoke the old device certificate, generate new keys, and issue a new certificate.
7. Map the device principal per current asset record; separately register the new user's principal.
8. Verify the new user does not receive the former user's permissions or credentials.
9. Retain transfer records and confirm relying parties received the new status.

This example illustrates that device identity and user identity are two separate principals. Asset transfer does not automatically transfer personal privileges, and an unexpired certificate does not prove the former owner is still permitted access.

## 13. Common Mistakes and Countermeasures

| Mistake | Consequence | Countermeasure |
|---|---|---|
| Checking only certificate validity | Locked accounts continue being accepted | Check current principal status and ownership |
| Locking account without handling certificates | Certificates may remain accepted on other systems | Evaluate revocation and update all relevant relying parties |
| Transferring device while keeping old user mapping | New user may inherit old privileges | Separate device principal and user principal; re-register per policy |
| Domain changes owner while old certificate stays trusted | Former owner can continue representing the domain | Revoke old certificate and verify new owner before reissuance |
| Reusing email or identifier immediately | New subject may map to old account | Use stable identifiers, reissuance workflows, and appropriate waiting periods |
| Permitting principals of unknown status | Mis-mapping or out-of-policy access | Reject when mandatory status cannot be verified |
| Assuming revocation closes all sessions instantly | Old sessions or derived tokens keep working | Maintain session termination, token invalidation, and principal re-check mechanisms |
| Reactivating revoked certificates | Old keys may still be compromised or unsafe | Re-verify and issue new certificates when needed |

## 14. Identity Change Handling Checklist

### Intake and Change Verification

- [ ] Change event originates from an authoritative source.
- [ ] Affected principals, certificates, and relying parties have been identified.
- [ ] Ownership change, account lockout, operational termination, and suspected key compromise are distinguished.
- [ ] Effective timestamp and urgency level of the change are determined.

### Invalidation and Updates

- [ ] Old principal is locked or disabled when necessary.
- [ ] Certificates are revoked or replaced per policy.
- [ ] Private keys and copies are handled appropriately.
- [ ] Sessions, tokens, caches, and session resumption mechanisms are evaluated.
- [ ] New mappings are created only after verifying owner and identifier.
- [ ] Principals or identifier attributes are not reused in confusing ways.

### Recovery and Auditing

- [ ] Reactivation requires approval and re-verification.
- [ ] Revoked certificates are not automatically restored to trusted status.
- [ ] Post-change checks occur at relevant relying parties.
- [ ] Records log requester, approver, timestamp, reason, and outcome.
- [ ] Private keys or session secrets are not written to logs.

## 15. Self-Assessment Scenarios

**Scenario 1: A user account is locked, yet the certificate is unexpired and not yet listed in the CRL.** Should login be accepted?

No, if policy requires an active principal. Account status is a separate check from revocation status; reject and evaluate revoking the certificate depending on the lockout reason.

**Scenario 2: A domain name is transferred to a new owner, yet the old certificate has not expired.** Can the former owner keep using the certificate to represent the domain?

No, once control has been transferred under an authoritative decision. Revoke the old certificate, update mappings, and issue new certificates only after the new owner verifies control.

**Scenario 3: A device is handed over to another user.** Should the former user's principal be transferred wholesale to the new user?

No. Device principal and user principal must be managed separately. The new user must be verified and granted privileges according to their own identity.

**Scenario 4: A user is unlocked after investigation, yet their certificate was revoked due to suspected key compromise.** Should the old certificate be reused?

No. Unlocking a principal does not make the old private key safe again. Generate a new key, re-verify, and issue a new certificate via workflow.

**Scenario 5: A principal has been disabled, yet a prior TLS session remains open.** Does updating principal status automatically close the session?

No. Systems need dedicated policies and mechanisms to terminate sessions, invalidate tokens, or force re-authentication. Never assume certificate revocation or account lockouts automatically close all existing sessions.

## 16. Conclusion

Ownership changes, locked accounts, and invalidated identities are lifecycle events that must be reflected in certificate mapping. An unexpired certificate or valid CA signature is insufficient to prove a current principal remains permitted access. Systems must separately verify certificate status, principal status, ownership, and active sessions.

A secure workflow combines verifying the change source, locking or disabling the principal, revoking/replacing certificates as needed, handling keys and sessions, updating mappings, and re-verifying at relying parties. Reactivation requires approval and re-verification; revoked certificates must not automatically become trusted again. Retaining end-to-end evidence enables the organization to explain decisions, prevent improper reuse of old identities, and maintain traceability throughout the entire authentication lifecycle.
