# Audit Sampling

Audit sampling is the selection and testing of a subset of items from a population to collect evidence and form conclusions about the characteristics of the population within defined audit scope and objectives. Internal audit frequently uses sampling when it is unnecessary or impractical to test every transaction, account, change, backup job, or control activity.

Sampling enables efficient use of time and resources, yet conclusions always depend on population definition, sampling method, sample size, testing criteria, and deviation evaluation. A sample drawn from an incomplete list or selected in a biased manner can lead to wrong conclusions even if every sampled item is tested thoroughly. Therefore, auditors must design the sample prior to testing, document selection rationale, and explain limitations when extrapolating results.

In risk governance and information security audits, sampling can be used to test access approvals, account reviews, vulnerability remediation, configuration changes, backups, alert handling, vendor assessments, or policy adherence. The goal is not merely finding errors in isolated cases, but assessing whether controls operate consistently within the audited scope.

## Objectives and principles of sampling

Before selecting a sample, auditors must define the audit question to answer. Examples:

- Were privileged access requests during the quarter approved within authority?
- Were in-scope accounts reviewed on schedule and unneeded rights revoked?
- Were critical vulnerabilities remediated within the required SLA?
- Were failed backup jobs detected and resolved?
- Were emergency changes reviewed and retroactively approved per procedure?

The objective determines population type, sampling unit, testing criteria, and extrapolation method. An audit aimed at confirming compliance rates across all transactions requires a different design from an audit investigating root causes of a specific incident.

Key principles:

- **Alignment with objectives:** each selected item must help answer the audit question.
- **Complete population:** the list used for sampling must cover the exact scope and period.
- **Justified selection:** sampling method and sample size must rest on risk, population traits, and required assurance level.
- **Unbiased:** avoid picking only easily accessible items, clean files, or items suggested by the auditee.
- **Consistent criteria:** identical testing criteria must be applied to equivalent items.
- **Bounded conclusions:** extrapolation must align with the sampling method and design.
- **Reproducible:** record population definition, selection method, tested items, and results.

## Fundamental concepts

| Concept | Meaning | Example in information security audit |
|---|---|---|
| Population | Entire set of items within the scope under review | All privileged access requests processed in Q2 |
| Sampling frame | Actual list or data source used to draw the sample | Ticket report exported from the service management system |
| Sampling unit | Smallest element selected and tested | One access request or one account |
| Sample | Items selected from the population | 40 access requests selected for testing |
| Sampling method | Rule for selecting items into the sample | Random, systematic, or judgmental selection |
| Sampling risk | Risk that conclusions from the sample differ from testing the entire population | Sample finds no deviations even though the population has material deviations |
| Tolerable deviation | Maximum deviation rate the auditor can accept for the test objective | Maximum acceptable rate of unapproved access requests defined upfront |

Population and sampling frame are not always identical. The population is the true scope to audit; the sampling frame is the data used to represent that scope. If the ticketing system fails to capture access grants performed outside the formal workflow, the sampling frame may omit critical cases.

## Defining the population before sampling

The population must be defined before drawing a sample. Documentation must state:

1. **Subject:** accounts, transactions, requests, changes, assets, job runs, or review cycles.
2. **Organizational and technical scope:** which units, systems, environments, locations, and vendors are included.
3. **Timeframe:** start date, end date, and date field used to assign items to the period.
4. **Inclusion criteria:** which statuses, transaction types, or objects belong in scope.
5. **Exclusion criteria:** which cases are out of scope and the basis for exclusion.
6. **Data source:** official system of record, report, or query used to generate the sampling frame.
7. **Sampling unit:** which element will be selected and tested.

For example, if the objective is testing quarterly access approvals, the population may include all new grants, modifications, and privilege elevations processed during the period. Pulling only successfully completed requests could omit rejected, canceled, or exception-handled requests. In-scope statuses must align with the audit objective.

### Verifying completeness and accuracy of the sampling frame

Before selecting items, auditors should:

- reconcile total item count against independent reports or sources;
- inspect query filters, dates, time zones, and statuses;
- check for duplicate records, missing IDs, or date gaps;
- trace sample records from the source system into the sampling frame;
- locate cases from source records and confirm they appear in the sampling frame;
- identify off-system transactions or exception workflows;
- save the data extract, query parameters, and generation timestamp.

If the sampling frame is incomplete, increasing sample size will not solve the problem. Auditors must supplement sources, reconstruct the population, or disclose limitations and narrow conclusion scope. A large sample drawn from an incomplete list can still misrepresent the actual population.

## Statistical and non-statistical sampling

Two common approaches are statistical sampling and non-statistical sampling.

### Statistical sampling

Statistical sampling uses probability theory to select samples and evaluate sampling risk. Every item in the population must have a known, design-defined probability of selection. When methodological assumptions and conditions hold, auditors can estimate population characteristics and quantify conclusion uncertainty.

Typical characteristics:

- probability-based selection method;
- sample size determined by confidence level, expected deviation, tolerable deviation, and population size/traits;
- predefined evaluation and extrapolation rules;
- results interpreted alongside statistical bounds and data quality.

Statistical sampling is useful when estimating population deviation rates or monetary misstatement with controlled sampling risk. It does not automatically make results accurate if the population is incomplete, criteria are flawed, or evidence is unreliable.

### Non-statistical sampling

Non-statistical sampling relies on professional judgment and audit objectives rather than probability models for extrapolation. Auditors may target high-risk items, exceptions, high values, critical systems, or anomalous situations.

This approach fits when:

- the goal is investigating root causes or testing specific scenarios;
- the population is small enough for full testing;
- focus on high-risk cases is needed;
- data does not satisfy statistical assumptions;
- supplemental targeted testing is needed alongside a statistical sample.

Non-statistical results should not be presented as precise probabilistic estimates for the entire population. If an auditor judgmentally selects high-risk items, the proper conclusion describes the tested cases and detected risks without automatically extrapolating an overall deviation rate.

## Selection methods

### Random sampling

Every item has an equal or known probability of selection under a defined random mechanism. A random number generator can pick item IDs from the sampling frame. Retain the data source, item list, generation method, and selection output for reproducibility.

Random selection reduces selection bias but does not guarantee every critical subgroup appears sufficiently in a small sample. If the population contains markedly different groups, stratify before selecting.

### Systematic sampling

Auditors pick a random starting point and then select every k-th item at a fixed interval. For example, to select 60 items from 1,200 transactions, the sampling interval is 20; the starting point is chosen randomly within the first interval.

This is easy to execute, but check whether list ordering has periodicity matching the interval. If every 20th item happens to be a transaction from the same unit or day, the sample may be biased.

### Stratified sampling

The population is divided into strata with relatively homogeneous traits, and samples are drawn within each stratum. Stratification criteria may be privilege level, criticality, unit, transaction type, value, vendor, or risk tier.

For example, an access audit may divide accounts into admin accounts, service accounts, and standard user accounts. Admin accounts may be tested 100% or sampled more heavily due to high potential impact. When aggregating results, account for stratum sizes and sample design rather than weighting unequal strata equally.

### Cluster sampling

The population is divided into natural clusters such as branches, departments, or system groups; auditors select certain clusters to test. This saves effort when items are geographically dispersed, though items within a cluster may resemble one another. Thus, testing a few clusters does not necessarily match the coverage of randomly sampling the same item count across the full population.

### Judgmental and risk-based selection

Auditors actively pick items likely to contain deviations or high consequences—such as privileged accounts, emergency changes, overdue vulnerabilities, or critical vendors. This is effective for surfacing issues, provided selection criteria and extrapolation limits are documented.

### Monetary unit sampling (MUS / PPS)

For populations with monetary values, monetary unit sampling selects monetary units across total value, weighting selection toward higher-value items. It can help when auditing payments or security expenditures, but is not the default choice for binary control checks like "approved / unapproved." Use proper design and evaluation rules.

## Choosing the right method

| Method | Strengths | Limitations and considerations |
|---|---|---|
| Random | Reduces selection bias; supports statistical extrapolation when properly designed | Requires complete sampling frame and reproducible tool/process |
| Systematic | Easy to execute; distributes sample across list | Vulnerable to periodicity or ordering patterns |
| Stratified | Ensures review of critical and distinct subgroups | Requires sensible strata and properly weighted aggregation |
| Cluster | Reduces cost for dispersed subjects | Intra-cluster similarity reduces sample efficiency |
| Judgmental / risk-based | Focuses on critical or anomalous cases | Does not natively support statistical population estimates |
| Monetary unit | Focuses on large values in monetary populations | Unsuitable for many control testing objectives |

No single method is optimal for all audits. Selection depends on objectives, population, evidence type, risk, resources, and required extrapolation. Statistical sampling may be combined with targeted judgmental checks, provided scope and meaning of each result group are reported separately.

## Determining sample size

Sample size is the number of items to test. Never pick a fixed number for every audit or base size solely on available time. Sample size must reflect objectives, acceptable sampling risk, population traits, and selection method.

Common influencing factors:

- **Required assurance level:** higher confidence generally demands a larger sample, all else equal.
- **Expected deviation:** higher expected deviation rates generally require larger samples to evaluate.
- **Tolerable deviation:** lower maximum acceptable deviation requires larger samples.
- **Population size:** affects sample size, especially for small populations; however, sample size does not scale linearly with population across designs.
- **Variability:** more heterogeneous populations may require larger samples or stratification.
- **Materiality and risk:** critical controls or severe consequences generally warrant higher testing rigor.
- **Reliability of other evidence:** verified continuous monitoring or other independent checks may affect needed sample scope.
- **Selection method:** statistical, stratified, or cluster designs have distinct size requirements.

For attribute testing, auditors typically examine the rate of items failing a criterion—such as access requests lacking approval. Define expected deviation rate, tolerable deviation rate, and sampling risk before computing sample size using an appropriate method.

For variables/substantive testing, the objective may be estimating monetary misstatement. Sample size must consider population value, variability, expected misstatement, tolerable misstatement, and audit risk. Attribute testing formulas should not be applied to value estimation objectives.

If data is insufficient to estimate expected deviation, auditors may use prior-period data, pilot test results, or suitably conservative assumptions—clearly documented. For small populations, full testing is viable if cost-effective and aligned with objectives.

## Testing individual items

Before testing, define pass/fail criteria and acceptable evidence. For privileged access requests, criteria might include:

- requester is identified;
- business justification and privilege scope are described;
- authorized approver approved prior to provisioning, unless governed by an emergency workflow;
- actual provisioned access matches approved access;
- temporary access expiration is enforced;
- records and logs are retained as required.

Each item needs a test result, supporting evidence, performer, and test date. If evidence cannot be obtained, do not automatically mark the item as passed. Clearly classify missing evidence, untestable items, actual exceptions, or out-of-scope items.

Auditors must avoid shifting criteria mid-test to fit results. If initial criteria prove inaccurate or inapplicable, document the reason, evaluate impact on already-tested items, and obtain approval for methodological adjustments.

## Evaluating deviations and exceptions

A deviation is an instance failing testing criteria. An exception may involve workflow violations, incomplete evidence, improper approval authority, late control execution, or failure to cover the right object.

When a deviation is detected:

1. verify facts and evidence;
2. identify which criterion was not met;
3. distinguish documentation errors from control execution failures;
4. determine root cause and potentially affected scope;
5. assess whether the deviation is systemic or isolated;
6. evaluate impact on control objectives and risk;
7. consider expanding the sample or testing the full related group;
8. discuss with the owner and record responses;
9. propose remediation, accountable owner, and due date.

Not all deviations carry equal severity. A request missing a physical signature yet backed by valid electronic approval may be a record-keeping issue; a privileged grant without any approval may be a severe control failure. Consider nature, consequence, recurrence potential, and compensating controls.

## Extrapolating sample results

With statistical sampling, results can estimate population deviation rates or misstatement values per the chosen method. Present estimates alongside confidence levels, precision bounds, and assumptions. Do not simply report the count of deviations found in the sample as the exact rate for the whole population.

With non-statistical sampling, auditors may assess the nature and likely prevalence of deviations using judgment, without presenting a precise probabilistic estimate unsupported by the design. Testing can be expanded, similar groups inspected, or owners asked to perform a full review to establish scope.

When extrapolating, consider:

- was the sample drawn strictly per design?
- was the population complete and appropriate?
- are deviations concentrated in a specific stratum or group?
- is there a systemic deviation or common cause?
- do untestable items affect conclusions?
- does supplemental evidence alter confidence levels?

A single exception may be highly significant despite a low rate if it involves admin accounts, sensitive data, or mandatory obligations. Conclusions should not rely solely on percentages; consider deviation nature and impact.

## Sampling risk and non-sampling risk

**Sampling risk** is the possibility that conclusions from a sample differ from what testing the entire population would reveal. For example, a control has a material deviation rate yet the sample happens not to pick failing items—or conversely, the sample captures more exceptions than actually prevail.

In control testing, two forms are commonly noted:

- **Risk of over-relying on controls:** the sample shows few deviations, leading the auditor to conclude the control is more effective than it is, improperly reducing further testing.
- **Risk of under-relying on controls:** the sample shows more deviations than exist in reality, leading the auditor to conclude the control is less effective than it is, causing unnecessary extra work.

**Non-sampling risk** arises from other causes—such as misinterpreting criteria, selecting the wrong population, executing procedures improperly, misreading evidence, or overlooking anomalies. Increasing sample size does not resolve non-sampling risk; training, testing guidance, quality supervision, peer review, and evidence management are needed.

## Documenting sampling workpapers

Audit workpapers must enable an independent reviewer to understand how the sample was designed and how conclusions were reached. Retain:

- audit objectives, scope, criteria, and period;
- description of population, sampling unit, and sampling frame;
- data sources, queries, filters, and completeness checks;
- sampling method and selection rationale;
- sample size, assumptions, and sizing parameters;
- random seed or starting point generation details, if applicable;
- list of selected items and any substitutions/untestable items;
- testing criteria and evidence per item;
- deviations, cause analysis, and sample expansion results;
- extrapolation approach, limitations, and conclusions;
- preparer, reviewer, and completion date.

Do not swap hard-to-test items for easier ones without documenting the reason and assessing impact. If an item no longer exists or cannot be retrieved, determine whether it is a population issue, an evidence retention issue, or an out-of-scope item.

## Example: audit sampling for access reviews

Internal audit wants to evaluate quarterly access reviews for critical applications over six months. The goal is to determine whether application owners reviewed rights, recorded decisions, and ensured unneeded privileges were revoked.

The audit team defines the population as all active accounts on critical applications at each review cycle, along with owner sign-off records. The team pulls application lists from the CMDB, accounts from IAM and target applications, and reconciles them to spot accounts absent from IAM. Admin accounts, service accounts, and standard user accounts are stratified.

The team tests 100% of the small admin account stratum and randomly samples the remaining strata. For each item, auditors verify owner, actual permissions, review evidence, keep/revoke decision, and action completion time. Several service accounts without owners are discovered, along with unadjusted permissions for transferred employees.

The team verifies exceptions, analyzes causes, and expands testing to other accounts in the same applications. Results show not only missing records but also integration lag between HR data and access revocation workflows. The report states exact sample exception counts, selection method, affected groups, extrapolation limits, and remediation recommendations. Because non-statistical methods were used for certain checks, the report avoids stating exception rates as statistical population estimates.

## Common pitfalls

- **Sampling before confirming the population:** the sample fails to cover the true scope.
- **Treating convenience samples as representative:** easily accessible cases may not reflect the population.
- **Failing to specify the sampling unit:** confusing accounts, review cycles, and sign-off records.
- **Choosing fixed sample sizes:** ignoring risk, expected deviation, and tolerable deviation.
- **Treating non-statistical samples as probabilistic:** extrapolating exact rates unsupported by design.
- **Swapping hard-to-test items without documentation:** introducing bias and hiding evidence limits.
- **Ignoring small but severe exceptions:** looking only at rates without considering privileges, data, and consequences.
- **Increasing sample size to fix everything:** failing to cure incomplete sampling frames or wrong criteria.
- **Failing to assess root causes:** noting deviations without determining scope or recurrence likelihood.
- **Failing to record selection mechanics:** preventing peers from reproducing or reviewing conclusions.

## Self-check for audit sample design

Before concluding, confirm that audit objectives and criteria are clear; population, sampling unit, and timeframe are defined; sampling frame sources and completeness were checked; selection method aligns with objectives and extrapolation needs; sample size is justified; critical strata were considered; testing criteria were applied consistently; deviations were verified and evaluated by nature; sampling and non-sampling risks were considered; extrapolation aligns with design; limitations and untestable cases are disclosed; and workpapers suffice to reproduce selection and conclusions. If you cannot explain how an item was chosen or why results represent the scope, qualify the audit conclusion accordingly.
