# Evaluating On-Call Schedule Sustainability Based on Real Workload

## Learning Objectives

After this lesson, learners will be able to:

- Explain **on-call sustainability** from the perspectives of service reliability, human capacity, and maintaining response quality across many cycles.
- Distinguish **scheduled on-call hours**, **active incident effort**, **after-hours interruptions**, **post-incident follow-up**, and **recovery rest time**.
- Combine data from paging, incident timelines, primary/backup schedules, tickets, and responder feedback to measure real workload rather than just counting calendar shifts.
- Compute, compare, and interpret metrics such as **pages/shift, actionable page share, active response effort, after-hours interruptions, load concentration, backup burden, and coverage gaps**.
- Evaluate rotation edits, shift relief, cross-team load balancing, noise reduction, and support expansion **without hiding Sev1s or losing accountable owners**.
- Design a periodic review cycle, drills, and evidence-based improvements while respecting metric limits and responder privacy.

This lesson belongs to the **On-Call Operations** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module develops incident management skills from **detection, impact severity classification, and Incident Command through investigation, mitigation, and recovery verification**, paired with **emergency communications, blameless postmortems, runbook improvements, and response drills**. An on-call schedule only works if the people on it **remain capable of receiving and handling alerts safely over time**, not merely when calendar cells show no blanks.

> **Principle:** A schedule "fully staffed on paper" is not automatically sustainable. Measure **real handling load, rest disruption, unpredictability, backup capacity, and post-incident duties**. Never treat calendar hours as a direct measure of active work hours or personal health.

## 1. What Makes an On-Call Schedule Sustainable?

A sustainable on-call schedule distributes response duties so a team can operate across weeks, months, and peak seasons **without chronically relying on heroic sacrifice beyond recovery capacity**, while meeting incident response commitments.

Evaluate schedules across **four dimensions**:

| Dimension | Evaluation question | Risk if ignored |
| --- | --- | --- |
| **Coverage** | During committed hours, are primary, backup, and final tier genuinely ready? | Critical alerts go unowned |
| **Real workload** | How often are responders paged, how long do they work, how many incidents and open tasks pile up? | Team looks "staffed" on paper yet lacks handling capacity |
| **Fairness and recovery** | How are nights, weekends, major outages, and rest periods distributed? | Chronic disruption for a few, single-person dependencies |
| **Response quality** | Under heavier load, do ACK, triage, mitigation, comms, and recovery checks hold up? | Prettier schedules yet slower or missed incidents |

A quiet shift with few pages can still be exhausting if consumed by **one all-night Sev1**. Conversely, a shift with repeated automated alerts inflicts heavy **sleep disruption** even if technical effort minutes look modest.

### 1.1. Sustainability Does Not Mean "Zero Alerts"

The goal is not driving every page to zero. Real Sev1/Sev2 incidents must still wake responders. Sustainable schedules ensure:

- High-impact outages **still reach capable responders**.
- Alerts lacking urgent action route to tickets or diagnostic telemetry where safe.
- After prolonged incidents, **shift relief and recovery rest** exist.
- Load does not pile endlessly onto a few experts or teams.
- When staffing or permissions fall short, teams **surface the risk and escalate resources** rather than faking complete coverage.

### 1.2. Signs a Schedule Only "Looks Fine"

- Primary/backup list distinct names, yet the same person repeatedly handles both roles.
- Low page counts mask responders repeatedly stuck on **prolonged incidents**.
- Shifts rotate evenly, yet only one person holds production access or database knowledge.
- Zero empty hours on the calendar, yet shift boundaries lack **real handovers/ACKs**.
- Low median TTA hides responders **ACKing without ability to act**.
- Page volume drops fast after broad silences while **Sev1 detection remains untested**.
- Overnight incident responders routinely execute high-risk daytime changes the next morning.

## 2. Distinguishing Load Types That Must Never Be Conflated

Accurate measurement begins with **defining units**. One "on-call hours" column typically blurs very different demands.

| Concept | Unit | Meaning | What not to infer |
| --- | --- | --- | --- |
| **Scheduled primary hours** | Calendar hours | Window holding primary accountability | Equals active working hours |
| **Scheduled backup hours** | Calendar hours | Window holding backup availability | Equals time actually paged |
| **Active response time** | Minutes/hours | Time spent ACKing, triaging, mitigating, coordinating | Captures full sleep disruption |
| **Nighttime interruptions** | Interruption count | Wake-ups/interruptions inside defined rest window | Exact lost sleep hours |
| **Incident ownership duration** | Hours | Span holding an active incident role | Continuous hands-on keyboard work |
| **Escalation workload** | Count & duration | Load placed on backup/SME/IC | Should not be billed solely to first recipient |
| **Handover overhead** | Minutes | Prepping, syncing state, read-back, checks | Ignorable as "just a quick sync" |
| **Follow-up work** | Minutes/hours | Data checks, postmortems, runbook edits, tickets | All happened inside the on-call shift |
| **Standby restriction** | Qualitative / policy | Lifestyle constraints while staying reachable | Zero cost simply because no alert fired |
| **Recovery/rest arrangement** | Yes/no, adherence | Relief and rest scheduled per policy | Direct measurement of personal health |

**Standby hours vs. active work hours can carry distinct legal/policy classifications** depending on jurisdiction. This lesson does not convert standby time into labor hours or mandate specific rest rules; organizations must follow applicable labor laws, contracts, and HR policies.

### 2.1. One Incident Creates Load Across Multiple Roles

Example Payment API Sev1:

- **Primary:** takes page, verifies impact, executes rollback.
- **Backup:** checks second-region errors, potentially paged overnight.
- **IC:** coordinates, assigns roles, posts updates.
- **Database SME:** checks replication, aids failover.
- **Communications:** prepares notices, handles customer updates.
- **Next day:** reconciles transactions, updates runbooks, writes postmortem.

Counting only primary pages **underestimates load** on backup, SMEs, and post-incident owners. Crediting every minute of the incident to one engineer **overcounts** that person's effort. Tie measurements to **actual people/roles and verifiable actions**.

## 3. Data to Collect for Real Workload Assessment

Useful reviews blend automated telemetry with verified operational context without monitoring private personal habits outside work.

### 3.1. Data Sources

| Source | Fields to extract | Limitations to note |
| --- | --- | --- |
| **Schedules & overrides** | Service, shift, primary/backup, timestamps with time zone, swaps, replacements | Name on calendar does not prove readiness |
| **Paging events** | Alert ID/fingerprint, severity, recipient/team, send time, ACK, escalation | Sent does not prove responder woke up |
| **Incident timelines** | Incident ID, impact, roles, open/mitigation/recovery times, handoffs | Multiple responders work in parallel |
| **Action/task trackers** | Open tasks, owners, start/end, type, outcomes | Long-open ticket does not mean continuous work |
| **Alert quality reviews** | Actionable, duplicate, flapping, misroute, diagnostic-only, unknown | Labeling carries subjectivity; standardize criteria |
| **Production changes** | Change ID, operator, risk level, review/rollback times | Not every edit comes from a page |
| **Drills and tests** | No-ACK, fallback, coverage, participation time | Separate drills from real incidents |
| **Responder feedback** | Friction around interruptions, handovers, recovery rest | Collect voluntarily, minimally, and confidentially |
| **SLOs / user impact** | SLIs, regions/journeys affected, severity, duration | Never use incident severity to blame responders |

### 3.2. Minimum Event Schema

~~~text
event_id
alert_id / incident_id
service_id / environment / severity
timestamp_with_UTC_offset
event_type: PAGE_SENT | HUMAN_ACK | TRIAGE_START | ESCALATION |
            MITIGATION | RECOVERY | HANDOFF | FOLLOWUP
responder_role_or_pseudonymous_id
schedule_role_at_event: PRIMARY | BACKUP | SME | IC | OTHER
event_context: exercise | real_incident | planned_maintenance
actionable_review: yes | no | unknown
work_minutes_estimated_or_verified
relevant_change_or_ticket_link
~~~

Never store **personal phone numbers, medical details, family info, passwords, or customer data** to compute load. Use role IDs or internal identifiers with restricted detail access and aggregated reporting.

### 3.3. Choosing Evaluation Windows

One week can be skewed by a rare Sev1, while a month can hide a brutal cluster of bad nights. View multiple horizons together:

- **Per shift:** spot acute disruptions, missing owners, and immediate relief needs.
- **Per week / rotation:** compare load across responders and overlap friction.
- **Multi-week rolling window:** spot trends and effects after rule or schedule changes.
- **Peak seasons / events:** launches, promos, migrations, or holidays.
- **By incident class / severity:** avoid misreading periods with unusually many Sev1s.

When comparing before vs. after, align **definitions, durations, coverage, service mix, and major changes**. Never compare a quiet week against a major migration week as equivalent samples.

## 4. Normalizing Events to Avoid Double-Counting and Bias

### 4.1. Alerts, Pages, and Incidents Are Three Different Units

- **Alert:** condition detected by monitoring.
- **Page:** an intended interrupting notification sent to a responder or route.
- **Incident:** an impact coordination record spanning potentially many alerts, pages, and responders.

One database failure can generate 40 pages from 10 alerts yet remain one incident. When measuring:

- **Page load:** count actual pages sent to responders, distinguishing retries.
- **Incident load:** count incidents plus complexity, severity, and duration.
- **Interruption load:** count rest-window disruptions per published rules.
- **Response effort:** track verified or methodically estimated active work minutes.

Never "dedup" pages out of human load metrics just because they share an incident ID—the responder **still got woken up multiple times**. Equally, never claim 40 incidents occurred because 40 notifications fired.

### 4.2. Handling Edge Cases

| Case | Data handling |
| --- | --- |
| **Primary misses ACK, backup paged** | Log pages and activity on both tracks; mark who accepted and acted |
| **Late ACK after backup joined** | Keep both timelines; avoid counting two owners without split roles |
| **Retried alert with same fingerprint** | Count notifications toward load; link to incident for noise analysis |
| **One person acts as primary and SME** | Never double-count active minutes on the same work; tag multiple roles if needed |
| **One person handles two concurrent incidents** | Count two incidents, avoid double-counting overlapping wall-clock effort |
| **Incident crosses shift boundary** | Allocate effort by person and active window; keep IC/owners distinct |
| **Page at 23:59, triage past 00:30** | Store timestamp with time zone; avoid splitting across days wrongly |
| **Silenced alert** | Do not count unsent pages; track **missed critical** risk separately |
| **Drill test pages** | Tag as exercise and exclude from live incident load; track training time separately |
| **Responder lacked permissions** | Log wait time, misroute, and functional escalation; never mark them "slow due to individual skill" |

### 4.3. Never Infer Active Work From ACK-to-Resolved Duration

An incident open from 02:00 to 10:00 does not prove primary worked **8 straight hours**. There may be waiting periods, handovers, or pauses. Conversely, a 15-minute incident at 02:00 can cause **sleep loss and disruption** far exceeding 15 minutes.

Use consistent measurement: active intervals from timelines, lightweight logging on major work, and/or post-shift estimates sufficient for team visibility. Label **estimates clearly** and never force responders to log every minute of personal activity.

## 5. Balanced Evaluation Metrics

### 5.1. Coverage and Responsiveness

| Metric | Usefulness | Common pitfall |
| --- | --- | --- |
| **Coverage gap minutes** | Supported minutes missing valid primary or backup | Looking at calendar names without access/channels |
| **Qualified coverage** | Time with skilled, authorized, reachable responder | Counting unready trainees as independent primary |
| **No-ACK escalation rate** | Share of pages reaching backup/final tier | Ignoring alert noise, device bugs, stale schedules |
| **Unowned critical duration** | Time critical outages lacked confirmed responder | Dropping never-ACKed alerts from statistics |
| **Time to engage** | Page start to evidence of active triage | Treating ACK alone as active work |

### 5.2. Workload and Interruption

| Metric | Unit | Interpretation |
| --- | --- | --- |
| **Pages per shift** | Count/shift | Real notification volume by person and shift |
| **Actionable page share** | % reviewed pages | Share with urgent actionable justification; keep unknown separate |
| **Nighttime interruption count** | Count/night or shift | Disruptions inside defined rest window, not sleep hours |
| **Response effort** | Minutes/shift or period | Estimated/verified active handling and coordination |
| **Incident count by severity** | Incidents/shift | Separates Sev1/Sev2 volume and complexity |
| **Long-running incident exposure** | Shifts/hours involved | Burden of context continuity, handovers, relief |
| **Follow-up effort** | Minutes/period | Post-recovery reconciliation, runbooks, postmortems |
| **Backup activation load** | Pages/count and effort | How much backup actually carried and stayed ready |
| **Concurrent critical responsibilities** | Overlap duration | One person holding multiple critical tracks at once |
| **Interrupted rest/recovery arrangements** | Share of shifts honoring relief policy | Measures process execution without probing medical health |

### 5.3. Reliability Outcomes to Track Alongside

- Time to detect, ACK, triage start, mitigate, and verify recovery.
- Sev1/Sev2 incidents misrouted or unowned.
- Incidents worsened by conflicting edits or unclear handovers.
- Missed comms updates during prolonged incidents.
- Critical alerts lost after tuning noise controls.
- Improvement items closed **with passing retests**, not just config edits.

**Fewer pages** plus **steady response times** still do not prove sustainability if achieved via sleep deprivation, missing backup, or dumping post-incident cleanup onto daytime shifts.

## 6. Formulas and Limits to Understand

### 6.1. Actionable Share

~~~text
Actionable page share (%) =
    Reviewed pages requiring urgent action
    -------------------------------------- × 100
       Total reviewed pages in same scope

Non-actionable page share (%) =
    Reviewed pages requiring no urgent action
    ----------------------------------------- × 100
         Total reviewed pages in same scope
~~~

If 20 reviewed pages split into 12 actionable, 5 non-actionable, and 3 unknown, **state explicitly whether the denominator is 17 or 20**. Never silently fold unknowns into whichever side flatters results.

### 6.2. Pages/Shift and Effort/Shift

~~~text
Pages per observed shift =
    Total actual notifications to responders in scope
    -------------------------------------------------
                 Number of observed shifts

Active response effort per observed shift =
    Total logged/estimated active minutes across shifts
    ---------------------------------------------------
                 Number of observed shifts
~~~

Compare **by role** (primary, backup, IC, SME) and shift length. Comparing pages/shift between an 8-hour shift and a 24-hour shift misleads; add **pages per scheduled hour** as an exposure rate while remembering scheduled hours still differ from active work.

### 6.3. Coverage

~~~text
Qualified primary coverage (%) =
    Supported minutes with eligible primary
    --------------------------------------- × 100
        Total committed support minutes

Qualified primary-and-backup coverage (%) =
    Supported minutes with both valid primary and backup
    ---------------------------------------------------- × 100
               Total committed support minutes
~~~

Where policy does not mandate backup for a service tier, measure against that tier's true commitment rather than inventing fake targets. Conversely, never omit backup from coverage metrics to make charts look green when policy requires it.

### 6.4. Small Samples, Percentiles, and Averages

With few shifts or incidents, **P95 pages/shift or P95 TTA** swings wildly from one event. Always include:

- Sample size, observation window, and distribution/outliers.
- Median or typical range alongside means.
- Breakdown of shifts with long Sev1s vs. quiet shifts.
- Missing data, especially unACKed events.
- Distinction between **notification count** and **actual wake-up count**.

Never use a single statistical threshold to evaluate individual health or performance.

## 7. Sizing Coverage From Schedules Without Confusing It With Workload

### 7.1. Illustrative Role-Hours Calculation

A service committed **24 hours/day × 7 days/week** requires:

~~~text
Primary coverage requirement = 24 × 7 = 168 primary role-hours/week
Backup coverage requirement  = 24 × 7 = 168 backup role-hours/week
Total = 336 scheduled role-hours/week
~~~

With **6 engineers** rotating primary and backup evenly under ideal distribution, average schedule load is:

~~~text
336 scheduled role-hours / 6 people = 56 role-hours/person/week
~~~

**56 role-hours does not mean 56 hours of active work.** It merely expresses scheduled standby coverage. Whether standby time counts as working time, pay, compensatory rest, or legal limits follows **applicable law and organizational policy**, never this arithmetic alone.

### 7.2. Why Adding Headcount Alone Often Fails to Cut Real Work

If a 6-person team gets 60 useless pages a week, expanding to 8 engineers cuts pages per person slightly, yet:

- Useless signals persist; total team disruption stays high.
- More people require onboarding, drills, and access maintenance.
- One sole specialist may still get paged for nearly every outage.
- Handovers multiply and leak context without strong runbooks.

Address **alert quality, toil reduction, skill distribution, and staffing** together—not roster headcount alone.

### 7.3. When a Schedule Cannot Sustain Capacity

A calendar with names in every slot is still unfeasible when:

- One person sits primary on two critical services that can Sev1 together.
- Backup lacks production permissions or holds overlapping primary duty elsewhere.
- Shifts span many consecutive nights without relief/rest rules.
- Nobody knows key after-hours dependencies.
- Leave, holidays, or offboardings sit unsynced in the calendar.
- Team cannot verify paging/SSO or emergency call trees.
- Incident and follow-up work swamps normal working hours.

In those cases, **address coverage risk and communicate real capacity** rather than promising response times lacking backing resources.

## 8. Quantitative Example: Equal Shifts, Very Different Load

**Hypothetical context:** In a pilot of **8 night shifts** on production Payment API, four engineers each took **2 equal-length shifts**. Data below is reviewed and illustrative only—not representative of a full production month.

| Responder | Shifts | Total pages | Actionable pages | Non-actionable pages | Active minutes | Logged rest interruptions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **An** | 2 | 15 | 8 | 7 | 210 | 5 |
| **Binh** | 2 | 6 | 4 | 2 | 80 | 2 |
| **Chi** | 2 | 10 | 3 | 7 | 150 | 4 |
| **Dung** | 2 | 3 | 3 | 0 | 240 | 1 |
| **Total** | **8** | **34** | **18** | **16** | **680** | **12** |

Assume all pages in this sample were classified; in real life, report **unknown** separately if present.

### 8.1. Computing Metrics Accurately

- **Team pages/shift:** 34 / 8 = **4.25 pages/shift**.
- **Actionable share:** 18 / 34 ≈ **52.9%**.
- **Non-actionable share:** 16 / 34 ≈ **47.1%**.
- **Total active minutes:** 680 minutes = **11 hours 20 minutes**.
- **Mean active minutes/shift:** 680 / 8 = **85 minutes/shift**.
- **An's pages/shift:** 15 / 2 = **7.5**; Dung's: 3 / 2 = **1.5**.
- **An's active min/shift:** 210 / 2 = **105 min**; Dung's: 240 / 2 = **120 min**.
- **Chi's interruptions/shift:** 4 / 2 = **2**; Binh's: 2 / 2 = **1**.

Do not confuse the **team mean of 4.25 pages/shift** with per-shift median. This table aggregates by person rather than listing each of the 8 shifts separately, so **true per-shift median cannot be computed** from it.

### 8.2. What the Data Shows

1. **Equal shifts do not mean equal load:** everyone worked 2 shifts, yet An took 15 pages while Dung took 3.
2. **Fewer pages does not mean light work:** Dung had 3 pages yet spent 240 active minutes, likely on one long incident.
3. **Interruption load differs from effort:** Chi absorbed 4 interruptions despite only 150 active minutes.
4. **Nearly half of pages were non-actionable:** strong hypothesis to review alert quality, not an order to blindly delete 16 rules.
5. **Sample is only 8 shifts:** too small to conclude An always draws heavier shifts; check across more rotations, holidays, peaks, and incident types.

### 8.3. Conclusions Never to Draw

**Wrong:** "Dung got the most rest, so give Dung extra shifts." Dung had the highest active minutes and may have endured a brutal Sev1.

**Wrong:** "Chi had few active minutes, so Chi can take more pages." Chi suffered multiple interruptions, each harming rest quality regardless of brief technical effort.

**Wrong:** "Delete all 16 non-actionable alerts immediately." Classify causes, verify Sev1 guardrails, and check data risks first.

**Wrong:** "680 active minutes means the team only spent 11h 20m on call." Excludes standby constraints, disruptions, handovers, and post-shift work; 680 minutes measures only defined active minutes.

### 8.4. Next Analytical Questions

Reviewers should inspect finer details:

- Which pages belonged to one incident and caused repeated wake-ups?
- Did shifts share equal length, hours, and customer traffic?
- Did Dung handle a long Sev1, or were effort minutes logged inconsistently?
- How much load hit backups/SMEs or unscheduled helpers?
- Did anyone run high-risk daytime deploys right after an overnight outage?
- Does multi-week distribution match this 8-shift snapshot?

## 9. Evaluating Fairness: Balancing Responsibility, Not Identical Numbers

### 9.1. Multiple Dimensions of Fairness

| Perspective | What to compare | Why it matters |
| --- | --- | --- |
| **Schedule fairness** | Primary/backup, weekends, holidays, night shifts over cycles | Prevents trapping one person in tough slots |
| **Interruption fairness** | Off-hours call counts, disrupted nights, repeat pages | Protects real rest |
| **Effort fairness** | Active minutes, prolonged incidents, post-incident tasks | Curbs hidden off-schedule load |
| **Complexity fairness** | Severity, high-risk decisions, scarce SME load | Prevents funneling every hard ruling to one person |
| **Recovery fairness** | Whether relief and post-Sev1 workload reduction actually occur | Prevents night responders working full high-risk days |
| **Learning fairness** | Onboarding, shadowing, proper permissions, SME coaching | Gradually eliminates single-person dependencies |

Good policy does not force **identical weekly page counts**. Randomness, roles, and skills vary. Track **long-term trends, persistent skews, and controllable drivers**.

### 9.2. Measuring Load Concentration Without Individual Rankings

Track **page/effort share across responder groups** over multiple cycles to spot concentration. For example, An absorbed 15/34 ≈ **44.1% of pages** while holding 2/8 = **25% of shifts**.

This is a **prompt for inquiry**, not proof of unfairness. An may simply have caught two big incident nights or a misrouted rule. Inspect **time windows, services, rules, severities, and schedules** before tuning.

### 9.3. Watch SMEs and Backups Closely

A database SME might not sit on the primary schedule yet get paged on every Sev1. Ignoring SME support can make product-team metrics look balanced while **real strain piles onto Data Platform or one specialist**.

Measure **all mobilized responders**, not just the first ACK. Track team-level load and permission gaps when planning training, decoupling dependencies, or adding headcount.

## 10. Scenario Modeling for Capacity Needs

Sustainability asks not just "was last month okay?" but "if traffic jumps or someone is out, does the schedule stay safe?"

### 10.1. Model Inputs

- Support hours, criticality, primary/backup, and final-tier rules.
- Count of **independently qualified responders** per service, not raw headcount.
- Shift counts and lengths, rest rules, holidays/leave, overlap needs.
- Pages/shift distribution plus actionable/duplicate/misroute shares.
- Effort by severity and workstream, concurrent incident likelihood.
- Off-hours backup/SME escalations and handover overhead.
- Latency, customer SLIs, escalation rates, coverage gaps.
- Post-Sev1 recovery capacity and relief duration.

### 10.2. Scenarios to Stress-Test

| Scenario | Assumption | Question to answer |
| --- | --- | --- |
| **Baseline** | Current load and staffing | Can the team sustain schedules, backup, and rest? |
| **Sudden absence** | Authorized responder unavailable for a shift | Who covers without losing backup or double-booking? |
| **Multi-shift Sev1** | Prolonged outage needing IC/tech lead/SME | Who takes new alerts, who relieves outgoing responders? |
| **Two concurrent Sev1s** | Two critical services degrade at once | Can we split two streams and coordinate in parallel? |
| **Page storm** | Massive duplicate burst from one dependency | Does noise control still surface new critical alerts? |
| **Traffic peak** | More customers/transactions or migration | How do incident load and ops work scale? |
| **Paging/SSO outage** | Primary alerting path down | Does fallback call tree have staffed, independent paths? |
| **Sole SME absent** | Scarce expert unreachable | Do runbooks, trained backups, and valid rights exist? |
| **Service owner transfer** | Service moves to new team | Are catalog, routes, rights, schedules, and open work synced? |

### 10.3. Feasibility Verification Questions

For each scenario, answer at least:

1. **Who takes new alerts** at every point?
2. **Who continues open incidents** and relieves tired responders?
3. Do **backup/final tiers** remain independent and qualified?
4. Which **scarce skills** get double-booked?
5. Do any **unowned tasks** or **unowned critical alerts** appear?
6. Can **comms, logging, and recovery checks** continue cleanly?
7. Afterward, can staff take **recovery rest** while normal work proceeds?

If a schedule fails a realistic critical scenario, document the **capacity gap and risk mitigation**—never silently inflate individual expectations.

## 11. Analyzing Peak Load and Effort Components

### 11.1. Separating Peaks From Averages

A team averaging 4 pages/shift can still get hit by **20 pages in two hours** during a dependency outage. Averages hide:

- Continuous info overload and interruptions.
- Concurrent demand for IC, SME, comms, and scribe.
- Risk of a second independent incident arriving.
- Handover bottlenecks near shift end.
- Whether the responder can sleep afterward.

Inspect **per-shift and time-of-day distributions**, not just monthly totals. With small samples, reviewing **concrete heavy shifts** beats unstable percentiles.

### 11.2. Separating Effort Components

~~~text
Total period response effort (per definition) =
    actual triage time
  + actual mitigation/recovery time
  + logged coordination and comms time
  + handover time
  + in-period follow-up time

Exclude:
  - inactive standby hours from technical effort,
  - overlapping intervals double-counted for one person,
  - raw total duration a ticket/incident remained open.
~~~

This is an **operational classification**, not payroll timekeeping or wage calculation. Official work-hour rules follow applicable law and HR policy.

### 11.3. Load Is More Than Active Minutes

A single 02:00 page solved in 5 minutes can ruin the rest of the night's sleep. Record **interruption events** separately. Never force responders to report personal sleep hours, medical states, or private schedules to generate metrics.

Teams may collect **aggregated feedback** on shift disruption, next-morning readiness, and rotation sustainability—strictly voluntary and privacy-respecting.

## 12. Matching Fixes to Root Causes

### 12.1. No Single Fix Fits All Load Types

| Finding | Priority action | Guardrail |
| --- | --- | --- |
| Many duplicate, non-actionable pages | Review rules, dedup, grouping, duration, runbooks | Never drop Sev1, data, or security risks |
| Rare but marathon outages | Plan relief responders/IC, overlap, upskill backup | Zero ownership gaps or dual operators |
| Misrouted pages | Fix catalog/ownership/routing, test paths | Watch TTA, ACK health, no-ACK fallback |
| One SME paged almost every time | Cross-train team, grant scoped rights, runbooks | Never grant unreviewed broad privileges |
| Long-term night/weekend skew | Rebalance rotations/swaps, review rest habits | No double-booking or coverage drops |
| Frequent concurrent incidents | Add responders, split streams, IC rules | Clear single owner per task |
| Follow-ups dominate time | Prioritize backlog, safe automation | Never skip key data reconciliation |
| Chronic flapping alerts | Backtested hysteresis/duration per policy | No delayed urgent detection |
| No qualified relief | Align commitments/staffing, train, emergency tier | Never promise 24×7 on one person |
| Repeated back-to-back night disruptions | Enforce recovery rest and next-day load shedding | Confirmed, authorized replacement |

### 12.2. Fix Both People Support and System Design

Combine as needed:

- **Cut unhelpful alerts** to avoid needless wake-ups.
- **Upgrade runbooks and diagnostics** so real pages resolve faster.
- **Train and scope access** to eliminate sole-SME bottlenecks.
- **Tune schedules and rest relief** after overnight incidents.
- **Harden call-path redundancy** so backups and final tiers truly deliver.
- **Improve production change safety** via reviews, rollbacks, and clear operator ownership.

If a team stays chronically overloaded without headcount growth, service owners and authorized leaders must review **priorities, support windows, and accepted risk**. Never quietly drop critical alerts just to make workload graphs look nicer.

## 13. Protecting Rest Through Operational Policy

### 13.1. What Must Be Defined Upfront

A sustainable policy answers:

1. How does a responder **flag inability to continue safely**?
2. How is backup or relief summoned and **confirmed**?
3. After an overnight Sev1, who approves **adjusting upcoming shifts or daytime duties**?
4. Who verifies the outgoing responder is **cleanly released from pagers and incident roles**?
5. Do **shift limits, work-hour rules, and recovery rest** align with applicable law and policy?
6. If someone holds two services or two incidents, who redistributes load?
7. If no qualified replacement exists, which **resource escalation path** activates?
8. How is coverage availability logged without exposing private health details?

### 13.2. Example Relief Decision

> "INC-EXAMPLE-64 had a technical lead active from 00:30 to 06:00 ICT; impact dropped, data reconciliation remains. IC determines day-shift tracking is needed and outgoing responder requires recovery rest. Binh confirmed taking technical lead at 06:15 with dashboards, access, and runbooks ready; outgoing ceased production edits afterward. Incoming primary takes new-alert pager at 07:00 per verified schedule; backup stays intact and reconciliation has a separate owner."

This note captures accountability and readiness **without disclosing private health reasons**. If the replacement lacks rights, summon an authorized operator rather than borrowing the outgoing engineer's account.

### 13.3. Do Not Reserve Rest Relief Only for Official Sev1s

Repeated wake-ups from useless pages still wreck rest. Policies triggering relief solely after "official Sev1s" miss:

- Dozens of overnight pages from retries/flapping.
- Supporting two teams concurrently as SME.
- Incidents initially under-classified below actual severity.
- Maintenance/handovers running far past shift end.
- Consecutive disrupted nights without one giant incident.

Use interruption logs and responder feedback to **trigger recovery checks** while protecting privacy and policy compliance.

## 14. Periodic Review Workflow: From Data to Decisions

### 14.1. Execution Steps

~~~mermaid
flowchart TD
    A["Lock service / support hours / roster scope"] --> B["Collect schedules, pages, incidents, effort, feedback"]
    B --> C["Clean data: IDs, time zones, retries, roles, missing data"]
    C --> D["Measure coverage, load, interruptions, response quality"]
    D --> E["Assess distribution, peaks, SME load, rest execution"]
    E --> F{"Schedule sustainable under critical scenarios?"}
    F -- "No" --> G["Prioritize fixing alerts, skills, staffing, rotations"]
    F -- "Yes" --> H["Maintain guardrails and drills"]
    G --> I["Pilot schedule / rule / runbook changes under control"]
    I --> J["Re-measure both load and missed criticals"]
    H --> J
    J --> K["Log decisions, owners, deadlines, retests"]
~~~

### 14.2. Review Process Checklist

**Step 1 – Lock scope.** Services, environments, support hours, primary/backup pool, incident classes, and timeframe.

**Step 2 – Collect and validate data.** Consistent time zones/offsets, canonical IDs, roles, missing sources; exclude marked drills from real-incident totals.

**Step 3 – Measure all four dimensions.** Coverage; load and interruptions; fairness/recovery; response quality and missed criticals.

**Step 4 – Sample deeply.** Inspect a high-page shift, a long Sev1 shift, and a quiet shift to spot measurement flaws or hidden SME strain.

**Step 5 – Consult the team safely.** Never criticize individuals; ask about tooling, runbooks, staffing, rest access, and alert noise.

**Step 6 – Stress-test changes.** Simulate absence, prolonged incident, page storm, two Sev1s, paging/SSO outage.

**Step 7 – Act via owners.** Adjust schedules, rules, staffing, training, escalation, or support commitments within authority.

**Step 8 – Monitor post-change.** Never close reviews merely because pages fell; confirm SLIs/Sev1 detection, response speed, backup health, and rest adherence.

### 14.3. Who Should Participate?

- **Service owner:** defines real impact and support hours.
- **Schedule owner / on-call lead:** brings schedules, swaps, leave, backups, fairness rules.
- **Responders:** share actionability feedback, load friction, handover and rest realities.
- **SRE / Observability:** telemetry, alert quality, routing, and testing.
- **Incident Commander / program owner:** analyzes multi-shift, multi-team outages, relief, and comms cadence.
- **Engineering / operations management:** evaluates capacity, support commitments, training, and rest policies.
- **HR / Compliance where appropriate:** ensures hour tracking and rest align with applicable rules.

## 15. Sustainability Review Report Template

### 15.1. Markdown Template

~~~markdown
# On-call sustainability review — <service/team>

## Scope and data
- Service / support tier / review window:
- Schedule source and policy version:
- Primary, backup, final tier evaluated:
- Missing or estimated data:
- Outliers, major releases, drills separated:

## Coverage
- Minutes without valid primary/backup:
- Overlaps, emergency swaps, permission gaps:
- No-ACK rate and critical unowned cases:
- Backup/fallback drill outcomes:

## Real workload
- Pages/shift (median, distribution, peak shifts):
- Actionable / duplicate / diagnostic / unknown:
- Active response effort, Sev1/Sev2 incidents:
- Off-hours interruption counts per definition:
- Backup/SME/IC load and follow-up work:
- Load concentration by shift/window (no individual ranking):

## Fairness and recovery
- Nights/weekends/holidays, shift clashes:
- Relief availability and policy rest execution:
- Load concentrated on scarce skills/roles:
- Aggregated confidential responder feedback:

## Capacity scenarios
- One responder absent:
- Sev1 crossing shifts:
- Two concurrent Sev1s:
- Paging/SSO outage:
- Page storm and peak seasonal load:

## Decisions
| Issue | Solution | Owner | Deadline | Guardrail | Retest method |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... | ... |

## Post-change follow-up
- Effective date and verification owner:
- Re-measured load / response quality:
- Sev1 / missed criticals / coverage did not degrade:
- Open items needing resource escalation:
~~~

Not every team needs minute-by-minute tracking per person. What is mandatory is **consistent definitions, transparent caveats, and evidence-backed decisions**. Reports drive system fixes—never personal surveillance or performance ranking.

### 15.2. Pseudo-Config for Review Cycles

~~~yaml
# PSEUDO-DATA: represents review policy, not runnable config.
review_id: ONCALL-SUSTAINABILITY-EXAMPLE
service: payment-api-production
time_zone: Asia/Ho_Chi_Minh

scope:
  support_window: "24x7"
  include_roles: [primary, backup, incident_commander, specialist]
  separate_exercises_from_real_incidents: true
  compare_equivalent_observation_windows: true

inputs:
  - effective_schedule_and_overrides
  - paging_events_and_ack
  - incident_timeline_and_owners
  - production_changes_and_followup_tasks
  - alert_actionability_review
  - voluntary_minimal_responders_feedback

metrics:
  - qualified_primary_backup_coverage
  - pages_per_shift_distribution
  - actionable_and_nonactionable_page_share
  - response_and_followup_effort
  - nighttime_interruptions
  - concurrent_critical_work
  - relief_and_rest_policy_execution
  - missed_critical_and_unowned_duration

scenarios:
  - one_responder_unavailable
  - prolonged_sev1_over_shift_boundary
  - concurrent_critical_incidents
  - paging_provider_or_identity_outage

safety:
  do_not_collect_personal_health_details: true
  do_not_trade_away_critical_detection_for_fewer_pages: true
  honor_applicable_labor_and_rest_policy: true
  require_owner_and_retest_for_changes: true
~~~

## 16. Case Study: Fully Staffed Calendar Yet Chronically Overloaded

**Hypothetical context:** Core Payment runs a 24×7 schedule for production Payment API. During a peak cycle, calendar dashboards show full primary/backup cells. Yet incident counts and SME strain climb, especially from 22:00–06:00.

### 16.1. Initial Observations

| Signal in hypothetical review | Finding | Risk |
| --- | --- | --- |
| **Calendar coverage** | Zero empty primary cells | Creates false sense of readiness |
| **Qualified backup** | Two shifts had backups lacking emergency config rights | Headcount on paper ≠ real capability |
| **Page volume** | 2× higher on rollout nights | Could be noisy rules, releases, or real impact |
| **Actionability review** | Many pages from pod restarts with zero SLI impact | Sleep loss without useful action |
| **Cross-shift Sev1** | One outage spanned >1 shift without early relief plan | Tech lead/IC overloaded |
| **Database SME** | Same specialist paged on nearly every Sev1 | Single point of knowledge risk |
| **Handover** | Workarounds and reconciliation jobs lacked clear next-shift owners | Risk of premature closure or dropped data |
| **Next-day duties** | Night-incident responders still ran daytime changes | Missing load-shedding/recovery rest |

### 16.2. Blameless Analysis

This data never supports concluding "responders are unsuited." At least five distinct systemic issues exist:

1. **Alert rules:** rollouts emit non-urgent pages needing better signal design.
2. **Permissions/skills:** backups are scheduled by name yet lack execution access.
3. **Staffing/relief:** no workflow relieves cross-shift outages.
4. **Knowledge concentration:** one SME gets hammered because runbooks and training lag.
5. **Handover:** data/post-incident accountability fades, prolonging risk.

Each issue needs an owner, fix, and retest proof. Simply hiring two engineers won't fix rules or handovers; simply deleting pages won't fix permissions or rest.

### 16.3. Improvement Plan

| Action | Owner | Passing evidence |
| --- | --- | --- |
| Review pod restart and rollout pages | Service/alert owner + SRE | Backtest preserves real Sev1s, drops non-actionable pages |
| Pre-shift access audit for primary/backup | Schedule owner + Identity | Every shift has authorized responders or explicit paired plan |
| Document cross-shift Sev1 relief workflow | Incident program / IC owner | Drill transfers tech lead/IC with read-back |
| Train backup and second SME | Engineering / Data Platform | Drills cover DB & access without single-person bottleneck |
| Fix open-work tracker | Tech lead + scribe | Data reconciliation, backlog, vendor tasks carry owners/deadlines |
| Adjust rotation and recovery rest | Schedule owner + authorized manager | Coverage intact; tired responders get confirmed relief |
| Re-measure post-change | SRE / Ops review | Pages drop or balance improves, missed criticals stay zero |

### 16.4. Hard Decision: Should Support Hours Shrink?

If capacity cannot safely sustain 24×7 commitments, never change support hours unilaterally. Service owners and authorized leadership weigh **customer impact, contracts, risks, and staffing investments**. While pending, **explicitly surface coverage risks and keep emergency routes clear** rather than masking holes with unavailable names.

### 16.5. Lesson

Sustainability is not purely an HR headcount puzzle. It is the **integration of reliability engineering, alert design, technical training, Incident Command, handovers, rest protection, and clear accountability**.

## 17. Drill and Change-Verification Matrix

### 17.1. Scenarios to Test

| ID | Scenario | Pass criteria |
| --- | --- | --- |
| **SU01** | Primary/backup scheduled yet backup lacks rights | Review flags missing qualified coverage before shift |
| **SU02** | Two responders double-booked on critical services | Load-split and new-alert owner plan exist |
| **SU03** | Someone falls ill or loses device after hours | Replacement confirms; new schedule/channel verified |
| **SU04** | Sev1 spans two shifts, tech lead needs rest | Relief uses read-back, IC announces and tracks |
| **SU05** | IC changes mid-incident | Single incoming IC takes command, timeline unbroken |
| **SU06** | Page storm from one dependency | Clean grouping/dedup, new criticals still surface |
| **SU07** | Rule downgraded page → ticket | Backtest misses zero major outages |
| **SU08** | New alert fires while primary works a Sev1 | Backup/surge responder ACKs new stream |
| **SU09** | One SME paged consecutive nights | Trained secondary path and training plan exist |
| **SU10** | Low pages yet one all-night outage | Effort/interruption report captures burden beyond raw counts |
| **SU11** | Calendar full yet push channel broken | End-to-end page/ACK check catches fault |
| **SU12** | Primary paging and SSO fail together | Fallback call tree reaches real person |
| **SU13** | SLIs recover yet backlog remains | Data/follow-up tasks carry owners and deadlines |
| **SU14** | Responder feedback diverges from paging logs | Data and caveats reviewed without forcing private disclosures |
| **SU15** | Two teams run different shift lengths | Normalized by length and role, not raw pages/shift |
| **SU16** | Pages cut 50% via broad silences | Test FAILS if critical/Sev1 impact gets missed |
| **SU17** | Rotation change adds handovers | Runbooks/ACK preserve context and ownership |
| **SU18** | Responder post-night-incident slated for risky deploy | Relief, peer review, and rest applied per policy |
| **SU19** | Small 4-shift sample with wild P95 | Reports n and distribution; avoids over-extrapolating |
| **SU20** | Report omits backup/SME effort | Review exposes hidden load and adds tracking |
| **SU21** | Member leaves team while still scheduled | Coverage check and offboarding update before next shift |
| **SU22** | Shift has no-ACK never picked up | Critical unowned duration stays in reports |
| **SU23** | Incident crosses holiday and two time zones | Offsets/shifts resolve accurately, receiver confirms |
| **SU24** | Summary report leaks personal medical info | Blocked; uses minimal access-controlled operational fields |
| **SU25** | Post-tuning pages drop yet TTE/recovery worsen | Investigated and rolled back/tuned if response degraded |

### 17.2. Execution Principles

- Run tabletops or simulations first, then controlled end-to-end tests.
- Never page unbriefed or non-consenting people in drills.
- Never cause production faults to test schedules without approval.
- Keep abort triggers if a real incident erupts; prioritize live response.
- Log test ID, date/time, role, policy, ACK state, owners, and outcome.
- Every FAIL/BLOCKED outcome gets a rationale, fix owner, and retest plan.
- Evaluate both **human recovery resilience** and **incident detection quality**.

## 18. Practice Exercise: Reading Load and Making Grounded Decisions

### 18.1. Exercise Data

Use the **8 night-shift** table from Section 8 with An, Binh, Chi, and Dung. Calendar coverage is complete. Additional assumptions:

- One of Dung's shifts held **one prolonged Sev1**, explaining most of the 240 active minutes.
- Several of An's 15 pages were **retries from one non-urgent alert**.
- Chi suffered 4 logged interruptions across 10 pages, with zero data on sleep duration.
- Backups were paged on some shifts without complete effort logging.
- Service runs 24×7; a new Sev1 can still fire while an existing outage stays open.

### 18.2. Questions

1. Compute team pages/shift, actionable share, and effort/shift from the data.
2. Why is it wrong to conclude Dung had the lightest load just because Dung received fewest pages?
3. Why cannot **total pages** measure how many times a responder was actually woken up?
4. How might backup/SME load be missing? What extra data is needed?
5. Even with equal shift counts, where can unfairness still hide?
6. Propose one alert change to cut non-urgent retries and **two tests protecting Sev1 detection**.
7. Propose a relief mechanism for a Sev1 crossing shift change, naming who receives new alerts.
8. If the team wants to shrink rotation headcount, what data must they examine first?
9. How do you evaluate a post-change cycle to prove sustainability improved rather than just fewer pages?
10. List at least three cases where you must state data limitations rather than reporting firm conclusions.

### 18.3. Suggested Solutions

**1.** 34/8 = **4.25 pages/shift**; 18/34 ≈ **52.9% actionable**; 680/8 = **85 effort minutes/shift** per example definition. Note this is a small 8-shift sample.

**2.** Dung logged **240 active minutes**, highest of anyone in the sample. One marathon Sev1 creates massive load despite low page counts, and follow-up tasks may remain uncounted.

**3.** Several pages can cluster while already awake, or one page can trigger hours of lost rest. "Page count" ≠ "wake-up count"; report **logged notifications/interruptions** without guessing sleep duration.

**4.** Log backup/SME mobilizations, tasks, timestamps, verified/estimated effort, and concurrent incidents—do not inspect only primary pages.

**5.** Uneven traffic across shifts, holidays/peaks, incident severity, permission gaps, and uneven SME access. Review longer windows and post-heavy-shift rest.

**6.** Deduplicate on stable fingerprints or rate-limit safely; **test new Sev1s** are never blocked and **test severity jumps / newly impacted regions** still page. Verify no-ACK escalation remains intact.

**7.** IC selects incoming technical lead/responder early, hands over with snapshot, read-back, rights, rollback, and update times; incoming primary/backup stay separate on the schedule for new alerts, with extra backup if overloaded.

**8.** Check 24×7 coverage, permissions/skills, concurrent Sev1s, leave/holidays, real workload, backup depth, relief, follow-ups, and absence scenarios. Never divide role-hours alone and assume fewer people suffice.

**9.** Track pages/shift, interruptions, active effort, qualified coverage, relief/rest adherence, TTA/TTE, unowned criticals, and missed Sev1s. Include end-to-end tests across comparable periods.

**10.** Missing backup effort, unknown true wake-ups, tiny sample size, silenced alerts, missing timelines/unACKed durations, single-release spikes, or inconsistent time logging.

### 18.4. Evaluation Criteria

Passing work:

- Calculates **metrics accurately with explicit units and denominators**.
- Separates scheduled standby hours from active handling load.
- Never equates high pages with high incident counts or exact lost sleep.
- Accounts for fairness and backup/SME burden.
- Proposes fixes that **reduce load while safeguarding critical detection**.
- Maintains relief plans and fresh-alert intake during prolonged Sev1s.
- States data caveats and respects privacy principles.

## 19. Pre-Sign-Off Schedule Sustainability Checklist

### Data and Scope

- [ ] Defined service, support hours, severities, primary/backup, and review period.
- [ ] Data carries timestamps/time zones and separates live incidents from drills.
- [ ] Cross-checked pages, ACKs, incidents, roles, effort, handovers, and follow-ups.
- [ ] Separated scheduled hours, active effort, interruptions, and standby constraints.
- [ ] Flagged missing sources, estimates, and sample size limits.
- [ ] Avoided collecting or exposing unnecessary personal health details.

### Coverage and Capability

- [ ] Every shift in committed hours has valid primary and backup per policy.
- [ ] Responders hold right skills, permissions, runbooks, pagers, and fallback channels.
- [ ] Functional no-ACK/fallback paths reach real humans for critical alerts.
- [ ] Tested sudden absence, two concurrent Sev1s, and cross-shift incidents.
- [ ] Backups/SMEs are not treated as infinite resources or omitted from load metrics.
- [ ] Zero single individual acts as a sole dependency for critical actions.

### Load, Fairness, and Recovery Rest

- [ ] Track pages/shift, real actionability, incident severity, and peak bursts.
- [ ] Track off-hours interruptions separately from active minutes.
- [ ] Evaluate fairness across shifts, holidays, complexity, and roles.
- [ ] Mechanism lets responders flag inability to continue and receive confirmed relief.
- [ ] Recovery rest, shift caps, and post-incident load adjustment honor applicable policies.
- [ ] Never use KPIs to blame individuals or rank performance out of context.

### Verifiable Improvements

- [ ] Non-actionable pages reviewed with alert and service owners.
- [ ] Every suppression/dedup rule has guardrails protecting Sev1/data/security signals.
- [ ] Schedule/alert changes carry approvers, owners, timestamps, rollbacks, and retests.
- [ ] Monitor TTA, triage, mitigation, coverage, and missed criticals post-change.
- [ ] Postmortems and drills fix systemic causes rather than blaming responders.
- [ ] Where capacity cannot meet commitments, risks are published and escalated to authorized leaders.

## Summary

Evaluating on-call sustainability must start from **real workload**: page volume, actionability, active handling effort, after-hours interruptions, prolonged outages, backup/SME load, open follow-ups, and recovery rest. **Headcount, shift counts, or tidy ACK percentages alone cannot prove a team can sustain safe response across cycles.**

A sound process defines **qualified coverage**, measures load in clear units, checks distributions and peaks, models absences and marathon Sev1s, and improves alerts, runbooks, skills, schedules, and rest policies with **owners, guardrails, and retest proof**. Combined with Incident Command, escalation, handovers, communications, recovery checks, and blameless postmortems, teams maintain service reliability without burning out their people.
