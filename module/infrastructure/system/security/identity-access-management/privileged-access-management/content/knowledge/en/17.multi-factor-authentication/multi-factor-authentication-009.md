# MFA Recovery

## 1. Recovering MFA Means Recovering the Ability to Prove Identity

MFA recovery is the workflow enabling a subject to regain authentication capability when required authenticators can no longer be used. In PAM, this is a sensitive path: a recovered user can access vaults, open administrative sessions, or activate temporary privileges on critical infrastructure.

NIST distinguishes account recovery from normal sign-in. After completing recovery per applicable requirements, the subject may bind a new authenticator; the recovery event must generate corresponding notification. If authentication is still possible using remaining qualifying authenticators, some replacement operations belong to authenticator binding workflows rather than full account recovery. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

Three outcomes must be separated:

| Outcome | Question Addressed | What Is Not Yet Inferred |
|---|---|---|
| Verifying requester | Are there sufficient grounds that this is the account subject? | A working new MFA method already exists |
| Re-enrolling MFA | Has the new authenticator been bound and tested? | All old sessions have terminated |
| Restoring PAM usage | Does the subject satisfy current policy to use privileges? | All previous permissions must be re-granted |

An "MFA reset" button on a UI can conceal several distinct steps. If it merely removes the old method and allows signing in with a password, the recovery path has become a protection downgrade path.

This lesson belongs to the MFA chapter and focuses on administrators and users capable of exercising special privileges. The flows, states, and lifetimes below are reference design models for combining recovery with least privilege, JIT/JEA, vaulting, session monitoring, and audit evidence; they are not configuration for a specific product.

## 2. Classify Scenarios Before Choosing Handling

Not every "cannot pass MFA" incident shares the same root cause or blast radius.

| Scenario | What to Determine | Handling Direction |
|---|---|---|
| Primary authenticator broken, suitable backup exists | Does the remaining method meet replacement operation requirements? | Authenticate and re-bind per policy |
| Phone or security key lost | Which credentials and sessions reside on the device? | Intaking device loss, evaluate revocation, verify recovery |
| All methods lost | What recovery evidence or re-verification workflow is established? | Use policy-accepted combination of methods |
| Suspected account compromise | Does another actor hold sessions, authenticators, or recovery info? | Combine recovery with incident response |
| IdP or MFA service outage | Is it infrastructure failure or one user losing a method? | Handle availability and emergency paths separately |
| Planned device swap | Can the new device be bound before retiring the old one? | Proactive replacement workflow |

A lost device must be treated as a source of risk, not just a login inconvenience. Even so, a single user submitting a recovery request is not enough for the system to immediately swap every factor or lock every session of the named account.

**Report intake** can be separated from **restriction or revocation decisions**. Actions impacting accounts must rely on signals, authority, and defined policies. This separation prevents an unverified party from causing denial of service merely by submitting repeated false reports.

For users holding both regular work accounts and separate admin accounts, identify the exact subject and relationship between them. Recovering a regular account does not automatically recover privileged accounts or all linked roles.

## 3. Preparing Before an Incident Occurs

### 3.1. Backup Methods Must Be Enrolled and Stored

Registering an additional qualifying WebAuthn authenticator helps users maintain authentication capability when losing a primary device. Yubico emphasizes that a weak re-issuance path can undermine phishing-resistant credentials; backup methods must be considered within the full design. [Yubico — Account Recovery](https://developers.yubico.com/WebAuthn/WebAuthn_Developer_Guide/Account_Recovery.html)

In PAM, inventory who backup methods are attached to, which types are allowed, whether they remain usable, and how they are revoked. Do not use one shared key across a team in place of individual identity.

Separating storage locations prevents simultaneous loss. A recovery code stored on the same phone holding the primary authenticator can be lost in the same incident. Separation must fit storage models and real workflows, not just on-screen reminders.

### 3.2. Contact Details Must Have a Lifecycle

Notification addresses, recovery addresses, and trusted contacts serve different roles. A notification email is not automatically strong enough to take back an admin account.

Verify setup or modification of channels per policy, log necessary change history, and let subjects check that details remain accurate. Do not immediately treat a phone number just stated by a caller as proof they own the account.

Nor should an old address automatically be restored simply because it existed before: that address may have been changed because control was lost. Historical data is an investigative input, not automatically a safe destination to send new secrets.

### 3.3. Preparing Workflows for High-Privilege Users

An IdP administrator, vault administrator, and user permitted only one support session may need different workflows. Policy should pre-define account tiers, accepted recovery methods, authorized parties, and post-recovery restrictions.

If the sole IdP administrator loses all methods, a workflow depending entirely on that person will deadlock. Prepare backup authority and controlled emergency operational routes rather than figuring it out after an outage hits.

## 4. Choosing Appropriate Evidence, Avoiding Counting Multiple Signals from One Source

OWASP notes that recovery must help legitimate users regain access without creating an MFA bypass. No single approach suits every application; handling must consider risk models and user controls. [OWASP — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa)

### 4.1. Sources That Can Participate in the Workflow

Depending on policy and target assurance level, the workflow may use a remaining authenticator, pre-issued recovery codes, established contacts, or re-performing appropriate identity verification.

Do not read this list as options where each item always suffices alone. Quantity, combinations, and conditions must match actual account requirements. A recovery code acceptable for an ordinary app may not suffice to re-issue an infrastructure admin's method.

### 4.2. Multiple Signals Do Not Mean Multiple Independent Sources

For example, corporate email, internal chat messages, and calls from an app may all sit on the exact phone suspected of compromise. Collecting all three does not create three independent pieces of evidence.

Similarly, details like manager name, employee ID, or current project can help route support yet may already be known or leaked. Do not treat a set of easily discovered answers as sufficient proof to re-issue privileged MFA.

A video call also belongs inside a governed verification workflow. Subjective recognition or an approver saying "I know this person" does not replace all evidence requirements.

### 4.3. Recovery Approval Differs from Identity Proofing

A manager can confirm an employee still works there and needs recovery to continue duties. A service owner can confirm operational impact. That is information about relationship and need, not proof the requester is actually that employee.

If a workflow requires two approvers, there must be two authorized people without self-approval per rules. Still, two people approving an untrustworthy evidence set does not make that evidence reliable.

In the PAM model, store **identity verification results** separately from **decisions authorizing recovery** to avoid conflating the two.

## 5. Recovery Codes and Temporary Tokens

### 5.1. Distinguishing Secret Types

| Type | Function | Notable Handling |
|---|---|---|
| Pre-issued recovery code | Evidence used when normal methods are gone | Usage limits, secure verification, re-issuance management |
| Case-scoped recovery token | Allows continuing one specific step within a narrow window | Bound to case, subject, purpose, and state |
| TOTP seed | Secret used to compute and verify OTPs | Cannot be managed like a recovery code checked once |
| Authenticator enrollment QR | May contain linking data or registration secrets | Do not place in tickets, recordings, or inappropriate logs |
| Target account credential | Grants access to hosts, databases, or services | Belongs to vault/PAM lifecycle, not user recovery secrets |

NIST requires saved recovery codes to be stored appropriately hashed, rate-limited, and invalidated after use. Do not mechanically apply this storage approach to secrets the system needs for computation, such as TOTP seeds. [NIST SP 800-63B-4 — Saved Recovery Codes](https://pages.nist.gov/800-63-4/sp800-63b.html#saved-recovery-codes)

### 5.2. Recovery Tokens Need Narrow Purpose

OWASP describes properties such as secure random generation, adequate length, safe storage, single-use, and expiration for reset flow tokens/codes. These are useful technical principles when designing temporary tokens, yet password-reset flows do not replace MFA recovery verification requirements. [OWASP — Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

In this lesson's recovery model, a temporary token permits completing only one step such as binding a new authenticator. It is not a bearer credential to open the entire PAM portal.

At a minimum, the server must verify:

- Right subject, tenant, and active recovery case.
- Right purpose and step in the workflow.
- Expiration, usage count, and bound interactive session per design.
- Case has not been canceled, superseded, or revoked.
- Mandatory verification and approval conditions remain valid.
- No identity or risk state changes forcing re-evaluation.

Do not send tokens or recovery codes in ticket comments, application logs, tracking parameters, or multi-recipient notifications. Support channels can record case references and outcomes rather than holding usable secrets.

### 5.3. Single-Use Must Be Enforced Server-Side

Two concurrent requests may present the same token. Checking "unused" and marking it afterward in two unprotected operations can let both proceed.

The system needs conditional consumption so only one valid action wins usage rights. Downstream steps must also prevent duplicate writes, avoiding binding extra authenticators unintentionally when clients retry after timeouts.

If a token was consumed yet binding failed, the workflow needs safe state tracking and continuation. Do not automatically revert the old token to unused while ignoring that it may have been copied or used in another branch.

## 6. Recovery Flow for Privileged Accounts

A model can separate the following stages:

```mermaid
flowchart TD
    A[Intake recovery case] --> B[Classify lost method or suspected compromise]
    B --> C[Evaluate necessary restrictions and revocations]
    B --> D[Verify identity per policy]
    C --> E[Track results across each layer]
    D --> F[Recovery decision for exact subject and scope]
    F -->|Ineligible| G[Hold, deny, or escalate appropriately]
    F -->|Eligible| H[Issue session or token for re-enrollment only]
    H --> I[Bind and verify new authenticator]
    I --> J[Fresh authentication per admin policy]
    J --> K[Check revocation conditions and current permissions]
    E --> K
    K -->|Eligible| L[Allow PAM usage per valid permissions]
    K -->|Mandatory items unconfirmed| M[Maintain restrictions and continue reconciliation]
```

### 6.1. Intake Without Unnecessary Information Disclosure

A public recovery endpoint should not let strangers infer which accounts exist or which are administrators. Responses, rate limits, and support paths must balance legitimate usability with anti-abuse.

Do not immediately lock an account merely on one unverified request. Evaluate signals and apply anti-abuse policies while preserving loss reporting for legitimate subjects.

### 6.2. Pinning Case Target and Contents

A case needs a stable subject reference, tenant, reason, affected method type, verification basis, and revision if contents can change.

If the requester switches to another account after verification, the old decision must not apply to the new account. Changing beneficiary, scope, or significant justification requires reprocessing.

### 6.3. Re-Enrollment Sessions Have Minimal Privileges

A session strictly for re-enrollment may allow:

- Viewing minimal details needed to recognize the account.
- Binding one method of a permitted type.
- Confirming the new method works.
- Finishing the workflow or reporting an issue.

That session must not simultaneously allow reading secrets, changing roles, arbitrarily editing recovery addresses, bypassing approvals, or activating production grants.

Restrictions must be enforced in APIs and backend services, not only by hiding buttons in the UI. If a vault read endpoint only checks "has session", a recovery session can become a secret-extraction path.

### 6.4. Completion Requires Reauthentication and Permission Evaluation

After the new authenticator is bound, the lesson's model requires a fresh authentication per administrative policy. The recovery session is terminated or invalidated per design.

Next, PAM checks current permissions, account status, grants, device posture, and risk limits. Recovery does not restore revoked memberships, extend expired grants, or remove JIT/JEA requirements.

## 7. Lost Method vs. Suspected Account Compromise Require Two Different Perspectives

When account compromise is suspected, changing a password or adding a new authenticator may be insufficient: another actor may still hold active sessions or have modified recovery details. OWASP recommends examining independently established evidence, reviewing unauthorized changes, and handling remaining sessions and recovery paths. [OWASP — Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise)

For PAM, inspect layer by layer:

| Layer | Examples of Objects to Inspect |
|---|---|
| Identity | Authenticators, backup methods, recovery details, support permissions |
| IdP | SSO sessions, account status, potentially reusable authentication results |
| PAM application | Portal sessions, tokens, and pending transactions |
| Grant | Pending activation permissions, granted privileges, and expiration |
| Broker | Running administrative sessions and reconnect capability |
| Target | Accounts, temporary rights, tokens, or disclosed credentials |
| Evidence | Change events, sessions, and actions needing preservation |

Revocation scope must follow affected objects. Do not close another user's session solely because they share a NAT IP or a broker-managed target account.

If the user read a secret from the vault during the suspect window, evaluate whether that secret was taken and continues to be used outside PAM. When target credential rotation or revocation is needed, assess consumers and operational impact. Do not assume an MFA reset automatically rotates credentials across every system.

Evidence preservation must also match urgency. Do not delete authenticator or session history merely to make the account page look "clean".

## 8. Revocation Must Produce Results, Not Just a Sent Command

### 8.1. Distinguishing Milestones

A system may have:

1. Recorded the decision to disable an authenticator.
2. Sent the request to the IdP.
3. Received IdP confirmation.
4. Blocked new authentications.
5. Handled existing sessions per policy.
6. Reconciled affected grants and administrative sessions.

These milestones are not synonymous. Deleting a credential record may block new authentications without ending an already-issued session cookie. Closing a portal session also does not prove every broker session closed.

Status should reflect each layer: pending, confirmed, failed, or unknown. Do not collapse everything into one `mfa_reset=true` flag.

### 8.2. Preventing Late Events from Restoring Access

A recovery case may be canceled or superseded while an "identity verified" event is still in flight to another system. The receiving component must verify current case revision, state, and expiration before issuing tokens or permitting re-binding.

A new case may invalidate old case tokens per policy. Define this rule clearly and ensure enforcing components share the same interpretation.

Retried notifications must not create extra enrollment sessions or reset usage counts. An event ID prevents duplicates, yet does not replace checking object state.

### 8.3. Do Not Lift Restrictions Until Conditions Are Met

A user may be permitted to enroll a new method while a revocation step is pending, yet returning to administrative operations must follow defined conditions. If policy requires confirming termination of a class of potentially abused sessions, do not report full recovery complete until that step finishes.

Conversely, do not force revoking unrelated items just to reach a generic status label. Bind scope to the case and actually affected objects.

## 9. Permissions for Helpdesk and Operators

Personnel holding recovery permissions can affect other people's login methods. This is a special privilege that must be inventoried and controlled within the PAM/IdP platform itself.

A separation-of-duties model can include:

| Role | Scope |
|---|---|
| Intake staff | Create case, guide user, collect minimal details |
| Verifier | Execute authorized verification methods |
| Decision maker | Authorize recovery steps per policy |
| Execution service | Issue narrow enrollment permissions and manage state |
| Reviewer/Monitor | View evidence, reconcile, and investigate exceptions |

Not every organization needs five distinct people. What matters is identifying which responsibilities must not be concentrated, especially for powerful admin accounts, and enforcing rules rather than only documenting them.

Controls can include scoping support permissions by tenant and account group, prohibiting self-recovery, strong authentication for support staff, JIT for reset privileges, and multi-party decisions for sensitive account tiers.

Support staff should not know or enter recovery codes on a user's behalf when protocols allow the subject to present them directly to the verification system. Tickets and support call recordings must avoid capturing unnecessary secrets.

Also govern permissions to edit recovery workflows, change approver lists, modify contact details, and skip verification steps. If someone can alter policy to reset a powerful account and change it back, protecting only the reset button is insufficient.

## 10. Complete Example: On-Call Engineer Loses Primary Key

### 10.1. Context

An operations engineer reports losing their primary key, cannot use a backup method, and needs to return to payment system administration. The account can activate production grants yet has no standing privileges on any machine.

The organization has a dedicated recovery policy for this group, covering accepted verification methods, decisions by two independent authorities, a narrow enrollment session, and revocation checks before restoring PAM usage. The example does not claim that workflow automatically achieves a specific standard assurance level.

### 10.2. Illustrative Case State

```yaml
recovery_case_ref: rc-oncall-518
revision: 2
tenant_ref: tenant-payments
subject_ref: principal-oncall-17
reported_event: primary_authenticator_lost
policy_ref: privileged-recovery-v3
identity_check:
  state: verified
  evidence_ref: identity-check-518
decision:
  state: authorized_for_reenrollment
  decision_refs:
    - recovery-owner-decision-518
    - recovery-security-decision-518
bootstrap_scope:
  allowed_actions:
    - enroll_approved_authenticator
    - confirm_new_authenticator
  privileged_access: denied
  expires_at: "2026-11-26T14:26:00+07:00"
  successful_enrollment_limit: 1
containment:
  old_authenticator: invalidation_confirmed
  affected_identity_sessions: invalidation_confirmed
  affected_pam_sessions: reconciliation_pending
```

This is mock data describing server state. No recovery codes, tokens, or authenticator secrets appear in the example. Verification and decision outcomes must be produced by authorized parties, never accepted directly as evidence from client payloads.

### 10.3. Timeline

1. At 14:00 on 2026-11-26, UTC+07:00, the system intakes the loss report and creates a case.
2. Authorized personnel evaluate signals, identifying affected authenticators and sessions.
3. At 14:03, invalidation of the old authenticator is confirmed; session layers continue reconciling separately.
4. At 14:12, policy verification methods complete and are recorded via evidence references.
5. At 14:15, mandatory re-enrollment authorization decisions are recorded for the exact revision.
6. At 14:16, a narrow enrollment session expiring at 14:26 is issued.
7. At 14:18, the engineer enrolls and confirms a new authenticator within permitted limits.
8. At 14:20, the engineer performs fresh authentication meeting administrative policy.
9. PAM continues blocking grant activation while mandatory session reconciliation remains incomplete.
10. At 14:22, required outcomes are confirmed; PAM checks current permissions before returning to normal workflows.

The engineer could not use the narrow enrollment session to read secrets between 14:16 and 14:20. Nor did a new grant appear automatically simply because recovery finished. Production work still traverses requests, approvals, JIT windows, and corresponding JEA restrictions.

### 10.4. Failure Branches

- If evidence is insufficient: case is not authorized for enrollment, even if work is urgent.
- If session expires before completion: not automatically extended; reprocessed per case state and conditions.
- If request retries after success: does not create extra authenticators beyond the limit.
- If compromise indicators appear: transition to appropriate incident response scope, reviewing related changes.
- If new authenticator is not of a permitted type: not treated as having restored required authentication levels.
- If revocation at one layer remains unconfirmed: state reflects the pending portion and maintains mandatory restrictions.

## 11. Recovery During Infrastructure Outages and Break-Glass Paths

An IdP service outage does not mean all users' authenticators need resetting. Mass resets may fail to restore availability while unnecessarily altering identities.

An emergency plan must define:

- Which systems remain operational when the IdP or MFA suffers an outage.
- Which emergency identities are used and who is authorized.
- How backup credentials are stored, access-controlled, and used.
- Privilege scope, time limits, evidence, and notifications.
- How privileges are closed, credentials handled, and post-audit conducted when service returns.

Break-glass routes must be prepared so they do not depend entirely on the failing component. However, that independence does not permit dropping all controls or using untraceable shared accounts.

Using emergency privileges once also does not allow all users to skip MFA after the outage. Returning to normal mode requires confirming state, cleaning temporary rights, and handling related credentials.

For workloads, do not use employee recovery to re-issue service secrets. Machine identities, application credentials, and consumers need separate lifecycle workflows, even though a human may be authorized to perform that task through PAM.

## 12. Evidence, Notifications, and Privacy

### 12.1. Audits Must Connect the Entire Chain

```text
Recovery report or request
    -> Subject, tenant, and incident classification
    -> Verification method and outcome
    -> Authorization decision on exact revision
    -> Narrow enrollment session and usage
    -> Newly bound authenticator
    -> Fresh authentication per policy
    -> Revocation and reconciliation of affected layers
    -> PAM usage restoration outcome
```

Retain actual actor, assisted user, server timestamps, policy reference, case revision, modified objects, and outcome. When support staff act on someone's behalf, audits must reflect both identities.

Do not log recovery codes, QR codes with secrets, PINs, private keys, or still-usable tokens. Identity evidence can also contain personal data; store within necessary scope using access-controlled references rather than copying into every ticket.

### 12.2. Notifications Are Detection Capability, Not Verification

Notifications can inform subjects that a case was created, a method changed, or recovery completed, along with how to report unrecognized events. Contents need not expose secrets or full identity evidence.

Sending a notification does not prove the subject received or approved it. If a step requires verification feedback, explicitly design the corresponding protocol and channel.

A channel suspected of compromise is also unsafe for sending new credentials. Multiple addresses or channels may be needed per policy, while avoiding broadcasting sensitive data to uninvolved parties.

### 12.3. Measure Outcomes Rather Than Only Reset Speed

Useful metrics include percentage of cases completed per policy, verification duration, time until revocation confirmation, number of cases with unreconciled items, token replay attempts, and recoveries unrecognized by subjects.

Fast turnaround matters operationally, yet if used as the sole target, support staff may feel pressured to skip checks. Consider both work restoration capability and adherence to privilege boundaries.

## 13. Common Design Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Reset MFA then allow password login into production | Recovery becomes a downgrade path | Issue only a narrow enrollment step; require fresh compliant authentication |
| Trust new phone number given by caller | Sends recovery rights to an unverified party | Use verified workflows and sources |
| Manager approval treated as all evidence | Conflates business need with identity | Separate verification from decision |
| Single token usable multiple times | Enables unintended extra enrollments | Conditional consumption and duplicate-write prevention |
| Removing authenticator treated as full sign-out | Old sessions or grants remain active | Track and reconcile layer by layer |
| Rotate target passwords after every recovery | Can cause unnecessary disruption | Assess exposure scope and consumers before rotation |
| Restore all old permissions | Resurrects expired or revoked rights | Check current permissions after recovery |
| Store codes in tickets for easy support | Secrets leak to viewers and exports | Store only references and outcomes |
| Lock account immediately on every case creation | Allows DoS via fake reports | Separate intake, evaluation, and authorized action |
| Keep copies of old methods for arbitrary "undo" | Can reintroduce suspected compromised secrets | Design safe forward recovery and keep change history |

## 14. Practice Designing a Recovery Case in Lab

Select a lab account capable of opening a test administrative session without production privileges. Describe a scenario of losing the primary authenticator and build a recovery case using mock data only.

Practice outputs include the recovered identity, accepted verification methods, authorized parties, enrollment session permissions, expiration, and conditions permitting return to PAM. Identify separately which authenticators, sessions, grants, and target credentials might be affected.

Then test these scenarios:

| Scenario | Behavior to Verify |
|---|---|
| Qualifying backup authenticator remains | Follows appropriate replacement workflow without downgrading |
| Insufficient identity evidence | New enrollment permission not granted |
| Two requests use same token | Only one valid action proceeds |
| Case changes subject or revision | Old decision not misapplied |
| Enrollment session calls vault API | Denied |
| New authenticator enrolled without fresh authentication | Does not yet hold administrative privileges |
| Old case event arrives after cancellation | Does not restore access |
| Broker session revocation unconfirmed | Maintains state and restrictions per policy |
| Recovery finishes while grant expired | Does not extend or re-issue grant |
| Account compromise signs present | Scope reviewed and handled per response flow |

Results must prove the user regains authentication capability without creating out-of-scope administrative privileges. A case is considered complete under the model only when the new method works, mandatory conditions are confirmed, and PAM continues checking current permissions on subsequent use.
