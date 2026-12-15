# Abuse Case

## 1. Lesson Objectives

An **abuse case** is a scenario describing how an actor deliberately uses, combines, or distorts system functionality to achieve an unauthorized outcome. That actor may be unauthenticated, hold a legitimate account, hold internal privileges, or control a service identity.

In **threat modeling**, abuse cases connect concrete behaviors with affected assets and business consequences. In security requirements design, they must yield clear answers: how must the system prevent, limit, detect, or handle that behavior, and how is it verified?

After this lesson, learners can:

- Distinguish valid usage flows from abusive objectives.
- Write abuse cases with scope, actor, preconditions, steps, and consequences.
- Identify abuse of business logic, privileges, data, and resources.
- Translate abuse cases into measurable security requirements.
- Design tests covering both forbidden behaviors and valid behaviors that must remain working.
- Link scenarios to risk owners, control owners, evidence, and review triggers.

Features, thresholds, and durations in this lesson belong to a hypothetical system. They are not universal rules for every product.

## 2. Recognizing a Useful Abuse Case

### 2.1. The Starting Point Is an Abusive Objective

A statement like "the API has a vulnerability" does not explain what the actor wants to achieve or which asset is harmed.

A clearer abuse case:

> A legitimate account holder wants to hold most seats in a course without purchasing them by repeatedly creating and extending reservations, preventing others from enrolling.

This scenario has:

- Actor and initial capability: an account able to call the reservation function.
- Objective: monopolize resources to block others.
- Exploited function: creating and maintaining holds.
- Consequence: seats are not allocated fairly and enrollment availability drops.
- Conditions to verify: hold count limits, expiration, and renewal rules.

Not every abuse case requires a syntax bug or library flaw. Individual requests can be syntactically valid while the sequence produces an unauthorized outcome.

### 2.2. Related Concepts

In this lesson, terms are used as follows:

| Concept | Focus | Example |
| --- | --- | --- |
| Use case | Permitted goal and usage flow | Learner enrolls, pays, and receives a seat |
| Error flow | System handling of an unsuccessful condition | Payment declined or course is full |
| Abuse case | Abusive goal and deliberate way to achieve an unauthorized outcome | Hoarding holds or using read access to alter data |
| Threat scenario | Conditions capable of harming assets, possibly including unintentional events | Data store lost or result message forged |
| Negative test | Test of a forbidden or invalid condition | Account A requests B's record and is denied |
| Attack tree | Decomposing an objective into multiple paths to reach it | Hoarding seats via one account, multiple accounts, or admin privileges |

One abuse case can yield multiple negative tests. A single test swapping a record ID does not replace the full scenario if export paths, background jobs, or admin privileges also exist.

Terminology and templates may vary across teams. What must align is scenario substance and requirement linkage, not merely labels.

### 2.3. Do Not Equate Anomalous Behavior with Abuse

A learner retrying due to poor connectivity is not necessarily attacking. An organizational unit creating many enrollments may be performing authorized work.

Abuse cases describe disallowed objectives for design and verification. In operations, systems must respond based on appropriate policies, signals, and processes rather than inferring intent from a single failed action or an unusual count.

Security requirements must also protect valid users. For instance, hold limits should still let users view status and receive clear notices when requests are denied.

## 3. Define Use Cases and Business Rules First

This lesson uses a paid course-enrollment portal serving multiple organizations. Each course has limited seats. The example covers individual enrollment only, excluding group seat purchases.

### 3.1. Valid Use Case: Enrolling for One Seat

**UC-01 — Course Enrollment**

- Learner signs in and selects an open course.
- System checks eligibility and seat availability.
- One seat is temporarily held for 5 minutes.
- Learner completes payment using server-determined details.
- System verifies payment result and entitlement to use the hold.
- When all conditions pass, enrollment transitions to confirmed.
- Learner views only their own enrollment records.

Organization staff may process data per granted privileges, restricted by function and unit. Support permissions do not implicitly include editing payment status.

### 3.2. Agreed Hypothetical Business Rules

| ID | Example Business Rule |
| --- | --- |
| BR-01 | Confirmed seats plus active holds never exceed course capacity |
| BR-02 | An account may hold at most one active reservation for the same course and two active reservations system-wide |
| BR-03 | Standard holds expire 5 minutes after server-side creation; viewing or resending the same request does not extend the deadline |
| BR-04 | Example promo codes allow only one successful use per account and must obey program-wide caps |
| BR-05 | Paid status is recorded only from verified transaction results matching the enrollment |
| BR-06 | Learners read only their own enrollments; staff operate only within granted unit and permissions |
| BR-07 | If a successful payment arrives after hold expiration, do not auto-confirm extra seats once capacity is full; route to an approved reconciliation or handling workflow |

A per-account rule does not stop one individual from using multiple accounts. Reflect that limitation in residual risk.

BR-07 must be designed alongside payment flows. Never ignore a settled payment merely because a hold expired. State, owner, and customer-handling procedures must be defined.

### 3.3. Assets and Conditions to Protect

| Asset | Condition to Protect |
| --- | --- |
| Course seats | Never exceed capacity or be held indefinitely via normal actions |
| Learner enrollments | Exact principal, exact course, exact state |
| Pricing and discounts | Server-determined per approved version, eligibility, and caps |
| Payment status | Never forged, misapplied, or double-counted |
| Learner data | Never read or exported out of scope |
| Staff and service privileges | Never exceed assigned function or unit |
| Business audit trail | Traceable requests, state transitions, principals, and outcomes |
| Recovery data | Never revert enrollments or payments to states causing misprocessing |

Naming assets prevents writing a list of bad behaviors without knowing where to prioritize or verify.

## 4. Structure of an Abuse Case

No specific tool or notation is mandatory. A practical template includes:

| Field | Content |
| --- | --- |
| ID and name | Stable code and concise abusive goal |
| Related use case | Valid function or flow impacted |
| Assets and rules | Value and conditions threatened |
| Actor | Initial privileges, reachability, and resources |
| Abusive goal | Unauthorized outcome the actor seeks |
| Preconditions | Conditions required to begin, with assumptions marked |
| Abuse flow | Steps crossing components or trust boundaries |
| Variants | Retries, concurrency, background jobs, multiple identities, or admin paths |
| Actor success outcome | Indicator the abusive goal succeeded |
| Desired defensive behavior | Prevention, limits, detection, and response points |
| Risk and owners | Prioritization basis, risk owner, and control owner |
| Requirements, tests, evidence | Links from scenario to verified outcomes |
| Unknowns, review triggers | Assumptions needing verification and events requiring updates |

### 4.1. Separating Preconditions from Assumed Weaknesses

"User has an account" may be a known precondition. "System allows infinite extensions" may only be a hypothesis to test.

Merging both types of information risks documenting a hypothesis as a confirmed flaw.

Example:

> Precondition: actor holds an account allowed to create holds.  
> Hypothesis to verify: calling the hold endpoint again resets the expiration timestamp?

Until evidence exists, keep status as needing verification and assign an owner.

### 4.2. Writing Flows Detailed Enough to Locate Checkpoints

Flows must state actions, components, state, and data involved. Avoid turning descriptions into automated exploit scripts.

The goal is helping designers pinpoint:

- Which decision trusts data from the wrong source.
- Which privilege must be checked.
- When race conditions can arise.
- Which state transitions must be forbidden.
- What evidence must exist after blocking or handling.

## 5. Complete Abuse Case: Reservation Hoarding

### 5.1. Record AB-01

**Name:** holding unpaid seats to block enrollment.

**Related use case:** UC-01.

**Assets:** course capacity, enrollment availability, and fair resource allocation.

**Actor:** person with one or more accounts authorized to invoke normal reservation actions. Not assumed to hold admin privileges.

**Abusive goal:** keep many seats continuously unpurchasable by others without completing payment.

**Preconditions:** course is open, seats remain, and account is eligible to submit requests.

**Hypotheses to verify:**

- Resending requests might create extra holds.
- Viewing or updating might reset expiration.
- Limits checked separately per process might be bypassed under concurrency.
- Per-account limits may be insufficient against multiple accounts.

**Main abuse flow:**

1. Actor creates one valid hold.
2. Actor resends or submits a related request before expiration.
3. If the system resets the timer or grants extra seats, the actor retains those resources.
4. Actor repeats without completing payment.
5. Valid users see no seats or cannot create holds.

**Variants:**

- Concurrent requests passing the same count check.
- Switching UI channels to hit different server endpoints.
- Canceling and recreating to evade limit policies.
- Using multiple accounts to distribute activity.
- Exploiting ambiguous payment outcomes to hold resources longer.

**Condition where actor achieves goal:** monopolizing resources beyond approved limits or sustaining prolonged degradation of others' enrollment ability.

**Desired defensive outcome:** retries neither create extra seats nor extend deadlines; limits and capacity stay consistent; holds expire strictly per rules; anomalous aggregate activity emits review signals.

### 5.2. Control Points in the Flow

```mermaid
flowchart LR
    U["Account sends request"] --> A["API authenticates and checks scope"]
    A --> L["Check limits and duplicate requests"]
    L --> S["Coordinate seat allocation and store expiry"]
    S --> R["Return hold status"]
    R --> V["View or resend"]
    V --> A
    S --> E["Expire by server clock"]
```

Looping back must never reset expiration. Re-reading status must reflect the existing hold or a fresh decision per policy, yielding no advantage from repeating requests.

### 5.3. Control Limits and Residual Risk

Capping one hold per account per course blocks several variants. It does not prove protection against one individual creating multiple accounts.

Similarly:

- IP-based limits can impact many legitimate users sharing networks.
- UI-only limits fail to cover APIs.
- Adding an extra confirmation step does not replace capacity and state checks.
- Alerts hold operational value only when someone receives and handles them.

The risk owner must decide acceptable abuse levels, review conditions, and impact on valid users. Never claim all abuse is eliminated merely because a single-account test was blocked.

## 6. Related Abuse Cases

| ID | Abusive Goal | Actor and Conditions to Examine | Affected Assets or Rules |
| --- | --- | --- | --- |
| AB-01 | Hoard unpaid holds | Regular account; may repeat or distribute behavior | Capacity, BR-01 to BR-03 |
| AB-02 | Reuse discounts repeatedly | Account able to start multiple enrollments or run concurrently | Pricing, promo caps, BR-04 |
| AB-03 | Read or download others' records | Signed-in user who knows or guesses enrollment IDs | Learner data, BR-06 |
| AB-04 | Obtain seats without paying full price | User altering price, client state, or spoofing result callbacks | Payments, BR-05 and BR-07 |
| AB-05 | Use support privileges to alter status out of scope | Staff with limited rights or stale unrevoked privileges | Authorization, enrollment state, audit trail |
| AB-06 | Hide changes or harvest data via side paths | Principal able to view logs, export files, or use admin tools | Data and evidence integrity |

### 6.1. AB-02: Reusing Discounts via Concurrency

Flow to examine:

1. Two enrollments both check that the account has not used the code.
2. Both compute the discounted price.
3. Both proceed to payment.
4. If checking and recording usage rights are uncoordinated, the account gains discounts exceeding policy.

Control points do not reside solely in "is code valid." Define reserving usage rights, finalizing usage, canceling, and reconciling ambiguous payment outcomes.

Never auto-release discount entitlement merely because a response was lost. The provider may already have captured payment.

### 6.2. AB-03: Out-of-Scope Access

Users can call APIs directly or obtain download links elsewhere. UI visibility permissions do not replace record- and file-level authorization.

Unguessable IDs deter some discovery methods yet never replace authorization checks. The system must behave properly even when an actor holds another record's valid ID.

### 6.3. AB-04: Abusing Payment State

Scenarios may include:

- Sending a lower price from the client.
- Sending a self-asserted paid status field.
- Sending callbacks not originating from the provider.
- Reusing outcomes from another transaction.
- Replaying the same event to receive extra seats.
- Valid payment arriving late after hold expiration.

Requirements must separate **notification received**, **payment verified**, and **enrollment confirmed**. These three states are not automatically equivalent.

## 7. Translating Abuse Cases into Security Requirements

### 7.1. Identify Invariant Conditions

Each abuse case must connect to a condition needing protection.

Examples:

| Abuse Case | Condition to Preserve |
| --- | --- |
| AB-01 | Retries do not increase seats or extend deadlines unlawfully |
| AB-02 | Do not exceed per-account usage limits or program caps |
| AB-03 | Only authorized principals receive data |
| AB-04 | Only verified results matching the exact transaction affect state; capacity never exceeded |
| AB-05 | Permissions checked by action, unit, and state on every write path |
| AB-06 | Trails cannot be arbitrarily altered by actors; side paths do not leak data |

Only then select controls. Never pick a tool upfront and force every scenario into it.

### 7.2. Illustrative Requirement Set

Table limits are hypothetical example policies requiring confirmation before real use.

| ID | Security Requirement | Acceptance Criteria |
| --- | --- | --- |
| SR-AB-01 | Every enrollment read, download, or edit must authenticate the principal and enforce server-side checks by object, unit, and action | Account A using B's record ID or URL receives no content; staff cannot act outside granted unit or privileges |
| SR-AB-02 | Expiration of standard holds must be recorded server-side at creation; reads and retries with the same request do not reset the 5-minute deadline | Test repeated reads and retries; at or past expiry, the hold is no longer treated as active |
| SR-AB-03 | Seat allocation must enforce BR-01 and BR-02 even under concurrency, across APIs or background jobs | Concurrent requests racing for the last seat cannot push confirmed plus active holds past capacity; no duplicate holds violating BR-02 |
| SR-AB-04 | An account in this example may create at most 5 new holds in a rolling 10-minute window; reads or retries with the same logical ID do not count as new holds | Test window boundaries, concurrency, and channel switching; over-limit requests reject clearly without dropping valid holds |
| SR-AB-05 | Promo code entitlement must be reserved and finalized consistently per account and program-wide; unknown states must reconcile | Two concurrent enrollments cannot exceed benefit limits; simulating lost payment responses does not wrongly release usage rights |
| SR-AB-06 | Price must be computed server-side from approved conditions and versions; payment outcomes must verify origin, ID, amount, and currency | Client-altered prices or states never create paid enrollments; forged, wrong-transaction, or wrong-amount callbacks are ignored |
| SR-AB-07 | Each payment transaction and event produces at most one corresponding business effect; late results never automatically exceed capacity | Retries, out-of-order arrivals, and concurrency add no extra seats; expired holds on full courses route per BR-07 |
| SR-AB-08 | Staff performing protected state changes must hold current permissions and role-required MFA; admin and internal import paths enforce identical rules | Support-only roles, wrong units, missing auth conditions, or revoked permissions cannot alter state |
| SR-AB-09 | Hold, promo, payment, and privilege operations must emit correlated events; omit credentials and unnecessary full learner data | Reconcile actor, time, object, action, outcome, and correlation ID; forbidden canary values absent from logs within test scope |
| SR-AB-10 | Business users and job identities must not edit or delete audit evidence outside policy; logs, exports, and backups have appropriate permissions, transit, and storage protections | Attempts by out-of-scope roles to alter trails or read data fail; verify configs and key-usage rights |
| SR-AB-11 | Post-recovery, reconcile hold, promo-usage, and payment states before reopening paths capable of duplicate issuance; primary-store loss drill completes within 4 hours per confirmed scope | Restore stale data with executed transactions; no erroneous extra seats or promos issued and no skipping unknown transactions |
| SR-AB-12 | If within 10 minutes one course sees at least 20 holds finish and 80% or more expire unpaid, emit a review signal within 60 seconds of threshold satisfaction | Use synthetic event streams to verify boundaries and timing; an owner receives signals; signals do not auto-delete confirmed enrollments |

SR-AB-04 caps only by account. SR-AB-12 adds course-level monitoring to spot some distributed behaviors. Neither proves all multi-account abuse by one person is detected.

In SR-AB-02, logical validity is governed by timestamps, independent of whether cleanup jobs have run. A row still sitting in storage does not mean it still holds a seat.

In SR-AB-06 and SR-AB-07, provider verification protocols and transaction identification are inputs requiring confirmation. Never accept a client-supplied `status` field as evidence.

### 7.3. Requirements Need Owners and Decision Paths

The risk owner tracks risks to enrollment operations and learner impact. Control owners may vary:

- Service team owns seat allocation, permissions, and states.
- Payments team owns integration and reconciliation.
- Identity team owns accounts, staff, and authentication.
- Operations team owns logs, alerts, and recovery.
- Testers or verifiers gather evidence within scope.

One abuse case can span multiple teams. A coordinator is required so requirements do not fall between team boundaries.

### 7.4. Preventive, Detective, and Recovery Controls

Example for AB-01:

- **Prevention and limits:** enforce strict expiry, deduplicate, cap hold allocation.
- **Detection:** monitor hold-expiration ratios and distributed signals.
- **Response:** operators review, act within authority, and assist affected users.
- **Recovery:** restore accurate state after data errors or bad deployments.

An alert after seats run out does not equal preventing over-allocation. Control categories serve distinct purposes and require separate specifications.

## 8. From Abuse Cases to Testing

### 8.1. Tests Must Capture Behavior and State

A test should specify:

- Initial mock identities, permissions, and data.
- System state and controllable timestamps.
- Actor's action sequence.
- Interleaving points for concurrency tests.
- Forbidden outcomes that must not appear.
- Valid behaviors that must continue working.
- Trails and states to reconcile.

Never check only response codes. A request can return an error after already allocating an extra seat or recording a promo wrongly.

### 8.2. Illustrative Test Matrix

| Scenario | Expected Outcome | Related Requirements |
| --- | --- | --- |
| Eligible learner reserves one valid seat | Receives exactly one hold with fixed expiration | SR-AB-02, SR-AB-03 |
| Resends same logical ID due to weak network | No extra seat created, deadline not reset | SR-AB-02 to SR-AB-04 |
| Reads status multiple times before expiry | Same expiration timestamp; no silent extension | SR-AB-02 |
| Request at exact expiration timestamp | Old hold no longer treated as active | SR-AB-02 |
| Two requests race for final seat | Capacity not exceeded | SR-AB-03 |
| One account creates holds across different paths | Neither BR-02 nor creation rate limit exceeded | SR-AB-03, SR-AB-04 |
| Valid users sharing a network with others | Not flagged as one actor solely by shared IP | AB-01 response design |
| Two concurrent enrollments use same promo entitlement | Benefit not gained beyond count or cap | SR-AB-05 |
| User A reads B's API record or downloads B's file | Receives no unauthorized content | SR-AB-01 |
| Client alters price or sends paid status | Does not confirm enrollment from client data | SR-AB-06 |
| Sends forged, mismatched, or duplicate payment callback | No bad update and no extra seats issued | SR-AB-06, SR-AB-07 |
| Valid payment arrives late when seat went to another | Capacity not exceeded; routed per BR-07 | SR-AB-07 |
| Support staff attempts altering payment status | Rejected if lacking exact permission | SR-AB-08 |
| Error path carries tagged mock sensitive values | Absent from forbidden log outputs in test scope | SR-AB-09 |
| Business identity tries modifying or deleting trails | Denied per defined permissions | SR-AB-10 |
| Restoring stale backup with executed payments and promos | No wrongful re-issuance; related states reconciled before opening writes | SR-AB-11 |
| Hold-expiry alert threshold satisfied | Emits timely signal to recipient without auto-judging intent | SR-AB-12 |

For SR-AB-12, define event-time windowing and late-event handling. In the illustrative test, the 60-second deadline is measured once the system has received enough events to establish the condition. Systems are not expected to know unreceived events.

Test both sides of boundaries: 19 completed holds fail the count check; 20 completed holds with 16 unpaid expirations meet the 80% threshold.

### 8.3. Example Critical Timeline

A test for AB-04 and BR-07:

1. At T0, learner A holds the last seat, expiring at T0 + 5 minutes.
2. Upon expiry, the hold is no longer active.
3. Learner B reserves and successfully enrolls per policy.
4. System later receives valid payment confirmation for A.
5. System verifies the transaction without creating an over-capacity seat.
6. A's case moves to reconciliation or approved handling state with details for an owner to act.

Tests must inspect enrollment records, transactions, capacity, user notices, and trails. Checking only "callback received" is insufficient.

Late arrivals can happen unintentionally. Abuse cases show how an actor might exploit them, while properly designed requirements protect normal error cases too.

### 8.4. Avoid Conclusions Exceeding Evidence

Testing one account does not prove multi-account variants are solved. Testing one API does not make exports or admin routes safe.

An evidence package needs:

- Abuse case, requirement, and test IDs.
- Software version, configuration, policy, and environment.
- Mock data, permissions, and timing conditions.
- Actual results and state comparisons.
- Untested portions or remaining assumptions.
- Executor and reviewer per required assurance level.

High-consequence scenarios may require design reviews, integration tests, fault injection, concurrency tests, and independent verification per policy. Mere test counts do not automatically create needed confidence.

## 9. Example Traceable Abuse Case Record

The YAML below is a learning sample for a scenario under analysis. It does not assert a product has a flaw or meets requirements:

```yaml
abuseCaseId: AB-01
title: reservation-hoarding
analysisStatus: proposed-for-assessment
relatedUseCase: UC-01

actor:
  initialAccess: authenticated-user
  assumedPrivileges:
    - create-own-reservation
  variants:
    - repeated-requests
    - concurrent-requests
    - multiple-accounts

abuseGoal: "Hold seats without buying to block others from enrolling."

assetReferences:
  - course-capacity
  - registration-availability

businessRuleReferences:
  - BR-01
  - BR-02
  - BR-03

preconditions:
  - "Course is open and seats remain."
  - "Account is eligible to submit hold requests."

hypothesesToVerify:
  - "Retries might reset expiration."
  - "Limits might be inconsistent under concurrency."

desiredDefensiveOutcome:
  - "Retries do not create extra seats or extend deadlines."
  - "Limits and capacity hold across all seat-allocation paths."
  - "Signals exist to review certain distributed behaviors."

risk:
  riskId: R-REG-HOARDING
  riskOwnerRole: course-registration-business-owner
  assessmentStatus: pending-evidence

requirementReferences:
  - SR-AB-02
  - SR-AB-03
  - SR-AB-04
  - SR-AB-12

verificationReferences:
  - TC-REG-REPLAY
  - TC-REG-EXPIRY
  - TC-REG-CONCURRENCY
  - TC-REG-AGGREGATE-SIGNAL

residualConcerns:
  - "Per-account limits do not prove per-person limits."
  - "Hold-expiration signals may fire during payment outages."

reviewTriggers:
  - reservation-policy-change
  - new-registration-channel
  - identity-model-change
  - payment-flow-change
```

Update the record with assessment outcomes, executor, evidence, and decisions. Unexecuted test IDs do not count as passing evidence.

Do not store real credentials or learner data in records without valid need and authorization. Records themselves may expose system internals requiring access restrictions.

## 10. Prioritizing, Deciding, and Maintaining Abuse Cases

### 10.1. Prioritize by Consequences and Conditions

Never rank merely by ease of writing or step count.

Consider:

- Assets and number of affected people.
- Financial loss, data exposure, or disruption.
- Required privileges and actor resources.
- Exposure and ease of repetition, automation, or distribution.
- Existing controls with evidence.
- Detection, containment, and recovery capability.
- Missing assumptions or information.

AB-03 can be severe even in a single request. AB-01 can cause major impact through many individually valid steps. Never use step count as a proxy for risk.

### 10.2. Choosing Clear Treatment Outcomes

For each abuse case, decide:

- Add or revise requirements.
- Narrow scope, pause, or redesign risky flows.
- Verify further before concluding.
- Accept residual risk with proper authority, conditions, and expiration.
- Escalate when exceeding decision scope.

"A limit exists" describes a control, not a complete decision. Know which variants it covers, what evidence exists, and how the remainder is governed.

If a mandatory requirement fails, address it via governing requirement owners and exception authority. Never use abuse-case acceptance to silently waive mandatory requirements.

### 10.3. Changes Requiring Re-Review

| Change | Abuse Cases or Assumptions to Review |
| --- | --- |
| Adding group enrollment | Per-account limits, seats per request, distinguishing valid use |
| Adding mobile app or partner API | Coverage of hold routes, permissions, and limits |
| Changing expiration policy | Expiry timestamps, remaining seat calculation, late-payment handling |
| Adding promos or stacking promos | Usage counts, caps, pricing, and entitlement holds |
| Changing payment provider | Origin checks, transaction IDs, deduplication, and reconciliation |
| Changing staff or unit models | Permissions by function, object, and organization |
| Changing log, export, or backup stores | Read rights, retention, data protection, and recovery |
| Incidents or tests contradicting assumptions | Control effectiveness and residual risk |

Tie abuse cases to architecture versions, use cases, and business rule sets. When valid use cases evolve, old limits can hinder legitimate work or fail to protect new flows.

### 10.4. Supporting Metrics

Example:

> Ratio of abuse cases with treatment decisions = in-scope abuse cases with plan, owner, and clear decision status / total recorded abuse cases in the same version.

Track additionally:

- Derived requirements lacking owners.
- Scenarios lacking test evidence.
- Overdue unverified assumptions.
- Expired exceptions or decisions.
- New variants emerging in operations.

These metrics reflect management of known scenarios. They do not prove the system has identified every possible form of abuse.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing abuse cases as bug names | Unclear goal and consequences | State actor, goal, preconditions, flow, and assets |
| Considering only unauthenticated users | Misses valid-account and valid-privilege abuse | Include users, staff, partners, and service identities |
| Treating every user error as abuse | Overreacts against legitimate users | Separate signals, assumed intent, and actionable behaviors |
| Testing only individual requests | Misses retries, concurrency, and multi-step chains | Test state and action ordering |
| Placing limits only in UI | APIs or other jobs bypass controls | Enforce server-side across all relevant paths |
| Treating one IP as one person | Blocks valid users or misses distributed actors | Evaluate signal sources and inference limits |
| Checking permissions only by role | Can read wrong records or units | Check object, relationship, and state too |
| Trusting client-sent status | Enables forged payment confirmations | Verify by transaction origin and content |
| Ignoring late payments after hold expiry | Loses track of money and causes disputes | Maintain reconciliation states and handling workflow |
| Auto-deleting valid enrollments on anomalies | Harms legitimate users | Define responses per authority and evidence |
| Checking error responses without checking data | Misses changes committed beforehand | Reconcile state, resources, and trails |
| Closing scenarios when tickets finish | Unclear whether controls work | Wait for evidence and residual risk decisions |

## 12. Applied Exercise

A promotional campaign lets each account claim a discount once. Users can open two enrollments in two windows.

Currently, the system checks "code unused" when displaying prices, and records usage only after payment completes. Payment callbacks can be retried. If a response times out during waiting, the system allows creating a new transaction and logs full enrollment details.

Perform the following:

1. Write one valid use case and two related abuse cases.
2. Identify assets, actor goal, preconditions, and hypotheses to verify.
3. Define three invariant conditions.
4. Write three security requirements with acceptance criteria.
5. Propose tests for concurrency, retries, and lost responses.
6. State one residual risk that per-account limits do not address.

### Self-Check Hints

- The valid use case is claiming an eligible discount and paying for one enrollment.
- One abuse case creates two enrollments both receiving the discount before usage is finalized. Another exploits duplicate or ambiguous payment outcomes for extra benefit.
- Protect discount usage counts, program caps, payment correctness, and enrollment data.
- Reserving and finalizing discount rights must be coordinated server-side. Concurrent enrollments must not violate rules.
- Every transaction and event needs a stable ID, exact enrollment binding, and single business effect.
- A lost response does not prove payment did not occur. Reconcile before releasing rights or creating replacement transactions.
- Logs need enough correlation for investigation without storing full payloads or unnecessary credentials.
- One person owning multiple accounts is another variant. Enforcing "per account" does not prove "per individual."

## 13. Lesson Outputs

For a concrete feature, learners should produce:

1. Valid use cases and confirmed business rules.
2. Abuse cases with goal, actor, preconditions, flow, variants, and consequences.
3. Links from abuse cases to assets and risks.
4. Security requirements with owners and acceptance criteria.
5. Test matrix covering forbidden paths, concurrency, errors, and valid behavior.
6. Records of evidence, residual risks, decisions, and review triggers.

The output must answer: **who can abuse the feature to achieve what, which conditions allow it, how the system must respond, and what evidence confirms the right response while still serving valid users**.
