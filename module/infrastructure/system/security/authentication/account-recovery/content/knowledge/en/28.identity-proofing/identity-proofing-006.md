# Identity proofing rejection

## Objectives and scope

**Identity proofing rejection** is the decision not to accept an identity proofing case under defined requirements. In account recovery, this decision means the evidence branch under review lacks sufficient basis to continue or complete the requested recovery operation.

In the **Identity Proofing** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson places rejection within flows where users lose their password, MFA, passkey, or authentication device. The goal is protecting accounts against forged, unsuitable, or insufficient evidence, while providing clear resolution paths for legitimate users encountering errors or wrongful rejections.

After this lesson, learners should be able to:

- Distinguish case rejection from missing data, technical errors, and pending review.
- Identify which proofing step failed and its consequences for recovery.
- Prevent verification of one person from being misused to take over another account.
- Design controlled statuses, reason codes, notifications, retries, and redress.
- Keep sessions, single-use tokens, and authenticator modification rights restricted when proofing is not accepted.
- Retain sufficient audit trails for investigation without exposing documents or biometric data.

The statuses, APIs, record structures, and policies below are illustrative designs. They are neither mandatory criteria for every system nor proof that a system achieved a specific IAL/AAL. This lesson does not prescribe a universal retention period or document list across all regions.

## 1. Rejecting what, and within what scope?

### 1.1. A proofing outcome differs from a fraud conclusion

Non-acceptance of a case can stem from many causes: document failing requirements, information unverifiable, failure to prove the presenter owns the evidence, or inability to link the identity to the account needing recovery.

These causes do not equate to intentional fraud by the submitter. A blurry photo, legitimate name change, or unavailable verification source carries a different meaning from evidence confirmed as forged.

Decision scope can be stated explicitly:

```text
Decision: reject proofing case revision 3
Purpose: provide evidence for MFA replacement request
Scope: current recovery transaction for the specific account
Consequence: do not grant MFA replacement rights from this case
Must not infer: submitter is a criminal or all valid sessions must be locked
```

If separate compromise indicators exist, the system may apply account protection measures per incident policy. Those measures need their own basis and scope, and must not trigger solely because an uploaded file was unreadable.

### 1.2. Three result layers must be separated

| Layer | Question | Example |
| --- | --- | --- |
| Evidence check result | Which component was checked and what was the outcome? | Document is valid, yet presenter was not confirmed |
| Proofing decision | Does the combined outcome satisfy the required profile? | Not met, review needed, or rejected |
| Recovery decision | Does available evidence suffice for this action and account? | Do not allow MFA removal even though an identity was verified |

NIST describes proofing through resolution, validation, and verification: identifying an identity, checking evidence/attributes, and confirming the presenter is bound to that evidence. These steps help distinguish failure types rather than collapsing everything into a `verified=false` flag. [NIST SP 800-63A-4 — Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/)

A provider returning `verified=true` does not decide which account that person may recover. The recovery system must still verify account binding, security state, expiration, and action scope.

## 2. Classifying outcomes to avoid rejecting for the wrong cause

An internal outcome model can include:

| Outcome | Meaning | Illustrative next handling |
| --- | --- | --- |
| `NEEDS_CORRECTION` | Data lacks sufficient quality or completeness | Guide supplementation within permitted limits |
| `UNAVAILABLE` | Inconclusive due to system or verification source error | Bounded technical retry; no permissions granted |
| `REVIEW_REQUIRED` | Situation requiring evaluation via separate procedure | Route to authorized reviewer |
| `REJECTED` | Case evaluated and failed requirements for this branch | Store decision, guide permitted next steps |
| `VERIFIED` | Satisfied defined proofing profile | Pass outcome to recovery policy for evaluation |

Do not turn `UNAVAILABLE` into `VERIFIED` when a provider fails, nor record it as “wrong identity” just to force a final outcome. Sensitive permissions remain ungranted in both cases, yet operational data and user support must differ.

Illustrative internal reason codes:

| Group | Reason code | Key considerations |
| --- | --- | --- |
| Input quality | `CAPTURE_UNREADABLE` | Insufficient data to conclude forged evidence |
| Profile suitability | `EVIDENCE_TYPE_NOT_SUPPORTED` | Evidence type not accepted by this branch |
| Validation | `EVIDENCE_VALIDATION_FAILED` | Must know the verification source and criteria applied |
| Verification | `PRESENTER_BINDING_NOT_ESTABLISHED` | Do not automatically interpret as submitter fraud |
| Account linkage | `ACCOUNT_LINK_NOT_ESTABLISHED` | Verified identity cannot sufficiently bind to target account |
| Process validity | `PROOFING_CONTEXT_EXPIRED` | Evidence might be valid, yet current request expired |
| Infrastructure | `VALIDATION_SOURCE_TIMEOUT` | Do not include in identity rejection stats as a substantive finding |

Reason codes require definitions, certainty levels, retry eligibility, redress eligibility, and permitted public disclosure levels. Arbitrary vendor error strings should not become policy or direct user-facing messages.

## 3. Do not verify the right person for the wrong account

Suppose Mai has a genuine document and passes presenter verification. Mai requests recovery of Lan's account by supplying Lan's email.

If the system merely checks “there is a real person with a genuine document” and grants MFA reset rights, proofing has been misused. A trustworthy link between the newly verified identity and the account needing recovery is missing.

NIST requires repeated identity proofing in recovery to confirm an identity consistent with the previously established account. Without initial proofing, reproofing cannot be used by default as an account recovery path under this model. [NIST SP 800-63B-4 — Repeated Identity Proofing](https://pages.nist.gov/800-63-4/sp800-63b/events/#repeated-identity-proofing)

The design must answer:

1. Which identity was the account previously bound to, and on what trust basis?
2. What does the new case prove, and does it meet the action's requirements?
3. Could differing attributes stem from legitimate changes, stale data, or a different subject?
4. Are there other pre-established recovery paths, such as a remaining authenticator or recovery codes, permitted by policy?

Do not force accounts lacking an identity relationship to submit documents to “prove ownership”. Collecting more personal data does not fabricate account-linkage history. When no suitable account link exists, keep an insufficient-basis outcome and use the recovery branch designed for that account type.

Reading an email newly entered during recovery also proves access only to that new channel per its verification mechanism. It does not fix a missing account-binding failure of a rejected case.

## 4. Rejection decisions must have provenance and versioning

### 4.1. Evaluation flow

```text
Input within scoped recovery context
    -> check submission rights and case binding
    -> check quality and completeness
    -> validation/verification per profile
    -> evaluate linkage to known account
    -> apply policy, expiration, and risk signals
    -> record versioned decision
    -> return notice and next steps per need-to-know permissions
```

Risk signals may lead to heightened checks or routing to review. A score lacking clear semantics and provenance cannot replace mandatory proofing conditions. Conversely, multiple favorable signals cannot compensate for wrong account binding.

Do not use OCR reading a full name as proof that the document is genuine. Also do not use a single successful face match to skip missing validation requirements of the profile.

### 4.2. Illustrative decision record

```json
{
  "decisionId": "decision_opaque_reference",
  "proofingCaseId": "case_opaque_reference",
  "recoveryContextRef": "recovery_internal_reference",
  "accountRef": "account_internal_reference",
  "tenantRef": "tenant_internal_reference",
  "submissionRevision": 3,
  "decisionRevision": 2,
  "requestedAction": "REPLACE_MFA_CREDENTIAL",
  "requiredProofingProfile": "ACCOUNT_REPROOFING_PROFILE_V2",
  "disposition": "REJECTED",
  "internalReasonCodes": ["ACCOUNT_LINK_NOT_ESTABLISHED"],
  "publicMessageCode": "PROOFING_NOT_ACCEPTED",
  "policyVersion": "recovery-policy-v12",
  "accountSecurityVersion": 41,
  "evidenceBundleRef": "restricted_evidence_reference",
  "decisionSource": "POLICY_ENGINE",
  "decidedAt": "2026-11-23T08:00:00Z",
  "redressEligible": true
}
```

This is internal data, not a default API response. Do not copy document photos, selfies, ID numbers, or raw vendor payloads into decision records and logs merely for tracing convenience.

`submissionRevision` identifies the evidence bundle evaluated. `decisionRevision` identifies the decision iteration. If later reconsidered, keep the old record and append a new decision referencing the superseded one; do not rewrite history as “never rejected”.

`decisionSource` also does not mean callers can self-declare a trusted source. The server must authenticate callbacks or reviewers, check permissions, and map sources to managed service/personnel identities.

## 5. Applying rejection consistently to recovery state

### 5.1. Case lifecycle and authorization decisions

```mermaid
stateDiagram-v2
    [*] --> COLLECTING
    COLLECTING --> CHECKING: Submit evidence bundle
    CHECKING --> NEEDS_CORRECTION: Insufficient quality
    NEEDS_CORRECTION --> COLLECTING: Permitted new revision submitted
    CHECKING --> WAITING_RETRY: Verification source error
    WAITING_RETRY --> CHECKING: Controlled retry
    CHECKING --> REVIEW_REQUIRED: Review needed
    REVIEW_REQUIRED --> REJECTED: Requirements not met
    REVIEW_REQUIRED --> VERIFIED: Requirements met
    CHECKING --> REJECTED: Policy decides failure
    CHECKING --> VERIFIED: Profile satisfied
    REJECTED --> [*]
    VERIFIED --> [*]
```

The diagram depicts one case-processing cycle, not the entire recovery workflow. `VERIFIED` does not directly mean `RECOVERY_COMPLETED`. `REJECTED` does not automatically mean `ACCOUNT_DISABLED`.

Redress is a decision-reconsideration process with its own permissions and audit trail. While redress is pending, the active rejection decision still grants no MFA-replacement rights. If a new conclusion is reached, the server applies a new revision via a controlled workflow and re-evaluates recovery conditions.

### 5.2. Effects that must occur on rejection

A rejection-handling transaction may need to:

- Store the decision, evidence revision, and internal reason codes.
- Update the case's current outcome with the right version.
- Block grant issuance based on the rejected evidence bundle.
- Invalidate provisional rights created specifically while awaiting this case's decision, if policy uses such rights.
- Record audit entries and notification tasks via an outbox if side effects occur outside the transaction.

Do not pre-issue MFA-replacement grants and rely on a rejection job to revoke them in time. Sensitive permissions must depend on the current decision at both issuance and consumption points.

Also do not arbitrarily revoke all of the account owner's sessions simply because an untrusted party submitted a failing case. If submitting requests easily locks out the account owner, the rejection endpoint can become a denial-of-service tool.

### 5.3. Pseudocode for processing boundaries

```text
applyProofingResult(trustedResult):
    requireAuthenticatedResultSource(trustedResult)
    requireValidSchemaAndKnownResultType(trustedResult)

    transaction:
        recovery = lockRecovery(trustedResult.recoveryContextRef)
        case = lockProofingCase(trustedResult.caseRef)
        requireSameTenantAccountAndPurpose(recovery, case, trustedResult)

        if sourceEventAlreadyProcessed(trustedResult.eventId):
            return currentDecisionWithoutNewSideEffects(case)

        requireExpectedSubmissionRevision(case, trustedResult.submissionRevision)
        requireCaseStillAcceptsThisResult(case)
        requireRecoveryContextStillPermitsProcessing(recovery)

        decision = policy.evaluate(case, trustedResult, currentSecurityState)
        appendImmutableDecision(decision)
        updateCurrentDecisionWithVersionCheck(case, decision)
        recordSourceEventAsProcessed(trustedResult.eventId)

        if decision.disposition == REJECTED:
            preventGrantFromThisProofingDecision(case, decision)
            invalidateDependentProvisionalRightsIfPolicyRequires(case)

        appendAuditAndMinimalNotificationOutbox(decision)
    commit

    return publicProjectionForAuthorizedCaller(decision)
```

This is contract and transaction pseudocode, not a drop-in library. `trustedResult` must originate from a verifier or authorized staff member, not a client-sent JSON `verified=true`. Locking and version checks must coordinate with the grant-issuance path so competing requests cannot bypass using a stale decision.

If a callback for an old submission arrives after a new decision, log the late event per policy; do not let it overwrite the current outcome. Duplicate callbacks must not produce duplicate notifications, meaningful new revisions, or another grant issuance.

A storage error or processing timeout is not a committed rejection decision. The API must represent an uncertain state and support idempotent lookup; never return “identity rejected” if the transaction did not actually commit.

## 6. Clear notifications without creating a data-probing oracle

### 6.1. Three audiences receive three levels of detail

| Audience | Potentially appropriate information | Information that should not be returned by default |
| --- | --- | --- |
| Public endpoint caller without case access | Guidance to start or continue through a valid channel | Whether account exists, which documents exist, which flags were set |
| Caller with scoped recovery case access | Case status and permissible next steps | Secret attributes of target account or fraud detection thresholds |
| Assigned reviewer | Reason codes, evidence references, and facts for review | Data outside the case, access to view all documents across all accounts |

OWASP notes that login and recovery errors can leak account existence or status via message body, HTTP status codes, and response timing. For proofing rejection, assess the same risk on endpoints where case access is not yet established. [OWASP — Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

A safe notice for someone authorized on the case could be:

> The current submission did not meet verification requirements to proceed with account recovery. You can view supplementary guidance or request a review in the case support section.

If the cause is purely an unreadable photo, more specific guidance can be given: capture all corners, avoid glare, use an original file per published requirements. There is no need to disclose which fields matched the target account's data.

Avoid messages like “date of birth matched, but document number differed by two digits” or displaying the owner's full recovery email to someone who has not proven authority. Such responses help refine forged submissions across repeated attempts.

### 6.2. Illustrative API response

```json
{
  "caseId": "opaque_case_reference",
  "status": "REJECTED",
  "messageCode": "PROOFING_NOT_ACCEPTED",
  "nextActions": ["VIEW_GUIDANCE", "REQUEST_REVIEW"],
  "canReplaceAuthenticator": false,
  "caseAccessExpiresAt": "2026-11-23T08:15:00Z"
}
```

The response is strictly for a caller whose case access has been verified. UI flags like `canReplaceAuthenticator=false` do not replace authorization checks at execution endpoints. A client altering the flag to `true` must never alter server decisions.

An unguessable case ID reduces enumeration yet is not access authorization. Viewing status, uploading evidence, and requesting review must all bind to context, enforce CSRF protection when using cookies, and check permissions server-side.

## 7. Retries and supplementary evidence must not erase history

### 7.1. Choose actions by failure type

| Result type | Appropriate retry | What to preserve |
| --- | --- | --- |
| Unreadable photo | Submit new capture per instructions | Case binding, deadlines, and quotas |
| Validation source timed out | Technical retry with backoff | Do not turn into a substantive identity failure |
| Missing profile evidence | Supplement with policy-accepted type | Do not substitute with easier-to-obtain data |
| Attribute may have changed legitimately | Review or accepted explanatory evidence | Relationship to prior identity and account |
| Failed validation/verification | Redress or designed alternative path | Prior decision, check source, and risk limits |
| Context expired | Re-initiate or continue via separate mechanism | Do not auto-extend tokens or rights of old context |

Each new evidence bundle needs a new revision to track which bundle a result belongs to. Do not overwrite old evidence files in place and let audit trails imply a prior decision evaluated the new file.

Do not instruct users to edit document content or alter images to bypass detectors. Supplementary guidance should focus on capture quality, accepted evidence types, and appropriate support channels.

### 7.2. Quotas beyond a single submission

Limits should span multiple scopes: case, recovery transaction, target account, method, access source, and provider cost. Counting only per submission allows creating new submissions for unlimited attempts.

Technical errors may consume resource or retry budgets, yet should not automatically increment the “wrong identity” counter. Conversely, separating the two counters does not permit infinite vendor calls during prolonged outages.

Creating a new case, switching reviewers, or opening a new ticket must not reset active quotas. Workflows should link via appropriate internal references, avoiding spreading personal data beyond need.

If using a case-continuation token or recovery-step confirmation token, the token must have scope, expiration, and single-use rules where applicable. Possessing or using a valid token does not turn a rejection decision into approval; the token only proves permission to execute the step it was issued for.

## 8. Redress and review are assurance processes, not policy bypasses

NIST requires redress mechanisms for proofing issues, including failures, delays, and difficulties; mechanisms must be easy to find, easy to use, and evaluated for effectiveness. This forms the basis for handling legitimate users wrongly rejected. [NIST SP 800-63A-4 — Redress Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#redress-requirements)

A reconsideration request should include:

1. Reference to the case and decision under review.
2. Submission authorization, protected communication channel, and clear turnaround expectations.
3. Rationale for reconsideration or properly scoped supplementary evidence.
4. Reviewers with training, authority, and necessary data to apply policy.
5. A new conclusion with rationale, accountable party, and link to the prior decision.

Someone calling in and reciting publicly searchable facts is insufficient for support to click “bypass proofing”. Time pressure, job title, or account value do not become identity evidence either.

For high-impact actions, the system may require independent approval or separation between case intake and exception decision-makers. This is a risk-governance choice to document explicitly, not an assumption that every manual review is stronger than automation.

A biometric search candidate match can also be a false positive. Within NIST's scope, 1:N identification results must not be used to reject enrollment without confirming manual review. Do not misread this rule as “every kind of rejection requires human review”; determine the exact mechanism and scope of application. [NIST SP 800-63A-4 — Requirements for the Use of Biometrics](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-the-use-of-biometrics)

If review changes the conclusion to passing, do not merely toggle an `approved=true` field. Create a new decision revision, verify evidence remains valid, security state has not changed, and the recovery context is still permitted to proceed. If the old context expired, continuation must pass through the designed access-reestablishment mechanism.

## 9. Keeping sessions and authenticators in a safe state

After rejection, the recovery session may retain permission to view guidance or submit redress within permitted bounds. It must not auto-elevate to a full login session.

The following operations must remain blocked without a policy-compliant authorization decision:

- Setting a new password on behalf of the account owner.
- Removing or replacing active MFA.
- Binding a new passkey to the target account.
- Changing email, phone number, or recovery contact.
- Exporting recovery codes or creating API keys.

Staged authenticator data, such as an unbound TOTP secret, must have its own lifecycle. A rejected case must not turn staged data into an active credential; slow cleanup jobs must not create usable privileges either.

If proofing fails yet the user holds an independent authenticator accepted by policy, the system may permit the corresponding authentication or recovery path. That does not flip the rejected case's label to success; the alternate path must satisfy its own requirements and must not bypass an active security hold.

Security notifications should flow through policy-permitted mechanisms and channels with minimal content. Do not send document photos, detailed fraud reasons, or account data to a newly entered email simply because it appeared in the proofing form. If alerting the account owner about a suspicious request, weigh privacy, spam, and trustworthiness of existing channels.

## 10. Protecting data even for rejected cases

Rejection does not make personal data less sensitive. Document photos, videos, and biometric data of non-accepted individuals still require access controls and clear retention lifecycles.

A design may separate:

| Data store | Contents | Primary controls |
| --- | --- | --- |
| Case store | Status, revisions, bindings, and reason codes | Access checks by case and tenant |
| Evidence store | Documents or captured data genuinely needing retention | Encryption, least-privilege read access, dedicated retention limit |
| Audit store | Who decided, under which policy, when | Integrity protection and traceability |
| Notification outbox | References and notification templates | No redundant document copies or sensitive tokens |

Reviewer permissions should bind to assigned tasks and log evidence access. A signed short-lived download link must still be issued after authorization checks; do not treat a long URL as a substitute for full authorization.

Do not put documents into public tickets, wide-distribution forwarded emails, or application logs. Neither retain all data indefinitely “in case of appeals” nor immediately purge every trace such that reconsideration loses all basis.

Retention and deletion schedules must distinguish sensitive originals, check results, and minimal audit trails; determine them by need, risk, and service requirements. If a provider processes evidence, copy retention, deletion, and access on their side must also be managed. Specific retention obligations cannot be inferred solely from the `REJECTED` status.

## 11. Two scenarios to test comprehension

### 11.1. Legitimate user changed name but legacy data is outdated

Lan loses her MFA phone. The new proofing submission has a different name from the account's linked profile due to a legitimate change. Automation cannot establish consistency.

An appropriate response is recording the reason account linkage is unresolved, keeping MFA-replacement rights ungranted, and guiding Lan toward review or accepted supplementary evidence. A reviewer inspects relevant data, applies attribute-change policy, and records a grounded new conclusion.

Lan should not be forced to resubmit the same document repeatedly when nothing can resolve the mismatch. Nor should differences be ignored solely based on Lan's verbal explanation. The review path must handle legitimate changes while protecting the account from strangers who know the old name.

If the new revision passes, recovery policy evaluates remaining conditions, such as hold state and new MFA binding rights. The proofing outcome does not complete all of recovery alone.

### 11.2. Genuine document yet presenter is unconfirmed

Someone holds a copy of the account owner's genuine document yet fails presenter verification. The system must keep the case unapproved or route to review per defined criteria; having a genuine document does not compensate for the missing verification step.

If that person asks support to send a code to a new email to “verify instead”, a valid code only proves ability to receive mail at the new channel. It does not resolve the initial verification failure.

In both scenarios, notices should help users understand permissible next steps without disclosing secret matching data or check thresholds. Decisions, granted permissions, and audit trails must stay consistent across APIs, reviewers, and providers.

## 12. Monitoring rejection quality without trading off safety

| Metric | Operational question supported |
| --- | --- |
| Share of each reason code group | Is the system facing image quality, validation, or account binding issues? |
| Separate technical error rate | Are vendor or infrastructure failures being misclassified as rejections? |
| Submissions and case creations per process | Are there UX loops or abuse resetting quotas? |
| Review/redress wait times | Are legitimate users stuck in ambiguous states? |
| Post-review decision reversal rate | Which policies, technologies, or data need deeper investigation? |
| Post-recovery account takeover incidents | Is an approval path bypassing a critical failure type? |
| Evidence access counts and lifecycle | Are read permissions or retention exceeding necessity? |

The post-redress reversal rate is not automatically the false rejection rate across all users: only a subset of rejected users request review, and reviews themselves need quality evaluation. Likewise, a rising approval rate does not prove a better system if account takeover risk rises.

When analyzing disparities across devices, channels, or accessibility needs, use minimal data and privacy-preserving processes. The goal is finding fixable causes and alternative paths achieving equivalent assurance, not arbitrarily lowering requirements for a group or collecting extra sensitive attributes to polish reports.

A rejection decision is well-explained when the system knows which evidence bundle was examined, which requirements failed, who or which service decided, which recovery rights remain blocked, and which resolution paths remain open to the user. Preserving these relationships protects account owners while giving legitimate users a grounded opportunity to correct errors.
