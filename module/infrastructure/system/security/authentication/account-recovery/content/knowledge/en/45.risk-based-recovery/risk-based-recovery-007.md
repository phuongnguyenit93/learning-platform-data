# Risk decision explanation

## 1. Explaining risk decisions in account recovery

Risk decision explanation is how the system describes **the decision made, the basis for the decision, the applicable scope, and the next step** in an account recovery case.

Users may lose a password, TOTP, passkey, or authentication device. The recovery system may require additional evidence, pause an operation, route to support, or reject use of a code. If it only displays "Cannot continue", users struggle to know what to do. If it returns all signals and score thresholds, the system may leak account information or help attackers tune their behavior.

Explanation design must simultaneously meet three needs:

- Users understand the status and have an actionable next step.
- Authorized staff understand enough to provide support per procedure.
- Security teams can trace actual decisions for investigation and improvement.

For example, a case is routed to additional checks because the recovery channel recently changed and there is not yet sufficiently strong independent evidence. The user-facing explanation could be: "To continue recovery, you need to complete the additional verification step shown." The internal record stores the exact rules, policy version, and missing evidence.

**Illustrative scope:** reason code names, data structures, APIs, and notification templates in this lesson are example designs. They must be adapted to each service's threat model, recovery methods, and policies.

## 2. Distinguish facts, inferences, policy, and outcomes

An accurate explanation must not turn a risk indicator into a definitive conclusion about identity.

| Component | Example | Meaning |
| --- | --- | --- |
| Observed fact | Recovery email change event occurred at time T | Information with a specific source and timestamp |
| Data quality | Device history source did not respond | Insufficient data yet to assess the corresponding part |
| Risk inference | Signal combination increases uncertainty level | Estimate or classification; can be wrong |
| Policy condition | Replacing MFA requires an accepted evidence set | Mandatory condition of the operation |
| Decision | Require additional verification | Action selected by the system at assessment time |
| Execution outcome | MFA not yet changed | What actually happened after the decision |

"Device not recognized in history" does not mean "the requester is an attacker". "Unable to retrieve data" also does not mean "the user provided wrong information".

A low risk score only reflects assessment within the observed context. It does not by itself prove permission to reset a password, remove MFA, or register a passkey. NIST SP 800-63B-4 states clearly that fraud indicators do not replace authentication factors or automatically change a transaction's AAL. [NIST SP 800-63B-4, Section 2](https://pages.nist.gov/800-63-4/sp800-63b.html#aal)

Explanations must preserve this boundary. Avoid phrasing like "identity verified" when the system has only confirmed the requester can access a single mailbox.

## 3. Separate explanations by authorized audience

One decision record can produce multiple presentations. Viewing permissions must be checked on the server for each access.

| Audience | Appropriate information | Information to restrict |
| --- | --- | --- |
| Person who has not verified rights to the case | Generic intake notice and general guidance | Whether account exists, registered methods, internal signals |
| Person with appropriately verified recovery context | Case status, permitted verification steps, how to reach support | Weights, detection thresholds, intelligence source lists |
| Properly authorized support staff | Business reasons, missing requirements, permitted handling paths | Authentication secrets, investigation data outside job scope |
| Authorized investigation team | Decision chain, basis, policy version, evidence references | Data unnecessary for investigation purposes |

The level of detail does not depend solely on whether the viewer is logged in. The current session may be compromised or lack sufficient assurance for a sensitive operation. A recovery context should only grant narrow privileges bound to the exact case and purpose.

Someone who verified a code sent via email does not implicitly have permission to view full device history, change a phone number, or replace MFA. The system defines viewing scope separately from modification scope.

### 3.1. Do not disclose account existence at initiation

At a public endpoint accepting an email or username, the explanation can use:

> If the information matches an account and an available recovery method exists, instructions will be sent via the registered channel. You can also view general support instructions.

Do not return "This account recently changed its phone number so it is blocked" to anyone entering an email. Such a message both confirms the account exists and leaks security history.

OWASP recommends generic authentication and recovery responses to limit account enumeration; differences in HTTP status or processing time can also leak information even when page content is identical. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

In an illustrative API, the server can return the same `202 Accepted` form for accepted initiation requests. This is a design choice, not a requirement to use 202 for every error. Syntax errors or rate limits can have separate responses, but must not depend on whether the account exists to create an enumeration oracle.

## 4. Design stable and meaningful reason codes

Reason codes are machine-readable identifiers, separate from display wording. Each code needs a definition, generation source, applicability conditions, and disclosure policy.

| Illustrative internal reason code | Definition | Explanation direction for authorized viewers |
| --- | --- | --- |
| `REQUIRED_PROOF_MISSING` | Insufficient evidence yet for the requested operation | Need to complete additional verification |
| `RECENT_RECOVERY_CHANNEL_CHANGE` | Recovery channel changed within the monitoring window | Use notice about additional check requirement if policy allows |
| `ELEVATED_REQUEST_RISK` | Signal combination meets criteria for enhanced handling | Request requires further review |
| `REQUIRED_SIGNAL_UNAVAILABLE` | Missing mandatory data to make the current decision | Cannot complete checks yet; retry or choose support path |
| `CURRENT_PROOF_INVALID` | Current evidence cannot be used | Cannot use this code or link |
| `RECOVERY_CASE_EXPIRED` | Case has expired | Need to restart per instructions |
| `PROTECTED_ACCOUNT_POLICY` | Account or operation has special controls | Must follow the designated workflow |

A code such as `RECENT_RECOVERY_CHANNEL_CHANGE` should not embed the email, phone number, and detection source name inside its string. Contextual data, if it needs to be stored, must live in structured fields with access control.

Do not use natural-language sentences as business keys. Updating translations or fixing typos must not alter logic or break historical links.

### 4.1. Pick a primary reason while keeping related reasons

A case can simultaneously lack evidence, have a high score, and hit a timed-out data source. Do not take the first element of an unordered set and call it the "primary reason".

Policy needs to specify precedence. Example:

1. Conditions making the current operation no longer valid, such as case expiration.
2. Mandatory account protection conditions or confirmed incidents.
3. Insufficient mandatory data.
4. Enhanced control requirement from risk assessment.
5. Missing evidence set on the current recovery path.

This ordering is an example, not a universal rule for all systems. What matters is that the decision engine and presentation layer use the same way of determining causes.

The internal record still retains all relevant reasons. User messages may state only one status and one next step to avoid confusion or over-disclosure.

## 5. Generate the explanation record alongside the decision

Do not wait until a complaint arrives and re-run the current model to guess why the system handled a case yesterday.

An internal structure can look like:

~~~json
{
  "decisionId": "d-example-17",
  "caseRef": "internal-case-ref",
  "evaluatedAt": "2026-11-23T03:00:00Z",
  "policyVersion": "recovery-policy-v8",
  "modelVersion": "rules-v3",
  "action": "ADDITIONAL_REVIEW",
  "primaryReason": "RECENT_RECOVERY_CHANNEL_CHANGE",
  "reasonCodes": [
    "RECENT_RECOVERY_CHANNEL_CHANGE",
    "REQUIRED_PROOF_MISSING"
  ],
  "dataQuality": "COMPLETE_FOR_THIS_POLICY",
  "accountSecurityRevision": 42,
  "evidenceRefs": ["event-ref-101", "proof-evaluation-ref-29"],
  "requiredProofPolicyRef": "factor-replacement-policy-v4",
  "publicTemplateVersion": "vi-recovery-v5",
  "executionStatus": "NOT_EXECUTED"
}
~~~

This is hypothetical data for internal systems. Do not use this raw object as the response of a public endpoint.

Fields must be understood specifically:

- `policyVersion` identifies the policy used, including rule precedence.
- `modelVersion` identifies the scoring model or rule set, if applicable.
- `dataQuality` describes completeness relative to that policy; `COMPLETE` does not mean the system knows everything about the user.
- `evidenceRefs` references events or verification check results; it does not contain OTPs, recovery codes, or tokens.
- `publicTemplateVersion` helps identify which type of message the user received.
- `executionStatus` separates the handling proposal from the account change actually executed.

If data and models allow, store sufficient normalized features to reproduce the evaluation within the permitted retention period. Do not keep all raw data indefinitely solely for reproducibility.

Once data is deleted per policy, the system must reflect the remaining investigation limitations. Do not claim exact reproducibility if the required inputs no longer exist.

## 6. Write clear messages with next steps

A message for a user authorized to view the case should clarify four points:

~~~text
Status: Where does the case stand?
Scope: Which operation has not yet been performed?
Next step: What can the user do?
Support: What alternative path exists if that method is unavailable?
~~~

Example:

> The request to change your authentication method requires an additional check. Your current method has not been changed yet. Please choose an available verification option below. If you no longer have access to these methods, use the recovery support workflow.

The sentence "Your current method has not been changed yet" should only be displayed when the server has confirmed the exact execution status. If it is not yet known whether the operation succeeded, use a confirming status and prevent duplicate submissions from causing concurrent changes.

### 6.1. Avoid unsubstantiated promises

Do not say "After 24 hours your account will definitely be unlocked" if evaluation and verification are still required after the waiting period expires.

Instead, say:

> The request is in a review waiting period. After the displayed time, the system will evaluate conditions to continue. If additional information is needed, instructions will be updated in the case.

Only display timestamps when policy permits disclosure and the server holds a valid timestamp. Waiting time does not by itself prove the requester is the account owner.

### 6.2. Avoid impossible-to-complete prompts

If the user has stated they lost their TOTP device, the explanation should not end with "Enter the TOTP on your lost device" without offering another option.

The system only displays alternative methods that are genuinely supported and permitted for the case. Do not invent recovery paths, and do not lower verification requirements just because the user no longer has their method.

### 6.3. Avoid accusing the user of fraud

| Misleading phrasing | More appropriate phrasing |
| --- | --- |
| You are a dangerous user | This request requires additional verification |
| You submitted false info because the system lacks data | Some required checks cannot be completed right now |
| Score 82 proves the account was stolen | Current evaluation requires enhanced handling |
| Invalid code because email belongs to no account | Cannot use this code or link; please follow recovery instructions |
| Turn off VPN and you will definitely be approved | Please use the provided verification workflow |

Messages need to support accessibility and localization. Do not rely solely on red color or a single icon to convey status; action buttons need clear labels.

## 7. Do not turn explanations into a rule-probing oracle

An endpoint returning detailed feedback after every attempt can become an oracle: an attacker varies one input, observes the score or reason code, and deduces how to evade controls.

Data that should not be disclosed by default includes:

- Exact weights and thresholds of individual signals.
- Lists of trusted IPs or devices for an account.
- MFA methods or recovery channels without sufficient viewing privileges.
- Anti-fraud vendor names, lookup results, or investigation data.
- Internal rules allowing a condition to be bypassed.
- Detailed differences between a nonexistent code, another account's code, and an already-used code.

Generic messages must be consistent across response bodies, headers, redirect URLs, and UI flows. Tracking pages or explanation-viewing endpoints can also leak information if only the initiation endpoint is protected.

If providing a public reference code, that code is not proof of identity and does not replace access control. Knowing `caseId` or `decisionId` must not grant permission to read the case, change email, remove MFA, or approve recovery.

To reduce abuse, apply object-level access control and appropriate query rate limits. For APIs displaying sensitive data, configure caching to avoid browsers or proxies reusing information across users.

## 8. Java example: separate internal decisions from messages

The snippet below only illustrates the message-representation layer. It does not perform authentication, identity verification, scoring, or account modifications. The example uses records, requiring Java 16 or higher.

~~~java
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public final class RecoveryExplanation {
    public enum Action {
        CONTINUE_PROOF,
        STEP_UP,
        WAIT,
        ADDITIONAL_REVIEW,
        STOP_CURRENT_CASE
    }

    public enum Reason {
        REQUIRED_PROOF_MISSING,
        RECENT_RECOVERY_CHANNEL_CHANGE,
        ELEVATED_REQUEST_RISK,
        REQUIRED_SIGNAL_UNAVAILABLE,
        CURRENT_PROOF_INVALID,
        RECOVERY_CASE_EXPIRED,
        PROTECTED_ACCOUNT_POLICY
    }

    public record InternalDecision(
            UUID decisionId,
            Action action,
            List<Reason> reasons,
            String policyVersion) {
        public InternalDecision {
            Objects.requireNonNull(decisionId);
            Objects.requireNonNull(action);
            reasons = List.copyOf(reasons);
            if (reasons.isEmpty()) {
                throw new IllegalArgumentException("A reason is required");
            }
            Objects.requireNonNull(policyVersion);
        }
    }

    public record PublicReceipt(
            String messageKey,
            String nextStepKey) {}

    public record CaseExplanation(
            String messageKey,
            String nextStepKey) {}

    public static PublicReceipt anonymousReceipt() {
        return new PublicReceipt(
                "recovery.request.received",
                "recovery.general.help");
    }

    // Caller must authorize access to this exact recovery case first.
    static CaseExplanation forAuthorizedCase(InternalDecision decision) {
        Objects.requireNonNull(decision);

        return switch (decision.action()) {
            case CONTINUE_PROOF -> new CaseExplanation(
                    "recovery.proof.required",
                    "recovery.choose.available.method");
            case STEP_UP -> new CaseExplanation(
                    "recovery.additional.proof.required",
                    "recovery.choose.stronger.method.or.support");
            case WAIT -> new CaseExplanation(
                    "recovery.check.pending",
                    "recovery.follow.case.instructions");
            case ADDITIONAL_REVIEW -> new CaseExplanation(
                    "recovery.review.required",
                    "recovery.open.approved.support.flow");
            case STOP_CURRENT_CASE -> new CaseExplanation(
                    "recovery.case.cannot.continue",
                    "recovery.follow.restart.or.support.instructions");
        };
    }

    private RecoveryExplanation() {}
}
~~~

Design points in the example:

- `PublicReceipt` does not accept account information or internal decisions, so this class does not produce different messages based on whether the account exists.
- `CaseExplanation` only represents the next step, containing no `score` or `reasonCodes`.
- `InternalDecision` is a separate object; do not serialize it directly into responses.
- The reason list is copied to restrict modifying data after object creation.
- Message keys are chosen by the server from a finite set, then translated via version-managed resource bundles.

The `forAuthorizedCase` method does not check permissions itself. Method names and package visibility are not authorization controls. Services calling it must verify the requester is authorized to view the exact case in its current state.

The support path in `nextStepKey` also does not grant permission to modify the account. The backend still needs to verify all conditions when the user performs the next step.

In a real system, combinations of `action` and `reasons` must be constrained by schema or the decision engine to avoid contradictory combinations. The example only illustrates separating DTOs, not the entire workflow.

## 9. Keep explanations consistent with execution

Suppose evaluation D1 at 10:00 allows continuing verification. At 10:02, the account receives a confirmed incident report. At 10:03, the user submits a code to complete.

If the server relies solely on D1, the old decision may no longer be valid. If the UI displays the explanation for D1 while the backend has moved to D2, users and support staff may misunderstand the status.

~~~mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery service
    participant P as Policy engine
    participant S as Decision store
    U->>R: Request to continue case
    R->>R: Check permissions and current state
    R->>P: Evaluate with current data and revision
    P-->>R: Decision and basis
    R->>S: Store decision with explanation version
    R->>R: Check conditions and execute permitted step
    R->>S: Record execution outcome
    R-->>U: Status matching viewing permissions
~~~

A design can store the new decision with `supersedesDecisionId` referencing the previous decision. Do not overwrite the old record with the new reason and lose historical traceability.

Before sensitive changes, check revisions or use an equivalent concurrency control mechanism to detect modified data. If re-evaluation is required, create a decision and explanation corresponding to the new evaluation.

When sending asynchronous notifications, messages should state the status at the recorded time or direct the user to the current case. Do not let an old email be interpreted as a permit to execute a new operation.

Explanations do not replace single-use token controls, expirations, exact-purpose bindings, or session controls. Even if the screen displays "allowed to continue", the backend must verify conditions when the operation is actually executed.

## 10. Explain when using machine learning models or external services

With rule-based models, reasons can derive directly from triggered rules. With machine learning models, contributing factors must be interpreted cautiously.

A feature contributing heavily to a prediction does not prove it causes fraud. Two correlated features can share influence; post-hoc model explanations may not fully reflect policy logic in the outer layer.

Distinguish:

| Content | Example |
| --- | --- |
| Model output | Risk assessment elevated compared to baseline |
| Model explanation | Major contributing feature groups |
| Policy rule | That output requires additional review |
| Actual action | MFA not yet changed, support request created |

If a vendor only returns a score without reliable reasons, document this limitation clearly. Do not automatically assign `RECENT_RECOVERY_CHANNEL_CHANGE` merely because the score is high when there is no fact about a channel change.

If using language-generation tools to draft messages, content must be constrained by verified facts and disclosure policies. A more controllable implementation uses approved templates and a finite set of input variables. Text-generation tools must not decide extra recovery methods or promise approval.

Explanations can be confident about what the system did, such as "case routed to review", while expressing uncertainty about whether the requester is the account owner.

## 11. Support review without opening verification bypasses

Legitimate users may be asked for extra checks due to traveling, switching devices, or losing old authentication methods. Explanations need to point to an easy-to-find and viable support path.

NIST SP 800-63B-4 requires mechanisms for handling complaints and issues arising from authentication to be easy to find, easy to use, and evaluated for effectiveness within the guidance's scope. [NIST SP 800-63B-4, Section 2.4.4](https://pages.nist.gov/800-63-4/sp800-63b.html#redress)

In this illustrative design, the review process needs to:

1. Bind the request to the stored case and decision.
2. Show staff the exact basis and missing requirements within their authority.
3. Check supplementary information or evidence per procedure.
4. Record a new decision when the outcome changes.
5. Notify the result and next steps within permitted scope.

Staff should not have a "bypass all checks" button just because the requester knows the case ID or recounts account usage history. That information can be gathered from other sources.

If exception privileges exist, clearly define who holds authority, usage conditions, operation scope, and approval requirements. Record the cause of changing a decision; do not delete or retroactively alter original reasons.

## 12. Protect explanation data and decision trails

Explanation records can contain sensitive security information even without passwords. Read access, data exports, and retention periods must be controlled.

OWASP guides logging events with action, outcome, and reason, while restricting direct logging of values such as access tokens, passwords, and session identifiers. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#event-attributes)

Applying to recovery cases:

- Do not log OTPs, recovery codes, reset tokens, or links containing tokens.
- Reference evidence verification results rather than copying secrets.
- Minimize personal data to what is necessary; masked values can still be sensitive when combined with other data.
- Use structured fields, length limits, and sanitize untrusted data before display.
- Authorize access by duty; log staff views or exports of protected data.
- Protect record integrity and manage template version changes.
- Define handling when a mandatory decision record fails to save; do not declare an operation completed without confirming the outcome.

New translations can improve wording for subsequent displays, but history must retain information on the template used when the message was generated. During investigations, distinguish what was sent from what is currently displayed.

## 13. Common design mistakes

| Mistake | Consequence | Handling |
| --- | --- | --- |
| Returning only "risk score too high" | User does not know what to do | State status and permitted next steps |
| Exposing detailed weights after every attempt | Creates feedback loop to probe controls | Map to messages by viewing permissions |
| Explaining based on current model instead of old record | Loses historical basis | Store snapshot and version at decision time |
| Returning raw internal object to API | Leaks unnecessary data and rules | Use separate public DTOs |
| Using `caseId` as access permission | Anyone knowing the ID can view other cases | Check authorization per individual case |
| Calling a timeout "fraudulent user" | Misattribution and support friction | Distinguish missing data from alerts |
| Reporting password changed when only next step is allowed | User misunderstands security state | Separate decision from execution outcome |
| Using explanation as basis to approve recovery | Notification turns into privilege | Backend checks evidence and state independently |
| Promising guaranteed approval when wait time ends | Creates false expectations and pressure to bypass controls | Describe next evaluation conditions accurately |
| Providing a support path that does not actually work | Legitimate users get stuck | Maintain an alternative workflow with clear authority |

A useful explanation must stick to the actual decision, preserve the exact certainty level of the data, and guide the next action. Explainability must be built alongside the decision engine, execution mechanism, and authorization of the recovery flow.