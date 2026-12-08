# Combining User Knowledge, Risk, and Defect History

Manual and exploratory testing are especially valuable when the team needs to understand how a product is used in practice, identify scenarios that are not fully specified, and uncover defects that are hard to predict beforehand. To keep this work focused, testers need to combine three sources of insight: **knowledge of users and their work**, **assessment of product risks**, and **experience from past defects**.

Each source answers a different question. User knowledge tells you what matters in the context of use; risk analysis tells you which failures could cause major consequences; defect history shows how the product has failed before and which conditions easily trigger those failures. When combined, the team can choose which journeys to explore, formulate test hypotheses, and adjust testing direction based on observed evidence.

## 1. Three complementary sources of insight

### Knowledge of users and real-world work

User knowledge describes who uses the product, what tasks they want to accomplish, under what conditions, and what makes them succeed or fail. This source can come from:

- User interviews, observations, and usability testing.
- Support, operations, sales staff, or domain specialists who regularly interact with users.
- User feedback, complaints, support tickets, reviews, and bug reports.
- Usage data such as drop-off rates, frequently repeated steps, task completion times, or rarely used flows.
- Real-world context: devices, browsers, network connections, languages, time zones, accessibility, and workflows.

This information helps testers understand the gap between processes described in documentation and how users actually work. Users may enter data in unexpected ways, go back to previous steps, switch devices mid-flow, or use a feature differently from the design team's original intent.

For example, documentation says users book appointments by picking a date then a time. Observing receptionists might show they often open multiple records at once, hold a slot while calling to confirm, and return to the screen minutes later. These behaviors create test conditions around stale state, expiration times, and booking conflicts.

### Understanding product risk

Product risk is the likelihood that an issue in the product causes an undesirable consequence. When selecting tests, consider at least:

- **Likelihood:** are the conditions causing the defect common or easy to trigger?
- **Impact:** to what extent are users, data, money, operations, or reputation affected?
- **Exposure:** how many users, transactions, or components could be affected?
- **Detectability and recoverability:** is the issue easy to spot, isolate, and fix?
- **Uncertainty:** what information does the team still lack about behavior or usage conditions?

Not every assessment needs an exact numerical score. You can use low, medium, high levels or an agreed matrix. What matters is explaining the rationale for prioritization and recognizing severe consequences even when probability is low.

User knowledge clarifies impact in real context. For instance, a scheduling error may be a minor inconvenience for internal meetings, yet carry major consequences for medical appointments or scarce service slots. The same technical defect can carry different risk levels depending on intended use.

### Experience from past defects

Defect history shows how the product, development team, or similar systems have failed in the past. This source can include:

- Fixed bug reports and defects that escaped to production.
- Operational incidents, postmortems, and near misses.
- Regressions after code, configuration, data, or dependency changes.
- Areas with high churn, high complexity, or many concurrent contributors.
- Root-cause patterns such as null handling, rounding, time zones, concurrency, retries, stale cache, authorization, or inconsistent data.
- Results of previous exploratory sessions and hypotheses that led to findings.

Do not merely memorize bug titles or code locations. Understand the trigger conditions, root cause, impact, detection method, and applied fix. Even a closed bug can point to similar cases in other components.

For example, if an earlier version allowed double-booking because two concurrent requests checked an open slot simultaneously, testers should examine hold, confirm, cancel, and retry flows on other screens or services sharing the same rule.

## 2. Why combine all three sources?

Each source alone has blind spots:

| Relying only on | May miss | How other sources compensate |
| --- | --- | --- |
| User knowledge | Rare behaviors with severe consequences; technical defects not yet reported by users | Risk analysis identifies consequences; defect history suggests failure-prone technical conditions |
| Risk list | Usage context, real workarounds, and difficulties users have not articulated as requirements | User observation reveals actual tasks, alternative usage, and real-world impact |
| Defect history | New issues from product changes or new user behaviors; old bugs may no longer apply | User and risk context establish significance; current changes update hypotheses |

Combining the three sources avoids two extremes: testing only by repeating what is already known, or exploring randomly without a goal. Testers start from existing knowledge, then continue observing and adjusting when unexpected behavior appears.

## 3. Gathering and evaluating information quality

Before using a piece of information to prioritize testing, understand where it came from and how reliable it is.

### Distinguishing observations, reports, and assumptions

- **Direct observation:** the tester sees the behavior or measures the outcome in a specific situation.
- **Reports or feedback:** users or staff describe what happened; useful, though steps, timing, or conditions may be missing.
- **Aggregate data:** metrics show trends, though they may not explain root causes or affected groups.
- **Assumptions:** things the team believes to be true without sufficiently strong evidence.

Explicitly label the information type rather than presenting assumptions as facts. For example, “users often click the button twice” is a hypothesis until supported by observation or event data. Hypotheses can be verified through observation, event logs, or user testing.

### Checking relevance and currency

A bug report from three years ago may no longer apply if the component has been replaced. Conversely, an old incident remains relevant if the same business rule or dependency type still exists.

When reviewing information, ask:

- Which version, configuration, and scope does this information belong to?
- Are user behaviors or user groups still similar today?
- Is there evidence confirming the root cause or only symptoms?
- Is the number of observations sufficient to identify a trend?
- Have recent events changed the risk level?

### Avoiding letting a single feedback item dictate the entire plan

One complaint may reflect a serious issue, or it may be an isolated case. An error appearing multiple times may share a single cause rather than representing multiple independent risks. Cross-check feedback with logs, usage data, reproduction tests, interviews, or input from business teams.

Do not treat a low number of complaints as solid proof that users face no issues. Some users do not file bugs, abandon tasks, or find workarounds on their own. Observing behavior and usage data helps uncover issues that go unreported directly.

## 4. Turning information into testable hypotheses

Information only becomes useful when turned into testable questions. You can use the structure:

> When **[user or actor]** performs **[action]** under **[conditions]**, the system should **[expected outcome]**. Otherwise, **[impact or risk]** may occur. Collect **[observable evidence]** to verify.

Example:

> When a receptionist opens the same time slot on two screens and confirms almost simultaneously, the system should allow only one booking to succeed. If both requests succeed, two customers could be assigned to the same slot. Check booking state, API responses, and final stored data.

A good hypothesis can be falsified by observation. Avoid overly broad statements like “check whether scheduling works well”, because they fail to specify conditions, outcomes, and evidence to collect.

## 5. Combining information along user journeys

User journeys anchor signals from multiple sources onto a concrete workflow. For each step, record:

- The user's goal.
- Actions and data they provide.
- Environment conditions and dependencies.
- System state before and after the action.
- Observed difficulties or workarounds.
- Risk if that step fails.
- Past bugs or similar defect patterns.
- Evidence to collect during the test session.

Example with an appointment booking workflow:

| Journey step | User knowledge | Risk | Defect history to consider |
| --- | --- | --- | --- |
| Find time slot | Staff commonly filter by location, specialty, and date; users may switch filters repeatedly | Showing unavailable slots or wrong location | Stale result cache, time zones, and unrefreshed filters |
| Hold slot | Staff need time to call and confirm before finalizing | Two people hold the same slot or holds never expire | Race conditions, wrong lock expiration, slow cleanup jobs |
| Confirm booking | Users may go back or resubmit on slow networks | Creating duplicate bookings on retry | Missing idempotency or non-atomic state updates |
| Cancel or reschedule | Users may reschedule multiple times as plans change | Old booking stays reserved or wrong notifications sent | Late events, partial updates, and sync errors |
| Receive notification | Users need to know whether the booking is confirmed or only requested | Notifications sent with wrong state or multiple times | Duplicate consumer processing, retries, and stale template data |

This table helps choose which steps to explore deeply. A step with high user friction, severe consequences, and recurring defect history typically warrants high priority.

## 6. Prioritizing testing when many signals exist

When resources are limited, the team must explain why one area is tested first. A qualitative matrix can use these factors:

1. **Impact on users or business:** which critical tasks, money, data, permissions, or obligations does a failure affect?
2. **Exposure:** how many users or transactions could encounter this condition?
3. **Likelihood:** is the trigger common, easily reproducible, or present in operational data?
4. **Defect history:** has the area had severe defects, recurring bugs, or production escapes?
5. **Detectability and recoverability:** will users notice the issue; can the team fix or reconcile it quickly?
6. **Degree of change:** was the component recently heavily modified, had dependencies swapped, schema changed, or refactored?

Priorities can be categorized as:

| Priority level | Common signals | Allocation approach |
| --- | --- | --- |
| High | Major consequences, many affected users, recurring bugs, or major changes in critical flows | Explore early, from multiple angles, checking both error branches and data states |
| Medium | Moderate impact, relatively clear trigger conditions, detectable or recoverable | Select targeted test sessions and representative data |
| Low | Small impact, low exposure, easy workarounds, and minimal changes | Check via checklist or in remaining time; note untested parts clearly |

This is a tool to assist ordering work, not a formula replacing expert judgment. A rare defect that could cause data loss or privacy violations can still merit high priority. Do not mechanically add scores if a critical factor is obscured by others.

### Combined signal matrix

A short table can guide exploratory session decisions:

| Area | User signal | Key risk | Defect history | Testing decision |
| --- | --- | --- | --- | --- |
| Booking confirmation | Users often resubmit on slow networks | Double-booking one slot | Past race condition when two requests arrived simultaneously | High priority: test concurrency, retries, and final state |
| Slot search | Users change filters repeatedly | Displaying stale results | Past unrefreshed cache bug | Medium priority: rapid filter changes, back navigation, and page refresh |
| Icon colors | Some feedback mentions difficulty distinguishing states | A user group may struggle to recognize status | No related functional defects yet | Test accessibility with color, labels, and screen readers |

## 7. Using defect history to broaden exploration

Do not merely rerun the exact steps that once caused a defect. Analyze the root cause and look for similar conditions in other flows.

### From symptoms to trigger conditions

A report saying “booking was duplicated” only describes a symptom. Deeper analysis may reveal:

- Two requests arrived almost simultaneously.
- Both read the slot state as available.
- The data store lacked a unique constraint or proper locking mechanism.
- Both requests wrote successfully.

From this cause, you can explore further:

- Two browsers or two accounts booking the same slot.
- A request retried after a timeout.
- A consumer receiving the confirmation event twice.
- A hold-expiration job running concurrently with confirmation.
- The system operating across two databases or replicas with sync lag.

This is how defect history expands the test space. New cases should be grounded in failure mechanisms rather than random data variations.

### Reviewing defect patterns by category

| Past defect pattern | Conditions worth exploring | Questions to answer |
| --- | --- | --- |
| Race condition | Concurrent requests, closely timed actions, multiple user sessions | Is any state or side effect applied twice? |
| Time zone / date-time errors | Near midnight, time zone switches, daylight saving time if applicable, cross-day schedules | By what rules are dates and times stored, displayed, and compared? |
| Rounding or currency errors | Boundary values, multiple currencies, combined taxes and discounts | Are totals and displayed amounts consistent? |
| Stale cache | Modifying data then reading it back, multiple users, multiple versions | Do users see stale state after data has changed? |
| Duplicate retry effects | Timeouts, resubmissions, lost acknowledgements, consumer restarts | Is the same action applied the exact intended number of times? |
| Missing authorization | Role switches, direct URL/API access, accessing another user's resources | Are permissions enforced at every boundary or only in the UI? |
| Null or incomplete data handling | Missing fields, null, empty, legacy data, and manual input | Does the system respond clearly and preserve invariants? |
| Out-of-order events | Late, duplicate, or reordered events | Is the final state valid and reconcilable? |

### Inspecting changed areas

Code, configuration, library, or schema changes are important signals. Combine defect history with change maps to determine:

- Which components were just modified or refactored?
- Which components depend on changed interfaces?
- Which old defects previously appeared in the same area?
- Which rules are shared across multiple flows yet tested in only one place?
- Are there new data paths or user roles?

Testers do not need to know every source code detail to do this. Talking with developers, reading change descriptions, and reviewing bug reports help pinpoint areas worth exploring.

## 8. Designing targeted exploratory testing sessions

An exploratory testing session should have a clear mission yet remain flexible enough for the tester to learn and pivot.

### Writing a charter

A charter is a brief description of the exploration goal. A good charter states:

- **Mission:** what to investigate or which risk to check.
- **Scope:** features, journeys, roles, platforms, or services involved.
- **User perspective:** who performs it, their goal, and their context.
- **Hypotheses/risks:** what could go wrong and its consequences.
- **Exploration hints:** data, states, or conditions worth trying.
- **Evidence:** results, states, logs, screenshots, or traces to record.

Example charter:

> Explore holding and confirming appointments from the perspective of a receptionist handling multiple calls. Focus on two sessions selecting the same slot, slow networks, hold expirations, and resubmission actions. Look for double-booking, unreleased holds, or incorrect status displays. Record booking IDs, timestamps, API states, and final data.

A charter sets direction rather than a fixed step list. If unexpected behavior is observed, the tester can adjust data or flows to investigate the cause, provided the connection to the goal is still recorded.

### Preparing the session

Before starting, confirm:

- Build, environment, and configuration to use.
- Appropriate test roles and accounts.
- Initial data, how to create it, and how to clean up.
- Devices, browsers, network conditions, or observability tools.
- Session duration and participants if pairing.
- How findings are recorded and linked to risks or defect history.

Do not use real personal data or perform actions with real-world side effects without proper justification and controls. For real payments, notifications, or service bookings, use sandboxes, test data, or authorized environments.

### Executing and adapting

During the session, the tester:

1. Starts with the prepared charter and data.
2. Observes system responses and how users might interpret them.
3. Varies conditions related to hypotheses, such as network speed, roles, action ordering, or boundary data.
4. Upon seeing anomalies, repeats under controlled conditions to determine reproducibility.
5. Tracks impacts on data, state, and related components.
6. Records what was tried, what was learned, and open questions.

Exploration does not mean random actions. Each step should have a reason: checking a risk, verifying a hypothesis, or investigating unclear behavior.

## 9. Note-taking to turn experience into evidence

Manual and exploratory testing can uncover valuable findings that are hard to reproduce if notes are incomplete.

Session notes should include:

- Charter and actual duration.
- Build, environment, configuration, roles, and data.
- Key actions and varied conditions.
- Expected outcomes and observed outcomes.
- Defects, unexpected behavior, evidence, and reproducibility.
- Related risks or defect history.
- Explored areas, unexplored areas, and next questions.

A defect report should state minimal reproduction steps, data, expected result, actual result, frequency, impact, and evidence. If a bug only occurs when two actions happen concurrently, record how concurrency was generated or timestamps so others can retry it.

### Sample session note

```text
SESSION: EXP-BOOKING-04
MISSION: Find double-booking defects when holding and confirming appointments
BUILD / ENVIRONMENT: build-218 / test environment
USER CONTEXT: Receptionist, two concurrent sessions
RISK: Two customers could be confirmed for the same slot
HISTORY: Previous race condition during availability check step
ACTIONS:
  - Open the same slot in two sessions
  - Submit confirmation nearly simultaneously
  - Repeat with one request experiencing a timeout
OBSERVATION:
  - Both responses returned success
  - Two different booking IDs reference the same time slot
EVIDENCE: request IDs, timestamps, booking IDs, database state
RESULT: Defect candidate; reproducibility 3/5 runs
FOLLOW-UP: Check unique constraints and atomicity of the slot hold operation
```

This template illustrates structure. Actual values must come from the test session. Do not record tokens, passwords, or sensitive data in notes.

## 10. From findings to learning and improvement

Every exploratory session should create a feedback loop. After discovering a defect or verifying a hypothesis, the team updates its understanding so future testing is sharper.

### Analyzing root cause and related scope

When a defect is confirmed, investigate:

- Direct conditions triggering the defect.
- Causes in requirements, design, code, data, configuration, or operations.
- Why previous tests missed it.
- Whether other components or flows share the same mechanism.
- What side effects a fix might introduce.

From this analysis, add regression cases where appropriate, update checklists or charters, and link back to risks. If the cause is a recurring defect pattern, look for other places using the same rule or library.

### Recording near misses and process weaknesses

Not only defects that already caused harm are valuable. A near miss caught by controls or reported early by users can reveal weaknesses in design or processes.

For example, the system rejected a duplicate booking thanks to a database constraint, yet the UI still displayed a success message for a few seconds. Final data is unharmed, but users may misunderstand and take further actions. This signals a need to explore both message consistency and conflict handling.

### Updating shared knowledge

Lessons learned can be fed into:

- Automated regression suites when behavior is stable and repeatable.
- Manual testing checklists for scenarios requiring observation.
- Exploratory charters for poorly understood risks.
- Defect pattern catalogs and trigger conditions.
- Risk registers, acceptance criteria, and operational runbooks.

Not every exploratory step needs automation. Certain evaluations of usability, clarity, or new behavior require human observation. Automate checks with clear outcomes, high frequency, and reasonable maintenance cost; keep manual exploration for questions requiring judgment and learning.

## 11. Synthesis example: exploratory testing of an appointment booking workflow

Suppose a platform lets customers book service appointments. Support staff report that customers sometimes see a confirmed appointment that staff cannot find in their list. Usage data shows some users resubmit requests when screens load slowly. Defect history includes a double-booking incident caused by two concurrent requests.

### Synthesizing the three sources

| Source | Information | Question or risk formed |
| --- | --- | --- |
| Users | Users resubmit when no response appears; staff open multiple sessions while handling calls | Does slow response create multiple bookings or display wrong status? |
| Risk | A slot can only be confirmed for one customer; double-booking directly harms service | Can two concurrent requests both be confirmed? |
| Defect history | Past race condition between checking availability and writing the booking | Can the defect be reproduced when two requests check and confirm nearly simultaneously? |

### Exploratory charter

> Explore the booking journey when responses are slow or multiple sessions are open. Try resubmitting requests, concurrent confirmations, refreshing the page, and canceling close to hold expiration. Prioritize detecting duplicate bookings, UI status differing from stored data, or premature confirmation messages before transaction completion. Record request IDs, booking IDs, timestamps, API states, and final data.

### Cases worth trying

1. Two users select the same slot and confirm almost simultaneously.
2. A user resubmits the same request after client timeout when the server already created the booking.
3. One user cancels a booking while another is confirming that same slot.
4. A hold expires at the exact moment a background job releases the slot.
5. A user opens two tabs; one confirms while the other still displays stale state.
6. Confirmation notifications arrive late after the booking was canceled or changed.

### Evaluating findings

If both requests receive success responses while data shows only one booking, investigate which response was wrong and what message the user saw. If data shows two bookings for the same slot, that directly breaks business integrity. If data is correct but UI displays the wrong state, assess the impact on user decisions and likelihood of repeated actions.

The team should reproduce with the same data and conditions, link logs/traces, analyze root cause, update risks, and add regression tests for deduplication. Afterward, extend exploration to rescheduling, cancellation, and other services sharing the same hold mechanism.

## 12. Collaboration among testers, users, and developers

Combining the three sources of insight requires communication across roles:

- **Users or business representatives:** explain goals, context, workflows, impacts, and exception cases.
- **Support and operations staff:** supply feedback, incidents, hard-to-spot symptoms, and real handling procedures.
- **Testers:** connect information to risks, design charters, execute exploration, and preserve evidence.
- **Developers:** explain changes, component boundaries, defect causes, and how to set up reproduction conditions.
- **Product owners or risk managers:** help prioritize and decide which risk levels require action.

In a paired exploratory session, one person can drive while the other observes, takes notes, and asks questions. Roles can swap mid-session. The observer should record both system behavior and how users interpret responses, because a technically accurate UI can still lead users to wrong decisions.

Do not ask users for sensitive data to reproduce defects if synthetic data works. When interviewing or observing, collect only necessary details and follow organizational data protection procedures.

## 13. Avoiding bias when combining information

Testers can be influenced by what they already know. A defect that once caused a major outage can make the team hunt only for similar defects; a request from an influential user can get over-prioritized; an area with no past bugs can be assumed safe.

Ways to reduce bias:

- **Separate evidence from assumptions:** label observed facts, reports, and unverified statements clearly.
- **Look for disconfirming evidence:** if the hypothesis is duplicate booking, also verify deduplication mechanisms working under other conditions.
- **Consider underrepresented groups:** users on older devices, weak connections, keyboard-only navigation, or different accessibility needs.
- **Refresh defect history:** distinguish still-relevant defects from ones eliminated by architectural changes.
- **Do not test only areas with old bugs:** dedicate part of the time to exploring new behaviors, major changes, and rarely used paths.
- **Use multiple sources:** cross-check feedback, operational data, test results, and root-cause analyses.
- **Note sample limits:** a few users or a few sessions do not represent all groups and conditions.

Exploratory testing requires flexibility, yet conclusions must rest on evidence. Where information is insufficient, clearly note what is unknown and propose follow-up checks.

## 14. Evaluating the effectiveness of exploration

Effectiveness should not be measured solely by bug counts or number of cases run. Supporting indicators may include:

- Proportion of high-priority risks that have testing activities and evidence.
- Severe defects found pre-release versus post-release.
- Rate of recurring defects from the same root cause after a fix.
- Time from signal detection to reproduction and scope determination.
- Proportion of post-session actions completed and verified.
- Coverage across important user groups, platforms, and conditions.
- Note quality: can someone else reproduce or continue the exploration?

These indicators must be read with trends and context. A rise in detected defects may reflect better testing or less stable product quality. A drop in production bugs may mean a better product, or simply fewer users or less reporting.

## 15. Checklist for combining the three sources of insight

- [ ] User journeys and goals are described using real examples or observations.
- [ ] Feedback, usage data, and reports are separated from assumptions.
- [ ] Risks are assessed by likelihood, impact, exposure, and detectability/recoverability.
- [ ] Defect history is reviewed by root cause, trigger conditions, and related scope.
- [ ] Recent changes and areas without defect history are also considered.
- [ ] Insights from all three sources have been turned into testable hypotheses.
- [ ] The charter states mission, scope, user context, risks, and evidence.
- [ ] The session has suitable data, environment, and observability.
- [ ] Findings are recorded with reproduction conditions, impact, and evidence.
- [ ] Lessons learned feed into regression tests, checklists, charters, or risk records as appropriate.
- [ ] Limitations, assumptions, and unresolved questions are documented clearly.

## 16. Key takeaways

- User knowledge shows what matters in real-world work and usage context.
- Risk analysis prioritizes scenarios by likelihood, impact, exposure, and uncertainty.
- Defect history reveals root-cause patterns, triggers, and areas prone to recurring issues.
- Combining all three sources yields focused journeys and exploratory hypotheses.
- Distinguish observations, reports, aggregate data, and assumptions; check relevance and currency.
- Use charters to guide sessions while adapting to what is observed.
- Document conditions, data, states, and evidence well enough for others to reproduce.
- Convert lessons into regression tests, checklists, charters, and risk updates where appropriate.
- Avoid bias by seeking disconfirming evidence, considering diverse user groups, and stating limitations.

## Self-check questions

1. What different questions do user knowledge, risk, and defect history answer?
2. Why should a single piece of user feedback be cross-checked against other data or observations?
3. Turn a user complaint or observation into a testable hypothesis with conditions, outcomes, and evidence.
4. A past defect occurred because a retry caused duplicate side effects. Which other flows or conditions would you explore next?
5. Build a table combining the three information sources for a product journey you know and explain the priority order.
6. Should an area with zero past defects be considered low risk? What additional information is needed?
7. Write an exploratory charter stating mission, scope, user context, risks, and evidence to record.
8. After uncovering a defect in an exploratory session, what should the team do so the lesson is reused in future testing?
