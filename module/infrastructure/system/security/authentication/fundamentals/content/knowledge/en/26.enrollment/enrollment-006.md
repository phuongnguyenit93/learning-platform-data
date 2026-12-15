# Enrollment approval

**Enrollment approval** is the process of reviewing and authorizing a request to register an identity, account, or authentication method so it becomes valid within a system. In enterprise environments, a person may self-submit details and initiate registration, yet the system still needs to verify identity, check eligibility to join, assess risk, and confirm that the new credential actually binds to the right account. For sensitive mechanisms like passkeys, security keys, client certificates, or administrative privileges, approval requires explicit controls.

This lesson belongs to the **Enrollment** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Learners will distinguish identity proofing from enrollment and approval; determine who holds approval authority; design request states, verification, and credential binding; protect flows for adding passwords, MFA, passkeys, certificates, and identity federation; and govern notifications, auditing, revocation, and exception handling.

Key point to remember: **approval is a policy-based administrative decision, not a new authentication factor**. A manager clicking Approve does not by itself prove the requester is the right subject; a valid login session likewise does not mean the user is authorized to self-enroll any credential or receive any role. The system must verify identity, authority, proof of credential control, and permitted scope.

## 1. Where do enrollment and approval sit in the identity lifecycle?

Enrollment is the process of introducing a subject, account, or authenticator into a system and establishing a trusted binding. Approval is a control point within that process where an authorized person or policy decides whether the request may proceed.

A process typically includes these stages:

1. **Initiation:** a user, administrator, or source system creates an enrollment request.
2. **Identity/account resolution:** identify the target account and tenant from an authoritative data source.
3. **Proofing:** collect and check evidence to verify identity or account control commensurate with risk.
4. **Credential registration:** create or enroll an authenticator, such as a passkey, TOTP, security key, or client certificate.
5. **Approval:** an authorized person or policy reviews identity, method, privilege scope, and request risk.
6. **Binding and activation:** bind the verified credential to the right account, and only then allow use.
7. **Notification and audit:** notify the outcome, preserve an audit trail, and provide a way to report unrequested changes.
8. **Lifecycle management:** renew, replace, revoke, and review credentials throughout their active lifetime.

Not every system requires manual approval. A low-risk enrollment can be auto-approved by policy once proofing and checks pass. Manual approval or dual control is better suited for privileged accounts, trust modifications, high-privilege certificates, enrollments from unfamiliar devices, or recoveries that could displace existing factors.

### 1.1. Example: employee enrolling a passkey

A new employee has an account provisioned from the HR system. They sign in using a temporary bootstrap method, register a passkey on a corporate device, and request activation of administrative application access.

The system must answer distinct questions:

- Was the account created from a trusted HR source and placed in the right tenant?
- Does the person registering genuinely control that account?
- Was the passkey created for the right RP ID with proof of possession of the corresponding private key?
- Do the device and authenticator type satisfy policy for an administrative account?
- Who holds authority to approve activating administrative access?
- Is the approval bound to the specific credential and request, or could it be reused for another passkey?

Only when all mandatory conditions pass are the credential and corresponding privileges activated.

## 2. Distinguishing identity proofing, authentication, enrollment, and approval

These four concepts are related but answer different questions.

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Identity proofing** | Is the claimed person or organization genuinely the subject the system identifies? | Matching HR records, checking documents, or verifying via an approved workflow. |
| **Authentication** | Does the person performing the action control a registered credential? | Signing in with a passkey, password, and MFA. |
| **Enrollment** | Which account or authenticator is created and bound to which subject? | Registering a security key and saving its public key to an account. |
| **Approval** | Does an authorized subject or policy permit this request to proceed? | Manager approving access to a privileged application. |

Approval cannot replace proofing. If the requester's identity has not been verified, a manager clicking approve does not make that evidence valid. Conversely, successful proofing does not automatically grant access to all systems; access still requires approval by role and scope.

### 2.1. Do not confuse assurance levels with approval

Assurance frameworks such as Identity Assurance Level (IAL), Authenticator Assurance Level (AAL), or Federation Assurance Level (FAL) describe distinct assurance properties of proofing, authentication, and federation. Approval is an organizational workflow decision. A request approved by two managers does not automatically achieve a high AAL; a phishing-resistant passkey likewise does not prove the registrant is permitted into a tenant.

Policy should specify both technical and governance conditions. For instance: an administrative account must have identity proofing meeting organizational requirements, enroll a phishing-resistant authenticator with user verification, be approved by two independent approvers, and receive only appropriately scoped roles.

## 3. Types of enrollment that may require approval

Approval is not only for account creation. In authentication systems, many actions that alter trust or access are also enrollments or re-enrollments.

| Request type | Example | Why approval may be needed |
| --- | --- | --- |
| **Account enrollment** | Creating an employee or partner account. | Confirm identity source, tenant, sponsor, and relationship duration. |
| **Authenticator enrollment** | Adding a passkey, TOTP, security key, or smart card. | The new credential becomes a valid login method for the account. |
| **Authenticator replacement** | Replacing a lost device or adding a backup method. | Could be a recovery attack attempting account takeover. |
| **Privileged enrollment** | Registering a method for an admin, IAM operator, or approver. | Mistakes can impact multiple accounts or the entire system. |
| **Certificate enrollment** | Issuing a client certificate for a workload or user. | Certificates can authenticate services or grant access per trust policy. |
| **Federation enrollment** | Connecting an external IdP or tenant. | Alters issuer, subject mapping, and trusted identity sources. |
| **Recovery enrollment** | Issuing recovery codes or a new recovery method. | Recovery can become a bypass around current MFA. |
| **Role/access enrollment** | Adding a user to a group or application role. | Authenticating the right person does not imply granting new privileges. |

Determine approval based on the **consequences of the request**, not merely the operation name. For example, adding a passkey to a standard employee account may be self-service after re-authentication; adding a passkey to a break-glass administrator or rotating production signing keys requires stronger controls.

## 4. Who can approve?

An approver must hold authority over the target account, resource, or requested change. Approver roles may come from direct managers, application owners, tenant administrators, the security team, PKI administrators, or a policy engine.

### 4.1. Separating requester, verifier, approver, and executor

For high-risk operations, one person should not simultaneously request, verify, approve, and execute.

| Role | Responsibility | Necessary boundaries |
| --- | --- | --- |
| **Requester** | Submits request, states purpose and target account/resource. | Cannot self-approve requests when policy requires independence. |
| **Verifier** | Checks identity, data sources, and proof of account/credential control. | Cannot skip proofing merely because the requester is a familiar colleague. |
| **Approver** | Decides whether to permit based on policy, scope, and risk. | Approves only within authority scope; cannot alter request contents after approval. |
| **Executor** | Activates the credential or grants approved privileges. | Executes only the exact approved request/version. |
| **Auditor** | Reviews evidence, approvals, and outcomes. | Has independent read access; cannot alter original events. |

In simpler workflows, verifier and approver may be the same role if policy allows. For high privileges, require separation of duties (SoD), dual approval, or an independent policy engine.

### 4.2. Authority must be checked server-side

Never trust `approved=true`, an approver email, or a display name sent by the client. The server must identify the actor from an authenticated session and check current role, tenant, resource scope, management relationship, and policy at the time of approval.

If an approver just had their role revoked or left the organization, their new approval must be rejected. A valid approval must have an actor identity, timestamp, request ID, policy/version, and auditable outcome.

## 5. Approval must bind to specific request contents

A critical flaw is approving a generic request and then allowing the system to modify an account, credential, or privilege that the approver never reviewed.

Approval must bind to an immutable **request snapshot** or fingerprint of critical fields:

- Target account/user identity and tenant.
- Authenticator or credential type being registered.
- Credential ID or public key fingerprint if already available.
- RP ID/origin for WebAuthn, or issuer/subject for federation.
- Requested role, scope, application, or resource.
- Purpose, ticket, sponsor, and expiration.
- Risk, proofing evidence, and policy version.
- Timestamp, approver, and decision validity period.

If any critical field changes after approval, the request must return to pending or require re-approval. Never use an approval for passkey A to activate passkey B; never use an approval granting tenant A privileges for tenant B.

### 5.1. One-time approval tokens or challenges

A system can generate a random approval reference or challenge bound to the request. The executor may proceed only when the reference is valid, unused, and matches the request fingerprint. Across multiple nodes, transitioning from `approved` to `executed` must be atomic.

An approval reference is not a credential for user login. It is workflow evidence that a specific decision was recorded.

## 6. Sample enrollment approval flow

The example below illustrates an employee enrolling a passkey and requesting internal application access.

```mermaid
flowchart TD
    A["Employee initiates enrollment"] --> B["Resolve account from HR source"]
    B --> C["Verify session and required proofing"]
    C --> D["Create WebAuthn challenge and register passkey"]
    D --> E["Server verifies registration response"]
    E --> F["Store credential in pending state"]
    F --> G["Evaluate risk and policy"]
    G --> H{"Is approval required?"}
    H -->|"No"| I["Auto-approve per policy"]
    H -->|"Yes"| J["Send request snapshot to approver"]
    J --> K{"Is approver authorized and approves?"}
    K -->|"No"| L["Reject or request additional evidence"]
    K -->|"Yes"| M["Record approval bound to fingerprint"]
    I --> N["Verify binding and activate"]
    M --> N
    N --> O["Notify and record audit"]
    L --> P["Revoke/delete pending credential per policy"]
```

Technical steps must be ordered so a credential cannot be used to sign in before policy-required approval is satisfied. Depending on architecture, you can store the public key in a `pending` state after ceremony verification, or create the active credential record only after approval; the key requirement is that all authentication endpoints reject pending credentials.

### 6.1. Request states

A state machine may include:

| State | Meaning | Valid transitions |
| --- | --- | --- |
| `draft` | User is preparing the request. | `submitted` or `cancelled`. |
| `submitted` | Request submitted and awaiting checks. | `proofing`, `pending_approval`, or `rejected`. |
| `proofing` | Identity/evidence verification in progress. | `pending_approval`, `approved`, or `rejected`. |
| `pending_approval` | Required evidence satisfied, awaiting approver. | `approved`, `rejected`, or `expired`. |
| `approved` | Valid approval decision recorded. | `activated`, or `expired` if not executed in time. |
| `activated` | Credential/privileges activated. | `revoked` or other lifecycle states. |
| `rejected` | Request rejected. | New request if warranted; never edit old request to bypass approval. |
| `expired` | Request or approval expired. | Create a new transaction with fresh evidence. |
| `cancelled` | Requester cancelled before activation. | Create a new request if needed. |
| `revoked` | Activated credential/privileges revoked. | Re-enroll via a new workflow. |

Never let the client transition states directly by sending an arbitrary value. State transitions must be executed by the server after checking preconditions, actor, and current state. Transitions must prevent race conditions and handle idempotency.

## 7. Proofing before approval

Approvers need sufficient information to decide, but should not be asked to investigate identity using untrusted data. Proofing workflows must be defined upfront.

### 7.1. Authoritative data sources

For employees, the source may be an HR directory or organization-designated personnel system. For partners, it may be sponsor workflows, contracts, and verified contact lists. For individual consumers, it may be a proofing method aligned with risk and regulatory requirements.

Email confirmation proves only mailbox access at that time; it does not implicitly prove legal identity or organizational authority. Phone numbers, display names, profile photos, or colleague vouches likewise do not constitute strong proofing evidence on their own.

### 7.2. Evidence must fit the purpose

- Standard account registration may use a pre-verified identity source and email control confirmation.
- Adding a new authenticator must prove the actor controls the current account, typically via re-authentication or step-up.
- Admin enrollment or recovery changes require stronger evidence and independent approval.
- Issuing client certificates for workloads requires verifying owner, service identity, environment, and key usage permissions.
- Linking an IdP requires verifying issuer, subject mapping, tenant, and admin authority.

Do not collect document copies, biometrics, or sensitive data beyond necessity. Store only proofing outcomes, sources, timestamps, and necessary references per retention policy.

## 8. Approval by authenticator type

Approval needs to understand the credential type being added and its technical conditions.

### 8.1. Passwords

Password registration or reset typically does not require per-action manager approval if the user is authenticated and self-service satisfies policy. However, helpdesk-assisted resets, bootstrap password setup, recovery info changes, or privileged account resets may require additional verification and approval.

The server must store a password verifier using proper password hashing, never plaintext passwords. Approval must never send passwords to approvers or via email.

### 8.2. TOTP and push authenticators

TOTP enrollment typically generates a secret/seed and requires the user to prove configuration by returning a valid code. The seed is a secret; never include it in tickets or approval screens.

If approval is needed, the approver views only safe metadata: account, authenticator type, timestamp, proofing status, and risk signals. They have no need to see the TOTP seed or OTP. Push enrollment must verify device/app binding and provide a way to reject unrecognized enrollments.

### 8.3. Passkeys and security keys

For WebAuthn, the server creates the challenge, RP ID, and user context; the authenticator creates the credential and returns an attestation/credential response. The server must verify challenge, origin, RP ID hash, credential data, and user verification per policy before binding the public key.

Approval may be required for privileged accounts or non-compliant devices. It must bind to the exact credential ID/public key fingerprint and target account. Never let an approver approve a generic "add passkey" request where the requester can subsequently submit any arbitrary public key.

Attestation can provide signals about authenticator model or provenance depending on attestation type, but is not absolute proof that the device is safe or the registrant is the account owner. Request and store attestation only when your threat model genuinely requires it; consider privacy and compatibility.

### 8.4. Certificates and workload identities

Certificate enrollment must bind the request to the user/workload identity, Subject/SAN, issuer/CA, key usage, extended key usage, lifetime, environment, and owner. Approvers need to review usage scope and the impact if the private key leaks.

Private keys should be generated and kept in appropriate protected storage, such as a TPM/HSM or secret/key manager per architecture. Approval must never become a process of emailing private keys. The CA issues a certificate only after verifying the request, requester authority, and issuance policy.

### 8.5. Federation and identity linking

Adding an IdP or external account link can alter trusted identity sources. Approval must review issuer/entity ID, metadata provenance, endpoints, signing keys, tenant, subject mapping, and mapped groups/roles.

Never automatically merge accounts merely because an email from a new IdP matches an existing email. Require verifying control over the target account and approving mapping changes commensurate with risk.

## 9. Risk-based approval and step-up

Not every request requires the same number of approvers. Policy can evaluate:

- Account type: personal, employee, service account, or administrator.
- Action: adding an authenticator, changing recovery, granting roles, switching IdPs, or issuing certificates.
- Privilege level: data read, data write, tenant admin, token signing, or CA admin.
- Session state: last login time, method used, user verification, and session age.
- Device and context: managed device, risk signals, anomalous location, network origin.
- History: recent enrollment count, consecutive changes, failed proofing, or unusual approvals.
- Blast radius: single user, single tenant, or multiple tenants.

### 9.1. Example policy matrix

| Request | Reference controls |
| --- | --- |
| Employee adds a second passkey to a regular account | Re-authentication, WebAuthn verification, notification; auto-approve if policy passes. |
| Employee loses phone and resets MFA | Recovery proofing, revoke old methods, notification; helpdesk approval per policy. |
| Add passkey for tenant administrator | Step-up with existing method, device check, two independent approvers or security review. |
| Issue certificate for production service | Workload owner approval, PKI policy, SAN/EKU/environment binding, audit. |
| Connect new IdP for tenant | Tenant admin approval, metadata/issuer/key checks, security review, and pre-activation testing. |
| Add recovery method after suspected account compromise | Pause changes, enhanced proofing, revoke suspicious sessions/credentials, and independent approval. |

This table is a design example, not a mandatory baseline for all organizations. Organizations must define specific thresholds and approval authorities in policy.

### 9.2. Step-up does not mean approval

Step-up requires the user to re-verify using a stronger method or authenticate close to the operation. Approval is a decision by another person/policy. A request may need both: the requester steps up to prove account control, and then an independent approver confirms authorization to register a privileged credential.

## 10. Defending against approval phishing and social engineering

Attackers frequently exploit urgency, operational pressure, or context-poor approval UIs. A bogus request may be framed as "urgent MFA reset needed", "phone replacement", or "account locking soon".

Safeguards:

- Approvers must sign in with their own dedicated account and privilege-appropriate MFA.
- Display the exact target account, tenant, credential type, scope, device, and reason.
- Never approve solely based on out-of-band emails or chat messages.
- For high-risk actions, verify the requester via a pre-existing independent channel, not a new phone number/email supplied by the request itself.
- Require re-authentication for the approver before approving privileged changes.
- Alert when an approver receives an unusual volume of requests or a requester repeatedly pushes for urgency.
- Disallow modifying a request after approval; changes require a new request.
- Give approvers the ability to reject, request additional evidence, or escalate to security review.

Approval UIs should present the **meaning and impact** of the action, not merely technical IDs. For example, displaying "Add a new passkey to tenant A administrator account" is clearer than a button labeled "Approve credential operation".

## 11. Notifications and catching unauthorized enrollment

After an authenticator or recovery method is added, users need to know what changed and how to report if they did not initiate it.

Notifications should be sent via a registered channel sufficiently independent from the changed attribute. When changing a recovery email, do not notify only the new email; notify the previously verified channel or another independent channel per policy.

Notifications should state:

- Which account and tenant were modified.
- Which authenticator type or privilege was added/removed.
- Timestamp and device/context details to the extent safely shareable.
- Request/ticket reference and approval status.
- How to revoke or contact security if the operation was not requested.

Never include secrets, recovery codes, private keys, TOTP seeds, or tokens in notifications. Notifications do not replace auditing and must not contain data allowing someone reading the email to take over the account.

## 12. Audit trail and approval evidence

Enrollment approval needs an audit trail sufficient to answer who requested, who verified, who approved, which credential was bound, which policy applied, and when activation occurred.

An illustrative audit event:

```json
{
  "event_id": "evt-71c2",
  "timestamp": "2026-11-22T06:15:00Z",
  "request_id": "enr-4f82",
  "actor_id": "staff-27",
  "actor_role": "tenant_security_approver",
  "action": "authenticator.enrollment.approve",
  "target_user_id": "usr-57",
  "tenant_id": "org-7",
  "credential_type": "webauthn",
  "credential_fingerprint": "sha256:public-key-fingerprint",
  "policy_version": "enrollment-policy-v3",
  "approval_id": "apr-93a1",
  "result": "approved"
}
```

The example contains no private keys, tokens, or authenticator secrets. Audit events should be written to a store with administrative permissions separated from enrollment operators. If an approver can delete both requests and logs, the process lacks independent evidence.

Important fields:

- Request ID and correlation ID across services.
- Verified actor identity, role, and tenant.
- Target account/identity and credential metadata.
- Proofing method/result and reference to protected evidence.
- Approval decision, approver, timestamp, reason code, and policy version.
- Before/after state and activation/revocation result.
- Request source and necessary device/risk context.

Never write passwords, OTPs, TOTP seeds, recovery codes, private keys, access/refresh tokens, cookies, or full ID document data to logs.

## 13. Revocation, rejection, and cleanup

Approval is not a permanent decision. Requests may be rejected, expire, or be cancelled, and activated credentials may be revoked once errors are discovered.

- **Rejected:** record an appropriate reason without exposing details that help attackers tune attacks.
- **Expired:** delete or invalidate challenges/approval references; disallow reuse.
- **Cancelled:** requester cancelled; pending credentials must be cleaned up per policy.
- **Revoked:** invalidate the credential at the RP/IdP/CA and inspect resulting sessions/tokens.
- **Superseded:** old credential replaced; ensure the new credential works before revoking if lockout avoidance is needed.
- **Abandoned:** uncompleted request; delete pending data after TTL and preserve minimal audit.

When a credential was mistakenly activated, identify sessions/tokens issued from it and revoke them as system capabilities allow. Deleting a row in a management UI does not guarantee all replicas, sessions, or issued tokens are invalidated.

## 14. API and pseudocode for enforcing approval

A secure enrollment API should separate request submission, approval decisions, and activation. The client must never select the final state.

Conceptual endpoint examples:

```http
POST /v1/enrollments
GET  /v1/enrollments/{requestId}
POST /v1/enrollments/{requestId}/approve
POST /v1/enrollments/{requestId}/reject
POST /v1/enrollments/{requestId}/activate
POST /v1/enrollments/{requestId}/cancel
```

Actual endpoints must enforce authorization by actor, tenant, and request state. Prevent the requester from calling the approve endpoint under the same principal when policy requires an independent approver.

### 14.1. Server-side pseudocode

```text
submitEnrollment(request, requester):
    require requester is authenticated
    account = resolveTargetAccountFromTrustedDirectory(request.accountRef)
    require requesterMayEnrollFor(requester, account)

    proofing = verifyRequiredIdentityAndAccountControl(requester, account)
    require proofing.satisfies(policyFor(request.credentialType, account))

    credentialEvidence = validateRegistrationCeremony(request.credentialResponse)
    requestSnapshot = freeze({
        accountId: account.id,
        tenantId: account.tenantId,
        credentialType: request.credentialType,
        credentialFingerprint: fingerprint(credentialEvidence.publicKey),
        requestedRoles: request.roles,
        purpose: request.purpose,
        policyVersion: currentPolicy.version
    })

    decision = evaluateEnrollmentRisk(requestSnapshot, proofing)
    status = decision.requiresApproval ? "pending_approval" : "approved"

    saveEnrollmentAtomically(
        requestSnapshot,
        credentialEvidence,
        proofing.reference,
        status,
        shortExpiry
    )
    audit("enrollment.submitted", requestSnapshot)
    return requestId


approveEnrollment(requestId, approver):
    require approver is authenticated with required stepUp
    enrollment = loadEnrollmentForUpdate(requestId)
    require enrollment.status == "pending_approval"
    require nowUtc() < enrollment.expiresAt
    require approverMayApprove(approver, enrollment.snapshot)
    require approver.id != enrollment.requesterId
    require approvalPolicySatisfied(enrollment, approver)

    recordApprovalAgainstFingerprint(
        requestId,
        hash(enrollment.snapshot),
        approver.id,
        currentPolicy.version
    )
    transitionStateAtomically(requestId, "approved")
    audit("enrollment.approved", requestId, approver.id)


activateEnrollment(requestId, executor):
    enrollment = loadEnrollmentForUpdate(requestId)
    require enrollment.status == "approved"
    require approvalMatchesCurrentSnapshot(enrollment)
    require credentialProofStillValid(enrollment)
    require targetAccountIsActive(enrollment.accountId)
    require policyStillAllowsActivation(enrollment)

    activateCredentialAndBindToAccount(enrollment)
    transitionStateAtomically(requestId, "activated")
    notifyAccountThroughIndependentChannel(enrollment)
    audit("enrollment.activated", requestId, executor.id)
```

Pseudocode expresses principles only. Production systems need database transactions, idempotency handling, fine-grained authorization, challenge protection, request throttling, and error handling. If approval is recorded but activation fails, maintain explicit retry state; never issue duplicate credentials or bypass fingerprint checks.

### 14.2. Mandatory conditions before activation

Before activating, re-verify:

- Request has not expired, been cancelled, or been revoked.
- Current snapshot matches the approved content.
- Credential proof/public key still matches the verified request.
- Account and tenant remain active, and requester still holds permission.
- Approver remains authorized per policy or approval remains valid per rules.
- No new risk events require re-review.
- Credential is not already bound to another account or activated in another transaction.

Re-checking prevents the window between approval and activation from being exploited to alter the target or request content.

## 15. Practice scenario: helpdesk request to reset MFA for an administrator

**Context:** Someone calls the helpdesk claiming they lost their phone and cannot use MFA. They ask an agent to reset MFA for an administrator account. The agent locates the account by email and receives a ticket marked "urgent". The legacy process allows the agent to verify using a few profile details, self-approve, and reset directly.

**Risk analysis:**

1. Email or profile details may be leaked; they do not adequately prove the caller owns the account.
2. The target account holds high privileges, making the impact of an erroneous recovery severe.
3. One agent holds verification, approval, and execution rights simultaneously.
4. There is no step-up, independent channel, notification, or separated audit.
5. An attacker could add their own authenticator, sign in, and proceed to alter roles or recovery settings.

**Redesign:**

- Pause self-service recovery for privileged accounts when risk signals are high.
- Verify the requester through a defined proofing workflow using pre-existing independent sources/channels.
- Require a security approver or two independent approvers per policy.
- Bind the approval to the account, credential action, and request snapshot; disallow changing targets after approval.
- Revoke the lost authenticator, evaluate current sessions/tokens, and require verified new enrollment.
- Notify via an independent channel, write audits to a separated log store, and monitor post-recovery activity.

**Exercise:** If the requester is a genuine administrator but the approver is unavailable, should approval be skipped? Only use a pre-defined break-glass workflow: scoped privileges, short duration, strong verification, immediate alerts, independent auditing, and post-incident review. Never invent ad-hoc exceptions while handling a ticket.

## 16. Enrollment approval design checklist

- [ ] Distinguish identity proofing, authentication, enrollment, and approval.
- [ ] Determine account, tenant, and authoritative identity source before creating credentials.
- [ ] Define which enrollments are automatic and which need one approver or dual control.
- [ ] Verify the approver has authority over the right tenant, account, resource, and action.
- [ ] Separate requester, verifier, approver, and executor for high-risk operations.
- [ ] Require step-up for requester/approver when appropriate; never treat approval as an MFA factor.
- [ ] Bind approval to a request snapshot/fingerprint covering target, credential, scope, tenant, and policy version.
- [ ] Disallow modifying critical request details after approval; changes require re-review.
- [ ] Verify the registration ceremony and proof-of-possession before activation.
- [ ] Pending credentials must not be usable for login or granting access.
- [ ] Apply distinct policies for passkeys, TOTP, certificates, recovery, and federation.
- [ ] Do not treat email, SMS, or colleague vouches as sufficiently strong proofing by default.
- [ ] Notify via an independent channel when adding, replacing, or revoking authenticators.
- [ ] Audit actor, approver, request, credential fingerprint, policy version, and outcome; never log secrets.
- [ ] Use a state machine, TTLs, idempotency, and atomic transitions to prevent replay/races.
- [ ] Handle rejection, cancellation, expiration, abandoned requests, revocation, and cleanup.
- [ ] Test revoked approvers, tenant mismatches, altered snapshots, and replayed approvals.
- [ ] Maintain a break-glass workflow with bounds, alerts, and independent post-review.

## 17. Self-check questions

**1. Is enrollment approval an authentication factor?**  
No. Approval is an administrative or policy decision allowing a request to proceed; it does not prove the requester controls an authenticator.

**2. Does manager approval replace identity proofing?**  
No. An approver may confirm business need or authority, but identity and account control must be verified through an appropriate proofing workflow.

**3. Why must approval bind to the credential's fingerprint?**  
To ensure the approver authorized the exact public key/credential and target account. If the credential changes afterward, the old approval no longer applies.

**4. Should pending credentials be allowed to sign in?**  
No. Credentials that have not passed all mandatory checks and approvals must be rejected at authentication endpoints until activation completes.

**5. When is dual control needed?**  
For high-impact changes such as administrator enrollment, production certificate issuance, trust anchor changes, or recoveries that could take over an account. One person should not control the entire workflow alone.

**6. Does email verification prove legal identity?**  
No. It typically proves only mailbox access; other proofing sources are needed when the purpose requires higher assurance.

**7. What happens if a request changes after being approved?**  
Reject activation under the old approval and return the request to review or create a new request. An approval applies only to the approved snapshot.

**8. Why are notifications needed after adding a passkey?**  
So the account owner becomes aware of unauthorized enrollment and can report and revoke the credential/session before damage spreads.

**9. If approval succeeds but activation fails, how should it be handled?**  
Preserve clear workflow state, perform idempotent retries, and re-verify that snapshot/approval remain valid; never create duplicate credentials or skip checks.

**10. Can break-glass bypass all controls?**  
No. It is a pre-defined emergency workflow with scope, duration, alerts, independent auditing, and post-incident review.

**Takeaway:** Enrollment approval ensures that adding accounts, authenticators, certificates, or identity sources happens with proper authority and scope. Proof first, verify credentials, bind approvals to immutable request contents, separate duties by risk, activate only after all conditions pass, and maintain notifications, auditing, and revocation throughout the lifecycle.
