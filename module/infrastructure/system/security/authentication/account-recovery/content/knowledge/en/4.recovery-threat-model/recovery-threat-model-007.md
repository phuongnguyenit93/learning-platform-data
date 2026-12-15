# Social engineering attacker: Manipulating humans in account recovery

In the **Recovery Threat Model** chapter of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, a **social engineering attacker** is an adversary who seeks to get other people to perform or approve a recovery action beyond their actual authority. The influenced target may be the account owner, support staff, an organization administrator, or someone authorized to approve exceptions.

The recovery flow must help users return to their accounts when they lose a password, MFA, passkey, or authentication device. That very situation—lacking verification methods and needing assistance—creates an opportunity for an adversary to craft a plausible story, push for rapid handling, or exploit human intervention privileges. A system using strong authentication can still be taken over if support staff can remove that factor based purely on claims.

This lesson focuses on the capability model, trust handoff points, and how to design workflows so persuasion does not automatically turn into recovery authority.

## 1. Learning objectives

After this lesson, you will be able to:

- Describe what the adversary already knows, whom or which channel they control, and which security properties they aim to alter.
- Distinguish information that helps locate an account from evidence that authorizes account recovery.
- Identify points where claims, staff identity, or business pressure get converted into technical authority.
- Design support roles, backup evidence, single-use grants, and appropriate session controls.
- State the limits of notifications, waiting periods, and multi-person approvals when channels or approvers are jointly influenced.

## 2. The adversary model must state what is present and what is missing

Social engineering describes a method of influencing human decisions. It may combine with a leaked password, compromised mailbox, or stolen session, yet one must not assume every adversary holds all those capabilities.

A baseline model for this lesson:

```text
Target account:
  Has MFA or passkey protecting login access.
  Has a self-service recovery process and a support team.

Adversary has:
  Identifying information or public info about the victim.
  Ability to open support requests and contact via public channels.
  Ability to make claims about losing a device or factor.

Adversary does not yet have:
  Victim's valid authenticator or recovery codes.
  Control over registered recovery channels.
  System admin or request-approval privileges.

Goal:
  Cause a person or workflow to grant the missing recovery authority.
  Add credentials, change channels, or create sessions controlled by the adversary.
```

Under this model, an urgent request and accurate personal profile still do not suffice to prove recovery authority. If the adversary is found to also possess the victim's password or email, assumptions must be updated and controls relying on those secrets or channels re-evaluated.

### Assets and privileges to protect

Assets extend beyond data inside the account. Protect authority to enroll and remove authenticators, authority to change recovery email or phone number, recovery codes, recovery tokens, sessions, and refresh tokens. Support staff privileges, approval history, and the legitimate owner's continued access are also in scope.

An adversary who only manages to change a recovery email today can still set up a takeover tomorrow. A request that revokes all of the owner's factors can cause harm even before the adversary obtains a session.

## 3. Who can become a manipulation point?

| Person or role influenced | Action adversary wants them to take | Boundary to maintain |
|---|---|---|
| Account owner | Hand over codes, open fake links, approve requests, or add someone else's factor | Clearly understand operation purpose and destination; use official channels |
| Support staff | Skip verification steps, change channels, or remove MFA | Collecting information does not equal self-granting recovery authority |
| Organization administrator | Reset factors for members or vouch for identity | Check admin privileges, tenant, and independent internal processes |
| Exception approver | Accept under-evidenced cases due to pressure | Exceptions must have recorded criteria and bounded permission scope |
| Manager or colleague | Confirm someone is the account owner | Confirmation must carry policy-defined source, authority, and weight |

Humans should not be treated merely as an external flaw outside the system. If a dashboard lets staff disable MFA without evidence, that human decision is an authorization path built by the product itself. The threat model must cover both the support UI and the APIs behind it.

## 4. Distinguishing information, signals, and evidence

### Information that helps locate an account

Name, email, title, date of birth, customer ID, or description of a transaction can help identify the case to handle. Their verification value depends on origin and likelihood of being known by others. Info available online, on shared invoices, or in data breaches should not be treated as an independent secret.

Knowing many accurate facts can make a story more believable to a listener. It does not by itself prove the storyteller is authorized to change authentication factors.

### Signals supporting risk assessment

Familiar devices, network addresses, request history, and contact methods can aid assessment. They can mislead when a user switches machines, travels, or when the adversary uses the stolen device itself.

Risk signals help choose handling steps; they do not replace missing evidence. A familiar IP also does not suffice to allow adding a new passkey.

### Evidence accepted by policy

A backup authenticator, valid recovery code, or outcome of a verification process designed for the specific account type can be accepted within defined bounds. What that evidence proves and which operations it authorizes must be stated explicitly.

| Observed data or action | What conclusion can it support? | What does it not prove on its own? |
|---|---|---|
| Reciting exact email and account name | Target profile has been identified | Authority to recover that profile |
| Receiving a code at a newly provided email | Control of the new email at check time | Authority to replace the account's old email |
| Calling from a familiar caller ID | A call with corresponding display info | Caller is definitely the owner; caller ID can be spoofed |
| Sending a photo of an ID document | An image needing process evaluation | Photo is genuine, sender is the person pictured, or holds account rights |
| Appearing on a video call | A person or visual feed interacting | Video is unspoofed or verification met policy |
| Using a valid recovery code | Possession of an accepted backup secret | Submitter is definitely the real-world owner |
| A staff member marked "verified" | A decision was recorded in the system | Decision has sufficient basis or proper authority |

Document photos, voices, and video can be stolen or forged; legitimate users may also be unable to supply them. If identity verification is used, it requires a workflow with acceptance criteria, discrepancy handling, data protection, and an appeal path. The entire workflow cannot be replaced by asking "send a photo of an ID."

## 5. Takeover chain through a support decision

```mermaid
flowchart TD
    A[Info about target account] --> B[Open lost-factor request]
    B --> C[Apply pressure or impersonate authority]
    C --> D{Evidence meets policy?}
    D -->|Yes| E[Issue narrow grant for verified case]
    D -->|Not yet| F[Add evidence or deny change]
    C -. Bypass checks .-> G[Grant authority from claims]
    G --> H[Change channel or add adversary's authenticator]
    H --> I[Take over and persist access]
```

The dangerous branch appears when communication content is elevated into technical authority without matching evidence. Common manifestations include:

- **Urgency:** citing halted work to demand handling first and completing verification later.
- **Impersonating authority:** claiming to be an executive, administrator, or partner to demand exceptions.
- **Creating familiarity:** using internal facts or correspondence history to lower the handler's guard.
- **Handler shopping:** opening multiple requests to find someone accepting lower thresholds, or splitting a story across channels.
- **Exploiting helpfulness:** turning refusal of an unauthorized action into making staff feel they are obstructing a customer.

These patterns are indicators warranting review, not proof of guilt. Real users can also panic or have urgent needs. Sustainable defense relies on clear workflows and permissions rather than asking staff to guess who is lying.

### Attacks can unfold across multiple contacts

A first request only changes email, the next resets the password, and the final replaces MFA. If each staff member only sees the current step, they may miss that the entire sequence is shifting control toward the same side.

The system should link related security changes and cases by account, tenant, and time. Such linking must carry access controls to avoid turning the support UI into a place where staff arbitrarily browse personal data.

## 6. Design flaws that make persuasion effective

### 6.1. Confusing finding the right profile with verifying the right person

A script asking name, email, and date of birth may locate the right account yet fails to exclude an adversary who gathered those facts. If the script ends with permission to delete MFA, the system assigned too much weight to identifying info.

### 6.2. Allowing self-chosen channels to verify channel-change authority

A requester claims they lost their old email, supplies a new email, and receives a code there. The code proves they control the new address. It does not prove authority to move the account to that address. Authority to change channels must be established first via suitable evidence; verifying the new channel is a separate check.

### 6.3. Asking users to hand secrets to support staff

Asking users to read passwords, OTPs, recovery codes, or send raw recovery links builds habits exploitable by impersonators. A sound design lets users submit evidence on an official UI bound to a specific case and purpose; staff only see the needed outcome.

Even entering a code into the real UI can be abused if the UI does not clearly explain what the code will authorize. Display the account, intended change, and recovery context so users spot requests they did not initiate.

### 6.4. Approvals unbound to the changed content

An approver confirms an MFA replacement case, yet afterwards the handler alters the target email or target account while the decision stays valid. The granted authority has now been applied to different content.

Approvals must bind to the case version and reviewed change scope. Modifying data that affects the decision must invalidate the corresponding approval and require re-evaluation.

### 6.5. Staff holding broader privileges than their duties require

If every staff member can collect evidence, self-approve, and apply changes to any account, one manipulated decision can lead straight to takeover. For high-impact accounts, consider separation of duties and independent approval. Roles must be enforced by the API, not merely by hiding buttons in the UI.

### 6.6. Using waiting periods as proof of identity

Waiting for a period can create opportunities to detect and object to changes. Expiration of a timer does not make initial claims true. Under-evidenced cases should not auto-approve merely because nobody responded to a notification.

## 7. Designing a support workflow with clear boundaries

### Step 1: Intake and triage the request

Determine whether the user lost a password, one authenticator, all devices, or also access to backup channels. Separate creating a case from deciding to permit changes. An unverified request must not automatically invalidate credentials or lock accounts indefinitely.

Responses should limit account enumeration. Rate limits must weigh source, account, and related behavior while avoiding letting adversaries use request floods to block the owner's recovery path.

### Step 2: Determine policy by operation and account

Resetting a password, replacing MFA, adding a passkey, and changing recovery email carry different impacts. Do not bundle them into an unbounded "reset account" privilege. Admin, enterprise, and personal accounts may require different conditions.

If an account belongs to an organization using a central identity provider, identify which party holds recovery authority. An application's support team must not create a bypass around organizational policy merely because they can locate the user profile.

### Step 3: Collect evidence through controlled channels

Prioritize registered and appropriately protected backup mechanisms. Users need a way to verify they are interacting with the real service by opening the official app or known official address themselves. An email, callback number, or link supplied by the requester does not by itself create an independent verification source.

If org admin confirmation is needed, the system must identify that admin from managed and authenticated roles within the corresponding tenant. Do not rely solely on a name or address supplied by the requester.

### Step 4: Grounded evaluation and approval

The server records which evidence type was verified, timestamp, verification source, policy version, and outcome. Staff must not manually mark a factor verified when the system never checked it.

For high-risk exceptions, an approver distinct from the case collector may be required. Two approvers reading the same unverified claim do not create two independent pieces of evidence. Separation only holds value when backed by real authority, criteria, and actual checks.

### Step 5: Narrow grants and controlled application

A valid decision should create a grant for the exact operation, account, tenant, and case. The grant needs an expiration, usage limit, and revocation conditions. Do not issue a token capable of changing all security settings when only replacing one authenticator was approved.

Random tokens must be protected from leakage, checked for expiration, and single-use per policy. Permission verification, grant consumption, and data mutation must be coordinated atomically or via mechanisms with equivalent guarantees; two concurrent requests must never yield two outcomes from a single-use grant.

### Step 6: Post-change access controls

After recovery, explicitly decide which sessions are revoked, which refresh tokens are invalidated, and which authenticators remain accepted. If compromise is suspected, also inspect new passkeys, API keys, or recovery channels added during the relevant timeframe.

Changing a password does not automatically guarantee all access tokens stop working immediately. Resource services must actually enforce revocation or lifetime limits per the active architecture. Post-recovery sessions must also reflect satisfied conditions and remaining restrictions.

### Step 7: Notifications and objection handling

Send notifications of sensitive changes to appropriate previously existing channels rather than solely to a newly added channel. Content should tell the account owner what changed and direct them to enter via official channels to respond.

A "not me" reporting link must not become a tool allowing anyone holding the link to permanently lock the account. Defensive actions and recovery cancellation require proportionate scope, verification, and resolution paths. Notifications aid detection yet do not prove the recipient read them or that the channel wasn't compromised.

## 8. Permission model for the support system

Instead of a single "remove MFA" button, cases can be modeled with states carrying clear transition rules:

```text
OPEN
  -> EVIDENCE_PENDING
  -> REVIEW_PENDING
  -> APPROVED_FOR_OPERATION
  -> APPLIED

Other terminal states:
  DENIED, CANCELLED, EXPIRED

Requirements:
  Creating a case grants no credential-change authority.
  Changing evidence or target may invalidate approval.
  APPROVED does not skip checks at application time.
  APPLIED cannot be re-applied with the same single-use grant.
```

Pseudocode illustrating key boundaries:

```text
authorize_recovery_change(case, actor, requested_change):
    require actor is authenticated with required security level
    require actor may handle this operation in case.tenant
    require case is active and not expired
    require requested_change.subject == case.subject
    require requested_change.operation == case.approved_operation
    require requested_change matches case.approved_change_version
    require evidence was validated by trusted server logic
    require approval satisfies policy and separation rules
    require security state has not invalidated the approval

    return narrow_recovery_grant_bound_to_case()

apply_recovery_change(grant, requested_change):
    atomically:
        recheck grant validity, scope, expiry and unused state
        recheck relevant account state and approved change version
        apply only the authorized change
        consume grant and record the auditable result
```

This is a conceptual model. A client-sent `approved = true` flag, support note text, or a concluded phone call must never replace server-side checks. Out-of-transaction tasks, such as notification dispatch and revocation propagation, require appropriate error handling and retries.

Support staff can also be victims or have compromised accounts. Support consoles need proper authentication, scoped privileges, action logging, and re-verification for sensitive operations. Authenticating staff only proves the operator logged in; it does not prove the customer passed the recovery workflow.

## 9. Practical scenario: Recovery for a store administrator

Mai manages a store using a phone passkey and one backup method. Someone else knows Mai's name, work email, and public store details. They open a request claiming they lost their phone, no longer have the old email, and urgently need in to process orders.

### Easily exploited workflow

| Step | Handling | Consequence |
|---|---|---|
| Locate account | Ask name and store details | Only identifies the profile |
| Evaluate claim | See accurate details and urgency | Confuse plausibility with ownership |
| Change channel | Send code to new email provided by requester | Verify the adversary's channel |
| Recover | Delete old passkey, allow enrolling new passkey | Create a login path held by the adversary |
| Conclude | Send notification solely to new email | Account owner receives no alert on old channels |

The fact that the new passkey satisfies cryptographic verification does not fix the earlier mistake: the system gave the wrong person permission to enroll it. Strong login mechanisms still depend on the quality of enrollment and recovery steps.

### Workflow preserving boundaries

1. Staff open an authenticator-replacement case, explain backup options, and change no channels yet.
2. Requester is guided to open the official UI themselves to submit accepted evidence; staff never ask to read secret codes on the call.
3. With only public info and a new email, the request fails eligibility. Order-processing urgency does not lower verification requirements.
4. If Mai truly lost her device, the backup method or pre-defined process for that account type is used. Without a fitting method, route to a criteria-based exception path instead of inventing an ad-hoc exception.
5. Upon approval, the grant allows only replacing the authenticator per the case. Changing email must satisfy separate policy and cannot be tacked on after approval.
6. The system handles old credentials, sessions, notifications, and objection capability per policy, recording actual outcomes.

This approach still provides help to someone facing an incident. It places decisions on pre-defined evidence and permissions so staff do not have to resolve conflicts between empathy and account protection on their own.

## 10. Detecting abuse and investigating

Useful signals can include multiple cases for the same account, repeated requests to skip verification steps, channel changes right before factor changes, cycling across multiple agents, or a staff member with an unusual exception count. Both cross-account behavior and intra-account changes must be evaluated.

Never use voice, demeanor, language, or user urgency alone as grounds to conclude fraud. Accessibility, users with disabilities, and simultaneous loss of multiple devices must be factored in.

### What questions must audits answer?

- Who or which context initiated, handled, and approved the request?
- Which account, tenant, and operation are being processed?
- Which evidence types were verified, with what outcomes and policy version?
- Does approved content match applied content?
- Which credentials, channels, and sessions were actually changed or revoked?
- Who decided on an exception and what grounds were used?

Never write passwords, tokens, OTPs, or recovery codes into logs and support notes. Collect only necessary identity data; define viewing permissions, retention periods, and sensitive-document handling. Audit data must be protected from unauthorized modification while remaining sufficient to investigate an erroneous decision.

### When a suspicious recovery is detected

Prioritize assessing impact scope, halting related unused recovery grants, and handling suspicious access methods per policy. Do not assume changing the password back removes passkeys or API keys added by the adversary.

Re-verify the account owner through an appropriate path, avoiding sole reliance on newly disputed channels. If a support account is suspected of compromise, address both operator permissions and all cases that account touched. Account restriction steps must consider impact on the legitimate owner and preserve a usable recovery path.

## 11. Residual risks and control limits

**Compromised backup evidence:** If an adversary holds the exact recovery code accepted by policy, single-use limits do not stop them from using it ahead of the account owner. Code lifecycles must be protected and extra conditions weighed when impact is high.

**Channels not truly independent:** Passwords, emails, and backup codes may reside on one device. Asking twice on two screens does not create two independent sources. Calling back a newly changed phone number also fails to verify prior change authorization.

**Users tricked into performing real actions:** Official UIs and strong authentication do not prevent every case of users being social-engineered into self-approving changes. Purpose, scope, and consequences of operations must be stated clearly, while limiting authority transferability to others.

**Multiple approvers persuaded together:** Separation of duties reduces certain risks yet does not ensure safety if everyone trusts the same claim, or if their accounts are jointly compromised.

**Waiting periods and missed alerts:** Someone who lost their device may miss notifications; old mailboxes may be compromised. Non-response is not confirmation of consent.

**Total loss of evidence:** Cases exist where the system no longer has sufficient grounds to distinguish the owner from an adversary. Fallback workflows and limit disclosures must be prepared for users. Allowing arbitrary exceptions merely shifts that risk onto uncontrolled decisions.

## 12. Scenarios for testing the design

| Scenario | Expected outcome |
|---|---|
| Requester knows all public info but lacks accepted evidence | Can open a case; no factor-change authority granted solely from those facts |
| Requester receives code at new email | Only confirms control of the new email; insufficient authority to transfer account |
| Staff logged in yet lacks authority for target tenant | API rejects out-of-scope operation |
| Target or operation type altered after approval | Prior approval is no longer usable for the new change |
| Two concurrent requests submitted with one single-use grant | Only one application succeeds; does not create two access paths |
| Case cancelled, expired, or security state changed | Unused grant is rejected per corresponding conditions |
| Unverified request demands revoking all credentials | Does not cause account lockout from a single claim |
| System revoked sessions yet suspicious new passkey exists | Passkey is still evaluated and handled; session revocation alone is not treated as sufficient |

These are outcomes to verify during design and implementation, not claims that a system already satisfies them. Beyond happy paths, failures, disputes, and latency across change-executing components must be analyzed.

## 13. Applied exercise

**Scenario:** A service uses MFA. Support staff are permitted to disable MFA if the requester correctly answers three profile questions and receives a code at a new email. Enterprise accounts can be handled immediately if the requester claims to be a manager citing urgent operational needs. The system only sends notifications to email after the change.

**Analysis requirements:**

1. Describe an adversary model lacking password, MFA, or old email access that can still exploit this workflow.
2. Identify which steps merely locate the account and which steps are mistakenly granted recovery authority.
3. Design authorization conditions for MFA replacement, email changes, and support staff boundaries.
4. State how to handle the situation if the support account itself was compromised.
5. Explain why adding another approver or waiting longer does not automatically solve weak evidence sources.

**Hint:** Three questions may rely on leaked data; a new email is an adversary-chosen channel; a self-claimed title confers no authority. Separate operations, verify via workflows fit for the target account, and bind approvals to specific changes. Post-change handling must cover login factors, sessions, notifications to proper channels, and owner objection capability.

## 14. Key takeaways

A social engineering attacker seeks ways to convert trust or pressure in communication into recovery authority. A plausible story, a logged-in support agent, or a new email receiving a code all carry limited weight; none by itself grants authority to replace the entire authentication mechanism.

Secure design explicitly defines which evidence is accepted for each operation, who is authorized to evaluate it, what content is approved, and how the system enforces those limits. When support workflows form part of the authentication boundary, legitimate users have a path to regain access without persuading one individual becoming an account takeover path.
