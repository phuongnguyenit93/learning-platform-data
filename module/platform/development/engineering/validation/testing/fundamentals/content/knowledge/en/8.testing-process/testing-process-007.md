# Executing Tests, Recording Results, and Collecting Evidence

## Learning Objectives

After this lesson, learners can:

1. Prepare data, environments, versions, and entry conditions before running a test case.
2. Execute steps accurately, compare actual results against expected results, and record evidence-backed statuses.
3. Collect appropriate evidence from user interfaces, APIs, logs, databases, and test tools.
4. Write result and defect reports with enough detail for others to understand, reproduce, and investigate.
5. Distinguish retesting from regression testing, handle blocked or flaky runs, and summarize execution status honestly.

## 1. How Does Test Execution Produce Evidence?

Designing a test case only describes **what needs to be checked**: preconditions, data, actions, and expected results. Test execution is the process of running that case in a defined environment, performing the actions, and observing what the system actually does.

For example, a library has a book-borrowing feature. Confirmed rules for this illustrative scenario:

- A title has one copy available for loan.
- The member has an active account and has not exceeded their borrowing limit.
- When borrowing succeeds, the system creates exactly one loan record linking the member and book copy, and transitions the copy to `ON_LOAN`.
- Once a copy is borrowed, subsequent requests must be rejected without creating a new loan record.
- If the same request is resent with the same identifier, the system creates no duplicate loan record.

A test case might state: "Member A borrows book copy B when B is available." During execution, however, the tester must verify both the on-screen message and the loan record plus book-copy state on the backend. Seeing "Borrow successful" alone does not prove the transaction was persisted properly.

~~~mermaid
flowchart TD
    A["Select test case and objective"] --> B["Check entry criteria"]
    B --> C{"Data and environment ready?"}
    C -->|"No"| D["Record BLOCKED, state reason"]
    C -->|"Yes"| E["Execute each step"]
    E --> F["Observe actual results"]
    F --> G["Collect evidence"]
    G --> H["Compare with expected result"]
    H --> I{"Sufficient basis for verdict?"}
    I -->|"Matches"| J["PASS"]
    I -->|"Discrepancy"| K["FAIL and create/link defect"]
    I -->|"Insufficient"| L["INCONCLUSIVE or investigate further"]
    J --> M["Summarize and trace"]
    K --> M
    L --> M
    D --> M
~~~

This workflow can iterate. If a step reveals misconfigured test data, the tester must restore preconditions and re-run. If an ambiguity emerges in requirements, clarify the oracle before judging `PASS` or `FAIL`.

## 2. Distinguishing Test Case, Test Run, and Test Result

These three concepts are often conflated:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Test case** | Reusable description of objective, preconditions, data, steps, and expected results. | `TC-LIB-01`: successfully borrow an available book copy. |
| **Test run / test execution** | One execution of a test case in a specific environment and dataset. | Running `TC-LIB-01` on staging, build 2.4.1, at 10:15. |
| **Test result** | Status and observed outcome of that run. | `PASS`; loan record `L-9001` exists and book copy moved to `ON_LOAN`. |

A single test case may run repeatedly across builds or environments. Consequently, results must attach to a **specific run**, never editing a test case to turn actual behavior into the expected result.

For instance, `TC-LIB-01` might `PASS` on build 2.4.1 yet `FAIL` on build 2.4.2. Both records hold historical value. Storing only the latest result loses track of when a regression appeared.

## 3. Preparing Before Running

A reliable run starts by confirming input conditions. Sloppy setup can manufacture false bugs, irreproducible results, or polluted data affecting later runs.

### 3.1. Confirming Scope and Criteria

First, verify:

- Which requirement, rule, or risk the test case serves.
- Which application version and components are in scope.
- Which conditions must hold before starting.
- Which document or source provides expected results.
- Where to observe to prove outcomes: UI, API, loan record, book copy status, or logs.
- What constitutes `PASS`, `FAIL`, `BLOCKED`, or inconclusive.

If a requirement states "borrow quickly" with no time threshold, the tester cannot invent a number and treat it as approved criteria. Ask the product owner to specify metrics and acceptance thresholds.

### 3.2. Checking Environment and Versions

Record details that can influence results:

| Info Group | Examples to Record |
| --- | --- |
| Application | Service name, version or build number, commit/release identifier if available. |
| Environment | Local, test, staging; environment address per internal convention. |
| Dependencies | API versions, catalog service, member service, database, or related queues. |
| Device and browser | OS, device model, browser, and version when they affect outcomes. |
| Configuration | Feature flags, borrowing limits, timezone, integration config, or simulated data. |
| Timestamp | Date, time, and timezone; especially critical for due dates, expirations, and scheduled jobs. |

Never write vaguely "tested on staging" when multiple builds or configurations coexist. When a defect occurs only on one API version or browser, environment metadata narrows it down quickly.

### 3.3. Preparing and Isolating Data

For the book-borrowing scenario, pre-run data for `TC-LIB-01` may include:

| Entity | State to Prepare |
| --- | --- |
| Member A | Active account, able to log in, below borrowing limit. |
| Book copy B | Available for loan, not attached to any active loan. |
| Member A's loans | No existing loan for copy B. |
| Environment | Member, catalog, and loan services reachable. |

Before starting, verify true state from an authorized data source. Do not rely solely on a UI page that might serve cached data.

After running, decide how to clean up or revert data. If business history cannot be deleted, use dedicated test accounts and book copies, or an approved reset process. Do not arbitrarily alter database rows directly if it breaks audit trails or consistency.

**Key principle:** every run needs sufficiently isolated data so outcomes aren't skewed by earlier runs. For concurrency tests, record exact copy counts and request counts; prevent unexpected background jobs from altering data mid-run.

### 3.4. Verifying Entry Criteria

Entry criteria are the conditions required before starting a testing activity. Examples:

- Correct build deployed and reachable.
- Required dependent services running.
- Test accounts and data prepared.
- Rules and expected results clear enough.
- Evidence-collection tools working.
- No deployments or maintenance altering the environment mid-run.

If essential entry conditions fail, record `BLOCKED` with the specific cause. Never run against a different environment and attribute those results to the requested build.

## 4. Controlled Test Execution

### 4.1. Re-Reading the Test Case Before Acting

Before each run:

1. Verify test case ID and version.
2. Read the objective and rule under test.
3. Check preconditions and actual data.
4. Confirm environment, build, and account.
5. Prepare observation points and evidence storage.
6. Follow the exact sequence described; record any deviation from the planned steps.

If the runner has to guess a step, the test case may lack clarity. Log the ambiguity and propose updates after confirming with the requirement owner; never silently change expectations mid-run.

### 4.2. Recording Step-by-Step and Actual Results

Example `TC-LIB-01`:

| Field | Content |
| --- | --- |
| Objective | Verify an eligible member can borrow an available book copy. |
| Preconditions | A logged in; A below limit; B is `AVAILABLE`; no active loan for B. |
| Step 1 | Open details page for book copy B. |
| Expected 1 | Page shows B is available for loan. |
| Actual 1 | Record observed status and screenshot/evidence. |
| Step 2 | Select Borrow and confirm action. |
| Expected 2 | System returns confirmation and loan ID. |
| Actual 2 | Record message, returned ID, timestamp, and API response if available. |
| Step 3 | Open loan records and check book copy status. |
| Expected 3 | Exactly one loan links A and B; B transitions to `ON_LOAN`. |
| Actual 3 | Verify data against authoritative source. |

Do not write actual results as "as expected" without describing what was observed. Good notes let others see why the runner marked `PASS`.

### 4.3. Distinguishing Observations from Inferences

Example:

- **Observed:** screen shows "Borrow successful" and loan ID `L-9001`.
- **Observed:** API returns loan ID `L-9001`, status `CONFIRMED`.
- **Observed:** authorized data source shows one loan `L-9001` linking Member A and Copy B.
- **Evidence-based inference:** `TC-LIB-01` criteria are satisfied.

With only the first observation, you cannot conclude data was persisted accurately. In reports, distinguish "observed" from "inferred" to avoid treating hypotheses as facts.

## 5. Choosing the Right Result Status

Status labels may vary across test management tools, but meanings must stay consistent across the team.

| Status | When to Use | Example |
| --- | --- | --- |
| **PASS** | Ran under valid conditions; actual matches all required criteria with proper evidence. | Exactly one loan exists, copy is `ON_LOAN`, data matches. |
| **FAIL** | Verified discrepancy between actual and expected results. | UI reports success but no loan record saved. |
| **BLOCKED** | Unable to execute or evaluate due to missing essential prerequisites. | Test environment login service is down. |
| **NOT RUN** | Test case has not been executed yet. | Planned case waiting its turn in schedule. |
| **INCONCLUSIVE** | Ran, but evidence is insufficient to decide `PASS` or `FAIL`. | Logs lost; cannot tell if request committed. |
| **SKIPPED** | Intentionally omitted per documented decision. | Case applies only to a device out of current release scope. |

Never use `BLOCKED` instead of `FAIL` when faulty behavior has already been observed. For example, if the API returns success yet database state holds duplicate loans, that is `FAIL`; difficulty pulling extra logs doesn't erase the observed discrepancy.

Likewise, never mark `PASS` to polish reports when a case didn't run or only part of the criteria was checked. If a case has multiple criteria and only some were observed, record the unchecked parts and follow team status rules.

## 6. Collecting Test Evidence

**Test evidence** consists of data, artifacts, or records supporting execution evaluation. Evidence answers: what happened, in which environment, with what data, at what time, and why the conclusion was drawn.

### 6.1. Common Evidence Types

| Evidence Type | Usually Verifies | Limitations to Remember |
| --- | --- | --- |
| Screenshots | Content, UI state, and user-facing messages. | Does not prove backend data saved properly. |
| Screen recordings | Action sequence and UI behavior over time. | Hard to inspect request payloads or persisted state; record timestamps. |
| API request / response | Submitted payload, response, status codes, correlation IDs. | A 200 response doesn't always guarantee durable persistence. |
| Application logs | Execution branches, errors, warnings, correlation IDs. | Logs can be incomplete, delayed, or miss overall state. |
| Authorized data queries | Post-action records, statuses, and relationships. | Must use authoritative source and proper read timing. |
| Automation tool logs | Executed steps, assertions, errors, duration. | Assertions only have value if checking the right conditions. |
| Traces / metrics | Cross-service paths, latency, component errors. | May require matching with request IDs and business data. |

Not every test needs every artifact. Pick evidence matching the claim to prove. To verify a displayed alert, a screenshot may suffice. To prove no duplicate loan was created, inspect data persistence or an equivalent verification mechanism.

### 6.2. A Minimum Evidence Package

For runs with important outcomes, an evidence package typically contains:

1. **Run identification:** run ID, test case ID, human runner or automated agent.
2. **Timing:** start/end timestamps, timezone or time standard.
3. **Environment:** build, config, device/browser, and related services.
4. **Data:** test data identifiers, verified preconditions, and input values.
5. **Outcome:** expected result, actual result, and final status.
6. **Artifacts:** screenshots, logs, requests/responses, traces, or data-source references.
7. **Links:** related requirements, rules, defects, or prior runs.

Evidence filenames should follow searchable conventions, e.g., test case ID, run ID, timestamp, and artifact type. Never reuse generic names like `screenshot-final.png` across runs, as files get overwritten or mixed up.

### 6.3. Preserving Evidence Context and Integrity

- Capture evidence close to execution time; avoid retaking screenshots after state changes.
- Do not crop out context needed to understand defects. When masking data, keep technical context while stripping sensitive parts.
- Keep screenshots, requests, logs, and run IDs linked so investigators can piece together one run.
- Do not alter logs or images in ways that distort meaning. If creating a redacted copy, keep the raw original in policy-controlled storage and label the redacted copy.
- Record data source and retrieval timestamp; an image lacking environment or time is hard to use.
- Store evidence only in authorized locations; never put passwords, tokens, cookies, access keys, or unnecessary personal data in reports.

Before sharing logs or screenshots with other teams, scrub credentials, personal details, and out-of-scope real data. Evidence must enable investigation while containing only necessary info.

## 7. Comparing Expected Results and Actual Results

A run is evaluated by comparing **expected result** against **actual result** at the right observation points.

Example for `TC-LIB-02`: book copy B is `ON_LOAN`, member C requests to borrow it.

| Checkpoint | Expected | Hypothetical Actual | Assessment |
| --- | --- | --- | --- |
| API response | Reject because copy is unavailable | API returns cannot-borrow error | Matches if code/reason follow contract |
| New loan record | No new loan created | No new loan exists | Matches |
| Copy status | Remains `ON_LOAN` | Remains `ON_LOAN` | Matches |
| UI message | Explains copy is currently on loan | Displays "Cannot borrow book" | May mismatch if criteria require specific wording |

If acceptance criteria only require informing the user the action failed, a generic message may pass. If criteria mandate a specific reason, a generic message is a discrepancy. Testers must not relax criteria after seeing the output.

### 7.1. Check Every Assertion, Not Just the Final Step

A test case can contain multiple assertions:

- Response has expected status.
- Loan ID matches valid format.
- Loan links right member and book copy.
- Book copy transitions to right status.
- No second loan is created.

If only the first assertion passes, never mark the entire case `PASS` when remaining checks haven't run. Automated tools sometimes abort at the first failing assertion; reports must note which later steps never ran.

### 7.2. Separating Product Defects from Run Errors

A run can fail due to:

- **Product defect:** wrong logic, inconsistent data, contract-violating response.
- **Environment issue:** test service down, wrong config, or shared data mutated externally.
- **Operator error:** runner entered wrong data or skipped steps.
- **Tool issue:** broken script selector, too-short timeout, or failed artifact capture.
- **Unclear requirement / oracle:** conflicting expectations or missing conditions.

Not every non-`PASS` run is a product defect. Still, log execution issues so the team can resolve them; never silently discard a run and rerun until green without history.

## 8. Logging and Reporting Defects

Once a discrepancy against requirements is verified, file a reproducible defect report.

### 8.1. Useful Defect Fields

| Field | Information to Record |
| --- | --- |
| Title | Summarize faulty behavior, object, and standout condition. |
| Reference IDs | Test case ID, run ID, related requirements/rules. |
| Environment | Build, environment, device, browser, configuration. |
| Preconditions | Verified initial data and state. |
| Steps to reproduce | Ordered actions, concrete enough to repeat. |
| Expected | Quote or accurately state approved criteria. |
| Actual | Observed facts, including response codes, states, and specific values. |
| Frequency | Always, intermittent, or only under specific conditions. |
| Evidence | Screenshots, videos, logs, request IDs, traces, or post-action data. |
| Severity / priority | Per team conventions. |

Example defect based on a hypothetical result:

> **Title:** [Borrow Book] API returns borrow success without creating loan record  
> **Environment:** Staging, build 2.4.2, lending API v1  
> **Preconditions:** Member A active; book copy B `AVAILABLE`; no active loan for B  
> **Steps to reproduce:** Log in as A; open B's details; submit borrow request; open A's loan list  
> **Expected:** One new loan linking A and B; B transitions to `ON_LOAN`; response returns loan ID  
> **Actual:** API returns success and reference `R-8102`, yet no matching loan exists; B remains `AVAILABLE`  
> **Evidence:** run ID, request ID, auth-redacted API response, correlation logs, and before/after data state  
> **Links:** `TC-LIB-01`, loan creation rule

This is an illustrative example, not a defect from a real system. Reports record observations; avoid jumping to "transaction bug" or "database bug" before investigating.

### 8.2. Severity and Priority

- **Severity** describes the impact of the defect on users, data, operations, or requirements.
- **Priority** describes urgency for fixing relative to schedule, release timing, and resources.

A critical defect often gets immediate priority. A minor bug in a primary flow right before launch can also get elevated priority. Follow organizational conventions rather than assigning labels on gut feeling.

### 8.3. Triage and Defect Lifecycle Tracking

Upon receiving a report, the team typically:

1. Checks whether the report has sufficient info and evidence.
2. Confirms reproducibility in a suitable environment.
3. Classifies origin: product, environment, data, tooling, or requirement.
4. Assesses impact and priority.
5. Assigns an owner and tracks resolution status and fix build.
6. Runs retesting and related regression testing before closing the defect.

If unable to reproduce, never automatically close as "invalid." Re-examine environment, timing, data, randomness, and evidence quality; request extra details or monitor further.

## 9. Retesting, Regression, and Post-Fix Verification

Two commonly confused activities:

| Activity | Question | Example |
| --- | --- | --- |
| **Retest (confirmation testing)** | Has the specific defect been fixed? | Re-run exact `TC-LIB-01` that exposed the bug on the fixed build. |
| **Regression test** | Did the change break other previously working behavior? | Run `TC-LIB-02`, verify rejection when copy is on loan, and duplicate request checks. |

Recommended sequence:

1. Confirm the build contains the fix and the environment runs that exact version.
2. Verify input data is reset to the defect's reproduction conditions.
3. Re-run the original case and verify against the exact previously failing criteria.
4. If `PASS`, store new evidence and link to the defect; never erase the old `FAIL` result.
5. Run related regression cases based on the fix's blast radius.
6. If still `FAIL`, add new evidence and update the defect; if environment is invalid, mark `BLOCKED` instead of claiming the fix failed.

A passing retest does not guarantee the entire system is healthy. It only confirms the specific checked condition passed on that build and environment.

## 10. Handling Flaky Tests and Reruns

A **flaky test** alternates between `PASS` and `FAIL` under seemingly identical code and data. Causes include timing waits, async ordering, shared data, network dependencies, background jobs, or synchronization bugs.

When encountering unstable results:

- Keep logs and evidence from the initial `FAIL`.
- Record conditions and iteration counts; never save only the final `PASS`.
- Check if data is shared across cases or modified by background jobs.
- Inspect clocks, latency, timeouts, event ordering, and dependency states.
- Isolate environment/tool issues from product defects via controlled experiments.
- Rerun only per defined policy; record each attempt as a separate run.

Rerunning repeatedly and reporting only the last `PASS` can mask genuine product defects. Even if a product fails only a small percentage of runs, that failure rate matters and warrants investigation.

## 11. Summarizing Execution Results and Test Reporting

### 11.1. Metrics Must Be Read with Denominators

A cycle report may summarize:

| Metric | Interpretation |
| --- | --- |
| Total cases in scope | Number of test cases planned for the cycle. |
| Executed | Cases with at least one recorded run. |
| `PASS` / `FAIL` | Cases with matching outcomes within stated scope and reporting rules. |
| `BLOCKED` / `NOT RUN` / `SKIPPED` | Scope lacking `PASS`/`FAIL` evidence and reasons why. |
| New / open / verified-fixed defects | Discrepancy backlog needing attention. |
| Requirement / risk coverage | Rules and risks with tests, runs, and fitting evidence. |

Example: 40 planned cases; 32 executed; 25 `PASS`, 7 `FAIL`; 3 `BLOCKED`; 5 `NOT RUN`. Thus:

- Execution rate over plan = 32/40 = **80%**.
- `PASS` rate among executed = 25/32 ≈ **78.1%**.
- 8 cases unexecuted: 3 `BLOCKED` and 5 `NOT RUN`.

Never count `BLOCKED` or `NOT RUN` as `PASS`. Likewise, never interpret 78.1% `PASS` as "78.1% software quality." This figure only reflects results in the reported subset; requirement coverage, risk levels, and evidence quality must be evaluated separately.

### 11.2. Test Cycle Summary Template

A brief report may include:

**Scope:** book borrowing and copy status updates.  
**Build / environment:** build, staging, related services.  
**Results:** total cases, executed, `PASS`, `FAIL`, `BLOCKED`, `NOT RUN`.  
**Key defects:** titles, severity, resolution status, evidence links.  
**Residual risks:** untested rules, unstable environments, insufficient observation points.  
**Recommendations:** items needing fixes, retest/regression scope, decisions required from product owner or release manager.

Conclusions must state scope and limits. Example: "In the run on build 2.4.2, basic successful and rejected borrowing cases ran; two concurrency checks remained `BLOCKED` because the environment lacked isolated data. Evidence is insufficient to conclude on borrowing limits under concurrent competition."

### 11.3. Exit Criteria

Exit criteria are agreed rules for concluding testing or advancing to a release decision. Examples:

- High-risk cases executed with recorded outcomes.
- No unresolved critical defects remain, or risks accepted by an authorized stakeholder.
- `BLOCKED`/`NOT RUN` cases have reasons and follow-up plans.
- Key evidence stored and linked to runs/defects.
- Coverage and residual risks reported.

No single exit criteria set fits every project. Testers deliver evidence; accepting residual risk or approving release rests with the organization's designated authority.

## 12. Common Mistakes in Execution and Recording

| Error-Prone Practice | Consequence | Improvement |
| --- | --- | --- |
| Running cases without verifying preconditions | Results fail to reflect target test goal | Verify data and state before each run |
| Screenshotting only success banners | Fails to prove backend data persistence | Add API/log/data checks matching claims |
| Recording `PASS` without actual results | Others cannot verify the basis | Document observed outcomes and link evidence |
| Overwriting multiple runs in one record | Loses history and hides flaky tests | Give every execution its own run ID and result |
| Keeping only the passing rerun | Masks initial `FAIL` runs | Keep all results and rerun reasons |
| Marking an observed discrepancy as `BLOCKED` | Distorts quality reporting | Use `FAIL` for discrepancies; `BLOCKED` when unrunnable/unverifiable |
| Closing defects immediately on retest `PASS` | Side effects from fixes can escape | Run risk-based regression before closing |
| Leaving tokens or real data in screenshots/logs | Creates data exposure risk | Mask sensitive info, store safely, keep only essentials |
| Reporting `PASS` rate as quality score | Misleads on scope and coverage | State denominators, unrun statuses, and residual risks |

## 13. Practice Exercises

### Exercise 1 — Determining Run Status

`TC-LIB-01` requires creating exactly one loan and setting the book copy to `ON_LOAN`. The API returns success and the UI displays the loan ID, but the authorized data source is unreachable due to database maintenance. What status do you record and what next?

**Self-Check Hint:** Evidence is incomplete across criteria. If essential data verification is prevented by an environment outage, record `BLOCKED` or `INCONCLUSIVE` per team convention; document what was observed and what remains unverified. Never mark `PASS` from UI banners alone.

### Exercise 2 — Distinguishing `FAIL` and `BLOCKED`

Case A: API returns success yet creates no loan record. Case B: environment login fails, preventing reaching the borrow step. Classify both.

**Self-Check Hint:** A is `FAIL` if data and evidence confirm a discrepancy against requirements. B is `BLOCKED` because environment conditions prevented executing the case.

### Exercise 3 — Selecting Evidence

You must prove that sending one request twice creates only one loan record. Propose at least three evidence types and explain each one's role.

**Self-Check Hint:** Request/response pairs with identical request IDs prove two submissions; correlation logs or traces link both attempts to processing; loan records confirm only one row exists with that loan ID. UI screenshots can add UX context but cannot prove uniqueness alone.

### Exercise 4 — Retest and Regression

A defect allowing one book copy to be borrowed twice was fixed. Name one retest case and two suitable regression cases.

**Self-Check Hint:** Retest re-runs the exact defect scenario to confirm only one loan is created. Regression can verify normal borrowing of an `AVAILABLE` copy and rejection when `ON_LOAN`; optionally add duplicate-request idempotency checks.

### Exercise 5 — Interpreting Metrics

A cycle has 50 cases: 35 `PASS`, 5 `FAIL`, 4 `BLOCKED`, 6 `NOT RUN`. Calculate execution rate and `PASS` rate among executed cases. State one limitation of these numbers.

**Self-Check Hint:** Executed = 40/50 = **80%**. `PASS` among executed = 35/40 = **87.5%**. Neither figure tells whether critical risks were covered; inspect case severity and content as well.

## Key Takeaways to Apply

A reliable execution run requires **clear entry conditions, well-defined environments and data, repeatable actions, actual results verified against oracles, and evidence bound to the specific run**. `PASS`, `FAIL`, `BLOCKED`, and `NOT RUN` must accurately reflect what happened.

When discrepancies appear, capture observations and evidence before jumping to root causes. After fixes, retesting confirms the specific fix and regression checks related impacts. Good reporting goes beyond counting `PASS` cases: it helps the team see what is proven, what remains unproven, and what residual risks inform responsible quality decisions.
