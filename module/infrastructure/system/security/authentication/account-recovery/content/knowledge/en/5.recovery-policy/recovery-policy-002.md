# Minimum Recovery Assurance: Establishing Minimum Assurance for Account Recovery

A sign-in system may require a passkey or MFA, yet an “I lost my device” flow might allow replacing every authentication factor using only a code sent via SMS. In that case, the recovery policy grants account control from weaker evidence than the product intends to accept.

**Minimum recovery assurance** is the baseline assurance a request must satisfy before the system permits a specific recovery outcome. It is the policy binding **verified evidence** to **granted privileges**, under conditions where users may lose passwords, MFA, passkeys, or authentication devices.

This lesson belongs to the **Recovery Policy** topic within secure account recovery. The objective is to build an enforceable policy: knowing which evidence suffices for which operation, when additional verification is required, and when to stop instead of automatically lowering requirements.

## 1. What Question Does Minimum Assurance Answer?

The central question is:

> Given what the system has actually verified, which parts of the account is the requester permitted to change?

The following concepts must be distinguished:

| Concept | Question It Answers | Example |
| --- | --- | --- |
| Account identification | Which account is requested for recovery? | Entering an email address or username |
| Evidence | What did the requester present? | A pre-registered backup code, passkey challenge, or code from a contact channel |
| Assurance level | What confidence do the evidence and process provide for this decision? | Was possession/use of a previously linked factor proven? |
| Risk signal | Is there anything making the request suspicious or requiring extra caution? | Recently changed contact channel, abnormal code-guessing behavior |
| Recovery privilege | What does the system allow after verification? | Setting a new password, replacing MFA, enrolling a passkey |
| Recovery outcome | Which changes and access rights actually took effect? | New MFA is active; old sessions were handled per policy |

Knowing an email address only selects the target account. Receiving a code only proves the ability to respond to a challenge on that channel at that moment. Neither fact alone determines that the requester is allowed to remove MFA or replace all authentication factors.

Assurance does not reside solely in token length. It also depends on how the evidence is bound to the account, how the channel could be hijacked, whether the check is fresh, and how broad the resulting privilege is.

## 2. Defining Minimums by Granted Outcome

Do not ask a single question: “Has this person passed recovery?” A recovery transaction often involves multiple decisions with different consequences.

| Expected Outcome | Impact to Consider | What Policy Must Clarify |
| --- | --- | --- |
| Initiate recovery request | Create transaction, send notifications or challenges | Rate-limit abuse; do not yet grant account modification privileges |
| Reset password | Replace a sign-in secret | Which factors remain mandatory afterward? Is a session created? |
| Replace or remove MFA | Remove a login protection layer | What evidence can substitute for the lost factor? |
| Enroll a new passkey | Create a long-lived sign-in credential | Who has authority to authorize binding a new key to the account? |
| Change recovery email or phone | Alter the trust anchor for future recoveries | Is the requester allowed to pick and verify their own anchor? |
| Issue an access session | Allow reading data or using features | Scoped or full session, and which APIs accept it? |
| Perform sensitive operations | Can cause immediate damage post-recovery | Is step-up authentication or a post-recovery restriction needed? |

Policy must examine the full chain of operations. A “password reset only” privilege can still become full account control if the new password suffices to sign in and change MFA.

Conversely, if the account still enforces an independent factor after password reset, that privilege has a different scope. Even so, an unauthorized reset can still disrupt the user; it must not be treated as harmless.

### 2.1. Write Invariants Before Choosing Technology

Examples of design invariants include:

- An unverified public request must not alter credentials or unilaterally sever all legitimate access paths.
- Control of a single channel does not automatically grant authority to replace every other factor on the account.
- A new factor only becomes a trusted anchor once linking it has been authorized under the appropriate policy.
- Every security-modifying API must enforce corresponding authorization on the backend.
- An elapsed waiting period or lack of objection does not turn insufficient evidence into sufficient evidence.
- Manual support paths must not arbitrarily grant the same privilege with less evidence.

These are rules that must be translated into enforced behavior, not just UI guidance.

## 3. Setting Minimums from Assets and Adversaries

No single formula fits every account. Policy must stem from the consequences of mistaken authorization and the capabilities of expected adversaries.

For instance, a forum storing no sensitive data and an infrastructure administrator account may select different recovery options. Even within one product, administrative accounts may require different conditions than regular accounts.

A process for setting minimums may include:

1. List the privileges recovery grants and the damage if mis-granted.
2. State which assets an adversary may control.
3. List recovery methods registered by the user or configured by the organization.
4. Assess what value each method retains against each adversary.
5. Select appropriate evidence combinations and privilege limits.
6. Define the handling path when evidence is insufficient.
7. Check whether combined paths create unintended privilege escalation.

| Adversary Assumption | Why It Affects the Minimum? |
| --- | --- |
| Knows personal info and account identifier | Easily known data is insufficient as an authentication secret |
| Controls email | All challenges sent to that email share a single dependency |
| Controls phone number | SMS and voice calls to the same number may both be intercepted |
| Has a leaked password | Password is no longer a reliable independent anchor in that scenario |
| Holds a stolen session | “Currently signed in” may not be sufficient to replace authentication factors |
| Can persuade support staff | Human workflows are part of the privilege-granting path |

Never declare a piece of evidence “strong” without stating against which adversary and for which outcome it suffices.

### 3.1. Floor Requirements and Risk Signals Serve Different Roles

The **minimum floor** specifies mandatory evidence. **Risk signals** can cause the system to demand more, narrow privilege scope, delay, or deny.

If policy requires an independent anchor to replace MFA, a familiar IP address should not waive that requirement. A low risk score also does not prove the requester possesses a registered authentication factor.

One way to express the decision is:

```text
ALLOWED =
    valid_transaction
    AND evidence_meets_operation_floor
    AND risk_conditions_satisfied
    AND granted_scope_covers_operation
    AND security_state_still_eligible
```

This is a policy expression, not a probability formula. Never arbitrarily add multiple weak signals together to substitute for strong authentication evidence.

## 4. Evaluating Evidence Rather Than Counting Steps

A three-screen flow does not necessarily involve three independent anchors. Inspect where evidence originates and whether an adversary could obtain them simultaneously via a single compromise.

### 4.1. Properties to Evaluate

| Property | Verification Question |
| --- | --- |
| Account binding | Was the factor or channel previously linked through an authorized workflow? |
| Proven capability | Is it proving message receipt, secret possession, or use of a registered key? |
| Independence | Can a single compromise expose multiple pieces of evidence counted separately? |
| Freshness | When did verification occur, and is it fresh enough for this operation? |
| Purpose binding | Is the evidence verified for the exact account, transaction, and action? |
| Abuse resistance | Does it resist guessing, replay, theft, or cross-context misuse appropriate to its type? |
| Current status | Has the factor been revoked, the channel recently changed, or is the account under incident? |
| Permitted consequence | Does this evidence only advance to the next step or authorize the final change? |

A securely generated email link is still email-based evidence. A single-use token does not turn a compromised channel into a trusted channel.

### 4.2. Examples of Independence

| Combination | Consideration |
| --- | --- |
| SMS and voice call to the same number | Both may be controlled if the number is hijacked |
| Email and backup codes stored inside that mailbox | Compromising the email exposes both |
| Password and questions based on public info | Questions do not automatically add a quality secret |
| Two codes sent consecutively to the same email | Usually merely repeats a single anchor |
| Usable passkey and separate contact channel | Must examine how passkey sync accounts and contact channels are protected |
| Pre-registered backup code stored separately offline | Can be useful against an adversary who only controls the contact channel; storage and usage must be protected |

The amount of evidence required is a policy choice per operation. There is no universal rule that every recovery needs exactly two pieces of evidence. A sufficiently strong pre-designed backup code may be accepted for a defined privilege; two challenges sharing the same channel dependency may still fail the minimum floor.

### 4.3. Identity Verification Does Not Automatically Solve Every Account

Identity documents or identity matching are only meaningful when a trustworthy relationship exists between that identity and the account. For accounts not bound to a legal identity beforehand, presenting a document does not prove account ownership.

An identity verification workflow must define the matching basis, verification quality, discrepancy handling, and resulting privileges. “Document uploaded” must not be treated as a sufficient condition.

Data collection and case access must also be minimized. Recovery should not collect extra sensitive data if it yields no useful decision evidence.

## 5. Translating Policy into a Decision Matrix

Policy is easier to enforce when each row describes a testable outcome. Avoid vague statements like “recovery succeeds upon valid verification” without defining what valid means.

The table below is a **design example for a hypothetical service**, not a standards-mandated assurance level or universal configuration across products.

| Scenario | Evidence Accepted by Hypothetical Service | Granted Privilege | Not Yet Granted |
| --- | --- | --- | --- |
| Lost password, still holds registered independent factor | Fresh proof via that factor, meeting defined password-reset conditions | Set new password within a scoped transaction | Do not automatically change email or remove other factors |
| Lost MFA app, still has eligible backup code | Pre-issued backup code verified for purpose alongside MFA-replacement conditions | Replace MFA factor within defined scope | Do not automatically add recovery channels or grant new admin roles |
| Lost one passkey device, still holds a usable passkey | Fresh challenge via valid passkey and credential management privilege | Enroll new passkey per policy | Do not assume all old devices are compromised |
| Can only receive code via contact email | Proof of email control at time of check | Proceed in a transaction requiring additional verification | Insufficient to replace all authentication factors under example policy |
| Lost all factors; org account with established vetting path | Complete pre-designed vetting and approval workflow for that account | Specific approved recovery privilege | No unlimited privileges merely because an agent opened a request |
| No option meets the floor | No acceptable evidence | Do not grant credential-modification privileges | Do not fall back to weaker questions just to complete |

An operational matrix also needs columns for: account conditions, policy version, evidence lifetime, risk conditions, notifications, session handling, and approval accountability.

### 5.1. Do Not Create Deadlocks by Demanding the Exact Lost Factor

If the goal is replacing lost MFA, demanding that exact MFA across every branch renders recovery unusable.

The solution is pre-designing an alternative with appropriate assurance: another valid factor, backup codes, or a grounded organizational workflow. Not every fallback needs to use the same technology as the lost factor.

If no option meets the minimum, the system must accept that some cases cannot be recovered yet. Product messaging during enrollment should help users understand the importance of backup options.

### 5.2. Avoid Self-Generating Evidence Loops

A flawed design:

1. Requester enters a new contact email.
2. System sends a code to the new email.
3. Requester enters the correct code.
4. System treats the new email as sufficient proof to replace the account owner.

Those steps only prove the requester controls the email they just chose. No evidence links that email to the target account.

Similarly, creating a new passkey only proves the requester can use the new key. It does not prove authority to attach that key to the target account.

## 6. Binding Evidence and Privileges to a Transaction

A generic flag such as `recoveryVerified = true` is easily used more broadly than intended. The backend must know exactly what was verified and which privilege was granted.

A transaction may store:

```text
recovery_transaction:
  id
  account_id
  purpose
  requested_operation
  policy_version
  security_state_version
  evidence_references
  evidence_verified_at
  expires_at
  state
  authorized_scope
  consumed_at
```

These fields are an illustrative model, not data to return completely to the browser. Evidence references must not contain OTPs, raw tokens, or authentication secrets.

Key bindings:

- **Account:** evidence for account A grants no privilege on account B.
- **Purpose:** a code for contact verification cannot automatically remove MFA.
- **Transaction:** verification results must not be arbitrarily stitched across unrelated requests.
- **Expiration:** expired evidence is no longer fresh enough to grant or use a privilege.
- **Scope:** password-reset authority does not implicitly include email change.
- **Security state:** related changes or revocations must trigger re-evaluation of the transaction.
- **Usage count:** a single-use grant must be enforced as such on the backend.

### 6.1. Separate Verified State from Authorized State

```mermaid
flowchart TD
    A["Initiate request"] --> B["Collect and verify evidence"]
    B --> C{"Meets floor for operation?"}
    C -- "Insufficient" --> D["Require eligible method or terminate"]
    C -- "Sufficient" --> E["Evaluate risk and current state"]
    E --> F{"Eligible for authorization?"}
    F -- "No" --> D
    F -- "Yes" --> G["Issue scoped, time-bound recovery grant"]
    G --> H["Execute permitted change"]
    H --> I["Consume grant, handle sessions, and record outcome"]
```

Entering a valid code only completes a verification step. It does not necessarily move the transaction straight to a state authorized to alter credentials.

If the user switches from “password reset” to “replace MFA,” the system must evaluate the floor for the new operation. Do not carry over a verified flag from a lower-privilege operation to a higher-privilege one.

### 6.2. Backend Decision Example

```text
authorizeRecoveryOperation(transactionId, requestedOperation):
    tx = loadTransaction(transactionId)

    require tx is active and not expired
    require requestedOperation matches tx purpose
    require request is bound to the intended transaction

    account = loadCurrentAccountSecurityState(tx.accountId)
    policy = resolveApplicablePolicy(tx.policyVersion, account)

    evidence = loadVerifiedEvidence(tx)
    require evidence is still valid, fresh and appropriately bound
    require policy.minimumEvidenceFor(requestedOperation).isSatisfied(evidence)
    require policy.riskConditionsFor(requestedOperation).areSatisfied(tx, account)

    return issueScopedGrant(
        account = account.id,
        transaction = tx.id,
        operation = requestedOperation,
        evidenceReferences = evidence.references,
        securityStateVersion = account.securityStateVersion,
        expiresAt = policy.grantExpiry()
    )
```

This is pseudocode illustrating decision boundaries. Production code must also handle request-context authentication, architecture-appropriate anti-forgery, data protection, and concurrency failures.

When executing the change, the backend must re-verify grant validity and relevant security state. Checking, consuming a single-use grant, and updating credentials require appropriate transactional or synchronization mechanisms so two competing requests cannot both succeed.

Never allow a single-use code to be read as “unused” by two processes and let both replace factors. Legitimate retries must also yield consistent outcomes without creating unintended extra factors.

## 7. Post-Recovery Sessions Must Accurately Reflect Their Basis

Recovery may complete a change without sufficient basis to issue a full session. Policy must decide this explicitly.

For example, a service may issue a context allowing only setting a new password. That context must not read profiles, export data, or change contact channels simply because it resembles a session.

A temporary session or grant should represent:

| Information | Purpose |
| --- | --- |
| Grant origin is recovery | Avoid confusion with normal sign-in via another factor |
| Evidence verification method and timestamp | Support step-up authentication decisions |
| Operation scope | Block narrow privileges on high-privilege APIs |
| Related transaction and account | Prevent cross-context use |
| Lifetime and revocation status | Limit continued usage |
| Conditions for full session | Define next steps instead of automatically unlocking everything |

Do not label a session as passkey-authenticated if the actual evidence was only SMS. If the system uses assurance levels under a specific standard, label mapping must follow that standard; internal names do not manufacture assurance.

### 7.1. A New Factor Does Not Retroactively Fix Recovery Quality

Suppose an adversary bypasses weak recovery and adds their own passkey. Subsequent use of the new passkey proves control of that key, yet binding the key to the account was wrongly authorized from the start.

Therefore, enrollment of a new factor must be protected. An ungrounded key-binding decision cannot be fixed simply by requiring sign-in with the newly created key.

A waiting period may reduce impact or aid detection, but it does not prove the prior key enrollment belonged to the rightful account owner.

### 7.2. Handling Pre-Existing Privileges Is Part of the Outcome

Policy must clarify what happens after changing a password or MFA:

- Open sessions and trusted devices.
- Refresh tokens, temporary recovery grants, and pending tokens.
- Factors identified as lost, compromised, or unauthorized.
- Whether backup codes must be rotated in the given scenario.
- Recovery channels and user notifications.

Not every recovery requires deleting all sessions. The decision depends on incident type and policy, yet must be defined and enforced.

Marking revocation in one place does not guarantee every API rejects immediately. For instance, self-contained access tokens may remain accepted if verifiers lack revocation awareness. The outcome communicated to the user must match actual enforcement.

## 8. Manual Support Paths and Exceptions

A minimum floor is meaningful only if automated paths, mobile apps, APIs, and support agents all respect it.

Support workflows must define:

1. Which evidence types may be collected and how they are verified.
2. On what basis evidence is bound to the account.
3. Which actions agents may execute for each outcome.
4. Conditions for escalating to an approval authority.
5. How decisions and grant lifetimes are recorded.
6. Handling when evidence is insufficient or contradictory.

Second-person approval reduces insider abuse or operator error. However, two people looking at insufficient evidence still does not make it prove account ownership.

If an organization accepts a special path for managed accounts, that path must be pre-designed with dedicated authority, grounding, and scope. “The customer is in a hurry” is not a new type of evidence.

Exceptions must never become a bypass button skipping all conditions without identifying who is accountable and which risk is accepted.

## 9. Abuse Prevention Without Turning Recovery into a Lockout Tool

Minimum assurance must pair with protection of evidence-collection mechanisms. If codes can be guessed without limit or notifications flooded, a policy on paper will struggle to hold.

Common layers to define include:

- Limits on initiation, resending, and code verification across appropriate keys.
- Global limits to prevent adversaries from splitting traffic across many addresses or transactions.
- Reasonable lifetimes and single-use enforcement for relevant tokens.
- Public responses that minimize leaking whether an account exists.
- Logs and alerts to detect suspicious chains of changes.
- Handling of failing or delayed delivery channel providers.

Adversaries can also weaponize defenses. For example, if every unverified request invalidates all prior codes or locks all sign-ins, outsiders can continuously block legitimate users.

Distinguish **receiving a request** from **confirming sufficient authority to make a change**. High-impact effects on an account must be gated by the trustworthiness of the event.

When an email or SMS provider suffers an outage, do not silently fall back to weaker evidence. Allow retries, use another policy-approved option, or inform the user that completion is not currently possible.

### 9.1. How Notifications and Delays Support the Floor

Notifications via a trusted channel help detect unauthorized requests. Delaying a sensitive change provides reaction time.

However, be explicit:

- Receiving no objection does not prove a request is legitimate.
- Sending alerts to the compromised channel itself may fail to inform the real user.
- Reporting or cancel actions must be designed to avoid being used to lock out victims.
- Elapsed waiting time does not replace missing evidence.

Notifications are a detection and response layer. They should not be described as an independent authentication factor if they merely inform about a transaction.

## 10. End-to-End Example: Replacing MFA When Losing a Phone

Suppose An's account uses a password and a TOTP app. The service issued backup codes when An set up MFA. Under this hypothetical policy, replacing MFA requires a predefined condition set comprising the password and a valid backup code, along with transaction and risk checks.

This is only an illustrative choice. If the threat model or account value demands more, the service must design a different condition set.

### 10.1. Path with Sufficient Basis Under Example Policy

1. An initiates the lost-MFA flow; the system creates a transaction for MFA replacement.
2. An provides the password and a previously issued backup code.
3. Backend verifies each piece of evidence, account, purpose, freshness, and validity.
4. Policy evaluates the evidence set and current risk conditions.
5. System issues a grant solely to complete MFA replacement for the transaction.
6. An sets up the new factor; the system verifies usage of the new factor per protocol.
7. Backend completes the change, consumes the grant, and handles the used backup code and old privileges per policy.
8. System sends notifications and specifies which requirements the next sign-in must satisfy.

Verifying the new factor in step 6 confirms An configured the new credential. Authority to bind it to the account came from the earlier recovery decision.

### 10.2. Email-Only Path

An adversary knows An's password and controls the contact email, yet lacks a backup code. If policy does not accept email in place of a backup code for this privilege, the adversary has not met the minimum floor.

The system may guide toward another approved option if one exists. It must not invent a “no backup code → send email → remove MFA” sequence merely so requesters can always finish.

If the product wants email as an alternative path, that path must be assessed and documented directly in policy. Then, the impact of email compromise must be accepted as part of the threat model rather than hidden behind “additional verification.”

### 10.3. Path with No Eligible Evidence Remaining

If An loses phone, password, and backup codes, the service must use a pre-designed fallback workflow if one exists. It cannot guarantee both recovering every case and reliably distinguishing the owner from outsiders when no trusted anchor remains.

A valid policy outcome may be **insufficient evidence to recover**. The system must explain supported next steps without promising that an agent can always bypass the floor.

## 11. Documenting and Governing the Policy

Policy should have an owner and versioning so recovery decisions remain explainable later.

A policy record may describe:

```text
policy:
  id: replace-mfa
  version: example-v1
  applies_to: defined account cohort
  outcome: replace MFA factor
  accepted_evidence_sets: approved combinations
  evidence_freshness: freshness requirements per evidence type
  risk_conditions: conditions to proceed, step up, or deny
  authorized_scope: specific operations
  grant_lifetime: grant duration
  completion_effects: factors, sessions, and tokens to handle
  fallback: only defined alternative paths
```

The names and structure above are illustrative only, not directly deployable configuration.

When policy changes, decide which version open transactions will use and which conditions force re-evaluation. Do not let an old transaction continue granting privileges under a policy determined to be unacceptable merely because it has not expired.

Logs should help answer:

- Which outcome did the transaction request?
- Which policy version was applied?
- Which evidence types were verified, and when?
- Which privilege was granted and used for which change?
- Did any support step or approval participate?
- How far were sessions, tokens, and notifications processed?

Do not log OTPs, raw recovery tokens, passwords, or backup code secrets. Contact data and verification records must be accessed, retained, and deleted under appropriate policy.

Recovery completion metrics help understand user experience, yet are insufficient to evaluate policy quality. Also monitor takeover indicators, abuse disruption, support decisions, and cases lacking fallback options.

## 12. Scenarios Requiring Explicit Specification

| Scenario | Expected Outcome from Policy |
| --- | --- |
| Valid code for wrong account or purpose | Do not grant privilege for the target operation |
| Multiple steps sharing dependency on one channel | Evaluate by actual anchors, not screen count |
| Low risk score while missing mandatory evidence | Do not automatically waive the minimum floor |
| Recovery channel newly added from low-privilege context | Do not automatically use that channel to escalate to full access |
| Sufficient evidence for password reset, now requesting email change | Evaluate policy specifically for email-change privilege |
| Expired evidence or revoked factor | Do not continue accepting as valid evidence |
| Two requests using the same single-use recovery grant | Do not allow both to perform independent changes |
| Another API receives a scoped recovery grant | Reject out-of-scope operations on the backend |
| Requester adds a new passkey after recovery | Verify factor-binding privilege; do not treat new key as source proof of recovery |
| Support agent wants to complete despite missing evidence | Use only defined paths; do not bypass arbitrarily |
| Outsider floods unverified requests | Rate-limit abuse; avoid self-locking all legitimate access paths |
| User loses all accepted anchors | Route to pre-designed fallback or end as unable to recover yet |

These scenarios serve as inputs for specification and implementation testing. They compel the policy to express an observable boundary between request intake, evidence verification, and privilege granting.

A usable minimum recovery assurance policy must clearly answer three things: **what evidence is required for each outcome, how narrow the granted privilege is, and what the system does when conditions are not met**. Only when these three remain consistent across APIs, manual support, and session management does recovery gain a sound basis to reduce account takeover risk while maintaining pre-designed recovery paths for legitimate users.