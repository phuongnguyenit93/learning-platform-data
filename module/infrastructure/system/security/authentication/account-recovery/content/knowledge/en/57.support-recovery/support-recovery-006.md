# Support denial workflow

## 1. Why does denying recovery need a separate workflow?

In an account recovery system, support may receive requests from users who lost their password, MFA phone, passkey, or last authentication device. Some requests lack sufficient evidence; some show signs of spoofing; others fall outside the scope that the support channel is permitted to handle. In those cases, the right decision may be **not permitting recovery through the current request**.

However, simply clicking a "Reject" button is not enough. The system must also ensure the decision does not accidentally lock a victim's account, does not disclose whether an account exists, does not leave an issued token usable, and does not turn the appeals channel into a bypass around verification.

**Support denial workflow** is the sequence of steps for intake, classification, decisioning, terminating the case's authority, notifying, and providing appropriate continuation paths when a recovery request is not approved.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this workflow must uphold two goals simultaneously:

- Do not hand account control to someone who has not proven sufficient authority.
- Help legitimate account owners understand the limits of the current request and know what options remain.

An important principle: **denying a recovery request does not mean confirming the requester is an attacker**. Evidence may be insufficient because a real user lost multiple authentication factors. Phrasing, audit data, and account-protection actions must reflect that exact level of certainty.

## 2. Identifying the exact target being denied

Separate four frequently confused entities:

| Entity | Meaning | Impact when case is denied |
|---|---|---|
| Contact person | Person currently talking to support | Not guaranteed to be the account owner |
| Recovery case | Record handling a specific request | Can transition to terminal state `DENIED` |
| Recovery artifact | Token, link, or limited session bound to the case | No longer permitted for completing recovery of the terminated case |
| Underlying account | Account the contact wants to regain access to | Not automatically locked, deleted, or stripped of authentication factors |

If a stranger only needs to know an email address to create a request and get the corresponding account locked when denied, the workflow has become a denial-of-service tool against victims.

Similarly, do not revoke all active login sessions just because a case failed verification. Account-wide session revocation belongs to a separate risk-response workflow and requires appropriate signals, authority, and policy. A denied case can feed data into that workflow, but does not by itself grant authority to execute it.

## 3. Distinguishing denial from pending states

Not every situation where recovery authority cannot yet be granted should become `DENIED`.

| Outcome | When used | Next direction |
|---|---|---|
| `NEEDS_INFORMATION` | Valid supplemental verification steps remain that the user can perform | State clearly the permitted supplemental info and case deadline |
| `PENDING_REVIEW` | Evaluation by authorized personnel or specialist team is needed | Route appropriately while preserving permission boundaries |
| `RETRY_LATER` | Verification service is temporarily unavailable | Allow retry per policy without labeling as fraud |
| `DENIED` | Current request fails conditions or is not permitted to continue | Terminate case, invalidate case recovery authority, notify appropriately |
| `EXPIRED` | Case or evidence expired before completion | Require starting anew via current workflow if permitted |
| `CANCELLED` | Request cancelled under valid conditions | Terminate case without inferring a denial decision |

These names are an illustrative model. Real systems may use different status sets, but must preserve the semantic distinctions.

For example: the evidence-checking system hits a connection error. That is an operational issue, not proof the user is ineligible. Switching immediately to `DENIED` makes the user suffer from infrastructure failures and skews support quality metrics.

Another case: policy accepts only an evidence type the requester no longer has. If no approved alternative verification path exists, support must deny the current case. Do not invent easily guessable questions like a coworker's name, public purchase history, or a new phone number to replace mandatory criteria.

## 4. Classifying reasons: detailed internally, appropriate externally

Decisions need reasons specific enough for audit, yet not every internal reason should be disclosed to the contact.

Examples of internal reason codes:

| Illustrative code | Internal meaning | External response approach |
|---|---|---|
| `EVIDENCE_REQUIREMENTS_NOT_MET` | Evidence evaluated but failed policy requirements | Unable to verify recovery eligibility through this request |
| `REQUIRED_FACTOR_UNAVAILABLE` | Mandatory factor missing and no permitted alternative path exists | Guide to approved methods, if available |
| `UNSUPPORTED_RECOVERY_ROUTE` | Current channel lacks authority for this request type | Direct to the appropriate official channel without promising outcomes |
| `CONFIRMED_POLICY_PROHIBITION` | Established policy condition prohibits handling | Communicate handling limits using approved templates |
| `CONFIRMED_ABUSE` | Abuse concluded by a trusted evaluation source | General response; detection details remain internal only |

"Insufficient evidence" and "confirmed abuse" are two distinct conclusions. Do not assign fraud codes just to close tickets faster.

Responses should not disclose:

- Registered email addresses, phone numbers, or devices of an unverified account.
- Whether the account has active passkeys, MFA, or login sessions.
- Risk thresholds, signal weights, or which anti-fraud check failed.
- Which partial pieces of evidence were right so a tester can adjust the rest.
- Personal info of the account owner or the staff member who made the decision.

The level of detail displayed depends on the channel's authentication level. A mailbox just provided by the contact is not implicitly a channel trusted by the account.

## 5. Processing flow from intake to termination

```mermaid
flowchart TD
    A[Receive request via official channel] --> B[Read case and policy version]
    B --> C[Check state and current evidence]
    C --> D{Sufficient basis for decision?}
    D -->|Missing info that can be added| E[NEEDS_INFORMATION]
    D -->|Needs other authority| F[PENDING_REVIEW]
    D -->|Temporary error| G[RETRY_LATER]
    D -->|Yes| H{Meets recovery conditions?}
    H -->|Yes| I[Route to separate approval flow]
    H -->|No| J[Record DENIED decision with concurrency control]
    J --> K[Close case recovery authority]
    K --> L[Emit notification event via outbox]
    L --> M[Notify appropriate to channel]
    M --> N[Guide appeal or permitted alternative path]
```

### Step 1 — Bind contact to the exact case

Support must identify which case, which system, and what state is being handled. The case reference is for routing only; knowing it does not prove rights to the account.

Do not mix evidence from two different cases just because the contact says both belong to the same person. Linking records requires grounds and system-permitted access controls.

### Step 2 — Check decision inputs

Read evaluation results from trusted sources, including policy version, evidence validity, and risk state. Separate contact-declared claims from verification system conclusions.

An attachment named "verification-passed.pdf" or a `verified=true` field in a form is not a trusted verification result. Agents must also not ignore warnings just because the contact tells an urgent story or claims to be an executive.

### Step 3 — Choose the exact outcome type

If valid information collection steps remain, use the awaiting-information state. If specialist evaluation is needed, route it. If continuation is impossible under policy and data is sufficient to conclude, propose denial.

In sensitive cases, policy may require a second person to check the decision. This is an authority control; it does not allow two people to agree and skip ownership proof requirements.

### Step 4 — Record decision and close recovery completion capability

Decisions must be persisted durably, versioned, and conflict-protected. Once `DENIED` takes effect, any recovery completion operation must re-check current case state and be rejected.

Deleting tokens in one table or sending a revocation command via a queue alone is insufficient: tokens may be cached, or another request may have read stale data. Password change, MFA removal, or new passkey binding points must check case conditions directly inside the corresponding security update boundary.

### Step 5 — Notify through appropriate channels

Reply to the contact with disclosable content. If alerting the account owner is required, use previously trusted channels and apply rate limits; do not use a new channel provided by the contact as the destination for sensitive details.

### Step 6 — Open controlled continuation paths

Explain remaining options: try registered self-service methods, supplement evidence via permitted paths, or submit an appeal. If no valid options remain, state the limits clearly instead of promising a future contact will grant access.

## 6. State model and security invariants

A minimal model may permit these state transitions:

```text
OPEN -> NEEDS_INFORMATION -> UNDER_REVIEW
OPEN -> UNDER_REVIEW
UNDER_REVIEW -> PENDING_REVIEW -> UNDER_REVIEW
UNDER_REVIEW -> DENIED
UNDER_REVIEW -> APPROVED
OPEN / NEEDS_INFORMATION / UNDER_REVIEW -> EXPIRED
```

In this model, `DENIED` is a terminal state for a review cycle. An appeal creates a re-review record linked to the prior decision rather than silently flipping the old case to `APPROVED`. Another design may reuse the same case with version history, but must preserve the old decision and require an explicit new review.

Invariants to uphold:

1. An effective case carries at most one final decision per version.
2. A `DENIED` case cannot be used to change passwords, remove MFA, or enroll new authentication factors.
3. Contacts cannot supply internal reason codes or verification results to steer the decision.
4. A denial decision does not modify email, phone number, passkeys, or sessions of the underlying account.
5. An appeal does not make old tokens valid again.
6. Notification delivery failure does not roll back a saved decision.
7. Every decision carries an audit trail of the executing person or service, applicable policy, and required evidence references.

"Forbidding token reuse from a denied case" must be enforced on the backend. Hiding a UI button or closing a chat thread does not create a security boundary.

## 7. Java illustration of an outcome classifier

The following example illustrates differences among missing info, temporary error, routing, and denial. This is the decision model portion; it does not yet implement authorization, data transactions, version checks, or authenticator updates.

```java
public final class SupportDenialPolicy {
    public enum EvidenceResult {
        SUFFICIENT, INSUFFICIENT, INCOMPLETE, UNAVAILABLE
    }

    public enum RiskResult {
        CLEAR, REVIEW_REQUIRED, CONFIRMED_ABUSE, UNAVAILABLE
    }

    public enum Outcome {
        CONTINUE_APPROVAL_FLOW,
        NEEDS_INFORMATION,
        PENDING_REVIEW,
        RETRY_LATER,
        DENIED
    }

    public enum Reason {
        REQUIREMENTS_MET,
        EVIDENCE_INCOMPLETE,
        EVIDENCE_REQUIREMENTS_NOT_MET,
        SPECIALIST_REVIEW_REQUIRED,
        VERIFICATION_TEMPORARILY_UNAVAILABLE,
        CONFIRMED_POLICY_PROHIBITION,
        CONFIRMED_ABUSE
    }

    public record TrustedAssessment(
        EvidenceResult evidence,
        RiskResult risk,
        boolean confirmedPolicyProhibition
    ) {}

    public record Decision(Outcome outcome, Reason internalReason) {}

    public Decision decide(TrustedAssessment assessment) {
        if (assessment == null
                || assessment.evidence() == null
                || assessment.risk() == null) {
            throw new IllegalArgumentException("Missing trusted assessment");
        }

        if (assessment.confirmedPolicyProhibition()) {
            return new Decision(
                Outcome.DENIED,
                Reason.CONFIRMED_POLICY_PROHIBITION
            );
        }

        if (assessment.risk() == RiskResult.CONFIRMED_ABUSE) {
            return new Decision(Outcome.DENIED, Reason.CONFIRMED_ABUSE);
        }

        if (assessment.risk() == RiskResult.REVIEW_REQUIRED) {
            return new Decision(
                Outcome.PENDING_REVIEW,
                Reason.SPECIALIST_REVIEW_REQUIRED
            );
        }

        if (assessment.evidence() == EvidenceResult.UNAVAILABLE
                || assessment.risk() == RiskResult.UNAVAILABLE) {
            return new Decision(
                Outcome.RETRY_LATER,
                Reason.VERIFICATION_TEMPORARILY_UNAVAILABLE
            );
        }

        if (assessment.evidence() == EvidenceResult.INCOMPLETE) {
            return new Decision(
                Outcome.NEEDS_INFORMATION,
                Reason.EVIDENCE_INCOMPLETE
            );
        }

        if (assessment.evidence() == EvidenceResult.INSUFFICIENT) {
            return new Decision(
                Outcome.DENIED,
                Reason.EVIDENCE_REQUIREMENTS_NOT_MET
            );
        }

        return new Decision(
            Outcome.CONTINUE_APPROVAL_FLOW,
            Reason.REQUIREMENTS_MET
        );
    }
}
```

`TrustedAssessment` must be produced by a backend-controlled evaluation pipeline, not accepted verbatim as this record from user JSON. The type name only expresses intent; the name itself does not make data trustworthy.

Precedence in the example is a policy choice: an established prohibition or confirmed abuse conclusion may suffice to deny immediately; specialist review requirements are held for handling; temporary errors are not interpreted as unmet eligibility. The system must explicitly define the precedence matching real policy.

`CONTINUE_APPROVAL_FLOW` also does not yet mean changing credentials is permitted. The approval flow must still check authority, assessment freshness, and all mandatory conditions before any account-impacting operation.

## 8. Preventing races between denial and recovery completion

Suppose agent A opens a case at version 12. Simultaneously, agent B or an automated flow processes the case. If A writes a decision without checking version, the decision may overwrite a changed state.

One implementation approach is conditional updates:

```sql
UPDATE recovery_case
SET state = 'DENIED',
    decision_id = :decision_id,
    denial_reason = :internal_reason,
    policy_version = :policy_version,
    decided_by = :actor_id,
    decided_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :case_id
  AND state = 'UNDER_REVIEW'
  AND version = :expected_version;
```

If rows updated is 0, the system must re-read state. The case may have already completed, been denied by the same operation, or moved to another state. Do not automatically treat all cases as success and do not overwrite with an unconditional statement.

A typical denial transaction includes:

1. Check actor permissions and case scope.
2. Verify current state, version, and assessment being used.
3. Record `DENIED` decision via conditional update or appropriate lock.
4. Mark artifacts belonging to the case as no longer usable for recovery.
5. Write minimal audit event and notification event to outbox.
6. Commit transaction before executing external notification delivery.

If recovery tokens are shared with another flow, ownership must be clearly identified before revocation; do not use broad email-only conditions to revoke the entire account.

The recovery completion flow must also synchronize on the same authoritative state. For example, both flows lock the case record, and only the winning flow can transition state or modify authentication factors within the proper transaction. If the denial decision commits first, the completion flow must fail. If recovery already completed first, one cannot pretend to retroactively deny to erase what occurred; record the current state and handle aftermath via a separate process.

When data spans multiple services, design a final authorization gate and clear coordination mechanism. Do not assume asynchronous revocation events always arrive before password-change requests.

## 9. Idempotency and reliable notification delivery

An agent may click the button again due to UI lag; a request may be retried after a timeout. A repeated denial action should not spawn multiple decisions or multiple emails.

An idempotency key bound to actor, case, and operation type can be used alongside a uniqueness constraint in storage. The retry payload must match the original operation. Using the same key with a different case or different decision content must be detected, not treated as a new valid request.

After a successful transaction, the outbox contains an event such as:

```json
{
  "eventType": "RECOVERY_CASE_DENIED",
  "decisionId": "dec_example_814",
  "caseId": "rc_example_392",
  "templateKey": "RECOVERY_UNABLE_TO_VERIFY",
  "notificationPolicyVersion": "notify-policy-example-v3"
}
```

The example intentionally omits tokens, documents, or fraud detection reasons. The notification service obtains recipient lists from policy and trusted context, not from an arbitrary address in the event.

Delivery systems typically must tolerate at-least-once delivery, so consumers need deduplication keyed by something like `(decisionId, recipientReference, templateKey)`. On delivery failure, keep the decision and retry within operational bounds. Do not reopen the case or create a new recovery token just to fix an email delivery error.

A successfully delivered event does not prove the email reached the inbox or the user read it. Decision status, delivery status, and engagement status are separate pieces of data.

## 10. Designing denial notifications

A good response can include four parts:

1. Outcome for the current request.
2. Disclosable explanation limits.
3. Permitted next steps.
4. Warning not to share authentication secrets with support.

Example for correspondence that has not proven ownership:

> We have not been able to verify recovery eligibility through this request, so we cannot proceed with changing sign-in credentials. You may use any remaining accessible registered recovery methods or submit a review request via official channels. The reference code is only for tracking the request. Support will not ask you to send passwords, OTP codes, or recovery codes in chat.

If the case is eligible for appeal, add the official link and process info per actual policy. Do not promise timelines or outcomes the service does not commit to.

Avoid statements like:

- "There is no account with this email in our system."
- "You only got the date of birth wrong; the phone number was right."
- "Your IP address exceeded the limit of 7 attempts and was blocked."
- "Send your OTP to a senior agent to get an exception."
- "The account has been permanently locked" when in reality only one case was denied.

Generic messages alone do not solve all account enumeration. Response codes, UI behavior, processing times, case-code lookup capabilities, and follow-up notifications must also not leak account state. That must be designed consistently across all support channels.

For notifications sent to the account owner's trusted channel, context-appropriate account-protection guidance may be included. However, prevent bad actors from creating bulk cases to cause email storms or trick users into following dangerous links. Links in denial notifications must not carry authority to change passwords or bypass MFA.

## 11. Appeals and new requests

An appeal is an opportunity to review a decision or receive new evidence per policy, not a reward for repeated contact.

An appeal record should capture:

- Reference to the prior case and decision.
- Reason for requesting review, at the permitted data collection level.
- New evidence or stated procedural error.
- Authorized reviewer and independence requirements if policy demands.
- Policy version and re-review outcome.

Contacts must not access the full case simply by knowing `caseId` or `decisionId`. The appeals portal must have separate access controls, and reference IDs must not serve as bearer credentials for sensitive data.

If the decision is overturned, issue new recovery authority with its own scope and expiration after fully satisfying current conditions. Do not reactivate old tokens from a denied case, as tokens may have been exposed or lost required freshness.

If no new evidence exists and the decision remains correct, staff can uphold the outcome and provide clear instructions. Changing shifts, handlers, or the contact's urgent tone does not lower verification standards.

Avoid fake escape hatches like "just create a new account" if the old account holds data, ownership, or assets that cannot transfer automatically. Only suggest alternatives supported by the product without implying data or access transfers automatically.

## 12. Preventing abuse without harming account owners

The support denial workflow can be exploited in several ways:

| Abuse method | Risk | Appropriate control |
|---|---|---|
| Creating many cases targeting one account | Locking or harassing the victim | Rate limit across multiple signals; never auto-lock account by case count alone |
| Retrying with multiple agents | Finding someone easier to convince | Shared decision history and consistent policy |
| Impersonating a manager to demand exceptions | Bypassing verification | System-enforced authorization, not self-claims |
| Sending sensitive documents into chat | Data exposure and storage burden | Collect only via approved channels, per minimal need |
| Continuous appeals | Consuming support resources | Transparent quotas and re-review criteria with proper support path |
| Abusing denial notifications | Email storms or phishing | Deduplication, send limits, and content carrying no recovery authority |

Do not rate-limit by a single IP alone: many legitimate users share networks, while attackers switch networks. Nor limit solely by account identifier: that lets outsiders exhaust the victim's quota. Combine signals with rightly scoped throttling while keeping support paths open for legitimate users.

Differences in language, accessibility, or phrasing are not proof of fraud. Clearer explanations or accessibility assistance can be provided while maintaining recovery proof requirements.

## 13. Audit, access permissions, and sensitive data

A decision record should suffice to answer: who did what, to which case, based on which conclusion, under which policy, and at which state version.

Commonly useful fields:

```text
decision_id
case_id
previous_state / resulting_state
expected_case_version / resulting_case_version
actor_reference / actor_role
internal_reason_code
policy_version
assessment_reference
evidence_reference_list
decided_at
correlation_id
notification_event_reference
```

Evidence references do not mean copying documents into audit logs. Logs must not contain passwords, OTPs, recovery codes, full tokens, or document photos. Free-form notes also need limits and guidance because staff may inadvertently paste sensitive data.

Permission to read internal reasons, permission to read evidence, and permission to decide are separate permissions. Communication-handling agents do not necessarily need to see full identity documents; auditors do not necessarily have authority to approve recovery.

Retention periods for cases, evidence, events, and logs must follow data policies applicable to each type. Do not pick one generic number of days merely for implementation convenience. When retention for investigation is needed, holds must be justified and scoped rather than keeping everything forever by default.

## 14. End-to-end scenario

Lan lost her phone containing her MFA app and no longer has access to her passkey device. Someone contacts support from a new email claiming to be Lan, presents a screenshot of a public profile, and demands immediate MFA removal due to an important meeting.

Staff carry out the steps:

1. Create a case via the official channel and explain that opening a case does not grant account access.
2. Guide product-approved recovery options without revealing which factors the account actually has registered.
3. Process evidence through the permitted pipeline. Public photos and an urgent story fail to meet requirements.
4. Determine no valid supplemental steps remain in this case, record internal reason `EVIDENCE_REQUIREMENTS_NOT_MET` and decision `DENIED`.
5. Terminate all recovery authority belonging to the case. The account's email, MFA, passkeys, and valid sessions remain unchanged.
6. Send a general response to the contact; if policy requires alerting the account's trusted channel, execute separately with deduplication and rate limiting.
7. Provide the proper appeals path without promising another agent will waive conditions.

Later, the real Lan finds one of her registered authentication methods. She can use that method via the official flow if it remains valid. The previously denied case does not forbid an account owner from authenticating successfully with other valid evidence.

If Lan submits an appeal with new evidence, the system opens a re-review linked to the old decision. Any new recovery authority emerges only after a new evaluation; old tokens remain unusable.

## 15. Design mistakes to recognize

- **Using denial to handle infrastructure errors:** distorts the nature of the decision and blocks legitimate users.
- **Tying denial to full account lockouts:** lets outsiders cause harm merely by creating failed requests.
- **Closing the ticket while keeping recovery links active:** the UI ended, but backend authority still exists.
- **Revoking tokens asynchronously only:** leaves a window where recovery can still complete with stale state.
- **Disclosing which piece of evidence was right:** turns support into an oracle for testing personal data.
- **Letting staff add ad-hoc verification questions:** creates a bypass weaker than approved policy.
- **Restoring old tokens when accepting an appeal:** breaks time limits and scope of the new review.
- **Storing full documents in logs:** expands the people and systems able to access sensitive data.
- **Ignoring idempotency:** creates duplicate decisions, duplicate emails, and hard-to-explain histories.
- **Treating generic messages as enough against enumeration:** overlooks lookup APIs, status codes, and side channels.

A complete support denial workflow terminates recovery authority for the exact case, records a traceable decision, and provides just enough information for users to proceed along permitted paths. Its safety depends on the boundary between the case and the underlying account, on backend state enforcement, and on maintaining consistent verification standards across every support contact.