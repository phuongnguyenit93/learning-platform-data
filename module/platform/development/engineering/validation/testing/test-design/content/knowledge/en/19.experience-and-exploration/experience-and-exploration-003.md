# Heuristics for Asking Questions and Finding Overlooked Scenarios

When designing tests, requirements and specifications usually describe the main flow, valid conditions, and some known error cases. However, many issues only appear when users act unexpectedly, data takes an unusual shape, a dependent service responds slowly, or state changes mid-process. If a team only translates each sentence in the requirements into a test case, it can miss these scenarios.

A testing heuristic is an experiential rule or suggestive perspective that helps testers ask questions, explore risks, and choose directions for investigation. A heuristic is not a specification, does not guarantee finding every defect, and does not replace requirements analysis. Its value lies in helping testers view the system from multiple angles, recognize untested assumptions, and turn questions into executable test cases.

This lesson presents how to use heuristics to uncover overlooked scenarios, and combine them with equivalence partitioning, boundary values, decision tables, state transitions, and risk-based testing. The goal is to generate concrete, well-founded questions that are traceable to the behavior being verified.

## 1. What is a testing heuristic?

A heuristic is a useful way of thinking within a given context. In testing, a heuristic can be:

- A list of perspectives for examining a product.
- A question that helps uncover untested assumptions.
- A common defect pattern in similar types of systems.
- A way to explore flows or data outside the main path.
- A prioritization rule when testing time is limited.

For example, when testing a course registration feature, instead of only asking "Does registration succeed?", a tester can ask:

- What happens if the learner clicks the register button twice?
- What if the last seat is selected by two people nearly simultaneously?
- If payment succeeds but the response to the browser is lost, which state is displayed?
- What if the learner is locked out after selecting a class but before confirming?
- What if the class schedule changes while the form is open?
- What if the user navigates back to the previous page and resubmits the request?

These questions expand exploration scope from the normal flow to repeated actions, resource contention, network errors, state changes, and stale data.

### 1.1. A heuristic is not a mandatory rule

Heuristics suggest what to examine; product requirements and contracts determine correct behavior. For example, "try clicking the button twice" is a suggestion. The expected result might be creating only one registration, creating two registrations if the product allows it, or blocking the second submission while the request is processing. You cannot choose expectations solely from a heuristic.

When a question uncovers unspecified behavior, record it as an item to clarify with the requirement owner. Do not turn a personal assumption into an expected result.

### 1.2. Heuristic, test oracle, and test case

These three concepts play different roles:

| Concept | Role | Example |
|---|---|---|
| Heuristic | Suggests a direction for asking questions or exploring | Try resending an operation when a network response is lost |
| Test oracle | Basis for deciding whether a result is right or wrong | The contract specifies one request ID may create only one registration |
| Test case | Describes data, conditions, actions, and results to verify | Send the registration request twice with the same idempotency key and verify only one registration exists |

A good heuristic helps find questions; an oracle provides expectations; a test case turns them into reproducible activity.

## 2. Starting from context and testing objectives

Before choosing heuristics, understand the feature under test and what could cause major impact. The same question may be critical in a payment system yet low risk on a list-filtering screen.

Identify:

- Which users and roles use the feature?
- What is the business goal of the feature?
- Which data is created, read, updated, or deleted?
- Which APIs, databases, queues, or external services does the system depend on?
- Which states can change while an operation is underway?
- Which actions have effects that are hard to undo?
- What is already specified and what remains unclear?
- Which defects could cause severe damage or affect many people?

Then, write an exploration objective with a sufficiently clear scope. For example: "Explore course registration consistency when multiple people select the last seat concurrently and the payment response is interrupted."

### 2.1. Using open-ended questions to find assumptions

Some useful question templates:

- What happens if data is missing, empty, duplicated, or malformed?
- What happens if the user performs this action multiple times?
- What happens if operations arrive out of order?
- What happens if state changes immediately before or after the operation?
- What happens if a dependent service is slow, fails, or returns inconsistent results?
- What happens if two people modify the same resource concurrently?
- What happens if the user lacks permission or has permission just revoked?
- What happens if the session expires mid-flow?
- What happens if stale data is resubmitted?
- What happens if the workflow is paused and resumed from another device?

Questions must be specific enough to create data and observe results. "Test network errors" is too broad; "disconnect after the server has recorded the registration but before the browser receives the response" pinpoints what to investigate.

## 3. SFDIPOT heuristic: viewing the system from multiple perspectives

SFDIPOT is a set of perspectives commonly used to broaden exploration scope. The acronym stands for Structure, Function, Data, Interfaces, Platform, Operations, and Time.

| Perspective | Core question | Scenarios to explore |
|---|---|---|
| Structure | What components and relationships compose the system? | Missing components, wrong relationships, unusually nested data |
| Function | What actions does the system perform? | Functions called incorrectly, missing steps, duplicate effects |
| Data | What shapes, values, and lifecycles does data have? | Empty, null, duplicate, boundary, stale data |
| Interfaces | How do components exchange data? | Schema mismatch, timeouts, event ordering, mapping errors |
| Platform | What differences exist in the runtime environment? | Browsers, devices, operating systems, configurations |
| Operations | How are deployment, monitoring, backup, and recovery handled? | Restarts, resource exhaustion, misconfiguration, recovery |
| Time | How do timing and duration affect behavior? | Expiration, timezones, midnight transitions, race conditions |

There is no need to create a test for every cell in the table. Use these perspectives to find questions relevant to the feature and risks under test.

### 3.1. Structure

Exploratory questions:

- Which component is responsible for validating data?
- Are there deeply nested data branches or empty arrays?
- Are there parent-child relationships or references that could be missing?
- If one child element is invalid, how is the entire request handled?
- Is any component bypassed in a deployment configuration?

Example: An order contains multiple line items and each line has a list of options. Test a line with no options, an option violating schema, and a line referencing a deleted product.

### 3.2. Function

Exploratory questions:

- How many times can each action be performed?
- Can the action be canceled or reversed?
- Are there functions that only work when a preceding step has completed?
- If an operation fails partway through, which data has changed?
- Can a function be invoked through multiple channels?

Example: Do course registrations via the UI and API enforce the same checks for seat count, learner eligibility, and payment status?

### 3.3. Data

Exploratory questions:

- Are empty, missing, null, and whitespace strings treated differently?
- What are the minimum or maximum value limits?
- How are Unicode, Vietnamese diacritics, or emojis handled?
- Are there duplicates, different ordering, or unnormalized cases?
- Does legacy data remain valid after rules change?

Example: When a learner name with Vietnamese diacritics is entered, saved, searched, and exported to a report, is it preserved intact?

### 3.4. Interfaces

Exploratory questions:

- Can a request be sent twice?
- What if a dependent service returns a timeout yet still succeeds in the background?
- Can responses arrive out of order?
- Are the schema versions of two services compatible?
- How does the system handle unknown or new fields?

Example: The payment service sends a success callback twice. Does the system record the transaction twice or transition the order state repeatedly?

### 3.5. Platform

Exploratory questions:

- Does behavior differ across devices or browsers?
- Do language, timezone, or number format settings have an impact?
- Do low memory, CPU, or bandwidth alter results?
- Do runtime or library versions differ across environments?
- Does the feature work when browser or device permissions are restricted?

Example: A payment form is opened on a mobile device, the user switches apps, and then returns. Are the form state and payment session still consistent?

### 3.6. Operations

Exploratory questions:

- What happens when a service restarts mid-process?
- Is missing or invalid configuration detected early?
- Can the system continue after losing a database connection?
- Do logs contain enough trace information without leaking sensitive data?
- Do backup and restore preserve business states?

Example: A registration is written to the database, but the email-sending event has not been processed yet. After the worker restarts, is the event processed exactly once as required?

### 3.7. Time

Exploratory questions:

- What happens immediately before, exactly at, and immediately after an expiration time?
- Do timezones or daylight saving time have an impact?
- How are operations spanning midnight or holidays handled?
- Does a timeout occur before or after data is committed?
- Can two nearly simultaneous events produce different outcomes?

Example: The registration deadline ends at 23:59 in the course timezone. A user submits a request right at the boundary; determine whether the system uses server time or business timezone and how exact boundary timestamps are handled.

## 4. Using tours to explore features

A tour is a purposeful approach: the tester walks through the product from a specific perspective and asks questions at each point. Tours help avoid merely operating along familiar paths.

The tours below are practical suggestions; they can be renamed or combined depending on the product.

### 4.1. Feature tour

Walk through each major feature and inspect:

- Inputs, outputs, and states.
- Access permissions.
- Success and error messages.
- Side effects on other data.
- How to cancel or go back.

Example for course registration: search for a course, view details, select a class, confirm registration, pay, view schedule, and cancel registration.

### 4.2. Scenario tour

Follow a user goal from start to finish, including unexpected changes.

Example: A learner registers for a course, loses connection, reopens on mobile, completes payment, and checks the class schedule. Each step prompts questions about state continuity.

### 4.3. Data tour

Walk through data types and value classes:

- Normal values.
- Empty or missing values.
- Minimum and maximum values.
- Long strings, special characters, and Unicode.
- Duplicate or inconsistent data.
- Stale or deleted data.
- Data with referential relationships.

The data tour is especially useful when a UI has many fields or an API accepts complex payloads.

### 4.4. State tour

Examine the feature in different states:

- Before starting.
- In progress.
- Succeeded.
- Failed.
- Pending.
- Expired.
- Canceled.
- Recovering.

Ask whether each action is permitted in that state, and which state will appear after the action.

### 4.5. Interruption tour

Deliberately stop the process at different points:

- Before sending the request.
- After sending but before the response.
- After server commit but before the client receives the result.
- While a dependent service is processing.
- After state changes but before the UI updates.
- While the user switches devices or the session expires.

This tour commonly uncovers duplicate transaction bugs, inconsistent states, and weak recovery.

### 4.6. Claims tour

List what the product claims, for example:

- "A registration is recorded only once."
- "Data is saved automatically."
- "Only administrators can change tuition fees."
- "You can continue on another device."

For each claim, ask: what conditions make the claim true, what could make it false, and what evidence verifies it? This tour connects product messaging with test oracles and requirements.

## 5. CRUD heuristic and data lifecycle

CRUD stands for Create, Read, Update, and Delete. It is a simple yet effective perspective for testing data operations and interactions between them.

| Operation | Basic question | Extended question |
|---|---|---|
| Create | Can valid data be created? | Does resending create duplicate records? What about missing fields? |
| Read | Is the right data read? | Is permission filtering accurate? Does deleted data still appear? |
| Update | Are the right fields updated? | What if two people edit concurrently? Partial updates? |
| Delete | Can data be deleted per rules? | Soft delete or hard delete? How are child relationships handled? |

Do not test the four operations only in isolation. Many defects appear in operation sequences:

- Create → read → update → read again.
- Create → delete → read.
- Create → update twice → check history.
- Create → user A updates → user B updates stale data.
- Delete a parent record while child records still exist.

### 5.1. Checking consistency after operations

After each operation, ask:

- Does returned data match stored data?
- Did only permitted fields change?
- Are related tables or services updated synchronously?
- Do history and audit trails reflect changes accurately?
- Does a repeated request cause additional effects?
- Do other users see a consistent state?

For example: After canceling a registration, does the registration status transition properly; is the seat released per rules; are refund transactions or notifications processed; does history record the actor and timestamp?

## 6. User, role, and permission heuristics

The same feature may behave differently depending on user, role, or data scope. Check permissions in both the UI and server-side.

Suggested questions:

- Can an unauthenticated user access it?
- Can a lower-privileged user call the API directly?
- What if permissions are revoked while a session is open?
- Can a user view or edit another person's data?
- How is a user belonging to two roles simultaneously handled?
- When a user switches organizations or groups, how does data scope change?
- Can a locked account with a valid token continue operating?

Example exploration matrix:

| Role | View course | Register | Edit tuition |
|---|---|---|---|
| Guest | Per public policy | No or login required | No |
| Learner | View permitted courses | Yes if eligible | No |
| Instructor | View assigned classes | Per policy | No |
| Administrator | Per admin scope | Per granted permission | Yes |

Permissions in the table are examples only. Expectations must come from the official authorization matrix. Heuristics help identify tests like direct URL access, altering IDs in requests, using old tokens, or changing roles mid-session.

## 7. Timing, ordering, and repetition heuristics

Timing and ordering are often overlooked when tests only run once in standard order.

Questions to ask:

- What if the same request is sent twice?
- What if the second operation arrives before the first operation's response?
- What if a timeout occurs yet the server still completes?
- What if a callback arrives after the user already canceled?
- What if data changes between viewing and saving?
- What if the session expires right as the user confirms?
- What if a background job reruns after a worker restarts?

### 7.1. Testing idempotency

An operation designed to be idempotent produces no unintended extra effects when repeated with the same identifier or conditions. Not every operation needs to be idempotent; rely on the contract.

For example, a registration creation request has an idempotency key. Sending the same request twice should return consistent results and create only one registration if that is the specified rule. Tests should verify record count, state, and the retry response.

### 7.2. Testing event ordering

Example of two potentially competing events:

- PaymentConfirmed: payment succeeded.
- OrderExpired: order expired.

Orders to consider:

1. PaymentConfirmed arrives before OrderExpired.
2. OrderExpired arrives before PaymentConfirmed.
3. Both events arrive nearly simultaneously.
4. One event is resent.
5. An event arrives after a final state is already recorded.

Expected results must be based on precedence rules and system consistency. If specifications do not state how competition is resolved, record a clarification question instead of inventing an ordering.

## 8. Error, recovery, and observability heuristics

A feature must not only work when every dependency is healthy. Explore how the system reacts when a component fails and how users or operators detect and recover.

Suggested questions:

- If a dependent API returns 500, what does the feature display?
- What if a service returns a timeout yet the actual result was already recorded?
- If the database loses connection between two steps, which data is committed?
- If the queue is stopped, are events retained?
- If retries keep failing, are there limits and clear messages?
- If a step fails after the previous step succeeded, is there a rollback or compensating action?
- Can operators locate errors using a correlation ID?
- Do logs avoid recording tokens, passwords, or sensitive data?

### 8.1. Distinguishing recoverable errors and terminal errors

Some errors are transient, such as brief disconnects. Others require users to fix data or request support. Determine whether the system retries, allows continuing, cancels, or transitions to an error state.

Example: Payment times out. The system should not assume the transaction failed if the payment gateway may have charged the user. Check status-querying mechanisms, duplicate-recording prevention, and clear user guidance.

### 8.2. Observing both outcomes and traces

Evidence can include:

- API responses or UI messages.
- Record state in the authoritative data source.
- State transition history.
- Emitted or received events.
- Logs with correlation IDs.
- Counts of created transactions or records.
- Background job outcomes and processing timestamps.

Use logs as evidence only when logs are reliable and not the sole source of business state.

## 9. Turning heuristic questions into test cases

An exploratory question only becomes a test case when conditions, data, actions, and expected results are defined.

A template can be used:

1. **Question:** What scenario needs investigation?
2. **Assumption:** What is being assumed but not yet verified?
3. **Basis:** Which requirement, rule, or owner determines correct behavior?
4. **Preconditions:** What are the initial state and data?
5. **Variable to change:** Which data or event alone changes?
6. **Actions:** In what sequence are they performed?
7. **Observations:** Which responses, states, and effects are checked?
8. **Expected result:** What must hold or must be rejected?
9. **Evidence:** Which data, logs, or outputs are saved?
10. **Traceability:** Which requirement, risk, or exploratory question does it link to?

### 9.1. Example: two people registering for the last seat

**Heuristic question:** What happens if two learners register concurrently when a class has only one seat left?

- **Objective:** Check consistency of seat count and registrations under concurrent contention.
- **Basis to confirm:** Each class must not exceed capacity; one learner has no duplicate registrations.
- **Preconditions:** Class has exactly one seat left; two eligible learners not yet registered.
- **Data:** Two separate accounts selecting the same class.
- **Execution steps:** Send two registration requests nearly simultaneously; record responses and stored states.
- **Expected result:** Per rule, the last seat is granted to only one learner; registration count does not exceed capacity; the other learner receives an out-of-seats result or corresponding message.
- **Assertions:** Only one registration is confirmed; remaining seats equal 0; no duplicate registration or invalid confirmed status.
- **Evidence:** Both request IDs, responses, registration records, and post-processing seat count.
- **Risk:** Exceeding capacity, inconsistent registration data, and entitlement disputes.

If the product has a temporary seat-hold mechanism, add hold duration, behavior when payment fails, and how the seat is released. These expectations must be confirmed in business rules.

### 9.2. Example: payment response lost

**Heuristic question:** What happens if payment succeeds at the payment gateway, yet the client receives no response?

- **Objective:** Verify recovery capability and avoid recording payment twice.
- **Preconditions:** Order in Pending Payment state; test payment gateway can record a successful transaction.
- **Actions:** Have the payment gateway process successfully, block the response to the client, then reload the page or resubmit the action via the supported flow.
- **Expected result:** System queries or syncs transaction status; order does not create an extra payment; user sees the accurate status.
- **Assertions:** One valid transaction is linked to the order; order and payment states are consistent; repeated requests cause no duplicate charges or records.
- **Evidence:** Transaction ID, idempotency key, state history, and post-recovery response.

## 10. Combining heuristics with test design techniques

Heuristics expand questions; test design techniques help systematically select data and structure cases.

| Technique | How to combine with heuristics | Example |
|---|---|---|
| Equivalence partitioning | Group data with the same expected behavior | Active, locked, unverified accounts |
| Boundary value analysis | Turn threshold questions into near-boundary data | 1 seat left, 0 seats left, concurrent registrants |
| Decision tables | List conditions and actions when multiple conditions combine | Account, seat count, payment, and deadline |
| State transitions | Explore in-order, out-of-order, and duplicate events | Pending Payment → Paid → Canceled |
| Pairwise / t-way | Select interactions among multiple parameters | Browser, role, payment method |
| Risk-based testing | Prioritize high-impact questions | Duplicate payment, exceeding capacity, data exposure |

### 10.1. From question to equivalence classes

The question "What happens when an account cannot register?" can be decomposed into different classes:

- Account is locked.
- Account is unverified.
- Account is already registered for that class.
- Account lacks prerequisites.
- Account is not in a permitted group.

Do not merge these classes if behavior or messages differ. Each class needs a representative and expected result per rules.

### 10.2. From question to boundary values

The question "What happens when a class is nearly full?" suggests checking:

- 2 seats left.
- 1 seat left.
- 0 seats left.
- Registrants equal to capacity.
- Concurrent requests when one seat remains.

Boundary values check single-variable limits; concurrency cases check interactions between state and timing. These are two distinct objectives.

### 10.3. From question to decision table

Suppose registration is confirmed only when the account is valid, seats are available, and payment is completed:

| Valid account | Seats available | Paid | Expected action |
|---|---|---|---|
| Yes | Yes | Yes | Confirm registration |
| No | Yes | Yes | Reject per account rule |
| Yes | No | Yes | Reject or waitlist per policy |
| Yes | Yes | No | Keep in pending payment state |
| No | No | No | Apply defined priority rule |

This table is a condensed example. When there are many conditions or priority orders, expand the table and confirm feasible combinations. Heuristics help find questions; decision tables ensure combined rules are considered.

### 10.4. From question to state transitions

A question about canceling after payment can become a sequence:

- Pending Payment → Paid.
- Paid → Cancellation Requested.
- Cancellation Requested → Canceled or Pending Refund.
- Pending Refund → Refunded.

Also ask: what if canceled twice, what if refund fails, what if a payment callback arrives late? State models help represent paths and identify valid transitions.

## 11. Prioritizing questions by risk

A timeboxed exploration session cannot answer every question. Select questions by defect likelihood and impact severity.

Evaluate:

- **Impact:** to what degree does a defect affect money, data, permissions, safety, or reputation?
- **Likelihood:** how often do the defect-triggering conditions occur?
- **Exposure:** how many users or processes could encounter it?
- **Detectability:** is the defect easily detected before causing consequences?
- **Recency and complexity:** how new or complex are the feature, integration, or major changes?
- **History:** has this area had similar defects before?

Example prioritization table:

| Exploratory question | Impact | Likelihood | Suggested priority |
|---|---|---|---|
| Two people taking the last seat | High | Medium | High |
| Payment succeeds but response lost | High | Medium | High |
| Display name contains emoji | Low to medium | Medium | Medium |
| Minor icon color difference on old browser | Low | Low | Low |

Priority levels are suggestions and must be adjusted to the product and real data. Do not skip accessibility, security, or compliance requirements solely due to a low probability estimate.

### 11.1. Using a risk matrix to decide depth

- High risk: check success, failure, recovery, repeated actions, and interactions.
- Medium risk: check primary equivalence classes, boundary values, and common branches.
- Low risk: choose an appropriate representative and note exploration limits.

When a heuristic generates many questions, the team can group questions sharing the same root cause and select tests capable of distinguishing multiple hypotheses. However, do not merge questions if they require different data, oracles, or initial states.

## 12. Conducting targeted exploratory testing

Exploratory testing combines learning, test design, and execution in one activity. Testers do not merely run a pre-written script; they observe responses, form hypotheses, adjust exploration direction, and record findings.

An exploratory testing session should have a clear charter (exploration mission):

- **Objective:** area or risk to explore.
- **Scope:** features, roles, environment, and data types.
- **Heuristics:** perspectives or questions to use.
- **Duration:** expected timebox.
- **Oracle:** source determining correct results.
- **Evidence:** data, screenshots, logs, or transaction IDs to save.
- **Stop conditions:** time expired, objective met, unreliable environment, or defect discovered needing investigation.

Example charter:

**Charter EX-REG-01 — Explore registration when class is nearly full**

- **Objective:** Find defects in capacity enforcement and duplicate registrations.
- **Scope:** Class registration API and confirmation page.
- **Roles:** Two valid learners.
- **Heuristics:** Data, Interfaces, Time, Interruption, and CRUD.
- **Questions:** Two concurrent requests; resend request; lost response; cancel after hold.
- **Oracle:** Capacity rules, idempotency policy, and registration state model.
- **Evidence:** Request IDs, responses, registration records, seat count, and state history.
- **Duration:** 45 minutes.

### 12.1. Note-taking during exploration

Record:

- Actions performed.
- Data and state beforehand.
- Responses and states afterward.
- New questions or hypotheses.
- Reproducible evidence.
- Verified results and remaining uncertainties.
- Test cases to turn into regression tests.

There is no need to record every click if it adds no value. Focus on actions and observations that help others understand, reproduce, and evaluate findings.

### 12.2. Distinguishing findings, hypotheses, and confirmed defects

During exploration, unexpected behavior may appear without enough evidence to conclude it is a defect.

| Record type | Meaning | Next action |
|---|---|---|
| Observation | System responded in a specific way | Save evidence |
| Hypothesis | Behavior may violate a rule | Create a discriminating test |
| Requirement question | Specification does not define expectation | Clarify with owner |
| Reproducible defect | Incorrect behavior per confirmed oracle | File bug and regression test |
| Untested risk | Insufficient time or conditions | Add to remaining list |

This classification keeps exploration reports honest and avoids turning guesses into conclusions.

## 13. Turning exploratory findings into regression tests

A defect found in exploratory testing should be converted into a re-runnable test when appropriate. Regression tests must preserve the condition triggering the defect and assertions proving the defect is fixed.

Steps:

1. Reproduce the defect with minimal data and state.
2. Identify the violated requirement or rule.
3. Record the action sequence and required environment conditions.
4. Write a substantiated expected result.
5. Create an automated or manual test at the appropriate test level.
6. Run the test before the fix to confirm it catches the defect if possible.
7. Re-run after the fix and confirm the result.
8. Link the test to the defect ID, requirement, and risk.

If automation is not feasible due to environment dependencies or hard-to-simulate actions, keep a reproducible manual scenario and state the limitations clearly.

## 14. Avoiding mechanical use of heuristics

Heuristics can produce long, unfocused question lists if applied as a mandatory checklist for every feature.

Signs of mechanical use:

- Every feature gets the exact same test list regardless of context.
- Questions are unrelated to actual data, states, or architecture.
- Creating tests for disallowed or impossible behaviors.
- Setting expected results by gut feeling.
- Recording only question counts without exploration results.
- Repeating the same test under multiple names.
- Missing a major risk because it did not appear on the heuristic list.

Good usage:

- Pick a few perspectives suited to the feature.
- Tailor based on architecture, users, and real data.
- Ask "what could go wrong?" then verify against an oracle.
- Record unconfirmed assumptions.
- Prioritize questions capable of distinguishing right from wrong behavior.
- Stop or pivot when questions stop yielding new information.

## 15. Heuristic question templates by topic

The table below can serve as a starting point and be supplemented with product-specific questions.

| Topic | Prompting questions |
|---|---|
| Data | What if missing, empty, null, duplicate, out of order, or too large? |
| Boundaries | What happens immediately below, exactly at, and immediately above limits? |
| Permissions | Can an unauthorized user call the API directly? |
| State | Is the action allowed in every state? |
| Time | How do expiration, day transitions, or late events affect outcomes? |
| Repetition | Does resending or clicking multiple times create duplicate effects? |
| Concurrency | What happens when two people update the same data? |
| Integration | What if a dependent service is slow, errors, or returns bad data? |
| Interruption | How does recovery work after network loss or restart at each point? |
| Compatibility | Are legacy data or old client versions still supported? |
| Accessibility | Can users using only a keyboard or assistive tech complete the flow? |
| Observability | Is there enough evidence to trace errors without leaking sensitive data? |
| Recovery | Can users retry, cancel, or resume without corrupting data? |
| Operations | How do deployment, configuration, backup, and restore affect behavior? |

### 15.1. Template for turning questions into tests

| Field | Content to record |
|---|---|
| Question ID | Heuristic question identifier |
| Heuristic | Perspective used, e.g., Data or Time |
| Question | Scenario to investigate |
| Assumption | Unverified premise |
| Requirement / Rule | Source defining expected result |
| Risk | Impact if defect occurs |
| Preconditions | Initial state and data |
| Input / Event | Data and events |
| Steps | Reproducible actions |
| Expected result | Substantiated outcome |
| Assertions | Properties to check |
| Evidence | Logs, responses, records, or screenshots |
| Follow-up | Regression test, clarification question, or residual risk |

## 16. Evaluating exploration coverage

Do not measure exploratory testing effectiveness solely by question count or test case count. Evaluate which areas and risks were examined, what was verified, and what remains unclear.

You can track:

- SFDIPOT perspectives applied.
- Tours completed.
- Roles and states explored.
- Data classes and boundary values tried.
- Transitions and event sequences tested.
- Defects and requirement questions uncovered.
- Regression tests created.
- Residual risks and reasons not tested.

An exploration session may find no defects yet still be valuable if it verifies an important hypothesis and saves evidence. Conversely, finding many minor bugs does not mean major risks were covered.

### 16.1. Reporting exploration results

A concise report should include:

- Objective and scope.
- Environment and key data.
- Heuristics and tours used.
- Questions answered.
- Findings and evidence.
- Proposed regression tests.
- Assumptions or requirements needing clarification.
- Residual risks.
- Limitations of the exploration session.

## 17. Practical workflow

The following workflow can be applied to a new feature or defect-prone area:

1. **Understand the feature:** read requirements, flows, roles, data, and dependencies.
2. **Identify risks:** select high-priority impacts.
3. **Choose heuristics:** use SFDIPOT, CRUD, tours, or relevant questions.
4. **Generate questions:** write specific questions about data, states, timing, permissions, errors, and interactions.
5. **Confirm oracles:** find requirements or owners defining correct behavior.
6. **Select design techniques:** partitioning, boundaries, decision tables, states, or t-way.
7. **Write charter:** define objective, scope, duration, and evidence.
8. **Execute exploration:** observe, form hypotheses, and adjust direction.
9. **Record:** save actions, results, defects, assumptions, and untested risks.
10. **Create regression tests:** convert valuable findings into re-runnable tests.
11. **Trace:** link questions, tests, requirements, and risks.
12. **Review:** evaluate scope, limits, and next exploration steps.

### 17.1. Pre-closing session checklist

- Is the exploration objective clear?
- Are questions relevant to the feature and risks?
- Do expected results have an oracle or basis?
- Were data, permissions, states, timing, and dependencies suitably considered?
- Were repeated, out-of-order, or interrupted operations tried when risk demanded it?
- Are data and execution steps reproducible?
- Were observations, hypotheses, requirement questions, and confirmed defects distinguished?
- Do findings have enough evidence for investigation?
- Have notable defects been turned into regression tests?
- Have untested risks been recorded?

## 18. Common mistakes

**Treating heuristics as specifications:** Heuristics only suggest questions. Derive expected results from requirements or confirm with owners.

**Using the same question list for every feature:** Questions may not fit the context. Choose perspectives based on architecture, data, and risk.

**Exploring only the success flow:** Defects often appear in repeated actions, interruptions, out-of-order events, and recovery. Include those scenarios when justified.

**Not recording data and states:** Unreproducible findings are hard to verify and fix. Save preconditions, inputs, events, and evidence.

**Setting expectations by intuition:** Unexpected behavior is not necessarily a defect without a rule. Distinguish hypotheses from confirmed defects.

**Counting only created tests:** Quantity does not prove scope or quality. Record answered questions, tested risks, and remaining gaps.

**Ignoring permissions and others' data:** An action valid for the owner may be invalid for another user. Explore permission boundaries and direct access.

**Overlooking timing and concurrency:** A sequential flow may succeed while two competing requests corrupt data. Test contention when resources or state are shared.

**Not converting findings into regression:** Found defects may reappear without protective tests. Convert valuable findings into re-runnable tests.

**Not recording residual risks:** Readers might assume the entire feature was explored. Clearly state scope and limitations.

## Conclusion

Heuristics help testers broaden perspectives and ask questions about data, function, interfaces, platform, operations, time, permissions, state, and interruptions. SFDIPOT, CRUD, and tours provide starting points for finding overlooked scenarios; exploratory charters keep activity purposeful; partitioning, boundary values, decision tables, and state transition techniques turn questions into concrete test cases. When expected results are substantiated, data and steps are reproducible, findings have evidence, and residual risks are clearly recorded, exploration contributes directly to test design and suite traceability.
