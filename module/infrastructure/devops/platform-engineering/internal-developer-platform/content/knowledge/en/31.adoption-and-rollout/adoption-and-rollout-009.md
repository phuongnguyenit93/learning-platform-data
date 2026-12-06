# Evaluating Value Hypotheses Before Adding New Capabilities

An Internal Developer Platform (IDP) constantly receives requests for new capabilities: extra templates, new runtime support, automated database provisioning, expanded service catalogs, secrets manager integrations, preview environments, or additional pipeline steps. Each proposal may solve a genuine problem, yet each also consumes engineering, operations, support, and compatibility maintenance effort. If teams prioritize solely by ticket counts or whoever shouts loudest, the platform team risks building rarely used features while major bottlenecks persist.

Before adding any new capability, write and test a value hypothesis. The hypothesis explains who faces the problem, in what context it occurs, which outcome should improve, why the proposed capability will produce that improvement, and what evidence will prove or disprove it. This discipline separates real needs from premature solutions, compares alternatives, and informs sound investment decisions.

In `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, a capability creates value only when it helps developers get work done better while maintaining reliability, security, operability, and reasonable costs. This lesson covers evaluating value hypotheses prior to building, measuring baselines, running small experiments, enforcing decision gates, and tracking post-launch outcomes.

## 1. Why Validate a Value Hypothesis?

Feature requests routinely jump straight to a solution before proving the problem. For example: "We need a button in the portal to create a database." That request fails to clarify where developers get blocked, how many people face the issue, how often it happens, how long the current workflow takes, or whether adding a button solves the root cause.

Building prematurely risks several pitfalls:

- The capability serves a rare edge case yet incurs perpetual operating costs.
- The true bottleneck sits in permissions or policies while the team builds another form.
- Developers already have self-service options but cannot find existing docs or templates.
- Automating one step increases downstream failures or shifts toil onto operators.
- The capability ships yet sees low awareness, low adoption, or zero outcome gains.
- A new integration expands vendor lock-in, attack surface, or support overhead.
- The platform team maintains near-duplicate variants instead of strengthening one shared golden path.

A value hypothesis clarifies the causal chain: problem → behavior change → user outcome → organizational outcome. Whenever that chain lacks evidence, the right decision may be more research, a small experiment, improving an existing capability, or declining the build.

## 2. Separating Requests, Solutions, and Value Hypotheses

These three elements are often blurred together yet must stay distinct.

| Element | Question | Example |
| --- | --- | --- |
| User request | What is the user asking for? | Add a database creation button in the portal |
| Problem statement | What task is hard and why? | Developers file tickets, wait across teams, and re-enter configs for staging databases |
| Proposed solution | What can we change? | Policy- and quota-aware self-service database provisioning |
| Value hypothesis | If changed, what outcome improves and why? | For service teams regularly needing staging databases, self-service cuts wait times and manual handoffs because it automates entitlement checks, policy enforcement, and standard templates |
| Evidence/experiment | How do we test the hypothesis? | Baseline current requests, trial with two teams, and compare effort, lead time, success rate, and cost |

A single request often hides unspoken assumptions. "We need a database button" assumes the portal is where users want to start, databases are the top bottleneck, and resource creation takes the bulk of elapsed time. Test each assumption individually.

### 2.1. Never Confuse Solutions with Outcomes

"Adding a template," "shipping an API," or "building an integration" are platform outputs. Outcomes are meaningful improvements for users or the business—such as shorter lead times from idea to running environment, fewer support pings, higher first-build success rates, or lower cost per provision.

### 2.2. One Problem Can Have Several Solutions

If developers cannot find the database guide, better catalog search and docs may fix it. If APIs exist yet entitlements block users, fix the access model. Only when multiple groups repeat identical manual work does new automation make sense. Pick solutions only after diagnosing root causes.

### 2.3. One Capability Can Drive Multiple Outcomes

A new service template may speed repo creation, improve pipeline compliance, and raise security defaults. Still, designate one primary outcome so you avoid a long wish-list of vague benefits without clear measurement.

## 3. Writing a Testable Problem Statement

A problem statement identifies the user, job, context, bottleneck, and observed impact. A helpful template:

> [User group] needs to [complete job] in [context], yet faces [bottleneck], leading to [observable impact].

Example:

> Development teams need to spin up staging databases for integration testing cycles, yet the current process requires filing tickets to platform and network teams, resulting in a 1.5-day median wait and repeated configuration re-entry.

Problem statements must not presuppose a solution. State observable impacts and remaining unknowns clearly.

### 3.1. Identify Specific Users and Jobs-to-Be-Done

Never write simply "developers." Distinguish:

- New hires bootstrapping their first service.
- API owners creating integration environments.
- SREs/on-call engineers inspecting or recovering workloads.
- Tech leads standardizing runtimes and policies across services.
- Platform operators handling repetitive tickets or triaging errors.
- Security/FinOps teams governing access, risk, and spend.

Each group holds different goals, knowledge, and permissions. A capability aiding one group may burden another; examine both sides.

### 3.2. Quantify Frequency and Scope

An issue might be severe yet rare, or minor yet hit hundreds of times monthly. Record affected teams, users, journeys, frequencies, and environments.

### 3.3. Specify Current Consequences

Consequences may include wait times, manual effort, rework, misconfigurations, security risk, cloud waste, failed deployments, or delayed releases. Favor evidenced impacts over anecdotes.

## 4. Gathering Evidence Before Choosing a Solution

Strong hypotheses draw from multiple evidence sources. Telemetry need not be perfect; start with small observational samples while noting limitations.

| Evidence source | What it reveals | Caveats |
| --- | --- | --- |
| Support tickets/helpdesk | Recurring questions, manual requests, resolution times | Misses chat pings and informal help |
| Portal/API analytics | Journey starts, form drop-offs, validation errors, volume | Blind to off-portal steps |
| Workflow logs | Approval waits, retries, failures, stuck operations | Reflects only instrumented steps |
| CI/CD telemetry | Build failures, pipeline queues, deploy retries | Must correlate to template/service versions |
| Service catalog | Service counts, owners, runtimes, dependencies, adoption | Metadata may be incomplete or stale |
| Interviews | Motivations, workarounds, expectations, barriers | Subject to recall bias and opinions |
| Observation/shadowing | Real behavior and off-process steps | Respect privacy and observation bounds |
| Developer surveys | Satisfaction, perceived effort, unmet needs | Response bias and self-report error |
| Cost/usage data | Spend, quotas, capacity, utilization | Understand billing/metering rules |
| Incidents/postmortems | Risks, failure modes, reliability impacts | Rare incidents do not represent routine journeys |

### 4.1. Anchor Interviews on Recent Events

Ask developers to recall their latest run: where they started, what they did, who they waited on, what failed, and how it ended. Concrete walkthroughs beat abstract questions like "Would you want this feature?".

### 4.2. Observe Real Work

Shadow journeys end-to-end to spot undocumented steps: pasting commands from chat, requesting permissions via DM, hand-editing manifests, or running console commands. These gaps stay invisible in workflow logs.

### 4.3. Check the Denominator

Never count raw tickets alone. Normalize against eligible journeys or requests—40 tickets out of 100 requests tells a very different story than 40 out of 5,000.

### 4.4. Tag Evidence Confidence

Label evidence explicitly:

- `observed`: directly measured or witnessed.
- `reported`: self-described by users.
- `inferred`: derived from correlated data.
- `assumed`: unverified assumption.

Never base major investments primarily on unverified assumptions. Where data is weak, invest first in reducing uncertainty rather than jumping straight to full builds.

## 5. Formulating the Value Hypothesis

Keep hypotheses concise, specific, and falsifiable. A helpful structure:

> We believe that [capability/change] for [user group] will enable [behavior/job] to achieve [measurable outcome], based on [insight/evidence]. We will test this using [metrics and method] over [timeframe/scope]. The hypothesis holds if [success threshold] without violating [guardrails].

Example:

> We believe self-service database provisioning for API teams frequently creating staging environments will cut time from request to first connection and reduce manual handoffs, because most current delay stems from re-entering configs and waiting on platform operators. We will pilot with two teams over four weeks, measuring p50/p90 lead time, manual touchpoints, first-connection success, and cost per provision. The hypothesis succeeds if p50 lead time drops by at least 50% and at least 80% of eligible requests finish without intervention beyond standard approvals, with zero rise in policy violations or database incidents.

Thresholds here are illustrative. Pick targets grounded in real baselines, user needs, costs, and risks.

### 5.1. Specify Concrete Targets

Avoid vague claims like "every developer will move faster." Name the initial cohort, service class, and environment. Tight scope sharpens experiment design and analysis.

### 5.2. Make Outcomes Observable

Translate "better experience" into concrete metrics or structured evidence: duration, effort, completion rates, handoffs, errors, adoption, or structured qualitative feedback.

### 5.3. Explain the Value Mechanism

Clarify *why* the capability improves outcomes. For instance, policy-aware provisioning cuts back-and-forth because workflows auto-verify permissions and quotas. Without a clear mechanism, a proposal may simply wrap the bottleneck in another UI.

### 5.4. Define Falsification Criteria

Specify what evidence would prove the idea wrong. For example, if wait times stem mostly from mandatory human approvals or slow cloud providers, adding a portal form will not cure the root delay.

## 6. Identifying Value Types

IDP capabilities create value for different stakeholders. Separate direct benefits from indirect ones.

| Value type | Beneficiary | Example outcome |
| --- | --- | --- |
| Developer productivity | Developers/teams | Faster service scaffolding, fewer repetitive tasks |
| Flow efficiency | Product engineering | Shorter lead times, smaller queues, fewer handoffs |
| Reliability | Developers and end users | Fewer provisioning errors, higher first-build success |
| Security/governance | Security, platform, business | Default policy enforcement, fewer misconfigurations |
| Cost efficiency | FinOps, platform, app owners | Less idle spend, lower support effort, higher utilization |
| Reuse/consistency | Multiple teams | Shared templates, APIs, workflows, operational patterns |
| Learning/enablement | New hires and platform team | Shorter onboarding, fewer repeat questions |

### 6.1. Never Double-Count Benefits

Cutting 30 minutes of developer work and 20 minutes of support work represent two distinct savings. However, if "reduced lead time" already reflects support wait time, do not add the full lead-time drop a second time as separate savings.

### 6.2. Platform Team Value Matters Too

Some capabilities save little developer time yet slash repetitive platform toil. Automated preview cleanup, for instance, cuts operator chores and cloud bills. Credit the right beneficiaries and outcomes.

### 6.3. Security Value Goes Beyond Ticket Counts

Workload identity eliminates personal tokens and strengthens audits. Express that value via coverage, eliminated long-lived credentials, policy compliance, and revocability rather than mere request volume.

## 7. Choosing Metrics and Baselines

Every hypothesis needs one primary outcome metric, supporting explanatory metrics, and guardrails. Measure baselines prior to changes.

### 7.1. Primary Outcome Metric

Pick the metric closest to the core pain:

- Time from request to first successful use.
- Self-service completion rate.
- Manual steps per journey.
- Support cases per 100 eligible requests.
- First-build success rate.
- Deployment lead time.
- On-time resource readiness rate.

### 7.2. Leading and Lagging Indicators

Leading indicators reflect early behavior—such as teams adopting a new template. Lagging indicators confirm sustained outcomes—such as shorter lead times or reduced support load. Rising adoption never proves value on its own.

### 7.3. Guardrail Metrics

Guardrails prevent improving one metric at another's expense:

- Reliability: SLOs, provisioning failures, deployment failures.
- Security: policy violations, secret exposures, privilege scopes.
- Cost: cost per provision, idle resources, egress, support spend.
- Operations: toil, on-call load, cleanup failures.
- Experience: abandonment, satisfaction, rework.

### 7.4. Measurement Window

Pick windows long enough to capture normal usage cycles and variance. Monthly release capabilities require longer pilots than daily workflows.

### 7.5. Measure Distributions

Report medians, p75/p90, and threshold attainment—not averages alone. Outlier requests skew means; distributions capture both typical users and edge cases.

## 8. Sizing the Opportunity Quantitatively

Early estimates need not achieve false precision, yet assumptions must stay transparent.

A basic effort-savings model:

\[
Annual\ Effort\ Saved = N \times F \times A \times (E_{before}-E_{after})
\]

Where:

- `N`: eligible objects or teams, per model scope.
- `F`: average annual runs per object/team.
- `A`: projected adoption rate.
- `E_before`: current effort per run.
- `E_after`: remaining effort with the capability.

Keep units consistent (e.g., minutes/run), then convert to hours or person-days. Calculate developer effort and operator/support effort separately so roles are not conflated.

### 8.1. Effort Savings Example

Suppose there are 120 staging database requests monthly. Today each takes 45 minutes of developer effort and 30 minutes of operator effort. The new capability targets 15 developer minutes and 8 operator minutes, with 70% adoption among eligible requests.

Monthly developer effort saved:

\[
120 \times 0.7 \times (45-15)=2,520\text{ minutes}=42\text{ hours}
\]

Monthly operator effort saved:

\[
120 \times 0.7 \times (30-8)=1,848\text{ minutes}=30.8\text{ hours}
\]

Gross savings total 72.8 hours/month (873.6 hours/year assuming steady volume and adoption)—before subtracting build, run, support, training, and new infrastructure costs.

### 8.2. Sensitivity Analysis

Vary assumptions across adoption, volume, and effort savings. If returns turn positive only at 100% adoption or doubled volume, the case is fragile. Present conservative/base/optimistic scenarios with explicit assumptions.

### 8.3. Do Not Force Every Benefit into Dollars

Security posture, reliability, lower incident risk, or auditability resist neat monetary conversion. Evaluate them via risk reduction, coverage, and compliance requirements separately from effort math.

## 9. Accounting for Total Lifecycle Ownership Cost

Value is not just effort saved; weigh lifecycle build and maintenance costs.

Account for:

- Initial discovery, design, and engineering.
- Integrating APIs, providers, and legacy systems.
- Infrastructure running control planes, workers, storage, and networking.
- Security reviews, threat modeling, and compliance.
- Testing, releases, and migrations.
- On-call, monitoring, incidents, and support.
- Documentation, onboarding, and training.
- Compatibility across runtime/API/template versions.
- Managing policies, exceptions, and audits.
- Dependency upgrades and deprecations.
- Decommissioning costs when eventually replaced.

### 9.1. Build Cost vs. Run Cost

A capability cheap to build can prove expensive to run. Adding an integration brings ongoing credential rotation, retries, quotas, support contracts, and provider API tracking. Estimate run costs before greenlighting.

### 9.2. Opportunity Cost

Platform capacity spent building a new capability cannot go toward reliability, security, technical debt, or higher-leverage work. Weigh proposals against the best alternative use of that capacity.

### 9.3. Cost of Delay

Delaying a fix keeps current pain alive or misses a deadline. Where deadlines loom, delay cost runs high; for niche demand, delay cost is modest. Make waiting impacts explicit.

### 9.4. Reuse and Marginal Cost

Shared cross-team capabilities yield greater leverage than single-app integrations—yet require extra investment to generalize, support variants, and protect backward compatibility. Reuse pays off only when underlying use cases genuinely align.

## 10. Comparing Alternatives

Always weigh multiple ways to solve the same problem before building net-new capabilities.

| Option | When suitable | Risks/limits |
| --- | --- | --- |
| Improve docs/discoverability | Capability exists yet stays hidden or unclear | Cannot fix genuine missing automation |
| Fix existing workflow | Current flow has defects or missing steps | May not cover new use cases |
| Configure existing platform | Features exist but remain disabled/unstandardized | May need policy or license updates |
| Automate one manual step | One repetitive step drives most effort | Requires error handling and ownership |
| Extend existing template/API | Use case sits close to current capabilities | Risks bloating existing interfaces |
| Integrate a provider/tool | Existing provider already solves it well | Vendor coupling, cost, ops ownership |
| Build a new capability | Broad, differentiating demand with lasting value | High build/run/maintenance overhead |
| Defer or decline | Weak evidence, low value, or high risk | Users continue current workarounds |

### 10.1. Fix Root Causes First

If support spikes from unclear docs, shipping another API only expands the surface area without shrinking tickets. If entitlements block requests, fixing access models delivers value faster than building a brand-new provisioning engine.

### 10.2. Look for Reuse Opportunities

Inspect the current service catalog, templates, and workflows for the closest match. Extending an existing foundation cleanly costs far less across its lifecycle than standing up a separate system.

### 10.3. Weigh Build, Buy, or Partner

For preview environments, secrets brokering, or artifact scanning, compare building internally, buying commercial options, or partnering with existing organizational teams. Assess security, portability, cost, support models, and architectural fit.

## 11. Prioritizing Proposals by Value and Evidence Confidence

No single scoring formula fits every organization. Scorecards clarify trade-offs, yet final decisions must respect mandatory constraints.

Suggested evaluation dimensions:

| Dimension | Question |
| --- | --- |
| User impact | How severe is the pain? |
| Reach | How many teams/journeys benefit? |
| Frequency | How often does the issue happen? |
| Outcome potential | Which outcomes improve and by how much? |
| Evidence confidence | Direct observation or mostly assumptions? |
| Strategic fit | Aligns with IDP direction? |
| Reusability | How many use cases share the pattern? |
| Feasibility | Achievable within technical and operational limits? |
| Lifecycle cost | What are build/run/support/upgrade costs? |
| Risk | Security, reliability, compliance, or lock-in impacts? |
| Time to learn | Can we test fast via prototype/pilot? |

### 11.1. Separate Scores from Hard Gates

High business value never justifies violating security or compliance boundaries. Keep mandatory constraints as hard gates rather than trading them off against adoption points.

### 11.2. Prioritize Fast-Learning Hypotheses

Small experiments eliminate uncertainty cheaply. Between two equal-potential ideas, test the critical assumption you can verify fastest and cheapest.

### 11.3. Never Equate Vote Counts with Value

Request tallies signal reach without capturing severity, frequency, outcome depth, or lifecycle cost. A small team may run business-critical workloads; a popular request may simply reflect missing configuration docs.

## 12. Designing Experiments to Test Hypotheses

Not every hypothesis demands building the full capability. Pick the smallest experiment yielding reliable evidence.

Experiment types:

- **Interviews/observation:** verify problems and workarounds.
- **Prototypes:** test flow comprehension and usability.
- **Concierge pilots:** platform operators fulfill requests behind the scenes behind a simulated frontend to test demand and outcomes.
- **Thin-slice automation:** automate one narrow segment of the journey.
- **Sandbox integration:** test provider/APIs and security in isolation.
- **Limited beta:** opt-in access for selected teams via feature flags/allowlists.
- **Shadow mode:** compute decisions in parallel without mutating production to compare accuracy.

### 12.1. Concierge Pilots

Before building full database provisioning automation, offer a standard form fulfilled manually by operators behind the scenes. If developers still ignore it or waits remain stuck in approvals/providers, a shiny UI will not fix the problem.

### 12.2. Prototypes Are Not Operational Proof

Prototypes validate comprehension without proving reliability, security, cost, or scalability. Document which questions each test answers and which stay open.

### 12.3. Experiments Need Stop Criteria

Define upfront what halts an experiment—policy violations, bad data, cost overruns, degraded reliability, or missed user outcomes. Never keep a pilot alive merely due to sunk effort.

## 13. Selecting Pilot Teams and Experiment Scope

Pilot teams should represent target users and give honest feedback—not simply be the loudest executives or friendliest peers.

Selection criteria:

- Genuine demand and observable frequency.
- Engaged, accountable owner.
- Use case compliant with policies.
- Measurable baseline and outcomes.
- Complexity typical of the target audience.
- Safe rollback or fallback to current workflows.
- Zero disruption to out-of-scope production workloads.

### 13.1. Keep Scope Narrow

Bound capabilities by template, runtime, environment, region, or resource class. Narrow scope shrinks blast radius and sharpens learning before gradual expansion.

### 13.2. Avoid Expert-Only Pilots

Testing solely with platform power users inflates usability expectations. Include newcomers or less-familiar teams if they sit inside your target audience.

### 13.3. Agree on Pilot Support Rules

Specify support channels, response times, owners, bug reporting, and opt-out rules. Track concierge support hours separately so high-touch pilot effort is not confused with steady-state self-service costs.

## 14. Setting Decision Gates Before Starting

Decision gates govern transitions from discovery to experiments, pilots to betas, and betas to broad rollouts.

```mermaid
flowchart TD
    A[Problem evidence] --> B[Value hypothesis]
    B --> C[Baseline and metrics]
    C --> D[Compare alternatives]
    D --> E[Smallest useful experiment]
    E --> F[Pilot with target cohort]
    F --> G[Measure outcomes and guardrails]
    G --> H{Success criteria met?}
    H -->|Yes| I[Readiness review]
    H -->|Not yet, promising signal| J[Iterate or narrow scope]
    H -->|No value / high risk| K[Stop or choose another option]
    J --> E
    I --> L[Roll out in waves]
    L --> M[Post-launch value review]
```

This diagram illustrates sequential validation. Teams may loop back to problem discovery if experiments disprove initial root-cause assumptions.

| Gate | Question to answer | Minimum evidence |
| --- | --- | --- |
| Problem validated | Is the problem real and material? | Interviews/observations, baseline, support/usage data |
| Solution fit | Does the capability target the root cause? | Prototypes, alternatives analysis, user feedback |
| Feasibility | Can we build and operate it safely? | Architecture review, dependencies, cost, risk assessment |
| Pilot ready | Can we trial safely within bounds? | Owner, runbook, telemetry, rollback, support model |
| Pilot success | Did outcomes pass and guardrails hold? | Baseline vs. pilot results, feedback, incident/cost data |
| Rollout ready | Can we support larger cohorts and load? | Capacity, docs, support, SLOs, adoption plan |
| Continue/retire | Does value persist against lifecycle cost? | Post-launch reviews and longitudinal trends |

### 14.1. Decisions Have Multiple Outcomes

At each gate, teams can choose:

- `proceed`: advance per plan.
- `iterate`: refine problem/solution and retest.
- `narrow_scope`: focus on a tighter use case or cohort.
- `pivot`: pick a different approach.
- `hold`: wait for unready dependencies or conditions.
- `stop`: halt investment as hypothesis failed.

`stop` is a healthy decision whenever evidence shows weak value—freeing capacity for higher-impact work.

## 15. Tracking Adoption Without Confusing It with Value

Adoption signals whether users try and keep using a capability. It never proves outcomes improved on its own.

A basic funnel:

1. **Awareness:** target users know it exists.
2. **Discovery:** locate it in the catalog/portal.
3. **Activation:** complete first use.
4. **Successful use:** achieve intended job outcome.
5. **Repeat use:** return when similar needs recur.
6. **Advocacy/expansion:** recommend or extend to more services/teams.

Distinguish metrics carefully:

- Eligible users/teams: those with relevant demand and access.
- Activated users/teams: completed first run.
- Active users/teams: used within the measurement period.
- Successful journeys: met outcome criteria.
- Repeat usage: returned across recurring demands.
- Abandonment: started without finishing.
- Assisted usage: required out-of-band operator help.

### 15.1. Pick Accurate Denominators

Never divide active users by total company headcount if only select teams need the capability. Lock eligible cohorts and timeframes upfront. Low-volume capabilities supporting rare, critical workflows remain valuable when evaluated across reach, impact, and risk.

### 15.2. Repeat Use and Habit Formation

Initial tries often come from pilot nudges or workshops. Repeat usage shows whether the capability stuck in daily workflows—though rare-cycle workflows should not be judged on daily repeats.

### 15.3. Never Mandate Adoption via Vanity Quotas

Forcing ill-fitting teams onto new capabilities breeds workarounds and distrust. Pair adoption targets with feedback channels and governed exceptions.

## 16. Measuring Outcomes and Guardrails During Pilots

Scorecards must report baselines, targets, observed figures, sample sizes, and data sources.

| Category | Example metrics | Role |
| --- | --- | --- |
| Primary outcome | Lead time to first successful use | Proves core problem improved |
| Secondary outcome | Manual steps/journey, support cases/100 requests | Explains value mechanism |
| Adoption | Activation, repeat use, eligible team coverage | Signals user uptake |
| Reliability guardrail | Provisioning success, SLOs, rollback/failure rates | Ensures reliability holds |
| Security guardrail | Policy violations, excess privileges, secret findings | Prevents expanding risk |
| Cost guardrail | Cost per provision, idle resources, support load | Confirms gains outweigh costs |
| Experience guardrail | Abandonment, satisfaction, qualitative feedback | Validates usability |

### 16.1. Lock Success Criteria Ahead of Pilots

Never move goalposts after seeing results just to declare victory. If flawed baseline data forces adjustments, log the reason, version, and approver while reporting both original and revised targets.

### 16.2. Ensure Adequate Sample Size

Small sample sizes swing wildly. Report sample counts and confidence intervals where valid; avoid bold claims from a handful of runs.

### 16.3. Pair Quantitative Data with Qualitative Insights

Post-use interviews explain *why* numbers moved. Fast lead times paired with developer confusion still demand UX polish before broad rollout.

## 17. Managing Dependency Risks and Assumptions

New capabilities routinely depend on providers, identity, networking, policies, CI/CD, catalogs, or partner teams. Hypotheses must surface dependencies and risky assumptions explicitly.

Examples:

- Providers offer stable APIs and sufficient quotas.
- IAM teams can issue workflow-scoped workload identities.
- Service catalogs hold accurate owners and environment metadata.
- Network policies can be applied via APIs.
- Support teams have capacity for incidents and escalations.
- Cost allocation maps resources cleanly to services/teams.
- Data residency and retention comply with rules.

### 17.1. Risk Register

Track probability, impact, owner, mitigation, trigger, and status per risk. Unresolved risks become pilot conditions or rollout gates.

### 17.2. Dependency Readiness

When relying on external teams, verify APIs, internal SLAs, quotas, support contacts, and timelines before promising delivery dates. Mocked prototypes never prove real dependencies are ready.

### 17.3. Security and Privacy by Design

Pilots must use synthetic data or scoped sandboxes, bounded identities, and audits. Never treat pilots as excuses to skip policies or open unapproved production access.

## 18. Recording Hypotheses and Decisions

Hypothesis records preserve investment rationale and support apples-to-apples comparisons.

Include:

- Hypothesis ID, title, and owner.
- User segment and target journey.
- Problem statement and evidence.
- Proposed capability and alternatives reviewed.
- Primary outcome, secondary metrics, and guardrails.
- Baselines, targets, sample sizes, and measurement windows.
- Build/run/support cost estimates.
- Risks, dependencies, and assumptions.
- Experiment/pilot scope and owner.
- Decision gate, review date, and decision.
- Actual post-pilot/post-launch results.

Compact illustrative record:

```yaml
hypothesis:
  id: VH-DB-SELF-SERVICE-01
  owner_team: platform-data-services
  user_segment: teams-creating-staging-databases
  journey: database-provisioning
  problem: "Manual request and handoffs delay staging database readiness"
  proposed_capability: "Policy-aware self-service provisioning"
  primary_outcome:
    metric: p50_request_to_first_connection_minutes
    baseline: 900
    target: 450
    direction: decrease
  guardrails:
    - metric: provisioning_success_rate
      minimum: 0.98
    - metric: policy_violation_count
      maximum: 0
  pilot:
    teams: 2
    duration_days: 28
  decision_gate: pilot-review
  status: experiment-planned
```

This is an illustrative example. Production schemas must specify units, baseline methodology, sample sizes, metric owners, and missing-data handling. Targets require alignment before the pilot starts.

### 18.1. Preserve Decision History

Log why capabilities were chosen, which alternatives lost, and open assumptions. When post-pilot decisions shift, append new outcomes rather than rewriting initial rationale.

### 18.2. Separate Hypothesis Owner from Delivery Owner

The hypothesis owner is accountable for proving the outcome; the delivery owner owns architecture and implementation. Even when both roles sit on one team, never assume shipping code equals validating the hypothesis.

## 19. Example: Evaluating a Preview Environment Capability

Suppose multiple teams ask for per-pull-request preview environments to test integrations prior to merge.

### 19.1. Problem Statement

Developers wait on shared staging environments or coordinate slots across teams, inflating queue waits and blocking parallel integration testing on large pull requests.

### 19.2. Evidence

Over four weeks, the team records:

- 180 pull requests needing integration testing.
- 62 waits for shared staging slots.
- 5-hour median wait time.
- 28 support requests to reset or reconfigure environments.
- Several forgotten preview environments still burning resources.

These figures are illustrative; real assessments pull from CI telemetry, tickets, service owners, and developer observation.

### 19.3. Value Hypothesis

Per-PR preview environments cut testing wait times and speed early integration checks because each PR receives an isolated, template-built environment. Value holds only if TTL cleanup works reliably, test data stays safe, and resource spend stays bounded.

### 19.4. Alternatives

- Expand shared staging capacity.
- Improve slot scheduling and reset automation.
- Spin up ephemeral namespaces on existing clusters.
- Restrict previews to labeled PRs or specific service tiers.
- Defer if slow test suites—not environments—drive the delay.

### 19.5. Pilot

Select two fitting teams bounded to one runtime and one deployment target. Measure wait times, time to first integration test, preview creation success, cost per preview, cleanup success, security findings, and developer feedback.

### 19.6. Decision

Expand if wait times drop sharply, integration tests run earlier, environment creation hits targets, cleanup passes thresholds, and cost guardrails hold. If previews spin up fast while spend and orphan resources climb, tune TTLs, quotas, or eligibility prior to rollout.

## 20. Example: Evaluating a New Service Catalog Integration

A proposal suggests adding a connector to auto-sync service metadata from another directory tool.

Before building the connector, verify:

1. How many services currently lack or carry stale metadata?
2. Are owners entering identical data in two places?
3. Does the source expose stable APIs, events, and clear ownership?
4. Which system owns source of truth per field?
5. Could better existing imports or validation fix it instead?
6. How will the connector handle conflicts, retries, deletions, and schema evolution?
7. Who resolves mismatches between the two systems?

Hypothesis: syncing owner, lifecycle, and support contact metadata for eligible services will cut stale records and catalog maintenance time. Primary metric: share of records holding valid owners/contacts; secondary metric: manual update effort; guardrails: conflict rates and data freshness.

Scope the pilot to one data source and one service cohort. Never launch bidirectional sync upfront without field-level ownership rules. Unreliable upstream data only lets connectors propagate errors faster.

## 21. From Pilot to Broad Rollout

When small-scale hypotheses pass, verify scalability ahead of wider release.

Suggested steps:

1. Synthesize pilot outcomes and decide proceed/iterate/stop.
2. Clear remaining bugs, risks, and feedback.
3. Verify capacity, SLOs, support model, and ownership.
4. Finalize docs, examples, service catalog entries, and runbooks.
5. Schedule rollout waves by team, capability, or environment.
6. Monitor adoption, outcomes, and guardrails per wave.
7. Pause expansion if metrics breach thresholds or incidents hit.
8. Conduct post-launch reviews to keep investing, adjust, or retire.

### 21.1. Wave Rollouts

Move from pilot teams to early adopters, peer teams with matching use cases, and finally broader eligible cohorts—enforcing readiness criteria and rollbacks at every gate.

### 21.2. Enablement

Provide quickstarts, sample projects, migration guides, office hours, support channels, and concise training. Low adoption when users lack awareness or onboarding clarity does not necessarily disprove core value.

### 21.3. Never Force Rollout Past Failed Guardrails

If a capability cuts lead times while introducing security violations or unacceptable incident spikes, pause or bound rollout immediately. Primary outcomes never excuse breaching hard gates.

## 22. Post-Launch Reviews and Value Lifecycle

Value hypotheses do not end at release. Verify long-term value persistence post-rollout.

Post-launch reviews check:

- Adoption across eligible cohorts and repeat usage.
- Primary outcomes against baselines and targets.
- Remaining manual effort and support demand.
- Reliability, security, and cost guardrails.
- Non-adopting teams and their reasons.
- Variance between pilot and broad rollout results.
- Actual run and maintenance effort versus estimates.
- Feedback from developers, operators, and service owners.
- Which assumptions held versus broke.

### 22.1. Value Decay

Initial enthusiasm can dip once novelty fades. Track trends longitudinally and separate launch-campaign spikes from organic repeat demand.

### 22.2. Adapting or Retiring Capabilities

If value underperforms, refine UX, narrow scope, swap providers, consolidate capabilities, or retire cleanly—backed by migration and communication plans for current consumers.

### 22.3. Closing the Feedback Loop

Share results and decisions with pilot teams. If a proposal stops, explain why with evidence and alternatives. Closing loops preserves developer trust and keeps honest feedback flowing.

## 23. Common Mistakes

**Starting from feature requests.** Building solutions before understanding problems. Always write an independent problem statement.

**Using ticket counts as sole proof.** High volume rarely guarantees large outcomes. Measure reach, frequency, impact, and workarounds.

**Measuring outputs alone.** Shipping APIs or templates never proves developers work better. Measure outcomes.

**Skipping baselines.** Leaving before-and-after comparisons impossible. Measure pre-pilot using consistent definitions.

**Omitting falsification criteria.** Projects linger out of sunk-cost bias. Lock stop criteria before experimenting.

**Ignoring alternatives.** Building net-new where doc fixes or config tweaks suffice. Compare alternatives upfront.

**Counting only build costs.** Ignoring run, support, security, and upgrade expenses. Model total lifecycle costs.

**Picking overly cozy pilots.** Testing only with power users skews results rosy. Choose representative cohorts.

**Confusing adoption with value.** Mandated usage without real outcomes. Track successful use and repeat use.

**Omitting guardrails.** Improving speed while degrading security, reliability, or cost. Monitor outcomes and guardrails together.

**Moving targets post-hoc.** Destroys credibility. Version success criteria and document any adjustments.

**Skipping post-launch reviews.** Capabilities linger long after value fades. Govern lifecycles and retire dead weight.

## 24. Pre-Addition Capability Checklist

- [ ] Problem statement defines user, job, context, and impact.
- [ ] Request separated cleanly from proposed solution.
- [ ] Evidence gathered from at least two appropriate sources.
- [ ] Target users, eligible cohort, and frequency quantified.
- [ ] Baseline established with clear metric definitions.
- [ ] Value hypothesis specifies capability, outcome, mechanism, and timeframe.
- [ ] Success and falsification criteria defined.
- [ ] Primary outcome, secondary metrics, and guardrails selected.
- [ ] Effort savings calculated with transparent assumptions.
- [ ] Build, run, support, security, upgrade, and retirement costs assessed.
- [ ] Docs, config, automation, extensions, buy/partner, and build options compared.
- [ ] Dependencies, risks, and owners identified.
- [ ] Smallest experiment selected to reduce uncertainty.
- [ ] Pilot team and scope represent target users.
- [ ] Support model, telemetry, rollback, and stop criteria ready.
- [ ] Success criteria locked ahead of pilot.
- [ ] Adoption separated from successful outcomes.
- [ ] Decision gates set for problem, pilot, rollout, and post-launch.
- [ ] Hypothesis owner and delivery owner assigned.
- [ ] Post-launch review and retirement plan established.

## 25. Applied Exercise

Suppose the platform team receives a proposal to add automated per-PR preview environments. Draft a developer problem statement and identify evidence to collect from CI telemetry, tickets, the service catalog, and interviews. Formulate a value hypothesis specifying target users, primary outcome, value mechanism, timeframe, and falsification conditions.

Next, establish a baseline and pick three outcome/secondary metrics plus at least three guardrails spanning reliability, security, and cost. Compare at least three options: expanding shared staging capacity, improving slot scheduling/reset automation, and building ephemeral preview environments. Estimate build/run/support costs, pick pilot teams, and define decision gates.

Finally, simulate pilot results where lead time improves while cleanup failures and cost per preview climb. Decide whether to proceed, iterate, narrow scope, or stop—justifying your decision against pre-set success criteria. Specify post-launch signals to confirm value endures.

## Conclusion

Evaluating value hypotheses before adding capabilities keeps an IDP focused on real bottlenecks rather than bloating product surface area with low-impact features. Strong hypotheses clarify users, jobs, evidence, baselines, outcomes, value mechanisms, lifecycle costs, risks, and falsification rules. By running small experiments backed by clear metrics and guardrails, gating rollouts on pilot evidence, and reviewing value post-launch, platform teams invest capacity into capabilities that deliver lasting value to developers and the organization.
