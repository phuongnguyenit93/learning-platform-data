# Recording Hypotheses, Actions, Evidence, and Findings

## 1. Why take notes in manual and exploratory testing?

Manual and exploratory testing generate substantial information while a tester interacts with the product: hypotheses about behavior, questions needing answers, data used, actions performed, observed states, collected evidence, and unexpected discoveries. Recording only “tested” or “no bugs found” makes it hard for the team to reconstruct what was done, assess coverage, investigate findings, and decide next steps.

Good note-taking turns flexible exploration into an explainable, learnable process. Others can understand why a testing direction was chosen, which conditions were tried, what results were observed, where evidence lives, and which questions remain unanswered. Notes also prevent duplicated effort, support defect reporting, and convert individual insight into shared knowledge.

Within **VALIDATION_TESTING_STRATEGY**, notes must preserve the link among hypotheses, actions, evidence, and findings. Content should be detailed enough to support quality decisions without turning every exploratory session into a rigid script. The goal is to capture progression and key reasoning while letting the tester adapt to what is observed.

A valuable record usually answers five questions:

1. **Why test?** Which hypothesis, question, risk, or goal led to this activity?
2. **Under what conditions?** What were the version, environment, data, accounts, and initial state?
3. **What was done?** Which key actions or experiments were executed and in what order?
4. **What was observed?** What were the actual outcomes, evidence, and deviations from expectations?
5. **What next?** Which findings need bug reports, which questions need investigation, and which risks remain unconfirmed?

## 2. Distinguishing hypotheses, questions, actions, observations, and findings

These concepts are related but should not be lumped together into vague notes.

| Element | Meaning | Example |
|---|---|---|
| Hypothesis | A testable statement about how the system behaves or where a defect might exist | “If the login session expires while saving a form, the app might lose user-entered content.” |
| Exploratory question | What the tester wants to learn when lacking enough basis for a concrete hypothesis | “How does the app behave when the network drops right after the user clicks Save?” |
| Action | Interaction or condition variation performed | Enter data, wait for session expiration, disconnect network, click Save, and reconnect |
| Observation | What is actually seen or measured, not yet necessarily a defect | Save button turns into a loading state with no message for 8 seconds |
| Finding | Conclusion or notable issue drawn from observations and evidence | Form content is lost after session expiration even though UI reports save succeeded |
| Assumption | Something treated as true but not yet verified | Users can resume their session within 15 minutes after network recovery |
| Evidence | Artifacts supporting an observation or conclusion | Screen recording, screenshots, sanitized logs, request IDs, and before/after data |

A hypothesis is not a result. Testers must note whether a hypothesis was supported, refuted, or left inconclusive. Nor is an unusual observation automatically a product defect; it could stem from environment, data, configuration, actions, or unclear expectations.

For example, “the app froze” is too imprecise. A more useful note is: “After selecting Save with the network disconnected, the screen did not respond to input for 8 seconds; after reconnecting, form contents disappeared. Session video 04:12–04:28 and correlation ID `req-7f2a` are attached.” The latter separates observation from root-cause conclusion.

## 3. Preparing the session and defining goals

### 3.1. Defining goals and scope

Before the session, state the feature or journey to explore, target users, version, in-scope boundaries, and untested areas. Goals should aim at meaningful questions, such as verifying data recovery on disconnect or checking where users could bypass authorization checks.

Avoid overly broad goals like “test the whole app”. Specific goals help select data, tools, duration, and recording detail. If a new high-risk direction emerges, the tester may adjust scope but must record the reason and impact on the original goal.

### 3.2. Writing testable hypotheses

A useful hypothesis states the trigger condition, suspected behavior, and observable signal. You can use the template:

> When **[condition or event]**, if **[actor/action]**, the system may **[suspected behavior]**, leading to **[impact]**. I will test by **[action/data]** and observe **[signal]**.

Example:

> When a user submits a form twice due to slow response, the system may create two identical records. I will send two nearly concurrent requests with the same data and observe the number of stored records and response codes.

Not every exploratory session must start with a finished hypothesis. For new features or unclear requirements, you can begin with open questions and then form hypotheses from observations.

### 3.3. Creating a session charter

A charter describes exploration direction without dictating every step beforehand. A short charter can include:

- **Goal:** what to learn or which risk to check.
- **Scope:** features, flows, roles, or components involved.
- **Hypotheses/questions:** guiding statements or questions.
- **Conditions:** version, environment, data, accounts, and dependencies.
- **Boundaries:** prohibited actions, disallowed data, or time limits.
- **Completion criteria:** session exit conditions or immediate escalation triggers.

A charter is a starting point. If evidence points to a sensible new direction, the tester can pivot and record that decision.

### 3.4. Recording initial conditions

Environment details directly affect reproducibility. Record:

- Application version, build/commit, or release tag.
- Environment, URL, or internal system identifier per policy.
- OS, browser, device, screen resolution, or client version if relevant.
- Configuration, feature flags, language, time zone, and network status.
- Test roles/accounts and required permissions; do not record passwords or tokens.
- Input data, initial data state, and how data was created.
- Dependent services, sandboxes, mocks, or containers in use.
- Start timestamp and any special conditions.

You do not need to duplicate every environment detail in every note if there is a session ID or link to an environment profile. However, the record must suffice for others to know the conditions under which the session ran.

## 4. Recording actions during exploration

### 4.1. Recording meaningful steps

Record actions that change state or help test a hypothesis. Each step should note the action, data or conditions used, and observed outcome. There is no need to log every meaningless click; capture enough for others to reproduce key paths.

Example:

| Timestamp | Action / condition | Observation |
|---|---|---|
| 09:12:03 | Log in with account having profile edit permission | Login succeeds; profile page displays |
| 09:13:10 | Edit address field and leave form open | New data displays in form |
| 09:13:40 | Disconnect network in network simulator | Network indicator switches to offline |
| 09:13:44 | Click Save | Button switches to processing state; no error message |
| 09:13:52 | Reconnect network and reload profile | Old address remains saved; new content is lost |

This table separates actions from outcomes. Readers can pinpoint which step caused the anomalous state and which network condition needs to be recreated.

### 4.2. Recording data and state

For data affecting outcomes, record representative values or safe identifiers. Note state before and after actions, such as record counts, order status, mock balances, or account permissions.

Do not include personal data, secrets, or credentials in notes unless necessary. Substitute synthetic data, masked values, or approved reference IDs. Before sharing evidence, inspect screenshots, videos, logs, and URLs to strip sensitive information.

### 4.3. Recording timing and sequence

Timing is critical for timeouts, race conditions, session expirations, retries, and asynchronous events. Record timestamps or relative ordering when needed; standardize on a time zone or UTC when multiple systems participate.

If two actions occur nearly concurrently, state how concurrency was generated, the delay between them, and the tools used. Avoid vague phrasing like “clicked almost at the same time” when a more exact reproduction method can be provided.

### 4.4. Recording pivots in exploration direction

During exploratory testing, new observations can change testing direction. Record:

- Which observation led to a new question.
- How the initial hypothesis was adjusted.
- Why a testing branch was dropped or paused.
- What new risk was discovered.
- Which parts of the original charter remain incomplete.

This helps reviewers understand the reasoning rather than seeing only disconnected actions.

## 5. Collecting and managing evidence

### 5.1. Choosing appropriate evidence types

Not every finding requires the same artifact type. Choose evidence that directly supports the question under test.

| Evidence type | Useful when | Notes |
|---|---|---|
| Screenshot | UI state, messages, layout, or displayed data | Keep necessary context; mask sensitive info |
| Video / screen recording | Sequence-dependent bugs, state transitions, or hard-to-describe actions | Note timestamps in video; avoid recording audio or screen areas outside scope |
| Application logs | Processing errors, exceptions, internal state, and diagnostic info | Remove secrets, tokens, personal data; keep timestamps and correlation IDs |
| Network trace / request-response | API errors, headers, payloads, status codes, and response times | Sanitize credentials and sensitive data before sharing |
| Metrics / traces | Performance, timeouts, dependencies, and distributed behavior | Note time window, environment, and correlation IDs |
| Before/after data | Data discrepancies, data loss, duplicate transactions, or inconsistent states | Use test records; describe how comparison was done |
| Action log | Reproducing manual or exploratory flows | State conditions, data, results, and tried branches |
| Discussion / review notes | Clarifying requirements or confirming conclusions with specialists | Record participants, date, and decisions; avoid treating unconfirmed notes as commitments |

### 5.2. Evidence must carry context

A screenshot showing only an error message may not suffice without version, prior steps, or data state. A log with a stack trace lacking timestamps and correlation IDs can be hard to match to a request. Evidence should link to the session ID, hypothesis, action, and finding.

Artifacts can follow an easy-to-find naming convention, for example:

```text
EXP-2026-041/
  notes.md
  evidence/
    step-05-save-timeout.png
    step-05-network-trace.txt
    step-06-record-state.json
  findings/
    FIND-02-session-data-loss.md
```

This is an illustrative structure. Use your organization's repositories and naming conventions; do not create uncontrolled copies of sensitive data.

### 5.3. Ensuring integrity and traceability

Record the artifact's origin, timestamp, creator or tool, related version, and link to the exploratory session. If an artifact is cropped, blurred, or converted, note that processing so viewers understand its limits. Do not alter content in ways that change the meaning of evidence.

For evidence critical to release decisions, store it in a system with proper access controls and history. Set retention periods per policy, avoiding keeping personal data or risky test data indefinitely.

### 5.4. Avoiding over-collection

Collect only what is needed to reproduce, confirm, and investigate. Long videos may capture out-of-scope data; full logs may contain tokens; HAR files may store cookies and auth headers. Before sharing, review and strip unnecessary data. Use test accounts and synthetic data whenever possible.

## 6. Recording and classifying findings

### 6.1. Separating observations from conclusions

Write down what was observed first, then state interpretations. For example:

- **Observation:** after clicking “Save”, UI displays “Saved”; upon page reload, the old value reappears.
- **Interpretation to verify:** the UI might display success before the server confirms data persistence.
- **Finding:** displayed state is inconsistent with stored data; need to investigate trigger conditions and impact.

This distinction prevents reporting unproven causes as facts. Root cause usually requires further analysis by developers or specialists.

### 6.2. Classifying findings

An exploratory session can produce several types of findings:

- **Defect/bug:** observed behavior violates agreed requirements, contracts, or expectations.
- **Anomaly:** unusual behavior needing further investigation, not yet enough basis to conclude it is a defect.
- **Risk:** a scenario that could cause consequences without an error event yet observed.
- **Requirement question:** unclear requirement or business rule needing confirmation by an authorized owner.
- **Usability observation:** difficulty, confusion, or friction users may encounter.
- **Improvement opportunity:** enhancement suggestion beyond current defect criteria.
- **Environment issue:** failure caused by environment, data, configuration, or test dependencies.

Do not lump every observation into the bug list. Proper classification routes issues to the right owner and avoids skewing quality metrics.

### 6.3. Assessing severity and priority

When a finding is likely a defect, assess impact on users, data, security, business, frequency, blast radius, and recoverability. Distinguish:

- **Severity:** consequence of the defect for the system or users.
- **Priority:** urgency and fix order given release context, resources, and goals.

A defect may have high severity yet occur only under rare conditions; it still must be evaluated per risk policy. A minor UI bug may have high priority if it affects an important event or customer. Do not let the reporter unilaterally set every priority level.

### 6.4. When to file a bug report?

Create a bug report when there is enough information for others to understand the issue and begin reproducing or investigating it. If insufficient, log an anomaly or question and state what information is missing. For severe security, data, or safety issues, use dedicated reporting workflows and approved channels; do not put sensitive exploit details in public places.

## 7. Writing actionable findings

A good finding is concise yet context-rich. A usable structure:

1. **Title:** describes symptom and prominent condition.
2. **Environment:** version, build, device, browser, and relevant configuration.
3. **Initial conditions:** account/role, data, and pre-action state.
4. **Reproduction steps:** clear action sequence, required data, and timing if important.
5. **Expected result:** basis from confirmed requirements, contracts, or rules.
6. **Actual result:** what was observed, without guessing root cause.
7. **Frequency:** always, intermittent, once only, or undetermined; include trial counts.
8. **Impact:** users, data, business, security, and recoverability.
9. **Evidence:** screenshots, videos, sanitized logs, request IDs, or exploratory session link.
10. **Links:** related requirements, risks, test conditions, exploratory session, and related defects.

Weak title example: “Profile save bug”.

Clearer example: “Profile shows save success message but data is not updated when network recovers after timeout”. The title communicates both behavior and condition to guide investigation.

Do not put all speculation inside actual results. You can add an “initial assessment” or “questions to investigate” section to separate it from evidence.

## 8. Organizing exploratory sessions over time

### 8.1. Session-based test management

Session-based test management (SBTM) organizes exploratory testing into sessions with goals, durations, notes, and debriefs. A session typically includes:

- **Charter:** exploration goal and scope.
- **Timebox:** focused period, e.g., 60–90 minutes depending on complexity.
- **Session notes:** hypotheses, actions, observations, questions, and tried branches.
- **Evidence:** artifacts supporting findings.
- **Findings:** defects, anomalies, risks, and questions uncovered.
- **Debrief:** brief discussion on outcomes, coverage, and next steps.

A timebox keeps focus and simplifies effort allocation. It is not a rigid limit forcing an immediate halt while severe risks remain; if continuation is needed, note the reason and agree on the next session.

### 8.2. Time allocation and progress tracking

Within a session, allocate most time to exploration, part to capturing evidence and analysis, and the end to wrap-up/debrief. Proportions depend on context; do not spend so much time writing notes that exploration disappears, nor interact without saving results.

Clearly state which parts of the charter were completed, which were not executed, which directions were blocked, and why. If pivoting to a higher-risk direction, state what caused the priority change.

### 8.3. Post-session debrief

A debrief is a short discussion between the tester and stakeholders to check note quality and align on next steps. Questions to ask:

- How far was the original goal tested?
- Which hypotheses were supported, refuted, or left open?
- Which findings need immediate bug reports or escalation?
- Is evidence sufficient for others to reproduce?
- Are there environment or data limits affecting conclusions?
- Do we need more testing, requirement clarification, or technical analysis?
- Which risks should be updated in the quality record?

Debriefing is not for evaluating individuals by bug counts. Its purpose is improving information quality and cross-role learning.

## 9. Practical example: exploring form saving on connection loss

### 9.1. Charter and hypothesis

**Goal:** investigate whether users lose data when saving a form under unstable network conditions.

**Hypothesis:** if the network drops after the client sends the request but before receiving the response, the user may not know whether data was saved; retrying may create duplicate records or overwrite newer data.

**Conditions:** build `web-2.8.1`, staging environment, test account with edit permission, synthetic form data, and network simulation tool.

### 9.2. Action and observation notes

| Step | Action | Observation |
|---|---|---|
| 1 | Open test record and note initial values | Record ID `FORM-TEST-17`, status `draft` |
| 2 | Edit address field and click Save | Button turns to `Saving`; request sent |
| 3 | Disconnect network right after request is sent | Browser reports offline; no response received |
| 4 | Wait 5 seconds then reconnect | UI still shows new value in page memory |
| 5 | Reload record from server | Old value appears; status remains `draft` |
| 6 | Re-enter value and click Save on stable network | UI reports success; reload shows new value |

### 9.3. Evidence and findings

- Session video captures network disconnect timing and reload action.
- Network trace stripped of cookies and tokens shows the first request received no response.
- Server logs by correlation ID confirm the first request timed out before completing the database write.
- Before/after data shows the first attempt did not update, while the second attempt updated successfully.

**Finding:** users receive no clear guidance on save status when the response is lost; new data may live only in UI memory and vanish upon reload. Further investigation is needed on whether cases where the server committed successfully yet the response was lost create unclear state or duplicate transactions.

This finding should link to data-saving requirements, data-loss risks, and timeout/retry test conditions. Do not conclude root cause from video alone; logs and data comparison provide complementary evidence.

## 10. Exploratory testing session note template

The following template can be used in test management tools or team docs:

```markdown
# Session EXP-YYYY-NNN

## Session Info
- Tester:
- Date/time and time zone:
- Product/feature:
- Build/commit:
- Environment/device/browser:
- Test account/role (no credentials):
- Charter:
- Timebox:

## Goals and Hypotheses
- Goal:
- Hypotheses/questions:
- Related risks:
- Completion conditions:

## Initial Conditions
- Data and state:
- Config/feature flags:
- Dependencies and network state:
- Constraints or assumptions:

## Action Log
| Timestamp | Action/data | Observation | Evidence |
|---|---|---|---|
| | | | |

## Findings
- ID/title:
- Type: defect / anomaly / risk / question / usability / environment
- Expected result:
- Actual result:
- Frequency and reproducibility:
- Impact/proposed severity:
- Requirement/risk links:
- Artifacts:

## Session Results
- Hypotheses supported/refuted/inconclusive:
- Charter completed:
- Untested areas and reasons:
- Open questions:
- Next actions, owner, and due date:
```

Adapt the template to the team's tools and policies. Do not fill in irrelevant fields; if critical info is missing, note it as unavailable rather than guessing.

## 11. Bug report template from exploratory findings

```markdown
## Title
[Symptom] when [trigger condition]

## Environment
- Build/commit:
- Environment:
- Device/browser:
- Test account/role:

## Initial Conditions
- Data state:
- Config/dependencies:

## Reproduction Steps
1.
2.
3.

## Expected Result

## Actual Result

## Frequency
- Attempts:
- Occurrences:
- Influencing conditions:

## Impact
- Users/business/data:
- Proposed severity:
- Related risks:

## Evidence
- Screenshots/video:
- Sanitized logs/traces:
- Correlation ID:
- Session ID:

## Questions or Assessments to Investigate
```

A bug report should contain enough detail for someone else to start investigating without asking basic setup questions. If a defect does not reproduce consistently, state observed probability and possible influencing factors.

## 12. Note quality and avoiding bias

### 12.1. Write objectively and specifically

Prefer describing observable behavior over subjective judgments. “API responded after 4.2 seconds” is more useful than “API is very slow” when measurement tools are available. “Viewer role account received HTTP 200 when calling profile edit endpoint” is more specific than “permissions are broken”.

### 12.2. Record negative results too

Finding zero defects in a session does not prove a feature is defect-free. Record the scope, conditions, and boundaries tried. For example: “In 45 minutes, tested 12 cases including timeout, sequential retry, and disconnect before send; have not yet tested concurrent retries or server commit with lost response.” This is far more informative than “PASS”.

### 12.3. Avoid delaying note-taking too long

Capture key points during execution or right after each exploration branch. Memory easily drops sequences, timing, data, and incidental conditions. Brief jottings during execution can be refined right after the session.

### 12.4. Separate facts from inference

Clearly mark what comes from logs/observations, what is a hypothesis, and what has been confirmed by developers or requirement owners. Do not assign root cause without sufficient analytical basis.

### 12.5. Preserve links and history

Use stable session IDs, finding IDs, requirement IDs, risk IDs, and test case IDs. When a finding becomes a bug, maintain the link between the bug and the original exploratory session. When fixed, link the post-fix verification run rather than overwriting the original result.

### 12.6. Protect data and users

Do not record passwords, tokens, secret keys, or unnecessary personal data. For security bugs, use approved reporting processes and restrict recipients. Videos, screenshots, HAR files, and logs must be inspected before uploading to work tracking tools.

## 13. Using notes to improve the testing strategy

Notes do not serve only the current session's bug reports. Aggregating across sessions lets the team spot:

- Areas with recurring findings or many unclarified assumptions.
- Data types, roles, or states frequently overlooked.
- Environments or dependencies reducing reproducibility.
- Missing automated tests on flows with stable rules.
- New risks to add to the test plan.
- User guides or product copy confusing users.
- Gaps between acceptance criteria and actual behavior.

After each cycle, group findings by component, confirmed cause, risk type, severity, and detection stage. Avoid merely counting bugs; a session uncovering many trivial bugs is not necessarily more valuable than one confirming a severe risk is controlled.

Aggregated findings can drive updates to charters, test data, environments, regression suites, quality goals, or refinement processes. Every improvement action needs an owner and post-implementation review.

## 14. Common mistakes

- **Writing only “tested” or “no bugs”:** reveals nothing about scope, conditions, or evidence.
- **Blending hypotheses with conclusions:** causes readers to treat speculation as confirmed fact.
- **Recording actions without data/state:** others cannot reproduce under the same conditions.
- **Taking only error screenshots without prior steps:** lacks sequence and trigger conditions.
- **Collecting unsanitized logs/videos:** can expose tokens, cookies, or personal data.
- **Logging every tiny click:** creates bloated notes where important details are hard to find.
- **Omitting skipped branches:** readers mistakenly think the entire charter was completed.
- **Marking every anomaly as a bug:** clutters the backlog and obscures requirement questions or environment issues.
- **Failing to record negative results:** loses record of hypotheses tested but unsupported.
- **Dropping links after filing a bug:** loses exploratory context and original evidence.
- **Judging testers by bug count:** encourages quantity over finding quality and insight.
- **Skipping debrief:** unanswered questions and next actions never get aligned or assigned owners.

## 15. Exploratory session note-taking checklist

### Before the session

- [ ] Exploration goal and scope are defined.
- [ ] Charter or guiding questions are sufficiently clear.
- [ ] Testable hypotheses or investigation questions are recorded.
- [ ] Version, environment, device, and initial data are recorded.
- [ ] Test accounts and permissions fit; no real credentials in notes.
- [ ] Safety limits, data boundaries, and duration are agreed.

### During the session

- [ ] Key actions and data are recorded in sequence.
- [ ] Observations are separated from inferences.
- [ ] Timestamps, states, and network conditions are recorded where relevant.
- [ ] Evidence is linked to the corresponding step or finding.
- [ ] Hypotheses are marked supported, refuted, or inconclusive.
- [ ] Pivots in exploration direction have a rationale and are recorded.
- [ ] Sensitive data is avoided or sanitized.

### After the session

- [ ] Findings are properly classified: bug, anomaly, risk, question, usability, or environment.
- [ ] Bug reports include reproduction steps, expected/actual results, environment, and evidence.
- [ ] Impact and severity are described with justification.
- [ ] Related requirements, risks, and test conditions are linked.
- [ ] Completed charter parts and untested areas are clearly stated.
- [ ] Debrief defines next actions, owners, and deadlines.
- [ ] Artifacts are stored in the proper place with appropriate access controls and retention.

## Conclusion

Recording hypotheses, actions, evidence, and findings enables manual and exploratory testing to produce knowledge that is reconstructible, verifiable, and reusable. A good session clearly states goals, conditions, hypotheses or questions; records key actions alongside objective observations; collects contextual evidence; classifies findings; and defines next actions. Maintaining links to requirements, risks, and regression tests turns exploratory outcomes into valuable inputs for testing strategy and quality decisions.
