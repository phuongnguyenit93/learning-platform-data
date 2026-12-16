# Specifications, Approved Examples, and Business Rules as Evaluation Basis

## 1. To Conclude Correctly, First Know What to Rely On

A meeting-room booking application has a rule: users may cancel their own booking at least two hours before the meeting start time. A tester creates a booking starting at 10:00 and sends a cancellation request at 08:00. The API returns an error. The tester considers this a defect because exactly two hours prior should still allow cancellation. The developer argues the condition must be "earlier than two hours," so 08:00 right on the boundary is rejected. The Product Owner recalls that the original rule allowed cancelling "two hours before the meeting," but is unsure whether the exact boundary is included.

This dispute cannot be settled by reading the code or choosing whichever interpretation is convenient. The team must find an **authoritative evaluation basis**: approved specifications, approved business examples, and active business rules. From that basis, the tester determines the expected result and how to evaluate the actual result.

A test case only has value when its expected result has a clear rationale. If a test executes the steps properly yet guesses the expected outcome, the Pass/Fail conclusion can still be wrong.

In the **Evaluation Basis** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson helps you identify and properly use authoritative sources as the basis for testing. After this lesson, you will be able to:

1. Distinguish test basis, test condition, expected result, and test oracle.
2. Identify specifications, approved examples, and business rules usable as evaluation bases.
3. Evaluate reference sources by authority, version, scope, clarity, and consistency.
4. Combine multiple sources to determine expected results without inventing rules.
5. Transform rules and examples into decision tables, state transitions, boundary conditions, and test cases.
6. Handle missing, ambiguous, conflicting, or outdated specifications.
7. Maintain traceability from evaluation basis to tests, results, defects, and decisions.

**Running scenario (hypothetical learning example):** a meeting-room booking system comprising a web UI, Booking API, database, and calendar service. All rules, IDs, times, and data in this lesson are teaching examples; real projects must use organization-approved sources.

## 2. Test Basis, Expected Result, and Test Oracle

### 2.1. What Is a Test Basis?

A **test basis** is the body of information used to determine what needs to be tested and which results are considered correct. Depending on the system under test, the test basis may include:

- Requirement specifications and acceptance criteria.
- Business rules, policies, and glossaries.
- Approved business examples or scenarios.
- API contracts, schemas, data mappings, and state models.
- Approved designs, architecture, and technical decisions.
- Applicable quality criteria, SLAs/SLOs, or standards.
- Operational guidelines and commitments of dependent systems.

A test basis does not have to be a single document. What matters is determining **which source applies, which version is in effect, and who has authority to confirm it**.

### 2.2. What Is an Expected Result?

An **expected result** describes what must happen when executing a test under defined conditions. Expected outcomes may include:

- Return value or status code.
- Final state of an entity.
- A record created, updated, or left unchanged.
- An event emitted or not emitted.
- A UI behavior displayed.
- A measurable limit, such as response time or error rate.
- A qualitative outcome evaluated against an agreed rubric.

Expected results must derive from the test basis. Do not write expected outcomes merely because "the current system behaves that way."

### 2.3. What Is a Test Oracle?

A **test oracle** is the mechanism or reference source used to decide whether actual results meet expected results. An oracle may be:

- A specific value stated in the specification.
- A formula or business rule.
- A state model.
- A decision table.
- An independent reference system.
- A property that must always hold (invariant).
- A comparison across implementations.
- Expert or user evaluation against a rubric.

For example, the test basis states that no two Confirmed bookings overlap for the same room. An oracle can query all relevant bookings and verify this invariant after sending two competing requests.

### 2.4. Distinguishing the Four Concepts

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Test basis** | What source do we rely on to test? | BR-BOOK-01 and AC-BOOK-03 |
| **Test condition** | Which specific condition or aspect needs testing? | Cancelling a booking at the exact 120-minute mark |
| **Expected result** | What must happen? | Cancellation request is accepted and booking becomes Cancelled |
| **Test oracle** | How do we verify whether actual is correct? | Cross-check response, booking status, and audit record |

These concepts are connected but not interchangeable. Having a test condition without a clear expected result prevents a Pass/Fail conclusion. Having an expected result without a reliable oracle makes verification difficult.

## 3. Specifications as a Primary Basis

### 3.1. Common Types of Specifications

| Specification Type | Content | How Used in Testing |
| --- | --- | --- |
| Business requirement | Business goals and needs | Identify value and scope to achieve |
| Functional requirement | System behavior and functions | Define inputs, outputs, rules, and states |
| Non-functional requirement | Performance, security, reliability, usability, etc. | Define metrics, conditions, and thresholds |
| User story | Needs from a user role perspective | Identify tasks and desired benefits |
| Acceptance criteria | Specific acceptance conditions | Derive expected results and test conditions |
| API contract | Interface and data exchange behavior | Verify requests, responses, schemas, and errors |
| Data specification | Data types, domains, relations, and rules | Design valid, boundary, and invalid data |
| State model | States and state transitions | Verify action sequences and transitions |
| UI specification/prototype | Layout, copy, and interactions | Verify display, operations, and messages |
| Quality standard/policy | Applicable technical or organizational criteria | Define compliance conditions and evidence |

Projects may use different document titles. Look for actual content and authority rather than relying solely on file names.

### 3.2. Specifications Must Have Applicability Scope

When reading a requirement, determine:

- Which product, module, or API is affected?
- Which user roles are in scope?
- Which version or release does it apply to?
- Which environments, devices, regions, or tenants?
- Are there preconditions or exceptions?
- Is any part excluded or handled by another system?

For example, "Admins can cancel any booking" may only apply to Admins within the same tenant. Without reading the scope section, a tester might misinterpret Admin privileges as system-wide.

### 3.3. Functional and Non-Functional Specifications

Functional specifications describe what the system does. Non-functional specifications describe the quality level or constraints the system must satisfy.

Examples:

- **Functional:** An Employee can create a booking for an available room.
- **Performance:** The p95 of the room-search API does not exceed the approved threshold under the reference workload.
- **Security:** Unauthorized users cannot read bookings of another tenant.
- **Reliability:** Confirmed bookings are preserved per recovery policy.
- **Accessibility:** The booking flow meets the accessibility criteria chosen by the project.

Do not invent performance thresholds or security standards if specifications lack them. Explicitly flag items requiring an owner's decision.

## 4. What Role Do Approved Examples Play?

### 4.1. Examples Turn Abstract Rules into Concrete Cases

A rule might state:

> A booking is confirmed only if the room is available for the entire requested interval.

An approved example may illustrate:

- Booking A: 09:00–10:00.
- Booking B: 10:00–11:00.
- Both bookings may coexist because the intervals touch at the boundary without overlapping, per the half-open interval convention [start, end).

This example helps testers, developers, and product owners understand how the rule applies to a specific situation.

### 4.2. Examples Do Not Automatically Cover Every Case

An approved example only proves the handling of **the described case** and the rules confirmed by an authorized person. Do not generalize arbitrarily:

- An example allowing back-to-back schedules does not prove schedules with identical start times are allowed.
- An example in one time zone does not prove time zone conversion is correct.
- An example for the Employee role does not prove all roles have identical permissions.
- A single successful request example does not prove retries or concurrent requests are safe.

Combine examples with general rules, specifications, and boundary conditions.

### 4.3. Examples Must Carry Approval Status and Source

When using an example as a basis, record:

- Example ID or name.
- Approving person/group.
- Approval date or version.
- Requirement/rule illustrated by the example.
- Scope of application.
- Assumptions and exceptions.
- Current status: Draft, Approved, Superseded, or Rejected per process.

A screenshot from a test environment is not automatically an "approved example." It may merely capture current behavior, even if that behavior is a defect.

### 4.4. Golden Examples and Reference Data

Some projects maintain a set of golden/reference examples, such as:

- Approved inputs and outputs.
- Sample files and expected transformation results.
- Reference data records.
- Result sets used to reconcile reports.
- Business scenarios confirmed by the owner.

This dataset is useful for regression and automated testing, but requires version management. When rules change, golden examples must be reviewed and updated alongside the basis.

## 5. Business Rules as the Foundation of Expected Results

### 5.1. What Do Business Rules Describe?

A **business rule** describes conditions, limits, permissions, calculations, or constraints that the organization requires the system to follow.

Examples in the room-booking app:

- Only authorized users may book rooms.
- A room cannot have two overlapping Confirmed bookings.
- A booking's end time must be after its start time.
- The owner may cancel a booking before a defined cutoff time.
- Cancelled bookings do not count toward occupied slots.
- Every booking must belong to a valid tenant.
- Notifications are sent only after the booking enters the appropriate state.

Business rules may reside in documents, policies, configuration tables, contracts, or approved decisions. The official source must be identified.

### 5.2. Writing Rules by Condition and Outcome

A clear rule typically specifies:

- **Subject:** object or role governed by the rule.
- **Condition:** applicability condition.
- **Action/constraint:** what is allowed or prohibited.
- **Outcome:** resulting state or output.
- **Exception:** exceptions, if any.
- **Authority:** authorized owner/source.

Example:

> For a Confirmed booking, only the owner or an Admin in the same tenant may cancel; when a valid request is accepted, the status transitions to Cancelled and the slot is no longer occupied in the room schedule.

From this rule, tests can be created for the owner, same-tenant Admin, cross-tenant Admin, Viewer, already cancelled bookings, and bookings no longer eligible for cancellation.

### 5.3. Time-Based Rules Need Defined Boundaries

Words like "before," "after," "within," "at least," and "no more than" easily cause differing interpretations.

| Phrasing | Question to Finalize |
| --- | --- |
| 2 hours before the meeting | Is exactly 2 hours accepted? |
| No more than 6 bookings | Is 6 valid? |
| After confirmation | Confirmed on the client or committed on the server? |
| Within 60 seconds | Measured from which timestamp to which timestamp? |
| Next business day | According to which holiday calendar and time zone? |
| Expires at 00:00 | Does 00:00 belong to the start day or end day? |

Do not resolve these ambiguities by guessing. Document the question, state its impact on tests, and request owner confirmation.

### 5.4. Rules Must Be Consistent Across Layers

A rule may be enforced in:

- UI validation.
- API validation.
- Service/domain logic.
- Database constraints.
- Scheduled jobs or workers.
- Reports and integrated systems.

If the UI allows an action that the API rejects, or the API returns success while the database fails to uphold the invariant, the team must determine **which layer holds authoritative decision power** and the required end-to-end behavior.

## 6. Identifying Authoritative Sources and Effective Versions

### 6.1. Not All Documents Hold Equal Authority

Sources may include:

- Approved requirements.
- Business owner decisions.
- Mandatory policies or standards.
- API contracts accepted by provider/consumer.
- Architectural decision records.
- Prototypes or mockups.
- Emails, chats, or meeting notes.
- Current software behavior.

These sources do not inherently carry equal weight. Prototypes may be purely illustrative, chats may contain unrecorded decisions, and current software behavior may be buggy.

### 6.2. A Reference Order of Review

Depending on organizational process, priority may follow:

1. Mandatory authoritative policies or regulations.
2. Approved requirements/acceptance criteria for the release.
3. Current business rules or decision records.
4. Contracts/schemas accepted by owning parties.
5. Approved golden examples and relevant design docs.
6. Explanatory docs, discussions, or informal notes.
7. Observed behavior of the current version.

This is only a reference framework. If the organization has an official source hierarchy, follow that rule. When two authoritative sources conflict, do not pick whichever is more convenient.

### 6.3. Managing Versions and Effective Dates

Each source should record:

- ID, title, and document type.
- Version/revision.
- Approval status.
- Effective date and expiration date, if any.
- Owner and approver.
- Applicable release or scope.
- Superseding source if superseded.

For example, acceptance criteria v3 takes effect in release RC-8. Tests on RC-7 must use the baseline effective for RC-7, unless a retroactive decision is made. Do not use new docs to evaluate old builds without explicitly noting it.

### 6.4. Maintaining a Source Register

| Source ID | Type | Version/Status | Owner | Scope | Used for Tests |
| --- | --- | --- | --- | --- | --- |
| BR-BOOK-01 | Business rule | v2 / Approved | Booking PO | Room booking rules | Overlap, permission |
| AC-CANCEL-04 | Acceptance criteria | v3 / Approved | Product | Booking cancellation | Boundary retest |
| API-CAL-02 | API contract | v2 / Active | Integration owner | Calendar API | Request/response |
| EX-BOOK-07 | Approved example | v1 / Approved | Business owner | Time intervals | Boundary examples |
| DM-BOOK-03 | Data model | v4 / Current | Data owner | Booking records | Persistence/state |

This table is an example. A source register helps practitioners know which basis is being used and avoid referencing outdated documents by mistake.

## 7. Evaluating the Quality of a Test Basis

### 7.1. Clear

A person with appropriate domain knowledge can understand the requirement consistently.

Signs of unclear specs:

- Subjective adjectives without criteria such as "fast," "easy," "safe."
- Words like "before," "after," "sufficient," "valid" lacking definitions.
- Omitted roles or actors.
- Unclear final state.

### 7.2. Complete

The basis describes sufficient information needed for the test scope:

- Preconditions.
- Behaviors and exceptions.
- Inputs/outputs.
- Roles and permissions.
- States and side effects.
- Critical error conditions and recovery.

This does not mean a document must describe every implementation detail. The goal is enough detail to understand and evaluate the requirement.

### 7.3. Consistent

Sources do not contradict each other on the same rule. For instance, a business rule allows owners to cancel up to 120 minutes before the meeting, while the API contract says more than 180 minutes. This conflict must be resolved before using either as an oracle.

### 7.4. Verifiable / Testable

Conditions, behaviors, or metrics can be identified for evaluation. A qualitative requirement can still be verifiable if supported by a rubric, observable scenario, and acceptance criteria.

### 7.5. Traceable

Each important requirement has an ID and can link to test conditions, test cases, results, and defects. When requirements change, the team can identify which tests require review.

### 7.6. Current and Approved

The source must be active and accepted by an authorized owner. A highly detailed document that has been superseded is not a valid basis for the current release.

### 7.7. Test Basis Evaluation Checklist

- [ ] Source and ID are identified.
- [ ] Version and approval status are clear.
- [ ] Applicability scope matches the build/release.
- [ ] Terms and roles are defined.
- [ ] Conditions, exceptions, and boundary values are described.
- [ ] No unresolved contradictions exist.
- [ ] Expected results are observable or measurable.
- [ ] An owner can confirm when clarification is needed.
- [ ] Links exist to tests and evidence.
- [ ] Changes are communicated and managed.

## 8. Combining Multiple Sources to Determine Expected Results

### 8.1. Example: Cancelling a Booking Right on the Boundary

Suppose three sources exist:

- BR-BOOK-01: owners may cancel when at least 120 minutes remain before start time.
- AC-CANCEL-04: cancellation request is accepted if current time is no later than startAt minus 120 minutes.
- EX-CANCEL-02: a booking at 10:00 is successfully cancelled at 08:00.

These sources are consistent if "no later than" includes the exact 08:00 mark. Expected at 08:00 is accepting the request, transitioning status to Cancelled, and releasing the slot per rule.

### 8.2. Do Not Check Only the Response

A cancel request might return 200 while the status stays Confirmed. Combine multiple observation points:

- API response per contract.
- Booking status in the authoritative data store.
- Audit event.
- Calendar event or notification if in scope.
- Ability to re-book the room after cancellation.

An oracle may be a set of assertions rather than a single value.

### 8.3. Rules for Combining Different Sources

When multiple sources complement one another:

1. Use business rules to understand intent.
2. Use acceptance criteria to determine concrete conditions.
3. Use API contracts to define communication interfaces.
4. Use data/state models to determine state and side effects.
5. Use approved examples to validate interpretation on representative cases.
6. Verify all sources share compatible versions and do not conflict.

Do not use an API contract to substitute for business rules if the contract only describes schemas and status codes.

### 8.4. When No Single Source Is Complete

An owner-approved **decision record** may be needed to synthesize and finalize the rule. Record:

- Issue requiring a decision.
- Existing sources.
- Different interpretations.
- Impact on users and tests.
- Final decision.
- Approver and effective date.
- Requirements/tests needing updates.

## 9. Test Oracles: How to Know Whether a Result Is Right

### 9.1. Specification-Based Oracle

Compare actual against expected directly stated in requirements or contracts.

Example: a valid booking creation API must return a booking ID and status per contract.

Advantage: clear when specifications are complete. Limitation: specs may be incomplete or wrong, and some outcomes need checks beyond the response.

### 9.2. Rule- or Model-Based Oracle

Use formulas, decision tables, or state models to compute expected results.

Example: two intervals [start1, end1) and [start2, end2) overlap when:

\[
start1 < end2 \quad \text{and} \quad start2 < end1
\]

This oracle is valid only if the half-open interval convention [start, end) has been approved. If the product uses different boundary rules, the formula must change.

### 9.3. Reference Implementation

Compare SUT outputs against a trusted reference implementation. For instance, two independent data converters processing a standard input set.

Note: a reference implementation may also have defects or share wrong assumptions. Its source and limitations must be known.

### 9.4. Metamorphic Testing

When knowing exact outputs for all inputs is hard, verify **relations that must hold across multiple runs**.

Examples:

- Adding a booking in a different room does not alter search results for ROOM-A outside defined rules.
- Changing time zone representation while keeping the same absolute instant still points the booking to the same instant.
- Resending the same request with an idempotency key does not increase the final booking count.
- Widening a search window must return a result set containing results from the narrower window, per defined semantics.

Metamorphic relations must also rest on confirmed rules. Do not invent relations merely because they seem plausible.

### 9.5. Differential Testing

Run the same input through two implementations or versions and compare results to spot differences. For instance, comparing an old and new parser on a standard dataset.

A difference does not automatically prove the new version is wrong. Determine which version is the reference, which changes are intentional, and which contract is in effect.

### 9.6. Qualitative or Human Oracles

Outcomes like understandability, content quality, or user experience require rubrics and structured evaluation.

For example, with the message "Time slot has already been booked by another user," a rubric can check:

- User understands the operation did not complete.
- Does not falsely show Confirmed status.
- Provides clear next steps.
- Valid entered data is preserved per requirements.

Specify who evaluates, the context, user sample, and how disagreements are handled.

### 9.7. Multiple Oracles for One Test

For critical transactions, use multiple independent checkpoints:

- Response conforms to contract.
- Database holds accurate state.
- Events are emitted properly.
- External systems are updated.
- UI reflects final state.

Complementary oracles catch cases where one layer reports success while side effects remain incomplete.

## 10. Translating Bases into Test Conditions and Test Cases

### 10.1. From Requirement to Test Conditions

Example business rule BR-BOOK-01: no two Confirmed bookings overlap for the same room.

Can be decomposed into:

- Two completely identical bookings.
- One booking nested inside another.
- One booking starting within another's interval.
- Two bookings touching at the boundary.
- Empty or reversed intervals.
- Bookings in Cancelled status.
- Two concurrent requests arriving simultaneously.
- Bookings belonging to different tenants or rooms.

### 10.2. Equivalence Partitioning

Divide inputs into groups expected to be handled similarly.

Example: maximum recurring bookings is 6 per hypothetical requirement:

- Valid partition: 1 to 6.
- Invalid below domain: 0 or negative numbers.
- Exceeding limit: greater than 6.
- Wrong type: string or null if prohibited by contract.

You need not test every number if valid partitions and oracles are clear, though representative boundaries still must be checked.

### 10.3. Boundary Value Analysis

For a maximum limit of 6:

- 5: just below the limit.
- 6: right at the limit.
- 7: just above the limit.

For the rule requiring cancellation at least 120 minutes prior:

- 121 minutes before.
- Exactly 120 minutes before.
- 119 minutes before.

These values are prone to expose comparison operator, rounding, or time zone bugs. Expected results must follow the spec, not be inferred from unclear examples.

### 10.4. Decision Table

A decision table helps test combinations of conditions.

Example: booking cancellation:

| Condition | Rule A | Rule B | Rule C |
| --- | --- | --- | --- |
| Requester is owner or authorized Admin | Yes | Yes | No |
| Booking is Confirmed | Yes | Yes | Yes |
| At least 120 minutes remaining | Yes | No | Yes |
| Outcome | Allow cancellation | Reject due to cutoff | Reject due to permission |

Add cases where the booking is not Confirmed, roles belong to another tenant, and exact boundary timing if within scope.

### 10.5. State Transition Testing

If a booking has states Draft, Confirmed, Cancelled, Expired, identify:

- Source state.
- Action.
- Transition guard/condition.
- Target state.
- Side effects.
- Disallowed actions.

For example, Cancelled cannot revert to Confirmed unless an approved reactivation rule exists.

## 11. Handling Missing, Ambiguous, or Conflicting Bases

### 11.1. Missing Information

For example, a requirement states "API must respond quickly" without metrics, thresholds, load, or measurement points.

Actions:

1. Record the missing information.
2. Explain why the gap prevents a conclusion.
3. Propose measurement options without turning proposals into requirements yourself.
4. Identify the decision owner.
5. Mark affected tests as Pending Clarification.
6. Continue independent tests that already have a valid basis.

### 11.2. Ambiguity

For example, "two hours before the meeting" can mean less than or equal to 120 minutes, or strictly less than 120 minutes.

State both interpretations and affected test conditions. Do not let testers, developers, and product owners each use a different definition.

### 11.3. Conflicts

Example:

- Business rule: cancellation allowed when at least 120 minutes remain.
- API contract: cancellation allowed when more than 180 minutes remain.
- Approved example: a 10:00 booking cancelled at 08:00.

Do not pick one of the three unilaterally. Record the conflict, sources/versions, impact, and authorized decision owner. Meanwhile, tests relying on this rule lack a trustworthy oracle.

### 11.4. Outdated Sources

A previously approved example may no longer apply after a policy change. You need to:

- Check version and effective date.
- Locate superseding decisions in authorized project sources.
- Confirm with the owner if unclear.
- Update traceability and mark the source superseded when authorized.

Do not let current production behavior automatically override specs; production may also contain defects.

### 11.5. Recording Clarification Questions

| Field | Content |
| --- | --- |
| Clarification ID | CLAR-BOOK-01 |
| Question | Is cancelling at exactly 120 minutes before start time accepted? |
| Existing sources | BR-BOOK-01, AC-CANCEL-04, EX-CANCEL-02 |
| Interpretations | Inclusive of exact boundary / strictly earlier than boundary |
| Impact | Expected results and boundary tests |
| Decision owner | Product owner |
| Status | Pending |
| Decision/version | Record once approved |

## 12. Integrated Example: Establishing Basis for Booking Rules

### 12.1. Hypothetical Basis Set

- **BR-BOOK-01:** no two Confirmed bookings overlap for the same room.
- **BR-BOOK-02:** time intervals follow the [start, end) convention.
- **AC-BOOK-03:** booking requests are confirmed only if the room is available at commit time.
- **EX-BOOK-07:** booking A 09:00–10:00 and booking B 10:00–11:00 may coexist.
- **API-BOOK-02:** success response contains booking ID and status Confirmed.
- **DM-BOOK-04:** each booking stores room ID, start, end, timezone, and status.

These are hypothetical sources for practice. In real projects, verify owner, version, and approval.

### 12.2. Determining Expected Results per Case

| Test Condition | Expected per Basis |
| --- | --- |
| Booking B 10:00–11:00 after Booking A 09:00–10:00 | Allowed because intervals only touch at boundary |
| Booking B 09:30–10:30 | Rejected due to overlap |
| Booking B in a different room | Allowed if other conditions are valid |
| Booking A already Cancelled | No longer occupies slot per status rule |
| Two concurrent requests for same room/time | At most one Confirmed booking after commit |
| API returns Confirmed but DB lacks booking | Discrepancy between contract and final state; investigate |

### 12.3. Sample Test Case

**TC-BOOK-BOUNDARY-01 — Two bookings touching at time boundary**

- **Test basis:** BR-BOOK-01, BR-BOOK-02, EX-BOOK-07, API-BOOK-02.
- **Precondition:** ROOM-A has Confirmed booking 09:00–10:00.
- **Input:** new request for ROOM-A 10:00–11:00 same date and time zone.
- **Steps:** send request → read response → query new booking → verify both intervals.
- **Expected:** request confirmed; both bookings have distinct IDs; no overlapping intervals.
- **Oracle:** contract response and non-overlap invariant on final data.
- **Evidence:** request/response, booking IDs, timestamps, status, build, and test data.

### 12.4. When Expected Results from Sources Do Not Match

Suppose the API returns 409 even though the approved example allows boundary-touching schedules. Check:

- Do the requests share the exact room ID and time zone?
- Is the existing booking really 09:00–10:00?
- Is there a third booking or hidden status?
- Is the API contract version right?
- Does comparison logic use the [start, end) convention?
- Was test data reset?

If conditions are valid and sources active, there is basis to file a defect. If sources conflict, clarify before concluding.

## 13. Traceability from Basis to Results

### 13.1. What Questions Does Traceability Answer?

- Which requirements lack tests?
- Which source does each test case rely on?
- When a business rule changes, which tests need review?
- Which defect violates which requirement?
- What evidence and build back a Pass/Fail conclusion?
- Which release decisions rest on which risks?

### 13.2. Sample Traceability Matrix

| Source ID | Test Condition | Test Case | Oracle/Evidence | Result |
| --- | --- | --- | --- | --- |
| BR-BOOK-01 | No overlap in same room | TC-BOOK-OVERLAP-01 | Final data invariant | Pass/Fail after run |
| BR-BOOK-02 | Two touching intervals | TC-BOOK-BOUNDARY-01 | Contract + booking data | Pass/Fail after run |
| AC-CANCEL-04 | Cancel at exact 120-min mark | TC-CANCEL-BOUNDARY-01 | Response + status + audit | Pass/Fail after run |
| API-BOOK-02 | Booking creation response | TC-BOOK-CREATE-01 | API schema/status/body | Pass/Fail after run |
| EX-BOOK-07 | Approved example | TC-BOOK-BOUNDARY-01 | Comparison with golden example | Pass/Fail after run |

The matrix can be maintained in a test management tool, issue tracker, or project document. Keep IDs stable and linked to exact source versions.

### 13.3. Coverage from Test Basis

You can measure:

- Percentage of requirements linked to at least one test.
- Percentage of critical business rules with test conditions.
- Percentage of golden examples included in regression.
- Percentage of tests executed on the target build.
- Percentage of high risks backed by evidence.
- Number of conflicting sources or pending clarifications.

Ratios must state their denominators. Having 100% of requirements linked to tests does not mean all tests ran or all risks are controlled.

## 14. Managing Test Basis Changes

### 14.1. When Specifications Change

Changes to requirements, business rules, or API contracts can invalidate old tests. Reference workflow:

1. Record source ID and old/new versions.
2. Identify changes in conditions, outputs, permissions, or side effects.
3. Identify dependent test cases and data.
4. Assess how far past Pass results remain valid.
5. Update expected results/oracles and test cases.
6. Re-run new tests or appropriate regression.
7. Notify result consumers and relevant owners.

Do not silently edit expected results in test scripts without updating the test basis. That destroys the ability to explain why outcomes changed.

### 14.2. When Golden Examples Are Updated

A new example may revise prior understanding. Determine:

- Does the new example replace or merely supplement?
- Does it apply to all cases or an exception?
- Do tests using the old example need expected result changes?
- Who approves it and from which version does it take effect?

Preserve history to explain results from previous builds/releases.

### 14.3. When Code and Specifications Diverge

Current code is evidence of implementation, not automatically a business basis. If code differs from requirements:

- Confirm the requirement is still in effect.
- Check if an unrecorded change decision record exists.
- Compare behavior with approved examples and contracts.
- Log a deviation/defect if authoritative basis is clear.
- If design needs to change, document the decision and update official sources.

Do not "fix tests to green" by changing expected results to match code without an authorized business/technical decision.

## 15. Common Mistakes When Using Evaluation Bases

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Using current behavior as expected | Can legitimize defects | Cross-check active specifications and rules |
| Using draft documents as official basis | Unapproved conclusions | Check approval status and owner |
| Generalizing one example into a universal rule | Misses boundaries and exceptions | Combine examples with rules and boundary tests |
| Omitting versions | Tests use wrong baseline | Attach source version and effective date |
| Ignoring contradictions | Everyone evaluates differently | Record conflicts and request a decision |
| Expected only checks status code | Misses wrong data/side effects | Use multi-observation-point oracles |
| Inventing thresholds when specs lack them | Turns opinions into criteria | Propose and obtain owner approval |
| Not updating tests when rules change | Regression evaluates against old rules | Perform impact analysis and version control |
| Not tracing tests to sources | Hard to explain Pass/Fail | Source ID → condition → case → result |
| Treating every warning as a defect | Creates unfounded issues | Classify findings, questions, and defects |

## 16. Practice Exercise: Building a Test Basis for Booking Cancellation

### 16.1. Scenario

You receive these hypothetical sources:

- **BR-CANCEL-01:** owners may cancel a booking at least 120 minutes before start time.
- **AC-CANCEL-02:** valid cancellation transitions the booking to Cancelled.
- **EX-CANCEL-03:** a booking starting at 10:00 is cancelled at 08:00.
- **API-CANCEL-01:** API returns 200 when the request is accepted.
- **DM-BOOK-01:** bookings have status Confirmed or Cancelled.
- An unapproved chat note says "Admins can cancel any booking."

**Tasks:**

1. Classify which sources can serve as a basis and which need confirmation.
2. List clarification questions regarding the exact 120-minute boundary.
3. Determine the expected result for 08:00 once sources are confirmed consistent.
4. Design test cases for 121 minutes, 120 minutes, and 119 minutes before start time.
5. Identify which oracles to check beyond HTTP 200.
6. Propose how to handle the chat note about Admin permission.
7. Write a clarification record if the permission source lacks authority.
8. Create traceability from BR/AC/EX/API to test cases.
9. Identify which tests must be re-run if the business rule changes from 120 to 180 minutes.

### 16.2. Suggested Solution

| Test Condition | Expected if Rule "at least 120 minutes" Is Approved |
| --- | --- |
| 121 minutes before start | Allow cancellation |
| Exactly 120 minutes | Allow cancellation |
| 119 minutes | Reject per cutoff rule |
| Non-owner user | Reject, unless an approved delegation rule exists |
| Already Cancelled booking | Do not trigger duplicate cancel side effects outside policy |

Oracles should check the response, final booking status, audit record, and related side effects. An unapproved chat note is insufficient to grant Admin permissions automatically; require owner confirmation and official source updates.

### 16.3. Self-Assessment Criteria

A strong solution:

- Identifies sources and versions.
- Distinguishes official sources, approved examples, and unconfirmed notes.
- Bases expected results on evidence, including boundaries.
- Checks final state and side effects in the oracle.
- Records conflicts instead of resolving them unilaterally.
- Provides traceability showing which tests need updates when rules change.

## 17. Project Record Templates

### 17.1. Source Register

~~~text
Source ID:
Source type (specification / approved example / business rule / contract):
Title / location:
Version / revision:
Approval status:
Effective date / release:
Owner / approver:
Scope:
Supersedes / superseded by:
Related requirements:
Notes / limitations:
~~~

### 17.2. Test Basis Review

~~~text
Review ID:
Test objective:
Sources and versions:
Authority / approval checked:
Scope and applicability:
Terminology / roles:
Conditions / exceptions:
Boundary rules:
Consistency conflicts:
Missing information:
Clarification owner:
Review outcome:
~~~

### 17.3. Test Oracle Record

~~~text
Test ID:
Test basis IDs:
Condition:
Expected result:
Oracle type (specification / rule / model / reference / metamorphic / human):
Observation points:
Comparison method:
Pass / Fail rule:
Known limitations:
Evidence:
~~~

### 17.4. Clarification Record

~~~text
Clarification ID:
Question:
Sources in conflict or missing:
Alternative interpretations:
Affected requirements / tests:
User or business impact:
Decision owner:
Decision:
Approval / effective version:
Tests to update:
~~~

## 18. Summary: Expected Results Need a Source, and Oracles Need Verification

Specifications, approved examples, and business rules are crucial sources for defining what the system must do. Together they form the test basis, from which testers derive test conditions, expected results, and test oracles. When sources are clear, current, authoritative, and consistent, the team can draw far more trustworthy conclusions.

Keep six principles in mind:

1. **Identify the source:** know which requirement, rule, example, or contract is used.
2. **Check authority and version:** is the source approved and currently in effect?
3. **Do not overgeneralize examples:** use examples to illustrate rules, then test boundaries and exceptions.
4. **Build clear oracles:** define observation points, comparison methods, and Pass/Fail criteria.
5. **Clarify conflicts:** log questions and await an authorized decision.
6. **Maintain traceability:** link source → condition → test case → evidence → result.

A test result must do more than say "Pass" or "Fail." It must answer **against which basis, which version, by what method, and within which boundaries**. That is the foundation for producing explainable, repeatable test evidence suited for quality decisions.
