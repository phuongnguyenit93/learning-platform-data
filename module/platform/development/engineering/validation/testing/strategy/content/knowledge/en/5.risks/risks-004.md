# Recording Uncertainty and Limitations of Risk Scoring

**Chapter:** Risks  
**Module Scope:** `VALIDATION_TESTING_STRATEGY`

Risk scoring helps the team organize what could harm the product and decide where to focus testing. However, a number like `12` or a label like "high" cannot fully describe the team's level of understanding about a risk. Scores are often generated from estimates, classification scales, and assumptions; data may be missing, situations may change, and risks may depend on one another.

Treating scores as exact truth can lead the team to misprioritize, overlook rare but severe risks, or create a false sense of security. This lesson explains how to record uncertainty, recognize the limitations of scoring methods, and use results cautiously in a testing strategy.

After this lesson, learners can:

- Distinguish between risk, risk score, and the uncertainty of an estimate.
- Explain why qualitative point scales do not produce exact measurements.
- Record evidence, assumptions, estimation ranges, and confidence levels.
- Recognize common biases and limitations of risk matrices.
- Use uncertainty information to select testing activities, mitigation measures, and reassessment timing.

## 1. Risk and Risk Score Are Two Different Things

Risk is the possibility that an uncertain event or condition occurs and causes consequences to objectives. In software testing, risks can relate to the product or the project process.

- **Product risk:** software may behave incorrectly or fail to meet quality attributes. Examples: transactions recorded twice, data leaked, checkout page responding too slowly.
- **Project risk:** development or testing activities may miss plan targets. Examples: test environment unavailable, lack of representative data, or business specialists unavailable at the right time.

A risk score is a simplified representation to support comparison or categorization. A common model is:

\[
\text{Risk Score} = \text{Likelihood Score} \times \text{Impact Score}
\]

For example, the team scores likelihood as 3 and impact as 5, resulting in a risk score of 15. The number 15 is the outcome of the scoring convention chosen by the team. It does not mean the risk has a 15% probability, nor does it mean its consequence is three times larger than a risk scoring 5.

To understand a score, readers need to know at least the scale, definitions of each level, assessment timeframe, context, evidence, and assumptions used.

## 2. Where Does Uncertainty Lie?

Uncertainty is the degree of indeterminacy in understanding or estimating a risk. The team may not know the exact defect frequency, damage extent, blast radius, or control effectiveness.

For example, the team rates the likelihood of payment callback failure as "possible." However, historical data contains only a few test runs, lacks high-load metrics, and has not fully verified how the vendor resends callbacks. The likelihood score might be 3, yet the confidence level of this estimate is low.

Therefore, record two pieces of information separately:

- **Estimated risk level:** whether the team rates the risk as low, medium, or high on the agreed scale.
- **Confidence level of the estimate:** how strongly current evidence and understanding support that assessment.

A risk scored low with low confidence needs further examination. "No evidence showing the bug happens frequently" is not synonymous with "evidence showing the bug rarely happens."

### 2.1. Distinguishing Epistemic Uncertainty and Aleatory Variability

Two sources of uncertainty can be distinguished to choose how to handle them:

- **Epistemic uncertainty (lack of knowledge):** arises because the team lacks sufficient data or does not fully understand the system. Example: not yet knowing how the payment service handles duplicate callbacks. This uncertainty can be reduced through research, measurement, experimentation, and gathering more evidence.
- **Aleatory variability (natural randomness):** arises from the inherent variability of operations. Example: user traffic fluctuates hourly, network latency shifts with connection conditions. Variability can be described with distributions or observed ranges; it usually cannot be eliminated completely.

In practice, both sources can coexist. Traffic both varies naturally and may be poorly estimated because the team lacks peak-season data. Distinguishing them tells the team whether to gather more information or prepare the system to withstand variation.

### 2.2. Questions That Expose Uncertainty

When assessing a risk, ask:

- Is the estimate based on actual data, expert opinion, or assumptions?
- Is the data large, recent, and representative enough for the target deployment environment?
- Are any parts of the system or dependency chain unobserved?
- How wide is the range of plausible consequences?
- Which assumptions, if wrong, would alter the risk ranking?
- Are there events or measurements that can confirm or refute the assumptions?

Not every question requires a number. Explicitly noting what is unknown and how to find out is often more valuable than producing a seemingly precise estimate with no basis.

## 3. Limitations of Scales and Risk Matrices

A risk matrix typically places likelihood on one axis and impact on the other. Each axis is divided into several levels, and cells are then labeled or color-coded such as low, medium, high, and very high.

Illustrative scale example for a release cycle:

| Likelihood score | Reference description within one release cycle |
|---:|---|
| 1 | Rare: under 5% |
| 2 | Unlikely: from 5% to under 20% |
| 3 | Possible: from 20% to under 50% |
| 4 | High likelihood: from 50% to 80% |
| 5 | Almost certain: over 80% |

The intervals above are examples only. Organizations need to tailor them to system type, data, and timeframe. If the team has no basis for estimating probabilities, use qualitative descriptions and state explicitly that it is expert judgment rather than pretending rates have been measured.

An impact scale also needs definitions tied to consequences, for instance:

| Impact score | Reference description |
|---:|---|
| 1 | Very minor: limited effect, easy to resolve, does not disrupt main flows |
| 2 | Minor: affects a small group, clear temporary workaround exists |
| 3 | Moderate: disrupts an important feature or requires notable intervention |
| 4 | Major: affects many users, causes service disruption or significant loss |
| 5 | Critical: data loss, major damage, safety impact, or breach of major obligations |

Impact definitions must reflect context. For one system, a few minutes of downtime may be acceptable; for another, the same downtime could cause critical consequences.

### 3.1. Scales Are Usually Ordinal

In many matrices, levels 1 to 5 only indicate order from low to high. The distance between levels 1 and 2 is not necessarily equal to the distance between levels 4 and 5. This is an ordinal scale, not an equal-interval measurement scale.

Consequently, multiplying `likelihood × impact` is a useful ranking convention in some contexts, but not a mathematically exact measure of loss. Two risks can both score 5 yet differ vastly: one is almost certain to cause minor inconvenience (5 × 1), while the other is rare yet could cause critical damage (1 × 5).

If the team uses actual probability ranges or damage values, explain clearly how they map to points. Do not attribute quantitative meanings to ordinal numbers that they do not possess.

### 3.2. Boundaries Between Levels Can Alter Conclusions

An estimate lying near a boundary may be placed into two different levels simply due to the scorer's interpretation. For instance, a 19% probability might be scored 2, whereas 20% gets scored 3. A tiny difference in estimate can sharply shift a cell's color.

To limit this issue:

- Clearly define intervals and examples for each level.
- Allow recording ranges or intermediate levels when data is insufficient.
- State reasons explicitly when placing a risk near a boundary.
- Check whether small shifts in assumptions change the decision.

### 3.3. Composite Scores Can Mask Consequence Types

A single composite score can strip away vital information about the nature of consequences. Data loss risk, privacy breach risk, and slow UI response risk might all land in the same "high" bucket, yet their controls and authorized decision-makers differ completely.

Keep important impact dimensions separate when needed, such as impact on users, data, finance, legal, safety, and operations. Mandatory constraints or severe consequences should not be offset by favorable scores in another dimension.

### 3.4. Matrices Cannot Capture Relationships Between Risks

Risks often have dependencies. A network glitch can delay callbacks, triggering retries, raising load, and leaving order states inconsistent. Assessing each risk independently can cause the team to miss cascading effects or double-count the same root cause.

For critical dependency chains, describe cause-and-effect relationships using flow diagrams or scenario analysis. Individual scores are only part of the picture.

## 4. Recording Uncertainty in the Risk Profile

A useful risk profile tells readers what the team assessed, on what basis, and what remains unknown. Alongside likelihood and impact scores, record the following information:

| Information field | Content to record |
|---|---|
| Risk description | Cause, event that may occur, and consequence |
| Scope and timeframe | Components, user groups, environments, and assessment window |
| Score or risk level | Outcome on the agreed scale |
| Evidence | Metrics, past incidents, test results, documentation, or expert judgment |
| Assumptions | Conditions temporarily assumed true to make the estimate |
| Confidence level | High, medium, or low with rationale |
| Range or scenarios | Best case, typical, plausible worst case, or different situations |
| Unknowns | Missing information and its potential impact on conclusions |
| Control measures | Ways to reduce likelihood or mitigate consequences |
| Residual risk | Risk level after applying control measures |
| Owner and review date | Monitor, update schedule, and conditions triggering early review |

### 4.1. Using Defined Confidence Levels

Three simple levels can be used:

- **High:** recent, sufficiently representative data directly related to the environment or behavior being evaluated; key assumptions have been verified.
- **Medium:** some relevant data or evidence exists, but limited in scale, recency, or representativeness.
- **Low:** primarily based on assumptions, opinions, or sparse, outdated, or significantly mismatched data relative to the expected context.

This is also a qualitative scale, so rationale must be recorded. Two scorers may interpret "medium" differently without shared criteria. When comparing across multiple teams, align on definitions and examples upfront.

Do not automatically add an uncertainty score into the risk score using an arbitrary formula. Instead, display the risk score and confidence level side by side, then decide needed actions. A high-score, low-confidence risk may require immediate controls while gathering more evidence. A low-score, low-confidence risk also needs examination to avoid blind spots.

### 4.2. Recording Ranges and Scenarios Instead of a Single Number

When possible, record an estimation range or a few scenarios:

- **Favorable scenario:** good conditions, controls operate as expected.
- **Typical scenario:** most likely conditions based on current evidence.
- **Plausible adverse scenario:** one or more key assumptions fail, increasing consequences.

For instance, recovery time for a dependent service might be estimated at 5–10 minutes under normal conditions, but could stretch to 30–60 minutes if the vendor suffers a widespread outage. Recording both scenarios helps the team see the consequence span and the need for contingency options.

Do not invent numeric ranges merely to make the profile look thorough. Ranges must have a basis or be explicitly labeled as assumptions requiring verification.

## 5. Example: Assessing Payment Callback Risk

Suppose an online store receives callbacks from a payment gateway to update transaction statuses. If callbacks are dropped or processed repeatedly, orders may end up in the wrong state or transactions may be recorded multiple times.

### 5.1. Initial Assessment

The team uses the defined 1–5 likelihood and impact scales for one release cycle:

| Component | Illustrative assessment |
|---|---|
| Cause | Callbacks delayed, dropped, or resent under unstable network conditions |
| Event | System fails to process callbacks exactly once or fails to reconcile statuses |
| Consequence | Orders hold wrong status, customers receive wrong notifications, or manual transaction handling is triggered |
| Likelihood | 3 – Possible |
| Impact | 5 – Critical |
| Risk score | 15 – high level under the assumed matrix |
| Confidence | Low – sparse test data only, high load not simulated, and vendor resend behavior not fully verified |
| Assumptions | Vendor may resend callbacks; a single transaction may generate multiple notifications |
| Unknowns | Callback ordering, maximum retry window, and behavior when acknowledgments are lost |

A score of 15 places the risk into the priority group. Low confidence indicates the team does not yet understand the mechanism well enough to conclude likelihood is accurate. Do not interpret 15 as a probability or use it to claim the risk has been quantified.

### 5.2. Gathering More Evidence

The team can reduce uncertainty through the following activities:

1. Inspect API contract documentation and verify callback retry rules with the vendor.
2. Create integration tests for duplicate callbacks, out-of-order callbacks, and callbacks arriving past timeout.
3. Simulate connection loss between the vendor sending the notification and the store recording the outcome.
4. Test duplicate processing handling using transaction identifiers and idempotency mechanisms.
5. Reconcile logs, transaction records, and order statuses to spot discrepancies.

Once new evidence arrives, the team updates scores, confidence, assumptions, and control measures. If evidence shows lower likelihood, the score may drop; however, severe consequences still require control through appropriate design and testing.

### 5.3. Selecting Measures and Testing

Measures may include storing processed callback identifiers, ensuring status updates are idempotent, reconciling transactions, and alerting on inconsistent states. Tests must verify both normal behavior and failure, retry, and recovery cases.

After controls are deployed, assess **residual risk**. Do not automatically set the risk score to 0 simply because a handling mechanism was added. Check evidence that the measure actually works and note situations that could still cause consequences.

## 6. Factors That Distort Risk Scores

Scoring involves human judgment. Common biases include:

- **Anchoring on the first number:** participants tend to stick to initial estimates even when new evidence appears.
- **Availability bias:** recent or memorable incidents are rated as more frequent than reality; rare but severe incidents may be downplayed.
- **Over-optimism:** the team underestimates defect likelihood because it believes new designs or controls will surely work.
- **Deadline or target pressure:** scores are lowered to pass release gates more easily or raised to request extra resources.
- **Differences in interpretation:** members use different definitions for "possible", "severe", or "controlled".
- **Double-counting or omissions:** the same root cause is logged as multiple separate risks, or a cascading consequence is overlooked.
- **Unrepresentative data:** metrics from a small test environment are used to extrapolate behavior under real load or different user groups.

To reduce bias, define scales before scoring, require stating evidence and assumptions, invite roles with diverse perspectives, record disagreements, and independently review risks with severe consequences. When needed, use incident data, logs, and experiments to verify judgments.

## 7. From Scores to Testing Decisions

Risk scores help organize work, but testing decisions must also consider confidence, coverage, detectability, and consequences of misses.

| Assessment situation | Appropriate action |
|---|---|
| High score, high confidence | Prioritize mitigation measures and deep testing; track acceptance criteria |
| High score, low confidence | Control immediate risk while collecting evidence to verify assumptions and consequence scope |
| Low score, high confidence | Allocate proportionate testing; continue monitoring as context changes |
| Low score, low confidence | Do not conclude the risk is safe; investigate further if potential consequences are significant or data is missing |

Principles when translating assessments into testing activities:

1. Test mandatory constraints and risks with severe consequences, even if likelihood is rated low.
2. Use uncertainty to pinpoint where exploratory testing, fault-tolerance experiments, load measurements, or contract verification are needed.
3. Choose testing depth based on consequences, blast radius, detectability, and recoverability, not just the product of two numbers.
4. Record untested risks, reasons, approvers, and monitoring measures.
5. Update assessments when test results, new incidents, architectural changes, or environment changes occur.

### 7.1. Distinguishing Inherent Risk and Residual Risk

- **Inherent risk:** risk level before accounting for specific control measures.
- **Residual risk:** risk level remaining after control measures have been applied and evaluated.

Document clearly which measures have been deployed and whether evidence confirms effectiveness. A newly proposed measure has not yet reduced actual risk. If a control is unverified, exercise caution before lowering the residual risk score.

## 8. When to Use Quantitative Analysis?

Qualitative matrices fit situations with sparse data, quick discussions, or high-level sorting of many risks. For critical systems with sufficient data, the team can use quantitative analysis to better understand outcome ranges.

Approaches may include:

- **Probability and consequence intervals:** estimate a range instead of a single value, with data sources and assumptions.
- **Sensitivity analysis:** vary individual assumptions to see which factors shift outcomes or rankings most strongly.
- **Scenario analysis:** evaluate favorable, typical, and plausible adverse situations, including critical dependencies.
- **Monte Carlo simulation:** sample from input distributions to estimate outcome distributions, when sound bases exist for distributions and correlations.
- **Operational data analysis:** use incident frequencies, downtime, defect rates, and actual losses to calibrate estimates.

For example, instead of saying "the service has a 90% chance of recovering within 10 minutes," the team can measure recovery time across multiple trials, report median and high percentiles, and analyze outlier scenarios. If data is sparse or test conditions differ greatly from production, explicitly note applicability limits.

Simulation does not automatically make inputs reliable. If probability distributions, data, or variable relationships are assumed arbitrarily, results can manufacture false precision. Use complex quantitative methods only when they improve decisions and assumptions can be explained and tested.

## 9. Tracking and Updating Risk Assessments

Risk assessment is an iterative activity. A score accurate at planning time can become outdated when the product or environment changes.

Risks should be revisited when:

- Changes occur in architecture, vendors, protocols, or dependent components.
- Traffic, user groups, data types, or deployment environments change significantly.
- New incidents, recurring defects, or evidence contradicting old assumptions emerge.
- A control is altered, disabled, or fails test results.
- New legal, contractual, or service-level commitments arise.
- Approaching a release milestone or scheduled risk review date.

Each critical risk should have an owner, update date, review trigger conditions, and control status. When scores change, record reasons and new evidence so readers understand why priorities shifted.

## 10. Common Mistakes

### 10.1. Treating Scores as Exact Probabilities

A score of 15 from two ordinal scales is not a 15% probability. Explain the scoring method and the limited meaning of the number.

### 10.2. Assuming Low Scores Mean Safe

A low score can result from missing data or optimistic assumptions. Check confidence, potential consequences, and unknowns before reducing testing levels.

### 10.3. Failing to Record the Assessment Timeframe

"Likely to occur" is ambiguous without stating whether it applies to one release cycle, one month, or the entire lifecycle. Every estimate needs a specific timeframe and context.

### 10.4. Collapsing All Consequences into One Score

A total score can hide impact types that require separate handling. Keep critical consequences and mandatory constraints explicitly visible.

### 10.5. Lowering Scores Upon Proposing Controls

A measure on paper does not prove it works. Reassess residual risk only after proper implementation and testing evidence exist.

### 10.6. Failing to Update Assumptions

If new data contradicts old assessments, scores and confidence must be re-examined. Keeping old numbers just because they were previously approved destroys the profile's value.

## 11. Risk Profile Review Checklist

Before using risk scores to decide testing scope or depth, check:

- [ ] Risk clearly describes cause, event, and consequence.
- [ ] Scope, environment, and assessment timeframe are explicitly stated.
- [ ] Likelihood and impact scales have consistent definitions.
- [ ] Evidence, data sources, and assumptions are recorded.
- [ ] Estimate confidence is assessed separately from the risk score.
- [ ] Unknowns and plausible consequence ranges are recorded.
- [ ] Dependent risks and cascading consequences have been considered.
- [ ] Mandatory constraints and severe consequences are not masked by composite scores.
- [ ] Controls have effectiveness evidence; residual risk is assessed separately.
- [ ] Owner, review date, and update triggers are established.

## 12. Conclusion

Risk scoring is a tool to aid discussion and prioritization, not an exact measurement for every situation. Scales are typically ordinal, relying on definitions and judgment; composite scores can obscure consequences, dependency relationships, and unknowns.

To use results responsibly, record evidence, assumptions, timeframes, confidence, and residual risk. When uncertainty is high, identify activities to collect more evidence and keep control levels commensurate with potential consequences. Update assessments when new information arrives so the testing strategy always reflects real-world context.
