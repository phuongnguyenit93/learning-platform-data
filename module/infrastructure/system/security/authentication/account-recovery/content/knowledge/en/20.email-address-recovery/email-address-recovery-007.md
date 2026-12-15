# Email address recovery evidence — Evidence for email address recovery

## 1. Objectives and scope

In the **Email Address Recovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, recovering an email address alters a component that can determine who can regain the account. If email is used to reset passwords, receive recovery codes, or receive security alerts, switching the email to the wrong person can open a path to account takeover even when primary login still uses MFA or passkeys.

Users may lose their mailbox, password, authenticator device, or multiple methods at once. The system needs to collect evidence suited to each case, determine what conclusions that evidence supports, and grant authority strictly within what has been proven.

This lesson focuses on **email address recovery evidence**: the collection of evidence and verification results forming the basis for a recovery or email-transition decision. The goal is to design a case that is explainable, auditable, and re-verifiable before altering access rights.

After this lesson, readers will be able to:

- Distinguish account identification, proof of account authority, new-email control, and transaction consent.
- Evaluate provenance, binding, freshness, and dependency relationships of evidence.
- Design how verification outcomes are gathered, stored, and evaluated for decisions.
- Handle missing, conflicting, revoked, or suspiciously post-incident evidence.
- Connect recovery decisions with single-use tokens, anti-abuse controls, and session management.

The data models, policy branches, and states below are an illustrative design. They do not by themselves establish an AAL or IAL level and do not replace checking standards when a product faces specific compliance requirements.

## 2. Break recovery requests down into conclusions to prove

Asking "is this the account owner?" is too broad to use directly in an API. Split it into clearly scoped conclusions.

| Code | Required conclusion | Example fitting evidence | Limitation |
| --- | --- | --- | --- |
| C1 | Case targets the right account | Stable Account ID determined server-side from lookup flow | Knowing email or username does not prove authority |
| C2 | Requester has authority to act on the account | Verified pre-bound authenticator, established recovery method, or accepted re-verification flow | Not every single authenticator meets policy on its own |
| C3 | New email address received the challenge | Presenting back a secret sent to the exact candidate email | Does not prove authority over the old account |
| C4 | Authorized party consents to the exact transaction | Confirmation within a bound transaction context with explicit change details | Generic authentication alone may not prove intent to change email |
| C5 | Current safety conditions permit completion | No valid hold, evidence still valid, risk policy permits | Absence of alerts does not mean absence of attack |

For example, an OTP sent to the new address proves C3. Using that same code to conclude C2 lets the requester manufacture their own basis to take over the account.

Similarly, an invoice showing a name and email helps establish C1 or add context. It does not prove C2 on its own: an invoice could sit in a compromised mailbox or have been shared with someone else.

Completion conditions can be expressed conceptually:

```text
Authorized to modify the exact account
    AND
Confirmed the exact candidate email
    AND
Consented to the exact transaction per policy
    AND
Safety conditions still hold at commit time
```

One piece of evidence may support multiple conclusions if verification scope allows. That does not turn it into multiple independent methods.

## 3. Identify the exact scenario type before selecting evidence

### 3.1. Sufficient authentication methods remain

If the user can still authenticate at the level required by the product, changing the email should go through the security-information change workflow: re-authenticate when needed, confirm the new email, and check policy.

Do not lower requirements merely because a screen is labeled "email recovery." An active session is also not necessarily sufficient, since a session could have been stolen or created before an incident.

### 3.2. Partial loss of methods

Users might lose email while keeping a passkey, lose their phone while keeping recovery codes, or keep one authenticator insufficient to satisfy the full requirement. The system must specify policy-accepted combinations rather than assuming "having one thing left is enough."

NIST SP 800-63B-4 describes recovery method groups such as pre-stored recovery codes, codes issued via recovery channels, recovery contacts, and repeating identity proofing. Combination requirements depend on identity proofing status and account assurance level. Do not infer a specific AAL merely from counting pieces of evidence. [NIST SP 800-63B-4, Section 4.2](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

### 3.3. Loss of all established methods

This case requires special caution. A requester may supply a new email, personal details, and a plausible story without yet having enough evidence to link them to the account.

Identity re-proofing is meaningful only if the verified identity can be matched against a trustworthy link already existing on the account. For accounts that were never identity-proofed, NIST does not consider reproofing an available recovery option for that account. One cannot take a self-asserted profile and use matching-name documents to retroactively fabricate a trusted binding. [NIST SP 800-63B-4, Section 4.2.2](https://pages.nist.gov/800-63-4/sp800-63b.html)

In products with pseudonymous accounts, there may be no real-world identity to match against. Pre-established recovery methods are needed, or the product must accept that some requests cannot be safely approved.

### 3.4. Suspected account compromise

If an attacker already logged in, they could add a secondary email, change the phone number, or enroll new recovery methods and then use those changes as "evidence."

OWASP recommends that recovery after suspected compromise rely on independent pre-established evidence rather than newly altered recovery info. Accounts also need a review of remaining methods and active sessions. [OWASP Forgot Password Cheat Sheet, Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise)

"Pre-established" is a helpful property, not an absolute guarantee. Old secrets can still leak; review usage history, compromise indicators, and revocation status.

## 4. Evidence catalog and usage limits

### 4.1. Authenticators bound to the account

A previously registered passkey or security key can provide cryptographic proof of possessing the corresponding key. Evidence must come from a fresh server-side verification, not a screenshot of a passkey list or a claim "I have the key."

For WebAuthn, the verifier must check the assertion per specification, including challenge, origin, RP ID, signature, and flags matching requirements. If user verification is required, the server must verify the corresponding result. Never treat a credential ID or success flag sent by the frontend as proof of verification. [W3C WebAuthn Level 2, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-2/#sctn-verifying-assertion)

Transaction scope should be bound via server-side state:

```text
challenge_id -> account_id
             -> recovery_case_id
             -> operation = RECOVER_EMAIL
             -> candidate_revision
             -> expires_at
```

If using a general authentication ceremony instead of direct transaction confirmation, a separate consent step inside the protected session is required. WebAuthn does not guarantee the user read and agreed to an email address merely because the assertion is valid.

### 4.2. Pre-issued recovery codes

Pre-stored recovery codes carry value because they were bound to the account before the requester chose a replacement email. The system must verify the exact account, unused status, and policy constraints.

Upon successful code submission:

1. Consume the code atomically.
2. Record a verification result belonging to the exact case.
3. Prevent the same code from generating verification results for other cases.
4. Preserve usability of the recorded result in the current case until expiration or revocation.

The last point is crucial: **the consumed raw code** and **the recorded verification result** are two distinct objects. Do not require the user to resubmit an already-consumed code at commit time.

A valid recovery code might still be insufficient if the account requires a stronger combination. Code guessability, phishing risk, and where users store codes also affect evaluation.

### 4.3. Established recovery channels or recovery contacts

A code sent to a pre-established recovery address can prove access to that channel. Check setup and change history, not just the current `verified = true` flag.

A recovery contact must be a relationship established through a prior trusted process. Requesters must not add a "voucher" themselves and then use that person to approve their own open case.

Distinguish:

- A contact confirming per a registered recovery workflow.
- A colleague sending an email saying they know the requester.
- An administrator holding authority within a tenant per organizational policy.

These three cases have different permission models and cannot be swapped for one another via a support note.

### 4.4. Remembered password

A correct password check is one data point, yet insufficient to waive other factors on an account requiring MFA. Passwords may be leaked, reused, or recently changed by an attacker.

Never ask users to read their password to support staff. If policy permits using a password in a combination, verification occurs via a secure authentication interface returning only a scoped result to the recovery workflow.

### 4.5. Control of the new email

The new-email challenge supports C3 and applies solely to the verified address. Store the revision or candidate key so proof for A cannot be used for B.

Example:

```text
proof.new_email = {
    case_id: rc_17,
    candidate_revision: 4,
    destination_ref: emc_4,
    verified_at: <server time>,
    valid_until: <policy-defined time>
}
```

Never infer that the requester holds authority over the old account because the new email matches the profile name, shares a corporate domain, or received mail.

### 4.6. Identity re-verification

When a product already holds a trustworthy identity link, an accepted process can re-verify the requester and match against that link.

Separate three tasks:

- Verify the identity evidence is valid per process.
- Verify the presenter has an appropriate link to the evidence.
- Match the verified identity to the exact account.

Document photos, selfies, video calls, or scores from a vendor do not automatically complete all three. You must know what the vendor actually verified, whether the result remains valid, and which trustworthy attribute matches the account.

Do not improvise an identification workflow by asking users to send documents over regular email. If needed, build a dedicated flow with proper data controls and access restrictions.

### 4.7. Supporting data and risk signals

The following data points may assist lookups or risk assessment, yet are generally insufficient as proof of recovery authority:

| Data point | What it can support | Why it is insufficient on its own |
| --- | --- | --- |
| Name, date of birth, address | Profile matching per policy | Can be public, leaked, or self-asserted |
| Invoices, order IDs | Identifying transaction relationships to investigate | Can be shared, forwarded, or taken from a compromised mailbox |
| Screenshots of old logins | Support context | Easily edited and lacks reliable freshness |
| Familiar IP or location | Anomaly evaluation | Shared IPs, VPNs, network switches, and compromised devices |
| Remembered device cookies | Usage continuity by design | Can be stolen; must verify what the cookie actually proves |
| User-Agent or fingerprint | Probabilistic signal | Spoofable and does not represent a single individual |
| Mail sent from old email | Context or channel check if challenged | Display headers, forwarded mail, and screenshots do not replace challenges |
| Nobody objected during wait | Notification window passed per policy | Account owner may not have received the alert |

These data points should not become a questionnaire that an attacker can research in advance to answer correctly.

## 5. Evaluating quality of each piece of evidence

A "PASS" result is only useful when you know which check it passed. Evaluate across the following eight dimensions.

### 5.1. Provenance

Who created the data and who verified it?

- User claims are unverified data.
- A screenshot of a result is not equivalent to a result returned directly by a verifier.
- Provider callbacks must be authenticated and bound to a server-created request.
- A support agent writing "seen" does not mean a specialized check was performed.

A valid signature from a provider proves origin and integrity within protocol scope. It does not by itself prove the provider's verification workflow is strong enough for the intended action.

### 5.2. Binding to the account

Results must link to the exact `account_id` and `tenant_id` if multi-tenant. Never use email as an immutable identity key because the email itself is changing.

A matching display name or a document matching self-asserted info does not create a trusted link. The reference record used for matching also needs provenance and protection history.

### 5.3. Binding to the case and transaction

A verification result must carry a usage scope:

```text
Who:         account_id, tenant_id
Which case:  recovery_case_id
What action: RECOVER_EMAIL
Which target: candidate_revision, destination_ref when applicable
When:        verification time and validity expiry
```

Never move a verification result from case A to B by swapping the case ID in a request. Never use a new-account registration callback to approve recovering an old account.

### 5.4. Establishment time vs. presentation time

Distinguish:

- `established_at`: when the authenticator or recovery channel was attached to the account.
- `verified_at`: when the current verification succeeded.
- `valid_until`: until when the result may be used per policy.
- `revoked_at`: when the source or result was revoked.

A passkey attached two years ago can still produce a fresh assertion today. A screenshot taken today cannot produce a fresh verification result for the captured event.

An incident start time claimed by the requester is also just one data point. Never use that claim to automatically validate every change occurring before their chosen timestamp.

### 5.5. Tamper and replay resistance

Results should come from checks using challenges, nonces, or equivalent mechanisms when protocols require. Single-use secrets must be consumed under control; the same callback or proof must not grant authority for multiple transactions.

Do not assume a signed token is always single-use. Signatures and replay prevention are two separate properties.

### 5.6. Independence

Do two pieces of evidence genuinely increase attack resistance, or do they share dependency on a single compromised source? The next section covers this in detail.

### 5.7. Compromise and revocation status

Previously valid evidence may no longer be acceptable if the authenticator was reported lost, recovery contacts changed, a provider issued an alert, or the account is held for dispute handling.

A propagation path for revocation status must reach the decision point. If data sits in a stale cache, decisions might continue trusting invalidated evidence.

### 5.8. Proportionality and personal data

Select checks commensurate with the action, avoiding collecting sensitive documents you cannot verify. Collecting extra data does not increase assurance if it fails to resolve the missing conclusion.

## 6. Independence: do not count mechanically

### 6.1. Same source does not become multiple methods

Suppose the requester has:

- A new-email confirmation link.
- A code sent to that same new email.
- An invoice downloaded from that email.

These three items are not three independent proofs of authority over the old account. They can all stem from access to a single mailbox.

```mermaid
flowchart LR
    A[Control of one mailbox] --> B[Receive confirmation link]
    A --> C[Receive email code]
    A --> D[Read sent invoice]
    B --> E[Supports only scoped conclusions]
    C --> E
    D --> E
```

Similarly, a password and recovery codes stored inside a compromised mailbox can suffer a single compromise path. The server does not always know where users store secrets; never assume independence where it has not been established.

### 6.2. Recording dependency relationships

Relationships can be stored as:

```text
evidence E1 depends on authenticator K1
evidence E2 depends on recovery_channel M1
evidence E3 was extracted from the same verification_session V1
evidence E4 is a re-submission of the same challenge CH1
```

Multiple submissions of CH1 are one event, not multiple independent verifications. Two results from the same verification session might support different attributes yet still share a common dependency source.

Grouping sources is a policy model, not absolute truth. If dependency relationships are unknown, record `UNKNOWN` and apply cautious handling; never let a frontend-asserted `sourceGroup` field decide independence.

### 6.3. Do not use additive scoring to bypass mandatory gates

A flawed design might assign:

```text
Matching name:        +10
Matching DOB:         +10
Known IP used:        +20
Has invoice photo:    +30
New email confirmed:  +30
Total >= 80: allow email change
```

This score does not represent proof of account authority. Weak, public, or same-source data items were added together into a strong privilege.

If using a risk score, restrict it to its defined role: choosing review branches, tuning controls, or detecting anomalies. Minimum gates for recovery authority, transaction scope, and new-email proof remain mandatory.

## 7. Server-side evidence record design

### 7.1. Separate submitted data from verified results

A helpful design has three layers:

| Layer | Contents | Who may create or modify |
| --- | --- | --- |
| Submission | Requester-submitted data, documents, or challenge responses | Controlled intake channels |
| Verification result | Check outcome, source, scope, timestamp, reason code | Trusted verifier or server service |
| Recovery decision | Policy conclusion based on evidence snapshot | Policy engine or authorized reviewer |

The client must never directly write `verified = true`, `trust = HIGH`, or fabricate lists of proven conclusions.

Intake staff may add notes, yet only an authorized person or system may issue corresponding verification results. Result modifications must retain history; never overwrite silently.

### 7.2. Illustrative result record

```json
{
  "evidenceId": "ev_opaque_random",
  "tenantId": "tenant_4",
  "accountId": "acc_82",
  "caseId": "rc_17",
  "claim": "CONTROL_OF_NEW_EMAIL",
  "method": "EMAIL_CHALLENGE",
  "sourceRef": "challenge_91",
  "candidateRevision": 4,
  "verifiedBy": "email-proof-verifier",
  "verifierVersion": "v3",
  "verifiedAt": "2026-11-23T03:10:00Z",
  "validUntil": "2026-11-23T03:25:00Z",
  "status": "VERIFIED",
  "dependencyRefs": ["email-candidate-4"],
  "accountSecurityVersion": 27,
  "reasonCode": "CHALLENGE_CONSUMED",
  "rawArtifactRef": null
}
```

Timestamps illustrate storage only; real lifetimes must be chosen by policy. This illustrative result proves only control of candidate email revision 4, not account recovery authority.

An authenticator record can be independent of the candidate address, whereas a transaction-consent record must bind to the revision. When changing the address, invalidate the old destination proof and decision; valid, still-scoped identity evidence does not necessarily have to be discarded.

### 7.3. Minimize storing sensitive materials

Prefer storing outcomes and references over copying documents into every table:

- Raw tokens, OTPs, and recovery codes stay out of evidence ledgers and logs.
- Verification records can reference the code-consumption event ID.
- Identity documents, if truly required, reside in a separate encrypted store with access controls.
- User-uploaded content passes through channels enforcing file-type, size, and safe-rendering limits.
- Reviewer screens display only data required for the role.

A document hash helps verify integrity when stored appropriately, yet proves neither document authenticity nor account ownership. Hashing stored alongside a record in a place where an attacker can edit both also does not create a tamper-evident log.

## 8. Collection and verification workflow

### Step 1: Create a restricted-privilege case

The requester enters lookup info. The server identifies the subject via anti-enumeration procedures and creates a time-bounded case.

A recovery session is allowed to continue only operations matching its verified level. It does not gain permission to view private data or alter security settings.

### Step 2: Select policy branch

From server-side account state, determine which methods are established and which branches are eligible. Never let the client select an "account has no MFA" branch via a request field.

Public UIs must not enumerate all phone numbers, backup emails, or recovery contact names before the requester has permission to view them.

### Step 3: Gather evidence via dedicated verifiers

Each method has a corresponding verifier. Verifiers validate protocols and emit scoped outcomes rather than returning a single global boolean for all accounts.

When calling an external provider, the server creates a verification session first and links it to the case. Callbacks must authenticate the origin, prevent replay, and verify the exact session. Never accept an arbitrary `verificationId` from the frontend and treat it as the current case's result.

### Step 4: Record atomically

For single-use secrets, consume the secret and record the verification outcome within the same transaction or a mechanism with equivalent guarantees.

If two cases concurrently submit the same recovery code, at most one case records a valid outcome from that code. Retrying the same operation can return the stored result without creating another consumption.

### Step 5: Verify candidate email

Confirm the new email with a time-limited challenge bound to the exact address and revision. Opening a link via GET must not automatically complete the change; mail scanners can visit links ahead of the user.

When changing the address, revoke prior challenges and destination proofs. Still-valid C2 evidence reduces unnecessary repetition, yet never allows skipping C3 checks for the new address.

### Step 6: Evaluate evidence and conflicts

The policy engine evaluates the entire set of available evidence, not just the latest request outcome. Missing, expired, or unverifiable data must be distinguished from checked-and-failed data.

### Step 7: Issue a bounded decision

The decision must record which action is allowed, on which account, for which email revision, under which policy, and until when.

```mermaid
flowchart TD
    A[Create restricted-privilege case] --> B[Select policy branch]
    B --> C[Collect data and verify]
    C --> D[Record scoped outcome]
    D --> E[Evaluate mandatory conditions]
    E -->|Missing evidence| C
    E -->|Conflict needing handling| F[Hold case and review]
    E -->|Not met| G[Reject per policy]
    E -->|Met| H[Bounded, revision-bound decision]
    H --> I[Re-check and commit]
```

## 9. Gate-based decision policy

### 9.1. Three-state outcomes per condition

Do not force everything into true/false when data is insufficient:

| Outcome | Meaning | Typical handling |
| --- | --- | --- |
| `PASS` | Check ran and met condition | Usable within exact scope |
| `FAIL` | Check ran and did not pass | Reject branch or handle per reason code |
| `UNKNOWN` | Data missing or could not be checked | Collect more, wait for service, or escalate for review |

For instance, an identity verification provider outage yields neither valid proof nor proof of fraud. Yet if that condition is mandatory, commit cannot proceed.

### 9.2. Minimum gates in the illustrative design

1. **Scope:** every decision input belongs to the right tenant, account, and case.
2. **Authority:** an evidence combination matches an approved branch for the account type.
3. **Provenance and dependencies:** outcomes come from trusted verifiers and meet branch independence rules.
4. **Destination:** current candidate email is confirmed.
5. **Intent:** consent binds to the exact change per policy.
6. **Current validity:** evidence has not expired, been revoked, or been superseded.
7. **Case status:** no valid holds, unresolved disputes, or security changes invalidating old decisions.
8. **Commit conditions:** any waiting period elapsed, email satisfies uniqueness constraints, and session controls are ready.

No gate may be replaced by "staff felt the story made sense."

### 9.3. Illustrative decision table

| Available evidence | Reasonable decision |
| --- | --- |
| Only new email confirmed | Insufficient recovery authority; require C2 evidence per supported branch |
| Authenticator outcome satisfies change branch, but new email unconfirmed | Await candidate email proof |
| One valid recovery code, but branch requires additional combination | Continue collecting missing parts; do not lower requirements |
| Sufficient policy combination, exact-revision email proof, no hold | Eligible to issue bounded decision |
| Sufficient evidence, yet credible compromise signals appear | Hold or escalate for review based on severity; do not commit |
| Only name, invoices, IP, and screenshots | Assists investigation, insufficient authority evidence |
| No supported method and no identity link for re-verification | Do not self-grant authority; guide to support path or close per policy |

These rows illustrate conditional reasoning, not a rule that any one evidence type suffices for all accounts.

### 9.4. Evaluation pseudocode

```text
evaluateEmailRecovery(caseId, trustedServerContext):

    snapshot = loadCaseAccountEvidenceAndPolicy(caseId)

    requireCallerMayEvaluate(trustedServerContext, snapshot)
    requireScopeMatches(snapshot)

    if snapshot.caseClosedOrExpired:
        return REJECT("CASE_NOT_ACTIVE")

    if snapshot.hasAuthoritativeHold:
        return HOLD("SECURITY_HOLD")

    evidence = selectVerifiedResults(snapshot)
    evidence = excludeExpiredRevokedOrSuperseded(evidence)
    evidence = verifyCurrentBindings(evidence, snapshot)

    branch = selectApprovedBranch(snapshot.account, snapshot.policy)

    authority = branch.evaluateAccountAuthority(evidence)
    dependencies = branch.evaluateDependencies(evidence)
    destination = evaluateCurrentEmailCandidate(evidence, snapshot)
    consent = evaluateTransactionConsent(evidence, snapshot)

    if anyRequiredConditionIsFail:
        return REJECT_OR_REVIEW(reasonCodes)

    if anyRequiredConditionIsUnknown:
        return NEED_MORE_EVIDENCE_OR_WAIT(reasonCodes)

    if not branch.riskConditionsSatisfied(snapshot.risk):
        return HOLD_OR_REVIEW("RISK_POLICY")

    return createBoundDecision(
        allowedAction = RECOVER_EMAIL,
        caseId = snapshot.caseId,
        accountId = snapshot.accountId,
        candidateRevision = snapshot.candidateRevision,
        evidenceRefs = exactResultsUsed,
        evidenceRevision = snapshot.evidenceRevision,
        expectedSecurityVersion = snapshot.accountSecurityVersion,
        policyVersion = snapshot.policyVersion,
        expiresAt = boundedDecisionExpiry
    )
```

Checking functions are the server's responsibility. Never turn this pseudocode into an API accepting client-asserted `snapshot`, `risk`, or `evidence`.

## 10. Missing evidence, conflicting evidence, and waiting periods

### 10.1. Missing evidence

Missing evidence means the case is not yet eligible—not that the user is fraudulent.

Example message:

> We do not yet have sufficient evidence to make this change. You may continue using an established recovery method or the provided support workflow.

Do not publicly disclose that the account has a specific lock type, reviewer names, fraud detection thresholds, or the full list of recovery channels.

### 10.2. Conflicting evidence

Several conflicts need classification:

- An authenticated account owner reports they did not request the email change.
- A recovery code is valid, yet belongs to a superseded set.
- A provider result reports verified, yet the callback points to a different verification session.
- A new email was just confirmed, yet the revision changed.
- An authority-proving source was just added via a session under investigation.

Never resolve these cases by "majority vote." One substantiated hold can block commit even if many supporting signals look fine.

Similarly, never let any anonymous report permanently lock an account. Authority to place holds, hold durations, and dispute resolution workflows must be defined separately to prevent abuse.

### 10.3. Waiting periods are solely an additional control

Waiting 24 or 72 hours does not turn an unauthorized case into an authorized one. Waiting periods only provide time for alerting, review, or curbing certain attacks by design.

If nobody objects, the system only knows no objection was received. The user might have lost the old email, alerts might be filtered, or an attacker might control that channel.

When a wait exceeds proof validity, re-confirm stale evidence before committing. Do not silently extend every result simply because the case sat in a queue.

## 11. Support roles and manual checks

OWASP notes that changing authentication factors must be protected as a high-risk action and should not rely solely on an active session. In staff-assisted workflows, processes must also prevent turning support into a bypass around these controls. [OWASP Multifactor Authentication Cheat Sheet, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

In the illustrative design, reviewers work on a structured evidence case:

- Clearly see which conclusions are verified and which remain missing.
- Provide a reason code per decision, not merely a "verified" note.
- Never ask users to read passwords, OTPs, recovery codes, or private keys.
- Never add a recovery method themselves and use that method to approve the case.
- Never alter account IDs, candidate emails, or verifier outcomes by directly editing the database.
- Never self-approve beyond their role's authority scope.

For privileged accounts or exceptions, products can require two independent approvers, restrict operational scopes, and store separate audit trails. Two people reading the same fake dataset do not create two identity proofs; dual control primarily reduces abuse of privilege and process bypasses.

When exceptions exist, design them as an explicit policy branch with clear authority, conditions, and audit. An unrestricted "force approve" button becomes the weakest practical recovery path.

Voice recognition by gut feel, urgent stories, or pressure from someone claiming to be a manager do not replace verification. When verifying organization admins, use established admin channels and verify the exact tenant, role, active status, and authority to act.

## 12. Data protection, anti-abuse, and logging

### 12.1. Data minimization

Before requesting a document, answer:

1. Which conclusion does the document support?
2. Is there a trustworthy source to match it against?
3. Is there a lower-data method that meets the goal?
4. Who may view it, where is it stored, and until when?

Never use document collection as a stalling tactic when the product lacks the capability to verify them. Nor should photos, call recordings, or documents be copied into tickets and debug logs.

### 12.2. Permissions and traceability

Separate rights to read raw documents, view outcomes, issue decisions, and commit. Access to sensitive documents should be logged.

Illustrative events:

```text
RECOVERY_EVIDENCE_SUBMITTED
RECOVERY_EVIDENCE_VERIFIED
RECOVERY_EVIDENCE_REJECTED
RECOVERY_EVIDENCE_REVOKED
RECOVERY_HOLD_PLACED
RECOVERY_DECISION_CREATED
RECOVERY_DECISION_INVALIDATED
EMAIL_RECOVERY_COMMITTED
```

Each event can contain case ID, evidence ID, conclusion type, verifier or reviewer, policy version, and reason code. Never log OTP values, raw tokens, cookies, passwords, or document contents in those fields.

Retention periods for raw documents and decision evidence can differ. When purging raw documents per policy, reflect that state in the reference rather than letting reviewers think they can still re-inspect the document.

### 12.3. Throttling abusive operations

Apply rate limits to case creation, challenge issuance, code submission, document uploads, and review requests. Limits should be multi-dimensional to curb IP rotation or creating multiple cases to evade controls.

For wrong codes, persist failure counters even when the request is rejected. Avoid rolling back the counter when throwing an exception. Resending challenges must not reset the account's or case's entire guessing budget.

Never lock the victim's normal login solely due to numerous anonymous recovery requests. Throttling an abusive source and holding an account due to credible compromise indicators are two distinct decisions.

## 13. Pre-commit re-checks and session controls

### 13.1. Approval decisions can also become stale

Between approval and commit, the following may occur:

- The user changes the candidate email.
- An authenticator used as evidence is revoked.
- A recovery contact is deemed untrustworthy.
- The account is security-locked via an authoritative process.
- A competing case finishes first.
- Policy is updated in a way that disallows the old decision.
- Email proof or transaction consent expires.

Therefore, commit does not check merely an `approved = true` flag.

Versioning can track the account, evidence set, and candidate address. When versions change, evaluate impact or refresh the decision; never copy current versions onto an old approval to ignore a conflict.

### 13.2. Illustrative transaction

```text
BEGIN

Lock account, case, and decision in consistent order

Check:
    case and decision unused, unexpired
    allowed_action == RECOVER_EMAIL
    tenant/account/case match
    candidate_revision still matches
    account_security_version matches
    evidence_revision has not changed beyond allowed scope
    source results remain valid
    no valid hold exists
    email satisfies uniqueness constraint
    waiting and risk conditions remain satisfied

Update active email
Increment security version and session version per design
Mark decision used and case completed
Revoke related recovery capabilities
Write events and notification/revocation jobs via outbox

COMMIT
```

If calling external services to check evidence status, do not hold database locks indefinitely across network calls. Use time-bounded snapshots or protocols, revocation mechanisms, and version checks. When current status of a mandatory source cannot be determined, never treat a failed check as success.

### 13.3. A new email does not automatically create a login session

A recovery session holds authority solely for its granted tasks. A successful email proof or a decision awaiting commit must never auto-upgrade to a full-privilege session.

Upon completion, apply policy to old sessions, refresh tokens, competing recovery requests, and remaining reset links. If compromise is suspected, merely changing the email while leaving attacker sessions active fails to restore real control.

If access tokens are verified offline, updating a database column does not instantaneously invalidate tokens. Know the session-version checking, revocation, or expiration-latency mechanisms the system actually supports.

Authority to switch email also does not imply permission to delete MFA, enroll a new passkey, or alter recovery contacts. If the case needs those actions, each action must sit within approved scope with corresponding conditions.

## 14. End-to-end examples

### 14.1. Pre-established evidence remains

Minh lost access to his old email. His account has an authentication method and recovery channel set up before the incident.

| Time | Event | Evidence significance |
| --- | --- | --- |
| Before incident | Method K1 enrolled via valid flow | Trustworthy historical link, still requires fresh check |
| Open case | Server creates `rc_17`, records security version 27 | Establishes transaction scope |
| Gather evidence | Minh completes combination required by policy branch | Creates time-limited C2 result for case |
| Pick destination | Minh proposes candidate email revision 4 | Active email unchanged |
| Confirm destination | Presents exact challenge of revision 4 | Creates C3, does not recreate C2 |
| Consent | Minh agrees to exact change via protected flow | Records C4 |
| Decision | Mandatory gates satisfied | Creates decision bound to evidence refs and revision |
| Commit | Re-checks succeed | Switches email, applies session policy, and notifies |

If Minh changes the email to revision 5 after the decision step, revision 4 proof and the old decision can no longer apply to the new address. Destination-independent authority verification results can be kept if still eligible; the system must still confirm the new email and re-evaluate the decision.

### 14.2. Evidence created after session hijack

A stolen session adds secondary email E2. Afterward, the session holder claims loss of the primary email and submits the code received at E2.

The right code proves current control of E2. It does not resolve whether E2 was set up by an authorized party or by the session hijacker.

The case needs to inspect E2's addition history, the authentication source of that addition, compromise signs, and other independent evidence. Never treat E2's "verified" label as enough to ignore that history.

### 14.3. Abundant data, yet insufficient link strength

Someone provides name, birth date, invoice photo, old address, and a verified new email. The account is pseudonymous and has never had a trustworthy real-world identity link.

Those data points can assist investigation, yet do not create a re-verification path. Without a supported recovery method meeting policy, the case cannot be approved yet. Do not solve missing evidence by asking more public-data questions.

### 14.4. Legitimate account owners still need suitable support paths

Users may switch devices, travel abroad, use new networks, or lack documents requested by an optional workflow. These changes do not prove fraud.

Good design provides approved branches, clear instructions, and bounded review capabilities. The goal is creating a viable recovery path within assurance bounds, not turning every unusual signal into an absolute denial.

## 15. Scenarios to verify during implementation

| Scenario | Expected outcome |
| --- | --- |
| Client sends `verified = true` with new email | Does not create server-side verification result |
| Has new-email proof without C2 | Does not grant authority to change account email |
| Two codes sent to the same mailbox | Never counted as two independent methods |
| Valid callback belonging to a different verification session | Not attached to current case |
| Replayed callback | Does not create extra evidence or new authority |
| Same recovery code submitted across two cases concurrently | At most one case gets a valid outcome from that code |
| Code consumed, exact case's result remains valid | Result usable per policy without re-entering code |
| Result expires while awaiting reviewer | Does not commit using expired result |
| Candidate address changed after confirmation | Old destination proof and decision lose validity |
| Identity result exists but cannot bind to account | Does not treat C2 as met |
| Evidence source just revoked | Dependent decision re-evaluated or invalidated |
| Reviewer attempts approval outside role scope | Blocked and audited |
| Multiple weak data points summed to high risk score | Cannot bypass mandatory authority evidence gates |
| External verification service unreachable | Keep insufficient or waiting state, never auto-PASS |
| Anonymous report raises dispute | Does not auto-lock permanently; check authority and hold conditions |
| Security version changes before commit | Conflict detected and re-evaluated |
| Commit succeeds while response lost | Retry returns stored outcome, does not switch twice |
| Inspecting logs and tickets | Contains no raw codes, cookies, or sensitive docs outside permitted places |
| Email recovery finished while old session persists | Actual revocation policy must execute, not just reflect in UI |

A compliant evidence case must answer: **which conclusions were proven, by which method, from which source, for which account and transaction, valid until when, and what will invalidate those results**. Recovery decisions may only be used within the bounds of those answers and must be re-checked before altering access rights.
