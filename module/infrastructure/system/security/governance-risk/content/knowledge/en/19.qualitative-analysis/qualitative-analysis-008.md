# Limitations of qualitative analysis

Qualitative risk analysis uses descriptive levels such as low, medium, high, or very high to assess the likelihood and impact of a scenario. This approach is useful when data is insufficient for calculation, when many risks need screening, or when experts can describe consequences using experience and real evidence. However, qualitative results depend on how scales are defined, assessor judgment, and context at the time of execution.

A “high” label is not an exact measurement of probability or loss. Two risks both categorized as high may differ widely in likelihood, impact scope, recovery time, and uncertainty level. If an organization treats qualitative scores like quantitative data, compares across teams without calibration, or treats colors on a matrix as definitive conclusions, decisions can be skewed.

In information security risk management, understanding the method's limitations is essential to using results for their intended purpose. Qualitative analysis can help prioritize investigations and actions, yet decisions with major consequences, substantial capital allocation, or dependence on rare probabilities may require additional data, scenario analysis, stress testing, or appropriate quantitative methods.

## What is qualitative analysis suited for?

Qualitative analysis evaluates risk using predefined meaningful levels. Assessors examine scenarios, evidence, likelihood, and impact, then assign levels per organizational criteria. For instance, likelihood may be categorized as rare, unlikely, possible, likely; impact may be categorized by effects on services, data, finances, customers, legal compliance, and reputation.

This method is typically useful when:

- screening and rank-ordering a large number of risks;
- historical data is scarce, incomplete, or not directly comparable;
- communicating results to leadership and business owners in accessible language;
- an organization is in early stages of a risk management program;
- identifying which risks require deeper investigation or interim actions;
- consequences are hard to convert into monetary terms yet can be described across impact dimensions.

Qualitative does not mean arbitrary. A good assessment requires a specific scenario, clear criteria, evidence, assumptions, assessors, confidence level, and rationale for choosing the rating. Without documenting those elements, others struggle to understand or reproduce results.

## Key limitations

### 1. Subjectivity and variation across assessors

Two specialists can read the same scenario yet choose different levels due to differing experience, technical understanding, risk tolerance, or interpretation of wording. One may focus on exploitability; another emphasizes business impact. Without observable criteria on the scale, levels like “possible” or “severe” are easily understood differently across teams.

Bias can also emerge when assessors want to protect a project, avoid reporting issues, over-emphasize recent incidents, or over-trust personal experience. Control owners may rate control effectiveness higher than reality; budget proposers may depict risks as more severe to justify investment.

### 2. Ordinal scales do not express exact intervals

Levels like low, medium, and high are typically ordinal scales: they show which level is higher, yet do not indicate equal spacing between levels. If an organization assigns scores 1, 2, 3, 4, 5 to levels, those numbers do not automatically become measurement quantities with real intervals or ratios.

For example, impact level 4 is not necessarily twice as large as level 2. Adding or multiplying likelihood and impact scores can produce a neat number that lacks mathematical meaning unless the scale was designed and validated for that arithmetic. Overall scores should be used only as an organization-approved ranking convention, accompanied by explanation of limitations.

### 3. Risk matrices can obscure differences

A likelihood–impact matrix typically groups many scenarios into a handful of colored cells. This aids rapid communication yet can lose information. Two risks sitting in the same “high” cell may differ in uncertainty, velocity, affected asset counts, recovery capability, and legal obligations.

Results are also sensitive to boundaries between levels. A slight shift in judgment can push a risk from the medium cell to high, even when evidence barely changed. Conversely, two different score levels may fall inside the same color band and be treated as equivalent.

### 4. Missing data and uncertainty can be confused

Lack of data does not mean low likelihood. An organization recording few incidents may simply lack strong detection, incident classification, or vendor reporting. If assessors use known incident counts as the sole basis, risks can be underrated.

Distinguish **lack of information** from **inherent uncertainty**. Lack of information can be reduced by collecting logs, inventorying assets, interviewing, testing, or requesting vendor evidence. Inherent uncertainty may persist even with data—such as the behavior of an emerging threat or impact of immature technology.

### 5. Rare risks with very large consequences are easily underrated

A scenario with low likelihood that causes widespread disruption, loss of critical data, or impacts human safety may fail to get prioritized if relying solely on overall scores. Rare events typically have little historical data; assessors easily confuse “never happened” with “impossible to happen”.

For severe-consequence scenarios, separately examine plausible maximum impact, propagation potential, single points of failure, recovery time, and preparedness. Do not let a low likelihood score automatically reduce attention to catastrophic consequences or mandatory obligations.

### 6. Dependencies and cascading impacts are hard to express with one score

Risks to a shared platform, vendor, or identity service can affect multiple systems simultaneously. A single matrix typically fails to adequately capture dependencies, event correlations, or cumulative impacts. If each unit assesses risks separately, the organization can underestimate enterprise-level concentration.

### 7. Results are a snapshot at a point in time

Qualitative levels reflect context and information at the time of assessment. Threats, configurations, vendors, data volumes, and control effectiveness can shift quickly. A result approved a year ago does not automatically remain valid today.

### 8. Cross-unit comparison and aggregation can lack consistency

Units may share the same scale names while applying different criteria. “High” in one team may equate to “medium” in another. When aggregating the risk portfolio, the organization may misrank issues or concentrate resources on units that score more strictly.

### 9. Scores do not dictate treatment measures

Two risks both rated high may require different treatments. One risk needs likelihood reduced via access controls; another needs improved recovery capability; a third needs contract changes or reduced vendor dependency. Qualitative scores do not replace analyzing root causes, scenarios, controls, and treatment options.

## Summary table of limitations and consequences

| Limitation | Potential consequence | Mitigation |
|---|---|---|
| Subjective judgment | Two teams rate the same situation differently | Define scales, use benchmark examples, calibrate across assessors |
| Ordinal scale | Adding/multiplying scores creates false precision | State score meaning clearly; do not treat scores as quantitative metrics without basis |
| Matrix grouping | Loses differentiation among same-color scenarios | Retain scenario descriptions and per-dimension impacts alongside overall scores |
| Missing data | Risk underrated due to zero recorded incidents | Record confidence, collect more evidence, and examine alternative scenarios |
| Rare risk, major consequence | Severe scenarios ranked low | Separately examine plausible extreme consequences, single points of failure, and recovery capability |
| Interlinked dependencies | Overlooks cascading effects and risk concentration | Map dependencies and assess at service/enterprise level |
| Point-in-time nature | Results become outdated when context changes | Set schedules and trigger events for reassessment |
| Cross-unit differences | Aggregated portfolio hard to compare | Calibrate criteria, train, and run cross-unit sample reviews |
| Score does not dictate action | Selecting measures not addressing root cause | Analyze scenarios, causes, and control effectiveness before selecting responses |

## How to build quality scales

Organizations should define criteria prior to assessment to reduce differing interpretations. Each level needs descriptions, timeframe, scope, and examples tailored to context. Avoid simply writing “low”, “medium”, “high” without stating conditions.

For example, an impact scale can examine multiple dimensions:

| Level | Service and operations | Data and obligations |
|---|---|---|
| Low | Brief disruption with routine workarounds | Limited impact, no significant notification obligations arise |
| Medium | One process or user group affected, requiring coordinated handling | Partial internal data affected, requiring obligation review and internal notification |
| High | Important service disrupted, multiple units or customers affected | Sensitive data or contractual obligations may be breached, requiring escalation |
| Very High | Essential service halted for an extended time or broad operational impact | Severe legal, financial, privacy, or human safety consequences |

This is a framework example only. Organizations must tailor descriptions to scale, industry, data types, obligations, and recovery objectives. When multiple impact dimensions exist, define the aggregation rule. Taking the most severe dimension or preserving separate dimensions so decision-makers see specific impacts can be used; the choice must be consistent and approved.

Likelihood scales also need a clear timeframe. “Could occur” in one year differs from “could occur” in ten years. If the organization uses qualitative frequencies, each level should describe frequency ranges or observable indicators, while noting it is an estimate rather than an exact probability.

## Process to reduce bias during assessment

A practical process may include:

1. **Standardize scenarios:** describe source, event, asset, and consequence in a unified structure.
2. **Define scope and timeframe:** document systems, units, vendors, and assessment horizon.
3. **Gather evidence:** use operational data, logs, test results, incident records, contracts, and expert input.
4. **Initial independent scoring:** where appropriate, ask multiple people to assess before discussion to surface differences.
5. **Calibrate:** discuss reasons for variance, match criteria and benchmark examples, and record how differences are resolved.
6. **Record confidence and uncertainty:** specify what has evidence, what rests on assumptions, and what data is missing.
7. **Review outlier risks:** examine rare high-consequence risks, concentrated dependencies, and mandatory obligations separately.
8. **Approve and monitor:** assign owners, options, thresholds, deadlines, and reassessment conditions.

```mermaid
flowchart TD
    A[Describe scenario and scope] --> B[Gather evidence and assumptions]
    B --> C[Assess likelihood and impact per criteria]
    C --> D[Compare judgments and calibrate]
    D --> E[Check uncertainty, extreme risks, and dependencies]
    E --> F[Record confidence level and limitations]
    F --> G[Approve, treat, and monitor]
    G --> H[Re-review upon changes]
```

Calibration does not aim to force everyone to assign the same score. The goal is to clarify why differences exist, ensure everyone uses the same criteria, and record unresolved viewpoints. If disagreement is material to the decision, retain it in the record and escalate appropriately.

## Distinguishing risk score and confidence

A qualitative result should present at least two separate pieces of information:

- **Risk level:** assessment of likelihood and impact per organizational criteria.
- **Assessment confidence:** degree to which evidence and assumptions support the conclusion.

For instance, a scenario may be rated very high impact yet medium confidence because exploitability is not fully known. Another scenario may have a medium risk level yet high confidence thanks to long-term operational data. If presenting only risk colors, leadership may miss which conclusions need further investigation.

Confidence can be described as low, medium, or high, or via notes on data quality, recency, coverage, and consensus. Avoid turning confidence into another number and multiplying it with the risk level without a validated methodology.

## When is supplementary quantitative analysis needed?

Qualitative and quantitative methods can complement each other. Not every risk needs probability modeling or financial estimation, yet certain situations require deeper analysis:

- major investment decisions or choosing among options with differing costs;
- critical service disruption risks needing estimates of downtime and loss;
- rare scenarios carrying very large consequences;
- risk concentrated in a shared vendor or platform;
- needing to determine reserve levels, insurance, or recovery capacity;
- leadership needing to understand plausible outcome ranges rather than a single label.

Supplementary methods may include scenario analysis, range estimation, sensitivity analysis, simulation, stress testing, fault/event tree analysis, or loss estimation when sufficiently reliable data exists. Quantitative methods also carry assumptions and limitations; detailed numbers are not automatically more accurate than qualitative judgments.

A practical approach is using qualitative analysis for screening, then quantifying risks with sufficiently large impact, uncertainty, or investment needs. Quantitative results should be presented alongside assumptions, confidence intervals or estimate ranges, data sources, and model limitations.

## Example: assessing loss of centralized identity service

An organization relies on a centralized identity platform across multiple applications. The assessment team rates disruption likelihood as low because no severe incident occurred in the past two years; impact is rated very high because numerous services cannot authenticate users if the platform goes down.

During review, another team points out that historical data excluded brief authentication failures, several applications lack break-glass emergency access, and the vendor represents a centralized dependency. Thus, the “low likelihood” result has lower confidence than expected. The team updates the scenario, reviewing downtime duration, fallback options, application scope, and recovery capability. The organization decides to test failover, build controlled emergency access mechanisms, and gather more complete operational metrics.

The qualitative matrix remained helpful to flag this as a priority risk, yet the “low/very high” label alone was insufficient to decide backup investment levels. The organization needed data on downtime duration, recovery targets, dependency levels, and impact costs to compare options. The example shows why confidence and dependency analysis must accompany risk scores.

## Common mistakes

- **Treating scores as exact measurements:** forgetting that qualitative levels typically only have rank order without proven mathematical intervals.
- **Reporting only matrix colors:** omitting scenarios, evidence, confidence, and individual impact dimensions.
- **Underrating due to zero incidents:** confusing missing data with low likelihood.
- **Using one scale for all contexts:** failing to tailor to industry, data, services, and timeframe.
- **Lumping all impacts into one score:** masking legal, customer, or human safety consequences.
- **Ignoring rare yet severe risks:** letting low probability overshadow unacceptable consequences.
- **Skipping cross-team calibration:** rendering aggregated portfolios incomparable.
- **Omitting assumptions and disagreements:** leaving decision-makers unaware of what conclusions rest on.
- **Picking measures from scores:** failing to analyze root causes and suitable controls.
- **Failing to reassess:** continuing to use old results even after assets, threats, or controls changed.

## Quality self-check for a qualitative assessment

Before relying on results, confirm that the scenario and scope are sufficiently clear; scales have definitions and timeframes; assessors use the same criteria; evidence and assumptions are traceable; confidence is presented separately from risk level; severe impact dimensions are not masked; rare high-consequence risks and concentrated dependencies have been examined; scores are not interpreted as mathematical quantities without basis; owners and treatment decisions are clear; and conditions exist for deeper analysis or reassessment. If one cannot explain why a scenario was placed at a given level, the result is not yet solid enough to serve as the sole basis for an important decision.
