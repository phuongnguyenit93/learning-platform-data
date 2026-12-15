# Claimant and Verifier in Account Recovery

In the **Recovery Terminology** chapter, the two terms **claimant** and **verifier** help describe accurately who is making a request, who is checking the evidence, and what decision has actually been made. This distinction is especially critical when a user loses a password, MFA, passkey, or authentication device: the person requesting to recover the account might be the account owner, but they could also be an attacker attempting to take it over.

This lesson uses the context of an account recovery service: identifying remaining evidence, assessing risk, verifying, granting permission to change authentication methods, and controlling sessions after changes. The goal is to use exact role names when designing UIs, APIs, and support procedures without confusing an assertion with a proven right.

## 1. Two Core Roles

**Claimant**, in the context of this lesson, is the party making a request that needs to be verified and providing evidence for the system to evaluate. They can be referred to as the **verification claimant** or **recovery claimant** when speaking specifically about recovery.

**Verifier** is the party that checks evidence according to a defined mechanism and context, and produces a verification result. It can be referred to as the **verifier** or **evidence verification component**.

Example:

> Someone enters an account's email address, opens the link sent to the mailbox, and requests to set a new password.

In this example:

- The person submitting the request is the claimant, even before they present valid evidence.
- The email address they enter is target-account identification information, not proof of ownership.
- The token in the link is a type of evidence that the system must check.
- The component matching the token against server-side state acts as the verifier for that evidence.
- The decision on whether to allow setting a new password also depends on authorization policy, account state, and the scope of the evidence.

What must be kept clear is: **claimant is the name of a role in an interaction, not a conclusion that the person is the valid account owner**.

Similarly, "the verifier accepted the evidence" does not automatically mean "remove all authentication factors and log in with full privileges." The result must be understood within the exact scope it proves.

## 2. Map of Related Roles

A recovery flow involves more roles than just the two ends sending and receiving a token. The names below help separate responsibilities without requiring them to be deployed as separate standalone services.

| Role | Responsibility in the flow | What must not be assumed |
| --- | --- | --- |
| Claimant | Initiates the request, provides evidence, performs required confirmation steps | Is the account owner just for knowing an email, old password, or personal info. |
| Account holder, account owner under service relationship | The party permitted to control the account under the service's terms | Is always the person operating in the current recovery session. |
| Subject or target account | The entity to which evidence and decisions must be bound | Any account ID submitted by the claimant in the final step is an authorized target to modify. |
| Verifier | Checks evidence, validity, and relevant context; returns a scoped result | Has authority to independently approve all changes after one valid piece of evidence. |
| Recovery orchestrator | Manages the request, state, steps, expiration, and routing of results between components | Reaching "opened the next screen" proves verification succeeded. |
| Policy decision point | Evaluates evidence, risk, and action to grant or deny a specific permission | Every verification method is sufficient for every action. |
| Change executor | Checks permissions at execution time and updates credentials, factors, or related info | Just because the UI enabled a button means the request has sufficient permissions. |
| Session service | Enforces policies for keeping, revoking, or restricting old and new access | Changing a password elsewhere automatically terminates all sessions. |
| Support agent or case reviewer | Performs assigned evaluation, records rationale, and escalates decisions per authority | Can bypass policy because the claimant sounds persuasive or urgent. |
| External channel or evidence provider | Delivers email, SMS, or provides an authentication result under an integration contract | Bears responsibility for deciding recovery permissions inside the application. |

In a small application, a single backend may perform multiple roles. Even then, decisions must be separated in code and permissions must be checked at the point of data modification. In a distributed system, roles may reside across different services; this requires additional constraints on origin, destination, integrity, and age of the verification result.

### 2.1. A Role Is a Function, Not Just a Person's Name or Hostname

A support agent may intake a request without having authority to approve removing MFA. A server may both validate a token and execute a password reset, yet those two steps still serve different goals.

In federated identity systems, an identity provider may verify a login while the application consumes that result. If the application uses a login result to evaluate recovery, the application must still verify that the result is intended for it, still valid, and sufficient for the action under consideration. Component names do not replace trust contracts between parties.

## 3. What Is the Claimant Asserting?

The statement "I want to recover my account" can contain several distinct assertions:

1. "The account I am referring to is the one with this email."
2. "I control the mailbox attached to the account."
3. "I still possess a previously registered authentication factor."
4. "I am authorized to change the account's authentication methods."
5. "The old device is lost and sessions on it must be blocked."

Each assertion requires different handling. The system can use the email to look up a candidate account, but must verify channel control in a separate step. A user claiming "I lost my phone" is an input for branch selection and risk evaluation, not sufficient evidence to remove MFA.

### 3.1. Identifiers, Claims, and Evidence

| Data category | Examples | Appropriate interpretation |
| --- | --- | --- |
| Identifier | Email, username, account ID | Helps point to the target account; usually not a secret. |
| Claim | "I lost my phone yesterday", "I am the account owner" | Information provided by the claimant for the system to evaluate. |
| Evidence | Valid token, unused backup code, challenge response with a registered credential | Checked in a specific context; value depends on issuance, protection, and binding. |
| Risk signal | Network address, device change, unusual history | Supports decisions; does not inherently prove ownership. |
| Verification result | Record created by a trusted verifier after checking | Bounded conclusion about a specific piece of evidence and target. |

Do not turn public data into a "secret" merely by putting it into a security question. Date of birth, school name, or information found on social media may help contextualize a story, but does not produce strong evidence that the claimant is authorized to control the account.

### 3.2. A Claimant May Be Legitimate Yet Lack Evidence

Someone who truly is the account owner can still lose all authenticators the system uses to verify them. In that situation, real-world truth and the ability to prove it to the system are two separate problems.

Do not change a label from claimant to "authenticated" simply because a story sounds reasonable. The system needs an alternative evidence branch permitted by policy, or it must acknowledge there is insufficient basis to re-grant access.

### 3.3. A Claimant Can Also Be an Attacker Holding Real Evidence

An attacker might control a compromised mailbox or hold leaked backup codes. A verifier may technically accept valid evidence even when the person presenting it is not the expected account owner.

Therefore, you must distinguish "this evidence is valid" from "all assumptions about the origin of the evidence hold true." A single-use replay-resistant token does not solve the problem of the token being delivered to a compromised channel.

## 4. What Does the Verifier Check and How Far Does Its Conclusion Go?

The verifier needs to know not only the evidence value, but also the **context that must be checked**. Depending on the evidence type, context may include target account, purpose, recovery request, expiration, challenge, result recipient, and usage state.

For example, with a password reset token, the questions might be:

- Does the token match a record issued by the system?
- Is it bound to the exact account and recovery request being processed?
- Is its purpose resetting the password?
- Is it unexpired, unrevoked, and still eligible for use?
- Has the security state underlying the decision changed?
- Is redemption at the completion step protected against race conditions and replay?

The exact set of checks depends on the architecture. What matters is that conditions are enforced on the trusted side, not relying on a flag like `verified=true` sent by the browser.

### 4.1. Distinguishing Evidence Verification from Real-World Identity Proofing

**Authentication** typically checks whether the claimant demonstrates control over an authenticator or credential bound to the account. **Identity proofing** checks assertions about an identity and its association with the person making the request under a specific process.

An email token primarily shows that the party submitting the token back had access to that secret, under the assumptions of the channel and delivery flow. It does not by itself prove the legal identity of that person.

Conversely, seeing someone's ID document does not necessarily prove that a pseudonymous account or an account never linked to a real-world identity belongs to them. A support workflow that checks ID documents must still establish the link between that evidence and the target account.

In this lesson, the word verifier is used for the evidence-checking function. When describing a real system, specify whether it is a credential authentication component or an identity document reviewer, to avoid collapsing two different jobs into a vague "verified" conclusion.

### 4.2. A Result Better Than a Boolean

A result containing only `success: true` does not tell the downstream component what was verified. An internal result should include enough context for the decision, for example:

```text
VerificationResult
    result_id
    recovery_request_id
    subject_account_id
    verifier_id
    evidence_type
    evidence_reference
    checked_purpose
    verified_at
    expires_at
    relevant_security_version
    outcome
```

This is an illustrative structure, not a mandatory standard format. `evidence_reference` is an internal reference for reconciliation or investigation and does not contain raw tokens, OTPs, backup codes, or claimant secrets.

`checked_purpose` indicates the context in which the evidence was checked; it does not automatically become execution authority. The policy layer must still decide whether the result is sufficient for the specific action.

If the result is passed across services, it needs a trustworthy origin and must be protected from tampering, cross-target misuse, or out-of-scope replay. If the claimant submits a JSON named `VerificationResult`, that JSON is not proof that the verifier generated that result.

## 5. Separating Verification, Authorization, and Execution

Three sequential questions can be described:

| Step | Question | Example conclusion |
| --- | --- | --- |
| Evidence verification | What did the claimant prove, for which account, and for what purpose? | Satisfied challenge using a credential registered to account A. |
| Authorization | Is that evidence, given context and policy, sufficient for the action? | Granted permission to set a new password, not yet to remove MFA. |
| Execution | Is the permission still valid and do current conditions allow committing? | Change password once, consume the permission, and update related state. |

```mermaid
flowchart TD
    C[Claimant] -->|Request and evidence| O[Recovery orchestrator]
    O -->|Evidence with context| V[Verifier]
    V -->|Scoped result| P[Policy decision point]
    R[Risk signals and account state] --> P
    P -->|Narrow permission for one action| E[Change executor]
    E -->|Enforce access policy| S[Session service]
    E -->|Secret-free events| A[Logs and notifications]
    E -->|Appropriate result| C
```

The diagram shows the flow of responsibility. Components may live in the same process. The claimant should only see data permitted by the UI; internal arrows do not imply that every internal result is returned verbatim to the browser.

A **recovery grant** is a narrowly scoped permission issued after a policy decision. It may reside entirely server-side or be represented by an appropriately protected mechanism. It is not implicitly a full login session.

Separating these three steps prevents two bugs: the verifier granting broader authority than the evidence proves, and the executor assuming an upstream component already checked every condition that could still change.

## 6. Tracking Roles in a Password Reset Request

Suppose account A has a password and TOTP. The service accepts a verified email link to reset the password, but does not use that link to remove TOTP.

### Step 1: Claimant Identifies the Target Account

The claimant enters an email on the forgot-password screen. The orchestrator receives the request, applies abuse controls, and returns a public response aligned with the goal of limiting account enumeration.

At this point, there is no ownership verification result. Do not change the password, revoke sessions, or remove factors just because a request was created. Doing so would allow anyone knowing a victim's email to disrupt the account.

### Step 2: System Sends Evidence Through an Account-Bound Channel

The issuing component generates a secret appropriate to the design and sends instructions over a policy-eligible channel. The email provider handles delivery; the application remains responsible for binding the token to the account, purpose, and expiration.

The claimant must not be allowed to change the delivery address to a new email and treat that as the same evidence. Changing contact information is a separate action that requires authorization.

### Step 3: Claimant Submits the Token Back to the System

The verifier checks the token and context. Someone who opens the link is presenting evidence; they are not automatically treated as having passed MFA.

A mail scanner opening the URL should not by itself complete a credential change. Opening a page via `GET` and confirming a security change must be distinguished in the design.

### Step 4: Policy Grants Scoped Permission

If the evidence is valid and other conditions are satisfied, the system issues a grant for resetting A's password. The grant does not allow removing TOTP, changing email, or registering passkeys arbitrarily.

If risk or impact requires additional evidence, the orchestrator requests the next step. "The verifier accepted the token" does not force the policy layer to waive those requirements.

### Step 5: Executor Commits the Change

The executor checks the grant, target, action, expiration, and current state. Changing the password and consuming the single-use permission must be coordinated atomically so that two concurrent requests cannot produce two successful changes from the same permission.

An earlier valid token check does not guarantee this if the final step fails to check and update state consistently. Conditions can change between verification and use.

### Step 6: Service Handles Post-Change Access

The system applies session policies, sends notifications, and logs secret-free events. The claimant may be directed to normal login and still be required to satisfy TOTP. The decision to issue a full session must be based on the actual authentication level of the entire flow.

If old sessions or tokens must be revoked, specify which types are blocked and when revocation takes effect across services. A "password changed" notice does not mean all old access disappeared instantaneously.

## 7. Same Two Roles, Different Evidence and Conclusions

| Scenario | What does the claimant provide? | What does the verifier check? | What must policy decide separately? |
| --- | --- | --- | --- |
| Forgot password | Token from an eligible channel, or other accepted evidence | Issuer, account binding, purpose, expiration, and state of the evidence | Whether password reset is allowed; how to keep MFA and handle sessions. |
| Lost TOTP device | Remaining usable credential, backup code, or additional evidence per policy | Whether evidence belongs to the account, is valid, and unused | Whether it suffices to replace or remove the factor; whether extra verification or temporary limits are needed. |
| Lost one device with a passkey | Challenge response using another passkey or backup option | Protocol evidence, registered credential, and request context | Whether registering a new credential is allowed; which old credentials can and must be revoked. |
| Lost all registered factors | Evidence via support branch if the service has an appropriate policy | Quality of evidence and link to the account, not just the story | Whether there is sufficient basis to grant access; may need to deny when a trusted link cannot be established. |
| Suspected account compromise | Still-trusted evidence and information about the incident | Validity of evidence, origin, and related changes | Scope of incident handling, old access to block, and limits on re-granted access. |

### 7.1. Passkey Example

During a passkey authentication, the claimant uses an authenticator to answer a challenge. The authenticator is the component that creates or uses cryptographic evidence; the service-side verifier checks the evidence according to the protocol and trust configuration, such as the challenge, registered credential, and binding to the service.

Do not treat a self-declared `userVerified` flag in JSON as a verification result. Protocol properties must be verified from the appropriate data and signature through a trusted implementation.

Having the user unlock the authenticator with biometrics or a PIN also does not mean the service has verified their legal identity. It is part of the authentication mechanism under the authenticator's and protocol's model, with specific semantics that the service must interpret accurately.

If using a provider's passkey sync or recovery mechanism, the service must also understand the associated assumptions. Do not assume all passkeys across all devices share the same backup capabilities, device identification, or individual revocability.

### 7.2. Backup Code Example

The claimant enters a previously issued backup code. The verifier checks the code against the system's storage mechanism and policy. The executor must ensure a single-use code cannot produce multiple successful outcomes, even under concurrent requests.

A correct code is only part of the conclusion. Policy must state whether that code is for logging in, replacing MFA, or recovering which rights; and whether additional evidence is needed. If the backup codes were stored on the exact device that was lost, they may not provide the independence the design expects.

## 8. Humans Participating in Verification and Authority Limits

Support departments are often where roles easily collapse into one. The person answering a call might simultaneously listen to a story, inspect a profile, and be asked to change authentication methods immediately.

A design with clear responsibilities must specify:

- Who may intake requests and view the minimum necessary information.
- Who checks which types of evidence and what conclusion must be recorded.
- Who may approve high-impact actions according to policy.
- Which component actually executes the change and performs the final permission check.
- Which situations must be escalated or concluded as insufficient evidence.

Separating these responsibilities does not necessarily force every request to involve multiple staff members. It helps define authority boundaries and apply approval separation where risk demands it.

### 8.1. Do Not Turn Staff into Receivers of Login Secrets

Support staff should not ask the claimant to read out passwords, backup codes, or login verification codes to prove themselves. The claimant should provide sensitive evidence through official UIs and checkpoints designed for that purpose.

If there is a confirmation process dedicated to a support interaction, it must have a clear purpose, scope, handoff, and usage rules. Do not take an ordinary login code and rename it a support code.

User guidance must also be consistent with the design. You cannot simultaneously warn "never share your OTP with anyone" and build a support process that asks callers to read out that exact login OTP.

### 8.2. Manual Evidence Still Needs to Bind to the Account

Matching ID documents, transaction history, or organizational records can have value under a specific policy. However, this data can be stolen, shared, forged, or prove only part of a relationship.

Staff should record "what was checked, what link was established, and what remains uncertain," rather than simply marking "real user." Collect only data necessary for the decision, with proper access control and retention periods. Recording rationale does not mean copying entire sensitive files into application logs.

## 9. Designing the Interface Between Verifier and Authorizer

A common mistake is letting the browser decide parameters that the server should have bound beforehand. Dangerous example:

```text
POST /recovery/complete
{
    accountId: "B",
    verified: true,
    action: "REMOVE_MFA"
}
```

If the server trusts `verified: true`, the claimant has played the role of verifier themselves. If the server only checks that a valid token existed earlier without binding the account and action, a result for A can be redirected to B or to broader permissions.

A better responsibility model can be expressed in pseudocode:

```text
submitEvidence(requestHandle, rawEvidence):
    request = loadServerSideRecoveryRequest(requestHandle)
    enforceAbuseControls(request)

    result = trustedVerifier.verify(
        evidence = rawEvidence,
        expectedAccount = request.accountId,
        expectedPurpose = request.purpose,
        expectedContext = request.verificationContext
    )

    decision = recoveryPolicy.evaluate(
        serverRequest = request,
        trustedVerificationResult = result,
        currentRisk = loadRiskContext(request)
    )

    if decision.allowsSpecificAction:
        return createRestrictedRecoveryGrant(decision)
    else:
        return nextStepOrPublicFailureAccordingToPolicy(decision)
```

This is only pseudocode illustrating responsibility assignment. It does not fully implement transactions, storage, replay protection, request protection, or public responses.

Points to preserve when implementing:

1. `requestHandle` is a reference to server-managed state; an ID alone does not prove permission. If the handle is a bearer secret, protect it accordingly.
2. Expected account, purpose, and context are not taken from an arbitrary claim at the final verification step.
3. The result comes from a system-trusted verifier, not a copy created or modified by the claimant.
4. An accepted result is valid only within the scope and age allowed by policy. Revoked or changed state must be re-evaluated.
5. Consuming evidence, issuing the grant, and using the grant must be coordinated so they do not generate duplicate permissions outside policy. Atomically consuming the grant at the final step is insufficient if a single-use piece of evidence can spawn arbitrarily many grants.
6. The executor still verifies permissions and current conditions at commit time, then handles single-use state consistently.

### 9.1. Internal Information and Feedback to the Claimant

The verifier may know specific reasons such as "account not found," "invalid evidence," "already used," or "no longer eligible." These reasons are useful for investigation and orchestration, but not all of them should be returned publicly at every stage.

The orchestrator should map results to feedback aligned with proven permissions and account-enumeration defenses. At the same time, never log raw tokens, OTPs, backup codes, or credentials for debugging convenience.

### 9.2. A Session Is Also a Permission That Must Be Granted

A password reset grant might only permit actions on the recovery screen. If the system uses the same cookie or token format as a regular login session, it must still strictly distinguish permission scopes on the server side.

In particular, an existing session is not always strong enough to remove MFA: re-authentication or other evidence may be required by policy. The fact that the claimant currently has the account UI open does not by itself answer how trustworthy that session remains.

## 10. Identifying Role-Confusion Bugs

| Mistake | Confused roles | Possible consequence | Design fix |
| --- | --- | --- | --- |
| Calling everyone who enters an email a verified owner | Claimant treated as proven account holder | Premature permission grant or info disclosure | Keep unverified state until a properly scoped result exists. |
| Trusting a browser-sent verification flag | Claimant given verifier authority | Bypassing evidence check | Only accept results from trusted checkpoints. |
| Password reset token can also remove MFA | Verifying one piece of evidence treated as granting all permissions | Downgrading account protection | Separate purpose, grant, and policy per action. |
| Email sent successfully means right person received it | Delivery provider treated as ownership verifier | Accepting a step without return evidence | Check evidence submitted back by claimant alongside channel assumptions. |
| Having a real ID means owning the account | Real-world identity proofing treated as complete account binding | Granting account to party without sufficient basis | Check link to original account per policy. |
| Staff allowed to remove factors on urgent calls | Intake agent given full approval and execution authority | Social engineering bypasses policy | Limit authority, record rationale, escalate by impact. |
| Old verification result works after security change | Conclusion in one context treated as permanent permission | Reusing evidence or overwriting new changes | Bind expiration, version, and invalidation conditions. |
| Changing credential equals revoking all sessions | Credential changer assumed to finish all access checkpoints' work | Attacker continues using old permissions | Specify session policy and enforcement mechanism per token type. |

## 11. Using Precise Language in Documentation and UIs

Naming shapes what development teams assume has been checked. A status field named `user_verified` can easily be used more broadly than originally intended.

| Confusing phrasing | Clearer, scoped phrasing |
| --- | --- |
| "User verified." | "Recovery token for account A passed check for password reset purpose." |
| "Identity authenticated via email." | "Verified submission of secret sent via email channel under this branch's policy." |
| "Support confirmed account owner." | "Agent checked listed evidence and routed decision per policy for action X." |
| "Recovery succeeded so logged in." | "Change X completed; subsequent session issuance follows separate auth policy." |
| "MFA lost so disable MFA." | "Request to replace or remove factor must be verified and authorized under lost-factor branch." |

In user-facing UIs, shorter and more natural phrasing can be used, such as "Enter recovery code" or "Continue to set a new password." Details about verifiers, grants, or security versions belong in technical docs and server logic; expose them in UI only when they help the user understand or choose the right step.

## 12. Role-Assignment Exercise

Someone reports losing a phone containing an MFA app and an email session. They still know their password, enter their email on the recovery screen, and ask support to change the link-delivery email to a new address. The agent sees a photo of an ID document with the same full name as the profile.

Answer:

1. Who is the claimant, and what has been proven at this point?
2. Which component checks the password? What type of evidence is the agent checking?
3. Does evidence of the full name establish a strong enough link to the account and the right to change the email?
4. What separate decisions do changing the email, removing MFA, and issuing a session require?
5. If evidence is insufficient, what can the system conclude without granting permissions outside policy?

An appropriate analysis:

- The requester remains the claimant. Knowing the email and accurately describing the situation does not confirm ownership.
- If the password is checked via the official login endpoint, that result proves a registered credential under policy, but is not by itself sufficient to remove MFA.
- The agent is handling a piece of identity evidence; its origin, quality, and link to the account must be evaluated. A matching full name does not complete that link on its own.
- Changing the delivery channel alters a trust boundary. Do not send recovery permissions to a new address merely because the claimant requests it.
- The policy layer can ask for another accepted piece of evidence or conclude there is insufficient basis. Being unable to recover yet is also a valid outcome when no trusted basis remains.

## 13. Terminology Checklist for Design Reviews

Before finalizing a recovery flow, ensure the team can clearly answer:

- What assertion is the claimant making, for which account, and for which action?
- Which verifier checks each piece of evidence, using context provided by whom?
- What exactly does the check result prove, and what does it not prove?
- Who decides whether evidence is sufficient for resetting a password, replacing MFA, or registering a passkey?
- Who executes the change and re-checks active conditions at commit time?
- Where is a single-use piece of evidence or grant consumed so duplicate permissions cannot be created?
- Who is responsible for handling sessions, notifications, and logs after the change?
- What authority do support staff or external providers have, and where do trust boundaries lie?
- When a legitimate claimant lacks evidence, what additional proof does the system request or under what conditions does it deny?

Using the right roles ensures every conclusion has an accountable subject and clear scope: the claimant submits the request, the verifier checks the evidence, policy decides permissions, and the executor modifies the account only while those permissions remain valid.
