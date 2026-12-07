# Using Bits Investigation and Evaluating Provided Evidence

## 1. Desired Outcomes

When an alert fires, the on-call engineer needs to know where the system is impacted, which data supports the current explanation, and what next step can reduce uncertainty or mitigate impact. Bits Investigation assists this workflow by gathering and analyzing information. The operator's value lies in verifying whether the explanation has the right scope, is traceable, and gives sufficient basis for decisions.

Within the **Correlation and Investigation** chapter of the Datadog module, this lesson focuses on a practical workflow: supplying context to an investigation, reading findings, verifying telemetry, and handing off conclusions. The workflow connects metrics, logs, APM traces, system changes, and operational details rather than judging each signal in isolation.

After completing this lesson, you should be able to:

- Formulate an investigation request with clear service, environment, time range, and symptoms.
- Separate observations, hypotheses, conclusions, and recommendations in a response.
- Open underlying data to verify key claims.
- Identify missing, unrepresentative, or contradictory evidence.
- Choose next steps suited to certainty level and impact.
- Write a record allowing colleagues to re-verify findings.

All service names, numbers, evidence IDs, and scenarios below are **simulated examples constructed by the lesson**. They are not outputs taken from a real Datadog organization.

## 2. How Bits Investigation Fits into Investigative Work

Datadog describes Bits Investigation as an AI agent for investigating production incidents: forming hypotheses, collecting telemetry, and adjusting reasoning as findings emerge. Current documentation notes the product is not supported on listed government Datadog sites. Check your site and availability in your organization before practicing; feature details in this lesson were checked on 2026-11-29. [Bits Investigation Overview](https://docs.datadoghq.com/bits_ai/bits_investigation/)

Useful output helps the on-call connect the chain:

```text
Reported symptom
    → affected scope
    → inspected data
    → supported hypotheses
    → remaining gaps
    → next step with an owner
```

For example, “requests are slow because of the database” is not specific enough for decision-making. A helpful explanation must specify which route is slow, which time window, which wait segment traces show, whether server-side database telemetry exists, and what alternative explanations remain.

In this lesson, findings are evaluated across three layers:

| Evaluation layer | Question |
| --- | --- |
| Accurate data | Do the queries and values reflect what is being described? |
| Valid reasoning | Does the data genuinely support the stated mechanism? |
| Sufficient for decision | Given remaining uncertainty, which action fits and who owns it? |

The three layers can yield different verdicts. A completely accurate chart can still be used to infer an overly strong causal claim. A partially unconfirmed root cause can still warrant a sensible mitigation step.

## 3. Prepare Permissions, Data Sources, and Practice Scope

The `bits_investigations_read` permission allows viewing; `bits_investigations_write` allows running and configuring investigations. Custom Roles may require an administrator to grant permissions. Rate-limit settings cap automated investigations in a 24-hour window; manual launches remain possible once reached. Multi-alert monitor groups count toward the limit. [Investigation Permissions and Limits](https://docs.datadoghq.com/bits_ai/bits_investigation/configure/)

Before practicing on a real account, prepare:

| Input | What to confirm | Consequence if skipped |
| --- | --- | --- |
| Organization and site | You are viewing where the incident actually lives | Reading the wrong similarly named system |
| Service identity | Canonical name and names used per source | Missing or mis-merging data |
| Environment and region | Corresponding tags exist | Staging data leaking into production |
| Time | Start, end, timezone, and baseline | Comparing mismatched periods |
| Data entry points | Related monitors, dashboards, logs, or traces | Request lacks concrete starting points |
| Action scope | View-only, run investigation, or remediation rights | Unclear which operations introduce changes |
| Followers | Who receives results and when updates are due | Investigation ends without a decision-maker |

You do not need every integration enabled just to begin. Pick sources capable of answering the question asked, then note clearly which sources are disconnected or inaccessible. Access errors must be logged as observation limitations, not proof that the target system is trouble-free.

## 4. Submit a Verifiable Request

A specific request helps readers judge whether an investigation is staying on track. Use absolute timestamps and exact scope names instead of shifting phrases like “just now,” “main service,” or “everyone.”

Self-authored request example:

```text
Investigate checkout-api in env:prod, region:ap-southeast-1.
Incident window: 2026-11-25 10:00–10:15 UTC.
Baseline: 2026-11-25 09:45–10:00 UTC.

Symptoms:
- POST /orders error rate rose around 10:02 UTC.
- Caller-side latency rose over the same period.
- Impact on other routes not yet determined.

Please distinguish:
1. Observations taken directly from data.
2. Hypotheses explaining mechanisms.
3. Contradictory or missing evidence.

For major claims, state source, query, scope, and time range.
If expanding to a dependency, state why and specify the new scope.
Recent changes around that time may be reviewed as candidates to verify.
No remediation actions requested yet.
```

In a live environment, attach real verified URLs. Never place fabricated URLs into operational records. If the on-call has an initial hunch, label it “initial hypothesis”; readers must know what is an observed symptom versus a search direction.

A prompt like “prove the recent deploy slowed down the database” presupposes the desired conclusion. Rephrase as “cross-check the deploy against error onset and examine alternative explanations too.” The second framing surfaces evidence that might refute the initial guess.

## 5. Launch and Read the Investigation Path

From a supported monitor, open its status page and click **Investigate with Bits Investigation**, then confirm the exact alert and group. You can also open **New Investigation** to enter symptoms, tags, time range, and linked telemetry. Auto-Investigate triggers when a monitor transitions to Alert; Warn, No Data, renotifications, and test notifications do not trigger auto-investigations. [Start an Investigation](https://docs.datadoghq.com/bits_ai/bits_investigation/investigate_issues/)

Documentation describes two views: **Investigation Steps** to follow steps and **Hypothesis Tree** to visualize paths after completion. Outcomes can return conclusions with evidence or **inconclusive** when data is insufficient. [Read Investigation Results](https://docs.datadoghq.com/bits_ai/bits_investigation/investigate_issues/)

In practice, read in this order:

1. Verify inputs match your question.
2. Read the summary to grasp the main explanation path.
3. Select claims that affect decisions.
4. Open supporting steps and underlying data for each claim.
5. Record what is supported, what is missing, and the next step.

You do not need to read every query with equal priority. If remediation relies on the hypothesis “client pool is too small,” verify pool configuration and pool-wait metrics before spending time on a tangential branch.

```mermaid
flowchart TD
    A["Lock question and scope"] --> B["Open or run investigation"]
    B --> C["Pick key claims"]
    C --> D["Open underlying data"]
    D --> E{"Sufficient basis for claim?"}
    E -- "Sufficient within known scope" --> F["Record conclusion and limits"]
    E -- "Missing or contradictory" --> G["Ask follow-up question"]
    G --> D
    F --> H["Choose action and verification method"]
```

This diagram is an evaluation workflow proposed by the lesson. It does not describe internal product states.

## 6. Separate Observations, Hypotheses, Conclusions, and Recommendations

A paragraph often blends multiple levels of certainty. Separating them exposes leaps in reasoning.

| Statement type | Simulated example | What must be checked |
| --- | --- | --- |
| Observation | Over 15 minutes there were 960 failed requests out of 12,000 requests | Counters, denominator, time range |
| Hypothesis | Pool waiting caused timeouts | Wait signs, config, time sequence |
| Conclusion | Reduced pool is the strongest causal candidate | Competing hypotheses, mechanism evidence |
| Recommendation | Restore old config on canary group | Target resource, approver, how outcome is measured |

Consider the sentence: “New deploy caused database errors, so restart checkout.” There are at least three claims to unpack: the deploy is involved; the database is where errors originate; restarting mitigates impact. Evidence for the first claim does not automatically support the other two.

A verification note can be written like this:

```text
Claim to evaluate: Database processing is slow.
Basis currently cited: Client span calling pricing stretched out.
Direct observation: Caller-observed duration increased.
Unknown: Pool wait time, network, and server-side processing.
Interim conclusion: Insufficient to attribute to database processing.
Next step: Cross-check client waits and dependency-side telemetry.
```

Labels like “supported,” “insufficient,” and “contradicted” in the note are lesson conventions. Do not assume they are built-in status labels in the Datadog UI.

## 7. Maintain an Evidence Ledger

Re-verifiable evidence needs more than a chart screenshot. Keep query, scope, and observation conditions.

| Field | What to record |
| --- | --- |
| ID | E01, E02, E03 for referencing in the brief |
| Source | Metric, log, trace, change record, config, or doc |
| Scope | Service, env, region, route, version, host, or cohort |
| Time | From, to, timezone; timestamp when data was read |
| Retrieval | Filters, grouping, aggregation, or sampling criteria |
| Observation | Values, units, denominator, and actually observed events |
| Interpretation | Claim supported by the data within that scope |
| Limitations | Small sample, missing tags, late data, missing permissions, or blind spots |
| Link | Real URL to source, if available |
| Verifier | Person who opened and checked the data |

You do not need to paste every log into one document. Keep the minimum needed to support reasoning while preserving links to sources per organizational rules.

Three quick checks for each entry:

- If you swapped the service name while keeping the same numbers, could a reader tell?
- If someone opens the document tomorrow, can they find the exact same time window again?
- If a query returns empty, is it clear whether zero events happened or visibility is lacking?

If any answer is vague, add descriptive context before elevating the conclusion.

## 8. Verify a Metric-Based Claim

Suppose an investigation states: “Checkout errors jumped 16x.” To evaluate it, find both numerator and denominator rather than glancing solely at an error-count curve.

In simulated data:

| Phase | Total requests | Failed requests | Error rate |
| --- | ---: | ---: | ---: |
| Baseline 09:45–10:00 UTC | 12,000 | 60 | 0.5% |
| Incident 10:00–10:15 UTC | 12,000 | 960 | 8.0% |

Calculation:

```text
Baseline error rate = 60 / 12,000 = 0.005 = 0.5%
Incident error rate = 960 / 12,000 = 0.08  = 8.0%

Absolute increase   = 8.0% - 0.5% = 7.5 percentage points
Ratio of rates      = 8.0 / 0.5 = 16
```

In this example, “16x” is accurate for the rate ratio. Saying “increased 7.5%” does not express the same quantity as “increased 7.5 percentage points.” When reporting, include both underlying rates so readers grasp impact scale.

If request counts had doubled during the incident, comparing error counts alone would mislead. If route mix shifted, service-wide rate could rise even if no individual route worsened. Therefore, also check breakdowns by route, version, or region matching the question.

For latency, record clearly:

- Which layer the metric or calculation measures.
- Actual unit and display unit.
- Average or percentile; which request set is included.
- Window and aggregation method.
- Whether fast and slow cohorts are being mixed together.

Do not average p95s across multiple cohorts and treat that as overall p95. Also do not add p95 wait time to p95 processing time and call it total p95, because they can belong to different requests. To decompose a request, pick a concrete trace and examine that request's own intervals.

Tagging a claim as “true within the recorded route and window” prevents it from inflating into a conclusion for all customers or the entire day.

## 9. Verify Logs, Traces, and Observability Gaps

Logs capture events; traces follow request paths. Datadog supports correlation via trace ID, span ID, and `env`, `service`, `version` parsed into log attributes. Logs and traces are sampled independently; a log with a trace ID whose trace cannot be opened may happen because the trace was neither ingested nor retained. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

When a claim cites logs, open raw logs and check:

| Question | Example issue caught |
| --- | --- |
| Which service and environment? | Identical error actually came from staging |
| What does the timestamp represent? | Ingestion time mistaken for event occurrence |
| Does the event link to a specific request? | Two nearby lines assumed to share a request |
| Is this a failure or a retried step that succeeded? | Error logs counted as failed requests |
| Are events duplicated or logged multiple times per fault? | Single request counted several times |
| Does data adequately cover the window? | Missing logs treated as zero errors |

For traces, pick at least one failed or slow request and one matching successful request to compare. Read parent–child relations, resources, versions, and timing; check whether the long segment sits in the client, a queue, or dependency processing.

Retention governs searchability post-ingestion. Datadog separates span-retention filters from full-trace retention filters; retained sets can have differing criteria, including biases toward errors or high latency. Retention does not alter what the Agent collected and sent. [Trace retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

Thus, “10 of 12 viewed traces are slow” describes only those 12 selected traces. Inferring a traffic-wide rate requires knowing sampling selection and an appropriate denominator. One crisp trace explains mechanism for that request; it does not prove system-wide prevalence.

When a dependency span is missing, record “dependency-side processing was not observed in this trace.” Do not substitute “dependency was not called” or “dependency is definitely healthy.” Gaps may stem from instrumentation, propagation, sampling, retention, or query filters; inspect specific possibilities before concluding.

## 10. Evaluate Reasoning and Causality

Google SRE presents troubleshooting as forming hypotheses and seeking confirming or refuting evidence, via observation or controlled changes. It also warns that correlation can stem from common causes, coincidence, or anchoring on past incidents. When impact is high, mitigation and evidence preservation may happen before root cause is finalized. [Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/)

Use this question checklist to evaluate reasoning in the exercise:

| Dimension | Question to answer |
| --- | --- |
| Timing order | Did the suspected factor appear before or after the symptom? |
| Mechanism | By what path could that factor cause the symptom? |
| Scope | Was the affected cohort actually exposed to that factor? |
| Control | What happened to a similar cohort not exposed to that factor? |
| Alternatives | Was there a load spike, config change, or shared dependency? |
| Contradictions | Do any observations clash with the current explanation? |
| Intervention | If one factor changes, does the outcome shift as predicted? |
| Confounders | Were there concurrent changes or traffic differences adding noise? |

This is a tool for sharpening arguments, not a Datadog probability scoring rubric. Do not write “95% confident” without a calculation and probability model producing it.

For instance, a deploy at 09:56 followed by errors rising at 10:02 makes the deploy a worthy candidate. Yet a config change at 10:01 affecting both old and new versions may explain the data better. If only the new version errors, that points differently than both versions degrading together.

Attach certainty labels tied to evidence:

- **Observed:** counters and logs confirm errors increased in the selected scope.
- **Supported:** pool wait rises in alignment with timeouts and reduced pool config.
- **Indistinguishable:** cannot yet separate network from server for the remaining segment.
- **Contradicted within measured scope:** “only new version fails” conflicts with old-version metrics.
- **Needs further verification:** one canary result does not yet represent all regions.

Evidence refuting one hypothesis does not automatically confirm every remaining hypothesis.

## 11. Simulated Scenario: Deploy, Database, or Client Pool

Suppose you are on-call for `checkout-api`. An investigation provides a simulated initial claim: “Release v2.8 slowed down the pricing database; recommend restarting checkout.” This is the response to evaluate in this exercise, not a real product quote.

Exercise scope:

```text
Organization: simulated practice environment
Service: checkout-api
Environment: prod
Region: ap-southeast-1
Route: POST /orders
Date: 2026-11-25
Baseline: 09:45–10:00 UTC
Incident: 10:00–10:15 UTC
```

Provided evidence ledger:

| ID | Source and scope | Simulated observation | Limitation |
| --- | --- | --- | --- |
| E01 | Route request counters, same env and region | Baseline 60/12,000 errors; incident 960/12,000 errors | Route-wide aggregate, does not classify cause |
| E02 | Release record and route metrics by version | v2.8 receives 20% traffic at 09:56; after 10:02 both v2.7 and v2.8 error rates rise | Both groups not fully matched by request type |
| E03 | Config history and effective config of both versions | At 10:01 client pool limit to pricing drops from 80 to 8; applies to both versions | Need to know when pods applied the config |
| E04 | Checkout pool-wait telemetry across both versions | Pool-wait p95 rises from 18 ms to 640 ms after 10:01 | Percentile does not directly tie to each failed request |
| E05 | Pricing server processing telemetry in region | Processing p95 moves from 45 ms to 47 ms; no matching server jump | Does not cover time before requests reach server |
| E06 | Two retained slow traces with dedicated wait spans | Trace A: client 850 ms, pool wait 710 ms; Trace B: client 910 ms, pool wait 770 ms | Two requests show mechanism, not all traffic |
| E07 | Sample of 12 traces selected for investigation | 10 slow traces; 2 lack full dependency spans | Selection prioritizes slow requests |
| E08 | Simulated canary 10:18–10:21 | Group restored to pool 80 has 14/2,000 errors; pool 8 group has 156/2,000 errors | Need to verify traffic mix and concurrent changes |
| E09 | Route metrics 10:21–10:36 post broad restore | 84/12,000 errors, or 0.7%; pool wait dropped | Need to check other regions and remaining errors |

The p95 figures in the table are separate statistics. E06 provides examples on concrete requests; never subtract the two p95s in E04 and E05 to compute time for an imaginary request.

In a real record, every E entry requires URL, query, and verifier. The table uses pre-built data so there are no links to a live Datadog account.

## 12. Evaluate Hypotheses Against the Evidence Ledger

### Hypothesis H1: Only v2.8 Code Causes Errors

E02 weakens “only v2.8,” because v2.7 also saw rising errors in the same window. Still, the new version could strain a shared resource and affect the old version. Evaluating that requires checking load, call paths, and shared resources; do not dismiss every role of the deploy solely because the old version also failed.

Appropriate phrasing: “Current evidence contradicts the hypothesis that errors occur only in requests running v2.8. An indirect role of the deploy remains undetermined.”

### Hypothesis H2: Pricing Processing Is Slow on the Server

E05 shows no server-side latency jump commensurate with client-observed latency. E06 places most of the time in both sample requests on checkout-side pool waiting. Together these weaken attributing the whole incident to server processing.

Limitations still to note: E05 does not measure time before requests reach the server; E06 has only two requests. Do not use them to conclude pricing was never slow at any time or region.

### Hypothesis H3: Reduced Pool Causes Queueing in Checkout

E03 shows a config change preceding the error rise, E04 shows pool wait rising, and E06 illustrates the mechanism on requests. E08 adds post-intervention observation: restoring the pool aligns with a lower error rate in the canary cohort. E09 shows improvement after broad restoration.

This chain supports H3 more strongly than two events merely happening close in time. Still, confirm effective config per pod, canary comparability, and concurrent changes. Conclusions should reflect those conditions.

| Initial claim | Assessment in lesson |
| --- | --- |
| “v2.8 is the sole source of errors” | Contradicted by E02; indirect effect remains possible |
| “pricing server slowed proportionally” | Not supported by E05; E06 points to client wait |
| “client pool is the leading candidate” | Supported by E03, E04, E06, E08, and E09 |
| “restarting checkout will fix it” | No dedicated evidence for restart effectiveness |
| “incident is completely over” | E09 shows reduced impact; remaining errors and other scopes still need checking |

An interim conclusion can read:

```text
In checkout-api/prod/ap-southeast-1, reducing the client pool limit
from 80 to 8 is the most strongly supported causal candidate.
Config history, pool wait, and two traces fit requests queueing
before calling pricing. Post-restore outcomes also align.

Indirect role of deploy v2.8, coverage outside this region, and causes
of remaining errors remain unconfirmed. Need to cross-check pod-level
effective config, canary traffic mix, and concurrent change logs.
```

This conclusion tells the recipient both the main investigation direction and what remains undetermined.

## 13. Ask Follow-Up Questions to Clarify Evidence

Chat on the investigation page runs on Bits Chat. Docs note it requires **Bits Chat Access** along with appropriate investigation read permissions; write permission for investigations is not required to chat. Messages count toward Bits Chat usage. Chat can leverage investigation details, telemetry, incident info, services, and supported docs. [Chat with Bits Investigation](https://docs.datadoghq.com/bits_ai/bits_investigation/chat_bits_investigation/)

These self-authored questions help interrogate the simulated investigation:

```text
1. Regarding "pricing server is slow," specify the server-side evidence
   and separate it from client-side duration.

2. E02 shows both old and new versions saw rising errors. How must the
   v2.8-only hypothesis be revised? What indirect explanations exist?

3. Among the queries used, which expanded to other regions or dropped
   the route filter? State why.

4. What does missing dependency spans in two traces leave unobserved?
   Which data-loss causes should be checked?

5. How would the conclusion change if the canary group had a different
   traffic mix than the control group?

6. List evidence that could refute the client-pool hypothesis.
   Prefer low-impact checks that do not alter the system.
```

Do not judge a response simply because it echoes words from your prompt. Open links, verify queries are accurate, and confirm data supports the explanation. Follow-up questions can surface new findings, which still must be entered into the evidence ledger.

If a newer answer diverges from an earlier one, keep version trails: which statement changed, which evidence prompted it, and which decisions are impacted. Updating a conclusion upon new data is progress.

## 14. What to Do When Data Is Insufficient to Conclude

An inconclusive investigation still adds value if it clarifies what was ruled out and what data must be added. Do not force every question to yield one single cause when observational scope is missing.

Distinguish these scenarios:

| Scenario | Accurate phrasing | Next step |
| --- | --- | --- |
| Right query, full source, zero matches | No events seen under stated conditions and window | Evaluate whether that condition properly tests the hypothesis |
| Query has wrong service or env name | Hypothesis untested due to wrong scope | Fix mapping and re-run |
| Source inaccessible | Source unobserved due to permissions or connectivity | Ask responsible owner to confirm access |
| Trace missing spans | Uninstrumented gap could not be decomposed | Check instrumentation and additional sources |
| Two sources disagree | Discrepancy unexplained | Compare definitions, timing, sampling, and filters |
| Only one sample request | Mechanism example on this request | Seek suitable source to assess prevalence |
| Improvement after intervention | Observation aligns with hypothesis | Check concurrent changes and durability of improvement |

A “more data needed” note should include a concrete plan:

```text
Gap: Unknown which pods received pool=8 config before 10:02 UTC.
Why needed: Must verify link between effective config and error cohort.
Sources needed: Per-pod config revision, applied timestamp,
                error and pool-wait metrics by pod cohort.
Owner: Checkout runtime owner.
What could change conclusion:
- Pods without the config still show pool wait and similar errors.
- Pods with the config do not exhibit the predicted mechanism.
Update milestone: After completing historical data cross-check.
```

Not every gap warrants immediately increasing collection. First inspect existing data, field semantics, and query scope. If adding instrumentation or retention is needed, define the question to answer, collection duration, owner, and expected data volume. Retaining broader logs or traces raises costs and cannot recover uncollected past data.

Also define a stopping point: when no historical source suffices to distinguish two hypotheses, log that limit and design observability for next time. Re-running the same question over the same data rarely yields fresh insight.

## 15. Turn Findings into Evaluable Actions

Bits can suggest code, triage, or infrastructure fixes. Current docs describe manual recommendations, approval-gated actions, and autonomous remediation in Preview with guardrails. Always check actual configs, target resources, and active policies before acting. Docs also cover a **Verify Resolution** step; monitor windows may still hold pre-fix errors preventing immediate green recovery. [Bits Remediation](https://docs.datadoghq.com/bits_ai/bits_remediation/)

In this learning scenario, separate two decisions:

| Decision | Key inputs | Example |
| --- | --- | --- |
| What reduces current impact? | Impact, recoverability, risk, and reversibility | Restore known-good pool setting on canary scope |
| What prevents recurrence? | Verified mechanism and triggering conditions | Review config, load testing, and rollout process |

A restart might temporarily clear queues only for errors to return if config remains 8. Things improving after a restart does not prove the restart addressed a durable cause. Evaluate proposals by prediction: which factor does this action change, and why should that improve specific signals?

Self-authored decision template, for exercise analysis only:

```text
Goal: Reduce POST /orders timeouts.
Candidate action: Restore pool from 8 to 80 on canary group.
Basis: E03, E04, E06.
Preconditions:
- Confirm dependency can handle expected connection count.
- Confirm exact service, env, region, and resource group.
- Assign owner and rollback path if metrics degrade.

Predictions:
- Pool wait drops.
- Route error rate and latency improve.
- No excessive connection pressure emerges on pricing.

Verification:
- Compare same request types over a long enough window.
- Monitor both client and dependency.
- Note concurrent changes.
- Check remaining errors and groups outside canary.

Stop or rollback criteria:
- Dependency shows signs of overload.
- Error rate worsens or impact scope widens.
```

This template is not an executable command. On real accounts, implementation choices must align with active operational workflows, permissions, and policies.

After acting, distinguish “command succeeded,” “config took effect,” “symptoms dropped,” and “recovery criteria met.” Those four events can occur at four separate timestamps. Marking an action done based solely on exit code ignores whether the system actually improved.

With E09, you can report errors dropped from 8.0% to 0.7% in the measured scope. Baseline is 0.5%, so inspect remaining errors and observation time before declaring complete return to normal.

## 16. Improve Context and Feedback for Next Time

Datadog documentation lists three knowledge sources: runbooks, `bits.md`, and feedback/memories. `bits.md` is managed under **Bits Investigation > Settings > Bits.md**, with scope options for Investigations and Chat. Conclusions and feedback from prior investigations can become memories; users can view and delete memories in Monitor Management. [Knowledge Sources](https://docs.datadoghq.com/bits_ai/bits_investigation/knowledge_sources/)

Datadog recommends specific rules on name mapping, telemetry sources, and runbooks; feedback should state clearly what is right or wrong with supporting evidence. You can use Bits Chat to check updated context and re-run a known investigation to assess impact. [Improve Bits Investigation Accuracy](https://docs.datadoghq.com/bits_ai/bits_investigation/improve_accuracy/)

Lesson-authored context example, requiring system-owner sign-off before real use:

```markdown
## Mapping for checkout investigations
- Canonical name: checkout-api.
- Monitors use service:checkout_api.
- APM and logs use service:checkout-api.
- When pivoting sources, explicitly record applied mapping.

## Interpreting measurements
- client_total_ms includes client-side pool wait time.
- pricing_server_ms measures only from server request receipt.
- Difference between two percentile stats is not one request's duration.

## Pool investigations
- Cross-check per-pod effective config before inferring from config history.
- Compare errors and pool waits by version, region, and config cohort.
- If wait spans are absent, log the observation limit.
```

This is a documentation example; the lesson does not require creating config files in a real system.

Unhelpful feedback:

```text
Wrong conclusion. Don't blame the database next time.
```

Clearer feedback for the simulated scenario:

```text
Claiming pricing server is the primary cause is unsupported.
E05 shows server latency did not rise proportionally. E03 and E04
show client pool dropped and wait rose in both v2.7 and v2.8.
E06 illustrates pool wait on two requests; E08 and E09 align
with post-restore improvement.

Next time separate client duration, pool wait, and server handling,
and check effective config. Indirect role of deploy and impact outside
this region remain undetermined.
```

If final cause is still unconfirmed, frame feedback as a bounded correction. Avoid turning an active hypothesis into “established fact” for future runs. Old memories should also be reviewed whenever architecture, service names, or configs change.

## 17. Manage Usage and Evaluate Effectiveness

Revoking a user's permissions does not automatically stop auto-investigations already enabled on monitors. To stop them, check Auto-Investigate settings or organizational controls described in the documentation. Audit Trail captures events for manual runs, tool executions, and investigation config edits. [Usage Controls](https://docs.datadoghq.com/bits_ai/bits_investigation/configure/)

In an operations team, track these questions:

- Which investigations answered the question actually needed?
- Which conclusions did owners verify with underlying data?
- How often did scope have to be corrected due to missing tags or mappings?
- Which sources were frequently inaccessible or data-poor?
- Which recommendations led to reduced impact once applied?
- What costs arose from investigations, chat, and added telemetry?

Short time-to-conclusion is a useful metric, yet insufficient to measure accuracy. A fast conclusion pointing at the wrong dependency can prolong remediation. When comparing efficiency across periods, consider incident difficulty, context volume, and instrumentation changes.

An internal tracking template:

| Tracked item | Example in exercise |
| --- | --- |
| Question to answer | Why did POST /orders errors rise? |
| Time to investigation direction | When pool wait was identified as candidate |
| Verification time | When config, metrics, and traces were cross-checked |
| Operator correction | Dropped server-slowness inference from client span alone |
| Supplemental data | Per-pod effective config |
| Operational outcome | Error rate dropped within measured scope |
| Remaining gaps | Other regions, traffic mix, residual errors |

This table helps evaluate whether AI workflows support real decisions or merely generate extra text. Do not increase investigation count just to game metrics if the real bottleneck lies in input data quality.

## 18. Exercise and Handoff Brief

### Part A: Evaluate Provided Conclusions

Use E01–E09 to produce a brief containing:

1. Scope and main symptom.
2. Three hypotheses H1, H2, H3.
3. Supporting, contradicting, and missing evidence for each hypothesis.
4. Current conclusion with appropriate certainty level.
5. One next verification step and one candidate mitigation action.
6. How to verify the action worked.

No Datadog account is required for this part. When working in an authorized practice environment, apply the same format with real data and real links.

### Part B: Spot Reasoning Errors

Explain the flaw in each statement:

| Statement to evaluate | Answer direction |
| --- | --- |
| “10/12 slow traces means 83.3% of traffic is slow” | Traces selected prioritizing high latency; no basis to represent all traffic |
| “Cannot open trace ID so log correlation is misconfigured” | Trace may not have been ingested or retained; check source |
| “Deploy occurred near error time so rollback is definitely right” | Check scope, mechanism, and concurrent changes |
| “Pricing p95 is stable so dependency cannot be involved” | Metric has scope and limits; may exclude pre-server wait |
| “Canary improved proves all regions recovered” | Canary only provides observations for measured cohort and time |
| “System improved after restart so cause is fixed” | Check effective config, durability, and fault mechanism |
| “Conclusion has many links so it can be approved right away” | Must open sources, confirm scope, and check what content actually supports |

### Part C: Hand Off to Next Shift

Self-authored brief template:

```text
QUESTION
Why did checkout-api POST /orders errors increase?

SCOPE
prod / ap-southeast-1
Baseline: 2026-11-25 09:45–10:00 UTC
Incident: 2026-11-25 10:00–10:15 UTC
Post-simulated-action: 10:21–10:36 UTC

VERIFIED OBSERVATIONS
E01: Error rate 0.5% → 8.0%.
E03: Pool limit 80 → 8 before symptom rise.
E04: Pool wait rose across both versions.
E06: Two sample requests show large pool wait.
E09: Post-restore, residual errors 0.7% in measured scope.

CURRENT ASSESSMENT
Reduced client pool is the most strongly supported causal candidate.
Data does not support blaming pricing server for all errors.

LIMITATIONS
Pod-level effective config not yet fully checked.
Canary needs traffic mix and concurrent change comparison.
Outside regions and causes of residual errors unconfirmed.

NEXT ACTIONS
Checkout runtime owner cross-checks pod config revisions.
Service owner reviews residual errors after 10:21 UTC.
On-call checks other regions before updating recovery scope.

LINKS
In real records: investigation URL, monitor, queries, and traces.
In this lesson: using E IDs since data is completely simulated.

CONCLUSION HISTORY
Initially: suspected deploy slowed pricing server.
After cross-check: prioritized client pool hypothesis.
Reasons for change: E02, E03, E04, E05, and E06.
```

A recipient passes the check when they can point to which data supports the conclusion, what could change the conclusion, and who owns the remaining work.

## 19. Reference Documentation for Practice

The official pages below are for checking feature behavior and investigation methods; they do not validate the lesson's simulated data:

- [Bits Investigation](https://docs.datadoghq.com/bits_ai/bits_investigation/): product concepts and scope.
- [Investigate Issues](https://docs.datadoghq.com/bits_ai/bits_investigation/investigate_issues/): launching and reading investigations.
- [Integrations and Settings](https://docs.datadoghq.com/bits_ai/bits_investigation/configure/): permissions, integrations, and usage limits.
- [Chat with Bits Investigation](https://docs.datadoghq.com/bits_ai/bits_investigation/chat_bits_investigation/): follow-up questions in investigation context.
- [Knowledge Sources](https://docs.datadoghq.com/bits_ai/bits_investigation/knowledge_sources/): runbooks, context, and memories.
- [Improve Bits Investigation Accuracy](https://docs.datadoghq.com/bits_ai/bits_investigation/improve_accuracy/): improving data and feedback.
- [Bits Remediation](https://docs.datadoghq.com/bits_ai/bits_remediation/): remediation proposals, action modes, and verification.
- [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/): limits of searchable trace data.
- [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/): signal linkage and missing-trace cases.
- [Google SRE: Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/): hypotheses, verification, and mitigation.

When wrapping up an investigation, save the answered question, verified evidence, remaining limitations, and next step with an accountable owner.
