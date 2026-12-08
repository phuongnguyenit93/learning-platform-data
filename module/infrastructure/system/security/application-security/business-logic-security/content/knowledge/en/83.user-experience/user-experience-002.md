# Clear rule explanation

## 1. Why is rule explanation part of security?

A system can check permissions and state accurately yet still cause users to repeatedly perform invalid actions if the interface only reports "Invalid" or "An error occurred".

Users do not know whether they lack permission, are operating in the wrong tenant, are using stale data, or simply need to wait for an in-progress request. They might click multiple times, resubmit with a new command, ask someone else to lend them an account, or look for an alternative path outside the proper workflow.

**Clear rule explanation** is explaining business rules in language appropriate for the actor, accurate to the current context, and indicating the permitted next steps.

In business logic security, good explanations help:

- Users understand conditions before making a decision.
- Reduce accidental errors when modifying prices, approving, or submitting impactful commands.
- Guide users toward valid flows instead of looking for ways to bypass controls.
- Distinguish business rejections from system errors and undetermined outcomes.
- Maintain consistency between what the interface states and what the server enforces.

Explanations in the interface do not replace business invariants, object-level authorization, transactions, or idempotency. Disabled buttons and clear messages must still be accompanied by the server rejecting invalid requests, including requests sent directly outside the interface.

## 2. Walkthrough scenario: explaining refund approval permissions

Suppose the application has the following workflow:

~~~text
Create refund request
    -> Pending approval
    -> Approved
    -> Payment processing
    -> Completed
~~~

Rules of the example:

1. Only refunds pending approval can be approved.
2. The actor must have permission in the right tenant and on the right object.
3. The creator must not self-approve their own request.
4. The amount must fall within the applicable authority limit.
5. If data affecting the decision has changed, the approver must review it again.
6. Resubmitting the same command must not create additional effects outside the rules.

User `u-17` creates refund `R-420` and then opens the approval screen.

A message that is too brief:

~~~text
You cannot perform this action.
~~~

A clearer message when that person has permission to view the rules and the request:

~~~text
You are the creator of this request, so you cannot self-approve it.

An independent approver with appropriate authority is required.
You can submit a request to assign an approver.
~~~

The "submit a request to assign an approver" step must only be shown if the system actually has that flow and the user is permitted to use it.

Do not instruct users to "log in with another account" or "ask someone else to lend permissions." Separation-of-duties rules apply to the actual human operator, not just two different user ID strings.

## 3. Five components of a useful explanation

An explanation typically needs to answer five questions.

| Component | User's question | Example |
|---|---|---|
| Scope | Which operation and object does the rule apply to? | Approving an open refund request |
| Condition | What do I need to satisfy? | The approver must differ from the creator and have appropriate authority |
| Current result | Is the system allowing, denying, or unable to determine? | Cannot approve in the current context |
| Disclosable reason | Which condition is not met? | You are the creator of the request |
| Next step | What can I do within the proper workflow? | Submit a request to assign an independent approver |

It is not always permissible to disclose all internal reasons. However, even a message with limited detail should accurately state the current state and point to a valid course of action.

### 3.1. State conditions clearly instead of just slogans

"Comply with approval policy" hardly helps users act. "The creator cannot self-approve the request" describes a concrete condition.

If a condition has multiple parts, it can be split into short items:

~~~text
To approve, the following are required:
- The request is still in pending approval state.
- You have permission to approve this request.
- You are not the creator of the request.
- The amount is within your authority limit.
~~~

This list should only include conditions appropriate to disclose to the viewer. It is not a list of all internal fraud detection logic in the system.

### 3.2. Distinguish the rule from the evaluation result

Rule: "The creator cannot self-approve."

Evaluation result: "You are the creator of this request, so you cannot approve it."

A message containing only a general rule may leave users unsure how it applies to them. A message containing only the result without the condition can appear arbitrary.

When permitted, combine both with an appropriate amount of information.

### 3.3. Do not blame or speculate about intent

A price modification request may be rejected due to stale data, not necessarily intentional fraud. Do not use the message "You are attempting to modify the price unauthorized" if the system only knows the client price differs from the current price.

It can say:

~~~text
The current price differs from the price you viewed.
Please reload the order and check the price before continuing.
~~~

The message describes the facts and how to proceed, without drawing conclusions about the user's intent.

## 4. Explaining at the right time in the journey

### 4.1. Before entering data or starting an operation

Conditions that users can prepare for should appear early:

- Who can submit or approve.
- Which data fields are required.
- Whether the entered value is an amount, percentage, or quantity.
- When an independent approver is required.
- What impact will occur upon confirmation.

For example, if a price change request requires a reason, display that alongside the input field. Do not wait until the end to report "missing reason" after the user has completed the entire workflow.

### 4.2. During input

Explanations should be close to the relevant data and based on real rules.

~~~text
Refund amount
Enter in VND. The amount cannot exceed the remaining refundable portion of the transaction.
~~~

If displaying the remaining refundable value is permitted, the current figure may be included. However, this value is a snapshot; the server must still re-verify it at execution time.

Do not use a browser-side calculation as the final source of decision for amounts, discounts, or permissions.

### 4.3. Before confirming impact

Summarize the necessary decision facts:

~~~text
Approve refund of 750,000 VND for request R-420.

Please verify the amount and recipient details before confirming.
After approval, the request will move to the payment processing step.
~~~

Only use the last sentence if the actual workflow has that transition. Do not promise "funds will arrive immediately" when the system only records an approval decision.

If data has changed since the previous view, clarify the change and require re-review according to the sensitivity of the action.

### 4.4. When rejected

Messages need to distinguish:

- Business rule not satisfied.
- User lacks permission.
- State or data has changed.
- System could not evaluate the condition.
- Previous command is processing or outcome is unknown.

Do not lump these scenarios into "Try again later." In some scenarios, retrying changes nothing; in others, retrying with a new command risks duplicate processing.

### 4.5. After submission

Separate "submitted," "processing," and "completed."

~~~text
Approval request received.
You can track the status in My Requests.
~~~

This message differs from:

~~~text
Request has been approved.
~~~

Every statement must have corresponding evidence from the system. Do not infer success simply because a button was clicked or the request left the browser.

## 5. The server is the source of decisions; the interface is where they are explained

An architecture can be separated into:

~~~mermaid
flowchart TD
    A["Verified identity, tenant, and object"] --> B["Server-side policy and business invariants"]
    B --> C["Internal evaluation result"]
    C --> D["Map detail level by viewer permission"]
    D --> E["Public code, safe parameters, next step"]
    E --> F["Interface presents explanation"]
    F --> G["User submits command"]
    G --> H["Server re-verifies and executes consistently"]
    H --> I["Actual outcome and recovery guidance"]
~~~

### 5.1. Avoid two independent rule sets

If the frontend defines on its own that "a user with the MANAGER role can always approve," while the backend also checks tenant, limits, delegation, and creator, frontend messages will be wrong in many cases.

The same definition source or policy mechanism can be used for both explanation and execution. Simple validation may appear on both client and server to assist input, but the server must remain the authoritative enforcement point.

Do not copy parts of a policy into scattered conditional branches and assume they will always stay in sync.

### 5.2. Preview results do not grant permission

An API may return `allowedActions` or availability info to assist the interface. That data is not a credential or permanently valid permission.

Between preview and execution:

- Permissions may be revoked.
- The object may change state.
- The amount may change.
- Tenant or delegation mode may change.
- Another command may have already completed.

Therefore, a button showing "can approve" does not mean the final request will certainly be accepted. Availability should be phrased according to current data, and changes should be handled clearly.

### 5.3. Availability checks must not create business side effects

A preview endpoint must not consume quotas, approve, or send payment commands just to answer "whether it is possible."

It must also check object-level permissions, limit disclosed data, and enforce appropriate rate controls. Otherwise, the explanation feature can become a probing tool for existence, permissions, or control thresholds.

## 6. Data contract for consistent explanations

An illustrative response after the server has verified permission to view the request:

~~~json
{
  "action": "refund.approve",
  "eligibility": "NOT_ALLOWED",
  "reasonCode": "SELF_APPROVAL_NOT_ALLOWED",
  "messageKey": "refund.approval.independent_reviewer_required",
  "messageParameters": {},
  "allowedNextActions": [
    "REQUEST_REVIEWER_ASSIGNMENT"
  ],
  "evaluatedAt": "2026-11-22T08:15:30Z",
  "resourceVersion": 8
}
~~~

This is an application-defined contract. The fields serve different purposes:

| Field | Role |
|---|---|
| `action` | The specific action being explained |
| `eligibility` | Evaluation state, not commit result |
| `reasonCode` | Stable public code for clients and support systems to understand the situation |
| `messageKey` | Key selecting authored and localized content |
| `messageParameters` | Data permitted for use in the message |
| `allowedNextActions` | Appropriate next steps determined by the server |
| `evaluatedAt` | Evaluation timestamp to track freshness |
| `resourceVersion` | Links to the evaluated object snapshot |

### 6.1. Distinguish three evaluation states

A model can use:

~~~text
ALLOWED
NOT_ALLOWED
UNAVAILABLE
~~~

`UNAVAILABLE` expresses that the system could not evaluate the condition. Do not turn a policy access error into "You are not eligible" when no such decision was made.

Conversely, `NOT_ALLOWED` is an evaluated denial result. The client should not present it as a network error and automatically retry.

Execution outcomes after submitting a command require a separate model, because `ALLOWED` does not mean committed.

### 6.2. Public codes differ from internal reasons

An internal reason may contain rule names, sensitive facts, or abuse detection signals. It must be mapped to a public code based on permissions and intended use.

Do not send the entire decision object from the policy engine to the browser and rely on the frontend to hide parts of it. Data already sent can still be read via network inspection tools.

Technical details like `resourceVersion` serve consistent processing and do not need to appear as "Version 8 error." The interface should say "The request has changed" and guide the user to review the data.

### 6.3. Next steps also require permission

`allowedNextActions` should not just be a generic suggestion list. If the user is not permitted to assign an approver, do not display a button to perform that action as if it were certainly valid.

When clicking the next step, the server still re-verifies permissions and state. Guidance metadata is not execution authority.

The client should map action IDs from a known set to UI elements. Do not execute an arbitrary URL or script snippet embedded in an error message.

## 7. Java-layer explanation mapping example

The code below illustrates how to classify public content; it is not a library or complete implementation.

~~~java
enum Eligibility {
    ALLOWED,
    NOT_ALLOWED,
    UNAVAILABLE
}

enum NextAction {
    REQUEST_REVIEWER_ASSIGNMENT,
    REFRESH_AND_REVIEW,
    RETRY_ELIGIBILITY_CHECK,
    CONTACT_SUPPORT
}

record PublicRuleExplanation(
    Eligibility eligibility,
    String reasonCode,
    String messageKey,
    Set<NextAction> nextActions
) {}
~~~

A mapping function can be structured as follows:

~~~java
PublicRuleExplanation explain(
        InternalDecision decision,
        VerifiedViewer viewer) {

    // Contract: the object has already been checked for view permission.
    // Do not pass unauthorized detailed decisions into this function.

    if (decision.evaluationUnavailable()) {
        return explanations.unavailable(
            "RULE_CHECK_UNAVAILABLE",
            "rules.check_unavailable",
            Set.of(NextAction.RETRY_ELIGIBILITY_CHECK));
    }

    if (decision.allowed()) {
        return explanations.allowed(
            "ACTION_CURRENTLY_AVAILABLE",
            "rules.action_available");
    }

    if (decision.reason() == InternalReason.SELF_APPROVAL) {
        Set<NextAction> actions = viewer.canRequestReviewerAssignment()
            ? Set.of(NextAction.REQUEST_REVIEWER_ASSIGNMENT)
            : Set.of();

        return explanations.denied(
            "SELF_APPROVAL_NOT_ALLOWED",
            "refund.approval.independent_reviewer_required",
            actions);
    }

    if (decision.reason() == InternalReason.RESOURCE_CHANGED) {
        return explanations.denied(
            "RESOURCE_REVIEW_REQUIRED",
            "refund.review_updated_information",
            Set.of(NextAction.REFRESH_AND_REVIEW));
    }

    return explanations.denied(
        "ACTION_NOT_AVAILABLE",
        "rules.action_not_available",
        viewer.canUseSupportFlow()
            ? Set.of(NextAction.CONTACT_SUPPORT)
            : Set.of());
}
~~~

The types `InternalDecision`, `VerifiedViewer`, and `explanations` are illustrative application contracts.

Points to preserve:

- `Viewer` comes from verified context, not from a client-supplied role.
- Do not let the client choose `reason` to receive a favorable guidance message.
- The fallback branch does not return internal details beyond permissions.
- `RETRY_ELIGIBILITY_CHECK` retries condition evaluation, not resubmitting an impactful command.
- Final decisions are still checked at execution time.
- An unevaluated operation is not misrepresented as a user rule violation.

If the caller is not permitted to view the object, handle it according to the resource and permission contract before constructing detailed explanations as in the example. Do not use this message to confirm the existence of an unauthorized object.

## 8. Explaining scope, amounts, and deadlines accurately

### 8.1. Context-dependent permissions

"You have approval permission" could be misunderstood as having permission across all tenants and all amounts.

When disclosure is permitted, it can say:

~~~text
You can approve this request in the selected unit,
if data and state do not change before confirmation.
~~~

Help users recognize which unit or account they are operating in. In delegation mode, distinguish the operator from the represented principal, without making staff think they are exercising the customer's direct permissions for every action.

Do not display tenant names or customer details solely from a client-supplied ID before checking permissions.

### 8.2. Limits must state how they apply

An "Exceeds limit" message can leave out crucial details:

- Is the limit per transaction or cumulative over a time window?
- Is it calculated on the original amount, remaining refundable amount, or total used?
- Which currency?
- Does it include pending requests?
- To what extent is the user permitted to know the exact value?

If this is a public business limit for that user, the exact scope can be explained. If it is a sensitive abuse detection threshold, do not disclose details that help evade controls.

Do not suggest splitting transactions to bypass limits. If the workflow has an escalation step for approval at the appropriate level, direct them to that step.

### 8.3. Display units and boundaries clearly

"Maximum amount 750,000 VND" must be consistent with whether exactly 750,000 is accepted or only strictly less than that.

Calculation rules use canonical units on the server; the interface formats according to the user's locale. For VND in these examples, the value `750000` is displayed as `750,000 VND`.

Do not parse formatted strings with separators as the source for business calculations. When supporting multiple currencies, keep the currency and unit conventions explicit.

### 8.4. Deadlines must avoid ambiguity

If a request must be processed before a cutoff time, include the date, time, and timezone appropriate for the user.

"5 minutes remaining" can aid experience but does not replace the authoritative timestamp on the server. An incorrect browser clock must not extend permissions or make a command valid past the deadline.

Do not promise an operation will be accepted just because the on-screen countdown has not reached 0. When time expires or data arrives late, explain the current condition and next step accurately.

## 9. Transparency must be paired with disclosure limits

### 9.1. Specific explanations are appropriate when users need to know the rule

Examples:

- The creator cannot self-approve.
- A reason for price change is required.
- Cancelled requests cannot be approved.
- Data has changed and requires review.

These explanations help users follow the workflow properly.

### 9.2. Do not disclose sensitive control mechanisms

A control suite may evaluate behavioral patterns, relationships between accounts, or multiple internal signals. Fully explaining every threshold can turn into a guide for evading detection.

When restriction is needed, an honest message can be used:

~~~text
This action cannot be performed right now.
You can contact support through the provided channel for a check.
~~~

Only say "The request is under additional review" if the system has actually accepted and routed the request into that workflow. Do not use a pleasant-sounding sentence that misstates the state.

Do not label a user as fraudulent based on an unverified signal.

### 9.3. Do not disclose existence beyond permissions

A caller without permission to view a refund should not receive:

~~~text
This request has already been approved by a manager of another tenant.
~~~

Use responses following the system's resource-hiding or restriction contract. Clarity here means helping the user understand access scope and appropriate support channels, not providing every fact about the object.

### 9.4. Explanations scaled by permission

There can be multiple levels of detail:

- End users see necessary conditions and next steps.
- Approvers are permitted to see relevant decision facts.
- Support staff have permission to see lookup codes and limited history.
- Investigation teams have authority to view more detailed evidence.

Do not use the investigation team's screen as the message template for everyone. Likewise, support staff knowing a lookup code does not automatically grant permission to view all records.

## 10. Designing the interface so explanations can be found

### 10.1. Do not only disable the button

A greyed-out button does not explain why. Users may think the application is broken or has not finished loading.

There should be a visible explanation near the action or in the condition summary. Do not place the only information inside a hover-only tooltip; keyboard users or touch device users may not be able to access it that way.

Example:

~~~text
[Approve] — currently unavailable

You are the creator of this request, so an independent approver is required.
[Request approver assignment]
~~~

Showing or disabling the button supports UX. The server still checks permissions if a request is sent directly.

### 10.2. Do not rely solely on color or icons

Red color or a lock icon is insufficient to convey a rule. Text stating the meaning is required.

When content changes after an action, the interface should help users notice the message and associate it with the relevant field or action. For long forms, an error summary with links to the areas needing review can help.

Do not discard valid user input solely because another condition was rejected. However, do not retain sensitive content longer than needed or automatically resubmit old data after the context changes.

### 10.3. Localization preserves meaning

Business codes should remain stable; messages are authored for the user's language. Do not require the client to parse English/Vietnamese text strings to decide whether to retry or change steps.

Pay attention to:

- Currency units and number formatting.
- Dates, times, and timezones.
- Words like "completed," "in progress," and "not yet" reflecting different states.
- Consistent terminology such as "creator," "approver," and "request."
- Clear phrasing, avoiding table names, exceptions, or unnecessary technical content.

### 10.4. Dynamic data must be rendered safely

Recipient names, notes, or unit names may contain user-supplied data. When inserting them into messages, sanitize/escape according to display context, never injecting them as trusted HTML.

Do not use raw exception messages as interface content. Beyond the risk of leaking internals, they are usually hard to understand and lack useful next steps.

## 11. Guiding recovery without bypassing rules

### 11.1. Data changed

The message should indicate that review is needed:

~~~text
The request information has changed since you opened this screen.
Please reload and check the amount and recipient before confirming again.
~~~

The client must not silently fetch the new version and approve in the background. The user's agreement to old data does not automatically apply to new data.

### 11.2. Command in progress

If a command has been durably accepted:

~~~text
This request is currently being processed.
Please track the outcome here instead of creating a new request.
~~~

A tracking path within permission scope can be provided. Do not generate a new key just to bypass the in-progress state.

### 11.3. Outcome undetermined

After a timeout, the system may not yet know the final effect:

~~~text
The outcome of your previous submission could not be determined.
Please check the request status before trying again.
~~~

Do not say "Submission failed, click again" when it is unknown whether the command created an effect. Idempotency and lookup paths must support this guidance.

### 11.4. Insufficient authority

If a valid flow exists:

~~~text
This request requires an approver with appropriate authority.
You can submit an assignment request through the workflow.
~~~

Do not suggest switching roles, borrowing accounts, or splitting the amount. A clear next step must preserve the purpose of the invariant.

### 11.5. System unable to check rules

If eligibility evaluation fails before a command exists:

~~~text
Approval conditions could not be checked right now.
You can try checking again later.
~~~

Do not blame the user or assert they are ineligible. Separate the re-check action from submitting an impactful command.

## 12. Comparing message phrasing

| Unclear phrasing | More suitable phrasing when facts and permissions allow |
|---|---|
| Invalid | You are the creator of this request, so you cannot self-approve |
| Forbidden | The current account is not permitted to perform this action in the selected scope |
| Exceeds limit | The amount exceeds your approval scope; an approver with appropriate authority is required |
| Error, try again | Information has changed; please reload and review before submitting a new command |
| Success | Request received; processing is not yet complete |
| Submission failed | Outcome undetermined; please check status before trying again |
| You are modifying the price unauthorized | The current price differs from the viewed price; please reload and check |
| Switch account to approve | An independent approver is required to perform this per workflow |
| Contact admin | Contact via the provided support channel and use the lookup code if available |

The right column is not a template to apply mechanically. "Received" is only accurate when received; "information has changed" is only accurate when that has been determined. Explanations must start from the actual outcome, not pick a pleasant sentence and assign it to every error.

## 13. Testing accuracy and comprehensibility

The scenarios below are for designing tests for an actual implementation; the illustrative code in this lesson has not been executed as an implementation.

| Scenario | What to verify |
|---|---|
| Creator opens approval screen | Independence reason is explained accurately; server still blocks direct request |
| Out-of-tenant user swaps ID | Does not leak existence, state, or detailed reason of the object |
| Permission revoked after preview | Interface handles final rejection; does not trust stale `allowedActions` |
| Amount changes before confirmation | Requires reviewing new data; does not auto-bump version and approve |
| Policy inaccessible | Shows unable to evaluate; does not conclude user violated rules |
| Command accepted but still running | Does not present as completed or encourage creating a new command |
| Response lost after commit | Guides lookup and replay of same command; does not create a second effect |
| Same command submitted multiple times | Message does not make user think multiple approvals occurred |
| User acting via delegation | Displays accurate context; does not equate delegated authority with all permissions |
| Recipient name contains special content | Dynamic content is rendered safely, not as executable code |
| User relies on keyboard or touch device | Reason can be found; does not rely solely on hover |
| Interface changes state dynamically | New message is noticeable and associated with the right action |
| Language or timezone changes | Amounts, deadlines, and state meanings remain consistent |
| No permission to assign or contact support | Does not display next steps the user cannot use |
| Internal reason contains sensitive signals | Returns only appropriate public code and explanation level |
| Client tampers with `reasonCode` or `allowedActions` | Does not alter execution decision on the server |

Beyond functional testing, comprehensibility can be tested with concrete questions:

- Can users state in their own words why the action could not be performed?
- Do they know what the valid next step is?
- Do they distinguish a received request from a completed one?
- Do they understand they need to review data before re-confirming?

Do not just ask "Is the message easy to understand?" Observing the next action taken will reveal whether the message actually leads to the right behavior.

### 13.1. Measuring effectiveness without relaxing controls

One can track repeated occurrences of the same error, support requests about a rule, or completion rates of valid steps after a message.

These metrics require context. A drop in rejection rates might mean better explanations, or it might mean broken controls or users giving up. Do not optimize UX by silently dropping invariants.

Metrics should use bounded reason codes and actions. Do not put user IDs, request IDs, or full messages with dynamic data into metric labels.

## 14. Rule explanation design checklist

Before adding rule explanations to price modification, approval, fund transfer, or permission change flows, determine:

1. Which rule applies and do users need to know it before acting?
2. Is the result allowed, denied, or unevaluated?
3. Does the message accurately state the action, object, amount, and current context?
4. Is the detail level appropriate for viewing permissions and free of sensitive control mechanism leaks?
5. Are the next steps real, permitted, and preserving the rule's intent?
6. Are preview explanations separated from final execution decisions?
7. Are changes in version, permission, tenant, and delegation handled clearly?
8. Can users find the reason without relying solely on color, icons, or tooltips?
9. Are dynamic content, localization, and state phrasing safe and consistent?
10. Do tests cross-check messages against actual business outcomes and recovery behavior?

Clear rule explanations help users make right decisions and follow valid workflows. That value is only preserved when guidance accurately reflects policy, object-level permissions, the state machine, and actual outcomes confirmed by the server.
