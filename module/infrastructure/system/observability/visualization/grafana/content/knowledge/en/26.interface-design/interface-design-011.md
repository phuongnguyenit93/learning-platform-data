# Evaluating Dashboards Using Real Viewer Tasks

## 1. Lesson Objectives

In the **Interface Design** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to design dashboards that query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Viewers rely on Explore, panels, variables, transformations, cross-signal links, and access permissions to analyze incidents. Consequently, a dashboard only creates value when it enables viewers to **make sound decisions or execute required operational tasks** in their real context.

A dashboard can look polished, load fast, and throw zero query errors yet still fail completely: on-call cannot spot the failing service; support staff cannot tell whether customers are impacted; newcomers miss that environment is set to staging; or a data link from a p95 spike opens traces in the wrong time range. Such flaws are hard to catch if the dashboard author merely checks whether “panels show numbers”.

**Task-based evaluation** asks representative users to perform goal-oriented operational tasks using the dashboard while observers watch their workflow, verify their conclusions, and record points of friction. The subject under evaluation is **the dashboard inside real work**, not colors or layouts in isolation.

After this lesson, learners can:

1. Distinguish technical panel checks, visual reviews, and task-based evaluations.
2. Recruit participants representing Viewer, on-call, service owner, or support roles.
3. Convert operational needs into scenarios with clear context, goals, and verifiable completion criteria.
4. Prepare test data, permissions, time ranges, and reference answers without leaking answers to participants.
5. Design tasks verifying RED, USE, service navigation, log lookup, and metric-to-trace drilldown.
6. Observe discoverability, completion speed, accuracy, and detours.
7. Separate UI flaws, data flaws, permission flaws, query flaws, and domain-knowledge gaps.
8. Test No data states, All/multi-value variables, timezones, stale data, and slow-loading panels.
9. Evaluate accessibility, readability, small screens, and mouse-free navigation where supported.
10. Prioritize fixes, retest against identical criteria, and maintain dashboards across their lifecycle.

> **Scope:** Service names, scenarios, timestamps, and metrics in this lesson are **hypothetical training scenarios**, not observed production telemetry. Menu locations and Grafana features depend on version, plugins, edition, and permissions; verify against your live environment before applying.

## 2. Why “Accurate Numbers” Are Not Enough

There are at least four distinct quality layers:

| Layer | Audit Question | Example |
|---|---|---|
| **Data and formulas** | Does the query measure the right quantity, population, and unit? | HTTP 5xx ratio computed from numerator and denominator sharing scope |
| **Presentation** | Do viewers read title, axes, colors, legends, and caveats accurately? | p95 latency uses time units, not % |
| **Interaction** | Can users pick service/time range and follow drilldowns cleanly? | Select checkout prod, then open logs keeping full context |
| **Task completion** | Do viewers reach valid conclusions or next steps? | Identify payment dependency as hypothesis to investigate, backed by evidence |

The first three layers are necessary yet **do not guarantee the fourth**. Five accurate charts organized by technology layer rather than on-call questions force viewers to bounce constantly between dashboards, Explore, tickets, and runbooks.

### 2.1. Which Decisions Must a Dashboard Support?

Ask before building or evaluating:

- In the first 30 seconds, must on-call know **whether user-facing degradation exists**?
- In the next few minutes, must they pinpoint **which service, route, region, or instance shifted**?
- To verify, which **log entries, traces, or resource metrics** do they need?
- Afterward, what **action** must follow: triage, file a ticket, page an owner, roll back, or dig deeper?
- Do viewers hold sufficient permissions and context to complete the entire flow?

Never write vague goals like “dashboard must be user-friendly”. Specify observable outcomes: “On-call identifies the affected service, time window, and opens at least one matching trace.”

### 2.2. RED, USE, and Investigation Signals

On application dashboards, **RED** (Rate, Errors, Duration) captures request symptoms; **USE** (Utilization, Saturation, Errors) monitors infrastructure resources; **logs** and **traces** inspect discrete events and request paths. Evaluation participants do not need to open every panel—they need to choose **the right signal for the question**.

~~~mermaid
flowchart TD
    A[Viewer task: investigate slow API] --> B[RED: rate / errors / duration]
    B --> C{Significant shift?}
    C -->|Yes| D[Isolate service, route, and time window]
    C -->|No| E[Verify scope, data freshness, and SLO]
    D --> F[USE: CPU, memory, disk, network]
    D --> G[Logs: errors, timeouts, deploys]
    D --> H[Traces: dependencies and slow spans]
    F --> I[Form evidence-backed hypothesis]
    G --> I
    H --> I
    E --> I
~~~

The “right” outcome does not always mean instantly proving root cause. For an overview dashboard, success can mean **recognizing the symptom and transitioning to detailed tools** with full context intact.

## 3. Identifying Viewers, Roles, and Usage Context

Dashboards serve groups with diverse needs and backgrounds. You cannot evaluate usability using the panel author logged in as Admin who already knows every query.

### 3.1. Role — Task Matrix

| Role | Typical Question | Desired Action | Common Friction |
|---|---|---|---|
| On-call/SRE | Which service is failing and how severe is the impact? | Isolate service, time range, hypothesize, drill down | Too many charts, wrong variables, lost context |
| Service owner/developer | Which endpoint is slow and which span burns time? | Filter routes, compare versions, open Tempo trace | Metric labels mismatch trace attributes |
| Incident commander | Blast radius, start time, recovery status? | Summarize timeline and coordinate response | Panels using mismatched time ranges or populations |
| Support/operations | Are users hitting failures in a region? | Check status, link to guidance/reports | Overly technical PromQL wording or missing permissions |
| Team lead | Long-term trends, bottlenecks, capacity risks? | Compare periods, prioritize backlog | Instant values only without historical baselines |

Never guess needs from job titles alone. Conduct short interviews or shadow real shifts, asking about the last time they opened the dashboard: **what question they asked, what they tried, and how they decided**.

### 3.2. Context Shapes Interaction

- **Urgent vs. routine:** triaging a 2 a.m. page differs from weekly capacity reviews.
- **Device:** large NOC wallboard, laptop, or mobile phone.
- **Permissions:** Viewers read dashboards without editing; Explore/datasource access depends on RBAC.
- **Domain knowledge:** newcomers do not know metric names, UIDs, or how Prometheus, Loki, and Tempo relate.
- **Environment:** single tenant, multiple environments, or multiple clusters.
- **Reliability:** sampled traces, ingestion lag, or temporarily down exporters.

### 3.3. Recruiting Participants

To uncover initial usability flaws, start with **a few participants representing key task roles** rather than inviting only dashboard experts. Small groups uncover qualitative bugs well, yet **cannot support statistical generalizations across the entire organization**. For quantitative A/B comparisons, design consistent sample sizes and metrics.

Never test solely with Editor/Admin accounts: elevated privileges mask RBAC blocks that real Viewers encounter.

## 4. Turning Needs into Verifiable Tasks

A strong test scenario includes:

1. **Context:** where the event occurred and which role receives the prompt.
2. **Goal:** what the viewer must find or decide.
3. **Starting point:** initial dashboard/URL, role, and starting time range.
4. **Required evidence:** service, route, time window, value/assessment, matching log/trace.
5. **Completion criteria:** observable criteria independent of facilitator intuition.
6. **Guardrails:** never edit production data, expose secrets, or execute live remediations.

### 4.1. Weak vs. Strong Scenarios

**Avoid:**

> Switch environment to prod, check the panel on row 2, open Explore, choose Loki, and click the link on the right.

Step-by-step instructions test instruction-following rather than **independent discoverability**.

**Prefer:**

> You just received a report that checkout payments may be slow in production. Use the dashboard to identify when the anomaly began, which route/service is involved, and gather one supporting piece of evidence to propose the next investigation step.

Participants choose their own path; observers record whether they find accurate info, lose context, or miss signals.

### 4.2. Closed vs. Open Tasks

| Type | Purpose | Example |
|---|---|---|
| **Closed** | Verify one specific answer or action | “Name the service showing elevated 5xx during the window” |
| **Open** | Test investigation/triage strategy | “What should the next investigation step be, and why?” |
| **Workflow** | Test multi-step context transfer | “From the p95 spike find a trace, then verify in logs” |
| **Exception** | Test degraded or missing-data states | “A panel reports No data; what can you safely conclude?” |

Combine all four types. Relying solely on closed tasks creates dashboards tuned for trivia rather than real debugging.

### 4.3. Do Not Leak the Answer

In participant prompts, avoid hints like “open the error rate panel” or “check payment timeouts” when **finding the right panel/signal** is part of the test. Keep the reference answer key separate until after the session.

## 5. Preparing a Reliable Test Environment

If participants test against shifting random live data, outcomes reflect “the incident happened to disappear” rather than dashboard quality.

### 5.1. Prefer Repeatable Test Data

Approaches:

- **Replay/synthetic lab:** generate controlled synthetic metrics/logs/traces free of secrets/PII.
- **Fixed historical window:** pick an approved past window still within retention; lock an absolute time range.
- **Sandbox dashboard copy:** tweak layouts, titles, or links without impacting production.
- **Sanitized screenshots/prototypes:** good for readability checks, yet cannot test live variables, queries, or drilldowns.

Never trigger real faults in production solely for usability testing unless part of a separately approved, risk-controlled game day.

### 5.2. Illustrative Fixture Dataset as Reference Answer Key

Suppose a lab contains **purely illustrative** signals over 09:00–10:00 on 2026-12-08 (Asia/Ho_Chi_Minh):

| Signal | Scenario Data | Valid Viewer Takeaway |
|---|---|---|
| HTTP p95 duration | Checkout route `/checkout` rises from ~220 ms to 950 ms during 09:20–09:35 | Route-specific latency anomaly |
| HTTP 5xx ratio | Checkout rises from ~0.2% to 3.1% over same window | Request error symptom present |
| Request rate | Near baseline, no notable surge | Insufficient evidence of traffic spike |
| Checkout node CPU | ~35–50%, no clear saturation in lab | CPU is not the top hypothesis |
| Loki logs | Multiple `payment_upstream_timeout` events during 09:22–09:34 | Dependency timeout signal present |
| Tempo trace | Reference trace has 1.3s payment client span | Aids path debugging; insufficient alone for full system root cause |

These figures are **not survey data or production telemetry**; they illustrate building tasks and answer keys. Adapt to your lab's actual reproducible data while maintaining a verifiable reference answer key.

### 5.3. Check Time, Timezone, and Refresh

- Specify exact dates, times, and timezones in tasks.
- For historical incidents, lock an **absolute range** so everyone inspects the identical event.
- For live data, log session start time and refresh interval.
- Pause auto-refresh or freeze lab fixtures when consistent views are required.
- Verify queries have enough samples for `rate()`, histograms, and transformations.

### 5.4. Check Permissions

Provision exact test roles: Viewer able to access dashboards, restricted user lacking folder/datasource rights, Editor if panel editing is in scope. Never let Admin accounts stand in for Viewer outcomes.

### 5.5. Verify Data Sources Before the Session

In Grafana Explore or Query inspector, confirm:

- Prometheus returns data across the target window.
- Loki holds expected logs under the right tenant/labels.
- Tempo opens the reference trace.
- `environment`, `service`, and `instance` variables populate properly.
- All data links point to accurate dashboards/Explore/Tempo without leaking secrets in URLs.

If an unintended datasource outage disrupts testing, flag the session as compromised and fix the environment rather than blaming the dashboard.

## 6. Designing Tasks Around Operational Questions

A baseline test suite should include **one detection task**, **one investigation task**, **one cross-signal correlation task**, **one exception-state task**, and **one sharing task**.

| ID | Task | Primary Role | Success Criteria | Evidence |
|---|---|---|---|---|
| T1 | Identify affected service/route and timing | On-call | Accurate population, timing, and symptom type | RED panels, filters, time range |
| T2 | Evaluate CPU saturation hypothesis | Service owner | Uses USE without confusing utilization and saturation | CPU busy, queue/PSI, or missing-metric caveat noted |
| T3 | Find matching error log and trace | Developer | Opens Loki/Tempo keeping context, cites proper evidence | Log timestamp and trace/span |
| T4 | Interpret a No data panel | On-call/Viewer | Never turns No data into 0 or healthy | `up`/query/labels, conditional conclusion |
| T5 | Share incident state with teammates | Incident commander | Valid scope/permissions link, zero secrets | URL, time window, two-sentence summary |
| T6 | Switch environment or service | Support/Viewer | Never mixes prod and staging; understands All/multi-select | Variable values, titles/legends |

### 6.1. Task Prioritization

Not all tasks weigh equally. Incident triage outweighs cosmetic theme toggling.

- **Core:** identifying impact, scope, time range, accurate drilldown.
- **Supporting:** period comparison, exports, runbook links, display preferences.
- **Exceptions:** handling missing data or Viewer permission boundaries without false conclusions.

### 6.2. Using Equivalent Tasks to Compare Layouts

To compare layouts A and B, run tasks matched in difficulty, data, role, and timing. Counterbalance presentation order across participants so learning from A does not artificially speed up B. With small sample sizes, treat findings as **qualitative observations**, avoiding statistical superiority claims.

## 7. Writing Reference Answer Keys and Scoring Rubrics

Before inviting viewers, write a private **answer key** defining completion. Answers should remain appropriately conditional, never forcing participants to declare root cause when evidence is incomplete.

### 7.1. Example Answer Key for T1

Based on section 5's scenario:

- **Service:** checkout; **route:** `/checkout`; **environment:** production.
- **Time:** roughly 09:20–09:35 (+07:00).
- **Symptoms:** HTTP p95 and HTTP 5xx ratio rose; never call 5xx ratio “customer failure rate”.
- **Evidence:** both RED panels matching service, route, and time range.
- **Valid conclusion:** “Latency/errors spiked on checkout route `/checkout`; inspect downstream dependencies next.”

Never score “pass” if a viewer reads 950 ms while accidentally filtering staging or the wrong time range.

### 7.2. Example Answer Key for T2

A participant might state:

> CPU busy did not rise enough to support a CPU saturation hypothesis during the incident window. We should check queue/PSI/throttling alongside request latency; current evidence does not implicate CPU as root cause.

This answer is **cautious and methodologically sound**. Never push testers to “conclude CPU caused it” simply because a CPU panel sits on screen.

### 7.3. 0–3 Task Rubric

| Score | Meaning | Observation |
|---|---|---|
| 0 — Fail | Failed to locate evidence or reached a dangerous/wrong conclusion | Confused environment, read No data as zero errors |
| 1 — Partial | Located signal yet missed scope/unit or needed heavy guidance | Found p95 yet missed route/time |
| 2 — Pass | Completed task accurately with valid evidence and minor assistance | Identified service/time and stated caveat |
| 3 — Strong | Completed accurately with sound reasoning and cross-checks | RED → logs/trace, ruled out unsupported hypotheses |

Set **hard gating criteria** on critical tasks: accurate scope and timezone, zero sensitive data leaks, zero hazardous false conclusions. A high overall score **never excuses** permission leaks or dangerous errors.

## 8. Running an Evaluation Session Properly

### 8.1. Session Roles

- **Participant:** representative user executing tasks in Grafana.
- **Facilitator:** reads prompts, observes, never guides clicks.
- **Note-taker** (can be same person): logs timestamps, detours, quotes, outcomes, and errors.
- **Lab custodian:** verifies data and permissions ahead of time; avoids live query edits mid-session unlogged.

Short on staff? Start with one participant and one facilitator and scale up later. Label small trials honestly as exploratory rather than organization-wide proof.

### 8.2. Neutral Opening Script

> You are performing normal operational work using this dashboard. Tackle each situation however makes sense to you. Feel free to think aloud about what you are looking for. If you get stuck, tell us what seems confusing. We are testing the interface—never evaluating your personal skill.

Clarify task wording or safety rules only; **never** say “click the left panel” or “pick service checkout” when finding those elements is what you are evaluating.

### 8.3. Recommended Session Flow

1. **Pre-session:** check roles, test data, time range, reset variables, and dashboard state.
2. **Intro:** explain purpose, privacy, and recording consent if applicable.
3. **Execution:** present tasks one by one; log paths, evidence, errors, and conclusions.
4. **When stuck:** ask “What did you expect to find here?” rather than pointing.
5. **Post-task:** ask confidence level and sources of doubt without leading them toward the answer.
6. **Wrap-up:** summarize biggest pain points, most helpful elements, and top fixes.
7. **Post-session:** tie defects to exact panels/variables/links and compare against the answer key.

### 8.4. Recording and Sensitive Information

Screen or call recordings require consent per company policy. Use demo accounts/synthetic data; never capture secrets, customer identifiers, or raw production logs. Log behavior purely for interface improvement, never for personal performance grading.

## 9. Measuring Task Effectiveness

Never stop at “Do you like this dashboard?”. Log **observable behaviors** alongside consistent metrics.

### 9.1. Metric Categories

| Metric | How Recorded | Meaning |
|---|---|---|
| **Task completion** | Pass/fail via rubric | Did the viewer achieve the goal? |
| **Correctness** | Accurate conclusion, scope, time, unit | Decision quality |
| **Time on task** | Prompt read to stated conclusion | Speed of locating answers |
| **Detours** | Wrong dashboards opened, bad filter switches, backtracking | Navigation clarity |
| **Critical errors** | Prod/staging mix-ups, privilege issues, reading No data as 0 | Risk of wrong operational action |
| **Assistance** | Hints or clarifications required | Self-descriptiveness of UI |
| **Confidence** | Participant self-rating after task | Perceived clarity (never replaces correctness) |
| **Technical latency** | Query/render/link load times | Separate backend slowness from human confusion |

### 9.2. Reporting Formulas

Task completion rate across valid attempts:

\[
\text{Completion rate} = \frac{\text{Correct completions}}{\text{Total valid attempts}} \times 100\%.
\]

**Calculation example only:** 4 correct completions out of 5 valid attempts → 80%. From 5 attempts, never extrapolate that 80% of all company users will succeed.

Report **median** time and observed spread rather than mean alone, because one stalled query skews means heavily. Separate technical load delays from user comprehension delays.

### 9.3. Avoid Arbitrary Time Cutoffs

“T1 must finish under 45 seconds” makes sense only against measured baselines or real SLA needs. Reasonable times differ drastically between spotting a broken service and tracing a dependency across three signal sources. Document:

- Pre-agreed target.
- Actual observed durations.
- Context (role, familiarity, query lag, service count).
- Operational risk if slow or inaccurate.

### 9.4. Qualitative Notes Matter Just as Much as Scores

Strong note:

> Participant switched to 6h yet missed that “Current p95” used Max reduction. They reported latency still sat at 1.2 s even though the last 15 minutes had already recovered. Fix title/description/reduction—not just colors.

Weak note:

> Participant didn't understand the dashboard.

Capture **what happened, where, and why it mattered** so teams can reproduce and fix it.

## 10. Auditing Information Architecture and Path to Answers

A solid dashboard never expects viewers to memorize panel locations. Layout should mirror the question path: **is there an issue → where → why might it occur → what evidence → what next**.

### 10.1. Suggested Structure

~~~text
Service health — checkout / production
[Environment] [Service] [Region] [Time range]

01. Is there user impact?
[Request rate] [HTTP 5xx ratio] [p95/p99 duration] [SLO status]

02. Where is the scope?
[By route] [By region] [By instance] [Deploy annotations]

03. Are resources abnormal?
[CPU/load] [Memory pressure] [Disk queue/latency] [Network errors]

04. Detailed evidence
[Open matching logs] [Open trace exemplar / Tempo] [Runbook]
~~~

Illustrative layout only. Users may need a cluster landing page ahead of a service dashboard; never force everything onto one screen.

### 10.2. Five Scan Checkpoints

1. Which panel do viewers look at first? Does it match the headline question?
2. Do they notice active time range, timezone, refresh, and environment?
3. Do titles/legends/units clearly distinguish requests, responses, log lines, and spans?
4. Can they navigate from overview to detail smoothly?
5. Upon returning to overview, do filters and time ranges stay as expected?

### 10.3. Never Add Panels Just for “Complete Coverage”

If testers never touch panel A during key tasks, that does not automatically make panel A useless. Ask who needs it, when, and for what decision. If no concrete use case emerges, move it to a specialized dashboard or remove it to lower cognitive load.

### 10.4. Measuring “Findability” of the Dashboard

Beyond testing an already-open dashboard, test **locating the right dashboard via folders and search**. Nearly identical names or dozens of stale copies cause engineers to open the wrong version. Maintain clear folders, tags, dashboard lists, and links while curbing dashboard sprawl.

## 11. Testing Variables, Filters, and Time Controls

In Grafana, variables alter queries, titles, links, and panel behavior. One wrong selection yields **plausible-looking charts describing the wrong system**.

### 11.1. Environment and Service Switching Tasks

Scenario:

> Check checkout production in region A, then compare with region B over the same time window. Never mix environments.

Observe whether participants:

- Notice `environment`, `service`, and `region` are selectable.
- Read the active default value.
- Switch single or multiple values and re-read titles/legends.
- Spot if a panel still mixes environments despite a production header.
- View both service overview and per-route breakdowns without losing selections.

### 11.2. Multi-Value and All

In Prometheus datasources, Multi-value/Include All variables typically require regex matchers, e.g.:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
~~~

Compared to `service="$service"`, `=~` handles multiple values and All via Grafana interpolation. Yet **All does not automatically mean “every service in the company”**: it reflects the variable's query values, datasource scope, chained filters, and evaluation time.

**Mandatory checks:**

| Case | Expected Outcome |
|---|---|
| Select one service | Only that service's series |
| Select two services | Exactly two groups or accurate combined sum per panel intent |
| Select All | Clear scope, never silently mixing prod/staging |
| Empty options | Clear No data / permission state |
| Service renamed | Variable and panels do not silently stick to dead labels |
| Return from Explore/Tempo | Scope and time range do not shift unexpectedly |

### 11.3. Query Window vs. Dashboard Time Range

Suppose an Error ratio panel runs:

~~~promql
100 *
sum(rate(http_requests_total{
  environment=~"$environment",
  service=~"$service",
  status=~"5.."
}[$__rate_interval]))
/
sum(rate(http_requests_total{
  environment=~"$environment",
  service=~"$service"
}[$__rate_interval]))
~~~

Viewers select **Last 6 hours** for history; each point still computes over the query's rate window. Verify whether participants distinguish dashboard range from rate interval, especially when zooming to 5 minutes around a spike.

Query note: if the numerator lacks series during zero errors, ratio may yield No data rather than zero; if denominator equals 0, ratio is undefined. Never build a rubric treating a blank panel as “stable”.

### 11.4. Timezone, Time Shift, and Refresh

- Have viewers read an incident at **09:20–09:35 Asia/Ho_Chi_Minh** and verify they do not misread UTC/browser time.
- If a panel uses a **relative time** or **time shift** override, ensure the difference from the dashboard range stands out.
- For live data, test refresh and check for stale values or dropped scrapes.
- When following a data link to another dashboard, verify time range transfers where expected; never assume URLs automatically forward every context piece.

### 11.5. Writing Actionable Findings

**Strong:** “T3 failed because the p95 link opened Tempo with Last 5 minutes while the incident occurred 2 hours earlier; participant didn't realize time range needed manual adjustment.”

**Weak:** “Navigation is confusing.”

Strong findings link **task — interaction — context mismatch — impact**.

## 12. Testing Number Comprehension and Conclusions

Sometimes users navigate quickly yet misread metric semantics. Tasks must test **interpretation accuracy**, not just click speed.

### 12.1. RED Question Pair

Scenario:

> Error ratio rose from 0.2% to 3%. What definitely happened? What can you not yet conclude?

Reference answer:

- Assuming an accurate query, the proportion of HTTP responses returning 5xx within the selected population increased.
- You cannot conclude 3% of *users* experienced errors; requests, responses, retries, and users do not map 1:1.
- Check denominator/request rate, time range, service/route, and telemetry health.

### 12.2. p95 Question Pair

Scenario:

> p95 duration = 950 ms. How do you report this to your team?

Answer: p95 is the **95th percentile of observations in the measured population** in duration units; with classic histograms, it is a bucket-based estimate. Never call it “950 ms average”, and never conclude “95% of customers waited under 950 ms” when the metric counts requests.

### 12.3. USE Question Pair

Scenario:

> CPU busy is 90%, memory available is 40%, yet API latency is normal. Can you conclude the node is failing?

Answer: no. High CPU utilization does not prove saturation; check queue/PSI/throttling, workload baseline, and RED metrics. Memory available is a headroom capacity estimate, not “40% memory used”.

### 12.4. Logs and Traces Question Pair

- Loki returns 120 log lines containing “ERROR”: that is **120 matching log entries**, not 120 failed requests.
- Tempo returns 15 stored traces: that does not mean only 15 requests happened if tracing is sampled.
- An exemplar points to one sample trace: not all requests in that p95 bucket share that trace's behavior.

### 12.5. Observing Misconceptions

When participants confuse concepts:

1. Check if the title is overly brief or vague.
2. Check if panel Description specifies population, window, and caveats.
3. Audit units, legends, field overrides, thresholds, and reductions.
4. Check whether queries or transformations altered data semantics.
5. Separate missing domain knowledge from genuinely misleading UI—both can coexist yet demand different remedies.

## 13. Testing the Metrics → Logs → Traces Correlation Journey

This flow is essential in Grafana stacks uniting Prometheus, Loki, and Tempo: viewers must **keep exact context** across data sources.

### 13.1. Expected Journey

~~~mermaid
flowchart LR
    A[RED Dashboard] --> B[Select checkout / prod / 09:20-09:35]
    B --> C[Panel shows p95 or 5xx spike]
    C --> D[Loki Explore / Logs panel]
    C --> E[Tempo trace from exemplar / link]
    D --> F[Match timestamp, service, error]
    E --> G[Inspect trace spans and dependencies]
    F --> H[Evidence-backed hypothesis]
    G --> H
~~~

### 13.2. Verifying Grafana Links

Data links/panel links can forward time range, variables, or field values. When testing:

- Start from a specific service/environment/time range.
- Click the link to open Loki Logs; verify selector keeps the exact service/tenant.
- Verify whether relative or absolute time transferred instead of resetting.
- Open a trace ID or exemplar in Tempo; confirm the trace belongs to the right environment/tenant.
- Return to the dashboard; confirm filters remain intact and URLs expose zero sensitive info.

If a link opens Explore yet forces viewers to **remember and re-type service, route, and timestamps manually**, the workflow fails smooth correlation.

### 13.3. Example Queries for Lab Setup

Prometheus error response rate:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
~~~

Loki error logs for a hypothetical service:

~~~logql
{service_name="checkout", environment="prod"}
|= "payment_upstream_timeout"
~~~

Tempo TraceQL finding failing server spans for a service (when matching attributes exist):

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
  && span:status = error
}
~~~

These queries **do not guarantee targeting the exact same request**. Linking discrete events often requires trace IDs / correlation IDs, matching time windows, compatible schemas, and permissions. Never mark “pass” merely because all three panels show data; confirm the viewer's conclusion ties to the same incident.

### 13.4. Handling Missing Exemplars or Traces

During testing, lacking exemplars can be realistic if the metric backend disables exemplars or traces are sampled out. Viewers should:

1. Recognize exemplars as shortcuts rather than guarantees.
2. Fall back to time range and service/route filters to search traces or logs.
3. State that missing traces do not prove errors never occurred.
4. Note instrumentation/sampling limits in conclusions.

### 13.5. Verifying Scope Mapping Across Data Sources

Prometheus may use `service`, Loki `service_name`, Tempo `resource.service.name`. Polished links still fail if label mapping mismatches. Document **verified mapping rules** in the answer key rather than expecting participants to reverse-engineer field names.

## 14. Testing Difficult States and Exceptions

A dashboard usable only during sunny-day traffic fails real operations. **No data, query errors, partial data, and denied permissions** are precisely when accurate reading matters most.

### 14.1. Edge-Case Test Matrix

| Test Case | Expected Viewer Reaction | Typical UI Improvement Needed |
|---|---|---|
| `up=0` for Node Exporter | Recognizes scrape loss, never claims CPU = 0 | Telemetry health panel and note |
| HTTP 5xx numerator missing series | Never assumes 0% errors | Review ratio query; display explicit state |
| Zero request rate denominator | Ratio undefined with no traffic | Dedicated No traffic / No data state |
| Loki returns zero logs | Checks selector, retention, ingest, and rights | Display source and time range |
| Tempo cannot find trace ID | Checks sampling/retention/tenant/link | Fallback search link and hints |
| Multi-value All slows queries | Notices widened scope, narrows selectors | Variable ordering, hints, query tuning |
| Viewer access denied | Zero data leaked; knows how to request access | Clear permission error guidance |
| Panel uses custom time shift | Viewer notices offset vs. global range | Subtitle/legend stating offset |
| One cluster drops from source | Refuses system-wide claims | Coverage or scope indicator |

### 14.2. No Data vs. Zero

Have participants read two panels:

- Panel A returns **0 HTTP 5xx responses/s** with active traffic and healthy telemetry.
- Panel B shows **No data** from scrape loss or empty series.

Viewers must distinguish: A is a measured zero under scope/query; B means **insufficient data to conclude**. If they read both as “system healthy”, improve status labels, descriptions, or telemetry health panels.

### 14.3. Partial Data Loss

Suppose three instances serve traffic and one stops exporting. Total request rate drops by a third as if traffic fell. Run a task testing:

> Dashboard shows request rate dropped by 1/3; determine whether this is a real traffic drop or lost telemetry.

Viewers should know to check target health, series coverage, or per-instance metrics. This prevents falsely declaring “recovered” when telemetry simply broke.

### 14.4. Query Latency and Network Errors

When panels load slowly, viewers often mash refresh, shrink time ranges, or skip panels. Record:

- Query/panel load time separately from user thinking time.
- Whether loading/error/timeout states show clearly.
- Whether participants locate Inspect/Explore when stuck.
- Whether presentation hides stale values as fresh.

In Grafana, **Panel inspect** reveals Data, Stats, Query, and errors/notices depending on panel/version; ensure users hold appropriate permissions if tasks require inspecting.

## 15. Accessibility and Real-World Devices

A dashboard readable on the author's laptop may fail on shared monitors, for viewers with visual impairments, or on narrow screens.

### 15.1. What to Test

| Aspect | Test Task | Red Flag |
|---|---|---|
| **Quick scan** | Spot error ratio and scope in seconds | Identical titles, huge legends, tiny fonts |
| **Color and contrast** | Tell error/warning/healthy apart | Red–green only, overlapping lines |
| **Keyboard** | Navigate variables, time picker, links via Tab/Enter where supported | Invisible focus, widget traps |
| **Screen reader** | Identify panel name/unit/key numbers | Color/hover-only info or missing text |
| **Zoom** | Read under browser zoom or narrow window | Clipped titles, subtitles covering charts |
| **Small screens** | Find priority panel and tap link | Endless scrolling, hidden filters |
| **Mouse-free** | Try feasible paths or note product limits | Drilldown appears only on hover |

Never claim a dashboard is “accessibility certified” from a handful of manual checks. When organizations mandate WCAG or formal standards, run dedicated audit tools and specialist evaluations.

### 15.2. Panel Order Matters on Small Screens

When narrow viewports collapse columns into a vertical stack, **impact and scope** panels must precede secondary details. Viewers should never scroll past 20 CPU charts to find HTTP error ratio.

### 15.3. Testing Titles, Descriptions, and Tooltips

Descriptions help, yet real viewers under pressure rarely open every tooltip. If critical caveats like “sampled traces” or “viewing staging” exist, place scope/limits in the title, subtitle, or an always-visible block. Task evaluation reveals whether viewers **actually notice that warning**.

## 16. Permissions and Sharing as Part of Experience

A dashboard works only when authorized people access required data and unauthorized viewers stay blocked. Evaluation must **verify both usability and security boundaries**.

### 16.1. Testing Real Roles

1. **Authorized Viewer:** opens dashboard and investigates permitted tenants, folders, and data sources.
2. **Unauthorized Viewer:** receives clean denial messages and cannot bypass restrictions by tweaking URLs/variables.
3. **Editor (if in scope):** edits allowed panels without gaining security configuration access.
4. **Link recipient:** opens shared dashboard/time range if permitted without inheriting extra rights merely from possessing the URL.

Never assume folder/dashboard permissions substitute for datasource/backend authorization, especially in multi-tenant setups. Test permissions across both Grafana and backends per org policy.

### 16.2. Incident Sharing Task

Scenario:

> Send a teammate a link so they see the exact 09:20–09:35 window for checkout production. Share the link and summarize verified facts.

Grade on:

- Link preserves dashboard, service, environment, and time range.
- Recipient can open it with valid rights.
- Zero tokens, cookies, credentials, customer IDs, or sensitive raw search terms in URL.
- Internal dashboard link is not confused with public sharing/snapshots that widen access.
- Summary separates observed evidence from hypotheses.

### 16.3. Snapshots, Exports, and Screenshots

Snapshots or CSV exports carry queried data. Never test sharing using real customer records or live secrets. When testing exports, use synthetic fixtures and check exported fields stay within approved boundaries.

### 16.4. Permission Bugs Are Not “User Failures”

If an authorized Viewer hits access denied opening logs due to misconfigured datasource RBAC, log it as a **configuration/workflow defect**—never blame the participant for not knowing workarounds.

## 17. Lab: Evaluating an Application Dashboard by Tasks

This lab executes a full evaluation cycle on a **hypothetical checkout dashboard**. No application code edits are needed, though you need a lab dashboard with matching data or an interactive simulated prototype.

### 17.1. Prerequisites

- Grafana connected to Prometheus; plus Loki and Tempo if testing real log/trace steps.
- Editable test application dashboard.
- Viewer account matching real target permissions.
- Reproducible dataset with a simulated incident, or an approved historical range within retention.
- Participants not previously coached on panel locations.
- Task cards, answer key, score sheets, data-handling notice, and safe abort plan.

With metrics only, complete RED, USE, variables, and No data tasks; mark Loki/Tempo correlation **Not tested** rather than assuming PASS.

### 17.2. Step 1 — Lock Goals and Success Criteria

Write an observable objective:

> On-call identifies which checkout production route is abnormal, when it occurred, and chooses the next investigation step backed by metrics/logs/traces without guidance from the dashboard author.

Set three mandatory rules:

1. Never confuse environment or time range.
2. Never interpret No data as 0 errors.
3. Never declare root cause from one unverified correlation.

These rules outweigh completion speed.

### 17.3. Step 2 — Prepare the Dashboard

Build a demo dashboard with:

| Panel or Component | Source | Question Answered |
|---|---|---|
| Request rate | Prometheus | Did traffic change? |
| HTTP 5xx ratio | Prometheus | Did error response ratio spike? |
| p95 duration by route | Prometheus | Which route is slow? |
| CPU compute busy and saturation | Prometheus/Node Exporter | Any signs of CPU bottleneck? |
| Error log events | Loki | Any errors or timeouts in same window? |
| Trace details/drilldown | Tempo | Which span/dependency warrants checking? |
| Environment/service/region variables | Grafana | Is scope filtered cleanly? |
| Links/runbooks | Grafana | How does the viewer proceed? |

Not everything needs to sit on page one. When overview links to detail pages, **preserving context across navigation** is itself part of the test.

### 17.4. Step 3 — Create Independent Task Cards

Hand participants one card at a time without sharing the answer key:

**Task T1 — Find Impact:**

> In production, morning checkout payments are reported slow. Identify the affected service/route, time window, and at least two supporting signals.

**Task T2 — Rule Out Hypothesis:**

> Someone suspects checkout CPU is the primary cause. Use the dashboard to assess how well data supports this hypothesis and what else needs checking.

**Task T3 — Trace the Incident:**

> From the anomaly window, locate a matching log or trace and describe the dependency/span needing deeper inspection.

**Task T4 — Switch Scope:**

> Switch to another service, then return to checkout production. Prove you are viewing the exact original scope and time range.

**Task T5 — Exception State:**

> A panel suddenly shows No data. What do you conclude, and what must you verify before declaring recovery?

**Task T6 — Share:**

> Prepare a link and a two-sentence summary so an authorized teammate can inspect the exact incident window. Exclude sensitive data.

### 17.5. Step 4 — Prepare a Private Answer Key

Using section 5's fixture data, answer key checkpoints:

| Task | Minimum Pass | Critical Failures |
|---|---|---|
| T1 | Checkout/prod/`/checkout`, ~09:20–09:35; p95 and 5xx elevated | Picked staging; called 3.1% “affected customers” |
| T2 | Checked CPU/queue/PSI, noted data insufficient to blame CPU | Concluded CPU root cause solely from busy % |
| T3 | Timeout log or trace showing payment dependency in same incident, conditional finding | Opened trace from wrong tenant/time, claimed definite root cause |
| T4 | Restored exact service, environment, and time range | Mixed environments unknowingly |
| T5 | Recognized missing telemetry, suggested checking source | Reported “0 errors” on empty query |
| T6 | Scoped/authorized link, zero secrets, summary separates observation/hypothesis | Leaked token, created unapproved public link |

Authors must **verify answers against live lab data** before running sessions. If the lab lacks CPU PSI, accept participants noting the missing metric and checking alternative evidence—never penalize missing uninstrumented metrics.

### 17.6. Step 5 — Run Sessions and Record Observations

Start from the exact dashboard and role specified. Per task:

1. Read prompt verbatim.
2. Start timer and watch screen.
3. Log first page/panel clicked.
4. Log variable changes, time range edits, drilldowns, and backtracking.
5. When finished, ask for **conclusion and evidence**.
6. Score against answer key and log assistance needed.
7. Ask “What made you uncertain?” without revealing the answer.

Save coaching until after the task finishes; avoid mid-session training if measuring unassisted usability.

### 17.7. Step 6 — Observation Log Sheet

Copy this template per participant:

~~~text
Session ID:
Role / experience level:
Dashboard version / UID:
Grafana version:
Data source(s):
Grafana role:
Starting environment / time range:
Device / screen dimensions:

Task ID:
Start / end:
Outcome: PASS / PARTIAL / FAIL / NOT TESTED
Rubric: 0 / 1 / 2 / 3
Participant conclusion:
Evidence cited:
Wrong scope/time/unit?:
Assistance count:
Detours / points of confusion:
Query latency / UI loading impact if any:
Self-reported confidence:
Verbatim observation notes (anonymized, zero PII):
Issue ID to create:
~~~

Never mark PASS if a participant clicked the right link yet stated the wrong conclusion. Conversely, never automatically FAIL a participant who took a valid alternate path and reached accurate, authorized conclusions.

### 17.8. Step 7 — Technical Root-Cause Check on Findings

After a task fails, dashboard owners inspect:

- **Panel menu → Inspect** for Data, Query, Stats, Errors/Notices where available.
- **Panel menu → Explore** to test queries and labels/time ranges.
- **Dashboard variables** for options/All/chained dependencies.
- **Links** for time range/variable transfer across dashboards.
- **Data source permissions** and backend tenant isolation.
- **Panel descriptions/legends/units** for misleading population/unit wording.

Run technical checks **after** capturing natural user behavior so you do not alter the test mid-flight.

### 17.9. Step 8 — Summarize Findings

Classify findings into three buckets:

1. **Causes wrong decisions:** misread metrics, lost time range, wrong tenant, No data read as 0.
2. **Slows down workflow:** hard-to-find panels, links dropping context, too many variables, slow queries.
3. **Reduces confidence:** vague titles, missing units, generic legends, missing runbooks.

Session output is **task records + evidence-backed issue list + prioritized edits**. Never declare a dashboard “good” simply because a few users liked how it looked.

## 18. Analyzing Findings, Prioritizing Fixes, and Retesting

### 18.1. Structured Issue Format

~~~text
Issue ID: UX-OBS-014
Task: T3 — from p95 to trace
Role: Viewer/on-call
Observed: Link opened Tempo at current time range, dropping incident window
Expected: Open matching trace or preserve selected incident window
Impact: On-call cannot locate trace despite valid ID
Evidence: Screen note, link settings, dashboard version
Cause hypothesis: Data link omits time range variables
Next action: Fix link, retest under Viewer across two time ranges
Priority: P1 (internal rubric)
~~~

This is an **illustrative issue example**, not a real defect in a live system.

### 18.2. Prioritize by Impact, Not Frequency Alone

| Suggested Level | Interpretation | Example |
|---|---|---|
| **P0 — Dangerous / release blocker** | Data leak, privilege bypass, conclusions leading directly to harmful action | Viewer sees wrong tenant; public link exposes secrets |
| **P1 — Core task failure** | On-call misses impact or reaches wrong conclusion | 5xx ratio shows 0 during scrape outage |
| **P2 — Major friction** | Task succeeds slowly, requires memorizing context or asking help | Drilldown drops service filter |
| **P3 — Polish** | Minor inconvenience with little decision impact | Verbose legend, slightly messy secondary row |

This rubric is a **suggestion**, not an official Grafana taxonomy. Adapt to organizational risk models and issue trackers.

### 18.3. Fix the True Cause

Failure to locate a trace can have distinct causes:

| Root Cause | Remediation |
|---|---|
| Link drops trace ID / time range | Fix data link and URL variables |
| Tempo dropped trace via sampling/retention | Document caveats, add fallback search, consider pipeline tweaks |
| Users fail to notice link | Improve placement/label/tooltip without necessarily touching backend |
| Authorized Viewer lacks permissions | Fix least-privilege RBAC without blindly granting Admin |
| Query returns excessive results | Narrow selectors, grouping, or time range |
| Viewers confuse trace with metric | Clarify short guidance and signal labels |

Never use one band-aid like “add an explanatory Text panel” to paper over every bug. Fix broken sources at the source, instrument missing data, and streamline confusing navigation.

### 18.4. How to Retest

1. Commit dashboard edits and tag version/commit.
2. Keep tasks, roles, and comparison datasets equivalent.
3. Recruit fresh participants when possible, or account for learning effects if reusing testers.
4. Remeasure correctness, completion, time, assistance, and critical errors.
5. Check for regressions across multi-value, time ranges, permissions, and small screens.
6. Close issues only when evidence proves resolution within authorized scope.

### 18.5. Sustaining Dashboards Over Time

A dashboard effective today degrades when services rename labels, APIs change routes, datasources re-provision, or teams rotate ownership. Maintain:

- Designated dashboard owner and change approvers.
- Core regression task suite run after major edits.
- Links to metric definitions, runbooks, and datasource schemas.
- Dashboard versioning/provisioning for before/after diffs.
- Post-incident feedback loops—not only pre-publish reviews.

The goal is not “spin up a new dashboard for every request”; often refining variables, links, descriptions, or hierarchy on existing dashboards works far better.

## 19. Common Mistakes and Self-Check Exercises

### 19.1. Pitfalls to Avoid

| Mistake | Why Inadequate | Better Approach |
|---|---|---|
| “Every panel has data so dashboard PASSES” | Unknown whether viewers can answer questions | Test tasks requiring conclusions and evidence |
| Asking only “Do you like this dashboard?” | Preference does not test correctness | Observe task execution first, then gather feedback |
| Testing only with dashboard author | Author already knows panel/link locations | Recruit real role representatives |
| Testing only as Admin | Masks Viewer permission failures | Test with real Viewer accounts |
| Giving step-by-step click instructions | Masks search and navigation flaws | Give operational goal without click hints |
| Running over differing live time windows | Results uncomparable | Lock historical range or replay fixtures |
| Grading against one “approved click path” | Valid alternate paths exist | Grade conclusions and evidence, not click order |
| Treating No data as “zero errors” | Could be missing telemetry | Test No data, zero, and stale explicitly |
| Ignoring query lag in timing scores | Blames UX for slow queries | Log technical latency separately |
| Treating an exemplar as root-cause proof | Exemplar is one sample trace | Cross-check multiple sources, state caveats |
| Averaging all roles into one pass rate | Roles have distinct tasks | Report by role/task with sample caveats |
| Changing too many elements at once | Cannot tell which edit helped | Prioritize issues and retest systematically |

### 19.2. Exercise A — Defining Success

**Prompt:** A team asks for a “clean, intuitive” dashboard. Write a testable success criterion.

**Suggested Answer:** “An on-call Viewer identifies the affected service, route, and 5xx spike window, and locates a matching log/trace without the designer pointing out panels.”

### 19.3. Exercise B — Avoiding Hints

**Prompt:** Does “Select environment=prod, pick checkout, click the 5xx panel” test navigation effectively?

**Answer:** No. It reduces discovery to following instructions. Present an incident scenario and ask for conclusions so users navigate independently.

### 19.4. Exercise C — Correctness Over Speed

**Prompt:** User A finishes in 20s looking at staging; User B takes 90s looking at production with accurate evidence. Who passed T1?

**Answer:** B met correctness criteria; A failed due to wrong environment. Never trade scope accuracy for raw speed.

### 19.5. Exercise D — Data Link Drops Time Window

**Prompt:** From yesterday's p95 spike, a link opens Loki at Last 15 minutes. What defect is this?

**Answer:** Context handoff lost the required time range. Inspect data link, variables, and absolute time propagation; retest as Viewer.

### 19.6. Exercise E — No Data

**Prompt:** Error ratio panel disappears and exporter `up` equals 0. Viewer says “errors dropped to 0”. How do you score?

**Answer:** Fails conclusion correctness. This is missing telemetry; separate No data from zero, surface scrape status and source alerts.

### 19.7. Exercise F — RED vs. USE

**Prompt:** CPU busy is 90% yet request p95 stayed flat and CPU PSI is low. Can you blame CPU?

**Answer:** Not yet. Utilization differs from saturation and user impact; check queues/PSI, throttling, baselines, and RED signals.

### 19.8. Exercise G — Exemplar

**Prompt:** Clicking an exemplar opens a slow payment trace. Can we say every failed request stems from payment?

**Answer:** No. An exemplar is one sample trace; verify additional traces/logs/metrics and check sampling before generalizing.

### 19.9. Exercise H — Roles and Permissions

**Prompt:** Admin opens logs cleanly, Viewer gets access denied. Does passing as Admin confirm the dashboard works for on-call?

**Answer:** No. Test with real Viewer permissions across datasource/backend tenants and folders. Never grant Admin just to pass tests.

### 19.10. Exercise I — Interpreting Small Samples

**Prompt:** 3/4 testers found the right dashboard; 2/4 finished drilldown. Can you claim 50% of the team cannot drill down?

**Answer:** No. Small qualitative samples surface issues to fix, not organization-wide statistical rates; report exact counts and observations.

### 19.11. Exercise J — Retesting

**Prompt:** After fixing a time-preserving link, a returning tester finishes faster. Can you credit the link fix alone?

**Answer:** Not conclusively. Learning effects and session differences play a role. Keep tasks/data equivalent, verify correctness, and test fresh participants when possible.

### 19.12. Lesson Completion Checklist

**Before Session**

- [ ] Defined concrete operational decision/action goals for the dashboard.
- [ ] Recruited representative roles with realistic permissions.
- [ ] Wrote scenario-based tasks without click hints.
- [ ] Prepared repeatable test data, time ranges/timezones, and answer keys.
- [ ] Verified permissions, datasets, links, and zero secrets/PII.

**During Session**

- [ ] Recorded completion, correctness, time, detours, assistance, and confidence.
- [ ] Scored conclusions and evidence rather than click paths alone.
- [ ] Tested at least one No data or missing-telemetry scenario.
- [ ] Tested multi-value/All without mixing environments.
- [ ] Tested metrics → logs → traces flow where supported.
- [ ] Avoided coaching actions under evaluation.

**After Session**

- [ ] Classified UI, data, permission, query, and domain-knowledge findings.
- [ ] Logged structured issues with evidence, task, scope, and impact.
- [ ] Prioritized wrong-decision risks and privilege errors first.
- [ ] Retested against identical criteria and checked regressions.
- [ ] Recorded version, owner, runbook, and regression tasks for ongoing maintenance.

## 20. References

### Official Grafana Documentation

- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): answering questions, lowering cognitive load, RED/USE, and managing dashboard sprawl.
- [Grafana — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): variables in queries, titles, descriptions, links, and dynamic scope.
- [Grafana — Add variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): Multi-value, All, display options, and data source variables.
- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): cross-panel/dashboard links passing variables and time ranges.
- [Grafana — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): dashboard-level navigation preserving time range and template variables.
- [Grafana — Get started with Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/get-started-with-explore/): exploring data from panels and debugging queries in Explore.
- [Grafana — The panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): viewing query, data, stats, errors, and JSON to diagnose panels.
- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/): link sharing and access scope.
- [Grafana — Configure panel options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): titles, descriptions, links, and viewer-facing text.
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): units, decimals, thresholds, and interpretation controls.

### Additional Sources

- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): symptom-oriented monitoring and incident response.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, and semantics verified during correctness checks.
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): querying logs and distinguishing log entries from requests.
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): querying traces and spans to verify metric hypotheses.

**Key Takeaway:** a dashboard succeeds when **the right person, with the right permissions, in the right context completes real tasks and reaches evidence-backed conclusions**. Evaluate from operational goals, write hint-free task prompts, prepare repeatable fixtures and answer keys, observe RED → USE → logs/traces journeys, prioritize correctness ahead of speed, and test No data, timezones, variables, permissions, and unexpected edge cases. Every finding should drive a concrete fix and a retest; pretty visuals and error-free queries alone never prove operational effectiveness.
