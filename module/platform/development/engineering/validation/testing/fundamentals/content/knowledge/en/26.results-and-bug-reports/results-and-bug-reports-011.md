# Distinguishing Evidence-Based Conclusions from Cause Hypotheses

When a test fails, testers usually see a phenomenon before knowing the cause. For example: an API returns HTTP 500, an order is created twice, a screen fails to update status, or a test fails only on CI. These things can be observed and recorded. However, saying "the database broke", "cache caused the problem", or "the developer wrote wrong logic" is already a cause hypothesis, unless strong enough evidence confirms it.

If a hypothesis is reported as fact, the team may investigate the wrong direction, fix the wrong component, or miss the real cause. Conversely, recording only symptoms without offering testable hypotheses leaves investigation unfocused. Testers must clearly separate **what was observed**, **conclusions supported by evidence**, **hypotheses under consideration**, and **confirmed causes**.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and test types. Learners practice designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and assessing risk-based coverage. This lesson focuses on evidence-based thinking when evaluating test results, investigating failures, and writing verifiable bug reports.

After this lesson, learners can:

- Distinguish observed events, facts, inferences, hypotheses, and conclusions.
- Write conclusions strictly within the scope of available evidence.
- Evaluate relevance, reliability, completeness, and traceability of evidence.
- Avoid confusing correlation with causation.
- Propose multiple competing hypotheses and testable predictions for each.
- Investigate failures by preserving evidence, reproducing, isolating variables, and performing controlled checks.
- Distinguish immediate causes, contributing factors, and trigger conditions.
- Record certainty level, unknowns, and next verification steps in bug reports.
- Distinguish defect severity from remediation priority.

## 1. Why Separate Evidence from Hypotheses?

A test result typically starts with an observation: expected differs from actual, an assertion fails, a request times out, or a record has the wrong status. Observation is the starting point. The cause usually lies deeper and may span layers such as data, code, configuration, dependencies, network, concurrency, or environment.

Example:

- **Observation:** In test run T-104, the order creation API returned HTTP 500.
- **Evidence-backed conclusion:** This request did not complete per contract; the response recorded a server error.
- **Hypothesis:** The error may arise when the inventory query times out.
- **Evidence to check:** Request trace, query logs, database response time, and dependency status.
- **Confirmed cause:** Only once evidence links the failure to a query timeout along the specific execution path, after ruling out reasonable competing possibilities.

Immediately reporting "database timeout broke the API" may be wrong because HTTP 500 could also come from response serialization errors, data mapping bugs, business-rule exceptions, or another dependency.

### 1.1. Consequences of Turning Hypotheses into Facts

- Investigation focuses on an unrelated component.
- The team fixes a symptom while the underlying defect remains.
- A workaround masks the failure without resolving risk.
- Quality reports mislead decision makers.
- Teams argue over opinions rather than checking data.
- The reporter loses credibility when the hypothesis is disproven.

### 1.2. Consequences of Forming No Hypotheses

Writing only "test failed" without context, scope, or inspection leads is also insufficient. A good hypothesis helps identify what evidence to collect, provided it is labeled as a hypothesis and has ways to be verified or refuted.

The goal is not to avoid reasoning. The goal is to **label each level of certainty accurately** and never present unverified claims as facts.

## 2. Five Layers of Information to Distinguish

### 2.1. Observation

An observation is what is directly seen or measured in a run, with a defined source and conditions.

Examples:

- The request response had status 500.
- The assertion compared expected 200 against actual 500 and failed.
- Logs recorded an exception with code E-DB-07.
- The order record had status PAYMENT_PENDING after the operation.
- The trace showed the Inventory Service span took 4.8 seconds.

Observations require context: test ID, build, environment, timestamp, data, request, or correlation ID. A statement like "system is slow" is not a specific enough observation without measurements, measurement points, and load conditions.

### 2.2. Fact

A fact is information verified by a reliable source within a stated scope. A fact may be a cross-checked observation or configuration data from an authoritative source.

Examples:

- The build under test has a specific commit ID.
- The request was sent to endpoint A with a saved payload.
- Client timeout configuration in staging is 3 seconds.
- In the database snapshot at query time, record X had status PENDING.

Facts also have scope and timestamps. A record read after a failure does not automatically prove its state before the failure.

### 2.3. Inference

An inference is an interpretation drawn from one or more facts. An inference may be reasonable yet must still be separated from direct observation.

Example:

- The trace shows the request spent most of its time in Inventory Service.
- From this, we can infer Inventory Service is the priority area to investigate.
- Yet we cannot conclude Inventory Service is the root cause until we know whether that span waited on network, queues, locks, or executed a slow query.

### 2.4. Hypothesis

A hypothesis is a testable explanation for a phenomenon. A useful hypothesis must:

- State a mechanism capable of producing the phenomenon.
- Fit existing facts.
- Offer observable predictions if true.
- Specify conditions or tests that could refute it.

Example:

> Hypothesis H1: The Inventory Service client times out when the database is busy, causing the Order API to return HTTP 500.

Testable predictions:

- Traces of failing requests show the Inventory span exceeding the configured timeout.
- Client-side logs record a timeout under the same correlation ID.
- Database or pool wait metrics rise in the same window.
- When reproduced with a healthy database and low load, the failure decreases or disappears.

Even when some predictions hold, evaluate whether another hypothesis explains the same facts.

### 2.5. Conclusion

A conclusion is a statement supported by sufficient evidence aligned with defined scope and criteria. A conclusion can be:

- The failure was reproduced.
- Actual behavior violates a specific clause.
- A hypothesis was refuted.
- A cause was confirmed within investigation scope.
- Insufficient evidence exists to determine the cause.

A good conclusion states clearly what is known, which evidence supports it, and what remains unknown.

## 3. Symptom, Defect, Failure, and Cause

These concepts are related but not synonymous.

| Concept | Meaning | Example |
| --- | --- | --- |
| Symptom | Observable sign of an issue | API returns 500 or screen shows wrong balance |
| Error | Incorrect human/system action or state producing wrong results | User enters wrong unit; developer misunderstands rule |
| Defect | Flaw in requirements, design, code, data, or config | Fee formula uses wrong threshold |
| Failure | Actual system behavior deviating from expected at runtime | Customer is charged more than the contract |
| Cause | Factor or mechanism creating the defect/failure | Comparison condition uses wrong operator at boundary |

One symptom can have multiple potential defects. One defect may not cause a failure for all inputs. One failure can result from multiple conditions coinciding. Therefore, reporting a symptom does not equate to having found the cause.

### 3.1. Example: One Symptom with Many Possible Causes

Symptom: user did not receive a confirmation email.

Possibilities:

- Application did not create the event.
- Event was created yet broker did not receive it.
- Consumer did not process the message.
- Email provider rejected the request.
- Email was sent yet went to spam or was blocked by recipient system.
- Recipient address was wrong.
- Template rendering failed.

Seeing only that the email is missing from the inbox does not yet allow concluding the provider failed. Identify the last point with success evidence and the first point with failure evidence.

### 3.2. Immediate Cause and Contributing Factors

A failure may involve:

- **Immediate cause:** the closest mechanism producing the failure.
- **Contributing factor:** conditions making the bug likelier or increasing impact.
- **Trigger condition:** input, load, or timing exposing the defect.
- **Detection gap:** missing checks, monitoring, or alerts preventing early discovery.

Example: an unindexed query is the immediate cause of slow queries; rapid data growth is a contributing factor; a traffic spike is the trigger condition; missing latency alerts is a detection gap. Saying only "due to high load" can hide the query design issue.

## 4. Quality of Evidence

Not all logs, screenshots, or verbal accounts carry equal weight. Evaluate evidence by relevance, reliability, directness, completeness, and traceability.

### 4.1. Relevance

Evidence must relate directly to the claim under test.

Example:

- Claim: request A returned HTTP 500.
- Relevant evidence: response of exact request A, with timestamp and correlation ID.
- Weaker evidence: an arbitrary error log in the same minute lacking a linking ID.

A log from the same timestamp does not necessarily belong to the same request.

### 4.2. Reliability

Ask whether the source produces accurate, stable data:

- Could logs be dropped, delayed, or logged in the wrong timezone?
- Do metrics use sampling or aggregation?
- Does the screenshot belong to the right build and account?
- Could the database query be reading a lagging replica?
- Could the test harness alter the state being observed?

Do not treat a single source as infallible. For critical claims, cross-check multiple independent sources.

### 4.3. Directness

Direct evidence measures or records the behavior being verified. Indirect evidence supports inference yet permits multiple explanations.

Example:

- Direct: database transaction logs show the transaction rolled back.
- Indirect: user does not see the record on the UI.

The UI not showing a record could be due to caching, permissions, filters, or query bugs; it does not by itself prove the record was never saved.

### 4.4. Completeness

Evidence needs enough context to understand:

- Who or which component acted?
- Which operation?
- On which data?
- On which build and environment?
- What were the states before and after the action?
- Timestamp and event ordering?

A stack trace lacking a request ID or build ID can be hard to tie to a test failure.

### 4.5. Integrity and Provenance

Know where evidence came from and whether it was altered:

- Save original artifacts when possible.
- Record source, timestamp, and collector.
- Keep correlation IDs and test run IDs.
- Do not edit log contents and present them as raw data.
- Mask sensitive info per policy while noting redactions made.
- Attach evidence to tickets or test cases.

### 4.6. Reproducibility

Evidence is stronger when the phenomenon can be reproduced under recorded conditions. However, not every failure is reproducible; a transient production incident can still have reliable evidence from traces and audits.

Do not conclude "no defect" simply because it could not be reproduced. A more accurate conclusion may be "not yet reproduced in the tested environment and conditions".

## 5. Distinguishing Correlation and Causation

Two events occurring together do not prove one caused the other.

Examples:

- API errors rose at the same time database CPU rose.
- After deploying a new build, timeout rates increased.
- A configuration change preceded the failure.

These observations suggest investigation leads, yet do not prove causation.

### 5.1. Correlation

Two variables tend to change together. Correlation can be a useful signal, yet may arise because:

- A causes B.
- B causes A.
- A third factor causes both A and B.
- Two events happened to coincide by chance.
- Data collection or aggregation creates a spurious relationship.

### 5.2. Causation

A factor is causal when changing that factor, under appropriate conditions, changes the outcome via an explainable mechanism.

To strengthen a causal conclusion, look for:

- Plausible temporal sequence.
- Sound technical mechanism.
- Evidence linking cause and outcome.
- Checks for confounding factors.
- Controlled experiments or comparisons when possible.
- Consistent results when repeated under equivalent conditions.

### 5.3. Confounders

A third factor can influence both the putative cause and the outcome.

For example, during peak hours, request volume increases and database CPU also increases. If APIs time out in the same window, we cannot yet assert CPU is the sole cause. A connection pool may be exhausted by leaks, a concurrent batch job may be running, or an external dependency may be slow.

### 5.4. Avoid Concluding from One Temporal Coincidence

A deployment preceding a failure is evidence of chronological order, not automatic proof that the deployment caused the bug. Compare:

- Before and after builds.
- Before and after configurations.
- Scope of affected requests.
- Dependencies that changed simultaneously.
- Error rates in cohorts not using the new feature.
- Rollback effect or controlled reproduction.

A rollback making the bug vanish can be strong evidence of a link, yet still check other changes bundled with the rollback.

## 6. Formulating Testable Hypotheses

A good hypothesis does not say merely "maybe due to X". It must offer observable predictions.

### 6.1. Hypothesis Structure

Use the pattern:

> If [mechanism/condition X] occurs, then within [scope Y] we predict observing [signal Z], because [technical reason].

Example:

> If the connection pool is exhausted, new order creation requests will wait to acquire a connection, wait times will increase, and logs will record acquire timeout errors in the same window.

### 6.2. Hypotheses Need Falsification Criteria

An untestable hypothesis or one that explains every possible outcome does not aid investigation. State what would weaken or refute the hypothesis.

Example:

- H1: connection pool exhausted.
- Prediction: active pool hits limit, pending acquisitions rise, and logs record timeouts.
- Refuting evidence: during failing requests, the pool has plenty of idle connections and no acquire timeouts; traces show failure occurring before database access.

### 6.3. Use Multiple Competing Hypotheses

Do not stop at the first explanation. For an API 500, formulate:

| Hypothesis | Prediction If True | Evidence to Collect |
| --- | --- | --- |
| H1: Database timeout | Query or connection acquisition exceeds timeout | Traces, DB metrics, pool metrics, logs |
| H2: Response serialization error | Business operation completes yet response serialization fails | Stack traces, payloads, serializer logs |
| H3: Inventory dependency error | Inventory call span fails or times out | Distributed traces, dependency logs |
| H4: Unvalidated input data | Specific request enters invalid-data handling branch | Payloads, validation logs, reproduction test |

Hypotheses do not have to be mutually exclusive. Multiple factors may contribute together.

### 6.4. Prioritizing Hypotheses

Prioritize by:

- Fit with existing facts.
- Impact if true.
- Speed and safety of testing.
- Ability to distinguish from other hypotheses.
- Cost of gathering evidence.

Do not rank solely by personal experience or familiar component names.

## 7. Evidence-Based Failure Investigation Workflow

Good investigation starts by preserving information, then tests each hypothesis with explainable steps.

### Step 1: Record the Phenomenon Before Altering the Environment

Save:

- Test ID or ticket.
- Build, commit, and environment.
- Timestamp with timezone.
- Input data and initial state.
- Expected and actual.
- Request/response or actions.
- Logs, traces, screenshots, and correlation IDs.

Do not reset the database, purge queues, or rerun operations with side effects before saving necessary evidence.

### Step 2: Verify the Failure and Scope

Determine:

- Did the test actually run?
- Which assertion failed?
- Does the failure occur in one test or many?
- Does it happen only in one environment, tenant, or data type?
- Were there recent code or config changes around start time?

Distinguish harness-induced test errors from product failures.

### Step 3: Controlled Reproduction

Rerun with the same build, data, and config. If the phenomenon does not repeat, keep the conclusion "not yet reproduced" and examine sources of variance such as timing, concurrency, or dependencies.

Do not change multiple variables at once because it obscures which factor mattered.

### Step 4: Identify the First Boundary Showing Wrong Behavior

Trace the flow across layers:

- Client or UI.
- API gateway.
- Business service.
- Database.
- Message broker.
- Consumer.
- External provider.

Find the first point with evidence deviating from the contract. This is where deep investigation should focus, though it may not yet be the root cause.

### Step 5: Formulate Hypotheses and Predictions

Write at least the most plausible possibilities. For each hypothesis, record:

- Mechanism.
- Supporting facts.
- Missing facts.
- Observable predictions.
- What result would refute it.

### Step 6: Run Discriminating Checks

Prefer checks that distinguish between hypotheses rather than collecting generic data.

Examples:

- Compare failing requests with successful requests.
- Run the same payload on previous and current builds.
- Check dependency directly via health/traces.
- Reproduce with smaller data.
- Change a single configuration in a test environment.
- Use safe fault injection to verify timeout handling paths.

### Step 7: Update Conclusions

When new evidence arrives:

- Keep supported hypotheses.
- Lower confidence if evidence conflicts.
- Refute hypotheses that no longer fit.
- Open new hypotheses if new facts emerge.
- State clearly what remains undetermined.

Do not cling to an old hypothesis just because time was invested investigating it.

### Step 8: Verify the Fix

After fixing:

- Run the failure reproduction test.
- Check related assertions.
- Run regressions at affected boundaries.
- Re-check eliminated hypotheses if risk remains.
- Verify state and side effects.
- Monitor if the bug depended on load or timing.

A fix making a test pass once does not prove the cause has been completely addressed.

## 8. Choosing Evidence and Observation Tools

### 8.1. Test Results and Assertions

Test reports can show:

- Which test failed.
- Which assertion failed.
- Expected and actual.
- Stack trace.
- Test duration.
- Retries or skips.

This is the starting point. Link it to product data and state to understand the cause.

### 8.2. Structured Logs

Logs are helpful when they include:

- Timestamps with clear timezone or convention.
- Severity.
- Service and version.
- Request/correlation IDs.
- Stable error codes.
- Non-sensitive context fields.

A log line saying "operation failed" is insufficient without knowing which operation, which request, and which step.

### 8.3. Metrics

Metrics show trends and scope:

- Error rate.
- Latency p50/p95/p99.
- Queue depth.
- Connection pool usage.
- CPU/memory.
- Retry count.
- Throughput.

Aggregated metrics can spotlight anomalous areas yet do not explain individual requests. Pair metrics with traces and logs when needed.

### 8.4. Distributed Tracing

Traces connect spans across multiple services. They help determine:

- Which components a request traversed.
- Which span consumed the time.
- Which dependency returned an error.
- Call sequence and durations.

Traces can be sampled or lack instrumentation. Not seeing a span does not prove for certain an operation did not occur.

### 8.5. Database and Message Evidence

For data:

- Query relevant records.
- Check before and after states.
- Check transaction or audit logs if available.
- Verify no duplicate records exist.

For messages:

- Event ID and correlation ID.
- Payload and schema version.
- Publish/consume timestamps.
- Retry/dead-letter state.
- Side effects at the consumer.

Publisher logs alone do not prove the consumer succeeded.

### 8.6. Screenshots, Videos, and User Actions

For UI, record:

- URL or route.
- Test account/role.
- Build and browser.
- Viewport dimensions.
- Sequential actions.
- Screenshot/video at failure time.
- Console and network traces if appropriate.

A screenshot is evidence of the UI at one moment; it does not prove backend state.

## 9. Evaluating Conflicting Evidence

Sometimes sources disagree:

- UI shows PAID yet database records PENDING.
- API returns success yet event is missing from broker.
- Logs record request success yet client received a timeout.
- Metrics show rising error rates yet reproduction tests pass.

Do not pick whichever source fits your favorite hypothesis. Check the semantics and timing of each source.

### 9.1. Identify the Authoritative Source

Each claim type has an appropriate source:

- Commit state: database or transaction evidence.
- API response: actual request response.
- Consumer-processed event: consumer state or corresponding side effect.
- Content seen by user: UI at observation time.
- Latency: metrics/traces with defined measurement method.

The authoritative source depends on architecture and contract. A lagging replica may be unsuitable for verifying the latest state.

### 9.2. Check Chronological Ordering

Clocks across machines can drift. When comparing logs:

- Identify timezones.
- Check clock skew.
- Use correlation IDs and sequence numbers when available.
- Do not infer ordering solely from low-precision timestamps.
- Note event timestamps vs. processing timestamps.

### 9.3. Explicitly Record Unresolved Conflicts

If UI and database disagree and it is not yet determined which source reflects the true state, record:

> Two observation sources currently disagree. UI displayed PAID at time X; database query on replica R recorded PENDING at time Y. Evidence is insufficient to conclude whether the transaction committed. Cross-check primary database and transaction logs.

This is a more helpful report than picking one source and ignoring the other.

## 10. Certainty Levels and Phrasing

Not every conclusion carries the same confidence. An internal descriptive scale may be used, provided the team agrees on meanings and does not turn it into fabricated probabilities.

| Level | Phrasing | When Appropriate |
| --- | --- | --- |
| Direct observation | "Observed..." | Direct artifact or recording source exists |
| Strongly supported | "Available evidence indicates..." | Multiple sources align, few competing explanations |
| Likely | "Likely..." | One hypothesis fits well yet verification is missing |
| Undetermined | "Insufficient evidence to conclude..." | Multiple possibilities remain open or observation sources missing |
| Refuted within scope | "Hypothesis X is inconsistent with..." | Check strong enough to refute within defined scope |

### 10.1. Use Precise Language

Write:

- "Request R returned HTTP 500 across 3 runs in staging."
- "Trace recorded the Inventory span taking 4.8 seconds."
- "Current hypothesis is a timeout in the Inventory client."
- "No evidence yet confirms the database as the cause."
- "After disabling the feature flag in staging, failure did not reproduce in 20 attempts; this supports the flag-related hypothesis yet does not prove the flag is the sole cause."

Avoid writing:

- "Database is definitely broken" when seeing only API 500.
- "New code caused the bug" solely because the bug appeared after deployment.
- "Completely fixed" after one passing run.
- "No bug" solely because it could not be reproduced.

### 10.2. Avoid Arbitrary Confidence Percentages

Do not write "90% sure it's cache" without quantitative methodology and supporting data. Use qualitative descriptions alongside evidence, unknowns, and next checks.

### 10.3. Distinguish Technical Conclusions from Risk Management Decisions

A team may decide to release even when the cause is undetermined, based on impact scope, workarounds, monitoring, and follow-up plans. That is a risk acceptance decision, not proof the defect is fixed.

## 11. Root Cause Analysis Techniques

The techniques below help structure reasoning. They do not generate evidence by themselves; analysis outputs must be verified with data.

### 11.1. Five Whys

Ask "why?" repeatedly to move from symptoms toward deeper conditions.

Illustrative example:

1. Why was the order duplicated? Because both requests created a record.
2. Why were both requests accepted? Because both read that no order existed yet.
3. Why didn't the pre-insert check prevent it? Because check and insert were not protected atomically.
4. Why didn't the database block it? Because no suitable unique constraint existed.
5. Why was the constraint missing? Because design considered only sequential requests.

This chain is an analysis lead, not an automatic conclusion. Verify traces, transactions, schema, and concurrent reproduction. Not every issue has exactly five causes.

### 11.2. Fishbone (Ishikawa)

Organize possible causes by category to avoid focusing solely on code:

- People/process.
- Methods.
- Code/design.
- Data.
- Environment/configuration.
- Machines/infrastructure.
- Dependencies/vendors.

Fishbone broadens hypotheses; it does not prove which branch is right.

### 11.3. Fault Tree

Start from the top-level failure and decompose into necessary conditions or condition combinations. For example, "failed to send confirmation" can occur when the event is not created, broker does not receive it, consumer does not process it, or provider rejects it.

Fault trees identify branches needing evidence. Pay attention to AND/OR relationships and dependent conditions; do not treat every branch as a simultaneous cause.

### 11.4. Change Analysis

Compare changes before and after the failure began:

- Code.
- Configuration.
- Schema and migrations.
- Dependency versions.
- Feature flags.
- Data or load.
- Infrastructure and certificates.

A change near failure time is an investigation candidate, not automatically the cause. A causal link must be proven.

## 12. Practice Example: API Returns 500 After Deployment

### 12.1. Initial Report Based Strictly on Observations

**Context:** Build B-208 deployed to staging. Order creation API test runs with valid payload.

**Observations:**

- Test case ORD-API-014 fails.
- Request ID: RQ-771.
- API returns HTTP 500.
- Response has error code INTERNAL_ERROR.
- Logs with same correlation ID record an exception in the inventory handling step.

**Current conclusion:** Order creation request did not complete per contract. Logs show an exception occurred in the inventory processing path.

### 12.2. Competing Hypotheses

- H1: Inventory Service timed out.
- H2: Inventory Service response is missing a required field.
- H3: Referenced product data does not exist.
- H4: New build changed how responses are deserialized.

### 12.3. Verification Checks

- Inspect distributed trace of RQ-771.
- Compare Inventory Service response.
- Check schema version and payload.
- Run same payload on previous build.
- Run adapter tests with confirmed sample responses.
- Check product data on authoritative source.

### 12.4. Update After Evidence

Suppose the trace shows Inventory Service responded in 40 ms, yet the response lacked the stockVersion field; deserialization logs recorded a mapping error. Then:

- H1 timeout is refuted for this request.
- H2 or H4 is supported.
- Compare provider and consumer schemas to determine which side violated the contract.

Only after verifying schema and mapping can a specific defect be concluded. Do not write "Inventory Service is slow" because evidence shows the response arrived quickly.

## 13. Practice Example: Test Fails Only on CI

### 13.1. Observations

- Test PAYMENT-RETRY-006 Passes on developer machine.
- Test fails sporadically on CI.
- Code and payload are identical.
- Failures usually happen during parallel execution.

### 13.2. Hypotheses

- H1: Two tests share the same idempotency key.
- H2: Test reads state before the worker updates it.
- H3: Dependency sandbox enforces rate limits.
- H4: CI clock differs from the timezone assumed in the test.

### 13.3. Discriminating Evidence

- Record test run ID and idempotency key.
- Run test isolated and in parallel.
- Collect worker logs and timezone-aware timestamps.
- Check sandbox rate-limit responses.
- Fix clock and fixtures.

If the test fails only when run in parallel and both tests used the same key, H1 is strongly supported. Generate unique keys per test run and verify retries do not create duplicate side effects. Do not conclude CI is "unstable" when a specific shared-state condition exists.

## 14. Writing Bug Reports That Separate Facts from Hypotheses

A bug report should let others reproduce the failure without having to accept the reporter's cause assessment upfront.

### 14.1. Recommended Structure

1. **Title:** describes incorrect behavior and prominent condition.
2. **Environment:** build, environment, device, config.
3. **Preconditions:** initial state and data.
4. **Steps to reproduce:** concrete sequential actions.
5. **Expected result:** result per requirement or contract.
6. **Actual result:** observed result.
7. **Evidence:** test reports, requests/responses, logs, traces, screenshots, data.
8. **Impact scope:** affected features, users, data, or environments.
9. **Hypotheses:** possibilities and current level of support.
10. **Unknowns:** areas needing further investigation.

### 14.2. Title Examples

Good:

> Order creation API returns HTTP 500 when payload includes product P-101 on build B-208.

Overly speculative:

> Database failure breaks order creation feature.

A good title describes verifiable behavior and conditions. Cause details can be added later after investigation.

### 14.3. Example Hypothesis Section

~~~text
Current hypothesis:
H1: Consumer is incompatible with the new Inventory response schema.

Supporting evidence:
- Trace of request RQ-771 shows Inventory returned a successful response.
- Logs with the same correlation ID record a deserialization error on field stockVersion.

Missing evidence:
- Contract version deployed by provider on staging.
- Comparison of consumer and provider schemas in build B-208.

Alternative hypothesis:
- Payload was transformed by an adapter or gateway before reaching consumer.

Next verification steps:
- Save response at the adapter boundary and compare against the versioned schema.
~~~

### 14.4. Do Not Label Root Cause Prematurely

The root cause field should be populated only once evidence exists. Before then, record "under investigation" or "undetermined". If the defect tracker requires a value, use an agreed neutral option instead of picking a speculative cause.

## 15. Severity and Priority Are Not Evidence of Cause

Severity describes defect impact. Priority describes handling urgency given product context and plans.

Examples:

- A rare defect that can cause data loss has high severity.
- A typo on a low-traffic page has low severity yet may get high priority before a launch campaign.
- A staging environment bug may block release testing, raising priority even though production impact is undetermined.

Do not use severity or priority to infer cause. "P1" does not mean root cause has been identified; "low priority" does not mean weak evidence or that no defect exists.

## 16. Common Mistakes When Writing Conclusions

- **Asserting cause from symptom:** seeing 500 and writing database broken.
- **Confusing correlation with causation:** error appears after deployment so assuming new build caused it.
- **Picking the first hypothesis:** ignoring alternative explanations.
- **Omitting evidence source:** readers cannot verify.
- **Missing timestamps and linking IDs:** logs cannot be matched to requests or test runs.
- **Inferring from absent data:** not seeing an event in logs and concluding the event was not emitted.
- **Ignoring clock skew and sampling:** misinterpreting ordering or missing signals.
- **Not distinguishing environments:** extrapolating sandbox results to production.
- **Using absolute language:** "always", "definitely", "completely fixed" when test scope is narrow.
- **Not updating hypotheses:** clinging to old conclusions despite conflicting new evidence.
- **Blaming individuals:** instead of describing mechanisms, conditions, and process gaps.
- **Equating irreproducible with no bug:** overlooking rare or load-dependent failures.

## 17. Checklist for Reviewing Conclusions and Hypotheses

### Observations and Facts

- [ ] Specific expected and actual recorded.
- [ ] Test ID, build, environment, data, and timestamp included.
- [ ] Evidence includes source, correlation ID, or appropriate links.
- [ ] Direct observations separated from inferences.
- [ ] Reliability and limitations of data sources evaluated.

### Hypotheses

- [ ] Hypotheses clearly labeled, not presented as facts.
- [ ] Explanatory mechanism and observable predictions included.
- [ ] Reasonable competing hypotheses included.
- [ ] Checks available to support or refute.
- [ ] Confounders and temporal relationships considered.

### Conclusions and Reporting

- [ ] Conclusions stay strictly within evidence scope.
- [ ] Certainty level phrased appropriately.
- [ ] Unknowns and next steps explicitly stated.
- [ ] Root cause confirmed only with strong enough evidence.
- [ ] Severity and priority assessed separately from cause.
- [ ] Sensitive evidence masked properly while preserving traceability.

## Conclusion

When testing fails, the first thing that can usually be asserted is the phenomenon observed under specific conditions. Cause is an explanation to be tested, not something automatically inferred from symptoms. Separate observation, fact, inference, hypothesis, and conclusion; evaluate evidence sources by relevance, reliability, directness, completeness, and traceability; and consider competing hypotheses and confounders. Controlled investigation requires preserving evidence, reproducing, identifying the first faulty boundary, testing predictions, and updating conclusions as facts change. Good bug reports describe expected, actual, and evidence first, followed by hypotheses and unknowns. This practice helps the team find the right cause, avoid wrong fixes, and make quality decisions grounded in actual certainty.
