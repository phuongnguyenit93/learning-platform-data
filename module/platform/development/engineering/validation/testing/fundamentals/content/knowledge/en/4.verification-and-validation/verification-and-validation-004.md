# Evidence for Technical Conformance vs. Evidence for Usage Value

## 1. A Feature Can Be “True to Spec” Yet Still Hard to Use

Suppose a team just implemented an **online medical appointment booking** feature. Automated tests all pass: the system only accepts available slots, saves the right date and time, returns a confirmation code, and prevents double-booking. However, during an observation trial, many participants could not find the Confirm button; several left the page unsure whether their appointment was recorded.

The product has **evidence of technical conformance** but lacks sufficient **evidence of meeting usage needs**. Conversely, users might love the interface and book effortlessly in a trial session, yet the system still risks accepting two patients into the same slot under high load.

Within the **Verification and Validation** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson dives into how to select, generate, interpret, and combine both groups of evidence:

- **Verification:** to what extent is the product or artifact built **in conformance with defined requirements, designs, rules, and criteria**?
- **Validation:** to what extent does the product **fit real usage needs, goals, and contexts**?

Upon completing this lesson, you will be able to:

1. Write a **claim to prove** before selecting a check.
2. Distinguish evidence of technical compliance from evidence of user and business outcomes.
3. Design test cases with clear *oracles*, data, environments, actual results, and traceable evidence.
4. Build criteria for evaluating usage value via observation, user research, and suitable operational metrics.
5. Tell which evidence is **strong enough for a scoped conclusion**, and which is weak or missing.
6. Connect requirements, risks, technical testing, usage evaluation, and release decisions in a traceability matrix.

**Scope note:** The appointment booking scenario, all criteria, and all metrics in this lesson are **illustrative hypotheses**. They do not represent any specific hospital, clinic, or operational policy. In real testing, use rules confirmed by an authorized owner and test data containing no real health records.

## 2. Distinguishing the Nature of Verification and Validation

### 2.1. Two Related but Non-Overlapping Questions

| Perspective | Verification | Validation |
| --- | --- | --- |
| **Root question** | Are we building the product **right according to the defined baseline**? | Are we building **what fits usage needs and intended purpose**? |
| **Checked against** | Functional/non-functional requirements, specs, designs, API contracts, data rules, acceptance criteria | User jobs and goals, usage context, business needs, experience, real-world impact |
| **Common outputs** | Review findings, static analysis reports, Pass/Fail test cases, logs, responses, performance measures | Task trial outcomes, completion levels, behavioral observations, user feedback, pilot results, usage metrics |
| **Typical conclusion** | “Given tested data and build, the API satisfies the no-double-booking condition.” | “Within the defined trial context, participants understood booking status and completed the task per goal.” |
| **Limitations** | Specs may misreflect needs; some conditions remain untested | Participants or context may be unrepresentative; experience ratings do not prove all technical rules hold |

Both activities belong to quality assurance. They **do not map one-to-one** to “machine checks” versus “user checks.” Verification can use manual reviews or automated tests; validation can include user research, scripted trials, business validation, and data analytics, sometimes also employing automated tools.

### 2.2. Verification Does Not Mean Only Running Tests

**Verification** can be conducted across many artifacts even before the program runs:

- **Requirements review:** check whether rules are clear, consistent, testable, and non-contradictory.
- **Design review:** verify state models, anti-double-booking mechanisms, and retry handling.
- **Static code checks:** linting, type checking, static analysis, accessibility audits, security reviews.
- **Dynamic testing:** unit, integration, system, API contract testing, performance, security within authorized scope.
- **Deployment artifact checks:** schemas/migrations, mandatory configuration, version compatibility, and traceability.

For instance, a passing API test verifies **one executable behavior**; a design review provides evidence on **how concurrent updates are prevented**. Both evidence types have distinct strengths and complement each other.

### 2.3. Validation Does Not Mean Only UAT

**User Acceptance Testing (UAT)** can contribute to validation if it evaluates how well the product serves user/business goals. Yet a UAT session merely walking a checklist of “click button A, see text B” essentially checks **compliance with written criteria**; it does not necessarily prove users will understand, trust, or finish the job in real life.

Validation evidence can come from:

- Interviews and observation before building to check **needs**.
- Prototype testing to evaluate **comprehension and usability** of a solution.
- Task trials with suitable users and realistic scenarios.
- Limited pilots with clear monitoring to see outcomes in an operational context.
- Analyzing usage behavior, support feedback, business results, and post-release impact.

Validation can start **before writing code**, iterate throughout development, and continue post-release. You do not wait for production to evaluate usage value.

### 2.4. One Change May Require Both Evidence Groups

Suppose a team renames a “Save” button to “Book Appointment”:

- **Verification evidence:** button label matches design, keyboard activates it, action calls the right API, response is handled properly.
- **Validation evidence:** users recognize this as the final action to reserve the slot; they do not confuse selecting a time slot with confirming the booking.

Both are needed, yet they protect **two different claims**.

## 3. What Is Evidence and What Makes Evidence Strong?

### 3.1. From Claim to Evidence and Conclusion

A quality report should follow this structure:

**Claim to prove → Evaluation criteria → Collection method → Observed result → Limitations → Conclusion.**

Example:

| Component | Illustrative Content |
| --- | --- |
| **Claim** | “The system does not double-book two people into a single-capacity slot.” |
| **Criteria** | Under defined conditions, at most one confirmed booking is created for the same doctor and capacity-1 slot |
| **Collection method** | Send two near-concurrent requests, verify responses and final system state |
| **Hypothetical observation** | One request succeeds; one is rejected per rules; only one confirmed booking is stored |
| **Limitations** | Run on staging; network partitions or sustained high load not yet tested |
| **Appropriate conclusion** | “This concurrency check passed on the recorded build and config”; cannot yet conclude all situations are safe |

A UI screenshot saying “Booking successful” is evidence that **the UI displayed a banner**. If the claim to prove is **no duplicate records exist**, you must also query authoritative state via the appropriate API/database/logs.

### 3.2. Five Attributes for Assessing Evidence Quality

| Attribute | Check Question | Signs of Weak Evidence |
| --- | --- | --- |
| **Relevance** | Does the data actually prove the claim being evaluated? | Taking a UI screenshot to assert the DB has no duplicate rows |
| **Reliability** | Are the method, metrics, and tools accurate and stable enough? | Misconfigured load tool, unapproved test oracle |
| **Representativeness** | Do data, participants, and environment fit the conclusion's scope? | Using only internal staff to claim all customers navigate easily |
| **Traceability** | Can we tell which requirement, build, test, and data produced the result? | Writing “tested OK” with no date, environment, or conditions |
| **Currency / Reproducibility** | Is evidence still valid for the current version? Can others re-check it? | Reusing results from an old build before a major logic change |

Evidence quality **does not automatically grow** with more screenshots, more test cases, or more log lines. Less evidence that directly answers the right question, with clear sources and verifiable conditions, is usually far more valuable than huge piles of results unattached to risk.

### 3.3. Distinguishing “Observed”, “Inferred”, and “Unknown”

Example when testing a booking retry scenario:

- **Observed:** Two requests were sent; only one confirmed record existed at check time.
- **Bounded inference:** The current mechanism appears to prevent duplicates in this tested combination.
- **Unknown:** Whether the system handles thousands of concurrent requests, DB failover, or delayed queue processing properly.

Never write “guaranteed never to double-book” from a single test run. Always state scope, environment, and residual risks.

## 4. Building Evidence of Technical Conformance

### 4.1. Start with a Clear Evaluation Baseline

Consider the illustrative booking feature:

| ID | Technical/Business Requirement Agreed in Example | Observable Oracle |
| --- | --- | --- |
| **R1** | A capacity-1 slot allows only one **Confirmed** booking; competing requests must not take the spot | At most 1 valid confirmed record for the slot |
| **R2** | Resending the same request with the same **idempotency key** creates no extra booking | Final result has only one booking; response matches API contract |
| **R3** | With 100 concurrent virtual users in a 10-minute test on the reference performance environment, **p95** booking response time must be ≤ 2 seconds; error rate reported separately | Load report with config, latency distribution, and error rate |
| **R4** | Users only see a confirmed booking once the system persists it successfully; error/pending states follow approved rules | UI, API, and final data state match |
| **R5** | Critical form fields and actions have accessible names and keyboard operability per approved accessibility criteria | Keyboard, screen-reader checks, and specific criterion audit results |

Thresholds, virtual user counts, and durations in the table are **hypothetical exercise targets**. In real projects, bases must come from business goals, non-functional requirements, system capacity, and criteria agreed prior to testing.

If a requirement reads “system responds quickly”, the tester **lacks a quantitative oracle**. Ask: which response, at API or UI level, under what load, at which percentile, and when does measurement start/stop?

### 4.2. Selecting Test Levels and Types by What Needs Proving

| Technical Claim | Suitable Level / Method | Typical Evidence |
| --- | --- | --- |
| Slot eligibility checker handles boundaries properly | Unit/component + boundary values | Assertion results on data right before, at, and after boundaries |
| Seat reservation prevents concurrent double-booking | Integration + concurrency testing | Requests/responses, transaction logs, final data state |
| Resending a request creates no new booking | Integration/API + state transition | Same key, before/after states, record count |
| Flow from UI to database stays consistent | System/end-to-end | User actions, responses, UI, and persisted data |
| Meets specified load and latency | Performance | p95 report, load profile, resources, error rate, duration |
| Operable by keyboard and screen-reader labels | Accessibility testing, manual + tool checks | Focus order, accessible names, specific issues logged |
| Design uses proper states and conditions | Static review | Checklist, review minutes, confirmed changes |

**Passing unit tests** does not prove database transactions handle concurrency properly. **Passing system tests** under normal conditions does not replace load or network-fault testing. Choose levels based on **where risks can manifest**.

### 4.3. Sample Test Case for Technical Evidence

**TC-TECH-CONCURRENT-01 — No Double-Booking When Two Requests Compete for One Slot**

- **Requirement:** R1. **Risk:** two users both receive a single-capacity slot.
- **Environment:** staging/integration environment with target DB and API build; enable capacity-management config matching intended production.
- **Preconditions:** slot S for doctor D has exactly 1 spot left; zero Confirmed bookings; two independent authorized test accounts.
- **Data:** users A and B both choose D/S; each booking intent has its own ID, not sharing an idempotency key.
- **Step 1:** Verify initial state of S and count of Confirmed bookings.
- **Step 2:** Fire two booking requests nearly simultaneously using a test tool able to coordinate timing.
- **Step 3:** Wait for completion or defined timeout; capture both responses and request IDs.
- **Step 4:** Read final state from authoritative API/data store, including related async jobs.
- **Expected:** at most one Confirmed booking for D/S; the other caller gets a valid contract response (e.g., rejected as full); no duplicate state occurs; if neither succeeds, analyze against requirements.
- **Actual:** leave blank at design time.
- **Evidence:** build, environment, timestamp, request IDs, responses, anonymized final booking record.
- **Cleanup:** cancel/close test bookings via permitted mechanisms; verify baseline data returns to a clean state.

This test only provides evidence in the **created concurrency setup**. You must also run retry cases with the same idempotency key for R2; that is a different case from two independent users booking the same spot.

### 4.4. An Automated Test Example Keeping the Oracle Clear

The pytest snippet below illustrates testing the **idempotency** rule. API names, fixtures, and types are simulated; replace them with real project interfaces to execute.

~~~python
def test_retry_booking_with_same_key_creates_one_booking(api, slot_factory):
    slot = slot_factory(capacity=1)
    idempotency_key = "demo-booking-retry-001"

    first = api.book(
        slot_id=slot.id,
        user_id="test-user-a",
        idempotency_key=idempotency_key,
    )
    retry = api.book(
        slot_id=slot.id,
        user_id="test-user-a",
        idempotency_key=idempotency_key,
    )
    confirmed = api.list_confirmed_bookings(slot_id=slot.id)

    assert first.booking_id == retry.booking_id
    assert len(confirmed) == 1
    assert confirmed[0].id == first.booking_id
~~~

Depending on the **API contract**, the retry may return the same response or a status indicating the request was already processed; if the contract does not guarantee the same **booking_id** in the response, adjust the assertion. The primary evidence remains **no extra booking created and final data consistency**.

### 4.5. Meaningful Performance Measurement Is Conditional

Suppose a 10-minute run with 100 virtual users reports **p95 = 1.6 seconds**, yet 15% of requests failed due to timeouts. Do not broadly report “R3 Pass” based solely on p95 over successful requests. If the requirement demands successful responses at an acceptable error rate, clarify both **latency distribution** and **error rate**, along with evaluation criteria.

When documenting performance evidence, record:

- Applied load (concurrency, request rate, duration, ramp-up phase), user flow mix.
- Build version, environment, DB/cache configuration, and representative data size.
- Timing definition (send-to-response, inclusive or exclusive of client rendering).
- Request count, percentiles (p50/p95/p99 per target), error rate, timeout breakdown.
- Observed resource usage and bottlenecks.
- Inference limits: how staging differs from production.

A “fast speed” result from an undersized environment, tiny dataset, or missing dependencies may **not represent** live operations.

## 5. Building Evidence for Usage Value

### 5.1. Right Spec Does Not Guarantee Solving the Right Job

In booking, the user's goal is not “receive HTTP 201”, it is to:

- Find the right doctor, service, or time.
- Know availability and understand booking terms.
- Finish booking without having to call to confirm.
- Understand **confirmed / pending / failed** statuses.
- Know how to view, reschedule, or cancel within supported rules.

From an operations standpoint, value may relate to fewer support calls, fewer double-bookings, capacity management, and higher show-up rates. **Not every rising metric is good:** more clicks on “Confirm” might mean a confusing button, and more new bookings might accompany high cancellation or misbooking rates.

### 5.2. Turning Needs into Hypotheses and Observable Criteria

Illustrative usage hypothesis:

> First-time bookers can pick an available slot, complete booking, and recognize the final status without direct guidance.

A set of **hypothetical goals for study design** could include:

| ID | Value Claim to Evaluate | Illustrative Signal / Criterion | Collection Method |
| --- | --- | --- | --- |
| **V1** | Users complete booking independently | Unassisted task completion rate; hypothetical target ≥ 90% in agreed user group and context | Observed usability task test logging errors and help level |
| **V2** | Users understand when booking is confirmed | Afterward, user accurately describes status and next steps; pre-set target e.g. ≥ 90% | Non-leading interpretation questions; behavioral logging |
| **V3** | Users recover when a slot fills up | Finds another slot or navigates back without unexpected data loss | Error scenario trial, observe drop-off points |
| **V4** | Feature reduces confirmation calls to support | Confirmation call rate per eligible booking moves in desired direction, accounting for confounders | Pilot / operational data check with proper measurement design |
| **V5** | Users with diverse accessibility needs complete the task | Observe keyboard, assistive-tech users under real usage conditions; combine with technical accessibility criteria | Usability and accessibility evaluation |

The % targets above are **not universal standards**. Define target users, sample size, method, context, cost, and risk level before using them as release gates.

### 5.3. Measuring True “Task Completion” Instead of Counting Clicks

A task measurement needs clear boundaries:

- **Task:** “Book a Friday afternoon consultation with a doctor matching the described need.”
- **Start point:** participant opens the schedule search screen logged out or logged in, per study design.
- **Success endpoint:** valid appointment exists for the right person/slot, and participant understands the appointment is confirmed.
- **Failure endpoint:** quits task, books wrong slot, believes it is done when unconfirmed, or needs help exceeding criteria.
- **Accompanying metrics:** completion time, backtrack count, interaction errors, verbalizations, and post-task impressions.

If you only count “users clicked Book Appointment”, the team might report success while many misclicked or still did not know if the booking was saved.

### 5.4. Qualitative and Quantitative Evidence Complement Each Other

| Type | Examples | Answers Well | Common Limitations |
| --- | --- | --- | --- |
| **Qualitative** | User observation, interviews, behavioral notes, explanations | Why users get confused, where they stall, what they expect | Small sample, observer effect, hard to generalize frequency |
| **Quantitative** | Completion rate, task duration, rating scores, support ticket counts | How often/what proportion; trends and magnitude of change | Metrics can be misdefined; correlation does not prove causation |
| **Combined** | Measure drop-off rates then observe/interview at that step | Knows both magnitude and the mechanism causing friction | Higher effort in design, sampling, and synthesis |

**One user misunderstanding the UI** is a signal worth investigating, especially with severe consequences; yet it is not enough to conclude “most users will fail”. Conversely, a high completion rate does not erase rare, high-risk issues like booking the wrong date with serious repercussions.

## 6. Full Practice: One Feature, Two Evidence Streams

Suppose the booking feature has requirements R1–R5 and usage hypotheses V1–V5. We construct two parallel verification/validation tracks:

~~~mermaid
flowchart TD
    N["Need: reliable, understandable booking"] --> S["Define requirements and criteria"]
    S --> T["Verification: spec, design, code, system"]
    S --> U["Validation: usage scenarios and goals"]
    T --> TE["Technical evidence: tests, reviews, logs, metrics"]
    U --> UE["Usage evidence: tasks, observations, pilots"]
    TE --> D["Decision on fitness and residual risks"]
    UE --> D
    D --> F["Update requirements / design / test plan"]
    F --> S
~~~

### 6.1. Traceability Matrix from Needs to Evidence

| Need / Risk | Requirement / Hypothesis | Suitable Technical Evidence | Suitable Usage-Value Evidence |
| --- | --- | --- | --- |
| Prevent putting two people in one spot | R1, R2 | Concurrency, retry tests, data constraints, logs, and final state | Users understand full-slot cases and know how to choose alternatives |
| Finish booking quickly with low friction | R3, V1 | Execution latency at reference load and error rate | Task completion rate, total search-to-confirm time, friction observation |
| Understand post-action booking status | R4, V2 | Accurate API → UI mapping; never show confirmed before success | Participants accurately state whether booking is confirmed or pending |
| Able to continue when slot fills up | R1, V3 | Rejection status and data-preservation mechanism per spec | Full-slot scenario in usability test, task recovery rate |
| Accessible across interaction modes | R5, V5 | Keyboard focus, accessible names, selected WCAG criteria checks | Observe assistive-tech users finishing the job |

A row listing both evidence types does not mean every requirement must be measured both ways. **Pick evidence matching the claim** and risk weight. For internal rules lacking direct UI interaction, verification dominates; for novel experiences, validation warrants proper investment.

### 6.2. Illustrative Validation Scenario

**VAL-BOOK-01 — First-Time Users Book and Recognize Result**

- **Hypotheses:** V1, V2; newcomers can pick a suitable slot and know the outcome reliably without direct coaching.
- **Participants:** trial group recruited matching target user traits; record recruitment criteria, tech familiarity, and supported accessibility needs. Use no real patient records.
- **Context:** device and network close to target usage conditions; realistic mock accounts/schedules; no button-location hints.
- **Given task:** “You need a consultation Friday afternoon. Use the app to find and book a suitable slot. When done, tell us whether you have a confirmed appointment or are still waiting for confirmation.”
- **Observation points:** participant understands search screen, picks right slot, backtrack counts, input errors, duration, explanation of final state.
- **Pre-defined success criteria:** right doctor/slot per scenario, confirmed booking exists, participant recognizes status accurately, no help exceeding allowed rules.
- **Recorded data:** per-person outcomes, duration, friction points, short permitted quotes, device and context info; anonymized participant IDs.
- **Evaluation note:** facilitators must not accidentally hint at answers or vary assistance across sessions.

Illustrative result example: **10/12 participants** completed the task properly and recognized booking status, roughly **83.3%** in this sample. If the pre-set target was 90%, the session **missed the target observed threshold in this sample**; moreover, 12 people is a small sample and may not represent all users. Do not extrapolate “83.3% of real-world users will succeed”, nor make broad statistical claims without adequate study design.

Qualitative notes can outweigh a single score: e.g., both failing participants mistook **“Temporary Hold”** for **“Booked Successfully”**. The team should investigate status design, messaging wording, and recovery behavior, then re-evaluate after changes.

### 6.3. The Same Metric May Require Two Interpretations

For example, API monitoring shows **p95 = 1.4 seconds**, passing R3, yet participants still took **4 minutes** to finish the whole flow. The two metrics do not contradict each other:

- API p95 evaluates **one technical response segment**.
- Task time evaluates **the entire experience**, including finding the right doctor, reading info, choosing, confirming, waiting, and handling errors.

A system can be blazing fast technically yet guide users poorly; or have a crisp UI backed by an unstable backend. Optimizing one side does not guarantee the other.

## 7. Designing Trustworthy Validation Evidence

### 7.1. Choosing the Right People and Context

Questions before running a study:

1. Who **actually performs the job**? First-timers, frequent users, staff booking on someone's behalf, or assistive-tech users?
2. Which devices, networks, languages, and tech literacy levels do they have?
3. Does the task goal reflect a real need or merely “find the green button”?
4. Were participants briefed differently from real-world conditions?
5. Does the environment create pressures or constraints resembling reality?
6. Is participant recruitment skewed toward internal staff or system experts?

Software used in sensitive contexts may require **studies with suitable participants and dedicated safeguards**. Never put participants into live transactions or expose sensitive data without lawful basis.

### 7.2. Writing Success Criteria Before Observing

Deciding “what counts as success” only after seeing results introduces bias. Before a session, record:

- Study goals and research questions.
- Scenarios, start conditions, end conditions.
- Definitions of “independent completion”, “assisted”, and “failure”.
- Timing method and exception handling.
- Observation targets or comparison criteria, if any.
- Conditions requiring halting the trial for safety or privacy.

At the same time, **leave room for unexpected findings**. Validation is not merely checking quantitative boxes; surprise remarks and workarounds can reveal needs specs never mentioned.

### 7.3. Do Not Confuse Correlation with Causation

Suppose after release, confirmation calls to support drop. This is a **positive signal**, yet causes might include:

- The new feature clarified status.
- Customer volume or service mix shifted.
- Call center operating hours changed.
- Marketing campaigns or reminder workflows changed.

To assess **impact caused by the feature**, design appropriate comparisons, such as controlled experiments where feasible and permitted, or before/after analyses controlling for confounders. A single up/down chart does not prove the feature caused the shift.

### 7.4. Ways Metrics Mislead

| Metric Looking Good | Easy Misinterpretation | Follow-Up Verification Question |
| --- | --- | --- |
| Many users click “Confirm” | Feature is easy to use | How many bookings succeeded as intended? How many clicks were retries from missing feedback? |
| Completion rate rose | New design is better | Were users, devices, data, and task difficulty comparable? |
| Few bug complaints | Users are satisfied | Do they have an easy feedback channel? Did they abandon silently? |
| Task time dropped | Experience improved | Did misbookings or skipped critical info increase? |
| Many tests Pass | Product meets needs | Do tests actually tie to critical needs and risks? |

**Quality in use** is not merely “users like it.” Look at effectiveness in reaching goals, effort spent, peace of mind, error recovery, and business impact in context.

## 8. Connecting Evidence to Risks and Coverage

### 8.1. What Evidence Exists, What Is Missing?

A small **evidence register** prevents over-claiming:

| Claim ID | Existing Evidence (Illustrative) | Unproven Areas | Residual Risk |
| --- | --- | --- | --- |
| R1 no double-booking | 2-request concurrency test on staging Passed | Heavy load, network-fault retries, other DB versions untested | Concurrent update bugs may still lurk in rare conditions |
| R2 retry creates no duplicate | Unit/API tests Passed on current build | Retries via queue or post-failover untested | Could create duplicates in recovery paths |
| R3 meets latency | p95 report Passed at locked load | Error rate or environment may not mirror production | Experience degrades under different real traffic |
| V1 independent completion | Usability test 10/12 completed | Small sample, no assistive-tech group | Real users may hit unseen barriers |
| V2 status comprehension | Post-task interviews showed 2 misunderstood | Revised status display not yet re-evaluated | Users may think booking is done before record exists |

This table shows **evidence coverage**, not a “product quality percentage.” Testing two concurrent requests for R1 does not cover all schedules, environments, and related failure modes.

### 8.2. Picking Next Steps by Risk Level

When time is tight, prioritize by **impact if wrong × likelihood × evidence gap**, combined with detectability and recoverability. This is a **thinking framework**, not a mandatory exact multiplication.

Examples:

- R1/R2 carry **double-booking** consequences directly affecting service schedules → prioritize tough retry and concurrency checks.
- V2 risks users **thinking booking succeeded** and skipping vital steps → prioritize status improvements and re-testing message comprehension.
- R3 has good latency evidence under test conditions but lacks error-rate breakdown → add error analysis before signing off.
- Minor color misalignment in a secondary panel with low task impact can rank lower, unless tied to accessibility or mandatory requirements.

Risk prioritization **never justifies skipping compliance, security, or safety requirements** merely because probability is judged low.

## 9. When Verification and Validation Evidence Disagree

A four-quadrant matrix helps identify next work:

| | **Usage Value Has Passing Evidence** | **Usage Value Unmet or Lacks Evidence** |
| --- | --- | --- |
| **Technical Has Passing Evidence** | Stronger basis to consider release within evaluated scope; still review residual risks | Revisit needs, interaction design, business workflows; research and improve |
| **Technical Unmet or Lacks Evidence** | Fix defects/reliability and add verification; good experience cannot offset technical hazards | Re-clarify goals, design, testing, and release plan; high risk or insufficient understanding |

The word **“passing”** here applies only when criteria are clearly defined, evidence is suitable, and it suffices for the specific decision. “Lacking evidence” does not mean “definitely failing”, yet provides no basis to declare success.

### 9.1. Example: Technical Passes, Usage Unmet

- Unit/integration/system test suites for booking all Pass within executed scope.
- 10/12 trial users finished properly; two misunderstood final status.
- Trial users repeatedly navigated back to double-check whether their booking was real.

**Reasonable action:** retain technical evidence, investigate status/labels/flow causes, update design and acceptance criteria, retest with target users. Do not try to “fix” it by adding more unit tests if the core issue is user misunderstanding of wording.

### 9.2. Example: Usage Good, Technical Unmet

- 12/12 trial users understood and navigated the normal flow smoothly.
- Concurrency test firing two requests into the same slot yields **two Confirmed bookings**.

**Reasonable action:** log a severe defect, investigate transaction/lock/constraint causes, fix and retest; assess release impact. High satisfaction scores **do not eliminate double-booking risks**.

## 10. Standardizing Evidence Storage and Report Reading

### 10.1. Sample Verification Record

| Field | Illustrative Data |
| --- | --- |
| **Claim / Test ID** | R1 / TC-TECH-CONCURRENT-01 |
| **Build** | booking-demo, locked build for this run |
| **Environment** | staging-test, DB per test configuration |
| **Preconditions** | Slot S has 1 spot left; 2 test accounts |
| **Input / actions** | Two near-concurrent independent requests |
| **Expected** | At most 1 Confirmed booking |
| **Actual** | *Simulated example:* 1 Confirmed booking; second request rejected per rules |
| **Result** | Pass in illustrative run |
| **Evidence** | Timestamps, request IDs, responses, final state query |
| **Limitations** | High load/failover and other environments not yet run |

**Actual in the table is a simulated example**, not a real system test result. In projects, never pre-fill a Pass status before an actual run and corresponding evidence exist.

### 10.2. Sample Validation Record

| Field | Illustrative Data |
| --- | --- |
| **Claim / Study ID** | V1, V2 / VAL-BOOK-01 |
| **Participant criteria** | First-time bookers, concrete recruitment criteria documented |
| **Context** | Device, network, scenario, and facilitation recorded |
| **Task** | Find a Friday afternoon slot and recognize final result |
| **Success definition** | Book right slot, know status, no unpermitted help |
| **Observed** | *Simulated example:* 10/12 completed accurately |
| **Qualitative finding** | Two mistook the “Processing” screen for “Confirmed” |
| **Decision / next step** | Clarify status message; retest after improvement |
| **Limitations** | Small sample, trial context does not yet reflect all user groups |

In validation reports, record both **quantitative results and notable qualitative events**. Never cherry-pick praise or ignore struggling users.

### 10.3. Evidence Must Be Safe and Traceable

- Assign clear **requirement, test, study, build, and run** IDs.
- Store timestamps with time zone or UTC, especially when testing appointments.
- Keep minimal data needed for reproduction; **never put health records, phone numbers, tokens, passwords, or real secrets** into shared logs.
- Apply anonymization/de-identification to research outputs, with proper consent for audio/video recording.
- Log **oracle** changes: if requirements change, old results must stay tagged to the corresponding requirement version.
- Enforce role-based access to evidence, plus retention/disposal controls per organizational policy.

Good traceability helps reviewers understand **what was checked, when, how, and why the conclusion can be trusted**.

## 11. Workflow Combining Both Evidence Streams in Projects

### 11.1. At Start: Define Purpose and Criteria

1. **Discover needs:** who uses it, what job do they want done, and what hurts today?
2. **Establish outcomes:** e.g., reduce confirmation phone calls, help users recognize confirmed bookings.
3. **Convert to verifiable requirements:** states, persistence, error handling, permissions, load, and response times.
4. **Define validation criteria:** tasks, target users, observation conditions, success thresholds/criteria, and data interpretation.
5. **Log risks and limits:** what matters most if wrong, and what evidence is currently missing?

### 11.2. During Development: Check Early and Often

1. Review requirements and designs to cut errors before coding.
2. Run unit/integration tests for critical technical rules.
3. Test prototypes or early builds with relevant users to catch experience assumptions.
4. Link technical defects to requirements/risks; link usability issues to tasks and observations.
5. After changes, update both test oracles and observation scripts as needed.

### 11.3. Before and After Release: Make Grounded Decisions

1. Evaluate test suites on the **target build**, identifying Fail/Blocked/Not Run.
2. Synthesize validation results: which participants, contexts, criteria, and findings.
3. Review remaining gaps and risks; prioritize high-impact consequences.
4. Present acceptance, deferral, or scope-limiting decisions to authorized owners.
5. Post-release, monitor outcomes and operational incidents to re-check assumptions; never view release as the end of validation.

No fixed pass rate or satisfaction score guarantees a product is “good enough” across all contexts. **Decisions belong to authorized owners**, based on product-specific risks and evidence.

## 12. Common Misconceptions

| Misconception | Why Incorrect | Better Approach |
| --- | --- | --- |
| “Verification is automated tests; validation is manual tests.” | They are distinguished by evaluation purpose, not tool | Write claims and criteria first, then choose methods |
| “100% test pass = users will love the product.” | Tests may match specs while specs fail to solve needs | Run tasks and measure outcomes in target context |
| “Users like it so the code is right.” | Users cannot see DB states, concurrency, or rare bugs | Maintain risk-based technical verification |
| “Signed UAT is all the validation evidence needed.” | UAT may just check lists with unrepresentative samples/contexts | Define real tasks, user groups, and usage goals |
| “Just ask users if they are satisfied.” | Answers can diverge from real behavior and depend on context | Combine task observation with questions and metrics |
| “Fast API p95 means the whole journey is fast.” | APIs are only one part of total job completion time | Measure end-to-end flows and observe interactions |
| “Post-release metric growth proves the feature caused it.” | Confounders and user-mix shifts may explain it | Design comparisons, document assumptions and confidence |
| “Seeing no bugs means evidence is strong.” | Wrong data, state, environment, or oracle may be at fault | Check scope, triggers, and risk coverage |
| “Validation only happens after a product exists.” | Needs, prototypes, and hypotheses can be tested early | Start in discovery and continue post-release |

## 13. Practice Lab: Building Two Evidence Sets for One Goal

### 13.1. Prompt

A team builds an **online appointment rescheduling** feature. Users report sometimes not knowing whether rescheduling succeeded. The system can also receive two near-concurrent reschedule requests.

**Exercise specifications assumed approved:**

- **S1:** Only available slots may be selected for rescheduling.
- **S2:** An appointment has only **one valid final state** after rescheduling completes; retries with the same intent do not create two final appointments.
- **S3:** When rescheduling succeeds, the UI shows the new date/time and confirmed status; when it fails, the UI must not display a success message.
- **S4:** Users can navigate back to view the rescheduled appointment from the list screen.

**Need:** users want to reschedule without calling support to check status.

Complete the following:

1. Write **two verification claims** for S2, S3 and state their oracles.
2. Design **one technical test case** including preconditions, data, actions, expected results, observation points, and cleanup.
3. Write **two validation claims** on self-service rescheduling and post-action status comprehension.
4. Design **one user trial scenario** without hinting button locations, including success and failure criteria.
5. Pick two metrics: one **technical** and one **usage value**; explain why neither replaces the other.
6. Suppose technical tests Pass yet **3/8 trial users** misread final status. Write a scoped conclusion and next actions.
7. Name **two uncovered risks**, such as weak network, assistive-tech support, concurrency, or locked appointments.
8. List who must participate in pre-release risk acceptance decisions.

### 13.2. Reference Answers for Self-Check

| Step | Example Acceptable Result |
| --- | --- |
| **Verification claim 1** | When two reschedule requests for the same appointment arrive nearly simultaneously, final state follows approved conflict rules; no two valid final appointments arise |
| **Verification claim 2** | If backend rejects rescheduling, UI shows no success banner and continues reflecting the valid active appointment |
| **Technical test** | Seed appointment A; fire two reschedule requests to different slots; inspect responses, final record, and logs against concurrency rules |
| **Validation claim 1** | Target users can independently pick a new slot and complete rescheduling without assistance |
| **Validation claim 2** | Afterward, users accurately state which date and time are confirmed |
| **Usability task** | “You are busy on your current appointment date; move it to Friday afternoon and tell us your current appointment time.” |
| **Two metrics** | Technical: count of valid final appointments. Value: rate of participants accurately identifying new status/date/time |
| **Conclusion with 3/8 misreading** | In a small sample, signs of a status-communication issue appear; do not generalize 37.5% to all users; find cause and retest after improvements |

**Self-check question:** If you only have a UI screenshot after clicking the button, have you proven the system did not write two appointments to the DB? **No.** If you only have DB logs proving one valid record, have you proven the user knows what time to show up? **No.**

### 13.3. Short Project-Ready Template

~~~text
User / Business Goal:
Technical Claim to Prove:
Requirement / Version Basis:
Checks, Data, State, Environment:
Expected / Actual / Evidence:
Limits of Technical Evidence:

Usage Value Claim to Prove:
Target Users, Context, Task:
Success Definition and Measurement:
Observations / Results / Qualitative Findings:
Sample, Bias, and Context Limits:

Residual Risks:
Next Actions and Owners:
Decision / Authorized Owner:
~~~

## 14. Most Important Things to Remember

**Verification asks whether the product conforms to what was specified. Validation asks whether what was built helps users and the business achieve goals in the usage context.** Both goals are tightly linked, yet neither can substitute for the other's evidence.

Practice can start with the question **“What am I trying to prove?”**, then step through:

**Define claim → pick criteria and oracle → pick suitable method and people/environment → gather observed results → assess evidence quality → state limits clearly → decide by risk.**

A good test report does not just contain the word **Pass**. It states **Pass for which claim, under which conditions, with what evidence**, while also showing whether the product **delivers expected usage value** and what remains to be verified.
