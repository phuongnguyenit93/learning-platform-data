# Identity proofing decision in account recovery

An **identity proofing decision** determines whether identity proofing is needed, what needs to be checked, and whether the outcome suffices to unlock a specific recovery step. In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this decision addresses cases where users lose their password, MFA, passkey, or authentication device and ordinary evidence is no longer sufficient.

The most important point is: **proving that someone has a genuine identity does not automatically prove they own the account requesting recovery**. The system needs a basis linking the proofed identity to the right account before evaluating permission to make changes.

This lesson focuses on two decision points: before collecting identity evidence and after receiving check results.

## 1. Distinguishing identity proofing, authentication, and recovery authorization

| Concept | Question to answer | Example |
| --- | --- | --- |
| Identity proofing | Is the requester the individual holding the claimed identity at the required level of confidence? | Checking identity evidence and the link between the evidence and the participant in the process. |
| Authentication | Does the requester control an authenticator already bound to the account? | Authenticating with password, TOTP, or passkey. |
| Account linkage | Does the proofed identity correspond to the identity established for the target account? | Matching against a previously attached trusted identity record. |
| Recovery authorization | Is the verified individual allowed to perform the exact requested change? | Allowing only TOTP replacement on the identified account. |

NIST describes identity proofing through resolution, validation, and verification: identifying an identity, checking evidence and attributes, and verifying the link between the participant and that identity. [NIST SP 800-63A-4 — Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/)

**IAL** describes the assurance level of the identity proofing process; **AAL** describes the authentication assurance level. Do not use a facial recognition score, number of uploaded documents, or a “KYC verified” label to infer either level.

In recovery, an identity proofing result is typically an input to a subsequent business decision. It should not automatically create a full-privilege session or remove MFA on its own.

## 2. First decision: should identity proofing be requested?

Before asking a user to upload documents, four things must be clarified.

### 2.1. Is this path truly needed?

If the user still has an authenticator meeting policy, that factor can be used to verify the action. If another qualifying combination of recovery evidence exists, do not collect extra documents by default.

For example, a user loses their phone but still has a registered backup security key. The service should evaluate the backup key before requiring a time- and data-intensive identity document collection process.

### 2.2. Is there an identity baseline to match against?

An account with only an email and self-entered display name may lack a trustworthy linkage to a real-world identity.

If the requester submits a valid document bearing their name, the system learns more about that person, yet still does not know whether the previously pseudonymous account belongs to them.

NIST permits repeated identity proofing in recovery when an appropriate proofing baseline exists, and requires confirming the requester's identity is consistent with the established account. An account never previously identity-proofed lacks this reproofing path. [NIST SP 800-63B-4 — Repeated Identity Proofing](https://pages.nist.gov/800-63-4/sp800-63b/events/#repeated-identity-proofing)

Registering a new identity and recovering an existing account are two separate decisions. Do not merge them into one step.

### 2.3. Does policy permit this proofing path?

It is necessary to determine:

- Which actions are unlocked upon passing.
- Which account types and scenarios are allowed to use this path.
- Which steps must be repeated based on the initial record and current risk.
- Which data sources may be used for matching.
- Which cases require additional review.
- How long the result remains valid.

Do not drop a mandatory step because a provider returns an “approved” label. Nor should you re-request the entire record simply because the design fails to distinguish which data remains suitable for reuse.

### 2.4. Is collection proportionate to the purpose?

Every piece of data collected must serve a meaningful check for the decision.

For instance, if the service has no basis to link a real-world identity to the account, asking for front/back photos and a video will not resolve that linkage gap.

Purpose, required data, and support paths must be communicated before starting. Do not exploit the user being locked out of their account to collect unrelated extra data.

## 3. Decision matrix at entry

The table below is an illustrative design model, not a universal requirement set for all services.

| Context | Appropriate decision |
| --- | --- |
| Registered authenticator meeting requirements still available | Use the appropriate authentication path; no need to open a new identity proofing process yet. |
| Required authenticators gone, but qualifying recovery evidence remains | Use the corresponding recovery path per policy. |
| No standard options left, trustworthy initial identity record exists, and reproofing path is supported | Select the applicable proofing profile and open the reproofing process. |
| Pseudonymous account never linked to a real-world identity | Do not treat a new document as direct basis to take over the account; evaluate other existing recovery paths. |
| Old record exists, but matching data is insufficient or unusable | Route to evaluate another valid method; do not guess corresponding identity. |
| Signs of compromise or significant conflict | Conduct additional review per policy before allowing authentication factor changes. |
| Provider unavailable | Keep unverified state, allow retry, or use another permitted path. |
| No path meets requirements | Reject automated recovery or route to a support process with clear criteria. |

Escalating to support does not mean lowering evidence requirements. Staff must know which gap they need to resolve rather than being given a “bypass” button.

## 4. Second decision: is the result sufficient for recovery?

All outcomes should not be collapsed into a single `identityVerified=true` flag.

Check layers and their roles must be separated:

| Check layer | What must be determined | What must not be inferred |
| --- | --- | --- |
| Request scope | Result belongs to the right process and target account. | A valid result for account A cannot be used for B. |
| Claimed identity | Sufficient data per proofing profile to identify the identity to prove. | Matching full names do not prove the same individual. |
| Evidence and attributes | Mandatory evidence checks ran and passed. | OCR reading data does not mean the document is genuine. |
| Process participant | Verified link between participant and identity or evidence. | Having a document photo does not mean the uploader is the person in the document. |
| Account linkage | Proofed identity corresponds to the account's identity baseline. | A genuine identity belonging to someone else creates no recovery right. |
| Fraud controls | Relevant signals were handled per policy. | Absence of alerts does not guarantee absence of fraud. |
| Decision validity | Result is still valid and unaffected by invalidating changes. | Old results do not remain valid indefinitely. |
| Recovery authorization | Correct action, scope, and execution conditions. | Passing identity proofing does not permit arbitrary security changes. |

Specific checks depend on the applied profile. Not every proofing path requires biometrics or the same document types.

A non-applicable check must have a policy-based reason. Do not turn “not run” into “not needed” just to approve a case.

## 5. Use clear check statuses

A useful model for individual check results is:

| Status | Meaning | Handling |
| --- | --- | --- |
| `PASS` | Check ran and met defined conditions. | Can contribute to the decision if the result source is valid. |
| `FAIL` | Check returned an outcome failing conditions. | Handle by severity and cause; may require review or denial. |
| `INCONCLUSIVE` | Insufficient basis for conclusion. | Request supplement or route to another evaluation method. |
| `ERROR` | Could not execute due to technical failure. | Keep unverified state; retry per policy. |
| `NOT_RUN` | Not yet executed. | Do not treat as passed if the check is mandatory. |
| `NOT_APPLICABLE` | Outside requirements of the applied profile. | Only accepted when clearly defined by policy. |

For example, glare on a document photo can yield `INCONCLUSIVE`. It does not prove fraud.

Conversely, a result confirming document tampering should not be turned into “unclear photo, keep retrying until it passes” without preserving context and applying relevant policy.

In particular, an API timeout is not `PASS`, and a system error should not be recorded as a user forgery finding.

## 6. Necessary decision outputs

Examples of process-level decision outputs:

| Decision | When to use | Granted permissions |
| --- | --- | --- |
| `APPROVED_FOR_RECOVERY_STEP` | Necessary conditions for the recovery step are met. | Only the permissions explicitly stated in the decision. |
| `MORE_EVIDENCE_REQUIRED` | Missing or insufficient-quality evidence that the user can supplement. | Submit supplement for the specific request; cannot alter account yet. |
| `MANUAL_REVIEW` | Conflict, exception, or risk requiring evaluation by an authorized person. | Track and supplement case within permitted bounds. |
| `TEMPORARY_FAILURE` | Unable to conclude due to technical incident. | Retry or switch to another valid path; no privilege escalation. |
| `DENIED` | Current case fails policy and cannot proceed with this step. | Receive appropriate guidance and right to request review per process. |

Expiration, request cancellation, or completion of changes are distinct lifecycle states, not necessarily conclusions about identity.

`DENIED` should be clearly scoped: denying the request or path under review. Do not turn a single denial into a permanent ban on all recovery options for the account owner by default.

Internal reason codes can be more detailed than user-facing messages. For instance, the system must distinguish “insufficient account linkage” from “verification source unresponsive”, without exposing which specific attributes matched or mismatched.

## 7. Do not replace mandatory conditions with a total score

Verification services may return:

- OCR data confidence.
- Facial similarity score.
- Image quality score.
- Presentation or spoofing detection result.
- Composite risk score.

These values measure different aspects. A high OCR score does not compensate for an invalid document. A high facial similarity score does not compensate for the identity not being bound to the account.

In particular, a `0.97` value returned by a model does not by default mean “97% probability this is the account owner”. Interpretation depends on score definition, calibration data, and application context.

An illustrative decision expression:

```text
can_unlock_recovery_step =
    proofing_path_permitted
    AND request_still_valid
    AND result_source_valid
    AND all_mandatory_checks_passed
    AND identity_linked_to_right_account
    AND unresolved_risk_does_not_block_decision
    AND additional_review_completed_if_required
```

Thresholds for each component must be based on the solution's characteristics and actual user population. Do not establish a single face-score threshold and apply it across all providers.

If the process uses liveness or anti-spoofing detection, the scope of that check must be understood. Passing at one layer does not guarantee the entire capture channel, document, and account linkage are secure.

## 8. Reference decision flow

```mermaid
flowchart TD
    A["Account recovery request"] --> B{"Other qualifying auth or recovery path available?"}
    B -->|Yes| C["Use appropriate path per policy"]
    B -->|No| D{"Identity baseline and permitted proofing path exist?"}
    D -->|No| E["Evaluate other path or deny automated recovery"]
    D -->|Yes| F["Select proofing profile and give data-collection notice"]
    F --> G["Collect and verify evidence"]
    G --> H{"Sufficient valid results?"}
    H -->|Technical error| I["TEMPORARY_FAILURE"]
    H -->|Missing or unclear| J["MORE_EVIDENCE_REQUIRED"]
    H -->|Yes| K["Check account linkage and risk conditions"]
    K --> L{"Additional review needed?"}
    L -->|Yes| M["MANUAL_REVIEW"]
    L -->|No| N{"All mandatory conditions met?"}
    M --> N
    N -->|Not met| O["Supplement or DENIED per policy"]
    N -->|Met| P["APPROVED_FOR_RECOVERY_STEP"]
    P --> Q["Grant scoped permission for exact action"]
```

The diagram has no edge for “waited long enough, so auto-approve”. If a process has a waiting period, it is an additional condition alongside evidence, not a substitute for evidence.

Similarly, having a human view the case does not automatically make the request pass. The review result and policy basis must be recorded.

## 9. Receiving results from providers

In real-world deployments, the recovery system may receive results via webhooks or APIs from a dedicated identity proofing service.

Both result integrity and how it binds to the request must be protected.

### 9.1. Bind from the moment the verification session is created

The backend creates the verification session for the specific recovery request and stores the binding to the target account.

Do not let a user submit someone else's session ID and request applying that result to the current account.

Binding must be server-managed, for example:

```text
recoveryRequestId
    -> internal proofingSessionId
    -> providerSessionReference
    -> fixed account and action
```

A proofing result may have a different usage scope if the architecture clearly defines that mechanism. Do not reuse results across accounts solely because of matching emails or names.

### 9.2. Authenticate result source and status

Depending on the protocol, checking signatures, service credentials, event timestamps, and status via an authenticated API may be required.

A screenshot saying “verified” or a JSON field sent by the browser is insufficient as a trusted result source.

A valid signature only proves the issuing source and protocol-level integrity. It does not prove the provider verified the exact profile your service required.

### 9.3. Handling missing, duplicate, and late results

- Results missing mandatory checks must not be treated as passing.
- Re-delivered events must be handled idempotently.
- Results from an old session must not overwrite a new request.
- Webhooks arriving after a request expires or is canceled must not re-open permissions.
- Result updates need versioning and ordering rules.
- Internal policy must evaluate the input data rather than copying the provider's `approved` label verbatim.

Do not log entire payloads containing documents or biometric data solely for debugging convenience.

## 10. Traceable decision model

The following example describes a decision eligible to unlock a TOTP replacement step:

```json
{
  "decisionId": "proofing-decision-582",
  "recoveryRequestId": "recovery-request-731",
  "subjectId": "account-123",
  "action": "REPLACE_TOTP",
  "proofingSessionRef": "proofing-session-912",
  "baselineIdentityRef": "established-identity-24",
  "profileId": "recovery-reproofing-profile-v3",
  "policyVersion": "recovery-policy-v8",
  "checks": {
    "requiredEvidence": "PASS",
    "applicantVerification": "PASS",
    "accountLinkage": "PASS",
    "requiredFraudControls": "PASS"
  },
  "reviewRef": "review-104",
  "outcome": "APPROVED_FOR_RECOVERY_STEP",
  "reasonCodes": [
    "RECOVERY_REQUIREMENTS_MET"
  ],
  "allowedScope": [
    "ENROLL_REPLACEMENT_TOTP"
  ],
  "accountSecurityVersion": 18,
  "decidedAt": "2026-11-23T03:00:00Z",
  "validUntil": "2026-11-23T03:15:00Z"
}
```

The identifiers, timestamps, and fifteen-minute validity are examples only. Profile names do not assert an IAL level.

This model serves to:

- Bind the decision to the right request and identity baseline.
- Show the applied proofing profile and policy.
- Record mandatory results at an auditable level.
- Restrict the actions unlocked upon acceptance.
- Detect security configuration changes since the decision was made.

`decisionId` is a reference to the decision, not a bearer token permitting account changes. If an execution grant is needed, it must have its own context binding, expiration, and replay-prevention mechanism.

Do not put document numbers, facial photos, or document copies in routine decision records simply because they appeared during the workflow.

## 11. Example backend evaluation logic

The pseudocode below illustrates processing order, not a complete rule set for a specific assurance level.

```text
decideProofingForRecovery(requestId, proofingSessionRef):
    request = loadRecoveryRequest(requestId)
    requireRequestActive(request)

    profile = loadApplicableProofingProfile(request)
    if profile is absent:
        return routeToAnotherPermittedRecoveryPath(request)

    baseline = loadEstablishedIdentityLink(request.subjectId)
    if not profile.canUseBaseline(baseline):
        return decision(MANUAL_REVIEW, BASELINE_NOT_SUITABLE)

    result = fetchAuthenticatedProofingResult(proofingSessionRef)
    requireSessionBoundToRequest(result, request)

    if result.hasTechnicalFailure():
        return decision(TEMPORARY_FAILURE, RESULT_UNAVAILABLE)

    if result.hasMissingOrInconclusiveRequiredChecks(profile):
        return decision(MORE_EVIDENCE_REQUIRED, REQUIRED_CHECKS_INCOMPLETE)

    if result.hasAdverseRequiredCheck(profile):
        return handleAdverseResultUnderPolicy(result, profile)

    linkage = evaluateAccountLinkage(baseline, result, profile)
    if linkage.isUnresolved():
        return decision(MANUAL_REVIEW, ACCOUNT_LINKAGE_UNRESOLVED)

    if linkage.isConfirmedMismatch():
        return decision(DENIED, ACCOUNT_LINKAGE_NOT_MET)

    risk = evaluateRecoveryRisk(request, result)
    if risk.requiresReview() or profile.requiresManualReview():
        return decision(MANUAL_REVIEW, REVIEW_REQUIRED)

    return persistLimitedApproval(
        request,
        profile,
        result,
        linkage,
        currentAccountSecurityVersion()
    )
```

Key points to understand:

- Source authentication errors or session binding mismatches must be blocked; never accept that data as a check result.
- `MANUAL_REVIEW` is not an approval. A separate review workflow and subsequent decision are needed.
- Both favorable and adverse provider statuses must be interpreted according to check meaning and policy.
- When no suitable baseline exists, reviewers must not fabricate an identity link based on subjective judgment.
- Before granting or using execution permission, re-check request state, expiration, and related changes.

Persisting the decision, issuing the grant, and executing the change require concurrency control so two requests cannot simultaneously consume a single-use permission. If account state changes during evaluation, the system must address that change before proceeding.

## 12. Three illustrative scenarios

### 12.1. Account has an identity baseline, user loses authenticators

A service storing personal records proofed identity at account creation and saved a trusted identity reference per policy.

The user loses the device holding their passkey, has no recovery codes left, and has no other qualifying factor. A reproofing path is permitted by policy.

The decision can be approved when:

1. New evidence meets the chosen proofing profile.
2. The participant is verified using an appropriate method.
3. The identity corresponds to the baseline attached to the account.
4. Risk conditions and additional reviews are resolved.
5. The final permission only allows enrolling a replacement factor for that request.

After enrollment, the system must still handle sessions and require fresh authentication per policy. Identity proofing does not complete all recovery steps by itself.

### 12.2. Pseudonymous account, requester submits genuine document

An account was created with an email and has no initial identity proofing. A requester submits a valid document and passes presenter verification.

This result may confirm information about the participant, yet is insufficient to link them to the pseudonymous account.

The appropriate decision is not to auto-approve taking over the account via reproofing. The system must evaluate established recovery evidence or another path with genuine basis.

Creating a new identity profile and immediately attaching it to the old account hides the ownership gap instead of solving it.

### 12.3. Account owner changes name or gets new document

New information differing from the initial record does not automatically prove fraud. Causes can include legitimate changes, prior data-entry errors, or formatting differences.

However, do not treat all similar-sounding names as the same person.

The review path must define which transition evidence or matching sources are accepted, who has review authority, and how results must be stored. Additional records or another approved method may be required.

Cases where the requester's real identity is confirmed to be someone different from the identity bound to the account must be handled per policy, even if their document is completely valid.

## 13. Manual review, privacy, and redress rights

### 13.1. Manual review needs clear scope

Intake support staff, identity reviewers, and approvers for account changes may be distinct roles.

Staff need to see:

- The applied proofing profile.
- Completed and incomplete checks.
- Conflicts requiring resolution.
- Types of supplementary evidence acceptable.
- The scope of decisions they are authorized to make.

Do not flip an adverse result to passing solely with a note saying “spoke with customer”. If an exception is needed, a defined process, basis, and authority must exist.

### 13.2. Limit data to what is necessary

Decisions to collect data must accompany decisions to retain, access, and delete data.

In an example architecture:

- Decision records store only references and essential outcomes.
- Original documents, if stored, reside in protected storage with separate access permissions.
- Support tools do not display all data by default.
- Operational logs strip photos, document numbers, and biometric info.
- Retention periods are set by purpose and applicable policy, never set indefinitely “just in case”.
- Contracts and provider integrations clarify processing scope and data responsibilities.

Do not retain facial photos by default to prepare for all future recoveries if the system lacks appropriate basis and policy.

### 13.3. Redress and accessibility paths

Users may encounter document recognition errors, poor camera quality, difficulty performing actions, or outdated historical data.

NIST emphasizes data minimization and mechanisms to address difficulties, delays, or failures in identity proofing. [NIST SP 800-63A-4](https://pages.nist.gov/800-63-4/sp800-63a.html#redress-requirements)

Support paths should be easy to find, have clear processing statuses, and avoid requiring infinite retries of the same failing check.

Alternative methods must still satisfy policy. The goal is resolving barriers through valid means, not removing protective conditions.

## 14. Anti-abuse and post-decision authorization controls

Control points in the recovery flow:

- Limit session creation, evidence submission, and retry counts at appropriate scopes.
- Prevent switching providers or creating new requests from wiping attempt history.
- Do not return matching attribute details to unverified callers so they can probe valid data.
- Protect case submission and decision APIs with appropriate request-integrity mechanisms.
- Do not lock or remove the account owner's authenticators merely because an unverified proofing request exists.
- Record decisions with rationale, without using logs to store secrets or full identity profiles.

OWASP recommends consistent messaging at recovery entry points and controlling account modifications before valid basis exists. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

When approving a result, granted permissions must be scoped to account, action, context, and time limit. Before execution, the backend must confirm the grant is unused, unexpired, and still compatible with current state.

For recovery following suspected compromise, consider active sessions, refresh tokens, exposed authenticators, and other recovery requests that could re-open unauthorized access. Do not just save a new password and consider the process done.

Enrolling a new factor proves the requester controls that factor. It must not be used in reverse as sole evidence justifying account takeover.

## 15. Measuring decision quality

Distinguish metrics of a single component, such as biometric comparison, from the quality of the overall recovery decision.

| Metric | How to use |
| --- | --- |
| Process-level false acceptance rate | Number of requests confirmed unauthorized yet approved divided by unauthorized requests in a trusted labeled evaluation set. |
| False rejection rate | Number of legitimate account owners wrongly rejected divided by legitimate requests in the corresponding evaluation set. |
| Supplement or manual review rate | Identify missing data points, hard-to-complete proofing profiles, or ambiguous decisions. |
| Technical error rate | Separate system issues from substantive evidence failures. |
| Time to decision | Track automated latency, wait times, and manual handling times. |
| Decision reversal rate after review | Evaluate redress effectiveness and rules causing inappropriate conclusions. |
| Post-approval incidents | Combine with investigations to spot bad decisions or gaps in authorization and session steps. |

Metrics require clear denominators, time windows, and appropriate label sources. Do not assume every uncomplained case was rightly approved.

When changing providers, models, or proofing profiles, re-evaluate effectiveness across the served user population. Do not optimize solely for completion rate or lowering manual review costs.

A complete decision record must answer: **why identity proofing was applied, what was checked, how the identity linked to the account, who or what policy accepted the result, and which exact action the result allows**. The data models, diagrams, and pseudocode in this lesson are design examples; they do not certify an IAL, AAL, or full compliance with any standard.
