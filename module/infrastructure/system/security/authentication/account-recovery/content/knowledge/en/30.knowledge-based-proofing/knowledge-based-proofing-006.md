# Knowledge proofing fallback

Knowledge proofing fallback is placing knowledge verification into a fallback branch when the user cannot complete the initial verification or recovery option. A common example is asking personal questions after losing an MFA phone, not receiving an email code, or being unable to use a passkey.

The fallback branch directly affects the security of the entire account. If an attacker can bypass a passkey by answering easily discoverable personal information, account protection is bounded by that branch. Therefore, fallback design must identify what evidence is truly sufficient to proceed, rather than finding an easier-to-complete set of questions.

This lesson analyzes the role and limits of knowledge checks, how to handle legacy systems that currently have this branch, and how to design recovery-route switching flows. State names, data models, and pseudocode below are platform design examples, not a specific protocol or claim of meeting a particular assurance level.

## 1. Distinguishing information types in a fallback flow

Not everything a user enters from memory has the same security value.

| Information or evidence type | Examples | What can be inferred |
| --- | --- | --- |
| Personal attributes | Date of birth, former address, school name | Requester knows some information; does not prove account ownership |
| Account history info | Month opened, recent order, frequent contacts | Has knowledge of the account; knowledge source could be leaked email or stolen data |
| Registered secret answers | Pet's name, place where relatives met | Ability to know stored answer; carries guessing, sharing, or discovery risk |
| Pre-issued recovery code | A random code dedicated to recovery | Holds a system-issued secret for a defined purpose, if code remains valid |
| Proof of control of bound authenticator | Authenticating with a still-usable factor | Capable of operating that authenticator during the check, per mechanism properties |
| Identity verification evidence | Identity check per proper process and matching an established record | Has evidence of identity and verified binding; still requires recovery authority decision |

A random recovery code does not become personal knowledge merely because the user types or memorizes it. Its issuance source, unpredictability, storage, usage scope, and validity differ from biographical information. However, codes can still be stolen or phished; do not assume every recovery code is phishing-resistant.

**Finding the right record** must also be distinguished from **proving rights to the record**. Asking for a customer ID to locate an account can be a lookup step. Treating knowledge of that ID as permission to change MFA is an authentication decision requiring different evidence.

## 2. Why a knowledge fallback branch easily becomes a takeover path

### 2.1. Attackers can proactively pick the weak branch

A flow may begin with a passkey or MFA yet display a "I no longer have this method" button. If that button leads to a few personal questions and then lets all factors be reset, the attacker never needs to bypass the primary method.

Showing questions only after multiple failures does not solve the issue either. An attacker can intentionally trigger failures to unlock the branch. Failing against a strong method is not evidence that the requester is the account holder.

### 2.2. Answers can come from a single exposed source

Knowing an address, date of birth, and a transaction is not necessarily three independent pieces of evidence. All three can appear in the same mailbox, leaked record, or compromised device.

Correct answers should not be summed like independent authentication factors. Ten facts taken from one compromised source can still reflect only access to that source.

### 2.3. Hard for legitimate users does not mean hard for attackers

Users may forget how they spelled an answer years ago, which address they used, or transaction dates. An attacker holding a pre-collected dossier can answer more accurately.

Increasing question difficulty can raise false rejections of legitimate users without creating trustworthy proof of ownership. Accepting near-matches to reduce friction can also widen the accepted answer set.

### 2.4. Support agents can inadvertently weaken the same gate

A system might remove questions from the website yet still let agents reset MFA after a caller reads a date of birth and a few orders. The weak branch simply moved to phone or chat.

A confident voice, urgent story, knowing company contacts, or narrative detail does not replace proof of ownership. Fallback rules must cover apps, support, and admin tools alike.

## 3. Setting proper limits on KBA and KBV

KBA typically refers to knowledge-based authentication mechanisms, such as pre-registered security questions. KBV typically refers to checking personal information to verify identity. The two terms may appear differently across product documentation, so inspect how outcomes are used.

Within the scope of NIST SP 800-63A-4 guidance, KBV or KBA must not be used to perform identity verification. Do not rely on older versions of guidance or marketing claims of "identity verification via questions" as the basis for a design under this current framework. [NIST SP 800-63A-4 — Identity Verification](https://pages.nist.gov/800-63-4/sp800-63a.html).

OWASP also notes security questions should not be the sole mechanism for password resets because answers are often easy to guess or gather. That provides no basis for letting security questions remove MFA or replace passkeys. [OWASP Forgot Password Cheat Sheet — Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#security-questions).

In the lesson's illustrative design, self-asserted data can help locate a record or route to the right support group when necessary. It must not create recovery authority, compensate for missing mandatory evidence, or be relabeled "manual review" to skirt the limit above.

There is no need to collect extra personal answers just to make a workflow feel multi-step. If a field has no clear purpose and does not help process the request properly, remove it from the experience and retention plan.

## 4. Choosing fallback options from actually usable evidence

Fallback means switching to another eligible combination of evidence. It is not a rule that automatically lowers requirements each time the user reports being unable to complete a step.

NIST SP 800-63B-4 describes recovery method categories including pre-stored codes, recovery-issued codes, recovery contacts, and repeating portions of identity proofing. Requirements and accepted combinations depend on assurance level and account context. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

The table below lists candidates to evaluate in a product policy; it does not claim each row alone suffices to recover every account.

| Situation | Options to consider | What must be verified |
| --- | --- | --- |
| Another bound authenticator remains | Authenticate with usable factor and run proper replacement flow | Validity, assurance level, compromise signs, and action requirements |
| Pre-issued recovery code available | Present code over protected channel | Account binding, validity, guess resistance, single-use, and required evidence combination |
| Established recovery address remains | Issue code or link per policy | Whether channel is compromised, recently changed, shares a failure point, or no longer belongs to user |
| Established recovery contact exists | Execute workflow for recovery contact | Pre-incident setup, delegation scope, and confirmation per policy |
| Reliable established identity record exists | Repeat appropriate proofing and verify binding to account | Evidence quality, consistency with old record, and mandatory checks |
| No eligible options remain yet | Support per defined workflow or hold in insufficient-evidence state | Do not grant authority merely because all questions were asked or wait was long |

Another usable passkey can help users authenticate before replacing factors. An old session cookie or "recognized device" label must not be treated as equivalent to a fresh authentication meeting requirements.

A new email or phone number supplied by someone currently requesting recovery is not yet an established recovery channel. If a new address is permitted for status communication, clearly separate the communication role from receiving recovery authority.

If an account has only a self-asserted display name, an ID document with a matching name does not create an ownership link. Suddenly asking users to submit ID documents with no baseline to compare against is also not a safe fallback by default.

## 5. Designing server-side route selection

The frontend can let users report which methods they still have, but the server decides which routes are permitted and what evidence suffices. Client parameters like `fallback=true`, `lostMfa=true`, or `knowledgePassed=true` carry no approval authority.

An illustrative structure:

```text
RecoveryRequest
  requestId
  accountId
  attemptVersion
  requestedAction
  createdAt
  expiresAt
  state

RecoveryPlan
  planId
  requestId
  policyVersion
  eligibleRoutes
  requiredEvidenceCombinations
  evidenceFreshnessRules
  riskRestrictions
  planVersion

EvidenceReceipt
  receiptId
  requestId
  attemptVersion
  evidenceType
  sourceReference
  verifiedAt
  expiresAt
  verificationState
```

The plan must identify the requested action. Setting a new password while another strong factor remains can differ from removing all MFA, changing recovery email, or registering a new passkey after losing all devices.

Evidence receipts are created by the backend from trusted verification results, never accepted as-is from the frontend. A record that the requester supplied a personal attribute must not be labeled the same as a receipt proving authenticator control.

When switching routes, the server must re-check account state, validity of existing evidence, and plan version. Do not automatically accumulate all past results across different purposes, expirations, or canceled attempts.

### 5.1. Distinguishing reasons for non-completion

| Reason | Sound architectural handling | Invalid inference |
| --- | --- | --- |
| User has no device left | Find another policy-permitted route | No device left means personal questions become sufficient |
| Code delivery channel failed | Hold pending, retry with limits, or use another eligible route | Service error means skipping ownership checks |
| Evidence failed | Handle by reason, risk, and retry rights | After many tries, lower the requirements |
| Needs accessibility support | Route to appropriate method or support staff | Support need permits waiving all mandatory evidence |
| Compromise signals present | Apply restrictions and proper incident handling | Caller reciting accurate history makes compromise signals unimportant |

Do not collapse technical errors, missing user factors, and failed verifications into one error code and route all of them to the same weak fallback.

## 6. Maintaining the evidence gate across route switches

The illustrative diagram has no edge from "answered questions right" to "recovered":

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PLAN_READY: Server determines eligible routes
    PLAN_READY --> COLLECTING: Start permitted option
    COLLECTING --> COLLECTING: Switch route within policy
    COLLECTING --> NEEDS_REVIEW: Review workflow required
    COLLECTING --> EVIDENCE_SUFFICIENT: Evidence combination satisfied
    NEEDS_REVIEW --> EVIDENCE_SUFFICIENT: Sufficient evidence per authority
    NEEDS_REVIEW --> INSUFFICIENT_EVIDENCE: Rights not proved
    EVIDENCE_SUFFICIENT --> GRANT_ISSUED: Current decision permits
    GRANT_ISSUED --> COMPLETED: Grant consumed for intended purpose
    REQUESTED --> EXPIRED: Expired
    COLLECTING --> EXPIRED: Expired
    COLLECTING --> CANCELED: Request canceled
```

Wait periods, CAPTCHAs, acknowledging instructions, or number of support contacts can serve operations and anti-abuse. They do not themselves supply missing proof of ownership.

The following pseudocode illustrates keeping that boundary:

```text
requestRouteChange(requestId, candidateRoute, continuationSession):
    transaction:
        request = lock current recovery request
        require continuationSession is authorized for this request
        require request is active and not expired
        plan = load current server policy and account restrictions
        require candidateRoute is eligible under plan
        update active route and plan version
        preserve request-level abuse history
        return only the next permitted step

considerRecovery(requestId):
    transaction:
        request = lock current recovery request
        require request is active and not expired
        plan = load current authoritative recovery plan
        evidence = load verified receipts for this request and attempt
        evidence = exclude stale, revoked and inapplicable receipts

        if required evidence combination is not satisfied:
            keep request pending or route to permitted review
            do not issue a recovery grant
            return

        require current risk restrictions allow the requested action
        issue one scoped recovery grant for this decision version
        mark its issuance idempotently
```

External verification calls should execute outside long transactions. When persisting results or issuing grants, the backend re-checks request version and current conditions to avoid applying late results to a plan that already changed.

Do not move knowledge answers into the eligible evidence set merely by renaming fields to `identityScore`, `supportVerified`, or `confidence`. Evidence meaning and provenance must be preserved throughout the decision engine.

### 6.1. Do not use risk scores to mask missing evidence

A familiar device, recent location, or absence of fraud indicators can inform handling under policy. They do not themselves prove who is requesting the operation. "No bad signal found" differs from "proof of ownership obtained".

In this design, right answers do not reduce mandatory evidence. High-risk signals can trigger restrictions or extra processing; low-risk signals do not open an unscheduled knowledge-only path.

## 7. Handling the manual support branch

A support branch needs allowed inputs, required evidence, approval authority, and explicit denial criteria. Staff must not invent ad-hoc questions and mark the caller as the account holder just because the story aligns.

Distinguish duties during support:

| Duty | Data that may be needed | Authority that does not arise automatically |
| --- | --- | --- |
| Locate right request | Request ID or lookup identifier | Right to change authentication factors |
| Guide use of remaining factors | Device status, accessibility | Right to bypass those factors |
| Collect evidence per procedure | Permitted sources and checks | Right to substitute self-asserted data for mandatory evidence |
| Review exceptions | Record, reason, check outcomes, and authority | Right to strip all controls merely because it is an exception |
| Update progress | Status permitted for disclosure | Right to reveal channels, identity, or sensitive content to unauthorized parties |

A second support reviewer can reduce insider abuse or approval mistakes, yet two people reading the same set of leaked information create no extra proof of ownership. Dual control governs authority; evidence quality must still be ensured independently.

For organizational accounts, there may be workflows where authorized administrators confirm or recover members. Verify tenant scope, role, administrator authentication strength, and delegated authority. A colleague claiming to know the user is not an authorized administrator.

When evidence is lacking, a valid outcome can be holding the request pending or unable to approve, paired with clear guidance on remaining options. Staff should not be pressured to close every ticket with a reset.

## 8. Anti-abuse across all branches

### 8.1. Do not reset history when switching options

Limits need evaluation at request and account levels while considering access source, session, and channel. If every branch has completely isolated counters, an attacker can cycle through email, SMS, support, and legacy branches to multiply total attempts.

Switching browsers or restarting a request should not erase prior abuse signals. However, do not lock the victim's login simply because a stranger keeps calling recovery. Restrictions must target the right operations and provide a path for legitimate users.

### 8.2. Do not turn the UI into a profile-mining tool

Avoid showing all personal questions, lists of former addresses, or account transactions before the requester is authorized to know them. A multiple-choice question with real options can leak data even when the user answers wrong.

The UI should not indicate which questions were right, how many points short the score is, or give character-by-character hints in a legacy branch. Feedback must suffice for legitimate users to understand next steps without becoming an information-probing tool.

Request intake responses should avoid disclosing whether an account exists. Details about registered methods may only be revealed within permitted contexts at an appropriate level of detail.

### 8.3. Account for common failure points across channels

Email and SMS codes are not automatically independent if both appear on the same lost phone or depend on the same compromised account. Old passwords and transaction history can likewise both come from one password manager or mailbox.

Fallback plans must account for control sources and compromise assumptions—not merely count screens, questions, or entered codes.

### 8.4. Service errors do not open bypass mode

When code delivery, proofing providers, or support systems experience disruption, hold the request unapproved. Switching to another policy-permitted and eligible branch is allowed; do not automatically flip security questions on as a service-continuity switch.

Progress updates, estimated wait times, and bounded retries help users understand status. Waiting needs operational limits and clear ownership, yet waiting time never satisfies the evidence gate by itself.

## 9. After fallback: granting proper authority and controlling sessions

Sufficient recovery evidence does not necessarily mean immediately issuing a full login session. A recovery grant can be issued solely for the approved action, such as registering replacement factors per plan.

Grants must bind to the specific account, request, attempt, decision, and purpose, with expiration and single-use enforcement. A password-reset grant must not automatically permit changing recovery email or disabling all MFA.

Grant consumption and factor updates require concurrency control so two requests cannot reuse the same authority. When the account experiences security changes or the request is canceled, re-check validity against version and policy before applying.

After the permitted action, the system handles related sessions, refresh tokens, recovery tokens, and authenticators per security policy. If compromise indicators exist, handle compromised factors or channels and prevent old tokens from restoring attacker access.

Security notifications should be sent via established channels appropriate to incident state. Notifications aid detecting and responding to unauthorized recovery; they do not replace evidence required before granting authority.

A new address used to track a ticket must not automatically become the channel receiving all subsequent authority. If changing the recovery address falls within permitted actions, that change must pass through dedicated defined controls.

## 10. Migrating legacy systems off knowledge-only fallback

Systems with security questions often still have multiple paths outside the main UI: legacy APIs, support scripts, call-center workflows, or admin tools. Migration planning must inventory every path able to grant authority from answers.

An illustrative rollout sequence:

1. Identify exact actions currently allowed solely by private knowledge.
2. Stop creating new knowledge-only configurations and define replacement policies per account group.
3. Encourage users still able to authenticate validly to configure suitable backup methods before losing access.
4. Update backend, agent tools, and still-supported client versions to enforce the new policy together.
5. Provide support workflows for users who already lost access instead of forcing them to register new factors before proving ownership.
6. Remove old question-and-answer data per a defined lifecycle plan; keep minimal traces needed operationally for an appropriate period.

Never allow users without evidence to add a new email or generate recovery codes and then use those newly added items to complete a pending request. That is a self-bootstrapping loop creating evidence out of unproved authority.

Hashing old answers can help reduce some storage risks, but does not fix guessable or gatherable answers. Switching from plaintext comparison to hash comparison does not make that branch strong enough for recovery.

If migration tracking is needed, use permitted, minimized operational data. Do not put more users through personal questions just to gather metrics for a branch being retired.

## 11. Monitoring fallback quality without optimizing the wrong goal

A high completion rate can come from lowering evidence requirements. Therefore, examine both legitimate user accessibility and erroneous approval risk.

| Metric | What it helps observe | Interpretation to avoid |
| --- | --- | --- |
| Share of users with configured backup methods | Pre-incident readiness | Configured means still usable and secure |
| Route-switch rate by reason | Friction points or technical errors | Every route switch is fraud |
| Wait time by state | Backlog and handling ownership | Waiting long enough means evidence is sufficient |
| Share of requests lacking sufficient evidence | Missing options and practical friction | Gates must be lowered until this reaches zero |
| Post-recovery complaints or incidents | End-to-end decision impact | No complaints means no takeovers |
| Frequency of staff exception requests | Operational pressure or unclear guidance | Exceptions requested by many users become valid automatically |

Segment by user groups and accessibility when there is a valid purpose, while governing analytics data. Logs must not contain raw secret answers, recovery codes, tokens, or sensitive profile contents.

Record policy version, selected route, actual evidence types, and decision reason. This distinguishes requests approved via valid backup factors from requests waved through by an ungrounded support confirmation.

## 12. Three case-handling examples

### Case A: lost phone but backup method remains

A user loses the phone holding an MFA app while still having a pre-issued recovery code. The backend determines the required evidence combination for the action and allows the code branch only if account policy permits. If additional evidence is needed, entering the right code does not skip the rest.

Once eligible, the system grants scoped authority to replace the factor per plan, handles the single-use grant, and manages sessions. There is no need to ask for a pet's name or address history to make the flow appear more thorough.

### Case B: only knows personal information and transaction history

The requester accurately answers date of birth, address, and some orders, yet has no backup method left. That information can help support locate the right record within permitted bounds, but is insufficient to allow removing MFA on its own.

If the account has a reliable identity record and an eligible proofing branch, the system can guide through that branch. If required binding or evidence is absent, the request remains in an ineligible state. Staff must not turn a count of accurate facts into a recovery grant.

### Case C: primary option is disrupted

The code-delivery service encounters errors. The user selects "try another way". The backend distinguishes this as a channel failure, preserves request history, and presents only other routes currently eligible under the active plan.

If no route is available, the system reports status and supports handling per procedure, rather than automatically enabling easier-to-answer questions. When service recovers, late results must still bind to the exact request, attempt, and expiration; a canceled request must not reopen merely because a valid code or result arrives afterward.
