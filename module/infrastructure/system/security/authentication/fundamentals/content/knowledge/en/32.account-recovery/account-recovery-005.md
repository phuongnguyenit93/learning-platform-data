# Identity Re-Verification — Re-Verifying Identity During Account Recovery

> **Chapter:** Account recovery  
> **Topic:** Identity re-verification  
> **Scope:** Security Authentication Fundamentals — re-verifying a requester seeking to recover account control, evaluating evidence and trust levels, defending against impersonation and social engineering, securely restoring credentials, and protecting the post-recovery account lifecycle.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish identity re-verification from reauthentication, multi-factor authentication, and initial identity proofing.
2. Explain why account recovery is a security workflow that can become the weakest bypass in a system.
3. Choose evidence appropriate to the account's risk level and recoverability requirements.
4. Assess the limitations of recovery codes, trusted devices, email/phone, identity documents, biometrics, and the helpdesk.
5. Design a recovery transaction with state, challenges, expiry, approvals, and auditing.
6. Prevent attackers from using SIM swaps, email compromise, deepfakes, forged documents, or social engineering to take over accounts.
7. Revoke old credentials/sessions, enroll new credentials, and enforce post-recovery restrictions.
8. Protect personal data while collecting and storing verification evidence.
9. Build a test suite covering legitimate recovery, impersonation, replay, race conditions, insider support abuse, and privileged account recovery.

## 1. What Is Identity Re-Verification?

**Identity re-verification** is the process of re-verifying that a person requesting account recovery has sufficient evidence to be recognized as the legitimate subject of that account. It is used when users lose access, lose an authenticator, change devices, lose access to recovery channels, or when the system suspects account compromise.

For example, an employee loses the phone holding their passkey and MFA app and requests to enroll a new phone. The system should not simply send a link to an email address provided in the request and allow replacing all authentication factors. It must verify the request against previously established evidence or a recovery workflow with commensurate assurance, then revoke old credentials and authorize enrolling new ones.

Identity re-verification is part of **account recovery**. The goal is not merely helping the user back into the system, but avoiding granting control of the account to the wrong person.

### Questions to Answer

- Is the requester the account owner or an authorized representative?
- Was the available evidence bound to the account beforehand, or merely declared in the request?
- Could an attacker compromise that evidence simultaneously?
- Does the achieved confidence level suffice for the account type and recovery action?
- Who approves recovery, and how is the decision recorded?
- Which old credentials must be revoked?
- After recovery, does the system need to restrict actions or increase monitoring?

## 2. Distinguishing Identity Re-Verification from Related Concepts

| Concept | Goal | Example |
| --- | --- | --- |
| **Authentication** | Prove control over an account's credential | Signing in with a passkey |
| **Reauthentication** | Re-authenticate an account that already has a session | Using a passkey before a sensitive action |
| **Identity proofing** | Establish initial identity to a defined assurance level | Verifying a new user's records at account creation |
| **Identity re-verification** | Re-verify subject evidence during recovery or elevated risk | Recovering an account after losing all authenticators |
| **Credential recovery** | Restore or replace an authentication method | Revoking an old passkey and enrolling a new passkey |
| **Account recovery** | Restore control and access state of an account | Verifying the account owner, replacing credentials, unlocking the account |
| **Authorization** | Decide what a subject is permitted to do | Granting an employee view-only access to records |

A successful sign-in with an old password may constitute authentication evidence, yet not suffice to re-verify identity if an attacker has already compromised that password. Conversely, verifying an identity document during recovery does not itself create a session or grant access; the system must still complete credential and authorization workflows.

## 3. Why Account Recovery Is a Critical Security Boundary

A system may protect login with phishing-resistant passkeys, MFA, rate limits, and a risk engine. Yet if an attacker only has to persuade the helpdesk to change the recovery email or send a code to a hijacked SIM, strong sign-in controls are rendered ineffective.

Recovery often has characteristics that amplify risk:

- Users have lost credentials, making ownership harder to prove;
- They may be panicked or under time pressure;
- Attackers can actively fabricate a "lost device" scenario;
- Recovery channels like email/phone may be weaker than primary login methods;
- Support staff hold privileges to override or reset credentials;
- Recovery can alter multiple factors at once and establish attacker persistence.

**Account protection is bounded by the weakest exploitable recovery path.** Therefore, recovery requires its own threat model, assurance level, auditing, and change controls.

## 4. Evidence Model and Confidence Levels

No single type of evidence fits every scenario. Systems should evaluate evidence by source, recency, independence, compromise susceptibility, and binding to the account.

### Common Evidence Categories

| Category | Examples | Value and limitations |
| --- | --- | --- |
| **Pre-enrolled credential** | Backup passkey, security key, smart card | Strong when proving possession and previously bound to the account |
| **Pre-issued recovery secret** | Single-use recovery code | Useful when generated/stored safely; can be stolen or phished |
| **Trusted device** | Enrolled device, device-bound key | Useful if device proof remains valid; devices can be lost or compromised |
| **Verified contact channel** | Previously verified email/phone | Supports notifications or part of the flow; vulnerable to takeover, SIM swap, or forwarding |
| **Enterprise identity source** | Corporate IdP, HR directory, tenant admin | Trustworthy when the source and approval workflow are protected |
| **Identity document** | Passport, government-issued ID | Requires checking authenticity, subject match, validity, and suitability; documents can be forged or stolen |
| **Biometric/liveness** | Face matching and liveness detection | Can assist workflows; subject to false matches, false rejects, deepfakes, and biometric data risks |
| **Helpdesk/knowledge** | Support staff, historical details | Susceptible to social engineering; should not rely on public data or weak security questions |
| **Contextual signals** | Familiar device, login history, network | Supporting signals only; do not prove identity on their own |

### Multi-Dimensional Evidence Evaluation

Every piece of evidence should be assessed across:

- **Binding:** was it linked to the account before recovery began?
- **Control:** does the requester prove active control over the evidence?
- **Authenticity:** can the source or evidence be forged or tampered with?
- **Independence:** is it independent of other channels that could be compromised together?
- **Freshness:** is the evidence recent enough for the current decision?
- **Revocation:** can the system tell whether it was lost, revoked, or replaced?
- **Privacy:** is collecting it necessary and proportionate?

Two pieces of evidence both relying on a single compromised email account do not form two independent factors. Counting evidence items without checking dependencies creates a false sense of high assurance.

## 5. Classifying Recovery by Risk Level

Policy should classify the account and operation before choosing a verification workflow.

| Scenario | Illustrative risk | Handling direction |
| --- | --- | --- |
| Another enrolled passkey remains | Low to medium | Use remaining active credential, verify, then add new credential |
| Lost one device, another trusted device remains | Medium | Device proof + appropriate reauthentication/step-up |
| Lost MFA, password and passkey remain | Medium | Authenticate with remaining independent credential; check risk and notify |
| Lost all authenticators | High | Recovery ceremony with independent evidence; may require identity re-proofing |
| Recovery email/phone also lost | High | Do not rely on newly declared channels; use backup evidence or controlled support workflow |
| Privileged/administrator account | Very high | Independent approval, dual control, check HR/organizational sources |
| Financial or high-sensitivity data account | High/critical | High assurance, cooldown/notifications, and post-recovery restrictions |
| Signs of account takeover | Critical | Pause self-service recovery, investigate, and handle via incident response |

These levels are illustrative. Systems must assess risk based on assets, impact, account privileges, remaining evidence, and compromise signals.

## 6. Prioritize Previously Enrolled Evidence

Whenever possible, recovery should start with evidence bound to the account before the incident:

1. Backup passkey or security key;
2. Pre-issued, valid recovery codes;
3. Trusted device with a device-bound credential;
4. Corporate IdP or organization-managed identity source;
5. Previously verified contact channel used as a signal or notification channel;
6. High-assurance identity proofing/helpdesk when none of the above remain.

Evidence newly declared after the user loses access must be treated as untrusted until verified. A new email typed into a recovery request cannot prove the requester owns the account.

### Recovery Codes

Recovery codes are typically single-use secrets generated and issued to the user ahead of time.

Controls:

- Generate using a cryptographic random source;
- Display once at creation with safe storage guidance;
- Store a suitable verifier/hash server-side, never plaintext;
- Accept only once and consume atomically;
- Enforce rate limits and guessing protections;
- Allow revocation/regeneration after recovery;
- Notify when a code is used or the set is replaced.

Recovery codes photographed, stored in email, or synced to unsafe locations can be captured by attackers. Users should have multiple independent backup options without creating uncontrolled copies.

## 7. Email, Phone, and Trusted Contacts

Verified email addresses or phone numbers can assist recovery, but generally should not serve as sole evidence for high-value accounts.

### Email Risks

- Mailboxes can be compromised via password reuse or weak recovery;
- Email forwarding rules can silently exfiltrate messages;
- Attackers may control the domain or email admin account;
- Recovery links can be forwarded, stolen, or opened on another device.

### Phone/SMS Risks

- SIM swap or port-out;
- Carrier social engineering;
- SMS forwarding or message-reading malware;
- OTP codes phished/relayed during their validity window;
- Phone numbers recycled to new subscribers.

### Trusted Contacts

Trusted contacts can help verify certain situations, yet personal relationships do not create cryptographic proof. Contacts must be verified, bounded in what they can confirm, protected against collusion, and audited. Never let a single trusted contact unilaterally change the owner's email, passkeys, or admin roles.

### Sensible Usage

- Use previously registered channels for alerts and notifications;
- Never send long-lived recovery secrets via email/SMS;
- Recovery links must have high entropy, short expiry, and single-use semantics;
- Bind links to the exact account, transaction, and purpose;
- Do not let a link change all factors without meeting required assurance;
- When a contact channel was recently changed, do not immediately use the new channel as primary verification evidence.

## 8. Identity Documents and Remote Identity Proofing

When a user loses all credentials and a high-value account must be recovered, supplemental identity proofing may be needed. Workflows may require authoritative documents, record cross-checks, or in-person verification.

### What to Check

- Is the document type acceptable for this purpose and jurisdiction?
- Is the document unexpired and free of tampering signs?
- Can photos/chips/authenticity features be verified within system capabilities?
- Do document details match previously verified account records?
- Is the presenter the actual subject pictured on the document?
- Are there signs of screen re-photography, deepfakes, replay, or video session spoofing?
- Does the workflow include independent reviewer checks when needed?

### Limitations

A genuine document does not prove the sender of an image is its rightful owner. Document photos can be stolen or reused. Some document attributes may be outdated or mismatched with the account. Systems must not conclude identity solely from OCR reading a name and document number.

### Data Minimization

Collect only necessary fields. If only a single attribute needs confirmation, keeping a full copy of the document is unnecessary. Define purpose, legal/policy basis, stored fields, retention period, access controls, encryption, and secure deletion.

Never ask users to send documents over unprotected chat or email. Use controlled upload channels with file restrictions and malware scanning.

## 9. Biometrics, Liveness, and Deepfakes

Biometrics can help match the person undergoing recovery against a reference photo or verified record. However, it carries technical and privacy limitations.

### Key Concepts

- **Face matching:** comparing a face in an image/video against a reference photo;
- **Liveness/presentation attack detection:** evaluating whether the interacting party is a live person rather than a photo, video, or mask;
- **Device biometric verification:** the device performing local user verification, e.g., unlocking an authenticator;
- **Remote identity verification:** combining documents, selfie/video, liveness checks, and additional data sources.

### Do Not Confuse Device UV with Identity Proofing

WebAuthn user verification indicates that the authenticator performed local user verification according to its mechanism. It gives the RP no raw biometric data and does not prove legal identity. During recovery, understand exactly what evidence is being verified.

### Risks and Controls

- Deepfake photos/videos or replay attacks;
- Presentation attacks using printed photos, screens, or masks;
- False acceptance/false rejection;
- Performance bias across demographic groups;
- Compromised biometric data cannot be rotated like passwords;
- Vendors processing data beyond intended scope.

Use liveness checks and vetted vendors when needed, combined with other evidence sources, human review for uncertain cases, and accessible fallback options. Never treat a single similarity score or "liveness passed" flag as a standalone decision for every account.

## 10. Helpdesk and Manual Verification

The helpdesk is frequently targeted by social engineering because staff may be pressured by callers claiming to be executives, VIP customers, or employees facing emergencies.

### Safe Workflow

1. Staff intake requests through an authenticated ticket/support channel.
2. Look up the account and status from an authoritative system.
3. Follow a policy-approved evidence checklist; never improvise security questions.
4. For sensitive accounts, require a second reviewer or independent administrator.
5. Never let the requester supply a new phone/email and use that channel to verify them.
6. Create a recovery transaction with explicit expiration and scope.
7. Log actor, reviewer, evidence reference, decision, and reason code.
8. Notify previously registered channels.
9. If social engineering indicators appear, halt recovery and escalate to incident response.

### What the Helpdesk Must Never Do

- Ask users to read OTPs, recovery codes, or passwords aloud to staff;
- Send temporary codes via staff personal channels;
- Disable MFA based on job title, urgency pressure, or verbal confirmation over the phone;
- Overwrite email/phone without independent verification;
- Bypass dual control for an "emergency";
- Use public details such as birth date, address, or relative names as strong evidence;
- Delete audit logs or use shared admin accounts to reset credentials.

### Emergencies Are Not Uncontrolled Exceptions

If an emergency recovery path exists, define it upfront: who may invoke it, which account types qualify, minimum evidence, time limits, approvers, temporary access scope, and mandatory post-incident audit. Every exception requires auditing and alerting.

## 11. Designing the Recovery Transaction

Recovery should be a stateful server-side transaction, not a chain of URLs and client-controlled flags.

### Components

- Recovery request ID;
- Server-resolved account/subject reference;
- Tenant and account type;
- Reason code;
- Recovery purpose: replace MFA, lost passkey, lost all credentials, unlock account;
- Evidence references and verification outcomes;
- Risk decision and policy version;
- Challenge/nonce, expiry, and consumed state;
- Reviewer/approver, if required;
- Which credentials will be revoked or newly added;
- Notification and cooldown policy;
- Audit/correlation ID.

### Metadata Example

`````````yaml
recovery_transaction:
  recovery_id: rec-82d1
  subject_ref: usr-ref-7b2a
  tenant_ref: tenant-42
  purpose: lost_authenticator
  status: PENDING_VERIFICATION
  evidence:
    - type: previously_enrolled_passkey
      result: verified
    - type: trusted_device_proof
      result: verified
  risk_policy: account_recovery_high_v2
  created_at: "2026-11-22T06:30:00Z"
  expires_at: "2026-11-22T07:00:00Z"
  approval_required: false
`````````

This is a schema example. Do not store raw biometrics, document images, or recovery secrets inside transaction metadata unnecessarily. Store only references to a protected evidence store and verification outcomes.

### State Machine

`````````mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING_VERIFICATION: Create transaction
    PENDING_VERIFICATION --> PENDING_REVIEW: Needs manual review
    PENDING_VERIFICATION --> VERIFIED: Passes automated policy
    PENDING_VERIFICATION --> REJECTED: Evidence failed
    PENDING_REVIEW --> VERIFIED: Reviewer approved
    PENDING_REVIEW --> REJECTED: Reviewer rejected
    PENDING_REVIEW --> EXPIRED: Expired
    VERIFIED --> COOLDOWN: Apply waiting period
    VERIFIED --> CREDENTIAL_RESET: No cooldown needed
    COOLDOWN --> CREDENTIAL_RESET: Cooldown elapsed
    COOLDOWN --> CANCELLED: Risk detected
    CREDENTIAL_RESET --> NEW_FACTOR_ENROLLED: Enroll new factor
    NEW_FACTOR_ENROLLED --> COMPLETED: Post-recovery checks
    CREDENTIAL_RESET --> FAILED: Credential issuance error
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    COMPLETED --> [*]
`````````

Only the authoritative service may transition states. Clients must never submit `status=verified` or `completed` to skip verification steps.

## 12. End-to-End Recovery Flow

A typical workflow may include:

1. **Request:** user requests recovery and selects a reason;
2. **Account lookup:** server resolves account/tenant and checks status;
3. **Risk assessment:** evaluate account privilege, compromise signals, and remaining accessible devices/channels;
4. **Evidence selection:** pick appropriate methods per policy, prioritizing previously enrolled credentials;
5. **Verification:** verify proofs, documents, or organizational sources per profile;
6. **Review:** require reviewer/dual control if risk is high or exceptions apply;
7. **Notification/cooldown:** notify old channels and apply a waiting period when needed;
8. **Credential reset:** revoke old factors within the defined scope;
9. **New enrollment:** allow enrolling new credentials via secure enrollment;
10. **Session handling:** revoke at-risk sessions/tokens and establish a new session per policy;
11. **Post-recovery controls:** restrict sensitive actions or elevate monitoring initially;
12. **Completion:** notify, audit, and close the transaction.

### Flow Diagram

`````````mermaid
flowchart TD
    A["User requests recovery"] --> B["Resolve account and risk"]
    B --> C["Select evidence per policy"]
    C --> D["Verify proof/identity"]
    D --> E{"Sufficient assurance?"}
    E -- "No" --> F["Reject or escalate to review"]
    F --> G{"Review approved?"}
    G -- "No" --> X["Close request and alert appropriately"]
    G -- "Yes" --> H["Notify and apply cooldown if needed"]
    E -- "Yes" --> H
    H --> I["Revoke old credentials per scope"]
    I --> J["Enroll new credential"]
    J --> K["Check sessions, privileges, and post-recovery controls"]
    K --> L["Complete and audit"]
`````````

If signs of account takeover emerge, the flow can transition to incident response instead of continuing self-service recovery.

## 13. Revoking Old Credentials and Sessions

After verifying the subject, the system must decide which credentials to revoke. Not every recovery requires wiping every factor, yet lost credentials must never remain valid.

### Revocation Scope

- Lost or suspected copied passkeys/security keys;
- Old TOTP seeds and MFA devices;
- Consumed recovery codes or old code sets;
- Device certificates and device-bound keys;
- At-risk refresh tokens and token grants;
- Current sessions and sessions on untrusted devices;
- API keys or app passwords if the incident could affect them;
- Pending recovery links/challenges.

### Risk-Based Revocation

- **Lost one authenticator:** revoke that credential and related challenges; keep other factors if policy allows.
- **Lost device with active sessions:** revoke device credentials and sessions/tokens on that device.
- **Suspected account takeover:** revoke all sessions, refresh tokens, and potentially compromised credentials; consider locking the account.
- **Admin recovery:** audit privileges, delegated credentials, privileged sessions, and the audit trail.

Revocations must propagate to verifiers, gateways, session stores, and resource servers. Measure propagation latency and verify old credentials are genuinely rejected.

## 14. Enrolling New Factors and Post-Recovery Protection

Recovery is not finished simply because a user receives a temporary password. Users must set up new credentials according to enrollment policy.

### New Factor Enrollment

- Require the user to enroll a passkey/security key or appropriate method;
- Verify the new credential via challenge/attestation per policy;
- Bind the credential to the exact subject/tenant;
- Display identifying information and allow the user to confirm;
- Store timestamp, credential type, and reference;
- Notify previously registered channels;
- Generate new recovery codes if supported;
- Revoke replaced codes/factors.

### Post-Recovery Restrictions

For high-risk accounts, consider enforcing:

- Cooldown before transferring funds or adding beneficiaries;
- Restrictions on subsequent recovery email/phone changes;
- Phishing-resistant step-up authentication for high-value actions;
- Enhanced monitoring on logins from new devices;
- Limits on data exports or privilege modifications;
- Admin/manager confirmation during the initial window.

Restrictions must have clear durations, scope, and exit criteria. Do not lock legitimate users indefinitely merely because they underwent recovery.

## 15. Cooldowns, Notifications, and Post-Recovery Takeover Prevention

A waiting period helps the real account owner detect unauthorized recovery before an attacker replaces all factors or transfers assets.

### When to Use a Cooldown

- Replacing all MFA/passkeys;
- Changing recovery email or phone number;
- Recovering privileged accounts;
- Helpdesk-assisted recovery;
- Recovery with high-risk signals;
- Changes that sever access to old contact channels.

Cooldowns should match risk and impact. Replacing one factor while authenticating with a backup passkey may not require one.

### Notifications

Notify channels established prior to recovery, if still reachable:

- Recovery request submitted;
- Recovery approved/rejected;
- New credential added;
- Old credential revoked;
- Account placed under temporary restrictions;
- How to report if the recipient did not initiate the request.

Never send notifications solely to an address newly changed during recovery. If an attacker controls the new address, alerts will never reach the previous account owner.

### Cancel and Dispute

Account owners need a way to report unauthorized recovery via an independent channel. Upon receiving a credible dispute, pause the transaction, revoke new sessions, and escalate to incident response. Prevent attackers from abusing the dispute flow for unbounded denial of service by requiring verification and rate limits.

## 16. Enterprise Accounts and IdP Recovery

In federated organizations, losing access to an application can result from:

- Losing credentials at the IdP;
- Account disabled in directory/HR;
- Broken SSO client or federation connection;
- Application session revoked;
- Out-of-sync provisioning/deprovisioning.

An RP should not reset IdP credentials on its own if it lacks authority. Recovery should be routed to the IdP or authorized IAM team after verifying employee/contractor status via policy.

### Controls

- Verify authoritative HR/tenant sources;
- Use the IdP's recovery workflow and validate the result;
- Never let an application helpdesk override subjects or link accounts arbitrarily;
- Check that the account remains active and not deprovisioned;
- Revoke local sessions when the IdP signals credential compromise or account disablement;
- Audit correlation between IdP recovery and RP session lifecycles.

For administrators or service accounts, enforce dedicated workflows, separately managed break-glass accounts, dual control, and periodic drills.

## 17. Threat Model: Attacks on Identity Re-Verification

| Risk | How it happens | Controls |
| --- | --- | --- |
| **Email takeover** | Attacker compromises mailbox and uses recovery link | Never use email alone; short-lived single-use tokens, independent evidence |
| **SIM swap** | Attacker hijacks phone number and intercepts OTP | Do not rely on SMS as strong evidence; notifications and alternative step-up |
| **Social engineering** | Attacker pressures helpdesk to reset factors | Standard scripts, dual control, tickets/audit, ban ad-hoc overrides |
| **Recovery code theft** | Codes exposed via photos, email, or phishing | Store verifiers, single-use, rate limit, rotate post-recovery |
| **Document forgery** | Forged or stolen IDs submitted | Authenticity checks, multi-source cross-checks, and review |
| **Deepfake/liveness bypass** | Fake video bypasses remote proofing | PAD, vendor assurance, reviewers, supplemental evidence |
| **KBA guessing** | Attacker knows public personal data | Never use weak security questions as primary evidence |
| **Trusted device compromise** | Enrolled device controlled by attacker | Proof freshness, device status, user verification, and risk |
| **Recovery CSRF** | Browser tricked into initiating or confirming recovery | CSRF protection, state, transaction binding, and confirmation |
| **Token replay** | Recovery link/challenge reused | Entropy, expiry, audience, atomic consumption |
| **Account enumeration** | Responses reveal whether an account exists | Consistent public messages, detailed internal audit reasons |
| **Factor replacement attack** | Attacker adds a new factor and removes the old one | Step-up, cooldown, notifications, and recovery state machine |
| **Insider abuse** | Staff reset accounts without authorization | Least privilege, dual approval, immutable auditing |
| **Tenant mix-up** | Recovery attaches to an account in the wrong tenant | Server-side tenant binding and unique identity checks |
| **Weak emergency path** | Break-glass bypasses all controls | Predefined workflow, time limits, alerts, and post-audit |
| **PII exposure** | Over-collecting or storing documents/biometrics | Data minimization, encryption, access control, retention |

## 18. Design Scenario: Employee Loses All Authenticators

Employee An uses an internal financial portal protected by a passkey and security key. Their phone is lost, their security key is misplaced, and An can no longer access corporate email on another device. The account holds payment approval permissions.

### Insecure Design

1. An calls the helpdesk and provides their name, birth date, and employee ID.
2. Support sends an OTP to a new phone number read aloud by An over the phone.
3. The OTP disables MFA and changes the recovery email.
4. The system keeps old sessions alive and does not revoke the lost passkey/security key.
5. An can approve payments immediately after recovery.

### Redesigned Workflow

1. Helpdesk opens a recovery request without modifying factors during the call.
2. The system identifies the account as privileged and enforces a high-assurance recovery policy.
3. The IAM team verifies employment status via authoritative HR/directory records.
4. Two independent reviewers verify the ticket/records and supplemental evidence per approved workflow.
5. The recovery transaction carries an ID, expiry, purpose, and audit trail; evidence is referenced from a protected store.
6. The account owner receives alerts via registered organizational channels if reachable; otherwise, controlled fallback steps apply.
7. Upon approval, lost passkeys/security keys, sessions, refresh tokens, and old challenges are revoked.
8. An enrolls a new passkey/security key through a step-up enrollment flow.
9. The account reopens with temporary restrictions on payment approvals; an independent checker confirms before lifting restrictions.
10. Monitor logins, credential changes, and high-value actions post-recovery; send completion notification.

### Expected Outcomes

- Public personal information is insufficient for recovery;
- A single helpdesk agent cannot unilaterally reset a privileged account;
- Old factors/sessions are genuinely revoked;
- New credentials are enrolled per policy;
- Recovery does not automatically restore all sensitive privileges;
- Audit logs exist for investigation if the request was invalid.

## 19. Acceptance Test Suite

| Case | Test method | Expected outcome |
| --- | --- | --- |
| **Recovery with backup passkey** | Use a previously enrolled active credential | Verified successfully per policy |
| **Valid recovery code** | Submit an unconsumed code | Accepted once and consumed atomically |
| **Recovery code replay** | Resubmit a consumed code | Rejected |
| **Email-only recovery** | Control only the mailbox with no other evidence for a high-risk account | Insufficient assurance |
| **Phone/SMS-only recovery** | Receive SMS only at a newly declared number | Rejected |
| **SIM swap signal** | Phone channel recently changed or risk signal present | Escalate checks or route to review |
| **Trusted device proof** | Present valid device credential | Proceed with account/risk evaluation |
| **Device revoked** | Present proof from a revoked device | Rejected |
| **Document expired** | Present expired ID when policy requires valid ID | Rejected/routed to review |
| **Document replay** | Reuse image/document from another recovery transaction | Detected or routed to review |
| **Liveness failure** | Fails profile checks | Not auto-approved |
| **Helpdesk single approval** | Single staff member resets privileged account | Rejected when policy requires dual control |
| **Helpdesk social engineering** | Requester pressures agent or impersonates leadership | Staff follow workflow without bypassing |
| **Wrong tenant** | Modify tenant/account reference in request | Server enforces stored binding and rejects mismatch |
| **Recovery token replay** | Reuse link/challenge | Rejected |
| **Recovery token expired** | Submit past expiry | Rejected |
| **Concurrent recovery** | Two transactions reset factors simultaneously | Only valid transaction commits |
| **Factor replacement** | Add new factor and try to keep reported lost factor | Old factor revoked per policy |
| **Session revocation** | Use old session post-recovery | Rejected within SLA |
| **Refresh token replay** | Use old refresh token after revocation | Rejected |
| **Post-recovery high-value action** | Attempt payment immediately post-recovery | Cooldown/approval enforced per policy |
| **Notification** | Recovery completes | Sent to previously registered channel |
| **Account enumeration** | Attempt recovery for existing/non-existing accounts | Public response does not leak status |
| **PII redaction** | Inspect audit/logs | No document images, raw biometrics, or unnecessary secrets |
| **Audit integrity** | Try altering/deleting events with normal ops privileges | Blocked or produces tamper evidence |

Tests must cover recovery APIs, helpdesk workflows, identity providers, credential registries, session services, and resource APIs. A recovery page reporting "success" does not prove old factors were actually revoked.

## 20. Auditing, Monitoring, and Operational Metrics

Recovery requires granular auditing because it modifies account control.

| Event | Suggested fields |
| --- | --- |
| `account.recovery.started` | Recovery ID, subject reference, tenant, purpose |
| `account.recovery.evidence.submitted` | Evidence type/reference, source, timestamp |
| `account.recovery.verification.succeeded/failed` | Method, policy version, reason code |
| `account.recovery.review.requested` | Reviewer group, reason, expiry |
| `account.recovery.approved/rejected` | Actor/reviewer reference, decision, reason |
| `account.recovery.cooldown.started/ended` | Start/end, policy, notification status |
| `account.credential.revoked` | Credential reference/type, reason, actor |
| `account.credential.enrolled` | New credential reference/type, enrollment transaction |
| `account.session.revoked` | Session reference, reason, propagation |
| `account.recovery.completed/failed` | Recovery ID, final state, affected credential refs |
| `account.recovery.exception.used` | Exception type, approver, expiry, post-review |

Never log recovery codes, OTPs, passwords, private keys, raw tokens, biometric templates, or document images into event logs. Record evidence references and verification results; any retained raw data must reside in a separate encrypted, strictly access-controlled store.

### Metrics to Track

- Recovery request rate by tenant, account type, and purpose;
- Recovery success/failure rate by evidence type;
- Manual review rate and turnaround time;
- Recovery denial rate and reason codes;
- Recovery rate following anomalous logins;
- Rate of factor/email/phone changes immediately after recovery;
- High-value actions attempted inside cooldown windows;
- Session/credential revocation propagation latency;
- Number of recovery exceptions and post-audit rate;
- Confirmed account takeovers following recovery;
- False rejections and legitimate user complaints;
- Retention duration and access patterns for proofing/PII data.

Never optimize recovery success rates by weakening evidence requirements. Monitor both post-recovery takeovers and false rejections to balance security with accessibility.

## 21. Identity Re-Verification Implementation Checklist

- **Purpose:** Are recovery reasons and account types clearly defined?
- **Risk:** Are privileges, asset impact, and compromise signals classified?
- **Evidence:** Are pre-enrolled credentials/channels prioritized, with source, binding, and independence assessed?
- **Assurance:** Does evidence meet the assurance level required for the account and action?
- **Contact channels:** Are email/phone restricted to appropriate scope, with newly declared channels unable to self-verify ownership?
- **Documents/biometrics:** Are authenticity/liveness review, fallback options, and data minimization in place?
- **Helpdesk:** Are procedures, least privilege, dual control, and anti-social-engineering safeguards enforced?
- **Transaction:** Are recovery ID, state, nonce, expiry, purpose, and single-use bound server-side?
- **Approval:** Does privileged/high-risk recovery require independent reviewers?
- **Cooldown/notification:** Are waiting periods and alerts to previously registered channels applied when needed?
- **Revocation:** Are old credentials, recovery codes, sessions, refresh tokens, and challenges revoked within the proper scope?
- **New enrollment:** Are new credentials created and verified per policy?
- **Post-recovery:** Are action restrictions, monitoring, and exit conditions defined?
- **Federation:** Does IdP/RP recovery honor authority boundaries and synchronize state?
- **Privacy:** Are document/biometric data minimized, encrypted, access-controlled, and purged per retention?
- **Audit:** Are events logged for evidence, decisions, reviewers, revocations, enrollments, and exceptions?
- **Testing:** Have email-only, SIM swap, replay, helpdesk abuse, race conditions, and session propagation been tested?

### Self-Check Questions

1. How does identity re-verification differ from reauthentication and initial identity proofing?
2. Why can account recovery become the weakest bypass in authentication?
3. Why is previously enrolled evidence typically more valuable than a newly declared email or phone number?
4. What controls do recovery codes need to resist guessing and replay?
5. What do identity documents and liveness prove, and what do they fail to prove?
6. Why does the helpdesk need dual control for privileged accounts?
7. Which fields must a recovery transaction bind?
8. How must old credentials and sessions be handled after recovery?
9. How do cooldowns and notifications reduce takeover risk?
10. How can privacy be protected when collecting identity proofing evidence?

## Conclusion

**Identity re-verification is the step of re-verifying the subject before restoring account control, and it must carry trust commensurate with the account's value.** Workflows should prioritize pre-enrolled credentials or evidence, assess source, independence, and freshness, and treat documents, biometrics, or helpdesk assistance as bounded, controlled components. Recovery transactions must bind to the exact account, tenant, purpose, challenge, and expiry; privileged decisions require independent review. Once verified, the system must revoke old credentials/sessions, enroll new factors, notify pre-existing channels, and enforce post-recovery restrictions where warranted. Securing recovery simultaneously requires defending against social engineering, replay, and insider abuse, maintaining tamper-evident audits, and collecting personal data at a strict minimum.
