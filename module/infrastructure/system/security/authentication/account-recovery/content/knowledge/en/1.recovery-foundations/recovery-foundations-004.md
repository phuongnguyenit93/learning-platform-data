# Account Recovery as a Security Control

## 1. Why Does Account Recovery Belong to Security Design?

An account may require a strong password, MFA, and a passkey at sign-in, yet still be taken over if support staff are willing to delete those factors after a single phone call. An attacker does not need to bypass the login screen if they can convince the system to replace authentication means with ones they control.

**Account recovery is the process of deciding who is permitted to re-establish control over a digital identity when the intended authentication path is no longer usable.** The outcome of this decision may allow setting a new password, attaching a new authenticator, or registering a new passkey. Every outcome changes the foundation the system uses to trust a user.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the recovery flow must handle losing a password, MFA, a passkey, or an authentication device while reducing the risk of account takeover. Therefore, the "Forgot password" page is only one entry point. Identity verification policies, single-use tokens, abuse prevention, support workflows, and session controls all belong to the same security control.

After this lesson, learners can:

- Explain the security impact of replacing authentication means.
- Distinguish evidence of account ownership from risk assessment signals.
- Determine eligibility conditions for recovery and permissions granted at each stage.
- Connect recovery with revoking old access rights, notifications, and incident handling.
- Evaluate a design based on both takeover resistance and legitimate user recoverability.

## 2. Distinguishing Operations That Are Commonly Bundled Together

Not every "unable to sign in" request requires wiping the entire security state of the account.

| Situation | Decision to Make | Reasonable Scope of Change |
| --- | --- | --- |
| Forgot password, but another suitable authenticator remains usable | Are conditions met to set a new password? | Replace password; continue enforcing existing MFA |
| Lost phone containing MFA app, but still has password and backup option | Is there sufficient evidence to replace the lost factor? | Replace the specific factor per policy; inspect the old device |
| Lost device containing passkey | Is there another passkey, permitted sync capability, or backup option? | Use a still-valid path or recover before attaching a new passkey |
| Lost all authentication means | Can the relationship between the requester and the account be re-established? | Recovery flow with policy-accepted evidence |
| Suspected account takeover | Who is the rightful principal and what attacker access still remains? | Recovery combined with handling sessions, authenticators, and unauthorized changes |

NIST SP 800-63B-4 distinguishes recovery when losing the ability to authenticate at the desired assurance level from binding a new authenticator while the user can still authenticate with another one. This distinction helps select the right process rather than treating every forgotten password as a reason to lower security requirements. [Source: NIST, Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery).

In a specific product, the same UI can lead to multiple server-side workflows. A convenient interface does not mean every situation receives the same recovery permissions.

For example, a password reset link only grants permission to change the password. It does not automatically prove the requester is allowed to delete MFA, change the recovery email, or create an admin session.

## 3. Control Objectives: Recover the Right Person and Retain Control

### 3.1. Three Outcomes to Protect

**Confidentiality:** unauthorized parties must not read account data by abusing recovery. Even whether an account exists can be sensitive in certain services.

**Integrity:** only requests meeting policy may change passwords, bind authentication factors, or edit recovery information. A verified request must not be swapped to another account, purpose, or change.

**Availability:** legitimate users have a viable recovery path. Outsiders must not use recovery forms to repeatedly lock accounts, flood mailboxes, or disable victims' authentication means.

These three objectives must be considered together. Accepting every request increases takeover likelihood. Rejecting every request causes users to lose data and can push them toward out-of-band support workarounds.

### 3.2. One Flow, Multiple Control Layers

| Control Layer | Role in Recovery | Examples |
| --- | --- | --- |
| Preventive | Stop ineligible requests from becoming security changes | Verify evidence, scope token purpose, authorize support actions |
| Detective | Spot abuse or unexpected changes | Anomaly alerts, decision logs, independent notifications |
| Corrective | Terminate unauthorized control and re-establish a safe state | Revoke sessions, invalidate compromised factors, clean up unauthorized enrollments |

One layer cannot completely replace another. Having logs does not make a wrong authorization decision safe. Good verification is also insufficient if an attacker's session continues working after the account holder successfully recovers.

## 4. Identifying Adversaries, Evidence, and Trust Boundaries

### 4.1. Assume Adversaries Know Extensive Information

A realistic design must account for an attacker knowing the login email, date of birth, company name, or leaked transaction history. An adversary may also compromise a mailbox, control a phone number, steal session cookies, or manipulate support staff with an urgent-sounding story.

Personal information can help locate the right ticket to process, but locating the right ticket does not equate to proving ownership. Job titles, manager names, or account screenshots can also be gathered or forged.

### 4.2. Distinguishing Evidence from Risk Signals

| Observed Fact | What Conclusion Can It Support? | Limitations to Remember |
| --- | --- | --- |
| Successful use of a previously bound authenticator | Requester controls that authenticator | Must consider compromise status, revocation, and actual authentication level achieved |
| Valid, unused backup recovery code | Requester holds a previously issued secret | Code may have been stolen or reside on the same lost device |
| Receiving a code at a registered recovery address | Requester controls the receiving channel at that time | Does not itself prove other independent factors; channel may be compromised |
| Documents or re-proofing workflow | May verify real-world identity under an appropriate process | Must link that identity to the account; a single photo is insufficient |
| Familiar IP, familiar language, device showing familiar signals | Adds context for risk assessment | Not a secret; can change, be spoofed, or be shared |
| New email provided right inside the request | An address the requester wants to use | Has no trust relationship with the account holder yet |

**"Low anomaly" signals do not themselves create proof of ownership.** For example, accessing from an office network may reduce one kind of suspicion, but others on the same network can also send requests.

Similarly, two steps do not necessarily create two independent sources of evidence. If both the first code and the second link go to the same compromised mailbox, the adversary still only needs to control one source. Storing backup codes in the recovery mailbox itself also creates a shared point of failure.

### 4.3. Boundaries Must Be Protected on the Server Side

The form submitter has permission to propose recovery; they do not yet have permission to modify security information. Support staff have permission to process tickets within their granted scope; they do not implicitly have permission to bypass evidence standards. The email delivery service only handles delivery; successful delivery is not an authorization decision.

All these transitions must be enforced in the backend. Hiding the "Delete MFA" button in the UI has no effect if the corresponding endpoint still accepts a recovery token intended only for password reset.

## 5. Set Policy Before Choosing Screens or Tokens

### 5.1. Examine Every Entry Path into the Account

Suppose an account has three access paths:

```text
Path A: sign in with a passkey complying with policy.
Path B: recover via pre-configured backup options.
Path C: call support to request replacing authentication means.
```

If Path C only requires public information, Path A's quality cannot compensate for that gap. When evaluating, list the website, mobile apps, legacy APIs, internal tools, and support processes. Every path capable of granting the same control must fall within policy scope.

The goal is keeping the risk of recovered permissions within organizationally accepted limits. This does not mean forcing users to present the exact authenticator they just lost. The system needs a combination of alternative evidence suited to the impact of the permissions to be granted.

### 5.2. Illustrative Decision Matrix

The table below is a design example for a hypothetical service, not a default configuration applied to every product. Security teams must define concrete evidence combinations, independence, and assurance levels before implementation.

| Situation | Handling Potentially Accepted by Policy | Permissions Not Automatically Granted |
| --- | --- | --- |
| Password-only account, recovery email still secure | Allow setting a new password via verified channel after risk checks | Special permissions higher than originally held |
| Forgot password, MFA still usable | Reset password and continue requiring MFA during sign-in | Disabling MFA or treating email verification as completing MFA |
| Lost one MFA factor, suitable backup evidence remains | Allow replacing the lost factor after passing approved evidence combination | Skipping all subsequent authentication requirements |
| Lost all authenticators, account has prior linked proofing record | Route to re-proofing and vetting workflow commensurate with risk level | Receiving one document and immediately handing over the account |
| Lost all authenticators, no remaining evidence strong enough to link to account | Reject granting permissions and explain remaining viable options | Switching email to a new address just because requester recited accurate info |
| High-impact administrative account | Use strong evidence, independent approval, and scoped recovery per policy | Bypassing policy because the request comes from someone with a high title |

Not every service has a basis for re-proofing. For a pseudonymous account never linked to a legal identity, presenting someone's ID card does not automatically prove that person owns the account. Recovery capabilities should be published and setting up backup options encouraged while the user can still sign in.

### 5.3. Invariants

A policy can be concretized through conditions that must always hold true:

1. Every decision binds to one account, one purpose, and one set of allowed changes.
2. Evidence must remain valid at the time the change is approved; revoked status must not be ignored.
3. A newly entered email or phone number does not itself become evidence for that same change.
4. Recovery session permissions are only enough to complete the authorized steps.
5. Every path that modifies authentication means, including support tools, must pass through the corresponding policy.
6. Success must be accompanied by handling old access rights per the risk scenario and recording the decision.

These conditions tell implementers which properties to protect, rather than just copying a code-sending screen.

## 6. Designing a Lifecycle with Explicit Permissions

A recovery case should have its own state, separated from the account's "signed-in" state.

```mermaid
stateDiagram-v2
    [*] --> Requested: Accept request
    Requested --> Verifying: Select policy and collect evidence
    Verifying --> ApprovedLimited: Conditions met for specific purpose
    Verifying --> Review: Additional vetting needed
    Review --> ApprovedLimited: Sufficient evidence and approval
    Review --> Rejected: Policy not met
    Verifying --> Rejected: Evidence insufficient
    ApprovedLimited --> Rebinding: Allow setting up new authenticator
    Rebinding --> Securing: Complete allowed change
    Securing --> Completed: Handle old permissions and record result
    Requested --> Expired: Case expired
    Verifying --> Expired: Verification expired
    ApprovedLimited --> Expired: Temporary permission expired
    Rebinding --> Expired: Expired before completion
    Completed --> [*]
    Rejected --> [*]
    Expired --> [*]
```

The diagram depicts only the main flow. An implementation also needs to handle request cancellation, revoked evidence, contention, and system errors. Completion must not be marked if necessary security conditions have not been guaranteed.

### 6.1. Accepting a Request Does Not Mean Changing the Account

An unverified request must not invalidate the current password, delete MFA, or lock the account holder out of signing in. If simply knowing an email can cause those changes, the recovery form becomes a denial-of-service tool.

Public responses can use a generic message like "If the information matches, instructions will be sent through the registered channel." Both response codes and processing-time differences must be examined to limit account enumeration. OWASP recommends consistent responses and limiting excessive automated requests. [Source: OWASP, Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

### 6.2. Verification Produces a Scoped Decision

The verification result should clearly answer:

```text
Which account: identified internal account.
Which purpose: replace password, replace specific factor, or attach new passkey.
Which evidence: type, verification timestamp, and related version.
Which permission: set of allowed operations for a limited time.
Which conditions: approval required, post-recovery restrictions, or re-authentication.
```

For example, a `PASSWORD_RESET_ALLOWED` result must not be interpreted as `ALL_SECURITY_SETTINGS_ALLOWED`. This is especially critical when multiple endpoints share a token-checking library.

### 6.3. Temporary Permissions Are Not Normal Usage Sessions

A recovery session can allow entering a new password or registering an approved authenticator. It should not yet allow viewing the entire profile, exporting data, transferring money, or issuing API keys.

After replacing an authentication means, the user must complete sign-in according to the account's policy. Resetting a password does not automatically turn a one-time mailbox check into full authentication for all permissions.

In the diagram, `Securing` is the step ensuring old permissions are handled as required. If the session revocation infrastructure has not met the condition, the flow must not be declared complete and open full permissions just so the UI shows success.

## 7. Single-Use Tokens Are Enforcement Tools, Not the Whole Policy

A recovery token is typically a secret that the holder can use to execute a limited operation. Therefore, token quality must be viewed alongside the delivery channel and the permissions it grants.

Foundational properties include generation with a cryptographically suitable random source, sufficient unpredictability, expiration, single-use, and secure storage. These are principles outlined by OWASP for password reset tokens. [Source: OWASP, Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#introduction).

From a control-design perspective, the token must also be bound to the account, purpose, and approved recovery case. A token for account A must not work with account B's parameters; a password-change token must not invoke an MFA-deletion API.

"Single-use" must be guaranteed even when two concurrent requests arrive. Checking `unused` and updating in a separate step can create a window where two processes both accept. The design needs an atomic transition or equivalent mechanism, and must define behavior when transactions fail and when users retry requests.

For example, consuming the password-change permission and updating the password must have a consistent outcome: the password must not be changed twice from the same permission; nor should a false failure be reported causing the user to retry an already-consumed code without knowing the earlier change succeeded. This is a flow-consistency requirement regardless of whether the token is represented as a random string or a signed format.

For short OTPs, attempt limits and validity duration are especially important. Hashing a code with a small value space does not by itself provide strong protection against offline guessing. OWASP also distinguishes OTPs sent to users from TOTP seeds; the two have different lifecycles and storage methods. [Source: OWASP, Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#one-time-password-otp-handling-and-storage).

Within the scope of this foundational lesson, what to preserve is: a token proves the right to use a specific capability. It does not increase the trustworthiness of a channel already controlled by an adversary and does not replace decisions about required evidence.

## 8. Recovery Must Handle Existing Access Rights

### 8.1. Distinguish Three Objects

| Object | Function | Why Review During Recovery? |
| --- | --- | --- |
| Authenticators | Prove identity to start or elevate authentication | A lost device or unauthorizedly added authenticator can continue being used to sign in |
| Sessions and refresh tokens | Maintain access after prior authentication | An attacker may continue accessing even though the password was just changed |
| Granted permissions and integrations | Allow actions or access through other apps | API keys, delegated permissions, or unauthorizedly added roles can create alternative access paths |

Do not assume that changing a password automatically revokes all sessions or deletes all delegated permissions. Those behaviors depend on the system's design.

If access tokens are accepted by services based solely on signature and expiration, revoking refresh tokens only prevents issuing subsequent tokens; already-issued access tokens may still work. The system must decide on revocation-status checking mechanisms, security versions, or appropriate remaining lifetimes. Actual propagation delay must be known before promising "all devices signed out."

### 8.2. Choose Actions Based on Scenario

For a routine forgotten password, policy must specify how old sessions are handled and require re-authentication. When compromise is suspected, the scope must expand to authenticators, recovery details, and unauthorizedly changed access rights. Changing one secret while leaving the adversary's access path intact fails the recovery objective.

Creating or elevating a new session must also avoid inheriting an untrusted session identifier. OWASP advises renewing the session ID when privilege levels change and re-authenticating after risky events. [Source: OWASP, Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change).

It is not always necessary to delete every valid authenticator in every scenario. If only one key is lost and a safe backup key remains, deleting the backup key can reduce recoverability. Distinguish between authenticators known to be lost, compromised, unauthorizedly added, and still valid.

### 8.3. Notifications Support Detection, Not Replace Verification

Notifications should help the account holder recognize requests or changes they did not perform, know when they occurred, and have a reporting path. Notification channels must be chosen according to security state; an address newly provided by the requester cannot be the sole place receiving alerts about changing that very address.

NIST requires notification when recovery occurs and describes methods such as pre-stored codes, sent codes, recovery contacts, or re-proofing. These are method categories for building policy, not an assertion that using any single method alone satisfies every assurance level. [Source: NIST, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery).

Receiving no objection does not prove a request is legitimate. The account holder may have lost their device, not received the notification, or not read it in time. A waiting period can create a window for detection, but does not make weak evidence become strong evidence.

## 9. Manual Support, Abuse Prevention, and Operability

### 9.1. Support Staff Must Work Within the Same Policy

If admin tools have an unconditional MFA-deletion button, website policies will not cover the support path. Tools must enforce role-based permissions, require reasons and evidence records, and restrict operations based on vetting outcomes.

For high-impact changes, two people with independent roles may be required to approve. However, two signatures on the same insufficiently trustworthy information can still lead to a wrong decision. Independent approval controls operations and abuse of authority; it does not replace evidence quality.

Claims like "I am an administrator," "I need this urgently," or "send the code to this new email" must not automatically create exceptions. If an organization has an emergency access mechanism, that mechanism must be designed upfront with separate scope, accountability, and monitoring.

### 9.2. Abuse Prevention Must Protect Legitimate Users Too

A strategy can combine limits per recovery case, target account, request source, receiving channel, and system-wide. Limiting solely by IP easily misses distributed sources; overly rigid per-account limits can be used to lock out victims.

Distinguish message-sending limits, evidence-attempt limits, and account-lock decisions. An outsider submitting too many requests should not automatically render all of the account holder's valid authenticators inoperable.

When a code-delivery service fails, the system can keep the ticket in an incomplete state and guide retrying. Do not let a provider outage push support into changing details using weaker evidence. Failures in the recovery flow should also not spill over into normal sign-in for people who still hold valid authenticators.

### 9.3. Preserve Decision Audit Trails Without Exposing Secrets

Logs should record the case ID, internal account ID, before and after states, purpose, evidence types, policy version, approver, and outcome of handling old permissions. Data storage must have access scopes and retention durations aligned with operational needs.

Do not put full tokens, OTPs, new passwords, or complete identity documents into application logs. URLs, analytics systems, and support tools must also be controlled so recovery secrets are not copied to places accessible by many people.

If re-proofing is needed, define the minimum data required to link the right person to the right account. Collecting more documents without the ability to verify them only increases the volume of sensitive data to protect.

## 10. End-to-End Example: Lost Phone of an Expense Approver

Suppose Lan has an account in an internal system, signing in with a password and phone-based MFA. The account has expense-approval authority. Her phone is lost, but Lan still has pre-configured backup options. The system has an approved policy for replacing an MFA factor using a suitable combination of backup evidence.

### 10.1. Handling That Creates a Takeover Path

A design that only asks for an email, receives a link, sets a password, and then automatically deletes MFA makes expense-approval authority depend entirely on the mailbox. If an adversary compromises the mailbox, the account's MFA layer no longer protects this recovery path.

If the system then leaves the old session active on the lost device, the account holder may see a "recovery successful" message while a dangerous access path remains active.

### 10.2. Applying Controls

1. **Classify the request correctly:** Lan lost her MFA factor, not a default request to wipe all factors. Opening a ticket does not yet alter the account.
2. **Apply high-impact account policy:** the backend checks the backup evidence combination, validity state, and anomaly indicators. Recent changes must be evaluated in the context of takeover risk.
3. **Grant a limited capability:** if eligible, Lan is allowed to replace the specific factor. This session cannot yet approve expenses or create API keys.
4. **Set up the new authenticator:** the new factor is enrolled and tested successfully; the factor on the lost device is handled per policy.
5. **Handle old access paths:** revoke related sessions and permissions according to the lost-device scenario, with enforcement guarantees at the services using them.
6. **Conditional completion:** record the decision, emit notifications via appropriate channels, and require sign-in per policy. Expense-approval actions remain subject to separate authentication and business approval requirements.

If no backup evidence remains, the ticket must go to an appropriate vetting process. Merely knowing a manager's name or stating the correct employee number is not enough to skip that step.

If the company uses a centralized identity provider, identify where authenticators are owned and who has authority to replace them. A business application should not create a new local password to bypass the identity provider's recovery mechanism.

### 10.3. Remaining Limitations

This flow does not make Lan's device inherently safe. If the device used to perform recovery is compromised, the new secret can also leak. Nor does recovery automatically reverse unauthorized transactions already executed; such incidents require investigation and business remediation workflows.

For passkeys, the same classification holds: identify remaining usable authenticators, evidence permitting attachment of a new authenticator, and the state of the lost device. Do not promise that losing a device always means losing a passkey, or that a passkey can always be retrieved from the application server. Sync and backup capabilities depend on the ecosystem the user configured.

## 11. Evaluating Effectiveness Through Observable Criteria

A design can be described by the following acceptance conditions:

| Condition | Observable Outcome Required |
| --- | --- |
| Outsider knows only account identifier | Cannot modify security details or invalidate valid authenticators |
| Evidence insufficient or expired | No permission granted to configure new authenticators |
| Valid token but wrong account or purpose | Operation is rejected |
| Two concurrent requests using the same single-use permission | Two independent security changes are not accepted |
| User holds only a limited recovery session | Cannot use sensitive business APIs |
| Recovery due to suspected takeover | Old access rights and unauthorized changes are addressed before concluding control is restored |
| Support agent handles an exception | Corresponding policy decision, permission scope, and approval trail exist |
| Code delivery or session revocation dependency fails | Do not declare completion when security conditions are unmet; do not silently lower verification standards |

These criteria are behavioral specifications for the lesson; testing and implementation details belong to subsequent development phases.

Operationally, one can track legitimate user completion rates, recovery time by risk level, support escalation rates, abused request counts, and recovery-related takeover incidents. Denominators and incident confirmation methods must be stated clearly: seeing no reports does not prove there are no attacks.

Do not optimize completion rate or processing speed in isolation. An easily exploited flow can also complete very quickly. Conversely, prolonged processing times may reflect unfeasible evidence collection rather than higher security.

## 12. Principles to Uphold When Designing

Recovery grants the ability to change an account's trust anchors, so it must be governed as a high-impact authorization decision. The design must answer who may recover, based on what evidence, what may be changed, how long permissions last, and which old permissions must terminate.

A solid flow connects four parts: risk-appropriate evidence policy, narrowly scoped temporary capability, handling existing access rights, and mechanisms to detect unauthorized changes. When one part is left empty, a successful password reset is not enough to prove the account holder has safely regained control.
