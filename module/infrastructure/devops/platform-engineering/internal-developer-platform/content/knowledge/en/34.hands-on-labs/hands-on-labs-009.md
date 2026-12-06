# Measuring Time to Completion, Support Demand, and Pilot User Feedback

> **Chapter:** Hands-on Labs  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Module goal:** Design an Internal Developer Platform as an internal product that enables developers to self-serve service creation, resource provisioning, and deployment through standardized paths. This lab measures the experience of a golden path from the moment a developer starts until achieving a verifiable outcome, while measuring support demand and feedback to identify areas for improvement.

## 1. Context and hands-on problem

You are leading an Internal Developer Platform pilot. The platform already has a service catalog, a repository-creation template, a self-service API, a provisioning workflow, and a staging deployment pipeline. A group of developers is invited to try the journey "Create an HTTP service and deploy to staging for the first time".

After the pilot, the platform team reports high portal traffic and many repositories created. Developers, however, report having to ask the platform team about permissions, not understanding provisioning status, and spending too much time hunting for documentation. You need to answer with data:

- How many people started and how many completed the journey?
- How long does it take from start to having a staging-ready service?
- Where do they typically get stuck and what are they waiting on?
- How many journeys required support, via which channels, and for what reasons?
- How do users rate the experience and why did they give that score?
- Which step should be improved first, and how will we know whether the change worked?

The lab uses a simulated dataset to practice designing measurements and analysis. When applying this to a real pilot, replace simulated data with events, tickets, and feedback collected under internal policies.

## 2. Expected outcomes

After the lab, you will be able to:

1. Define a developer journey with verifiable start and end points.
2. Design minimal event instrumentation to measure funnels and durations.
3. Calculate completion rate, time-to-completion, support demand, and feedback.
4. Analyze bottlenecks by step, archetype, experience level, and template version.
5. Combine quantitative data with interviews to explain root causes.
6. Propose an improvement with a hypothesis, metrics, guardrails, and an evaluation plan.
7. Write a concise pilot report with insights and prioritized actions.

## 3. Journey scope of the lab

Choose a journey concrete enough to observe end-to-end:

**"Create an HTTP service along the golden path and successfully deploy to staging for the first time."**

The journey includes:

1. Finding and selecting the HTTP service template.
2. Declaring service name, owner team, and environment.
3. Running preflight checks for permissions, quota, and policy.
4. Creating the repository and catalog record.
5. Provisioning required runtime, identity, and dependency profiles.
6. Building and deploying to staging.
7. Verifying health/readiness and hitting the endpoint.
8. Viewing the dashboard/runbook and confirming basic operational handoff.

Do not treat opening the portal, creating a repository, or receiving HTTP 202 as completion. Completion occurs only when the staging deployment and its postconditions are verified.

## 4. Define start, completion, and abandonment

Time measurement is meaningful only when everyone uses the same definitions.

| Milestone | Event | Rule |
|---|---|---|
| Start | `journey_started` | User actively initiates the journey with valid intent |
| Preflight | `preflight_completed` | Has pass/fail result and timestamp |
| Provision | `provisioning_completed` | Required resources meet creation/configuration conditions |
| First deploy | `deployment_verified` | Artifact deployed to staging and smoke test passes |
| Completion | `journey_completed` | All postconditions of the journey are met |
| Abandonment | `journey_abandoned` | User actively stops or the journey expires per defined rules |

### Key rules

- One person may start multiple journeys; each run gets its own `journey_id`.
- Retries of the same intent preserve the same journey/operation identity.
- Journeys still unfinished at the data cutoff are `in_progress` or `expired`; do not automatically label them `abandoned` without a rule.
- Pauses are defined separately; do not count user wait time in active time when measuring touch time.
- Do not drop failed journeys from the denominator; if excluding any, state the reason and report excluded counts.

## 5. Select a minimal metric set

Measure three layers of outcomes: task completion, effort required, and developer perception.

| Category | Metric | Question |
|---|---|---|
| Outcome | Journey completion rate | How many journeys achieved the outcome? |
| Speed | Time-to-completion | How long from start to verified Ready? |
| Effort | Support incidence/contact count | Who had to be asked and how many times? |
| Friction | Abandonment by step | Where did users stop? |
| Quality | First-pass success/rework | Did they have to fix or retry? |
| Experience | CSAT/free-text feedback | How did users feel about the experience? |

Do not use page views, click counts, or repositories created as primary success metrics. Those help explain a funnel, but do not prove a developer finished their task.

## 6. Design the pilot and cohort

A small pilot validates instrumentation and uncovers friction before broad rollout.

### Sample cohort

- 10 developers invited to try during one week.
- Includes both existing IDP users and newcomers.
- Same journey and same template version in the illustrative dataset.
- Each person may have one primary journey in the exercise.
- Support is permitted via portal support, chat, or tickets; every contact must be logged.

### Record test conditions explicitly

Record template version, portal/API version, environment, service archetype, test dates, experience groups, and quota/permission conditions. If the platform changes mid-pilot, mark versions or separate cohorts.

### Do not extrapolate from a small sample

10 people suffice to practice calculations and spot obvious problems, but do not represent the whole organization. Before making rollout decisions, run a larger pilot or repeat across cohorts and report uncertainty.

## 7. Event instrumentation: collect at the right measurement points

Events should be emitted by systems capable of verifying the occurrence, not purely from frontend clicks.

### Minimum events

| Event | Appropriate producer | Required attributes |
|---|---|---|
| `journey_started` | Portal/API | `journey_id`, actor pseudonym, `journey_type` |
| `step_started` | Orchestrator | `journey_id`, `step_id`, timestamp |
| `step_completed` | Orchestrator/provider observer | `step_id`, result, duration |
| `step_failed` | Orchestrator | `step_id`, `error_category`, `retryable` |
| `support_requested` | Support integration | `support_id`, channel, category |
| `support_resolved` | Support system | `support_id`, resolution, duration |
| `deployment_verified` | Deployment/health observer | environment, artifact, verification |
| `journey_completed` | Journey orchestrator | `completion_evidence`, duration |
| `journey_abandoned` | Journey service/rule engine | `last_step`, reason if known |
| `feedback_submitted` | Survey/portal | rating, comment reference, `submitted_at` |

### Event contract

Every event should carry `event_id`, `event_type`, `occurred_at`, `ingested_at`, `journey_id`, `service_id` (once created), pseudonymized `actor_key`, `team_segment`, `template_version`, `environment`, `step_id`, `result`, and `correlation_id`.

Events require idempotent ingestion. `occurred_at` reflects when the event happened; `ingested_at` measures telemetry lag. Never use ingestion time instead of journey execution time.

## 8. Measure time: elapsed time and active time

A journey may take 2 calendar days yet require only 45 minutes of hands-on effort. The two numbers answer different questions.

- **Elapsed time:** from `journey_started` to `journey_completed`; includes queues, approvals, and waiting on providers.
- **Active time:** total time users or systems are actively executing steps, per instrumentation definitions.
- **Wait time:** time spent waiting on approvals, queues, providers, quotas, or other people.
- **Rework time:** time spent repeating steps due to errors or missing information.
- **Support wait:** time from requesting support until response/resolution.

Report elapsed time as the primary time-to-value metric. Use active/wait/rework times to explain why a journey is slow. Never subtract wait time from the primary metric when measuring real experience from the developer's perspective.

## 9. Measure support demand

One ticket does not always equal one support interaction. One ticket may contain multiple exchanges; a chat question may never create a ticket.

### Define support contact

A contact is a distinct request for help associated with a journey, tagged with a `support_id` or deduplicated record. Record:
- Associated journey/service.
- Channel: portal, chat, ticket, office hours.
- Category: permission, template, provisioning, pipeline, policy, docs, runtime.
- Severity/blocking status.
- Opened, first-response, and resolved timestamps.
- Handling team and resolution code.

### Two distinct metrics

- Support incidence: proportion of journeys with at least one support contact.
- Support contacts per journey: total contacts divided by journeys in the cohort.

Also report contacts by category and blocking status. Never rely solely on raw ticket counts if ticketing practices vary across teams.

## 10. Collect pilot user feedback

Combine short quantitative ratings with open-ended questions to understand why users struggle.

### Immediate post-journey survey

Use a 1–5 scale:
- I knew what step to take next.
- Platform statuses and messages were easy to understand.
- I could complete the task without asking others for help.
- I trust that the service is ready for staging.
- Overall, this experience was useful.

Open-ended questions:
- Which step took the most time or was most confusing?
- Who did you have to ask for help and why?
- Did anything make you distrust the displayed status?
- If you could fix just one thing, what would you fix?

### Survey for abandoned users

Do not survey only completers. For abandoned journeys, ask where they stopped, the main reason, whether they fell back to a workaround, and whether they would resume once the issue is fixed.

### Avoid leading questions

Avoid asking "Did you find the new portal fast and convenient?". Ask neutrally about specific behaviors and events so you do not pressure users into praising the product.

## 11. Practice dataset

The table below is simulated data from 10 pilot runs. `elapsed_min` for incomplete journeys is the observed duration until the user stopped or pilot cutoff, not time-to-completion.

| ID | Outcome | Elapsed (min) | Support contacts | Rating (1–5) | Last step/blocker | Support group |
|---|---|---:|---:|---:|---|---|
| D01 | Completed | 42 | 0 | 5 | Ready | — |
| D02 | Completed | 55 | 1 | 4 | Deploy | Pipeline |
| D03 | Completed | 38 | 0 | 5 | Ready | — |
| D04 | Completed | 95 | 2 | 3 | Provision | Permission |
| D05 | Abandoned | 120 | 3 | 2 | Provision | Quota |
| D06 | Completed | 64 | 1 | 4 | Deploy | Runtime |
| D07 | Completed | 48 | 0 | 4 | Ready | — |
| D08 | Abandoned | 90 | 2 | 2 | Approval | Approval |
| D09 | Completed | 72 | 1 | 3 | Verify | Docs |
| D10 | Completed | 50 | 0 | 5 | Ready | — |

### Exercise assumptions

- 10 journeys started and each ID represents one journey.
- 8 journeys completed; 2 journeys abandoned per pilot rules.
- Support contacts are deduplicated per distinct help request.
- Rating is the overall post-session CSAT score; abandoned users were also invited to respond.
- Data has no missing values so learners can focus on calculations. In real pilots, handle missing/unknown values explicitly.

## 12. Calculate completion rate and time-to-completion

### Completion rate

\[
\text{Completion rate} =
\frac{\text{Completed journeys}}{\text{Started journeys}}\times 100\%
\]

With the dataset:

\[
\frac{8}{10}\times 100\%=80\%
\]

Two out of ten journeys failed to reach the outcome. Keep both in the denominator because they started the journey and abandonment is part of the experience.

### Time-to-completion

Use completed journeys only:

- Durations: 42, 55, 38, 95, 64, 48, 72, 50 minutes.
- Sorted: 38, 42, 48, 50, 55, 64, 72, 95.
- Median: \((50+55)/2=52.5\) minutes.
- Mean: \(464/8=58\) minutes.
- Min/max: 38/95 minutes.

Report the median as the primary figure because it is less skewed by the 95-minute journey. The mean remains useful to see total effort and compare when distributions are stable. Always report the count of completed journeys alongside; never silently drop abandoned journeys and call the median the entire cohort's experience.

### Censoring

The two abandoned journeys had 120 and 90 observed minutes without a completion time. Do not include them in the median completion time. Report abandonment and last observed times separately; for advanced statistical analysis, survival analysis can handle censored data.

## 13. Calculate support demand

Total support contacts:

\[
0+1+0+2+3+1+0+2+1+0=10
\]

6/10 journeys generated at least one contact.

- **Support incidence:** \(6/10=60\%\).
- **Contacts per started journey:** \(10/10=1.0\).
- **Contacts on completed journeys:** \(5/8=0.625\), since D02, D04, D06, and D09 are the four completed journeys with a total of five contacts.
- **Contacts on abandoned journeys:** \(5/2=2.5\), since D05 and D08 have a total of five contacts.

### How to interpret

The two abandoned journeys averaged 2.5 contacts, higher than the completed group. This is a signal worth investigating: users may have had to ask multiple times yet still failed to overcome a blocker. A small dataset does not prove support caused abandonment; harder journeys may drive both support and abandonment up simultaneously.

### Categorizing support

In the example, groups include pipeline, permission, quota, runtime, approval, and docs. When collecting real data, standardize categories and allow `other/unknown`; never force support agents to pick a wrong category just to fill a required field.

## 14. Analyze feedback

Total rating is 37 points across 10 responses:

\[
\text{Mean CSAT} = 37/10 = 3.7 \text{ out of 5}
\]

Completed group averaged \(33/8=4.125\). Abandoned group averaged \(4/2=2.0\).

### Do not stop at averages

Read comments by theme:
- Clarity: did users know the next step?
- Trust: were displayed statuses trustworthy?
- Effort: did they have to re-enter data or switch across many tools?
- Support: did they receive help in time?
- Outcome: was the service genuinely deployed and usable?

### Feedback does not represent all users

Report number invited, number of responses, and response rate. People with very good or very bad experiences respond more often. Never interpret average scores as the opinion of all developers when response rates are low.

## 15. Analyze funnels and abandonment by step

Illustrative funnel for the journey:

| Step | Journeys reaching step | Conversion from prior step |
|---|---:|---:|
| Started | 10 | — |
| Preflight passed | 9 | 90% |
| Repository scaffolded | 9 | 100% |
| Provisioning ready | 7 | 77.8% |
| First deploy verified | 8 | 114.3%* |
| Operational handoff | 8 | 100% |

\* The funnel example intentionally illustrates a definition bug: `First deploy verified` exceeds `Provisioning ready` because one journey had a missing or late-arriving provisioning event. Never accept a non-monotonic funnel without investigating event loss, event ordering, or cohort logic.

### How to do it right

- Use the same cohort and same journey identity throughout.
- Distinguish required steps from optional steps.
- Count distinct `journey_id`s reaching each step, not event rows.
- Define the event time window and late-arriving events.
- Check step order by timestamp/source version.
- If steps can run in parallel, use a dependency graph instead of a linear assumption.

With the 10-person dataset, `last_step` shows D05 stopped at Provision and D08 stopped at Approval. Those are the two points where logs and interviews should be examined before drawing conclusions.

## 16. Segment results to find struggling groups

Cohort-wide rates can hide differences by experience level, archetype, team, environment, or template version.

### Segments to collect

- New IDP developers vs frequent users.
- Service archetype: HTTP API, worker, batch job, data pipeline.
- Template/profile version.
- Team/domain and environment.
- First-time journey vs repeat journey.
- With/without pre-existing permissions, quota, and required approvals.

### Example segmentation questions

- Do newcomers have a longer time-to-first-value than experienced users?
- Which template version has higher first-pass success?
- Do journeys requiring production approval have longer support waits?
- Does one team have high permission/quota abandonment because onboarding missed a step?
- Do journeys with database dependencies require more rework than stateless services?

Do not over-segment when sample sizes are small. If a segment has only one or two people, describe specific cases rather than comparing percentages as firm conclusions.

## 17. Sample SQL to compute metrics

The example below uses PostgreSQL syntax. Data is placed in a CTE so it can run in a SQL editor; in real use, replace the CTE with normalized tables.

~~~sql
WITH trials (
  participant_id, outcome, elapsed_min,
  support_contacts, rating, last_step
) AS (
  VALUES
    ('D01', 'completed', 42, 0, 5, 'ready'),
    ('D02', 'completed', 55, 1, 4, 'deploy'),
    ('D03', 'completed', 38, 0, 5, 'ready'),
    ('D04', 'completed', 95, 2, 3, 'provision'),
    ('D05', 'abandoned', 120, 3, 2, 'provision'),
    ('D06', 'completed', 64, 1, 4, 'deploy'),
    ('D07', 'completed', 48, 0, 4, 'ready'),
    ('D08', 'abandoned', 90, 2, 2, 'approval'),
    ('D09', 'completed', 72, 1, 3, 'verify'),
    ('D10', 'completed', 50, 0, 5, 'ready')
)
SELECT
  COUNT(*) AS started,
  COUNT(*) FILTER (WHERE outcome = 'completed') AS completed,
  ROUND(
    100.0 * COUNT(*) FILTER (WHERE outcome = 'completed')
    / NULLIF(COUNT(*), 0), 1
  ) AS completion_rate_pct,
  ROUND(AVG(elapsed_min) FILTER (WHERE outcome = 'completed'), 1)
    AS mean_completion_min,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY elapsed_min)
    FILTER (WHERE outcome = 'completed') AS median_completion_min,
  SUM(support_contacts) AS total_support_contacts,
  COUNT(*) FILTER (WHERE support_contacts > 0) AS journeys_with_support,
  ROUND(AVG(rating::numeric), 2) AS mean_rating
FROM trials;
~~~

### Expected outputs to cross-check

| Output | Result |
|---|---:|
| started | 10 |
| completed | 8 |
| completion_rate_pct | 80.0 |
| mean_completion_min | 58.0 |
| median_completion_min | 52.5 |
| total_support_contacts | 10 |
| journeys_with_support | 6 |
| mean_rating | 3.70 |

If results differ, check outcome filters, NULL handling, duplicate journeys, and elapsed time handling for abandoned users.

## 18. Analyze support by category and journey outcome

With a normalized support table, group contacts by category to see which platform capability needs improvement.

~~~sql
SELECT
  category,
  COUNT(*) AS contacts,
  COUNT(DISTINCT journey_id) AS affected_journeys,
  COUNT(*) FILTER (WHERE blocking) AS blocking_contacts,
  percentile_cont(0.5) WITHIN GROUP (
    ORDER BY resolved_at - opened_at
  ) AS median_resolution_time
FROM support_contacts
WHERE opened_at >= :pilot_start
  AND opened_at < :pilot_end
GROUP BY category
ORDER BY contacts DESC;
~~~

### Always interpret alongside denominators

A category may have many contacts simply because it is used in many journeys. Report:
- Contact count.
- Distinct journeys affected.
- Contacts per journey in the relevant group.
- Blocking contacts.
- Resolution time.
- Journey completion rate after receiving support.

Never compare categories if one team logs chat contacts while another logs only tickets. Standardize definitions and coverage before ranking.

## 19. Short interviews to find root causes

After inspecting numbers, run targeted interviews with 4–6 people: some fast completers, high-support users, and abandoned users. With small samples, pick contrasting cases to generate hypotheses.

### 15–20 minute script

1. "Walk me through your most recent attempt from the start."
2. "What did you expect at this step?"
3. "What appeared on screen / in the system?"
4. "What did you do next or where did you look for help?"
5. "Did you use any workarounds?"
6. "What made you trust or distrust the status?"
7. "If you could fix one thing, what change would make completion easiest?"

### Interviews are not user tests

Do not hint at answers or blame users for not understanding terminology. Observe how they search, read messages, choose templates, and react to errors. Record anonymized quotes and separate direct quotes from researcher interpretations.

## 20. Combine quantitative and qualitative evidence

Metrics show what is happening; interviews, tickets, and event timelines explain why.

| Quantitative observation | Additional evidence needed |
|---|---|
| High time-to-completion | Wait time, step latency, approval/provider dependencies |
| High support incidence | Ticket categories, chat context, repeated questions |
| Abandonment at Provision | Quotas, permissions, provider errors, status clarity |
| Low rating despite completion | Rework, workarounds, trust, handoff effort |
| Low first-pass success | Validation gaps, template defaults, retries |
| Newcomers struggle more | Discoverability, terminology, onboarding, docs |

### Triangulation

Treat a cause as a strong hypothesis only when multiple independent sources agree: events show the step was slow, tickets show the matching category, and interviews describe the same friction. If sources conflict, note uncertainty and gather more data.

## 21. Choose which bottleneck to improve

Do not pick improvements solely because one team asked or one metric is low. Combine impact, frequency, solvability, and risk.

### Prioritization matrix

| Criterion | Question | Suggested score |
|---|---|---|
| Impact | Does the blocker prevent developers from reaching the outcome? | 1–5 |
| Frequency | How many journeys/teams encounter it? | 1–5 |
| Effort | How much time/toil can be saved? | 1–5 |
| Confidence | Do multiple evidence sources support it? | 1–5 |
| Risk | Could the change weaken guardrails? | 1–5, higher score means higher risk |

A preliminary score can be used:

\[
\text{Priority score} =
\frac{Impact \times Frequency \times Effort \times Confidence}{Risk}
\]

This is a discussion tool, not an objective formula. State assumptions clearly and never let scores replace technical/security review.

### Apply to the dataset

D05 stopped at Provision due to quota and had three support contacts; D04 hit permission issues at Provision; D08 stopped at Approval. This signals prioritizing permission/quota preflight checks and clarifying approval status. Before concluding, inspect events/tickets and ask users whether this is one shared bottleneck or three separate causes.

## 22. Write a hypothesis for a specific improvement

A hypothesis must connect the change to measurable behavior and outcomes.

### Hypothesis example

"For developers creating an HTTP service for the first time, if the portal runs a permission/quota preflight check before creating the repository and displays the owner/next action for approvals, then journey completion rate will increase and permission/quota support contacts will decrease, because users discover blockers before provisioning begins."

### Metrics for the hypothesis

- **Primary:** journey completion rate.
- **Secondary:** time-to-first-deploy, support incidence, support contacts per journey, abandonment at Provision/Approval, CSAT.
- **Guardrails:** policy violations, unauthorized actions, false `Ready`, duplicate resources, production approval bypasses, and provider error rate.

### Success criteria

Pre-define a meaningful improvement threshold for the pilot and observation window. For instance, set a directional goal of increasing completion by at least 10 percentage points and reducing support incidence by at least 15% relative, without increasing policy/security incidents. These are illustrative thresholds; teams must set them based on baseline, sample size, and risk appetite.

## 23. Design the next experiment or pilot

A useful experiment needs a cohort, baseline, change, duration, primary metric, and guardrails.

### Suggested design

- Cohort: developers creating a staging HTTP service for the first time.
- Control: current journey.
- Variant: permission/quota preflight, explicit approval owner, and clear status/next action.
- Allocation: randomized if sample size permits and operations allow; otherwise roll out across comparable groups or before/after with documented differences.
- Duration: long enough to cover multiple workdays and steps involving approval/provider waits.
- Primary metric: verified journey completion rate.
- Secondary: median time-to-ready, support incidence, abandonment by step, CSAT.
- Guardrails: policy compliance, unauthorized access, false `Ready`, duplicate resources, production incidents.

### Control confounding variables

Keep template/API versions stable within the cohort where possible. Record changes in provider capacity, quotas, team staffing, holidays, and incidents during the trial. If major shifts occur between cohorts, report them as limitations rather than attributing the entire difference to the UI.

### Never roll out based on a single metric

Completion can rise because users skip checks; time can drop because the system marks `Ready` prematurely. Accept an improvement only when the primary metric improves and guardrails hold.

## 24. Monitor the experiment weekly

Review data during the trial to catch instrumentation bugs and early risks. Avoid shifting the hypothesis repeatedly after seeing results.

### Review cadence

- Daily: check event loss, stuck operations, support blockers, and guardrail incidents.
- Weekly: inspect funnel, time-to-ready, support categories, feedback, and segments.
- End of pilot: freeze dataset, document exclusions, analyze cohorts, and decide proceed/revise/stop.

### When to stop early

Stop or pause the variant if unauthorized access, policy bypasses, severe false `Ready`, duplicate resources, or production impact occur. Any stop must be logged; never scrub results from the report.

## 25. Privacy and data minimization

Measuring experience does not require collecting source code, secrets, tokens, or full support transcripts.

### Data principles

- Use actor pseudonyms instead of user emails/names in analytics.
- Store team segments only if needed for analysis and permitted.
- Never log secrets, sensitive request bodies, or provider credentials.
- Free-text feedback may contain personal information; restrict access, redact, and set retention.
- Link tickets to journeys only via permitted IDs/references.
- Disclose measurement purposes and follow internal policies.
- Restrict access to raw events; dashboards should show aggregated data where appropriate.
- Delete or aggregate data when retention periods expire.

### Avoid individual surveillance

The goal is improving journeys and the platform, not ranking individual developer productivity. Reports should focus on cohorts, steps, and friction. When analyzing a specific case to offer help, limit viewers and retention per policy.

## 26. Pilot results report template

Reports should be concise, include denominators, and separate facts from interpretations.

### Pilot summary

| Field | Sample value |
|---|---|
| Journey | Create HTTP service → first staging deploy |
| Cohort | 10 pilot developers |
| Window | 1 week |
| Started | 10 |
| Completed | 8 |
| Completion rate | 80% |
| Median completion time | 52.5 min (n=8 completed) |
| Mean completion time | 58 min (n=8 completed) |
| Support incidence | 60% (6/10 journeys) |
| Support contacts | 10 (1.0/journey started) |
| Mean CSAT | 3.7/5 (n=10 responses) |
| Abandoned | 2/10 |
| Top observed blockers | Provision quota/permission; approval clarity |

### Report structure

1. **Decision question:** what decision needs to be made?
2. **Scope/cohort:** who participated, which journey, which version, over what timeframe?
3. **Definitions:** start, completion, abandonment, support contact.
4. **Results:** funnel, completion, time, support, and feedback with denominators.
5. **Findings:** quantitative evidence and anonymized quotes/observations.
6. **Limitations:** sample size, missing events, selection bias, version changes.
7. **Recommendation:** which improvement, which owner, which metrics/guardrails?
8. **Next review:** date/next cohort and rollout criteria.

### Separate facts from interpretations

Fact: "2/10 journeys abandoned; one at Provision due to quota, one at Approval."  
Interpretation: "Preflight checks and approval visibility may reduce abandonment."  
Action: "Test quota preflight and displaying reviewer/next action in the next cohort."

Never present interpretations as proven root causes.

## 27. Hands-on exercises for learners

Using the dataset and definitions from previous sections, complete these tasks yourself:

1. Compute completion rate and number of abandoned journeys.
2. Compute median/mean time-to-completion on completed journeys only.
3. Compute support incidence, contacts per started journey, and support rate by outcome.
4. Compute overall, completed, and abandoned mean CSAT.
5. Identify the top two blockers to investigate first.
6. List at least three data-quality risks in the illustrative funnel.
7. Write a hypothesis with one primary metric and two guardrails.
8. Propose the next cohort/experiment.
9. Write a 5–7 sentence conclusion separating facts, interpretation, and action.

### Thought questions

- If completion rate rises while support incidence also rises, what would you investigate?
- If median time drops while abandonment rises, what might be happening?
- If only completers answer the survey, how is CSAT biased?
- If ticketing does not log chat help, how is support demand misestimated?
- If a provider suffers an incident during the pilot week, how do you handle cohort comparisons?

## 28. Reference results and interpretation

### Quantitative results

- Completion: 8/10 = 80%.
- Abandonment: 2/10 = 20%.
- Completed time: median 52.5 min, mean 58 min, n=8.
- Support incidence: 6/10 = 60%.
- Total support contacts: 10; average 1.0 contact per started journey.
- Support contacts on completed journeys: 5/8 = 0.625.
- Support contacts on abandoned journeys: 5/2 = 2.5.
- Mean CSAT: 3.7/5; completed 4.125, abandoned 2.0.

### Sound interpretation

The journey achieved an 80% completion rate, yet 60% of journeys needed at least one support contact. The two abandoned journeys clustered at Provision and Approval, alongside high support demand. This suggests checking quota/permission preflight and approval visibility. Completers reported higher average ratings than abandoned users, though the small sample and self-selected feedback cannot establish causality.

### What cannot yet be concluded

- Not yet proven that preflight will raise completion.
- Not yet proven that support causes abandonment.
- Sample too small to generalize to the whole organization.
- Cannot yet compare teams/template versions since the dataset lacks segments.
- Funnel showed >100% conversion at one step; instrumentation must be fixed before making decisions from it.

## 29. Common mistakes when measuring pilots

| Mistake | Consequence | Fix |
|---|---|---|
| Counting page views as completion | Artificially inflated adoption | Define verified outcomes |
| Surveying only completers | Misses severe friction | Survey abandoned users |
| Using mean alone | Outliers hide typical experience | Report median, mean, and distribution |
| Dropping failed journeys from denominator | Completion is inflated | Keep eligible starts, note exclusions |
| Mixing elapsed and active time | Cannot tell hands-on effort vs waiting | Separate touch/wait/rework |
| Counting tickets without chat | Underestimates support demand | Standardize contacts across channels |
| Not deduplicating support | Inflates support demand | Use stable support IDs |
| Comparing cohorts on different versions | Misattributes effects | Record versions and confounders |
| Inferring causation from correlation | Ships wrong improvements | Triangulate logs/tickets/interviews |
| Small sample, broad claims | Overclaiming | Report `n`, uncertainty, and repeat cohorts |
| Not measuring guardrails | Speeds up by sacrificing safety | Track policy/security/reliability counter-metrics |
| No owner for actions | Insights never become fixes | Assign owner, deadline, and review |

## 30. Pilot acceptance and handoff checklist

### Before pilot

- [ ] Journey has a clear job statement, archetype, and outcome.
- [ ] Start/completion/abandonment/pause have explicit definitions.
- [ ] Cohort, template/API version, and time window recorded.
- [ ] Metrics have formulas, denominators, and data sources.
- [ ] Event schema includes journey ID, event ID, timestamp, and step.
- [ ] Events emitted from verifiable sources.
- [ ] Support contacts deduplicated and categorized.
- [ ] Survey uses neutral questions for both completed and abandoned users.
- [ ] Privacy, access, and retention reviewed.

### After pilot

- [ ] Completion and abandonment computed over the right cohort.
- [ ] Time-to-completion counts completed journeys only; censored cases reported separately.
- [ ] Median/mean and sample size published.
- [ ] Support incidence and contacts per journey separated.
- [ ] CSAT includes response count and response rate.
- [ ] Funnel checked for event loss, duplicates, and ordering.
- [ ] Small segments interpreted cautiously.
- [ ] Quantitative data cross-checked with tickets/interviews.
- [ ] Facts, interpretations, and hypotheses separated.
- [ ] At least one improvement has an owner, primary metric, and guardrails.
- [ ] Next pilot plan and rollout/stop criteria established.

### Conclusion

This lab treats measuring an IDP as a product exercise anchored on the job a developer finishes: from intending to create a service to a verified first staging deploy. Three datasets must be read together: **time to completion**, **support demand**, and **pilot user feedback**. Completion rate shows how far outcomes succeed; elapsed/active/wait times reveal effort and delays; and support contacts plus feedback uncover friction that raw events alone cannot explain.

Pilot data does not automatically explain root causes. Combine event timelines, tickets, observations, and interviews; report denominators, sample sizes, limitations, and guardrails. Pick one evidence-backed bottleneck, test one hypothesis-driven change, re-measure on a comparable cohort, and expand only when completion/time-to-value improve while security, policy, and reliability hold firm.
