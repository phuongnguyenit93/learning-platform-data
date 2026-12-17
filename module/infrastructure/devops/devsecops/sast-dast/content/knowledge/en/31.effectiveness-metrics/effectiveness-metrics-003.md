# Measuring Time to Detect, Confirm, and Remediate

## 1. Why Does Processing Time Matter More Than an Alert Count?

In **DevSecOps**, SAST/DAST alert counts reflect only part of the product-protection process. A team may run **Semgrep**, **CodeQL**, and **OWASP ZAP** regularly yet still take weeks to confirm whether a vulnerability is real—or patch code in a day without ever deploying the fix to the running application. Measuring only “how many alerts occurred” or “how many tickets closed” fails to tell the organization **how long risk persisted** and where the bottleneck sits.

**Measuring time to detect, confirm, and remediate** answers three verifiable questions:

1. **Detect:** how long does it take for a weakness within scope to be identified as an actionable signal?
2. **Confirm:** once a signal arrives, how long does the team take to determine whether it is a real risk, a false positive, or insufficient evidence?
3. **Remediate:** once confirmed, how long does it take to fix the root cause, verify the fix, and deploy it into the target environment requiring protection?

This lesson belongs to the **Effectiveness Metrics** chapter of module **DEVSECOPS_SAST_DAST**. The module helps distinguish **SAST** (source/build analysis) and **DAST** (testing running applications), read and verify findings, handle false positives, and integrate checks into **CI/CD**. In this context, **processing time is meaningful only when paired with scope, evidence, clock definitions, and deployment status**.

**Principle:** Never call an alert disappearing from a dashboard “remediated” if the scanner did not run, the rule was disabled, the route went unscanned, or production still runs the vulnerable build.

## 2. Learning Outcomes

After this lesson, learners will be able to:

1. Define milestones: **vulnerability introduction**, **scan opportunity**, **tool detection**, **ingestion**, **triage**, **confirmation**, **fix**, **verification**, and **deployment**.
2. Compute explicit durations instead of using undefined **MTTD/MTTR** labels.
3. Distinguish time spent **waiting for scanner**, **waiting for reviewer**, **waiting for code fix**, **waiting for verification**, and **waiting for release**.
4. Organize data by finding identity, source SHA, release artifact, environment, scanner version, actor/route, and policy.
5. Analyze median, p90/p95, mean, target attainment rate, and **backlog aging** with accurate denominators.
6. Handle **open, unconfirmed, false positive, duplicate, reopened, and accepted-risk** cases without distorting metrics.
7. Report by **risk/severity, team, detection source, vulnerability class, cohort, and environment**.
8. Design an auditable event-collection pipeline across Semgrep/CodeQL/ZAP, ticketing, and CI/CD.
9. Use metrics to locate bottlenecks, propose interventions, and re-evaluate after changes.
10. Build checklists, exercises, and acceptance criteria for a DevSecOps effectiveness dashboard.

## 3. SAST and DAST Have Different “Detection Times”

| Question | SAST — Semgrep, CodeQL | DAST — OWASP ZAP / API Tests |
|---|---|---|
| Subject under test | Source tree, dependency/build context, files, and queries | Deployed artifact, HTTP routes, sessions, runtime config |
| When does detection opportunity begin? | When the source revision is scanned with the right ruleset | When the app version/route/actor is reached with appropriate tests |
| Earliest signal | Finding in scanner output/report | Alert or failed security assertion from request/response |
| What is verified? | Source→sink, guard, reachability, dataflow, configuration | Response/state and actor permissions on the exact artifact |
| Is a code fix enough? | A fix commit may exist before passing a build | Runtime may still execute an older image |
| Common blind spots | Unanalyzed module; query timeout; missing ruleset | Route unreached; expired session; passive scan misses business logic |

**Do not compare SAST and DAST MTTD on one simple chart** if the two tools start their “clocks” at different milestones. For instance, CodeQL may spot a flaw in a pull request before merge, whereas ZAP sees the endpoint only after deployment to staging. Both results are valuable, yet they do not represent the same type of latency.

## 4. Terminology: Events, States, Latencies, and Targets

| Concept | Definition Used in This Lesson | Example |
|---|---|---|
| **Event** | A change with a timestamp and evidence | Finding ingested at 11:00Z |
| **State** | Current status of a case | `CONFIRMED`, `FIXED_CANDIDATE` |
| **Duration / elapsed time** | Difference between two milestones on the same standard clock | 4 hours from alert to confirm |
| **Metric** | Measurement with definition, unit, cohort, denominator | Median time-to-confirm of confirmed findings |
| **Internal SLO / target** | Measurement target approved by the organization | 90% of Criticals triaged within X hours |
| **SLA** | Formal contractual/regulatory commitment, if actually present | Resolution window agreed with customers |
| **Case / finding identity** | Logical identifier of an issue across runs | ID tied to the same root cause across commits |
| **Source of truth** | Authoritative system recording each milestone | CI build record, scanner task, ticket audit log |

**Internal targets are not automatically legal SLAs.** Before placing KPIs into contracts or personnel evaluations, align on exact milestones, exceptions, weights, and responsibilities.

## 5. Standard Timeline of a Vulnerability

```mermaid
flowchart LR
    A["t0: introduced / first reachable"] --> B["t1: first eligible scan"]
    B --> C["t2: first scanner signal"]
    C --> D["t3: alert ingested"]
    D --> E["t4: triage started"]
    E --> F["t5: finding confirmed"]
    F --> G["t6: fix commit / config change"]
    G --> H["t7: SAST retest or build evidence"]
    H --> I["t8: staging deploy + verify"]
    I --> J["t9: production deploy + verify"]
```

These milestones are an **internal model for learning and report design**, not default states of Semgrep, CodeQL, or ZAP.

- `t0` — vulnerability introduced into code/config or became reachable. **Not always known accurately**; requires commit/feature-rollout evidence or must be recorded as `unknown`.
- `t1` — first **full-scope scan opportunity**: matching code/target, rules/query pack, route, actor, and state.
- `t2` — tool or security test emits the first traceable signal.
- `t3` — finding management system ingests the alert for handling; separates ingestion lag from scanning.
- `t4` — reviewer or triage mechanism genuinely begins review.
- `t5` — **confirmed** decision reached with evidence against the threat model (or another disposition).
- `t6` — fix candidate committed/merged or config changed; **not yet runtime protection**.
- `t7` — build/SAST/rescan completes on the exact candidate, still not necessarily a runtime fix.
- `t8` — staging deployment of the exact artifact with appropriate security verification.
- `t9` — **production** runs the fixed build/config and verification evidence is valid, if scope includes production.

### 5.1. Do Not Force Every Case Through t0–t9

For a **false positive**, there is no remediation of a real vulnerability. For an edge misconfiguration, the fix may be a **configuration revision** with no code commit. For an issue existing only on an undeployed branch, production deploy may be **not applicable**. Record “unknown/not applicable” transparently rather than fabricating timestamps to fill the diagram.

## 6. MTTD: When Does “Detection” Begin?

**Mean Time To Detect (MTTD)** is widely used, yet denominators, subjects, and clocks vary across organizations. Instead of one vague label, define at least two explicit intervals:

\[
T_{\mathrm{introduction\to signal}}=t_2-t_0
\]

\[
T_{\mathrm{eligible\ scan\to signal}}=t_2-t_1
\]

The **first interval** measures how long the weakness existed before a scanner spotted it, though `t0` may be unknown, making it uncomputable for many cases. The **second interval** measures detection speed once a valid scan opportunity existed; it **excludes the wait until the application was onboarded into scope**.

If measuring SAST on PRs, one might pick **push/PR-open → available finding**; for DAST, **eligible staging deployment → first relevant alert**. Every dashboard must publish its definition rather than mixing two clocks under “MTTD”.

### 6.1. Why “A Scan Ran” Is Not Enough for t1

A ZAP scan that only hits `GET /login`, even if completed, is **not a detection opportunity** for BOLA on `GET /api/orders/{id}` with actors Alice/Carol. A Semgrep scan missing the ruleset or a CodeQL database lacking the Java module is likewise **ineligible as t1** for that finding. Track **coverage eligibility** by rule/path/actor to avoid polishing MTTD with runs that never had a chance to detect the bug.

## 7. Time from Signal to Finding Management System

If the scanner raises an alert at `t2` yet SARIF/JSON is ingested at `t3`, the lag is:

\[
T_{\mathrm{ingest}}=t_3-t_2
\]

Causes include CI queues, network/upload delays, pending server-side analysis, SARIF parsers, or ticket integrations. Measure separately to:

- Distinguish **tool detection latency** from **pipeline publication latency**.
- Investigate delayed reports that prevent timely reviewer action.
- Verify scanner task status, source SHA, result completeness, and target identity.
- Avoid assuming ticket creation time equals scanner detection time.

**Example:** A CodeQL query finds an issue in a build at 09:20 UTC, but the ticketing system ingests it at 13:20 due to a queue failure; `T_ingest = 4 hours`. Measuring MTTD from ticket creation **hides 4 hours of pipeline lag**.

## 8. Triage Start and First Response

Distinguish these metrics:

| Proposed Name | Formula | Question |
|---|---|---|
| **Time to first triage** | `t4 − t3` | How long does the alert sit waiting before a human/automation genuinely reviews it? |
| **Time to first response** | `t_ack − t3` | How long until someone acknowledges responsibility or responds? |
| **Time to assignment** | `t_assigned − t3` | How long until the case has an owner? |
| **Time to disposition** | `t_disposition − t3` | How long until the case has a clear conclusion? |

**Acknowledged/assigned does not mean reviewed/confirmed.** A bot auto-assigning a ticket immediately must not set time-to-triage to 0 if no evidence analysis occurred.

### 8.1. Triage Start Requires a Real Event

Valid examples: reviewer opens the source-to-sink trace, inspects raw HTTP, verifies auth context, or logs questions/evidence. Merely transitioning a ticket from `NEW` to `IN_PROGRESS` without doing work may be a workflow event, yet it is **not evidence of triage execution**. Automation may assist with timestamping, provided it is auditable.

## 9. Time to Confirm: How Long Until a Substantiated Decision?

Two complementary measures:

\[
T_{\mathrm{signal\to confirm}}=t_5-t_2
\]

\[
T_{\mathrm{ingest\to confirm}}=t_5-t_3
\]

The **first** reflects elapsed time from scanner signal to confirmation. The **second** measures internal handling once findings enter the organization's queue.

When a case is resolved as **FALSE_POSITIVE/NOT_APPLICABLE**, compute **time to disposition** across all triaged cases, but **exclude** it from **time to confirm for true vulnerabilities**. Mixing both populations lets a team flooded with false positives appear “fast at confirming” simply by closing FPs quickly.

### 9.1. `NEEDS_REVIEW` Is Not Confirmed

If source–sink paths, actor/tenant context, build/route, or policy are missing, `NEEDS_REVIEW` indicates **insufficient evidence**. Do not record a confirmation timestamp merely because someone commented “checking”. Log dependencies awaiting logs, test credentials, or environments as separate events.

## 10. Time to Remediate: Code Fix, Verification, or Production?

**MTTR** can expand to Mean Time To Repair/Remediate/Resolve/Recover depending on context. To prevent ambiguity, this lesson separates:

| Measure | Formula | What Does It Prove? |
|---|---|---|
| **Engineering fix lead time** | `t6 − t5` | Confirmation to candidate code/config change |
| **Static retest lag** | `t7 − t6` | Wait for code/build/query re-check |
| **Staging verification lag** | `t8 − t6` | Wait to verify candidate on staging |
| **Production verified remediation** | `t9 − t5` | Confirmed to verified fix in production |
| **Total observed exposure** | `t9 − t0`, if `t0` known and prod affected | Span from weakness appearance to effective fix |

**Never mark a ticket “FIXED” solely on PR merge** while production runs an old image; at a minimum, distinguish `FIXED_IN_CODE` and `DEPLOYED_VERIFIED`. Conversely, if a bug exists only on an unmerged branch, the production milestone may be meaningless: set the protected target accurately.

## 11. End-to-End Example: One Hypothetical Vulnerability Across 10 Milestones

A multi-tenant orders API has an authorization flaw discovered and fixed in a learning environment. UTC timestamps (entirely synthetic):

| Event | UTC Time | Description |
|---|---|---|
| `t0` introduced | 2026-11-01 08:00 | Vulnerable version hypothetically active in production, with deployment evidence |
| `t1` eligible scan | 2026-11-02 08:00 | First scan/test covering the right route and actor |
| `t2` first signal | 2026-11-02 10:00 | API security test reports missing object authorization |
| `t3` ingested | 2026-11-02 11:00 | Finding imported into triage system |
| `t4` review started | 2026-11-02 12:00 | Reviewer begins checking evidence |
| `t5` confirmed | 2026-11-02 14:00 | Synthetic actor test proves policy violation |
| `t6` fix commit | 2026-11-03 14:00 | Authorization guard fixed and reviewed |
| `t7` SAST/build retest | 2026-11-03 16:00 | Build/test/scan on candidate passes |
| `t8` staging verified | 2026-11-03 18:00 | New image tested on staging |
| `t9` production verified | 2026-11-04 13:00 | Verified matching release/config in production per policy |

### 11.1. Computing Each Interval Without Equating KPI Names

- Introduction → eligible scan: **24 hours**.
- Eligible scan → signal: **2 hours**.
- Introduction → signal: **26 hours** (reliable only when introduction time is known).
- Signal → ingest: **1 hour**.
- Ingest → first triage: **1 hour**.
- Signal → confirmed: **4 hours**.
- Ingest → confirmed: **3 hours**.
- Confirmed → fix candidate: **24 hours**.
- Fix candidate → static retest: **2 hours**.
- Fix candidate → staging verified: **4 hours**.
- Confirmed → production verified: **47 hours**.
- Introduction → production verified: **77 hours**.

**Common mistake:** Reporting “MTTR = 24h” using confirm→fix commit while the running application remained unverified for another **23 hours**. Both numbers may be reported if properly labeled; never pick the smaller number and call it full remediation.

### 11.2. Precision of the Introduction Timestamp Is a Separate Issue

If you only know when the scanner first alerted without knowing the introducing commit or when the feature actually turned on, **`t0` must not be inferred as `t2`**. Report the intervals supported by data (signal→confirm, confirm→deploy) and mark **introduction time unknown** rather than forcing “total exposure = 0”.

## 12. Diagram Splitting Processing Time by Responsibility

```mermaid
flowchart LR
    A["Brought into scope"] -->|"Scan opportunity wait"| B["Eligible scan"]
    B -->|"Detection delay"| C["Tool signal"]
    C -->|"Ingestion delay"| D["Finding queue"]
    D -->|"Triage wait"| E["Review started"]
    E -->|"Investigation"| F["Confirmed / disposed"]
    F -->|"Engineering lead time"| G["Fix candidate"]
    G -->|"CI / retest wait"| H["Verification"]
    H -->|"Release lead time"| I["Production verified"]
```

These wait intervals typically have **different owners**. If the bottleneck is `t2→t3`, speeding up Semgrep runtime will not help; if the bottleneck is `t6→t9`, scanning more frequently will not move a release candidate waiting for a deployment window. **Time decomposition** guides the right improvement.

## 13. Use UTC Timestamps with Timezones, Not Bare Date Strings

When CI, developers, and staging span timezones, store events as **standard timestamps with offsets**, preferably UTC:

```json
{
  "event": "finding_confirmed",
  "caseId": "FIND-1042",
  "occurredAt": "2026-11-02T14:00:00Z",
  "sourceSystem": "appsec-triage",
  "actorRole": "reviewer",
  "evidenceRef": "redacted-evidence/FIND-1042-confirm",
  "recordedAt": "2026-11-02T14:03:11Z"
}
```

**`occurredAt` differs from `recordedAt`** when events arrive late. Never assume ticket-entry time equals event occurrence time. When Vietnam time display is needed, convert from UTC to **Asia/Ho_Chi_Minh (UTC+07:00)** at the presentation layer while preserving standard timestamps and offsets in storage.

### 13.1. Clock Skew and Event Ordering

Scanners, CI servers, and ticket services may experience clock drift or delayed batch uploads. The event store should record **source timestamp, ingestion timestamp, and clock synchronization status**; if `confirmed_at < detected_at` due to skew, do not output negative durations or silently clamp to 0. Flag **`DATA_QUALITY_ERROR`** to repair provenance/clocks.

## 14. Calendar Clocks vs Business Clocks: Choose Explicitly

Two measurement options:

- **Calendar elapsed time (24/7):** real hours between event A and event B; useful for understanding risk exposure duration.
- **Business working time:** counts only published on-call/working hours, excluding off-hours per policy; useful for measuring internal handling time.

Never add or subtract arbitrarily. A Critical vulnerability exposed over a weekend still exists in **calendar time**, even when the team is off-duty. If the business needs both, report **two separate series** alongside timezone, holidays, on-call exceptions, and active schedules.

### 14.1. Clock Pauses Must Be Transparent

If a case waits on a customer to provide a test environment, record `waiting_external_dependency` and its duration. Never strip those hours silently from “time to remediation”; report **gross elapsed**, **net internal handling time**, and **dependency wait** separately. This prevents moving tickets to `ON_HOLD` to game KPIs.

## 15. Normalize an Event Model Instead of Measuring Free-Text Notes

An internal event record can include:

| Field | Meaning | Example |
|---|---|---|
| `event_id` | Unique ID to prevent duplicate ingestion | `EVT-3201` |
| `case_id` | Logical finding measured | `FIND-1042` |
| `event_type` | Standard milestone type | `FIRST_SIGNAL`, `CONFIRMED` |
| `occurred_at` | Event time per source system | ISO 8601 UTC |
| `recorded_at` | Time event entered event store | ISO 8601 UTC |
| `source_system` | CI, scanner, ticket, deployment controller | `security-ticketing` |
| `source_event_id` | Original audit reference | `ticket-transition-93` |
| `actor_type` | Human reviewer, scanner, CI controller | `human` |
| `artifact_identity` | Source SHA/build digest or config revision | `sha256:...` |
| `scope` | Service, environment, route/rule, tenant class | `orders-api/staging` |
| `evidence_ref` | Protected link to evidence | `evidence/FIND-1042` |
| `policy_version` | Metric/triage definition active at event time | `metrics-v2` |

Events should be **append-only** or carry an audit history. When fixing a timestamp due to a bad input source, emit a **correction event** with reason/approver rather than silently editing historical KPIs.

### 15.1. Not Every Ticket Change Is a Milestone

A ticket may bounce `OPEN → IN_PROGRESS → BLOCKED → IN_PROGRESS` repeatedly, yet `t4` “triage started” is usually the **first time review evidence began**. Changing assignees does not necessarily create a new confirmed event. The event model must interpret **valid transitions** while keeping history for wait-time analysis.

## 16. Stable Finding Identity Across Multiple Scans

In CI/CD, the same bug can appear:

- Across multiple commits because the code is not yet fixed.
- Across multiple file locations due to refactoring or build transformations.
- Across Semgrep, CodeQL, and ZAP with differing metadata.
- Across multiple environments for the **same release artifact**.
- Across multiple scanner runs from nightly/PR/release checks.

**Counting every occurrence as a new case distorts counts and durations.** Correlate using evidence such as **rule/CWE, source–sink path, endpoint/method, root cause, service/tenant context, and commit provenance**. Scanner fingerprints are helpful hints, yet not strictly invariant when paths, rulesets, or tool versions change.

### 16.1. Two Identity Layers

| Level | Identifier | Purpose |
|---|---|---|
| **Tool occurrence** | Alert ID + scanRunID + rule/path | Preserve raw tool output per scan |
| **Logical security case** | Case ID by root cause/asset | Track triage, remediation, and reopens over time |

Do not blindly merge two findings sharing a CWE yet having **different root causes or remediation owners**. For instance, multiple missing headers on one gateway may share one fix, whereas two services with independent configs may require two cases. Deduplication rules require review and an audit trail.

## 17. When Is a Finding Considered “Detected”?

A sound design defines **`t2` = earliest valid, actionable security signal** for the same logical case from an approved source. Attach:

- Scanner/tool version and rule/query pack.
- Source SHA or target image/config digest.
- Valid alert evidence; not just a raw match lacking metadata.
- Scope/route/module and complete scan status.
- First-appearance timestamp, not every nightly re-report.

If **Semgrep alerts at 08:00** and **CodeQL reports the same root cause at 10:00**, the logical case has one `first_signal_at=08:00`. Also retain `first_signal_by_tool` per tool to analyze **lead time/overlap**, without shifting `t2` to 10:00 merely because CodeQL has higher confidence.

### 17.1. Earlier Detection Does Not Mean the Other Tool Performed Poorly

A Semgrep rule may match dangerous syntax immediately; CodeQL detects untrusted data paths across functions. **The two signals differ in precision and scope**; speed comparisons must adjust for **vulnerabilities both tools are genuinely capable of finding** and equal scan opportunity conditions.

## 18. Cohorts: Which Cases Are Included in Time Reports?

A **cohort** is a set of cases selected by a consistent event/milestone:

| Cohort | Example Question | Distortion Risk |
|---|---|---|
| **First detected in month** | In November, how many new cases appeared and got confirmed? | Late-month cases lack enough processing time |
| **Confirmed in month** | How long did cases confirmed this month take from signal? | Excludes unresolved alerts |
| **Remediated in month** | What fix lag did recently closed cases have? | Bias: only fast cases enter the closed set |
| **Released/deployed in month** | How many verified fixes reached production? | Code-fixed yet undeployed cases omitted |
| **Currently open at snapshot** | How many days has the open backlog aged? | Not resolution time |
| **Introduced in release** | How long did new release bugs persist? | `t0` may be unknown or detected late |

**Never compare “median MTTR of tickets closed in month A” against “new findings in month B”** without stating the cohort difference. A team with a huge backlog can close brand-new tickets quickly, making the resolved-cohort look great while old cases remain exposed.

## 19. Mean, Median, and Percentiles — When to Use Which

**Mean**:

\[
\overline{T}=\frac{1}{n}\sum_{i=1}^{n}T_i
\]

The mean is intuitive yet sensitive to a few very slow cases. **Median (p50)** shows the midpoint; **p90/p95** exposes the slow tail and fits discussions of lingering risk. Every metric must record **sample size `n`, percentile method, and statistical window**.

### 19.1. Example of Five Verified Cases (Hours)

Hypothetical durations `[2, 4, 7, 24, 48]`:

- **Mean:** \((2+4+7+24+48)/5 = 17\) hours.
- **Median:** **7 hours**.
- **Nearest-rank p95:** `rank = ceil(0.95 × 5) = 5`, which is **48 hours**.
- **Max:** **48 hours**.

Saying only “MTTR 17 hours” hides the 48-hour case. With sample **`n=5`**, p95 is practically **unstable**; libraries implement different percentile interpolation methods, so dashboards must state their method. Do not treat a small-sample p95 as proof of long-term performance.

### 19.2. Minimum Dashboard Requirements

For each metric: **count, eligible count, unresolved count, median, p90/p95 if sample suffices, mean when useful, target attainment rate, data-quality rate, observation window, and cohort definition**. Never rely on a single mean as a quality gauge.

## 20. Open Cases: Why They Cannot Be Omitted from Reports

Suppose a month has 10 confirmed cases: 3 close in 2 hours, while 7 remain open after 20 days. Taking only the 3 closed cases yields “mean time-to-remediate = 2 hours”—looking great while **ignoring the backlog**.

An open case has:

- Known `start_at`.
- `end_at = null`.
- `observed_at` = snapshot timestamp.
- `age_so_far = observed_at − start_at`, which is **not a completed time-to-remediate**.

**Report separately:** completed-case durations **and** open-case ages/backlog. Never mix open-case ages directly into the average of completed durations as if resolved, and never drop them from dashboards altogether.

### 20.1. What Is Right-Censoring?

In time-to-event analysis, a case not yet remediated at reporting time is **right-censored**: we know its survival time is **at least the observed age**, without knowing its end time. With enough data and statistical expertise, **survival analysis** can estimate the probability of remaining unresolved past X days. Never put a Kaplan–Meier median onto a dashboard if the cohort is small, censoring patterns are unexplained, or assumptions fail.

## 21. Kaplan–Meier Conceptually and Its Limits

Given cases with start times and “production verified” events, Kaplan–Meier estimates the probability of **not yet reaching the event** over time:

\[
\hat{S}(t)=\prod_{t_j\leq t}\left(1-\frac{d_j}{n_j}\right)
\]

Where \(d_j\) is the number of cases ending at time \(t_j\), and \(n_j\) is the count at risk just prior to \(t_j\). Cases without events by the cutoff are typically **right-censored**.

**Professional caveat:** This method relies on censoring assumptions and careful interpretation; when teams routinely close easy cases early and leave hard cases open, conclusions require caution. A survival curve does not replace an **aged open backlog** dashboard or severity/asset breakdowns.

### 21.1. Simplifying Before Survival Analysis Is Needed

For smaller teams, start by reporting:

1. Counts of new/confirmed/resolved cases in the period.
2. Duration distribution of closed cases.
3. Open case counts, **current ages**, and overdue cases by risk.
4. Cases **missing milestones/results due to insufficient evidence**.

Never pretend to compute **median time-to-remediate across all 10 cases** when 7 remain open.

## 22. Defining SLA/SLO by Risk, Not Scanner Severity Alone

A tool's “High” alert is not automatically business-critical. Review **data/account/business impact, exploitability, exposure, confidence, and controls**, then assign a **risk priority** per policy.

| Illustrative Internal Risk Tier | Triage Target | Remediation Target | Notes |
|---|---|---|---|
| **Critical / Urgent** | Rapid, per on-call policy | Emergency coordination and containment if needed | Do not wait for normal sprint |
| **High** | Within approved short response window | Per risk-based deadline | Clear owner and escalation |
| **Medium** | Scheduled triage backlog | Prioritize by risk/asset | Do not leave unbounded |
| **Low** | Periodic schedule | Bundle into improvement plans | Still needs tracking and scope |
| **Informational/Hotspot** | Contextual review | No automatic remediation deadline | May need hardening |

**The table omits fixed hour numbers**, because deadlines must come from contractual/operational unit policies. When tracking KPIs by severity, record **original scanner severity**, **reviewed risk priority**, and **timestamps of every change** to prevent arbitrary relabeling.

### 22.1. When Risk Escalates from Medium to Critical

Define clock rules explicitly: does the new deadline start from **first detection**, **when new info became known**, or another clause? Never alter milestones and “reset the clock” arbitrarily. Log a `RISK_RECLASSIFIED` event with reason and timestamp; report under both old/new policies when auditing compliance.

## 23. Target Attainment Rate: Getting the Denominator Right

For example, measuring the share of **confirmed Critical findings production-verified within the policy deadline**:

\[
\mathrm{Attainment}=
\frac{\text{Number of eligible cases meeting the milestone on time}}
{\text{Total eligible cases due to meet the milestone in period}}
\times100\%
\]

**“Eligible” must be defined**: which services, environments, policy versions, start milestone, locked deadline, and how open overdue cases are counted. Avoid counting only **closed** cases: unfinished overdue cases must appear in the proper denominator, or dashboards can be gamed simply by leaving tickets open.

### 23.1. Do Not Confuse Compliance with Risk Exposure

An overdue case may be **mitigated via feature flag** prior to a root fix; model containment/mitigation/recovery milestones separately. Time-to-containment may look good while remediation lag persists. Report both; never swap “fixed” for “mitigated” to hit KPIs.

## 24. Reopened Findings: Do Not Automatically Reset Resolution Time

A case can be closed erroneously, after which:

- A new scanner run still reports the same root cause.
- The fix blocked one code path while missing another.
- Staging passed yet production deployed without the config.
- A regression reappeared after deployment.

If reopened because **the bug was never fully fixed**, do not treat it as a new case with a fresh `t2`; keep the **original first-signal** and log `REOPENED`, `REOPEN_REASON`, `VERIFICATION_INVALIDATED`. Report:

| Metric | Meaning |
|---|---|
| **Reopen rate** | Share of closed cases reopened within a defined window |
| **False closure count** | Closed without evidence meeting the definition |
| **Time from false closure to reopen** | Latency in catching bad closures |
| **True remediation duration** | Time until the final valid verification |

If the vulnerability **was genuinely fixed and later reintroduced by an independent change**, you may create a **new regression case linked via lineage** rather than carrying all prior time on the old case. Rules must be documented and auditable.

## 25. Duplicates, False Positives, and Accepted Risks: Three Distinct Endings

| Disposition | Real Vulnerability? | Has Time-to-Confirm/Remediate? | Recording Practice |
|---|---|---|---|
| **CONFIRMED** | Proven within scope | Measure time-to-confirm; remediation upon completion | Retain evidence, owner, and risk |
| **FALSE_POSITIVE** | No, per reviewed evidence/conditions | Measure time-to-disposition; no fix lag | Store reason, rule-tuning scope |
| **DUPLICATE** | Same logical root cause | Fold into parent; do not multiply cases | Retain original detection and occurrences |
| **ACCEPTED_RISK** | Real issue accepted for a bounded period | Not counted as remediated | Approval, scope, expiry/review date |
| **MITIGATED** | Root cause remains yet risk reduced | Measure time-to-mitigation separately | Compensating control and monitoring |
| **NOT_APPLICABLE** | Finding outside asset/route/context | Measure time-to-disposition if needed | Do not mark all occurrences FP automatically |
| **UNVERIFIED/NEEDS_REVIEW** | Unclear | Confirmation clock unfinished | Remains open; never convert to resolved |

Poor rule tuning can generate many **false positives**. Computing overall time-to-disposition helps show triage cost, yet equating it with remediation lets high FP rates artificially drag down “MTTR”.

## 26. Measuring Wait Intervals Without Masking Other Phases

| Phase | Entry / Exit Events | Typical Owner | Bottleneck Signal |
|---|---|---|---|
| Scan scheduling | eligible → scanner signal | CI/AppSec platform | PR scan queue / runner shortage |
| Ingestion | signal → normalized alert | Security platform | Parser/fingerprint/report failures |
| Assignment | ingested → owner set | AppSec/engineering leads | Ticket lacks owning team |
| Investigation | triage started → disposition | AppSec/dev | Missing reproducer, logs, test actor |
| Engineering | confirmed → fix candidate | Dev owner | Code complexity, dependencies |
| Verification | fix candidate → valid security retest | QA/AppSec | Route/session/build mismatch |
| Release | verified candidate → production verified | Release/SRE | Deployment window / config drift |

Never use this table to “blame” individuals. Long durations can reflect **high-risk changes requiring rigorous review**. The goal is to **pinpoint workflow improvements without lowering verification or fix quality**.

## 27. Multi-Tool Systems Produce Delayed and Differing Signals

Hypothetical example:

- **Semgrep** flags a finding in the PR pipeline at 08:00.
- **CodeQL** query returns a matching path at 08:45.
- Ticket is auto-created at 09:00.
- Reviewer confirms the vulnerability at 11:00.
- **ZAP** does not alert because staging had not yet deployed that route.

Record **`first_signal` = 08:00** on the logical case; keep CodeQL as a **corroborating signal**; do not treat ZAP's silence as false-positive evidence when **DAST lacked scan opportunity**. Also measure **ingestion delay = 1 hour** if the ticket landed at 09:00. Only after ZAP tests the right artifact/route/actor can you evaluate DAST detection delay separately.

### 27.1. A Tool Missing a Finding Does Not Mean “Infinite Time-to-Detect”

For a tool that lacks rule support, skipped a module, or never reached an endpoint, record **`NOT_ELIGIBLE`/`NOT_ASSESSED`**. Never insert `0` or `∞` into latency datasets as a numeric duration. To measure detection power, use **recall on a ground-truth benchmark** and state its limits.

## 28. Detection Coverage Is a Vital Denominator

A detection-time dashboard must display **detection opportunity coverage**:

| Layer | Denominator to Count | Evidence |
|---|---|---|
| Semgrep SAST | Mandatory files/modules/rules | Scan manifest, rulepack revision, skipped counts |
| CodeQL SAST | Database modules/languages/query packs | Extraction/build logs, query completion |
| SonarQube if used | Source/bytecode & server analysis complete | Task ID, project, gate, scanner/version |
| ZAP passive | Real responses observed; passive queue drained | History, route/actor/Content-Type, passive status |
| ZAP active/API | Endpoints/methods/actors tested | Request/response oracle, status, side effects |
| Burp manual | HTTP exchanges executed by tester | Redacted history and scope |
| Release verification | Target deploy artifact/config | Image digest, deployment trace, runtime assertion |

**Fast while missing 30% of scan scope** is not improved time-to-detect. If a route was never scanned, never place it into “0 detections in 2 hours” as a true negative.

## 29. Distinguishing Newly Detected vs Newly Introduced

An issue appearing for the first time on today's dashboard could be due to:

1. Today's code/config genuinely changed and introduced the flaw.
2. Old code existed yet a **new rule/query pack** recognized the pattern.
3. The scanner expanded module coverage or removed a prior exclusion.
4. ZAP finally logged in with the right actor/route today.
5. Report imports were broken in earlier runs.
6. A refactor changed the scanner fingerprint even though the root cause stayed the same.

Define **newly introduced**, **newly detected**, and **first assessed** separately. Never blame a new pull request if the finding is actually **newly detected pre-existing debt**. Conversely, if a PR adds a new path making an old flaw reachable, risk/impact and deadlines may need updating even if the sink predated the PR.

### 29.1. Why This Distinction Affects Detection Time

If `t0` is set to the day the scanner first noticed the issue, introduction→signal is always 0 and **MTTD becomes meaningless**. If `t0` cannot be traced, mark it **`unknown`**; use first eligible scan **`t1`** for a separate metric without pretending it is `t0`.

## 30. Measuring False Positive Share to Explain Confirmation Time

An internal measure can be:

\[
\mathrm{FP\ disposition\ rate}
=\frac{\text{Unique alerts reviewed and concluded FP}}
{\text{Unique alerts with sufficiently evidenced dispositions}}
\times100\%
\]

**Note:** This rate depends on how alerts are selected for review, deduplication, rulesets, and unresolved alerts. It is **not automatically a statistical false-positive rate across all negatives of a detector**. Do not call it “Semgrep accuracy” if the team only reviews alerts that are easy to check.

### 30.1. Report Review Volume Alongside Time

Two teams can both have a median time-to-disposition of 4 hours, yet Team A has 20 alerts/month while Team B has 2,000 alerts/month—very different **workloads**. Report **alerts ingested, unique cases, confirmed findings, FP decisions, unresolved alerts, and reviewer hours** alongside time metrics. High scan frequency with poor tuning can drive confirmation lag up through noise.

## 31. MTTR Is Not Incident Operations' Mean Time to Restore Service

In infrastructure/SRE operations, **MTTR** often stands for **Mean Time To Restore/Recover**, the time to restore service after an outage. In vulnerability management, teams use **Mean Time To Remediate/Resolve**.

| Phrase | Start Event | End Event | Do Not Equate With |
|---|---|---|---|
| Vulnerability remediation time | Finding confirmed or policy start | Fix verified on relevant target | Service incident recovery |
| Service restoration time | Incident started/detected | Service responds normally again | Code security issue fixed |
| Containment time | Incident/vulnerability risk identified | Mitigating control effective | Root cause removed |
| Release lead time | Fix candidate ready | Deployed/verified | Scanner detection |

In documentation and dashboards, prefer **explicit names with milestones and units**, such as `median_confirm_to_prod_verified_hours`, instead of an ambiguous `mttr` field.

## 32. Do Not Optimize by “Closing Tickets” Without Verification

A case may be marked **`FIXED_VERIFIED`** only when evidence satisfies policy:

- Code/config fixed the **root cause**, not merely suppressed the rule.
- The fix was built/tested on the exact **source SHA**.
- Scanner/query/route coverage matches the original finding.
- Staging runtime (if applicable) uses the exact **immutable artifact digest**.
- API/browser security assertions and side-effect oracles pass as required.
- Production deployment/rollout completed and verified if the metric is **production remediation**.
- Evidence, reviewer, and actual timestamps are recorded.

If a **Semgrep finding vanishes** because a file was excluded from scanning, emit no verified event. If **ZAP sees no alert** because login expired or the URL was not crawled, never treat that as proof of a fix.

### 32.1. Un-Deployed Fixes Still Need Reporting

Use statuses such as `FIX_READY`, `STATIC_RETEST_PASS`, `STAGING_VERIFIED`, `PRODUCTION_PENDING`, and `PRODUCTION_VERIFIED`, each with its own event timestamp. This pinpoints whether the bottleneck sits in engineering fixes or release engineering rather than lumping everything under “issue resolved”.

## 33. Minimum Data per Case to Compute Metrics

```yaml
# Illustrative internal schema, not native output of Semgrep/CodeQL/ZAP.
case_id: FIND-1042
service: orders-api
environment: staging-and-production
asset: /api/orders/{id}
finding_class: BOLA
original_scanner_severity: High
reviewed_business_priority: High
source_sha_first_seen: "<FULL_SHA_1>"
source_sha_fix: "<FULL_SHA_2>"
release_artifact_digest: "sha256:<SYNTHETIC_DIGEST>"
first_eligible_scan_at: "2026-11-02T08:00:00Z"
first_signal_at: "2026-11-02T10:00:00Z"
ingested_at: "2026-11-02T11:00:00Z"
triage_started_at: "2026-11-02T12:00:00Z"
confirmed_at: "2026-11-02T14:00:00Z"
fix_candidate_at: "2026-11-03T14:00:00Z"
static_retest_passed_at: "2026-11-03T16:00:00Z"
staging_verified_at: "2026-11-03T18:00:00Z"
production_verified_at: "2026-11-04T13:00:00Z"
disposition: FIXED_VERIFIED
evidence_refs:
  - "private-evidence/FIND-1042-raw-redacted"
  - "ci/commit-and-artifact-provenance"
  - "deployment/verified-runtime"
metric_policy_version: metrics-v2
```

**All timestamps, URLs, and IDs in this YAML are synthetic**, not a real finding. A pipeline must validate event provenance and temporal ordering rather than trusting self-declared contents inside a pull request.

## 34. Illustrative Python: Calculating Durations and Validating Inputs

The snippet below processes synthetic timestamps only; **it does not invoke scanners or send HTTP requests**:

```python
from datetime import datetime


def parse_utc(value: str) -> datetime:
    """Parse an ISO 8601 timestamp with timezone offset."""
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("Timestamp must include timezone")
    return instant


def elapsed_hours(start: str, end: str) -> float:
    a, b = parse_utc(start), parse_utc(end)
    if b < a:
        raise ValueError("End timestamp precedes start timestamp")
    return round((b - a).total_seconds() / 3600, 3)


finding = {
    "signal": "2026-11-02T10:00:00Z",
    "confirmed": "2026-11-02T14:00:00Z",
    "fix": "2026-11-03T14:00:00Z",
    "prod_verified": "2026-11-04T13:00:00Z",
}

assert elapsed_hours(finding["signal"], finding["confirmed"]) == 4
assert elapsed_hours(finding["confirmed"], finding["fix"]) == 24
assert elapsed_hours(finding["confirmed"], finding["prod_verified"]) == 47
```

**This example illustrates only calendar-hour arithmetic with timezone-aware datetimes.** Production systems need stricter validation: event types, source signatures, case dedup, incomplete/reopen logic, production artifact identity, and policy-specific clocks. **Never coerce null or unknown timestamps into default date strings** just to keep code from raising errors.

## 35. Illustrative SQL: Median Confirmed-to-Verified Across Completed Cases

Assuming an internal `security_cases` table (not a scanner table) on PostgreSQL:

```sql
-- Measures verified cases in the filtered set only. Does not represent open backlog.
SELECT
    COUNT(*) AS completed_cases,
    AVG(EXTRACT(EPOCH FROM (
        production_verified_at - confirmed_at
    )) / 3600.0) AS mean_hours,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (
            production_verified_at - confirmed_at
        )) / 3600.0
    ) AS median_hours
FROM security_cases
WHERE disposition = 'FIXED_VERIFIED'
  AND confirmed_at IS NOT NULL
  AND production_verified_at IS NOT NULL
  AND production_verified_at >= confirmed_at
  AND metric_policy_version = 'metrics-v2';
```

**Query limitations:** it evaluates the `FIXED_VERIFIED` cohort **unbounded by month or severity**, carrying **completed-case bias**. Real dashboards need explicit time windows/cohorts, logical-case dedup, environment scope, and a **separate open-backlog table**. `PERCENTILE_CONT` uses continuous interpolation, **unlike nearest-rank p95** in Section 19; standardize one method before comparing numbers.

## 36. Illustrative SQL: Currently Open Backlog and Case Ages

```sql
-- :snapshot_utc is a timestamptz parameter supplied by the reporting engine.
-- Excludes false positives or duplicate children per policy.
SELECT
    case_id,
    reviewed_business_priority,
    confirmed_at,
    EXTRACT(EPOCH FROM (
        :snapshot_utc::timestamptz - confirmed_at
    )) / 3600.0 AS open_age_hours
FROM security_cases
WHERE confirmed_at IS NOT NULL
  AND production_verified_at IS NULL
  AND disposition IN (
      'CONFIRMED', 'MITIGATED', 'ACCEPTED_RISK', 'FIXED_IN_CODE'
  )
  AND confirmed_at <= :snapshot_utc::timestamptz
ORDER BY open_age_hours DESC;
```

**This SQL is a design illustration and has not been executed on any database.** Organizational states may differ; `ACCEPTED_RISK` needs its own policy rather than sitting indefinitely inside the remediation backlog. If a case has an invalidated closure later reopened, the projection must track **closure validity** accurately instead of relying solely on null checks.

## 37. Data Quality Is a KPI of the Dashboard Itself

A metrics system can boast great average durations while 40% of records lack `confirmed_at` or `artifact_digest`. That is a data problem. Display:

| Check | How to Detect |
|---|---|
| **Missing event timestamps** | Percentage of cases with null mandatory milestones |
| **Invalid ordering** | End < start, unless explained/corrected |
| **Untrusted source event** | Missing event ID or audit reference |
| **Duplicate event ingestion** | Same `source_event_id` written multiple times |
| **Clock drift** | Abnormal gap between `occurredAt` and `recordedAt` |
| **Wrong artifact identity** | Scan source SHA differs from build/deploy |
| **Missing severity/risk context** | Has scanner label, lacks business priority |
| **Incomplete scans** | Tool failed, malformed report, stuck queue |
| **Orphan alerts** | Alert unlinked to logical case/owner |
| **Policy version mismatch** | Historical data recomputed under new rules without annotation |

### 37.1. Do Not Fix Negative Durations with `max(0, end-start)`

Clamping negative durations to 0 keeps charts from crashing yet **conceals clock skew, out-of-order events, or data corruption**. Report the rate of invalid records, investigate sources, and emit correction events. You may temporarily exclude bad records from duration stats while showing an **explicit exclusion count**, never erasing the audit trail.

## 38. Role-Specific Dashboards: Different Audiences Ask Different Questions

| Viewer | Core Question | Recommended Visuals / KPIs |
|---|---|---|
| **AppSec** | Are review queues and FP burdens shrinking? | Signal→confirm, triage backlog, disposition mix |
| **Engineering lead** | Which team/framework has fix bottlenecks? | Confirm→fix, open age, root-cause categories |
| **Release/SRE** | Are candidates verified/deployed fast and accurately? | Fix→production verified, deployment identity failures |
| **Security management** | How are critical exposures and SLA attainment trending? | Critical overdue, calendar elapsed, long-tail |
| **CI/platform** | Which pipeline has detection/ingest latency? | Scan opportunity→signal, ingestion latency, failed scans |
| **Product owner** | Which risks still impact business capabilities? | Confirmed impacted assets, exceptions/mitigations |

**Never rank individuals by mean MTTR without controlling for case mix.** Teams owning legacy systems, critical APIs, or strict release pipelines have different baselines. Use metrics to allocate resources and improve systems; publish assumptions and avoid turning single numbers into easily gamed rewards or penalties.

## 39. Multi-Layered Scorecard Instead of One “MTTR” KPI

Illustrative monthly scorecard (all figures hypothetical):

| Group | Metric | Hypothetical Value | Required Interpretation |
|---|---|---|---|
| Scanner health | In-scope runs / required runs | 92/100 | 8 runs incomplete |
| Discovery | Median eligible-scan→first-signal | 1.5 hours | Only cases with known t1/t2 |
| Ingestion | Median signal→ingested | 0.2 hours | Some integrations may lag longer |
| Triage | Median ingested→confirmed | 8 hours | Confirmed cohort only, excludes FP |
| Disposition | FP share among adjudicated alerts | 28% | Not statistical detector specificity |
| Engineering | Median confirmed→fix commit | 30 hours | Excludes deployment wait |
| Verification | Median fix→staging verified | 9 hours | Test scope must be valid |
| Release | Median confirmed→prod verified | 72 hours | Completed cases only |
| Open risk | Confirmed High/Critical overdue | 7 cases | Inspect oldest ages and business impact |
| Data quality | Cases with complete required event evidence | 96% | 4% ineligible for duration stats |

**Never summarize this table as “good” when 8 runs are incomplete or 7 cases are overdue.** Effectiveness combines **detection eligibility, correctness, speed, and residual risk**; arbitrary composite scores hide critical problems.

### 39.1. Choosing the Right Visualization for the Question

To spot bottlenecks, use a **stacked duration breakdown** across stages (ingest wait, triage, engineering, verification, release). To spot tail risk, use **age distributions** or **p90/p95** by severity/cohort. To track open work, use open backlog counts/ages or survival curves when valid. A single line chart of averages rarely tells the story.

## 40. Data Collection Architecture: SAST/DAST → Ticket → Deployment

```mermaid
flowchart TD
    A["Git / source SHA + PR metadata"] --> B["Semgrep + CodeQL analysis"]
    C["Artifact digest + staging runtime"] --> D["ZAP / authorized API security tests"]
    B --> E["Normalized scanner occurrences"]
    D --> E
    E --> F["Dedup/correlation + event store"]
    F --> G["Case owner / triage / confirmed / FP"]
    G --> H["Fix commit + CI regression tests"]
    H --> I["Staging / production deployment events"]
    I --> J["Valid verification evidence"]
    F --> K["Cohorts + metric calculator"]
    G --> K
    J --> K
    K --> L["Dashboard: durations, open ages, SLA, coverage"]
    L --> M["Process improvement + policy review"]
```

Connectors/integrations feed events into an **event store or security finding system**. Never parse directly into a dashboard that keeps only the latest status; you will lose history, late-arriving events, and auditability when rule/metric definitions change.

### 40.1. Separating Event Emitters from Display Systems

The source of truth for `fix_commit` is usually Git/CI; for `deployment`, the deployment controller/registry; for `confirmed`, triage with evidence and reviewer permissions; for `first_signal`, the raw scanner report/task—not **dashboard render time**. The aggregator must verify **matching identities**, never trusting timestamps/IDs self-asserted in untrusted PRs.

## 41. Semgrep: Which Data Feeds First Signal?

When Semgrep scans a repository, reports can contain **rule ID, file/line, finding evidence, scan status, and source revision context** depending on command/version/config. An internal adapter should preserve:

1. `scan_run_id`, scanner version, and ruleset revision.
2. **Exact source SHA**, branch/PR context, and scanned files/modules.
3. Rule IDs and results with sufficient metadata, with timestamps **sourced from the job/report**.
4. Skipped files, timeouts, parser issues, and non-zero exits.
5. Fingerprint/correlation reference and report hash.
6. Earliest valid occurrence of the logical case; do not record every nightly scan as a new case.

**Never infer scanner detection time from file `mtime`** after upload to an artifact store. Prefer event/task log timestamps and track upload lag separately. If a tool lacks **per-finding emission time**, use **scan completion time as an explicitly labeled approximation**, without claiming it is the exact moment the rule matched.

## 42. CodeQL: Query Results and SARIF Are Not Triage History

CodeQL typically builds an **analysis database**, runs queries/`.qls` suites, and exports SARIF or uploads results to a code scanning platform. Separate:

- **Database extraction/build time:** time to build the proper representation.
- **Query evaluation time:** time spent running queries.
- **Report ready time:** when complete, valid results are written.
- **Alert ingestion time:** when the finding system receives events.
- **Human confirmation time:** when a reviewer validates/assesses the security issue.

A SARIF file containing results does not mean **a reviewer confirmed them** when the file was generated. If the database missed a Java module or a query timed out, mark an incomplete scan and **do not infer zero findings**. Comparing CodeQL against Semgrep requires the same source SHA and eligibility/rule capability, not merely each tool's “time-to-first-report”.

## 43. OWASP ZAP: Runtime Identity and Authenticated Coverage

DAST latency must tie to the **running build**, not just the repository. A ZAP run should record:

| Metadata | Why Does It Affect Time Metrics? |
|---|---|
| Target origin/environment | Avoid confusing staging with production |
| Immutable image digest and config revision | Know which version had the bug |
| Scan start/end and passive queue status | Did the report actually finish? |
| Auth actor, role, test tenant | Did routes run under the right permissions/context? |
| Route/method/operation inventory | Was there a detection opportunity in scope? |
| Passive vs spider vs active vs API test | Could the tool test the flaw being timed? |
| Redacted raw HTTP evidence | Did the alert hit the real response or only login? |
| ZAP version/add-on/policy | Rule scope and finding classification |

ZAP Baseline can run a **spider to generate traffic** and passive analysis, yet **does not automatically test BOLA**. An alert emitted at 10:00 on `/login` is not the “detection time” of BOLA on `/api/orders`. When the target has not yet deployed a fix candidate, ZAP's silence cannot time verification of a new commit.

### 43.1. Burp Manual Evidence Can Serve as First Signal

If a tester using **Burp Suite** discovers an issue first within authorized scope, that timestamp can be **`first_signal_at`**, with detection source **`manual DAST`**. Store the ticket, redacted HTTP evidence, scope, and confirming reviewer. **Never default detection source to ZAP** merely because ZAP ran later.

## 44. CI/CD: Timing Metrics Must Be Separate from Quality Gates

A pipeline may implement:

```yaml
# Illustrative internal contract, NOT directly executable CI vendor syntax.
pipeline: devsecops-findings-and-timing
on_source_change:
  - checkout_source_sha
  - run_semgrep_and_codeql
  - validate_full_rule_and_module_coverage
  - archive_reports_with_hashes
  - publish_scanner_events_with_source_timestamps
on_release_candidate:
  - identify_immutable_artifact_digest
  - deploy_isolated_staging
  - execute_authorized_zap_and_api_tests
  - validate_actor_route_coverage_and_scan_health
on_confirmed_case:
  - assign_owner_and_business_risk_priority
  - record_review_evidence_and_event_timestamps
on_fix:
  - link_fix_commit_and_build
  - recheck_scanner_findings_and_security_regression
  - verify_staging_and_production_using_artifact_identity
metrics:
  - emit_append_only_events
  - compute_completed_and_open_cases_separately
  - publish_data_quality_and_coverage
release_gate:
  on_missing_required_scan: BLOCKED
  on_missing_required_verification: BLOCKED
  on_new_blocking_finding: FAIL
  on_valid_pass: PASS
```

**This is a design contract for real CI jobs**, not commands directly readable by Semgrep/CodeQL/ZAP. A system can **PASS a quality gate while holding open legacy risks** per policy, or **FAIL due to a missing scan** despite 0 alerts. Never use duration metrics to allow shipping when the security gate FAILS.

### 44.1. Do Not Wait for Production to Measure

If risk priority is high and a fix exists on a PR, capture the **code-fix timeline** right away; staging/production verification follows. Multiple milestones let dashboards highlight “fix ready yet waiting to deploy” instead of leaving tickets in a generic status.

## 45. Escalation: Critical Findings Require Action, Not Just KPI Collection

When a finding can affect sensitive accounts/data or critical workflows:

1. Create the alert/case with source SHA/target identity and minimal evidence.
2. Verify **scope and confidence** rapidly instead of waiting for end-of-day batch dashboards.
3. Assign AppSec + service-team owners, engaging on-call if policy mandates.
4. Evaluate containment: feature flags, controlled route disablement, gateway policies, or token revocation when genuinely needed and approved.
5. Record `CONTAINMENT_APPLIED` independently of `FIX_CANDIDATE` and `PROD_VERIFIED`.
6. If indicators point to an **actual incident or compromise**, escalate to incident response rather than leaving it as a vulnerability ticket.
7. Afterward, use the timeline to spot slow points and update detection rules/tests.

**Risk detection time differs from confirming an active attack.** A SAST/DAST finding does not itself prove an incident. Never use vulnerability MTTD to describe attacker detection time without a separate incident event model.

## 46. Metric-Driven Improvement: Pick One Bottleneck, Change One Process

Example service medians:

| Stage | Before Improvement (Hours, Hypothetical) | Intervention |
|---|---:|---|
| Eligible scan → first signal | 3 | Run scans on PR and ensure module coverage |
| First signal → ingest | 6 | Fix SARIF/webhook ingestion queue |
| Ingest → confirmed | 30 | Standardize evidence templates, assign reviewers |
| Confirmed → fix candidate | 24 | Create regression reproducers and code owners |
| Fix candidate → staging verified | 20 | Use ephemeral staging with artifact digests |
| Staging verified → production verified | 48 | Risk-prioritized release workflow |

**High-impact improvement:** if the team cuts scanner runtime from 3 hours to 1 hour while release takes 48 hours, the gain is real yet misses the largest bottleneck. Prioritizing the **deployment verification pipeline** or triage evidence/ownership yields more impact. Still, minimizing every interval is not always right: complex Critical fixes sometimes require deeper review and broader testing.

### 46.1. Post-Improvement Evaluation Must Keep Cohort and Policy Constant

Before/after comparisons should hold **risk mix, service scope, ruleset, triage definitions, artifact types, and observation duration** comparable. If post-change numbers only accept fewer finding types or rarely confirm hard cases, a lower median does not prove improvement. Report **open ages, overdue counts, coverage, FP burden, and deployment verification** as well.

## 47. Exercise A: Calculating Intervals from the Event Table

Using the timeline in Section 11:

1. Calculate `eligible_scan_to_signal` and `signal_to_ingest`.
2. Calculate `ingest_to_confirm` and `confirmed_to_fix_candidate`.
3. Calculate `confirmed_to_production_verified`.
4. If a report only states “remediation = 24 hours”, what is missing?
5. If production lacks deployment evidence, can you leave `t9` null and declare “production remediated”?
6. If `t0` is found to be guesswork, which metrics must be marked `unknown`?

### 47.1. Guided Answers

- `eligible_scan_to_signal = 2h`; `signal_to_ingest = 1h`.
- `ingest_to_confirm = 3h`; `confirmed_to_fix = 24h`.
- `confirmed_to_production_verified = 47h`.
- “24 hours” measures only **engineering fix lead time**, omitting verification and release.
- If `t9` is unverified, `production_verified_at=null`; the case stays in the corresponding open/unverified cohort and **cannot be marked complete**.
- If `t0` is unknown, **introduction_to_signal** and **total exposure** cannot be computed; `t1/t2/t3/t5/t6/t9` intervals remain computable when evidence is valid.

## 48. Exercise B: Statistics on Five Durations and One Open Case

Given five completed durations (hours) `[2, 4, 7, 24, 48]` and a sixth case confirmed **72 hours ago** yet not yet production-verified.

**Questions:**

1. Mean and median of the 5 completed cases?
2. Nearest-rank p95 of the 5 completed cases?
3. Can you include the 72-hour age in the completed sample and report a 6-case median “MTTR”?
4. Where should the sixth case be displayed?
5. Describe two common errors when comparing a month with many open cases against a month with few open cases.

### 48.1. Guided Answers

- Mean **17 hours**, median **7 hours**, nearest-rank p95 **48 hours** on the completed cohort.
- **No**—do not treat 72 hours as a completed duration: it is only the **minimum open age as of snapshot**, a right-censored case.
- Report **completed: 5, open: 1, longest open age: 72h** (since there is one open case).
- Selecting only resolved cases introduces **selection bias**; computing percentiles on tiny cohorts or unclear timestamps creates **false precision**.

## 49. Exercise C: Selecting a High-Impact Improvement

**Hypothetical context:** High/Critical cases in a service show median durations:

```text
eligible scan -> first signal:   2 h
first signal -> ingested:        0.5 h
ingested -> confirmed:           30 h
confirmed -> fix commit:        10 h
fix -> staging verified:         8 h
staging -> production verified:  60 h
open backlog: 11 confirmed cases, 4 overdue
data quality: 7% cases missing verification timestamps
```

**Discussion:**

1. Should you increase Semgrep scan frequency, add triage capacity, or improve release verification first? What data is still missing?
2. If `signal→ingested` drops from 0.5h to 0.1h, what conclusion is valid?
3. If policy changes to treat fix commit as resolved, median “MTTR” drops—does actual security posture change?
4. What should be done about the 11 open cases and 7% incomplete timestamps?
5. What changes should be checked one month after improvement?

### 49.1. Recommended Approach

Two major bottlenecks stand out: **ingested→confirmed (30h)** and **staging→production verified (60h)**. Depending on risk and release windows, prioritizing evidence/owner workflows and release verification automation likely yields far more value than shaving minutes off scanners. Still, inspect **severity mix, incident constraints, workload, deploy approvals, and open cases** before concluding. Never change completion criteria to polish numbers; fix data quality and preserve history.

## 50. Gherkin: Acceptance Criteria for a Timing Pipeline

```gherkin
Feature: Auditable measurement of detection, confirmation, and remediation time

  Scenario: Two detection sources on the same root cause do not create two cases
    Given Semgrep emits a signal for source SHA c1 at 08:00
    And CodeQL emits a corresponding signal for the same root cause at 10:00
    When the platform normalizes and correlates both occurrences
    Then only one logical security case is created
    And the case's first signal is 08:00 if both signals are valid
    And provenance from each scanner is preserved

  Scenario: Only an eligible scan counts as a detection opportunity
    Given ZAP Baseline only observed GET /login on the staging target
    And the BOLA test requires GET /api/orders/order-c with actor alice-blue
    When the system calculates detection opportunity for BOLA
    Then that Baseline run is not counted as an eligible BOLA scan
    And the missing route/actor is recorded as NOT_ASSESSED

  Scenario: Do not substitute alert import time for signal time
    Given a CodeQL signal occurred at 09:20Z
    And the report was ingested at 13:20Z
    When the dashboard computes ingestion latency
    Then ingestion latency is calculated as 4 hours
    And first signal is not overwritten with 13:20Z

  Scenario: Triage start requires an evidenced action
    Given a bot auto-assigns a ticket immediately after import
    And no source review or raw HTTP evidence exists yet
    When computing time to first triage
    Then auto-assignment is not counted as triage started
    And time to assignment is reported separately

  Scenario: False positives do not count as remediated
    Given an alert was proven a false positive by a reviewer
    When computing time-to-disposition and time-to-remediation
    Then the alert counts in disposition metrics per policy
    And is excluded from the time-to-remediate sample of confirmed vulnerabilities

  Scenario: Unverified production cannot close as verified
    Given a fix commit was merged and SAST retest PASSED
    And production still runs the previous release image digest
    When measuring time from confirmed to production verified
    Then the case has no production verified event
    And the system reports FIXED_IN_CODE or PRODUCTION_PENDING

  Scenario: Open cases must not be filtered out of the backlog
    Given five verified cases have durations 2 4 7 24 48 hours
    And a sixth case was confirmed 72 hours ago without verification
    When rendering the dashboard
    Then the median of the five completed cases is 7 hours
    And the sixth case is reported with open age 72 hours at snapshot
    And 72 hours is not used as a completed remediation duration

  Scenario: Reopen due to faulty fix retains original first signal
    Given finding F1 was detected in scan run R1
    And F1 was closed yet the fix failed to resolve the root cause
    When the same root cause is detected again post-deployment
    Then a REOPENED event references F1 and the new run
    And F1's first signal timestamp is not reset
    And the faulty verification is recorded in audit history

  Scenario: Missing scanner coverage blocks faster-detection claims
    Given a new Semgrep run skipped a mandatory module
    And the new run finished faster than the prior run
    When the system compares detection latency
    Then the new run is flagged incomplete or blocked
    And detection is not claimed to have improved by shrinking scope

  Scenario: Invalid timestamps must emit a data quality event
    Given a case's confirmed_at precedes first_signal_at due to clock skew
    When the metric calculator computes duration
    Then negative duration is not silently clamped to 0
    And the record is tagged DATA_QUALITY_ERROR for investigation

  Scenario: Severity reclassification has an audit trail
    Given finding F2 was triaged as Medium
    And risk priority changed to Critical due to new impact intelligence
    When the system evaluates deadlines
    Then both classification events and their timestamps are retained
    And deadlines are computed per the current approved policy version

  Scenario: Incident and vulnerability metrics are not conflated
    Given an authorization flaw has been confirmed
    And there is no evidence of attacker exploitation
    When the executive dashboard outputs security finding metrics
    Then time-to-remediate is computed under the vulnerability event model
    And intrusion detection time must not be claimed from that finding
```

These are **verification criteria, not executed automated tests**. Implementation requires step definitions, fixture events, policy schemas, scanner report adapters, finding correlation, deployment provenance, and a safe test environment. Never modify production data or send out-of-scope DAST traffic for exercises.

## 51. Privacy, Security, and Access Control for KPI Data

Triage events can reference **unpatched vulnerabilities, internal paths, source snippets, screenshots, test accounts, ticket owners, and deployment records**. Aggregate metrics may be shared more broadly, while raw evidence needs strict controls:

| Data | Risk | Appropriate Practice |
|---|---|---|
| Raw HTTP request/response from ZAP/Burp | Cookies, tokens, PII, business data | Redact, store in secure evidence store, retention |
| Scanner source snippet | May contain secrets/sensitive source | Repo/project-scoped access control |
| Source SHA and image digest | Reveals internal build/provenance | Store in audited system with access control |
| Ticket assignee/reviewer | Can create pressure if used as individual KPI | Aggregate by team/risk; inspect details only when needed |
| Security case classification | Reveals attackable areas | Least privilege and access logging |
| Alert timestamps/event logs | Forms security response history | Tamper protection, retention, audit corrections |

### 51.1. Store Times, Not Credentials

Computing `t2→t5` requires only verified timestamps and case IDs; there is no reason to embed **Bearer tokens or session cookies** in dashboards. Evidence can use **secure references** pointing to redacted copies with separate permissions. Never include raw vulnerable payloads or customer identifiers in KPI exports unless serving an approved audit purpose.

### 51.2. Preventing Manipulation via Data Permissions

Pull request authors should not have direct permission to set `production_verified_at` or delete audit events. Production verification events must come from a **trusted deployment system + authorized security verification** with matching evidence. Metric policy administrators may require dual review when altering clock definitions or closure criteria.

## 52. Goodhart's Law: When KPIs Become Easily Gamed Targets

When a team is judged solely by “the smaller the MTTR, the better,” undesirable behaviors emerge:

- Closing tickets as soon as PRs merge, prior to deployment.
- Marking genuine findings as **`FALSE_POSITIVE`** or **`ACCEPTED_RISK`** to stop the remediation clock.
- Resetting timestamps by opening new tickets or improperly splitting/merging cases.
- Dropping long-lived cases from reports, counting only fast completions.
- Disabling rules, narrowing scan scope, or omitting authenticated DAST routes to cut finding counts.
- Downgrading severity from Critical to Low without a business risk review.
- Putting tickets `ON_HOLD` to pause clocks while hiding gross elapsed time.
- Prioritizing only easy fixes while leaving high-impact risks sitting open.

### 52.1. Guardrails Against KPI Gaming

A healthy metric suite pairs **counterbalancing** measures:

| Time Metric | Mandatory Guardrail |
|---|---|
| Detection latency | Scan opportunity/coverage, ruleset stability |
| Time to triage | Share of dispositions with evidence, FP/review burden |
| Time to fix | Regression tests and root-cause fixes |
| Time to verified remediation | Runtime artifact identity, reopen rate |
| Target attainment | Open overdue count, risk exceptions/expiry |
| Findings closed count | Backlog aging, repeat findings, unresolved risk |
| Pipeline scan duration | Successful reports, required modules/routes covered |

**Good metrics describe reality accurately enough to drive action**, not the smallest number achievable by changing how records are logged.

## 53. Checklist Before Publishing a DevSecOps Effectiveness Dashboard

### 53.1. Definitions and Calculations

- [ ] Metric names specify start/end events, units, cohort, and policy version.
- [ ] Generic MTTD/MTTR labels are avoided without explicit definitions.
- [ ] `t0 introduced` is set only with evidence, never backfilled from scanner date.
- [ ] `t1 eligible scan` requires right scope/rules/routes/actors for detection opportunity.
- [ ] `t2 first signal` comes from real scanner/manual test events, not ticket import time.
- [ ] Ingestion delay and triage wait are reported separately when needed.
- [ ] `CONFIRMED` is recorded only with policy-compliant evidence/reviewers.
- [ ] Fix commit, static retest, staging verify, and production verify are distinct milestones.
- [ ] Cases only at `FIXED_IN_CODE` are not counted as production remediated.
- [ ] UTC timestamps carry timezones; offsetless local times are not mixed.
- [ ] Business working hours and calendar elapsed hours are displayed separately.
- [ ] Pause/blocked/waiting states have audits and gross elapsed time, never silent stripping.
- [ ] Negative durations/inconsistent events are flagged as data quality errors.
- [ ] Mean, median, and p90/p95 list percentile method and sample size.
- [ ] Dashboards show open-case counts/ages, not just completed-case MTTR.
- [ ] Censored-case handling is explained if using survival analysis.

### 53.2. Findings, Severity, and Statuses

- [ ] Deduplication uses logical-case identity, not counting tool occurrences as separate cases.
- [ ] Source scan/tool/ruleset/deployment history exists for every finding.
- [ ] Newly detected is distinguished from newly introduced.
- [ ] Scanner severity is distinguished from reviewed business risk priority.
- [ ] Reclassifications emit events with clear deadline rules.
- [ ] `FALSE_POSITIVE` has evidence and is excluded from remediation samples.
- [ ] `DUPLICATE` links to parent with earliest first signal where appropriate.
- [ ] `ACCEPTED_RISK` has approval, scope, expiry, and is not counted as fixed.
- [ ] `MITIGATED` has a separate metric and is not treated as root-cause remediated.
- [ ] Reopens from false closures retain original case lineage and first signal.
- [ ] True post-fix regressions open linked cases where appropriate.
- [ ] Confirmed and overdue findings have assigned owners.

### 53.3. SAST/DAST and CI/CD Evidence

- [ ] Semgrep scans cover required sources/rulesets; skips/timeouts are counted.
- [ ] CodeQL database extraction/query completion valid; SARIF not empty from errors.
- [ ] ZAP scans match origin, actor, route, method, and artifact digest.
- [ ] ZAP passive queue drains before exporting final reports.
- [ ] Burp manual detections include timestamps and redacted raw evidence if first signal.
- [ ] DAST does not treat `302 /login` as authenticated endpoint coverage.
- [ ] Scanner errors or missing reports are not recorded as clean `0 findings`.
- [ ] Findings link to source SHA and build artifact/config revisions as needed.
- [ ] Fix verification matches production/staging deployments and security regressions.
- [ ] Quality gate PASS is separated from “dashboard has zero alerts”.
- [ ] Pipeline ingests append-only/auditable events from authorized sources, never trusting arbitrary PR inputs.
- [ ] Metric assumptions are published whenever scanner/CI/triage policies change.

### 53.4. Reporting, Risk, and Integrity

- [ ] Every chart states time window, cohort, denominator, and unknown count.
- [ ] Overdue open cases by risk appear alongside median durations.
- [ ] Data quality shows missing timestamp, duplicate, and stale scan rates.
- [ ] Incident response metrics are not confused with vulnerability remediation metrics.
- [ ] Dashboards support bottleneck analysis by team/service rather than blaming individuals.
- [ ] No single KPI incentivizes rule suppression, coverage cuts, or premature closures.
- [ ] Policies protect raw alerts, traffic, secrets, PII, and source snippets.
- [ ] Correction events and audit reviews exist for historical fixes.
- [ ] Metric definitions, severity policies, and reopen criteria are reviewed periodically.
- [ ] Illustrative reports in documentation are clearly labeled as synthetic data.

## 54. Summary

**Measuring time to detect, confirm, and remediate** in DevSecOps requires a **verifiable event timeline**: vulnerability introduction (when known), eligible scan, tool/manual signal, report ingestion, reviewer confirmation, fix creation, CI retest, and verified deployment in the protected environment. Never call all of these intervals **MTTD** or **MTTR** without specifying **start milestone, end milestone, cohort, denominator, and time unit**.

Statistically, **mean/median/p95** highlight different facets; **open** cases must be reported via backlog age or proper censored-data methods rather than vanishing from datasets. False positives, duplicates, accepted risks, mitigations, and reopened findings each carry distinct semantics and must not be counted as remediated vulnerabilities. A dashboard measuring only closed cases, skipping production verification, or shifting definitions arbitrarily can **look great numerically while misrepresenting risk**.

In **DEVSECOPS_SAST_DAST**, signals from **Semgrep, CodeQL, OWASP ZAP, Burp, and CI/CD** must be linked via **logical case ID, source SHA, deployment artifact/config identity, ruleset version, coverage, timestamps, and evidence**. Doing so reveals whether bottlenecks lie in scanning, ingestion, triage, engineering, retesting, or release—enabling targeted improvements and trustworthy security gates. **A sound measurement program does not chase the smallest number; it shortens real exposure while preserving coverage, accuracy, and fix verification.**
