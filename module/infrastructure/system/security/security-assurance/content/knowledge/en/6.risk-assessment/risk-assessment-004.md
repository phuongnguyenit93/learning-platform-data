# Quantitative Methods in Security Risk Assessment

An order-processing system faces disruption risk if a privileged operations account is compromised. Engineering proposes adding privileged-access protection, anomaly detection, and recovery drills costing 120 million VND per year. Management asks: **"How much loss is this investment expected to reduce, how certain is the estimate, and what risk still remains?"**

Answering rigorously requires turning a security risk scenario into estimable quantities, then evaluating their supporting evidence and uncertainty. That is the goal of **quantitative risk assessment**.

In the `SECURITY_SECURITY_ASSURANCE` module, quantification does not aim to produce a number meaning "absolute safety." It connects **risk analysis → security objectives and requirements → security controls → testing/auditing → operational evidence → reassessing residual risk**. The result is a verifiable argument about current risk and the expected value of risk-reduction options.

> **Core principle:** A quantitative estimate has value only when it explicitly states the **scenario, units, timeframe, data sources, assumptions, uncertainty distribution, results, and limitations**. Figures accurate to the single dong are meaningless if the inputs are guesses.

## 1. What is a quantitative method?

**Quantitative risk assessment** uses numerical quantities, probability/statistical models, and appropriate data to estimate the **likelihood and loss magnitude** of risk scenarios over a defined timeframe. In security, typical outputs include:

- **Expected loss event frequency**: e.g., loss-causing events per year.
- **Single-event loss magnitude**: service downtime cost, recovery cost, incident handling cost, or other defined damages.
- **Annualized expected loss**: currency per year.
- **Loss distribution**: probability of zero events, moderate losses, and very large losses.
- **Residual risk level** after controls take effect.
- **Expected benefit and cost of treatment options**, along with decision uncertainty.

Quantification **does not have to** be an elaborate modeling platform. A spreadsheet with transparent assumptions informs decisions better than a risk score of `8/10` labeled "accurate" without a documented method.

### Qualitative, semi-quantitative, and quantitative

| Approach | Example result | Suitable when | Limitations |
|---|---|---|---|
| **Qualitative** | Low / Medium / High | Data is scarce; quick screening or discussion needed | Does not translate directly into monetary loss or probability |
| **Semi-quantitative** | Likelihood = 4, Impact = 5, score = 20 | Ranking on organizational rating scales | Multiplying ordinal scores creates no probabilistic/monetary meaning |
| **Quantitative** | Expected loss 640M VND/year; scenario loss distribution | Comparing investments, risk tolerance, or option tradeoffs | Demands grounded assumptions, data, models, and verification |

Approaches can complement one another. For example, use qualitative screening to pick critical scenarios, then apply quantitative analysis to major investment decisions or high-impact risks.

## 2. Selecting the unit of evaluation: a concrete risk scenario

Before calculating, define **what can happen**, why, to which asset, under what conditions, and which losses count. "Application security risk" is too broad to quantify consistently.

A practical structure:

```text
Scenario = Threat actor/event
         + asset and trust boundary
         + vulnerability / exploitation condition
         + loss event
         + consequences within scope and timeframe
```

Example:

- **Asset:** ordering service and order-state database.
- **Security objective:** service availability and transaction integrity.
- **Threat event:** an attacker compromises a privileged operations account.
- **Weakness:** overly broad permissions and missing strong authentication, monitoring, or change controls on certain critical operations.
- **Loss event:** ordering stops processing and requires data/configuration recovery.
- **Consequences:** recovery cost, responder labor, lost business during downtime, and other included costs.
- **Timeframe:** next 12 months, based on the current environment model.

This scenario should carry an ID like `RISK-OPS-04`, an owner, system boundaries, and update criteria when business scale or architecture changes.

**Avoid double-counting costs:** if "net revenue lost during outage" already counts lost profit, do not also add gross lost revenue or the same compensation under another category. Each loss component needs a distinct definition and measurement rule.

### Distinguishing key quantities

| Quantity | Meaning | Illustrative unit |
|---|---|---|
| **Threat event frequency** | Number of threat attempts/situations per period | Attempts/year |
| **Conditional success probability** | Given an attempt, probability controls fail to prevent the undesired outcome | Dimensionless, 0 to 1 |
| **Loss event frequency** | Number of events actually causing expected loss | Events/year |
| **Loss per event** | Magnitude of harm when one loss event occurs | VND/event |
| **Annualized expected loss** | Expected total annual damage | VND/year |
| **Tail loss** | Rare but severe loss at a chosen percentile | VND/year at given percentile |

Clarify whether data measures **attack attempt frequency**, **success frequency**, or **loss-event frequency**. The three cannot be swapped without a conversion model.

## 3. Core model: SLE, ARO, and ALE

A classic loss-quantification model uses three quantities:

- **SLE (Single Loss Expectancy):** expected loss for *one event*.
- **ARO (Annualized Rate of Occurrence):** expected number of occurrences in *one year*; this is a **frequency** and can exceed 1.
- **ALE (Annualized Loss Expectancy):** expected loss per year.

Assuming expected loss per event is stable and independent of the number of events in a year:

```text
ALE = ARO × SLE

[VND/year] = [events/year] × [VND/event]
```

In simple asset-based estimation, practitioners sometimes use:

```text
SLE = Asset Value × Exposure Factor
```

Here `Exposure Factor` is the fraction of asset value lost *when the event occurs*. This works for certain physical damages or assets with defined value; for data, reputation, revenue, legal liability, or downtime, decompose concrete loss items to avoid false precision.

### Verifiable numerical example

Assumptions for `RISK-OPS-04`:

| Variable | Assumed value | Meaning |
|---|---:|---|
| `ARO` | 0.8 events/year | Average of 0.8 loss-causing events per year |
| `SLE` | 800 million VND/event | Expected downtime and response loss per event |
| `ALE` | **640 million VND/year** | 0.8 × 800 million |

**640 million VND/year is not a guaranteed loss next year.** It is an expected value over many hypothetical scenarios/cycles under the assumptions. Any actual year might see zero events, or multiple events causing much larger total loss.

Under a **Poisson** model for event counts with mean rate `λ = 0.8` events/year, the probability of **at least one event** in a year is:

```text
P(N >= 1) = 1 - exp(-λ)
          = 1 - exp(-0.8)
          ≈ 55.1%
```

Key takeaway: **ARO = 0.8 does not mean an 80% probability of at least one event.** The Poisson model here is an **illustrative assumption**; real events can cluster in attack campaigns, vary seasonally, or correlate, so validate model fit before relying on it.

### When data splits into attempts and success probability

If there are on average `3` relevant attempts per year and the probability of a loss event **per attempt** is `0.2`, under stable conditions:

```text
Expected loss event frequency
    = 3 attempts/year × 0.2 events/attempt
    = 0.6 events/year
```

When attempt counts fluctuate or attacks correlate, use a richer model. Simply multiplying averages **does not prove independence assumptions** and cannot compute tail percentiles of loss.

## 4. Gathering and calibrating input data

Reliable quantitative estimates start with **sourced evidence**, not picking two numbers because they "sound plausible."

| Data source | Can help estimate | Limitations to note |
|---|---|---|
| **Internal incident records** | Incident frequency, outage duration, recovery cost | Underreporting, shifting definitions, sparse or biased data |
| **Logs and telemetry** | Attempt counts, block rates, exposure levels, availability | Blocked attempts are not loss events; logs may be incomplete |
| **Business impact analysis (BIA)** | Downtime cost, RTO/RPO targets, process impact | BIA may be hypothetical, not reflecting actual incurred loss |
| **Financial/operational data** | Staff cost, recovery, penalties, affected revenue/profit | Requires consistent currency, period, assumptions, and no double-counting |
| **Threat intelligence/advisories** | Exploitability, prevalence, attack conditions | External samples may not match internal asset exposure |
| **Expert judgment** | Distributions when historical data lacks, control assumptions | Risk of bias, overconfidence, and elicitation framing |
| **Penetration tests, reviews, audits** | Exploitability conditions, weaknesses, point-in-time control efficacy | Does not directly measure annual exploit probability; scope-limited |
| **Recovery drills** | Recovery time/effort in test scenarios | Drill conditions may differ from real incidents |

When borrowing external data, verify **comparability**: company size, industry, asset type, protection posture, period, currency, and definition of "loss event." Applying an industry-wide breach average directly to one specific API can introduce huge error.

### Estimating when data is scarce

If only a few internal incidents exist:

1. Decompose the scenario into easier-to-estimate variables: attempts/year, success probability, outage hours if successful, hourly cost, and response cost.
2. Gather **justified value ranges** instead of forcing a single point estimate.
3. Have multiple experts with different perspectives estimate independently before discussing.
4. Label estimates explicitly as **expert judgment**, not measured telemetry.
5. Test decision sensitivity as inputs vary across plausible ranges.
6. Set dates and triggers to recalibrate as new data arrives.

For example, asking an expert "what is the average cost of an incident?" often yields an arbitrary number. Better: "For the defined outage type, what cost range is almost certainly not lower, what range is typical, and what large yet plausible loss could occur?" Then state the **probabilistic meaning** of those ranges; three "low–typical–high" points do not automatically correspond to calibrated percentiles.

## 5. Expressing uncertainty with ranges and distributions

Good quantitative outputs indicate which variables are **observed**, which are **inferred**, and which are **assumed**.

### Ranges and scenario analysis

A simple step is building hypothetical scenarios:

| Scenario | Expected frequency (events/year) | Expected loss (million VND/event) | ALE (million VND/year) |
|---|---:|---:|---:|
| Low | 0.2 | 300 | 60 |
| Base | 0.8 | 800 | 640 |
| High | 1.5 | 1,500 | 2,250 |

**These are three illustrative cases, not statistical confidence intervals or quantiles of one distribution.** Never average the three ALEs without defined scenario probabilities/weights. A multiplication output is only as trustworthy as its inputs and model structure.

### Distribution choices

Depending on data and event behavior, consider:

- **Poisson:** models event counts in a period when average rate is stable and process assumptions hold.
- **Binomial:** models success counts over a fixed number of trials/attempts with equal probability under valid assumptions.
- **Triangular:** approximates loss from minimum, most likely (*mode*), and maximum when data is sparse; sensitive to endpoint bounds.
- **Lognormal or other heavy-tailed distributions:** can fit positive losses that vary widely; verify fit and data limits.
- **Discrete severity distributions:** suitable when only specific cost scenarios with grounded weights exist.

**Choosing a distribution is a challengeable assumption**, not a mandatory Monte Carlo ritual. For severe security incidents, rare extreme losses often make conclusions sensitive to the tail and data bounds.

### Expectations and percentiles describe different things

- **Mean / Expected Loss:** average total loss across many modeled periods.
- **Median / P50:** 50% of simulated outcomes fall at or below this value.
- **P95:** 95% of modeled outcomes fall at or below this value; roughly 5% exceed it.
- **P99:** examines further into the severe tail, though usually with high uncertainty.
- **Probability of exceeding a threshold:** probability total loss exceeds a tolerance limit, e.g., 2 billion VND/year.

**P95 is not the "worst-case incident"** and does not mean the system will lose that exact amount. A year with multiple events can still exceed P99. If the model arbitrarily caps maximum loss, tail percentiles are distorted too.

## 6. Monte Carlo: simulating many hypothetical years

**Monte Carlo simulation** repeatedly samples inputs from chosen distributions, sums total loss for each simulated year, then computes the mean and percentiles. It reveals both **years with zero events** and **years with multiple events or extreme losses**.

```mermaid
flowchart TD
    A["Define scenario and 1-year horizon"] --> B["Estimate frequency distribution"]
    A --> C["Estimate loss-per-event distribution"]
    B --> D["Sample event count N"]
    C --> E["Sample loss for each event"]
    D --> F["Sum losses into annual total"]
    E --> F
    F --> G["Repeat many iterations"]
    G --> H["Compute mean, median, P95, P99, P(exceed threshold)"]
    H --> I["Check assumptions, sensitivity, and apply to decision"]
```

### Standalone runnable Java 17 example

Illustrative assumptions:

- Annual event count follows **Poisson** with `λ = 0.8`.
- Per-event loss follows a **triangular distribution** with minimum **100 million**, mode **600 million**, maximum **1,700 million VND**.
- Events are independent in the model, and per-event loss is independent of event count.
- All figures above are **hypothetical data for learning**, representing no real organization.

The mean of a triangular distribution is `(min + mode + max) / 3`, which here equals `(100 + 600 + 1,700) / 3 = 800` million VND/event. Thus, **theoretical ALE = 0.8 × 800 = 640 million VND/year**, matching the simple example above.

The code below samples 100,000 hypothetical years. A fixed `seed` keeps runs reproducible; outputs still depend on **model assumptions**, not guaranteed forecasts:

```java
import java.util.Arrays;
import java.util.Locale;
import java.util.SplittableRandom;

public final class AnnualCyberLossSimulation {
    private static final int SIMULATIONS = 100_000;
    private static final double MIN_LOSS = 100_000_000.0;
    private static final double MODE_LOSS = 600_000_000.0;
    private static final double MAX_LOSS = 1_700_000_000.0;

    public static void main(String[] args) {
        SplittableRandom random = new SplittableRandom(20261128L);

        double[] annualLosses = new double[SIMULATIONS];
        double total = 0.0;

        for (int year = 0; year < SIMULATIONS; year++) {
            int events = poisson(random, 0.8);
            double annualLoss = 0.0;

            for (int event = 0; event < events; event++) {
                annualLoss += triangular(random,
                        MIN_LOSS, MODE_LOSS, MAX_LOSS);
            }
            annualLosses[year] = annualLoss;
            total += annualLoss;
        }

        Arrays.sort(annualLosses);
        double mean = total / SIMULATIONS;
        double p50 = percentile(annualLosses, 0.50);
        double p95 = percentile(annualLosses, 0.95);

        System.out.printf(Locale.US,
                "Expected annual loss ≈ %,.0f VND%n", mean);
        System.out.printf(Locale.US,
                "P50 annual loss ≈ %,.0f VND%n", p50);
        System.out.printf(Locale.US,
                "P95 annual loss ≈ %,.0f VND%n", p95);
    }

    // Knuth's sampler; suitable for small lambda in this example.
    private static int poisson(SplittableRandom random, double lambda) {
        double threshold = Math.exp(-lambda);
        int count = 0;
        double product = 1.0;
        do {
            count++;
            product *= random.nextDouble();
        } while (product > threshold);
        return count - 1;
    }

    // Inverse CDF for triangular distribution.
    private static double triangular(SplittableRandom random,
            double min, double mode, double max) {
        double u = random.nextDouble();
        double split = (mode - min) / (max - min);
        if (u < split) {
            return min + Math.sqrt(u * (max - min) * (mode - min));
        }
        return max - Math.sqrt((1.0 - u) *
                (max - min) * (max - mode));
    }

    // Nearest-rank percentile, rounded-up index.
    private static double percentile(double[] sorted, double q) {
        int index = Math.max(0,
                (int) Math.ceil(q * sorted.length) - 1);
        return sorted[index];
    }
}
```

This illustrative code **omits** full input validation, event correlations, time-varying context, insurance caps, and simultaneous cost categories. Knuth's Poisson sampler suits small `λ` as used here; large `λ` requires another algorithm for performance and numerical stability. `double` is used for statistical simulation; real financial accounting should use suitable units and types (such as `BigDecimal` when accounting precision is needed).

**Sanity check:** The simulated mean will hover around **640 million VND/year** as iterations grow; P50/P95 can differ sharply from the mean because annual event counts vary. A P50 of 0 **can** occur in scenarios where the probability of zero events exceeds 50%; that does not negate tail risk.

Never report P95 to six decimal places when frequency and loss data rest on rough foundations. Repeat simulations across varied assumptions to separate **Monte Carlo sampling error** from **model and data uncertainty**.

## 7. Estimating the effectiveness of security controls

A major goal of quantification in assurance is supporting decisions: **which controls reduce risk enough to justify investment**, and what evidence is needed to verify real effectiveness?

Controls alter loss in two ways:

1. **Reducing loss frequency or probability:** e.g., phishing-resistant MFA and least privilege cut successful account compromises.
2. **Reducing impact when an incident occurs:** e.g., reliable backups, rapid recovery, and network segmentation limit downtime or blast radius.

Some controls affect both; avoid **double-counting benefits** from the same effect.

### Before-and-after control comparison example

Keeping the 800 million VND average loss per event:

| Metric | Without new control | After control (assumed) |
|---|---:|---:|
| Loss event frequency | 0.8 events/year | 0.2 events/year |
| Expected loss per event | 800 million VND | 800 million VND |
| **ALE** | **640 million VND/year** | **160 million VND/year** |
| ALE reduction vs. baseline | — | **480 million VND/year** |
| Incremental annual control cost | — | **120 million VND/year** |
| **Expected annual net benefit** | — | **360 million VND/year** |

Calculation:

```text
ALE_before = 0.8 × 800 million = 640 million VND/year
ALE_after  = 0.2 × 800 million = 160 million VND/year

Expected loss reduction = 640 - 160 = 480 million VND/year
Expected net benefit = 480 - 120 = 360 million VND/year
```

This result is valid **only if there is sound basis that the control reduces frequency from 0.8 to 0.2**. The decision problem therefore hinges on evidence of control effectiveness and assumption uncertainty, not just multiplication.

You may inspect the expected benefit-to-cost ratio:

```text
Expected benefit / annual control cost
    = 480 / 120
    = 4
```

A ratio of 4 simply states that **the model estimates loss reduction at four times annual cost** under its assumptions; it does not guarantee realized savings and does not automatically account for multi-year cash flows, resource constraints, change risks, or indirect costs.

### Threshold analysis to avoid intuition-driven investments

Control cost is 120 million VND/year, and expected loss per event is 800 million VND. The control yields **non-negative expected benefit** if it cuts frequency by at least:

```text
Required frequency reduction
  = 120 million / 800 million
  = 0.15 events/year
```

That means `ARO_after ≤ 0.65` events/year (down from baseline `0.8`), holding other variables fixed with no extra costs/benefits. This provides an easily explainable **decision threshold**: if evidence indicates the control can hardly cut frequency by more than 0.15 events/year, reconsider the option or examine unmodeled benefits/costs.

For multi-year controls involving upfront capital, ongoing operations, and effectiveness decay over time, **discounted cash flow** can be used. Publish the discount rate, evaluation horizon, cost timing, impact assumptions, and residual-risk handling.

## 8. Quantification cannot ignore tail risk

Two options both having ALE = 500 million VND/year can behave completely differently:

- **Option A:** many minor incidents, each causing minimal disruption.
- **Option B:** almost no incidents, except an occasional catastrophic event.

An organization able to absorb A might **fail to survive B**, despite equal expected values. Therefore examine **high percentiles, threshold-exceedance probabilities, and recoverability**.

Questions to ask:

- What is the probability total loss exceeds contingency budgets or risk tolerance thresholds?
- Can one event disrupt multiple services simultaneously, making losses **correlated**?
- Are losses **capped** by contracts, insurance, or operational limits? Which caps are merely expectations?
- Are events linked via shared vulnerabilities, shared vendors, or coordinated campaigns?
- When tail data is missing, how does the conclusion change if assumed maximum loss increases?

**Expected loss is not the whole of risk appetite.** Risk governance must also test scenarios breaching RTO/RPO, legal obligations, or impacts that cannot be reliably monetized.

## 9. Sensitivity checks and model quality

A model can be arithmetically right yet wrong for decision-making. Before presenting a figure to the risk owner, check **which variables drive the result** and whether changing assumptions flips the conclusion.

### Simple sensitivity analysis example

Keeping `SLE = 800` million VND and `ARO_before = 0.8`, with control cost = 120 million VND/year, vary only the `ARO_after` assumption:

| Post-control ARO (events/year) | Post-control ALE (million VND/year) | ALE reduction (million) | Expected net benefit (million/year) |
|---:|---:|---:|---:|
| 0.1 | 80 | 560 | 440 |
| 0.2 | 160 | 480 | 360 |
| 0.4 | 320 | 320 | 200 |
| 0.6 | 480 | 160 | 40 |
| 0.7 | 560 | 80 | **−40** |

The table shows **frequency-reduction effectiveness** is the pivotal variable. Without credible operational data or control assessment for `ARO_after`, the investment decision must be flagged as heavily assumption-dependent, even though the math is exact.

### Types of uncertainty

| Type | Example | How to handle |
|---|---|---|
| **Lack of knowledge (epistemic)** | Only two past incidents and incomplete log history | Gather more data, clarify sources/scope, use documented ranges/expert judgment |
| **Natural variability (aleatory)** | Event count and cost per event vary year to year | Probability distributions, simulation, and percentiles |
| **Model uncertainty** | Poisson poorly fits campaign-clustered attacks | Compare models, test alternate scenarios, note limits |
| **Control uncertainty** | Unclear how much MFA lowers compromise rate in the real system | Measure effectiveness indicators, test, review, and adjust post-deployment |
| **Scope uncertainty** | Incomplete inventory of services/tenants or third-party data | Complete inventory and explicitly mark uncovered areas |

Increasing Monte Carlo iterations cannot eliminate all uncertainty. **More simulation trials only reduce numerical sampling error from the chosen model**, never turning weak inputs into strong evidence.

## 10. From numbers to security assurance: Claim – Argument – Evidence

A quantitative conclusion should be framed like an **assurance case** with traceable arguments and evidence.

| Element | Example for `RISK-OPS-04` |
|---|---|
| **Claim** | Privileged account protection and anomaly detection are expected to reduce loss risk from operations compromise within the defined system scope |
| **Argument** | Controls block several compromise paths; logs, tests, and operations support the frequency-reduction assumption; the model maps frequency reduction to loss reduction |
| **Security requirement** | Privileged operational accounts must have strong authentication, least privilege, and appropriate review/alerting processes |
| **Control** | Phishing-resistant MFA where applicable, privileged access management, separation of duties, audit logs, and monitoring |
| **Evidence** | Threat model, IAM config, authN/authZ tests, access reviews, incident history, recovery-time data, audit reports |
| **Quantitative model** | Event definition, ARO/SLE assumptions, distributions, calculation method, sensitivity, and model version |
| **Limitations** | Sparse historical data, incomplete cascading impacts, new control effectiveness not yet observed long-term |
| **Decision** | Select option, request further evidence, or accept residual risk within authority |

```mermaid
flowchart LR
    R["Risk scenario RISK-OPS-04"] --> Q["Security objectives & requirements"]
    Q --> C["Designed/implemented controls"]
    C --> E["Testing, audit & operational evidence"]
    E --> M["Estimate frequency, loss, uncertainty"]
    M --> P["ALE, percentiles, residual risk"]
    P --> D["Investment / risk treatment decision"]
    D --> V["Monitor, verify, calibrate"]
    V --> E
```

**Evidence that a control exists** does not automatically prove **quantitative risk reduction**. For example, a screenshot showing "MFA enabled" supports the claim "MFA is configured," yet concluding "ARO drops from 0.8 to 0.2" requires arguments on attack surface, covered account scope, auth strength, logs, bypass testing, and sourced observational or estimated data.

Separate three distinct claims:

1. **Compliance/control claim:** "100% of accounts in inspected scope have MFA enabled per policy."
2. **Technical effectiveness claim:** "The authentication flow permits no bypasses across defined test scenarios."
3. **Risk-impact claim:** "The control is expected to reduce loss-event frequency per the stated model and uncertainty."

These three claims require different evidence sources and cannot be inferred automatically from one another.

## 11. Auditable quantitative record keeping

A risk record must store **variables, units, derivations, and evidence versions**. The YAML below is an **illustrative template**, not measurement from a real system:

```yaml
risk_id: "RISK-OPS-04"
scenario: "Privileged account compromise causes order outage"
scope: "order-service, production, next 12 months"
owner: "<risk-owner>"
currency: "VND"
model_version: "v1.0"
method: "ALE with sensitivity analysis"
inputs:
  baseline_event_frequency_per_year:
    value: 0.8
    source: "<incident-history-and-expert-judgement>"
  expected_loss_per_event_vnd:
    value: 800000000
    source: "<business-impact-analysis>"
  residual_event_frequency_per_year:
    value: 0.2
    source: "<control-effectiveness-assumption>"
  annual_control_cost_vnd:
    value: 120000000
    source: "<approved-budget>"
results:
  baseline_ale_vnd_per_year: 640000000
  residual_ale_vnd_per_year: 160000000
  expected_annual_loss_reduction_vnd: 480000000
  expected_net_benefit_vnd_per_year: 360000000
assumptions:
  - "Expected loss per event remains unchanged by control"
  - "Event frequency and average loss are stable over the horizon"
evidence_refs:
  - "<threat-model>"
  - "<risk-assessment-workpaper>"
  - "<control-test-or-audit-report>"
known_limitations:
  - "Event history sparse; no validated tail-loss model"
  - "Post-control frequency not yet observed in production"
reassessment_triggers:
  - "IAM change, major incident or new operational data"
decision:
  status: "<proposed-approved-or-needs-evidence>"
  approver: "<authorized-owner>"
  review_due: "<date>"
```

Values `0.8`, `0.2`, `800000000`, and `120000000` are for study only. In actual practice, never record a hypothetical assumption as if it were a verified frequency. Accompanying docs should note observation period, event-counting rules, cost formulas, and calibration schedule.

**Auditability** means more than having a results file. Reviewers must be able to trace **data sources → input variable versions → transformations and formulas → outputs → decisions**, while checking whether outputs are presented beyond what evidence supports.

## 12. Who is accountable for models and decisions?

| Role | Responsibility |
|---|---|
| **Developer / Tech Lead** | Describes vulnerabilities, attack paths, architecture, exploitation conditions; implements and tests security controls |
| **Security / AppSec** | Supplies threat models, threat intelligence, testing, exposure assessment, and control efficacy evaluation |
| **Operations / SRE** | Supplies incident records, downtime durations, recovery capabilities, and telemetry |
| **Finance / Business Owner** | Explains business impact, loss valuation methods, and prevents cost double-counting |
| **Risk Analyst / Assurance** | Structures models, defines variables, manages assumptions, uncertainty, and traceability |
| **Risk Owner / authorized leadership** | Decides treatment/acceptance of residual risk within policy and risk appetite |
| **Auditor / independent assessor** | Examines process, evidence trustworthiness, methodology, and conclusion limits; does not become default risk owner |

Risk-reduction decisions should not be driven solely by net monetary benefit. **Legal obligations, customer protection, or mandatory security requirements** must be met even if short-term monetary expected value is low. The risk owner must weigh tolerance thresholds, hard-to-monetize impacts, and model confidence.

## 13. Maintaining continuous quantitative assessment

Risk does not freeze the day a spreadsheet is completed. When architecture, privileged accounts, traffic, data types, or safeguards change, ARO/SLE parameters and distributions can shift.

| Change trigger | Questions requiring reassessment |
|---|---|
| **Add APIs/tenants/assets** | Do affected asset counts, attack surface, and loss per event grow? |
| **Roll out MFA/least privilege** | Is the control applied across full scope with testing and operational evidence? |
| **New or actively exploited vulnerability** | How much have exploitation frequency and conditions changed? |
| **Real incident** | Does observed data alter frequency, duration, and cost estimates? |
| **Backup/restore changes** | Do outage duration and loss-per-event distributions shrink or grow? |
| **Partner or infrastructure changes** | Are there newly correlated losses or single points of failure? |
| **Audit reports/remediated findings** | Which claims and parameters lack evidence or need recalculation? |

A minimal process should:

1. Link `risk ID` to `security requirement`, `control ID`, `evidence ID`, and `model version`.
2. Collect new operational, CI/CD, audit, and incident-response data periodically or upon triggers.
3. Verify new data shares the same definitions and scope as the baseline sample.
4. Re-run the model, compare against baseline, and document factors driving changes.
5. Reassess residual risk, action plans, exceptions, and next review dates.
6. Store updated outputs with decisions, approvers, and follow-up verification conditions.

Metrics for **quantitative governance quality** may include the share of high-risk scenarios with current models, share of key parameters with evidence sources, number of overdue model assumptions, variance between forecasts and observed data after sufficient cycles, or share of control recommendations with post-deployment effectiveness tracking.

## 14. Common mistakes and how to avoid them

| Mistake | Why it is dangerous | Better practice |
|---|---|---|
| **Multiplying two 1–5 scores and calling it probability** | Ordinal scales carry no probabilistic or monetary meaning | Define units and use grounded data |
| **Equating ARO with probability of ≥1 event** | Frequency can exceed 1 and is not a probability | Choose an event-count model; compute probability under stated assumptions |
| **Using CVSS as monetary loss** | CVSS measures technical severity, not enterprise harm | Combine asset, impact, exploitability, and real data |
| **Using single point estimates only** | Hides tails and uncertainty | Analyze scenarios, distributions, sensitivity, and limits |
| **Running millions of simulations then claiming certainty** | Monte Carlo cannot fix flawed assumptions | Validate model/inputs, compare sensitivities, and update |
| **Double-counting revenue, profit, and downtime costs** | Inflates expected loss | Build a loss taxonomy and inspect each component |
| **Treating control presence as quantitative effectiveness** | Configuration alone doesn't prove ARO/SLE reduction | Gather design, implementation, and operational evidence |
| **Averaging low/base/high scenarios without weights** | Lacks statistical expectation basis | Compute expectations only with defined, grounded weights |
| **Ignoring rare catastrophic risks** | Can exceed tolerance despite low ALE | Evaluate high percentiles and threshold-exceedance probability |
| **Updating figures without versioning** | Makes past decisions unauditable | Save model version, data sources, method, and approvals |
| **Letting one party both calculate and approve residual risk** | Conflict of interest, missing authority | Separate technical owners, assessors, and decision-makers |

## 15. Practical checklist for a real scenario

When applying quantitative assessment in a security assurance program, verify:

- [ ] Described a **concrete loss scenario**, assets, security objectives, scope, and horizon.
- [ ] Distinguished threat attempts, loss events, frequency, probability, and loss severity.
- [ ] Each variable has clear **units**, data sources, observation period, and assumptions.
- [ ] Loss categories are consistently defined with no double-counting.
- [ ] Identified missing data, biases, and model uncertainty.
- [ ] Formulas or code checked for unit consistency and sanity of results.
- [ ] Performed scenario/sensitivity analysis; where needed, distributions and tail-risk metrics.
- [ ] Proposed controls link to requirements, threat paths, and frequency/impact reduction mechanisms.
- [ ] Controls have testing/audit evidence; unmeasured efficacy assumptions are transparently flagged.
- [ ] Compared cost, expected benefit, residual risk, and decision limits.
- [ ] Appropriate risk owner reviewed or approved within authority.
- [ ] Recorded `risk ID`, evidence sources, model version, and operational reassessment triggers.

**Key takeaway:** **Quantitative methods** turn "how big is this risk?" into estimates with explicit units and transparently presented uncertainty. In security assurance, numbers are useful only when tied to **real risks, security controls, testing/audit evidence, and operational outcomes**. The ultimate goal is helping the organization select well-grounded risk treatments—**without hiding data and model limits**—and continuing to measure and calibrate after every change.
