# Account takeover incident — Responding when an attacker controls a user identity

An employee receives an email spoofing the login page and enters their password into an attacker-controlled website. Minutes later, the identity provider records a successful login from a previously unseen device. The attacker registers an additional MFA method, creates a new refresh token, changes the recovery email, and begins downloading data from an internal application. Support receives a report that the user cannot sign in, yet the attacker's session remains active. If responders only reset the password, the attacker can continue accessing the account using the newly created refresh token, passkey, or API key.

An **account takeover (ATO) incident** occurs when an unauthorized party gains or maintains control over a legitimate account. An attacker may use a stolen password, phishing, MFA fatigue, a session cookie, a refresh token, abused passkey enrollment, a recovery flow, or a workload's permissions. Consequences can include reading or modifying data, fraud, establishing persistence, compromising linked accounts, or using the hijacked identity to attack other systems.

ATO response is a coordinated process across security operations, the identity team, application owners, IT/help desk, legal/privacy, and business owners. It requires confirming the incident, preserving evidence, restricting attacker access, revoking all related credentials and sessions, restoring control to the rightful owner, and verifying no persistence remains. Resetting the password is one step in the response chain, not the entire procedure.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, federation, and account recovery with incident response. Learners will know how to classify severity, build a timeline, distinguish actors and subjects, contain based on risk, revoke tokens/sessions/factors, inspect API keys and workload credentials, securely recover accounts, assess accessed data scope, and improve post-incident controls.

## 1. Identifying an Account Takeover Incident

Not every unusual login is an ATO. A user may switch devices, travel for work, use a VPN, or mistype a password. An incident is suspected when there is evidence that credentials or sessions are being used outside the account owner's intent, or when security changes are made by an unauthorized actor.

### 1.1. Common Indicators

- Login success following a password spraying or credential stuffing campaign.
- MFA push prompts rejected multiple times and then unexpectedly approved.
- User reports being unable to sign in or receiving unsolicited login/reset notifications.
- Session or refresh token appears from an incongruous device or network.
- Recovery email/phone, MFA factor, or passkey added or removed outside normal workflows.
- Password, API key, OAuth consent, or application password modified anomalously.
- An account creates a new API key, token, app password, or credential with broad privileges.
- A logged-out or revoked session continues calling APIs.
- Email forwarding rules, mailbox delegates, OAuth app consents, or recovery settings modified.
- Privileged account performs sensitive actions outside a change window.
- A dormant account suddenly accesses large data volumes or administrative endpoints.

### 1.2. Detection Sources

| Source | Signal |
| --- | --- |
| Identity provider | Login risk, password failure burst, MFA challenge, factor enrollment |
| Session/token service | Concurrent sessions, refresh token reuse, session rotation, revocation |
| Endpoint/MDM | Malware, degraded device compliance, unusual browser extension or process |
| Email/collaboration | Phishing report, inbox rules, OAuth consent, forwarding/delegation changes |
| API gateway/application | Principal, audience, scope, route, exports, and privilege changes |
| Help desk/recovery | Password resets, recovery contact changes, support-assisted unlocks |
| Fraud/business system | Payment changes, beneficiary changes, anomalous orders/exports |
| User report | Login notification, unsolicited MFA prompt, modified data |

A single signal may not be sufficient. Correlate login, MFA, session, recovery, privilege, and data actions by principal, device, request, and time.

### 1.3. Distinguishing Exposure, Suspicious Authentication, and Confirmed ATO

- **Credential exposure:** password, token, or private key is likely exposed, with no evidence of use yet.
- **Suspicious authentication:** anomalous login or challenge requiring verification.
- **Suspected ATO:** indicators suggest the account is controlled by another actor.
- **Confirmed ATO:** sufficient evidence shows an unauthorized actor controlled the account or performed unauthorized actions.

Classification may change as new evidence emerges. Do not delay necessary containment merely because the attacker's identity has not been determined; at the same time, do not conclude user misconduct solely because logs show their account.

## 2. Response Objectives and Principles

ATO response must achieve objectives in priority order:

1. Protect users and stop ongoing harm.
2. Prevent the attacker from continuing to use created accounts, sessions, tokens, factors, and credentials.
3. Preserve evidence that can support investigation.
4. Determine the scope of affected accounts, devices, applications, tenants, and data.
5. Restore identity and access to the rightful owner.
6. Remove persistence and root causes.
7. Verify the system is safe before closing the incident.
8. Improve detection, recovery, and controls to reduce recurrence likelihood.

### 2.1. Execution Principles

- **Contain first when harm is ongoing:** if an attacker is exporting data or executing transactions, restrict actions immediately while investigation continues.
- **Preserve evidence:** record the timeline, event references, and decisions before changing state if doing so does not increase harm.
- **Revoke comprehensively:** address all related credentials/sessions, not just the password.
- **Verify the rightful owner:** use trusted identity proofing/recovery workflows before restoring access.
- **Least privilege:** restore only necessary permissions; do not automatically reinstate all prior roles if review is needed.
- **Communicate safely:** contact the user over a known channel; do not use an email/phone modified during the incident as the sole verification channel.
- **Record decisions:** every containment, exception, restore, and override must record actor, reason, time, and approval.

If the focus is solely on keeping the service up, the attacker may continue using sessions and credentials. If all accounts or all organizational credentials are locked simultaneously on a weak signal, the organization can trigger a major self-inflicted outage. Actions must be grounded in evidence, blast radius, sensitivity, and rollback capability.

## 3. Roles and Incident Command

ATO often spans more than one team. Identify an Incident Commander (IC) and owners for each workstream.

| Role | Responsibilities |
| --- | --- |
| Incident Commander | Coordination, severity, priorities, decisions, and status updates |
| Identity/IdP owner | Login, MFA, passkeys, federation, recovery, session and token revocation |
| Security analyst/IR | Triage, evidence, timeline, scope, and threat hunting |
| Endpoint/IT | Device isolation, malware inspection, reimaging, and device trust |
| Application/data owner | Blocking APIs/actions, data assessment, and business recovery |
| Help desk/account recovery | Owner verification through secure procedures, reset assistance |
| Legal/privacy | Notification obligations, evidence preservation, and personal data handling |
| Communications | Notifying users, customers, partners, and leadership |
| Fraud/finance | Blocking transactions, payment destinations, and financial loss |

One person may cover multiple roles in small organizations, but approval authority and privileged execution should be separated where possible. Someone suspected of involvement in the incident must not self-approve restoration of their own access.

### 3.1. Severity

Assess severity by account type, privileges, evidence, scope, impact, attacker status, and lateral spread potential.

| Level | Example | Response Cadence |
| --- | --- | --- |
| Critical | Privileged account compromised, attacker actively accessing data or controlling systems | Activate IR immediately, emergency containment, and centralized command |
| High | Confirmed ATO, active session/token, or sensitive data involved | Revoke/contain immediately, priority investigation and recovery |
| Medium | Indicators of takeover with no unauthorized actions seen yet | Step-up/temporary restrictions, rapid verification, and monitoring |
| Low | Credential exposure or anomaly without evidence of use | Protect credentials, check logs, and monitor per policy |

Severity is an operational decision, not a static label. Escalate when new evidence emerges, or downgrade after containment and scope are verified.

## 4. End-to-End Response Process

~~~mermaid
flowchart TD
    A[Alert / user report] --> B[Triage and validate]
    B --> C[Declare incident and assign owner]
    C --> D[Preserve evidence and build timeline]
    D --> E[Contain account, sessions and devices]
    E --> F[Revoke tokens, factors and persistence]
    F --> G[Scope data, apps and linked identities]
    G --> H[Eradicate root cause]
    H --> I[Recover rightful owner securely]
    I --> J[Monitor and validate clean state]
    J --> K[Close, notify and lessons learned]
~~~

Steps may run in parallel when needed. For instance, session containment can happen immediately while an analyst preserves audit events; do not wait for a complete timeline if the attacker is causing active damage.

## 5. Triage and Initial Validation

The goal of triage is to understand whether the alert is credible, which accounts are affected, and whether unauthorized activity is still ongoing.

### 5.1. Information to Collect

- Principal/account reference and tenant.
- Detection time, event time, and ingest time.
- Authentication method: password, passkey, MFA, certificate, federation.
- Device, browser, app, OS, and posture.
- Source network, ASN, proxy/VPN context, and trust level.
- Session ID/reference, token family, client ID, audience, and scope.
- Login failures/successes, challenges/approvals, and recovery events.
- Changes to password, factors, recovery contacts, linked identities, and roles.
- Post-login actions: API calls, exports, mailbox rules, payment changes.
- Whether the user confirmed the activity through a trusted channel.

Do not collect raw passwords, OTPs, recovery codes, access tokens, refresh tokens, session cookies, or private keys for investigation. Use event IDs, credential references, token family references, and audit queries.

### 5.2. Checking Legitimacy

Before concluding, consider:

- Did the user just change devices, browsers, networks, or travel?
- Is there a VPN, corporate egress, or NAT changing the source address?
- Was there an approved deployment, migration, test, or support action?
- Did the client retry a refresh token due to a network timeout or race condition?
- Did the IdP or log pipeline have an issue skewing timestamps or outcomes?
- Is there an authorized shared workstation or kiosk in use?

These checks help avoid false positives, but must not be used to dismiss clear indicators like unsolicited MFA prompts, altered recovery contacts, or unauthorized data exports.

### 5.3. Verifying with the Account Owner

Contact the user through a pre-registered channel known to be trustworthy before the incident, such as an internal help desk number or an established verification workflow. Never ask the user to send passwords, OTPs, recovery codes, or tokens to an analyst. Ask about:

- Logins, devices, or notifications they do not recognize.
- MFA prompts they did not initiate.
- Email, phone, factors, or passkeys recently changed.
- Unusual files, messages, payments, or settings.
- Links, emails, QR codes, or phone calls they interacted with.

A user not recognizing an event is a strong signal, but does not by itself prove data was accessed. Combine with server-side logs.

## 6. Preserving Evidence Before and During Containment

When safe to do so, capture evidence before changing account state. Do not delay urgent containment just to capture every log.

### 6.1. Evidence Checklist

- Identity provider sign-in/audit events.
- MFA, passkey, and recovery events.
- Session/token issuance, refresh, reuse, and revocation records.
- API gateway, application, and database audits.
- Email/collaboration sign-ins, forwarding, OAuth consents, and delegate changes.
- Endpoint/EDR/MDM telemetry and device inventory.
- Secret manager, KMS, PKI, and workload identity audits.
- Change tickets, deployment records, and support cases.
- User reports, phishing emails/headers, URLs/domains, and interaction timestamps.
- Alert ID, rule version, queries, time ranges, and analyst notes.

### 6.2. Chain of Custody

1. Save read-only exports or snapshots per procedure.
2. Record the source, collector, timestamp, query, and scope.
3. Generate hashes of exported artifacts where appropriate.
4. Maintain an audit trail of who accesses, copies, and transfers evidence.
5. Store in controlled storage with permissions and retention.
6. Distinguish facts, inferences, and hypotheses.

Do not alter original records to scrub data. Create redacted copies for sharing while retaining originals per evidence procedures.

## 7. Containment: Preventing Continued Attacker Access

Containment must cover accounts, sessions, tokens, factors, recovery, devices, applications, and downstream credentials. Select actions based on risk and disruption potential.

### 7.1. Accounts and Sessions

- Mark the account compromised or temporarily disable it per policy.
- Revoke all related sessions, including browser, mobile, remembered devices, and federated sessions if supported.
- Invalidate session cookies server-side; do not merely clear cookies in one browser.
- Revoke related refresh token families and token exchange grants.
- Force reauthentication for remaining sessions if safe sessions cannot be isolated.
- Block sensitive actions or temporarily reduce scope during investigation.
- Verify whether sessions remain active in downstream apps after revocation.

An already-issued JWT access token may remain valid until `exp` if resource servers validate offline without a denylist or introspection. Understand each system's revocation propagation; if immediate containment is needed, disable the principal, revoke refresh tokens, invalidate sessions, block at the gateway, or apply a deny policy by subject/token family.

### 7.2. Passwords and Static Credentials

- Reset the password through an owner-verified recovery flow.
- Revoke application passwords, legacy passwords, API keys, or client secrets if potentially exposed.
- Inspect password reset emails, recovery contacts, and linked email accounts.
- Do not ask users to change passwords via unverified links or send passwords to support.
- If password reuse is possible, advise changing passwords on other services via a separate channel and do not collect reused passwords.

Resetting a password does not automatically revoke all sessions, OAuth grants, API keys, or app passwords. Each credential type must be handled according to its own lifecycle.

### 7.3. MFA and Passkeys

- Check which factors were added, removed, or reset during the incident window.
- Revoke attacker-added factors.
- Revoke recovery codes issued before or during the incident.
- Require MFA/passkey re-enrollment through a trusted identity-proofing workflow.
- Check authenticator devices, sync accounts, and related cloud accounts if in scope of the threat model.
- Prefer phishing-resistant methods such as passkeys/WebAuthn or appropriate security keys.
- Investigate MFA fatigue, push approvals, and support-assisted resets.

Do not delete all legitimate factors before verifying the user has a safe recovery method; doing so can lock out the rightful owner completely. For privileged accounts, use break-glass/recovery procedures with dual control.

### 7.4. Recovery Contacts and Linked Identities

- Check whether recovery emails or phones were changed.
- Restore contacts to pre-incident verified values once rightful ownership is established.
- Revoke recovery tokens, reset links, and pending recovery transactions.
- Check federated identity links, external IdPs, social logins, and account merges.
- Revoke unauthorized OAuth app consents or delegated grants.
- Check mailbox forwarding, inbox rules, delegates, and recovery email access.

If the primary mailbox is compromised, sending a recovery link to that same mailbox hands control back to the attacker. Choose an independent verification channel per policy.

### 7.5. Devices and Workloads

- Isolate endpoints showing signs of malware or session theft.
- Revoke device trust/certificates or remove managed device enrollment when evidenced.
- Block tokens/credentials originating from a compromised workload.
- Rotate secrets/API keys/certificates that the workload may have read.
- Isolate pods/VMs or pipeline runners; retain required images/logs/evidence.
- Inspect workload identities, service accounts, secret manager access, and KMS usage.

### 7.6. Containment Matrix

| Indicator | Priority Action | Post-Containment Check |
| --- | --- | --- |
| Exposed password, no anomalous session seen | Reset via trusted recovery, check logins/sessions | Old password fails; old sessions revoked per policy |
| Confirmed refresh token reuse | Revoke token family and related sessions | Old refresh token rejected at authorization server |
| Unfamiliar MFA factor added | Disable/revoke unfamiliar factor, step-up/recovery | Only verified factors remain active |
| Unrecognized passkey | Revoke credential reference, inspect device/sync account | Unfamiliar credential cannot authenticate |
| Abused API key | Disable/rotate key, restrict client/scope | Old key rejected upstream |
| Potentially exposed certificate private key | Revoke certificate, rotate key and trust mapping | Old certificate no longer accepted |
| Compromised admin account | Disable or restrict, revoke sessions/tokens, dual-control recovery | No remaining privileged sessions or unfamiliar grants |
| Compromised email account | Contain mailbox, rules/delegates/OAuth grants, and recovery path | No remaining unauthorized forwarding/delegation |

## 8. Revoking Tokens, Sessions, and Federation Grants

Tokens are one of the most commonly overlooked persistence paths after a password reset.

### 8.1. Access Tokens and Refresh Tokens

- Identify issuer, client, subject, audience, scope, and token family.
- Revoke refresh tokens/grants at the authorization server.
- Invalidate server-side sessions and refresh state.
- Check opaque token introspection and caches.
- For offline-validated JWTs, use a denylist/subject disablement or gateway policy if blocking before expiry is required.
- Check whether token exchange created downstream tokens.
- Confirm resource servers/gateways receive revocation within SLA.

Do not record raw tokens in tickets or chat. Use token family references, safely processed `jti` values, or issuance event IDs.

### 8.2. OAuth Consent and Federated Sessions

Attackers may maintain access via OAuth application grants, refresh tokens, or federated sessions:

- List grants/consents created or modified during the incident window.
- Inspect client ID, publisher/owner, scope, and grant timestamp.
- Revoke unauthorized grants.
- Inspect the IdP session and upstream/downstream sessions.
- Verify account linking has not bound the wrong subject.
- Inspect SAML/OIDC federation mappings and trust policies if the account is federated.

Logging out of one application does not necessarily log out of the IdP or every federated application. Every session boundary must be verified.

### 8.3. Token Propagation and Service-to-Service

If a user token was exchanged for an internal token, trace descendant tokens by subject/actor/audience. Revoking the source token may not automatically revoke tokens issued downstream. Check STS, gateways, service meshes, and introspection caches.

## 9. Hunting for Persistence and Secondary Access Paths

After blocking the primary session, the attacker may still hold other access paths. Check:

- New API keys, app passwords, client secrets, or personal access tokens.
- New OAuth consents, delegated permissions, and service principals.
- Unfamiliar MFA factors, passkeys, recovery codes, or recovery contacts.
- Trusted devices, browser sessions, app passwords, and remembered devices.
- Email forwarding, inbox rules, delegates, mailbox apps, and transport rules.
- SSH keys, cloud access keys, certificates, VPN profiles, or remote access agents.
- Local admins, scheduled tasks, startup items, browser extensions, or malware.
- Workload identities, CI/CD tokens, service accounts, and secret manager leases.
- Role/group memberships, admin consents, conditional access exceptions.
- Linked accounts, external identities, or account merges.

### 9.1. Persistence Checklist

| Area to Inspect | Persistence Examples |
| --- | --- |
| Identity provider | Unfamiliar factors, recovery contacts, trusted devices, federated links |
| OAuth ecosystem | Consents, refresh grants, app registrations, service principals |
| Email/collaboration | Forwarding rules, delegates, inbox rules, app integrations |
| Cloud/control plane | Access keys, role assignments, workload identity federation |
| Developer tooling | PATs, SSH keys, deploy keys, CI secrets, runner tokens |
| Endpoint | Malware, browser extensions, credential stealers, remote access |
| Application | API keys, webhooks, secondary admins, recovery paths |
| PKI | Certificates, private keys, trust mappings, or CA enrollments |

Do not delete artifacts before preserving evidence if they can help identify the attack vector or attacker infrastructure. When immediate blocking is required, record state and actions per incident procedure before making changes.

## 10. Determining the Scope of Impact

Scope assessment answers which accounts, resources, data, and time windows may be affected.

### 10.1. Accounts and Identity Graph

- Primary account and linked accounts.
- Admin/delegate/service accounts accessible via this account.
- Tenants, organizations, roles, and groups.
- Applications/clients that issued tokens or received consent.
- Devices and sessions.
- Workloads/API keys/certificates manageable by the account.

### 10.2. Data and Actions

- Data read, exported, downloaded, or queried.
- Data modified or deleted.
- Payment/beneficiary/billing/contact changes.
- Emails/messages/files sent or shared.
- Users/roles/permissions created or escalated.
- API keys/tokens/certificates issued.
- Secrets/keys read or used.
- Administrative operations or configuration changes.

### 10.3. Time Window

Determine:

- When the credential was likely exposed.
- The first unrecognized login/session.
- When the attacker created factors/tokens/recovery paths.
- When containment took effect on each system.
- When the last downstream credential was revoked.

Do not treat the alert time as the compromise start time if earlier activity is possible. Expand the time window when token/session lifetimes are long, log retention is incomplete, or credential reuse is involved.

### 10.4. Impact Classification

| Impact | Question |
| --- | --- |
| Confidentiality | Did the attacker read or export data? |
| Integrity | Were accounts, policies, files, payments, or records modified? |
| Availability | Were users or services locked out or disrupted? |
| Financial | Were there transactions, transfers, fraud, or chargebacks? |
| Privacy | Was personal or sensitive data accessed? |
| Lateral movement | Did the account create credentials or access other systems? |

Clearly distinguish what is confirmed, what is likely, and what cannot be determined due to missing logs. Never claim no data was accessed solely because no events were found if audit coverage is incomplete.

## 11. Eradication: Removing Root Causes and Persistence

Eradication takes place once the attacker is sufficiently contained to safely modify systems.

- Remove malware, phishing persistence, or malicious browser extensions.
- Reimage/re-enroll devices if integrity cannot be trusted.
- Rotate affected passwords, tokens, API keys, client secrets, certificates, and private keys.
- Remove unauthorized OAuth grants, factors, passkeys, trusted devices, and recovery paths.
- Fix modified conditional access, session policies, redirect URIs, trust relationships, or role assignments.
- Patch vulnerabilities, fix misconfigurations, and eliminate bypass paths.
- Revoke upstream/downstream credentials and verify revocation propagation.
- Check other accounts for credential reuse or impact from the same vector.

If the attacker obtained a password via phishing, merely deleting the phishing email from the inbox does not resolve the exposed credential. If the attacker compromised a mailbox, resetting the IdP password while leaving the mailbox session alive may allow the attacker to intercept new recovery links.

## 12. Recovering the Account to the Rightful Owner

Recovery is a sensitive authentication operation. If the attacker still controls the email, phone, device, or an old factor, the recovery flow can hand the account right back to the attacker.

### 12.1. Identity Verification

Select the workflow based on assurance and risk:

- Use a pre-incident verified contact channel not suspected of compromise.
- Require identity proofing or support verification per policy.
- Use independent factors that remain trustworthy; do not rely solely on a recently changed email.
- For privileged accounts, require dual approval or in-person/direct verification per procedure.
- Verify account ownership, tenant, and employee/customer records.
- Record the verifier, evidence reference, approval, and timestamp.

Never ask users to send passwords, OTPs, private keys, or recovery codes to support staff. Do not use weak security questions or public data as a substitute for identity proofing.

### 12.2. Credential Recovery

After verification:

1. Issue a new password or passwordless enrollment per policy.
2. Revoke all old sessions, tokens, factors, and recovery codes that could be controlled by the attacker.
3. Re-register MFA/passkeys on a trusted device.
4. Verify recovery email/phone and linked identities.
5. Revoke unnecessary OAuth grants, API keys, and app passwords.
6. Restore roles/groups after reviewing privilege changes.
7. Require reauthentication for sensitive applications.
8. Send notifications of security changes through a trusted channel.

Do not automatically restore all pre-incident factors or devices. Only re-add factors verified to be safe.

### 12.3. Recovering Privileged Accounts

For admin or high-privilege accounts:

- Use a controlled break-glass procedure.
- Dual control for resetting factors, restoring roles, or creating credentials.
- Grant temporary least-privilege access with an expiry.
- Enforce phishing-resistant MFA/passkeys/appropriate security keys.
- Audit privileged sessions and admin actions post-recovery.
- Review all service principals, access keys, and delegated grants managed by the account.

Never use another unverified admin account to reset a compromised account without auditing and approval.

## 13. Clean-State Validation Before Closing Containment

After recovery, verify that the attacker has no remaining access paths.

### 13.1. Validation Checklist

- Old passwords/credentials no longer work.
- Old sessions and refresh tokens are revoked per policy.
- Access tokens or downstream sessions are no longer accepted beyond expiry/deny policies.
- Unfamiliar MFA factors, passkeys, recovery codes, and contacts have been revoked.
- Unfamiliar OAuth consents, API keys, app passwords, and client credentials have been revoked.
- Affected certificates/private keys and workload identities have been rotated/revoked.
- Unfamiliar email forwarding rules/delegates/inbox rules have been removed.
- Devices have been inspected, cleaned, or reimaged.
- Roles/groups/policies have been restored or approved.
- Audit trails show no anomalous activity post-containment.
- User confirms they can sign in with new methods and receive no unexpected prompts.
- Alerts/detections are enabled with heightened post-incident monitoring.

### 13.2. Hypercare

During the heightened monitoring period:

- Monitor logins, MFA, sessions, token refreshes, and recovery changes.
- Monitor exports, payments, privilege changes, and API key creation.
- Alert if revoked credentials or devices continue appearing.
- Contact the user via a trusted channel if signs of re-compromise occur.
- Maintain owners and escalation paths until risk drops to closure criteria.

Hypercare duration depends on severity, token lifetimes, data sensitivity, and telemetry completeness; do not apply a single fixed duration to every incident.

## 14. Notification and Coordination

Communications must be accurate, timely, and avoid disclosing additional information to the attacker.

### 14.1. To Affected Users

Communicate:

- What has been confirmed and what is under investigation.
- Protective actions taken.
- How to sign in/recover safely through official channels.
- Signs to report, such as unexpected MFA prompts or unfamiliar sessions.
- Verified support channels.
- What users must not do: share OTPs, passwords, recovery codes, or install support tools from untrusted sources.

Do not send raw evidence, unverified attacker IPs, or control details that could help the attacker evade detection.

### 14.2. To Customers/Partners and Relevant Authorities

Legal/privacy and incident leadership assess notification obligations under applicable law, contracts, industry regulations, and data jurisdictions. Determine data categories, number of data subjects, likelihood of access/exfiltration, time of discovery, and notification deadlines. Do not infer legal obligations from a technical template alone.

### 14.3. To the Help Desk

- Provide identity verification and escalation procedures.
- Warn against social engineering impersonating users or IR staff.
- Pause factor resets via weak workflows if abuse is likely.
- Log every support action with actor, approval, and ticket.
- Never send passwords/OTPs or recovery secrets over chat/email.

## 15. Example: Investigating an ATO Sequence

Suppose a user reports an unfamiliar MFA prompt. Timeline:

| Time | Event | Assessment |
| --- | --- | --- |
| 08:41 | User clicks phishing link | Credential potentially harvested |
| 08:43 | Password login success from new device | Suspicious new session |
| 08:44 | 9 MFA push denials, 1 prompt approved | Indicator of MFA fatigue |
| 08:45 | New refresh token family | Session/token persistence established |
| 08:47 | Recovery email changed | Attacker may control recovery |
| 08:51 | OAuth consent granted for mail/files scope | Downstream access may persist |
| 08:56 | API data export | Possible exfiltration |
| 09:02 | User reports to help desk | Detection from user report |

### 15.1. Priority Actions

1. Open a High/Critical incident depending on privileges and data.
2. Preserve IdP, MFA, token, OAuth consent, mailbox, and API audit logs.
3. Revoke sessions/token families and OAuth grants; block ongoing exports.
4. Restore the recovery email after verifying through an independent channel.
5. Revoke unfamiliar factors/passkeys and re-enroll a phishing-resistant factor.
6. Inspect mailbox rules, forwarding, delegates, and app consents.
7. Identify exported data, recipients, timing, and downstream copies.
8. Inspect the endpoint/browser, remediate phishing, and reimage if needed.
9. Rotate related credentials and monitor during hypercare.

### 15.2. Why Password Reset Is Insufficient

The attacker may still retain refresh tokens, browser sessions, OAuth grants, recovery email access, MFA factors, or API keys. If only the password is reset, issued credentials can continue working under each system's semantics. Every persistence path must be verified and revoked.

## 16. Java: Incident State Model and Containment

The example below illustrates how to model incident state and audited containment requests. This is pseudocode, not a complete implementation.

~~~java
public enum AtoIncidentState {
    DETECTED,
    TRIAGED,
    CONTAINING,
    CONTAINED,
    INVESTIGATING,
    RECOVERING,
    HYPERCARE,
    CLOSED
}

public record AtoIncident(
    String incidentId,
    String principalRef,
    String tenantRef,
    String severity,
    AtoIncidentState state,
    Instant detectedAt,
    String incidentCommander
) {}

public record ContainmentRequest(
    String incidentId,
    String principalRef,
    Set<String> sessionRefs,
    Set<String> tokenFamilyRefs,
    String reason,
    String approvalRef
) {}

public interface IdentityContainment {
    void disableOrRestrictPrincipal(String principalRef, String reason);
    void revokeSessions(Set<String> sessionRefs, String reason);
    void revokeTokenFamilies(Set<String> tokenFamilyRefs, String reason);
}
~~~

### 16.1. Controlled Execution

~~~java
@Transactional
public void contain(ContainmentRequest request, Principal responder) {
    authorization.require(responder, "incident.account.contain",
        request.principalRef());
    approvalService.requireValid(request.approvalRef(), request.incidentId());

    incidentRepository.transition(
        request.incidentId(),
        AtoIncidentState.TRIAGED,
        AtoIncidentState.CONTAINING
    );

    identityContainment.disableOrRestrictPrincipal(
        request.principalRef(), request.reason()
    );
    identityContainment.revokeSessions(
        request.sessionRefs(), request.reason()
    );
    identityContainment.revokeTokenFamilies(
        request.tokenFamilyRefs(), request.reason()
    );

    outboxRepository.insert(
        AuditEvent.accountContainment(
            request.incidentId(),
            principalRefs.of(responder),
            request.principalRef(),
            request.reason(),
            request.approvalRef()
        )
    );
}
~~~

Production systems should not assume multiple identity/session/token stores share a single database transaction. Idempotent orchestration, stateful retries, timeouts, partial failure handling, and reconciliation are needed. If one revocation fails, the incident must reflect partial containment and continue retrying/escalating; never mark contained solely because one API call succeeded.

### 16.2. Do Not Auto-Disable on a Weak Signal

Automation can assist with session/token revocation on high risk, but requires confidence thresholds, evidence references, specific scope, approvals for broad actions, idempotency, auditing, and rollback/recovery paths. Never automatically lock an emergency admin account based solely on a single weak signal.

## 17. Illustrative Investigation Queries

SQL example to find credential lifecycle changes and new sessions around the time of an ATO:

~~~sql
SELECT
    event_time,
    actor_ref,
    subject_ref,
    event_type,
    resource_ref,
    outcome,
    reason_code,
    request_id
FROM identity_audit
WHERE subject_ref = :principal_ref
  AND event_time BETWEEN :start_time AND :end_time
  AND event_type IN (
      'authentication.success',
      'mfa.factor.enrolled',
      'mfa.factor.removed',
      'recovery.contact.changed',
      'session.created',
      'token.refresh',
      'token.revoked',
      'oauth.grant.created',
      'api_key.created'
  )
ORDER BY event_time;
~~~

KQL-style example to find session activity after an account is marked compromised:

~~~text
let Principal = "principal-ref";
let IncidentStart = datetime(2026-01-01T08:30:00Z);
IdentityAudit
| where TimeGenerated >= IncidentStart
| where SubjectRef == Principal or ActorRef == Principal
| project TimeGenerated, EventType, ActorRef, SubjectRef,
          ResourceRef, Outcome, SessionRef, TokenFamilyRef,
          ClientId, Audience, SourceNetworkRef, RequestId
| order by TimeGenerated asc
~~~

These queries are templates; table/field names and timestamps must match the actual SIEM. For delegated actions, filter both actor and subject; expand to linked identities, token families, devices, and downstream services. Do not export raw tokens into query results.

## 18. Common Response Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Only resetting the password | Refresh tokens, sessions, factors, or OAuth grants remain active | Revoke all related credentials and sessions |
| Only logging out in one browser | Server-side sessions and other devices persist | Server-side session/token revocation |
| Trusting a recently changed recovery email | Attacker receives the recovery link | Use an independent pre-incident verified channel |
| Sending OTP/recovery codes to support | Creates another credential exposure path | Identity proofing and workflows that never request secrets |
| Deleting old factors before verifying the user | Legitimate owner locked out, recovery easily abused | Plan factor transitions and dual control |
| Failing to check OAuth consents | Attacker retains mailbox/file access | Review and revoke grants/refresh tokens |
| Ignoring API keys/app passwords | Persistence continues via secondary credentials | Inventory and revoke by credential type |
| Failing to isolate infected endpoints | Attacker re-steals credentials post-recovery | EDR containment, clean/reimage |
| Disabling accounts without preserving evidence | Loss of context or hindered investigation | Snapshot/audit export when safe |
| Locking all accounts on a new IP | DoS for legitimate users | Risk-based, principal/device correlation |
| Marking contained prematurely | Downstream tokens/sessions remain valid | Reconciliation and propagation checks |
| Failing to assess exported data | Missed privacy/fraud impact | Scope by resource, data owner, and time window |
| Notifying via compromised mailbox | Attacker learns response plans or intercepts recovery | Independent contact channel |
| Failing to monitor post-recovery | Attacker returns via persistence | Hypercare and heightened detection |
| Not auditing IR actions | No record of who revoked/reset/overrode | Incident action auditing and approvals |
| Deleting phishing evidence too early | Loss of IOCs and initial vector | Preserve emails/headers/URLs per procedure |

## 19. ATO Process Test Matrix

| Scenario | Expected Result |
| --- | --- |
| Password exposed, no login yet | Credential protected/rotated per policy; existing sessions checked |
| Successful login after password spraying | Risk rises and correlation creates a case |
| MFA push fatigue leads to approval | Sessions/tokens investigated; risk-based containment |
| Attacker adds MFA factor | Unfamiliar factor revoked, owner recovery verified |
| Attacker adds passkey | Credential reference revoked; re-enrolled via trusted workflow |
| Recovery email changed | Recovery via new email paused until verified |
| Refresh token reuse | Token family revoked per issuer semantics |
| Offline JWT still valid after password reset | Gateway/resource policy blocks per containment plan |
| Unfamiliar OAuth grant | Grant and refresh tokens revoked; downstream sessions checked |
| New API key created | Key ID/owner/scope traced and unfamiliar key disabled |
| Certificate private key suspected exposed | Certificate/key revoked/rotated and trust propagation verified |
| Unfamiliar email forwarding rule | Rule/delegate removed after preserving evidence |
| Admin account compromised | Dual-control recovery, privileged session revocation, and audit |
| Endpoint has malware | Isolated, evidence preserved, cleaned/reimaged before re-trusting |
| Workload identity abused | Principal disabled/restricted, leases/tokens revoked, downstream secrets rotated |
| Session revoked at IdP but API still accepts token | Detection identifies propagation gap; gateway/resource containment |
| Multiple accounts share source IP | Do not lock all solely by IP; correlate cohorts and devices |
| User legitimately changes device | Verified via step-up, avoiding false positives without weakening policy |
| Support resets MFA | Actor, subject, approval, and evidence fully audited |
| Partial incident containment | State not marked contained; failed parts retried/escalated |
| IR automation re-runs | Actions are idempotent without duplicate side effects |
| Recovery complete | Unfamiliar old factors/sessions revoked; user confirms clean login |
| Unfamiliar login post-recovery | Hypercare alert and escalation function |
| Audit store missing events | Scope notes uncertainty; does not claim no access occurred |
| Legal/privacy review needs evidence | Read-only export with hash, access log, and chain of custody |

### Practice Scenario

A finance manager's account is phished. The attacker logs in with the password, bypasses push MFA after multiple prompts, adds a passkey on their own device, changes the recovery phone, creates an OAuth grant to read email and files, and creates an API key to call an export endpoint. The user reports the incident via the internal help desk number. The IdP has revoked the primary session, but an API gateway still accepts the unexpired access JWT; the mailbox has a forwarding rule to an external address.

**Task:** Create a response plan for the first hour, then recover and close the incident.

**Analysis Guidance:**

1. Assign an IC, set severity to High/Critical, open a case, and identify owners for IdP, endpoint, mailbox, API, and data.
2. Preserve IdP/MFA/passkey/recovery/token/OAuth/API gateway/mailbox audits; record event IDs, time ranges, and chain of custody.
3. Temporarily disable/restrict the account, revoke all sessions/refresh token families, and block the subject/token at the gateway and resource servers until the old JWT expires or is denied.
4. Revoke the unfamiliar passkey, recovery phone, OAuth grant, API key, and mailbox forwarding rule; check for other app passwords/delegates.
5. Isolate the user's device and investigate phishing/browser state; do not use the compromised mailbox or modified phone for recovery.
6. Verify the user via an independent channel; issue phishing-resistant factors, a new password, and verified recovery contacts.
7. Identify exported data, accessed emails/files, recipients, downstream copies, and notification obligations with legal/privacy.
8. Verify all old credentials are rejected, downstream sessions are revoked, API gateway propagation is complete, and the user signs in cleanly.
9. Monitor during hypercare, and review MFA fatigue, OAuth consent, token revocation, and recovery workflows.
10. Conduct a post-incident review to improve gateway revocation, factor enrollment alerts, help desk identity proofing, and phishing resistance.

## 20. Post-Incident Review and Improvement

After containment/recovery, the organization must identify root causes and failed controls. Do not ask only “who clicked the link?”; examine why the credential was accepted, why the attacker could add a factor, why tokens remained active, and why sensitive actions went undetected.

### 20.1. Review Questions

- Was the initial vector phishing, password reuse, malware, recovery abuse, or token theft?
- Which telemetry could have detected it earlier?
- Were MFA/passkeys phishing-resistant, and was enrollment protected?
- Did session/token revocation propagate to gateways and downstream services within SLA?
- Were recovery channels independent and identity-proofed?
- Were any secondary credentials or OAuth grants missed?
- Via which workflows could the help desk be socially engineered?
- Do APIs enforce resource/tenant-level authorization and appropriate rate limits?
- Does the audit trail have sufficient events, integrity, and retention?
- Did the user receive safe alerts and support?

### 20.2. Improvement Actions

- Enforce phishing-resistant MFA/passkeys for sensitive accounts.
- Add step-up/approval for factor enrollment, recovery changes, and OAuth consent.
- Reduce access/refresh token lifetimes or use sender-constrained tokens based on risk.
- Improve revocation propagation and gateway deny capabilities.
- Add auditing for tokens, sessions, factors, API keys, recovery, and linked identities.
- Restrict legacy auth, application passwords, and shared credentials.
- Harden email/recovery channels and help desk workflows.
- Improve device posture, endpoint detection, and browser security.
- Enhance post-login correlation detection: recovery change → token issuance → export.
- Practice tabletop and ATO tests regularly.

### 20.3. Metrics

| Metric | Purpose |
| --- | --- |
| Time to detect | From first activity to detection |
| Time to contain | From confirmation to blocking sessions/credentials |
| Revocation propagation | Time until revocation takes effect at each downstream service |
| Scope determination time | Time to identify affected accounts/resources/data |
| Recovery time | Time to restore access to the rightful owner |
| Persistence findings | Number of unfamiliar factors/tokens/grants/keys found |
| Re-entry rate | Rate at which attackers return post-containment |
| User impact | Number of users wrongly locked out, downtime, or support load |
| Evidence completeness | Completeness of audit/log/device evidence |

Set targets based on risk and actual architecture; do not optimize time-to-contain via indiscriminate revocations that cause outages.

## 21. Self-Check Questions

1. **What is account takeover?** An attacker gains or maintains control of a valid account against the rightful owner's intent.
2. **Why is resetting the password insufficient?** Sessions, refresh tokens, MFA factors, passkeys, OAuth grants, API keys, and recovery paths may remain active.
3. **When is containment needed before investigation finishes?** When the attacker is still active or harm is ongoing; preserve evidence as safely as possible.
4. **Why distinguish actor and subject?** Logs may show an account performing an action, without proving the real human controls the account.
5. **Should a recently changed recovery email be used to recover an account?** Not if it may be attacker-controlled; an independent verified channel is needed.
6. **What revocation challenge does offline JWT validation create?** Unexpired tokens may remain accepted if resource servers lack a denylist, introspection, or blocking policy.
7. **Where must you check for persistence?** Factors/passkeys, recovery, OAuth grants, API keys, app passwords, email rules, devices, certificates, and workload identities.
8. **Why must endpoints be isolated?** Malware or session stealers can re-capture new credentials immediately after recovery.
9. **When can an incident be closed?** When containment, revocation, scope, eradication, recovery, validation, and monitoring meet criteria; uncertainty must be explicitly documented.
10. **What should a post-incident review focus on?** Root causes and control gaps, not merely user behavior.

**Key Takeaway:** Account takeover response must address the entire identity chain. Confirm and classify the incident, preserve evidence, contain the account/sessions, revoke tokens/factors/recovery/OAuth/API keys, hunt for persistence, determine affected data, and recover the rightful owner via a trusted channel. Close the incident only after downstream revocation is verified, devices and recovery paths are clean, audits suffice for reconstruction, and a post-recovery monitoring plan is in place.
