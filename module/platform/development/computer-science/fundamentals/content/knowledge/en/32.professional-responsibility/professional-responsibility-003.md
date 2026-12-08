# Data Bias, Fairness, and Potentially Affected Groups

An algorithm can execute every operation correctly and pass all technical tests yet still produce unfair outcomes. Imagine a course recommendation system based on login history. Users with stable Internet connections log in more frequently, so they are recommended advanced courses. Learners who regularly download materials to study offline may be misjudged as less engaged, even though their ability and needs are no lesser. The flaw here does not necessarily lie in the arithmetic: it can start with **how reality is measured and represented as data**.

This topic belongs to **professional responsibility** in computer science. To design trustworthy systems, practitioners must connect computational thinking, information representation, logic, algorithms, data structures, and complexity to real-world usage. Decisions about databases, operating systems, networks, and operations also determine who is well served, who is left behind, and who can appeal when errors occur.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain data bias and algorithmic output bias; distinguish bias from random error and from real differences between groups.
2. Identify points where bias enters during collection, labeling, storage, processing, training, evaluation, and system operation.
3. Identify groups that may experience adverse impacts, including people absent from the dataset.
4. Compute and interpret basic fairness metrics, understanding each metric's limitations and trade-offs.
5. Propose methods to audit, mitigate bias, and establish accountability for data and algorithms.

## 2. Foundational Concepts

### 2.1. What Is Bias?

In this lesson, **data bias** is a systematic deviation between the data a system collects, represents, or uses and the characteristics of the people, phenomena, or goals it is meant to reflect. Bias can cause certain groups to be repeatedly mispredicted, receive fewer opportunities, or bear greater risks.

Not every observed difference proves bias. If two groups have different course completion rates, one must first examine whether the data is complete, whether both groups had equal learning conditions, how "completion" is defined, and whether the gap is reliable. Conversely, equal outcome rates across two groups do not suffice to conclude a system is fair.

Distinguish three easily confused concepts:

| Concept | Characteristic | Example |
|---|---|---|
| Random error | Fluctuations without a fixed direction, often shrinking with sufficient appropriate observations | Varying network latency shifts recorded timestamps by a few seconds |
| Systematic bias | Discrepancy that consistently repeats via an underlying mechanism | Desk-submitted applications are always entered later than online applications |
| Real difference | Groups genuinely differ on a trait relevant to the goal | Daytime class demand differs between shift workers and fixed-schedule workers |

**Fairness** is the evaluation of how a system distributes opportunities, benefits, risks, and burdens among stakeholders. Fairness involves ethical, legal, and contextual considerations; no single mathematical formula solves every problem correctly.

A classifier that is accurate across the overall dataset can still suffer severe errors on a small group. Therefore, **overall accuracy** and **cross-group fairness assessment** are related questions that cannot substitute for each other.

### 2.2. Potentially Affected Groups

Potentially affected groups are not limited to named groups inside the dataset. Depending on the problem, consider:

- **Direct users:** people receiving recommendations, scores, notices, or decisions.
- **Subjects of decisions who do not directly operate the system:** applicants whose files are scored, patients whose records are triaged, citizens whose requests are prioritized.
- **People facing service access barriers:** users with weak connections, older devices, assistive technologies, limited digital skills, or no accounts.
- **Underrepresented groups:** groups with few samples, living in data-sparse areas, or having rare combinations of traits.
- **Indirectly affected parties:** families, caregivers, support staff, receiving organizations, and communities.

Relevant characteristics may include technology access, geographic area, language, economic circumstances, age, disability status, and other factors depending on evaluation goals. Some attributes constitute sensitive data or face processing restrictions under regulations: **do not collect them arbitrarily merely to run fairness analyses**. One must establish clear purposes, appropriate legal bases, data safeguards, and alternative evaluation methods when such information cannot be used.

### 2.3. Bias, Inequality, and Discrimination

Technical bias can create adverse consequences, though determining whether an action constitutes unlawful discrimination requires examining specific laws and facts. Conversely, a technically valid output still demands scrutiny if it persistently disadvantages a group without sound justification.

For example, two people of equal ability where the system sees only online hours: the offline learner may receive a lower ranking. This signals a need to investigate **measurement variable suitability**, rather than automatically inferring developer intent.

## 3. Where Does Bias Emerge?

Bias can begin in product requirements and continue compounding after deployment:

~~~mermaid
flowchart TD
    A["Goals and selection rules"] --> B["Who can generate data?"]
    B --> C["Data collection and representation"]
    C --> D["Cleaning, labeling, joining data"]
    D --> E["Algorithm, model, or rule design"]
    E --> F["Evaluation across relevant groups"]
    F --> G["Deployment on real devices and infrastructure"]
    G --> H["Outcomes affecting people"]
    H --> I["New behaviors, new data"]
    I --> B
~~~

| Bias Type | Common Mechanism | Illustration | Audit Question |
|---|---|---|---|
| Selection bias | People in the data do not represent those needing service | Surveying only users with accounts and stable Internet | Who could not participate in sampling? |
| Coverage bias | Part of the population never enters the recording system | Phone registrations fail to sync into the app | Are any channels or groups omitted? |
| Measurement bias | Recorded variable fails to reflect the target concept | Using click counts to infer learning quality | Does this variable mean the same across groups? |
| Label bias | Labels embed subjective judgments or systematic errors | "Inactive" assigned to offline learners | Who assigns labels, and by what criteria? |
| Historical bias | Past data reflects unequal opportunity conditions | Learners in areas with fewer classes hold fewer certificates | Are past opportunity gaps becoming future rules? |
| Proxy bias | Seemingly neutral variable correlates with protected attributes | Postal codes indirectly proxy living conditions | Is the variable legitimately tied to the goal? |
| Missing-data bias | Missing values occur more often or for different reasons in a group | Phone numbers missing because users lack personal SIMs | Is missingness truly random? |
| Evaluation bias | Test sets, metrics, or test conditions are unsuitable | Testing only on fast networks and new devices | Do results differ in real environments? |
| Feedback bias | System outputs influence future incoming data | Frequently recommended courses get more clicks and stay recommended | Is there a self-reinforcing loop? |

These forms can appear simultaneously. A recommendation model trained on biased samples, poorly labeled data, and measured by aggregate metrics can still look impressive in internal reports.

### 3.1. People Absent from the Data Table

Suppose developers measure satisfaction using a form displayed after users finish registration. People unable to load the page or dropping off mid-way never receive the form. A result of "95% of respondents satisfied" describes only those who reached the end and answered—it does not prove 95% of prospective users are satisfied.

This is **survivorship/selection bias**: observing outcomes of people who passed earlier hurdles while overlooking those who did not. One remedy is examining failure metrics, support channels, interviewing non-completers, and assessing access conditions for people without accounts.

### 3.2. Missing Values Do Not Always Carry the Same Meaning

Consider the **login sessions** field:

| Learner | Recorded Logins | Reality |
|---|---:|---|
| An | 20 | Studied and completed exercises online |
| Binh | 4 | Downloaded lessons, studied offline, logged in only to submit |
| Chi | No data | Records failed to sync due to network drop |

If all missing values are replaced with 0 and the system assumes "more logins = better learning," it may undervalue Binh and Chi for two distinct reasons. In data design, **not recorded**, **recorded as 0**, and **not applicable** are distinct states. Properly distinguishing them may require adding data-source status or missingness reason fields rather than inserting synthetic values.

### 3.3. Bias Through Data Joins

When joining the learners table with the online activity table via **INNER JOIN**, only learners present in both tables remain. Learners with no online activity yet, offline study, or failed sync records may vanish from analysis.

Suppose the learners table has 1,000 rows, but after joining only 750 remain. Continuing analysis without accounting for the 250 dropped records can skew results. No single join is always right: **LEFT JOIN** preserves the fuller list but produces NULL values that must be handled properly. Data practitioners must understand the business semantics of each join, not merely query syntax.

### 3.4. Bias from Operational Conditions

Server-side algorithms may treat every request identically, yet final outcomes are shaped by devices, operating systems, browsers, bandwidth, submission timing, rate limits, and reconnection behavior. For instance, a registration countdown running solely in the browser may diverge from server receipt timestamps; retry logic might cause one submission to create duplicate records.

Consequently, fairness testing requires realistic system and network testing, checking dropped events, duplicate submissions, and inconsistent states. This directly connects fairness to operating systems, networks, and databases.

## 4. Running Example: Algorithmic Triage for Learning Support

A learning center has limited support resources and wants software to **suggest an order for reviewing applications**. A reasonable goal is helping staff prioritize files to examine; final decisions about benefits require approved, explainable, and appealable procedures.

If historical data mostly includes learners with strong Internet connections, a model might treat "login count" as a positive signal. When rolled out community-wide, offline learners easily receive low scores despite high support need. If staff treat the score as a definitive verdict, data bias becomes unequal access to review.

### 4.1. Defining the Right Goal

Different problems must be distinguished:

| Hypothetical Goal | Possible Output | Questions to Answer |
|---|---|---|
| Spot incomplete applications | List needing follow-up | Which fields are truly mandatory; is there an offline submission path? |
| Check eligibility | Comparison against published rules | Are rules applied consistently; are exceptions verified? |
| Prioritize need-based support | Reference ordering for reviewers | How is "need" measured; who defines and verifies it? |
| Predict dropout risk | Alert for proactive assistance | Does the alert trigger help or lead to exclusion? |

**The same score can cause vastly different consequences depending on the attached action.** A forecast used to invite learners to tutoring must be evaluated differently from one used to deny opportunities. One cannot simply ask "how accurate is the model?" while ignoring decision impact.

### 4.2. Potentially Affected Stakeholders

| Group | Potential Disadvantage | How to Check |
|---|---|---|
| Infrequently online learners | Low login counts despite active study | Cross-check with assignments, offline progress, and feedback |
| Weak-network users | Missing data, failed submissions | Test on slow networks, log error rates and support channels |
| Assistive-tech users | Hard-to-use forms or unsuitable timeouts | Test keyboards, screen readers, and real interactions |
| Newcomers | Less history than long-term users | Evaluate cold-start cases and default handling |
| Learners from low-opportunity areas | Fewer prior certificates | Account for opportunity gaps; avoid equating certificates with total ability |
| Intersectionally situated people | Compounded effects missed by single-axis checks | Analyze intersecting groups where sample size and lawful basis permit |
| Staff and reviewers | Over-reliance on automated scores | Monitor blind agreement rates; train staff to spot errors |

It is essential to ask **who lacks visibility and feedback channels in the data**. Groups receiving no recommendations or never completing registration may still be affected by system design.

## 5. Which Metrics Measure Fairness?

Metrics observe specific facets of a system; no metric single-handedly proves fairness in all respects.

Consider a hypothetical classifier predicting whether to "route application to priority support review" (positive) or "do not route" (negative). Ground truth for evaluation is verified independently against a reliable business criterion. This is a pedagogical example using synthetic figures; it does not represent real data nor endorse automating benefit decisions.

### 5.1. Confusion Matrix

| Actual / Predicted | Predicted Positive | Predicted Negative |
|---|---|---|
| Actual Positive | TP: true positive | FN: missed case needing support |
| Actual Negative | FP: mistakenly suggested for support | TN: true negative |

The significance of **FP** and **FN** depends on the problem. In a support service, an FP may add review workload; an FN may leave someone genuinely needing help unassisted. In another domain, error costs may reverse. Thresholds cannot be chosen from accuracy alone without weighing consequences.

### 5.2. Numerical Example for Two Groups

Suppose 200 applications are evaluated, with 100 in group A and 100 in group B. Groups carry neutral labels to demonstrate calculation and do not represent any real community.

| Group | TP | FN | FP | TN | Total | Actually Needing Support |
|---|---:|---:|---:|---:|---:|---:|
| A | 32 | 8 | 12 | 48 | 100 | 40 |
| B | 12 | 8 | 8 | 72 | 100 | 20 |
| **Total** | **44** | **16** | **20** | **120** | **200** | **60** |

Metrics:

- **Selection rate:** (TP + FP) / total applications.
- **True positive rate (TPR or recall):** TP / (TP + FN), proportion of cases actually needing support that are detected.
- **False positive rate (FPR):** FP / (FP + TN), proportion of cases not needing support that are mistakenly selected.
- **Positive predictive value (precision, PPV):** TP / (TP + FP), proportion of selected applications that actually need support.
- **Accuracy:** (TP + TN) / total applications.

Calculated from the table:

| Metric | Group A | Group B | Interpretation |
|---|---:|---:|---|
| Selection rate | 44% | 20% | Group A applicants are routed to the list more frequently |
| TPR | 80% | 60% | Group B is missed more often among those genuinely needing support |
| FPR | 20% | 10% | Group A is mistakenly selected at a higher rate |
| Precision | 72.7% | 60% | Some selected files in both groups do not actually qualify as priority |
| Accuracy | 80% | 84% | Group B accuracy is higher despite B having lower TPR |

Across all 200 applications, overall accuracy is (44 + 120) / 200 = **82%**. Looking solely at 82% obscures a **20-percentage-point** TPR gap between the two groups.

### 5.3. Computing Metrics with Python

The code below illustrates computing metrics from aggregated counts. If a denominator is 0, the function returns **None** to indicate an undefined metric rather than defaulting to 0%.

~~~python
def ti_le(tu_so, mau_so):
    return None if mau_so == 0 else tu_so / mau_so


def danh_gia(tp, fn, fp, tn):
    tong = tp + fn + fp + tn
    return {
        "selection_rate": ti_le(tp + fp, tong),
        "tpr": ti_le(tp, tp + fn),
        "fpr": ti_le(fp, fp + tn),
        "precision": ti_le(tp, tp + fp),
        "accuracy": ti_le(tp + tn, tong),
        "sample_size": tong,
    }


nhom_a = danh_gia(tp=32, fn=8, fp=12, tn=48)
nhom_b = danh_gia(tp=12, fn=8, fp=8, tn=72)

for ten, ket_qua in [("A", nhom_a), ("B", nhom_b)]:
    print(ten, ket_qua)
~~~

Real-world implementations must verify ground-truth label accuracy, count sources, group definitions, data samples, measurement windows, and access permissions; metric code alone does not guarantee valid conclusions.

### 5.4. Common Fairness Criteria

| Criterion | What It Compares | When Helpful | Limitations |
|---|---|---|---|
| **Demographic parity** | Positive prediction rates across groups | Screening disparities in opportunity allocation | Ignores who actually meets criteria |
| **Equal opportunity** | TPR across groups | Avoiding under-detection of eligible people | Does not directly control FP |
| **Equalized odds** | Both TPR and FPR across groups | Comparing both error types across groups | Can conflict with other goals and suffer from small sample sizes |
| **Predictive parity** | Precision or PPV across groups | Caring about reliability of positive predictions | Does not guarantee equal TPR or FPR |
| **Calibration** | Among people assigned the same score, do actual outcome frequencies match? | Probability scores supporting decisions | Does not imply equal selection rates across groups |
| **Individual fairness** | People similar on relevant traits receive similar treatment | Checking case-level consistency | Very hard to define "similar" appropriately |

In the example above, groups A and B **do not satisfy demographic parity, equal opportunity, or equalized odds** on observed counts. That finding describes only the defined metrics on a hypothetical sample; it is not enough to identify causes or remedies.

### 5.5. Why No Universal Metric Exists

When base rates of genuine support need differ across groups and predictions are imperfect, goals like equalizing error rates and maintaining equal predictive precision cannot be satisfied simultaneously. Applying multiple criteria creates trade-offs; each problem must define goals, FP/FN consequences, and legal constraints before selecting metrics.

One should not mechanically enforce "every group must have identical outcome rates." For instance, a **need-based** allocation system may legitimately have different selection rates when well-justified and free of unfair measurement bias. Conversely, equal overall rates can mask a group with higher need being overlooked.

Threshold-dependent metrics (such as TPR, FPR, precision) must be computed at the **operational threshold actually deployed**. Changing the threshold changes the metrics even if the scoring algorithm stays identical.

## 6. Statistical Pitfalls Leading to False Conclusions

### 6.1. Small Sample Sizes

If a group has only 5 actual positive cases, catching 4 yields TPR = 80%; changing just one case shifts TPR to 60% or 100%. In small groups, metrics fluctuate sharply. Always report denominator sample sizes, examine appropriate uncertainty intervals, and avoid presenting ratios as definitive conclusions.

For very small groups or sensitive traits, publishing detailed breakdowns also risks exposing individuals. Combine evaluations in secure environments, appropriate disclosure thresholds, suitable aggregation, and qualitative reviews; never assume "the finer the split, the better."

### 6.2. Aggregate Conclusions Can Conceal Disadvantages

Suppose a system is evaluated by overall accuracy. If 90% of applications belong to a majority group where the model excels, overall accuracy can appear high even while the minority group suffers high miss rates. This is why reporting **by group and context** is vital rather than reporting averages alone.

Furthermore, group rates can shift when comparing within specific application types versus pooling all types together. This reversal or shift upon aggregation, often called **Simpson's paradox**, reminds us to inspect confounding variables like difficulty level, timing, region, or intake channel before attributing cause.

### 6.3. Ground-Truth Labels May Be Wrong or Biased

"Actual support need" is not always directly observable. If ground-truth labels derive from past reviewer decisions, they can inherit earlier limitations or prejudices. Achieving high TPR against flawed labels does not prove the system fairly serves real needs.

To improve evaluation quality, clearly document labeling procedures, check inter-annotator agreement where appropriate, audit disputed files, and provide label-correction mechanisms.

### 6.4. Correlation Does Not Reveal Cause

If group A in a region shows lower completion rates, one cannot immediately infer lower capability. Differences may stem from work schedules, bandwidth, service outages, support availability, or content accessibility. Avoid inferring causality from a simple comparison table.

Adding a feature to a model solely because it correlates with the label does not prove the feature is **business-appropriate or fair**. Consider data-generation mechanisms, intended usage, and decision consequences.

## 7. Intersectional Analysis and Atypical Users

Checking groups one by one can miss people facing multiple barriers simultaneously. For instance, a system may perform reasonably well for slow-connection users overall and assistive-tech users overall, yet fail frequently for users **with both slow connections and assistive technology**.

This is **intersectional analysis**: observing combinations of conditions when they interact. When applying it:

1. Identify groups tied to specific risks rather than collecting every conceivable attribute.
2. Ensure sufficient observations before extrapolating from a handful of cases.
3. Protect personal data and avoid publishing details that enable identification.
4. Combine usability testing, interviews, and feedback collection when quantitative data is sparse.
5. Never assume everyone in the same group shares uniform needs or behaviors.

Beyond analyzed groups, infrequent cases such as brand-new users, resubmissions after network drops, peak registration opening days, or unusual browser setups must also be tested. A system accurate for the average case can still fail those most vulnerable to harm.

## 8. Bias Mitigation Across the System Lifecycle

No single technique eliminates all bias. Effective practice combines domain design, data quality, algorithm choices, real-world evaluation, and appeal channels.

### 8.1. Before Data Collection

- **Define intended use:** Are scores suggesting assistance or deciding resource allocation? Who holds final authority?
- **Map stakeholders:** Who is served, who might be rejected, and who is absent from the data?
- **Check participation conditions:** Are there offline users, users needing assistance, or weak-network areas?
- **Choose suitable measurements:** To measure learning progress, should assessments and offline activities be used rather than login duration alone?
- **Minimize data:** Collect only necessary data; sensitive attributes used for fairness audits require clear basis and governance.

A **datasheet for datasets** can document provenance, collection period, population coverage, missingness rates, field definitions, workflow changes, and permitted uses. This helps spot datasets suitable for research yet unsuitable for benefit decisions.

### 8.2. During Data Preparation

Track record counts at each processing step, rejection reasons, missingness differences across relevant groups, and label quality. Seemingly harmless "cleaning" steps can erase important groups:

- Dropping all rows with NULL eliminates many records from users less able to provide full details.
- Converting all missing values to 0 fabricates false information.
- Keeping only users with long histories excludes most newcomers.
- Joining sources on unstable keys can create duplicates or misattribute activity.

Remedies depend on causes: improve capture workflows, explicitly define missingness states, support offline channels, reconcile records, apply appropriate missing-data methods, and **log excluded record counts**. Techniques like resampling or reweighting help when statistically justified, but cannot fix wrong labels, flawed goals, or off-dataset exclusion.

### 8.3. During Algorithm Construction

Consider selecting domain-meaningful features, removing unsuitable variables, improving rule consistency, calibrating thresholds, or applying appropriate fairness constraints. If using machine learning, verify training data represents future users.

**Deleting a sensitive feature column does not guarantee bias removal.** Other variables can act as proxies, such as area codes, device types, or access hours. Conversely, using sensitive attributes to measure impact or calibrate decisions requires valid legal, ethical, and security grounds. This is a contextual judgment, not something solved by a single drop-column command.

For high-consequence decisions, specify when staff must review rather than rubber-stamp scores. However, merely adding a "human-in-the-loop" step is insufficient: reviewers need data, competence, time, and genuine authority to override outputs.

### 8.4. During Evaluation

Beyond aggregate metrics, test across relevant groups and contexts, especially failure-prone scenarios:

| Category | Audit Question |
|---|---|
| Data quality | Is any group missing labels or dropped at higher rates? |
| Per-group performance | How do TPR, FPR, precision, selection rate, and sample sizes differ? |
| Contextual performance | How do results look on older devices, slow networks, and offline cases? |
| Stability | Do metrics shift on newer data or different user distributions? |
| Explainability | Can goals, rules, and reasons behind a decision be clearly stated? |
| Redress | Do affected people have channels to supplement, correct, and appeal? |
| Real-world impact | Does the system assist people in need or increase missed cases? |

When splitting training and test sets, prevent **data leakage**: for example, near-duplicate records of the same person appearing in both sets can inflate test results. For temporal data, evaluating on an appropriate future period often reflects deployment better than simple random splits. Never report overly precise percentages when sample sizes are inadequate.

### 8.5. During Operation

Post-deployment, user populations and behaviors shift; a once-stable system can gradually disadvantage new groups. Operational workflows should include monitoring errors, appeals, data-source shifts, regression tests after updates, and scheduled policy reviews.

If users only see courses selected for recommendation, subsequent click data reflects **what was displayed**, not everyone's full preferences. Distinguish distribution-algorithm effects from genuine behavior, consider controlled experiments where appropriate, and avoid automatically reinforcing narrow diversity.

## 9. Practice Scenario: Improving a Course Recommendation System

A learning platform offers beginner, intermediate, and advanced courses. Currently, the system recommends advanced courses to users with at least 20 login sessions per month. Feedback reports that offline learners rarely receive recommendations despite completing exercises well.

### 9.1. Analyzing the Current Rule

~~~python
def de_xuat_khoa_nang_cao(so_lan_dang_nhap):
    return so_lan_dang_nhap >= 20
~~~

The code is **logically correct** for the written rule, yet the rule assumes login count reflects learning capability. When learners download lessons and study offline, that assumption fails. Increasing algorithmic complexity or changing data structures will not fix a flawed goal definition.

### 9.2. Clarifying Goal and Data

If the true goal is "recommend content matching capability and needs," more relevant signals include valid assessment results, prerequisite skills, learner preferences, and verified progress across both online and offline channels.

For learners lacking sufficient data, the system should offer self-assessment, placement quizzes, or advising requests rather than defaulting them to low-capability tiers. Every option must be checked to ensure it does not introduce new time, device, or accessibility barriers.

### 9.3. Comparing Two Designs

| Component | Initial Rule | Improvement Direction |
|---|---|---|
| Measured target | Login session count | Clearly defined capability, needs, and study conditions |
| Offline learners | Sparse signal, easily ranked low | Mechanism to record offline learning outcomes |
| Missing data | Defaulted to ineligible | Explicit "insufficient info" state with completion options |
| User agency | Passive automated recommendations only | Ability to browse other courses and request advice |
| Evaluation | Overall click-through rate | Relevance, learning outcomes, contextual errors, and feedback |
| Operations | Minimal change checks | Track disparities, intake complaints, and re-evaluate |

This is a conditional design direction, not yet proof that a specific change will be fairer. The team needs to gather feedback, test with relevant users, assess impacts, and pick a feasible solution under data-protection rules.

### 9.4. A Transparent Feedback-Handling Workflow

~~~mermaid
flowchart TD
    A["Receive feedback: learner got unsuitable recommendations"] --> B["Verify situation and request needed context"]
    B --> C["Inspect data, rules, and decision path"]
    C --> D{"Data issue or evaluation goal issue?"}
    D -->|Data| E["Fix data source, add recording channel"]
    D -->|Goal or rule| F["Review capability metrics and recommendation design"]
    E --> G["Test across groups, contexts, and time"]
    F --> G
    G --> H["Deploy with monitoring, notice, and correction channel"]
~~~

The goal of this workflow is not to prove the complainant wrong, but to determine why the outcome occurred, who else might be affected, and how to implement an effective, accountable fix.

## 10. Professional Responsibility and Governance

Detecting disparities is the starting line, not the finish. Development teams and deploying organizations must define who holds authority when goals conflict, how evidence is retained, and how rights are restored when systems err.

| Role | Responsibilities to Clarify |
|---|---|
| Business owner | Legitimate goals, target audience, decision conditions, and appeals process |
| Data collector or steward | Data provenance, usage rights, quality, retention periods, access controls |
| Software and data engineers | Transformation pipelines, variable and algorithm choices, code correctness, error controls |
| Testers or evaluators | Overall and per-group metrics, edge cases, gaps between test and production environments |
| Operators | Monitoring shifts, handling feedback, logging and resolving incidents |
| Final decision-maker | Understanding score limitations, ability to override and correct decisions |
| Affected individuals or groups | Accessible information to understand outputs, give feedback, and request review |

A concise **decision record** can document: purpose, scope of use, data sources, vulnerable groups, audited metrics, acceptance thresholds, residual risks, approver, and next review date. For high-risk systems, vetting may require security, legal, domain specialists, and affected-community representatives.

Key principles:

1. **Do not promise absolute fairness.** Specify fairness according to which criterion, for which groups, in which context, and where data remains insufficient.
2. **Do not hide adverse outcomes behind averages.** Publish or report relevant disparities alongside sample sizes, uncertainty levels, and limitation notes.
3. **Do not confuse correlation with causation.** Investigate business mechanisms and data-generation causes before changing rules.
4. **Do not automate away accountability.** Maintain identifiable owners, exception handling, and real error-correction authority.
5. **Protect evaluated individuals too.** Fairness auditing does not grant unlimited license to collect or expose sensitive data.
6. **Monitor continuously across the lifecycle.** Social conditions, devices, networks, data sources, and organizational goals evolve.

## 11. Method for Analyzing a New Case

When encountering a system showing signs of bias, apply this ordered framework of questions:

**Step 1 — Identify impacts.** What scores, recommendations, or decisions does the system produce? Who benefits, and who suffers harm? Are consequences immediate or cumulative?

**Step 2 — Inspect the target.** Which variables represent the goal? Are those variables valid for actual users and circumstances?

**Step 3 — Trace the data.** Who enters the dataset? Who cannot generate records? Are there missing values, table-join drops, labeling flaws, or time-period shifts?

**Step 4 — Examine algorithms and operational conditions.** Do rules, thresholds, sorting, submission timing, devices, operating systems, networks, or databases create systematic disadvantages?

**Step 5 — Compare relevant groups.** Report sample sizes, consequence-aligned metrics, grouping criteria, and uncertainty. Check intersectional combinations where warranted.

**Step 6 — Cross-check with real people.** Seek feedback from overlooked groups, support staff, and indirectly affected parties. Never assume existing data captures every issue.

**Step 7 — Propose remedies and owners.** Adjust criteria, data, deployment, explanations, or support channels based on root causes; re-evaluate after fixes and track real-world outcomes.

Findings can be summarized in a table like this:

| Question | Sample Answer to Provide |
|---|---|
| What is the decision and consequence? | System ranks priority applications; low-ranked files may face delayed aid |
| Who is affected? | Users with sparse online history, review staff, aid seekers |
| Signs of bias? | Lower TPR for low-connectivity groups; verify sample size and label quality |
| Suspected mechanism? | Login history used as a proxy for need evidence |
| What to inspect? | Offline data, missingness rates, labeling rules, connectivity, and logic |
| Mitigation and accountability? | Adjust measurement variables, allow supplemental info, human review, post-fix tracking |

## 12. Practice Exercises

### Exercise 1 — Selection Bias

An app surveys 500 users who completed registration and reports 96% satisfaction. Everyone who abandoned the form was excluded from the survey. Give two reasons why this result cannot generalize to the experience of all prospective registrants, and suggest two additional information sources.

*Hint:* Non-completers are excluded from the sample; completers who chose not to respond may also differ from respondents. Review drop-off rates by step and device type, paired with desk feedback or outreach surveys for non-completers where appropriate.

### Exercise 2 — Calculating Metrics

Group C has TP = 18, FN = 2, FP = 12, TN = 68. Calculate selection rate, TPR, FPR, precision, and accuracy. If Group D has TPR = 70%, state what can be concluded and what cannot yet be concluded.

*Reference answer:* Group C has 100 records; selection rate = 30%, TPR = 90%, FPR = 15%, precision = 60%, accuracy = 86%. C's observed TPR is 20 percentage points higher than D's; causes, statistical reliability, label quality, consequences, and D's other metrics remain unknown.

### Exercise 3 — Proxy Variables

A learning-support recommendation system wants to add "access device price" to its model because it correlates with login counts. Explain why this feature may cause disadvantage and what the team must verify before using it.

*Hint:* Device price may reflect economic status or connectivity rather than learning ability or need. Evaluate purpose, feature appropriateness, data quality, group impacts, and whether a more suitable signal exists.

### Exercise 4 — Missing Data and JOINs

The learners table has 800 rows, while the online activity table has data for 520 people. An INNER JOIN on learner ID yields 520 rows. Explain why evaluating progress from this join result can be wrong and propose one check.

*Hint:* 280 learners without online activity are dropped, yet they may study offline, be new, or have sync errors. Reconcile the original roster against the joined output, categorize missingness reasons, consider a LEFT JOIN, and preserve an "unobserved" state rather than defaulting progress to 0.

### Exercise 5 — Choosing Fairness Criteria

In an app alerting counselors to learners needing outreach, a missed case (FN) may leave someone without help. Propose a metric to monitor, one trade-off to weigh, and a mechanism to limit error impact.

*Hint:* Monitoring TPR across relevant groups helps reveal uneven miss rates; simultaneously watch FPR, sample sizes, workload, and label quality. Add proactive advising requests, non-automated outreach channels, and review mechanisms.

### Exercise 6 — Deployment Responsibility

A model achieves 94% overall accuracy on test data, yet three months post-launch users report frequent failures on older devices with no one assigned to handle complaints. Write a 5-step remediation proposal.

*Hint:* Log and assist currently affected users; verify failure rates by device and network; inspect data, code, and runtime conditions; fix and retest in suitable environments; assign an owner for complaints and measure post-fix impact. Severe-risk cases may require pausing the affected automated workflow.

## 13. Key Terms to Remember

| Term | Brief Explanation |
|---|---|
| Bias | Systematic skew in data, measurement, algorithms, or outcomes |
| Selection bias | Chosen sample does not represent the target population |
| Measurement bias | Measured variable fails to accurately reflect the target concept across contexts |
| Label bias | Ground-truth labels contain errors or inconsistent evaluations |
| Proxy variable | Variable that indirectly represents another characteristic |
| Feedback loop | System outputs influencing future data or behavior |
| Stakeholder | Person or group receiving benefits, bearing risks, operating, or governing a system |
| TPR / Recall | Proportion of actual positive cases correctly detected |
| FPR | Proportion of actual negative cases mistakenly predicted positive |
| Precision / PPV | Proportion of positive predictions that are truly positive |
| Calibration | Extent to which probability scores match actual outcome frequencies |
| Intersectional analysis | Examining impact at the intersection of multiple conditions or traits |
| Accountability | Ability to identify responsibility, explain, and remedy decisions |

## Conclusion

Bias does not arise only in complex machine learning models. It can start with a survey question, a data field, a table join, a conditional threshold, a form design, or an unstable network link. Fair evaluation must therefore cover **goals, data, algorithms, infrastructure, people, and consequences**. Computer scientists must verify who is recorded, who is omitted, which metrics fit, which trade-offs are acceptable, and who holds the right to demand correction. A responsible outcome is a system that can be verified, explained, adjusted, and relied upon to serve people under real-world conditions.
