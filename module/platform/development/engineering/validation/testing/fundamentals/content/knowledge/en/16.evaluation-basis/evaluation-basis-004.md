# Subject-Matter Expertise and User Feedback When Specifications Are Incomplete

**Chapter:** Evaluation Basis  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Recognize signs that a specification is not clear enough to determine a reliable expected result.
2. Distinguish approved requirements, subject-matter expertise, user feedback, operational data, assumptions, and product decisions.
3. Gather and evaluate feedback from users, business experts, customer support, and related data sources.
4. Ask clarifying questions to convert general comments into verifiable needs, conditions, behaviors, and criteria.
5. Handle cases where information sources conflict or represent different user groups.
6. Document assumptions, risks, and decisions, and trace them to test conditions, test cases, and conclusions.
7. Understand the boundaries of a tester's authority and escalate decisions to the proper owner.

## 1. When Specifications Are Incomplete, What Does a Tester Rely On?

Imagine a course enrollment feature requirement stating only: "Learners can cancel their registration before the course starts." A tester wants to write test cases but cannot determine expected outcomes for many questions:

- How long before the start time can a learner cancel?
- What if the course has started, yet the first live session has not taken place?
- Is tuition already paid refunded?
- If the learner has downloaded materials, can they still cancel?
- If a learner cancels while on a waitlist, what status is recorded?
- Can an administrator cancel on behalf of a learner?

A tester should not pick an answer simply because it makes writing tests easier. Even so, work does not have to grind completely to a halt. You can gather additional basis from domain experts, users, support data, and operational behavior; then bring unclear points to an authorized owner for decision.

**Subject-matter expertise and user feedback are information sources that help clarify specifications, uncover gaps, and assess risks.** They must be examined, cross-checked, and attributed to their origin before becoming official test rules.

Feedback may show where users struggle. An expert can explain regulations or industry conventions. Operational logs can show commonly occurring behaviors. Yet none of these automatically replaces an authoritative business decision. Testers must distinguish what is confirmed from what is proposed or assumed.

## 2. Recognizing Incomplete Specifications

An incomplete specification is not just a document missing pages. A requirement can be lengthy yet still untestable if it lacks conditions, thresholds, states, or expected results.

### 2.1. Common Signs

| Sign | Example | Question to Clarify |
|---|---|---|
| Subjective wording | "User-friendly UI", "fast processing" | By what criteria are friendliness/speed evaluated? |
| Missing thresholds | "Allow registration when spots remain" | When is availability checked and what is the concurrency rule? |
| Missing states | "Order cancelled successfully" | What states do order, payment, inventory, and notifications transition to? |
| Missing exceptions | Only describes the happy path | What happens on timeout, invalid data, or insufficient permission? |
| Missing roles | "Users can edit profiles" | Which roles can edit which fields? |
| Missing timing | "Send notification after registration" | Sent immediately or via background job? Maximum deadline? |
| Missing data rules | "Enter a valid amount" | What are the units, precision, negative values, and rounding rules? |
| Source conflict | Story mentions refund, wireframe shows cancellation only | Which source reflects the current decision? |
| No oracle | "The system must be smarter" | How can the outcome be observed and evaluated? |
| Missing scope | "Support all devices" | Which specific devices, browsers, and versions are supported? |

### 2.2. Distinguishing Missing Information from Non-Applicable Information

Not every undescribed scenario is a documentation bug. A rule may not apply to the product, or a risk may have been accepted. However, absence of description does not prove a condition is unimportant.

For example, the document mentions nothing about screen-reader users. You cannot infer that accessibility is out of scope; check product goals, applicable obligations, and scope decisions.

### 2.3. Classifying Severity of Gaps

- **Gap blocking test design:** cannot yet determine expected results or critical rules.
- **Gap testable later:** independent parts can be designed, while one branch or environment awaits confirmation.
- **Priority gap:** possible behaviors are known, yet release order is undecided.
- **Evidence gap:** requirements appear clear, yet data or environment for verification is unavailable.

Classifying helps the team know whom to ask, what is blocked, and what can continue.

## 3. Distinguishing Information Sources

When specs are unclear, multiple sources can provide complementary perspectives. Know what each source can prove and its limitations.

| Source | Can Contribute | Limitations to Note |
|---|---|---|
| Product Owner / business owner | Goals, priorities, rules, and product decisions | May need to consult specialists or impacted teams |
| Business Analyst | Process interpretation, business models, questions, and examples | Analysis is not necessarily final if unapproved |
| Subject-Matter Expert (SME) | Regulations, practices, terminology, and domain risks | Expert opinions must be checked against scope, version, and authority |
| End users | Needs, pain points, expectations, and usage context | Individual feedback does not represent all user groups |
| Customer Support | Recurring issues, confusing scenarios, real-world impact | Tickets may lack context or skew toward users who contact support |
| Operations / SRE | Logs, metrics, incidents, limits, and production behavior | Observed data does not inherently define desired behavior |
| Sales / Customer Success | Customer commitments, deployment needs, and pain points | Must verify commitments are approved and still valid |
| Legal / Security / Privacy | Obligations, constraints, and compliance risks | Applicability must be scoped to the specific product and region |
| Analytics / User Research | Behavior patterns, completion rates, trends, and segments | Quantitative data may not explain root causes |
| Existing docs and contracts | Recorded rules, interfaces, and conditions | May be outdated, unapproved, or conflict with new decisions |

No single source ranking fits every project. For example, for tax rules, tax experts and legal may be essential domain authorities; for feature priority, the product owner typically decides. Identify the question needing an answer and the proper authority for that question.

## 4. Subject-Matter Expertise: Using Within Proper Scope and Authority

### 4.1. When Are Experts Needed?

Seek expert input when requirements involve:

- Legal, financial, tax, or contractual regulations.
- Safety, security, privacy, and identity management.
- Industry workflows with specialized terminology or rules.
- Correctness of formulas, models, or algorithms.
- Operational impact, recovery, and fault tolerance.
- Accessibility and needs of specific user groups.

For example, a tester should not decide medical record retention periods or loan interest formulas. Testers can analyze test cases needed, but rules must be confirmed by an authorized domain owner.

### 4.2. Preparing Questions for Experts

A good question provides context and asks the expert to confirm something concrete:

- **Context:** feature, user group, environment, and version.
- **Unclear point:** missing phrasing or rule.
- **Interpretations:** reasonable alternative readings.
- **Impact:** what differs under each interpretation.
- **Question to decide:** which rule, threshold, exception, or authoritative source applies?
- **Evidence:** relevant docs, examples, logs, or feedback.

Avoid vague questions like "Is this feature right?". Ask "When a transaction is approved by the gateway but the callback has not arrived yet, what status should the order hold and for how long before reconciliation?"

### 4.3. Recording Expert Input

Record:

- Who provided the input and their specialist role.
- Date, product version, and scope of application.
- Supporting basis cited.
- What is confirmed versus merely recommended.
- Conditions or exceptions.
- Who holds authority to approve product decisions.

Expert opinion is a strong specialist basis, yet if it alters product policy or contract scope, formal approval per organizational process is required.

### 4.4. When Experts Disagree

Do not pick the opinion of the loudest or fastest responder. Instead:

1. Document each interpretation and its source.
2. Identify assumptions, standards, or scope behind each view.
3. Compare impacts and risks.
4. Locate authoritative standards, governing bodies, or issued decisions.
5. Escalate the issue to the accountable decision owner.
6. Record the conclusion, approver, and effective time.

If unresolved, keep the question open and flag affected testing. Never turn an unresolved disagreement into an implicit expected result.

## 5. User Feedback: Understanding Real Experience and Needs

Users often describe what they need in everyday language rather than specification language. Feedback like "I don't know if my order is paid" may point to issues with status, notifications, latency, or transaction observability.

### 5.1. Feedback Collection Methods

| Method | Suitable When | Caveats |
|---|---|---|
| Interviews | Need to understand motivations, context, and user workflows | Avoid leading questions and capture participant words accurately |
| Task observation | Need to see users perform a workflow | Don't just ask what they think; observe actions and friction points |
| Usability testing | Need to evaluate task completion capability | Define participant cohorts and representative tasks |
| Surveys | Need input from a larger audience | Question wording, sampling, and response rate affect outcomes |
| Support tickets | Need to identify recurring issues and real edge cases | Deduplicate, classify root causes, and protect personal data |
| Analytics | Need to see behavior at scale and over time | Drop-off rates do not explain causes on their own |
| Post-release reviews/feedback | Need to know if a change solved the problem | Separate short-term reactions from long-term trends |

### 5.2. Asking Non-Leading Questions

A leading question nudges users to confirm what the team already assumes.

| Leading Question | More Neutral Question |
|---|---|
| "Did you find the pay button hard to find?" | "How did you go about finding the next button?" |
| "Was this message clear enough?" | "What do you understand this message to mean, and what would you do next?" |
| "Would you want a cancel button added here?" | "When you want to stop an action, what do you expect to happen?" |
| "The app runs slowly, right?" | "At which step did you have to wait, and under what conditions?" |

Ask users to recount concrete situations, timing, goals, and consequences. Avoid asking only whether they like a solution the team already proposed.

### 5.3. Distinguishing Needs from Proposed Solutions

A user might say "Add a resend email button." That is a proposed solution. The underlying need might be "I need a way to receive the verification link again when the original email goes missing."

These two framings lead to different test scopes:

- Checking only the new button might miss resend limits, anti-abuse controls, and old token states.
- Understanding the need lets the team examine resend flows, token expiration, rate limits, messaging, and security.

Testers should help break down the problem and highlight consequences, while the product authority decides solutions and priorities.

## 6. Evaluating the Quality of User Feedback

Not all feedback carries equal representativeness or reliability. Examine source, context, and accompanying evidence.

### 6.1. Evaluation Factors

- **Source:** which user group does the person belong to; did they experience the issue directly?
- **Context:** which device, version, role, data, and timestamp?
- **Specificity:** does it describe steps, outcomes, and impact?
- **Frequency:** isolated incident, recurring, or trending within a segment?
- **Impact:** does it block task completion, cause data loss, or create financial harm?
- **Representativeness:** does it reflect the target group or a special edge case?
- **Verifiability:** can it be corroborated with logs, analytics, tickets, or direct observation?
- **Recency:** does the feedback apply to the current version?

### 6.2. Do Not Equate Feedback Volume with Importance

A security flaw affecting few users can still have severe consequences. A widely upvoted UI tweak may matter less than a bug blocking a smaller group from completing a core task.

Prioritization must weigh impact, likelihood, user rights, obligations, and recoverability. Feedback volume is a signal, not the sole decision rule.

### 6.3. Watch Out for Sampling Bias

People who proactively submit feedback rarely represent all users. Surveys may over-represent very satisfied or very dissatisfied users. Analytics may miss users blocking trackers or on unsupported devices.

To reduce bias:

- Select participants spanning multiple groups, roles, and experience levels.
- Combine interviews, observation, and quantitative data.
- Document sample composition and collection methods.
- Include users who failed to complete tasks.
- Do not generalize one quote into a universal rule.

### 6.4. Protecting Privacy

When collecting feedback, logs, or recordings:

- Collect only data necessary for the question.
- Mask identifiers, accounts, tokens, and sensitive fields.
- Obtain consent or follow proper collection procedures.
- Restrict access permissions and retention windows.
- Never put real customer data into tickets or training materials without authorization.

## 7. Combining Subject-Matter Expertise with User Feedback

These two sources answer different questions:

- Experts explain what is valid per regulations, processes, or technical constraints.
- Users reveal what happens in real usage context and which needs remain unmet.

For example, a learner reports "I paid, yet still cannot access the course." A payment operations expert explains the gateway returned APPROVED, yet the Enrollment Service confirms enrollment only after receiving a valid callback. The Product Owner must decide the waiting experience: what status to display, what actions to allow, and how long updates should take.

Do not favor one side and ignore the other. Separate:

1. Observed event: gateway returned APPROVED.
2. Technical rule: enrollment confirms only after valid callback.
3. User experience: learner does not understand why course access is blocked.
4. Product question: what message, intermediate status, and update deadline fit best?
5. Decision: product owner confirms behavior and criteria.

### 7.1. Evidence Triangulation

**Triangulation** means cross-checking multiple independent or complementary sources to understand an issue better.

Example:

- Interviews show users do not understand the "Processing" status.
- Analytics show high drop-off on the confirmation waiting screen.
- Logs show callbacks arrive slower than expected on average.
- Payment experts explain provider constraints.
- Product Owner confirms deadlines and messages to display.

When sources converge, the team has stronger footing to write requirements. If sources diverge, that divergence is itself data to investigate, not a reason to choose arbitrarily.

### 7.2. Source Cross-Check Matrix

| Question | Expert | User | Operational Data | Decision Needed |
|---|---|---|---|---|
| Which state counts as payment completed? | Explains gateway and reconciliation states | Users expect clear confirmation | Logs/transactions show real states | Product/Business confirms wording and conditions |
| How long to wait before showing error? | States SLA and dependency limits | Describes acceptable wait time | Measures actual latency | Product owner locks threshold |
| What to do when callback is delayed? | Explains retries/reconciliation | Wants to know if spot is held | Rate of late/failed callbacks | State, message, and recovery rules |

## 8. Turning Feedback into Verifiable Requirements

Initial feedback is typically an observation, emotion, or proposed solution. To serve as a test basis, translate it into conditional behaviors and clear expected results.

### 8.1. Conversion Process

1. Record original feedback verbatim and its source.
2. Identify the goal the user is trying to accomplish.
3. Separate directly observed events from interpretations and proposed solutions.
4. Identify conditions, roles, data, and context.
5. State plausible interpretations and differing impacts.
6. Bring questions to the authorized owner.
7. Record decisions and turn them into requirements/acceptance criteria.
8. Derive test conditions, test cases, and observation points.

### 8.2. Example: Converting Feedback

**Initial feedback:**

> "I clicked enroll, but I don't know if I'm in the class. The page just keeps spinning."

**Additional gathered information:**

- User had verified email.
- Course had available seats when page opened.
- Payment Gateway returned APPROVED.
- Callback to Enrollment Service was delayed.
- Page displayed a spinner with no timeout or explanatory status.

**Questions for Product Owner and experts to confirm:**

- While waiting for callback, what is the business status?
- Can the learner leave the page and check back later?
- What update deadline is committed?
- On timeout, what next-step guidance is shown?
- Are enrollment retries permitted, and how are duplicate transactions prevented?

**Example acceptance criteria after approval:**

- When gateway returns APPROVED and callback is not yet processed, page displays "Confirming payment."
- Learners can reopen history to view the same status.
- When a valid callback is processed, enrollment transitions to CONFIRMED and page updates within the agreed window.
- If deadline expires, system displays status-check instructions and does not automatically create a new transaction.

These criteria are illustrative examples; real projects must confirm exact copy and deadlines.

### 8.3. Writing Testable Acceptance Criteria

A criterion should specify:

- Role or actor.
- Preconditions.
- Action/event.
- Expected outcome.
- Important exceptions.
- How to observe or measure if needed.

Given–When–Then example:

~~~gherkin
Feature: Track enrollment status

  Scenario: Payment approved while callback is pending
    Given the learner submitted a valid enrollment request
      And the payment gateway returned status APPROVED
      And the callback has not been processed yet
    When the learner opens the enrollment status page
    Then the system displays confirming status
      And does not create an additional payment transaction
~~~

Once criteria are approved, testers can design test cases for pending states, successful callbacks, delayed callbacks, invalid callbacks, and retries.

## 9. Handling Conflicting Information Sources

Conflicts can arise among documents, experts, users, and observed system behavior.

Example:

- User story: cancelling a course refunds 100%.
- Finance policy: refunds depend on cancellation timing.
- Support staff: often issue full refunds to preserve goodwill.
- Current system: generates no refund past the start date.

You cannot take current behavior as the standard simply because it runs in production. Nor can a single support ticket reply override financial policy.

### 9.1. Resolution Steps

1. Document each statement and specific source.
2. Record version, effective date, and applicability scope.
3. Determine which source holds authority for that type of decision.
4. Analyze impacts of each interpretation.
5. Escalate questions to the appropriate business owner or domain authority.
6. Record the decision and approver.
7. Update specifications, acceptance criteria, test cases, and related support docs.

### 9.2. Do Not Mechanically Create a Rigid Source Hierarchy

An approved policy may govern product rules, yet if new regulations arise, the team must verify applicability and effective dates with legal specialists. User feedback does not rewrite a contract, yet may show that the contract misses real needs.

Authority depends on the question:

- Product rules: product/business owner.
- Legal interpretation: qualified legal specialist.
- Security rules: security owner or accountable lead.
- Technical implementation: architect/technical owner within technical decision scope.
- Release risk acceptance: release decision authority.

### 9.3. When Still Unresolved

Mark status OPEN, assign respondent, set due date, list impacted tests and risks. Continue testing areas independent of the question. For parts lacking expected results, never record PASS/FAIL based on unapproved assumptions.

## 10. Assumptions, Decisions, and Traceability

### 10.1. Distinguishing Four Types of Information

| Type | Definition | Usage |
|---|---|---|
| **Fact** | Directly observed or confirmed by a trusted source | Record source, timestamp, and context |
| **Hypothesis** | Plausible explanation not yet verified | Propose verification tests; do not use as official expected result |
| **Assumption** | Temporarily accepted premise to keep work moving | Record acceptor, scope, and review deadline |
| **Decision** | Conclusion agreed upon by authorized owners | Record decision maker, rationale, and effective date |

Do not mark something "agreed" based solely on an unconfirmed chat message. When decisions change, retain history and assess impact on existing tests.

### 10.2. Clarification Question Template

~~~text
ID: CLARIFY-ENR-012
Feature: Course enrollment cancellation
Existing source: User story ENR-44, version 1.1
Unclear point: Last deadline for learner cancellation is unspecified.

Interpretations:
  A. Before course start time.
  B. Before the first live session.
  C. A fixed number of days ahead per policy.

Impact:
  Enrollment status, refunds, seat release, and notifications differ.

Question:
  Which rule applies, and are there exceptions by course type?

Decision owners:
  Product Owner + tuition policy owner.

Status:
  OPEN

Affected tests:
  ENR-CANCEL-01, ENR-REFUND-02, ENR-WAITLIST-03
~~~

### 10.3. Decision Template

~~~text
Decision ID: DEC-ENR-012
Effective date: 2026-12-14
Decision owners: Product Owner and tuition policy owner
Decision: Allow cancellation up to 24 hours before the first live session.
Exceptions: Courses with custom terms follow course-specific policy.
Basis: Tuition policy v2.0 and approved product decision.
Impact: Update specifications, UI, refund rules, and test cases.
~~~

Dates and content in this template are illustrative formatting examples, not decisions for any real product.

### 10.4. Tracing from Feedback to Tests

A traceability chain may follow:

User feedback → issue/need → clarification question → decision → requirement/AC → test condition → test case → results/evidence.

This chain explains why a test exists, who confirmed the expected result, and which tests need updates when feedback or policy changes.

## 11. Risk Assessment When Specifications Are Incomplete

Not every open question carries equal risk. Consider:

- Impact if misunderstood.
- Likelihood of occurrence.
- Number of affected users or transactions.
- Detectability before harm occurs.
- Recoverability or reversibility.
- Legal, security, financial, and contractual obligations.
- Dependencies of other teams.

### 11.1. Illustrative Prioritization Matrix

| Unclear Point | Likelihood | Impact | Handling Priority | Rationale |
|---|---:|---:|---|---|
| Potential double charge on retry | 2 | 3 | Very High | Financial impact, hard to reverse |
| Unclear wording in cancel message | 3 | 1 | Medium | Confusing yet does not directly alter transaction |
| Unclear refund deadline | 2 | 3 | High | Affects rights and financial obligations |
| Misaligned sub-label on rarely used screen | 2 | 1 | Lower | Limited impact, manageable in backlog |

Scores are merely a discussion tool. Legal, safety, privacy, or financial risks may require mandatory resolution even when likelihood is low.

### 11.2. Testing Decisions While Awaiting Clarification

- Continue testing behaviors with clear expected results.
- Flag tests blocked by open questions.
- Do not assume outcomes for high-impact branches.
- Propose safe interim checks if approved.
- Document remaining risks in the release report.
- Assign an owner and due date for the question.

If assumptions are needed for internal prototyping or exploration, mark them clearly as assumptions and do not report results as official requirement validation.

## 12. The Tester's Role When Specifications Are Incomplete

Testers can proactively drive clarification and supply analysis, yet are not always authorized to decide product policy.

### 12.1. What Testers Should Do

- Read requirements carefully to spot ambiguities, gaps, or conflicts.
- Supply concrete examples, boundary data, and failure scenarios to clarify.
- Collect relevant feedback and evidence.
- Propose questions, risks, and test approaches.
- Record assumptions, decisions, and traceability.
- Update test cases when the basis changes officially.
- State limitations clearly when reporting results.

### 12.2. What Testers Should Not Substitute for Authorized Decisions

- Unilaterally choose refund policies or legal terms.
- Alter acceptance criteria just because current tests are hard to execute.
- Treat current product behavior as the correct requirement.
- Turn a personal opinion into a universal user rule.
- Discard contrary feedback without logging it.
- Mark tests PASS when expected results are undefined.

### 12.3. Early Collaboration

Clarifying specifications should happen before test cases are finalized or code progresses too far. Testers can participate in refinement, example mapping, prototype reviews, and acceptance criteria discussions. When the team analyzes concrete examples together, many gaps are caught before becoming defects or costly rework.

## 13. From Feedback to Test Suite

Once requirements are clarified, feedback must become executable test cases.

### 13.1. Breaking Down into Conditions

Example feedback: "Learners want to be sure they are enrolled after paying."

After the Product Owner confirms rules, derive:

- When payment is APPROVED and callback valid, enrollment becomes CONFIRMED.
- When payment is PENDING, enrollment stays in waiting status.
- When payment is DECLINED, enrollment is not confirmed.
- Duplicate callbacks do not create duplicate enrollments or transactions.
- Learners can view current status.
- When SLA is exceeded, system provides appropriate guidance.

### 13.2. Condition and Test Case Table

| Condition | Expected | Illustrative Test Case |
|---|---|---|
| Gateway APPROVED, valid callback | Enrollment CONFIRMED | ENR-PAY-01 |
| Gateway PENDING | Enrollment remains PENDING/WAITING | ENR-PAY-02 |
| Gateway DECLINED | Do not confirm enrollment | ENR-PAY-03 |
| Duplicate valid callback | No duplicate side effects | ENR-PAY-04 |
| Invalid signature callback | Reject status update | ENR-PAY-05 |
| Callback past SLA | Display approved status and next steps | ENR-PAY-06 |

Test cases need preconditions, data, steps, expected outcomes, observation points, and evidence. For asynchronous flows, define deadlines and valid intermediate states.

### 13.3. Testing Both Requirements and Experience

User feedback may yield requirements covering:

- Accuracy of business state.
- Messaging and phrasing.
- Information accessibility.
- Response times.
- Resumability after interruption.

Do not verify merely that a notification appears. Check whether content is accurate, users understand it, and appropriate next actions exist. Usability questions may require usability testing with representative users rather than plain text string assertions.

## 14. Common Mistakes When Using Expert Input and Feedback

| Poor Practice | Consequence | Improvement |
|---|---|---|
| Treating one user's feedback as a universal rule | Rule may misrepresent other users | Identify segment, context, and verify further |
| Immediately building the user's proposed solution | Misses root need and risks | Ask goals, observe tasks, and analyze root cause |
| Taking unattributed expert opinions | May rely on wrong or outdated practices | Record basis, scope, and authoritative owner |
| Using production logs as expected results | Confuses current behavior with right behavior | Cross-check against requirements and product decisions |
| Ignoring contradictory feedback | Masks differences across user segments | Segment groups and document differing needs |
| Guessing when docs are ambiguous | Expected results lack authority | Raise questions and escalate to decision owner |
| Omitting dates/versions | Applies old feedback to new product | Tie feedback to versions and timestamps |
| Asking leading questions | Collects answers biased by team assumptions | Use open questions and direct observation |
| Putting personal data in tickets | Creates privacy risk | Mask, minimize, and control access |
| Failing to update tests after decisions | Test suite diverges from current spec | Maintain traceability and impact analysis |

## 15. Practice Exercises

### Exercise 1 — Clarifying an Ambiguous Requirement

**Requirement:** "The system sends an early reminder to learners before a class session."

List at least six questions to clarify and identify sources that can answer them.

**Suggested answers:**

- How early is "early"? Product Owner and training operations confirm.
- Which time zone applies? Data/schedule owner confirms.
- Which channel—email, push, or SMS? Product Owner confirms.
- What if the learner turned off notifications? Product/Privacy confirm.
- What if the schedule changes or is cancelled? Business owner confirms.
- Are duplicate reminders allowed? Product and Notification owners confirm.
- Is there a delivery SLA? Operations and notification provider supply basis.
- Should unpaid learners receive reminders? Enrollment workflow owner confirms.

### Exercise 2 — Distinguishing Facts and Hypotheses

**Scenario:** Five support tickets report users did not receive verification emails. Logs show several requests to the email provider returned 429. A developer suspects users mistyped their email addresses.

Classify facts, hypotheses, and questions to clarify.

**Suggested answers:**

- Facts: five tickets exist within the filtered scope; certain requests returned 429 in logs.
- Hypotheses: users mistyped addresses; provider rate limits; flawed retry logic; emails landing in spam.
- To clarify: 429 rate, masked recipients, retry/backoff behavior, delivery statuses, bounces/spam if available, version, and timestamps.
- Do not conclude root cause from a single source.

### Exercise 3 — Handling Conflicting Opinions

**Scenario:** The Product Owner says course cancellations should be allowed up to start time; the academic specialist says cancellations must lock 24 hours ahead for class prep; customer support frequently grants exceptions for illness.

Propose a resolution approach and list required decisions.

**Suggested answers:**

1. Document all three sources and each statement's scope.
2. Identify impacts on refunds, capacity, waitlists, and class operations.
3. Ask the academic policy owner and Product Owner for the standard rule.
4. Determine whether exceptions need a formal policy, who approves them, and required evidence.
5. Record the official decision, effective date, authorized roles, and acceptance criteria.
6. Design tests for in-window, on-boundary, past-deadline, and approved exception cases.

### Exercise 4 — Converting Feedback into a Test

**Feedback:** "When I download a report, I can't tell whether the report is finished."

Identify the need, clarifying questions, one verifiable criterion after approval, and one test case.

**Suggested answers:**

- Need: know status and retrieve the report once completed.
- Questions: synchronous or background job, deadlines, error states, notifications, access rights, and file retention time?
- Example criterion: when the job finishes within SLA, status transitions to COMPLETED and the download link is visible only to authorized users.
- Test: generate a valid report, observe QUEUED/RUNNING/COMPLETED states, download the file, verify contents, and ensure unauthorized users cannot access it.

## 16. Self-Check Questions

**Question 1.** When a specification is ambiguous, should a tester choose the expected result easiest to test?  
**Answer:** No. The tester must document interpretations and impacts and escalate questions to an authorized owner.

**Question 2.** Does one user's feedback automatically become a product requirement?  
**Answer:** No. It is a signal of a need or issue; evaluate context, representativeness, risk, and product decisions.

**Question 3.** Can expert opinion replace the Product Owner's decision in every case?  
**Answer:** No. Experts provide basis within their domain; decision authority depends on the issue type and governance structure.

**Question 4.** Why separate facts from hypotheses?  
**Answer:** To avoid treating unverified explanations as truth and deriving wrong expected results or fixes.

**Question 5.** What does evidence triangulation mean?  
**Answer:** Cross-checking multiple complementary sources—such as interviews, analytics, logs, and expert input—to understand an issue more completely.

**Question 6.** If two authoritative sources give conflicting rules, what should a tester do?  
**Answer:** Record the conflict, scope, and impact; escalate to an authorized resolver and document the decision.

**Question 7.** When can feedback become a test case?  
**Answer:** When the underlying need is analyzed, behavior and expected outcomes are confirmed, and conditions, data, observation points, and verification criteria exist.

## Key Takeaways

When specifications are incomplete, subject-matter expertise, user feedback, and operational data help teams identify gaps and risks. Each source has distinct value and limits: experts explain domain rules, users describe needs and experiences, data reveals observed behavior, while authorized owners confirm product decisions.

Separate facts, hypotheses, assumptions, and decisions; ask neutral questions; cross-check multiple sources; document source, version, and scope; then turn decisions into verifiable requirements, acceptance criteria, and test cases. Testers proactively drive clarity and supply evidence without turning personal opinions into policy. Test conclusions must clearly state confirmed bases and remaining unknowns.
