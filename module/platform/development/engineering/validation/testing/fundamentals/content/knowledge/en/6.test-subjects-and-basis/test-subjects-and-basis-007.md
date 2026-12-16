# Identifying Unverified Assumptions in the Test Basis

## 1. Why Can a Well-Written Test Case Still Be Wrong?

An application lets customers book car-repair appointments. The requirements document states only: **"Customers can book an available time slot."** A tester writes a case: select 09:00, submit request, expect the API to return status `CONFIRMED`. The test passes. Yet when shop staff review it, they say new bookings must enter **pending confirmation**; the shop only holds the bay after staff approval. The test executed cleanly against an unverified assumption: "submitting a booking request equals confirming the booking."

This is not a syntax error in a test script. The issue goes deeper: **the basis used to design the test was insufficiently clear**, yet the test author filled the gap by guessing. Once guesses enter expected results, they look like official requirements and produce misleading PASS/FAIL reports.

In software testing, the **test basis** is the body of information used to determine what needs testing and which outcomes count as right. It can include requirements, user stories, acceptance criteria, API contracts, business rules, designs, data models, security policies, regulations, operational docs, and input from accountable stakeholders.

An **unverified assumption** is a statement treated as true to construct scope, conditions, data, or expected results without sufficient evidence or trustworthy confirmation. An assumption may seem reasonable, common, or true in an earlier version; none of those automatically make it true for the current product.

In module **VALIDATION_TESTING_FUNDAMENTALS**, learners build foundations on error, defect, failure, verification, validation, test levels and types, test case design, data/environment preparation, choosing manual or automated testing, and risk-based coverage assessment. This lesson belongs to the **Test Subjects and Basis** chapter, focusing on reading the basis critically so unknowns never turn into unfounded test expectations.

After this lesson, you can:

- Distinguish **test basis**, **test object**, **test condition**, **test case**, **test oracle**, and **assumption**.
- Spot hidden assumptions in requirements, data, states, time, roles, integrations, and environments.
- Evaluate information sources by authority, currency, completeness, and testability.
- Record unclear assumptions, formulate concrete questions, and gather evidence to verify or refute them.
- Decide when temporary test design can proceed, when tests must be marked BLOCKED/INCONCLUSIVE, and when clarification is required before concluding.
- Maintain links across basis, assumptions, risks, test cases, results, and acceptance decisions.

## 2. Distinguishing the Test Basis from the Test Object

The terms below often appear together yet answer distinct questions:

| Term | Question | Appointment-booking app example |
| --- | --- | --- |
| **Test basis** | Based on what do we decide what to test and what is right? | Booking requirements, slot-hold rules, API contract, cancellation policy, user goals. |
| **Test object** | Which component/product is being evaluated? | Booking-creation API, slot-management service, mobile app, notification system. |
| **Test condition** | Which aspect/behavior needs checking? | Never confirm beyond capacity; pending bookings must not display as confirmed. |
| **Test case** | What concrete data, preconditions, steps, and expected result apply? | Slot has two confirmed bookings; customer submits a third; expect no third confirmation. |
| **Test oracle** | How do we tell whether actual is right or wrong? | Business-owner-approved capacity rule, DB state, and API response. |
| **Assumption** | What is being treated as true without sufficient evidence? | "A PENDING booking already consumes one slot." |

A requirement can be a test basis without sufficing for every aspect. For instance, "booking succeeds" does not clarify status, reservation behavior, hold expiry, notifications, or concurrent requests. Testers must surface unknowns rather than inventing rules.

### 2.1. Assumptions Differ from Requirements, Constraints, and Hypotheses

| Information type | Meaning | How to handle |
| --- | --- | --- |
| **Confirmed requirement** | Rule/behavior agreed by an authorized party | Use as basis and record source/version |
| **Constraint** | Condition limiting design or usage, e.g., supporting only specific Android versions | Confirm scope and include in test basis |
| **Assumption** | Provisional claim treated as true yet unverified | Record clearly, assess risk, and seek verification |
| **Diagnostic hypothesis** | Possible explanation for a failure under investigation | Design observations/experiments to refute or support |
| **Approved decision** | Choice with an accountable owner and effective date | Record decision-maker, scope, and review conditions |
| **Observed behavior** | Evidence of actual behavior in a given environment/time | Record source, conditions, and generalization limits |

For example, "the API currently returns PENDING" is an observation from one build. It does not prove **business rules require** PENDING or that future builds must behave that way. Current behavior might itself be the defect.

### 2.2. Not Every Assumption Is Wrong

In projects, you cannot verify every detail before starting work. Some assumptions are needed for initial planning. The problem is not having assumptions, but rather:

- Failing to record them as assumptions.
- Not knowing who can confirm them.
- Failing to assess consequences if the assumption is wrong.
- Turning them into expected results without disclosure.
- Reporting PASS or closing tests while the basis remains unconfirmed.

An assumption may become verified as true, rejected, temporarily accepted with authority, or remain inconclusive. Each status leads to different actions.

## 3. Common Test Basis Sources

The test basis is more than a single requirements file. Depending on the product, these sources complement or cross-check one another:

| Source | Information available | Questions to ask |
| --- | --- | --- |
| **Business requirements / BRD** | Business goals, policies, limits | Who approved? Still valid? Any exceptions? |
| **User stories / acceptance criteria** | Roles, tasks, acceptance conditions | Are error paths, states, and permissions fully described? |
| **Functional / non-functional specs** | Inputs, outputs, rules, performance, reliability | What are thresholds, units, denominators, and measurement conditions? |
| **API / schema / event contracts** | Data types, error codes, required fields, idempotency | Is the contract currently deployed or outdated? |
| **Design / architecture / data models** | Components, flows, relationships, constraints | Is the design approved and synced with code? |
| **Prototypes / UI / content design** | Layouts, labels, interactive behavior | Is this reference design or locked requirement? |
| **Policies / contracts / regulations** | Rights, data protection, compliance duties | Which jurisdiction, region, and effective date apply? |
| **Runbooks / ops / SLOs** | Alerts, recovery, backups, operational capacity | Which thresholds are mandatory? Who owns incidents? |
| **Incident / defect history** | Past failures, triggers, impact | Confirmed root cause or post-incident speculation? |
| **Users and domain experts** | Real workflows, exceptions, expectations, needs | Do participants represent the right roles and authority? |
| **Current system behavior / telemetry** | What happens in real environments | Is data representative, current, unbiased, and well-instrumented? |

### 3.1. Ranking Source Trustworthiness

Never judge solely by document title or presence in source code. When evaluating a source, weigh:

1. **Authority:** does the person/unit providing it hold authority to define that rule?
2. **Currency:** which version, customer segment, region, and timeframe does it govern?
3. **Consistency:** does it conflict with other sources or newer policies?
4. **Specificity:** are conditions, thresholds, exceptions, and definitions concrete enough?
5. **Traceability:** does it link to decisions, tickets, versions, or approvers?
6. **Testability:** can outcomes be observed or measured?

Running code has authority to describe **current behavior**, not necessarily **desired behavior**. A chat message may hold useful context, yet if it conflicts with approved policy, clarify before using it as an oracle.

### 3.2. Conflicts Between Sources Are Signals to Resolve

Example:

- User story says appointments confirm immediately.
- API contract defines initial status as `PENDING`.
- Shop staff say manual confirmation is required.

Never pick one of the three by preference. Establish the **effective business workflow**, decision owner, applicability scope, and documents needing updates. Until aligned, tests can verify clearly defined technical behaviors, yet must not claim "successful booking" is validated.

## 4. Hidden Assumptions in the Test Basis

Assumptions can appear along every dimension of a test case. The categories below form a review checklist, not an exhaustive list.

### 4.1. Assumptions About Terms and Business Meaning

Words like "success," "sent," "booked," "completed," "valid," "user," and "on time" are often interpreted differently.

| Phrase in document | Unverified assumption | Questions to clarify |
| --- | --- | --- |
| "Booking succeeded" | Creating the request already secured the slot | Which state confirms? Who confirms? |
| "Notification sent" | Provider accepted request means user received it | Distinguish queued, accepted, delivered, or read? |
| "Valid user" | Merely having an account | Must it be activated, verified, or hold specific roles? |
| "Order cancelled" | Order has no remaining side effects | Must stock release, refund trigger, and notification send? |

**How to handle:** build a glossary or state model, align definitions with business owners, and link each definition to acceptance criteria.

### 4.2. Assumptions About Boundaries, Units, and Calculations

A number lacking units or comparison operators yields wrong expected results. For instance, "cancel 2 hours before" can mean:

- At least 2 hours remaining is allowed; exactly 2 hours is allowed.
- Strictly more than 2 hours remaining; exactly 2 hours is rejected.
- Counted by calendar hours or elapsed exact duration?
- Evaluated in shop timezone or device timezone?

For money, clarify minor units, rounding, taxes, pre/post discounts, FX rates, and price-lock timing. For storage, distinguish MB vs. MiB; for time, specify timezone and clock source.

### 4.3. Assumptions About State and Event Ordering

Documents often describe normal paths while omitting:

- Which states can a given state transition to?
- How are duplicate or late-arriving events handled?
- Are there intermediate states, retries, timeouts, or rollbacks?
- Can users act from two devices simultaneously?
- What happens when two users contend for one resource?

For example, "customer cancels appointment" leaves unspecified whether cancellation works in `PENDING`, `CONFIRMED`, or mid-payment. A case checking only `CONFIRMED` cancellation does not represent all states.

### 4.4. Assumptions About Roles, Identities, and Permissions

"Users can view their own appointments" hides several questions:

- Is "their own" matched by user ID, phone number, booker, or service recipient?
- Can shop staff view all branch appointments or only assigned ones?
- Can locked accounts or expired tokens view data?
- Can administrators bypass every constraint?
- Does the API trust a user ID sent by the client?

Leaving the permission model unclear lets tests pass for simple roles while missing cross-account access vulnerabilities.

### 4.5. Assumptions About Data and Data Quality

Tests may assume data is always complete, unique, clean, normalized, or ordered. Reality includes:

- Null, empty, duplicate, stale, or inconsistent values.
- Unicode, whitespace, casing, regional date and number formats.
- Records imported from legacy systems or synced lazily.
- Data modified between read and write.
- Sensitive data requiring masking or restricted access.

Testing only "pretty" fixtures risks accidentally validating false assumptions about data cleanliness.

### 4.6. Assumptions About Integrations and External Systems

For example, "SMS service returns success" does not state:

- Does success mean request accepted or message delivered to the handset?
- Does the partner retry? Can it send duplicates?
- Are callbacks signed, and can they arrive out of order or minutes late?
- How are rate limits, timeouts, and transient errors handled?
- Does the sandbox match production on error codes, timing, and payloads?

Mocked tests validate internal logic, not all partner behaviors. Always record what integration fidelity backs the evidence.

### 4.7. Assumptions About Environment and Operational Conditions

Phrases like "system responds fast," "supports Android," and "recoverable" mean little without:

- Build, configuration, hardware, browser/OS, and versions.
- Load model, concurrent users, duration, and data distribution.
- Network conditions, latency, disconnects, and recovery.
- Resources, backups, deployment regions, and dependencies.
- SLO thresholds, latency percentiles, error rates, and recovery times.

### 4.8. Assumptions About Usability and Real Needs

"Easy-to-use UI" may be only the dev team's opinion. Clarify who uses it, what goals, which devices, which languages, accessibility needs, and how task success is measured. Notably, **meeting specifications does not prove validation** when the initial basis missed real user needs.

## 5. Signals That a Basis Contains Unverified Assumptions

When reading a test basis, watch for these cues:

| Signal | Risk | Critical question |
| --- | --- | --- |
| Qualitative words: "fast," "easy," "usually," "valid," "immediately" | No measurable criteria or multiple interpretations | How fast? Valid per which rules? |
| Missing actor or role | Unclear who is authorized to act | Customer, staff, or admin? |
| Missing preconditions/postconditions | Expected result depends on unstated state | What are initial state and side effects? |
| Missing boundaries and units | Misinterpreted thresholds, rounding, cutoffs | Is exact boundary included? Which unit and timezone? |
| Words like "always," "never," "every" | Absolute claims lacking scope | Which exceptions, limits, and conditions exist? |
| One sentence packing multiple rules | Missed branches and precedence | How are conflicting conditions resolved? |
| Happy path only | Missing failures, retries, cancellations, auth, bad data | What happens when dependencies fail or actions repeat? |
| Source lacks version/effective date | May use outdated policy | Who confirms the source is current? |
| Conflicts across docs, UI, API, and current behavior | Unclear which oracle holds | Who is the authorized owner to resolve it? |
| Expected results inferred from current code | Risk of legitimizing defects | Does an independent requirement or decision confirm it? |
| Test cites no source for expected result | Hard to review and trace | Does expected come from requirement, contract, or assumption? |

A great test-review question is:

> **"If someone asks why the expected result must be this, can I point to an authoritative source and applicable conditions?"**

If the answer is merely "I think users want that," "the legacy system did it," or "that's what the API returns right now," record the assumption and verify further.

## 6. Running Example: Clarifying Reservation Policy in an Appointment App

Suppose the initial test basis has three sentences:

1. "Each time slot holds at most 2 cars."
2. "Customers can submit booking requests for slots with remaining capacity."
3. "Staff process booking requests."

Those three sentences cannot support full test design. Hidden assumptions emerge:

| ID | Hidden assumption | Why does it affect test outcomes? | Question to verify |
| --- | --- | --- | --- |
| A-01 | Submitting a request immediately takes a spot | Determines whether a third customer can request that slot | Is capacity consumed in `PENDING` or only `CONFIRMED`? |
| A-02 | PENDING auto-expires after some duration | Affects capacity and slot recovery flow | Is there an expiry? How long? Measured by which clock? |
| A-03 | Staff can confirm at any time | Could exceed capacity if many pending requests exist | On confirmation, re-check capacity or was a spot already held? |
| A-04 | Two concurrent requests run sequentially | Could miss race conditions | How does the system guarantee atomicity/synchronization? |
| A-05 | Cancelling always frees the spot immediately | Affects displayed slots and other buyers | Which bookings free spots? Is there a pending-refund state? |
| A-06 | Capacity 2 applies to all services and staff | Services may differ in duration/resources | Is capacity scoped per shop, service, technician, or slot? |
| A-07 | Appointment times use device timezone | Time shifts when customers travel | What is the canonical timezone and DST rule? |

### 6.1. Writing Actionable Clarification Questions Instead of "Requirements Are Unclear"

A useful clarification request states:

- **Source:** which sentence or document lacks detail.
- **Unknown:** which plausible interpretations exist.
- **Impact:** how each interpretation changes test outcomes/product behavior.
- **Responder:** who has authority to set the rule.
- **Deadline:** needed before design, before execution, or before release decision.

Example question for A-01:

> "When a customer submits a booking request, does the `PENDING` state consume one of the slot's two spots? If two customers submit concurrently when one spot remains, should the system hold spots by request arrival order, by staff confirmation time, or by another rule? Please confirm which state reduces capacity and the expected behavior when capacity is exhausted."

This question frames the ambiguity and impactful scenarios without nudging toward one predetermined option.

### 6.2. Verifying Assumptions with Evidence

Suppose the business owner confirms:

1. `PENDING` does **not** consume a spot.
2. Only when staff confirm does the system claim a spot; capacity must be checked atomically at that moment.
3. If no spot remains when staff try to confirm, the request cannot move to `CONFIRMED`; staff must propose another slot.
4. `PENDING` expires after 30 minutes if unprocessed, measured by server UTC clock.

Those four rules now become a new basis once recorded in approved requirements or decisions. Test cases are redesigned:

| Test ID | Precondition / action | Expected result per confirmed basis |
| --- | --- | --- |
| BK-01 | Slot has 2 spots, 0 `CONFIRMED`; two customers submit `PENDING` | Both requests stay `PENDING`; confirmed capacity unreduced |
| BK-02 | Slot has 2 spots, 2 `CONFIRMED`; customer submits new request | System blocks creating request as if open; returns full-slot response per contract |
| BK-03 | Slot has 1 spot left; two staff confirm two `PENDING` requests nearly simultaneously | Only one moves to `CONFIRMED`; the other remains in appropriate state with no-capacity notice |
| BK-04 | `PENDING` created 29m 59s before test time | Not yet expired if clock normalized and rule is 30-min expiry |
| BK-05 | `PENDING` at exact 30m mark per locked expiry rule | Expired; cannot be confirmed via active-`PENDING` path |
| BK-06 | Expired `PENDING`, staff attempts to confirm | Rejected; claims no spot and requires new/rescheduled booking per policy |
| BK-07 | One `CONFIRMED` booking is validly cancelled | Capacity released per rule; state and remaining spots stay consistent |

Note: BK-01 shows **pending request count does not equal held spots**. If an earlier test expected two `PENDING` requests to fill both spots, update its expected result per the newly confirmed rule. That is a basis update, not arbitrary test editing.

### 6.3. What If Answers Have Not Arrived Yet?

Never pick a rule on your own just to make tests look finished. You can:

- Proceed with testing clearly defined conditions, e.g., verifying request API schema validity.
- Log A-01 as **UNVERIFIED**, assessing risk and owner.
- Mark tests needing the capacity oracle as **BLOCKED** or **INCONCLUSIVE**, depending on whether unrun or run without verdict.
- Track the clarification item in the backlog with a resolution deadline.
- If the project needs a temporary ruling, obtain authorized temporary acceptance noting scope, expiry, and risk; never turn temporary rulings into permanent rules.

## 7. Process for Identifying and Verifying Assumptions in the Test Basis

### Step 1 — Frame Test Questions Before Reading Details

Clarify the objective: which behavior, which risk, for which user group, on which version? Without a goal, reviews turn into scattered question lists.

### Step 2 — Gather and Inventory Basis Sources

List documents, decisions, contracts, models, accountable people, and operational data used. Record versions/effective dates and trace links. Flag conflicts between sources rather than silently favoring the easiest-to-access source.

### Step 3 — Read Against the Assumption Checklist

Scan across dimensions:

1. Terms and definitions.
2. Roles, permissions, and identities.
3. Data, types, units, boundaries, and normalization.
4. States, events, ordering, retries, and timeouts.
5. Time, timezones, deadlines, and clocks.
6. Integrations, contracts, dependencies, and external errors.
7. Environments, configurations, load, and platforms.
8. Security, privacy, compliance, and retention.
9. User needs and real-world context.
10. Exceptions, infeasible conditions, and unsupported scope.

### Step 4 — Turn Claims into Answerable Questions

Avoid "clarify logic." Write concrete questions listing plausible options and differing outcomes. Answers may come from requirements docs, owner decisions, contracts, prototypes, live trials, or other evidence depending on the unknown's nature.

### Step 5 — Assess Impact If the Assumption Is Wrong

Evaluate impact on money, data, privacy, safety, compliance, UX, operations, and reliability. A button color assumption may carry minor impact; an assumption about who can view customer records can pose severe risk.

### Step 6 — Verify with the Right Source

Pick an appropriate verification method:

| Unknown type | Verification source / method |
| --- | --- |
| Business rules | Product owner, domain experts, approved decisions |
| API behavior | Active contract, API owner, schema and version checks |
| Architecture/transactions | Architect, code paths, data design, integration trials |
| Privacy/security | Security owner, policies, permission matrices, authorized tests |
| Needs/usability | Representative users, task observation, UX research |
| Performance/ops | SLOs, service owner, load models, metrics, representative envs |
| Real-world data | Data owner, data dictionary, controlled anonymized profiling |

Not every assumption resolves by asking one person. Technical assumptions require inspecting designs or running experiments; user-need assumptions require user evidence rather than internal opinions.

### Step 7 — Update Test Basis and Test Design

Once verified, record the decision in the authoritative source, update versions or links, then update affected test conditions, data, and expected results. If a decision applies only to one version or customer tier, record those applicability conditions.

### Step 8 — Track Open Items

Never close an assumption merely because you asked a question. Transition status only when evidence, decisions, or recorded risk acceptance exists. Assign owners, review dates, and triggers when conditions change.

## 8. Prioritizing Unverified Assumptions

Not every assumption warrants halting all testing. Prioritize by consequence if wrong, likelihood of being wrong, uncertainty, and impact on expected results.

### 8.1. Illustrative Priority Matrix

| Level | Description | Typically appropriate action |
| --- | --- | --- |
| **Critical** | Wrong assumption risks financial/data loss, exposure, safety hazards, or major compliance breaches; tests directly depend on it | Clarify before concluding; consider pausing affected scope or requiring authorized decision |
| **High** | Can distort core business behavior, state, or release decisions | Prioritize clarification in refinement/test planning; never mark PASS on guesses |
| **Medium** | Affects secondary UX or rare paths, manageable short-term | Record, verify by milestone, and add tests once basis is ready |
| **Low** | Minor impact, unlikely to alter main conclusions | Track in backlog while recording source and conditions |

Examples:

| ID | Assumption | Consequence if wrong | Illustrative priority |
| --- | --- | --- | --- |
| A-01 | Does `PENDING` consume a spot? | Overbooking or rejecting valid customers | High |
| A-02 | Who can view personal appointments? | Private data exposure | Critical |
| A-03 | Is 30-min expiry UTC or device time? | Slots held/expired at wrong moments | High |
| A-04 | Is secondary button label blue or gray? | Slight visual inconsistency, context-dependent | Low/Medium |
| A-05 | Does SMS accepted equal delivered? | Customers miss notices while system thinks sent | Medium/High per workflow |

Levels are qualitative illustrative ratings. Project teams must agree on scales, evaluators, and concrete consequences. Never substitute fake-precision numerical multiplication for sound judgment on severe risks.

### 8.2. When Can You Proceed with a Temporary Assumption?

Partial work can continue if:

- The assumption is recorded clearly with an owner.
- Dependent scope is explicitly bounded.
- Tests independent of the assumption are separated from tests needing the missing oracle.
- An authorized owner approves temporary acceptance when decisions are needed.
- An expiry date or re-verification trigger is set.
- Reports never present provisional evidence as verified conclusions.

For example, the team can test booking API schema, token auth, and data errors independent of reservation policy. Yet do not conclude remaining spot counts after `PENDING` are right until knowing whether `PENDING` holds spots.

## 9. Assumption Register

A short register keeps team visibility on what is currently assumed true. Structure example:

| Field | Meaning |
| --- | --- |
| **Assumption ID** | Stable identifier for traceability |
| **Assumption statement** | Clear single-sentence statement without bundling unrelated claims |
| **Related source** | Doc/requirement snippet/API/observation raising the question |
| **Reason to verify** | Conflict, missing definition, stale source, or inference |
| **Risk if wrong** | Consequences to product, tests, and decisions |
| **Priority** | Critical/High/Medium/Low per team scale |
| **Verifier / owner** | Authorized decision-maker or evidence gatherer |
| **Verification method** | Review, question, contract, experiment, data, or user study |
| **Status** | Unverified, In progress, Verified, Rejected, Accepted temporarily, Obsolete |
| **Evidence / decision** | Links, versions, dates, and conclusions |
| **Affected tests** | Test IDs, oracles, data, environments |
| **Review date** | Milestone or event triggering re-check |

### 9.1. Example Register for the Appointment App

| ID | Assumption | Risk | Owner / verification method | Illustrative status |
| --- | --- | --- | --- | --- |
| A-01 | PENDING does not hold a spot | Double-booking / wrong capacity | Business owner confirms state model | Verified — per decision BK-DEC-04 |
| A-02 | Expires after 30 minutes UTC | Early/late expiration | Product owner + API owner confirm clock | In progress |
| A-03 | SMS accepted means delivered to handset | Customers miss notifications | Check vendor contract and delivery receipts | Unverified |
| A-04 | Staff only view appointments at their branch | Cross-branch data exposure | Auth owner approves permission matrix | Verified — policy v2 |
| A-05 | Every slot has fixed capacity of 2 cars | Overbooking or under-utilization | Business checks per service and technician | Rejected — capacity depends on service type |

This is illustrative data. In real projects, record actual links and decision content rather than fabricating IDs or versions.

### 9.2. Consistent Status Definitions

- **Unverified:** identified yet lacking trustworthy evidence.
- **In progress:** assigned owner is gathering evidence.
- **Verified:** authoritative source/observation/consensus confirms the claim within a specific scope.
- **Rejected:** evidence shows the assumed claim is false.
- **Accepted temporarily:** authorized owner accepts interim use with scope, risk, and review deadline.
- **Obsolete:** no longer applies due to requirement/scope changes; retain history for traceability.

**Verified does not mean true across all versions or environments.** Record applicability conditions. A decision verified for V2 does not automatically hold for V3 if policy changes.

## 10. Turning Verified Assumptions into Basis and Test Cases

Once answered, do not edit just one expected-result line. Synchronize all related basis items and tests:

1. Record the new decision or requirement in the official source.
2. Record confirmer, date, version, and applicability scope.
3. Update glossaries, state models, API contracts, or data models where relevant.
4. Link assumption ID to requirement/risk IDs.
5. Review test conditions, preconditions, data, expected results, and observation points.
6. Re-run impacted tests, retest defects if any, and run risk-based regression.
7. Update the assumption register and report remaining open assumptions.

### 10.1. Example Transition from Assumption to Test

**Before verification**

~~~text
Assumption A-01: PENDING holds one spot.
Source: Sentence "Customers can submit booking requests."
Status: UNVERIFIED.
Dependent tests: BK-01, BK-03.
Insufficient basis to conclude capacity after creating PENDING.
~~~

**After verification**

~~~text
Decision BK-DEC-04:
  PENDING does not hold a spot.
  Only transitioning to CONFIRMED consumes capacity.
  Check capacity atomically upon confirmation.
  Owner: Product owner / shop operations.
  Applies to: Booking policy V2.

Assumption A-01:
  Status: REJECTED (initial assumption was false).
  Test basis: Booking policy V2, decision BK-DEC-04.
  Test updates: BK-01, BK-03, and expiration/concurrency cases.
~~~

When an assumption is rejected, record **the old statement was wrong** and link the new decision. Never simply flip its status to Verified, as that erases the history of the initial misunderstanding.

## 11. Writing Effective Clarification Questions

Good questions prompt concrete decisions or evidence:

| Weak question | Better question |
| --- | --- |
| "Booking logic is unclear, please explain." | "Does `PENDING` hold a spot? If two requests submit when one spot remains, what rule picks the confirmed one?" |
| "Is the system fast?" | "What is the p95 latency threshold for the booking-creation API, under which load and environment, and max error rate?" |
| "Is cancellation supported?" | "Which roles can cancel in `PENDING`/`CONFIRMED`, how far before start time, and what is the post-cancel state?" |
| "What does SMS success mean?" | "How does the contract distinguish accepted, sent, delivered, and failed? Does the system receive delivery callbacks?" |
| "What is valid data?" | "What country codes, spaces, leading zeros, and formats does the phone field accept? How is it normalized before deduping?" |
| "Who can view data?" | "Which fields can customer, shop staff, branch manager, and support read/edit, and across which branches?" |

If the recipient cannot answer immediately, outline options with each option's impact, while avoiding steering them toward whatever is easiest to test. Record the final decision and accountable owner.

## 12. Avoiding Turning Assumptions into False Defects or Missed Bugs

| Situation | Risk of wrong conclusion | How to handle |
| --- | --- | --- |
| Expected result rests on unapproved assumption | Logging defect when product may be right | Pause verdict, verify oracle |
| Test takes current behavior as expected | Legitimizes existing defects | Find independent requirement source |
| Two documents conflict | Arbitrarily picking one and filing wrong bugs | Log clarification issue, identify owner and scope |
| Tests PASS on mocks | Thinking external dependency is verified | Note env type, add suitable contract/integration tests |
| Observed production data is unrepresentative | Generalizing from a small sample | Check distribution, sampling, and context |
| Requirements omit exceptions | Tests cover happy paths only | Ask about failures, states, auth, retries, and boundaries |
| Authorized owner grants temporary assumption | Team treats it as permanent rule | Record scope, deadline, risk owner, and review criteria |

When the basis is unclear, **INCONCLUSIVE** or **BLOCKED** is a valid verdict. It reports test-basis readiness, not tester failure. Surfacing it early helps the project make better-informed decisions.

## 13. Practice: Spotting Assumptions Before Writing Tests

### Exercise 1 — Find Assumptions in One Requirement Sentence

Requirement: "The system automatically notifies customers when an order completes."

List at least six questions to clarify before designing tests.

**Suggested Answers:**

1. Which status counts as "complete," and who/what triggers that transition?
2. Is the notification channel SMS, email, push, or multiple channels?
3. Does "notify" mean creating a request, vendor acceptance, or user delivery?
4. Are transient failures retried? Could duplicate notices go out?
5. Which data fields are permitted inside the notification body?
6. If contact details are invalid, does order status change?
7. Is there an SLA or maximum delivery time?
8. Can users opt out or configure notification preferences?

### Exercise 2 — Classifying Information

Label as **REQUIREMENT**, **ASSUMPTION**, **OBSERVATION**, **HYPOTHESIS**, or **DECISION**:

1. "API currently returns PENDING on booking creation." (Observed on staging build.)
2. "PENDING definitely holds a spot." (Unconfirmed by anyone.)
3. "Could be a race condition because two requests read capacity before writing." (Investigative theory.)
4. "Business owner approved PENDING does not hold spots in policy V2." (Recorded ruling.)
5. "Never confirm more than two bookings per slot." (Approved requirement.)

**Suggested Key:** (1) OBSERVATION; (2) ASSUMPTION; (3) HYPOTHESIS; (4) DECISION; (5) REQUIREMENT. A decision enters the test basis as an official source once properly governed.

### Exercise 3 — Evaluating Basis Sources

You receive three statements:

- Legacy requirements doc says only managers can cancel bookings.
- New API lets booking owners submit cancel requests.
- Ops staff say customers usually phone in to cancel.

Which source do you use as expected result? Whom do you ask and what evidence do you need?

**Suggested Key:** Do not pick any single source alone yet. Identify current policy and business owner, scope of the new API, operational workflow, and user goals. Observed API behavior can be tested as observation, yet never assumed to be the right requirement. Obtain an authoritative decision/requirement covering roles, states, and cancel conditions.

### Exercise 4 — Building an Assumption Register

For "Reports load quickly," write three assumptions, assess consequences if wrong, and state how to verify.

**Suggested Key:** "Quickly" could mean file generation time, download time, or UI render time; datasets could be 100 or 1 million rows; measured on internal LAN or user mobile devices. Clarify p95/time limits, volume, environment, concurrent users, and file types. Record criteria owner and measurement method.

### Exercise 5 — Deciding Whether to Continue Testing

A payment requirement says "when payment succeeds, the order completes," without defining:

- Success at the payment gateway or once callback is verified?
- Can callbacks arrive repeatedly?
- If the order was cancelled before callback arrived, how is it handled?

What can you keep testing, and what must be BLOCKED/INCONCLUSIVE?

**Suggested Key:** Continue testing schemas, authorization, input validation, and clear independent rules. Tests asserting final states, retries, duplicate callbacks, or late transactions require confirmed oracles; mark those inconclusive and escalate clarification given high financial risk.

## 14. Pre-Test-Design Basis Review Checklist

- [ ] Identified the **test basis** plus source/version/effective date for each key item.
- [ ] Distinguished test basis from test object, test condition, test case, and test oracle.
- [ ] Business terms have aligned definitions.
- [ ] Roles, permissions, data scopes, and exceptions are clear.
- [ ] Boundaries, units, timezones, rounding, and calculations have clear backing.
- [ ] States, events, ordering, retries, timeouts, cancellations, and recovery considered.
- [ ] Integration contracts and mock/sandbox/production differences recorded.
- [ ] Environments, platforms, loads, and measurement thresholds defined where needed.
- [ ] User needs and validation context rest on more than dev team opinion.
- [ ] Unverified assumptions have IDs, owners, risk levels, verification methods, and review dates.
- [ ] Conflicts across sources routed to authorized owners, never resolved by personal preference.
- [ ] Tests lacking clear oracles marked BLOCKED/INCONCLUSIVE or backed by recorded provisional rulings.
- [ ] Once verified, requirements, test cases, data, and reports updated in sync.

## 15. Key Takeaways

**The test basis decides what questions we ask and how we judge the answers.** If the basis hides unverified assumptions, tests can execute flawlessly yet yield wrong conclusions. Testers must spot vague wording, missing conditions, conflicting sources, and rules inferred from current behavior.

Turn assumptions into traceable items, verify them against authoritative sources or evidence, assess consequences if wrong, and only then promote them into oracles. When the basis falls short, state unknowns and conclusion boundaries openly. **A trustworthy test suite does more than run clean steps; it rests on accurate, confirmed understanding of what needs testing.**
