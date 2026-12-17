# Evidence Sampling

When evaluating a control, risk governance teams frequently need to examine evidence demonstrating that the control was executed over a period of time. For example, to inspect an access approval process, an assessor may review access provisioning requests raised during a quarter. When transaction volumes are large, inspecting 100% of items can consume excessive time and resources. **Evidence sampling** is the method of selecting a subset of units from a defined population for inspection, gathering information on how the control operated.

Sampling focuses effort on a manageable scope, yet results hold meaning only when the population is completely defined, the selection method fits the objective, and deviations are properly evaluated. A small convenience sample can miss high-risk cases; an incomplete population list can make test results appear better than reality.

In information security risk governance, evidence sampling supports assessing operating effectiveness of controls, verifying process compliance, detecting exceptions, and providing grounds to decide whether to expand testing or reassess risks. This lesson explains how to design, select, inspect, and evaluate samples in an explainable and traceable manner.

## Learning Objectives

After completing this lesson, learners can:

- Explain the purpose and limitations of evidence sampling.
- Define populations, sampling units, sampling frames, and inspection periods.
- Distinguish statistical and non-statistical sampling, as well as common selection methods.
- Identify factors influencing sample size and result confidence levels.
- Execute the sampling process, inspect items, and document deviations.
- Evaluate sample results, extrapolation limits, and needs to expand testing.
- Compile reproducible sampling records suitable for governance and audits.

## 1. What is Evidence Sampling?

**Evidence sampling** is the process of selecting a subset of units from a defined population and inspecting those selected units to gather evidence about a target characteristic or activity. In information security controls, the characteristic under test may be whether approval preceded provisioning, whether backups were verified, whether system changes were approved, or whether alerts were handled within SLAs.

For example, an organization has 800 access change requests in a quarter. The assessment team wants to verify whether requests were approved by an authorized person before access was granted. Instead of inspecting all 800 requests, the team can select a sample via a defined method and inspect evidence for each selected request.

Sample results provide information about the inspected units and, depending on the sampling method, may support inference about the population. However, sampling does not guarantee detecting every deviation. Clearly document the method, sample size, testing criteria, and conclusion limitations.

### 1.1. Core Terminology

| Term | Meaning | Example |
|---|---|---|
| Population | All units within the scope under assessment | All access provisioning requests occurring in the quarter |
| Sampling unit | An individual item selected for inspection | One access request with its approval record |
| Sampling frame | List or data source used to select units | Complete report of requests from the identity management system |
| Sampling period | Timeframe represented by the population | From April 1 to June 30 |
| Sample size | Number of units selected for inspection | 40 requests |
| Testing criteria | Conditions determining pass or fail for a unit | Valid approval exists prior to provisioning timestamp |
| Deviation | Case failing to meet control criteria | Access granted prior to approval |
| Observed deviation rate | Number of deviating units divided by total inspected units | 2/40 = 5% in the sample |

### 1.2. Evidence Sampling vs. Control Evidence

Control evidence consists of documents, data, or traces showing a control was designed, implemented, or operated. Sampling is a method for choosing a portion of evidence to inspect. Example:

- Evidence: provisioning logs and approval tickets.
- Population: all access requests in the period.
- Sampling unit: one access request with related traces.
- Criteria: properly authorized approval preceding provisioning.

Do not confuse picking a few arbitrary files from a folder with methodical sampling. Assessors must know which population those files represent, how they were selected, and what conclusions the results can support.

### 1.3. When Should Sampling Be Used?

Sampling is appropriate when:

- The population contains many recurring transactions or events.
- Full inspection is infeasible in time or resources.
- The goal is to evaluate control execution over a period.
- The population can be defined and evidence collected for each selected unit.

Do not rely solely on sampling when verifying the entirety of a small high-risk group, when obligations mandate 100% testing, or when a single event could cause severe consequences. In such cases, inspect 100% of the critical group, combine sampling for the remainder, or use data analytics to screen the entire population.

## 2. Designing a Sampling Plan

Before selecting a sample, assessors must clarify the question to answer. A sampling plan does not start with "how many records should we check?"—it starts with the control objective and the type of conclusion required.

### 2.1. Defining the Inspection Objective

Objectives must specify which control is evaluated and which characteristic is verified. Examples:

- Verify access requests are approved prior to provisioning.
- Verify critical configuration changes are tested and approved.
- Verify security alerts are assigned and handled within deadlines.
- Verify backups are executed and have restore test results.
- Verify terminated employee accounts are disabled on time.

One control may have multiple attributes. If the goal is checking approval, permission correctness, and revocation upon role transfer, define distinct criteria for each so a single "pass" does not mask an untested dimension.

### 2.2. Defining the Population

Population is the complete set of in-scope units under assessment. Define:

- Unit type: transaction, account, change, alert, backup run, or vendor record.
- Originating system or unit generating data.
- Time period.
- Inclusion and exclusion conditions.
- Count of units and how count is verified.

For example, when assessing access approvals in Q2, the population may be all completed access grant, change, and elevation requests in the quarter. Decide whether emergency requests, service accounts, temporary access, and canceled requests are included. Document this decision aligned with the inspection objective.

### 2.3. Verifying Sampling Frame Completeness

The sampling frame must accurately reflect the population. If a report pulls data from only one application while the control applies to multiple applications, the sample does not represent the declared scope.

Verify completeness by:

- Reconciling counts against independent reports or other system sources.
- Checking time ranges, timestamps, and filter conditions.
- Detecting duplicate, missing, or excluded records.
- Confirming in-scope account, transaction, or system types are present.
- Comparing against asset inventories or authoritative data sources.

If completeness cannot be proven, state limitations and assess impact on conclusions. Never silently treat an incomplete list as a full population.

### 2.4. Defining the Sampling Unit

The sampling unit must align with the inspection criteria. Examples:

- For access approvals, a unit may be one access request with its approval record and execution log.
- For backups, a unit may be one backup run for a system or one restore test.
- For alert handling, a unit may be one alert generated in the period, including creation, assignment, and resolution outcome.
- For vendor reviews, a unit may be one vendor or one vendor review cycle.

If the unit is too broad, assessors struggle to identify which exact criterion is evaluated. If too granular, required evidence gets fragmented and loses context. Clearly define which records constitute one unit.

## 3. Sampling Selection Methods

Selection methods must suit the objective, population, risk, and generalizability of results. Two major categories are statistical and non-statistical sampling.

### 3.1. Statistical Sampling

Statistical sampling uses probability theory to select units and evaluate results. Properly designed, it allows estimating population deviation rates and quantifying sampling risk under explicit assumptions.

Common selection techniques:

- **Simple random sampling:** every unit in the population has an equal chance of selection. Requires a complete list and a reproducible random selection method.
- **Systematic sampling:** pick a random starting point and select every *k*-th unit in the list. Check that the list has no periodicity skewing results.
- **Stratified sampling:** divide the population into relatively homogeneous strata, then sample within each stratum. For example, separate privileged accounts from regular accounts.
- **Cluster sampling:** select certain clusters and inspect units within chosen clusters. This can cut collection costs, yet requires accounting for inter-cluster variance during inference.

### 3.2. Non-Statistical Sampling

Non-statistical sampling relies on professional judgment, inspection objectives, and risk understanding. Assessors may use:

- **Judgmental / purposive sampling:** select items with important characteristics, such as special privileges, high-value transactions, or emergency changes.
- **Convenience sampling:** select easily accessible records. This carries high bias risk and must not be used to extrapolate deviation rates to the entire population.
- **Risk-based sampling:** prioritize units showing anomalies, sensitive timing, or prior deviations.

Non-statistical sampling can be useful for investigating specific issues or testing critical cases. However, results must be interpreted within the selection's limits. If only high-risk transactions are chosen, the sample deviation rate does not represent the overall transaction deviation rate.

### 3.3. Comparing the Two Approaches

| Aspect | Statistical | Non-Statistical |
|---|---|---|
| Selection basis | Probability and defined selection rules | Professional judgment and criteria |
| Purpose | Supports quantitative inference about the population | Focuses on specific situations or areas of concern |
| Sampling risk | Quantifiable per design and assumptions | Hard to quantify via probability |
| Data requirements | Typically requires complete sampling frame and reproducible selection | Still requires defined population and documented selection method |
| Limitations | Depends on assumptions, population quality, and execution | Prone to selection bias, difficult to generalize |

Neither approach is automatically superior in every situation. Choose based on the inspection question. Both can be combined: random sampling to evaluate the overall population plus targeted checks on high-risk items outside the random sample. Report both parts separately to avoid mixing results.

## 4. Determining Sample Size

Sample size is the number of units chosen for inspection. It must be sufficient to support assessment goals while remaining feasible within resources. Do not apply a single rigid number across all controls or periods.

### 4.1. Influencing Factors

| Factor | Impact on Sample Size |
|---|---|
| Desired confidence level | Higher confidence typically requires a larger sample |
| Expected deviation rate | Higher expected deviations typically require more information |
| Tolerable deviation rate | Lower allowed deviation typically requires a larger sample |
| Population size and structure | Small, stratified, or heterogeneous populations may need tailored selection |
| Risk level | Controls tied to high risks typically require deeper testing |
| Intended use of results | Quantitative inference needs tighter design than exploratory checks |
| Data reliability | Hard-to-collect or incomplete evidence may raise verification needs |
| Testing cost | Resource constraints must be weighed and documented |

### 4.2. Sample Size in Statistical Sampling

For attribute testing, assessors typically care about the population deviation rate. Statistical design requires specifying upfront:

- **Confidence level:** degree of confidence established for the statistical conclusion per design.
- **Expected deviation rate:** initial estimate of deviations likely to appear.
- **Tolerable deviation rate:** maximum deviation rate the assessor can still accept for the specific objective.
- **Population size:** number of units in scope.
- **Selection and allocation method:** simple random, stratified, or other design.

When expected deviation approaches tolerable deviation, distinguishing the two becomes harder and typically demands a larger sample. Higher confidence increases sample size. For very large populations, multiplying population size several-fold does not necessarily scale sample size proportionally; for small populations, population size has a notable effect.

Computing statistical sample sizes should use methods or tools matching the test type and assumptions. Records must preserve parameters, tool/table versions, and calculations. Do not pick a habitual sample size and label it statistical without a probabilistic basis.

### 4.3. Non-Statistical Sample Size

For non-statistical sampling, assessors set sample size using risk level, population homogeneity, control understanding, objectives, and resources. State the rationale for the chosen count, covered groups, and conclusion limits.

For example, the team may pick several access requests from each month and each system to ensure different phases are examined. This is a judgmental sample and should not be presented as a statistical estimate of the population deviation rate.

### 4.4. Do Not Equate Large Sample Size with Certain Conclusions

A large sample can still mislead if the sampling frame is incomplete, selection is biased, or inspection criteria are inconsistent. Conversely, a small purposive sample can effectively uncover a severe issue yet cannot prove how widespread it is.

Conclusion quality depends on the full design: objective, population, unit, selection method, sample size, criteria, evidence, and deviation evaluation.

## 5. Executing the Sampling Process

The workflow below ensures selection and inspection remain reproducible:

1. Define inspection objective and linked control.
2. Define population, testing period, and sampling unit.
3. Obtain sampling frame and verify completeness.
4. Choose sampling method and determine sample size.
5. Document selection method, starting point, or random seed if applicable.
6. Extract selected unit list and save reference IDs.
7. Collect evidence for each unit.
8. Inspect against uniform criteria and record results.
9. Classify deviations, clarify root causes, and assess impact.
10. Summarize results, state limitations, and propose follow-up actions.

<CodeBlock language="mermaid" editable>
flowchart TD
    A["Inspection objective"] --> B["Define population and unit"]
    B --> C["Verify sampling frame"]
    C --> D["Select method and sample size"]
    D --> E["Select units"]
    E --> F["Collect and inspect evidence"]
    F --> G["Record deviations"]
    G --> H["Evaluate results and limits"]
    H --> I["Report and follow-up actions"]
</CodeBlock>

### 5.1. Recording Sample Selection

For statistical samples, save the selection generation method, population list at selection time, parameters, and reproduction steps. For non-statistical samples, save judgment criteria, prioritization rationale, and how essential segments were covered.

Never substitute a selected unit merely because records are hard to locate or results look unfavorable. If a unit lacks evidence, record this as a potential deviation or scope limitation and process per defined criteria. If replacement is strictly required because an item falls outside the population or due to data error, record the reason and handling.

### 5.2. Inspecting Each Unit

Apply identical criteria to every unit in the sample. For each unit, record:

- Unit ID or identifier.
- Evidence source and collection date.
- Tested criteria.
- Pass, fail, or inconclusive result.
- Deviation description and linked evidence.
- Inspector and inspection date.
- Supplemental verification actions if needed.

If criteria change mid-test, assess the impact on already-inspected units and re-test if needed to maintain consistency.

## 6. Evaluating Sample Deviations

A deviation occurs when an inspected unit fails to meet defined criteria. Distinguish control deviations from evidence deficiencies or testing limitations.

### 6.1. Classifying Deviations

Examples for an access approval control:

- Missing approval.
- Approval occurred after access was provisioned.
- Approver lacked authority.
- Provisioned permissions differed from approved scope.
- Insufficient evidence to verify timestamp or actor.
- Missing or untraceable record.

Missing evidence may reflect that the control was not performed, or that it was performed without retaining required records. Both require remediation; the team must verify before concluding root cause.

### 6.2. Distinguishing Exceptions from Non-Applicable Errors

Not every record discrepancy is a control deviation. For example, a request canceled prior to provisioning may fall outside the completed-transaction population, depending on the inspection objective. A date-formatting quirk may not breach approval criteria if timing is proven from another trustworthy source.

Assessors must determine:

- Does the unit belong to the population?
- Do the criteria apply to that unit?
- Does the discrepancy genuinely indicate control failure?
- Does reliable alternative evidence exist?
- Is classification consistent with other units?

### 6.3. Observed Deviation Rate

For attribute testing, the observed deviation rate in the sample is computed as:

\[
\text{Observed deviation rate} =
\frac{\text{Number of deviating units}}{\text{Total units inspected}}
\times 100\%
\]

For example, the assessment team inspects 40 access requests and finds 2 lacking pre-provisioning approval. The observed deviation rate is:

\[
\frac{2}{40}\times 100\%=5\%
\]

The 5% figure describes the inspected sample. With non-statistical sampling, one cannot automatically conclude exactly 5% of the population deviates. With statistical sampling, consider design, confidence level, and sampling risk before extrapolating.

### 6.4. Investigating Root Cause and Scope

For every deviation, investigate root cause and potential impact on other units. A deviation may stem from:

- Performers misunderstanding criteria or lacking training.
- Unclear approval workflows or skipped handoff steps.
- Tooling allowing provisioning prior to approval.
- Incomplete population data or evidence records.
- Emergency exceptions lacking post-implementation review.

If a defect could have widespread impact, expand testing or analyze the entire relevant dataset. Never just log a deviation percentage while ignoring individual severity.

## 7. Evaluating Results and Sampling Risk

Sampling risk is the possibility that a conclusion based on a sample differs from the conclusion reached by inspecting the entire population. For example, a sample might miss rare but severe deviations. This risk exists even when assessors follow procedures properly.

Alongside sampling risk lies **non-sampling risk**, arising from wrong criteria, misinterpreting evidence, misfiltered data, or improperly executed procedures. Increasing sample size does not cure non-sampling errors.

### 7.1. Evaluating by Sampling Type

- For statistical samples, compare results against criteria and deviation tolerances, applying statistical estimates or bounds matching the design.
- For non-statistical samples, evaluate the nature, severity, and root cause of deviations; limit conclusions to the scope of inspected evidence.
- For purposive samples targeting high-risk items, explicitly report the discovery or investigative intent; do not use the sample rate to represent the entire population.

### 7.2. Zero Deviations Does Not Mean Zero Risk

Finding no deviations in a sample indicates only that inspected units met criteria based on reviewed evidence. The population may still harbor unselected deviations. For statistical sampling, confidence regarding deviation rates depends on sample size and design; for non-statistical sampling, conclusions must be even more cautious.

Furthermore, a control may execute properly yet still fail to adequately mitigate risk due to flawed design. Operating effectiveness testing does not replace design effectiveness assessment.

### 7.3. When Should Testing Be Expanded?

Consider expanding when:

- Severe or high-consequence deviations occur.
- Multiple deviations share a common cause or cluster in one unit.
- Results exceed defined deviation thresholds.
- Population is incomplete or shows signs of omitted data.
- Evidence integrity is questionable.
- Control changed during the period or operated inconsistently.
- Sample results cannot answer the assessment question.

Expansion may include increasing sample size, adding samples in high-risk strata, inspecting a full subgroup, or applying data analytics. Document the rationale and objective of expanded procedures.

## 8. Practical Example: Sampling Access Approval Checks

An organization wants to evaluate a control requiring approval prior to granting access to the customer records management system. During the quarter, the system logged 240 completed access grant or change requests.

### 8.1. Designing the Plan

| Item | Illustrative Plan |
|---|---|
| Objective | Verify granted permissions match scope and hold valid pre-execution approval |
| Population | 240 completed access grant or change requests in the quarter |
| Sampling unit | One request with its approval and provisioning log |
| Sampling frame | Request report from identity management system reconciled with app logs |
| Method | Simple random selection for overall population; targeted checks on emergency requests |
| Criteria | Authorized approver, approval before provisioning timestamp, granted rights match request |
| Evidence | Request, approval, timestamps, provisioning log, and exception records |

Sample size is determined per assessment methodology and required confidence. If statistical methods are used, store sample-size calculation parameters. If judgmental, record selection count rationale and extrapolation limits.

### 8.2. Executing Inspection

For each selected request, the assessor:

1. Verifies request ID and completion timestamp.
2. Checks requester and approver.
3. Determines whether the approver held authority for that permission type.
4. Compares approval timestamp against provisioning timestamp.
5. Reconciles granted permissions against requested and approved permissions.
6. Inspects exception records if it was an emergency request.
7. Logs results and evidence references.

### 8.3. Evaluating Findings

Suppose out of 40 randomly selected requests, 2 lacked pre-provisioning approval. The assessor does not merely log a 5% rate, but verifies:

- Did the two requests belong to the same operations team or two different units?
- Was the emergency procedure misused or lacking post-review?
- Were granted permissions privileged or touching sensitive data?
- Can all logs be queried to find similar occurrences?
- Is the deviation isolated or caused by system settings permitting pre-approval provisioning?

If both cases share a root cause in an emergency workflow, examine 100% of emergency requests in the quarter. Report expanded results separately from the initial sample. The control owner must define corrective actions, deadlines, and verification of restored control operation.

This example illustrates how to structure sampling and handle deviations; sample counts and observed rates are not default thresholds for every organization.

## 9. Documenting and Reporting Sampling Records

Records must suffice for another person to understand why the sample was chosen, reproduce selection if appropriate, and judge conclusion reasonableness.

### 9.1. Minimum Record Contents

| Field | Content |
|---|---|
| Control ID | ID and name of evaluated control |
| Objective | Question or characteristic under inspection |
| Population | Definition, size, source, and timeframe |
| Sampling unit | Exact description of one unit |
| Sampling frame | Data source, extraction date, filters, and completeness check |
| Method | Statistical or non-statistical; specific technique |
| Sample size | Count and determination rationale |
| Selection rules | Selection generation method, stratification, or judgment criteria |
| Testing criteria | Pass, fail, and inconclusive conditions |
| Results | Inspected units, deviations, and referenced evidence |
| Evaluation | Impact, extrapolation limits, and sampling risk |
| Actions | Expansion, remediation, owner, and due date |
| Performers | Sampler, inspector, and reviewer |

### 9.2. Sample Result Table

A working table may use these columns:

| Unit ID | Date | Reference Evidence | Criterion 1 | Criterion 2 | Result | Deviation Notes |
|---|---|---|---|---|---|---|
| REQ-001 | 05/04 | EV-001 | Pass | Pass | Pass | |
| REQ-014 | 12/04 | EV-014 | Fail | Pass | Deviation | Approved after provisioning |
| REQ-027 | 20/04 | EV-027 | Pass | Pass | Pass | |

In real records, replace illustrative IDs with traceable identifiers and protect data per policy. If a criterion cannot be tested due to missing evidence, record "inconclusive" and state verification actions; never mark it as pass.

### 9.3. Presenting Conclusions

Reports should state:

- Inspection objective and scope.
- Method, sample size, and selection rationale.
- Population completeness and limitations.
- Observed results, deviations, and severity.
- Handling or testing expansion performed.
- Qualified conclusions aligned with methodology.
- Actions, owners, and due dates.

Never report merely "inspected 40 records, 95% pass" without stating population, criteria, selection method, and the two failing cases. Percentages without context can drive wrong decisions.

## 10. Roles and Responsibilities

Evidence sampling requires coordination among control owners, data providers, and assessors.

- **Control owner:** confirms objective, scope, and operation; provides evidence sources and explains exceptions.
- **Control operator:** supplies execution records and clarifies executed steps.
- **Assessor:** designs the sample, selects units, inspects evidence, logs deviations, and draws scoped conclusions.
- **Risk owner:** reviews deviation impact, assesses residual risk, and decides actions within authority.
- **Risk governance or internal control function:** guides methodology, checks record quality, and tracks actions.
- **Internal audit or independent assessor:** conducts assessments per assigned scope, standards, and independence.

Assessors must preserve objectivity when selecting samples and classifying results. Control owners may explain evidence yet must not unilaterally drop units from a sample due to unfavorable results.

## 11. Common Sampling Errors

| Error | Risk Created | Mitigation |
|---|---|---|
| Unclear population definition | Sample fails to reflect control scope | Specify systems, period, unit type, and inclusion criteria |
| Incomplete sampling frame | Some transaction groups have zero selection chance | Reconcile against independent data sources and check completeness |
| Selecting easy-to-find records | Introduces bias and hides hard-to-trace cases | Use defined selection method; log every unlocatable item |
| Replacing deviating units | Artificially inflates pass rates | Never swap due to bad results; log and handle per rules |
| Extrapolating high-risk samples to population | Wrong conclusion on overall deviation rate | Report purposive and representative samples separately |
| Habitual sample sizes | No basis for confidence or coverage | Record sizing factors and rationale |
| Inconsistent criteria | Results across units incomparable | Define criteria upfront and calibrate under control |
| Treating missing evidence as pass | Ignores unproven controls | Classify as "inconclusive" and verify |
| Over-extrapolating | Conclusions exceed design capabilities | State statistical bounds or judgment limits |
| Skipping root cause analysis | Recurring deviations left unaddressed | Analyze root cause, scope, and corrective actions |
| Focusing only on rates, ignoring severity | Severe single deviation downplayed | Assess frequency, nature, and impact per case |

## 12. Practitioner Checklist

Before selecting samples:

- Are inspection objectives and criteria clear?
- Are population and timeframe defined?
- Is the sampling frame complete and reliable?
- Does the sampling unit fit the evidence under test?
- Are method and sample size justified?
- Are selection rules and untestable-unit handling defined?

During inspection:

- Is each unit tested against uniform criteria?
- Do evidence items have proper provenance and scope?
- Are deviations described specifically and referenced?
- Are missing-evidence cases distinguished from passing cases?
- Are there signs of systemic deviation requiring expanded testing?

When concluding:

- Are conclusions properly bounded by the sampling method?
- Are observed rates and interpretations properly stated?
- Have severity and root cause of each deviation been evaluated?
- Are actions, owners, and due dates recorded?
- Are records sufficient for another person to reproduce or review?

## 13. Self-Check

### Question 1

An assessor picks the 20 most recent records because they are easy to access and finds zero deviations. Can one conclude the control operated effectively all year? Why?

**Hint:** No. Convenience sampling focuses on recent records and may miss other timeframes or transaction groups. Define the full-year population, use an appropriate selection method, and state sample limits.

### Question 2

Why verify sampling frame completeness before selecting units?

**Hint:** If the list omits transactions, systems, or account groups, those units have no chance of selection. Results may reflect only present items and skew conclusions.

### Question 3

The team randomly selects 50 access requests and finds 3 lacking approvals. What should the team do before concluding?

**Hint:** Verify each case, classify deviations, check approval timing and authority, identify common root causes, assess impact, and examine sampling design before extrapolating. If systemic issues appear, expand testing.

### Question 4

A team purposively selects all transactions carrying special privileges. Can the deviation rate in this group estimate the deviation rate across all transactions?

**Hint:** No, because the group was chosen by risk characteristics and lacks equal selection probability like a probability sample. Results suit assessing privileged transactions or investigating specific issues and must be reported within proper scope.

### Practice Exercise

Choose a hypothetical control, such as access approval, vendor review, change management, or alert handling. Draft a sampling plan:

| Item | Requirement |
|---|---|
| Objective | State control characteristic to test |
| Population | Define unit type, timeframe, and estimated size |
| Sampling frame | State data source and completeness verification method |
| Sampling unit | Describe records or events constituting one unit |
| Method | Choose statistical or non-statistical and explain why |
| Sample size | State determination basis, assumptions, and limits |
| Criteria | Write pass, deviation, and inconclusive conditions |
| Evaluation | State deviation handling and test-expansion triggers |
| Records | Determine data to save so others can re-verify |

After drafting the plan, verify whether another person can reproduce the population, selection, and testing criteria from your records. If not, add missing definitions, sources, or selection rules.

## Key Takeaways

Evidence sampling selects a subset of units from a population to inspect evidence on a control characteristic. Results are reliable only when objectives, populations, units, sampling frames, methods, and criteria are explicitly defined. Statistical sampling can support quantitative inference when assumptions are met; non-statistical sampling aids targeted testing yet requires qualified conclusions. Assessors must log deviations, weigh sampling and non-sampling risk, expand testing when warranted, and retain traceable records.
