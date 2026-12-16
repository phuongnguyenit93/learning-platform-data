# Logging Clarification Questions Instead of Inventing Expected Results

## Learning Objectives

After this lesson, you can identify parts of requirements that are not clear enough for test design, write neutral and answerable clarification questions, identify who needs to make the decision, record answers along with their impact on test cases, and properly handle unconfirmed items. The goal is to turn requirements and business rules into test cases with clear inputs, expected results, and traceability without turning tester guesswork into acceptance criteria.

## 1. Why Must You Never Invent Expected Results?

A test case has value only when its expected result reflects requirements, business rules, approved designs, or an authoritative decision. When a requirement does not clearly state what the system must do in a given case, the designer cannot pick a behavior and write it down as an expected result.

For example, a requirement says: "Each customer may use one promo code on an eligible order." This sentence leaves unanswered:

- Does "one code" mean one code per order, per account, or across the entire campaign?
- When a customer enters a second code, does the system reject the new code, replace the old code, or allow stacking?
- Does canceling an order restore the used code to reusable status?
- Does the system identify a customer by account, phone number, or another identifier?

If a tester assumes a new code always replaces the old one, the test case might flag valid business behavior as a bug, or miss a real defect. If each team member makes a different assumption, the same requirement yields conflicting test criteria.

Therefore, when evidence is missing, the proper output is **a clarification question and an unconfirmed status**, not a tester-invented expected result. Logged questions are part of requirements analysis and help business owners make traceable decisions.

## 2. Recognizing Signs of Unclear Requirements

A requirement can lack necessary details even when its wording looks complete. Check whether the requirement specifies conditions, data, behavior, and observable outcomes.

### 2.1. Qualitative or Multi-Interpretation Wording

Words like "fast", "easy to use", "valid", "normal", "appropriate", "maximum", "immediately", or "once" often need concrete definitions.

Examples:

- "The results page must load fast." Lacks time threshold, network conditions, dataset size, or start/end measurement anchors.
- "Passwords must be strong." Lacks length, character classes, banned-password lists, or compromised-password handling.
- "Users may log in only once." Unclear whether the limit applies per session, per device, or across the whole account.

Never inject thresholds like 2 seconds, 12 characters, or one device unless requirements confirm those values.

### 2.2. Missing Conditions or Applicability Scope

A requirement may describe an action while omitting roles, states, timing, or scope.

For example, "Users can edit profiles" needs clarification on whether users can edit only their own profile or others' too; which fields are editable; which account statuses are allowed; and whether edits require re-verification.

### 2.3. Missing Rules for Exceptions

Happy paths are usually documented better than error paths. Watch for cases like:

- Missing, malformed, duplicate, or out-of-range data.
- Dropped connections, timeouts, or retried requests.
- Two users updating the same record.
- Canceled, refunded, or retried transactions.
- An unresponsive dependent service.
- User state or permissions changing mid-operation.

Exception behavior cannot be inferred solely from happy-path descriptions.

### 2.4. Contradictions or Inconsistencies

Two sections of documentation may prescribe conflicting rules—for example, one section specifies expiration by calendar days while another specifies 24 hours from creation. UI copy, API specs, and business rules may also use differing names or values.

Record both sources and the exact location of the contradiction. Never silently pick the more convenient source without knowing the official precedence order.

### 2.5. Missing Measurable or Verifiable Criteria

Statements like "display accurately", "process successfully", "strong security", or "accurate statistics" cannot determine pass or fail. Specify which values, states, formulas, data sources, precision, messages, or evidence serve as verification.

### 2.6. Rules Dependent on External Policies or Decisions

Some behaviors must be confirmed by product owners, business analysts, legal, operations, security, or data owners. For example, retention periods, access permissions, data-deletion handling, or transaction limits may be governed by policy. Testers must point out the decision needed and the proper authority, rather than interpreting policy themselves.

## 3. Distinguishing Confirmed Facts, Assumptions, and Open Questions

Before writing expected results, classify your existing basis using three statuses:

| Status | Meaning | How to Use in Test Design |
|---|---|---|
| **Confirmed** | Backed by an approved requirement, rule, decision, or source. | Use directly as conditions and expected results; record source and version. |
| **Assumption** | A proposed interpretation used temporarily to keep analyzing, not yet confirmed by an authority. | Record proposer, rationale, and confirmation owner; do not treat as finalized expected result. |
| **Open** | Information missing, conflicting, or undecided. | Record question, impact, and waiting status; do not finalize related criteria. |

Assumptions can help facilitate discussion or draft designs. However, label them clearly and never let them silently turn into requirements. When an assumption is confirmed, store the decision and update affected test cases. If refuted, delete or replace the draft content to prevent misuse.

Even an answer in a meeting or chat message is not automatically an official decision. Record the confirming person, role, date, source, and approval status per the team's workflow.

## 4. How to Write a Good Clarification Question

A good question helps an authorized decision maker grasp exactly what is missing and provide an answer convertible into a test rule. Questions should be concise, neutral, contextualized, and focused on one decision.

### 4.1. State Context and the Unclear Part

Start with the relevant requirement or rule, then pinpoint what is missing. Avoid vague questions like "How does this work?" that force recipients to hunt for context.

Example:

- Unclear: "What does one-time promo code mean?"
- Better: "The rule states each customer may use a code only once. Does this limit apply per account, per order, or across the entire campaign?"

### 4.2. Ask One Decision at a Time

If one question bundles multiple independent issues, recipients may answer only part of it. Split questions on limit scope, redemption timing, and usage restoration into separate items. You can group them under one topic for readability.

### 4.3. Offer Options When They Help Clarify

You may list plausible interpretations for comparison, while avoiding steering the recipient toward one option. Always allow an "other" answer and request rule descriptions if options are incomplete.

Example:

"After a user enters a second code, should the system:
- Reject the second code and keep the current code;
- Replace the current code with the new one;
- Allow stacking if both codes meet criteria;
- Or apply another rule?"

This list presents possibilities needing confirmation, not finalized expected results.

### 4.4. Ask About Data, Timing, and Exceptions

A rule often requires clarification across several dimensions:

- Which entity is governed by the rule?
- Which condition triggers the behavior?
- Which source and formula calculate the value?
- Which timestamp is used for checks?
- When the condition fails, what must the system do?
- Does behavior vary by role, state, or channel?
- Are any exceptions permitted?
- What evidence proves the behavior occurred?

Not every question must be asked immediately. Prioritize items directly affecting correctness, testability, and test scope.

### 4.5. Avoid Leading Questions

Questions like "The system should throw an error here, right?" can unintentionally bias the respondent. Ask instead: "When this condition is not met, what behavior should the system exhibit?" and offer options if helpful.

Do not blend the testing team's suggestion into the requirement statement. If you want to propose a behavior, keep two distinct parts: the decision question and the recommendation with rationale/risk.

## 5. Example: From Ambiguity to Actionable Questions

Suppose a business requirement states:

> Members can use a promo code on eligible orders. Each code can be used only once. The system applies the appropriate discount and updates the code status after payment.

This requirement still has several unclear points. The table below illustrates turning them into questions.

| Unclear Point | Clarification Question | Why an Answer Is Needed |
|---|---|---|
| "Member" lacks status definition. | Which account statuses qualify as eligible members? Can pending-verification or locked accounts use codes? | Determines preconditions and valid/invalid data partitions. |
| "Once" lacks scope. | Does the one-time limit apply per code, per account, per customer, or per order? | Determines data setup and repeat-use testing. |
| Unclear consumption timing. | Is a code marked used when applied to the cart, when creating the order, or only after payment succeeds? | Determines expected results across transaction lifecycle steps. |
| Unclear payment failure or cancellation. | If payment fails, the order is canceled, or the transaction expires, is the code restored for reuse? What are the conditions and timing? | Determines state transitions and retry cases. |
| "Appropriate discount" lacks selection rules. | If an order qualifies for multiple promotions, which does the system pick? Can they stack? What criteria govern precedence? | Determines pricing calculations and test combinations. |
| Lacks expiration determination method. | Which time zone governs code validity, and which timestamp is checked for expiration? | Prevents discrepancies at time boundaries and across environments. |

These questions do not decide system behavior on their own. They pinpoint missing decisions for an authority to confirm. Once answered, each answer turns into a traceable rule.

## 6. Turning Answers into Requirements and Expected Results

When a question is answered, do not update only the test case. Update the requirement source or decision log per document control workflow, then link test cases to that decision.

A workflow might look like this:

1. Log the question with a unique identifier.
2. Identify the authorized decision owner and target decision date.
3. Record the verbatim answer, confirming person, confirmation date, and source.
4. Translate the answer into a testable rule or criterion.
5. Identify affected test conditions, scenarios, and test cases.
6. Update data, preconditions, expected results, and traceability links.
7. Review affected cases, including regression cases and test data.
8. Close the question once the decision is recorded and required updates are complete.

For example, suppose the business owner confirms: "A code is marked used only after payment succeeds; if payment fails or the order is canceled before payment, the code remains reusable."

From this confirmed answer, the team can create the following test cases:

| Illustrative ID | Initial State and Action | Expected Result After Confirmation |
|---|---|---|
| **TC-COUPON-01** | Active code; eligible member; payment succeeds. | Code transitions to used status and cannot be reused within confirmed limit scope. |
| **TC-COUPON-02** | Active code; eligible member; payment fails. | Code remains reusable. |
| **TC-COUPON-03** | Active code; order canceled before payment. | Code remains reusable. |

These cases become official criteria only after the answer is saved and confirmed by proper authority. If the answer mentions failed payment without mentioning order cancellation, do not extrapolate to order cancellation. Open a follow-up question for the unanswered part.

## 7. Managing Clarification Questions and Decisions

To avoid losing track of questions, store them in a list or requirement management tool accessible to the team. Each question should include at minimum these fields:

| Field | Content |
|---|---|
| Question ID | Unique identifier, e.g., **Q-REQ-014**. |
| Requirement reference | Related requirement ID, document, section, or version. |
| Context | Brief description of the scenario and unclear part. |
| Clarification question | Concrete question needing an authorized answer. |
| Options / proposal | Possible interpretations or proposals, if any; must be marked unconfirmed. |
| Impact | Effect on conditions, scenarios, test cases, data, or test plans. |
| Owner | Person or role responsible for deciding. |
| Due date | Target date for the answer if schedule-constrained. |
| Status | Current resolution status. |
| Answer / decision | Confirmed answer or decision. |
| Evidence | Confirming person, date, source, and decision version. |
| Affected tests | Test case IDs or test groups needing updates. |

Use consistent statuses such as:

- **Open:** logged, no answer yet.
- **Assigned:** responsible person identified.
- **In clarification:** under discussion or awaiting details.
- **Answered:** answer received, not yet propagated to related docs and test cases.
- **Verified:** answer recorded, linked, and reflected in test design.
- **Deferred:** decision intentionally postponed, with approver and handling plan.
- **Rejected / Superseded:** old question or interpretation no longer applies; reference the superseding decision.

Status names may vary by team. What matters is distinguishing an answered question from the follow-up work of updating and verifying design artifacts. Never close a question purely after a verbal chat unless the decision is saved traceably.

## 8. Prioritizing Questions by Impact and Risk

Not all ambiguities share the same urgency. Prioritize based on the impact if the team makes a wrong decision or cannot test.

Consider:

- **Business impact:** could this cause wrong charges, data loss, wrong permissions, SLA violations, or major user disruption?
- **Likelihood:** is the scenario common or easily triggered?
- **Blast radius:** one feature, multiple workflows, multiple roles, or multiple dependent systems?
- **Test-blocking severity:** does lacking an answer prevent defining expected results, preparing data, or executing tests?
- **Decision deadline:** is the answer needed before detailed design, integration, release, or regression testing?

A practical triage scheme:

| Priority | Indicators | Action |
|---|---|---|
| High | Major impact on data, money, permissions, safety, or core correctness; blocking critical tests. | Discuss early with owner; mark related tests as unfinalized. |
| Medium | Affects a feature group or select exception cases; independent parts can proceed. | Assign owner, set due date, and track during design. |
| Low | Mainly affects presentation copy or low-risk cases; does not block main scope. | Log in list and handle on an appropriate schedule. |

Never use low priority as an excuse to ignore a question. If an answer can change system behavior or acceptance criteria, it still must be decided before finalizing corresponding test cases.

## 9. When No Answer Has Arrived Yet

Sometimes business owners cannot decide immediately. The testing team can keep working on independent parts while accurately reflecting the status of pending items.

- Mark questions as Open, Assigned, or Deferred based on real status.
- Link dependent test conditions and test cases to the question.
- Never write an unconfirmed assumption into the expected-result column as if it were an official rule.
- If drafting scenarios for discussion, clearly label them as assumption-based drafts.
- Never report pass/fail based on an unapproved expected result.
- When execution is blocked by missing criteria, record the blocked status and reason per team process.
- Continue designing, preparing data, or testing clear, independent requirements.
- Include undecided items in risk assessments and progress reports appropriately.

If a project permits adopting a temporary assumption, record the approver, applicability scope, review deadline, and handling plan if the final decision differs. Accepting assumptions must follow project authority; testers never approve rules on behalf of business owners.

## 10. Examples of Poor Questions and Improvements

| Poor Question | Problem | Better Phrasing |
|---|---|---|
| "The system should show an error, right?" | Leads the recipient and fails to specify which error. | "When a user submits invalid data, should the system reject the entire request or accept valid items and error on invalid fields? Which messages or error codes should be returned?" |
| "Is the speed fast?" | Lacks measurable criteria. | "What is the maximum required response time, measured from which event to which event, under what load and environment conditions?" |
| "How is the expiration date calculated?" | Fails to pinpoint the ambiguity. | "Is a code expiring on 10/12 considered valid until the start or the end of 10/12? Which time zone applies?" |
| "What if there's an error?" | Scope is far too broad. | "If the payment gateway times out after the system creates an order, what should the order status and retry capability be?" |
| "Do we need to save logs?" | Omits purpose and data types. | "Which events must be logged to support transaction tracing? What correlation IDs, timestamps, statuses, and fields must logs contain; which data must be masked or omitted?" |

Good questions tell recipients exactly what needs deciding. They also yield useful inputs for test design because answers typically define conditions, data, outcomes, or evidence to verify.

## 11. Pre-Finalization Test Case Checklist

Before marking a test case ready for execution, review:

- Source requirements and applicable versions are identified.
- Impacting terms, conditions, limits, and rules are defined.
- Every ambiguity capable of altering expected results has been asked and has a recorded decision, or is clearly marked unresolved.
- Expected results are grounded in approved requirements or decisions.
- Temporary assumptions are never presented as official rules.
- Relevant exceptions, errors, retries, cancellations, and state transitions are clarified as needed.
- Questions have IDs, owners, statuses, and links to affected test cases.
- Answers have been converted into rules and reflected in test design.
- Evidence, confirming owners, and decision timestamps are traceable.
- Blocked cases are logged with accurate status and rationale.

## 12. Guiding Principles

Requirements analysis is not about filling every gap with personal experience. Experience helps testers spot risks, anticipate possible interpretations, and ask targeted questions. Decisions about product behavior must still come from an authoritative source.

When a requirement is unclear, describe what is known, point out what is unknown, ask the right person, record the answer, and update linked test cases. While awaiting an answer, preserve the unconfirmed status and flag impacts on design or execution. This discipline protects expected-result consistency, keeps testing focused on risk, and preserves traceability from requirements to execution evidence.
