# Proofing Failure

## Objectives and Context

**Proofing failure** is a situation where an identity-proving process fails to establish the required level of confidence in a claimed identity, or cannot complete the steps needed to reach that conclusion. It is necessary to identify exactly which attempt failed, which step encountered an issue, and how certain the current conclusion is.

A glared document photo, a temporarily unavailable cross-check source, and evidence confirmed as forged are three different situations. Showing the same "verification failed" message can leave users unsure how to proceed while causing operations to confuse technical glitches with fraud.

Within the **Identity proofing** chapter of an Identity and Access Management (IAM) platform, this lesson helps learners:

- Categorize failures by stage, cause, and handling capability.
- Design retries, method switches, exception handling, and appeals.
- Preserve decision correctness amid asynchronous results or multiple attempts.
- Connect proofing outcomes to account provisioning, authenticators, sessions, and access permissions.

The reference document is NIST SP 800-63A-4, official July 2025 edition. Error codes, data models, and pseudocode in this lesson are design examples, not mandatory NIST code sets or workflows. [NIST — Identity Proofing and Enrollment](https://csrc.nist.gov/pubs/sp/800/63/A/4/final).

## 1. Which Step Failed?

### 1.1. Recalling the Three Steps of Identity Proofing

| Step | Purpose | Example of Unmet or Inconclusive Outcome |
| --- | --- | --- |
| Resolution | Distinguish one person within the population served | Two records share details yet whether they are the same person is unresolved |
| Validation | Check authenticity, validity, and accuracy of evidence and attributes | Evidence unsupported or attributes not yet cross-checked |
| Verification | Link participating person to validated evidence | Not yet confirmed the participant is the subject of the evidence |

Completing proofing typically leads to enrollment in the identity service and binding authentication factors, called authenticators. Determining eligibility for a service or permissions is a separate matter. [NIST — Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/).

For example, Hương registers for the contractor portal. The portal validates a valid document yet fails to verify the participant is Hương. The system lacks basis to mark the entire proofing succeeded, even after collecting plenty of accurate data.

### 1.2. Distinguishing from Authentication and Authorization Errors

| Situation | Issue Type |
| --- | --- |
| Registrant not yet linked to claimed identity | Proofing |
| Existing account holder enters wrong authentication code | Authentication |
| Logged in properly yet lacks permission to open project | Authorization |
| Proofing results complete yet account creation queue fails | Operational error at enrollment or provisioning step |

A failing queue does not turn validated evidence into forged evidence. Conversely, creating an account record does not prove the proofing process passed.

In IAM architecture, store proofing status separately from account status, authenticator registration, and access permissions. A generic field like `status=ERROR` struggles to tell what the system completed and what the user needs to do next.

### 1.3. Missing the Target Does Not Mean Achieving Another Level

If a service requires IAL2, failing a step in the workflow does not automatically prove IAL1 was achieved. To record a lower level, the organization must evaluate actual outcomes against the corresponding policy.

Similarly, adding MFA does not repair unverified evidence. MFA protects authentication; identity assurance levels must rely on the executed proofing process.

## 2. Categorizing Causes to Choose Handling Paths

NIST notes exception types such as missing evidence, unavailable integrated services, and difficulty capturing clear photos; CSPs must maintain documented error and exception handling procedures. A CSP is a Credential Service Provider. [NIST — Exception and Error Handling](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

The table below is an implementation classification for the contractor portal:

| Cause Group | Example | Appropriate Action |
| --- | --- | --- |
| Input quality | Glared photo or clipped corner | Guide recapturing the failed step |
| Missing or unsupported evidence | Registrant lacks accepted evidence types on current path | Provide approved alternatives or exception paths |
| Attribute conflict | Name on reference source not yet updated | Review supplemental basis per workflow |
| Subject unverified | Match failed or result uncertain | Bounded retry or switch to suitable method |
| Technical dependency error | Data source API timeout | Hold pending status or allow continuing later |
| Expiration or lost continuity | Capture session expired before completion | Create valid new attempt or continuation context |
| Risk signals | Multiple applications show unusual linkage indicators | Evaluate further or route to suspicion handling |
| Confirmed fraud | Investigation confirms impersonation | Execute measures per policy and impact scope |
| User withdrew from workflow | Stopped providing data | Record withdrawal; handle data per policy |

### 2.1. Mismatched Data Is Insufficient to Conclude Fraud

Differing names can stem from name changes, name order, source errors, or extraction errors. A non-current address may mean the user recently moved.

Systems must check causes and data sources before choosing actions. Force-editing attributes to "make them match" can hide discrepancies needing resolution; immediately flagging fraud can harm legitimate users.

A source returning no matching record also shows only that no match existed in that source for that query. Consider source coverage, freshness, access permissions, and potential source errors.

### 2.2. Insufficient Results Differ from Failed Results

Distinguish outcomes of each individual check:

| Component Result | Meaning in Example |
| --- | --- |
| NOT_EVALUATED | Check not yet executed |
| INCONCLUSIVE | Executed yet lacks sufficient basis to conclude |
| PASS | Satisfies check conditions |
| FAIL | Fails check conditions |

Timeouts usually belong to execution errors or INCONCLUSIVE, rather than a result proving the user falsified identity. Still, missing a mandatory result prevents completing proofing.

This principle must hold simultaneously: never grant assurance levels without sufficient basis, and never turn every lack of basis into an accusation against the user.

### 2.3. A Matching Check Can Err

In biometric matching, a **false non-match** occurs when two samples belong to the same person yet are judged non-matching. A 1:N biometric search can also produce false matches against someone else.

NIST requires manual review before denying enrollment based on 1:N biometric search results used for resolution, deduplication, or fraud detection, to rule out false positives. [NIST — Requirements for the Use of Biometrics](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

Do not use a "biometric failure" label as a conclusion that the user intentionally spoofed. Identify whether it was sample quality, non-match, attack signal, or technical error.

## 3. Failure Handling Flow

An illustrative flow:

```mermaid
flowchart TD
    A[Proofing step encounters issue] --> B[Classify cause and certainty]
    B --> C{Can be handled in current path?}
    C -->|Yes| D[Guide retry or await dependency]
    D --> E[Check new result under same policy]
    C -->|No| F{Suitable alternative path exists?}
    F -->|Yes| G[Switch path while preserving application link]
    F -->|No or review needed| H[Handle exception or appeal]
    E --> I{All mandatory results sufficient?}
    G --> I
    H --> I
    I -->|Yes| J[Record pass decision and proceed to enrollment]
    I -->|Insufficient| K[Keep pending or conclude not met]
    K --> L[Notify next steps and right to request review]
```

The diagram does not mandate retrying every case. Applications showing notable risk indicators may need investigation first; applications hitting sensor errors may need a different method rather than repeating the same action.

Critical design invariants:

1. Each conclusion applies only to its corresponding application and attempt.
2. All mandatory results must be complete, valid, and tied to the exact evidence set.
3. Switching methods does not drop assurance level requirements.
4. Manual decisions require authority and rationale.
5. Users have ways to know status and request appropriate support.

## 4. Retrying Without Weakening the Process

### 4.1. Specify Clearly Which Step Must Be Redone

If a document photo has glare, the system can request recapturing the document. Do not force users to repeat the whole workflow when other steps remain valid and reusable per policy.

Conversely, when a user switches to evidence from a new capture attempt, identify which dependent results are invalidated:

```text
Document photo replaced:
    image quality check must re-run
    image authenticity validation must re-run
    extracted fields from image must update
    portrait matching against old photo may no longer be usable
    aggregate decision must be recomputed
```

Do not combine validation results from an old photo with verification of a new photo without verifying their relationship.

### 4.2. Limiting and Throttling Retries

A retry policy must define:

- Allowed retry counts and windows per error type.
- Conditions requiring waiting, switching methods, or further review.
- How multiple attempts link within the same application.
- How to limit bots and external service costs.
- Expiration conditions of evidence, sessions, and existing results.

Limits must reflect real systems and applicable requirements. No universal retry count follows solely from the term "proofing failure".

Unlimited retries can let attackers try repeatedly until an algorithm falsely accepts. Overly rigid limits can lock out legitimate users on weak devices. Hence, clear next steps are needed when automatic retries run out.

### 4.3. System Errors Should Not Consume Attempts Like User Errors

Suppose a cross-check provider goes down for ten minutes. If every timeout costs Hương an attempt, she could be locked out despite supplying accurate information.

In the example, the backend separates technical retries from evidence-capture retries. Technical jobs can re-run on a schedule with backoff and the same idempotency key; users are notified that the application is pending.

If unable to finish within the deadline, the system closes or routes the transaction per policy. It never flips a mandatory check to PASS just to stop keeping the user waiting.

### 4.4. Do Not Create Mechanisms to Falsely Lock Out Others

An attacker can send multiple failed requests using a victim's information to block that person from registering.

Avoid policies like "anyone failing this document number multiple times permanently locks all related accounts". Limits should bind to context, request source, and suitable signals; measures affecting existing accounts need separate evaluation.

## 5. Switching Methods, Handling Exceptions, and Appeals

### 5.1. Method Switching Differs from Skipping Checks

Options may include using other accepted evidence, moving from self-service to an attended session, or using an approved exception workflow.

For example, Hương cannot complete capturing with her current camera. If the organization offers an attended method meeting requirements, the application can switch to that method. Record steps already executed and remaining steps.

Do not replace a mandatory verification step with questions about public data just because the user faces difficulty. The new method needs its own basis and applicability conditions.

### 5.2. Role of the Trusted Referee

A trusted referee is trained to handle cases standard paths cannot resolve. This person must examine evidence, circumstances, and permitted workflows—not merely click a button ignoring errors.

In the example where Hương changed her name, the application may need supplemental evidence of the attribute change. A user's plausible explanation is an input for review, not a replacement for evaluating grounds per policy.

Handling records should capture:

| Item | Purpose |
| --- | --- |
| Escalation reason | Know why standard flow did not complete |
| Existing steps and results | Avoid unnecessary duplicate checks and omissions |
| Supplemental basis | Explain decision after review |
| Handler and authority | Establish accountability |
| Decision and rationale | Enable auditing, tracking, and appeal resolution |

### 5.3. Appeals and Redress

**Redress** is a mechanism helping users resolve errors, hardships, or harms related to the workflow. It is not merely a feedback inbox.

In the contractor portal, a helpful workflow may include:

1. Receiving requests and issuing reference IDs.
2. Protecting communication channels; defining permitted disclosure scope.
3. Gathering items needing clarification and routing to the right authorized person.
4. Reviewing source data, old decisions, and supplemental evidence.
5. Notifying results, next steps, and fixing related data when needed.
6. Tracking whether the issue was resolved or remains open.

NIST requires easy-to-find, easy-to-use redress mechanisms evaluated for effectiveness, including proofing failures and delays. [NIST — Redress Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

Appeal channels can also be abused to extract data or hijack accounts. Therefore, disclosing sensitive info and changing account subjects still require separate controls.

## 6. Clear and Bounded User Notices

### 6.1. Every Notice Needs a Next Action

| Situation | Illustrative Notice |
| --- | --- |
| Insufficient image quality | "Glare covers the info section. Please retake the photo under even lighting." |
| Cross-check service outage | "Checks could not finish because a service is temporarily unavailable. You may return later." |
| Supplemental evidence needed | "We need additional info to finish checks. Please view accepted options." |
| Review needed | "Your application needs further review. You can track it with this request ID." |
| Current workflow not met | "We could not complete verification with the provided info. You may request review or choose another method if available." |
| Transaction expired | "This verification attempt expired. Please start a new attempt per instructions." |

Systems should keep notices consistent with actual states. "Photo received" is not "verification complete"; "pending" is not "rejected".

NIST emphasizes plain language, accessible support, and evaluating experiences with representative users. [NIST — Customer Experience Considerations](https://pages.nist.gov/800-63-4/sp800-63a/customer/).

### 6.2. Do Not Turn Error Messages into Identity-Probing Tools

A public API should not respond like:

```text
Document number exists.
Name you entered is off by two characters.
Date of birth is correct.
Current account belongs to email: huong...
```

That response sequence lets others test stolen data and discover accounts.

Designs should separate info helping users fix actions from sensitive cross-check data. You can guide retaking a photo without disclosing which source holds the record or which fields match someone else's data.

Info sent via email or SMS must also evaluate recipient-address trust. An address freshly typed by the registrant does not automatically become a safe place to send dossier details or existing account info.

### 6.3. Keep Internal Codes Separate from Display Copy

The backend can log `ATTRIBUTE_SOURCE_UNAVAILABLE` while the UI displays easy-to-follow instructions. Never expose stack traces, database names, or internal anti-fraud rule details to users.

Support request IDs help look up cases yet are not authentication evidence. Knowing an application ID does not grant permission to view document photos or modify related accounts.

## 7. State Models and Storing Decisions

### 7.1. Separate Workflow Status from Risk Conclusions

An illustrative model:

```json
{
  "case_id": "case-1042",
  "attempt_id": "attempt-03",
  "policy_version": "contractor-proofing-v4",
  "evidence_revision": 2,
  "target_ial": "IAL2",
  "attempt_state": "REVIEW_REQUIRED",
  "achieved_ial": null,
  "affected_stage": "VERIFICATION",
  "reason_code": "BIOMETRIC_RESULT_INCONCLUSIVE",
  "fraud_disposition": "NOT_DETERMINED",
  "next_action": "OFFER_APPROVED_REVIEW_PATH"
}
```

In the example, `target_ial` states the goal. `achieved_ial=null` means the attempt has not established an achieved level; it does not describe all historical evidence or proofing runs of the user.

`fraud_disposition` is a separate field. Users needing further review are not automatically recorded as fraudulent.

### 7.2. Attempt States

| Illustrative State | Meaning | Eligible to Complete Proofing? |
| --- | --- | --- |
| IN_PROGRESS | Steps still processing | Not yet |
| RETRY_REQUIRED | Must redo a specific step | Not yet |
| DEPENDENCY_PENDING | Waiting on required service or result | Not yet |
| REVIEW_REQUIRED | Needs approved review path | Not yet |
| NOT_MET | Attempt ended without meeting goal | No for that goal |
| EXPIRED | Attempt expired | No |
| WITHDRAWN | User withdrew from attempt | No |
| PROOFED | Eligible and passing decision recorded | Can proceed to enrollment per policy |

This is the lesson's model, not a standard enum list for every product.

A terminated attempt must not be automatically reopened by late-arriving callbacks. If the user is allowed to appeal or retry, the system creates a new attempt or decision version linked to history.

### 7.3. Preserve History When Decisions Change

For instance, the first attempt did not complete because the cross-check source had not updated a name. After review, Hương provides valid grounds and the supplemental workflow completes.

Records should show:

```text
attempt-01:
    decision: NOT_MET
    reason: unresolved attribute conflict

review-01:
    related: attempt-01
    supplemental basis: protected reference
    handler: authorized staff identifier

attempt-02:
    inherits still-valid results per policy
    runs supplemental checks
    new decision: PROOFED
```

Do not delete old failure reasons or overwrite every historical record to success. History helps explain changes and identify which applications received which results.

A decision changing after adding evidence also does not mean the initial algorithm erred. Distinguish new data from correcting an erroneous decision on the same data.

## 8. Handling Asynchronous Results Safely

### 8.1. Integration Faults to Anticipate

In a multi-provider system, the following can occur:

- Duplicate webhook deliveries.
- Results from an old attempt arriving after a new one.
- User replaces a photo yet the provider still returns results for the prior photo.
- Two processes concurrently aggregating decisions.
- Transaction expired while external job was still running.
- New checker deployed while callback belongs to old policy version.

The backend must fully verify relationships among event, provider job, attempt, and evidence set. User application ID alone is insufficient.

### 8.2. Illustrative Pseudocode

```text
on_component_result(event):
    require(authentic_event_from_expected_provider(event))
    require(valid_event_format_and_time_window(event))

    begin_database_transaction()

    attempt = load_attempt_for_update(event.attempt_id)
    require(attempt exists)
    require(provider_job_belongs_to_attempt(event.job_id, attempt))
    require(event.evidence_revision == attempt.evidence_revision)

    if already_processed(event.event_id):
        return_previous_acknowledgement()

    if attempt.is_terminal():
        record_ignored_late_event_reference(event, attempt)
        commit_database_transaction()
        return_acknowledgement()

    if now >= attempt.expires_at:
        move_to_expired(attempt)
        record_processed_event_reference(event)
        commit_database_transaction()
        return_acknowledgement()

    policy = load_exact_policy_version(attempt.policy_version)
    result = interpret_component_result(event, policy)

    store_component_result(attempt, result)
    record_processed_event_reference(event)

    if result.is_technical_failure():
        set_state_by_retry_policy(attempt, DEPENDENCY_PENDING)
    else if result.is_inconclusive():
        set_retry_or_review_state(attempt, policy)
    else if result.fails_required_check():
        set_not_met_or_review_state(attempt, policy)
    else:
        decision = evaluate_all_current_requirements(attempt, policy)

        if decision.all_requirements_satisfied:
            require(no_unresolved_blocking_issue(attempt))
            create_immutable_proofing_decision_once(attempt, decision)
            set_state(attempt, PROOFED)
        else:
            set_state_from_full_evaluation(attempt, decision)

    append_audit_event(attempt)
    commit_database_transaction()
```

`evaluate_all_current_requirements` must inspect the entire active result set. A new PASS result does not automatically erase a mandatory failure at another step.

State checking, result recording, and decision transitions are protected from concurrent processing. Across multiple instances, an in-memory variable alone is not enough to guarantee a decision is created only once.

### 8.3. Protecting User Actions

Retry requests, supplemental submissions, or review requests also need context and authorization checks. The frontend must never pick someone else's `attempt_id` or send `achieved_ial` for the backend to trust.

If the user redoes capture, the backend increments the evidence revision and marks dependent results for recomputation. Old results can be kept for auditing, yet must never silently attach to the new photo.

Subsequent steps like binding authenticators must rely on valid decisions and the right subject—not just the browser loading a "complete" page.

## 9. Impact on Accounts, Sessions, and Authorization

### 9.1. New Registrations

If the service requires proofing to a defined level before activation, unpassed applications must not receive permissions of completed users.

Organizations may offer a policy-defined restricted functional area, such as tracking requests or contacting support. This must be explicitly designed; it does not mean the system proved identity at the target level.

Registering an authenticator on an unproofed account also does not turn that account into a verified-identity account. Actual status and assurance level must be recorded accurately.

### 9.2. Assurance Elevation on Existing Accounts

Suppose Hương already holds a valid account yet is asked for supplemental proofing before accessing sensitive data. A failed elevation attempt does not confirm all prior activity was fraudulent.

Existing permissions can remain within permitted scope while blocking actions needing the higher level, if organizational risk assessment and policy allow. If account takeover indicators appear, perform security handling with corresponding grounds and scope.

Prevent a new proofing request initiated by someone else from becoming a mechanism to immediately disable a victim's legitimate account.

### 9.3. Re-Proofing During Account Recovery

In recovery, the key goal is returning control to the right person. Knowing a name, document number, or email once seen in a record is insufficient on its own to bind a new key.

If required proofing fails, the system lacks basis to complete recovery along that path. Route to approved workflows while protecting existing sessions and authenticators per policy.

Do not let support skip mandatory steps simply because the requester supplies an appeal ID.

### 9.4. Assurance Info Transferred via SSO

When a CSP or IdP provides assurance info to apps, data must describe achieved outcomes. Do not emit attributes claiming a target level was met merely because the user started the workflow.

If a prior proofing result is discovered wrong, identify affected relying parties, accounts, and sessions to execute appropriate handling.

NIST requires subscriber records to document achieved IAL, proofing methods, exceptions, and linked authenticators. This grounds separating check history from a context-free `verified=true` flag. [NIST — Subscriber Accounts](https://pages.nist.gov/800-63-4/sp800-63a/accounts/).

### 9.5. Preserving Boundaries with Access Permissions

A verified identity still needs appropriate permissions to access resources. With RBAC, ABAC, and the principle of least privilege, applications must check roles, work relationships, resources, and actions.

A failed proofing run also does not allow concluding anything about the identities of workloads or service accounts that user previously created. Machine identities and their governance relationships must be managed within their own scope.

## 10. Data, Auditing, and Incident Handling

### 10.1. Record Enough to Explain Decisions

An audit event can contain:

```json
{
  "event": "proofing_attempt_concluded",
  "case_id": "case-1042",
  "attempt_id": "attempt-03",
  "outcome": "NOT_MET",
  "affected_stage": "VALIDATION",
  "reason_code": "REQUIRED_ATTRIBUTE_UNRESOLVED",
  "policy_version": "contractor-proofing-v4",
  "decision_revision": 1,
  "result_set_reference": "result-set-82a"
}
```

If a reviewer made the decision, include a handler reference and rationale in a protected record. Logs do not need to copy document photos, facial templates, OTP codes, tokens, or another person's record content.

For suspected cases, store explicit suspicion status rather than attaching confirmed-fraud labels before investigation concludes.

### 10.2. Failed Applications Still Contain Sensitive Data

Failing to create an account does not remove protection responsibilities for collected data.

Define purpose and retention periods for each group: raw media, check results, review records, logs, and appeal materials. Copies at providers or subprocessors fall within management scope too.

NIST emphasizes data minimization, purpose limitation, and resolution mechanisms for personal information issues. Collecting far more data after every failure can raise risk without necessarily solving root causes. [NIST — Privacy Considerations](https://pages.nist.gov/800-63-4/sp800-63a/privacy/).

### 10.3. When Many People Fail Together

A sudden error spike can originate from:

- Provider or reference source outage.
- Incompatible SDK update.
- Configuration or threshold change.
- Newly unsupported document type.
- Shifts in device distribution or capture conditions.
- An attack campaign.

Operations teams must correlate timestamps, versions, and error types before picking remedies. If caused by bad deployment, pausing the failing path or rolling back to an evaluated version while assisting affected applications may be necessary.

Lowering thresholds so every application passes is not an appropriate technical fix.

## 11. Measuring Failures Without Misreading Numbers

### 11.1. Pick the Right Unit of Measurement

| Metric | Must Clarify |
| --- | --- |
| Completion rate | Counted per person, application, or attempt? |
| Errors by stage | Collection, resolution, validation, verification, or enrollment? |
| Technical errors | How many applications affected, not just failed request counts |
| Successful retries | Succeeds after how many tries and within what duration? |
| Escalated to review | How many applications, wait times, and outcomes? |
| Appeals | Did they resolve issues and fix related data? |
| False rejections | Is there grounded confirmation legitimate users were rejected? |
| Confirmed fraud | Are there investigation outcomes and proper observation windows? |

Not every incomplete application can be treated as a false rejection. Some users withdraw, some transactions expire, some remain pending, and some genuinely fail requirements.

Similarly, decision-reversal rates after review do not automatically equal algorithm error rates: outcomes can change because users supplied new evidence.

### 11.2. Example of an Application Cohort

Figures below are hypothetical, calculated over 1,000 applications in the same observation window:

| End-of-Period Status | Applications |
| --- | ---: |
| Successfully proofed | 720 |
| Pending review | 120 |
| Concluded not met | 60 |
| Expired | 70 |
| User withdrew | 30 |
| Total | 1,000 |

Successful completion rate at measurement time is 720/1,000 = 72%.

Computing only 720/(720 + 60) yields about 92.3%, reflecting success rate across the two selected statuses. It does not reflect the experience of everyone who started.

To compare before and after changes, keep calculations consistent, check whether pending applications had enough time to finish, and segment by method, device, evidence type, or user group when justified and under proper data-handling conditions.

NIST considers both impersonation risks and risks of legitimate users failing to complete workflows, and requires evaluating and improving identity risk management. [NIST — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/).

## 12. Design Test Scenarios

The scenarios below are recommendations for the illustrative system, not test results from a production deployment.

| Scenario | Expected Outcome |
| --- | --- |
| Reference source times out while other steps PASS | Hold appropriate status; do not complete yet |
| User retakes photo and old photo callback arrives late | Do not apply old result to new photo |
| One PASS webhook sent repeatedly | Do not create duplicate decisions or accounts |
| PASS result arrives after attempt became NOT_MET | Do not automatically reopen terminated decision |
| Someone sends result for another person's attempt | Reject binding or access |
| Two processes concurrently aggregate results | Create only one effective decision |
| Biometric search reports duplicate record | Execute required review before rejection decision |
| Retries exhausted due to poor photo quality | Provide suitable next path instead of infinite loop |
| Staff without permission edits decision | Disallow action |
| User appeals with new evidence | Record review history and new decision; keep old decision |
| Assurance elevation fails on existing account | Apply right policy to account and related actions |
| Error API probed to enumerate data | Do not leak source info or others' records |

When handling a proofing failure, the design must answer four questions: which step remains unfinished, how certain is the cause, what can the user do next, and what is the system currently permitted to assert about the identity? Those four answers help IAM preserve access for the right subject while offering resolution paths to legitimate users.
