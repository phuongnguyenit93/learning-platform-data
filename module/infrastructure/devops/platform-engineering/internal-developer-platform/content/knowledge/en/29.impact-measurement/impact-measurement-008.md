# Establishing Baselines and Comparing Comparable Case Groups

An organization wants to know whether its Internal Developer Platform (IDP) helps developers create and deploy services faster. The current dashboard shows Team A has a median change lead time of 2 days, while Team B is at 5 days. Team A adopted the golden path last quarter; Team B just started a pilot. Simply comparing the two numbers might suggest Team A benefited from the IDP. Yet Team A runs stateless services with few dependencies and has operated CI/CD for years; Team B manages databases and stateful workloads with strict approval and data controls. The two teams did not start from equal conditions.

Impact evaluation requires a trustworthy baseline and sufficiently comparable cases to compare against. A baseline establishes the state prior to change under a fixed definition. A comparison group helps estimate the trend that would have occurred had the evaluated group not received the capability. Case matching prevents comparing fundamentally different journeys—such as a production database against a development service scaffold. When perfect equivalents cannot be found, stratify, standardize, or model differences and disclose limitations.

This lesson guides **establishing baselines and comparing comparable case groups** for an Internal Developer Platform. It covers evaluation questions, units of analysis, metric contracts, baselines, data collection, case-mix, matching dimensions, cohort construction, analysis, sensitivity checks, and impact reports. The focus is data quality and comparison fairness rather than applying a complex statistical method to every situation.

An **Internal Developer Platform** is an internal product that helps developers create services, provision resources, and deploy through standardized paths. The **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module explores the service catalog, templates, self-service APIs, guardrails, platform operations, and measuring developer experience. This lesson belongs to the **Impact Measurement** chapter, helping establish baselines and compare comparable cases to evaluate platform effectiveness in context.

The schemas, queries, figures, and methods in this lesson are examples. Pick grains, observation windows, dimensions, and analytical methods based on your capability, real data, and organizational rollout design.

> **Principle:** Compare cases with similar opportunities, identical outcome definitions, and comparable contexts. Record baselines pre-intervention, keep pending/failed cases, check data quality, and explain remaining differences. Matching makes comparisons fairer across measured dimensions; it does not turn observational data into a randomized experiment.

## 1. Learning Objectives

After this lesson, you can:

1. Define appropriate evaluation questions and units of analysis.
2. Establish metric contracts and data dictionaries before collecting baselines.
3. Determine eligible populations, opportunities, and observation windows.
4. Distinguish baselines, benchmarks, comparison groups, and counterfactuals.
5. Build baselines representative of normal operational variation.
6. Design event/data models linking capabilities, journeys, outcomes, and contexts.
7. Verify data completeness, correctness, timeliness, and consistency.
8. Identify case-mix dimensions influencing outcomes.
9. Construct comparable case groups via stratification, exact/coarsened matching, or propensity scores where appropriate.
10. Choose matching units and handle multiple journeys within teams/services.
11. Avoid matching on mediators or post-treatment variables.
12. Analyze paired cases, cohorts, and standardized outcomes.
13. Interpret medians, percentiles, rates, distributions, and uncertainty.
14. Recognize Simpson's paradox, selection bias, survivorship bias, missingness, and spillover.
15. Perform sensitivity checks and state limitations.
16. Write impact reports including baselines, comparisons, assumptions, and confidence.
17. Establish governance so baselines and comparisons are reproducible.

## 2. Baselines, Benchmarks, and Comparison Groups

These concepts relate but differ.

| Concept | Meaning | Example |
| --- | --- | --- |
| Baseline | Pre-change measurement under a defined metric contract | 8 weeks of TTU prior to provisioning API rollout |
| Benchmark | Reference point for relative comparison | Internal target or similar service class |
| Comparison group | Group observed concurrently without the corresponding treatment | Teams not yet rolled out to the golden path |
| Matched cases | Journeys/services/teams sharing similar baseline traits | Two database requests with the same tier, environment, and region |
| Counterfactual | Hypothetical outcome had treatment not occurred | Lead time rollout teams would have seen without the IDP |

### 2.1. A Baseline Is Not Just One Number

A solid baseline describes:
- Distribution and trend.
- Population and denominator.
- Capability/service class.
- Team maturity and workload mix.
- Seasonality and incident periods.
- Data quality and missingness.
- Metric definition/version.

A 20-minute median means little without knowing which requests, which environment, and how many remained incomplete.

### 2.2. Benchmarks Are Not Automatic Targets

Different service classes have different baselines. External benchmarks or other teams are only helpful when definitions and contexts align. Never turn a reference figure into a commitment without validation.

### 2.3. Comparison Groups Are Rarely Perfect Controls

Non-rollout groups may still receive shared platform improvements, CI upgrades, or docs shared by adopters. Document indirect exposure and spillover.

### 2.4. Matched Cases Differ from Matched Teams

You can compare equivalent database requests across multiple teams, or pair teams with similar baselines. Pick the grain matching the question and where treatment acts.

## 3. Starting from the Evaluation Question

A strong question clearly states:

- **Intervention:** which IDP capability changed?
- **Population:** who/which services/which journeys are eligible?
- **Outcome:** what needs to improve?
- **Comparison:** compared to what period or group?
- **Context:** what differences could affect outcomes?
- **Decision:** what decision will results inform?

Example:

"For standard-tier development database requests in region A, does using the self-service provisioning API reduce request-to-usable p90 and manual interventions compared to equivalent requests handled via the ticket workflow over the same period?"

This question is sharper than "does the IDP make everything faster?" because it specifies capability, case class, outcomes, and comparison path.

### 3.1. Distinguish Descriptive and Evaluative Questions

- Descriptive: what is the current baseline TTU of database requests?
- Comparative: are IDP requests faster than ticket requests within equivalent groups?
- Evaluative: post-rollout, how did workflows and outcomes change relative to the comparison group?
- Diagnostic: which stage explains most of the difference?
- Decision: is there enough evidence to expand the capability?

### 3.2. Pick One Primary Outcome

For instance, primary outcome is request-to-usable p90. Diagnostic metrics include queue wait, access binding, retries, and manual assistance. Choose beforehand to avoid picking whichever metric looks best after seeing data.

### 3.3. Pick Outcomes Close to the Mechanism

For a template generator, setup time/rework sits closer to the mechanism than business revenue. For catalog ownership, time-to-owner/support routing sits closer than deployment frequency. Never force every capability to prove direct impact on production lead time.

## 4. Choosing the Unit of Analysis

Grain dictates how you count, match, and interpret.

| Unit | Use when | Risk if chosen poorly |
| --- | --- | --- |
| Request/journey | Measuring request-to-usable or manual steps | Requests within the same team are not independent |
| Service/component | Measuring adoption, deployment, or reliability by service | New/legacy services differ in lifecycle |
| Change/deployment | Measuring lead time, deploy frequency, failures | One service has many changes and varying cadences |
| Team | Measuring team rollout/adoption/workflow change | Team size and composition shift |
| Developer | Measuring onboarding/task experience | Privacy, repeated measures, and varying opportunities |
| Team-week/service-week | Tracking time series | Aggregation hides internal distributions |

### 4.1. Units Must Match Treatment

If templates roll out to whole teams, team may be the treatment assignment unit. Outcomes can remain at request/service level, while analysis must account for clustering within teams.

### 4.2. Units Must Match Outcomes

- TTU: request/journey.
- Change lead time: change.
- Deployment frequency: service/team within a window.
- Team adoption: team with qualifying use.
- First service: eligible member or first-service journey.

Never use deployment counts as the denominator for request TTU.

### 4.3. Repeated Measures

One team submitting 100 requests is not 100 independent teams. Observations within a team share processes, owners, tooling, and workloads. Cluster/aggregate appropriately; do not inflate sample size by treating every row as independent.

### 4.4. Grain and IDs Belong in the Data Dictionary

Every fact table must document what one row represents, which key is unique, whether multiple attempts exist, and how deduplication works.

## 5. Defining the Metric Contract Before the Baseline

A metric contract should include:

| Component | Example |
| --- | --- |
| Metric name | Database request-to-usable duration |
| Purpose | Measure time developers wait for a usable database |
| Grain | One valid database request journey |
| Start event | `request.accepted` |
| End event | `capability.usable` after connection verification |
| Eligible population | Standard development database requests |
| Unit | Seconds/minutes |
| Aggregation | p50, p90, completed count, pending age |
| Exclusions | Duplicates/idempotent replays per published rule |
| Treatment of states | Pending, denied, failed, cancelled kept separate |
| Dimensions | Tier, region, team maturity, platform version |
| Source of truth | IDP orchestrator + verifier |
| Version/effective date | `database-usable-v2` from effective date |

### 5.1. Keep Semantics Stable

If the start event shifts from `request accepted` to `first UI click`, the old baseline no longer shares the same meaning. Version the metric and annotate the series break.

### 5.2. Denominators Must Be Pre-Defined

Do not alter eligible populations after viewing results. Any new exclusion requires recording the reason, excluded count, and sensitivity analysis.

### 5.3. Separate Outcome States

Completed, pending, blocked, denied, failed, cancelled, abandoned, and unknown should not be collapsed. Some states lack complete durations; still display counts/ages.

### 5.4. Define Success by Domain Contracts

HTTP 202 from an API or provider Ready can be intermediate states. Pick end events representing usable capability per contract.

## 6. Defining Eligible Populations and Opportunities

A comparison is fair only when both groups have comparable opportunities to produce the outcome.

### 6.1. Eligibility

An eligible database opportunity might require:
- Team has permission to use the database capability.
- Request belongs to a supported tier.
- Environment is development.
- Region/provider is in scope.
- Request passes schema validation.
- Need arose during the observation window.

### 6.2. No Opportunity Is Not Non-Adoption

A team creating no database requests this month is not rejecting IDP database provisioning. They had no opportunity to choose.

### 6.3. Eligibility Snapshots

Capture at opportunity time:
- Team/service owner.
- Persona/role.
- Service class.
- Environment/risk.
- Capability availability.
- Policy applicability.
- Approved alternatives.
- Platform version.

Never apply current status backward to infer historical eligibility.

### 6.4. Eligibility Differs from Treatment

A team can be eligible without enabling the capability. A request can be eligible yet take an alternative path. Eligibility defines the population; treatment/exposure defines the intervention received.

## 7. Choosing a Baseline Window

### 7.1. Grounded in Frequency and Variability

| Metric/capability | Reference window approach |
| --- | --- |
| API latency/high-volume requests | Several weeks covering normal load and daily patterns |
| Service creation | Several months if opportunities are sparse |
| Deployment frequency | Multiple release cycles |
| Incidents/recovery | Longer due to rarity and varying severity |
| Onboarding | Cohorts with fully matured observation windows |
| Quarterly adoption | Multiple cohorts or equivalent quarters |

These are guidelines, not rigid rules. Choose based on volume, seasonality, and lifecycles.

### 7.2. Cover Operational Cycles

Baselines should cover typical workdays, release cadences, change windows, and normal workloads. For metrics sensitive to day-of-week/weekly cycles, a single week is rarely sufficient.

### 7.3. Annotate Exceptional Periods

Major incidents, release freezes, migrations, audits, holidays, or provider outages skew baselines. Never drop them silently; annotate them and report analyses with and without those periods if needed.

### 7.4. Rolling vs. Fixed Baselines

- Fixed baseline: fixed pre-intervention window, convenient for comparisons.
- Rolling baseline: moving window, useful for operational monitoring.
- Historical seasonal baseline: compared to equivalent season/cycle when seasonality is strong.

Do not continuously shift the baseline during an impact evaluation if doing so erases the initial reference point.

## 8. Collecting the Baseline: Sources and Events

A baseline may draw data from multiple systems:

| Domain | Example source | Needed data |
| --- | --- | --- |
| IDP | Portal/API/orchestrator | Requests, capabilities, journeys, statuses |
| SCM | Git provider | Commits, PRs, merges, repositories |
| CI | Pipeline engine | Queues, builds, checks, artifacts |
| CD/GitOps | Deployment controller | Releases, rollouts, observed revisions |
| Runtime | Health/observability | Health, SLOs, incidents |
| Resource provider | Cloud/Kubernetes/database | Provisioning lifecycle |
| IAM | Identity/access service | Grants, bindings, verification |
| Catalog | Service catalog | Owners, service classes, metadata |
| Support | Ticketing/intake | Cases, reasons, resolutions |
| Policy | Policy engine/registry | Scopes, decisions, versions |

### 8.1. Correlation IDs

Link `requestId`, `journeyId`, `operationId`, `componentId`, `changeId`, and `deploymentId` explicitly. Do not join solely on service names or nearby timestamps when stable IDs exist.

### 8.2. occurredAt vs. ingestedAt

Store both when the event happened and when analytics ingested it. Late events should not inflate duration when source timestamps are trustworthy.

### 8.3. Source of Truth

Identify the authoritative system per event. Portal clicks show intent; providers/controllers/verifiers confirm resource states.

### 8.4. Historical Backfills

When backfilling from SCM/CI/provider logs, record source, mapping rules, coverage, and confidence. Never blend inferred historical events with fully instrumented events without marking them.

## 9. Data Dictionaries and Canonical Dimensions

A data dictionary keeps teams speaking the same language.

| Field | Meaning | Rule |
| --- | --- | --- |
| `journey_id` | Unique workflow ID | Immutable across retries |
| `request_id` | Canonical request ID | Idempotency-aware |
| `team_id` | Beneficiary team at event time | Effective-dated |
| `service_id` | Related component/service | Stable canonical ID |
| `capability` | IDP capability | Controlled vocabulary |
| `service_class` | Workload archetype | Versioned taxonomy |
| `environment` | Dev/staging/prod | Canonical enum |
| `risk_class` | Risk/data classification | Policy-owned |
| `region` | Region/provider scope | Canonical code |
| `template_version` | Template used | Immutable version |
| `platform_version` | Release/capability version | Release registry |
| `policy_version` | Applicable policy | Effective-dated |
| `outcome` | Terminal/intermediate status | Controlled states |
| `start_at`/`end_at` | Metric bounds | UTC, contract-defined |

### 9.1. Canonical IDs

Team/service names change. Use stable IDs and keep historical mappings. Never join data solely by display name.

### 9.2. Taxonomy Versioning

Service class, risk class, capability, and outcome codes require owners/versions. When taxonomies change, supply mappings and record effective dates.

### 9.3. Missing Values

Distinguish:
- Unknown: undetermined.
- Not applicable: does not apply.
- Not recorded: source did not capture.
- Redacted: hidden by policy.
- Null by design: field does not belong to event.

Never collapse all of them into empty strings or arbitrary placeholders.

### 9.4. PII and Secret Hygiene

Never put secrets, tokens, connection strings, customer payloads, or unnecessary source code into analytical facts. Use pseudonymous identifiers when linkage is needed.

## 10. Checking Baseline Data Quality

Before analyzing, verify at least four dimensions:

### 10.1. Completeness

- Do completed journeys have start/end events?
- Do pending/failed journeys have statuses?
- Are team/service/capability dimensions populated?
- Are source references present?
- Does the opportunity denominator exist?
- Are policy/platform versions present?

### 10.2. Correctness

- Do events match semantics?
- Is timestamp ordering valid?
- Are IDs canonical?
- Are outcomes confirmed by authoritative sources?
- Are retries mistakenly counted as new requests?
- Are durations plausible?

### 10.3. Timeliness

- How long is event ingestion lag?
- Do dashboards show freshness timestamps?
- Are late events reconciled?
- Has the baseline window matured?

### 10.4. Consistency

- Do teams share the same definition for the same metric?
- Are timezones and units consistent?
- Are team mappings effective-dated?
- Are outcome codes uniform?
- Do denominators apply identical eligibility rules?

### 10.5. Quality Scores Do Not Replace Issue Logs

You can summarize completeness/validity, yet you must keep an error log detailing affected record counts, owners, and fixes. Never hide severe missingness behind one aggregate quality score.

## 11. Handling Missing, Late, and Anomalous Data

| Issue | Risk | Mitigation |
| --- | --- | --- |
| Missing start event | Duration unknown | Reconcile from source, never fabricate |
| Missing end event | Completed journey dropped | Reconcile authoritative state |
| Late ingestion | Wrong freshness/ordering | Use `occurredAt` and late-event correction |
| Duplicate events | Double counting | Deduplicate via event ID/idempotency key |
| Clock skew | Negative/wrong durations | Server time sync, source clock validation |
| Unknown outcome | Misclassification | Keep `unknown`, investigate |
| Right-censored journey | Completed-only bias | Report pending age/survival methods |
| Extreme duration | Real tail or bug | Inspect case, do not auto-delete |
| Missing dimension | Cannot match case | Missingness category/sensitivity |
| Taxonomy drift | Wrong group comparisons | Version/map effective-dated |

### 11.1. Do Not Auto-Drop Outliers

A 12-hour request could be a data bug or a genuinely awful experience. Verify by rule; report both raw and adjusted results if any exclusion applies.

### 11.2. Missingness May Not Be Random

Struggling teams may emit fewer events or drop out of workflows. Analyzing only complete records biases results toward easier journeys. Analyze missingness by team, outcome, and stage.

### 11.3. Reconciliation

Compare event counts to source systems; check for requests with resources lacking usable events, deployments with rollouts lacking health events, and support cases unlinked to journeys.

### 11.4. Freeze Baseline Datasets

Once a baseline is approved, save query/version, window, eligibility snapshot, and extract reference. Late corrections need an audit trail; never rewrite history silently.

## 12. Case-Mix: Why Cases Are Not Equivalent

Case-mix is the set of request/service/team traits affecting difficulty and outcomes.

For instance, two database requests can differ on:
- Development vs. production.
- Small vs. large tier.
- Single-zone vs. high availability.
- Region/provider.
- Data classification.
- Backup/restore requirements.
- Network topology.
- Approval path.
- Quota/capacity.
- Team maturity.
- Template/platform version.

If the IDP group consists mostly of dev-small while the comparison group is mostly production-HA, raw TTU comparisons are unfair.

### 12.1. Choose Dimensions Before Viewing Results

Use domain knowledge, policy, and baseline data to select variables affecting outcomes. Never pick dimensions just because they make results look better.

### 12.2. Avoid Over-Segmentation

Too many dimensions yield tiny cells, impede comparisons, and heighten disclosure risks. Pick the most influential factors; merge categories with clear rationale and maintain transparency.

### 12.3. Do Not Force Matches on Every Difference

The goal is balancing baseline factors linked to treatment/outcomes, not finding identical twins on every attribute. When cases differ too sharply, narrow scope or report lack of common support.

## 13. Distinguishing Confounders, Mediators, and Outcomes

| Variable type | Example in IDP evaluation | How to handle |
| --- | --- | --- |
| Baseline confounder | Pre-rollout team maturity | Can stratify/match/adjust |
| Treatment/exposure | Golden path enabled/used | Defines intervention group |
| Mediator | Manual setup fell post-adoption | Analyze mechanism; do not adjust blindly when estimating total effect |
| Outcome | Post-rollout change lead time | Result to evaluate |
| Guardrail | Change failures/security violations | Check trade-offs |
| Post-treatment variable | Training occurring post-rollout | Handle carefully as it may sit on causal path |

### 13.1. Use Baseline Characteristics

Prefer traits measured pre-treatment: service class, baseline volume, team maturity, region, prior performance.

### 13.2. Do Not Match on Consequences of Treatment

If the IDP cuts manual interventions, never match on post-rollout manual interventions in a total-effect analysis. That removes the mechanism being measured.

### 13.3. Classify Training by Timing

Pre-rollout training can be a confounder; training bundled as part of the intervention package can be a co-intervention/mediator. Document the treatment definition clearly.

## 14. Building Comparable Case Groups via Stratification

Stratification splits data into strata with similar case-mix and compares within each stratum.

Example stratum:
- Capability = database provisioning.
- Environment = development.
- Tier = standard.
- Region = region-a.
- Risk class = low.
- Team maturity = mature.
- Approval path = auto-approved.

### 14.1. Pros

- Easy to explain to product/platform owners.
- Needs no complex statistical models.
- Makes gaps in overlap visible.
- Preserves domain context.

### 14.2. Limitations

- Many dimensions shrink strata sizes.
- Residual imbalance can remain within strata.
- Does not handle continuous variables smoothly.
- May discard many unmatched observations.

### 14.3. Comparing Within Strata

Compute outcomes within each stratum, then aggregate with pre-defined weights—such as the distribution of the eligible target population. Never arbitrarily average stratum medians/percentiles.

### 14.4. When to Use

Use when key dimensions are few, populations are large enough, and domain rules are clear. For small samples, prefer a few meaningful strata over hundreds of sparse cells.

## 15. Exact and Coarsened Exact Matching

### 15.1. Exact Matching

Pair cases sharing identical values across key categorical dimensions, e.g.:
- Same capability.
- Same environment.
- Same tier.
- Same region.
- Same approval class.

Exact matching is transparent, though many cases may find no partner.

### 15.2. Coarsened Exact Matching

Group continuous variables into meaningful bins before matching:
- Team size: 1–5, 6–15, 16–30.
- Prior lead time: under 2 days, 2–5 days, over 5 days.
- Request size: small/medium/large by quota class.

Define bins and rationales upfront. Never choose cut points after seeing treatment effects.

### 15.3. Paired Case Comparisons

Each treatment case pairs with one or more comparable comparison cases. Compare outcome differences within pairs or sets.

### 15.4. Do Not Force Matches Without Support

If production HA databases exist only in the treatment group, there is no common support against dev-small comparisons. Narrow the estimand/scope or describe separately; never force dissimilar matches just to fill pairs.

## 16. Propensity Score Matching: When to Use It?

A propensity score is the probability a unit receives treatment given observed baseline characteristics.

~~~text
Propensity score = P(Treatment = 1 | baseline characteristics)
~~~

Logistic regression or suitable models estimate the score, then units with close scores are matched/weighted.

### 16.1. Example Baseline Variables

- Pre-rollout team maturity.
- Service class.
- Prior deployment frequency.
- Prior change lead time.
- Team size.
- Region/provider.
- Prior platform usage.
- Baseline risk/approval class.

### 16.2. Exclude Post-Treatment Variables

Never include post-rollout TTU, post-rollout manual interventions, or post-treatment adoption outcomes in propensity scores for treatment assignment.

### 16.3. Matching Does Not Eliminate Unobserved Confounding

Propensity scores balance only measured and properly modeled variables. Unrecorded leadership, motivation, engineering skill, or product pressure can still cause bias.

### 16.4. Check Balance Post-Matching

Report standardized mean differences or suitable balance diagnostics, not merely matched pair counts. Inspect common support and dropped observations.

### 16.5. Propensity Scores Are Optional

With small team counts, exact/stratified matching and case studies are more transparent. Complex models cannot rescue poor data.

## 17. Matching at Request, Service, or Team Level?

### 17.1. Request-Level Matching

Fits when outcomes are request-to-usable. Match capability, tier, environment, region, approval path, and request complexity. Account for clustering within teams/providers.

### 17.2. Service-Level Matching

Fits when outcomes are deployment frequency, lead time, or reliability. Match service class, criticality, architecture, age, workload, and release cadence.

### 17.3. Team-Level Matching

Fits when treatment rolls out by team and outcomes are team-level adoption/delivery. Match baseline maturity, size, performance, ownership, and toolchain.

### 17.4. Multilevel Data

One team owns multiple services; one service has multiple requests/deployments. Hierarchical/multilevel models or cluster-robust inference may be needed to capture nested structure.

### 17.5. Do Not Mix Grains

If matching at team level while outcomes sit at request level, explain how team assignments map to requests and how uncertainty accounts for team clusters.

## 18. Paired Case Comparisons and Standardized Outcomes

### 18.1. Paired Differences

For each matched pair:

\[
d_i = Y_{i,\text{IDP}} - Y_{i,\text{comparison}}
\]

Then summarize the difference distribution, appropriate medians/means, and uncertainty. For lower-is-better outcomes, negative values indicate improvement.

### 18.2. Standardized Rates

When strata differ in volume, standardize to a target case-mix:

\[
R_{\text{standardized}} = \sum_s w_s R_s
\]

Where \(R_s\) is the rate in stratum \(s\), \(w_s\) is the stratum weight in the target population, and weights sum to 1.

### 18.3. Choose Weights Upfront

Use the pre-rollout eligible population distribution or a defined reference population. If weights shift between periods, trends change from composition rather than performance.

### 18.4. Percentiles Do Not Aggregate Like Means

Never average stratum p90s to get a standardized p90. Instead:
- Compute percentiles on pooled matched observations if matching the estimand.
- Use weighted empirical distributions.
- Report percentiles per stratum.
- Use appropriate quantile models.

State the method and population explicitly.

### 18.5. Rates and Denominators

A 5% failure rate across 20 deployments carries much more uncertainty than 5% across 20,000. Always report numerator, denominator, and intervals where feasible.

## 19. Simpson's Paradox and Case-Mix Shifts

Simpson's paradox occurs when an aggregate trend reverses or differs from subgroup trends due to shifting composition.

Example:

| Service class | IDP group success | Comparison success |
| --- | ---: | ---: |
| Simple API | 90/100 = 90% | 18/20 = 90% |
| Stateful service | 18/20 = 90% | 72/100 = 72% |
| Overall | 108/120 = 90% | 90/120 = 75% |

Does the IDP group hold more stateful services here? The table shows IDP rates are at least as high in both strata, yet overall differences reflect mix. Compute weights carefully and avoid interpreting pooled rates when case-mix differs.

A reversal example:

| Service class | IDP success | Comparison success |
| --- | ---: | ---: |
| Simple API | 18/20 = 90% | 90/100 = 90% |
| Stateful service | 72/100 = 72% | 18/20 = 90% |
| Overall | 90/120 = 75% | 108/120 = 90% |

Within strata, both approaches tie on simple APIs and differ on stateful services; pooled numbers are skewed by class proportions. Always inspect strata and weights.

### 19.1. Composition Shifts Over Time

Post-rollout, teams often onboard simpler services first. Median TTU drops even if stateful workload support did not improve. Stratify by service class and standardize case-mix.

### 19.2. Report Both Crude and Adjusted Results

Crude results describe the actual population; adjusted results compare under a standardized case-mix. Both answer valid questions. Never hide crude results when adjusted ones look nicer.

### 19.3. Check Stratum Sample Sizes

A tiny stratum cannot sustain firm conclusions. Pool logically per domain rules or report insufficient evidence.

## 20. Baselines by Time Series and Cohort

### 20.1. Time-Series Baselines

Track metrics daily/weekly/monthly with:
- Numerator/denominator.
- Medians/percentiles.
- Pending/failed/unknown.
- Capability/platform version.
- Incident/release annotations.
- Data freshness.

### 20.2. Cohort Baselines

Cohorts can anchor on:
- Team capability enablement date.
- First qualifying use.
- Service creation date.
- Membership effective date.
- Template/platform version.

Choose cohorts per question and avoid mixing different start anchors.

### 20.3. Matured Cohorts

For 30-day activation or first-service completion, compare only cohorts with a full 30-day observation window. Newer cohorts are right-censored; report separately.

### 20.4. Calendar Time vs. Event Time

Calendar time shows changes by date/week; event time shows elapsed time since rollout or first use. Both may be needed to separate rollout effects from seasonality.

## 21. Example Baseline and Matching for Database Provisioning

**Context:** Evaluating the self-service database provisioning API. Baselines cover 8 weeks pre-rollout and 8 weeks post-rollout. Comparison group consists of ticket requests from teams without the API enabled.

Matching dimensions:
- Database tier: standard.
- Environment: development.
- Region: region-a.
- Data class: non-sensitive.
- Approval path: auto-approved.
- Team maturity: medium/mature.
- Request size: small/medium.
- Provider: same managed database platform.

### 21.1. Baseline

| Metric | IDP teams before | Comparison same period |
| --- | ---: | ---: |
| Eligible requests | 120 | 115 |
| Request-to-usable p50 | 34 min | 33 min |
| Request-to-usable p90 | 78 min | 76 min |
| Manual assistance rate | 32% | 30% |
| Failed/unknown share | 6% | 5% |

### 21.2. Post-Rollout

| Metric | IDP teams after | Comparison same period |
| --- | ---: | ---: |
| Eligible requests | 140 | 122 |
| Request-to-usable p50 | 19 min | 31 min |
| Request-to-usable p90 | 43 min | 74 min |
| Manual assistance rate | 12% | 28% |
| Failed/unknown share | 5% | 5% |

Illustrative numbers. Pre-rollout, both groups had very similar baselines across selected metrics. Post-rollout, the IDP group improved substantially more than the comparison group, yet team/provider changes, request mix, parallelization, and selection still require checking.

### 21.3. Descriptive DiD for Medians

- IDP group: 19 - 34 = -15 minutes.
- Comparison group: 31 - 33 = -2 minutes.
- Difference in changes: -15 - (-2) = -13 minutes.

This is a descriptive calculation on medians; do not call it a standard causal DiD estimator without verifying estimators and assumptions suited to skewed/clustered data.

### 21.4. Additional Checks Needed

- Were 8-week pre-trends parallel?
- Did API enablement coincide with provider capacity upgrades?
- Did teams change approvers/owners?
- Did request size/tier mix stay balanced post-rollout?
- Was the ticket path improved simultaneously?
- Was manual assistance captured consistently across both groups?
- Were pending requests omitted from p90?

## 22. Data Model for Baselines and Matched Cases

A journey fact table can look like:

~~~yaml
apiVersion: analytics.idp.example/v1
kind: DeliveryJourneyFact
metadata:
  id: journey-db-0042
spec:
  treatment:
    capability: database-self-service
    exposure: adopted
    enabledAt: "2026-10-01T00:00:00Z"
    firstUseAt: "2026-10-03T09:00:00Z"
  context:
    teamId: team-rentals
    serviceClass: standard-api
    environment: development
    region: region-a
    riskClass: low
    databaseTier: standard
    requestSize: small
    approvalPath: auto-approved
    teamMaturityAtBaseline: medium
  metric:
    contractVersion: database-usable-v2
    startAt: "2026-10-03T09:00:00Z"
    endAt: "2026-10-03T09:19:00Z"
    durationSeconds: 1140
  outcome:
    status: usable
    manualAssistance: false
  analysis:
    cohort: rollout-wave-1
    matchedSetId: match-db-standard-dev-a-07
~~~

### 22.1. Matched Set IDs

Store `matchedSetId` and matching method/version for reproducibility. Do not store propensity scores if unused; if used, log model/version and covariates.

### 22.2. Snapshot Baseline Characteristics

Team maturity, service class, and prior performance must be snapshotted pre-treatment. Never overwrite them with current values.

### 22.3. Separate Stage Facts

One journey has multiple stages/attempts; store stage facts separately to avoid fanning out journey facts. Pre-aggregate stage metrics before joining.

### 22.4. Analytical Datasets Do Not Replace Sources of Truth

Keep source references, transformation versions, and lineage. Audits should trace back to authoritative events.

## 23. Illustrative Queries: Building Baselines and Matched Comparisons

Example SQL assuming a standardized `journey_fact` table and `matched_case` pair mappings.

~~~sql
-- Baseline distribution by comparable case class
SELECT
  capability,
  service_class,
  environment,
  region,
  database_tier,
  COUNT(*) AS completed_journeys,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY duration_seconds
  ) AS p50_seconds,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY duration_seconds
  ) AS p90_seconds
FROM journey_fact
WHERE eligible = TRUE
  AND outcome_status = 'usable'
  AND start_at >= :baseline_start
  AND start_at < :baseline_end
  AND contract_version = 'database-usable-v2'
GROUP BY
  capability, service_class, environment, region, database_tier;
~~~

Querying paired cases:

~~~sql
SELECT
  m.matched_set_id,
  AVG(CASE WHEN j.treatment_group = 'idp'
      THEN j.duration_seconds END) AS idp_duration,
  AVG(CASE WHEN j.treatment_group = 'comparison'
      THEN j.duration_seconds END) AS comparison_duration
FROM matched_case m
JOIN journey_fact j
  ON j.journey_id = m.journey_id
WHERE j.outcome_status = 'usable'
GROUP BY m.matched_set_id;
~~~

Percentile and conditional aggregation syntax depends on the warehouse. This illustrates structure; real paired analysis must address multi-case sets, missing pairs, clustering, and appropriate distributions.

### 23.1. Do Not Filter Only Completed and Forget Pending

The duration queries above describe completed usable journeys. Dashboards must display eligible counts, pending ages, failures, denials, and unknowns for the same cohort.

### 23.2. Pair Cardinality

If one matched set holds varying counts of treatment/comparison cases, define weights and estimands explicitly. Never average arbitrarily across unbalanced sets.

### 23.3. Avoid Join Fan-Out

Aggregate stage/support/intervention facts to journey grain before joining. Joining raw multi-row tables multiplies durations and counts.

## 24. Checking Balance and Common Support

### 24.1. Balance

Post-matching, compare baseline traits across groups:
- Team size/maturity.
- Prior lead time/frequency/failure.
- Service class/risk.
- Region/provider.
- Workload volume.
- Toolchain/platform version.

### 24.2. Standardized Mean Difference

A common diagnostic is the standardized mean difference (SMD) across covariates. Smaller absolute values indicate better balance, though heuristic thresholds do not guarantee zero bias. Pick criteria beforehand and explain.

### 24.3. Common Support

Treatment and comparison need covariate/propensity overlap. Without overlap, effects cannot be reliably estimated for the entire population via that matching.

### 24.4. Matched Sample vs. Target Population

Matching can drop hard-to-pair cases. Conclusions then apply to the matched population, not automatically to every team/service. Report the excluded share and traits of dropped cases.

### 24.5. Weighting and Extreme Weights

When using inverse probability weights, inspect extreme weights and effective sample size. Trimming/normalization needs pre-defined rules and sensitivity analysis.

## 25. Measuring Outcomes with Distributions and Uncertainty

### 25.1. Do Not Report Means Only

TTU/lead time are skewed. Report:
- p50/median.
- p75/p90/p95 with sufficient sample size.
- Histograms/buckets.
- Completed count.
- Pending age/count.
- Failure/unknown shares.

### 25.2. Rate Metrics

Report numerators/denominators, rates, and intervals. A 4/80 = 5% change failure rate reads differently from 400/8,000 = 5%.

### 25.3. Clustered Observations

If multiple requests stem from the same team, uncertainty must reflect clustering. Resampling bootstraps should sample at team level when treatment/team assignments sit at team level; never blindly resample requests independently.

### 25.4. Practical Significance

Small shifts may or may not matter operationally. Pre-define thresholds tied to developer needs, capacity, and risk—never rely solely on statistical significance.

### 25.5. Do Not Average Percentiles

Never average team p90s. Compute from proper pooled/weighted distributions or quantile models; state weights/populations.

## 26. Sensitivity Analysis and Negative Controls

Trustworthy comparisons test whether conclusions hold under reasonable variations.

Tests to try:
- Shifting baseline windows reasonably.
- Exact matching vs. coarsened matching.
- Analyzing service classes separately.
- Pre-defined alternate outcome definitions.
- Checking excluded unmatched cases.
- Placebo treatment dates pre-rollout.
- Negative-control outcomes not expected to be affected by the capability.
- Analyses with/without incident periods, noting reasons.
- Varying adoption thresholds.
- Checking effects in cohorts with/without spillover.

### 26.1. Placebo Dates

If a model detects an "effect" at a fake rollout date before the intervention, unaddressed trends or confounding likely exist.

### 26.2. Negative-Control Outcomes

Pick a plausible outcome the capability should not directly move. If it moves similarly, organization-wide shifts or measurement artifacts may be at play.

### 26.3. Do Not Cherry-Pick

Record the protocol and report all executed checks, even unfavorable ones. Label exploratory analyses explicitly.

## 27. Biases and Limitations When Comparing Cases

| Bias/limitation | Manifestation | Mitigation/disclosure |
| --- | --- | --- |
| Selection bias | Stronger teams volunteer as adopters | Baseline matching, rollout design |
| Survivorship bias | Keeping only completed journeys | Pending/censored analysis |
| Confounding | Concurrent CI upgrade | Change logs, comparisons, sensitivity |
| Measurement bias | One group has better telemetry | Coverage audits, common contracts |
| Case-mix shift | Adopters take easier workloads | Stratify/standardize |
| Regression to mean | Pilots chosen because metrics looked bad | Multiple pre-periods |
| Spillover | Controls use shared templates | Exposure mapping |
| Attrition | Teams leave cohorts or reorganize | Effective-dated populations |
| Missing not at random | Harder cases drop events more often | Missingness analysis |
| Small samples | Sparse strata | Logical pooling, report uncertainty |

### 27.1. Matching Cannot Fix All Biases

Matching balances only measured and properly selected variables. It cannot automatically control for unrecorded motivation, leadership, skill, or unmeasured shifts.

### 27.2. No Common Support

If the treatment group runs workloads absent in comparisons, do not extrapolate strongly. Narrow the estimand or gather additional comparison cases.

### 27.3. Calibrate Claims Down When Data Is Weak

Report descriptive comparisons and case evidence instead of causal estimates. Honesty about uncertainty yields better decisions.

## 28. Operating Process: Baseline-to-Comparison Workflow

An operational workflow:

~~~mermaid
flowchart TD
    Q[Research question] --> C[Metric contract and eligibility]
    C --> B[Baseline and comparison windows]
    B --> D[Data quality and case-mix]
    D --> M[Stratify or match comparable cases]
    M --> A[Estimate outcomes and uncertainty]
    A --> S[Sensitivity checks and qualitative evidence]
    S --> R[Impact report and decision]
    R --> F[Follow-up measurement]
~~~

1. Finalize research question and decision.
2. Select treatment/capability and unit of analysis.
3. Define metric contract and eligibility.
4. Set baseline/comparison windows.
5. Inventory sources and event coverage.
6. Build canonical data dictionary.
7. Check data quality and missingness.
8. Analyze case-mix.
9. Pick stratification/matching method.
10. Check balance/common support.
11. Compute outcomes and uncertainty.
12. Run sensitivity/negative controls.
13. Triangulate with qualitative evidence.
14. Write findings, limitations, and recommendations.
15. Save queries, dataset versions, decision logs, and owners.
16. Schedule post-rollout re-measurement.

### 28.1. Pre-Analysis Plan

Before viewing final outcomes, document:
- Primary outcome.
- Population/grain.
- Treatment definition.
- Matching covariates.
- Exclusion rules.
- Window.
- Analysis method.
- Guardrails.
- Sensitivity checks.
- Decision thresholds.

### 28.2. Peer Review

Have domain owners check eligibility/case-mix, analytics owners check queries/models, and product owners check interpretations. For high-stakes decisions, consider statistical/causal inference reviewers.

### 28.3. Reproducibility

Save SQL/model versions, source snapshots, transformation versions, matching parameters, random seeds if used, and report versions—without copying sensitive data to unauthorized stores.

## 29. Impact Report: Presenting Baselines and Matched Comparisons

A report should cover:

- Question and decision.
- Capability/intervention/version.
- Unit/population/eligibility.
- Baseline window and data quality.
- Comparison group rationale.
- Case-mix dimensions.
- Matching/stratification method.
- Balance/common support.
- Crude and adjusted outcomes.
- Pending/failure/unknown.
- Guardrails.
- Sensitivity/negative controls.
- Qualitative evidence.
- Limitations/confidence.
- Decision/next measurement.

### 29.1. Example Phrasing

"Among standard development database requests in region A with comparable case-mix, the self-service API group exhibited lower request-to-usable p50 than the ticket group during the observation window. Pre-rollout baselines for both groups were closely aligned. Post-rollout, queuing and manual assistance declined in the IDP group. Results remain subject to provider capacity changes and self-selected enablement; thus, evidence supports that the IDP contributed to workflow improvements, without isolating the entire gap solely to the API."

### 29.2. Report Crude and Matched Results

Crude results describe the full population; matched results describe the overlapping, covariate-balanced group. They can differ. State estimands and populations for each.

### 29.3. Disclose Excluded Cases

If 30% of treatment cases lacked matches, state who they are and why conclusions do not cover them. Never conceal unmatched cases.

## 30. Lab Exercise: Baselines and Matched Cases for Rental App

**Context:** Rental App wants to evaluate golden path service creation. There are 10 rollout teams and 10 non-rollout teams. Data spans 6 weeks before/after; each team has multiple service journeys. Rollout teams were initially larger and more mature. Both groups share an SCM, yet only part of the comparison teams use the new CI runner.

Illustrative summary table:

| Dimension | Rollout before | Comparison before |
| --- | ---: | ---: |
| Team count | 10 | 10 |
| Median team size | 18 | 11 |
| Mature team share | 80% | 40% |
| Stateless API share | 75% | 45% |
| Median setup lead time | 42 min | 55 min |
| Manual setup rate | 28% | 41% |

Post-rollout:

| Metric | Rollout after | Comparison after |
| --- | ---: | ---: |
| Median setup lead time | 24 min | 46 min |
| Manual setup rate | 12% | 34% |
| First-pass scaffold success | 91% | 82% |
| CI runner new-version share | 90% | 40% |

### 30.1. Task A — Data Contract

1. Pick units for setup lead time and manual setup rate.
2. Define start/end events.
3. Determine eligible service classes.
4. List dimensions to snapshot.
5. Specify pending/failed/unknown rules.

### 30.2. Task B — Baseline and Comparability

1. Are rollout and comparison teams equivalent?
2. Which case-mix differences stand out?
3. Select matching dimensions.
4. Assess common support.
5. Decide whether to match at team or journey level.
6. Explain why raw medians should not be compared directly.

### 30.3. Task C — Analysis

1. Compute crude pre/post changes.
2. Explain the role of team maturity and stateless share.
3. Is CI runner version a confounder or co-intervention here?
4. Propose a matched/stratified comparison.
5. List sensitivity checks.
6. Identify guardrails.

### 30.4. Task D — Reporting

1. Write a descriptive claim.
2. Write a cautious contribution claim.
3. State limitations from team size/maturity and CI runners.
4. Identify additional data needed.
5. Propose the next decision.

### 30.5. Reference Solutions

- Unit for setup lead time is the service creation journey; manual setup rate is the share of journeys with at least one qualifying manual intervention.
- Start can be the first valid create request; end is passing the service-created contract (e.g., repo/catalog/owner/CI bootstrap passing).
- The baseline shows the rollout group is larger, more mature, and higher in stateless APIs—significant baseline differences.
- Matching can include service class, team maturity, baseline lead time, team size band, template/toolchain, and CI runner version at the appropriate anchor time.
- If runner upgrades occurred post-treatment and directly affected CI setup, classify as a concurrent intervention/co-treatment; if baseline runner versions already differed beforehand, it can be a baseline confounder.
- Crude lead time: rollout dropped 18 min; comparison dropped 9 min. Descriptive difference-in-changes is -9 min, yet cannot be claimed causal without parallel-trend evidence and matching.
- Manual setup rate dropped 16 percentage points in rollout and 7 points in comparison; difference-in-changes is -9 percentage points. Verify manual intervention capture consistency across both groups.
- Guardrails: owner/metadata correctness, policy compliance, CI/security checks, failed deployments, and rework.
- Suitable claim: "The rollout group showed larger setup lead-time and manual setup improvements in observed data; groups also differed in maturity, service mix, and CI runner exposure. Evidence suggests the golden path helped reduce manual configuration, though matched analysis and runner-effect checks are needed before attributing effects."

## 31. Self-Check Questions

**Question 1.** What is a baseline?  
**Answer:** Pre-intervention measurements under a defined metric contract and population.

**Question 2.** Is a baseline just one median number?  
**Answer:** No. It needs distributions, denominators, context, and data quality.

**Question 3.** Does benchmark equal target?  
**Answer:** No. Benchmarks are references; targets must be validated against needs and context.

**Question 4.** Is a comparison group a perfect counterfactual?  
**Answer:** No. It only helps estimate counterfactuals under assumptions.

**Question 5.** Why pick a unit of analysis?  
**Answer:** To align grain, treatment, and outcomes.

**Question 6.** Is a team with zero requests in a period a non-adopter?  
**Answer:** Not if they had no eligible opportunity.

**Question 7.** Why version metric contracts?  
**Answer:** To preserve semantics and comparability over time.

**Question 8.** How does `occurredAt` differ from `ingestedAt`?  
**Answer:** One is when the event happened; the other is when analytics received it.

**Question 9.** What is case-mix?  
**Answer:** Case characteristics affecting difficulty and outcomes.

**Question 10.** What is the risk of matching on a post-treatment mediator?  
**Answer:** It can strip out part of the treatment's effect.

**Question 11.** What is a limitation of exact matching?  
**Answer:** It can discard many cases when multiple dimensions do not match identically.

**Question 12.** Do propensity scores eliminate unobserved confounding?  
**Answer:** No. They only balance measured/modeled covariates.

**Question 13.** What is common support?  
**Answer:** The region of covariate/propensity overlap between treatment and comparison.

**Question 14.** Why run balance diagnostics?  
**Answer:** To verify groups are actually balanced on selected baseline traits.

**Question 15.** Can stratum p90s be averaged?  
**Answer:** No. Use pooled/weighted distributions or suitable quantile methods.

**Question 16.** What does Simpson's paradox warn about?  
**Answer:** Aggregate trends can diverge from subgroup trends due to case-mix.

**Question 17.** Should pending requests vanish from dashboards?  
**Answer:** No. Report pending age/counts and censoring.

**Question 18.** Does matching turn a study into a randomized experiment?  
**Answer:** No. Unobserved bias can still remain.

**Question 19.** Why run sensitivity checks?  
**Answer:** To test whether conclusions hold under reasonable variations in assumptions/choices.

**Question 20.** What must an impact report state besides matched effects?  
**Answer:** Population, baseline, method, balance, exclusions, guardrails, limitations, and confidence.

## 32. Checklist for Establishing Baselines and Matched Comparisons

- [ ] Evaluation question, intervention, and decision are defined.
- [ ] Unit of analysis aligns with treatment and outcomes.
- [ ] Metric contract has start/end, grain, denominator, and version.
- [ ] Eligible populations and opportunities are snapshotted.
- [ ] Baseline windows cover enough cycles and samples per capability.
- [ ] Exceptional periods are annotated.
- [ ] Comparison groups have rationales, and exposure/spillover are logged.
- [ ] Data dictionary defines canonical IDs and taxonomy versions.
- [ ] Sources of truth and correlation IDs are defined.
- [ ] Completeness, correctness, timeliness, and consistency are checked.
- [ ] Missing, late, duplicate, censored, and anomalous records are handled transparently.
- [ ] Case-mix dimensions are chosen pre-analysis.
- [ ] Confounders, mediators, outcomes, and guardrails are separated.
- [ ] Matching/stratification methods have stated rationales.
- [ ] Common support and balance diagnostics are reported.
- [ ] Matched sample exclusions and target population are disclosed.
- [ ] Repeated observations/clustering are accounted for.
- [ ] Crude and adjusted outcomes are presented with populations.
- [ ] Percentiles/rates include numerators, denominators, and uncertainty.
- [ ] Simpson's paradox and composition shifts are checked.
- [ ] Sensitivity/negative-control checks are pre-specified.
- [ ] Qualitative evidence supplements explanations of case differences.
- [ ] Impact reports state assumptions, limitations, and confidence.
- [ ] Queries, models, datasets, and matching versions are reproducible.
- [ ] Privacy, access, and retention rules are followed.
- [ ] STEP 4/readback does not equate to executed baselines or academic QA.

## 33. Summary

**Establishing baselines and comparing comparable case groups** forms the bedrock for fair, reproducible IDP evaluations. Baselines require more than a single number: they require metric contracts, eligible populations, opportunity denominators, observation windows, case-mix, event quality, and context on operational shifts. Comparison groups and matched cases answer "compared to what?"—but only when units, outcomes, and baseline conditions are clearly defined.

Start with the right grain, select dimensions that genuinely influence outcomes, and check data quality before matching. Stratification or exact/coarsened matching is often transparent; propensity scores help with many covariates and sufficient samples, yet never remove unobserved confounding. Never match on post-treatment mediators, never force matches lacking common support, and never omit pending/failed cases from the story.

When presenting results, report both crude and matched outcomes, denominators, sample sizes, balance, uncertainty, exclusions, guardrails, and sensitivity checks. Watch for case-mix shifts and Simpson's paradox; combine qualitative evidence to explain nuances telemetry misses. Where data is insufficient, calibrate claims down and state unknowns plainly.

When an IDP team maintains metric contracts, event lineage, baseline snapshots, and reproducible comparison cohorts, **the Internal Developer Platform can be evaluated through properly contextualized comparisons—helping the organization see which improvements truly trace to capabilities and make investment decisions on reliable evidence**.
