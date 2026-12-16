# Writing Conclusions, Confidence Levels, and Next Verification Steps

Analyzing a failed test does not end when you spot an intriguing log line or propose a plausible cause. Investigation results must tell readers **what was observed, which conclusions are backed by evidence, how confident the assessment is, and what concrete next steps will confirm or refute it**. This discipline keeps development, testing, and operations teams aligned and prevents treating the first convenient hypothesis as settled fact.

In test operations and governance, failure analysis conclusions form part of test evidence and defect records. They must link to the test run, commit or artifact, environment, logs, reports, and reproduction bundle. This lesson explains how to separate facts from interpretations, communicate confidence levels, document limitations, and design actionable next verification steps.

## 1. Separating Facts, Interpretations, and Conclusions

A well-structured investigation report separates three layers of information:

| Information Layer | Content | Example |
| --- | --- | --- |
| Observed facts | Direct data from the run with source and timestamp | Request `PUT /orders/17` returned HTTP 500; service logs recorded `NullReferenceException` |
| Interpretation | Meaning inferred from the facts | The order-update handler dereferenced a null value |
| Conclusion | Current assessment after weighing evidence and competing hypotheses | Failure most likely stems from missing null checks on discount lines; needs verification with a minimal payload and pricing-branch logs |

Never state an interpretation as observed fact. For instance, a log showing an exception after a request does not automatically prove that request caused it; a background job or earlier request may have mutated state. Use phrasing faithful to observed relationships: "occurred after," "correlates with," "consistent with the hypothesis," or "confirmed by experiment."

### Citing Sources for Each Claim

Every key claim should link to a concrete source:

- Test run ID, test case ID, attempt, and shard.
- Commit SHA or artifact digest under test.
- Report name, log reference, screenshot, video, HAR, or trace ID.
- Timestamp, timezone, and correlation/request ID if available.
- Environment, configuration, dataset, and tool versions.

If an assertion lacks a verifiable source, mark it explicitly as reporter-provided, an assumption, or an inference. Never fabricate placeholder evidence paths or describe uncollected files as if they exist.

## 2. Distinguishing Symptoms, Proximate Causes, and Root Causes

These terms are frequently conflated:

- **Symptom:** what the user or test directly observes—such as an error screen, a 500 response, or a failed assertion.
- **Proximate cause:** the closest behavior or condition generating the symptom—such as a calculation receiving null without handling it.
- **Contributing factor:** conditions making the fault easier to trigger or harder to catch—such as seed data omitting a field or unisolated fixtures.
- **Root cause:** the underlying flaw in design, implementation, process, or controls that allowed the fault to arise and persist.

Not every investigation yields enough evidence to establish the root cause. When you have proven only the symptom and a likely proximate cause, state that scope accurately. Write "root cause not yet confirmed" and list open questions.

Example: a checkout test fails with HTTP 500. Logs show the discount calculator received `discount=null`. A minimal payload reproduces the exact exception. That strongly confirms the proximate cause. Yet until you learn why validation or schema allowed null into the function, you cannot conclude whether the root cause is missing API validation, faulty seed data, or a contract mismatch between services.

## 3. Evaluating Confidence Levels

Confidence measures the strength of evidence supporting a conclusion. It is neither defect severity nor an investigator's gut feeling.

You can use three consistent qualitative tiers:

| Level | When to Use | Appropriate Phrasing |
| --- | --- | --- |
| High | Reliably reproduced; direct evidence links condition to faulty behavior; major competing hypotheses tested | "Confirmed under conditions..." or "Available evidence confirms..." |
| Medium | Multiple independent signals support one hypothesis, yet a discriminating check is missing or alternatives are not fully excluded | "Most likely..." or "Current best-fitting hypothesis is..." |
| Low | Indirect clues only, hard-to-reproduce fault, or missing data; several plausible hypotheses remain | "Possibly..." or "Initial investigation points toward..." |

If an organization uses numeric scores, define scoring rules and calibrate them against closed cases. Never slap on a number like 87% merely to sound precise. A qualitative tier backed by clear rationale beats unsupported pseudo-precision.

### What Evidence Raises or Lowers Confidence?

Confidence generally rises when:

- The failure reproduces using recorded commands, data, and environment.
- The failure oracle matches the exact original exception, assertion, or error code.
- Traces or logs connect inputs to the code path and failure outcome.
- A controlled change eliminates the failure and reverting it brings the failure back.
- Major competing hypotheses have been tested and ruled out.

Confidence drops when:

- Only a single run or generic error message exists.
- Logs are missing, clocks are unsynchronized, or correlation IDs fail to stitch events.
- The reproduction environment differs substantially from the original failing environment.
- Retries flip the test to pass without identifying the source of flakiness.
- Multiple edits land together, obscuring which change mattered.
- Multiple distinct hypotheses explain the exact same evidence equally well.

Re-evaluate confidence whenever new evidence arrives. Never keep a "high" label merely because an earlier ticket entry claimed it.

## 4. Formulating and Comparing Hypotheses

Before locking in a cause, list hypotheses capable of explaining the same symptom. Keep the list focused on plausible, testable candidates.

Example where an API test intermittently returns 500:

| Hypothesis | Supporting Evidence | Missing or Falsifying Evidence |
| --- | --- | --- |
| H1: payload missing required field | Failing request has `discount: null`; stack trace stops in pricing function | Resend the exact payload with a valid value and check if error vanishes |
| H2: stale data in cache | Errors often follow data updates; logs show cache hit | Disable or refresh cache in controlled test environment and compare |
| H3: race condition across two updates | Errors cluster when two requests arrive closely together | Run sequentially vs. concurrently with identical data and capture timing traces |
| H4: unstable external dependency | Some requests time out calling another service | Inspect dependency traces, statuses, and durations during failures |

A strong hypothesis yields specific predictions. H1 predicts a minimal payload still fails when `discount=null` and passes when given a valid value. H3 predicts the fault disappears when serializing updates. Use those predictions to design discriminating checks.

Never pick a hypothesis simply because it looks easy to patch. A workaround might turn the test green without proving the underlying cause is understood.

## 5. Designing Next Verification Steps

Every uncertain conclusion should point to a concrete check answering the open question. Each step should specify:

1. **Question:** what needs to be confirmed or refuted?
2. **Action:** the exact change or measurement to execute.
3. **Held conditions:** environment, data, commit, config, or seed kept constant.
4. **Expected outcomes:** which observations support each hypothesis.
5. **Owner and due date:** who executes and when to report back.
6. **Stopping criteria:** conditions to confirm, refute, or pivot the investigation.

Example:

| Question | Verification Step | Discriminating Outcome |
| --- | --- | --- |
| Does null directly trigger the error? | Run minimal payload with `discount=null`, then change only that field to a valid value | If failure occurs only with null and produces the same stack trace, H1 is strengthened |
| Is stale cache required? | Hold payload and data state steady; compare cache hit vs. refreshed cache | If failure happens only on cache hits, H2 is strengthened |
| Does update contention trigger the fault? | Compare two requests run sequentially vs. concurrently with fixed data and build | If failure occurs only during overlap, H3 is strengthened |

Avoid generic steps like "rerun to see if it still fails" without specifying which conditions stay fixed and how outcomes alter the conclusion. Reruns verify reproducibility, yet seldom distinguish between competing causes.

### Prioritize High-Discrimination Checks

When comparing multiple hypotheses, pick tests that predict diverging outcomes. If both H1 and H2 predict a redeploy passes, redeploying fails to distinguish them. Testing just the null field or cache state delivers far higher diagnostic value.

Prefer low-impact, easily reversible trials on synthetic data. Any check carrying risk to shared environments must run in proper test environments under organizational approval processes.

## 6. Documenting Limitations and Unknowns

A trustworthy conclusion defines the boundaries supported by evidence alongside what remains untested. Common limitations include:

- Reproduced only on one browser, runtime, or runner version.
- Observed only in staging, unverified in production.
- Reproduction dataset was anonymized or minimized.
- Low-frequency intermittent failure with too few trials to measure reliably.
- Network traces omitted response bodies, or backend logs lacked correlation IDs.
- Test retried before initial artifacts were captured.
- External dependency outside control in the reproduction environment.

Never generalize from one environment to all environments without checking. "Fails on Chrome version X in staging" is accurate; "broken across all browsers" is not. Documenting untested scope tells recipients what still needs verification.

If missing data blocks a conclusion, state `insufficient evidence` rather than forcing a guess. An inconclusive status is valid when paired with a list of missing evidence and a plan to collect it.

## 7. Complete Example of a Conclusion with Confidence Level

Suppose an order-update integration test fails in staging. Evidence comprises JUnit reports, request IDs, backend logs, and sanitized payloads. Analysis shows the request carried `discount: null` and the stack trace ends in the pricing function. A minimal payload reproduces the exact exception 5/5 times. Changing only `discount` to `0` passes 5/5 times. However, why API validation accepted null remains unknown.

The conclusion can be written as:

> **Current conclusion — high confidence for proximate cause:** Order-update payloads with `discount=null` cause the pricing function to throw `NullReferenceException`. Reproduced 5/5 times using a minimal payload; changing only `discount` to `0` eliminated the error in 5/5 runs. Evidence: test run `run-8421`, test `ORDER-UPDATE-07`, request `req-7f31a2`, `application.log`, and reproduction bundle `order-update-null-discount`.
>
> **Limitations:** It is not yet known why the validation layer allowed null or whether sibling update endpoints share this behavior. Current conclusion confirms the proximate cause on this path, not the API-design-level root cause.
>
> **Next verification step:** API team to inspect endpoint schemas and validation rules, adding tests for null, omitted field, and valid values, then rerun on the same commit and staging environment. If validation is properly configured, inspect mapping between the request model and pricing function. Owner: API team; update defect ticket with results.

This example clearly separates what is proven, what remains open, and what happens next. It neither claims all endpoints are broken nor blames missing validation without checking.

## 8. Template for Conclusions in Defects or Test Reports

Use this template to standardize handoffs:

```markdown
## Analysis Conclusion

- **Symptom:** [what tests or users observed]
- **Scope:** [test ID, run ID, commit/artifact, environment]
- **Proximate cause:** [confirmed / hypothesis / unknown]
- **Root cause:** [confirmed / unconfirmed / not yet investigated]
- **Confidence level:** [High / Medium / Low]
- **Basis:** [evidence and links to logs/reports/traces]
- **Alternative hypotheses:** [remaining possibilities and check status]
- **Limitations:** [environment, data, trial counts, missing log sources]
- **Next verification step:** [action, held conditions, expected outcome]
- **Owner:** [assignee]
- **Update deadline:** [date/time and timezone]
```

Never leave critical fields blank without explanation. Write `not applicable` if irrelevant, or `unknown` paired with who will investigate if undecided. Link to evidence stored with proper access permissions; never paste tokens, personal data, or sensitive payloads into tickets.

## 9. Updating Conclusions as New Evidence Arrives

Investigations evolve across rounds. Never overwrite prior assessments in a way that erases why earlier decisions were made. Each update should note timestamp, author, new evidence, confidence shifts, and impact on next steps.

Example history:

| Version | New Evidence | Change in Assessment |
| --- | --- | --- |
| V1 | Single HTTP 500; logs lack correlation | Low confidence; could be app or dependency |
| V2 | Trace links request to exception in pricing function | Medium confidence; suspect input data |
| V3 | Minimal payload reproduces steadily; changing null removes error | High confidence in proximate cause |
| V4 | Schema review shows validation omitted on this endpoint | Strengthens root cause around missing validation; inspect sibling endpoints sharing model |

Table versions are illustrative. When new evidence refutes an earlier conclusion, update candidly and document why. Never cling to a hypothesis merely because you invested effort in it.

## 10. Turning Conclusions into Testing and Maintenance Actions

Analysis conclusions must drive concrete actions in the test suite or operations:

- **Confirmed defect:** file or link ticket with reproduction conditions and fix acceptance criteria.
- **Regression test:** add a test guarding the violated invariant or failing condition, preferring minimal data and clear assertions.
- **Flaky test:** preserve attempt history, seeds, runners, and failure rates; address timing, data, or resource issues before tweaking retry policies.
- **Evidence gap:** improve log, trace, screenshot, correlation ID, or metadata capture right where faults originate.
- **Environment error:** update configuration, health checks, fixtures, or setup steps; verify changes do not mask product defects.
- **Broad risk scope:** identify additional regression tests and target environments/versions requiring checks.

Every action needs an owner, deadline, completion criteria, and link back to the conclusion. Never treat filing a ticket or adding retries as solving the defect. Post-fix, run the reproducer, related regressions, and needed environment checks, recording outcomes in the same record.

## 11. Common Pitfalls When Writing Conclusions

| Poor Phrasing | Issue | Better Phrasing |
| --- | --- | --- |
| "Backend failed" | Omits service, request, and evidence | "Request `req-...` to order service returned 500; linked log shows exception in pricing function" |
| "Caused by cache" | Presents hypothesis as settled fact | "Cache is a medium-confidence hypothesis; cache hit vs. miss comparison not yet run" |
| "Fixed" | Omits verification conditions | "Fix passed reproducer 10/10 times on staging at commit..." |
| "Not reproducible" | Omits tried conditions and trial counts | "Did not reproduce in 20 runs on runner X; runner Y and snapshot Z not yet tested" |
| "Flaky, bumped retries" | Masks symptom without finding cause | "Test failed 2/30 times; correlate seed, wait times, and resource state before adjusting retry policy" |
| "Root cause is user entered bad input" | Blames user instead of inspecting safeguards | "Validation currently fails to handle this case; need to check business rules and input validation layer" |

Conclusions must remain neutral, concrete, and focused on systems, conditions, and evidence. Never assign personal blame when data demonstrates technical behavior.

## 12. Completion Criteria

A failure analysis conclusion report is ready for handoff when:

- Observed facts are separated from interpretations and conclusions.
- Symptoms, proximate causes, contributing factors, and root causes are cleanly distinguished.
- Confidence level follows clear criteria and is justified by evidence.
- Key competing hypotheses and ways to test them are recorded.
- Limitations across environments, data, run counts, and evidence sources are explicit.
- Next verification steps specify questions, actions, conditions, expected outcomes, owner, and deadline.
- Conclusions link back to test runs, commits/artifacts, and reproduction evidence.
- Remediation actions, regression tests, or telemetry improvements carry clear acceptance criteria.

Before closing an investigation round, ask someone outside the investigation to read the conclusion and answer three questions: can they tell facts from hypotheses, can they locate supporting evidence, and do they know the exact next step? If any answer is vague, add missing citations, limitations, or discriminating checks. A clear conclusion lets others pick up seamlessly without re-investigating from scratch.
