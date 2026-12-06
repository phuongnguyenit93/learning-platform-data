# Evaluating Software Delivery Impact Without Attributing Every Change to the IDP

After rolling out an Internal Developer Platform (IDP), an organization records a 30% drop in time from commit to production, a 40% increase in deployment frequency, and a noticeable drop in requests asking the platform team to create environments. These numbers are notable, yet not enough to conclude the IDP created all of the improvement. Over the same period, the organization also upgraded CI runners, standardized review workflows, updated release policies, and added engineers to several teams. One group migrated to smaller service architectures; another released less frequently during a freeze window.

The evaluation question is not merely "did metrics improve after the IDP launched?" but **how did the IDP contribute to changes in workflows and software delivery outcomes, amidst what other forces were also acting?** We must connect platform capabilities to usage behaviors, workflow shifts, and delivery outcomes, while constructing comparisons trustworthy enough to avoid mistaking correlation for causation.

This lesson guides evaluating the IDP's impact on software delivery by defining outcomes, baselines, exposure, counterfactuals, confounders, comparison groups, and guardrails. The approach combines delivery metrics, IDP telemetry, qualitative research, and evaluation designs suited to real-world data. The aim is to state conclusions with a level of certainty proportionate to the evidence.

An **Internal Developer Platform** is an internal product that helps developers create services, provision resources, and deploy through standardized paths. The **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module explores the service catalog, templates, self-service APIs, guardrails, platform operations, and measuring developer experience. This lesson belongs to the **Impact Measurement** chapter, helping evaluate software delivery impact without crediting the IDP for every change across the organization.

The numbers, cohorts, statistical methods, schemas, and scenarios below are illustrative examples. Method selection must reflect rollout design, data quality, sample size, workflow characteristics, and the organization's observability.

> **Principle:** Do not treat post-launch metric gains as causal proof. Define the mechanism of impact, measure actual exposure to the IDP, compare against a reasonable counterfactual, examine confounders, and state limitations explicitly. Conclusions may be that the IDP contributed partially, enabled other changes, or lacks sufficient evidence to isolate its effect.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish outputs, adoption, workflow outcomes, and business/delivery impact.
2. Build a theory of change for an IDP capability.
3. Choose outcome metrics reflecting software delivery and developer experience.
4. Define exposure/treatment: which capabilities a team actually used, since when, and to what depth.
5. Establish appropriate baselines and observation windows.
6. Recognize confounders, selection bias, survivorship bias, seasonality, and spillover.
7. Construct comparison groups and counterfactuals.
8. Choose between before/after, matched cohorts, difference-in-differences, interrupted time series, or staged rollouts.
9. Interpret correlation, contribution, and causation proportionately to the evidence.
10. Combine delivery metrics with IDP telemetry and qualitative research.
11. Separate changes in throughput, flow, stability, quality, and risk.
12. Establish guardrails so speed does not improve at the expense of quality or security.
13. Analyze differences across team maturity, service class, capability, and adoption depth.
14. Write impact narratives containing evidence, assumptions, limitations, and confidence.
15. Turn evaluation results into product/platform roadmap decisions.

## 2. Distinguishing Output, Outcome, and Impact

A platform can ship many templates, endpoints, and workflows without necessarily changing delivery.

| Result layer | Question | Example |
| --- | --- | --- |
| Input | What was invested? | Platform engineers, cloud budget, tooling |
| Activity | What was done? | Built templates, integrated provisioning, created catalog |
| Output | What was delivered? | 12 golden paths, 5 self-service APIs |
| Reach/adoption | Who uses it? | 25/40 teams with qualifying use |
| Workflow outcome | How did work practices change? | Fewer resource tickets, fewer handoff steps |
| Delivery outcome | How did software delivery change? | Lower lead time, more frequent deployments |
| Business/organizational impact | What organizational benefit was gained? | Faster delivery of capabilities to users, less platform toil |

### 2.1. Output Is Not Impact

The number of templates released is output. The number of teams creating services with templates is adoption. The share of new services created and deployed via the golden path is a workflow outcome. Time for changes to reach production is a delivery outcome. Business value requires a broader argument and is usually influenced by many factors.

### 2.2. Adoption Is an Intermediate Condition

If a capability is unused, it cannot be expected to create delivery impact. Yet high adoption does not guarantee impact either: teams might heavily edit generated templates afterward, or use the portal purely due to mandate without faster workflows.

### 2.3. Do Not Collapse Layers into One Score

Keep output, adoption, workflow, delivery, and business outcomes separate. A composite score can mask rising adoption accompanied by falling reliability or manual work shifting onto another team.

## 3. Theory of Change: Describing How the IDP Creates Impact

A Theory of Change (ToC) explains the logical chain from capability to outcome.

~~~mermaid
flowchart TD
    INPUT["Platform investment and ownership"] --> CAP["IDP capabilities"]
    CAP --> USE["Developer/team adoption"]
    USE --> WORK["Workflow changes"]
    WORK --> FLOW["Delivery flow outcomes"]
    FLOW --> IMPACT["Organizational/product impact"]
    WORK --> QUALITY["Quality and operational outcomes"]
    QUALITY --> IMPACT
    CONTEXT["Team maturity, architecture, policy, staffing, market"] -. influences .-> USE
    CONTEXT -. influences .-> WORK
    CONTEXT -. influences .-> IMPACT
    GUARD["Security, reliability, compliance guardrails"] --> WORK
    GUARD --> QUALITY
~~~

### 3.1. Example: Self-Service Provisioning

| Link | Hypothesis |
| --- | --- |
| Capability | Developers can request databases using approved profiles |
| Adoption | Teams use self-service requests instead of tickets/manual work |
| Workflow change | Fewer handoffs and copy/pasting; requests show clear status |
| Intermediate outcome | Resources become usable faster; manual assistance drops |
| Delivery outcome | Teams can start integration/testing sooner |
| Potential impact | Reduced wait time to deliver changes to production |

If database provisioning accounts for only 2% of total lead time, even a steep TTU drop may have a small effect on end-to-end delivery. A ToC verifies whether the mechanism sits close enough to the measured outcome.

### 3.2. Example: Golden Path Deployment

A golden path can standardize pipelines, policy checks, artifact provenance, rollouts, and health verification. Impact mechanisms may include less custom configuration, fewer deployment errors, and higher repeatability. Measure adoption, rework, failures, and recovery together.

### 3.3. State Assumptions

A ToC usually rests on assumptions:
- Developers have permissions and skills to use the capability.
- The golden path fits the service class.
- Platform dependencies are reliable enough.
- Teams do not have to rewrite too much generated output.
- Policies/approvals do not introduce a new bottleneck.
- Metrics accurately capture the workflow.

If assumptions fail, adoption may not translate into outcomes.

### 3.4. Define Verifiable Mechanisms

Every arrow needs a signal:
- Capability availability/version.
- Qualifying use and eligible opportunities.
- Manual steps/support contacts.
- Stage durations/queues/retries.
- Delivery outcomes.
- Quality/security guardrails.

Never write a vague claim like "the IDP makes developers faster."

## 4. Choosing Software Delivery Outcomes

An IDP can influence multiple dimensions. Pick metrics matching the mechanism and avoid single-dimension optimization.

### 4.1. Flow and Throughput

Metrics to consider:
- Change lead time: time from a defined change milestone until the change reaches the target environment.
- Deployment frequency: number of deployments meeting published criteria per unit time.
- Change throughput: number of completed changes in the period.
- Work in progress (WIP): number of changes currently unfinished.
- Queue/wait time: waiting time in review, CI, approval, provisioning, or release.
- Rework: changes requiring fixes due to errors or unmet requirements.

Each metric requires clear grain, start/end, and eligibility. "Lead time" has many definitions; state whether it starts at commit, merge, ready-for-deploy, or request to production.

### 4.2. Stability and Quality

Track:
- Change failure rate per defined incident/rollback/hotfix contract.
- Failed deployment recovery time or time to restore service.
- Rollback/roll-forward rate.
- Escaped defects or production defect rate.
- SLO attainment/error budget burn.
- Security/policy violations.
- Deployment verification failures.

Do not assume rising deployment frequency is good if incidents and failed changes also rise.

### 4.3. Developer Experience and Self-Service

Metrics close to IDP mechanisms:
- Time-to-usable resource.
- Time-to-first-service/first deployment.
- Self-service completion share.
- Manual intervention rate.
- Support contacts per 100 journeys.
- Golden-path coverage.
- Template rework rate.
- Developer task success/satisfaction.
- Catalog ownership/metadata completeness.

These show whether the IDP actually changed workflows in ways delivery outcomes could plausibly reflect.

### 4.4. Do Not Use a Single Metric

A balanced view can group:
- Flow: lead time, deployment frequency, throughput.
- Stability: change failure, recovery, SLOs.
- Developer workflow: TTU, manual work, self-service.
- Guardrails: security, policy, data quality.

### 4.5. Define by Unit of Analysis

Deployment frequency can be calculated per service or team; lead time per change; TTU per request/journey. Do not compare numbers with different grains as if they shared the same denominator.

## 5. Distinguishing IDP Exposure and Adoption

An "onboarded" team may not actually use the capability under evaluation. Treatment/exposure must reflect actual contact.

### 5.1. Exposure Levels

| Level | Example definition | How used |
| --- | --- | --- |
| Available | Capability opened to the team | Measure rollout/reach |
| Enabled | Permissions/configuration ready | Measure access readiness |
| Tried | Had a qualifying attempt | Measure initial experimentation |
| Adopted | Had qualifying successful use | Measure adoption |
| Embedded | Golden path used repeatedly in workflows | Measure workflow integration |
| Broad coverage | Most eligible services/journeys use capability | Measure coverage |

### 5.2. Treatment Date

Choose when exposure begins:
- Feature available date.
- Team enablement date.
- First qualifying use.
- First successful use.
- Date reaching adoption threshold.

Each milestone answers a different question. Measuring rollout impact may use enablement date; measuring actual-use impact requires analyzing usage exposure and handling selection bias.

### 5.3. Adoption Intensity

Measure:
- Share of eligible journeys via IDP.
- Share of new services created via golden path.
- Share of eligible deployments using platform workflows.
- Number of capabilities used.
- Repeat use over time.

Do not use login counts as treatment intensity if logins do not reflect capability usage.

### 5.4. Team-Level vs. Service-Level Exposure

A team may use templates for new services while deploying legacy services through another pipeline. Record exposure at the right grain. When outcomes are service-level, know which services actually use the capability.

### 5.5. Avoid Post-Treatment Classification Errors

Do not classify a team as an "adopter" based on behavior occurring after the outcome window and use that label to explain earlier outcomes. Treatment timing must respect temporal order.

## 6. Baselines and Observation Windows

A baseline is the pre-intervention state against which changes are evaluated.

### 6.1. Choosing a Baseline

Options:
- 8–12 weeks pre-rollout for frequent workflows.
- Several months or quarters for low-frequency service creation.
- One full release cycle if seasonality exists.
- Multiple cycles if metrics vary widely.

These are illustrative durations, not fixed rules. Pick based on event frequency, variability, and calendar changes.

### 6.2. Choosing a Post-Period

The post-period must be long enough for:
- Teams to onboard and actually use the capability.
- Outcomes to have time to materialize.
- Workflows to traverse enough release cycles.
- Metrics to reach reasonable sample sizes.
- Concurrent changes to be documented.

### 6.3. Do Not Compare Windows Across Different Seasons

Release freezes, holidays, peak business seasons, major incidents, migrations, or audits alter delivery. Use matching seasons/cycles where possible and record calendar context.

### 6.4. Baselines Must Share the Same Definition

If pre-rollout lead time was measured from merge to production and post-rollout switched to first commit, the trend is no longer comparable. Keep metric contracts stable or create a new annotated series.

### 6.5. Historical Data May Be Insufficient

If no equivalent telemetry existed before the IDP, do not fabricate numbers. Use SCM/CI/incident records, sampling, retrospective estimates with explicit confidence levels, or start a trustworthy baseline now.

## 7. Counterfactuals: What Would Have Happened Without the IDP?

The counterfactual is the hypothetical outcome for the same population in the same period had the intervention not occurred. We cannot directly observe both states for the same team at the same time, so we must estimate it through an appropriate design.

### 7.1. Before/After Is Not a Strong Counterfactual

If delivery lead time drops post-launch, changes could stem from:
- The IDP.
- CI runner upgrades.
- Review policy changes.
- Team staffing.
- Architecture migrations.
- Release calendars.
- Workload mix.
- Incident load.

Before/after comparisons describe change over time without isolating cause.

### 7.2. Comparison Groups

A similar group not yet rolled out to can help estimate background trends. However, the group must be sufficiently comparable on:
- Service class.
- Team maturity.
- Baseline delivery performance.
- Architecture/toolchain.
- Release cadence.
- Risk/compliance requirements.
- Staffing and workload.

### 7.3. Counterfactuals Require Explicit Assumptions

Document:
- Why is the comparison group suitable?
- Did both groups share similar pre-rollout trends?
- Is there spillover or shared platform changes?
- Are there differences in eligibility/adoption?
- What unobserved factors remain?

Lacking an ideal comparison group does not render evaluation useless; simply calibrate down the strength of the conclusion.

## 8. Confounders and Interfering Factors

A confounder is a variable linked to both IDP exposure and delivery outcomes that can distort impact estimates.

| Factor | How it can shift metrics | How to record/control |
| --- | --- | --- |
| Team maturity | Mature teams deliver better and adopt IDPs more easily | Baseline maturity, prior performance |
| Architecture | Smaller/low-dependency services deploy faster | Service class, dependency complexity |
| CI/CD upgrades | Speeds build/deploy independently of the IDP | Change logs/versions |
| Staffing | Adding senior engineers raises throughput | Team size/role changes |
| Review policies | Cuts queues or lengthens approval times | Policy effective dates |
| Release freezes | Lowers deployment frequency | Release calendar |
| Workload mix | Changes difficulty of changes | Change/service classification |
| Incident load | Consumes capacity and worsens recovery metrics | Incident timelines/severity |
| Cloud/provider changes | Alters provisioning/latency | Provider/region versions |
| Security controls | Adds scans/approvals that raise lead time while lowering risk | Control changes |
| Product demand | Urgent work shifts WIP and throughput | Demand/priority mix |
| Team reorganizations | Shifts ownership and collaboration | Effective-dated team mappings |
| Migrations | Can temporarily worsen or improve metrics | Migration cohorts/status |
| Skills/training | Onboarding or enablement shifts adoption/outcomes | Training dates/coverage |

### 8.1. Confounders Are Not Noise to Ignore

Some factors are vital context. For instance, a policy change may be part of an improvement program bundled with the IDP. In that case, evaluate the package of changes rather than crediting the platform alone.

### 8.2. Avoid Over-Adjustment

Do not mechanically adjust for every variable. Variables like reduced manual interventions can be mediators on the IDP's causal path. Adjusting for them removes part of the impact you want to measure. Classify variables as confounders, mediators, or outcomes before modeling.

### 8.3. Treatment Selection

Teams volunteering early often have higher motivation, stronger leadership, or higher technical maturity. Without addressing selection bias, adopter outcomes look better even if the IDP did not cause the entire difference.

## 9. Impact Evaluation Designs

Pick a design suited to the rollout and data.

| Design | Idea | When appropriate | Limitations |
| --- | --- | --- | --- |
| Before/after | Compare pre and post outcomes | Initial baseline | Strong confounders |
| Matched cohorts | Pair comparable teams/services | Have adopter/non-adopter groups | Unobserved differences |
| Difference-in-differences | Compare changes between treatment/control | Pre/post data and plausible parallel trends | Assumptions hard to fully verify |
| Interrupted time series | Inspect level/trend shifts around rollout | Many time points | Concurrent events/seasonality |
| Staggered rollout | Teams receive capability at different times | Phased rollout | Spillover, timing selection |
| Randomized rollout | Randomize enablement when feasible | Features/enablement safely testable | Contamination/ethics/operations |
| Qualitative contribution analysis | Test mechanism across multiple evidence types | Small samples or multiple simultaneous factors | Does not yield a simple causal estimate |

### 9.1. No Single Design Fits Every IDP

A new template can be randomized by team; a platform-wide identity migration cannot. A low-volume feature may benefit more from observation and case studies than statistical tests.

### 9.2. Choose Designs Before Viewing Results

Picking methods after seeing favorable metrics invites cherry-picking. Write a protocol specifying population, outcomes, windows, comparisons, exclusions, and analysis plan beforehand.

## 10. Before/After: Use Within Its Limits

### 10.1. Descriptive Formula

\[
\Delta = Outcome_{\text{post}} - Outcome_{\text{pre}}
\]

Relative change can be computed:

\[
\%\ Change =
\frac{Outcome_{\text{post}} - Outcome_{\text{pre}}}
{Outcome_{\text{pre}}} \times 100\%
\]

For lower-is-better metrics (e.g., lead time), a 20% decrease is an improvement; for deployment frequency, a 20% increase can be good if read alongside stability.

### 10.2. Example

| Metric | Before | After | Change |
| --- | ---: | ---: | ---: |
| Median change lead time | 4.0 days | 3.0 days | Down 25% |
| Deployment frequency | 2.0/week | 2.6/week | Up 30% |
| Change failure rate | 12% | 13% | Up 1 percentage point |
| Manual provisioning rate | 35% | 18% | Down 17 percentage points |
| Recovery time p90 | 70 min | 82 min | Worsened |

Illustrative figures. Delivery flow improved while stability/recovery worsened; one cannot declare overall success based on lead time alone.

### 10.3. Report Both Absolute and Relative Changes

"Down 25%" should accompany 4 days to 3 days. For percentages, distinguish percentage points from relative percent. Moving from 12% to 9% is a 3-percentage-point drop, or a 25% relative reduction.

### 10.4. Annotate Concurrent Changes

Record events:
- CI runner rollouts.
- Team reorgs.
- Policy changes.
- Migrations.
- Incidents.
- Release freezes.
- New product launches.

Before/after is useful for initial baselines and narratives, but does not prove IDP causation on its own.

## 11. Matched Cohorts: Comparing Similar Groups

### 11.1. Goal

Find teams/services not yet using the capability with similar baseline characteristics to reduce pre-existing differences.

### 11.2. Matching Dimensions

- Baseline lead time/frequency/failure rate.
- Team size/maturity.
- Service class/architecture.
- Repository/CI provider.
- Release cadence.
- Criticality/risk class.
- Region/cloud environment.
- Prior platform usage.

### 11.3. Matching Does Not Create Randomization

Two teams matching on measured variables may still differ in leadership, motivation, skill, or product pressure. Matching reduces observed bias, not all confounding.

### 11.4. Check Balance

After matching, compare baseline distributions and standardized differences where tools exist. Never state "we matched" without demonstrating balance.

### 11.5. Do Not Match on Mediators

If the IDP reduces manual interventions, matching/controlling on post-rollout manual interventions strips out part of the effect. Prefer pre-treatment baseline characteristics.

## 12. Difference-in-Differences (DiD)

DiD compares changes over time between the IDP-receiving group (treatment) and the comparison group (control).

\[
DiD = (Y_{T,post} - Y_{T,pre}) -
      (Y_{C,post} - Y_{C,pre})
\]

### 12.1. Simple Example

Suppose the metric is median lead time (days):

| Group | Before | After | Change |
| --- | ---: | ---: | ---: |
| Treatment | 5.0 | 3.5 | -1.5 |
| Control | 4.8 | 4.2 | -0.6 |

\[
DiD = (-1.5) - (-0.6) = -0.9 \text{ days}
\]

Cautious interpretation: under DiD assumptions, the treatment group improved by roughly an additional 0.9 days relative to the change observed in the control group.

### 12.2. Parallel Trends Assumption

Without the IDP, treatment and control are assumed to follow parallel outcome trajectories. Pre-rollout trends across multiple time points can be inspected; no single chart can prove the assumption conclusively.

### 12.3. Other Assumptions

- No separate shocks uniquely affecting the treatment group concurrently.
- No substantial spillover from treatment to control.
- Stable populations/measurement definitions.
- No large anticipation effects prior to treatment.
- Group composition does not shift in ways that bias comparisons.

### 12.4. DiD with Staggered Rollouts

Staggered adoption can require estimators suited to varying treatment start times; simple two-way fixed-effects models can produce hard-to-interpret weights when effects vary across cohorts/time. Never apply a single formula blindly without verifying the design.

### 12.5. Interpretation

DiD yields an estimate conditional on assumptions, not absolute proof. Report uncertainty/intervals, team counts, time points, pre-trend diagnostics, and sensitivity checks.

## 13. Interrupted Time Series

When no good control group exists yet many pre- and post-rollout data points are available, interrupted time series (ITS) can assess level and trend changes.

~~~mermaid
flowchart LR
    PRE["Pre-rollout observations"] --> CUT["IDP rollout date"]
    CUT --> POST["Post-rollout observations"]
    PRE --> MODEL["Estimate baseline level and trend"]
    POST --> MODEL
    CUT --> MODEL
    MODEL --> RESULT["Level change + slope change"]
~~~

### 13.1. Idea

Evaluate:
- Level change: did the outcome jump up/down around the rollout date?
- Slope change: did the post-rollout trend slope differ from pre-rollout?
- Seasonality/autocorrelation: does the time series exhibit structure requiring modeling?

### 13.2. Requires Many Time Points

One point before and one point after is not a valid ITS. Enough observations are needed to capture trends and variability; sampling frequency depends on metric and volume.

### 13.3. Concurrent Interventions

If a CI upgrade, policy change, and IDP rollout happen the same day, ITS cannot easily separate effects. Add event annotations, control series, or complementary contribution analysis.

### 13.4. Count/Rate Metrics

Deployment counts shift with team/service counts. Consider rates per eligible service/team or count-appropriate models while reporting raw volume too.

## 14. Staged Rollouts and Randomized Evaluation

### 14.1. Staged Rollouts

Deploy in cohorts:
- Wave 1: pilot teams.
- Wave 2: teams with similar service classes.
- Wave 3: remaining population.

If rollout order reflects readiness and capacity, timing is non-random; document why and avoid treating later waves as perfect controls.

### 14.2. Randomized Enablement

When feasible, randomly assign eligible teams to early vs. later rollout. This reduces selection bias, though it is not always feasible or ethical for essential capabilities.

### 14.3. Unit of Randomization

If developers on the same team share templates, docs, and support, randomize by team to reduce contamination. If a feature affects only personal UI, user-level may fit better.

### 14.4. Intention-to-Treat vs. Actual Use

- **Intention-to-treat:** analyze by assigned/invited group regardless of whether everyone adopted.
- **Per-protocol/actual-use:** analyze teams that actually used it per criteria.

Intention-to-treat preserves randomization benefits; actual-use is more prone to selection bias. Report both when appropriate and state which question each answers.

### 14.5. Do Not Hold Back Controls When Risk Exists

Never delay security fixes or essential capabilities just to run an experiment. Use short staged rollouts, stepped-wedge designs, or observational evaluations with guardrails.

## 15. Contribution Analysis: When Causal Effects Cannot Be Proven

In platform engineering, multiple changes occur concurrently and clean control groups are often absent. In such cases, evaluate **contribution** by checking the mechanism chain across multiple evidence sources.

### 15.1. Steps

1. Write the theory of change and assumptions.
2. Identify which outcomes changed and by what magnitude.
3. Verify the IDP capability was used in the right population.
4. Verify workflow mechanisms actually shifted.
5. Examine alternative factors that could explain the outcomes.
6. Search for contradicting evidence/negative cases.
7. Assess contribution strength and confidence.
8. Document what cannot yet be attributed.

### 15.2. Evidence Chain

Example:
- Teams use golden path deployment.
- Pipeline configuration drift declines.
- Manual steps and deployment setup times decline.
- Change lead time for those services declines.
- Failure rate does not rise.
- Interviews confirm less manual pipeline editing.

This chain supports that the IDP contributed to the improvement. Yet if a CI runner upgrade occurred concurrently, the entire lead-time reduction cannot be claimed for the IDP.

### 15.3. Contribution Is Not Exclusive Attribution

You can conclude "the IDP shows evidence of contributing among adopting services" without saying "the IDP generated 100% of the improvement."

### 15.4. Record Contributions of Other Factors

Example:
- CI platform upgrade contributed to build duration.
- Review policy contributed to queue time.
- IDP templates reduced manual configuration.
- Team training aided adoption.
- Architecture migration reduced dependencies.

A strong impact narrative describes the ecosystem of changes rather than claiming sole credit.

## 16. Mediators: Checking Intermediate Mechanisms

Mediators sit on the pathway between the IDP and delivery outcomes.

Examples:
- IDP adoption → fewer manual provisions → shorter time-to-environment → change lead time may decline.
- Golden path → pipeline standardization → fewer config errors → fewer deployment failures.
- Catalog ownership → accurate routing → faster support resolution.

### 16.1. Why Measure Mediators?

If delivery outcomes do not move, it may be because:
- The capability was not adopted.
- Workflows did not change.
- Mediators shifted, yet too slightly to move the final outcome.
- Other factors masked the outcome.
- Metrics lack sensitivity or the window is too short.

### 16.2. Do Not Mechanically Adjust for Mediators

If the goal is estimating the IDP's total effect, adjusting for post-treatment mediators strips out the effect flowing through them. Mediation analysis can be run separately under appropriate assumptions and designs.

### 16.3. Mediators Are Not Final Outcomes

Fewer manual steps show workflow change; they do not automatically prove business value increased. Link them to task completion, delivery, and quality.

## 17. Spillover and Network Effects

An IDP does not affect only enabled teams:
- Platform engineers improve shared templates.
- Adopter teams share docs/workarounds with control teams.
- Shared CI runner upgrades affect every team.
- Service catalog metadata gets cleaned up organization-wide.
- Developers switch teams and carry new workflows with them.

### 17.1. Spillover Contaminates Controls

If control teams adopt templates shared by adopters, the treatment/control gap shrinks. Document shared dependencies and contamination.

### 17.2. Interference Across Teams

One team's outcomes may depend on another team's adoption—for example via shared platform queues or service dependencies. Standard independence assumptions then break down.

### 17.3. Evaluate Across Multiple Grains

Measure:
- Team-level direct effects.
- Service-level exposure.
- Organization-wide shared platform effects.
- Network/spillover signals.

Do not add effects across different grains into one number without modeling.

## 18. DORA and Delivery Metrics: Use in Context

Common delivery metrics can support evaluation, provided they never become team rankings.

| Metric family | Question | Notes when used with an IDP |
| --- | --- | --- |
| Deployment frequency | How often do teams ship changes to production? | Depends on service type, batch size, and release policy |
| Change lead time | How long from code milestone to production? | Requires consistent start/end definitions |
| Change failure rate | How many changes cause failures per contract? | Define failures, denominators, and attribution |
| Failed deployment recovery time | How long to recover from a failed deployment? | Do not conflate with all incident MTTR |
| Reliability/SLO | How well do services meet reliability objectives? | Segment by service criticality and user impact |
| Rework/defects | How much work had to be redone? | Separate escaped defects from planned changes |
| Developer experience | Can developers complete tasks easily? | Combine task success and feedback |

### 18.1. Do Not Enforce Uniform Targets Across Teams

Batch services, internal APIs, mobile backends, and stateful systems have different release cadences. Compliance-heavy teams follow different approval paths from internal tooling teams.

### 18.2. Do Not Optimize a Single Metric

Higher deployment frequency might reflect smaller batch sizes—or meaningless deploys. Shorter lead times might reflect skipped reviews. Use balanced metrics.

### 18.3. Reliability Is Both Guardrail and Outcome

If the IDP speeds releases while incidents climb, overall impact cannot be called positive without assessing severity, recovery, and user impact.

### 18.4. Metric Definitions Must Be Versioned

Definitions for change failure, recovery time, and lead time require owners, sources, event semantics, and effective dates. Changing measurement rules creates series breaks.

## 19. Analyzing by Capability and Adoption Depth

Do not evaluate the IDP as one uniform treatment if the platform offers multiple capabilities.

### 19.1. Capability-Specific Evaluation

| Capability | Closest mediator | Potentially related delivery outcome |
| --- | --- | --- |
| Service template | Lower scaffold/rework time | Time to first change, setup lead time |
| Self-service provisioning | Lower TTU and manual steps | Environment wait, change lead time |
| Golden path CI/CD | Pipeline consistency, fewer retries | Change lead time, deployment reliability |
| Service catalog | Faster ownership resolution | Support resolution, incident routing |
| Policy-as-code | Earlier policy feedback, complete evidence | Approval wait, compliance/quality |
| Observability onboarding | Higher telemetry coverage | Detection/diagnosis/recovery |
| Rollback workflow | Faster recovery operations | Failed deployment recovery |

These links are hypotheses to test, not automatic causal claims.

### 19.2. Adoption Depth

Compare available, enabled, tried, adopted, and embedded. A team that tried once is not equivalent to a team using the golden path for most eligible journeys.

### 19.3. Dose-Response

If outcomes improve with adoption intensity, that is supportive evidence—yet mature teams may simply adopt more heavily. Check baselines and selection.

### 19.4. Capability Interactions

Templates and CI/CD golden paths can reinforce each other. Evaluating capabilities purely in isolation misses interactions; record combinations/versions in the exposure model.

## 20. Guardrails: Ensuring Speed Never Trades Off Quality

An impact review should check:
- Change failure rate.
- Production incidents by severity.
- Recovery time.
- SLO attainment/error budgets.
- Security findings and policy violations.
- Unauthorized access.
- Change review/evidence completeness.
- Rollback correctness.
- False-ready/false-success.
- Data integrity and compliance exceptions.
- Developer satisfaction/trust.

### 20.1. Guardrails Are Not Secondary Metrics

If flow metrics improve while guardrails breach thresholds, investigate before expanding rollout.

### 20.2. Pick Guardrails by Mechanism

Golden path deployment tracks artifact provenance, policy checks, and rollout health. Provisioning tracks access correctness, quotas, and data safety. Catalog tracks owner freshness and routing accuracy.

### 20.3. Not Every Policy Block Is Bad

A valid policy block prevents risk. Measure clarity, time-to-resolution, and false denials separately; never lower blocks by relaxing policies unchecked.

## 21. Qualitative Triangulation and Contribution Narratives

Pair telemetry with interviews/observation to verify mechanisms:
- Are developers actually using the golden path?
- Do they still edit generated outputs manually?
- Which manual steps disappeared vs. shifted to other teams?
- Are statuses trusted?
- Did support demand drop due to better self-service or hard-to-find help channels?
- Which teams did not benefit and why?

### 21.1. Evidence Matrix

| Claim | Quantitative evidence | Qualitative evidence | Alternative explanation |
| --- | --- | --- | --- |
| Templates cut setup work | Setup duration/rework fell | Developers copy old repos less | New teams built simpler services |
| Provisioning cuts wait | TTU/queue p90 fell | Interviews confirm fewer tickets | Provider capacity just expanded |
| Golden path improves reliability | Failure rate/rollback trends | Operators see less config drift | Monitoring/release policies changed |
| Catalog improves ownership | Time-to-owner/support routing | Developers find owners faster | Ownership cleanup campaign |

### 21.2. Seek Negative Cases

Examples:
- High-adoption teams whose lead time did not drop.
- Teams skipping the portal yet delivering better via API.
- Teams with fast TTU yet rising change failures.
- Low-adoption capabilities with satisfied users.
- Control teams benefiting from shared platform changes.

Negative cases refine the theory of change.

### 21.3. Contribution Narrative

A narrative can say:
"Among API services using templates and golden path deployment, setup rework and pipeline-related support contacts dropped. Delivery lead time also declined over the same period. A concurrent CI runner upgrade likely contributed to build times. Evidence from journey traces and interviews shows the IDP removed repetitive configuration steps; thus, evidence supports that the IDP contributed to workflow improvements, though the full lead-time reduction cannot be attributed solely to the IDP."

## 22. Data Quality and Causal Validity

Bad metrics create false causal stories.

### 22.1. Check Exposure

- Did teams/services actually use the capability?
- Are adoption timestamps accurate?
- Were bots/automation miscounted?
- Were treatment groups classified using future behavior?
- Did shared capabilities create spillover?

### 22.2. Check Outcomes

- Are metric contracts stable?
- Are event sources authoritative?
- Did denominators change?
- Are team/service mappings effective-dated?
- Were failed/pending/unknown cases dropped?
- Did workload mix change?

### 22.3. Check Comparisons

- Were baseline trends similar?
- Is sample size adequate?
- Do populations overlap?
- Did the control group receive shared changes?
- Are exclusions disclosed?
- Is there survivorship/selection bias?

### 22.4. Robustness Checks

Try:
- Alternate time windows.
- Alternate outcome definitions.
- Excluding major incident periods (and disclosing it).
- Service-class stratification.
- Placebo rollout dates.
- Sensitivity to unmatched teams.
- Different adoption thresholds.

Do not report only favorable checks; pre-specify key robustness checks.

## 23. Statistical Uncertainty and Practical Significance

Every estimated effect carries uncertainty.

### 23.1. Report Samples and Uncertainty

State:
- Number of teams/services/changes.
- Observation window.
- Appropriate median/percentiles or means.
- Confidence intervals/credible intervals if supported by the method.
- Missingness/censoring.
- Variance across teams.

### 23.2. Statistical Significance Is Not Business Value

A tiny improvement can yield a low p-value with huge samples yet mean little to developers. Conversely, a large improvement in a small group can matter operationally despite wide uncertainty.

### 23.3. Practical Thresholds

Pre-define meaningful change sizes:
- 15-minute reduction in provisioning wait.
- 20% reduction in manual interventions.
- Change failure not exceeding threshold.
- Higher share of new services using the golden path.
- Higher task success without rising policy bypasses.

Thresholds should reflect baselines and needs rather than arbitrary copying.

### 23.4. Avoid p-Hacking and Cherry-Picking

Do not test many metrics/windows and report only the best number. Pre-register primary and secondary outcomes; label exploratory findings clearly.

## 24. Impact Dashboards and Reviews

### 24.1. Exposure/Adoption

- Eligible team/service population.
- Enabled/adopted/embedded shares.
- Qualifying journey volume.
- Capability/template/platform versions.
- Adoption intensity.

### 24.2. Workflow Mechanisms

- Self-service completion.
- Manual interventions/assisted journeys.
- Provisioning TTU.
- Queuing/approvals/rework.
- Pipeline configuration drift.
- Support demand.

### 24.3. Delivery Outcomes

- Change lead time.
- Deployment frequency.
- Change failure/recovery.
- Throughput/WIP.
- SLOs/reliability.
- Service-class breakdowns.

### 24.4. Guardrails

- Security/policy.
- Incident severity.
- Access correctness.
- Artifact integrity.
- Verification coverage.
- Developer satisfaction.
- Data quality.

### 24.5. Attribution Context

- Rollout dates.
- CI/toolchain changes.
- Policy/review changes.
- Team/staffing changes.
- Migrations/reorgs.
- Incident/release calendars.
- Research themes and confidence.

### 24.6. Example Impact Summary

| Dimension | Before | After | Reading with evidence |
| --- | ---: | ---: | --- |
| Golden-path coverage | 30% | 65% | Exposure increased |
| Manual provisioning rate | 38% | 17% | Workflow changed |
| Environment TTU p90 | 50 min | 28 min | Close to IDP mechanism |
| Change lead time median | 4.2 days | 3.4 days | Delivery outcome improved |
| Deployment frequency | 1.8/week | 2.2/week | Throughput increased |
| Change failure rate | 10% | 10.5% | Guardrail slightly worsened |
| Recovery time p90 | 65 min | 60 min | Slight improvement |
| Security policy bypass | 0 | 0 | Guardrail held steady |

Illustrative numbers. The table shows adoption and workflow metrics moving alongside delivery outcomes; quantifying attribution still requires comparisons/counterfactuals and checking confounders.

## 25. Writing an Impact Report: Claims, Evidence, and Limitations

A concise impact report should include:

1. **Question:** what decision needs support?
2. **Intervention:** capability/version/rollout.
3. **Population/exposure:** who actually used it and to what extent?
4. **Theory of change:** expected mechanism.
5. **Baseline/comparison:** before, after, and counterfactual.
6. **Outcome:** what changes were observed?
7. **Mechanism evidence:** did workflows/mediators shift?
8. **Guardrails:** how did quality/security/reliability fare?
9. **Alternative explanations:** what else could have contributed?
10. **Confidence/limitations:** what can and cannot yet be concluded?
11. **Decision:** expand, adjust, hold, or research further?
12. **Next measurement:** what and when?

### 25.1. Calibrating Claim Strength

| Claim level | Phrasing |
| --- | --- |
| Descriptive | "Lead time dropped post-rollout in the observed group." |
| Associational | "High-adoption teams had lower lead times during the period." |
| Contribution | "Evidence indicates the IDP helped reduce manual setup and queuing." |
| Quasi-causal | "DiD estimates suggest the rollout group improved further relative to control under parallel trends assumptions." |
| Causal | Use only when design/assumptions rigorously support causal inference |

### 25.2. State Limitations Clearly

Examples:
- Pilot teams were chosen for high maturity.
- A CI upgrade occurred concurrently.
- The control group received shared template changes.
- Pre-rollout event history was missing.
- Small sample size in stateful service classes.
- Outcome window was too short for recovery metrics.

### 25.3. Do Not Overclaim ROI

Shaving 10 minutes off provisioning does not automatically equal 10 minutes of developer productivity saved if developers still wait on other dependencies. Estimating capacity/cost requires effort data, counterfactuals, and transparent assumptions.

## 26. Lab Exercise: Evaluating IDP Impact at Rental App

**Context:** Rental App rolled out golden path service creation and deployment to 12 teams in Q1; 12 similar teams did not roll out in the same period. Data covers 8 weeks before and 8 weeks after. Simultaneously, the organization upgraded CI runners for all teams and changed code review workflows in several teams.

Illustrative data:

| Metric | 12 rollout teams before | 12 rollout teams after | 12 comparison teams before | 12 comparison teams after |
| --- | ---: | ---: | ---: | ---: |
| Change lead time median | 5.0 days | 3.8 days | 4.8 days | 4.2 days |
| Deployment frequency | 1.5/week | 2.2/week | 1.6/week | 1.9/week |
| Change failure rate | 9% | 9.5% | 8.5% | 8.7% |
| Manual setup rate | 40% | 15% | 38% | 32% |
| Environment TTU p90 | 48 min | 27 min | 46 min | 40 min |

### 26.1. Task A — Theory of Change and Exposure

1. Write the capability → adoption → workflow → delivery outcome chain.
2. Define the treatment date.
3. Distinguish enabled, tried, adopted, and embedded.
4. Select appropriate units of analysis for lead time and deployment frequency.
5. Identify the closest mediators.

### 26.2. Task B — Compute Descriptive DiD

1. Compute lead time changes for treatment and comparison.
2. Compute DiD for lead time.
3. Compute deployment frequency changes and DiD.
4. Compute manual setup rate changes and DiD.
5. Explain why this remains an assumption-dependent estimate.
6. Check pre-trends before concluding.

### 26.3. Task C — Confounders and Guardrails

1. How does the CI runner upgrade affect results?
2. What bias does the code review policy change in some teams introduce?
3. How should the slight uptick in change failure rate be handled?
4. Were rollout teams picked for high maturity?
5. Do shared templates create spillover to comparison teams?
6. Pick additional data to collect.

### 26.4. Task D — Contribution Narrative

1. Write a claim at the appropriate contribution level.
2. Pair telemetry with interviews/observation.
3. State at least three alternative explanations.
4. Pick a decision: expand, adjust, or study further.
5. Identify primary outcomes and guardrails for the next wave.

### 26.5. Reference Solutions

- Lead time treatment: 3.8 - 5.0 = **-1.2 days**.
- Lead time comparison: 4.2 - 4.8 = **-0.6 days**.
- DiD lead time: -1.2 - (-0.6) = **-0.6 days**.
- Deployment frequency treatment: +0.7/week; comparison: +0.3/week; descriptive DiD: **+0.4 deployments/week**.
- Manual setup rate treatment: -25 percentage points; comparison: -6 percentage points; descriptive DiD: **-19 percentage points**.
- Environment TTU p90 treatment: -21 min; comparison: -6 min; difference in changes: **-15 minutes**.

These are illustrative DiD calculations. Check parallel trends, team/service composition, treatment timing, CI runner effects, and code review changes. The 0.5-percentage-point change failure uptick in treatment requires checking confidence intervals, severity, sample sizes, and guardrail thresholds; one cannot conclude firmly from two raw rates alone.

Appropriate narrative: "Across the 12 rollout teams, golden path adoption coincided with declines in manual setup and environment TTU. Differences in changes relative to the comparison group suggest the IDP likely contributed to workflow and lead-time improvements. The CI runner upgrade affected both groups, while code review policy changes in some teams limit isolating effects cleanly. Pre-trends, service mix, and failure outcomes should be verified before claiming causal impact or rolling out universally."

## 27. Self-Check Questions

**Question 1.** Is the number of templates released delivery impact?  
**Answer:** No. That is output.

**Question 2.** Does high adoption prove better delivery?  
**Answer:** No. Workflows and outcomes must be checked.

**Question 3.** Why is a theory of change needed?  
**Answer:** To state the mechanism from capability to outcome and identify evidence for each link.

**Question 4.** Is before/after sufficient to prove a causal effect?  
**Answer:** No. Confounders and concurrent changes may exist.

**Question 5.** What is a counterfactual?  
**Answer:** The hypothetical outcome had the intervention not occurred.

**Question 6.** What bias can self-selected pilot teams introduce?  
**Answer:** Selection bias; mature/motivated teams may already perform better.

**Question 7.** How does a confounder differ from a mediator?  
**Answer:** A confounder influences both treatment and outcome; a mediator lies on the causal path from treatment to outcome.

**Question 8.** Why avoid mechanically adjusting for mediators?  
**Answer:** It can strip away part of the total effect you want to measure.

**Question 9.** What key assumption does DiD rest on?  
**Answer:** Parallel trends in the absence of treatment.

**Question 10.** Does one pre-period prove the DiD assumption?  
**Answer:** No. Multiple pre-treatment observations are needed, and limitations remain.

**Question 11.** What does ITS require?  
**Answer:** Many time points before and after the intervention, alongside checks for seasonality/concurrent changes.

**Question 12.** Why might a staged rollout not be random?  
**Answer:** Ready or mature teams are often selected first.

**Question 13.** How does intention-to-treat differ from actual-use analysis?  
**Answer:** One follows assigned groups; the other follows actual usage, which is more prone to selection bias.

**Question 14.** What does spillover do to a control group?  
**Answer:** Controls may receive indirect benefits, shrinking the treatment/control difference.

**Question 15.** Is rising deployment frequency always good?  
**Answer:** No. Inspect change failure, recovery, and quality.

**Question 16.** What does change lead time need defined?  
**Answer:** Start/end events, grain, population, and observation window.

**Question 17.** Is contribution the same as exclusive causal attribution?  
**Answer:** No. Contribution describes evidence that the IDP helped produce the outcome.

**Question 18.** Why seek negative cases?  
**Answer:** To challenge the theory of change and uncover exceptions.

**Question 19.** Should TTU reductions be directly converted to productivity saved?  
**Answer:** Not without knowing active effort, downstream waits, and explicit assumptions.

**Question 20.** What must an impact report include besides outcome numbers?  
**Answer:** Exposure, baseline/comparison, mechanisms, confounders, guardrails, confidence, and limitations.

## 28. Checklist for Evaluating IDP Impact

- [ ] Outcomes, outputs, adoption, and impact are distinguished.
- [ ] Theory of change states concrete mechanisms and assumptions.
- [ ] Primary outcomes align with capabilities and software delivery.
- [ ] Flow, stability, DX, and guardrails are viewed together.
- [ ] Exposure/treatment has definitions, timestamps, and grain.
- [ ] Available/enabled/tried/adopted/embedded are distinguished.
- [ ] Baselines and post-periods span enough observation cycles.
- [ ] Metric contracts and denominators are consistent.
- [ ] Comparison groups/counterfactuals have stated rationales.
- [ ] Team maturity, architecture, staffing, policies, and toolchain changes are recorded.
- [ ] Confounders, mediators, and selection bias are distinguished.
- [ ] Before/after is not interpreted as causal proof.
- [ ] Matching includes balance checks and avoids post-treatment mediators.
- [ ] DiD includes pre-trend diagnostics and assumptions.
- [ ] ITS has enough time points and event annotations.
- [ ] Staged/randomized rollouts record units, contamination, and treatment timing.
- [ ] Spillover/shared platform changes are examined.
- [ ] Delivery metrics have service/team grains and clear definitions.
- [ ] Quality, reliability, security, and compliance guardrails are preserved.
- [ ] Quantitative evidence is triangulated with interviews/observation.
- [ ] Negative cases and alternative explanations are documented.
- [ ] Uncertainty, sample sizes, and practical significance are reported.
- [ ] Claims match evidence strength: descriptive, associational, contribution, or causal.
- [ ] Impact reports state limitations, decisions, and next measurements.
- [ ] Privacy and purpose limitation are respected.
- [ ] Metrics are not used to rank individuals/teams out of context.
- [ ] STEP 4/readback does not equate to executed impact evaluation or academic QA.

## 29. Summary

**Evaluating software delivery impact without attributing every change to the IDP** requires linking platform capabilities to adoption, workflow changes, and delivery outcomes. A theory of change defines the mechanism; an exposure model shows who actually used the capability; baselines and counterfactuals estimate what would have occurred without intervention. Confounders such as team maturity, CI upgrades, staffing, policies, architecture, and workload mix must be tracked.

Before/after is useful for description yet weak for causal attribution. Matched cohorts, difference-in-differences, interrupted time series, staged rollouts, or randomized evaluations strengthen confidence when assumptions hold. When strong counterfactuals are unavailable, contribution analysis combining telemetry, workflow evidence, and qualitative research enables honest attribution.

Never optimize deployment frequency or lead time in isolation. Read them alongside change failure, recovery, SLOs, security, policy correctness, and developer experience. Meaningful results show that capabilities are used, workflows actually changed, outcomes improved, and guardrails held—while transparently disclosing other factors, uncertainty, and what cannot yet be concluded.

When an IDP team manages metric contracts, rollout exposure, comparison cohorts, research evidence, and verifiable impact narratives, **the Internal Developer Platform becomes an internal product able to demonstrate its contribution to software delivery with contextualized evidence rather than taking credit for everything that happens after launch day**.
