# Likelihood and Impact

> **Chapter:** Privacy Risk Assessment  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Assessing risks to individuals' rights and interests by separating the **likelihood of an adverse scenario occurring** from the **severity of impact if the scenario occurs**; determining inherent risk, residual risk after controls, evidence confidence, and defensible risk treatment decisions.

A learning platform stores lesson completion progress so learners can resume where they left off. The product team proposes publishing a public leaderboard containing every member's real name and learning progress by default. The engineering team assumes “the system is hard to attack” so risk is low. Yet if the feature works exactly as designed, anyone can view information learners expected was just for them.

This example highlights two important points. **Privacy risk does not necessarily originate from a security incident**: a technically valid feature can still expose information beyond expectations. And **likelihood** is not the same as **impact**: a public feature may be almost certain to display data, yet the impact on each person still depends on the type of information, viewers, public duration, and reversibility. Conversely, a rare scenario can cause exceptionally severe consequences.

This lesson helps build a structured assessment approach, avoiding both mistakes: treating every threat as equally serious, or merely multiplying two numbers and treating the result as objective truth.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, likelihood/impact assessment must tie to **processing purpose, data minimization, transparency, choice and data subject rights, Privacy by Design, sharing controls, retention, data deletion, and privacy impact assessments (PIA/DPIA)**.

> **Methodological and legal note:** The scales, thresholds, examples, and workflows in this lesson are **illustrative internal training and governance tools**, not statutory scores or formulas. Frameworks such as GDPR concern risks to **individuals' rights and freedoms** and establish specific conditions for conducting a DPIA on activities likely to result in high risk; **numeric thresholds in this lesson must not be treated as legal conclusions**. Regulations in Vietnam and other jurisdictions must be determined independently based on time and applicable activities. If risks are unclear or potentially severe, expert assessment is needed rather than mechanical multiplication.

## 1. Learning Objectives

After this lesson, learners can:

1. Write a **concrete privacy risk scenario**, stating processing activity, adverse event, affected group, and consequences.
2. Separate **likelihood** from **impact/severity** and avoid mixing the two dimensions in the same description.
3. Recognize how privacy risks differ from and intersect with **information security, compliance, and corporate reputation risks**.
4. Use qualitative rating scales with **clear anchor criteria**, reference information, and uncertainty, instead of arbitrary scoring.
5. Examine impact on affected individuals via data category, identifiability, contextual sensitivity, consequences, duration, scale, and remediation capability.
6. Use a likelihood/impact matrix to **prioritize assessment and controls**, while recognizing limitations of ordinal scores.
7. Separate **inherent risk** from **residual risk after controls**, reducing scores only when evidence shows controls genuinely affect the scenario.
8. Document risk records, choose Privacy by Design measures, and set review conditions before or after system changes.
9. Link risk assessment to PIA/DPIA, individual rights, vendors, and release or pause decisions.

## 2. “Privacy Risk” Is Risk to Whom?

### 2.1. Risk to Individuals Is Central

Privacy risk can be described as the possibility that a data processing activity or event causes adverse consequences for the **rights, freedoms, interests, or lives of the individuals involved**.

Consequences are not limited to financial loss. They may include:

- Loss of control over personal information.
- Unexpected tracking or inference of private information.
- Discrimination, unfair evaluation, or restricted opportunities.
- Harassment, intimidation, extortion, impersonation, or reputational harm.
- Intrusion into private life, relationships, or health secrets.
- Inability to exercise rights to information, access, erasure, or objection.
- Psychological pressure, loss of autonomy, or self-restricting behavior from being monitored.
- In some contexts, danger to physical, career, financial, or personal safety.

Impact depends on **real-world context**, not solely whether a data field sits on a statutory list of “sensitive data”. For instance, arrival times at a location may be ordinary in one context yet reveal home address, beliefs, or health status in another.

### 2.2. Separating Three Perspectives

| Perspective | Question | Example |
| --- | --- | --- |
| **Risk to individuals** | What consequences might affected people suffer? | Home address exposed, tracked, denied service due to flawed inference |
| **Data security risk** | What could affect confidentiality, integrity, availability of data/systems? | Misconfigured API auth, leaked token, unauthorized data modification |
| **Risk to organization** | What damages or liabilities might the organization face? | Complaints, remediation costs, business disruption, penalties if violations occur |

The three perspectives can relate yet **do not replace one another**. A severe security incident can harm individuals; a biased analytical decision can cause harm with no intrusion; an enterprise may suffer reputational risk even if individuals are only mildly affected.

**Do not score privacy impact using lost organizational revenue or expected fines.** A separate business risk scale can be maintained, but if the goal is privacy assessment, consequences to affected people must take priority.

### 2.3. Risks Arise Even When Processing Works “As Designed”

Examples:

- A **public-by-default** leaderboard exposing personal progress.
- An ad recommendation system **accurate by design** yet inferring sensitive topics.
- An automated assessment tool **not under attack** yet using inaccurate data leading to adverse treatment.
- A platform retaining granular events **as configured** for far longer than needed for the purpose.

Therefore, when identifying risks, do not only ask “Can hackers steal the data?” but also ask **what consequences collecting, using, sharing, and keeping data can cause if every system operates strictly according to product requirements**.

## 3. The Unit of Assessment Is a Testable Scenario

### 3.1. Risk Scenario Structure

A good description can follow the formula:

> **In [purpose/processing flow], because of [condition or risk source], [adverse event] may occur to [group of people], leading to [specific consequence], within [timeframe/scope].**

Example:

> “When the learning platform automatically makes leaderboards public by real name, people outside the study group can view or save learners' progress, leading to unexpected achievement disclosure and potentially causing pressure, lost opportunities, or reputational harm for some groups.”

In that scenario:

- **Activity:** publishing learning progress by real name.
- **Risk-creating condition:** public-by-default configuration, broad viewer scope.
- **Adverse event:** individuals are unintentionally exposed.
- **Subjects:** learners whose progress is made public.
- **Consequence:** loss of information control, impact on reputation/opportunities and psychology in specific contexts.
- **Timeframe:** while displayed, and potentially longer if copied.

### 3.2. Avoid Overly Vague Descriptions

| Weak description | Why hard to score | Better description |
| --- | --- | --- |
| “Data leak” | Omits source, data type, recipients, and consequences | “Order export API allows cross-account access, exposing delivery addresses and phone numbers of other customers” |
| “Privacy violation” | Mixes legal conclusion with impact scenario | “Users are unaware of event sharing with advertisers before transmission begins, losing opportunity for proper choice” |
| “High-risk AI” | Missing purpose, data, and consequences | “Scoring model based on stale data can misclassify learners and automatically restrict program eligibility” |
| “Vendor issue” | Missing data flow and control points | “Vendor receives full support chats and uses them for proprietary model training outside defined scope” |

### 3.3. One Activity Can Create Multiple Scenarios

For example, an analytics SDK has at least three distinct scenarios:

1. **Collection before processing conditions:** SDK initializes and sends metadata before users make required choices.
2. **Sharing beyond necessary data:** Payload contains device ID and URLs with private info unnecessary for crash measurement.
3. **Retention or onward use at recipient:** Data is kept past expiry or used for profiling outside assessed scope.

Do not merge all three into one line “SDK risk – high”: occurrence probabilities, responsible parties, controls, and consequences can differ markedly.

## 4. Two Assessment Axes: Likelihood and Impact

### 4.1. Likelihood

**Likelihood** answers:

> “Within the context, timeframe, and conditions being assessed, how well-grounded is it to believe this adverse scenario will occur?”

It describes the possibility of **a specific scenario occurring**, not how frightening the scenario is.

Examples:

- Partner read permissions configured too broadly and API lacks auth checks → likelihood of out-of-scope access may be high if the flow is used frequently.
- Data is de-identified and accessed only via multi-layer approval workflows → likelihood of identity exposure may be lower if controls are verified.
- Public mode is default for every account → the event “displayed outside expected group” can be near certain **if outsiders can access it**.

**Note:** Activity frequency does not automatically equal harm probability. For instance, a feature called daily with proper authorization and no overcollection may have low likelihood for a specific leak scenario.

### 4.2. Impact/Severity

**Impact** answers:

> “If the scenario occurs, what consequences could individuals or groups suffer, how severe are they, and how hard are they to remediate?”

Examples:

- Misdisplaying a display name unrelated to sensitive info may carry different impact than exposing the home address of someone at risk of violence.
- A model inferring inaccurately to suggest a lesson usually has different impact than using that output to automatically deny career opportunities.
- Data copied and posted publicly on the Internet can be harder to reverse than a bug appearing only in one internal session, even if the underlying data source is identical.

### 4.3. Do Not Confuse the Two Axes

| Statement | Which axis? | Why |
| --- | --- | --- |
| “SDK runs every session and auto-transmits data” | Likelihood of data transmission event | Increases event frequency/opportunity |
| “Data field reveals a child's health condition” | Impact | Makes consequences potentially more severe |
| “Only two admins can view, with logging and authz” | Primarily likelihood | Can reduce unauthorized access likelihood, if verified |
| “Affected person could lose job due to wrong score” | Impact | Expresses consequence |
| “Process had three similar incidents recently” | Evidence for likelihood | Suggests recurrence potential; must check alongside conditions |
| “Data can be saved or spread beyond recall” | Impact and persistence factor | Makes consequences last longer; also consider copy likelihood in scenario |

One factor can influence both axes. When it does, **explain each impact mechanism separately** to avoid double-counting the same reason.

### 4.4. Scenario, Incident, and Consequence Must Be Distinguished

For a wrong-profile access scenario:

1. **Technical flaw:** API lacks object-level authorization check.
2. **Data exposure event:** An unauthorized person views another account's profile.
3. **Consequence to individual:** Home address exposure, harassment, or loss of confidentiality.

If likelihood is scored for **step 2**, impact should be scored for **consequences conditional on step 2 occurring**. If likelihood only counts the technical flaw at step 1 while impact counts the worst-case consequence of leaking the entire database, results can skew because the two scores do not describe the same scenario.

## 5. Timeframe and Scope Determine Likelihood

### 5.1. No Likelihood “In a Vacuum”

Must record the **timeframe and unit of review**, for example:

- Over the next 12 months while the feature is active.
- During a 30-day campaign.
- During vendor migration, for a one-time data import.
- Across the defined data retention lifecycle of a service.

A risk rare in a single processing run can differ from cumulative risk across millions of runs. Yet do not turn repeated opportunities into exact arithmetic probabilities without suitable models and data.

### 5.2. Distinguish Exposure from Event Probability

**Exposure** includes operation counts, accessible user counts, sharing points, data sources, and permission-open duration. Exposure can increase opportunities for the scenario to occur.

**Event probability** also depends on errors, controls, actor motivation, configuration, context, and exploitability. Hence:

- “10,000 users” does not automatically imply permission-error likelihood of 5.
- “Only 10 users” does not automatically imply low likelihood if the feature itself shares data with others by default.
- “Never had a reported incident” does not prove low likelihood when the system lacks detection capability.

### 5.3. Quantifying When Reliable Data Exists

If solid data exists on access counts, incidents, configurations, and investigative samples, probability or frequency may be estimated with appropriate methods. However, you must state:

1. Scenario and definition of “event occurring”.
2. Observed sample, timeframe, and coverage.
3. Reporting bias or potential under-detection.
4. Architectural or control changes making historical data less representative.
5. Uncertainty intervals, avoiding presenting a pseudo-exact percentage.

In typical practice, well-calibrated qualitative scales can be more useful than an unsourced percentage.

## 6. Factors That Alter Likelihood

### 6.1. Architecture and Exposure Points

Questions:

- Across how many APIs, dashboards, SDKs, stores, and export flows is data accessed?
- Are there public access points or broad read permissions?
- Can one account access another person's profile due to missing record/tenant checks?
- Is data sent periodically to multiple vendors?
- Are there copies outside the primary store like logs, queues, caches, or manual files?

Each added point can create opportunities for the scenario, yet **system count is a factor**, not an automatic likelihood conclusion.

### 6.2. Processes and Human Error

- Do staff routinely export files manually or use controlled automated flows?
- Are recipients cross-checked before sending?
- Are file fields, sharing durations, and download permissions restricted?
- Can staff alter a privacy choice for many users without approval?
- Is there time pressure or work prone to repeated mistakes?

Human error is a risk source requiring control by design, **not just training reminders**.

### 6.3. Purpose and Intended Processing

For events occurring **by design**, do not score likelihood like hacker intrusion probability. For example, a system sending ad events by default on launch will have very high likelihood for the **data transmission** event, even with no security incident.

If the scenario is “individuals face discrimination due to data inference”, likelihood must examine **inference generation likelihood, likelihood of using inference in decisions, and conditions for harm to occur**.

### 6.4. Incident History, Testing, and Detection

Recorded incident counts can inform judgment, yet one must ask:

- Are the truly relevant flows being monitored?
- Are incidents under-reported due to missing intake channels?
- Are checks run before/after SDK, permission, and schema changes?
- Are documented controls actually operating?
- Do vendors supply relevant evidence or reports?

**Absence of incident evidence** differs from **evidence that danger is effectively controlled**.

### 6.5. Change Over Time

Likelihood can rise after:

- Expanding user groups or geographic regions.
- Increasing partner access levels.
- Shifting from aggregate data to identifiable data.
- Updating SDKs or opening additional endpoints.
- Cutting manual review staff or removing approval steps.
- Extending retention periods or permitting historical data reuse.

Assessments hold only for the **defined scope and time**; they must be revisited when conditions change.

## 7. Factors Determining Impact on Individuals

### 7.1. Data Type and Sensitive Context

Health info, private life, finances, children, precise location, personal relationships, and special data categories can lead to severe consequences. Yet impact cannot be determined solely from a “sensitive/non-sensitive” label.

For example, the name and work schedule of an individual under threat can create significant physical risk, even though each individual field is not necessarily a statutory special category.

### 7.2. Identifiability, Linkability, and Inference

A pseudonymous identifier can still link back to an individual when mapping keys, transaction data, or distinctive behaviors exist. Combining data across multiple sources can reveal information appearing in no single field.

Only when data has been genuinely anonymized under proper conditions can re-identification impact differ. Do not score impact low simply because names were removed or hashing was used.

### 7.3. Tangible and Intangible Consequences

| Consequence | Example |
| --- | --- |
| Financial loss | Malicious actors use exposed info for fraud or impersonation |
| Physical harm | Disclosing shelter or travel route of someone under threat |
| Psychological and reputational harm | Publishing private data causing shame, anxiety, or harassment |
| Discrimination | Inferred profile causes unfavorable classification of an individual |
| Loss of autonomy | Detailed tracking without understanding or controlling data use |
| Infringement of rights | Unable to exercise access, erasure, or objection because data spread to many parties |
| Restricted opportunities | Denied education, employment, or services due to wrong outputs or unexpected use |
| Chilling effect | Users avoid searching, studying, or expressing views for fear of surveillance |

You do not need to prove a consequence already occurred to assess **potential risk**. However, hypothesized consequences must be **contextually plausible**, avoiding automatically invoking worst-case scenarios without explaining the pathway leading there.

### 7.4. Duration, Scope, and Recoverability

Impact is typically higher if:

- Data is publicly disseminated and easily copied.
- Info can be used long-term for tracking or labeling.
- Consequences are hard to reverse, such as lost opportunities or disclosed secrets.
- Individuals struggle to detect or exercise rights due to many recipients.
- An error affects critical decisions over a long period.

Conversely, a misdisplay detected immediately, seen by few, uncopied, and equipped with effective correction can reduce consequences, **if those conditions are verified**.

### 7.5. Scale and Vulnerable Groups

Must examine both **how many people could be affected** and **the degree of harm possible to each noteworthy person or group**. Large scale can raise total societal impact, yet **must not obscure very severe consequences for a small group**.

Examples:

- One person at risk of violence when an address leaks can carry very severe impact.
- A default-sharing bug affecting hundreds of thousands can cause widespread harm even if individual fields are less sensitive.
- Children's data, employees in dependent relationships, or people struggling to exercise rights may require context-specific impact assessment.

### 7.6. Rights and Freedoms, Not Just Monetizable Losses

An individual may lose no money yet suffer unexpected surveillance, loss of autonomy, or undue pressure. Impact assessments must capture these harms rather than quantifying only direct costs.

## 8. Building a Clearly Anchored Likelihood Scale

An organization may use a **1–5** scale when lacking reliable probabilistic models. The goal is not to force assessors to guess a number, but to create a **shared language** across product, engineering, legal, and privacy teams.

Example for a **12-month assessment window**, noting it must be tuned to activity type and context:

| Score | Qualitative level | Illustrative anchor description | Evidence to review |
| ---: | --- | --- | --- |
| **1** | Very unlikely | Scenario has a clear mechanism but requires multiple rare conditions; tested controls exist, no ordinary viable path | Design, testing, history, and monitoring coverage |
| **2** | Unlikely | Viable pathway exists but exposure is relatively limited; multiple independent conditions must occur together | Frequency, access points, measure effectiveness |
| **3** | Possible | Scenario may arise in normal operation or plausible error; evidence mixed/insufficient | Operational observations, error patterns, testing, and uncertainty |
| **4** | Likely | High exposure opportunity, weak controls, or recurring signs; few enabling conditions needed | Recent incidents, configurations, exposure, and verification |
| **5** | Almost certain | Adverse event is default/periodic behavior of the design or continually occurring within assessed scope | Logs, requests, product configuration, direct evidence |

### 8.1. Do Not Assign Arbitrary Percentages to Scores

Do not claim score 3 equals “50%” or score 4 equals “80%” unless the organization has defined and validated probability bands. The scale above is **qualitative ordinal**, with no guaranteed mathematical spacing between levels.

Where reliable probability data exists, another method may use calibrated quantitative thresholds. Must describe **event definition, timeframe, and data sources** so other assessors can reproduce it.

### 8.2. Selecting Likelihood from a Specific Scenario

Suppose a learning page **makes everyone's progress public by default**:

- If the scenario is “progress displayed publicly to people outside the intended group”, likelihood may reach **5** based on confirmed default behavior.
- If the scenario is “learners lose job opportunities because outsiders view progress”, likelihood **is not automatically 5**. Must also assess the probability that viewers are decision-makers and that data drives that outcome.

Two different scenarios must carry different likelihood scores. Accurately stating **what counts as the adverse event** is a prerequisite for meaningful scoring.

## 9. Building a Clearly Anchored Impact Scale

Example of a **1–5** scale focused on individual consequences, independent of organizational damage:

| Score | Impact level | Illustrative anchor description |
| ---: | --- | --- |
| **1** | Very mild | Minor inconvenience, little data, brief duration, no significant consequence, easily remediated |
| **2** | Mild | Noticeable disruption of control or discomfort, narrow scope, impact generally remediable |
| **3** | Significant | Risk of substantive harm to confidentiality, reputation, autonomy, rights, or a concrete interest; may require intervention to remediate |
| **4** | Severe | Can cause major, prolonged, or hard-to-reverse damage such as exposing highly private info, discrimination, or losing key opportunities |
| **5** | Very severe | Can cause exceptionally heavy, lasting, or hard-to-remediate harm, e.g., physical safety risks, severe consequences to rights/freedoms of vulnerable groups |

### 9.1. Do Not Use Headcount as the Sole Proxy for Impact

An event affecting one person yet causing severe danger **must not automatically be scored mild**. Conversely, high headcount can increase response priority even when individual impact is moderate.

Two separate fields can be recorded:

- **Severity of consequence for the group reasonably likely to be hardest hit**.
- **Scope of people involved**, with estimated headcount or specific groups.

Avoid unfounded extreme assumptions choosing impact 5 for every situation, while also avoiding taking a majority average impact to hide a group suffering heavy harm.

### 9.2. Impact May Be Irreversible After “Deletion”

If sensitive information is downloaded by outsiders, deleting the source helps stop continuation yet **cannot guarantee recovery of copied versions**. When scoring impact, consider persistent consequences and whether controls can reduce them or not.

### 9.3. Multiple Consequence Types in One Scenario

Do not arbitrarily add reputational + financial + psychological impacts into a number exceeding the scale. Describe **each consequence type**, choose a justified severity level per approved assessment rules, and state the logic clearly. Additional impact dimensions can be used if governance requires, provided the combination rule is explained.

## 10. The Likelihood × Impact Matrix: A Prioritization Tool, Not a Law of Nature

A simple way to order qualitative assessments into a priority list is computing **illustrative score = L × I**, where L and I are 1–5 levels justified by evidence.

| L \ I | **1** | **2** | **3** | **4** | **5** |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **1** | 1 | 2 | 3 | 4 | 5 |
| **2** | 2 | 4 | 6 | 8 | 10 |
| **3** | 3 | 6 | 9 | 12 | 15 |
| **4** | 4 | 8 | 12 | 16 | 20 |
| **5** | 5 | 10 | 15 | 20 | 25 |

An organization can establish **internal screening conventions**:

| Sample score range | Illustrative operational priority | Typical actions to consider |
| --- | --- | --- |
| 1–4 | Monitor | Document, maintain controls, and review upon change |
| 5–9 | Review | Check possibility of reducing data/exposure, confirm owner and tests |
| 10–16 | High priority | Deep assessment, mitigation measures, approval, and tracking |
| 17–25 | Urgent handling per internal policy | Consider halting/phasing deployment and escalating to accountable leadership |

These bands are **not legal standards, do not automatically trigger or exempt DPIA, and are not thresholds permitting processing**. They merely help teams discuss under consistent rules.

### 10.1. Limitations of Multiplying Ordinal Levels

**A score of 4 is not double a score of 2 in probability or impact** when the 1–5 scale is qualitative ordinal. Thus L×I is a **priority index**, not monetary value, real probability, or an objective measure of absolute precision.

Two scenarios can share a score of 10 yet differ starkly:

- **L = 2, I = 5**: unlikely event yet very severe consequences.
- **L = 5, I = 2**: near-certain event yet mild consequences.

Do not treat the two scenarios identically merely for sharing the number 10. An impact-5 scenario may need **separate escalation even with low likelihood**, depending on risk criteria and legal duties.

### 10.2. Override Principles

Beyond the matrix, red flags requiring deep assessment can include:

- Potential to cause very severe harm to a group of people.
- Use of highly sensitive data or children's info in risky contexts.
- Broad and prolonged behavioral or location tracking.
- Automated decisions with significant effects.
- Discovery of out-of-purpose sharing flows or unmet processing conditions.
- Insufficient information to know recipients and residual risk.

These signals **do not establish a universal statutory threshold**; they are governance safeguards preventing the matrix from obscuring major dangers.

### 10.3. Do Not Sum Scores Like Adding Costs

Do not add L×I across different scenarios into “total risk = 88” and interpret it as an absolute quantity. One can tally risk counts by level, purpose, or owner, while keeping scenarios and scoring rationales separate so priorities are not distorted.

## 11. Inherent Risk, Existing Controls, and Residual Risk

### 11.1. Three Layers to Distinguish

1. **Inherent risk:** The scenario in its intended operating context before accounting for the specific controls under assessment. Assumptions must be stated so an unrealistic “zero protection anywhere in the world” concept is avoided.
2. **Existing/proposed controls:** Measures reducing likelihood, consequence, or both, backed by operational evidence.
3. **Residual risk:** Assessment after accounting for **controls actually deployed and verified**.

Measures **currently planned** should not automatically be subtracted from the residual risk of a running system. An extra column “projected post-improvement level” can be added for planning, while keeping it separate from current status.

### 11.2. Which Axis Does a Control Affect?

| Measure | Potential effect | What must be verified |
| --- | --- | --- |
| Record/tenant authorization | Reduces unauthorized access likelihood | Test cross-permissions, service account flows |
| Not collecting unnecessary fields | Can reduce impact if incident occurs, and cuts exposure | Have fields vanished from APIs, logs, queues, and vendors? |
| Genuine anonymization | Can reduce personal identification consequences | Linkability/re-identification potential in real context |
| Encryption at rest and in transit | Reduces likelihood of key-less parties reading data in relevant scenarios | Who holds keys, decryption rights, plaintext logs or exports |
| Purpose-based permissions | Reduces likelihood of out-of-scope reuse | Permissions, policy enforcement, and audits |
| Shorten retention | Reduces exposure and cumulative consequences over time | Have backup copies, logs, and recipients complied? |
| Valid notice/choice | Can reduce loss-of-autonomy risk and raise decision capacity | Is UI substantive, do SDKs honor states? |
| Incident detection and response | Can shorten incident duration and consequences | Detection capability, remediation, recipient coordination |
| Fairness testing and model quality review | Can reduce likelihood of wrong decisions or adverse effects | Data, groups, bias thresholds, and monitoring |

**Not every security control solves privacy dangers.** Encryption does not restrict an unexpected inferential analysis if the system itself holds valid permissions to decrypt and analyze.

### 11.3. Example of Computing Residual Level

Scenario: order management API allows one account to read another person's address due to missing object-level permission checks.

- **Before controls:** L = 4, I = 4, score = 16 on illustrative scale. Rationale L = 4: endpoint sees frequent calls and evidence of unauthorized access path exists. Rationale I = 4: address can reveal home location in especially sensitive contexts.
- **Deployed controls:** Server-side per-order authorization check, token scoping, API field reduction, cross-tenant testing, and anomalous query monitoring.
- **After verification:** May reassess to L = 2, I = 3, score = 6 **only if** controls truly cut access likelihood and data scope/consequences. If consequences upon address exposure cannot be reduced, **I may stay 4**, leaving residual score at 8.

These are instructional scores, **not predicting real-world probability**, and must not be copied as conclusions for an untested system.

### 11.4. Do Not Use Low Scores to Bypass Obligations

An activity may score low internally yet still require **appropriate purpose, legal basis, transparent notice, individual rights, retention limits, or legal procedures**. Legal compliance and risk assessment support each other; matrix results do not automatically license processing.

## 12. Uncertainty and Evidence Quality

### 12.1. Scores Cannot Be More Accurate Than Inputs

Two teams scoring L = 2 may rely on vastly different bases:

- Team A has cross-account access test results, API maps, and recent audit reports.
- Team B merely says “haven't seen anyone complain yet”.

These two L = 2 scores **do not carry equal confidence**. Thus risk records should include at least one field for **confidence level/uncertainty** and state why.

### 12.2. Example Confidence Classification

| Conclusion confidence | Illustrative evidence source | Next action |
| --- | --- | --- |
| **High** | Observed live system, appropriate tests, recent logs/assessments, verified scope | Record evidence and review schedule |
| **Medium** | Documentation and partial tests exist, but some assumptions or dependencies unverified | Plan verification for missing items |
| **Low** | Mainly anecdotal, incomplete model, unclear vendor, no test data | Do not use low score for hasty approval; prioritize gathering evidence |

This is an illustrative scale, not a mandatory standard.

### 12.3. Questions Helping Identify Uncertainty

1. Do we know **which data fields the system actually sends** in practice?
2. Do we know who holds read, onward-sharing, or export permissions?
3. Have we verified **data is deleted from copies and recipients**?
4. Is historical or event data cleaned/re-identified in other systems?
5. Is there research on impacts to affected groups, or just internal opinions?
6. Are product settings re-checked after version updates?
7. Have shifts made old observational data unrepresentative?
8. Is there independent challenge against the proposing feature team's assessment?

### 12.4. What to Do When Evidence Is Insufficient?

Do not automatically pick L = 1 for “no incidents”, nor automatically pick L = 5 as punishment for missing data. Instead:

- Record **undetermined/low confidence**.
- Use rating ranges or sensitivity scenarios to see how conclusions could shift.
- Require tests, contract reviews, or deployment limits before making decisions.
- If very severe risks exist, consider preventive measures or deep assessment even while likelihood remains uncertain.

**Unclear risk does not mean zero risk.**

### 12.5. Running Simple Sensitivity Analysis

Suppose impact is scored 4 while likelihood could be 2 or 4 depending on actual vendor permissions:

- Properly controlled case: illustrative score = 2 × 4 = 8.
- Broad vendor read permissions case: illustrative score = 4 × 4 = 16.

The priority action **is not picking a midpoint 12 right away**, but verifying actual access rights. If the release decision hinges on this verification outcome, the assessment must note **uncertainty conditions and approval criteria**.

## 13. A Repeatable Likelihood and Impact Assessment Workflow

### Step 1 — Define Activity Scope

Describe:

- Product or process.
- Processing purpose.
- Data subject groups.
- Data types, granularity, origin, and age.
- Operations: collection, reading, matching, storage, transfer, analytics, publication, and deletion.
- Controllers/processors/recipients, locations, and systems.
- Assessment window, e.g., next 12 months.

**No need to list every system on earth** before assessing. Yet facts must suffice for others to recognize the exact flow and scenario.

### Step 2 — Describe Adverse Scenarios

Write sentences containing **event, group of people, and consequence**. Each risk row should have one scenario clear enough to evaluate corresponding likelihood and impact factors.

For instance, instead of “AI privacy”, write:

> “Progress prediction model uses unnecessary personal circumstance factors, causing learners to be placed in a risk group and restricted from joining a program without proper correction mechanisms.”

### Step 3 — Assess Inherent Risk

Determine L and I under **conditions prior to the specific controls under review**, documenting rationale per defined scales. Do not use business goals to force low ratings.

### Step 4 — List Controls and Actual State

Distinguish:

- Operating with evidence.
- Operating but untested or lacking evidence.
- Currently implementing.
- Newly proposed.

Use only verified effective controls to adjust **current residual risk**. Future plans can populate a “projected post-improvement” column.

### Step 5 — Reassess L and I

State clearly:

- Which controls reduce the chance of the scenario occurring?
- Which controls reduce consequences if the event still occurs?
- Which consequences **are not reduced** by the measures?
- Do risks remain at recipients, copies, or inferred data?

### Step 6 — Record Confidence, Special Risks, and Decisions

If very high impacts remain, vulnerable people are involved, or activities require deep statutory assessment, **do not rely solely on L×I thresholds**. Assign owners and authorized reviewers.

### Step 7 — Formulate Treatment Plan

Paths may include **avoiding the activity**, **narrowing scope/purpose/data**, **changing design**, **adding controls**, **shortening retention**, **pausing**, or **accepting residual risk** when genuinely permitted and properly decided. Sharing risk via contracts/insurance **does not transfer away consequences to individuals or erase the organization's duties**.

### Step 8 — Monitor, Notify, and Review

Assessment does not end at the meeting:

- Verify requirements and controls were deployed.
- Reconcile notices with users' actual choices.
- Monitor incidents, near-misses, feedback, or complaints.
- Review upon changing vendors, SDKs, purposes, data groups, permissions, or retention.

### 13.1. Workflow Diagram

~~~mermaid
flowchart TD
    A[Select activity and time scope] --> B[Map data, purposes, subjects, and recipients]
    B --> C[Write concrete event and consequence scenarios]
    C --> D[Assess inherent likelihood and impact]
    D --> E[List controls and evidence]
    E --> F[Assess residual risk and confidence]
    F --> G{Special impact or deep assessment duty?}
    G -- Yes --> H[PIA/DPIA and expert review as needed]
    G -- No --> I[Treatment decision, owner, and check milestone]
    H --> I
    I --> J{Controls deployed and verified?}
    J -- No --> K[Reduce scope, delay, or add controls]
    K --> E
    J -- Yes --> L[Monitor and review upon change]
    L --> B
~~~

This diagram is an **operational framework**, unable to replace mandatory legal conditions, consultations, or expert rulings.

## 14. Running Example: Learning Analytics and Achievement Publication

Suppose an app has 50,000 learners. This number is purely **an assumption for practice**, not real service data. The app saves individual progress and wants to add a public achievement leaderboard.

### 14.1. Initial Processing Description

**Current purpose:** Learners view their own progress and resume courses.

**Data:** Account ID, course, completion timestamp, display name.

**Accessors:** Learners, certain support roles with proper permissions.

**Proposed new condition:** By default, generate a leaderboard by real name and progress, accessible to anyone with the link.

### 14.2. Scenario R1 — Unexpected Exposure

> “When the leaderboard is enabled by default, users' learning progress and real names can be viewed by people outside the class, causing them to lose control over achievement disclosure and risking unexpected evaluation or pressure.”

**Inherent L = 5** in the example because the display event occurs via default config, requiring no intrusion.

**Inherent I = 3** assuming significant impact on privacy and reputation of a group; **could be higher** if special circumstances make achievement exposure cause severe harm.

**Illustrative score: 5 × 3 = 15.** Internal label is high priority per Section 10 thresholds, yet **does not automatically conclude illegality or mandatory DPIA**.

### 14.3. Choosing Appropriate Controls

1. Default learning profiles to **non-public**.
2. Separate display name from real name and use only truly needed fields.
3. Restrict viewers to defined groups/classes where appropriate.
4. If allowing users to opt into sharing, clearly describe viewers, displayed data, and toggle mechanisms.
5. Enforce authorization on the server, not merely hiding links in UI.
6. Define display duration, copyability, and handling when users disable publication.
7. Assess legal basis/conditions and transparency duties before release.

### 14.4. Post-Redesign Assessment

If private mode is default, public access occurs only when proper conditions are met, the server enforces authorization, and tests prove outsiders cannot access without permission:

- Likelihood of “outsiders viewing beyond chosen scope” might drop from **5 to 2**, depending on evidence.
- Impact if a bug still exposes names and progress may **stay at 3** if consequence nature is unchanged.
- Illustrative residual score: **2 × 3 = 6**.

However, if the group faces special vulnerabilities, I must be revisited. If notices are wrong or the system still auto-sends data to another vendor, that scenario needs a **separate risk row**, not treated as solved just because the leaderboard was restricted.

### 14.5. Distinguishing Risk from Legal Objectives

A clearer choice UI can lower the risk of users **misunderstanding public visibility**. Yet choice does not automatically make an activity lawful if it still overcollects data, lacks a legal basis, or uses data for other purposes.

## 15. Example Multi-Scenario Matrix for a Service

The table below is **entirely hypothetical**, used to practice separating likelihood, impact, and rationale. Scores must not be copied into a real project lacking evidence.

| ID | Privacy scenario | L | I | Score | Primary rationale |
| --- | --- | ---: | ---: | ---: | --- |
| R1 | Learning progress displayed publicly by default | 5 | 3 | 15 | Event by design; affects autonomy and reputation |
| R2 | API allows reading another account's progress | 3 | 4 | 12 | Plausible pathway though exploitation unverified; could expose personal profile |
| R3 | Precise location logs kept long-term and analyzed beyond expectations | 4 | 4 | 16 | Periodic flow; info can infer private routines |
| R4 | Health data export package mis-sent to an outsider | 2 | 5 | 10 | Rarer opportunity yet personal consequences can be very severe |
| R5 | Marketing emails still sent after user withdraws choice | 4 | 2 | 8 | Queues/batches may be unsynced; impact usually narrow yet choice rights affected |
| R6 | Model infers inaccurately and auto-denies learning opportunities | 3 | 4 | 12 | Model bias/uncertainty, significant consequences to opportunity |

### 15.1. Reading Scores Properly

**R4 score 10** should not be downplayed just for being lower than R3 score 16; impact 5 demands reviewing special consequences and data prevention/delivery controls. Meanwhile, **R5 score 8** may still carry duties to stop processing, update consent, or respond to individual rights regardless of internal labels.

### 15.2. Data Needed to Re-Score

- R1: Inspect default settings, public routes, and user choices.
- R2: Cross-account/tenant access tests and endpoint permissions.
- R3: Log diagrams, identification level, storage locations, retention, and usage permissions.
- R4: Requester verification flow, temp files, download rights, and recipient checks.
- R5: Choice state across apps, queues, email provider, and retry jobs.
- R6: Model evaluation data, affected groups, automation level, and complaint mechanism.

No single generic test suite can verify all six scenarios.

## 16. Assessing Impact on Vulnerable Groups

### 16.1. Same Data, Different Consequences

Suppose an app records delivery locations or event check-ins:

- For most users, exposing one address may cause annoyance or privacy intrusion.
- For someone experiencing violence or stalking, exposing an address can pose severe physical safety risks.
- For a child or person living in dependency on another party, a behavioral record can raise risks of control or contextual harm.

Impact should consider the group reasonably likely to suffer severe consequences **with grounded rationale**, not relying on the majority's average impact for final decisions.

### 16.2. No Need to Speculate Sensitive Traits of Individuals

Risk-group assessment can use **general characteristics of the service and situation** without arbitrarily labeling specific individuals with sensitive traits. For example, a service supporting people needing shelter must rate location-exposure risk high due to **service context**, without guessing who is in danger.

### 16.3. State Assumptions and Limits

Avoid claims like “young users don't care about privacy” or “customers consented so they won't be affected”. Voluntariness, comprehension, ability to exercise rights, and consequences depend on design, relationships, and law.

### 16.4. Scale Does Not Erase Individual Severity

Some methodologies use individual headcount as an impact multiplier. If applied, it must be explained as **distinct from** per-person severity assessment. Do not let a system auto-compute impact by affected user count and thereby down-score low-headcount risks with massive consequences.

## 17. Risk Analysis for Profiling and Automated Decisions

### 17.1. Why Likelihood Is Hard to Score

A model may output predictions on every run, yet the **adverse event** is usually not “the model produced a score”. Assessable events can include:

- Inaccurate prediction causes users to be classified unfavorably.
- Model infers sensitive personal info outside purpose.
- A major decision is automatically applied without proper review checks.
- Input data is flawed and errors propagate to multiple services.

To score L, relevant test data is needed on **error rates, group exposure, decision application conditions, and detection/remediation capability**. Do not treat overall model accuracy as the probability of adverse impact for everyone.

### 17.2. Impact of Automated Decisions

Impacts can range from an ill-fitting lesson suggestion to restricted learning opportunities, service access, or significant benefits. Level I depends on:

- Does the decision automatically cause consequences or merely suggest?
- Can individuals understand, review, or correct data?
- Does any group suffer higher error rates?
- Does the consequence occur once or repeat long-term?
- Does it combine sensitive info, inference, or unnecessary history?

### 17.3. Appropriate Controls

- Input data restricted by purpose.
- Quality and bias checks suitable for affected groups.
- Separate suggestions from decisions with significant impact.
- Mechanisms for explanation, contestation/human intervention where legally required.
- Limit vendors and training-data usage.
- Ability to correct inaccurate data and re-review outcomes.

**Do not use a blanket “low-risk AI” label instead of specific scenarios and consequences.**

## 18. Role of Recipients and Vendors Across Both Axes

A system may control source data well yet transfer information to many external tools. To assess likelihood/impact, examine the **path after sharing**.

### 18.1. Factors Increasing Likelihood

- Vendor holds broader permissions than processing needs.
- SDK auto-collects metadata at initialization.
- Unknown subprocessors or remote access locations.
- No payload checks after version updates.
- An export file transferred manually via email repeatedly.
- No mechanism to stop data after users change choices.

### 18.2. Factors Increasing Impact

- Data includes home address, health, or detailed private info.
- Vendor can combine data across multiple sources.
- Unable to identify final recipients or onward-sharing potential.
- Files kept long-term, easily copied, lacking proper revocation mechanisms.
- Individuals struggle to use rights because data destination is unknown.

### 18.3. Accurate Notice Does Not Replace Controls

Disclosing recipient categories and purposes aids transparency, yet does not automatically justify **excessive sharing**. When a vendor receives more fields than needed, prioritize **data reduction at source**; where statutory choice or legal basis is required, satisfy those conditions as well.

### 18.4. Recipient Accountability and Evidence

An assessment needs to:

1. Determine controller/processor roles per activity.
2. Document contracts, scope, and processing purpose.
3. Reconcile data contracts with real payloads.
4. Verify permissions, subprocessors, and processing locations.
5. Check retention, deletion, and individual rights support.
6. Monitor changes affecting both likelihood and impact.

Do not use a contract containing the phrase “data confidentiality” as the sole evidence to score L low.

## 19. How Do Retention and Deletion Change Risk?

### 19.1. Retention Extends Exposure Duration

A store accumulating identifiable data for years creates more risk opportunities than a flow keeping only truly needed data briefly, all else equal. Yet **there is no automatic rule** that doubling retention doubles likelihood.

Impact can grow when longer data chains help infer habits or reveal private life stages.

### 19.2. Deletion and Data Minimization Can Reduce Both Axes

Location data example:

- Storing approximate location instead of precise coordinates can reduce **impact** of home-location inference.
- Not saving traces after feature completion can reduce **exposure** and likelihood of a history store being accessed.
- Not sending to ad tools eliminates an entire data-linkage risk stream.

Effectiveness review must check everywhere data still persists: **logs, queues, caches, backups, vendors, and derived data**.

### 19.3. Propagated Data Can Be Hard to Recover

If info has been published or transferred to many parties, deleting at source does not guarantee deleting all copies. This is why **public dissemination or onward sharing** scenarios often require reviewing impact on persistence and irreversibility.

### 19.4. Individual Rights Are Part of Assessment

If the system cannot locate data at recipients or cannot execute valid requests, users can lose control. That is **a privacy consequence in its own right**, not merely a ticket-operations issue.

## 20. PIA/DPIA and Deep Assessment Conditions

### 20.1. How Are Matrix Assessment and DPIA Related?

**Privacy Impact Assessment (PIA)** is an approach to studying privacy impacts in design and operations. **Data Protection Impact Assessment (DPIA)** is a term defined in certain legal frameworks with specific scope and conditions.

For example, under **GDPR Article 35**, a DPIA arises when a type of processing, in particular using new technologies and taking into account nature, scope, context, and purposes, **is likely to result in a high risk to the rights and freedoms of natural persons**; related laws and guidance specify further criteria.

One cannot state **“score 12 and above mandates a GDPR DPIA”** or **“score 9 means no DPIA”** solely from this lesson's illustrative matrix. Legal criteria, activity traits, and corresponding risk indicators must be evaluated.

### 20.2. When Is Deeper Review Needed?

Situations typically warranting screening:

- Behavioral or location tracking on a significant scale.
- Combining multiple data sources for deep profiling.
- Processing highly sensitive info or involving vulnerable groups.
- Using automated decisions with major impact on individuals.
- Broad data transfers to multiple parties or hard-to-control onward purposes.
- Unexpected public disclosure of personal information.
- Data processing in imbalanced power contexts.

This list is **not an exhaustive universal legal criterion**. It supports screening, after which appropriate focal points decide under law.

### 20.3. What Deep Assessment Should Include

1. Systematic description of processing activities and purposes.
2. Analysis of necessity, proportionality, and less intrusive alternatives.
3. Risk scenarios for individuals' rights and freedoms.
4. Justified likelihood/impact, assumptions, and uncertainty.
5. Mitigation controls, assignees, and effectiveness evidence.
6. Residual risk, decisions, and escalation/consultation mechanisms where needed.
7. Monitoring plan, subject rights, recipients, retention, and deletion.

If assessment finds processing could create high risk **without adequate mitigation**, evaluate next obligations or supervisory authority consultation under legal regimes having such mechanisms; do not use an internal sign-off to bypass duties.

### 20.4. Scores Do Not Replace Lawfulness Assessment

An activity with L = 1 and I = 1 yet lacking a required legal basis must still be fixed. Conversely, a high-risk activity is not automatically banned, but may demand specific conditions, controls, reviews, or expert decisions.

## 21. Choosing Treatment Measures Based on Both Axes

Some controls mainly **reduce likelihood**, some **reduce impact**, and some **avoid the scenario entirely**. Before selecting technology, ask whether risk comes from **data processing that is not genuinely necessary**.

### 21.1. Avoiding Scenarios by Not Processing

For instance, the product team wants continuous precise location to recommend courses by city. If only user-selected region info is needed, **skip continuous location collection**. This eliminates a whole class of tracking/inference scenarios rather than investing heavily in protecting unneeded data.

For personal data, this is often the most vital design question: **Can the goal be achieved with less data or without personal data?**

### 21.2. Reducing Likelihood

Consider:

- Server-side authorization checks per user, order, object, and tenant.
- Limiting staff/partner permissions and access duration.
- Endpoint authentication, webhook signing, and unauthorized-access protection.
- Field allowlists and event consumer restrictions.
- Blocking optional SDKs until proper processing conditions are met.
- Bulk export approvals and automated recipient checks.
- Monitoring anomalous events and tested error fixes.

Each measure must be evaluated against **specific scenarios**. For example, access control does not lower likelihood of **publication by design** if every viewer is granted read permission by the system.

### 21.3. Reducing Impact

Consider:

- Dropping unneeded fields or lowering precision.
- Shortening retention and limiting copies.
- Separating direct identifiers from business data, with linkage controls.
- Limiting sharing scope, recipients, and re-access capability.
- Mechanisms to revoke permissions, fix wrong data, or halt an adverse decision.
- Early detection and intervention to shorten consequence duration.

**Note:** Having a “Delete” button does not automatically make the impact of a copied public exposure mild. Real reversibility must be evaluated.

### 21.4. Reducing Both Axes

For instance, moving from detailed location logs to contextually appropriate aggregate metrics can:

- Lower the likelihood of a personal data store being misused because it no longer holds precise coordinates.
- Lower consequence severity if some statistics are disclosed.

Yet verify aggregation does not yield tiny groups, removes individual inferability when combined with external sources, and fits the processing purpose.

### 21.5. Conditional Residual Risk Acceptance

In governance, residual risk may be accepted **within legally permitted bounds**, after assessment, implementing needed controls, and defining owners/monitoring conditions.

Never:

- Accept an activity lacking a required legal basis simply because its score is low.
- Shift consequences onto individuals via generic terms and pretend risk disappeared.
- Count unimplemented controls as effective.
- Accept severe risk when recipients, data, and scope are unclear.
- Use an unauthorized person's signature as approval evidence.

### 21.6. Prioritizing Controls by Root Cause

| Scenario | Root-cause-aligned controls | Weak controls if used alone |
| --- | --- | --- |
| Accidentally emailing CSV to outsiders | Limit exports, verify recipients, expiring links, least privilege | Only increasing admin password complexity |
| Collecting location beyond purpose | Do not collect/reduce precision, stop SDK, transparency and processing conditions | Only encrypting the location database |
| Auto-publishing profiles | Private by default, server auth checks, proper choices | Only updating the privacy policy |
| Flawed scoring model causing harm | Reduce fields, subgroup testing, quality checks, correction/appeal mechanisms | Only limiting staff viewing dashboards |
| Data persisting in backups after deletion | Retention schedules, access locks, anti-resurrection mechanism, restore tests | Only deleting from the main UI screen |

## 22. YAML Template for a Privacy Risk Register

A good risk record must let readers see **which scenario a score belongs to**, what evidence exists, and who is accountable. Below is an example for a hypothetical learning feature, **not a real record or mandatory template**.

~~~yaml
risk_id: "PRIV-RISK-003"
process_name: "Learning Achievement Leaderboard"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
data_subject_group: "Learners using the feature"
processing_purpose: "Help learners track achievements"
processing_activity: "Display names and progress per viewer group"
scenario:
  event: "Progress displayed outside expected viewer group"
  source: "Public by default and incomplete permission checks"
  affected_data:
    - "Display name"
    - "Course completion status"
  potential_harms:
    - "Loss of control over information visibility"
    - "Contextual pressure or reputational impact"
assessment_window: "12 months from hypothetical release"
inherent_risk:
  likelihood: 5
  likelihood_reason: "Sample config enables public visibility by default"
  impact: 3
  impact_reason: "May create significant privacy impact"
  priority_score: 15
existing_controls:
  - control: "Private profile by default configuration"
    implementation_state: "planned_not_verified"
    verification: "No tests yet"
proposed_controls:
  - "Server-side group authorization"
  - "Reduce displayed data to learner-chosen name"
  - "Appropriate notice and choice mechanism"
residual_risk:
  likelihood: null
  impact: null
  priority_score: null
  reason: "Not re-scored because controls are unverified"
confidence: "medium"
unknowns:
  - "Copyability of public content"
  - "User groups with special risks"
owner: "Learning product business owner"
privacy_reviewer: "Assigned privacy focal point"
legal_review: "required_for_applicable_context"
pia_dpia_screening: "pending"
decision: "not_approved_for_activation"
evidence:
  - "User journey documentation and feature configuration"
review_triggers:
  - "Change default public visibility"
  - "Add data, purposes, or recipients"
  - "New incidents or complaints"
  - "Change permissions or retention periods"
~~~

### 22.1. Why Set Residual Risk to Null?

The example above has controls **merely planned**. Filling in L = 2 and I = 2 right at planning time creates an illusion of reduced risk even though the product has not changed. Update only after **implementation and verification evidence**.

### 22.2. Record Only Data Needed for Governance

A risk register should not contain:

- Lists of real names or sensitive user profiles.
- Tokens, connection keys, or credentials.
- Raw payloads containing addresses, conversations, or ID numbers.
- Security details exploitable by unauthorized parties.

Use **data categories, flow IDs, test IDs, and permissioned record references** to provide sufficient accountability without creating another personal data store.

### 22.3. Does a Risk Row Need One Legal Entity or Vendor?

Not necessarily. One scenario may span multiple components and recipients. Yet there must be an **owner accountable for coordination**, distinguishing responsibilities per actual role rather than letting “vendor handles it” leave the risk unowned.

## 23. TypeScript Example: A Bounded Scoring Helper

This snippet illustrates **input validation and priority screening**. It does not generate legal conclusions, replace evidence, or predict probabilities.

~~~ts
type Scale = 1 | 2 | 3 | 4 | 5;
type Confidence = "low" | "medium" | "high";

type PrivacyRiskAssessment = {
  scenarioId: string;
  scenarioDescription: string;
  assessmentWindow: string;
  likelihood: Scale;
  impact: Scale;
  likelihoodReason: string;
  impactReason: string;
  confidence: Confidence;
  controlsVerified: boolean;
  potentialSevereHarm: boolean;
  requiresLegalScreening: boolean;
};

type Priority = "monitor" | "review" | "high" | "urgent";

type AssessmentResult = {
  score: number;
  priority: Priority;
  escalationRequired: boolean;
  notes: string[];
};

function priorityFor(score: number): Priority {
  if (score >= 17) return "urgent";
  if (score >= 10) return "high";
  if (score >= 5) return "review";
  return "monitor";
}

function assessIllustrativeRisk(
  input: PrivacyRiskAssessment
): AssessmentResult {
  if (!input.scenarioId || !input.scenarioDescription ||
      !input.assessmentWindow ||
      !input.likelihoodReason || !input.impactReason) {
    throw new Error("Missing description, scope, or score rationale");
  }

  const score = input.likelihood * input.impact;
  const priority = priorityFor(score);

  // Deep review may be needed even when matrix score is low.
  const escalationRequired =
    priority === "urgent" ||
    input.impact === 5 ||
    input.potentialSevereHarm ||
    input.requiresLegalScreening ||
    input.confidence === "low";

  const notes: string[] = [];
  if (!input.controlsVerified) {
    notes.push(
      "Do not lower score based on unverified controls"
    );
  }
  if (input.confidence === "low") {
    notes.push(
      "Weak evidence: verification needed before concluding"
    );
  }
  if (input.impact === 5) {
    notes.push(
      "Very severe consequence: review separately even if likelihood is low"
    );
  }
  if (input.requiresLegalScreening) {
    notes.push(
      "Legal duties/conditions must be assessed independently of score"
    );
  }
  return { score, priority, escalationRequired, notes };
}

const example = assessIllustrativeRisk({
  scenarioId: "PRIV-EXAMPLE-1",
  scenarioDescription: "Progress leaderboard public beyond expectations",
  assessmentWindow: "12 months in hypothetical context",
  likelihood: 5,
  impact: 3,
  likelihoodReason: "Public visibility is default configuration",
  impactReason: "Could affect autonomy and reputation",
  confidence: "medium",
  controlsVerified: false,
  potentialSevereHarm: false,
  requiresLegalScreening: true
});

// example.score = 15; example.priority = "high".
// Do not read this example as proof of completed DPIA.
void example;
~~~

### 23.1. Strengths and Limitations

**Strengths:** Shared thresholds, requires rationale, raises review signals when impact is high, confidence is low, or legal assessment is needed.

**Limitations:**

- The function does not know real activities, roles, data sources, or statutory scope.
- Scores 1–5 remain qualitative and calibration-dependent.
- Flag **controlsVerified** does not prove controls are sufficient or fit the scenario.
- **requiresLegalScreening** is an operational signal, not a statutory engine written in booleans.
- The function does not track probability drift over time or dependencies across risks.
- Output **priority** only guides discussion; it does not auto-approve or ban processing.

Real systems must separate **inherent risk**, **verified controls**, **residual risk**, accountable owners, and impact assessment records where required.

## 24. Diagram of Cause – Likelihood – Consequence Relationships

Diagrams help verify whether teams are scoring the same scenario:

~~~mermaid
flowchart LR
    A[Activity: store and share learning progress] --> B[Condition: public profile by default]
    B --> C[Event: outsiders view progress]
    C --> D[Consequence: loss of information control]
    C --> E[Possible consequence: pressure and reputational impact]
    F[Permission controls and default settings] -. Reduces likelihood .-> C
    G[Reduce data detail and limit duration] -. Reduces impact .-> D
    G -. Reduces impact .-> E
~~~

**Usage:** When the security team proposes encryption to reduce likelihood, point out **which arrow** it affects. If the event is designed public visibility for system-authorized viewers, database encryption does not prevent that event. Changing defaults, reducing data, and controlling viewers may be needed.

### 24.1. Avoid Double-Counting Conditions and Consequences

If “large user count” was already counted when assessing exposure likelihood, affected scale may still be noted under impact, but explain clearly **why scale alters consequences** rather than automatically raising both L and I from the same number.

### 24.2. Multi-Step Dependent Scenarios

Example:

~~~mermaid
flowchart TD
    A[Vendor receives events] --> B{Any identifying or linkable data?}
    B -- No --> C[Assess residual inference and re-identification risk]
    B -- Yes --> D{Combined with data outside purpose?}
    D -- No --> E[Check retention, permissions, and onward sharing]
    D -- Yes --> F[Build cross-source behavioral profile]
    F --> G[Potential consequences to autonomy, reputation, or opportunities]
~~~

When steps depend on one another, evaluate the likelihood of **the entire chain occurring**, not treating step probabilities as independent and multiplying them without evidence. Simple matrices may not suffice for complex chains or correlated risks.

## 25. Seven Practice Scenarios

Scores in the scenarios below **only illustrate reasoning**, not risk levels of real-world services. Learners must substitute verified data and conditions when applying them.

### Scenario A — Customer File Emailed to Wrong Recipient

A support team exports CSVs with names, emails, addresses, and request contents. Sent manually every week to a partner, with a past instance of sending to the wrong person.

**Scenario:** Staff send the file to an unauthorized address, exposing contact info and support contents outside purpose.

**Illustrative likelihood: 4.** Repeated manual operation and similar prior incidents in the hypothetical context.

**Illustrative impact: 3 or 4.** Depends on privacy sensitivity of support contents, user groups, and spread potential.

**Controls:** Reduce fields, replace files with scope-limited APIs if suitable, verify recipients, expiring links, authorization, and incident response procedures.

**Lesson:** Cannot deduce likelihood from “email uses TLS”; the core risk is **the right recipient**, not only the transport channel.

### Scenario B — Continuous Location Tracking for Service Recommendations

An app only needs current region to suggest venues, yet collects precise background coordinates and keeps a one-year history.

**Scenario:** Location data is used to infer home address, workplace, personal habits, or shared externally beyond expectations.

**Illustrative likelihood: 4.** Continuous collection and long retention raise exposure; yet must check who actually accesses and for what purpose.

**Illustrative impact: 4; potentially 5** when special circumstances make location disclosure severely dangerous.

**Controls:** Collect only when feature requires, allow manual region entry where feasible, reduce precision, process locally, short retention, no secondary sharing without proper conditions.

**Lesson:** Switching from precise coordinates to selected region can **alter the scenario** far more than merely encrypting the location store.

### Scenario C — Learning History Transferred for AI Training

The learning platform sends study history and support chats to a generic model vendor under a vague “improve services” clause.

**Scenario:** Personal info or sensitive content is used beyond expectations, potentially inferred, memorized, or accessed through a new processing chain.

**Likelihood:** Cannot score firmly without knowing the model, data, reuse rights, processing techniques, and recipients. Record **low confidence** and require verification.

**Impact:** Could be significant or severe depending on content type, identifiability, subject group, and secondary use purpose.

**Controls:** Determine basis and purpose, omit unneeded data, consider synthetic/aggregate or genuinely de-identified data, restrict vendor, screen for PIA/DPIA where appropriate.

**Lesson:** Do not fill L = 1 just because “vendor promises security”, and do not fill I = 5 for every model without a plausible consequence pathway.

### Scenario D — Account Deleted Yet Data Reappears

A user deletes their account; primary database deleted it, yet old data remained in a queue and synced back into CRM.

**Scenario:** Personal data that was supposed to stop or be deleted upon valid request is recreated and continues being used.

**Illustrative likelihood: 4** if periodic sync jobs reliably run without anti-resurrection state blocking.

**Illustrative impact: 3** for violating control, potentially higher if data is sensitive or keeps getting shared externally.

**Controls:** Copy and retention management, anti-resurrection mechanisms, restore tests, recipient update workflows, rights execution monitoring.

**Lesson:** One successful delete command in the primary system **is not enough** to assess lifecycle privacy risk.

### Scenario E — Aggregate Report with Overly Small Groups

A dashboard shows wellness-program participation rates by department. Some departments have only one or two people, letting viewers guess individual info.

**Scenario:** Outputs called “aggregate” can still expose health info of participants in small groups.

**Likelihood:** Depends on number of small groups, dashboard access permissions, combinability with external sources, and filter design.

**Impact:** Can be severe given health data context and employment relationships; examine consequences to involved individuals.

**Controls:** Appropriate group thresholds, cross-filter differencing checks, reduce detail, restrict viewers, assess re-identification risk and processing conditions.

**Lesson:** **Removing names** does not automatically reduce likelihood/impact to zero individual risk.

### Scenario F — Model Automatically Rejects Scholarships

A system uses predicted performance scores from study history to automatically disqualify applicants. No mechanism exists to correct wrong data or request human review.

**Scenario:** Inaccurate data or flawed inference causes individuals to lose opportunities inappropriately.

**Illustrative likelihood: 3** if test data shows notable error rates yet evidence on real groups and outcomes is incomplete.

**Illustrative impact: 4** due to affecting educational opportunities; may shift based on real consequences and groups.

**Controls:** Data quality checks, subgroup error analysis where proper, limit model role, human approval where needed, rectification/appeal mechanisms, and transparency.

**Lesson:** Privacy and individual rights risks can exist **even when not a single record leaks**.

### Scenario G — Data Package Delivered to Wrong Account

A user requests structured data download. The API builds a file from multiple sources, yet the job ID is accessible by another account and download URLs appear in SDK logs.

**Scenario:** A consolidated personal data package is downloaded by an unauthorized person.

**Illustrative likelihood: 3 or 4**, depending on ID guessability, per-job access rights, token lifetime, and test evidence.

**Illustrative impact: 5** if the package holds sensitive history, multi-source info, and carries risk of exceptionally severe consequences.

**Controls:** Subject authentication, per-job authorization, short-lived scoped tokens, strip secrets from logs/SDKs, private temp storage, cross-tenant testing, and timely package deletion.

**Lesson:** Rare yet very high-impact risks must be **escalated and properly protected**, not masked by composite scores lower than common scenarios.

## 26. Periodic Reviews, Metrics, and Reassessment Triggers

### 26.1. What Invalidates an Old Assessment?

Risks must be reviewed when there are:

- New purposes or reuse of old data.
- New data sources, categories, or identification levels.
- New public, tracking, or automation features.
- Changes to SDKs, APIs, schemas, permissions, or export channels.
- New vendors, subprocessors, or processing regions.
- Changes to retention periods or deletion workflows.
- Significant increases in user volume or affected subjects.
- New complaints, incidents, penetration test results, or privacy audit findings.
- Findings that data subject rights are not executing properly.
- Changes in relevant laws and processing conditions.

Relying solely on annual review schedules can miss changes introduced after a single SDK update. Combine **change-based triggers** with an appropriate periodic review schedule.

### 26.2. Useful Metrics

| Metric | What to understand | What not to infer |
| --- | --- | --- |
| Percentage of data flows with verified maps | Inventory coverage | Sufficient grounds to score all flows low risk |
| Count of controls tested and passed | Verified effectiveness level | All consequences eliminated |
| Count of changes lacking pre-release privacy review | Governance gap risk | All unreviewed changes share the same risk level |
| Count of incidents and near-misses | Real signals to calibrate likelihood | Zero reported incidents means absolute safety |
| Time to remediate mis-sharing/mis-deletion | Ability to curb prolonged consequences | Fast remediation erases all past consequences |
| Count of data rights processed wrongly or late | Impact on individual control | This is merely operational cost, not privacy risk |
| Count of low-confidence risks | Where evidence is still needed | Low scores can be set due to uncertainty |

### 26.3. Who Should Participate?

A good review may require:

- **Business owner:** Purpose, user expectations, feature decisions.
- **Engineering and security:** Data flows, controls, authentication, testing, and evidence.
- **Privacy/legal focal point:** Processing conditions, rights, and assessment/notification duties.
- **Operations and support:** Incidents, individual requests, manual errors, and vendors.
- **User representatives or domain experts where appropriate:** Real-world impact on vulnerable groups or consequence bearers.

Feature creators hold the deepest system knowledge, yet may suffer from **shipping bias**. Challenge from people without direct schedule pressure is beneficial.

### 26.4. Decision Documentation Accountability

Records should list: owner, reviewer, authorized approver, evidence, risk level, pre-release conditions, remediation deadlines, and next review timing. If pausing or redesigning, document **rationale and reopening criteria**, avoiding leaving decisions only in meeting notes.

## 27. Practical Checklist

| Question before concluding | Expected evidence or action |
| --- | --- |
| Selected specific activity and timeframe? | Processing description, dates, and involved user scope |
| Scenario has clear adverse event, source, and consequence? | A single testable scenario statement |
| Separated individual risk from reputational/organizational damage? | Record of consequences to affected individuals |
| Analyzed risks from processing working as designed? | Scenarios for publication, tracking, inference, sharing, and retention |
| Likelihood scored for the exact event and timeframe? | Anchored L criteria, occurrence conditions described |
| Impact tied to real consequences, not just data labels? | Consequence categories, severity, and remediation capability |
| Considered headcount without obscuring high-risk groups? | Group analysis, scale, and individual impact |
| Documented identifiability and data linkability? | Sources, linkage keys, re-identification context |
| Reviewed children's/vulnerable groups' data where relevant? | Contextual assessment and specific risks |
| Evidence from APIs, SDKs, logs, vendors, or testing? | Document references and verification results |
| Recorded uncertainty and assumptions? | Confidence, unknowns, and verification plan |
| Separated inherent from residual risk? | Two score sets and corresponding controls |
| Proposed controls not counted as deployed? | Implementation state and verification evidence |
| Do controls actually reduce scenario likelihood or impact? | Explanation of each control's effect mechanism |
| Considered source-level data reduction controls? | Options for non-collection, field reduction, precision reduction |
| Checked recipients and onward sharing? | Data flow, contracts, permissions, and actual payloads |
| Reviewed retention, backups, queues, and deletion? | Retention schedule, copies, and anti-resurrection mechanisms |
| Very high impact cases needing separate escalation? | Red flags, review, and appropriate decisions |
| Matrix scores not misused as legal thresholds? | Documented limits and independent PIA/DPIA screening |
| Named owner and authorized approver? | Accountability and decision records |
| Technical pre-release conditions? | Policy gates, tests, and deployment state |
| Proper notice/rights/choices for subjects? | Real reconciliation against notices and rights workflows |
| Review schedule upon purpose, data, vendor, SDK changes? | Triggers and tracking calendar |
| Avoided keeping unnecessary real data in risk register? | Permissions, sample data, reference IDs, and audit retention |

## 28. Common Misconceptions

**“Privacy risk is mainly the risk of hackers stealing data.”** No. Publication, tracking, or misuse of purpose can affect individuals even when the system is never breached.

**“High likelihood means high impact.”** Two independent axes. Frequent behavior can cause mild consequences, whereas a rare event can cause very severe consequences.

**“Impact is measured in fines and lost revenue.”** That is organizational risk. Privacy assessment must state consequences to human rights and interests.

**“Data not on a sensitive list always means low impact.”** Contextual sensitivity, inference capability, and group traits can make consequences severe.

**“No incident reports so likelihood equals 1.”** Missing monitoring or feedback channels lets incidents go unnoticed. Assess coverage and other evidence.

**“Score 4 is double the probability of score 2.”** Incorrect on a qualitative ordinal scale. Multiplication is only a screening index.

**“Two risks both scoring 10 can be handled identically.”** Not necessarily. A 2×5 scenario differs in consequence from 5×2 and may require different escalation.

**“Low score means the activity is permitted.”** Legal conditions, purpose, rights, and obligations must be evaluated independently.

**“High score always means legally prohibited.”** Internal scores do not determine legality; deeper assessment and safeguards may be required by law.

**“Buying more encryption tools removes all privacy risks.”** Encryption can reduce some unauthorized access threats, yet does not fix unexpected purpose or scope exercised by someone holding decryption permissions.

**“Control is in the backlog so it lowers residual risk.”** Use only effective controls with proper evidence; backlog is a future goal.

**“One database delete sets impact to 1.”** Data may remain in copies, recipients, or public downloads.

**“More decimal places make scoring more accurate.”** Not when inputs are uncalibrated qualitative estimates; focus on rationale and confidence.

**“More users always means higher likelihood.”** Scale can raise exposure, yet scenario probability depends on processing methods and real controls.

**“Group of one person so risk is mild.”** One individual can suffer very severe consequences; do not use small scale to dismiss high-risk cases.

**“Having a privacy notice eliminates all impact.”** Notice supports comprehension and choice, yet does not erase harm from overprocessing or out-of-scope sharing.

**“Unclear what vendor does so scoring medium is safe.”** Missing evidence must be recorded as uncertainty with a verification plan, especially for sensitive data.

**“DPIA is always mandatory above a fixed L×I score.”** No. Must screen against laws and criteria applicable to the specific activity.

**“Risk assessed once so no need to revisit.”** Purposes, data, SDKs, recipients, permissions, and exposure can change continuously.

## 29. Self-Check Questions and Exercises

### 29.1. Conceptual Questions

1. Why can a default-public achievement leaderboard create privacy risk even if the API has no security vulnerabilities?
2. Distinguish **adverse event** from **consequence to individuals** in the mis-sent CSV scenario.
3. If an app runs an SDK on every launch, is that enough to score likelihood 5 for “user harassed”? What else is needed?
4. Can a scenario affecting only one person receive a very high impact score? Give a suitable context without speculating sensitive traits of a specific person.
5. Why does server-side encryption not eliminate the risk of using data to infer profiles beyond expectations?
6. What factors can give the same address field different impacts depending on context?
7. What constitutes evidence of **effective controls**, as opposed to implementation plans in the backlog?
8. Risk A has L = 2, I = 5 (score 10); Risk B has L = 5, I = 2 (also score 10). Why should they not be treated identically?
9. Does missing information from a vendor decrease or increase assessment confidence? Should scores be lowered automatically?
10. Why does an internal L×I threshold not replace statutory DPIA criteria?

### 29.2. Practice Exercise A — Data Publication Risk

**Assumption:** A platform has 5,000 learners. Profiles are currently private, yet an update makes course completion history public under real names. Viewable via links requiring no login.

**Requirements:**

1. Write at least two distinct scenarios: **unexpected display** and **data copied/reused**.
2. State conditions, events, affected groups, and consequences for each scenario.
3. Score likelihood/impact on a 1–5 scale, providing separate rationales.
4. Point out missing information causing low confidence.
5. Propose controls reducing likelihood and controls reducing impact.
6. Specify what must be checked in backend and user settings before enabling the feature.

**Hint:** Likelihood of **public display by design** differs from likelihood of **losing opportunities because outsiders view info**. Do not merge two scenarios into one score.

### 29.3. Practice Exercise B — SDK Data Risk

**Assumption:** A new analytics tool sends URL, IP, and device ID to a third party. Product claims “only sends stats”, yet no network trace evidence exists.

**Requirements:**

1. Define the **data transmission beyond description** scenario and **cross-source data linkage** scenario.
2. List cases where URLs can contain private information.
3. Explain why facts are insufficient to score likelihood accurately.
4. List tests reducing uncertainty: before/after choice, SDK init, logs, metadata, recipients.
5. Identify measures needed **before processing** if law requires corresponding conditions.
6. Propose a template for recording evidence without storing real personal payloads unnecessarily.

**Hint:** An SDK's risk does not lie only in data the app explicitly passes to a send call; the library may auto-collect metadata upon loading.

### 29.4. Practice Exercise C — Rare Risk with Heavy Impact

**Assumption:** A service exports health data on request. Packages are protected by expiring links; staff rate accidental mis-sending likelihood low. If it happens, the package could expose sensitive records spanning years.

**Requirements:**

1. Clearly write the “mis-sent/unauthorized download” event and suitable consequences.
2. Explain why impact can be very high despite low likelihood.
3. Propose checks for subject identity, tokens, URLs, logs, storage, download permissions, and temporary package deletion.
4. State why merely putting a password on the file is insufficient if the password is sent via the same channel to the wrong person.
5. Propose escalation criteria **outside the matrix score**.

### 29.5. Group Exercise — Cross-Challenge

Divide into three roles:

- **Product team:** Explains why the activity is necessary and proposes improvements.
- **Engineering/security team:** Proves how data actually traverses APIs, SDKs, logs, queues, and vendors.
- **Privacy team:** Evaluates consequences to individuals, legal conditions, and uncertainty levels.

Each group independently scores a scenario then compares **rationales for L and I**, not just numbers. If they diverge, demand evidence or rewrite the scenario for consistency. Record pre-release conditions and accountable persons.

### 29.6. Guiding Answers

There is no single numeric score answer for the assumptions above. Work meets requirements when:

- Scenarios are clear enough for **others to re-evaluate**.
- Likelihood is explained via exposure, event mechanism, controls, and evidence.
- Impact reflects plausible consequences to individuals, including severely affected groups.
- Scores come with **confidence, limits, and next actions**.
- Mitigation measures address root causes, not merely “more training” or “encryption”.
- Legal conditions, subject rights, and PIA/DPIA obligations are reviewed separately, not inferred from L×I scores.

## Conclusion

In privacy risk assessment, **likelihood** asks **how easily a specific adverse scenario occurs within a defined timeframe and context**; **impact** asks **what consequences individuals could suffer, how severely, and how hard they are to remediate if the scenario occurs**. Both dimensions require independent explanation and evidence, even though they can interrelate through how data is processed.

The L×I matrix is useful for organizing discussion, screening, and control prioritization, yet it is only a **qualitative governance indicator**. It does not measure exact probability, replace impact assessments, determine legal conditions automatically, or permit ignoring very severe consequences just because they are infrequent. Inherent risk, residual risk, and proposed controls must stay distinct; low scores are meaningful only when assumptions and controls are verifiable.

Good practice means **writing human-centered scenarios, reducing collection and sharing by design, testing real data flows, providing transparent notice, protecting data subject rights, controlling retention and deletion, documenting uncertainty, assigning owners, and reviewing when activities change**. When integrated into PIA/DPIA and the product development lifecycle, **Privacy by Design** turns risk assessment into responsible decisions and real protections for individuals.
