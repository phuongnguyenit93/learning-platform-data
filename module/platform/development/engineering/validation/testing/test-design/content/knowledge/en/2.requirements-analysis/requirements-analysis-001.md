# Identifying the Test Basis from Requirements, Specifications, Contracts, and Models

A valuable test case must demonstrate which rule it is verifying and why the expected result is correct. Therefore, test design begins by identifying the **test basis**: the set of documents, rules, interfaces, and models that describe the behavior the system must implement. Skipping this step makes it easy for testers to create test cases based on guesswork, miss critical conditions, or fail to explain coverage.

In test design, the test basis is translated into test conditions, and then into test cases with preconditions, input data, execution steps, and expected results. Every link in this chain must be traceable back to a confirmed source. This approach keeps testing grounded in evidence, surfaces contradictions early, and focuses effort on high-impact risks.

## Learning Objectives

After this lesson, learners can:

- Identify requirements, specifications, contracts, and models that can serve as a test basis.
- Evaluate information sources for clarity, completeness, consistency, testability, and traceability.
- Break business rules down into verifiable test conditions.
- Select equivalence partitioning, boundary value analysis, decision tables, state transition testing, and risk-based testing appropriate to the source information.
- Link test cases to source requirements and rules to track coverage and change impact.

## 1. What Is a Test Basis?

A **test basis** is the body of information used to determine what needs to be tested and what outcome is considered correct. Depending on the project, this basis may include business requirements, user stories, acceptance criteria, functional specifications, API specifications, inter-service contracts, data rules, workflow diagrams, state models, and non-functional requirements.

Related concepts should be clearly distinguished:

| Concept | Meaning | Example |
|---|---|---|
| Test basis | Confirmed source describing the behavior or constraint to verify | Rule stating each account may book at most 4 tickets for an event |
| Test condition | A specific aspect to verify, derived from the test basis | System rejects a booking if the account's total ticket count exceeds the limit |
| Test case | A set of preconditions, data, execution steps, and expected results to verify one or more conditions | An account that already holds 4 tickets submits a request for 1 more ticket; the system returns a limit error and creates no booking |
| Test oracle | The basis for determining whether the actual result is pass or fail | Error code, booking status, remaining capacity, and data stored in the system |

Basic traceability chain:

**Source and version → Rule or model element → Test condition → Test case → Execution result and evidence.**

For example, requirement REQ-BOOK-02 specifies a limit of 4 tickets per account. From that requirement, the designer derives the condition "do not allow total ticket count to exceed 4", creates test cases for totals equal to 4 and 5, and records execution results alongside the requirement ID. When the limit changes, the team can immediately locate the affected test cases.

A single requirement does not always correspond to exactly one test case. One requirement may need multiple test cases to cover valid data, invalid data, boundary values, and different states. Conversely, an integration test case may verify multiple requirements, but each link must be explicitly recorded to avoid obscuring coverage.

## 2. Identifying Sources for the Test Basis

Each type of source describes the system from a different perspective. Designers should combine relevant sources and clearly identify which version is in effect.

| Source | Information to Extract | Test Questions to Ask |
|---|---|---|
| Business and user requirements | Goals, roles, business rules, main flow, exceptions, acceptance criteria | Who is allowed to perform the action? Which conditions allow or reject it? Which values are constrained? |
| Functional and interface specifications | Data fields, data types, requiredness, default values, messages, error codes, screen or API behavior | Which inputs are accepted? How does the system respond when fields are missing, malformed, or unauthorized? |
| Contracts between components | Preconditions, postconditions, invariants, request/response structure, events, error rules, consistency, and service commitments | What must the caller guarantee? What does the provider guarantee? On failure, is any data modified? |
| Models and diagrams | States, events, decision branches, processing order, data relationships, and component interactions | Are there untested states or branches? Which transitions are invalid? Is related data consistent? |

### 2.1. Business and User Requirements

Requirements state the value the system must deliver and the business constraints it must obey. Sources may include requirement documents, epics, user stories, business policies, or acceptance criteria.

When reading requirements, look for:

- **Actor:** user, administrator, external service, or background job.
- **Trigger condition:** the action or event that initiates the flow.
- **Enabling conditions:** required permissions, states, timing, quotas, or data.
- **Outcome:** created, updated, or returned data, or displayed messages.
- **Exceptions:** rejected, expired, duplicate, or uncompletable cases.
- **Non-functional requirements:** response time, availability, security, accessibility, load capacity, or compatibility.

Words such as "fast", "secure", "easy to use", or "valid" are insufficient to form a test oracle without measurable criteria. Look for agreed thresholds, conditions, and measurement methods. For instance, "fast response" must be concretized into maximum response time, test load, environment, and the percentage of requests that must meet the threshold.

### 2.2. Functional and Interface Specifications

Specifications clarify how requirements are realized in the product. For UI screens, examine field labels, input types, enabled/disabled states, validation messages, and behavior when loading or submitting data. For APIs, examine methods, paths, headers, schemas, data types, required fields, response codes, and error payloads.

Data specifications are also an important source. Data types, lengths, value domains, uniqueness, key relationships, and conversion rules can each generate dedicated test conditions. For example, an integer field should not be tested with valid values alone; check decimals, strings, empty values, negative values, and storage limits if specified.

Technical specifications do not automatically override business rules. If an API document allows a value that a business rule forbids in a particular context, record both layers of conditions and verify that the contract accurately reflects the rule.

### 2.3. Contracts and Rules Between Components

A contract describes what a component may assume and what it must guarantee. Common elements include:

- **Precondition:** what must hold before invoking an operation, such as the user being authenticated and owning the resource.
- **Postcondition:** what must hold after the operation succeeds, such as a record being created and an identifier returned.
- **Invariant:** what must always hold, such as reserved tickets never exceeding capacity.
- **Error rules:** error codes, error payloads, retry behavior, and guarantees of no side effects on failure.
- **Service commitments:** response time, rate limits, retention periods, or availability, where specified.

For distributed systems, also examine consistency, event ordering, duplicate message handling, idempotency, and behavior when a dependency does not respond. Include these behaviors in the test basis only when specified by the contract or requirements; if unclear, record them as questions to confirm rather than making assumptions.

### 2.4. Models and Diagrams

Models represent relationships that are hard to grasp completely in prose:

- **Flowcharts or activity diagrams:** show steps, decision branches, and end points.
- **Decision tables:** list combinations of conditions and corresponding actions.
- **State machines:** describe valid states, triggering events, and transitions.
- **Sequence diagrams:** show the order of exchanges between users, APIs, and dependent services.
- **Domain or data models:** show entities, attributes, relationships, and constraints.

When using models, verify the version, scope, and meaning of symbols. An arrow in a diagram may denote control flow, an event, or a relationship; do not infer detailed behavior if the legend does not define it. Contradictions between a model and prose indicate a need for clarification with the requirement owner.

## 3. Evaluating the Quality of the Test Basis

The existence of a document does not mean it is ready for test design. Before deriving test conditions, evaluate the following characteristics:

| Characteristic | Signs of Readiness | Signs Requiring Clarification |
|---|---|---|
| Clarity | Wording clearly identifies actors, conditions, and outcomes | Vague terms like "usually", "fast", "reasonable" |
| Completeness | Covers main flows, exceptions, data, and relevant constraints | Describes only happy paths, omits error handling |
| Consistency | Documents and models do not state conflicting rules | Two documents specify different limits |
| Testability | Inputs can be set up and outcomes observed | Outcomes are unmeasurable or lack an oracle |
| Traceability | Has identifiers, owners, and links back to the source | Rules appear only in unrecorded conversations |
| Versioning | Clear which document version is active and when it applies | Unclear which changes have been approved |

There is no universal precedence order across all projects when two sources conflict. The team must follow the project's requirement management rules and authoritative source confirmed by the project owner. If no such rule exists, record the source IDs, conflicting content, expected impact, and decision maker. Do not pick one version simply because it is newer or easier to implement.

An insufficiently clear requirement can still yield a **condition requiring verification**. For example, if a rule states "orders expire after 15 minutes" without specifying how the exact 15-minute mark is handled, log a question about time-boundary inclusivity. Do not turn a personal assumption into an official expected result.

## 4. Process for Turning Sources into Test Conditions

Follow this sequence to preserve the link between requirements and test cases:

1. **Collect active sources.** Record document names, requirement IDs, versions, effective dates, owners, and functional scope.
2. **Define test boundaries.** Clarify which components, roles, business flows, integrations, and non-functional requirements are in scope.
3. **Break rules into atomic units.** Each rule should express one verifiable condition or outcome. Preserve source IDs for traceability.
4. **Identify test conditions.** Examine valid and invalid data, permissions, states, timing, limits, decision branches, side effects, and error behavior.
5. **Cross-check sources.** Check whether requirements, specifications, contracts, and models complement or contradict one another. Log open questions.
6. **Select design techniques.** Use equivalence partitioning for data groups, boundary value analysis for limits, decision tables for condition combinations, state transition testing for lifecycles, and risk analysis for prioritization.
7. **Create test cases and oracles.** Each case must specify preconditions, input data, execution steps, expected results, and observable evidence.
8. **Establish traceability and review gaps.** Verify that every important rule has corresponding conditions and test cases, and that every test case has a clear justification.

When decomposing a requirement, you can use the template: **For [actor], when [condition and action], the system must [observable outcome]; if [exception], the system must [error behavior or data guarantee].** This template helps expose missing parts, though it does not replace confirming the content with the requirement owner.

## 5. Selecting Design Techniques Based on Source Information

Test design techniques turn rules into purposeful data sets and scenarios. Choose techniques based on the structure of the test basis:

| Technique | Indicators in the Test Basis | How to Derive Test Conditions |
|---|---|---|
| Equivalence partitioning | A data domain has groups processed identically | Partition the domain into valid and invalid classes; select a representative per class |
| Boundary value analysis | Presence of lower limits, upper limits, thresholds, or transition points | Test immediately below, at, and immediately above each boundary |
| Decision tables | Outcomes depend on multiple combined conditions | List condition combinations and actions; exclude impossible combinations with rationale |
| State transition testing | An entity has states and events that change state | Verify initial state, event, next state, and invalid transitions |
| Risk-based testing | Defects have differing impact or likelihood | Prioritize high-risk flows, data, and integrations; explicitly record reduced coverage when resources are constrained |

### 5.1. Equivalence Partitioning

Equivalence partitioning divides an input domain into groups expected to be processed by the system under the same rule. The goal is to reduce the amount of test data needed while preserving distinct behavioral groups.

For example, if the number of tickets per booking must be an integer from 1 to 4:

- Valid partition: integers 1, 2, 3, or 4.
- Lower invalid partition: integers less than 1.
- Upper invalid partition: integers greater than 4.
- Wrong-type partition: decimals, strings, or values that cannot be parsed as integers.
- Missing-data partition: omitting the quantity field or sending a null/empty value, if the contract distinguishes those cases.

Select at least one representative for each meaningful partition. If two partitions can produce different error codes or side effects, keep them separate rather than merging them merely because both are rejected.

### 5.2. Boundary Value Analysis

Defects tend to cluster where behavior transitions between valid and invalid. For a limit from 1 to 4, typical test values are 0, 1, 2, 3, 4, and 5. With 10 seats remaining, you might test requests for 9, 10, and 11 seats if other business limits permit.

Boundaries must come from a confirmed source. Clarify whether the system uses greater-than or greater-than-or-equal-to, which rounding rule applies, which time unit is used, and which time zone applies. For a 15-minute payment deadline, the moments just before, exactly at, and just after the 15-minute mark are meaningful only once the contract defines behavior at the exact boundary.

### 5.3. Decision Tables

Decision tables fit when outcomes depend on multiple conditions. Each column represents a rule or condition combination; each row lists a condition or action.

For example, creating a ticket booking requires evaluating registration status, capacity, user authentication, and the account's ticket limit. Before creating test cases, clarify which conditions are mandatory and which can occur simultaneously.

| Condition / Action | Rule A | Rule B | Rule C |
|---|---:|---:|---:|
| User authenticated | Yes | Yes | Yes |
| Registration open | Yes | Yes | No |
| Sufficient capacity | Yes | No | Yes |
| Post-request total tickets within limit | Yes | Yes | Yes |
| Result | Create pending-payment booking | Reject due to insufficient capacity | Reject because registration is closed |

The table above is a condensed example, not the complete set of combinations. In actual test design, add cases for unauthenticated users, limit exceeded, and combinations that can occur simultaneously. When multiple conditions fail together, the specification must indicate which error takes precedence or whether multiple errors are returned.

### 5.4. State Transition Testing

When a source describes an entity's lifecycle, list states, events, transition guards, and side effects. Cover not only target states, but also valid transitions, prohibited transitions, and duplicate events if specified by the contract.

For example, a ticket booking has states Pending Payment, Confirmed, and Expired:

    Pending Payment -- successful payment before deadline --> Confirmed
    Pending Payment -- payment deadline elapsed -----------> Expired

From this model, you can derive test cases for paying before the deadline, expiring without payment, attempting to pay after expiration, and requesting an invalid state transition. If the system receives duplicate payment notifications, verify idempotency when the contract requires duplicate notifications not to create duplicate confirmations or transactions.

### 5.5. Risk-Based Testing

Not all conditions carry the same priority. Assess risk based on likelihood, impact, and defect detectability or controllability using a method agreed upon by the team. Qualitative scales or numeric scores may be used, provided the scoring method is stated explicitly; do not treat one simple scoring formula as a universal standard for all projects.

In the ticket booking example, high-priority risks may include overselling capacity, unauthorized booking, miscalculating account limits, charging payment without confirming the booking, and holding seats past expiration. Rare scenarios that cause data loss or severe damage may still warrant high priority. Document prioritization rationale and untested areas so stakeholders understand actual coverage.

## 6. End-to-End Example: Defining the Test Basis for Workshop Ticket Booking

Suppose a team is developing a workshop ticket booking feature. The following rules have been confirmed by the business owner:

- **REQ-BOOK-01:** Logged-in users may book tickets only when event registration is open and sufficient capacity remains.
- **REQ-BOOK-02:** Each account may hold at most 4 tickets for an event, counting both existing tickets and newly requested tickets.
- **REQ-BOOK-03:** The ticket quantity in a single request must be an integer from 1 to 4.
- **REQ-BOOK-04:** A new booking starts in Pending Payment state. If payment succeeds within 15 minutes, it transitions to Confirmed; if it expires, it transitions to Expired and releases the held seats.

The API contract adds that booking creation requests must be authenticated; on success, the system returns a booking ID and Pending Payment status while reserving seats consistently. On failure, the system creates no booking and does not reduce capacity. The state model defines two transitions from Pending Payment to either Confirmed or Expired.

From these sources, we can build an analysis table:

| Source ID | Test Condition | Suitable Technique | Example Data or Scenario |
|---|---|---|---|
| REQ-BOOK-01 | Booking succeeds only when registration is open and capacity is sufficient | Decision table, boundary values | Registration closed; remaining capacity less than, equal to, or greater than requested quantity |
| REQ-BOOK-02 | Account total tickets do not exceed 4 | Boundary values, decision table | Already holds 3 tickets and requests 1; already holds 4 tickets and requests 1 |
| REQ-BOOK-03 | Quantity is an integer from 1 to 4 | Equivalence partitioning, boundary values | 0, 1, 2, 3, 4, 5, and a decimal value |
| REQ-BOOK-04 | Booking transitions properly based on payment outcome and deadline | State transition, time boundaries | Payment before deadline; expired; payment at the exact deadline per confirmed rule |
| API Contract | Success creates booking and reserves seats; failure makes no data changes | Contract testing, invariant checks | Send valid and invalid requests; compare bookings and capacity before/after |

A representative group of test cases can be described as follows:

| Test Case ID | Preconditions and Inputs | Expected Result | Traceability |
|---|---|---|---|
| TC-BOOK-001 | User logged in; registration open; at least 1 seat available; account holds 0 tickets; request 1 ticket | Create Pending Payment booking; capacity decreases by 1 | REQ-BOOK-01, REQ-BOOK-02, REQ-BOOK-03, API Contract |
| TC-BOOK-002 | Same as above, but quantity is 0 | Reject input; no booking created; capacity unchanged | REQ-BOOK-03, API Contract |
| TC-BOOK-003 | Same as above, but quantity is 5 | Reject input; no booking created; capacity unchanged | REQ-BOOK-03, API Contract |
| TC-BOOK-004 | Account already holds 3 tickets; registration open; sufficient capacity; request 1 more ticket | Accept if other conditions hold; total tickets equal 4 | REQ-BOOK-02 |
| TC-BOOK-005 | Account already holds 4 tickets; registration open; sufficient capacity; request 1 more ticket | Reject due to limit exceeded; no additional seats held | REQ-BOOK-02, API Contract |
| TC-BOOK-006 | Registration open, but remaining seats fewer than requested quantity | Reject due to insufficient capacity; no partial booking created | REQ-BOOK-01, API Contract |
| TC-BOOK-007 | Booking is Pending Payment; payment succeeds before deadline | Transition to Confirmed; held seats are not released | REQ-BOOK-04, state model |
| TC-BOOK-008 | Booking is Pending Payment; deadline elapses without payment | Transition to Expired and release seats per contract | REQ-BOOK-04, state model |

These test cases are only a representative set. A complete suite must add condition combinations, unauthenticated requests, closed registration, capacity exactly equal to requested tickets, concurrently held tickets, and relevant integration errors. In particular, the phrase "reserving seats consistently" must be clarified in the contract regarding how two concurrent requests competing for the last seat are handled. If the contract does not specify this, it is a gap in the test basis that must be confirmed by the owner.

## 7. Maintaining Traceability and Change Control

Bidirectional traceability answers two questions:

- **Requirements to tests:** Which conditions and test cases cover each important requirement? Are any rules untested or only partially tested?
- **Tests to sources:** Which rule does each test case verify? Are any test cases based on unapproved assumptions or outdated versions?

A minimal traceability matrix may include these columns:

| Source ID and Version | Rule / Condition | Test Case IDs | Coverage Level | Status / Evidence |
|---|---|---|---|---|
| REQ-BOOK-02 v1.2 | Account total tickets do not exceed 4 | TC-BOOK-004, TC-BOOK-005 | Valid boundary and over-limit | Record run results and report link |
| REQ-BOOK-04 v1.0 | Pending Payment transitions to Confirmed or Expired | TC-BOOK-007, TC-BOOK-008 | Both documented transitions | Record actual state and execution timestamp |

When a requirement changes, identify:

1. Which rule, specification, or model element changed.
2. Which test conditions and test cases are linked to that source.
3. Which data, preconditions, oracles, or environments need updating.
4. Which integrations and related flows might be affected despite having no direct link.
5. Which test cases need re-execution and what evidence confirms the change has been verified.

A traceability matrix does not replace impact analysis. A change to seat-reservation rules can affect capacity, payments, booking cancellations, and reporting, even when those parts live in separate documents.

## 8. Common Gaps to Catch Early

When reviewing a test basis, actively look for easily overlooked items:

- **Unmeasurable wording:** "fast", "valid", "sufficient", "frequently" without thresholds or definitions.
- **Undefined boundaries:** unclear whether limits are inclusive, or how exact expiration timestamps are handled.
- **Unclear data semantics:** failing to distinguish missing fields, null, empty strings, zero, and default values.
- **Missing error rules:** omitting error codes, messages, error precedence, or failure side effects.
- **Incomplete states:** missing terminal states, prohibited transitions, or error recovery paths.
- **Undescribed interactions:** omitting concurrent requests, duplicate messages, timeouts, or dependency outages.
- **Unmeasurable non-functional requirements:** missing load, thresholds, environment, collection method, and pass criteria.
- **Unclear source validity:** missing version, owner, or approval decision.

For each gap, record the ambiguity, related source, impact on test design, and required decision maker. If the team must proceed before getting an answer, all temporary assumptions must be clearly marked, approved, and scheduled for update once the official source is supplemented.

## 9. Review Checklist Before Finalizing Design

- [ ] Active documents, models, contracts, and versions have been identified.
- [ ] Each important rule has a stable identifier or source reference.
- [ ] Main flows, alternative flows, exceptions, and relevant non-functional requirements have been separated.
- [ ] Data, permissions, preconditions, postconditions, states, and side effects have been identified.
- [ ] Equivalence partitions and boundary values have been checked for bounded data domains.
- [ ] Decision tables have been used for condition combinations and state models for lifecycles with transitions.
- [ ] Conditions have been prioritized by risk, and uncovered areas are explicitly documented.
- [ ] Each test case has inputs, execution steps, expected results, and an observable oracle.
- [ ] Traceability works from requirements to test cases and from test cases back to sources.
- [ ] Contradictions, assumptions, and unconfirmed questions have been documented.

## Conclusion

Properly identifying the test basis enables a team to know which behavior it is verifying, which rules govern it, and what evidence is needed to reach a conclusion. Requirements state business goals and constraints; specifications describe how behavior is exposed; contracts define commitments between components; and models clarify flows, decisions, and states. By combining these sources, assessing their quality, and maintaining traceability to every test case, the team can build a test suite with clear inputs, expectations, and coverage while catching specification gaps early.
