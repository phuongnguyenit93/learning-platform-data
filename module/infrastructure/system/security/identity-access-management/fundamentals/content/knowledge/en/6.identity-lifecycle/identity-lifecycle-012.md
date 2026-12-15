# Identity recovery

## Lesson objectives

A user may lose a phone, forget a password, lose a security key, or lose access to a registered contact channel. An organization may also detect account compromise and need to return control to the rightful subject. **Identity recovery** is the part of the identity lifecycle that handles these scenarios while protecting the relationship among subject, account, and authentication factors.

Recovery is not merely helping a user log back in. It is a sensitive workflow because it can change who is permitted to control an account holding data and access rights.

After this lesson, you can:

- Distinguish identity recovery from password change, account unlock, and account reactivation.
- Identify the basis for linking a requester to the exact account needing recovery.
- Design backup options before users lose authentication factors.
- Control binding new authenticators and handling old factors, sessions, and tokens.
- Describe a stateful recovery workflow with scoped permissions, auditing, and exception handling.

## 1. What does identity recovery restore?

In this lesson, **identity recovery** is understood as the process of re-establishing legitimate control over an existing digital identity when the subject can no longer use normal access mechanisms or when those mechanisms are no longer trustworthy.

What gets restored is the continuous relationship among:

```text
Valid subject
    ↔ existing identity profile/account
    ↔ permitted authentication factors
```

The system must hold sufficient basis that the requester is entitled to continue controlling that account. Proving a person has a valid name or document does not necessarily prove they are the subject of the account requested for recovery.

For example, Lan has an employee account with a stable internal subject ID. When Lan loses a security key, the system needs to help the real Lan bind a replacement factor to that account. The system must not create a new account and auto-transfer permissions from the old account merely because both share a name or email.

### Two related yet distinct problems

| Problem | Question to resolve | Example |
|---|---|---|
| Access recovery | How does a valid subject regain login capability? | Using a backup factor to register a new key |
| Post-compromise recovery | How is control returned to the right subject while removing the attacker's access? | Revoking attacker-bound factors, handling sessions, and reviewing related changes |

The second problem typically demands broader investigation and containment. Resetting a password may address only a very small fraction of the incident.

## 2. Distinguish from other lifecycle operations

| Operation | Primary condition or purpose | What should not be inferred |
|---|---|---|
| Password change | User proved authority to act per policy and wants to rotate password | All other factors and old sessions are safe |
| Password reset | Restore usability of one credential type | Entire account with MFA or multiple authenticators is recovered |
| Authenticator replacement | Bind new factor and handle old factor | Knowing the account name suffices to perform it |
| Unlock after failed logins | Resolve lockout state caused by login protection | Requester is definitely the account owner |
| Identity recovery | Re-establish control over the right account per policy | Account is exempt from current business restrictions |
| Account reactivation | Allow a disabled account to be used again under authority | Recovery workflow can unilaterally overturn suspension or termination |
| Data or backup restoration | Return system data to desired state | Old permissions in backup remain appropriate today |

A former employee may prove they are the subject who once held an account. That creates no right to reactivate the employee account. Employment relationship and current policy must still be checked.

Similarly, an account suspended for incident response must not have restrictions automatically lifted just because the requester completed a recovery challenge.

## 3. Why is recovery a critical trust boundary?

### 3.1. The workflow can change who controls the account

If someone can bind a new authenticator, they control subsequent logins. Therefore, recovery steps need protection commensurate with the account's value and assurance requirements.

An account using strong security keys that permits replacing keys simply by answering public questions introduces a takeover path weaker than normal login. Requiring MFA on the primary login flow does not compensate for a flaw in the recovery flow.

### 3.2. Attackers may know a lot of accurate data

Names, emails, old phone numbers, employee IDs, or job details may be leaked or obtainable from other sources. Such data can help locate an account, yet does not prove control over the account.

Questions like date of birth, school name, or family info can also be known, guessed, or shared. Personal knowledge should not be treated by default as a strong secret.

### 3.3. An open session may not suffice for sensitive actions

A session may be stolen or open on a shared device. For critical changes like binding new factors, policy may require re-authentication or additional checks via appropriate mechanisms.

Do not allow an arbitrary session to simultaneously change contact email, phone number, and authenticators and then use those newly modified details to prove recovery.

### 3.4. Support channels are also part of the protection boundary

Support staff can face pressure from urgent requests or persuasive stories. Workflows need clear verification bases, authority limits, and trails rather than letting a staff member flip any account into an accessible state.

For privileged accounts, separating the verifier and the approver can be an appropriate control per organizational policy.

## 4. Prepare recovery capabilities before incidents happen

A sound workflow starts at enrollment and continues throughout the account lifecycle.

### 4.1. Common options

| Option | Primary trust basis | Limitations and items to protect |
|---|---|---|
| Pre-registered backup authenticator | Subject still controls a factor already bound to the account | Must meet policy; avoid total dependence on the same lost device |
| Recovery codes | Requester possesses a backup secret issued for the account | Codes must be unpredictable, single-use per design, and protected in storage, entry, and handling |
| Registered contact channel | Control over the contact channel at check time | Email or phone numbers can be compromised, reassigned, or depend on the lost device |
| Policy-based re-proofing | Fresh basis linking requester to identity and account | Valid evidence must bind to the exact account; not just matching name |
| Controlled organizational support | Organizational process, HR source, or authorized party | Manager confirmation alone does not replace all identity proofing requirements |

No single option fits every account. Requirements must reflect risk, identity type, and service model. If remaining options fail policy, the system should not silently restore full permissions as though all conditions were met.

### 4.2. Backup options must be sufficiently independent

Passwords, OTP apps, and recovery emails can all sit on the same phone. When that device is lost or compromised, multiple mechanisms can fail or fall together.

Similarly, two passkeys synced through the same platform account may both depend on recovering that platform account. Never simply count factors while ignoring dependencies among them.

The goal is choosing backups genuinely effective for expected loss scenarios without creating an easier takeover path than the organization accepts.

### 4.3. Maintain data and guidance

Users need to know which options are registered, how to store backup codes, and how to report lost devices. Changing recovery channels is also a sensitive action requiring appropriate checks and notifications over trusted channels where possible.

Never wait until a user loses all factors to discover their backup email is unusable or the account lacks a proper recovery path.

## 5. A controlled recovery workflow

The diagram below is an illustrative flow. Specific services may have different steps and state names.

```mermaid
flowchart TD
    A[Receive recovery request] --> B[Create case and restrict operation scope]
    B --> C[Check account state and permitted options]
    C --> D[Evaluate evidence and risk]
    D --> E{Sufficient basis per policy?}
    E -->|Insufficient| F[Supplement or manual review]
    F --> D
    E -->|Not satisfied| G[Close or reject per workflow]
    E -->|Satisfied| H[Permit factor-replacement step in limited scope]
    H --> I[Bind new authenticator to exact account]
    I --> J[Handle related factors, sessions, and tokens]
    J --> K[Record outcome and send appropriate notification]
    K --> L[Access per current state and permissions]
```

### Step 1: Intake request without granting early access

The system creates a request ID and records recovery scope. Requesters gain no normal account access just by knowing an email or opening a recovery page.

Public responses should limit disclosing whether an account exists. Related APIs need rate limits and protections against account enumeration or overload.

Sending notifications or creating a pending case should not automatically lock every account on an unverified request. Otherwise, attackers can abuse the flow to disrupt legitimate users. Genuine compromise indicators should go through dedicated incident containment mechanisms.

### Step 2: Check whether the account is eligible for recovery

Review account status, subject type, organizational scope, and restriction causes. Decisions like incident suspension, contract end, or closed accounts must stay respected.

A case may verify the true identity yet still remain barred from access. In that event, clearly note unmet conditions or route to the authorized party instead of lifting restrictions automatically.

### Step 3: Select appropriate verification basis

The system uses policy-permitted options: backup authenticator, recovery codes, re-proofing, or controlled support workflows.

When re-proofing is needed, results must bind to the right request and account. Someone proving a legal name does not automatically gain rights to an account with a similar name. Continuity with the existing profile must be established on solid grounds.

Signals such as familiar device, network location, or activity history can aid risk evaluation. They must not become absolute proof of account control on their own.

### Step 4: Grant limited permissions for the recovery step

Once sufficient basis exists, the system can issue a temporary session or permission restricted to a specific action, such as registering a replacement authenticator. This permission needs expiration, binding to the right profile, and bounded usage count.

Never turn it into a full login session before required steps finish. A permission allowing binding a new key must not allow reading business data, changing roles, or arbitrarily linking extra accounts.

The server must enforce this permission scope. Browser-submitted parameters like `subjectId` or `recoveryVerified=true` must never decide the target account or verification outcome.

### Step 5: Bind new authenticator and handle old factors

Binding must proceed through the registration mechanism of the corresponding authenticator type and bind to the exact account. Merely inserting a row labeled "new key" in the database does not prove valid registration.

If old factors are lost or suspected compromised, revoke bindings per policy. If a backup authenticator remains safe and permitted, not every factor must be deleted. Decisions must reflect the recovery cause and incident scope.

Used recovery codes must be invalidated per design. If issuing a replacement batch, handle the old batch consistently and never expose new secrets in logs or responses to unauthorized parties.

### Step 6: Handle remaining access capabilities

Post-compromise recovery must inspect sessions, tokens, and links potentially held by others. Changing a password does not guarantee other access mechanisms stopped.

The next section analyzes this specifically because many systems only recover half the workflow here.

## 6. Sessions, tokens, and SSO after recovery

### 6.1. Access capabilities requiring review

| Component | Why review is needed | Policy-driven handling |
|---|---|---|
| Old authenticator | May be lost or controlled by someone else | Revoke binding or mark unusable |
| Application sessions | May remain active after password change | Terminate sessions or require server-side re-evaluation |
| Identity provider sessions | May keep issuing SSO login results | Handle IdP sessions within management scope |
| Refresh tokens | Can keep minting access tokens | Revoke or invalidate per system mechanism |
| Access tokens | May still be accepted by resource servers | Apply status checks, revocation, or lifetime limits fitting architecture |
| Active recovery codes and invitations | Could provide extra factor-binding paths | Invalidate disallowed secrets or requests |
| Related identity links, API keys, or delegations | May have been created or altered during compromise | Review and handle per incident scope; never assume all links are safe |

Not every component requires revocation in every scenario. However, know what exists and make explicit decisions for each group when compromise is suspected.

### 6.2. Changes at the IdP do not end all application sessions

In SSO, applications can maintain local sessions alongside the Identity Provider (IdP) session. Recovering at the IdP does not prove all local application sessions ended.

Similarly, an access token with a valid signature may remain accepted if resource servers check only signature and expiration. Revoking refresh tokens also does not immediately vanish already-issued access tokens.

Designs must define enforcement mechanisms at each party: status checks, session updates, supported revocation mechanisms, or bounded remaining validity windows. Never promise "logged out everywhere" when the system only handled part of the chain.

### 6.3. Enforce current permissions upon return to use

After recovery, users must be evaluated under current status and permissions. If an admin role expired or the user changed departments, regaining login capability must not restore those old rights.

RBAC, ABAC, and privilege policies continue governing permitted actions. Recovery restores identity control; it is not a mechanism for granting additional privileges.

## 7. Illustrative state model and data

Separate recovery request state from account state. A verified request does not mean the account is active or that revocation across all systems finished.

| Request state | Illustrative meaning |
|---|---|
| `REQUESTED` | Request received, recovery right not yet verified |
| `EVIDENCE_PENDING` | Needs backup factor or additional basis |
| `VERIFIED` | Verification requirements met for permitted recovery scope |
| `PENDING_EXECUTION` | Binding new factor or applying required measures |
| `COMPLETED` | All completion conditions required by policy satisfied |
| `REJECTED` | Failed request conditions |
| `EXPIRED` | Exceeded timeframe to continue request |
| `CANCELLED` | Request cancelled per workflow |

This is an illustrative state set for the lesson, not a mandatory standard.

### Data example

Example uses dummy identifiers and timestamps. No recovery codes or authentication secrets appear in the record.

```json
{
  "recoveryRequestId": "recovery_demo_42",
  "subjectId": "sub_demo_19",
  "organizationId": "org_demo_5",
  "requestStatus": "PENDING_EXECUTION",
  "accountStatus": "ACTIVE",
  "reason": "LOST_AUTHENTICATOR",
  "policyVersion": "employee-recovery-v1",
  "verifiedMethod": "PRE_REGISTERED_BACKUP_AUTHENTICATOR",
  "authorizedActions": [
    "BIND_REPLACEMENT_AUTHENTICATOR"
  ],
  "verifiedAt": "2026-01-15T08:00:00Z",
  "verificationValidUntil": "2026-01-15T08:15:00Z",
  "executionState": {
    "replacementBinding": "PENDING",
    "oldBindingHandling": "PENDING",
    "sessionHandling": "PENDING"
  },
  "correlationId": "corr_demo_67"
}
```

The time window in the example merely illustrates finite verification validity, not a universal duration. `accountStatus=ACTIVE` is also insufficient to let a recovery session access business functionality; session type, scope, and current restrictions must still be enforced.

The record must be protected because it can reveal that an account is experiencing an incident. Do not return full internal structures to an unverified requester.

### Handling duplicate and concurrent requests

Backup codes or temporary permissions must not succeed multiple times beyond design simply because two requests arrive concurrently. Consuming authority and recording actions require consistent update mechanisms.

When integrating multiple systems, not all steps fit in one data transaction. Persist durable progress, handle duplicates safely, and retry under control. While incomplete, apply policy-required restrictions rather than reporting completion prematurely.

Stale responses must never bind factors to a cancelled, expired, or superseded request.

## 8. Illustrative control logic

The pseudocode below describes conditions allowing replacement factor registration. It is not a full implementation or verification workflow for all account types.

```text
allowReplacementFactorBinding(request, recoveryGrant):
    verifySourceAndIntegrity(recoveryGrant)
    verifyGrantBelongsToExactRequestSubjectAndOrg()
    verifyPurposeIsReplacementFactorBinding()
    verifyValidityWindowAndUnusedStatus()
    verifyRequestNotCancelledOrSuperseded()
    verifyCurrentVerificationPolicySatisfied()
    verifyAccountStateAllowsThisOperation()

    registerNewFactorViaMatchingMechanism()
    recordActionAndConsumeGrantConsistently()
    executeOldFactorAndSessionHandlingPerPolicy()

    if allMandatoryCompletionConditionsMet():
        markRequestCompleted()
    else:
        maintainInProgressStateAndRequiredRestrictions()
```

If using cookie-based sessions for state-changing operations, include appropriate request protections, including anti-CSRF where applicable. Recovery links must be protected against leakage via logs, trackers, or unnecessary channels.

Recovery secrets should be stored using mechanisms suited to the secret type; never store plaintext just for support convenience. Storage protection does not replace attempt limits, expirations, and single-use controls.

## 9. End-to-end example: employee loses phone

### 9.1. Context

Lan has an internal account, SSO login, and an authenticator on a phone. Lan also has a pre-registered backup key stored separately. When the phone is lost, Lan cannot use the everyday factor.

### 9.2. Intake and verification

Lan opens the official recovery flow. The system creates a request, checks the account, and identifies using the backup key as policy-compliant.

Lan proves control of the backup key via the corresponding mechanism. The system binds the result to the exact request and account, then permits registering a replacement factor within a limited scope.

If the account were suspended for another reason, controlling the backup key would not lift that suspension. The flow must respect proper authority and current conditions.

### 9.3. Replace factor and remove old access paths

Lan registers the new factor. The system handles the authenticator on the lost phone along with related sessions and tokens per the lost-device scenario policy.

If signs indicate the phone or account was compromised, inspect anomalous changes such as added factors, contact edits, or created delegations. Replacing only the primary factor is insufficient to remove all attacker access paths.

### 9.4. Completion and notification

Once mandatory steps pass, the system records the outcome and notifies over appropriate channels. Notification content should help Lan identify what changed, when, and how to report if Lan did not initiate it.

Lan resumes work with current permissions. Previously expired temporary admin rights are not re-granted merely because recovery completed.

### 9.5. If Lan has no backup factor left

The flow must transition to another policy-permitted option, potentially involving re-proofing and manual handling. A manager confirming Lan works there can support employment verification, yet does not prove the requester is Lan or allow skipping remaining steps.

If insufficient basis exists to link the requester to the account, do not bind a new factor automatically. A pending state or inability to recover under current options is a necessary outcome, accompanied by clear next steps.

## 10. Special cases in the identity lifecycle

### 10.1. Contact channel changed ownership

An old phone number or email address may no longer belong to the original subject. Sending a code to that channel only proves the recipient currently controls the channel.

Therefore, do not treat control of an unmaintained old contact channel as sufficient proof for every account. Trust must align with policy and change history.

### 10.2. Closed accounts or returning workers

Recovery does not mean cancelling an account closure decision. A rehired person must go through current employment decisions and permission grants.

Reusing a profile or creating a new account relationship is an organizational model choice, yet must retain trails and prevent reviving old permissions. Never reassign an identifier tied to one person to someone else merely because a username is reused.

### 10.3. Multiple linked identities

Users may log in via multiple identity providers. Proving control of an external identity supports recovery only if the link to the target account was already established and remains permitted by policy.

Never create recovery links automatically simply because emails match across two profiles. Attackers can exploit uncontrolled merging to seize permissions of existing accounts.

### 10.4. Admin accounts and emergency access

Privileged accounts need backup options prepared and protected proportional to risk. If the organization maintains an emergency access mechanism, that mechanism must have clear owners, usage limits, and auditing.

Emergency access is a dedicated operational workflow. It does not mean any urgent support request can bypass verification or receive administrative rights.

### 10.5. Workload identities

Workloads do not recover identities using personal questions or a user's documents. When a workload secret, certificate, or identity binding is lost or exposed, verify the owner and provisioning environment through authoritative systems.

Workflows typically involve re-issuing or rotating credentials, revoking old credentials, and verifying the workload continues receiving accurate permissions. Recovery must also account for dependent systems to avoid either leaving old secrets behind or causing unexpected outages.

## 11. Auditing and operations

### 11.1. Trail must suffice for accountability

Audit records should answer:

- Which subject and organization did the request involve?
- What were the recovery reason and verification option?
- Which policy applied, who executed it, and who approved if applicable?
- Which authenticators were added or handled, using appropriate reference IDs?
- How far did handling of related sessions and tokens progress?
- When did the request complete, get rejected, expire, or get cancelled?

Passwords, OTPs, recovery codes, or private keys never need to be logged to answer these questions. Re-proofing evidence, if stored, should have access control and purpose-driven retention.

### 11.2. Monitor actual effectiveness

A recovery flow can look secure on diagrams yet prove unusable in practice. Monitor completion times, pending case counts, support escalation rates, and erroneous conclusions.

Also watch for unusual repeated requests, multiple failures on an account, contact channel edits near recovery time, and subsequently discovered compromises. These are signals to investigate, not automatic proof of user fraud.

User notifications help detect unwanted changes, though they do not replace enforcement controls. If an account is compromised, notifying solely via the compromised channel may fail to reach the rightful subject.

### 11.3. Completion status must reflect actual execution

If an external service has not finished a mandatory step, preserve appropriate state and retry mechanisms. Never rely solely on having dispatched a revocation request to conclude revocation took effect.

Completion criteria must reflect exact scope. A system unable to control every session in external apps must document that operational limit accurately and maintain policies for the remaining window.

## 12. Common mistakes

| Mistake | Consequence | Appropriate design direction |
|---|---|---|
| Using public data as sole evidence | Others can hijack accounts using known info | Use recovery basis matching account assurance level |
| Only resetting password after compromise | Attacker's sessions, tokens, or factors remain | Handle all access paths in incident scope |
| Auto-merging accounts by email or name | Mis-binding data and permissions to others | Protect continuity with exact subject and account |
| Granting full session immediately on opening recovery link | Leaked link becomes broad access | Purpose- and scope-limited temporary grants |
| Letting a weak session replace all factors | Session holder gains long-term control | Re-evaluate before sensitive actions |
| Reusing backup codes or temporary grants | Can allow unintended multiple factor bindings | Control expiration, usage count, and concurrency updates |
| Recovery auto-lifts suspension or restores old roles | Bypasses lifecycle decisions and authorization policy | Separate recovery decision from activation and authorization |
| Support directly edits accounts without trail | Hard to control privilege abuse and investigate | Bound authority, record basis, and control exceptions |
| Reporting revocation complete right on send | Old access capabilities may still persist | Track effectiveness and progress of mandatory steps |
| Placing all backups on one device | Losing device wipes out all recovery capability | Assess independence and dependency relationships |

## 13. Key takeaways

- Identity recovery re-establishes legitimate control over an existing digital identity without automatically granting extra business permissions.
- Continuity with the exact account must be proven; accurate personal data or matching names alone are insufficient.
- Backup options should be prepared beforehand while evaluating dependencies among factors.
- Recovery grants require strict limits on purpose, time, and usage count; authenticator binding must be server-controlled.
- After device loss or compromise, define clear handling for old factors, sessions, tokens, and related links.
- Suspended, closed, or post-employment accounts are never reactivated automatically via recovery.
- Auditing, controlled support, and completion statuses reflecting real execution are essential parts of the workflow.
