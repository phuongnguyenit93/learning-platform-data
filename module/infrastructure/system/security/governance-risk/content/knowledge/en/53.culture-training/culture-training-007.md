# Measuring awareness

Measuring information security awareness is the process of collecting, analyzing, and interpreting evidence to determine how well employees and stakeholders understand, retain, recognize, and perform information protection behaviors. This activity helps the organization know whether its communication, training, and security culture programs are producing real change or merely fulfilling session attendance quotas.

Awareness is more than recalling a rule. An employee may know not to share passwords yet still approve an unusual MFA prompt when rushed; a manager may score high on a test yet not know which channel to use to report an incident. Therefore, measurement must examine multiple layers: reach, knowledge, situational recognition, behavioral intention, observable behavior, and information security outcomes.

In the **SECURITY_GOVERNANCE_RISK** module, measuring awareness is part of culture and training governance. Results should help leadership, the CISO, GRC, HR, and process owners identify gaps, prioritize high-risk groups, adjust content, improve the work environment, and demonstrate that the program contributes to reducing risk. Data must be collected purposefully, interpreted cautiously, and protect participant privacy.

## 1. Purpose and scope of measurement

Measuring awareness helps answer governance questions:

- Are employees receiving the necessary information and training?
- Do they understand the rules and know how to apply them in realistic scenarios?
- Can they recognize signs of phishing, unusual requests, and data leakage risks?
- When facing a situation, do they choose safe actions and report via the right channel?
- Do managers create conditions for staff to follow processes?
- Is the program improving over time and across target groups?
- Which behaviors are creating remaining risks?
- Where does the organization need to invest, revise processes, or add tool support?

### 1.1. Measurement subjects

Depending on program scope, subjects may include:

- full-time and part-time employees;
- managers, executives, and approvers;
- engineering, operations, information security, and support teams;
- personnel holding privileged access;
- employees processing personal or sensitive data;
- finance, HR, procurement, and customer support staff;
- contractors, consultants, and vendor personnel holding access;
- external partners or users where covered by program scope.

Do not assume all groups require the same content and measurement methods. Finance staff may need to recognize payment transfer fraud; developers need to understand protecting secrets and handling vulnerabilities; managers need to know approval and incident reporting duties.

### 1.2. Units of analysis

Units of analysis must be defined upfront to avoid misinterpretation:

- individuals participating in a specific activity;
- work groups or departments;
- roles or access privilege groups;
- locations or legal entities;
- the entire organization;
- vendors or partner groups.

When reporting at the group level, ensure a sufficient participant count to reduce individual re-identification risks. For small groups or sensitive data, aggregate groups or report only qualitatively.

### 1.3. Timeframes

Measurement can be conducted:

- before training to establish a baseline;
- immediately after training to measure intake;
- after an interval to measure retention;
- periodically to track trends;
- after incidents or process changes;
- before and after a specific intervention.

A test right after a class does not prove long-term retention or behavioral change. Choose timing aligned with measurement objectives.

## 2. Distinguishing awareness, knowledge, behavior, and outcomes

These concepts are related but cannot substitute for one another.

| Concept | Meaning | Example evidence |
|---|---|---|
| Awareness | Recognizing an issue, understanding importance, and knowing what to watch for | Self-assessments, feedback, scenario responses |
| Knowledge | Knowing rules, concepts, and processes | Tests, scenario questions |
| Skill | Ability to execute an operation or process properly | Practicing phishing reporting, data handling |
| Attitude | Perspective and willingness to perform secure behaviors | Attitude surveys, interviews |
| Behavior | Actual actions in a work context | Reporting suspicions, using MFA, handling data properly |
| Outcome | Impact on exposure and incidents | Incident rates, losses, detection time |

### 2.1. Why test scores are not enough

Test scores mainly reflect the ability to answer questions at one point in time. Results can be skewed by short-term memory, question difficulty, language, test-taking skill, and prior exposure to answers. They do not directly prove learners will act correctly on the job.

### 2.2. Why training completion rates are not enough

Completion rates show that employees accessed or finished an activity as defined by the system. They do not show whether content was relevant, understood, or applicable. A program with 100% completion can still fail to reduce risky behavior.

### 2.3. Why incident counts are not enough

Incident counts may drop due to weak detection, employee underreporting, or classification changes. Rising reports sometimes reflect a healthier reporting culture rather than rising risk. View alongside severity, exposure, detection capability, and behavioral data.

## 3. Multi-layer measurement model

A practical model can trace from inputs to outcomes:

~~~mermaid
flowchart LR
    A[Reach and participation] --> B[Knowledge and retention]
    B --> C[Recognition and skills]
    C --> D[On-the-job behavior]
    D --> E[Exposure and incidents]
    F[Context, tools, processes, and leadership] --> D
    G[Measurement and feedback] --> A
    G --> B
    G --> C
    G --> D
    E --> G
~~~

This model highlights that behavior does not depend on knowledge alone. Hard-to-use tools, complex processes, time pressure, conflicting job targets, or managers failing to lead by example can prevent knowledgeable staff from executing secure behaviors.

### 3.1. Layer 1 — Reach and participation

Measures whether content reached the right audience:

- assignment rate;
- access rate;
- completion rate;
- attendance rate at guidance sessions;
- on-time completion rate;
- reach among contractors and new hires.

### 3.2. Layer 2 — Knowledge and retention

Measures comprehension and recall:

- information handling rules;
- recognizing phishing and social engineering;
- incident reporting workflows;
- authentication and device protection principles;
- data sharing and tool usage rules;
- role-based responsibilities.

### 3.3. Layer 3 — Recognition and skills

Measures ability to identify and execute:

- distinguishing legitimate from unusual requests;
- verifying payment account changes;
- reporting suspicious emails or messages;
- choosing proper data-sharing channels;
- handling lost devices or documents;
- taking initial steps when discovering an incident.

### 3.4. Layer 4 — Behavior

Measures real actions, for example:

- reporting suspicious emails;
- verifying recipients before sending data;
- using approved storage channels;
- locking screens and safeguarding devices;
- verifying fund transfer requests;
- refraining from sharing authentication codes;
- reporting incidents within required timelines.

### 3.5. Layer 5 — Risk outcomes

Tracks relevant indicators:

- incidents caused by operational errors or social engineering;
- losses from fraud;
- data exposure levels;
- time from discovery to report;
- rate of early-reported incidents;
- severity and impact levels.

These outcomes are shaped by many factors beyond training. Do not attribute all incident changes to a single awareness campaign.

## 4. Defining measurement objectives and questions

Before picking metrics, clarify which decisions will be supported. A solid objective specifies the target group, behavior or competency to improve, and timeframe.

### 4.1. Turning broad goals into measurable objectives

Broad goal: "Raise phishing awareness."

More specific objective:

"Next quarter, increase the rate of employees accurately recognizing and reporting phishing emails within the pilot group, while reducing credential submission rates on simulated pages. Evaluate via controlled simulations, user reports, and scenario surveys."

Objectives must specify:

- target group;
- behavior or knowledge to improve;
- metrics;
- baseline;
- target and deadline;
- data sources;
- analysis approach;
- owner;
- actions if targets are missed.

### 4.2. Measurement questions

Examples:

- Do new hires know the incident reporting channel?
- Do privileged users understand temporary access workflows?
- Do finance staff verify payment account changes via an independent channel?
- Can employees classify data before sharing?
- Do managers handle suspicious reports without blaming reporters?
- Post-campaign, did time to report suspicious emails drop?

### 4.3. Program logic assumptions

A causal chain can be outlined:

1. relevant content and regular practice help learners understand rules;
2. better knowledge and skills help learners recognize situations;
3. supportive processes and tools enable learners to perform secure behaviors;
4. sustained behaviors reduce certain forms of exposure;
5. incident data and feedback help the organization improve the program.

Every link needs evidence. If knowledge rises yet behavior stays flat, investigate workplace barriers rather than merely adding lessons.

## 5. Designing a metric framework

Metrics should balance deployment reach, competency, and behavior. An overly large metric set increases collection overhead and makes reports hard to act on.

### 5.1. Leading indicators

Leading indicators warn of or demonstrate enabling conditions forming before negative outcomes occur.

Examples:

- percentage of new hires completing onboarding on time;
- percentage of employees knowing reporting channels;
- percentage of managers joining role-based guidance;
- rate of phishing reported within target timelines;
- rate of unusual transactions verified per workflow;
- completion rate of data protection exercises.

### 5.2. Lagging indicators

Lagging indicators reflect outcomes that have already occurred:

- number of confirmed social engineering incidents;
- number of misdirected sensitive data sends;
- losses from fraud;
- number of incidents caused by credential sharing;
- number of data handling process violations;
- severity of human-factor incidents.

Lagging indicators matter, though they arrive late and depend on detection/reporting capability.

### 5.3. Layered metric set

| Layer | Example metrics | Question |
|---|---|---|
| Reach | Percentage of audience receiving content | Did content reach the right people? |
| Participation | Participation/completion rate | Did learners engage? |
| Knowledge | Test scores and accuracy by topic | What did learners understand? |
| Skill | Accuracy rate in scenario exercises | Can learners perform it? |
| Behavior | Reporting, verification, proper handling rates | Are learners applying it? |
| Environment | Rate of processes/tools supporting secure behavior | Is the organization enabling them? |
| Outcome | Frequency, severity, and impact of incidents | How is risk changing? |

### 5.4. Metrics require clear definitions

Every metric should define:

- name and objective;
- numerator and denominator definitions;
- unit and measurement period;
- target group;
- data source;
- exclusion rules;
- owner;
- baseline and target;
- alert thresholds;
- limitations and misinterpretation risks;
- actions when results deviate.

## 6. Measurement methods

No single method captures all aspects of awareness. Combine methods to cross-check findings.

### 6.1. Awareness surveys

Surveys gather self-assessments of knowledge, attitudes, confidence, process clarity, and perceptions of culture.

Sample questions:

- Through which channel do you report an incident?
- How confident are you in recognizing phishing emails?
- Do you know how to verify an unusual money transfer request?
- Can you locate the data handling policy when needed?
- Do you feel safe reporting a mistake?
- Do current workflows support you in working securely?

Self-reported surveys can be skewed by social desirability bias, recall error, and question interpretation. Combine them with exercises and behavioral data.

### 6.2. Knowledge tests

Tests can use multiple-choice, short-answer, scenario, or classification questions. Ensure:

- questions align with learning objectives;
- plain language is used;
- trick questions are avoided;
- difficulty is balanced;
- scenario-based items are included;
- results are broken down by topic;
- equivalent pre/post questions are used to reduce answer memorization.

### 6.3. Phishing and social engineering simulations

Simulations assess recognition and reporting in mock scenarios. Metrics can include:

- open rate;
- click rate;
- simulated form submission rate;
- report rate;
- time to first report;
- rate of users reporting prior to reminders.

Simulations require approval, clear scope, zero real password collection, no work disruption, and no participant shaming. The goal is learning and control improvement, not punitive leaderboards.

### 6.4. Scenario exercises and role-play

Learners handle work-like scenarios, such as:

- receiving a request to change a vendor bank account;
- receiving a call asking for an MFA code;
- sending a file with customer data to a partner;
- discovering a lost device;
- spotting an unusual access alert;
- receiving a request to install software outside the catalog.

Evaluate choices, action order, reporting channels, and reasoning. Scenarios should include multiple plausible options to test judgment, not just rule memorization.

### 6.5. Process observation

Approved workflow observations or record sampling can verify whether secure behaviors occur. Disclose the purpose, bound scope, and avoid collecting unneeded data.

### 6.6. Operational data

Sources may include:

- suspicious email reporting systems;
- help desk and service desk;
- incident management;
- DLP and access reviews;
- payment approval workflows;
- LMS and HR onboarding;
- data handling tickets;
- compliance check results.

Operational data reflects real contexts but can be inconsistent, lack denominators, or shift when tools and processes change.

### 6.7. Interviews and focus groups

Interviews explain why learners choose certain actions, where obstacles sit, and which messages confuse them. Qualitative insights do not automatically represent the whole organization, yet they clarify quantitative trends.

## 7. Designing quality surveys

Good surveys measure what needs to be known while minimizing bias.

### 7.1. Writing clear questions

Best practices:

- ask one idea per question;
- use wording familiar to respondents;
- avoid assuming respondents know jargon;
- avoid leading questions;
- specify timeframes when asking about behavior;
- include "don't know / not applicable" where suitable;
- never pressure participants to disclose sensitive details.

Ambiguous example: "Do you always follow all security rules?"

More specific example: "In the past 30 days, when needing to send a file containing customer data outside the organization, how often did you verify the recipient and use an approved sharing channel?"

### 7.2. Scales

Options include:

- true/false items;
- 5- or 7-point Likert scales;
- frequency scales;
- action-choice items;
- open-ended scenario items;
- confidence scales.

Clearly define scale points. For instance, a frequency scale of "Never / Rarely / Sometimes / Often / Always" requires a defined timeframe.

### 7.3. Sampling and response rates

Low response rates can bias results if respondents differ from non-respondents. Ensure:

- defining the population and sampling approach;
- stratifying by role or risk level when needed;
- reporting invitees and respondents;
- comparing respondent demographics against the population where suitable;
- avoiding strong claims from small samples;
- not forcing voluntary surveys without proper grounds and notice.

### 7.4. Pre-testing

Before broad rollout:

1. review questions with specialists and learner representatives;
2. pilot with a small group;
3. check comprehension and completion time;
4. identify confusing items;
5. refine and record versions;
6. test result aggregation logic.

### 7.5. Consistency and reliability

If multi-item scales measure one construct, verify whether items genuinely reflect the same construct. Do not collapse unrelated topics into one composite score merely for reporting convenience.

## 8. Measuring through phishing simulations

Phishing simulations are widely used but require careful interpretation.

### 8.1. Core metrics

| Metric | Interpretation |
|---|---|
| Delivery rate | Percentage of simulated emails delivered to valid mailboxes |
| Open rate | Percentage of emails opened as measured by the tool |
| Click rate | Percentage of recipients clicking the link |
| Submission rate | Percentage of users submitting data on the simulated page |
| Report rate | Percentage of recipients reporting the email |
| Time to report | Time from sending until report submission |
| Repeat susceptibility | Percentage of participants repeating risky actions across rounds |

Open rate can be unreliable due to automatic image loading, proxies, or email protection features. Thus, do not use open rate as a primary awareness metric.

### 8.2. Separating clicks and reports

A user might click an email, then recognize it and report it. Clearly define event sequence and calculation rules. A user might also report via multiple channels; prevent double counting.

### 8.3. Measuring reporting behavior

Report rates and time to report are often more informative than click rates alone. However, low report rates may stem from hard-to-find report buttons, fear of blame, or unfamiliarity with workflows. Check both UX and environment.

### 8.4. Safe simulation design

- obtain approval from the program owner;
- define objectives and scope;
- never collect real passwords or MFA codes;
- never deploy malware or collect unnecessary personal data;
- avoid scenarios causing panic or safety impacts;
- avoid exploiting sensitive events;
- notify and handle data per policy;
- provide post-simulation learning content;
- offer support and Q&A channels;
- evaluate aggregates instead of shaming individuals.

### 8.5. Avoiding turning simulations into a "gotcha" contest

If employees view simulations as punitive, they may hide mistakes or report less. Communicate the improvement goal, deliver immediate post-scenario feedback, and focus on fixing systemic causes.

## 9. Measuring by role and risk level

An effective program defines which groups need which knowledge and behaviors.

| Group | Focus topics | Suitable measures |
|---|---|---|
| All staff | Phishing, MFA, devices, incident reporting, data | Surveys, quizzes, simulations, report data |
| Managers | Approvals, escalation, reporting culture, team risks | Scenarios, interviews, decision reviews |
| Finance/procurement | Payment fraud, vendor changes, independent verification | Role-play, transaction sample audits |
| Human resources | Employee data, recruiting, onboarding/offboarding | Scenarios and workflow checks |
| Developers | Secure coding, secrets, dependencies, threat models | Labs, code reviews, pipeline outputs |
| System administrators | Privileged access, logging, backups, change control | Hands-on tasks and config reviews |
| Customer support | Identity verification, customer data, social engineering | Role-play and quality reviews |
| Data-handling staff | Classification, sharing, retention, deletion | Scenario exercises and sample checks |
| Contractors/partners | Access rules and incident reporting | Onboarding, attestation, contractual checks |

### 9.1. Role-based learning objectives

Learning objectives must describe observable actions. Examples:

- finance staff verify payment account changes via an independent channel;
- developers keep secrets out of source repositories;
- managers escalate incident reports to designated contacts;
- customer support verifies identity before disclosing information;
- privileged users apply temporary access and log reasons.

### 9.2. Segmenting by exposure level

Groups with high privileges, sensitive data handling, or vendor interaction need deeper evaluation. Segmentation must rely on role duties and job risk, not personal bias.

## 10. Designing baselines and pre/post measurement

To assess change, establish a baseline before launching programs or interventions.

### 10.1. Baseline

Baselines may include:

- initial knowledge scores;
- situational recognition rates;
- reporting rates;
- accuracy rates in exercises;
- time to report;
- confidence levels;
- incident counts and severity;
- state of supporting tools and processes.

### 10.2. Pre- and post-measurement

Pre/post comparisons detect shifts, though require attention to:

- using equivalent questions;
- choosing appropriate intervals;
- controlling for participant sample shifts;
- logging concurrent initiatives;
- distinguishing knowledge gains from behavioral gains;
- accounting for seasonality and workload swings.

### 10.3. Comparison groups

Where appropriate and approved, compare intervention groups with groups not yet exposed or scheduled later. Never withhold essential security controls solely to create a control group. Phased rollouts can evaluate impact while ensuring all groups receive measures promptly.

### 10.4. Difference-in-differences

With intervention and comparison groups, relative change can be examined:

\[
\text{DiD}=(Y_{\text{intervention,post}}-Y_{\text{intervention,pre}})
-(Y_{\text{comparison,post}}-Y_{\text{comparison,pre}})
\]

This method helps only when assumptions hold—especially comparable pre-intervention trends across both groups. Do not interpret DiD as definitive causal proof if design and data fail underlying assumptions.

## 11. Formulas and metric calculations

Each formula must specify numerator, denominator, period, and exclusions.

### 11.1. Training completion rate

\[
\text{Completion rate}=
\frac{\text{Number completed}}{\text{Number required to complete}}\times100\%
\]

Measures completion as defined by the LMS. Clarify whether "completed" means viewing all slides, passing a score threshold, or finishing all exercises.

### 11.2. Knowledge pass rate

\[
\text{Pass rate}=
\frac{\text{Number meeting threshold}}{\text{Number of valid test takers}}\times100\%
\]

Passing thresholds must be set in advance and match difficulty. Report score distributions and topic breakdowns, not just pass rates.

### 11.3. Percentage change in knowledge score

\[
\text{Relative improvement}=
\frac{\text{Post score}-\text{Pre score}}{\text{Pre score}}\times100\%
\]

If pre scores equal 0 or scales lack ratio meaning, avoid this formula. Report percentage-point differences or mean differences instead.

### 11.4. Phishing click rate

\[
\text{Click rate}=
\frac{\text{Number clicking at least once}}{\text{Number of valid simulation recipients}}\times100\%
\]

Calculate by unique recipients rather than total clicks. Record successfully delivered emails and exclusions.

### 11.5. Reporting rate

\[
\text{Report rate}=
\frac{\text{Number reporting simulation}}{\text{Number of valid simulation recipients}}\times100\%
\]

Optionally track pre-click reports, post-click reports, or post-prompt reports. Define terms clearly to compare across periods.

### 11.6. Correct behavior rate

\[
\text{Correct behavior rate}=
\frac{\text{Number of opportunities with right behavior}}{\text{Total valid observed opportunities}}\times100\%
\]

The denominator is behavioral opportunities, not necessarily employee count. Avoid letting one person's repeated actions skew group comparisons.

### 11.7. Incident reporting timeliness

\[
\text{Timely reporting rate}=
\frac{\text{Number of reports within target deadline}}{\text{Total eligible measurable events}}\times100\%
\]

Target deadlines must be defined by workflow and event type. Consider severity and when the organization could detect the event.

### 11.8. Calculation example

An organization has 1,000 employees in simulation scope. 960 emails are delivered; 120 click; 210 report. Of those, 70 report before clicking.

- Click rate = 120 / 960 = 12.5%.
- Report rate = 210 / 960 ≈ 21.9%.
- Report-before-click rate = 70 / 960 ≈ 7.3%.

These metrics describe behavior within one specific simulation. One cannot conclude that 87.5% of employees always spot phishing or that 21.9% have strong awareness in every scenario.

## 12. Analyzing and interpreting data

Analysis must answer "what is happening, why, and what needs to happen," rather than merely displaying scorecards.

### 12.1. Topic analysis

Break results down by:

- phishing/social engineering;
- credential protection;
- data handling and sharing;
- incident reporting;
- devices and remote work;
- access management;
- approved tool usage;
- vendors and third parties.

High overall scores can mask a severe gap in one topic. Review results by topic and role.

### 12.2. Group analysis

Compare by role, unit, location, or exposure level when sample sizes are sufficient and purposes are valid. Do not publish rankings of individuals or tiny groups where individuals can be identified.

### 12.3. Trend analysis

Comparing over time requires keeping stable:

- metric definitions;
- denominators;
- simulation methods and difficulty;
- measurement timing;
- target groups;
- missing-data handling.

If tools or methods change, note data-series breaks and avoid direct comparison without calibration.

### 12.4. Root-cause analysis

When risky behavior rises, investigate causes:

- missing knowledge;
- unclear workflows;
- confusing interfaces or tools;
- time pressure;
- conflicting job targets;
- lack of permissions or support;
- mismatched messaging;
- managers not leading by example;
- hard-to-find reporting channels;
- fear of reprimand.

Increase courses only when lack of knowledge is truly the root cause. If the workflow is hard to use, fix the workflow.

### 12.5. Checking anomalous data

Examples:

- completion rates jump abnormally due to auto-completion bugs;
- click rates fall because emails were blocked before delivery;
- report rates jump because a report button rolled out broadly;
- quiz scores rise due to leaked questions;
- incident counts fall due to reclassification;
- survey samples shift substantially.

Tool and process changes must be logged alongside metrics.

## 13. Evaluating program impact

To assess effectiveness, distinguish delivered activities, learning results, and impact on behavior/risk.

### 13.1. Logic model

| Component | Content | Example |
|---|---|---|
| Inputs | Resources | Budget, specialists, LMS, time |
| Activities | Actions | Training, simulations, communications, coaching |
| Outputs | Direct deliverables | Sessions, attendees, completed modules |
| Learning outcomes | Learning gains | Knowledge, skills, recognition |
| Behavior outcomes | Behavioral shifts | Fast reporting, request verification, proper sharing |
| Risk outcomes | Risk impact | Reduced exposure or reduced incident impact |

### 13.2. Immediate post-training evaluation

Measure:

- content comprehension;
- exercise performance;
- perceived usefulness;
- sections still unclear;
- intent to apply.

Satisfaction feedback helps refine design but does not prove security effectiveness.

### 13.3. Delayed evaluation

Measure retention and application:

- scenario quizzes at 30/60/90 days;
- reporting behaviors;
- workflow compliance;
- manager interviews;
- work sample observations;
- related incident data.

Intervals should match behavior frequency. Infrequent behaviors may require longer windows or simulations.

### 13.4. Assessing contribution rather than asserting causation

Incidents shift due to technology, workflows, threat landscape, staffing, and detection maturity. Without rigorous causal designs, state that the program "contributed to improvement" rather than claiming it "caused incidents to drop."

### 13.5. Kirkpatrick as a reference framework

Four levels can be applied:

1. **Reaction:** how did learners respond to the experience?
2. **Learning:** how did knowledge/skills change?
3. **Behavior:** did workplace behaviors change?
4. **Results:** did organizational outcomes or risk levels improve?

This framework keeps organizations from stopping at satisfaction scores. Still, do not assume Level 4 outcomes automatically trace back to a single training program.

## 14. Measuring reporting culture and psychological safety

A healthy security culture encourages employees to raise suspicions, report mistakes, and learn from incidents. If employees fear punishment, report counts may remain low even when risk is high.

### 14.1. Aspects to measure

- employees know reporting channels;
- employees trust reports are acted upon;
- employees feel able to report mistakes without humiliation;
- managers respond promptly;
- reporters receive receipt confirmations;
- lessons are shared without exposing unnecessary details;
- the organization addresses systemic causes.

### 14.2. Reporting culture metrics

- percentage of employees knowing reporting channels;
- suspicious reports per person or per opportunity;
- percentage of reports answered within SLA;
- time from discovery to report;
- percentage of good-faith reports resolved;
- willingness to report via surveys;
- recurring issues after communications.

Rising report counts are not automatically bad. They may reflect improved awareness and trust. Analyze quality, severity, and report sources.

### 14.3. Discouraging concealment

Do not publish lists of simulation error-makers, use results to shame staff, or apply automatic penalties. Maintain a distinct violation policy distinguishing honest errors, skill gaps, intentional acts, and process design flaws.

## 15. Privacy, ethics, and measurement data governance

Measurement data can link to individuals, behaviors, devices, timestamps, and training results. Organizations must establish purpose, processing basis, scope, access permissions, and retention limits.

### 15.1. Principles

- collect only data needed for stated objectives;
- clearly communicate data types and usage;
- restrict who holds access;
- favor aggregated reporting;
- avoid individual identification when unnecessary;
- never collect real passwords, MFA codes, or sensitive data via simulations;
- set retention limits and deletion workflows;
- protect data in storage and transit;
- control sharing with HR, managers, or vendors;
- allow accuracy reviews when results affect individual decisions.

### 15.2. Pseudonymization and aggregation

Pseudonymous IDs or group aggregation can reduce identifiability. Pseudonymization does not mean full anonymization if data can still be re-linked to identities.

### 15.3. Secondary uses

Data gathered to improve training should not automatically feed individual performance evaluations or discipline. Any secondary use requires assessing legal/policy basis, notice, necessity, and access controls.

### 15.4. Fairness and accessibility

Assessments must account for language, disabilities, accessibility, device types, shift work, and connectivity. Low scores may reflect inaccessible content or broken tools rather than learner irresponsibility.

### 15.5. Do-no-harm simulations

Never use spoofed medical emergencies, funerals, disasters, or sensitive events to manufacture pressure. Assess psychological, operational, and reputational impacts prior to launching simulations.

## 16. Reporting and dashboards

Dashboards must support decisions at each tier rather than merely displaying numerous charts.

### 16.1. Executive reporting

Focus on:

- coverage of high-risk groups;
- knowledge and behavioral trends;
- prominent risky behaviors;
- report rates and time to report;
- process or tool gaps;
- unaddressed risks;
- effectiveness of improvement actions;
- decisions or resources needing leadership support.

### 16.2. CISO/GRC reporting

Can be more granular:

- metrics by topic and role;
- simulation results;
- test scores by competency;
- KRI trends;
- links to incident and risk registers;
- data quality;
- overdue exceptions and actions;
- vendor assessment results.

### 16.3. HR/L&D reporting

Focus on:

- onboarding coverage;
- program completions;
- skill gaps;
- content effectiveness;
- groups needing supplemental training;
- accessibility and learning experience.

### 16.4. Dashboard principles

- define metrics clearly;
- show data cutoff dates;
- compare consistent methodologies;
- display denominators and sample sizes;
- state limitations;
- avoid individual rankings;
- allow source traceability;
- pair thresholds with corresponding actions.

## 17. Measurement design and operation process

A measurement cycle can include:

~~~mermaid
flowchart TD
    A[Understand objectives and risks] --> B[Define target groups and behaviors]
    B --> C[Select metrics and methods]
    C --> D[Set baseline and targets]
    D --> E[Communicate and collect data]
    E --> F[Verify quality and privacy]
    F --> G[Analyze and interpret]
    G --> H[Select improvement actions]
    H --> I[Re-measure and assess trends]
    I --> A
~~~

### Step 1. Define objectives

Connect measurement activities to risks, requirements, and decisions needing support.

### Step 2. Select audiences and behaviors

Define roles, exposure levels, expected behaviors, and work contexts.

### Step 3. Select methods

Combine surveys, quizzes, simulations, exercises, interviews, and suitable operational data.

### Step 4. Set baseline and targets

Define numerators, denominators, periods, thresholds, and owners before collecting data.

### Step 5. Communicate and collect

Notify purpose, scope, and data usage; deploy tools and support participants.

### Step 6. Verify data

Deduplicate, handle missing values, check tools, and verify denominators.

### Step 7. Analyze

Examine results by topic, role, time, and exposure; explain limitations.

### Step 8. Decide improvements

Select supplemental training, workflow fixes, tool improvements, or messaging changes.

### Step 9. Re-measure

Verify whether actions improved competency/behavior and whether side effects emerged.

## 18. Linking measurement to risk management

Measurement outcomes must translate into risk governance insights.

### 18.1. Linking to the risk register

Examples:

- frequent credential entry on simulated pages may point to social engineering risk;
- rising misdirected data rates may reflect inadequate sharing workflows or DLP controls;
- low reporting rates may indicate weak reporting culture or hard-to-use reporting channels;
- privileged groups misunderstanding access rules can raise unauthorized access risk.

Never convert a single metric into a risk rating without evaluating scenarios, impact, controls, and context.

### 18.2. Linking to KRIs

A behavioral metric can serve as a KRI if logically tied to a risk scenario with reliable data, thresholds, and actions. For example, the rate of independent verification on payment account changes can warn of fraud risk.

### 18.3. Linking to control effectiveness

Training can form part of a control, provided objectives, audiences, frequency, and evidence are defined. Completion rates alone cannot verify control effectiveness; examine applicability and behavior.

### 18.4. Linking to incidents

After a human-factor incident, analyze:

- whether employees knew the workflow;
- whether the workflow was clear and feasible;
- whether tools supported the right behavior;
- whether pressures or conditions contributed;
- whether training content matched the scenario;
- which controls beyond training need changes.

## 19. Turning results into improvement actions

Measurement only holds value when outcomes drive owned, verified actions.

### 19.1. Selecting intervention types

| Identified root cause | Suitable intervention |
|---|---|
| Lack of knowledge | Microlearning, short guides, quizzes |
| Lack of skills | Practice, role-play, labs, coaching |
| Confusing workflows | Rewrite workflows, checklists, examples |
| Confusing tools | Improve UX, warnings, secure defaults |
| Hard-to-find reporting channel | Simplify and embed report buttons |
| Time pressure | Adjust SLAs, permissions, workflows |
| Managers not modeling behavior | Coaching and management accountability |
| Lack of support | Add help desk resources, docs, contacts |
| Unmet vendor requirements | Contractual training, control and monitoring updates |

### 19.2. Action plans

Every action needs:

- issue and supporting data;
- concrete action;
- target group;
- owner;
- deadline;
- resources;
- success metrics;
- evidence;
- reassessment date.

### 19.3. Re-measuring post-intervention

Do not close an action immediately upon publishing new content. Re-measure with suitable methods, compare to baseline, and check whether behavior persists.

### 19.4. Continuous improvement

Measurement outcomes should feed training planning cycles, risk management, change management, and leadership reviews. Outdated content must be revised; high-risk topics require more frequent practice.

## 20. Roles and responsibilities

| Role | Responsibilities |
|---|---|
| Board/Executive sponsor | Set culture direction, allocate resources, oversee key outcomes |
| CISO/security awareness owner | Define objectives, risks, metrics, and program |
| GRC/risk management | Link outcomes to risk register, appetite, controls, and reporting |
| HR/Learning & Development | Manage audiences, schedules, content, and learning systems |
| Business owner | Identify critical process behaviors and exposure levels |
| Line manager | Enable participation, remind, lead by example, support improvements |
| Data/BI analyst | Manage metric definitions, quality, analysis, and dashboards |
| Privacy/legal | Review purpose, privacy, and data processing obligations |
| IT/help desk | Provide tools, reporting channels, and operational data |
| Internal audit | Independently assess methodologies, evidence, and governance |
| Learners | Participate, practice, provide feedback, and report suspicions per process |

### 20.1. Reference RACI

| Activity | CISO | HR/L&D | Business owner | Data/BI | Privacy/Legal | Line manager |
|---|---|---|---|---|---|---|
| Define measurement goals | A/R | C | C | C | C | I |
| Design content | A | R | C | I | C | C |
| Design metrics | A | C | C | R | C | I |
| Approve data collection | R | C | I | C | A | I |
| Collect and check data | A | R | C | R | C | I |
| Interpret results | A | C | R | R | C | C |
| Implement improvements | A | R | R | C | C | R |
| Report to leadership | A/R | C | C | R | C | I |

Tailor RACI to organizational structure. Metric designers should not independently validate all results without independent review or quality checks.

## 21. Example: measuring phishing awareness

An enterprise aims to improve recognition and reporting of phishing emails among office staff and finance teams.

### 21.1. Objectives

- increase recognition of phishing indicators;
- increase reporting via official channels;
- reduce credential submissions on simulated pages;
- shorten time to report.

### 21.2. Measurement design

- baseline survey on reporting channels and recognition cues;
- pre-program scenario quiz;
- approved phishing simulation;
- short role-based training;
- equivalent simulation after an interval;
- reporting data analysis and small-group interviews.

### 21.3. Hypothetical results

| Metric | Baseline | Post-intervention | Interpretation |
|---|---:|---:|---|
| Knowledge pass rate | 62% | 84% | Knowledge increased |
| Click rate | 18% | 10% | Clicking decreased in simulation |
| Report rate | 12% | 29% | Reporting increased |
| Median time to report | 42 minutes | 17 minutes | Faster reporting |

Figures are illustrative only. Verify denominators, delivery methods, simulation difficulty, and tool changes before comparing.

### 21.4. Interpretation

Results suggest recognition and reporting improved in the measured group. However, one cannot conclude real-world phishing risk fell proportionally. Continue tracking incidents, multi-round behaviors, and reporting tool support.

### 21.5. Next actions

- improve the report button in the email client;
- deliver scenario training on verifying financial requests;
- reinforce reporting steps in work channels;
- support groups with low reporting rates and diagnose causes;
- re-measure after the next quarter.

## 22. Example: measuring data protection behaviors

A unit handling customer data noticed numerous instances of files shared through unapproved channels.

### 22.1. Questions

- Do employees know how to classify data?
- Do they know approved sharing tools?
- Is the access request process overly complex?
- Are external recipients verified?
- Does urgency pressure staff to skip controls?

### 22.2. Methods

- data classification quiz;
- sharing channel selection exercises;
- sampling access-grant tickets;
- DLP and help desk data;
- employee and manager interviews;
- reviewing misdirected send incident samples.

### 22.3. Analysis

If employees know the rules yet still use personal channels because standard tools are slow or inaccessible, the primary fix is improving tools and workflows. Additional training solves only part of it.

### 22.4. Metrics to track

- rate of selecting proper channels in scenarios;
- rate of sharing via approved channels;
- DLP detections of out-of-policy sharing;
- valid access provisioning turnaround time;
- rate of employees knowing how to request secure sharing.

## 23. Common mistakes

- **Measuring only completion rates:** fails to show comprehension or application. Measure knowledge, skills, and behavior.
- **Measuring only quiz scores:** mistakes memorization for behavior. Include scenario exercises and operational data.
- **Using click rate as the sole metric:** ignores reporting and email context. Combine report rate, time to report, and simulation quality.
- **Publishing individual leaderboards:** breeds fear and hides mistakes. Report aggregates and provide private coaching as needed.
- **No baseline:** impossible to tell whether metrics rose or fell. Establish methodology before intervention.
- **Changing measurement methods across periods:** creates artificial trends. Version-control metric definitions.
- **Ignoring denominators:** rates skew from failed deliveries or shifting samples. Verify valid data.
- **Leading survey questions:** produce false positive results. Pilot questions and use neutral wording.
- **Equating confidence with competency:** learners can feel confident yet act wrongly. Test via scenarios and practice.
- **Blaming all incidents on employees:** overlooks processes, tools, and pressure. Analyze systemic causes.
- **Interpreting rising report counts as bad:** reporting culture may be improving. Check quality and time to report.
- **Claiming training caused incidents to drop:** ignores confounding factors. Frame contribution aligned with evaluation design.
- **Excessive data collection:** erodes trust and raises privacy risks. Minimize data and restrict purpose.
- **No post-measurement action:** learners view surveys as pointless. Provide feedback and track actions.
- **One content set for every role:** fails to address specific job scenarios. Design by role and exposure.
- **Ignoring the work environment:** misses unusable tools and obstructing workflows. Assess enabling conditions.

## 24. Measurement program design checklist

Before measuring:

- objectives and supported decisions are clear;
- target groups and target behaviors are defined;
- metrics have definitions, numerators, denominators, and owners;
- baselines and targets are established;
- methods match measurement questions;
- questions/tools have been piloted;
- privacy, notices, and retention limits are reviewed;
- success criteria and limitations are documented.

During measurement:

- data is collected strictly within scope;
- simulations collect no real secrets;
- tools operate properly and logs are complete;
- participants have support channels;
- missing data, duplicates, and exceptions are recorded;
- data access rights are controlled.

After measurement:

- verify quality and denominators;
- analyze by topic and role;
- distinguish knowledge, behavior, and outcome;
- interpret trends and limitations;
- link to risk register/KRIs where appropriate;
- select actions with owners and deadlines;
- communicate results at appropriate levels;
- re-measure post-intervention.

## 25. Awareness measurement plan template

~~~text
Measurement ID:
Program / campaign:
Business objective:
Risk(s) addressed:
Target population:
Role / exposure segment:
Target behavior:
Learning objective:
Measurement question:
Method:
Baseline:
Metric definition:
Numerator:
Denominator:
Data source:
Collection period:
Target / threshold:
Owner:
Privacy notice / purpose:
Retention period:
Data quality checks:
Known limitations:
Analysis plan:
Reporting audience:
Action if target missed:
Review date:
~~~

## 26. Measurement quality self-check questions

1. Are measurement objectives linked to concrete risks and behaviors?
2. Are awareness, knowledge, skills, behavior, and outcomes clearly distinguished?
3. Do metrics have clear definitions and valid denominators?
4. Was a baseline collected prior to intervention?
5. Do methods fit the measurement questions?
6. Are multiple evidence sources combined to avoid reliance on a single metric?
7. Is segmentation appropriately applied by role and exposure?
8. Are self-reporting, sampling, and tool biases accounted for?
9. Are simulations safe, approved, and free of real secret collection?
10. Is personal data minimized and protected?
11. Do reports state limitations and avoid overstating causality?
12. Do results drive actions with owners and deadlines?
13. Is re-measurement conducted to verify action effectiveness?
14. Are processes, tools, and manager behaviors examined alongside employee knowledge?

If any critical question cannot be answered, document the gap and refine the design before using results to draw conclusions about program effectiveness.

## Conclusion

Measuring information security awareness requires examining reach, knowledge, skills, attitudes, behaviors, and risk outcomes. Surveys, tests, simulations, scenario exercises, and operational data offer distinct lenses; no single metric proves culture has changed. Programs need clear objectives, baselines, metric definitions, data sources, appropriate segmentation, and privacy controls. Results must be interpreted in workplace context, translated into owned actions, and re-measured. When organizations use data to enable secure behaviors, improve processes, and encourage good-faith reporting, measurement becomes a governance tool for culture and risk rather than a tally of course completions.
