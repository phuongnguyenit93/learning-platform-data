# Device recovery evidence — Evidence for recovery after device loss

## 1. What must be proven when a device is lost?

In the **Device Loss Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, losing a phone, laptop, or security key can cause users to lose authentication methods. The system must give the account owner a path back, while preventing someone else from using an "I lost my device" story to replace MFA, passkeys, or recovery channels.

**Device recovery evidence** consists of the facts, verification results, and authentication proofs used to decide what a requester is permitted to do in a lost-device recovery case. Evidence value depends on provenance, established relationship to the account, freshness, integrity, and the privilege scope under evaluation.

Three questions must be kept separate:

| Question | Example related info | Why keep separate? |
| --- | --- | --- |
| Does the caller have authority over the old account? | Bound authenticator, valid recovery code, or designed verification workflow | This is the basis for transferring account management authority |
| Does the caller hold the new device or address? | Completing new key registration, receiving code at new number | This does not yet connect them to the old account |
| Does the new device have policy-compliant attributes? | Platform check or attestation results when needed | Device attributes do not prove the account owner's identity |

For example, someone presents a receipt for buying a new phone and verifies a new email. They may genuinely own that phone and email, yet still have not proven authority to replace passkeys on Lan's account.

A thick stack of documents does not automatically make strong evidence. What is needed is a verifiable chain of links: the requesting subject, the specific account, established methods, and the authorized action.

OWASP recommends passkey account recovery rely on another registered method, separately protected recovery codes, or risk-appropriate identity workflows, rather than letting a weak recovery path silently bypass strong authentication policy. [OWASP — Account Recovery and Bootstrap](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html#account-recovery-and-bootstrap).

## 2. Which action does the evidence suffice for?

There should not be a single `identityVerified=true` flag shared across all sensitive operations. Reporting loss, suspending a device, and binding a new authenticator have different impact levels.

| Action | What must be proven per policy | Boundaries to preserve |
| --- | --- | --- |
| Recording an unverified loss report | There is a report needing handling and anti-abuse | Do not immediately disclose configuration or alter the account |
| Suspending an object reported compromised | Requester has protective authority for that scope at a policy-accepted level | Does not auto-grant login or change recovery addresses |
| Binding a replacement authenticator | Account management authority and registering the right new credential | Do not use loss-report authority alone to replace MFA |
| Switching recovery email or number | Channel-switching authority and control of new destination | Verifying new destination does not replace old-account evidence |
| Issuing a full session | Satisfied post-recovery authentication flow and related conditions | Narrow recovery grants do not automatically become full sessions |
| Lifting post-incident restrictions | Protective conditions and additional evidence completed | Passage of time does not automatically prove the account safe |

A product may accept lighter evidence for protective suspension than for binding a new credential. Policy must state this distinction explicitly along with the disruption tradeoff for legitimate users.

### Does another valid authenticator remain or are all lost?

If the user still has a bound method meeting the operation's requirements, they can re-authenticate and manage credentials. There is no need to simulate losing all factors merely because the commonly used phone is gone.

If no qualifying method remains, a recovery flow is needed with evidence types the product designed and accepts. Do not lower the bar to a public-knowledge question or a new address merely because the operation is urgent.

NIST SP 800-63B-4 differentiates recovery requirements by assurance level and established identity relationship. Identity re-verification must match an account previously identity-proofed; an account lacking that relationship cannot acquire reproofing grounds solely from newly submitted documents. [NIST — Recovery Requirements by IAL/AAL](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery-requirements-by-ialaal).

Examples in this lesson are application design models, not claims that any arbitrary evidence set satisfies all NIST assurance levels.

## 3. Classifying evidence by what it truly supports

### 3.1. Evidence with an existing account relationship

| Evidence type | Potential value | Conditions and limits |
| --- | --- | --- |
| Previously bound other authenticator | Proves control of a method linked to the account | Must remain valid, meet policy, and lie outside the compromise scope under review |
| Previously issued recovery code | Proves possession of an account recovery secret | Verify safely, single-use, attempt limits, and assess risk of codes residing on lost device |
| Code sent via established recovery channel | Proves ability to receive at that channel during verification | Channel may be compromised; not independent if on the lost device |
| Established recovery contact | Assists per designed relationship and protocol | Someone called claiming to be a colleague does not create a valid recovery contact |
| Identity re-verification with prior match | Connects current subject to identity relationship bound to account | Used only where product has matching workflow and reference data |

Being "previously bound" does not mean evidence is always trustworthy. A credential may have just been suspended; an email may have been changed in a compromised session; recovery codes may have been exposed.

It is necessary to know when the relationship was established, via which flow, by which privilege, and whether any security events affected it afterwards.

### 3.2. Corroborative data, insufficient alone to grant privileges

| Data | What can it support? | Why is it insufficient for account recovery? |
| --- | --- | --- |
| Familiar IP, location, browser, or fingerprint | Assessing anomaly level and selecting check steps | Can be shared, changed, simulated, or travel with a stolen session |
| Old session on another machine | Provides context and an existing auth level | May be compromised; freshness and auth level may be insufficient for MFA change |
| Serial, IMEI, or device name | Cross-checking inventory or support info | Can be known, photographed, or re-presented; does not prove application account authority |
| Device purchase receipt | Supports purchase/sale relationship of hardware | Device buyer is not necessarily the owner of the account requesting recovery |
| Screenshot of signed-in screen | Provides context for investigation | May be old, edited, or taken from a compromised device |
| Transaction history or profile info | Supports cross-checking in designed workflows | May have been exposed, sitting in email, or known by others |
| Verifying a new phone or email | Checks reception capability at the new destination | New destination lacks a trusted relationship to the old account |

Do not turn corroborative data into secret questions that can be guessed endlessly. Knowing a date of birth, address, or manager's name should not create a path to replace MFA merely via support chat.

Many accurate facts can still come from the same compromised mailbox. Answer accuracy does not prove independence or legitimate provenance.

### 3.3. New device attestation is not proof of owning the old account

Attestation can support checking authenticator provenance or attributes in systems with matching requirements. It does not say the person registering this device owns any given account.

A genuine, untampered device can still be owned by an attacker. When binding a new passkey, both an authorized account context and valid credential registration results are required.

OWASP recommends minimizing attestation in public applications when no documented requirement exists, while noting its limits. Do not use a client "trusted device" label in place of account evidence checks. [OWASP — Minimize Attestation](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html#minimize-attestation).

## 4. Independence matters more than quantity of evidence

### 4.1. Identifying shared compromise sources

Suppose the lost phone holds:

- SIM receiving SMS.
- Signed-in recovery mailbox.
- TOTP app.
- Recovery code screenshot.
- Passkey sync account.

Whoever holds the phone and bypasses the lock screen may access many items at once. Obtaining SMS, email, and recovery codes from that same environment does not necessarily create three independent layers of assurance.

Dependency relationships can be modeled:

```mermaid
flowchart TD
    A[Lost phone or compromised platform account] --> B[SMS or SIM]
    A --> C[Open mailbox]
    A --> D[Photo library holding recovery codes]
    A --> E[App or sync store]
    B --> F[Evidence presented in case]
    C --> F
    D --> F
    E --> F
    G[Separately held backup key still valid] --> H[Different verification source]
```

The diagram illustrates a possibility, not a claim that every phone exposes every secret. Configuration, lock protection, platform accounts, and actual incident details must be assessed.

### 4.2. "Different channel" does not guarantee "different source"

SMS and email use different protocols yet can both be read on the lost device. Two different recovery codes can be captured in the same photo. A passkey on a laptop and a phone can be synced copies recognized by the service as the same credential.

Therefore, evidence sets must store or derive dependency groups aligned with the threat model. Do not award duplicate credit for manifestations of the same secret.

If a credential was suspended during an incident, its copy on another machine must not automatically become "independent" evidence to bypass the suspended state. A policy-accepted method or branch is required.

### 4.3. Unknown storage location does not mean proven independent

The system does not always know where recovery codes are stored or whether an email remains open on the lost phone. Represent unknown status and decide according to risk, rather than automatically setting `independent=true`.

Users can be asked for details needed for assessment, yet self-reported answers must have provenance distinguished from technical check results. Decision-supporting statements do not automatically carry the same weight as verified cryptographic evidence.

## 5. Checking quality of each piece of evidence

Evidence must answer more questions than "does the content match?".

| Attribute | Questions to verify |
| --- | --- |
| Provenance | Who issued it, who collected it, and by what mechanism? |
| Account linkage | Which account does the evidence connect to, via which established relationship? |
| Integrity | Was data altered, forged, or substituted along the processing path? |
| Freshness | Does it prove a current action or only a past event? |
| Validity | Is the credential, code, or source relationship still accepted? |
| Scope | Which case, action, and change target is it meant for? |
| Anti-reuse | Can an already-used result be re-presented elsewhere? |
| Independence | Does it share a compromise source with the remaining evidence? |

### 5.1. Provenance and integrity

A digitally signed assertion must be verified via protocol mechanisms: trusted issuer, matching key, recipient, challenge, and account relationship. Checking only "has signature" is insufficient.

A `verified=true` value sent by the frontend is not a verification outcome. Callbacks from service providers must also be authenticated and mapped to an existing transaction; do not let arbitrary requests self-report that the user passed checks.

For uploaded documents or images, hashes can prove the file did not change after intake. Hashes do not prove the original content is genuine, that the sender had authority to use it, or that the document belongs to the right account.

Keep self-reported data, cross-checked data, and reviewer conclusions distinct. Do not merge them into the same field such that downstream systems interpret claims as verification results.

### 5.2. Binding to the right account and the right case

A valid proof for account X must not be usable to recover account Y. Account ID in a request is data to verify, not a source of authorization.

Challenges should bind at least account, case, action type, expiration, and an unpredictable nonce. If the action is binding a replacement authenticator, authorization evidence must be bound to the new credential registration workflow of that exact account.

Proving possession of the new key and proving authority to bind the new key are two separate outcomes. The system must connect them in the same authorization context, preventing swapping the public key or target after the user approved different details.

A verification result from an external service needs a matching subject or comparison relationship. Do not compare email strings alone to allow account merging or privilege transfer.

### 5.3. Freshness and compromise windows

A screenshot of signing in last week is only historical information. A session created before losing the phone can still be used by whoever holds the device today.

Record the verification execution time from an authoritative source, acceptance expiry, and related security versions. Client-declared timestamps do not suffice to prove evidence is fresh.

Re-authentication may be required when the decision step occurs after a waiting period or when new risk events appear. Do not use a revoked verification to complete recovery merely because the case remains open.

Case lifetime, challenge TTL, and evidence freshness are distinct intervals. A case may remain valid while a verification token has expired and needs proper re-issuance.

### 5.4. Anti-reuse and context substitution

Single-use recovery codes or grants must be consumed under concurrency control. Two concurrent requests must not both receive two new privileges from one secret designated single-use.

Do not accept an old case's token for a new case, a loss-report token for MFA-binding actions, or a new-number verification token for changing recovery email.

If the user changes the new target or method mid-flow, determine what must be re-verified. Do not keep all evidence for device A and swap the reference to device B right before commit.

Replay protection is not just adding TTL. An unexpired token can still be reused multiple times without consumption state or corresponding anti-repeat mechanisms.

### 5.5. Validity and conflicting data

A credential with a valid signature that was suspended must not be treated as normal active evidence. A verified address recently identified as compromised must be evaluated under the new security state.

Conflicts do not always prove fraud. A legitimate user may use a new device or different network because the old machine is lost. Those signals can lead to extra steps or review, rather than an automatic permanent rejection.

If a verification source is unavailable, represent `UNAVAILABLE` or `PENDING`. Do not turn technical errors into `VALID`, nor treat missing data as proof the user satisfied requirements.

## 6. Evidence collection and evaluation workflow

An illustrative flow:

```mermaid
flowchart TD
    A[Intake request; anti-enumeration and anti-abuse] --> B[Identify account and action in authorized context]
    B --> C[Select policy-supported evidence branch]
    C --> D[Issue challenge or appropriate instructions]
    D --> E[Verify provenance, account, freshness, and validity]
    E --> F[Assess dependency groups and compromise scope]
    F --> G{Mandatory criteria met for action?}
    G -- No --> H[Supplement evidence, hold case, or reject with guidance]
    G -- Yes --> I[Record scoped, time-bounded decision]
    I --> J[Issue narrow recovery grant or execute permitted action]
    J --> K[Re-check before commit; consume single-use evidence]
    K --> L[Notify and audit per policy]
```

Do not ask users to upload every document before knowing which types can support the branch under consideration. Collecting excessive irrelevant data both increases exposure and fails to help decisions.

Sensitive evidence such as recovery codes must be submitted to official verification endpoints, not via messages to staff. Staff view verification status and necessary metadata, without needing to know raw secrets.

### Outcomes to distinguish

- `VALID_FOR_SCOPE`: verified and usable within a specific scope.
- `INVALID`: verification check determined criteria were not met.
- `EXPIRED`: acceptance window elapsed.
- `REVOKED_OR_COMPROMISED`: source or evidence is no longer trusted for the action.
- `PENDING`: verification not yet completed.
- `UNAVAILABLE`: unable to obtain result due to technical or source conditions.
- `CORROBORATIVE_ONLY`: supports cross-checking or risk only, insufficient alone to grant privilege.

These are illustrative design labels. Systems should not collapse all states into a boolean and let technical errors pass through as success.

Evidence may be valid for reporting loss yet invalid for binding a new passkey. Verification results should travel with scope so downstream services do not interpret them more broadly.

## 7. Decision policy cannot be mere score addition

### 7.1. Define mandatory conditions before applying risk signals

A weak model adds 10 points for familiar IP, 20 for receipt, and 30 for screenshot; reaching 60 points allows replacing MFA. An attacker can gather many weak facts without controlling any bound method.

A structured policy should state:

1. Action and account scope requiring authorization.
2. Which evidence branches are accepted for that account type.
3. Mandatory conditions within each branch.
4. Dependencies or compromise events that disqualify a branch.
5. Expiration, final verification step, and post-recovery restrictions.
6. When to escalate to support or close for insufficient grounds.

Risk signals can raise requirements, route to review, or flag conflicts. Low risk scores should not erase a mandatory authentication condition.

### 7.2. Example policy branches for a hypothetical application

| Branch | Conditions that must be designed and met | Privilege that may be granted |
| --- | --- | --- |
| Suitable independent authenticator remains | Bound method, valid, meets auth level and action | Manage credentials within approved scope |
| Use established recovery evidence set | Recovery methods and required combination for account type all pass; do not depend on compromised sources per assessment | Narrow recovery grant for setting up replacement factors |
| Identity re-verification | Established identity relationship and suitable matching workflow exist | Decision per approved workflow and scope |
| Only corroborative data available | Does not yet satisfy an authorization branch | Guidance or further review, do not bind new authenticator |

The table does not state that one recovery code or one email always suffices for every account. Evidence combinations must be pre-defined according to assurance level, risk, and actual recovery design.

If the product has obligations under a specific standard, map policy to corresponding requirements rather than treating examples here as a complete configuration.

### 7.3. Manual review must also have verifiable criteria

Support staff can resolve conflicts and exceptions, yet "spoke to them and seemed trustworthy" must not become substitute evidence.

A manual decision must record checked sources, checks performed, outcomes, privilege scope, approver, and exception reason. For sensitive cases, organizations may require a second approver per policy.

Do not use pressure like "executive needs it urgently" or "long-time customer" to skip mandatory conditions. Exceptions also require an authorization path and accountability.

When evidence is insufficient, provide alternative branches or explain next steps within limits that do not expose the account. A rejection notice should not include a checklist of secrets the attacker still needs to guess.

### 7.4. Waiting periods assist detection, not create evidence

Waiting periods can help the legitimate owner receive alerts and react to unfamiliar requests. Yet someone lacking sufficient grounds does not become the account owner merely by waiting out a timer.

Unanswered notifications are also not proof of approval. The legitimate owner may have lost the very device or channel receiving alerts.

If a new report arrives while waiting, re-evaluate evidence and scope. Do not finalize under an old decision whose validity conditions were lost.

## 8. Storing evidence sufficiently for audit while limiting sensitive data

An assessment record may include:

```text
EvidenceAssessment
  evidenceId, caseId, accountId
  evidenceType, sourceRef, establishedRelationshipRef
  collectionMethod, collectedAt, verifiedAt, validUntil
  verificationResult, verifierRef
  sourceSecurityVersion, dependenceGroupRef
  allowedScope, consumedAt
  protectedArtifactRef, retentionClass
```

This is a logical model. Not every evidence type has every field; unknowns must be represented explicitly, avoiding fake values to pass checks.

### Do not store raw secrets in support records

Recovery code verification results should reference internal code IDs and consumption time, without saving plaintext codes in the case. Similarly, do not request or store private keys, TOTP seeds, passwords, or OTPs in staff notes.

For secret tokens or codes, storage must suit entropy and offline-guessing risk. "Hashed" is not automatically sufficient if the secret is very short and lacks required additional protections.

Identity documents, images, and biometric data should be collected only when the workflow branch genuinely requires them and has appropriate handling. Do not use "just in case later" as a reason to keep all files by default.

### Separating artifacts from decision state

Documents can reside in a protected store while the orchestration system uses references and verification results. Control viewing permissions, retention periods, downloads, and access history per need.

Audit trails should explain decisions without turning logs into a replica store of all sensitive data. When artifact retention expires, still keep permitted metadata needed to understand decisions per policy.

Encryption at rest does not replace authorization. A staff member authorized to coordinate a case does not necessarily need to view full raw documents or data belonging to other cases.

System hashes and timestamps protect the post-intake chain of custody; they do not replace verifying the provenance and authenticity of information inside the artifact.

## 9. From verification results to bounded recovery privileges

### 9.1. Verification results are not arbitrary operation privileges

A verification service may say "code was presented correctly and consumed." The decision system must still verify which account, which case, which evidence combination, and which action that code belongs to.

Three records can be separated:

```text
VerifiedEvidence
  Checked evidence, provenance, and usage limits

RecoveryDecision
  Policy, evidence set, scope, and conclusion at a point in time

RecoveryGrant
  Narrow privilege to execute a specific action, time-limited and anti-reuse
```

Such separation prevents an OTP verification endpoint from automatically creating a full session or a support result from being reused to change multiple unapproved methods.

Single-use recovery codes should be consumed at the verification step in an appropriate transaction. That verification result can be referenced inside the exact bound case and decision; do not force the user to present the same consumed code again to finalize.

Conversely, a result reserved for one decision must not be multiplied into several independent grants. Usage of evidence results must be controlled separately.

### 9.2. Issuing grants from server-side decisions

The pseudocode below illustrates evaluation and authorization, not a ready-to-run recovery library:

```text
issueRecoveryGrant(caseId, action, evidenceRefs, idempotencyKey):
    verifiedResults = loadTrustedVerificationResults(evidenceRefs)

    begin transaction
    recoveryCase = lockCaseAndAccountInConsistentOrder(caseId)

    existing = findIdempotentDecision(recoveryCase, idempotencyKey)
    if existing exists:
        requireSameDecisionPayload(existing, action, evidenceRefs)
        return existing.reference

    requireCaseAllowsEvaluation(recoveryCase)
    evidence = lockAndResolveEvidenceForThisCase(verifiedResults)
    now = authoritativeServerTime()

    requireEvidenceMatchesAccountAndCase(evidence, recoveryCase)
    requireEvidenceFreshAndSourcesValid(evidence, now)
    dependencies = resolveKnownDependenceGroups(evidence, recoveryCase)

    decision = evaluateMandatoryPolicy(
        recoveryCase, action, evidence, dependencies
    )

    if decision is not APPROVED:
        saveDecisionAndNextStep(recoveryCase, decision)
        commit
        return decision.publicNextStep

    decisionId = createScopedDecision(recoveryCase, action, evidence)
    reserveEvidenceUsesForDecision(evidence, decisionId)
    grant = createSingleUseScopedGrant(decisionId, action, now)
    saveIdempotentDecision(idempotencyKey, decisionId)
    appendAuditAndNotificationEvents(recoveryCase, decisionId)

    commit
    return secureGrantDeliveryReference(grant)
```

Exit branches must release transactions per the program's mechanism. Time-consuming verification steps or provider calls should be orchestrated separately; do not hold database locks while waiting on a support call or long document check.

`loadTrustedVerificationResults` does not trust arbitrary JSON from the client. Data must come from authoritative records or verified protocol outcomes, with matching provenance and expiration.

`reserveEvidenceUsesForDecision` must prevent two workers from simultaneously using one limited result to create two new decisions. Idempotency must distinguish request content; same key with a different action or evidence set must not be treated as an equivalent retry.

Grants must be protected in storage and delivery to the authorized subject. They authorize only the approved action, such as completing authenticator registration for one account and case; they do not grant case-viewing rights or changing all recovery channels.

### 9.3. Re-checking at execution time

Before using a grant to bind a new credential, the system must verify:

1. Grant matches account, case, action, and is neither expired nor consumed.
2. Decision has not been canceled, held, or disqualified by a new security event.
3. Evidence reserved for the decision still satisfies policy, including revoked or compromised sources.
4. New credential registration result is verified for the right challenge, context, and account.
5. Credential binding, grant consumption, and result recording execute consistently.

A new session or subsequent recovery-change action requires its own policy. Do not let `grant.action = ENROLL_REPLACEMENT_AUTHENTICATOR` be interpreted by another endpoint as unlimited login authority.

### 9.4. Handling races and external sources

Suppose evidence was evaluated valid at 10:00, yet its source was revoked at 10:01. A worker at 10:05 must not finalize based on a stale `approved=true` flag while ignoring the related security version.

Within the same data domain, locks or conditional updates on versions coordinate decision and revocation paths. In distributed systems, define authoritative state sources, verification result lifetimes, and acceptable latency bounds.

If external sources do not support instant status checks, do not claim the system eliminated that window entirely. Choose risk-appropriate policies, possibly holding the case or requiring fresh verification when needed.

Retries must not revive expired grants or ignore recorded compromise reports. Policy version changes also need clear rules for pending decisions.

## 10. Example evaluations of three evidence sets

### 10.1. Registered backup security key remains

Lan loses her usual phone yet still has a separately kept security key. The key was previously bound to the account and has not been suspended.

The system issues a challenge bound to account, case, and credential-management operation. Lan completes authentication; the server checks protocol outcome, credential state, and required assurance level.

If that method satisfies policy, the system can grant narrow authority to bind replacement methods. New-phone purchase receipts or old IPs need not become artificial barriers when serving no practical requirement.

However, this success does not automatically prove all privileges on the lost phone were revoked. Protecting affected sessions, tokens, and credentials is a separate track of the case.

### 10.2. SMS, email, and recovery code photo on the same lost device

Someone presents an SMS code, an email link, and a recovery code taken from a photo library. All three can be accessed from the lost device out of control.

| Check outcome | Permitted conclusion |
| --- | --- |
| SMS code correct | Presenter received the code at that channel in the transaction |
| Email token correct | Presenter can access links at that channel |
| Recovery code correct | Presenter knows an issued recovery secret |
| All three share a compromised dependency source | Do not automatically treat as three independent sources |
| Does not meet an accepted policy branch | Do not yet grant authority to bind new authenticators |

Every check can succeed technically while the overall decision still holds for further verification. Individual material validity does not erase dependency relationships.

The system should follow designed recovery branches. Do not spontaneously ask three public questions to "make up points" or drag out wait times and consider grounds sufficient.

### 10.3. Receipt, serial, and ID documents on a non-identity-proofed account

The requester has a laptop receipt and knows the serial matching previously stored support info. They also submit personal ID documents, yet the account was originally created only with a username and email.

The receipt and serial can support that they bought or know the device. ID documents, even if genuine, do not establish a relationship to an account never bound to that identity.

Staff must use grounded recovery branches of the product and record corroborative data accurately. Do not conclude "valid ID so allow changing this username's email."

If the app had a previously established identity workflow, matching must go through the appropriate workflow and check consistency with prior relationships. Do not use string name matching as the sole verification.

These examples illustrate two different mistakes: lowering standards when users have many weak documents, and collecting unnecessary documents when an independent policy-compliant method already exists.

## 11. Decision trails, responses, and observability

### 11.1. Explain why authority was granted

A decision record should allow authorized reviewers to inspect:

- Which action was evaluated and which account scope.
- Which policy branch, version, and mandatory criteria were used.
- Related evidence references and verification outcomes.
- Known dependencies, unknowns, and risks leading to extra steps.
- Person or service reaching the conclusion, expiration, and invalidation conditions.
- Which grant was issued, what action it served, and commit outcome.

Do not store vague conclusions like "enough points" lacking satisfied criteria. When manual review occurs, actual checks performed and exception reasons must be known.

Audits should distinguish "evidence accepted" from "new authenticator active." An unused grant does not prove the user restored login.

### 11.2. Responses must not disclose recovery configuration

Before account-viewing authority exists, do not return a complete list of bound methods, trailing digits of every channel, or evidence types the system is waiting for the caller to guess.

After verifying sufficient scope, guidance must be concrete so the user knows the next step. If criteria are unmet, state that another registered method or appropriate support branch is needed, rather than publishing full anti-fraud rules.

Do not promise "guaranteed account unlock after 48 hours" if policy still requires evidence or review. Waiting periods and authorization outcomes must be explained accurately.

### 11.3. Metrics reflecting both security and recoverability

Track completion rates by recovery branch, time to decision, evidence expiration rates, cases needing review, and issued-but-unused grants.

Security metrics can include blocked replays, sources revoked before commit, decisions canceled due to new events, and mis-granted authority discovered later.

Also observe false rejections and users deadlocked when all methods are lost together. Low success rates do not prove the system is secure; high success rates also do not prove evidence is strong enough.

Do not use emails, phone numbers, document numbers, or raw evidence as metric labels. Specific investigations should use internal references with appropriate access controls.

## 12. Scenarios to test during implementation

The table below describes test criteria, not test results run on a specific application.

| Scenario | Outcome to guarantee |
| --- | --- |
| Only new phone or email verified | Not yet treated as owner of old account |
| Client sends `identityVerified=true` | Does not replace server-side verification outcomes |
| Valid proof of account X presented for Y | Rejected due to account linkage mismatch |
| Proof matches account yet belongs to another case | Cannot be used outside granted scope |
| Loss-report token used at passkey-binding endpoint | Does not expand authority under generic "verified" label |
| Signed assertion with wrong challenge or audience | Rejected per protocol and context |
| Suspended credential still creates valid signature | Not accepted as a still-valid source |
| Two synced copies of the same credential | Not automatically counted as two independent evidence sources |
| SMS, email, and recovery code all on lost device | Dependency relationship assessed before decision |
| Unknown where evidence is stored | Not marked independent without basis |
| Only receipt, serial, or screenshot | Assists only in defined role, does not grant MFA replacement |
| Uploaded file has matching hash from intake | Not treated as proof original content is authentic |
| Genuine ID document lacking identity link to account | Does not automatically create account ownership link |
| Valid attestation of new device | Does not replace evidence of old-account management authority |
| Evidence expired while case remains open | Requires matching re-verification, does not auto-extend validity |
| Verification source fails or lacks result | Does not default to `VALID` |
| One recovery code submitted concurrently multiple times | Only one valid consumption per policy |
| Verification result reserved for decision A | Not multiplied into independent grant for decision B outside allowed rules |
| Retry with same idempotency key but changed action | Not treated as the same decision |
| Target credential changed after authority granted | Old scope does not automatically apply to new target |
| Evidence revoked between approval and commit | Re-checked and not blindly finalized under old decision |
| Expired or used recovery grant | Cannot bind extra authenticators or create new sessions |
| Staff chooses manual exception | Has authority, criteria, reason, and audit trail; checks not skipped due to urgency |
| User does not object during waiting period | Silence not treated as positive evidence |
| Support case exported or logged | Does not expose recovery codes, OTPs, seeds, or out-of-scope documents |
| New method registered successfully | Still checks old-privilege lifecycle and post-recovery scope per policy |

A device recovery evidence design must clearly specify what each piece of evidence proves, how it links to the account, until when it remains valid, and which actions it is allowed to support. Quantity of data cannot replace provenance and independence.

Trustworthy recovery decisions connect verified evidence to a specific privilege, in a specific case, and then re-verify conditions at execution time. That approach restores authentication capability without turning device loss into a bypass for account takeover.
