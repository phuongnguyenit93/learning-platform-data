# Writing postmortems and separating causation from correlation

A newly recovered system does not mean the team understands why it broke. Error rates dropping after a rollback, CPU rising alongside latency, or a deployment right before an incident are all clues. Turning clues into conclusions too early can make a postmortem prescribe actions that fail to stop the next recurrence.

This lesson belongs to the **Incident Response** chapter, guiding how to write postmortems in a Datadog context using metrics, logs, APM traces, timelines, and change evidence. The focus is testable reasoning: what happened, which mechanism explains it, what stays unknown, and what actions improve the system. All data, services, and timestamps illustrated are fabricated for the lab; this lesson does not create docs on live accounts or send anything externally.

## 1. Postmortems document outages to improve systems

A postmortem summarizes impact, progression, analysis, and post-incident actions. It must help readers who missed the incident understand context and decision rationale.

A useful document answers:

- What did users or the business suffer, and in what scope?
- What was observed, and from which sources?
- Which mechanisms or conditions contributed to the impact?
- Why did detection, coordination, or recovery unfold as observed?
- Which concrete actions reduce recurrence risk or limit consequences?

Google SRE encourages blameless postmortems focused on contributing factors and systemic conditions rather than blaming individuals. This approach helps capture real decision context during response. [Google SRE: Postmortem Culture](https://sre.google/sre-book/postmortem-culture/)

Blameless does not mean ignoring actions. Record honestly who executed what when traceability requires it, while explaining through facts and operating conditions rather than judging motives.

For example, "on-call made a mistake" does not improve the system. "Runbook lacked a region check condition, and the UI defaulted to whole-service scope, so load-shedding applied more broadly than intended" pinpoints verifiable, improvable gaps.

## 2. Choose structure before dumping every chart

A fabricated lesson structure:

| Section | Required content |
|---|---|
| Summary | Symptoms, impact, duration, and post-response status |
| System context | Functional flow, dependencies, and relevant conditions |
| Impact | Audience, unit, denominator, scope, and certainty |
| Timeline | Events, observations, decisions, and evidence over time |
| Analysis | Hypotheses, mechanisms, supporting/contradicting evidence |
| Contributing factors | Conditions letting faults occur, spread, or resist handling |
| Response review | What worked well, what slowed response, what was missing |
| Actions | Owner, priority, review milestone, and verification criteria |
| Limitations | Missing data, assumptions, and unresolved questions |

This table is a writing recommendation, not a list of mandatory Datadog fields.

The summary should stand on its own even if readers never open links. "Checkout timeouts in a request subset in region lab-a, mitigated with transaction reconciliation ongoing" says far more than "see attached dashboard."

Do not paste entire chat logs into analysis. Keep the timeline tight enough to reconstruct progression with links where needed, then explain major conclusions clearly in prose.

## 3. Document evidence so it stays re-readable

A clean chart screenshot alone cannot reproduce the exact question asked. Every piece of evidence needs scope and measurement details attached.

Lab evidence template:

```text
Evidence ID: E-01
Source: checkout request metric in lab environment
Window: 2026-11-29 09:00–09:20 +07:00
Filters: service=checkout-lab, env=prod, region=lab-a
Aggregation and unit: timeout requests / total requests in same set
Observed result: 90 / 600 requests in stated window
Limits: not yet converted to unique users or unique orders
Link: matching query/chart in permitted viewing environment
```

Filter names in the template describe scope, not exact query syntax for a specific signal type. Actual syntax differs across metrics, logs, and traces.

Commonly useful source groups:

| Source | Questions it can support | Limits to record |
|---|---|---|
| Metrics | Degree, timing, and scope of degradation | Aggregation, unit, gaps, and denominator shifts |
| Logs | What happened inside a component | Not every request logs fully |
| Traces | Request path and timing in observed executions | Coverage, sampling, missing spans or instrumentation |
| Change data | Version, config, rollout, application timing | Rollout start differs from all instances applying it |
| Business sources | Order/transaction outcomes in permitted scope | Update lag, reconciliation method, uniqueness |
| Response timeline | What the team knew and did | Note timestamps may lag event timestamps |

Never treat "no logs found" as "no error" without confirming the source actually captures that case.

Keep minimum sufficient evidence for decisions; do not turn on full capture indefinitely instead of sharpening questions. Retention windows, viewing rights, and collection cost are operational constraints when designing evidence.

## 4. Timelines must separate events from when they became known

In Datadog, timelines hold incident progression and allow responder notes with appropriate timestamps. [Incident Timeline docs](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

An analytical timeline should show both what happened and the evidence informing the team. Fabricated example:

| Time +07:00 | Event/observation | When recorded or verified | Source |
|---|---|---|---|
| 09:00 | Version B rollout started | Change log existed at 09:00 | E-02 |
| 09:03 | Queue wait began rising in lab set | Verified later via stored data | E-03 |
| 09:07 | Monitor alerted checkout timeouts | Team learned at 09:07 | E-01 |
| 09:10 | Team suspected rollout connection | Hypothesis logged at 09:10 | Note H-01 |
| 09:15 | Mitigation started | Action logged at same time | E-04 |
| 09:20 | Metrics returned to acceptable levels in check set | Verified via designated sources | E-05 |

"Team suspected rollout at 09:10" is an event during response, not a conclusion that rollout caused the failure.

Include full dates and timezones. When clocks, ingestion, or time buckets allow only minute-level precision, do not infer second-by-second ordering from aggregated charts.

When adjusting timestamps after investigation, keep the rationale. Never rewrite the timeline to look as if on-call knew facts unavailable at the time.

## 5. Correlation and causation answer two different questions

**Correlation** states that quantities or events move together in observed patterns. **Causation** states that changing one factor produces a difference in another under stated conditions.

In operations:

- "CPU and latency rose together" describes an observation.
- "High CPU slowed requests via insufficient processing time" is a mechanism hypothesis.
- "CPU limits were a causal factor raising latency in this incident" is a conclusion needing matching evidence.

Google SRE notes that co-moving signals can share a common cause or merely coincide. Troubleshooting requires forming hypotheses and testing evidence rather than stopping at two matching chart curves. [Google SRE: Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/)

Fabricated hypothesis example:

```mermaid
flowchart LR
    T["Traffic rises"] --> C["CPU rises"]
    T --> Q["Queue lengthens"]
    Q --> L["Latency rises"]
```

In this model, traffic can explain both CPU and latency. Looking at CPU–latency alone cannot distinguish whether CPU directly causes latency, participates in the mechanism, or merely reflects higher load.

The diagram expresses a hypothesis, not proof the arrows hold. Each critical arrow needs supporting mechanism and data.

Judea Pearl's foundational work separates observational questions from interventional questions and highlights the role of assumptions in causal inference. Practically in postmortems: charts alone never supply all assumptions needed to conclude causation. [Pearl: Causal inference in statistics—An overview](https://escholarship.org/uc/item/1sv6k47m)

## 6. Classify observations, hypotheses, and conclusions

Fabricated recording structure:

| Statement type | Example | What needs adding? |
|---|---|---|
| Observation | Timeouts rose after rollout B began | Source, scope, window, time precision |
| Hypothesis | B may shrink the connection pool | Actual config, wait mechanism, alternative conditions |
| Supporting evidence | Instance B had smaller pool and higher queue wait | Check load and environment comparability |
| Contradicting evidence | A group of B with old config saw no wait rise | Verify that group is truly comparable |
| Qualified conclusion | Pool config contributed under reproduced load conditions | State reproduction limits and remaining unknowns |
| Undetermined | Source of CPU increase not proven | State question and next verification |

Do not attach confidence percentages without calibrated methods. Labels like "confirmed within scope," "supported with limitations," and "undetermined" beat arbitrary figures like 97%.

A good conclusion is only as strong as evidence allows. You can be certain users saw timeouts in a window while remaining uncertain of the generating mechanism; keep those two certainties separate.

When new evidence contradicts an initial hypothesis, update analysis and state what shifted. Keep disproven hypotheses when they explain a response decision or help future teams avoid repeating the same dead end.

## 7. Compare matching request types before blaming a version

A version with a higher aggregate error rate is not necessarily worse. Request groups can differ by route, tenant, region, or load.

Fabricated data:

| Version | Route group | Requests | Errors | Error rate |
|---|---|---:|---:|---:|
| A | Light route | 900 | 9 | 1% |
| A | Heavy route | 100 | 20 | 20% |
| B | Light route | 100 | 1 | 1% |
| B | Heavy route | 900 | 180 | 20% |

Aggregate A is 29/1,000 = 2.9%; aggregate B is 181/1,000 = 18.1%. Yet within each route group, A and B have identical rates. The aggregate difference is explained by request mix in the lab data, not proof version B introduced bugs.

When comparing cohorts, state necessary comparability conditions: same function, environment, region, window, signal type, and counting method. Also ask why requests routed to each cohort; routing itself can depend on whatever failed.

Simply slicing by many tags does not automatically yield a valid causal comparison. Unmeasured confounders, missing data, or outage-induced routing shifts may exist. Cohort splits must follow system understanding and specific questions.

Appropriate phrasing:

```text
Across recorded requests, version B shows a higher overall error rate than A.
After stratifying by route type in the lab sample, no rate difference appears.
Load distribution and routing must be checked before attributing the gap to version B.
```

This table is an illustrative math example, not Datadog measurement data or proof new versions are harmless.

## 8. Look for mechanisms, not just nearby timestamps

A causal hypothesis must explain the path from change to impact.

Lab hypothesis:

```mermaid
flowchart LR
    V["Config shipped with version B"] --> P["Smaller pool limit"]
    P --> W["Requests wait for connection"]
    W --> T["Checkout exceeds deadline"]
    T --> R["Retries spike in next window"]
    R --> C["Processing load / CPU rises further"]
```

The diagram prompts verification questions:

1. What pool value was actually applied, on which instances, and starting when?
2. Under matching load, did the pool hit its limit and did queue wait rise?
3. Do timeouts appear in the wait segment matching that mechanism?
4. Do requests bypassing this pool show the same symptoms?
5. Did retries start after timeouts with evidence of adding load?

Higher CPU may be a downstream consequence of retries rather than the initiating event. Coarse aggregated charts can make both appear simultaneous.

Each source plays a distinct role: metrics show magnitude and trends; logs can capture applied config; traces show observed request paths; change records show which version/config was present. No single source answers everything.

If a dependency span is long, inspect what duration it includes. Never conclude a slow database execution when most time went to connection waiting or client-side queuing.

In the postmortem, tie every mechanism step to evidence. Keep unmeasured steps marked as gaps or hypotheses instead of drawing solid arrows and calling the whole chain proven.

## 9. Successful rollbacks mitigate without isolating every cause

Suppose at 09:15 the team did three things together:

```text
- Rolled back version B.
- Increased worker count.
- Shifted some traffic off region lab-a.
```

Then timeouts dropped at 09:20. You can write "impact decreased following this set of measures." You cannot write "rollback proved B was the sole cause."

Concurrent changes make individual effects hard to isolate. Natural load drop, warming caches, or an upstream dependency recovering may also contribute.

Controlled intervention is useful evidence, yet requires stating what changed, what stayed constant, and observation limits. Observational and interventional inference both rely on assumptions matched to the question. [Pearl: assumptions in causal inference](https://escholarship.org/uc/item/1sv6k47m)

Once stable, an authorized lab plan can compare pool configs in an isolated environment under defined synthetic load. Never reproduce failures in production just to write a stronger postmortem sentence.

Reproduction supports a mechanism under tested conditions; it does not prove every production instance or customer hit the exact same mechanism. Cross-check against incident evidence.

If individual measure impacts cannot be separated, record that limitation explicitly. A qualified conclusion beats an overconfident claim exceeding the evidence.

## 10. Maintain multiple hypotheses and falsification criteria

A hypothesis table avoids cherry-picking data favoring one preferred story.

Fabricated example:

| Hypothesis | Testable prediction | Missing or contradicting evidence |
|---|---|---|
| H1: small pool config causes wait | Effective config changed; queue wait rose in affected set | One group with old pool lacks symptoms; need load comparison |
| H2: traffic shift is main factor | Volume or request mix shifted in relevant set | Are there errors in cohort with matching load and old config? |
| H3: slow database execution | Matching DB execution time increase exists | Long traces with steady DB execution time weaken this |
| H4: network loss between components | Matching connect errors, retransmits, or timeouts exist | Insufficient network coverage prevents ruling out |
| H5: instrumentation changed | Measurement shifts without business impact | Needs cross-check against independent business source |

The table is a test plan, not an auto-generated Datadog tool or proof H1 is true.

For each hypothesis, ask: if false, what fact would show it? If every fact gets explained away to preserve a hypothesis, that argument is untestable.

Never treat "no contradicting evidence found" as confirmation, especially when needed sources aren't collected. Missing data stays visible in the table instead of vanishing from the doc.

Google SRE describes troubleshooting as iteratively proposing and testing hypotheses via observation or controlled changes. The table applies that specifically to the lesson scenario. [Google SRE: hypothesis testing method](https://sre.google/sre-book/effective-troubleshooting/)

## 11. Separate triggers, mechanisms, and contributing factors

An incident often has multiple areas to improve. Writing only "deployment caused errors" misses conditions allowing the fault to happen or spread.

Lab analysis can separate:

| Element | Fabricated example |
|---|---|
| Trigger | New config started applying during rollout |
| Failure mechanism | Pool insufficient under relevant load; requests waited past deadline |
| Enabling condition | Missing validation on config values and load testing on critical path |
| Amplifying factor | Retries added work in the subsequent window |
| Prolonging factor | Default dashboard did not separate queue wait from execution time |
| Mitigation | Group of changes reducing load or changing config |
| Prevention | Config checks, blast-radius limits, and verification under fitting load |

This breakdown applies when data supports each row; not every outage needs all seven rows filled.

Avoid stopping explanations at "person A changed config." Ask why the system accepted that change, whether pre-rollout checks sufficed, how blast radius was bounded, and what responders could see.

Nor must every incident be forced into one single root cause. When multiple conditions interact, describe interactions and evidence. When cause stays undetermined, propose detection or mitigation improvements while investigation continues.

## 12. Generate a postmortem draft in Datadog

Per current documentation, once an incident is Resolved, open **Post-Incident**, select a template, and click **Generate Postmortem**. The document is created in the template's destination and linked to the incident. Creation requires Incidents Write; viewing a Notebook requires Notebooks Read. [Incident Postmortems docs](https://docs.datadoghq.com/incident_response/incident_management/post_incident/postmortems/)

Before acting in a permitted environment, prepare:

1. Right incident and impact fields verified to current knowledge.
2. Timeline holding key milestones, explicitly marking inconclusive hypotheses.
3. Template and storage destination suited to readers.
4. Owner to finalize the draft and contacts supplying evidence.
5. Viewing permissions on target doc and critical links.

This is content prep; do not flip an incident to Resolved just to make the generate button appear if closure criteria aren't met.

Datadog uses template variables to populate incident data into postmortems. For instance `{{incident.title}}`, `{{incident.severity}}`, and `{{incident.commander}}` pull corresponding fields; they do not validate source accuracy. [Postmortem Templates docs](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/templates/#postmortems)

Once generated, review auto-populated sections and sources. A Root Cause typed hurriedly mid-response may still be a hypothesis; do not treat it as proven just because a template rendered it.

## 13. Templates support structure, not reasoning

Illustrative template snippet:

```text
Title: {{incident.title}}
Severity: {{incident.severity}}
Coordinator: {{incident.commander}}

Impact summary:
Evidence and scope:
Timeline:
Hypotheses and test results:
Supported mechanism / contributing factors:
Limitations and open questions:
Actions and verification criteria:
```

Everything after the variables is a fabricated structure, not a saved template. Pick real variables from current docs and UI rather than inventing variable names for nonexistent data.

In Datadog Notebooks, `{{incident.card}}` embeds a live-updating card; `{{incident.follow-ups}}` displays the follow-up list. Docs limit both capabilities to Notebooks. Thus distinguish live-updating blocks from the static analysis record at review time. [Postmortem template variables docs](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/templates/#template-variables-for-postmortems)

If using AI variables, output is a draft to accept, edit, or discard. A fluent summary proves neither causation nor accuracy; cross-check against sources and keep open questions. [AI variables docs](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/templates/#template-variables-for-postmortems)

Docs note AI variables populate when generated from Post-Incident; generating postmortems via Workflow actions leaves those variables blank. Do not assume both generation paths always produce identical output. [Generate postmortem with Workflow Automation docs](https://docs.datadoghq.com/incident_response/incident_management/post_incident/postmortems/#generate-a-postmortem-with-workflow-automation)

Practice requires only a structured draft with evidence. No need to turn on AI, wire integrations, or build workflows to learn calibrated postmortem writing.

## 14. Turn findings into verifiable actions

Every action should pinpoint a gap to fix, an owner, and how to prove effectiveness. "Be more careful when deploying" is unverifiable and leaves the same system conditions intact.

Lab action examples:

| Type | Fabricated action | Expected verification criterion |
|---|---|---|
| Prevent fault condition | Add pool config validation per agreed contract | Out-of-range values rejected in config delivery path |
| Early detection | Track queue wait and pool usage for relevant service | Known lab scenario detected accurately with sufficient context |
| Bound consequences | Review cross-layer retry and timeout bounds | Under permitted simulated fault, no retry load amplification past target |
| Aid mitigation | Add scope checks before execution in runbook | Lab on-call executes cleanly with explicit permissions, data, and bounds |
| Improve evidence | Log effective config value with matching version | Instance/version/config cross-checkable during investigations |

These actions are lab examples, not prescriptions to apply identical pool, retry, or timeout values to every system. Design according to verified mechanisms and conditions.

Each action should specify:

```text
Gap to address:
Owner:
Priority and reason:
Change scope:
Review milestone / target date:
Acceptance criteria:
Verification evidence:
Dependencies or risks to evaluate:
Work tracking link:
```

Closing a ticket does not prove the goal was met. If a task is "add metric," confirm which question it answers and whether it appears in the right scope.

Datadog supports managing incident follow-ups in Post-Incident and displaying them in postmortem Notebooks via matching variables. Use that capability to connect analysis to live work per organizational setup. [Incident Follow-ups docs](https://docs.datadoghq.com/incident_response/incident_management/post_incident/follow-ups/)

Prioritize a valuable, owned set of actions. A long untracked list makes a doc look thorough while critical gaps stay open.

## 15. Example complete yet bounded conclusion

This section supplies **hypothetical** facts for the same checkout scenario, not real test or investigation outputs.

### 15.1. Evidence provided in lab

| ID | Fabricated fact |
|---|---|
| E-01 | Timeouts rose in defined checkout request set |
| E-02 | Rollout B started before error window |
| E-03 | Effective pool value on relevant instances changed from old config to smaller config |
| E-04 | Queue wait rose on path using that pool; no matching rise in DB execution time in measured set |
| E-05 | Impact dropped after simultaneous rollback, worker increase, and traffic shift |
| E-06 | In isolated lab under defined load, smaller pool reproduced wait and timeouts; old config did not in same comparison |
| E-07 | Data coverage insufficient to precisely quantify retry impact across all of production |

Real-world figures or conditions require links, methods, and viewing permissions. This table only supplies data for reasoning practice.

### 15.2. Phrasing exceeding evidence

```text
Version B caused all checkout errors.
Rollback proved the cause and completely solved it.
High CPU was due to a slow database.
No remaining work needed.
```

Those sentences ignore multiple gaps: concurrent mitigations weren't separated, database lacked slowness evidence in measured sets, retries weren't quantified, and "all errors" exceeds data scope.

### 15.3. More calibrated phrasing

```text
Within verified requests and instances, evidence supports that the smaller pool
configuration shipped with rollout B was a contributing factor increasing queue wait
and pushing checkout requests past deadlines.

Assessment rests on effective config, per-path wait data, and lab reproduction
under defined load. Evidence is insufficient to attribute every CPU spike or
every checkout error to the same mechanism.

Impact dropped following combined rollback, worker scaling, and traffic shifting.
Incident data does not isolate individual effects of each measure.

Retries may amplify load, though system-wide impact remains unquantified.
Evidence and retry bounds need improvement in follow-up work.
```

This conclusion supports deciding actions while keeping limits clear. It does not force waiting until every single request is explained before fixing clear gaps.

### 15.4. Actions tied to analysis

From that conclusion, config validation and queue-wait visibility stand on firmer ground than merely adding CPU. Still, evaluate change designs before deploying.

Without E-03 or E-06, conclusions must be weaker. Write "pool config is a hypothesis to test" and create evidence-gathering work. Never keep the same strong conclusion after removing its decisive evidence.

## 16. Organize review before treating the document as done

Reviews need people who know the system and reviewers able to challenge reasoning chains. Incident participants supply context, while someone unfamiliar with the story helps spot leaps in logic.

Google SRE Workbook emphasizes multiple reviewers and feedback loops in postmortems to catch missed contributing factors and track improvement actions. [Google SRE Workbook: Postmortem Culture](https://sre.google/workbook/postmortem-culture/)

Review questions for the lab scenario:

- Is customer impact separated from infrastructure signals?
- Does every strong claim have matching evidence and scope?
- Are alternative hypotheses left unexamined?
- Does the timeline show accurately when info became known?
- Was group mitigation success mistaken for rollback's isolated effect?
- Do actions address analyzed mechanisms or gaps?
- Do unknowns have owners or valid stopping reasons?

This teaches how to review documents under organizational processes; it does not mean a lab exercise was vetted by an engineering board.

Datadog tracks postmortems via Draft, In Review, Completed statuses and an owner (defaulting to creator). This status belongs to the postmortem doc, not the incident. [Postmortem status and owner docs](https://docs.datadoghq.com/incident_response/incident_management/post_incident/postmortems/#postmortem-status-and-owner)

Postmortem Completed also does not mean all follow-ups are deployed. Track document progress separately from system improvement progress.

If disagreements on cause persist, preserve shared facts and disputed points. Review aims for a better explanation, not forcing consensus on one sentence just to close status.

## 17. Keep evidence readable and share within the right scope

Datadog Notebooks combine text with graphs; each graph can use its own timeframe or follow the Notebook's global time. When presenting incidents, lock absolute windows and record filters so readers do not accidentally view "last 15 minutes" days later. [Graphs in Notebooks docs](https://docs.datadoghq.com/notebooks/#graphs-in-notebooks)

An evidence record should keep:

- Time range, timezone, query, and aggregation.
- Metric name, unit, or field definition where needed for explanation.
- Service/environment/region/version scope.
- Key findings alongside source limits.
- Links to permitted data and signs indicating retention expiration.

Do not assume links or live graphs are immutable copies. When saving snapshots or exports per policy, record creation time and conditions; images still require units, filters, and descriptions to prevent misreading.

Datadog docs warn: a postmortem Notebook from a private incident can be viewed by anyone with Notebooks Read, even if they lack permission for the private incident. Check target doc permissions before inserting sensitive material. [Postmortem permissions docs](https://docs.datadoghq.com/incident_response/incident_management/post_incident/postmortems/#permissions)

Do not assume incident, chat, and external doc permissions match. Include sufficient detail to explain while keeping secrets or personal data in controlled sources rather than copying widely.

Before sharing per workflow, verify intended readers can open primary links. A key conclusion backed only by evidence inside the author's private view is hard to audit or reuse.

## 18. Exercise: writing a postmortem from incomplete data

Can be done completely on paper drafts; no need to create Notebooks or call APIs.

### 18.1. Input facts

```text
10:00 — Version B rollout starts in region lab-a.
10:03 — Checkout timeout rate and CPU rise together in measured set.
10:05 — User reports of not receiving order confirmations.
10:08 — Team hypothesizes B is involved; effective config not yet pulled from all instances.
10:12 — Simultaneously rolled back, reduced traffic, and scaled up workers.
10:18 — Metrics in check set return to acceptable levels.
10:25 — Reconciled lab transaction set; incident handled per workflow.
```

These facts do not yet establish version B as cause, CPU as cause, or which measure drove recovery.

### 18.2. Analysis task

Write three separate parts:

1. **Existing observations:** preserve source, scope, and timing.
2. **Hypotheses to test:** at least two distinct explanations.
3. **Current defensible conclusion:** how strong can it be, and with what limits?

For the hypothesis "B changed pool config," list evidence that would weaken it—for example, no effective config change in the failing set, or queue wait failing to match the mechanism under fair comparison.

Do not invent missing facts like "database had no errors," "traffic stayed constant," or "all users recovered." You can propose sources to check, keeping them clearly marked as open work.

### 18.3. Writing task

Draft summary, impact, timeline, hypothesis table, analysis, limitations, and two actions with owners and acceptance criteria.

One action can collect effective config by version to test the hypothesis; another can improve queue-wait detection. Base actions on open questions and risks rather than picking a conclusion just to justify pre-selected tasks.

### 18.4. Datadog draft generation task

Describe steps for a permitted environment: pick incident, check template/destination/permissions, generate from Post-Incident after meeting criteria, then audit populated text and links.

List at least two items requiring review after auto-fill: inaccurate impact or timestamps; initial root cause still only a hypothesis; links failing to open; AI-generated suggestions mismatching evidence.

Exercise work is evaluated by ability to justify decisions, not chart count or page length.

## 19. Confusions to avoid

| Confusion | Appropriate phrasing or check |
|---|---|
| Happened after deployment so caused by deployment | Verify mechanism, rollout scope, and alternative hypotheses |
| Two matching chart lines prove causation | Check common causes, direction of effect, and measurement bias |
| High CPU is always the starting point | Check sequence and whether CPU rose from retries or load |
| Rollback resolved errors so it is sole proof | Note concurrent edits and limits on isolating effects |
| Version with higher aggregate error rate must be worse | Compare request mix and cohort conditions |
| No error logs seen so component ruled out | Verify source coverage and retention |
| Long dependency span means dependency executed slowly | Separate client wait, connection wait, and execution time |
| Auto-populated Root Cause in incident means proven | Inspect source and verification status of the claim |
| Complete AI-written text means evidence exists | Verify each key claim and preserve limitations |
| Blameless means omitting human actions | Record actions honestly alongside context and system conditions |
| Doc Completed means all actions finished | Track follow-ups and effectiveness evidence separately |
| Document must always have one single root cause | Describe interacting factors when supported; state unknown when needed |

A postmortem does not need to feign certainty to be useful. It needs to clarify what is understood well enough to act on and what remains to be learned.

## 20. Reusable postmortem handoff template

The fabricated template below is text to fill in, not an API schema:

```text
Incident / postmortem:
Document owner / participants:
Document status / review milestone:

Summary:
Impact scope, unit, denominator:
Impact start / end, timezone, certainty:
Detection / declaration / recovery / resolution:
System flow context:

Timeline and evidence IDs:
Catalog of queries / graphs / logs / traces / changes:
Coverage, sampling, retention, or clock limits:

Observations:
Primary and alternative hypotheses:
Supporting / contradicting evidence:
Supported mechanism:
Trigger / contributing factors / amplifying factors:
Mitigations and limits on isolating effect:
Scoped conclusion:
Undetermined items:

What worked in response:
What slowed response or lacked info:
Actions, owners, priority, review milestone:
Acceptance criteria and verification evidence:
Document permissions / links / sharing scope:
```

Learners complete the lesson when they can structure a suitable postmortem in Datadog, explain the difference between observation and causation, and defend conclusions using mechanisms and scoped evidence. In the checkout scenario, they should spot limits of aggregate comparisons and multi-change rollbacks, then propose measurable actions without personal blame.

A postmortem's value lies in helping the team make better system decisions. Staying honest with facts, surfacing unknowns, and tracking improvements until verified makes the record valuable for future operations.