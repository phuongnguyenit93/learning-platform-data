# Advantages of qualitative analysis

Qualitative risk analysis uses structured descriptions, criteria, and judgments to assess the likelihood, impact, and level of concern of a risk. Instead of requiring every factor to be expressed in monetary terms or exact probabilities, this method uses levels such as very low, low, medium, high, and very high, paired with definitions so assessors understand and apply them consistently.

The advantages of qualitative analysis stand out when an enterprise needs rapid assessment, historical data is limited, impacts are hard to convert into numbers, or input from multiple departments must be combined. The method helps organizations identify scenarios, discuss context, compare issues against shared criteria, and prioritize actions. When executed in a structured manner, qualitative results support decisions on controls, resources, escalation, and residual risk tracking.

In the **SECURITY_GOVERNANCE_RISK** module, qualitative analysis helps connect assets, threats, vulnerabilities, impacts, risk appetite, and response measures. Enterprises can use it to screen risks, assess new services, review vendors, discuss incidents, and identify issues requiring deeper analysis.

## 1. What is qualitative analysis?

Qualitative analysis is an approach to assessing risk based on agreed descriptive criteria. Assessors examine the risk scenario, context, controls, and evidence to assign a level for likelihood, impact, or overall risk.

For instance, rather than estimating the exact probability of an administrator account being compromised next year, the assessment team can examine whether the account is protected by strong authentication, exposed to the Internet, holds broad permissions, has monitored activity, and whether threats align with the system. Based on defined criteria, the team rates likelihood as low, medium, or high and documents the rationale clearly.

Qualitative results are not arbitrary impressions. To be usable, the method requires:

- rating scales with clear descriptions for each level;
- criteria fitting the risk type and context;
- documented information, assumptions, and evidence;
- assessors with relevant understanding;
- ways to handle disagreements and uncertainty;
- rules translating results into priorities or actions.

### 1.1. Distinguishing qualitative, quantitative, and semi-quantitative methods

| Method | Assessment approach | Typical output | When useful |
|---|---|---|---|
| Qualitative | Uses descriptions, criteria, and structured judgment | Low/medium/high levels, explanation, and evidence | Numeric data is limited; screening or contextual assessment needed |
| Quantitative | Uses numeric data, probability, frequency, or loss models | Probabilities, loss ranges, expected values, or distributions | Reliable data exists and numeric impact comparison is needed |
| Semi-quantitative | Assigns numeric scores or weights to qualitative levels per rules | Scores, score bands, or rankings | Relative prioritization needed yet insufficient data for full quantitative models |

The three methods can complement each other. An organization may use qualitative analysis to screen a large portfolio, then quantitatively analyze select risks with very large financial or operational impacts. Semi-quantitative scores can aid sorting, yet do not convert judgments into empirical probabilities.

## 2. Key advantages of qualitative analysis

### 2.1. Fast execution and low resource overhead

Qualitative analysis typically does not require building complex statistical models, collecting long data series, or estimating monetary losses for every scenario. Teams can leverage existing asset records, control results, interviews, and domain expertise for initial evaluation.

This is especially useful when an enterprise has many systems, processes, or vendors requiring screening. Attempting to quantify every risk upfront can stall the program due to missing data and analytical capacity. Qualitative analysis quickly pinpoints issues needing attention and allocates resources toward high-potential-impact areas.

Speed is an advantage only when criteria and scope are clear. A brief meeting lacking preparation, evidence, and recorded assumptions can produce fast yet unreliable results.

### 2.2. Usable when historical data is limited

Many information security risks lack sufficient historical data to calculate exact probabilities. An enterprise may be deploying new technology, launching a new service, never having faced a similar incident, or lacking complete logging systems.

Qualitative analysis allows combining other information sources such as:

- asset exposure levels;
- threat prevalence and exploitability;
- architectural or process weaknesses;
- testing and control assessment results;
- input from vendors, specialists, and operations teams;
- similar scenarios in the industry or within the enterprise's environment;
- assumptions and conditions that could alter the risk level.

Assessment teams can make substantiated judgments without pretending to know an exact probability. Clearly record which parts rely on evidence, which on expertise, and which remain uncertain.

### 2.3. Reflects context and unique asset characteristics

Two systems sharing the same vulnerability type do not necessarily share the same risk level. An isolated test system using synthetic data and disconnected from production may have lower impact than a system processing transactions or customer data.

Qualitative analysis helps assessors incorporate context such as:

- asset value and criticality;
- data types and affected subjects;
- external accessibility;
- inter-service dependencies;
- control maturity;
- detection, response, and recovery capability;
- legal, contractual, and service level obligations.

Consequently, results reflect real-world specifics rather than relying solely on technical scores or an average number.

### 2.4. Harnesses expertise from multiple specialists

Information security risks often span multiple domains. Technical teams understand configurations and architecture; business owners understand processes and consequences; legal understands obligations; risk management understands appetite and authority; incident response teams understand how incidents unfold.

Qualitative analysis creates space to integrate these perspectives. Assessors can clarify assumptions, spot blind spots, and adjust judgments when new information arrives. This is particularly vital for scenarios with interconnected causes and consequences.

To leverage collective knowledge, invite the right people, separate expert opinions from risk acceptance decisions, and record dissenting viewpoints. Opinions from senior titles do not automatically outweigh technical evidence or input from direct operators.

### 2.5. Easy to explain and communicate to decision-makers

Levels like low, medium, and high are generally easier to grasp than complex probability models or loss distributions for non-specialists in data analytics. A description stating scenario, asset, cause, consequence, and controls helps leadership understand why a risk warrants priority.

Qualitative analysis also facilitates discussion across departments speaking different specialist languages. A CISO can explain technical risks via impacts on services, customers, obligations, and business objectives.

Clarity does not mean presenting only green, yellow, and red colors. Reports still need to state criteria, evidence, assessment limits, and proposed actions.

### 2.6. Supports screening and prioritizing risk portfolios

When hundreds of risks sit in a risk register, an organization needs a way to identify issues needing attention first. A shared qualitative scale enables preliminary comparison of risks by likelihood and impact.

For example, a disruption risk to a customer authentication system may be rated high because it affects multiple critical services. A risk of losing access to a minor internal tool may sit lower. Rating helps guide discussions on resources and deadlines.

Rankings should not be interpreted as absolute precision measurements. When two risks share a high rating yet differ in nature, also examine urgency, obligations, treatability, and uncertainty to decide priority.

### 2.7. Flexible across many risk types

The qualitative method can apply across numerous risk categories:

- information confidentiality, integrity, and availability;
- cybersecurity, vulnerabilities, and access management;
- privacy and personal data processing;
- service disruption and resilience;
- third parties, vendors, and supply chains;
- personnel, operational errors, and privilege abuse;
- compliance, contracts, and reputation;
- emerging technology, architecture changes, and product innovation.

Criteria must be tailored to each category. Confidentiality impact may examine data types and affected subject counts; availability impact may examine downtime and dependent services. Using a single generic description across all risk types forfeits the advantage of flexibility.

### 2.8. Suitable for early stages and rapid change

When designing new services, acquiring businesses, piloting technologies, or onboarding new vendors, real operational data is often lacking. Qualitative analysis enables initial assessment prior to launch, sets control conditions, and identifies questions needing answers in subsequent phases.

When environments shift rapidly, a qualitative assessment can be updated with new information without rebuilding a quantitative model. For example, when an actively exploited vulnerability emerges, teams can promptly reassess asset exposure and prioritize immediate action.

### 2.9. Supports control design and response planning

Qualitative analysis goes beyond rating risks. By clearly describing causes, events, and consequences, teams can identify missing controls, ineffective controls, and measures capable of reducing likelihood or impact.

For instance, if risk stems from vendor accounts holding broad access rights, teams can examine least privilege, strong authentication, time-bound access, session monitoring, and revocation procedures. If consequences are large due to lack of recovery options, measures can focus on backups, redundancy, and drills.

Qualitative outcomes thus support choosing among avoiding, mitigating, sharing, or accepting risk within delegated authority.

### 2.10. Can create an accountability trail when standardized

A well-documented qualitative assessment can show:

- who participated and their roles;
- scenarios and scope examined;
- applied criteria and scales;
- evidence and information sources;
- rating rationale;
- assumptions, limitations, and disagreements;
- decisions, owners, and next actions.

This record helps leadership, risk management, and audit understand how results were formed. Recording merely a “High” label without rationale provides insufficient accountability.

## 3. Summary table of benefits and governance value

| Advantage | Value to the enterprise | Conditions to realize value |
|---|---|---|
| Fast, low resource cost | Screens many risks and sets initial priorities | Clear scales, input data, and scope |
| Low dependence on historical data | Assesses new tech, services, or threats | Document judgment sources, assumptions, and confidence |
| Reflects context | Distinguishes risks of different assets and services | Information on assets, data, dependencies, and controls |
| Combines expertise | Uncovers blind spots and assesses multi-dimensional impact | Invite right stakeholders and manage disagreements |
| Easy to communicate | Helps leadership understand and decide | Explain rating levels with concrete rationale |
| Supports prioritization | Focuses resources on noteworthy issues | Consider obligations, urgency, and linked impacts |
| Flexible | Usable across many risk categories | Tailor criteria to each risk type |
| Supports early decisions | Embeds controls into design prior to operations | Defined triggers and accountable action owners |
| Creates evidence | Supports traceability and audit | Retain records, criteria, viewpoints, and decisions |

## 4. Factors enhancing the value of qualitative assessment

For the advantages above to materialize into real outcomes, enterprises must design a structured methodology.

### 4.1. Scales with concrete descriptions

A likelihood scale needs to explain each level using context-appropriate criteria. Considerations can include historical frequency, exposure level, threat actor capability, exploitability, control maturity, and triggering conditions.

Illustrative example:

| Likelihood level | Reference description |
|---|---|
| Very Low | Scenario unlikely under current conditions; few access paths and reliable controls |
| Low | Could occur but requires multiple conditions; existing controls substantially reduce opportunity |
| Medium | Plausible occurrence path; some conditions or controls remain uncertain |
| High | Scenario likely to occur due to significant exposure or weaknesses |
| Very High | Scenario ongoing, recurring frequently, or highly favorable exploitation conditions |

These are sample descriptions only. Enterprises need to calibrate them to their data, industry, and risk types. Avoid tying these levels to probability percentages without solid basis.

### 4.2. Multi-dimensional impact criteria

Impact can be assessed across multiple dimensions:

- financial and direct losses;
- operational and service disruption;
- data confidentiality, integrity, and availability;
- customers, partners, and data subjects;
- legal, contractual, and regulatory obligations;
- reputation and trust;
- human or environmental safety where relevant.

A scenario may have low financial impact yet very high impact on obligations or trust. Define how dimensions are aggregated—such as taking the highest impact level among critical dimensions or an approved aggregation rule. Do not arbitrarily average scores to reduce a severe impact.

### 4.3. Evidence and information sources

Judgments must rest on verifiable evidence. Sources may include asset inventories, configurations, logs, test results, incident reports, vendor records, contracts, interviews, and operational observations.

When sources conflict, record the discrepancy and determine the authoritative source or required additional checks. Do not cherry-pick the most favorable source while ignoring adverse data.

### 4.4. Recording confidence levels

Risk level and assessment confidence are two distinct pieces of information. A risk may be rated high with low confidence due to missing data; in that case, the organization still needs cautious action and must prioritize gathering information. A low rating with low confidence should likewise not be treated as proof that the risk is safe.

Confidence levels of high, medium, or low can be used based on completeness, currency, independence, and reliability of evidence. Record clearly what lowers confidence and what must be done to improve it.

## 5. How to conduct structured qualitative analysis

A basic process can consist of seven steps:

~~~mermaid
flowchart TD
    A[Define objectives and scope] --> B[Describe risk scenario]
    B --> C[Gather evidence and context]
    C --> D[Assess likelihood and impact]
    D --> E[Review controls and residual risk]
    E --> F[Discuss, calibrate, and record confidence]
    F --> G[Prioritize, decide, and assign actions]
    G --> H[Review upon changes]
    H --> B
~~~

### Step 1. Define objectives and scope

Clarify which decision the assessment supports: approving a new system, reviewing a vendor, prioritizing remediation, updating the risk register, or reviewing residual risk. Identify assets, services, data, units, and timeframe within scope.

### Step 2. Describe the risk scenario

Describe cause or condition, potential event, and consequence for objectives. Avoid overly generic phrases like “risk of cyberattack”. State clearly which assets could be affected, the pathway, and possible outcomes.

### Step 3. Gather evidence and context

Examine asset criticality, threats, vulnerabilities, existing controls, exposure levels, historical incidents, dependencies, and obligations. Record sources, update dates, and missing information.

### Step 4. Assess likelihood and impact

Apply agreed scales. Explain the rationale for each level. If multiple impact dimensions vary, record each dimension separately before determining the overall level.

### Step 5. Review controls and residual risk

Distinguish inherent risk from residual risk after considering controls. Do not assume a control is effective merely because it is documented; inspect evidence of design, deployment, and operation.

### Step 6. Discuss, calibrate, and record confidence

Invite stakeholders to review assumptions and outcomes. Document disagreements, new evidence, and reasons for adjustment. Evaluate result confidence, especially when data is limited.

### Step 7. Prioritize, decide, and assign actions

Compare outcomes against appetite, tolerance, and limits. Determine whether to avoid, mitigate, share, or accept risk. Assign owners, deadlines, completion evidence, and escalation criteria. Schedule re-assessment upon changes.

## 6. Supporting techniques for qualitative analysis

Qualitative analysis can employ several techniques. Selection depends on risk type, participant count, and uncertainty level.

| Technique | Usage | Advantages |
|---|---|---|
| Facilitated workshop | Cross-functional group analyzes scenarios and criteria together | Combines perspectives and clarifies assumptions directly |
| Expert interviews | Structured discussions with people understanding assets, operations, threats, or obligations | Extracts deep domain knowledge and context |
| Questionnaires | Collect judgments using a uniform set of questions | Scalable across many units and fast to aggregate |
| Scenario analysis | Describes a specific event and traces causes, impacts, and controls | Clarifies occurrence pathways and cascading consequences |
| Delphi | Collects independent judgments across multiple rounds with synthesized feedback and refinement | Limits dominance by vocal individuals in a group |
| Document and evidence review | Cross-checks policies, configurations, logs, contracts, and reports | Strengthens rationale and traceability |
| Cause-and-consequence analysis | Identifies contributing conditions, events, and consequences | Supports designing controls targeting root causes |

### 6.1. Facilitated workshops

Workshops fit when risks span multiple departments. The facilitator should send scope, scenarios, and required prep data in advance; explain scales; allocate time to each impact dimension; ask participants to state rationale; record dissenting viewpoints; and conclude with clear actions.

The facilitator should not steer the group toward a predetermined rating. If a decision-maker is present, ensure members can voice independent views.

### 6.2. Expert interviews

Interviews should use open-ended and verification questions. For example: from where can the system be accessed, which permissions could be abused, which controls have been tested, if the service stops which processes are affected, and what workarounds exist?

Record interviewees, roles, interview dates, key responses, referenced documents, and items needing verification. Do not treat a single statement as a final conclusion when independent evidence can be checked.

### 6.3. Delphi and independent judgment

When risks are novel or highly uncertain, collect independent judgments from a panel of experts. A coordinator synthesizes rationales, anonymizes feedback if appropriate, and runs a follow-up round to clarify differences. The goal is not forcing everyone to agree, but understanding why differences exist and producing a better-substantiated assessment.

## 7. Example: qualitative assessment of privileged account risk

An enterprise operates a customer data management system. Operations staff and a support vendor hold privileged accounts for incident handling. Information security discovered several accounts were not reviewed in the most recent cycle.

**Scenario:** if a privileged account is compromised or misused, an actor could access or alter customer data, change configurations, and disrupt services.

**Collected evidence:** account lists, authentication configurations, provisioning records, access logs, vendor contracts, permission review records, and recent inspection results.

| Factor | Observation | Illustrative qualitative judgment |
|---|---|---|
| Exposure level | Some accounts have remote access | Increases accessibility if access channels are unprotected |
| Authentication | No evidence confirming strong authentication across all accounts | Authentication control not yet fully proven |
| Permissions | Some accounts hold permissions broader than support duties | High potential consequence if accounts are abused |
| Monitoring | Logs exist but lack evidence of complete reviews | Detection capability may be limited |
| Vendor dependency | Vendor participates in incident handling | Must review permissions, durations, and access termination terms |

The assessment team may rate likelihood as medium or high depending on evidence regarding exposure and controls; impact may be high due to critical data and services. Overall outcomes must follow the matrix and criteria approved by the enterprise. Conclusions should not be drawn solely from this example table.

**Actions:** review and narrow permissions, enforce strong authentication, apply time-bound access, increase monitoring of privileged sessions, and re-verify vendor account lists. System owner executes; CISO advises and monitors; authorized person decides if residual risk exceeds limits.

**Value of qualitative analysis:** the team quickly identifies weaknesses and priority consequences even without sufficient data to compute exact account compromise probabilities or financial losses.

## 8. Example: qualitative assessment of a new cloud vendor risk

A unit wants to migrate an internal application to a new cloud vendor. The application stores employee data and integrates with the identity system. The vendor holds independent assurance reports, yet the enterprise lacks live operational data in the new environment.

Qualitative analysis can examine:

- types of stored data and sensitivity level;
- processing locations and sub-processors;
- vendor access permissions;
- identity, encryption, logging, and backup mechanisms;
- recovery capability and data portability out of the service;
- incident notification clauses, audit rights, and contract termination;
- platform lock-in and substitutability.

The assessment team can define prerequisites to complete before go-live, such as confirming data residency, restricting admin access, testing recovery, and approving contract terms. These conditions can be placed as control gates in the deployment workflow.

Qualitative analysis is helpful at this stage because the enterprise lacks historical figures on vendor incidents or real performance. Once the service operates, the organization can collect data to calibrate assessments or run quantitative analysis for high-impact scenarios.

## 9. Limitations of qualitative analysis and responsible use

Qualitative advantages do not eliminate its limitations. Without strong governance, results can be swayed by impressions, bias, and rater differences.

| Limitation | Risk to results | Mitigation |
|---|---|---|
| Subjectivity | Different people rate the same scenario differently | Define scales, use benchmark examples, and calibrate across teams |
| Confirmation bias | Selecting only evidence supporting initial impressions | Require examining contradictory evidence and alternative assumptions |
| Authority influence | Senior voices override specialists or operators | Collect independent input, facilitate neutrally, and log disagreements |
| Overly broad scales | Many disparate risks fall in the same level, making prioritization hard | Segment by impact, urgency, and confidence level |
| Outdated data | Assessment fails to reflect current state | Record source dates, data owners, and re-assessment triggers |
| Unclear confidence | Readers treat results as certain conclusions | Record confidence, assumptions, limitations, and missing data |
| Mechanical scoring | Overall score obscures severe impacts | Explain aggregation rules and examine dimensions separately |
| Failure to update | Risk changes while rating stays static | Set review schedules and re-assessment trigger events |

### 9.1. Avoiding bias in workshops

Practical measures include:

1. Send information and questions ahead for participant preparation.
2. Collect initial ratings independently prior to group discussion.
3. Invite appropriate technical, business, legal, and operations representatives.
4. Require evidence or rationale for every rating level.
5. Examine adverse scenarios and contradictory evidence.
6. Record disagreements rather than forcing artificial consensus.
7. Let authorized decision-makers decide after understanding specialist opinions.

### 9.2. Do not use qualitative analysis to hide missing data

When data is missing, state clearly what is missing and how it affects conclusions. If potential impact is very large, precautionary measures may be needed while collecting information. Do not rate risk low simply because no historical incident occurred or no exploitation evidence was found.

## 10. When should qualitative analysis be used?

Qualitative analysis is typically suitable when:

- performing initial assessments across many assets or processes;
- screening risks before selecting issues for deeper analysis;
- evaluating new services or technologies lacking historical data;
- assessing risks hard to convert into money or probabilities;
- combining multiple specialist perspectives;
- communicating quickly to leadership and owners;
- assessing changes, vendors, or new scenarios;
- updating quickly when the threat landscape shifts.

### 10.1. When is quantitative supplementation needed?

Quantitative or deeper analysis may be necessary when:

- major investment decisions depend on loss estimates;
- options must be compared by cost and benefit;
- risks carry very large financial impacts;
- sufficiently reliable incident, frequency, and loss data exists;
- estimating probability of meeting recovery objectives or scenario loss levels is needed;
- leadership needs to understand loss ranges or outcome distributions rather than a descriptive level.

Every risk does not need quantification. Invest in modeling only when results are likely to improve decisions and data is good enough. A numeric model built on weak assumptions can create an illusion of precision while leading to poorer decisions than a transparent qualitative assessment.

## 11. Combining qualitative and quantitative analysis

Enterprises can use a tiered approach:

1. **Qualitative screening:** assess the full portfolio to identify groups needing attention.
2. **Semi-quantitative analysis:** use rating scales and matrices to support relative rank ordering.
3. **Selective quantitative analysis:** model select critical risks when data exists and decisions require concrete numbers.
4. **Qualitative update:** interpret numeric results in context, record assumptions, and assess factors hard to quantify.

For example, an organization may qualitatively assess vendor dependency risk across its entire portfolio, then quantitatively analyze disruption costs for a vendor supporting a critical service. Quantitative results add loss detail; qualitative judgment remains necessary to evaluate reputation, obligations, and exit capability.

Do not arbitrarily add qualitative scores to monetary values or probabilities. An integrated methodology must be defined, explained, and approved.

## 12. Documenting results and evidence

A qualitative analysis record must suffice for others to understand how results were produced and re-evaluate them when context changes.

| Record component | Content |
|---|---|
| Objectives and scope | Decision to support, assets, services, units, and assessment period |
| Risk scenario | Cause/condition, event, and consequence |
| Information sources | Documents, data, interviews, testing, and update dates |
| Assessment criteria | Likelihood scale, impact scale, risk levels, and aggregation rules |
| Judgment | Rating levels and rationales for each dimension |
| Controls | Existing controls, design and operational status |
| Residual risk | Risk level after reviewing controls |
| Confidence level | Completeness, currency, and reliability of evidence |
| Viewpoints | Participants, disagreements, and handling |
| Decisions and actions | Options, owners, deadlines, and escalation |
| Review | Re-assessment date and trigger events |

### 12.1. Judgment recording template

~~~text
Risk ID:
Asset/service:
Affected objectives:
Scenario (cause - event - consequence):
Scope and context:
Evidence sources:
Likelihood: [level] - [rationale]
Impact: [per-dimension levels] - [rationale]
Existing controls:
Inherent risk:
Residual risk:
Confidence level: [high/medium/low] - [reason]
Assumptions and missing information:
Dissenting views:
Treatment proposal:
Owner and deadline:
Escalation criteria:
Next review date:
~~~

## 13. Roles in qualitative analysis

| Role | Contribution |
|---|---|
| Risk owner | Provides context, accountable for assessment and treatment proposal |
| Asset/service owner | Confirms criticality, data, dependencies, and consequences |
| CISO/InfoSec specialist | Analyzes threats, vulnerabilities, controls, and measures |
| Risk management | Maintains methodology, criteria, scales, and consistency |
| Legal/compliance | Clarifies relevant obligations and consequences |
| Operations/incident response | Provides information on operations, incidents, detection, and recovery capability |
| Facilitator | Manages discussion, records rationale, and handles disagreements |
| Approver | Decides treatment or risk acceptance per authority |
| Internal audit | Independently assesses methodology and records per assigned scope |

Assessors provide specialist judgment; authorized individuals decide on risk acceptance. These two responsibilities must be separated. A workshop reaching consensus does not replace formal approval if governance rules require another level to decide.

## 14. Common mistakes when leveraging qualitative advantages

- **Treating qualitative as personal intuition:** assigning ratings without criteria or evidence. Use defined scales and record rationale.
- **Using one scale for all risk types:** criteria fail to reflect traits of data, services, or vendors. Tailor to context.
- **Confusing risk level with confidence:** a low rating backed by weak data is mistaken for safe. Record confidence separately.
- **Equating fast with accurate:** cutting time by skipping data gathering and discussion. Preserve core control steps.
- **Letting authority steer outcomes:** members hesitate to voice disagreements. Gather independent opinions and log differences.
- **Using overall scores only:** overlooking a very severe impact dimension. Examine individual dimensions and aggregation rules.
- **Rating and stopping:** failing to assign owners or actions. Link to risk treatment and monitoring.
- **Failing to reassess:** judgments become invalid after asset or threat changes. Set triggers and review schedules.
- **False quantification:** assigning unsubstantiated percentages or monetary values to qualitative levels. Distinguish descriptions from measured data.
- **Omitting limitations:** reports hide what remains uncertain. Disclose assumptions, missing data, and scope of conclusions.

## 15. Quality check questions for qualitative analysis

Before using results to make decisions, the assessment team can verify:

1. Are objectives, scope, and relevant assets clearly defined?
2. Does the scenario describe cause, event, and consequence?
3. Do scales and criteria fit the risk type?
4. Are judgments grounded in documented evidence and information sources?
5. Are likelihood and impact assessed separately before aggregation?
6. Have legal, customer, service, and reputational impacts been considered?
7. Do existing controls have evidence of design and operation?
8. Are confidence level, assumptions, and missing information stated?
9. Are dissenting views documented and handled transparently?
10. Are results compared against appetite, limits, and authority?
11. Are owners, actions, deadlines, and escalation criteria assigned?
12. Is there a schedule or trigger event for reassessment?

If critical data is missing, record limitations and define actions to collect supplemental data. Do not present a rating level as a definitive conclusion when the supporting basis is weak.

## Conclusion

Qualitative analysis offers advantages in speed, cost, usability when data is limited, contextual reflection, and combining knowledge from multiple experts. The method also helps communicate results understandably, screen portfolios, and support early-stage control selection. These benefits materialize only when organizations use clear scales, appropriate evidence, qualified participants, confidence documentation, and bias management. Qualitative analysis can stand alone for many initial decisions or combine with quantitative analysis when deeper understanding of critical risks is needed.
