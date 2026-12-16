# Finding Missing, Conflicting, or Non-Measurable Requirements

Requirements analysis turns documentation, business rules, and stakeholder discussions into a test basis clear enough for test case design. In test design work, testers need to spot early where requirements leave things unstated, contradict themselves, or rely on unverifiable criteria. If these issues are overlooked, the team may write test cases based on personal interpretation, produce inconsistent expected results, or miss critical behavior.

This lesson focuses on three categories of defects: **missing (incomplete) requirements**, **conflicting requirements**, and **non-measurable requirements**. Related issues such as ambiguity, duplication, infeasibility, and lack of traceability must also be identified because they directly affect testability.

## 1. Why Analyze Requirement Quality Before Test Design?

Requirements form the basis for determining what the system must do, under which conditions, and which outcomes count as pass. A test case is trustworthy only when its expected result traces back to an agreed requirement.

Consider the statement: "The system allows students to register for courses with open seats and processes quickly." This hints at a feature, yet is insufficient for consistent testing:

- Does "students" mean all accounts or only verified accounts?
- Is "open seats" checked when opening the page or when confirming registration?
- What happens if two people register for the last seat simultaneously?
- Can a student who already enrolled in a course register again?
- What does "quickly" mean in duration and under what load conditions?

Two testers can interpret these questions in two different ways and write two different expected results. Therefore, requirements analysis is not merely reading and summarizing documents; it is verifying whether each rule is clear, complete, consistent, and verifiable.

Early analysis delivers the following benefits:

- Reduces test case rework when business rules are clarified late.
- Surfaces risks before software implementation finishes or test data is prepared.
- Aligns business, analysts, developers, and testers on a shared understanding.
- Establishes a basis for defining test scope, priorities, and coverage.
- Highlights unmade decisions rather than leaving the team to guess.

## 2. What Makes a Quality Requirement?

A sound requirement satisfies multiple characteristics. While detail level varies by requirement type, the following criteria provide a useful review baseline.

| Characteristic | Review Question | Warning Signs |
|---|---|---|
| Necessary and accurate | Does the requirement reflect a confirmed need or rule? | Unclear requester or no business justification |
| Clear, unambiguous | Do all readers interpret it the same way? | Undefined terms like "fast", "reasonable", "frequently" |
| Complete | Are key conditions, outcomes, and exceptions stated? | Describes only the happy path |
| Consistent | Does it conflict with other requirements or rules? | Two documents specify different limits |
| Feasible | Can it be built and operated within real constraints? | Demands data or capabilities the system lacks |
| Verifiable | Can Pass/Fail be determined by observation or measurement? | Outcome described only as "good" or "friendly" |
| Singular (atomic) | Does each requirement focus on one main obligation? | One sentence bundles multiple independent rules |
| Traceable | Does it have an ID, source, and links to related goals? | Cannot identify origin or affected scope |
| Prioritized | Is it clear which requirements matter most when trade-offs arise? | Every requirement is marked urgent |

These characteristics reinforce one another. A requirement may be clear yet incomplete; complete yet infeasible; or measurable yet inconsistent with another rule. Accordingly, never rely solely on the question "is the requirement clear?" to judge readiness.

## 3. Identifying Missing (Incomplete) Requirements

An incomplete requirement omits information needed to understand scope, conditions, behavior, or expected results. Gaps may reside within a single sentence, a business flow, a data group, or an entire exception category.

### 3.1. Common Signs

- Describes only the happy path without explaining how invalid data is handled.
- Omits preconditions, actor roles, or permissions.
- Fails to state input limits, units, formats, or rounding rules.
- Omits initial and terminal states of a workflow.
- Does not specify what happens when a dependency fails, times out, or returns invalid data.
- Does not define behavior for repeated requests or concurrent operations.
- Fails to specify whether data is saved, updated, rejected, or left unchanged.
- Omits rules for notifications, logging, user messages, or required side effects.

Not every scenario requires the same depth of detail. However, if an omitted detail affects testable behavior or Pass/Fail criteria, the team must locate where that information lives and who has authority to decide it.

### 3.2. Example: Online Course Registration

Suppose an initial requirement reads:

> Students can register for a course if the course has open seats.

This requirement leaves several questions unanswered:

| Aspect | Missing Information | Question to Clarify |
|---|---|---|
| Account conditions | Which accounts can register? | Are unverified or suspended accounts allowed? |
| Course conditions | In which states is a course open for registration? | Can draft, started, or ended courses be registered for? |
| Capacity | When are open seats confirmed? | Does the system hold seats or only check capacity upon submission? |
| Repeat registration | Can an enrolled student register again? | Is retaking or enrolling in multiple sections of the same course allowed? |
| Academic prerequisites | Are prerequisite courses required? | How are students handled if they have not completed mandatory prerequisites? |
| Schedule | Are time conflicts checked? | Can a student simultaneously register for two courses with overlapping schedules? |
| Cancellation | Under what conditions can registration be canceled? | How are seats released and waitlists processed? |
| Errors and concurrency | What if two people pick the last seat? | Is only one confirmed or is there a waitlist mechanism? |

These questions do not imply every system must support every listed behavior. The aim is to identify which rules need explicit decisions. A confirmed answer might be "retaking is not supported" or "schedule conflicts are not checked"; what matters is not inferring policy from silence in the documentation.

### 3.3. How to Find Gaps

Review requirements from the following perspectives:

1. **Actors and permissions:** Who performs the action? Which roles are allowed or denied?
2. **Preconditions:** What data, states, configuration, or permissions must exist beforehand?
3. **Triggers and inputs:** Which event starts processing? What are the input types, domains, units, and formats?
4. **Main flow:** What steps does the system execute when all conditions are valid?
5. **Alternative and exception flows:** What happens when a condition fails, data is wrong, or a dependency errors?
6. **Outcomes and side effects:** Which states, records, messages, transactions, or events are created?
7. **Boundaries and timing:** What quantity limits, deadlines, ordering, or timeouts apply?
8. **Concurrency and retries:** What happens on resubmission, duplicate processing, or concurrent actions?
9. **Non-functional requirements:** Are there performance, security, accessibility, reliability, or data-retention requirements?

There is no need to force every question onto every requirement. Select the perspectives relevant to the feature and its risks.

## 4. Identifying Conflicting Requirements

Conflicting requirements occur when two or more rules cannot both be satisfied under the same conditions, or when different sources prescribe different behaviors for the same scenario.

Conflicts can occur within a single document, across documents, between requirements and acceptance criteria, or between new requirements and active operational rules.

### 4.1. Signs of Conflict

- Different limits apply to the same entity under identical conditions.
- One requirement permits an action while another forbids it.
- Two rules mandate different processing orders.
- A state is described as both valid and invalid under identical conditions.
- Functional requirements clash with security, privacy, or operational rules.
- A new document updates a rule while an older document is still referenced elsewhere.

Distinguish real conflicts from rules that apply to different scopes. For example, registration limits may vary by course type or student group. Before concluding there is a conflict, compare subjects, conditions, effective times, scope, and versions of each rule.

### 4.2. Example: Class Capacity Limits

Suppose two or more sources describe the same class:

- The functional requirement spec states: each class holds at most 30 students.
- User story acceptance criteria state: the 31st student can still register if the class has not started.
- Operational rules state: once the class reaches capacity, the system places subsequent registrations onto a waitlist.

If all three rules apply to one class, the team cannot determine the expected result for the next registration request. Testers should not pick one document by intuition.

How to handle:

1. Record the verbatim statements and their sources.
2. Confirm whether they share the same scope, subject, and version.
3. Describe a concrete scenario where the rules produce different outcomes.
4. Assess impact on business, data, users, and test cases.
5. Send the question to the requirement owner or authorized decision maker.
6. Document the decision, confirming owner, effective date, and documents needing updates.
7. Reassess affected test cases and links.

Do not resolve conflicts by silently picking the newest rule, the most plausible-sounding rule, or the easiest rule to implement. If a temporary assumption is needed to keep working, clearly record the assumption, scope, approver, and dependent test cases.

### 4.3. Distinguishing Conflicts from Intentional Exceptions

Two different rules do not necessarily conflict if they have distinct applicability conditions.

For example:

- Regular students may register for at most three courses per term.
- Students in a special program may register for up to five courses if approved.

These can both be valid rules if the program and approval conditions are clearly defined. If the requirement omits how the special group is identified or what happens when approval is missing, the issue may be missing information or ambiguity rather than a direct conflict.

## 5. Identifying Non-Measurable Requirements

A non-measurable requirement lacks objective criteria to decide whether the system satisfies it. A requirement may express a valid desire yet still fail to translate into an evaluable test result.

### 5.1. Problematic Phrasing

| Non-Measurable Phrasing | Details Needing Clarification |
|---|---|
| System responds fast | Maximum response time, percentile, load, and measurement environment |
| User-friendly interface | Which tasks, which user groups, which completion criteria |
| Data is secured | Which data, against which actors, which controls, and verifiable outcomes |
| System runs stably | Availability percentage, observation window, and downtime calculation |
| Search returns accurate results | Relevance definition, test dataset, and evaluation criteria |
| Supports many users | Concurrent user count, load profile, and behavior to sustain |
| Notifications sent promptly | Deadline, start-time anchor, and exclusions |

Words like "fast", "stable", or "easy to use" need not always be deleted. They can serve as qualitative goals, provided observable criteria are added when used for acceptance or Pass/Fail decisions.

### 5.2. Turning Desires into Verifiable Criteria

A measurable requirement typically specifies:

- **Measurement target:** which operation, transaction, screen, data, or user?
- **Metric:** time, count, rate, state, accuracy, or condition?
- **Threshold or pass condition:** maximum, minimum, allowed range, or comparison rule?
- **Measurement conditions:** load, device, environment, data, and configuration?
- **Observation method:** logs, API, UI, reports, stored data, or measurement tools?
- **Calculation rule:** start timestamp, end timestamp, denominator, measurement window, and exception handling?

For example, "the course catalog page must load fast" can be turned into a criterion like:

> In the agreed test environment, with the defined dataset and load level, 95% of requests to load the course catalog page complete within 2 seconds, measured from request submission until primary content is ready.

The 2-second figure and load level must be confirmed by stakeholders based on product goals and operational capability. This is an example of criterion structure, not a universal default threshold. If only server response time is measured while the user still waits for content to render, the metric may not reflect the real goal.

### 5.3. Writing Scenario-Based Acceptance Criteria

The Given–When–Then structure clarifies conditions, actions, and outcomes:

~~~gherkin
Scenario: Register when class has open seats
  Given the student has a valid account
    And the class is open for registration
    And the class has at least one open seat
  When the student confirms registration
  Then the system creates a registration record
    And remaining seats decrease by one
    And the student sees a registration success status
~~~

For this criterion to serve as a test basis, the team still must clarify how "valid account" is defined, when seats are held, record uniqueness, and concurrent registration handling. Given–When–Then structures rules clearly, but does not automatically supply missing business decisions.

For non-functional requirements, a similar structure can be used as long as measurement conditions and metrics are stated—for example: "Under agreed load X, at least Y% of requests complete within Z seconds." Parameters X, Y, and Z must be confirmed, versioned, and measured reproducibly.

## 6. Distinguishing Easily Confused Issue Types

A single requirement sentence can suffer from multiple issues at once. Proper classification directs questions to the right owner and prevents fixing the wrong aspect.

| Issue Type | Meaning | Example | Resolution Approach |
|---|---|---|---|
| Incomplete (missing) | Lacks required information | Omits cancellation conditions | Supply missing rule |
| Conflicting | Rules cannot both hold in the same scope | Two sources state different capacities | Identify owner and finalize rule |
| Ambiguous | Multiple reasonable interpretations | "Early registration" has no timestamp cutoff | Define terms and conditions |
| Non-measurable | Lacks objective Pass/Fail criteria | "Accurate search" | Define metrics and thresholds |
| Duplicate | Multiple requirements express the same thing | Two items both mandate locking suspended accounts | Consolidate or designate authoritative source |
| Infeasible | Cannot meet real-world constraints | Demands processing faster than known dependency limits | Analyze constraints and negotiate |
| Untraceable | Lacks clear origin or target | Requirement has no ID or owner | Add source, ID, and links |

For example, "The system must always respond instantaneously" is both ambiguous (since "instantaneously" is undefined) and non-measurable (lacking thresholds and measurement conditions). If another document states a different maximum response time, a conflict also exists. Multiple labels may be attached to the same finding when they describe distinct facets.

## 7. Process for Reviewing and Clarifying Requirements

A structured process helps teams handle findings consistently and ensures final decisions are reflected in test cases.

### Step 1: Collect Sources and Define Scope

Gather authorized baseline sources: requirements, user stories, acceptance criteria, business rules, UI or API specifications, operational docs, and approved decisions. Record versions, effective dates, owners, and applicability scope.

Do not treat informal notes or unconfirmed chats as official requirements. If two sources hold different levels of authority, follow the organization's process defining which source governs.

### Step 2: Split Requirements into Reviewable Statements

A long sentence may contain multiple rules. Split them into small statements, each describing one primary obligation or condition. Assign temporary or formal IDs for easy discussion and traceability.

For example, "Eligible students can register for classes with open seats and receive a confirmation email" splits into:

- Account eligibility conditions for registration.
- Course conditions for open registration.
- Seat check and reservation rules.
- Registration record creation rules.
- Confirmation email sending conditions.
- Behavior when sending email fails.

Splitting helps expose undocumented requirements and avoids forcing one test case to verify too many independent behaviors.

### Step 3: Review Against a Quality Checklist

For each statement, check clarity, completeness, consistency, feasibility, measurability, atomicity, and traceability. Mark unanswered questions rather than filling them with assumptions.

### Step 4: Cross-Check Sources

Compare related requirements covering the same entity and conditions. Cross-check UI flows against business rules, APIs against data models, functional against non-functional requirements, and new requirements against approved rules.

Pay special attention to numbers, units, limits, roles, states, and effective dates—common places where discrepancies arise across documents.

### Step 5: Ask Focused Clarification Questions

A good question identifies:

- The content or requirement ID under review.
- The gap or divergence between two statements.
- A concrete scenario where behavior cannot be determined.
- Options for the authorized decision maker to choose from, if available.
- Impact on design, data, or test planning.

Example:

> Regarding REQ-COURSE-12, two students may submit registrations concurrently when only one seat remains. Should the system confirm one registration and reject the other, or place one request on a waitlist? This decision affects expected results, remaining seat state, and concurrency testing approach.

Questions citing concrete scenarios and impacts get answered much faster than generic questions like "Are the registration rules complete?"

### Step 6: Record Decisions and Update Sources

Save the answer with the confirming owner, decision date, scope, and updated source. If the answer changes requirements, update the authoritative document or issue a new version per change management processes. Never leave decisions trapped in chat messages or one team member's memory.

### Step 7: Update Test Design and Traceability

Reassess affected test conditions, test cases, data, expected results, and priorities. Add new cases if a decision introduces new branches or states; remove or update old cases if they relied on changed rules. Keep requirement-to-test links intact for future impact checks.

## 8. Logging Findings to Track Through Resolution

Avoid jotting down "unclear requirement" in personal notes. Use a structured finding log so stakeholders can track, decide, and re-verify.

| Field | Content |
|---|---|
| Finding ID | Unique finding identifier |
| Requirement ID | Affected requirement or criterion |
| Source and version | Document, section, version, or link |
| Issue type | Missing, conflicting, ambiguous, non-measurable, duplicate... |
| Current text | Brief excerpt needing review |
| Illustrative scenario | Conditions under which the issue affects behavior |
| Impact | Risk to functionality, data, users, or testing |
| Question / proposal | Information needing confirmation or options to review |
| Decision maker | Business owner or authorized authority |
| Status | New, clarifying, decided, updated, risk accepted |
| Test links | Affected test conditions and test cases |

Example finding:

| Field | Illustrative Value |
|---|---|
| Finding ID | FIND-COURSE-04 |
| Requirement ID | REQ-COURSE-12 |
| Issue type | Missing / ambiguous |
| Current text | "Register when class has open seats" |
| Scenario | Two registration requests arrive concurrently when one seat remains |
| Impact | Cannot determine valid registration count and post-processing capacity state |
| Question | Does the system confirm by arrival order or move the remaining request to a waitlist? |
| Status | Clarifying |

This log does not replace official requirements. Once decided, update the requirement source and preserve finding history so it remains clear why test cases changed.

## 9. Turning Clarified Requirements into a Test Basis

Once key issues are resolved, verify whether requirements are ready for test design. A requirement can be considered ready for test design when:

- It has an ID or stable identifier.
- It has a source, version, and owner.
- Actors, applicability conditions, and required behaviors are clearly defined.
- Key inputs have defined types, value domains, units, or validation rules.
- Expected results are observable or measurable.
- Key exceptions and relevant states have been examined.
- No unresolved conflicts remain within the scope under test.
- Remaining assumptions are explicitly documented and approved by an authority.
- Links exist to business goals and related requirements.

Not every requirement needs every detail in a single sentence. Details may live in linked documents, state models, rule tables, or acceptance criteria. What must be ensured is that designers and executors can locate the authoritative source, share the same understanding, and determine pass/fail outcomes.

If an unanswered question does not affect the current scope, it can be logged and managed as a backlog item. If it directly affects behavior or Pass/Fail outcomes, resolve it before treating dependent test cases as complete.

## 10. Practice Checklist

Before moving a set of requirements into test case design, review the following questions:

**Completeness**

- Who acts and what permissions are required?
- Are preconditions and input data clear?
- Are happy paths, alternative flows, and key exceptions documented?
- Are states, data effects, and post-action responses clear?
- Have retries, concurrency, timeouts, and dependency failures been considered?

**Consistency**

- Are limits, units, state names, and terminology consistent?
- Do requirements conflict with acceptance criteria or other rules?
- Do exceptions have clear applicability conditions and scope?
- Are correct versions and sources being used?

**Measurability**

- Can Pass/Fail be determined by objective criteria?
- Have qualitative terms been clarified with metrics or observable criteria?
- Are measurement conditions, data, environment, and calculation rules defined?
- Is there a reliable source for observing results?

**Management and Traceability**

- Does every requirement have an ID, source, and owner?
- Do unresolved findings have owners and tracking statuses?
- Are clarification decisions saved in the authoritative source?
- Have test cases and expected results been updated for new decisions?

## 11. Common Mistakes During Requirement Review

**Guessing missing parts:** Testers fill gaps using familiar behavior from previous projects. This can yield test cases that do not reflect current business needs. Ask questions, log assumptions, and request confirmation.

**Reviewing wording only:** A requirement may read cleanly while still omitting exceptions, states, or operational conditions. Check end-to-end behavior and data side effects as well.

**Treating every difference as a conflict:** Rules may legitimately differ by role, product type, time, or version. Compare scope before concluding conflict.

**Using arbitrary numbers to make requirements look measurable:** Ungrounded performance thresholds or error rates can distort acceptance. Have requirement owners confirm targets, measurement conditions, and thresholds.

**Logging findings without tracking to resolution:** If answers are never reflected back into authoritative docs, other team members may keep using outdated interpretations. Follow through until source requirements and linked test cases are updated.

**Equating document coverage with test readiness:** A requirement that has an ID and links to test cases may still be untestable if expected results are unclear. Evaluate content quality, not merely link existence.

## Conclusion

Finding missing, conflicting, or non-measurable requirements helps teams build a reliable test basis. Testers should examine conditions, inputs, exception flows, limits, states, and outcomes; cross-check sources to uncover conflicts; turn qualitative desires into verifiable criteria; and track questions through to official decisions. Only when requirements are clear and traceable can test cases accurately reflect business rules and yield consistent Pass/Fail results.
